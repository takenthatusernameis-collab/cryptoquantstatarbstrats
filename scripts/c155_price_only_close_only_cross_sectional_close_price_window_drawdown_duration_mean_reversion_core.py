#!/usr/bin/env python3
"""
Core computation module for C155: price_only_close_only_cross_sectional_close_price_window_drawdown_duration_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW DRAWDOWN DURATION measures of time spent in
drawdown within a causal trailing window of prices [t-L+1,t] (t>=L-1).  Let running_max[j]=max(p[t-L+1..j])
and in_drawdown[j]=(p[j]<running_max[j]) (strictly below the running window peak).  A drawdown spell is a
maximal consecutive run of in_drawdown=True bars.  No depth/extent (that is C146), no extreme timing
(that is C144), no magnitude inequality (that is C153), no sign transition (that is C154):

  drawdown_spell_current_L = length of the drawdown spell containing bar t (if in_drawdown[t]) else 0, / L
  drawdown_time_share_L    = count(j in window: in_drawdown[j]) / L            (fraction of window in drawdown)
  drawdown_spell_count_L   = number of drawdown spells in window / max(1, count of window peak bars)
  drawdown_spell_max_L     = max drawdown spell length within window           / L

  eps not required; degenerate constant window -> 0.0 for all four; NaN for t<L-1; finite for
  t>=L-1; no interior/gap NaN.

GENUINELY DISTINCT from C154 (close-price WINDOW SIGN-TRANSITION: conditional 2x2 sign-transition
counts/probabilities/entropy of signed first differences), C153 (whole-window |r| magnitude INEQUALITY:
Gini/q90-median/q75-q25/skew of |r|), C152 (two-epoch distribution-shift of signed d), C151 (price
acceleration/curvature/jerk: price second differences), C150 (single OLS trend fit over whole window),
C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), C148
(signed return-distribution tail moments/semivariance/tail ratio), C147 (window mean-crossing/oscillation
structure), C146 (window drawdown/drawup EXTENT/DEPTH: max/avg peak-to-trough and trough-to-peak
excursion — C155 measures DURATION/time-in-drawdown and spell lengths, not depth), C145 (signed
third-moment PATH CONCENTRATION d*|d|^2 share), C144 (window EXTREME-TIMING: when the max/min occurred),
C143 (three-epoch drift term structure), C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window
downside vs upside absolute MEAN return difference), C141 (TWO-EPOCH TREND-SHIFT), C140 (within-window
|d|/|d|^2 AUTOCORRELATION plus top-~10% move concentration), C139 (aggregate DIRECTIONAL CHOPPINESS),
C138 (PATH-EFFICIENCY), C134/C135/C136/C137 (path-concentration shares of |d|^k), C133 (close-price
window-LEVEL DISTRIBUTION SHAPE), C132 (single close-to-close RETURN normalized by trailing close-price
RANGE), C131 (close-price WINDOW-LEVEL point structure), C122 (close-LOG-price LEVEL moments),
C130 (close-price RETURN SIGN-STREAK run length), C128 (return RANK autocorrelation),
C129 (cross-asset Pearson correlation of returns), C127 (cardinal return autocorrelation),
C126 (linear-trend detrended LEVEL residual autocorrelation), C125/C124 (close-price LEVEL rank/level
autocorrelation), C123 (close-price quantile-ratio extremity), C121 (close-log-price DRIFT T-STATISTIC),
C120 (trailing peak-drawdown/drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/
C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69, legacy_c131 (spot
OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close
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
MEASURES = ("drawdown_spell_current_L", "drawdown_time_share_L",
            "drawdown_spell_count_L", "drawdown_spell_max_L")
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
PLACEBO_SEED = 20261778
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
          "window_drawdown_duration_mean_reversion")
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


def _spell_max_sliding(in_dd: np.ndarray, run_start_pos: np.ndarray,
                       spell_end: np.ndarray, L: int,
                       n_bars: int) -> np.ndarray:
    """Max drawdown-spell length within each causal window [t-L+1, t] (t>=L-1).

    A drawdown spell is a maximal consecutive run of in_drawdown bars.  For each
    window the value is max over spells of (min(e, t) - max(s, t-L+1) + 1), i.e.
    the longest spell (or spell fragment) intersecting the window, divided by L.
    NaN for t < L-1; finite (>= 0) for t >= L-1.

    Computed in O(n log n) via an event sweep over window start ww = t-L+1 with
    two lazy-deletion heaps: a min-heap of spell starts for "linear" spells
    (spell ongoing past the window end, value = ww + L - s) and a max-heap of
    spell full lengths for "const" spells (spell fully inside the window,
    value = e + 1 - s), plus an O(1) "ongoing-from-before" term for the spell
    containing ww when it started before the window.
    """
    out = np.full(n_bars, np.nan, dtype=float)
    ww_max = n_bars - L
    if ww_max < 0:
        return out
    n_valid = ww_max + 1  # ww in [0, ww_max]; tt = ww + L - 1 in [L-1, n_bars-1]
    run_start = in_dd & (~np.concatenate(([False], in_dd[:-1])))
    spell_starts = np.flatnonzero(run_start)
    if spell_starts.size == 0:
        out[L - 1:] = 0.0
        return out
    spell_ends = spell_end[spell_starts]
    n_spells = int(spell_starts.size)
    events: list[tuple[int, int, str]] = []
    for sid in range(n_spells):
        s = int(spell_starts[sid])
        e = int(spell_ends[sid])
        ww_lo = max(0, s - L + 1)
        ww_hi = min(s, ww_max)
        if ww_lo > ww_hi:
            continue
        lin_hi = min(ww_hi, e - L + 1)
        con_lo = max(ww_lo, e - L + 2)
        linear_nonempty = lin_hi >= ww_lo
        const_nonempty = con_lo <= ww_hi
        if linear_nonempty:
            events.append((ww_lo, sid, "add_linear"))
            if const_nonempty:
                events.append((lin_hi + 1, sid, "to_const"))
            events.append((ww_hi + 1, sid, "remove"))
        elif const_nonempty:
            events.append((ww_lo, sid, "add_const"))
            events.append((ww_hi + 1, sid, "remove"))
    events.sort(key=lambda ev: ev[0])
    linear_heap: list[tuple[int, int]] = []   # (s, sid), min-heap by s
    const_heap: list[tuple[float, int]] = []  # (-(e+1-s), sid), max-heap by value
    state: list[str | None] = [None] * n_spells
    ev_idx = 0
    n_events = len(events)
    Lf = float(L)
    Lm1 = L - 1
    for ww in range(n_valid):
        tt = ww + Lm1
        while ev_idx < n_events and events[ev_idx][0] == ww:
            _w, sid, action = events[ev_idx]
            if action == "add_linear":
                state[sid] = "linear"
                heapq.heappush(linear_heap, (int(spell_starts[sid]), sid))
            elif action == "add_const":
                state[sid] = "const"
                heapq.heappush(
                    const_heap,
                    (-(float(spell_ends[sid]) + 1.0 - float(spell_starts[sid])), sid),
                )
            elif action == "to_const":
                state[sid] = "const"
                heapq.heappush(
                    const_heap,
                    (-(float(spell_ends[sid]) + 1.0 - float(spell_starts[sid])), sid),
                )
            elif action == "remove":
                state[sid] = "removed"
            ev_idx += 1
        while linear_heap and state[linear_heap[0][1]] != "linear":
            heapq.heappop(linear_heap)
        while const_heap and state[const_heap[0][1]] != "const":
            heapq.heappop(const_heap)
        case_A_linear = float("-inf")
        if linear_heap:
            case_A_linear = float(ww) + Lf - float(linear_heap[0][0])
        case_A_const = float("-inf")
        if const_heap:
            case_A_const = -const_heap[0][0]
        case_A = max(case_A_linear, case_A_const, 0.0)
        if in_dd[ww] and run_start_pos[ww] < ww:
            e = int(spell_end[ww])
            case_B = float(min(e, tt) - ww + 1)
        else:
            case_B = 0.0
        out[tt] = max(case_A, case_B) / Lf
    return out


# ------------------------------------- close-price window drawdown duration
def compute_drawdown_duration_measures(
        log_prices: np.ndarray, L: int) -> dict[str, np.ndarray]:
    """
    Compute the four C155 window drawdown-duration measures for all assets and bars.

    log_prices: (n_assets, n_bars) log(close).  For each asset i and bar t>=L-1,
    let p_i[t]=log(close_i[t]) and running_max[j]=max(p_i[t-L+1..j]) for j in
    [t-L+1,t], in_drawdown[j]=(p_i[j]<running_max[j]).  A drawdown spell is a
    maximal consecutive run of in_drawdown=True bars within the window.  Four
    scale-free close-only close-price WINDOW DRAWDOWN DURATION measures:

      drawdown_spell_current_L = length of the drawdown spell containing bar t
          (if in_drawdown[t]) else 0, divided by L
      drawdown_time_share_L    = count(j in window: in_drawdown[j]) / L
      drawdown_spell_count_L   = number of drawdown spells in the window /
          max(1, count of window peak bars p[j]==running_max[j])
      drawdown_spell_max_L     = max drawdown spell length within the window / L

    Degenerate constant window -> 0.0 for all four (every bar at running peak,
    so in_drawdown is all False).  NaN for t<L-1; finite for t>=L-1; no
    interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
    """
    p = np.asarray(log_prices, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_drawdown_duration_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 3:
        raise ValueError("window lookback must be >= 3")
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    all_idx = np.arange(n_bars)
    for i in range(n_assets):
        row = p[i]
        # running window peak: max(p[j-L+1..j]); for j>=L-1 full window.
        run_max = pd.Series(row).rolling(window=L, min_periods=1).max().to_numpy()
        in_dd = row < run_max
        at_peak = row == run_max
        # drawdown spell structure
        run_start = in_dd & (~np.concatenate(([False], in_dd[:-1])))
        run_start_pos = np.maximum.accumulate(np.where(run_start, all_idx, -1))
        run_end_len = np.where(in_dd,
                               (all_idx + 1) - run_start_pos, 0.0)
        # spell_end[j] = end index of the drawdown spell containing j (-1 if not in dd)
        run_end = in_dd & (~np.concatenate((in_dd[1:], [False])))
        spell_end = np.full(n_bars, -1, dtype=np.int64)
        in_dd_idx = np.flatnonzero(in_dd)
        if in_dd_idx.size:
            run_starts = np.flatnonzero(run_start)
            run_ends = np.flatnonzero(run_end)
            k = np.searchsorted(run_starts, in_dd_idx, side="right") - 1
            spell_end[in_dd_idx] = run_ends[k]
        # prefix sums (length n_bars+1)
        in_dd_c = np.concatenate(([0.0], np.cumsum(in_dd.astype(float))))
        run_start_c = np.concatenate(([0.0], np.cumsum(run_start.astype(float))))
        at_peak_c = np.concatenate(([0.0], np.cumsum(at_peak.astype(float))))
        t_idx = np.arange(L - 1, n_bars)
        w_idx = t_idx - (L - 1)
        # drawdown_time_share_L
        time_share = (in_dd_c[t_idx + 1] - in_dd_c[w_idx]) / float(L)
        # drawdown_spell_count_L: starts in window + ongoing spell at window start
        rs = run_start_c[t_idx + 1] - run_start_c[w_idx]
        ongoing = in_dd[w_idx] & (~run_start[w_idx])
        spell_count = (rs + ongoing.astype(float)) / np.maximum(
            at_peak_c[t_idx + 1] - at_peak_c[w_idx], 1.0)
        # drawdown_spell_current_L
        re_t = run_end_len[t_idx]
        spell_current = np.where(in_dd[t_idx],
                                 np.minimum(re_t, float(L)) / float(L), 0.0)
        # drawdown_spell_max_L via O(n log n) event sweep + two heaps
        spell_max = _spell_max_sliding(in_dd, run_start_pos, spell_end, L,
                                       n_bars)
        out["drawdown_spell_current_L"][i, t_idx] = spell_current
        out["drawdown_time_share_L"][i, t_idx] = time_share
        out["drawdown_spell_count_L"][i, t_idx] = spell_count
        out["drawdown_spell_max_L"][i, t_idx] = spell_max[t_idx]
    return out
