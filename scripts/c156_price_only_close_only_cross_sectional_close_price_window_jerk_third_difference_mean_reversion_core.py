#!/usr/bin/env python3
"""
Core computation module for C156: price_only_close_only_cross_sectional_close_price_window_jerk_third_difference_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW JERK / THIRD-DIFFERENCE measures of the
third difference k_i[j]=p_i[j]-3*p_i[j-1]+3*p_i[j-2]-p_i[j-3] within a causal trailing window of
L prices [t-L+1,t] (so L-3 third differences k_i[t-L+4..t], t>=L-1).  No magnitude inequality,
no autocorrelation, no level distribution shape, no range normalization, no |d|^k path-concentration
shares, no signed-return semimoments:

  jerk_mean_abs_L      = mean_{j in [t-L+4,t]} |k[j]|
  jerk_mean_signed_L   = mean_{j in [t-L+4,t]} k[j]
  jerk_max_abs_L       = max_{j in [t-L+4,t]} |k[j]|
  jerk_inflection_L    = count_{j in [t-L+5,t]}[sign(k[j]) != sign(k[j-1]) and k[j]!=0 and k[j-1]!=0]
                        / max(count_{j in [t-L+4,t]}(k[j]!=0)-1, 1)

eps=1e-12; degenerate window (fewer than 2 jerks, or all jerks zero) -> 0.0 for all four;
NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

GENUINELY DISTINCT from C155 (close-price WINDOW SIGN-TRANSITION: conditional up-after-down and
down-after-up rates, asymmetry, 2x2 transition-matrix entropy over signed first differences),
C153 (whole-window |r| magnitude INEQUALITY: Gini/q90-median/q75-q25/skew of |r|),
C152 (two-epoch distribution-shift of signed d: std/skew/kurt/downside-share shift),
C151 (close-price WINDOW ACCELERATION/CURVATURE/JERK: price SECOND differences a[j]=p[j]-2p[j-1]+p[j-2];
 C156 uses price THIRD differences / jerk — a quadratic trend has constant nonzero C151 acceleration
 but zero C156 jerk), C150 (single OLS trend fit over whole window), C149 (signed semimoment
 asymmetry: pos/neg conditional first/second moments of window returns), C148 (single-window
 return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio), C147
 (window mean-crossing/oscillation structure), C146 (window drawdown/drawup EXTENT), C145 (signed
 third-moment PATH CONCENTRATION d*|d|^2 share), C144 (window EXTREME-TIMING), C143 (three-epoch
 drift term structure), C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs
 upside absolute MEAN return difference), C141 (TWO-EPOCH TREND-SHIFT), C140 (within-window |d|/|d|^2
 AUTOCORRELATION plus top-~10% move concentration), C139 (aggregate DIRECTIONAL CHOPPINESS: max run
 length / directional bias / same-sign fraction / net drift), C138 (PATH-EFFICIENCY),
 C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows),
 C133 (close-price window-LEVEL DISTRIBUTION SHAPE), C132 (single close-to-close RETURN normalized by
 trailing close-price RANGE), C131 (close-price WINDOW-LEVEL point structure), C122 (close-LOG-price
 LEVEL moments), C130 (close-price RETURN SIGN-STREAK run length), C128 (return RANK autocorrelation),
 C129 (cross-asset Pearson correlation of returns), C127 (cardinal return autocorrelation),
 C126 (linear-trend detrended LEVEL residual autocorrelation), C125/C124 (close-price LEVEL rank/level
 autocorrelation), C123 (close-price quantile-ratio extremity), C121 (close-log-price DRIFT T-STATISTIC),
 C120 (trailing peak-drawdown), C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/
 C106/C98/C93-C97/C137, entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69, legacy_c131 (spot OHLCV
 drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no
 volume, no beta/residual/session).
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
MEASURES = ("jerk_mean_abs_L", "jerk_mean_signed_L",
            "jerk_max_abs_L", "jerk_inflection_L")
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
PLACEBO_SEED = 20261779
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
          "window_jerk_third_difference_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1 (window of L-3 third differences)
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


# --------------------------------------------- close-price window jerk (3rd difference)
def _window_chunk_jerk(row: np.ndarray, L: int,
                       chunk: int = PCT_CHUNK):
    """Exact per-bar window jerk statistics.

    `row` is log(close) for one asset, length n.  Returns four length-n arrays
    (NaN for t<L-1):
      jerk_mean_abs  = mean |k[j]| over window jerks
      jerk_mean_signed = mean k[j] over window jerks
      jerk_max_abs   = max |k[j]| over window jerks
      jerk_inflection = fraction of adjacent jerk sign changes

    where k[j]=p[j]-3p[j-1]+3p[j-2]-p[j-3] (third difference / jerk) and the
    window for bar t uses k[t-L+4..t] (L-3 jerks), local index 0..L-4.
    Degenerate windows (fewer than 2 jerks or all jerks zero) -> 0.0.
    """
    n = int(row.shape[0])
    jerk_abs = np.full(n, np.nan, dtype=float)
    jerk_signed = np.full(n, np.nan, dtype=float)
    jerk_max_abs = np.full(n, np.nan, dtype=float)
    jerk_inflection = np.full(n, np.nan, dtype=float)
    if n < L:
        return jerk_abs, jerk_signed, jerk_max_abs, jerk_inflection
    # k[j] = p[j] - 3p[j-1] + 3p[j-2] - p[j-3], defined for j>=3.
    # k_global[i] = k[i+3] for i in [0, n-4], length n-3.
    k = row[3:] - 3.0 * row[2:-1] + 3.0 * row[1:-2] - row[:-3]
    m = int(k.shape[0])  # n-3
    W = L - 3  # jerks per window
    if W < 2 or m < W:
        return jerk_abs, jerk_signed, jerk_max_abs, jerk_inflection
    k_abs = np.abs(k)
    # Cumulative sums for means
    ck = np.concatenate(([0.0], np.cumsum(k)))
    cka = np.concatenate(([0.0], np.cumsum(k_abs)))
    # Sliding window max of k_abs, window size W
    swmax = _sliding_window_max(k_abs, W)
    # Sign-change indicator: sc[i]=1 if sign(k[i])!=sign(k[i-1]) and both nonzero, i>=1
    k_sign = np.sign(k)
    nonzero = k != 0.0
    sc = np.zeros(m, dtype=float)
    sc[1:] = ((k_sign[1:] != k_sign[:-1]) & nonzero[1:] & nonzero[:-1]).astype(float)
    csc = np.concatenate(([0.0], np.cumsum(sc)))
    cnz = np.concatenate(([0.0], np.cumsum(nonzero.astype(float))))
    # Test bars: t from L-1 to n-1. Jerk window in k_global: [t-L+1, t-3].
    ts = np.arange(L - 1, n, dtype=np.int64)
    for c0 in range(0, int(ts.size), int(chunk)):
        tt = ts[c0:c0 + int(chunk)]
        lo = tt - (L - 1)  # k_global start index = t-L+1
        hi = tt - 3      # k_global end index   = t-3
        # Window in k_global is [lo, hi] inclusive, size W=hi-lo+1=L-3
        sum_k = ck[hi + 1] - ck[lo]
        sum_ka = cka[hi + 1] - cka[lo]
        # max_abs from sliding window max ending at hi
        max_a = swmax[hi]
        # sign changes at positions lo+1 .. hi (comparing k[i] with k[i-1])
        n_sc = csc[hi + 1] - csc[lo + 1]
        n_nz = cnz[hi + 1] - cnz[lo]
        denom = np.maximum(n_nz - 1.0, 1.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            ma_v = sum_k / W
            ms_v = sum_ka / W
            mx_v = max_a
            inf_v = n_sc / denom
        jerk_signed[tt] = np.where(W >= 2, ma_v, 0.0)
        jerk_abs[tt] = np.where(W >= 2, ms_v, 0.0)
        jerk_max_abs[tt] = np.where(W >= 2, mx_v, 0.0)
        jerk_inflection[tt] = np.where(W >= 2, inf_v, 0.0)
    return jerk_abs, jerk_signed, jerk_max_abs, jerk_inflection


def _sliding_window_max(x: np.ndarray, W: int) -> np.ndarray:
    """Sliding window maximum: out[i] = max(x[max(0,i-W+1):i+1])."""
    from collections import deque
    n = int(x.shape[0])
    out = np.full(n, -np.inf, dtype=float)
    dq: deque = deque()
    for i in range(n):
        while dq and dq[0] < i - W + 1:
            dq.popleft()
        while dq and x[dq[-1]] <= x[i]:
            dq.pop()
        dq.append(i)
        out[i] = x[dq[0]]
    return out


def compute_jerk_measures(
        log_prices: np.ndarray, L: int) -> dict[str, np.ndarray]:
    """
    Compute the four C156 window jerk / third-difference measures.

    log_prices: (n_assets, n_bars) log(close).  For each asset i and bar t>=L-1,
    let k_i[j]=p_i[j]-3p_i[j-1]+3p_i[j-2]-p_i[j-3] (third difference / jerk) and
    take the causal trailing window k_i[t-L+4..t] (L-3 jerks).  Four scale-free
    close-only close-price WINDOW JERK measures:

      jerk_mean_abs_L      = mean |k[j]|
      jerk_mean_signed_L   = mean k[j]
      jerk_max_abs_L       = max |k[j]|
      jerk_inflection_L    = fraction of adjacent jerk sign changes

    Degenerate window (fewer than 2 jerks, or all jerks zero) -> 0.0 for all four.
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
    """
    p = np.asarray(log_prices, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_jerk_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 4:
        raise ValueError("window lookback must be >= 4")
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    for i in range(n_assets):
        ja, js, jmx, ji = _window_chunk_jerk(p[i], L)
        out["jerk_mean_abs_L"][i] = ja
        out["jerk_mean_signed_L"][i] = js
        out["jerk_max_abs_L"][i] = jmx
        out["jerk_inflection_L"][i] = ji
    return out
