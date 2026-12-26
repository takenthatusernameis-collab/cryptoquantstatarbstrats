#!/usr/bin/env python3
"""
C99 shared statistical core -- CROSS-SECTIONAL RAW-RETURN COVARIANCE-EIGENVALUE
/ DOMINANT-MODE LOADING EXTREMITY MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C98)
------------------------------------------------------------------------
C99 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from raw asset log-returns on the real C70 5m USDT-M
perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C98 own-return moment/fractional-moment families).
Per lookback L in {60,120,240,480,960,1920} and trailing window [t-L+1, t]:

    Sigma = sample covariance of the 10xL raw-return window (eps-regularized)
    lambda_1 >= ... >= lambda_10  (eigen-decomposition of Sigma)
    total = sum(lambda); eig_ratio = lambda_1 / total
    eig_pr = sum(lambda^2) / total^2                    (participation ratio)
    v_1 = leading eigenvector, sign-fixed (max-abs component positive)
    z_i = cross-sectionally standardized v_1 across the 10 assets (per bar),
          then causal trailing z over ZLB=2016 bars

Four measures {eig_ratio, eig_pr, eig_load_abs, eig_load_volnorm}:
    eig_ratio        = lambda_1 / total                 (scalar per bar)
    eig_pr           = sum(lambda^2) / total^2          (scalar per bar)
    eig_load_abs_i   = |z_i|                            (per asset)
    eig_load_volnorm_i = z_i / (trailing std of z_i over L + eps)  (per asset)

NaN for t<L-1, finite for t>=L-1; no interior/gap NaN.  Higher |loading| /
eig concentration => fade the dominant-mode extremity (SHORT high-loading /
LONG low-loading, dollar-neutral).  Per bar: cross-sectional z across the 10
assets, then causal trailing z over ZLB=2016 bars; NaN-score bars flat.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite r_i (seed 20261727, per-asset offsets),
preserving marginal/NaN pattern and destroying cross-asset serial/cross-sectional
structure.

Pre-registered grid (exactly 2592 configs):
    8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants
    = 2592.  WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps
    (fee=slip, taker).  Fail-closed edge rule: oos_edge_proven=true IFF
    exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the
    same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness from frozen prior campaigns: C93 = RAW returns realized-semivariance
asymmetry (2nd moment); C94 = signed third moment; C95 = signed fourth moment;
C96 = fractional moment p=1.5; C97 = signed fractional moment p=0.5; C98 =
cross-sectional median/MAD deviation of raw returns.  C99 uses the raw-return
COVARIANCE-EIGENVALUE structure (dominant eigenvalue concentration and leading
eigenvector loadings) -- no sign split, no power, no beta, no residual, no
median/MAD deviation.  C90/C91/C92 are beta-neutral residual families; C89 is a
scalar return-correlation regime; none is a price-only raw-return
covariance-eigenvalue dominant-mode loading extremity xsec mean-reversion
family.  NOT the excluded entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-
Fisher/RQA-LZC-path-sig/HFD/corr-dim/OPTE/volume stats/fractal-Hurst-DFA-DMA/
copula-tail-dep/realized-semivariance-asymmetry/candlestick range-position
lineages, and NOT the legacy close_within_range C98 lineage.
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
MEASURES = ("eig_ratio", "eig_pr", "eig_load_abs", "eig_load_volnorm")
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
PLACEBO_SEED = 20261727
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
FAMILY = "price_only_cross_sectional_raw_return_covariance_eigenvalue_dominant_mode_loading_extremity_mean_reversion"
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


def _rolling_std_finite(x: np.ndarray, window: int,
                        min_periods: int = 1) -> np.ndarray:
    """Row-wise rolling std over `window`, treating NaN as missing.

    x: (n_assets, n_bars).  Returns a (n_assets, n_bars) array of the rolling
    standard deviation computed only over finite values in each trailing window,
    requiring at least `min_periods` finite values.  std==0 is kept as 0.0
    (caller adds eps); NaN only where fewer than min_periods finite values exist
    in the window."""
    x = np.asarray(x, dtype=float)
    n_assets, n_bars = x.shape
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n_bars + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    c = cnt[:, idx] - cnt[:, lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd = np.sqrt(np.maximum(var, 0.0))
    sd = np.where(c >= min_periods, sd, np.nan)
    return sd


# -------------------------------------------- covariance-eigenvalue measures
def cov_eigen_measures_from_r(r: np.ndarray, L: int,
                              eps: float = XS_EPS) -> dict:
    """Causal raw-return covariance-eigenvalue dominant-mode loading measures.

    r: (n_assets, n_bars) raw log-returns.  For each lookback L and trailing
    window [t-L+1, t]:
        Sigma = sample covariance of the 10xL window (eps-regularized)
        lam_1 >= ... >= lam_10; total = sum(lam)
        eig_ratio = lam_1 / total; eig_pr = sum(lam^2) / total^2
        v_1 = leading eigenvector, sign-fixed (max-abs component positive)
        z_i = cross-sectional standardize of v_1 across assets (per bar)
        eig_load_abs_i = |z_i|
        eig_load_volnorm_i = z_i / (trailing std of z_i over L + eps)
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.  eig_ratio/eig_pr are
    per-bar scalars broadcast to every asset (cross-sectionally degenerate by
    construction -- they are concentration scalars, not per-asset loadings).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("cov_eigen_measures_from_r expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    z_store = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
    for t in range(L - 1, n_bars):
        win = r[:, t - L + 1:t + 1]  # (n_assets, L)
        mu = win.mean(axis=1, keepdims=True)
        centered = win - mu
        Sigma = (centered @ centered.T) / float(L - 1)
        Sigma = Sigma + eps * np.eye(n_assets)
        lam, vec = np.linalg.eigh(Sigma)
        lam = lam[::-1]            # descending
        vec = vec[:, ::-1]
        v1 = vec[:, 0]
        # sign-fix: make the max-abs component positive (deterministic)
        k = int(np.argmax(np.abs(v1)))
        if v1[k] < 0:
            v1 = -v1
        total = float(lam.sum())
        if total > 0.0:
            er = float(lam[0] / total)
            epr = float((lam * lam).sum() / (total * total))
        else:
            er = np.nan
            epr = np.nan
        vmean = float(v1.mean())
        vsd = float(v1.std())
        z = (v1 - vmean) / vsd if vsd > 0.0 else np.full(n_assets, np.nan)
        out["eig_ratio"][:, t] = er
        out["eig_pr"][:, t] = epr
        z_store[:, t] = z
    out["eig_load_abs"][:, :] = np.abs(z_store)
    # eig_load_volnorm: z_i divided by (trailing std of z_i over L + eps).
    # Rolling std with min_periods=1 stays finite for every t>=L-1 (z_i[t] is
    # finite there), so no interior/gap NaN.
    z_sd = _rolling_std_finite(z_store, L, min_periods=1)
    out["eig_load_volnorm"][:, :] = np.where(
        np.isfinite(z_store), z_store / (z_sd + eps), np.nan)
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
