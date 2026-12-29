#!/usr/bin/env python3
"""
Core computation module for C156: price_only_close_only_cross_sectional_close_price_window_leverage_asymmetry_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW LEVERAGE / SIGN-MAGNITUDE CROSS-MOMENT
measures of how the SIGN of a return relates to the MAGNITUDE of the following return within a
causal trailing window of L returns r_i[t-L+1..t] (t>=L-1, r_i[0]=0, r_i[j]=p_i[j]-p_i[j-1],
p_i=log(close_i)).  These are sign->magnitude cross statistics with a one-bar lag, NOT the
contemporaneous sign-magnitude mean difference (C142), NOT the magnitude autocorrelation (C140),
NOT the sign streak/run length (C130/C139), NOT the sign-transition matrix/entropy (C154), and
NOT any path-concentration, level-moment, distribution-tail, epoch-shift, drawdown-extent,
oscillation, trend-strength, or acceleration statistic:

  vol_after_down_L      = mean_{j in window, r[j-1]<0} |r[j]|     (volatility after down moves)
  vol_after_up_L        = mean_{j in window, r[j-1]>0} |r[j]|     (volatility after up moves)
  leverage_gap_L        = vol_after_down_L - vol_after_up_L       (signed, in [-inf,+inf])
  down_vol_share_L      = sum_{j: r[j-1]<0}|r[j]| / (sum_j |r[j]| + eps)  (share of |r| after downs)

eps=1e-12; degenerate window (no down/up lagged moves, or total |r|==0) -> 0.0 for the affected
measure; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => recent down moves are followed by larger moves (leverage/panic extension)
or volatility is concentrated after down moves => recent downside overextension => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral). For leverage_gap_L (signed) higher
positive => down-then-vol dominant => SHORT; higher negative => up-then-vol dominant => LONG;
consistent with top-tercile-short/bottom-tercile-long. Unsigned measures higher => more
leverage/vol-concentration => fade.

GENUINELY DISTINCT from C155 (window abs-return TREND STRENGTH: OLS of |d| on time), C154
(window SIGN-TRANSITION matrix/entropy), C153 (|r| magnitude INEQUALITY: Gini/quantile/skew),
C152 (two-epoch DISTRIBUTION-SHIFT of signed d), C151 (price ACCELERATION/CURVATURE/JERK:
price second differences), C150 (single OLS trend fit over whole window), C149 (signed
semimoment ASYMMETRY: pos/neg conditional FIRST/SECOND moments of window returns, same-bar),
C148 (single-window return-distribution TAIL: skew/excess-kurt/downside-semivare-share/tail-ratio),
C147 (window mean-crossing/OSCILLATION), C146 (window drawdown/drawup EXTENT), C145 (signed
third-moment PATH CONCENTRATION d*|d|^2 share), C144 (window EXTREME-TIMING), C143 (three-epoch
drift TERM STRUCTURE), C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window SAME-BAR
downside vs upside absolute MEAN return difference -- C156 is LAGGED sign->|r|, not same-bar),
C141 (TWO-EPOCH TREND-SHIFT), C140 (within-window |d|/|d|^2 AUTOCORRELATION plus top-~10%
concentration -- magnitude-magnitude, not sign->magnitude), C139 (aggregate DIRECTIONAL
CHOPPINESS), C138 (PATH-EFFICIENCY), C134/C135/C136/C137 (path-concentration shares of |d|^k),
C133 (close-price window-LEVEL distribution shape), C132 (range-normalized return), C131
(window-LEVEL point structure), C122 (close-LOG-price LEVEL moments), C130 (return SIGN-STREAK
run length), C128 (return RANK autocorrelation), C129 (cross-asset Pearson correlation of
returns), C127 (cardinal return autocorrelation), C126 (linear-trend detrended LEVEL residual
autocorrelation), C125/C124 (close-price LEVEL rank/level autocorrelation), C123 (close-price
quantile-ratio extremity), C121 (close-log-price DRIFT T-STATISTIC), C120 (trailing peak-drawdown),
and all prior/legacy lineages INCLUDING legacy_c152 (spot OHLCV order-flow imbalance shock MR)
and legacy_c153_volume_autocorr (spot OHLCV volume serial-correlation). No OHLC/open/high/low/
volume/funding input; price-only close-only from perp_close.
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
MEASURES = ("vol_after_down_L", "vol_after_up_L",
            "leverage_gap_L", "down_vol_share_L")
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
          "window_leverage_asymmetry_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1 (window of L returns)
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


# -------------------------------------- close-price window leverage asymmetry
def _causal_window_sum(x: np.ndarray, L: int) -> np.ndarray:
    """out[t] = sum(x[t-L+1 .. t]) for t >= L-1, else NaN.  Causal, O(n)."""
    n_assets, n_bars = x.shape
    out = np.full((n_assets, n_bars), np.nan, dtype=float)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(x, axis=1)], axis=1)
    t_idx = np.arange(L - 1, n_bars)
    out[:, t_idx] = cs[:, t_idx + 1] - cs[:, t_idx - L + 1]
    return out


def compute_leverage_measures(
        log_prices: np.ndarray, L: int) -> dict[str, np.ndarray]:
    """
    Compute the four C156 window leverage/sign-magnitude cross-moment measures.

    log_prices: (n_assets, n_bars) log(close).  For each asset i and bar t>=L-1,
    let r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0) and take the causal trailing window of
    L returns r_i[t-L+1..t].  Four scale-free close-only close-price WINDOW
    LEVERAGE / SIGN-MAGNITUDE CROSS-MOMENT measures (lagged sign -> magnitude):

      vol_after_down_L      = mean(|r[j]| : r[j-1] < 0, j in window)
      vol_after_up_L        = mean(|r[j]| : r[j-1] > 0, j in window)
      leverage_gap_L        = vol_after_down_L - vol_after_up_L
      down_vol_share_L      = sum_{j: r[j-1]<0}|r[j]| / (sum_j |r[j]| + eps)

    Degenerate window (no qualifying lagged down/up moves, or total |r|==0)
    -> 0.0 for the affected measure.  NaN for t<L-1; finite for t>=L-1;
    no interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
    """
    p = np.asarray(log_prices, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_leverage_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 3:
        raise ValueError("window lookback must be >= 3")
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    r = np.diff(p, axis=1)
    r = np.concatenate([np.zeros((n_assets, 1)), r], axis=1)
    abs_r = np.abs(r)
    prev_r = np.concatenate([np.zeros((n_assets, 1)), r[:, :-1]], axis=1)
    down_mask = prev_r < 0
    up_mask = prev_r > 0
    num_down = abs_r * down_mask
    num_up = abs_r * up_mask
    cnt_down = down_mask.astype(np.float64)
    cnt_up = up_mask.astype(np.float64)
    for i in range(n_assets):
        w_num_down = _causal_window_sum(num_down[i][None, :], L)[0]
        w_num_up = _causal_window_sum(num_up[i][None, :], L)[0]
        w_cnt_down = _causal_window_sum(cnt_down[i][None, :], L)[0]
        w_cnt_up = _causal_window_sum(cnt_up[i][None, :], L)[0]
        w_abs = _causal_window_sum(abs_r[i][None, :], L)[0]
        vad = np.where(w_cnt_down > 0, w_num_down / np.maximum(w_cnt_down, 1.0), 0.0)
        vau = np.where(w_cnt_up > 0, w_num_up / np.maximum(w_cnt_up, 1.0), 0.0)
        lgap = vad - vau
        dvs = np.where(w_abs > 0, w_num_down / (w_abs + XS_EPS), 0.0)
        out["vol_after_down_L"][i] = vad
        out["vol_after_up_L"][i] = vau
        out["leverage_gap_L"][i] = lgap
        out["down_vol_share_L"][i] = dvs
    return out
