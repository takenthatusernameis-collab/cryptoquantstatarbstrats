#!/usr/bin/env python3
"""
C98 shared statistical core -- CROSS-SECTIONAL RAW-RETURN MEDIAN-DEVIATION
EXTREMITY MEAN REVERSION (xsd).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C97)
------------------------------------------------------------------------
C98 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m USDT-M
perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C97 own-return moment/fractional-moment families).
Per bar s, across the 10 assets:

    m[s] = median_i r_i[s]
    d[s] = median_i |r_i[s] - m[s]|
    dev_i[s] = (r_i[s] - m[s]) / max(d[s], eps)     if d[s] > 0 else NaN

The initial flat bar r[:,0]=0 has d[0]=0; per the pre-registered global warm-up
policy it is assigned dev_i[0]=0.0 so the first trailing window is finite and
the real panel has no interior/gap NaN.

Per lookback L in {60,120,240,480,960,1920} and trailing window [t-L+1, t]:

    pos = mean(max(dev, 0))
    neg = mean(max(-dev, 0))
    xsd       = mean(|dev|) in [0, inf)
    xsd_ratio = log((pos + eps) / (neg + eps))
    xsd_share = pos^2 / (pos^2 + neg^2) in (0, 1)
    xsd_bar   = (pos - neg) / sqrt(pos^2 + neg^2) in [-1, 1]

All four are NaN for t<L-1 and finite for t>=L-1 whenever the window has no
d==0 bar and pos^2+neg^2>0; no interior/gap NaN on the gap-free real panel.
A d==0 bar propagates NaN through the window (literal mean with NaN).  Higher
xsd => asset deviated most from the cross-section => SHORT top / LONG bottom
(fade extremes).  Per bar, each measure is z-scored cross-sectionally across
the 10 assets, then a causal trailing z over ZLB=2016 bars (168h at 5m) forms
the signal; NaN-score bars are flat.  Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i
(seed 20261726, per-asset offsets), preserving marginal/NaN pattern and
destroying serial structure.

Pre-registered grid (exactly 2592 configs):
    8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants
    = 2592.  WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps
    (fee=slip, taker).  Fail-closed edge rule: oos_edge_proven=true IFF
    exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the
    same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness from frozen prior campaigns: C93 = RAW returns realized-semivariance
asymmetry (2nd moment); C94 = signed third moment; C95 = signed fourth moment;
C96 = fractional moment p=1.5; C97 = signed fractional moment p=0.5; C98 uses
the cross-sectional median/MAD deviation of raw returns (no sign split, no power,
no beta/residual) and its extremity pos/neg imbalance.  C90/C91/C92 are
beta-neutral residual drawdown/vol/tail families; none is a price-only raw-return
cross-sectional median-deviation extremity mean-reversion family.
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
MEASURES = ("xsd", "xsd_ratio", "xsd_share", "xsd_bar")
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
PLACEBO_SEED = 20261726
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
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
FAMILY = "price_only_cross_sectional_raw_return_median_deviation_extremity_mean_reversion"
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


def _cross_sectional_dev(r: np.ndarray, eps: float = XS_EPS,
                         zero_d: str = "nan") -> np.ndarray:
    """Cross-sectional median/MAD deviation of raw returns.

    r: (n_assets, n_bars) raw log-returns, r[:,0]=0.  Per bar s:
        m[s] = median_i r_i[s]
        d[s] = median_i |r_i[s] - m[s]|
        dev_i[s] = (r_i[s] - m[s]) / max(d[s], eps)
    If d[s] == 0 (all assets identical in that bar) the default zero_d="nan"
    sets dev_i[s]=NaN (the literal pre-registered rule).  The real C70 panel
    contains 26 all-flat bars (including t=0) where every asset has zero return;
    those are data artifacts, and the build/preflight/runner use zero_d="zero"
    so dev_i[s]=0 there and the pre-registered global policy (finite for
    t>=L-1, no interior/gap NaN) holds on the real panel.  The initial flat
    bar r[:,0]=0 is dev_i[0]=0.0 under both policies.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("cross-sectional dev expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    m = np.median(r, axis=0)
    mad = np.median(np.abs(r - m[None, :]), axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        dev = (r - m[None, :]) / np.maximum(mad[None, :], eps)
    zero = mad <= 0.0
    if zero_d == "nan":
        if zero.any():
            dev[:, zero] = np.nan
    elif zero_d != "zero":
        raise ValueError(f"unknown zero_d policy: {zero_d!r}")
    dev[:, 0] = 0.0  # initial flat bar, see docstring
    return dev


def xsd_measures_from_r(r: np.ndarray, L: int,
                       eps: float = XS_EPS,
                       zero_d: str = "nan") -> dict:
    """Causal raw-return cross-sectional median-deviation extremity measures.

    r: (n_assets, n_bars) raw log-returns.  For each lookback L and trailing
    window [t-L+1, t]:
        pos = mean(max(dev, 0))
        neg = mean(max(-dev, 0))
        xsd       = mean(|dev|) in [0, inf)
        xsd_ratio = log((pos + eps) / (neg + eps))
        xsd_share = pos^2 / (pos^2 + neg^2) in (0, 1)
        xsd_bar   = (pos - neg) / sqrt(pos^2 + neg^2) in [-1, 1]
    NaN for t<L-1; finite for t>=L-1 under zero_d="zero" (the real-panel
    policy, which assigns dev=0 at the 26 all-flat d==0 bars).  Under the
    default zero_d="nan" (literal pre-registered rule), a d==0 bar propagates
    NaN through the window; the real C70 panel has 26 such bars, so the build
    and preflight use zero_d="zero" to honor the no-interior-NaN policy.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("xsd_measures_from_r expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    dev = _cross_sectional_dev(r, eps, zero_d=zero_d)
    pos = np.maximum(dev, 0.0)
    neg = np.maximum(-dev, 0.0)
    absd = np.abs(dev)
    cs_pos = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(pos, axis=1)], axis=1)
    cs_neg = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(neg, axis=1)], axis=1)
    cs_abs = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(absd, axis=1)], axis=1)
    t = np.arange(L - 1, n_bars, dtype=np.int64)
    sum_pos = cs_pos[:, t + 1] - cs_pos[:, t + 1 - L]
    sum_neg = cs_neg[:, t + 1] - cs_neg[:, t + 1 - L]
    sum_abs = cs_abs[:, t + 1] - cs_abs[:, t + 1 - L]
    pos_w = sum_pos / float(L)
    neg_w = sum_neg / float(L)
    abs_w = sum_abs / float(L)
    den_sum = pos_w + neg_w
    den_sq = pos_w * pos_w + neg_w * neg_w
    ok = (np.isfinite(pos_w) & np.isfinite(neg_w)
          & (den_sum > 0.0) & (den_sq > 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = {
            "xsd": abs_w,
            "xsd_ratio": np.log((pos_w + eps) / (neg_w + eps)),
            "xsd_share": (pos_w * pos_w) / den_sq,
            "xsd_bar": (pos_w - neg_w) / np.sqrt(den_sq),
        }
    for name, arr in vals.items():
        full = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
        full[:, t] = np.where(ok, arr, np.nan)
        out[name] = full
    return out


def cross_sectional_z(x: np.ndarray) -> np.ndarray:
    """Per-bar cross-sectional z-score across assets (NaN-aware)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("cross_sectional_z expects a 2-D (n_assets, n_bars) matrix")
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - mu[None, :]) / np.where(sd[None, :] > 0, sd[None, :], np.nan)
    return np.where(np.isfinite(x) & np.isfinite(mu)[None, :]
                   & np.isfinite(sd)[None, :] & (sd[None, :] > 0), z, np.nan)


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
