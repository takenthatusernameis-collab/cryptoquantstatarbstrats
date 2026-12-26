#!/usr/bin/env python3
"""
C110 shared statistical core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL
VARIANCE-RATIO RANK SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C109
and not the legacy_c110 market-model residual family)
-------------------------------------------------------------------------
C110 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For each
asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual, NO session boundary (distinct from
legacy_c110 beta-neutral market-model residuals, from C90-C92 beta-neutral
residual families, and from C93-C109 own-return moment / magnitude-conditioned
sign-reversal / sign-transition-dispersion / cross-sectional dispersion /
overnight-intraday divergence / realized-volatility dispersion families).
Price-only, volume-free.

Four per-bar variance-ratio measures (causal, from r only, multi-bar horizon h):
    var1_t       = causal 60-bar trailing variance of r_i
    var_h_t      = causal 60-bar trailing variance of h-bar cumulative log returns
    vr{h}        = var_h_t / (h * var1_t),  h in {2,4,8,16}
so vr2/vr4/vr8/vr16 are scale-free variance ratios (1.0 = random walk,
<1 = mean-reverting, >1 = trending/momentum).  Each is a per-bar function of
the causal return path only; no open/high/low/volume/session input.

For each outer lookback L in {60,120,240,480,960,1920}:

    s_i[t] = causal trailing mean of vr{h} over [t-L+1, t]
    (NaN only while insufficient history, i.e. t < L)

Cross-sectional rank of assets by s_i[t] each bar; rank_z_i[t] = cross-sectional
z of the rank across the 10 assets.

D(t) = mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile), FRAC = 1/3.
oir_z(t) = causal trailing z of D over ZLB = 2016 bars; NaN-score bars flat.

Four measures: vr2, vr4, vr8, vr16.  Fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral, relative-value) when
oir_z(t) >= ENTRY_Z = 1.0; flip direction when oir_z(t) <= -ENTRY_Z; else flat.
Per-asset score s_i(t) = gate_strength * sign * rank_z_i[t] when active else 0,
where gate_strength = max(|oir_z| - ENTRY_Z, 0), sign = -1 on +gate (fade),
+1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite r_i (seed 20261735, per-asset offsets),
preserving marginal / NaN pattern and destroying serial / variance-ratio
structure.  The runner recomputes the placebo measure panels from the
iid-permuted raw returns directly (all four measures are functions of r).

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

Distinctness: C108 = close-only overnight/intraday divergence rank shock MR
(session-boundary).  C109 = close-only cross-sectional realized-volatility
dispersion rank shock MR (per-bar |r|/r^2/log1p|r|/surprise, no multi-bar
variance-ratio aggregation).  C110 = close-only cross-sectional multi-horizon
variance-ratio (VR2/4/8/16, 60-bar trailing windows) rank shock MR.
NOT legacy_c110 market-model residual rank shock MR (beta-neutral residual),
NOT legacy_c109 CUSUM drift rank shock MR (CUSUM/statistic-change lineage),
NOT C107 magnitude-conditioned sign-reversal, NOT C101-C109,
NOT volume/entropy/fractal.  real_data_only=true; fabricated_data=false.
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
MEASURES = ("vr2", "vr4", "vr8", "vr16")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
VR_HORIZONS = (2, 4, 8, 16)
VR_WINDOW = 60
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
PLACEBO_SEED = 20261735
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
FAMILY = ("price_only_close_only_cross_sectional_variance_ratio_"
          "rank_shock_mean_reversion")
XS_EPS = 1e-12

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


# --------------------------------------------- trailing mean / variance
def _trailing_mean(x: np.ndarray, L: int, min_periods: int = 1) -> np.ndarray:
    """Causal trailing nan-mean of x over [t-L+1, t].  x: (n_assets, n_bars)."""
    x = np.asarray(x, dtype=np.float64)
    n_assets, n_bars = x.shape
    xf = np.where(np.isfinite(x), x, 0.0)
    finite = np.isfinite(x)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)),
                          np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n_bars + 1)
    lo = np.maximum(0, idx - L)
    s1 = cs[:, idx] - cs[:, lo]
    c = cnt[:, idx] - cnt[:, lo]
    mean = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    return mean


def _trailing_var(x: np.ndarray, window: int,
                  min_periods: int = 1) -> np.ndarray:
    """Causal trailing NaN-variance of x over [t-window+1, t].

    x: (n_assets, n_bars).  Population variance (ddof=0) with NaN-aware counts.
    """
    x = np.asarray(x, dtype=np.float64)
    n_assets, n_bars = x.shape
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)),
                          np.cumsum(xf * xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)),
                          np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n_bars + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    c = cnt[:, idx] - cnt[:, lo]
    mean = s1 / np.maximum(c, 1.0)
    var = s2 / np.maximum(c, 1.0) - mean * mean
    var = np.where((c >= min_periods) & (var > 0), var, np.nan)
    return var


def _h_bar_returns(r: np.ndarray, h: int) -> np.ndarray:
    """h-bar cumulative log returns: x[t] = sum(r[t-h+1..t]); NaN for t<h."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, n_bars = r.shape
    csum = np.concatenate([np.zeros((n_assets, 1)),
                           np.cumsum(r, axis=1)], axis=1)
    out = np.full_like(r, np.nan)
    if n_bars >= h:
        out[:, h - 1:] = csum[:, h:] - csum[:, :-h]
    return out


def compute_vr_measures(r: np.ndarray) -> dict:
    """Per-bar variance-ratio measures from causal log returns r.

    r: (n_assets, n_bars) with r[:, 0] == 0.  Returns dict keyed by MEASURES,
    each (n_assets, n_bars) float64.  vr_h = Var_h / (h * Var_1), where both
    variances are causal 60-bar trailing NaN-variances (min_periods=60) of the
    h-bar cumulative returns and the 1-bar returns respectively.  NaN while
    the trailing window is not yet full (t < 60).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("compute_vr_measures expects a 2-D matrix")
    var1 = _trailing_var(r, int(VR_WINDOW), min_periods=int(VR_WINDOW))
    out = {}
    for h in VR_HORIZONS:
        xh = _h_bar_returns(r, int(h))
        # h-bar returns exist only for t >= h; require the remaining trailing
        # window so vr_h is finite for every t >= VR_WINDOW (L_min = 60).
        mp = max(1, int(VR_WINDOW) - int(h) + 1)
        varh = _trailing_var(xh, int(VR_WINDOW), min_periods=mp)
        out[f"vr{h}"] = varh / (float(h) * np.maximum(var1, XS_EPS))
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
    order = np.argsort(s_fill, axis=0, kind="mergesort")   # ascending: low->high
    rank = np.argsort(order, axis=0).astype(float)         # low s -> low rank
    rank = np.where(finite, rank, np.nan)
    return cross_sectional_z(rank)


def _D_spread(s: np.ndarray, frac: float = FRAC) -> np.ndarray:
    """D(t) = mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile)."""
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(s)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(-s_fill, axis=0, kind="mergesort")  # descending: high->low
    rank = np.argsort(order, axis=0).astype(float)         # high s -> low rank value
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
    rz_fill = np.where(finite, rank_z, np.inf)   # NaN sorts last (bottom)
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
        te_e = int(stamps.searchsorted(pd.Timestamp(te_end, tz="UTC"), side="right"))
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