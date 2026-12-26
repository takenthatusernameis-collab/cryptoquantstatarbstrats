#!/usr/bin/env python3
"""
C107 shared statistical core -- PRICE-ONLY CROSS-SECTIONAL RAW-RETURN
MAGNITUDE-CONDITIONED SIGN-REVERSAL ASYMMETRY DISPERSION SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C106)
------------------------------------------------------------------------
C107 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m
USDT-M perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.

Prior-bar magnitude regime g_i[u] = 1{|r_i[u]| > causal trailing median of
|r_i| over [u-W+1, u]} with W=24 and min_periods=8 (g=0 when the median is
insufficient/NaN); equivalently g_i[t-1] = 1{|r_i[t-1]| > median(|r_i| over
[t-W, t-1])} with W=24 and min_periods=8.  g=0 at t=0 and for insufficient
history.  This is a magnitude regime (high vs low prior-bar absolute return),
not a sign condition and not a level imbalance.

For each outer lookback L in {60,120,240,480,960,1920}, over [t-L+1, t] with
t>=L:
    flip_t = 1{s_i[t] != s_i[t-1]}                      (t>=1, sign state incl. 0)
    F_hi_i,t = sum_{tau} flip_tau * g_i[tau-1] / sum_{tau} g_i[tau-1]
    F_lo_i,t = sum_{tau} flip_tau * (1-g_i[tau-1]) / sum_{tau} (1-g_i[tau-1])
    denom==0 -> 0.0
Four measures:
    mag_flip_diff_L    = F_hi - F_lo
    mag_flip_logratio_L= log((F_hi+eps)/(F_lo+eps))
    mag_flip_absdiff_L = |F_hi - F_lo|
    mag_flip_high_L    = F_hi
Higher measure => fade extremity (SHORT high / LONG low, dollar-neutral,
relative-value).  NaN only for t<L (finite, possibly 0.0, for t>=L; no
interior/gap NaN on the gap-free real panel).

Per bar: cross-sectional z across 10 assets, then causal trailing z over
ZLB=2016 bars; NaN-score bars flat.  Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i
(seed 20261735, per-asset offsets), preserving marginal/NaN pattern and
destroying serial/magnitude-regime structure.

Pre-registered grid (exactly 2592 configs):
    4 measures x {dev, placebo} x 6 lookbacks x 3 rebalances x 3 fees
    x 3 slips x 2 cost variants = 2592.  WF 12/3/3 by calendar month.
    Cost slices {0,5,10,20,40}bps (fee=slip, taker).  Fail-closed edge rule:
    oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0
    AND OOS net beats B&H on the same WF 12/3/3 test windows; else
    COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness from frozen prior campaigns: C103 is the sign-REVERSAL (binary
Markov transition) PROBABILITY family (P(flip | prev sign)), unconditional on
magnitude.  C106 is trailing dispersion of four UNCONDITIONAL sign-transition
SHARES (uu/dd/ud/du after-up/after-down).  C104 is the level sign-count
imbalance; C105 its trailing dispersion.  C101/C102 are sign-conditioned
return-value autocorrelations.  C100 is turning-point/run-length rate.
C126 is sign-run length.  C107 conditions the flip probability on the PRIOR
BAR's |return| magnitude regime (above/below trailing median) and uses the
high-vs-low magnitude reversal-probability difference/logratio/absdiff/high
level -- a magnitude-conditioned reversal asymmetry, not a sign-conditioned
probability and not an unconditional transition-share dispersion.  NOT the
legacy Kaufman ER C107, NOT overnight-intraday C108, NOT CUSUM C109, NOT
C101-C106, NOT volume/entropy/fractal/other reserved families.
real_data_only=true; fabricated_data=false.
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
W_BASE = 24                 # C107: prior-bar magnitude-regime window (bars)
MIN_PERIODS_MEDIAN = 8      # C107: trailing median min_periods
MEASURES = ("mag_flip_diff", "mag_flip_logratio", "mag_flip_absdiff",
            "mag_flip_high")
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
PLACEBO_SEED = 20261735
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
FAMILY = ("price_only_cross_sectional_magnitude_conditioned_sign_reversal_"
          "asymmetry_dispersion_shock_mean_reversion")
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


def _sign_state(r: np.ndarray) -> np.ndarray:
    """s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return)."""
    s = np.sign(np.asarray(r, dtype=np.float64))
    s[~np.isfinite(s)] = 0.0
    return s


# ------------------------------------------- magnitude-conditioned flip asymmetry
def _magnitude_regime(r: np.ndarray, w: int = W_BASE,
                     min_periods: int = MIN_PERIODS_MEDIAN) -> np.ndarray:
    """Causal prior-bar magnitude regime g_i[u] in {0,1}.

    g_i[u] = 1{|r_i[u]| > trailing median of |r_i| over [u-w+1, u]} with
    min_periods=min_periods (g=0 when the median is NaN/insufficient).  This
    is the window used by g_i[t-1] in the pre-registered specification
    ([t-W, t-1] for the index u=t-1).  NaN |r| -> g=0; t=0 -> g=0.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("_magnitude_regime expects a 2-D matrix")
    absr = np.abs(r)
    med = (pd.DataFrame(absr.T)
           .rolling(w, min_periods=min_periods)
           .median()
           .to_numpy(dtype=np.float64)
           .T)
    g = ((absr > med) & np.isfinite(med) & np.isfinite(absr))
    return g.astype(np.float64)


def magnitude_conditional_flip_measures_from_r(
        r: np.ndarray, L: int, w: int = W_BASE,
        min_periods: int = MIN_PERIODS_MEDIAN,
        eps: float = XS_EPS) -> dict:
    """C107 magnitude-conditioned sign-reversal asymmetry measures.

    r: (n_assets, n_bars) raw log-returns.  For each outer lookback L and
    trailing window [t-L+1, t] (t>=L):
        flip_t = 1{s_t != s_{t-1}}
        F_hi = sum(flip_t * g_{t-1}) / sum(g_{t-1}) over the window
        F_lo = sum(flip_t * (1-g_{t-1})) / sum(1-g_{t-1}) over the window
        denom==0 -> 0.0
        mag_flip_diff     = F_hi - F_lo
        mag_flip_logratio = log((F_hi+eps)/(F_lo+eps))
        mag_flip_absdiff  = |F_hi - F_lo|
        mag_flip_high     = F_hi
    require >=1 valid high/low denominator else 0.0; NaN only for t<L (no
    interior/gap NaN); finite (possibly 0.0) for t>=L.  Returns a dict keyed by
    the four measure names in MEASURES for this lookback L; callers embed L in
    the panel key f"{m}_L{L}".
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("magnitude_conditional_flip_measures_from_r expects "
                         "a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    s = _sign_state(r)
    flip = np.zeros((n_assets, n_bars), dtype=np.float64)
    flip[:, 1:] = (s[:, 1:] != s[:, :-1]).astype(np.float64)
    g = _magnitude_regime(r, w=w, min_periods=min_periods)
    gprev = np.empty_like(g)
    gprev[:, 0] = 0.0
    gprev[:, 1:] = g[:, :-1]

    def _cumsum0(a: np.ndarray) -> np.ndarray:
        return np.concatenate([np.zeros((n_assets, 1)),
                               np.cumsum(a, axis=1)], axis=1)

    num_hi = _cumsum0(flip * gprev)
    den_hi = _cumsum0(gprev)
    num_lo = _cumsum0(flip * (1.0 - gprev))
    den_lo = _cumsum0(1.0 - gprev)
    t_vals = np.arange(L, n_bars)          # first valid t = L
    a_vals = t_vals - L + 1                # inclusive window start index
    # window sum over [t-L+1, t]: cumsum index t+1 minus index a_vals
    n_hi = num_hi[:, t_vals + 1] - num_hi[:, a_vals]
    d_hi = den_hi[:, t_vals + 1] - den_hi[:, a_vals]
    n_lo = num_lo[:, t_vals + 1] - num_lo[:, a_vals]
    d_lo = den_lo[:, t_vals + 1] - den_lo[:, a_vals]
    ok_hi = d_hi > 0
    ok_lo = d_lo > 0
    safe_hi = np.where(ok_hi, d_hi, 1.0)
    safe_lo = np.where(ok_lo, d_lo, 1.0)
    f_hi = np.where(ok_hi, n_hi / safe_hi, 0.0)
    f_lo = np.where(ok_lo, n_lo / safe_lo, 0.0)
    f_hi = np.where(np.isfinite(f_hi), f_hi, 0.0)
    f_lo = np.where(np.isfinite(f_lo), f_lo, 0.0)
    diff = f_hi - f_lo
    out["mag_flip_diff"][:, L:] = diff
    out["mag_flip_logratio"][:, L:] = np.log(
        (f_hi + eps) / (f_lo + eps))
    out["mag_flip_absdiff"][:, L:] = np.abs(diff)
    out["mag_flip_high"][:, L:] = f_hi
    return out
# ------------------------------------------------------- z-scoring / positions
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