#!/usr/bin/env python3
"""
Core computation module for C152: price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion.

Per-asset, per-bar, four close-only close-price WINDOW EPOCH DISTRIBUTION-SHIFT measures derived only
from first differences of log prices within a causal trailing window of L prices [t-L+1,t], split into
an OLD half and a RECENT half of (L/2)-1 differences each. No |d|^k path-concentration shares, no
range normalization, no levels-as-levels beyond log price, no first-difference autocorrelation —
these measure how the return-distribution SHIFT (std / skew / excess-kurtosis / downside-share)
between the older and recent epochs evolves within the window.
GENUINELY DISTINCT from C150 (close-price WINDOW TREND-STRENGTH: single OLS line fit slope/tstat/r2/
resid_std over the whole window — a perfectly linear trend has high C150 slope fit but zero C151
acceleration), C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window
returns), C148 (window return-distribution tail: skew/excess-kurt/downside-semivariance-share/
tail-ratio), C147 (window mean-crossing/oscillation structure), C146 (window drawdown/drawup EXTENT),
C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), C144 (window EXTREME-TIMING), C143
(three-epoch drift term structure), C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY), C141
(TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), C140 (within-window RETURN
MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move
concentration — C140 autocorrelates first-difference magnitudes; C151 uses price second differences /
acceleration), C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign
fraction / net drift — sign of first differences, not second differences), C138 (PATH-EFFICIENCY
net-displacement-over-gross-path straightness), C134/C135/C136/C137 (path-concentration shares of
|d|^k — unsigned first-difference magnitude shares, not price acceleration), C133 (close-price
window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), C132 (single close-to-
close RETURN normalized by trailing close-price RANGE), C131 (close-price WINDOW-LEVEL point structure:
pct pos / rec high / time above mean / range position), C126 (linear-trend detrended LEVEL residual
autocorrelation), C121 (close-log-price DRIFT T-STATISTIC), C122 (close-LOG-price LEVEL moments),
C130 (close-price RETURN SIGN-STREAK run length), C128 (return RANK autocorrelation), C129 (cross-asset
Pearson correlation of returns), C127 (cardinal return autocorrelation), C125/C124 (close-price LEVEL
rank/level autocorrelation), C123 (close-price quantile-ratio extremity), C120 (trailing peak-drawdown/
drawdown-from-peak), C119..C93-C97/C137, entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69,
legacy_c131 drawdown-from-peak, legacy_c137 (spot OHLCV intraday price-acceleration second-difference
shock MR, WF 720/168/168 — different panel/frequency and legacy OHLCV; C151 is close-only perp log-
price acceleration), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no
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
MEASURES = ("epoch_std_shift_L", "epoch_skew_shift_L",
            "epoch_kurt_shift_L", "epoch_downside_shift_L")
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
PLACEBO_SEED = 20261775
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
          "window_epoch_distribution_shift_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1 (window of L prices)
PCT_CHUNK = 512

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


# ----------------------------------------- close-price window epoch distribution-shift measures
def compute_epoch_distribution_shift_measures(log_prices: np.ndarray, L: int
                                              ) -> dict[str, np.ndarray]:
    """
    Compute the four C152 two-epoch distribution-SHIFT measures for all assets and bars.

    For each asset i and bar t>=L-1, let p_i[j]=log(close_i[j]) for j in
    [t-L+1,t] (a causal trailing window of L prices).  The window's first
    differences are d_i[j]=p_i[j]-p_i[j-1] for j in [t-L+2,t] (L-1 values).
    Split the window into two equal epochs: OLD = prices [t-L+1, t-L/2]
    (internal differences d[t-L+2 .. t-L/2]) and RECENT = prices [t-L/2+1, t]
    (internal differences d[t-L/2+2 .. t]); each epoch holds (L/2)-1
    differences (all lookbacks {60,120,240,480,960,1920} are even).  Four
    scale-free close-only close-price WINDOW EPOCH DISTRIBUTION-SHIFT measures
    (signed recent-minus-older differences of the return-distribution shape
    within each epoch):

      epoch_std_shift_L        = std(d over RECENT epoch) - std(d over OLD epoch)
      epoch_skew_shift_L       = skew(d over RECENT epoch) - skew(d over OLD epoch)
      epoch_kurt_shift_L       = excess_kurt(d over RECENT epoch) - excess_kurt(d over OLD epoch)
      epoch_downside_shift_L   = downside_share(d over RECENT epoch)
                               - downside_share(d over OLD epoch)

    where downside_share = sum_{j in epoch}(d[j]<0 ? d[j]^2 : 0) /
    (sum_{j in epoch} d[j]^2 + eps) in [0,1]; skew is the adjusted
    Fisher-Pearson skewness and excess_kurt is the Fisher (normal=0) excess
    kurtosis of the epoch's first differences; eps=1e-12.

    Degenerate epoch (fewer than 2 differences, std==0, or n<3/4 for skew/kurt)
    -> 0.0 for that epoch's affected statistic before differencing; a zero total
    squared-difference epoch has downside_share 0.0 and std 0.0.  NaN for
    t<L-1; finite for t>=L-1; no interior/gap NaN.

    Returns
    -------
    dict[str, np.ndarray]
        Keys are the four measure names; each value is shape (n_assets, n_bars),
        float64, with NaN for t < L-1 and finite for t >= L-1.
        epoch_std_shift_L        = std_recent - std_old
        epoch_skew_shift_L       = skew_recent - skew_old
        epoch_kurt_shift_L       = excess_kurt_recent - excess_kurt_old
        epoch_downside_shift_L   = downside_share_recent - downside_share_old
    """
    p = np.asarray(log_prices, dtype=np.float64)
    n_assets, n_bars = p.shape
    out: dict[str, np.ndarray] = {m: np.full((n_assets, n_bars), np.nan)
                                  for m in MEASURES}
    if n_bars < L:
        return out
    if L < 4 or L % 2 != 0:
        raise ValueError("window lookback must be even and >= 4")

    half = L // 2
    n_diff_half = half - 1  # differences per epoch (>= 1 for L>=4)
    n = float(n_diff_half)

    # first differences d[j] = p[j]-p[j-1], d[0]=0
    d = np.empty_like(p)
    d[:, 0] = 0.0
    d[:, 1:] = p[:, 1:] - p[:, :-1]
    d2 = d * d
    d3 = d2 * d
    d4 = d2 * d2
    cd2neg = np.where(d < 0.0, d2, 0.0)

    # 1-indexed cumulative sums (cs[:, k] = sum of column 0..k-1)
    zero = np.zeros((n_assets, 1))
    c1 = np.concatenate([zero, np.cumsum(d, axis=1)], axis=1)
    c2 = np.concatenate([zero, np.cumsum(d2, axis=1)], axis=1)
    c3 = np.concatenate([zero, np.cumsum(d3, axis=1)], axis=1)
    c4 = np.concatenate([zero, np.cumsum(d4, axis=1)], axis=1)
    cd = np.concatenate([zero, np.cumsum(cd2neg, axis=1)], axis=1)

    # valid bars t in [L-1, n_bars)
    t_idx = np.arange(L - 1, n_bars, dtype=np.int64)
    # OLD epoch differences d[t-L+2 .. t-L/2] inclusive
    o1 = t_idx - L + 2
    o2 = t_idx - half
    # RECENT epoch differences d[t-L/2+2 .. t] inclusive
    r1 = t_idx - half + 2
    r2 = t_idx

    S1o = c1[:, o2 + 1] - c1[:, o1]
    S2o = c2[:, o2 + 1] - c2[:, o1]
    S3o = c3[:, o2 + 1] - c3[:, o1]
    S4o = c4[:, o2 + 1] - c4[:, o1]
    SDo = cd[:, o2 + 1] - cd[:, o1]

    S1r = c1[:, r2 + 1] - c1[:, r1]
    S2r = c2[:, r2 + 1] - c2[:, r1]
    S3r = c3[:, r2 + 1] - c3[:, r1]
    S4r = c4[:, r2 + 1] - c4[:, r1]
    SDr = cd[:, r2 + 1] - cd[:, r1]

    def _epoch_moments(S1, S2, S3, S4, SD):
        mean = S1 / n
        m2 = S2 / n - mean * mean
        m3 = S3 / n - 3.0 * mean * (S2 / n) + 2.0 * mean ** 3
        m4 = (S4 / n - 4.0 * mean * (S3 / n) + 6.0 * mean * mean * (S2 / n)
              - 3.0 * mean ** 4)
        std = np.sqrt(np.maximum(m2, 0.0))
        skew = np.where((std > 0.0) & (n >= 3.0),
                        np.sqrt(n * (n - 1.0)) / (n - 2.0) * m3
                        / np.power(m2, 1.5), 0.0)
        kurt = np.where((std > 0.0) & (n >= 4.0),
                        m4 / np.maximum(m2, XS_EPS) ** 2 - 3.0, 0.0)
        down = np.where(S2 > 0.0, SD / (S2 + XS_EPS), 0.0)
        return std, skew, kurt, down

    std_o, skew_o, kurt_o, down_o = _epoch_moments(S1o, S2o, S3o, S4o, SDo)
    std_r, skew_r, kurt_r, down_r = _epoch_moments(S1r, S2r, S3r, S4r, SDr)

    out["epoch_std_shift_L"][:, t_idx] = std_r - std_o
    out["epoch_skew_shift_L"][:, t_idx] = skew_r - skew_o
    out["epoch_kurt_shift_L"][:, t_idx] = kurt_r - kurt_o
    out["epoch_downside_shift_L"][:, t_idx] = down_r - down_o
    return out
