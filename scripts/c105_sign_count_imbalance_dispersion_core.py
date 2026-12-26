#!/usr/bin/env python3
"""
C105 shared statistical core -- PRICE-ONLY CROSS-SECTIONAL RAW-RETURN
SIGN-COUNT-IMBALANCE DISPERSION SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C102)
------------------------------------------------------------------------
C105 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m
USDT-M perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return).  Per
lookback L in {60,120,240,480,960,1920} and trailing window [t-L+1, t]
(t>=L-1): n_up = #bars with r>0 (finite), n_down = #bars with r<0 (finite),
denom = n_up+n_down:

    sci_up_share = n_up / denom
    sci_down_share = n_down / denom
    sci_imb = (n_up - n_down) / denom
    sci_abs_imb = |sci_imb|

If denom == 0 (no signed bars in the window), the affected measure is set to
0.0 so every measure is finite for t>=L-1 with NaN only for t<L-1 (no
interior/gap NaN).  Higher measure => fade extremity (SHORT high / LONG low,
dollar-neutral): a strong up-count imbalance (sci_imb>0) is faded SHORT, a
down-count imbalance faded LONG, and the absolute imbalance (sci_abs_imb) is
faded as magnitude.

Per bar: cross-sectional z across the 10 assets, then causal trailing z over
ZLB=2016 bars; NaN-score bars flat.  Eight DEV signals = 4 measures x {real,
iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i
(seed 20261733, per-asset offsets), preserving marginal/NaN pattern and
destroying serial/sign-clustering structure.

Pre-registered grid (exactly 2592 configs):
    8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants
    = 2592.  WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps
    (fee=slip, taker).  Fail-closed edge rule: oos_edge_proven=true IFF
    exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the
    same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness from frozen prior campaigns: C93 = RAW returns realized-semivariance
asymmetry (2nd moment); C94 = signed third moment; C95 = signed fourth moment;
C96 = fractional moment p=1.5; C97 = signed fractional moment p=0.5; C98 =
cross-sectional median/MAD deviation of raw returns; C99 = raw-return
covariance-eigenvalue dominant-mode loading extremity; C100 = raw-return
turning-point / constant-sign run-length extremity; C101 = raw-return
SIGN-CONDITIONED autocorrelation conditioned on the CURRENT bar's sign s_u
(Pearson corr of r_{u-1}, r_u); C102 = raw-return SIGN-CONDITIONED autocorrelation
conditioned on the PREVIOUS bar's sign s_{u-1}.  C105 is NOT autocorrelation of
return VALUES at all and NOT a conditional transition probability: it is a
BAR-COUNT SIGN IMBALANCE (n_up vs n_down over the trailing window), a different
statistic (unconditional bar-count shares/imbalance vs real-valued return
correlation or a sign-flip probability).  C61/C141 measure SIGN RUN-LENGTH
(duration of constant-sign runs); C105 measures a NET BAR-COUNT IMBALANCE over
a window, not a run duration and not a per-step transition probability.  C103
is the prior sign-REVERSAL (binary Markov transition) PROBABILITY family; C105
is the BAR-COUNT IMBALANCE family and is distinct from it.  C90/C91/C92 are
beta-neutral residual families; C89 is a scalar return-correlation regime; the
LEGACY C101 return-moments/extremes family is a stale excluded lineage on the
old 26208-bar campaign290 panel -- NOT this sign-count-imbalance family on the
C70 panel.  NOT the excluded entropy/vol/autocorr/sign/two-sample
JSD-Wasserstein-Fisher/RQA-LZC-path-sig/HFD/corr-dim/OPTE/volume stats/
fractal-Hurst-DFA-DMA/copula-tail-dep/realized-semivariance-asymmetry/
candlestick range-position lineages, and NOT the legacy close_within_range C98
lineage.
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
W_BASE = 24
MEASURES = ("sci_imb_std", "sci_abs_imb_std", "sci_up_share_std",
             "sci_down_share_std")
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
PLACEBO_SEED = 20261733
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
FAMILY = "price_only_cross_sectional_raw_return_sign_count_imbalance_dispersion_shock_mean_reversion"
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


# --------------------------------------------------- sign-count imbalance measures
def _sci_counts_for_window(r: np.ndarray, L: int) -> dict:
    """Vectorized bar-count sign-imbalance counts over trailing window
    [t-L+1, t], per asset, for all t >= L-1.

    r: (n_assets, T) raw log-returns.  Returns dict with cumulative-window-sum
    arrays (n_assets, n_valid_t) for:
      n_up   = # bars with r > 0 (finite)
      n_down = # bars with r < 0 (finite)
      n_flat = # bars with r == 0 (finite)
    Zero/NaN bars are excluded from the signed counts but n_flat is reported
    for transparency.  All NaN for t < L-1.
    """
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    finite = np.isfinite(r)
    up = finite & (r > 0.0)
    dn = finite & (r < 0.0)
    flat = finite & (r == 0.0)

    def win_sum(m):
        cnt = np.cumsum(m.astype(np.float64), axis=1)
        cnt_p = np.concatenate([np.zeros((n_assets, 1)), cnt], axis=1)
        t_vals = np.arange(L - 1, T)
        a_vals = t_vals - L + 1
        # inclusive window [t-L+1, t]: cnt_p[:, t+1] - cnt_p[:, t-L+1]
        return cnt_p[:, t_vals + 1] - cnt_p[:, a_vals]

    if T < L:
        empty = np.full((n_assets, 0), np.nan, dtype=np.float64)
        return {"n_up": empty, "n_down": empty, "n_flat": empty}
    return {"n_up": win_sum(up), "n_down": win_sum(dn), "n_flat": win_sum(flat)}


def sci_measures_from_r(r: np.ndarray, L: int,
                        eps: float = XS_EPS) -> dict:
    """Causal sign-count-imbalance measures.

    r: (n_assets, n_bars) raw log-returns.  For each lookback L and trailing
    window [t-L+1, t] (t>=L-1): n_up = #bars with r>0, n_down = #bars with
    r<0, denom = n_up+n_down:

        sci_up_share = n_up / denom
        sci_down_share = n_down / denom
        sci_imb = (n_up - n_down) / denom
        sci_abs_imb = |sci_imb|

    If denom == 0 (no signed bars in the window), the affected measure is
    set to 0.0 so every measure is finite for t>=L-1 -- NaN only for
    t<L-1, no interior/gap NaN.  All four are per-asset arrays.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("sci_measures_from_r expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    c = _sci_counts_for_window(r, L)
    if c["n_up"].shape[1] == 0:
        return out
    n_up = c["n_up"]
    n_down = c["n_down"]
    denom = n_up + n_down
    ok = denom > 0
    safe = np.where(ok, denom, 1.0)
    sci_up_share = np.where(ok, n_up / safe, 0.0)
    sci_down_share = np.where(ok, n_down / safe, 0.0)
    sci_imb = np.where(ok, (n_up - n_down) / safe, 0.0)
    sci_abs_imb = np.abs(sci_imb)
    sci_up_share = np.where(np.isfinite(sci_up_share), sci_up_share, 0.0)
    sci_down_share = np.where(np.isfinite(sci_down_share), sci_down_share, 0.0)
    sci_imb = np.where(np.isfinite(sci_imb), sci_imb, 0.0)
    sci_abs_imb = np.where(np.isfinite(sci_abs_imb), sci_abs_imb, 0.0)
    out["sci_up_share"][:, L - 1:] = sci_up_share
    out["sci_down_share"][:, L - 1:] = sci_down_share
    out["sci_imb"][:, L - 1:] = sci_imb
    out["sci_abs_imb"][:, L - 1:] = sci_abs_imb
    return out


# ------------------------------------------- sign-count-imbalance dispersion
def _sci_base_series_from_r(r: np.ndarray, W: int) -> dict:
    """Inner base series (W-bar bar-count sign counts) per asset.

    r: (n_assets, n_bars) raw log-returns.  Returns dict with four full
    (n_assets, n_bars) arrays:
      sci_imb, sci_abs_imb, sci_up_share, sci_down_share
    where each value at t uses the trailing window [t-W+1, t] (t>=W-1) with
    n_up=#bars r>0, n_down=#bars r<0, denom=n_up+n_down, and 0.0 when
    denom==0.  NaN only for t<W-1 (no interior/gap NaN).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("_sci_base_series_from_r expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {k: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for k in ("sci_imb", "sci_abs_imb", "sci_up_share", "sci_down_share")}
    if n_bars < W:
        return out
    c = _sci_counts_for_window(r, W)
    if c["n_up"].shape[1] == 0:
        return out
    n_up, n_down = c["n_up"], c["n_down"]
    denom = n_up + n_down
    ok = denom > 0
    safe = np.where(ok, denom, 1.0)
    imb = np.where(ok, (n_up - n_down) / safe, 0.0)
    up = np.where(ok, n_up / safe, 0.0)
    down = np.where(ok, n_down / safe, 0.0)
    abs_imb = np.abs(imb)
    for arr in (imb, up, down, abs_imb):
        arr[:] = np.where(np.isfinite(arr), arr, 0.0)
    start = W - 1
    out["sci_imb"][:, start:] = imb
    out["sci_abs_imb"][:, start:] = abs_imb
    out["sci_up_share"][:, start:] = up
    out["sci_down_share"][:, start:] = down
    return out


def sci_dispersion_measures_from_r(r: np.ndarray, L: int, W: int = 24,
                                  eps: float = XS_EPS) -> dict:
    """C105 trailing dispersion of the inner W-bar sign-count-imbalance base.

    r: (n_assets, n_bars) raw log-returns.  Inner base window W=24 produces
    sci_imb_w, sci_abs_imb_w, sci_up_share_w, sci_down_share_w per asset per
    bar (0.0 when the inner denom is 0).  For each outer lookback L and
    trailing window [t-L+1, t] of that base series (t >= W-1+L-1):
      sci_imb_std_L          = population std of sci_imb_w
      sci_abs_imb_std_L      = population std of sci_abs_imb_w
      sci_up_share_std_L     = population std of sci_up_share_w
      sci_down_share_std_L   = population std of sci_down_share_w
    require >=2 finite base values and nonzero variance, else 0.0.  NaN only
    for t < W-1+L-1 (no interior/gap NaN).  Returns a dict keyed by the four
    measure names in MEASURES (sci_imb_std etc.) for this lookback L; callers
    embed L in the panel key f"{m}_L{L}".
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("sci_dispersion_measures_from_r expects a 2-D matrix")
    n_assets, n_bars = r.shape
    base = _sci_base_series_from_r(r, W)
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < W + L - 1:
        return out
    start = W - 1
    # base values in [start, n_bars) are all finite; rolling population std
    # over L of that series, aligned to original t = start + k, k >= L-1.
    tail = {k: v[:, start:] for k, v in base.items()}
    for k, b in tail.items():
        if b.shape[1] < L:
            continue
        c1 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(b, axis=1)], axis=1)
        c2 = np.concatenate([np.zeros((n_assets, 1)),
                             np.cumsum(b * b, axis=1)], axis=1)
        t_vals = np.arange(L - 1, b.shape[1])
        a_vals = t_vals - L + 1
        s1 = c1[:, t_vals + 1] - c1[:, a_vals]
        s2 = c2[:, t_vals + 1] - c2[:, a_vals]
        mean = s1 / float(L)
        var = s2 / float(L) - mean * mean
        var = np.where(np.isfinite(var), np.maximum(var, 0.0), 0.0)
        std = np.sqrt(var)
        std = np.where(std > 0.0, std, 0.0)
        # base key k (sci_imb etc.) -> dispersion measure key k+"_std"
        out[k + "_std"][:, start + L - 1:] = std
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
