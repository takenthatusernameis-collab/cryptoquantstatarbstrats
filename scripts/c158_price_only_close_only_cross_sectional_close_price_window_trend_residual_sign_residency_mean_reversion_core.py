#!/usr/bin/env python3
"""
Core computation module for C158: price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW TREND-RESIDUAL SIGN
RESIDENCY measures from a causal trailing window of log prices
p_i[t-L+1..t] (t>=L-1).  Let x_j = j-(t-L+1) for j in the window (0..L-1) and
fit p_i[j] = a + b*x_j by OLS over the window; let r_j be the residuals.  The
four scale-free measures of how the residual mass sits on either side of the
fitted line and how long one-sided runs last are:

  close_trend_residual_above_fraction_L       = mean_j 1[r_j > 0], in [0,1]
  close_trend_residual_below_fraction_L       = mean_j 1[r_j < 0], in [0,1]
  close_trend_residual_max_abs_streak_L       = max(longest consecutive r_j>0 run,
                                                    longest consecutive r_j<0 run)/L, in [0,1]
  close_trend_residual_pos_energy_share_L     = (sum_{r_j>0} r_j^2 - sum_{r_j<0} r_j^2)
                                                   / (sum_j r_j^2 + eps), in [-1,1]

Degenerate constant window (all residuals zero) -> 0.0, 0.0, 0.0, 0.0; NaN for
t<L-1; finite for t>=L-1; no interior/gap NaN.

Implementation: rolling OLS slope/intercept via prefix sums of p and j*p, then
residuals per window in chunks with a vectorized last-false-index running
maximum for the longest one-sided run.  Genuinely distinct from C157 (window
extreme-proximity/residency: share of the window within one window std of the
window max/min, their asymmetry, and the longest near-extreme run), C150
(single OLS trend fit slope/tstat/r2/resid_std — C158 uses the residual SIGN
occupancy/streaks/energy asymmetry, not the fit statistics), C126
(linear-trend detrended LEVEL residual AUTOCORRELATION — C158 uses residual
sign residency, not autocorrelation), C141/C143 (epoch drift term structure),
C146 (window drawdown/drawup EXTENT from running peak/trough), C144 (window
EXTREME-TIMING), and all prior/legacy lineages.  Price-only close-only from
perp_close (no OHLC, no volume, no beta/residual/session).
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# ---- pre-registered grid ------------------------------------------------
MEASURES = ("close_trend_residual_max_abs_streak_L",
            "close_trend_residual_pos_energy_share_L",
            "close_trend_residual_above_fraction_L",
            "close_trend_residual_below_fraction_L")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
SIGNAL_MEASURE = {}
for _s in SIGNALS:
    _suffix = "_dev" if _s.endswith("_dev") else "_placebo"
    SIGNAL_MEASURE[_s] = _s[: -len(_suffix)]
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12
PLACEBO_SEED = 20261781
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
COST_SLICES_BPS = (0, 5, 10, 20, 40)
BAR_MS = 300_000
N_SIDE_TERCILE = 3
ENTRY_Z = 1.0
N_TRIALS = (len(MEASURES) * 2 * len(LOOKBACKS) * len(REBALANCES) *
            len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = ("ADAUSDT", "AVAXUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT",
             "DOTUSDT", "ETHUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")

# ---- family-specific constants ------------------------------------------
FAMILY = ("price_only_close_only_cross_sectional_close_price_"
          "window_trend_residual_sign_residency_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1 (window of L prices)
PCT_CHUNK = 256

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jdefault(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, pd.Timestamp):
        return str(o)
    raise TypeError(str(type(o)))


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


# ---------------------------------------------------------------- multiple testing
def holm_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    factors = (m - np.arange(m)).astype(float)
    adj = np.maximum.accumulate(ranked * factors)
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out, out <= ALPHA


def bh_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    ranks = np.arange(1, m + 1).astype(float)
    adj = ranked * m / ranks
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out, out <= ALPHA


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return 1.0
    mean = float(np.mean(d))
    sd = float(np.std(d))
    if sd <= 0:
        return 1.0 if mean <= 0 else 0.0
    t = mean / (sd / math.sqrt(len(d)))
    return float(stats.t.sf(t, len(d) - 1))


# ------------------------------------------------------- iid placebo
def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _iid_permuted_matrix(x: np.ndarray, seed: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# -------------------------------------------------------------- trailing z
def cross_sectional_z(x: np.ndarray) -> np.ndarray:
    """Per-bar cross-sectional z-score across assets (NaN-aware)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("cross_sectional_z expects a 2-D matrix")
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - mu[None, :]) / np.where(sd[None, :] > 0, sd[None, :], np.nan)
    return np.where(np.isfinite(x) & np.isfinite(mu)[None, :]
                    & np.isfinite(sd)[None, :] & (sd[None, :] > 0), z, np.nan)


def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware),
    computed along the last axis (bar axis)."""
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    mean = np.full_like(x, np.nan, dtype=float)
    sd = np.full_like(x, np.nan, dtype=float)
    z = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return mean, z
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cs2 = np.concatenate([zero, np.cumsum(xf * xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    s2 = cs2[..., idx] - cs2[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((c >= min_periods) & (var > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        zz = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    zz = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0),
                  zz, np.nan)
    return m, zz


def trailing_z_finite(x: np.ndarray, window: int) -> np.ndarray:
    """Causal trailing z that is finite wherever x is finite (c>=1)."""
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    out = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cs2 = np.concatenate([zero, np.cumsum(xf * xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    s2 = cs2[..., idx] - cs2[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    m = s1 / np.maximum(c, 1.0)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        zz = np.where(sd_ > 0, (x - m) / np.where(sd_ > 0, sd_, 1.0), 0.0)
    out = np.where(finite, zz, np.nan)
    return out


def trailing_mean(x: np.ndarray, window: int) -> np.ndarray:
    """Causal trailing mean of x over `window` bars (min_periods=1)."""
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    out = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    out = np.where(finite, s1 / np.maximum(c, 1.0), np.nan)
    return out


def _cross_sectional_rank_z(s: np.ndarray) -> np.ndarray:
    """rank_z_i[t] = cross-sectional z of the cross-sectional rank of s across
    assets.  Higher s -> higher rank value.  NaN s -> excluded."""
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    finite = np.isfinite(s)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(s_fill, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank = np.where(finite, rank, np.nan)
    return cross_sectional_z(rank)


def _D_spread(s: np.ndarray, frac: float = FRAC) -> np.ndarray:
    """D(t) = mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile)."""
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(s)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(-s_fill, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank = np.where(finite, rank, np.nan)
    top_mask = (rank < n_side) & finite
    bot_mask = (rank >= (n_assets - n_side)) & finite
    top_sum = np.where(top_mask, s_fill, 0.0).sum(axis=0)
    top_cnt = top_mask.sum(axis=0).astype(float)
    bot_sum = np.where(bot_mask, s_fill, 0.0).sum(axis=0)
    bot_cnt = bot_mask.sum(axis=0).astype(float)
    top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
    bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
    out = top_mean - bot_mean
    return np.where((top_cnt >= 1) & (bot_cnt >= 1), out, np.nan)


def _positions_from_z(z: np.ndarray, oir_z: np.ndarray, H: int) -> np.ndarray:
    """Fade/flip tercile positions scaled by gate_strength and the per-asset
    cross-sectional z, held H bars and shifted t -> t+1 (causal).

    sign = -1 on +gate (fade: short top tercile / long bottom tercile),
    +1 on -gate (flip: long top tercile / short bottom tercile), 0 otherwise;
    gate_strength = max(|oir_z| - ENTRY_Z, 0).
    pos_i(t) = gate_strength * sign * z_i[t] for every asset i (z has
    cross-sectional mean 0, so positions are exactly dollar-neutral).
    """
    z = np.asarray(z, dtype=np.float64)
    oir_z = np.asarray(oir_z, dtype=float)
    n_assets, n_bars = z.shape
    fade_gate = oir_z >= ENTRY_Z
    flip_gate = oir_z <= -ENTRY_Z
    dir_bar = np.where(fade_gate, -1.0, np.where(flip_gate, 1.0, 0.0))
    gate_strength = np.maximum(np.abs(oir_z) - ENTRY_Z, 0.0)
    pos = (dir_bar[None, :] * gate_strength[None, :]) * z
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return np.where(np.isfinite(pos_held), pos_held, 0.0)


def cost_rate(fee: float, slip: float, variant: str) -> float:
    if variant == "taker":
        return fee + slip
    if variant == "maker_blend":
        return 0.5 * fee + slip
    raise ValueError(f"unknown cost variant: {variant}")


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int,
                       roll_m: int):
    """Walk-forward splits by calendar month.  Returns (tr_start, tr_end,
    te_s, te_e) bar indices into the common 5m grid."""
    stamps = index.to_series()
    first = stamps.iloc[0].to_period("M")
    last = stamps.iloc[-1].to_period("M")
    months = pd.period_range(first, last, freq="M")
    splits = []
    i = 0
    while i + train_m + test_m <= len(months):
        tr_start = months[i].start_time
        tr_end = months[i + train_m - 1].end_time
        te_start = months[i + train_m].start_time
        te_end = months[i + train_m + test_m - 1].end_time
        te_s = int(stamps.searchsorted(pd.Timestamp(te_start, tz="UTC")))
        te_e = int(stamps.searchsorted(pd.Timestamp(te_end, tz="UTC"),
                                       side="right"))
        if 0 <= te_s < te_e <= len(stamps):
            splits.append((i, i + train_m - 1, te_s, te_e))
        i += roll_m
    return splits


def bh_bar(log_ret: np.ndarray) -> np.ndarray:
    """Equal-weight buy-and-hold per-bar log-return (mean across assets)."""
    return np.nanmean(log_ret, axis=0)


def cumulative_beats_bh(net_bar: np.ndarray, bh: np.ndarray,
                        splits) -> bool:
    """True iff strategy cumulative net beats cumulative B&H on EVERY WF test
    window (causal t -> t+1 positions already in net_bar)."""
    cn = np.concatenate([[0.0], np.cumsum(np.nan_to_num(net_bar, nan=0.0))])
    cb = np.concatenate([[0.0], np.cumsum(np.nan_to_num(bh, nan=0.0))])
    if len(splits) == 0:
        return False
    return all((cn[te_e] - cn[te_s]) > (cb[te_e] - cb[te_s])
               for (_tr_s, _tr_e, te_s, te_e) in splits)


# ------------------------------------------------ next greater/equal / smaller/equal
def _next_ge(arr: np.ndarray) -> np.ndarray:
    """Next index b>a with arr[b] >= arr[a], or n if none.  Monotonic decreasing
    stack, O(n)."""
    n = int(arr.shape[0])
    nxt = np.full(n, n, dtype=np.int64)
    stack: list[int] = []
    for a in range(n - 1, -1, -1):
        while stack and arr[stack[-1]] < arr[a]:
            stack.pop()
        nxt[a] = stack[-1] if stack else n
        stack.append(a)
    return nxt


def _prev_gt(arr: np.ndarray) -> np.ndarray:
    """Previous index k<a with arr[k] > arr[a], or -1 if none.  Strictly greater
    (a tie is not greater), O(n) monotonic decreasing stack."""
    n = int(arr.shape[0])
    prev = np.full(n, -1, dtype=np.int64)
    stack: list[int] = []
    for a in range(n):
        while stack and arr[stack[-1]] <= arr[a]:
            stack.pop()
        prev[a] = stack[-1] if stack else -1
        stack.append(a)
    return prev


def _prev_lt(arr: np.ndarray) -> np.ndarray:
    """Previous index k<a with arr[k] < arr[a], or -1 if none.  Strictly smaller
    (a tie is not smaller), O(n) monotonic increasing stack."""
    n = int(arr.shape[0])
    prev = np.full(n, -1, dtype=np.int64)
    stack: list[int] = []
    for a in range(n):
        while stack and arr[stack[-1]] >= arr[a]:
            stack.pop()
        prev[a] = stack[-1] if stack else -1
        stack.append(a)
    return prev


def _next_le(arr: np.ndarray) -> np.ndarray:
    """Next index b>a with arr[b] <= arr[a], or n if none.  Monotonic increasing
    stack, O(n)."""
    n = int(arr.shape[0])
    nxt = np.full(n, n, dtype=np.int64)
    stack: list[int] = []
    for a in range(n - 1, -1, -1):
        while stack and arr[stack[-1]] > arr[a]:
            stack.pop()
        nxt[a] = stack[-1] if stack else n
        stack.append(a)
    return nxt


# ------------------------------------------- close-price window trend-residual sign residency


def _longest_run_rows(mask: np.ndarray) -> np.ndarray:
    """Longest run of True per row of a 2-D bool array (vectorized)."""
    _r, L = mask.shape
    idx = np.arange(L, dtype=np.int32)
    fidx = np.where(mask, np.int32(-1), idx)
    last_false = np.maximum.accumulate(fidx, axis=1)
    k = idx[None, :]
    run = k - last_false
    return run.max(axis=1).astype(np.float64)


def _trend_residual_sign_residency_row(row: np.ndarray,
                                      L: int) -> dict[str, np.ndarray]:
    """Per-asset-row four close-price window trend-residual sign-residency
    measures.

    For bar t>=L-1 with causal window p[t-L+1..t], fit p_j = a + b*x_j by OLS
    with x_j = j-(t-L+1) in 0..L-1, and let r_j be the residuals.  Four
    scale-free measures:

      close_trend_residual_above_fraction_L      = mean_j 1[r_j > 0], in [0,1]
      close_trend_residual_below_fraction_L      = mean_j 1[r_j < 0], in [0,1]
      close_trend_residual_max_abs_streak_L      = max(longest pos run, longest neg run)/L, in [0,1]
      close_trend_residual_pos_energy_share_L    = (sum_{r>0} r^2 - sum_{r<0} r^2)
                                                   / (sum r^2 + eps), in [-1,1]

    Degenerate constant window (all residuals zero) -> 0.0, 0.0, 0.0, 0.0.
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.
    """
    row = np.asarray(row, dtype=np.float64)
    n = int(row.shape[0])
    out = {m: np.full(n, np.nan, dtype=np.float64) for m in MEASURES}
    if n < L:
        return out
    x = np.arange(L, dtype=np.float64)
    q = np.arange(n, dtype=np.float64)
    cs0 = np.concatenate([[0.0], np.cumsum(row, dtype=np.float64)])
    csq = np.concatenate([[0.0], np.cumsum(q * row, dtype=np.float64)])
    t = np.arange(L - 1, n, dtype=np.int64)
    s = t - (L - 1)
    sp = cs0[t + 1] - cs0[s]
    sxp = (csq[t + 1] - csq[s]) - s * sp
    sx = float(np.sum(x))
    sx2 = float(np.sum(x * x))
    denom = float(L) * sx2 - sx * sx
    b = (float(L) * sxp - sx * sp) / denom
    a = (sp - b * sx) / float(L)
    sw = np.lib.stride_tricks.sliding_window_view(row, L)  # sw[k] ends at k+L-1
    chunk = 512
    for t0 in range(0, len(t), chunk):
        t1 = min(t0 + chunk, len(t))
        tt = t[t0:t1]
        win = sw[tt - (L - 1)]
        r = win - a[t0:t1][:, None] - b[t0:t1][:, None] * x[None, :]
        pos = r > 0.0
        neg = r < 0.0
        out["close_trend_residual_above_fraction_L"][tt] = pos.mean(axis=1)
        out["close_trend_residual_below_fraction_L"][tt] = neg.mean(axis=1)
        out["close_trend_residual_max_abs_streak_L"][tt] = (
            np.maximum(_longest_run_rows(pos), _longest_run_rows(neg)) / float(L))
        ss = np.sum(r * r, axis=1)
        pos_ss = np.sum(np.where(pos, r * r, 0.0), axis=1)
        neg_ss = np.sum(np.where(neg, r * r, 0.0), axis=1)
        out["close_trend_residual_pos_energy_share_L"][tt] = (
            (pos_ss - neg_ss) / (ss + XS_EPS))
    return out


def compute_c158_trend_residual_sign_residency_measures(
        log_prices: np.ndarray, L: int) -> dict[str, np.ndarray]:
    """Compute the four C158 close-price window trend-residual sign-residency
    measures.

    log_prices: (n_assets, n_bars) log(close).  For each asset i and bar t>=L-1,
    let p_i[t]=log(close_i[t]) and take the causal trailing window of L prices
    [t-L+1,t]; fit p_i[j] = a + b*x_j by OLS with x_j = j-(t-L+1) in 0..L-1 and
    let r_j be the residuals.  Four scale-free measures:

      close_trend_residual_above_fraction_L      = mean_j 1[r_j > 0], in [0,1]
      close_trend_residual_below_fraction_L      = mean_j 1[r_j < 0], in [0,1]
      close_trend_residual_max_abs_streak_L      = max(longest pos run, longest neg run)/L, in [0,1]
      close_trend_residual_pos_energy_share_L    = (sum_{r>0} r^2 - sum_{r<0} r^2)
                                                   / (sum r^2 + eps), in [-1,1]

    Degenerate constant window -> 0.0, 0.0, 0.0, 0.0.  NaN for t<L-1; finite
    for t>=L-1; no interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
    """
    p = np.asarray(log_prices, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError(
            "compute_c158_trend_residual_sign_residency_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 2:
        raise ValueError("window lookback must be >= 2")
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    for i in range(n_assets):
        res = _trend_residual_sign_residency_row(p[i], L)
        for m in MEASURES:
            out[m][i] = res[m]
    return out