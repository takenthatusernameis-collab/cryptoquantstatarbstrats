#!/usr/bin/env python3
"""
C122 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-LOG-PRICE DRIFT
T-STATISTIC RANK SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C120
and not any C122-C450 legacy lineage)
--------------------------------------------------------------------------------
C122 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For
each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1]);  r_i[0] = 0

For a causal trailing lookback L, window [t-L+1, t] (t>=L-1):
    mu[t]  = mean(r over window)
    sd[t]  = std(r over window, ddof=1)
    tstat[t] = mu[t] / (sd[t]/sqrt(L) + eps)     (0.0 if sd<=0 / degenerate)

Four close-log-price drift t-statistic measures:
    t_raw_L      = tstat[t]                 (signed drift signal-to-noise)
    t_z_L        = trailing z of tstat over L (finite once tstat finite; zero-var -> 0)
    t_volnorm_L  = tstat[t] / (trailing std of tstat over L + eps)
    t_rel_L      = tstat[t] / (trailing mean of |tstat| over L + eps)
NaN for t<L-1, finite (possibly 0.0) for t>=L-1; no interior/gap NaN on the
gap-free panel.  Each measure is a per-bar function of the causal log-return
path r only (price-only close-only, no volume/beta/residual/session).

Cross-sectional rank of assets by each measure each bar; rank_z_i[t] =
cross-sectional z of the rank across the 10 assets.
D(t) = mean(measure of top FRAC tercile) - mean(measure of bottom FRAC
tercile), FRAC = 1/3.
oir_z(t) = causal trailing z of D over ZLB = 2016 bars; NaN-score bars flat.
Fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral)
when oir_z(t) >= ENTRY_Z = 1.0; flip direction when oir_z(t) <= -ENTRY_Z;
else flat.  Per-asset score s_i(t) = gate_strength * sign * rank_z_i[t]
when active else 0, where gate_strength = max(|oir_z| - ENTRY_Z, 0),
sign = -1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite r (seed 20261745, per-asset offsets),
preserving marginal/NaN pattern and destroying serial/drift structure.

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

Distinctness: C122 is a causal PRICE-ONLY CLOSE-ONLY cross-sectional
close-log-price DRIFT T-STATISTIC rank shock mean reversion: r=log(close
ratio), trailing t-stat of the mean return over L (mean / (std/sqrt(L)+eps)),
four t_raw/t_z/t_volnorm/t_rel transforms, rank_z, D=top-bottom tercile
spread, oir_z=trailing z ZLB=2016, fade/flip; distinct from C114 (trailing
OLS linear-trend LEVEL deviation p-trend_at_t, not a mean-return t-ratio),
C116 (expanding-median LEVEL deviation p-expanding median, not a t-ratio),
C112 (p-ma(L) level deviation, not a mean-return t-ratio), C113 (fast/slow
MEAN SPREAD ma_f-ma_s, not a t-stat), C115 (drawdown depth from global
running peak, not drift), C119 (trailing MEDIAN/MAD LEVEL deviation, not a
mean-return t-stat), C120 (trailing PEAK-DRAWDOWN, not drift), C111
(first-moment gain/loss asymmetry, not a normalized mean), C110 (variance
ratio of cumulative returns, not a mean-to-SE ratio), C109 (realized-vol
dispersion, not drift), C108 (session-boundary divergence), C107
(magnitude-conditioned sign reversal), C106 (sign-transition share), C98
(median/MAD of RETURNS), C93-C97 (own-return moments), C137 (price
acceleration = second difference, not a mean-return t-stat), and all C122-
C450 close-only legacy lineages.  real_data_only=true; fabricated_data=false.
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
MEASURES = ("iqr_raw", "iqr_cv", "iqr_skew", "iqr_kurt")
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
PLACEBO_SEED = 20261746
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
          "level_interquartile_range_distributional_shape_rank_shock_mean_reversion")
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
    """Causal trailing z that is finite whenever x is finite (c>=1).

    Degenerate zero-variance windows yield z=0.0 rather than NaN, so the
    output is finite for every t where x is finite on the gap-free panel.
    Used for dd_z so the measure is NaN only for t<L-1.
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


# --------------------------------------------- close-log-price drift t-stat
def trailing_std(x: np.ndarray, window: int,
                min_periods: int = 1) -> np.ndarray:
    """Causal trailing std (population, ddof=0) of x over `window` bars.

    Computed along the last axis (bar axis).  NaN where fewer than
    `min_periods` finite values; 0.0 for a finite zero-variance window.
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
    return np.where(c >= min_periods, sd_, np.nan)


def compute_drift_tstat_measures(r: np.ndarray, L: int) -> dict:
    """Per-bar close-log-price DRIFT T-STATISTIC measures.

    r: (n_assets, n_bars) log returns r=log(close[t]/close[t-1]), r[0]=0.
    Over the causal trailing window [t-L+1, t] (t>=L-1):
        mu = mean(r window)
        sd = std(r window, ddof=1)
        tstat = mu / (sd/sqrt(L) + eps)      (0.0 when sd<=0 / degenerate)
    Four measures:
        t_raw     = tstat
        t_z       = trailing z of tstat over L (finite once tstat finite;
                    zero-variance window -> 0.0)
        t_volnorm = tstat / (trailing std of tstat over L + eps)
        t_rel     = tstat / (trailing mean of |tstat| over L + eps)
    NaN for t<L-1 (window not yet full); finite (possibly 0.0) for
    t>=L-1.  Degenerate zero-variance windows yield 0.0, not NaN.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("compute_drift_tstat_measures expects a 2-D matrix")
    n_assets, n_bars = r.shape
    L = int(L)
    warmup = L - 1
    full = np.zeros((n_assets, n_bars), dtype=bool)
    full[:, int(warmup):] = True

    from numpy.lib.stride_tricks import sliding_window_view
    tstat = np.full_like(r, np.nan)
    for i in range(n_assets):
        row = r[i]
        sw = sliding_window_view(row, L)  # view, shape (n_bars - L + 1, L)
        n_win = int(sw.shape[0])
        mu = np.empty(n_win, dtype=np.float64)
        sd = np.empty(n_win, dtype=np.float64)
        chunk = 4096
        for start in range(0, n_win, chunk):
            stop = min(start + chunk, n_win)
            wc = np.asarray(sw[start:stop], dtype=np.float64)
            mu[start:stop] = np.mean(wc, axis=1)
            sd[start:stop] = np.std(wc, axis=1, ddof=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = mu / (sd / math.sqrt(L) + XS_EPS)
        t = np.where(sd > 0, t, 0.0)
        tstat[i, int(warmup):] = t

    t_z = trailing_z_finite(tstat, L)
    t_std = trailing_std(tstat, L)
    t_mean = trailing_mean(tstat, L)
    t_volnorm = np.where(np.isfinite(tstat), tstat / (t_std + XS_EPS), np.nan)
    t_rel = np.where(np.isfinite(tstat), tstat / (np.abs(t_mean) + XS_EPS), np.nan)

    return {
        "t_raw": np.where(full, tstat, np.nan),
        "t_z": np.where(full, t_z, np.nan),
        "t_volnorm": np.where(full, t_volnorm, np.nan),
        "t_rel": np.where(full, t_rel, np.nan),
    }


def compute_level_shape_measures(p: np.ndarray, L: int) -> dict:
    """Per-bar close-log-price LEVEL interquartile-range / distributional-shape
    measures.

    p: (n_assets, n_bars) log_price=log(close), close-only price panel.
    Over the causal trailing window [t-L+1, t] (t>=L-1):
        q25, q50, q75 = quantiles of p over the window
        iqr = q75 - q25
        med = q50
        mean_abs_dev = mean(|p - med|)
        skew = skewness(p)          (0.0 if zero variance)
        kurt = excess kurtosis(p)   (0.0 if zero variance)
    Four measures:
        iqr_raw_L   = iqr
        iqr_cv_L    = iqr / (mean_abs_dev + eps)
        iqr_skew_L  = skew
        iqr_kurt_L  = kurt
    NaN for t<L-1, finite (possibly 0.0) for t>=L-1.  Degenerate zero-
    variance windows yield 0.0 for skew/kurt and 0.0 for iqr_raw/iqr_cv.
    """
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_level_shape_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    warmup = L - 1
    full = np.zeros((n_assets, n_bars), dtype=bool)
    full[:, int(warmup):] = True

    from numpy.lib.stride_tricks import sliding_window_view
    iqr_raw = np.full_like(p, np.nan)
    iqr_cv = np.full_like(p, np.nan)
    iqr_skew = np.full_like(p, np.nan)
    iqr_kurt = np.full_like(p, np.nan)
    chunk = 4096
    for i in range(n_assets):
        row = p[i]
        sw = sliding_window_view(row, L)
        n_win = int(sw.shape[0])
        for start in range(0, n_win, chunk):
            stop = min(start + chunk, n_win)
            wc = np.asarray(sw[start:stop], dtype=np.float64)
            q25, q50, q75 = np.percentile(wc, [25, 50, 75], axis=1)
            med = q50
            dev = wc - med[:, None]
            iqr = q75 - q25
            mean_abs = np.mean(np.abs(dev), axis=1)
            m2 = np.mean(dev * dev, axis=1)
            m3 = np.mean(dev * dev * dev, axis=1)
            m4 = np.mean(dev * dev * dev * dev, axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                skew = m3 / np.power(m2, 1.5)
                kurt = m4 / np.power(m2, 2) - 3.0
            skew = np.where(m2 > 0, skew, 0.0)
            kurt = np.where(m2 > 0, kurt, 0.0)
            b0 = int(warmup) + start
            b1 = int(warmup) + stop
            iqr_raw[i, b0:b1] = iqr
            iqr_cv[i, b0:b1] = iqr / (mean_abs + XS_EPS)
            iqr_skew[i, b0:b1] = skew
            iqr_kurt[i, b0:b1] = kurt

    return {
        "iqr_raw": np.where(full, iqr_raw, np.nan),
        "iqr_cv": np.where(full, iqr_cv, np.nan),
        "iqr_skew": np.where(full, iqr_skew, np.nan),
        "iqr_kurt": np.where(full, iqr_kurt, np.nan),
    }
