#!/usr/bin/env python3
"""C97 shared statistical core -- RAW RETURN SIGNED FRACTIONAL-MOMENT ASYMMETRY
MEAN REVERSION (FM).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C95)
------------------------------------------------------------------------
C97 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m USDT-M
perp panel.  NO beta, NO market hedge, NO residual (distinct from C90/C91/C92/C93
beta-neutral residual families, C93 raw-return semivariance, C94 raw-return
signed third-moment asymmetry, C95 raw-return signed fourth-moment asymmetry).
For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

Fractional order p = 0.5 (non-integer, between C93's 2nd moment and C94/C95's
3rd/4th integer moments; distinct functional).  For each lookback L in
{60,120,240,480,960,1920} and trailing window [t-L+1, t]:

    up_fm   = mean(|r|^p * 1{r > 0})          (upside fractional moment)
    dn_fm   = mean(|r|^p * 1{r < 0})          (downside fractional-moment magnitude)
    if up_fm + dn_fm == 0 (all returns zero in window) -> NaN

    fm_asym  = (up_fm - dn_fm) / (up_fm + dn_fm)        in [-1,1]
    fm_ratio = log((up_fm + eps) / (dn_fm + eps))
    fm_share = up_fm^2 / (up_fm^2 + dn_fm^2)             in (0,1)
    fm_bar   = (up_fm - dn_fm) / sqrt(up_fm^2 + dn_fm^2) in [-1,1]

All four are NaN for t<L-1 and finite for t>=L-1 whenever up_fm+dn_fm>0; no
interior/gap NaN on the gap-free panel.  Higher positive fm_asym = stronger
upside signed-fractional-moment dominance => SHORT top / LONG bottom (fade).

Per bar, each measure is z-scored cross-sectionally across the 10 assets, then
a causal trailing z over ZLB=2016 bars (168h at 5m) forms the signal.
NaN-score bars are flat.  Eight DEV signals = 4 measures x {real,
iid-permuted-placebo}; the placebo is a per-asset iid permutation of the finite
r_i values (deterministic seed 20261725 with per-asset seed offsets), preserving
each asset's marginal and warm-up NaN pattern while destroying serial structure.
Raw returns are unchanged by the placebo.

Pre-registered grid (exactly 2592 configs):
    8 signals (4 measures x dev/placebo) x 6 lookbacks {60,120,240,480,960,1920}
    x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
    {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.
WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps (fee=slip, taker).
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows.
Else COMPLETE_FORMAL_NEGATIVE / RETRACTED.

Distinctness from frozen prior campaigns (required by the pre-registration):
C95 = RAW returns signed FOURTH-MOMENT asymmetry (k4; mean of r^4 / |r|^4 by
sign, 4th moment / kurtosis tail mass); C97 uses RAW returns signed
FRACTIONAL-MOMENT asymmetry (p=0.5, non-integer power, between 1st and 2nd
moment), distinct from C95 by functional (fractional vs integer 4th moment).
C94 = RAW returns signed THIRD-MOMENT asymmetry (3rd moment) — C97 uses
fractional p=0.5, no 3rd moment.
C93 = RAW returns realized-semivariance ASYMMETRY (2nd moment: mean of r^2 by
sign); C97 uses fractional p=0.5, no 2nd moment, no square root.
C90 = beta-neutral residual DRAWDOWN depth/duration/trough/asym (residual level
S, not vol); C91 = beta-neutral residual FULL up/down vol risk reversal
(sqrt of mean squared residual by sign); C92 = beta-neutral residual THRESHOLDED
(2.5-sigma) TAIL/JUMP convexity (up vs down extreme-return mass of residual);
C80/C136 drawdown, C76 residual RETURN, C68 cointegration, C75 detrend,
C79 TWAP, C88 serial-correlation/vol-clustering, C89 return-correlation regime,
C151 idio vol, C409 beta-adjusted vol/skew, C284 Kalman pairs -- none is a
raw-return signed-fractional-moment-asymmetry xsec mean-reversion family.
Legacy C93 Permutation Entropy, C94 SampEn, C95 rank-autocorr (legacy spearman on old 26208-bar panel), C96 tail-dependence,
campaign290 spot panel, legacy_c89_*/legacy_c90_*/legacy_c92_*/legacy_c93_*/legacy_c94_*/legacy_c95_* -- NOT C97.
(The legacy C96 tail-dependence is a different frozen family; do not reuse it.)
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
MEASURES = ("fm_asym", "fm_ratio", "fm_share", "fm_bar")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)       # bars -> trailing FM window L
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
SIGNAL_MEASURE = {}
for _s in SIGNALS:
    _suffix = "_dev" if _s.endswith("_dev") else "_placebo"
    SIGNAL_MEASURE[_s] = _s[: -len(_suffix)]
REBALANCES = (1, 4, 12)                          # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12                              # 168h at 5m = 2016 bars
PLACEBO_SEED = 20261725
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3               # walk-forward 12/3/3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
COST_SLICES_BPS = (0, 5, 10, 20, 40)
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
N_TRIALS = (len(MEASURES) * 2 * len(LOOKBACKS) * len(REBALANCES) *
            len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = ("ADAUSDT", "AVAXUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT",
             "DOTUSDT", "ETHUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")

# ---- family-specific constants ------------------------------------------
FAMILY = "price_only_cross_sectional_raw_return_signed_fractional_moment_asymmetry_p0_5_mean_reversion"
FM_P = 0.5
FM_EPS = 1e-12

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
    """Per-asset iid permutation of the finite values (marginal and NaN pattern
    preserved, serial/joint structure destroyed).  Deterministic for a seed."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _iid_permuted_matrix(x: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of finite raw returns (each asset uses its own
    deterministic seed offset).  Preserves each row's marginal/NaN pattern and
    destroys serial/cross-asset structure while keeping the panel grid/finite
    pattern identical."""
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# ------------------------------------------- rolling FM measures from raw returns
def fm_measures_from_r(r: np.ndarray, L: int,
                       eps: float = FM_EPS,
                       p: float = FM_P) -> dict:
    """Causal raw-return signed fractional-moment asymmetry measures from a raw
    return matrix r (n_assets, T) for one trailing lookback L.

    Returns {fm_asym, fm_ratio, fm_share, fm_bar}, each (n_assets, T) float64
    with NaN for t<L-1 and finite for t>=L-1 whenever up_fm+dn_fm>0; no
    interior/gap NaN on the gap-free panel.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("fm_measures_from_r expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    abs_r_p = np.abs(r) ** p
    up_mask = r > 0.0
    dn_mask = r < 0.0
    cs_up = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(np.where(up_mask, abs_r_p, 0.0), axis=1)], axis=1)
    cs_dn = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(np.where(dn_mask, abs_r_p, 0.0), axis=1)], axis=1)
    t = np.arange(L - 1, n_bars, dtype=np.int64)
    sum_up = cs_up[:, t + 1] - cs_up[:, t + 1 - L]          # (n_assets, n_valid)
    sum_dn = cs_dn[:, t + 1] - cs_dn[:, t + 1 - L]
    up_fm = sum_up / float(L)
    dn_fm = sum_dn / float(L)
    den_sum = up_fm + dn_fm
    den_sq = up_fm * up_fm + dn_fm * dn_fm
    ok = (np.isfinite(up_fm) & np.isfinite(dn_fm)
          & (den_sum > 0.0) & (den_sq > 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = {
            "fm_asym": (up_fm - dn_fm) / den_sum,
            "fm_ratio": np.log((up_fm + eps) / (dn_fm + eps)),
            "fm_share": (up_fm * up_fm) / den_sq,
            "fm_bar": (up_fm - dn_fm) / np.sqrt(den_sq),
        }
    for name, arr in vals.items():
        full = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
        full[:, t] = np.where(ok, arr, np.nan)
        out[name] = full
    return out


# ------------------------------------------------------- trailing z / positions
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
    sd_ = np.where((c >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0),
                 z, np.nan)
    return m, z


def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    """Fade cross-sectional top/bottom tercile positions (short top, long bottom),
    equal weight within each side, held H bars via a t -> t+1 shift.  NaN-score
    bars are flat; a bar with fewer than 2*n_side finite names is flat."""
    score = np.asarray(score, dtype=float)
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= (2 * n_side)
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1.0), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1.0), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    flat = (n_long == 0) | (n_short == 0)
    desired[:, flat] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee: float, slip: float, variant: str) -> float:
    if variant == "taker":
        return fee + slip
    if variant == "maker_blend":
        return 0.5 * fee + slip
    raise ValueError(f"unknown cost variant: {variant}")


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int,
                       roll_m: int):
    """Walk-forward splits by calendar month: train train_m months, test test_m
    months, roll roll_m months.  Returns (tr_start_i, tr_end_i, te_s, te_e) bar
    indices into the common 5m grid."""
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
    """True iff the strategy cumulative net beats cumulative B&H on EVERY WF
    test window (same windows, causal t -> t+1 positions already in net_bar)."""
    cn = np.concatenate([[0.0], np.cumsum(np.nan_to_num(net_bar, nan=0.0))])
    cb = np.concatenate([[0.0], np.cumsum(np.nan_to_num(bh, nan=0.0))])
    if len(splits) == 0:
        return False
    return all((cn[te_e] - cn[te_s]) > (cb[te_e] - cb[te_s])
               for (_tr_s, _tr_e, te_s, te_e) in splits)
