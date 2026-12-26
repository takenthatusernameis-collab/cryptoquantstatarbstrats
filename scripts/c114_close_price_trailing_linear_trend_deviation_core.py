#!/usr/bin/env python3
"""
C114 shared statistical core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL
CLOSE-PRICE TRAILING-LINEAR-TREND DEVIATION RANK SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C113
and not any C114-C450 legacy lineage)
--------------------------------------------------------------------------------
C114 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For
each asset i and bar t:

    p_i[t] = log(close_i[t])                          (causal, real, close-only)
    r_i[t] = log(close_i[t]/close_i[t-1]); r[0]=0

Per lookback L in {60,120,240,480,960,1920}, trailing window [t-L+1, t]:
fit a causal OLS linear trend p = a + b*x over the window (x = position
within window, 0..L-1).  The trend value at the latest bar t is
trend_at_t = a + b*(L-1).  The close-price deviation from the trailing
linear trend (captures price acceleration/curvature relative to its own
causal trend) is:

    detrend[t] = p[t] - trend_at_t

sd[t] = trailing std of detrend over [t-L+1, t].

Four close-price trailing-linear-trend deviation measures:
    trend_dev_raw  = detrend                                              (unbounded)
    trend_dev_z    = detrend / (sd + eps)                                 (z of deviation)
    trend_dev_abs  = |detrend|                                            (absolute deviation)
    trend_dev_rel  = detrend / (|p| + eps)                                (relative to price level)

NaN only while the trailing window is not yet full (t < L-1); finite
(possibly 0.0) for t >= L-1.  No interior/gap NaN on the gap-free panel.
Each measure is a per-bar function of the causal log-price path p only.

Cross-sectional rank of assets by each measure each bar; rank_z_i[t] =
cross-sectional z of the rank across the 10 assets.

D(t) = mean(measure of top FRAC tercile) - mean(measure of bottom FRAC
tercile), FRAC = 1/3.
oir_z(t) = causal trailing z of D over ZLB = 2016 bars; NaN-score bars flat.

Four measures: trend_dev_raw, trend_dev_z, trend_dev_abs, trend_dev_rel.
Fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral,
relative-value) when oir_z(t) >= ENTRY_Z = 1.0; flip direction when
oir_z(t) <= -ENTRY_Z; else flat.  Per-asset score s_i(t) =
gate_strength * sign * rank_z_i[t] when active else 0, where
gate_strength = max(|oir_z| - ENTRY_Z, 0), sign = -1 on +gate (fade),
+1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite log_return r (seed 20261740,
per-asset offsets), preserving marginal / NaN pattern and destroying
serial / trend-deviation structure; the runner recomputes the placebo
measure panels from the iid-permuted log price path directly (all four
measures are functions of p).

Rebalanced every H bars, positions shifted t -> t+1 (causal), single-leg
dollar-neutral perp PnL, costs on turnover
(taker = fee + slip; maker_blend = 0.5*fee + slip).

Pre-registered grid (exactly 2592 configs):
    4 measures x {dev, placebo} x 6 lookbacks x 3 rebalances x 3 fees
    x 3 slips x 2 cost variants = 2592.  WF 12/3/3 by calendar month.
    Cost slices {0,5,10,20,40}bps (fee=slip, taker).  Fail-closed edge rule:
    oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0
    AND OOS net beats B&H on the same WF 12/3/3 test windows; else
    COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness: C114 is a causal PRICE-ONLY CLOSE-ONLY cross-sectional
close-price trailing-linear-tREND DEVIATION rank shock mean reversion:
p=log(close), fit OLS linear trend over trailing window L, trend_at_t =
trend evaluated at the latest bar, detrend = p - trend_at_t; four
normalizations trend_dev_raw/trend_dev_z/trend_dev_abs/trend_dev_rel;
rank_z; D=top-bottom tercile spread FRAC=1/3; oir_z=trailing z ZLB=2016;
fade/flip; score=gate_strength*sign*rank_z; dollar-neutral relative-value
perp PnL, costs on turnover, positions shifted t->t+1; 2592 configs;
distinct from C113 (close-price trailing-mean spread momentum-decay
ma_f(L)-ma_s(2L)), C112 (close-log-price deviation-from-trailing-mean
LEVEL reversion p-ma(L)), C111 (first-moment gain/loss asymmetry of
returns), C109 (per-bar realized-volatility dispersion), C110 (multi-horizon
variance-ratio of cumulative returns), C108 (session-boundary overnight
/intraday divergence), C107 (magnitude-conditioned sign-reversal
asymmetry), C106 (sign-transition share dispersion), C98 (median/MAD
deviation of returns), legacy price-acceleration / detrend / CUSUM /
statistic-change / market-model residual / Volume Fisher Info lineages,
and all C114-C450 close-only legacy lineages.  real_data_only=true;
fabricated_data=false.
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
MEASURES = ("trend_dev_raw", "trend_dev_z", "trend_dev_abs", "trend_dev_rel")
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
PLACEBO_SEED = 20261740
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
          "trailing_linear_trend_deviation_rank_shock_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1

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


# --------------------------------------------- trailing sum / count
def _trailing_sum_count(x: np.ndarray, window: int,
                        min_periods: int = 1):
    """Causal trailing (sum, count) of x over [t-window+1, t].  NaN-aware.

    x: (n_assets, n_bars).  Returns (sum, count) each (n_assets, n_bars).
    """
    x = np.asarray(x, dtype=np.float64)
    n_assets, n_bars = x.shape
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)),
                          np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n_bars + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    c = cnt[:, idx] - cnt[:, lo]
    s = np.where(c >= min_periods, s1, np.nan)
    c = np.where(c >= min_periods, c, np.nan)
    return s, c


# --------------------------------------- close-price trailing-linear-trend deviation
def compute_trend_dev_measures(p: np.ndarray, L: int) -> dict:
    """Per-bar close-price deviation from a causal trailing OLS linear trend.

    p: (n_assets, n_bars) log price p=log(close).  Over trailing window
    [t-L+1, t] fit p = a + b*x (x = position within window, 0..L-1).
    trend_at_t = a + b*(L-1) (trend evaluated at the latest bar).
    detrend[t] = p[t] - trend_at_t; sd = trailing std of detrend over L.
        trend_dev_raw  = detrend
        trend_dev_z    = detrend / (sd + eps)
        trend_dev_abs  = |detrend|
        trend_dev_rel  = detrend / (|p| + eps)
    NaN while the trailing window is not yet full (t < L-1); finite
    (possibly 0.0) for t >= L-1.  Degenerate sd -> trend_dev_z uses
    detrend / (sd + eps).
    """
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_trend_dev_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    warmup = L - 1  # NaN for t < warmup, finite for t >= warmup

    # Cumulative sums of p and of t_idx * p[t_idx] over the bar axis.
    t_idx = np.arange(n_bars, dtype=np.float64)[None, :]  # (1, n_bars)
    tp = t_idx * p
    cs_p = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(p, axis=1)], axis=1)
    cs_tp = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(tp, axis=1)], axis=1)

    tt = np.arange(n_bars)  # bar index t
    valid = tt >= warmup
    lo = np.maximum(tt - L + 1, 0)  # window start (clamped; invalid rows masked)

    sum_p = cs_p[:, tt + 1] - cs_p[:, lo]
    sum_tp = cs_tp[:, tt + 1] - cs_tp[:, lo]
    mean_p = sum_p / float(L)
    # sum of x_local * p over window = sum_tp - lo * sum_p, x_local = t_idx - lo
    sum_xp = sum_tp - lo[None, :] * sum_p
    mean_x = (L - 1) / 2.0
    Sxx = L * (L * L - 1) / 12.0  # >0 for L>=2
    b = (sum_xp - L * mean_x * mean_p) / Sxx
    # trend evaluated at latest bar: x_local = L-1 -> a + b*(L-1)
    # a = mean_p - b*mean_x  => trend_at_t = mean_p + b*(L-1-mean_x) = mean_p + b*(L-1)/2
    trend_at_t = mean_p + b * ((L - 1) / 2.0)
    detrend = p - trend_at_t
    detrend = np.where(valid[None, :], detrend, np.nan)

    # trailing std of detrend over window L (NaN-aware)
    sum_d, cnt_d = _trailing_sum_count(detrend, L, min_periods=1)
    sum_d2, _ = _trailing_sum_count(detrend * detrend, L, min_periods=1)
    mean_d = np.where(cnt_d > 0, sum_d / np.maximum(cnt_d, 1.0), np.nan)
    mean_d2 = np.where(cnt_d > 0, sum_d2 / np.maximum(cnt_d, 1.0), np.nan)
    var = mean_d2 - mean_d * mean_d
    sd = np.sqrt(np.maximum(var, 0.0))
    sd = np.where(np.isfinite(sd), sd, np.nan)
    sd = np.where(cnt_d >= 1, sd, np.nan)

    with np.errstate(divide="ignore", invalid="ignore"):
        trend_raw = detrend
        trend_z = detrend / np.maximum(sd, XS_EPS)
        trend_abs = np.abs(detrend)
        trend_rel = detrend / np.maximum(np.abs(p), XS_EPS)

    out = {
        "trend_dev_raw": trend_raw,
        "trend_dev_z": trend_z,
        "trend_dev_abs": trend_abs,
        "trend_dev_rel": trend_rel,
    }
    # NaN while the trailing window is not yet full (t < warmup).
    full = np.zeros((n_assets, n_bars), dtype=bool)
    full[:, int(warmup):] = True
    for m in MEASURES:
        out[m] = np.where(full, out[m], np.nan)
    return out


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
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    if n == 0:
        return mean, sd
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cs2 = np.concatenate([[0.0], np.cumsum(xf * xf)])
    cnt = np.concatenate([[0], np.cumsum(finite.astype(float))])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[idx] - cs[lo]
    s2 = cs2[idx] - cs2[lo]
    c = cnt[idx] - cnt[lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((c >= min_periods) & (var > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0),
                 z, np.nan)
    return m, z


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


def _positions_from(s: np.ndarray, oir_z: np.ndarray, H: int) -> np.ndarray:
    """Fade/flip tercile positions scaled by gate_strength, held H bars and
    shifted t -> t+1 (causal).  sign = -1 on +gate (fade: short top / long
    bottom), +1 on -gate (flip: long top / short bottom), 0 otherwise;
    gate_strength = max(|oir_z| - ENTRY_Z, 0)."""
    s = np.asarray(s, dtype=np.float64)
    oir_z = np.asarray(oir_z, dtype=float)
    n_assets, n_bars = s.shape
    n_side = N_SIDE_TERCILE
    rank_z = _cross_sectional_rank_z(s)
    finite = np.isfinite(rank_z)
    rz_fill = np.where(finite, rank_z, np.inf)
    order = np.argsort(-rz_fill, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank = np.where(finite, rank, np.nan)
    top_mask = (rank < n_side) & finite
    bot_mask = (rank >= (n_assets - n_side)) & finite
    fade_gate = oir_z >= ENTRY_Z
    flip_gate = oir_z <= -ENTRY_Z
    dir_bar = np.where(fade_gate, -1.0, np.where(flip_gate, 1.0, 0.0))
    gate_strength = np.maximum(np.abs(oir_z) - ENTRY_Z, 0.0)
    w = 0.5 / n_side
    sign_top = np.where(top_mask, dir_bar[None, :], 0.0)
    sign_bot = np.where(bot_mask, -dir_bar[None, :], 0.0)
    pos = (sign_top + sign_bot) * gate_strength[None, :] * w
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
