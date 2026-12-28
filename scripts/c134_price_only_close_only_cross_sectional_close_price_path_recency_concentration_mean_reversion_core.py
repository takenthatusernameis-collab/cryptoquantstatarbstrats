#!/usr/bin/env python3
"""
C134 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE PATH-RECENCY /
VARIATION-CONCENTRATION MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C134 and
not any legacy lineage).  C134 is GENUINELY DISTINCT from:
  C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew/excess
        kurtosis/Bowley/tail ratio of the level),
  C132 (single close-to-close RETURN normalized by trailing close-price RANGE --
        range-normalized return extremity; C134 measures shares of trailing
        absolute log-return variation concentrated in recent sub-windows),
  C131 (close-price WINDOW-LEVEL POINT structure: percentile position / record
        high count / time above mean / range position -- C134 measures
        PATH-RECENCY / VARIATION-CONCENTRATION, not window-LEVEL point structure),
  C122 (close-LOG-price LEVEL iqr/cv/skew/kurt -- C134 uses trailing absolute
        log-return variation shares, not level moments),
  C130 (close-price RETURN SIGN-STREAK mean reversion), C128 (return RANK
  autocorrelation), C129 (cross-asset Pearson correlation of returns),
  C127 (cardinal return autocorrelation), C126 (linear-trend detrended LEVEL
  residual autocorrelation), C125 (close-price LEVEL rank autocorrelation),
  C124 (close-price LEVEL autocorrelation), C123 (close-price quantile-ratio
  extremity), C121 (close-log-price DRIFT T-STATISTIC), C120 (trailing
  peak-drawdown / drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/
  C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/C90-C94,
  fractal/Hurst/DFA C59-C69, and all legacy lineages INCLUDING legacy_c131
  drawdown-from-peak (spot OHLCV WF 720/168/168, campaign290 10x26208 -- C134
  uses the price-only close-only campaign70 10x315648 perp_close/log_price
  panel and a close-price PATH-RECENCY / VARIATION-CONCENTRATION statistic).
  Price-only close-only from perp_close (no OHLC, no volume, no beta/
  residual/session). real_data_only=true; fabricated_data=false.

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]) LOG price;
  d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of log prices
  [t-L+1,t], so the window's first differences are d_i[j] for j in
  [t-L+2,t]; four close-only close-price PATH-RECENCY / VARIATION-
  CONCENTRATION measures (scale-free shares of total absolute first-difference
  variation in the window; no range normalization, no levels, no moments, no
  autocorrelation)):
    path_recency_quarter_L = sum_{j=t-L/4+1..t}|d_i[j]| /
                              (sum_{j=t-L+2..t}|d_i[j]| + eps)
    path_recency_third_L   = sum_{j=t-L/3+1..t}|d_i[j]| /
                              (sum_{j=t-L+2..t}|d_i[j]| + eps)
    path_recency_half_L    = sum_{j=t-L/2+1..t}|d_i[j]| /
                              (sum_{j=t-L+2..t}|d_i[j]| + eps)
    path_max_quarter_L     = max_{q=1..4} sum_{j in quarter q}|d_i[j]| /
                              (sum_{j=t-L+2..t}|d_i[j]| + eps)
  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are),
  the quarter/third/half sub-windows are the most recent contiguous blocks of
  the window (L/4, L/3, L/2 differences), the four quarters partition
  [t-L+2,t] (first quarter L/4-1 differences, others L/4), eps=1e-12, and a
  zero-total-variation window yields 0.0 for all four (no interior/gap NaN;
  NaN for t<L-1 as the window needs L prices).
  Four measures: path_recency_quarter, path_recency_third, path_recency_half,
  path_max_quarter.
  Higher measure => recent absolute log-price variation is concentrated in a
  short recent sub-window relative to the asset's own trailing path => recent
  overextension/intensification => fade extremity (SHORT top tercile / LONG
  bottom tercile, dollar-neutral).
  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top
  FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of
  D over ZLB=2016 bars; NaN-score bars flat.
  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
  gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
  (flip), 0 otherwise.
  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
  per-asset iid permutation of finite p (seed 20261758, per-asset offsets),
  preserving price marginal/NaN pattern and destroying serial/level/trend/path
  structure; recompute all first differences and all four measures from the
  permuted log-price path.
  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg
  dollar-neutral perp PnL, costs on turnover (taker=fee+slip;
  maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):
  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
  rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,
  0.0002} x 2 cost variants {taker,maker_blend} = 2592.
  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0;
  eps 1e-12; placebo seed 20261758.
  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Fail-closed edge rule (pre-stated, not tunable):
  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0
  AND OOS net beats B&H on same WF 12/3/3 test windows; else
  COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).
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
MEASURES = ("path_recency_quarter", "path_recency_third",
            "path_recency_half", "path_max_quarter")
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
PLACEBO_SEED = 20261758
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
FAMILY = ("price_only_close_only_cross_sectional_close_price_path_"
          "recency_concentration_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1
PCT_CHUNK = 512  # rows per chunk in the exact window scan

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
    computed along the last axis (bar axis).

    Returns (mean, z).  z is NaN where the trailing window has fewer than
    `min_periods` finite values or zero variance; otherwise finite.  Once x is
    finite on the gap-free panel, z stays finite (no interior/gap NaN).
    """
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
    """Causal trailing z that is finite wherever x is finite (c>=1).

    Degenerate zero-variance windows yield z=0.0 rather than NaN, so the
    output is finite for every t where x is finite on the gap-free panel.
    Computed along the last axis (bar axis).
    """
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
    """Causal trailing mean of x over `window` bars (min_periods=1),
    computed along the last axis (bar axis).
    """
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
    # hold H bars via segment-start, then shift t -> t+1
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


# ------------------------------------------------ close-price path recency
def _path_recency_sums(row: np.ndarray, L: int):
    """Exact per-bar trailing path-recency / variation-concentration measures
    for one asset and lookback.  Returns four length-n_bars arrays (NaN for
    t<L-1): quarter, third, half recent absolute-variation shares and the
    max-quarter share.  p is the log-price row; d[j]=p[j]-p[j-1] with d[0]=0;
    the window's first differences are d[t-L+2..t] and
    V=sum_{j=t-L+2..t}|d[j]|.  Quarter/third/half sub-windows are the most
    recent contiguous blocks of the window (L/4, L/3, L/2 differences); the
    max-quarter is the largest of the four contiguous quarters partitioning
    [t-L+2, t] (first quarter L/4-1 differences, others L/4).  A zero-total-
    variation window yields 0.0 for all four.  O(n) per (asset, lookback)."""
    n = int(row.shape[0])
    q = np.full(n, np.nan, dtype=float)
    th = np.full(n, np.nan, dtype=float)
    h = np.full(n, np.nan, dtype=float)
    mq = np.full(n, np.nan, dtype=float)
    if n < L:
        return q, th, h, mq
    d = np.empty(n, dtype=np.float64)
    d[0] = 0.0
    d[1:] = row[1:] - row[:-1]
    S = np.empty(n + 1, dtype=np.float64)
    S[0] = 0.0
    np.cumsum(np.abs(d), out=S[1:])
    t = np.arange(L - 1, n, dtype=np.int64)
    Lq, Lt, Lh = L // 4, L // 3, L // 2
    V = S[t + 1] - S[t - L + 2]
    qsum = S[t + 1] - S[t - Lq + 1]
    thsum = S[t + 1] - S[t - Lt + 1]
    hsum = S[t + 1] - S[t - Lh + 1]
    qs = np.column_stack([t - L + 2,
                          t - 3 * Lq + 1,
                          t - Lh + 1,
                          t - Lq + 1])
    qe = np.column_stack([t - 3 * Lq,
                          t - Lh,
                          t - Lq,
                          t])
    qsums = S[qe + 1] - S[qs]
    qmax = qsums.max(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = V + XS_EPS
        qv = qsum / denom
        thv = thsum / denom
        hv = hsum / denom
        mq_v = qmax / denom
    zero = V <= 0
    qv[zero] = 0.0
    thv[zero] = 0.0
    hv[zero] = 0.0
    mq_v[zero] = 0.0
    q[t] = qv
    th[t] = thv
    h[t] = hv
    mq[t] = mq_v
    return q, th, h, mq


def compute_path_recency_measures(p: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window CLOSE-PRICE PATH-RECENCY / VARIATION-
    CONCENTRATION measures.

    p: (n_assets, n_bars) LOG price p_i[t]=log(close_i[t]).  For each asset i
    and bar t>=L-1 the causal trailing window of log prices [t-L+1,t] yields
    four close-only close-price path-recency / variation-concentration measures
    (scale-free shares of the total absolute log-return variation in the window,
    eps 1e-12; zero-total-variation window -> 0.0):
      path_recency_quarter_L = sum_{j=t-L/4+1..t}|d[j]| / (V+eps)
      path_recency_third_L   = sum_{j=t-L/3+1..t}|d[j]| / (V+eps)
      path_recency_half_L    = sum_{j=t-L/2+1..t}|d[j]| / (V+eps)
      path_max_quarter_L     = max_{q=1..4} sum_{j in quarter q}|d[j]| / (V+eps)
    where d[j]=p[j]-p[j-1] (d[0]=0), V=sum_{j=t-L+2..t}|d[j]|, and the four
    quarters partition [t-L+2,t] (first quarter L/4-1 differences, others L/4).
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.  Price-only
    close-only (no OHLC, no volume, no beta/residual/session); uses LOG price
    p, not the linear close and not a level distribution shape.
    """
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_path_recency_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 2:
        raise ValueError("window lookback must be >= 2")
    if L % 12 != 0:
        raise ValueError("C134 lookback must be divisible by 12")
    out = {m: np.full_like(p, np.nan) for m in MEASURES}
    if n_bars < L:
        return out
    for i in range(n_assets):
        out["path_recency_quarter"][i], out["path_recency_third"][i], \
            out["path_recency_half"][i], out["path_max_quarter"][i] = \
            _path_recency_sums(p[i], L)
    return out
