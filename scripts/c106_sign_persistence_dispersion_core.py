#!/usr/bin/env python3
"""
C106 shared statistical core -- PRICE-ONLY CROSS-SECTIONAL RAW-RETURN
SIGN-PERSISTENCE (SIGN-TRANSITION SHARE) DISPERSION SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C105)
------------------------------------------------------------------------
C106 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m
USDT-M perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.

Per-bar sign-transition indicators for t>=1 over finite & nonzero r_t and r_{t-1}
(denom_t = 1{s_t!=0 and s_{t-1}!=0}):

    uu_t = 1{s_t>0 and s_{t-1}>0}   (up-after-up)
    dd_t = 1{s_t<0 and s_{t-1}<0}   (down-after-down)
    ud_t = 1{s_t>0 and s_{t-1}<0}   (flip up-after-down)
    du_t = 1{s_t<0 and s_{t-1}>0}   (flip down-after-up)

Four base shares over trailing window [t-L+1, t] (t>=L):
    uu_share = n_uu/denom, dd_share = n_dd/denom,
    ud_share = n_ud/denom, du_share = n_du/denom;
denom==0 -> 0.0.  The base share series is finite for every t>=1 (truncated
window at the panel start) with NaN only at t=0.

Outer lookback L in {60,120,240,480,960,1920}: population std of each base
share series over the trailing window [t-L+1, t] (t>=L); require >=2 finite
base values and nonzero variance, else 0.0; NaN only for t<L (finite, possibly
0.0, for t>=L; no interior/gap NaN).  Four measures:
    uu_share_std_L, dd_share_std_L, ud_share_std_L, du_share_std_L.
Higher measure => fade extremity (SHORT high / LONG low, dollar-neutral).

Per bar: cross-sectional z across 10 assets, then causal trailing z over
ZLB=2016 bars; NaN-score bars flat.  Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i
(seed 20261734, per-asset offsets), preserving marginal/NaN pattern and
destroying serial/sign-clustering structure.

Pre-registered grid (exactly 2592 configs):
    4 measures x {dev, placebo} x 6 lookbacks x 3 rebalances x 3 fees
    x 3 slips x 2 cost variants = 2592.  WF 12/3/3 by calendar month.
    Cost slices {0,5,10,20,40}bps (fee=slip, taker).  Fail-closed edge rule:
    oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0
    AND OOS net beats B&H on the same WF 12/3/3 test windows; else
    COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness from frozen prior campaigns: C93 = RAW returns realized-semivariance
asymmetry (2nd moment); C94 = signed third moment; C95 = signed fourth moment;
C96 = fractional moment p=1.5; C97 = signed fractional moment p=0.5; C98 =
cross-sectional median/MAD deviation of raw returns; C99 = raw-return
covariance-eigenvalue dominant-mode loading extremity; C100 = raw-return
turning-point / constant-sign run-length extremity; C101 = raw-return
SIGN-CONDITIONED autocorrelation conditioned on the CURRENT bar's sign s_u
(Pearson corr of r_{u-1}, r_u); C102 = raw-return SIGN-CONDITIONED autocorrelation
conditioned on the PREVIOUS bar's sign s_{u-1}.  C105 = trailing dispersion of
the SIGN-COUNT-IMBALANCE base (n_up vs n_down bar counts).  C106 is trailing
dispersion of the SIGN-TRANSITION SHARE base (uu/dd/ud/du after-up/after-down
conditional transition SHARES over a window) -- a different statistic: it is
the dispersion of the per-bar transition STRUCTURE (conditional on the previous
sign), not a bar-count imbalance and not a transition probability per se.
C103 is the sign-REVERSAL (binary Markov transition) PROBABILITY family;
C106 measures the trailing DISPERSION of the four conditional transition SHARES,
not the transition probability itself.  C61/C141 measure SIGN RUN-LENGTH
(duration of constant-sign runs); C106 measures transition-share dispersion.
C104 is the level sign-count imbalance; C105 its dispersion; C106 the
transition-share dispersion.  C90/C91/C92 are beta-neutral residual families;
C89 is a scalar return-correlation regime; the LEGACY C101 return-moments /
extremes block is a stale excluded lineage on the old 26208-bar campaign290
panel -- NOT this transition-share-dispersion family on the C70 panel.
NOT the excluded entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-Fisher/
RQA-LZC-path-sig/HFD/corr-dim/OPTE/volume stats/fractal-Hurst-DFA-DMA/
copula-tail-dep/realized-semivariance-asymmetry/candlestick range-position
lineages, and NOT the excluded close_within_range C98 lineage.  NOT the
legacy c106_vwapdev_rank shock-MR lineage on campaign290.
"""
from __future__ import annotations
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
W_BASE = 0  # C106: no inner base window; the share window is the outer L
MEASURES = ("uu_share_std", "dd_share_std", "ud_share_std", "du_share_std")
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
PLACEBO_SEED = 20261734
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
FAMILY = "price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion"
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


# ------------------------------------------- sign-transition-share dispersion
def _transition_share_series(r: np.ndarray, L: int) -> dict:
    """Per-bar uu/dd/ud/du sign-transition SHARES over trailing window
    [t-L+1, t] (truncated at the panel start so the series is finite for every
    t>=1), per asset.

    s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.
    For t>=1 with denom_t = 1{s_t!=0 and s_{t-1}!=0}:
        uu_t = 1{s_t>0 and s_{t-1}>0}   (up-after-up)
        dd_t = 1{s_t<0 and s_{t-1}<0}   (down-after-down)
        ud_t = 1{s_t>0 and s_{t-1}<0}   (flip up-after-down)
        du_t = 1{s_t<0 and s_{t-1}>0}   (flip down-after-up)
    share_c[t] = n_c([max(1,t-L+1),t]) / denom([max(1,t-L+1),t]); denom==0 ->
    0.0.  Returns dict of four (n_assets, n_bars) float64 arrays; index 0 is
    0.0 (no transition at t=0).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("_transition_share_series expects a 2-D "
                         "(n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {k: np.zeros((n_assets, n_bars), dtype=np.float64)
           for k in ("uu", "dd", "ud", "du")}
    if n_bars < 2:
        return out
    s = _sign_state(r)
    cur = s[:, 1:]      # s_t, t=1..T-1
    prev = s[:, :-1]    # s_{t-1}, t=1..T-1
    valid = (cur != 0.0) & (prev != 0.0)
    uu = valid & (cur > 0) & (prev > 0)
    dd = valid & (cur < 0) & (prev < 0)
    ud = valid & (cur > 0) & (prev < 0)
    du = valid & (cur < 0) & (prev > 0)

    def cum(m):
        c = np.cumsum(m.astype(np.float64), axis=1)
        return np.concatenate([np.zeros((n_assets, 1)), c], axis=1)

    cuu, cdd, cud, cdu, cden = (cum(uu), cum(dd), cum(ud), cum(du), cum(valid))
    t_vals = np.arange(1, n_bars)          # bar index t (transition index t-1)
    hi = t_vals                            # exclusive transition index = t
    lo = np.maximum(0, t_vals - L)         # inclusive transition index = t-L

    def wsum(c):
        return c[:, hi] - c[:, lo]

    n_uu, n_dd, n_ud, n_du = wsum(cuu), wsum(cdd), wsum(cud), wsum(cdu)
    denom = wsum(cden)
    ok = denom > 0
    safe = np.where(ok, denom, 1.0)
    shares = {"uu": n_uu / safe, "dd": n_dd / safe,
              "ud": n_ud / safe, "du": n_du / safe}
    for k, v in shares.items():
        v = np.where(np.isfinite(v), v, 0.0)
        out[k][:, 1:] = v
    return out


def transition_dispersion_measures_from_r(r: np.ndarray, L: int,
                                   eps: float = XS_EPS) -> dict:
    """C106 trailing dispersion of the sign-transition-share base.

    r: (n_assets, n_bars) raw log-returns.  For each outer lookback L and
    trailing window [t-L+1, t] (t>=L) of the per-bar uu/dd/ud/du share series
    (finite for t>=1, NaN at t=0):
        uu_share_std_L = population std of uu_share over [t-L+1,t]
        dd_share_std_L = population std of dd_share over [t-L+1,t]
        ud_share_std_L = population std of ud_share over [t-L+1,t]
        du_share_std_L = population std of du_share over [t-L+1,t]
    require >=2 finite base values and nonzero variance, else 0.0.  NaN only
    for t<L (no interior/gap NaN); finite (possibly 0.0) for t>=L.  Returns a
    dict keyed by the four measure names in MEASURES for this lookback L;
    callers embed L in the panel key f"{m}_L{L}".
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("_transition_dispersion_measures expects a 2-D matrix")
    n_assets, n_bars = r.shape
    shares = _transition_share_series(r, L)
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    for k in ("uu", "dd", "ud", "du"):
        b = shares[k]
        c1 = np.concatenate([np.zeros((n_assets, 1)),
                             np.cumsum(b, axis=1)], axis=1)
        c2 = np.concatenate([np.zeros((n_assets, 1)),
                             np.cumsum(b * b, axis=1)], axis=1)
        t_vals = np.arange(L, n_bars)      # t>=L (first valid index)
        a_vals = t_vals - L + 1
        s1 = c1[:, t_vals + 1] - c1[:, a_vals]
        s2 = c2[:, t_vals + 1] - c2[:, a_vals]
        mean = s1 / float(L)
        var = s2 / float(L) - mean * mean
        var = np.where(np.isfinite(var), np.maximum(var, 0.0), 0.0)
        std = np.sqrt(var)
        std = np.where(std > 0.0, std, 0.0)
        out[f"{k}_share_std"][:, L:] = std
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
