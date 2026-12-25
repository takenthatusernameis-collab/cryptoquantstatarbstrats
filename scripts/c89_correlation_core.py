#!/usr/bin/env python3
"""C89 shared statistical core -- CROSS-SECTIONAL CORRELATION-REGIME shock mean
reversion.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C88)
------------------------------------------------------------------------
C89 trades causal trailing CROSS-SECTIONAL pairwise-correlation deviations on
the real price-only 5m USDT-M perp panel.  For each asset i and evaluation bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)

For every unordered pair (i,j), the trailing Pearson correlation over window L:

    corr_ij[t] = corr( r_i[t-L+1..t], r_j[t-L+1..t] )

Each asset i aggregates its correlations to the other n_assets-1 names into four
causal measures over L:

    corr_avg[t] = mean_j!=i corr_ij[t]
    corr_min[t] = min_j!=i corr_ij[t]
    corr_max[t] = max_j!=i corr_ij[t]
    corr_std[t] = population std over j!=i of corr_ij[t]

Each measure level is z-scored against its own causal trailing ZLB window
(168h = 2016 bars) to form the signal.  Cross-sectionally, assets with the
strongest positive deviation are SHORT and the strongest negative deviation are
LONG (fade / short top, long bottom), rebalanced every H bars, positions shifted
t -> t+1 (causal).  Eight DEV signals = 4 measures x {real, iid-permuted-
placebo}; the placebo is a per-asset iid permutation of the finite log-return
values (distinct deterministic seed per asset), preserving each asset's marginal
and the warm-up NaN pattern while destroying contemporaneous cross-asset
correlation structure.

This is distinct from C88 (time-series lag-k serial-correlation of returns /
squared returns), C87 (trailing full-return dispersion: MAD/IQR/range), C86
(downside/negative-part min(r,0) risk), C85 (ES/CVaR tail mean), C84 (realized
skew/kurt), C83 (realized quarticity), C82 (realized-kernel volatility), C81
(realized volatility), C80 (OHLC range vol), C79 (bipower variation), C78
(sign-run-length), C77 (lag-1 sign continuation), C76 (market-model residual
RETURN), C75 (linear-detrend residual), C74 (range-position), C72/C73 (volume
skewness), C70/C71 (volume dispersion), and all quote-volume/legacy blocks.  It
is price-only (perp_close), volume-free, causal, and uses no network/resampling/
fabrication.

Pre-registered grid (exactly 2592 configs):
    8 signals (4 measures x dev/placebo) x 6 lookbacks {60,120,240,480,960,1920}
    x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
    {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.
WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps (fee=slip, taker).
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows.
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
MEASURES = ("corr_avg", "corr_min", "corr_max", "corr_std")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)      # bars -> trailing correlation window L
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
REBALANCES = (1, 4, 12)                          # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12                              # 168h at 5m = 2016 bars
PLACEBO_SEED = 20261471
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

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"


# ---------------------------------------------------------------- hashing/io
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


# ------------------------------------------------------- multiple testing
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
    """Per-asset iid permutation of finite log-returns (each asset uses its own
    deterministic seed offset).  Preserves each row's marginal/NaN pattern and
    destroys contemporaneous cross-asset correlation while keeping the panel
    grid/finite pattern identical."""
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# ------------------------------------------------- cross-sectional correlation core
def rolling_corr_features(x: np.ndarray, L: int,
                         chunk: int = 1024) -> dict[str, np.ndarray]:
    """Causal trailing cross-sectional pairwise-correlation aggregates.

    x is the (n_assets, n_bars) matrix of finite log returns (common grid, no
    gaps).  For window L and each asset i, the four measures over the n_assets-1
    peers j != i are:

        corr_avg[t] = mean_j corr_ij[t]
        corr_min[t] = min_j corr_ij[t]
        corr_max[t] = max_j corr_ij[t]
        corr_std[t] = population std_j corr_ij[t]

    corr_ij[t] is the Pearson correlation of r_i, r_j over the trailing L bars.
    NaN for t < L-1 (warm-up), finite for t >= L-1; no interior/gap NaN.  All
    pairs share the same warm-up because the panel is gap-free.  The rolling sums
    are cumsum-based (O(n_pairs * n_bars) per L), with the pair loop keeping peak
    memory bounded; `chunk` is accepted for API symmetry and does not change the
    result.
    """
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("rolling_corr_features expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = x.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_assets < 2 or n_bars < L:
        return out
    if not np.isfinite(x).all():
        raise ValueError("rolling_corr_features requires a finite, gap-free panel")
    del chunk  # kept for API symmetry; computation is fully vectorized

    # per-asset rolling sums of r and r^2 over the trailing L bars
    cs1 = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                          np.cumsum(x, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                          np.cumsum(x * x, axis=1)], axis=1)
    t = np.arange(L - 1, n_bars, dtype=np.int64)          # valid bar indices
    S1 = cs1[:, t + 1] - cs1[:, t + 1 - L]                # (n_assets, len(t))
    S2 = cs2[:, t + 1] - cs2[:, t + 1 - L]
    mean1 = S1 / float(L)
    var1 = S2 / float(L) - mean1 * mean1
    std1 = np.sqrt(np.maximum(var1, 0.0))                  # (n_assets, len(t))

    n_pairs = n_assets * (n_assets - 1) // 2
    sum_c = np.zeros((n_assets, len(t)), dtype=np.float64)
    sumsq_c = np.zeros((n_assets, len(t)), dtype=np.float64)
    min_c = np.full((n_assets, len(t)), np.inf, dtype=np.float64)
    max_c = np.full((n_assets, len(t)), -np.inf, dtype=np.float64)
    cnt_c = np.zeros((n_assets, len(t)), dtype=np.float64)

    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            p = x[i] * x[j]
            cs_p = np.concatenate([[0.0], np.cumsum(p)])
            Sxy = cs_p[t + 1] - cs_p[t + 1 - L]
            cov = Sxy / float(L) - mean1[i] * mean1[j]
            denom = std1[i] * std1[j]
            ok = denom > 0
            c = np.full(len(t), np.nan, dtype=np.float64)
            np.divide(cov, denom, out=c, where=ok)
            c = np.clip(c, -1.0, 1.0)
            good = ok & np.isfinite(c)
            # accumulate per asset (symmetric pair)
            sum_c[i] += np.where(good, c, 0.0)
            sum_c[j] += np.where(good, c, 0.0)
            sumsq_c[i] += np.where(good, c * c, 0.0)
            sumsq_c[j] += np.where(good, c * c, 0.0)
            np.minimum(min_c[i], np.where(good, c, np.inf), out=min_c[i])
            np.maximum(max_c[i], np.where(good, c, -np.inf), out=max_c[i])
            np.minimum(min_c[j], np.where(good, c, np.inf), out=min_c[j])
            np.maximum(max_c[j], np.where(good, c, -np.inf), out=max_c[j])
            cnt_c[i] += good.astype(np.float64)
            cnt_c[j] += good.astype(np.float64)

    n_valid = np.maximum(cnt_c, 1.0)
    mean_c = sum_c / n_valid
    var_c = sumsq_c / n_valid - mean_c * mean_c
    std_c = np.sqrt(np.maximum(var_c, 0.0))
    out["corr_avg"][:, t] = mean_c
    out["corr_min"][:, t] = np.where(cnt_c > 0, min_c, np.nan)
    out["corr_max"][:, t] = np.where(cnt_c > 0, max_c, np.nan)
    out["corr_std"][:, t] = np.where(cnt_c > 0, std_c, np.nan)
    # corr_avg requires n_pairs valid; if some pair was degenerate, mean over
    # valid peers is still the intended causal aggregate.
    return out


# ------------------------------------------------------- rolling z / positions
def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware)."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    mean = np.full(n, np.nan, dtype=np.float64)
    sd = np.full(n, np.nan, dtype=np.float64)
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
    score = np.asarray(score, dtype=np.float64)
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(np.float64)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= (2 * n_side)
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=np.float64)
    n_long = long_mask.sum(axis=0).astype(np.float64)
    n_short = short_mask.sum(axis=0).astype(np.float64)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1.0), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1.0), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    flat = (n_long == 0) | (n_short == 0)
    desired[:, flat] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=np.float64)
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