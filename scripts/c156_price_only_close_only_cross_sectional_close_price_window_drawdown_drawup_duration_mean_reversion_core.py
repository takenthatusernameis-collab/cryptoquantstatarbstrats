#!/usr/bin/env python3
"""
Core computation module for C156: price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW DRAWDOWN / DRAWUP DURATION /
TIME-IN-EXTENT measures from a causal trailing window of log prices
p_i[t-L+1..t] (t>=L-1).  For each bar j in the window let
running_max[j]=max(p[t-L+1..j]) and running_min[j]=min(p[t-L+1..j]).  The four
scale-free shares of the window are:

  close_window_max_drawdown_streak_L = longest run of consecutive bars j in the
      window with p[j] < running_max[j] (strictly below the running peak), divided
      by L, in [0,1]
  close_window_max_drawup_streak_L   = longest run of consecutive bars j in the
      window with p[j] > running_min[j] (strictly above the running trough), divided
      by L, in [0,1]
  close_window_time_under_water_L    = fraction of window bars with
      p[j] < running_max[j], in [0,1]
  close_window_time_over_water_L     = fraction of window bars with
      p[j] > running_min[j], in [0,1]

Degenerate constant window (running_max==running_min==p) -> 0.0 for all four
(price is never strictly below/above); NaN for t<L-1; finite for t>=L-1; no
interior/gap NaN.

Implementation: for each asset row, the longest drawdown streak in every window
is computed in O(n log n) via next-greater-or-equal nxt_ge[a] and a sliding
open/closed max-heap; the under-water fraction is computed from the same nxt_ge
intervals.  Drawup is symmetric with next-smaller-or-equal nxt_le[a].  The
record-gap formulation is exact: max over a in [s,t] of
(min(nxt_ge[a], t+1) - a - 1) equals the longest consecutive run of bars strictly
below the running peak, and likewise with nxt_le for drawup.

GENUINELY DISTINCT from C155 (window |d| TREND-STRENGTH: OLS fit of |d| on time),
C154 (window sign-transition asymmetry/entropy), C153 (whole-window |r| magnitude
INEQUALITY: Gini/q90-median/q75-q25/skew of |r|), C152 (two-epoch
distribution-shift of signed d), C151 (price acceleration/curvature/jerk: price
second differences), C150 (single OLS trend fit of log-price level p on time),
C149 (signed semimoment asymmetry), C148 (window return-distribution tail),
C147 (window mean-crossing/oscillation structure), C146 (window DRAWDOWN/DRAWUP
EXTENT — max/avg peak-to-trough MAGNITUDE, not duration), C145 (signed
third-moment path concentration), C144 (window EXTREME-TIMING), C143 (three-epoch
drift term structure), C142 (return sign-magnitude asymmetry), C141 (two-epoch
trend-shift), C140 (within-window |d|/|d|^2 autocorrelation + top-~10% move
concentration), C139 (aggregate directional choppiness), C138 (path efficiency),
C134/C135/C136/C137 (path-concentration shares of |d|^k), C133 (window-LEVEL
distribution shape), C132 (range-normalized return), C131 (window-LEVEL point
structure), C122 (close-LOG-price LEVEL moments), C130 (return sign-streak),
C128 (return rank autocorrelation), C129 (cross-asset correlation of returns),
C127 (cardinal return autocorrelation), C126 (linear-trend detrended LEVEL
residual autocorrelation), C125/C124 (level rank/level autocorrelation), C123
(close-price quantile-ratio extremity), C121 (close-log-price DRIFT T-STATISTIC),
C120 (trailing peak-drawdown/drawdown-from-peak — tied to the CURRENT close,
not internal longest streaks), and all prior/legacy lineages including
legacy_c156 (spot OHLCV average-trade-size / volume microstructure shock MR,
different panel/frequency/statistic).  Price-only close-only from perp_close
(no OHLC, no volume, no beta/residual/session).
"""
from __future__ import annotations

import heapq
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# ---- pre-registered grid ------------------------------------------------
MEASURES = ("close_window_max_drawdown_streak_L",
            "close_window_max_drawup_streak_L",
            "close_window_time_under_water_L",
            "close_window_time_over_water_L")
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
          "window_drawdown_drawup_duration_mean_reversion")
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


# ------------------------------------------- close-price window DD/DU duration
def _window_duration_measures_row(row: np.ndarray, L: int):
    """Per-asset-row exact four window DD/DU duration measures.

    Returns (streak_dd, streak_du, under_water, over_water), each length n with
    NaN for t<L-1 and finite for t>=L-1.  O(n log n).
    """
    row = np.asarray(row, dtype=np.float64)
    n = int(row.shape[0])
    streak_dd = np.full(n, np.nan, dtype=float)
    streak_du = np.full(n, np.nan, dtype=float)
    under = np.full(n, np.nan, dtype=float)
    over = np.full(n, np.nan, dtype=float)
    if n < L:
        return streak_dd, streak_du, under, over

    nxt_ge = _next_ge(row)
    nxt_le = _next_le(row)
    prev_gt = _prev_gt(row)
    prev_lt = _prev_lt(row)

    close_ge: list[list[int]] = [[] for _ in range(n + 1)]
    close_le: list[list[int]] = [[] for _ in range(n + 1)]
    for a in range(n):
        close_ge[int(nxt_ge[a])].append(a)
        close_le[int(nxt_le[a])].append(a)

    open_under: list[tuple[int, int]] = []   # min-heap by a: (a, nxt_ge)
    open_over: list[tuple[int, int]] = []
    closed_under: list[tuple[int, int, int]] = []  # max-heap by value: (-val, a, nxt)
    closed_over: list[tuple[int, int, int]] = []

    for t in range(n):
        s = t - L + 1
        heapq.heappush(open_under, (t, int(nxt_ge[t])))
        heapq.heappush(open_over, (t, int(nxt_le[t])))
        for a in close_ge[t]:
            heapq.heappush(closed_under, (-(t - a - 1), a, t))
        for a in close_le[t]:
            heapq.heappush(closed_over, (-(t - a - 1), a, t))

        while open_under and (open_under[0][1] <= t or open_under[0][0] < s):
            heapq.heappop(open_under)
        while open_over and (open_over[0][1] <= t or open_over[0][0] < s):
            heapq.heappop(open_over)
        while closed_under and closed_under[0][1] < s:
            heapq.heappop(closed_under)
        while closed_over and closed_over[0][1] < s:
            heapq.heappop(closed_over)

        if t >= L - 1:
            best_dd = 0
            if closed_under:
                best_dd = max(best_dd, -closed_under[0][0])
            if open_under:
                best_dd = max(best_dd, t - open_under[0][0])
            best_du = 0
            if closed_over:
                best_du = max(best_du, -closed_over[0][0])
            if open_over:
                best_du = max(best_du, t - open_over[0][0])

            streak_dd[t] = best_dd / float(L)
            streak_du[t] = best_du / float(L)

    # under/over water counts via difference arrays over t
    du = np.zeros(n + 2, dtype=float)
    do = np.zeros(n + 2, dtype=float)
    for a in range(n):
        pg = int(prev_gt[a])
        if pg >= 0:
            end = min(a + L - 1, pg + L - 1, n - 1)
            if end >= a:
                du[a] += 1.0
                du[end + 1] -= 1.0
        pl = int(prev_lt[a])
        if pl >= 0:
            end = min(a + L - 1, pl + L - 1, n - 1)
            if end >= a:
                do[a] += 1.0
                do[end + 1] -= 1.0
    under_counts = np.cumsum(du)[:n]
    over_counts = np.cumsum(do)[:n]

    for t in range(L - 1, n):
        under[t] = under_counts[t] / float(L)
        over[t] = over_counts[t] / float(L)
    return streak_dd, streak_du, under, over


def compute_c156_drawdown_duration_measures(
        log_prices: np.ndarray, L: int) -> dict[str, np.ndarray]:
    """
    Compute the four C156 window drawdown/drawup duration and time-in-extent
    measures.

    log_prices: (n_assets, n_bars) log(close).  For each asset i and bar t>=L-1,
    let p_i[t]=log(close_i[t]) and take the causal trailing window of L prices
    [t-L+1,t]; running_max/running_min are computed within the window.  Four
    scale-free close-only close-price WINDOW DRAWDOWN / DRAWUP DURATION /
    TIME-IN-EXTENT measures:

      close_window_max_drawdown_streak_L = longest run of consecutive bars j in
          the window with p[j] < running_max[j], / L, in [0,1]
      close_window_max_drawup_streak_L   = longest run of consecutive bars j in
          the window with p[j] > running_min[j], / L, in [0,1]
      close_window_time_under_water_L    = fraction of window bars with
          p[j] < running_max[j], in [0,1]
      close_window_time_over_water_L     = fraction of window bars with
          p[j] > running_min[j], in [0,1]

    Degenerate constant window -> 0.0 for all four.  NaN for t<L-1; finite for
    t>=L-1; no interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
    """
    p = np.asarray(log_prices, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_c156_drawdown_duration_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 2:
        raise ValueError("window lookback must be >= 2")
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    for i in range(n_assets):
        dd, du, under, over = _window_duration_measures_row(p[i], L)
        out["close_window_max_drawdown_streak_L"][i] = dd
        out["close_window_max_drawup_streak_L"][i] = du
        out["close_window_time_under_water_L"][i] = under
        out["close_window_time_over_water_L"][i] = over
    return out