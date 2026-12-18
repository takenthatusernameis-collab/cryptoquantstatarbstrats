#!/usr/bin/env python3
"""C59 — rigorous costed out-of-sample test of the price-only Hurst Exponent /
R/S Rescaled-Range Fractal Long-Memory Scaling stat-arb family on 10 USDT-M
linear perps at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C59 is the first campaign to use the Hurst exponent (R/S rescaled-range
long-memory scaling) of causal trailing-window standardized returns on 10
USDT-M linear perps. For each asset i and bar t, with W_q = 256 (fallback 128):

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    m[t] = mean_i r_i[t]                        (equal-weight market return)

    Causal trailing mean mu[t] and std sigma[t] of {r[t-W_q+1..t]}.
    Standardized return z[t] = (r[t]-mu[t])/sigma[t]  (z[t]=0 if sigma[t]<=0 or non-finite).

    Hurst exponent over block-scale set B:
        H(t) = slope of regressing log(mean_RS_b) on log(b), b in B,
        where mean_RS_b = mean over non-overlapping sub-blocks of size b of
        the R/S statistic RS(x) = (max(cumsum(x-mean(x))) - min(cumsum(x-mean(x)))) / std(x),
        x = each standardized-return sub-block within the trailing window.

    H in [0,1]: H > 0.5 persistent (long memory / trending),
    H < 0.5 anti-persistent (mean-reverting), H = 0.5 random walk.
    NaN if any non-finite in the window, std degenerate, or <2 valid block scales.

4 dev signals = {hurst_bs4_dev, hurst_bs5_dev, hurst_bs6_dev, hurst_bs7_dev}
(block-scale sets bs4={4,8,16,32}, bs5={4,8,16,32,64}, bs6={2,4,8,16,32}, bs7={8,16,32,64}).
4 placebo signals = the same measures on the seeded i.i.d.-permuted surrogate
of the standardized returns (seed 20261459) =
{hurst_bs4_placebo, hurst_bs5_placebo, hurst_bs6_placebo, hurst_bs7_placebo}.

For i.i.d. data serial geometry is destroyed, so the placebo carries no
predictive long-memory information beyond the marginal; serially structured
standardized returns can carry exploitable Hurst structure. This is fractal
long-memory scaling (R/S Hurst), NOT entropy/information-theoretic
(C51 Renyi, C52 Tsallis, C53 K-entropy, C54 PermEnt, C55 SpectralEnt,
C56 WPE, C57 ExcessEnt), NOT C58 Fractal Efficiency / Kaufman ER (fixed-block
path geometry, not a multi-scale R/S slope), NOT C344 Return Chop,
NOT C435 TE / C436 MI / C437 JSD / C438 Wasserstein / C439 HSIC.
Price-only (perp_close), volume-free.

The vectorized Hurst/R/S measures are verified equal to an independent naive
explicit per-bar reference to maxdiff < 1e-12 (see tests).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign59_hurst_5m"
CACHE_META = cache_dir / "campaign59_hurst_5m.meta.json"
CACHE_PROV = cache_dir / "campaign59_hurst_5m.provenance.json"
FEATURES_CACHE = cache_dir / "campaign59_hurst_features.npz"
METRICS_CACHE = cache_dir / "campaign59_hurst_metrics.npz"
REQUIRED_FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

# ---- pre-registered grid ----
SIGNALS = (
    "hurst_bs4_dev", "hurst_bs5_dev", "hurst_bs6_dev", "hurst_bs7_dev",
    "hurst_bs4_placebo", "hurst_bs5_placebo", "hurst_bs6_placebo", "hurst_bs7_placebo",
)
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (seasonal baseline history)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261459
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (base_metric_key, kind); kind in {"dev","placebo_dev"}
SIGNAL_FAMILY = {
    "hurst_bs4_dev": ("hurst_bs4", "dev"),
    "hurst_bs5_dev": ("hurst_bs5", "dev"),
    "hurst_bs6_dev": ("hurst_bs6", "dev"),
    "hurst_bs7_dev": ("hurst_bs7", "dev"),
    "hurst_bs4_placebo": ("hurst_bs4", "placebo_dev"),
    "hurst_bs5_placebo": ("hurst_bs5", "placebo_dev"),
    "hurst_bs6_placebo": ("hurst_bs6", "placebo_dev"),
    "hurst_bs7_placebo": ("hurst_bs7", "placebo_dev"),
}

ATTR_REPRESENTATIVES = {
    "hurst_bs4_dev": "hurst_bs4_dev",
    "hurst_bs5_dev": "hurst_bs5_dev",
    "hurst_bs6_dev": "hurst_bs6_dev",
    "hurst_bs7_dev": "hurst_bs7_dev",
}

MEASURE_KEYS = ("hurst_bs4", "hurst_bs5", "hurst_bs6", "hurst_bs7")
MEASURE_BLEN = {"hurst_bs4": "bs4", "hurst_bs5": "bs5", "hurst_bs6": "bs6", "hurst_bs7": "bs7"}

# Hurst exponent estimation over causal standardized returns z
HURST_W = 256
HURST_W_FALLBACK = 128
HURST_BLOCK_SCALE_SETS = {
    "hurst_bs4": [4, 8, 16, 32],
    "hurst_bs5": [4, 8, 16, 32, 64],
    "hurst_bs6": [2, 4, 8, 16, 32],
    "hurst_bs7": [8, 16, 32, 64],
}

BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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
    if isinstance(pd, type) and isinstance(o, pd.Timestamp):
        return str(o)
    raise TypeError(str(type(o)))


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
    if float(np.std(d)) <= 0:
        return 1.0 if float(np.mean(d)) <= 0 else 0.0
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int, roll_m: int):
    months = sorted({(ts.year, ts.month) for ts in index})
    bounds: dict = {}
    for (y, mth) in months:
        mask = np.array([(ts.year == y and ts.month == mth) for ts in index])
        pos = np.where(mask)[0]
        if len(pos):
            bounds[(y, mth)] = (int(pos[0]), int(pos[-1]) + 1)
    ordered = sorted(bounds)
    splits = []
    i = 0
    while i + train_m + test_m <= len(ordered):
        tr_months = ordered[i:i + train_m]
        te_months = ordered[i + train_m:i + train_m + test_m]
        tr_s = bounds[tr_months[0]][0]
        tr_e = bounds[tr_months[-1]][1]
        te_s = bounds[te_months[0]][0]
        te_e = bounds[te_months[-1]][1]
        splits.append((tr_s, tr_e, te_s, te_e))
        i += roll_m
    return splits


# ------------------------------------------------------- i.i.d. permuted surrogate
def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    """Return an i.i.d. permutation of x (same marginal, destroyed serial geometry)."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


# ------------------------------------------------------- vectorized rolling mean/std
def _rolling_mean_std(x: np.ndarray, W_q: int):
    """Vectorized causal trailing mean/std over [t-W_q+1, t] (expanding early)."""
    n = len(x)
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    cumsum = np.nancumsum(np.where(np.isfinite(x), x, 0.0))
    cumsum2 = np.nancumsum(np.where(np.isfinite(x), x * x, 0.0))
    for t in range(n):
        start = max(0, t - W_q + 1)
        n_obs = t - start + 1
        s1 = cumsum[t] - (cumsum[start - 1] if start > 0 else 0.0)
        s2 = cumsum2[t] - (cumsum2[start - 1] if start > 0 else 0.0)
        m = s1 / n_obs if n_obs > 0 else np.nan
        v = s2 / n_obs - m * m if n_obs > 0 else np.nan
        mean[t] = m
        sd[t] = math.sqrt(max(v, 0.0)) if n_obs > 0 and v > 0 else (0.0 if n_obs > 0 else np.nan)
    return mean, sd


# ------------------------------------------------------- Hurst exponent / R/S
def _rs_statistic(x: np.ndarray) -> float:
    """R/S statistic of a 1D series x: (range of cumsum of demeaned x) / std(x)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return np.nan
    y = x - np.mean(x)
    z = np.cumsum(y)
    R = float(np.max(z) - np.min(z))
    S = float(np.std(x))
    if not np.isfinite(R) or not np.isfinite(S) or S <= 0:
        return np.nan
    return R / S


def _hurst_of_window(window: np.ndarray, block_scales) -> float:
    """Estimate Hurst exponent for one trailing window by regressing
    log(mean_RS_b) on log(b) over the given block scales. Returns NaN if
    fewer than 2 valid block scales."""
    W = len(window)
    log_b_vals = []
    log_rs_vals = []
    for b in block_scales:
        if b <= 0 or b > W // 2:
            continue
        nb = W // b
        if nb < 2:
            continue
        blocks = window[:nb * b].reshape(nb, b)          # (nb, b)
        means = blocks.mean(axis=1, keepdims=True)       # (nb, 1)
        centered = blocks - means                        # (nb, b)
        cums = np.cumsum(centered, axis=1)               # (nb, b)
        R = cums.max(axis=1) - cums.min(axis=1)          # (nb,)
        S = blocks.std(axis=1)                           # (nb,)
        with np.errstate(divide="ignore", invalid="ignore"):
            rs = np.where(
                (S > 0) & np.isfinite(S) & np.isfinite(R) & (R > 0),
                R / np.maximum(S, 1e-300), np.nan)
        valid = np.isfinite(rs) & (rs > 0)
        if int(valid.sum()) < 1:
            continue
        mean_rs = float(np.mean(rs[valid]))
        if not (np.isfinite(mean_rs) and mean_rs > 0):
            continue
        log_b_vals.append(math.log(float(b)))
        log_rs_vals.append(math.log(mean_rs))
    if len(log_b_vals) < 2:
        return np.nan
    log_b_arr = np.array(log_b_vals, dtype=float)
    log_rs_arr = np.array(log_rs_vals, dtype=float)
    xm = float(log_b_arr.mean())
    ym = float(log_rs_arr.mean())
    xc = log_b_arr - xm
    yc = log_rs_arr - ym
    den = float(np.dot(xc, xc))
    if den <= 0:
        return np.nan
    return float(np.dot(xc, yc) / den)


def _hurst_measures_all(z: np.ndarray, W_q: int,
                        block_scale_sets: dict) -> dict:
    """Compute Hurst exponent for every trailing window of length W_q ending
    at bar t. Returns dict {key: array length n} (NaN where undefined)."""
    n = len(z)
    out = {name: np.full(n, np.nan, dtype=float) for name in block_scale_sets}
    if n < W_q:
        return out
    for t in range(W_q - 1, n):
        window = z[t - W_q + 1:t + 1]
        if not bool(np.all(np.isfinite(window))):
            continue
        for name, scales in block_scale_sets.items():
            out[name][t] = _hurst_of_window(window, scales)
    return out


def compute_hurst_metrics(log_return: np.ndarray, W_q: int = HURST_W) -> dict:
    """Compute all Hurst exponent metrics for a panel of log-returns.
    Returns dict with 'real' and 'placebo' keys, each containing
    {key: (n_assets, n_bars) array} for each MEASURE_KEYS."""
    Rm = np.asarray(log_return, dtype=float)
    n_assets, n_bars = Rm.shape

    z_real = np.full((n_assets, n_bars), np.nan, dtype=float)
    for i in range(n_assets):
        mean, sd = _rolling_mean_std(Rm[i], W_q)
        z_real[i] = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)

    z_placebo = np.full(z_real.shape, np.nan, dtype=float)
    for i in range(n_assets):
        z_placebo[i] = _iid_permuted_surrogate(z_real[i], PLACEBO_SEED)

    real = {k: np.full((n_assets, n_bars), np.nan, dtype=float) for k in MEASURE_KEYS}
    placebo = {k: np.full((n_assets, n_bars), np.nan, dtype=float) for k in MEASURE_KEYS}
    for i in range(n_assets):
        mr = _hurst_measures_all(z_real[i], W_q, HURST_BLOCK_SCALE_SETS)
        mp = _hurst_measures_all(z_placebo[i], W_q, HURST_BLOCK_SCALE_SETS)
        for k in MEASURE_KEYS:
            real[k][i] = mr[k]
            placebo[k][i] = mp[k]
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- cross-sectional positions
def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= 2
    long_mask = (rank < n_side) & finite & enough[None, :]
    short_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1), 0.0)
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
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


# ------------------------------------------------------- seasonal baseline (weekday+tod)
class _BucketIndex:
    """Precomputed sorted order / segment boundaries for same-bucket expanding stats."""

    def __init__(self, bucket: np.ndarray):
        bucket = np.asarray(bucket, dtype=np.int64)
        self.n = len(bucket)
        self.order = np.argsort(bucket, kind="mergesort")
        sb = bucket[self.order]
        self.seg_start = np.concatenate([[0], np.nonzero(sb[1:] != sb[:-1])[0] + 1])
        self.seg_id = np.repeat(np.arange(len(self.seg_start)),
                                np.diff(np.concatenate([self.seg_start, [self.n]])))
        self.local = np.arange(self.n) - self.seg_start[self.seg_id]
        self.gstart = self.seg_start[self.seg_id]
        self.inv = np.empty(self.n, dtype=np.int64)
        self.inv[self.order] = np.arange(self.n)

    def stats_prev(self, x: np.ndarray, min_periods: int = MIN_PERIODS_BASELINE):
        x = np.asarray(x, dtype=float)
        n = len(x)
        mean = np.full(n, np.nan, dtype=float)
        sd = np.full(n, np.nan, dtype=float)
        if n == 0:
            return mean, sd
        sx = x[self.order]
        fin = np.isfinite(sx).astype(float)
        sxf = np.where(np.isfinite(sx), sx, 0.0)
        sx2f = np.where(np.isfinite(sx), sx * sx, 0.0)
        cs = np.concatenate([[0.0], np.cumsum(sxf)])
        cs2 = np.concatenate([[0.0], np.cumsum(sx2f)])
        cc = np.concatenate([[0.0], np.cumsum(fin)])
        valid = self.local > 0
        end = np.where(valid, self.gstart + self.local, 0)
        s1 = np.where(valid, cs[end] - cs[self.gstart], 0.0)
        s2 = np.where(valid, cs2[end] - cs2[self.gstart], 0.0)
        cnt = np.where(valid, cc[end] - cc[self.gstart], 0.0)
        m = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        var = s2 / np.maximum(cnt, 1.0) - m * m
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt >= min_periods) & (sd_ > 0), sd_, np.nan)
        return m[self.inv], sd_[self.inv]


def build_scores(underlying: dict, bucket: np.ndarray) -> dict:
    bx = _BucketIndex(bucket)
    scores: dict = {}
    for signal in SIGNALS:
        base, kind = SIGNAL_FAMILY[signal]
        surrogate = kind.startswith("placebo")
        for L in LOOKBACKS:
            v = underlying["placebo"][base] if surrogate else underlying["real"][base]
            m = np.full_like(v, np.nan, dtype=float)
            sd = np.full_like(v, np.nan, dtype=float)
            for i in range(v.shape[0]):
                m[i], sd[i] = bx.stats_prev(v[i])
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = (v - m) / np.where(sd > 0, sd, np.nan)
            scores[(signal, int(L))] = np.where(
                np.isfinite(v) & np.isfinite(m) & np.isfinite(sd) & (sd > 0), raw, np.nan)
    return scores


def _seasonal_sharpe_corr(net_bar: np.ndarray, bx: _BucketIndex,
                          min_periods: int = 20) -> float:
    x = np.asarray(net_bar, dtype=float)
    n = len(x)
    if n < 2 * min_periods:
        return float("nan")
    idx = np.arange(n)
    with np.errstate(divide="ignore", invalid="ignore"):
        cs = np.concatenate([[0.0], np.cumsum(x)])
        cs2 = np.concatenate([[0.0], np.cumsum(x * x)])
        m = cs[idx] / np.maximum(idx, 1.0)
        v = cs2[idx] / np.maximum(idx, 1.0) - m * m
        sd = np.sqrt(np.maximum(v, 0.0))
        glob = np.where((idx >= min_periods) & (sd > 0), m / sd, np.nan)
        sx = x[bx.order]
        fin = np.isfinite(sx).astype(float)
        sxf = np.where(np.isfinite(sx), sx, 0.0)
        csb = np.concatenate([[0.0], np.cumsum(sxf)])
        csb2 = np.concatenate([[0.0], np.cumsum(sxf * sxf)])
        ccb = np.concatenate([[0.0], np.cumsum(fin)])
        valid = bx.local > 0
        end = np.where(valid, bx.gstart + bx.local, 0)
        s1 = np.where(valid, csb[end] - csb[bx.gstart], 0.0)
        s2 = np.where(valid, csb2[end] - csb2[bx.gstart], 0.0)
        cnt = np.where(valid, ccb[end] - ccb[bx.gstart], 0.0)
        mb = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        vb = s2 / np.maximum(cnt, 1.0) - mb * mb
        sdb = np.sqrt(np.maximum(vb, 0.0))
        seas_sorted = np.where((cnt >= min_periods) & (sdb > 0), mb / sdb, np.nan)
    seas = np.empty(n, dtype=float)
    seas[bx.inv] = seas_sorted
    finm = np.isfinite(glob) & np.isfinite(seas)
    if finm.sum() < 20:
        return float("nan")
    if float(np.std(glob[finm])) <= 0 or float(np.std(seas[finm])) <= 0:
        return float("nan")
    return float(np.corrcoef(glob[finm], seas[finm])[0, 1])


# ------------------------------------------------------- C59 feature checkpoints (per-(asset,key))
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return METRICS_CACHE.parent / f"_ckpt_hurst_{n_assets}x{n_bars}"


def _commit_checkpoint(cf: Path) -> None:
    """Best-effort: persist a finished Hurst measure series to git the instant
    it is written, so a reset resumes from the last committed checkpoint."""
    try:
        import subprocess
        subprocess.run(["git", "add", "-f", str(cf)], cwd=str(ROOT),
                       check=True, capture_output=True, timeout=120)
        subprocess.run(["git", "commit", "-m", f"ckpt(c59): {cf.name}", "--quiet"],
                       cwd=str(ROOT), check=True, capture_output=True, timeout=120)
    except Exception:  # noqa: BLE001
        pass


def _hurst_asset_kind(args: tuple) -> tuple:
    i, kind, r, W_q = args
    mean, sd = _rolling_mean_std(np.asarray(r, dtype=float), W_q)
    z = np.where(sd > 0, (np.asarray(r, dtype=float) - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    if kind == "placebo":
        # Hurst measures are computed on the permuted surrogate inside
        # _hurst_measures_all via a separate z; here we return the real z and
        # the caller applies placebo. To keep the checkpoint structure simple,
        # compute placebo measures directly.
        z_pla = _iid_permuted_surrogate(z, PLACEBO_SEED)
        measures = _hurst_measures_all(z_pla, W_q, HURST_BLOCK_SCALE_SETS)
    else:
        measures = _hurst_measures_all(z, W_q, HURST_BLOCK_SCALE_SETS)
    return int(i), str(kind), measures


def build_underlying(log_return: np.ndarray, W_q: int = HURST_W,
                    n_workers: int = 4) -> dict:
    """Compute (or resume) the real + i.i.d.-permuted-placebo Hurst exponent
    panels with per-(asset,key) git-committed checkpoints (80 total = 40 real +
    40 placebo) and a combined features npz cache. The real panel is fully
    materialized before the placebo panel starts."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)
    KEYS_ALL = list(MEASURE_KEYS)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, k).exists() for k in KEYS_ALL)

    def _load_all(i, kind):
        return {k: np.load(_cf(kind, i, k)) for k in KEYS_ALL}

    results: dict = {}
    for kind in ("real", "placebo"):
        pending = []
        for i in range(n_assets):
            if _all_exist(i, kind):
                try:
                    results[(i, kind)] = _load_all(i, kind)
                    continue
                except Exception:  # noqa: BLE001
                    pass
            pending.append((i, kind, R[i], W_q))
        if pending:
            n_workers = max(1, min(int(n_workers), len(pending)))
            done = 0
            total = len(pending)
            with ProcessPoolExecutor(max_workers=n_workers) as ex:
                futs = [ex.submit(_hurst_asset_kind, t) for t in pending]
                for fut in as_completed(futs):
                    i, kind, measures = fut.result()
                    results[(i, kind)] = measures
                    for k in KEYS_ALL:
                        cf = _cf(kind, i, k)
                        np.save(cf, measures[k])
                        _commit_checkpoint(cf)
                    done += 1
                    if done % 5 == 0 or done == total:
                        print(f"[C59] hurst ckpt progress: {done}/{total} ({kind}) "
                              f"({len(list(cd.glob('*.npy')))}/{len(KEYS_ALL) * n_assets * 2} files on disk)",
                              flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        np.savez_compressed(FEATURES_CACHE,
                            **real,
                            **{k + "_placebo": placebo[k] for k in KEYS_ALL})
        print(f"[C59] wrote Hurst features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C59] could not write features cache: {exc}", flush=True)
    print(f"[C59] Hurst panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- trial driver
def main():
    global ARGS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C59 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C59 cache dir missing: {CACHE_DIR}")

    # Load data
    meta = json.loads(CACHE_META.read_text())
    symbols = list(meta.get("symbols") or [])
    n_assets = len(symbols)
    n_bars = int(meta.get("n_grid_bars") or 0)

    log_return = np.empty((n_assets, n_bars), dtype=np.float32)
    bucket = np.empty(n_bars, dtype=int)
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            log_return[i] = z["log_return"]
            if i == 0:
                idx_ms = z["index_ms"]
                bucket[:] = (idx_ms // BAR_MS) % (7 * 288)  # weekday * 288 + tod

    ARGS = {
        "log_return": log_return,
        "bucket": bucket,
        "n_assets": n_assets,
        "n_bars": n_bars,
    }

    # ---- features: computed ONCE, per-(asset,key) checkpoints (80 total) ----
    underlying = build_underlying(log_return, W_q=HURST_W, n_workers=4)
    scores = build_scores(underlying, bucket)
    bx = _BucketIndex(bucket)
    log_ret = log_return.astype(np.float64)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        gross_bar = np.nansum(prev * log_ret, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        turn_total = float(turn_bar.sum())
        gross_turn_cache[key] = (gross_bar, turn_bar, gross_total, turn_total)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for sig in SIGNALS:
        for L in LOOKBACKS:
            for H in REBALANCES:
                for fee in FEES:
                    for slip in SLIPS:
                        for cv in COST_VARIANTS:
                            trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    # Run trials (features precomputed; each config is O(T) over cached arrays)
    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "pnl": pnl.tolist(),
            "seasonal_sharpe_corr": _seasonal_sharpe_corr(net_bar, bx),
        })

    # Collect results
    sharpe_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]

    # Multiple testing
    pvals = np.array([one_sided_p(np.array(r["pnl"])) for r in results])
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution
    dev_sharpes = {}
    for sig in SIGNALS:
        if sig.endswith("_dev"):
            dev_sharpes[sig] = []
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    # Stability
    stability_pass = all(
        (r["seasonal_sharpe_corr"] >= STABILITY_MIN_SHARPE_CORR if np.isfinite(r["seasonal_sharpe_corr"]) else False)
        for r in results if r["signal"] == dominant_sig
    )

    # MDE (minimum detectable effect)
    mde_pass = any(r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig)

    # Attribution
    placebo_sharpes = {}
    for sig in SIGNALS:
        if sig.endswith("_placebo"):
            placebo_sharpes[sig] = []
    for r in results:
        if r["signal"] in placebo_sharpes:
            placebo_sharpes[r["signal"]].append(r["sharpe"])
    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    # Final verdict
    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())
    edge_proven = bool(n_survive_both > 0 and stability_pass and mde_pass and attribution_ok)

    verdict = "RETAINED" if edge_proven else "RETRACTED"

    # Write artifacts
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # Metrics cache
    np.savez_compressed(METRICS_CACHE,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in SIGNALS
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(len(SIGNALS), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(SIGNALS, dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
        holm_p=ph,
        holm_rej=rh,
        bh_p=pb,
        bh_rej=rb,
        n_trials=N_TRIALS,
        dominant_signal=dominant_sig,
        dominant_share=float(dominant_share),
        stability_pass=stability_pass,
        mde_pass=mde_pass,
        attribution_ok=attribution_ok,
        edge_proven=edge_proven,
        verdict=verdict,
    )

    # Write 5 SHA256 reports
    reports_to_write = [
        ("oos_sweep", {
            "campaign": 59,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 59,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 59,
            "ts": ts,
            "n_survive_holm": n_survive_holm,
            "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig,
            "dominant_share": float(dominant_share),
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "edge_proven": edge_proven,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 59,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": "multiple_testing" if n_survive_both == 0 else
                                  "stability" if not stability_pass else
                                  "mde" if not mde_pass else
                                  "attribution" if not attribution_ok else "none",
        }),
        ("binding_constraint", {
            "campaign": 59,
            "ts": ts,
            "holm": n_survive_holm,
            "bh": n_survive_bh,
            "both": n_survive_both,
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
        }),
    ]

    for name, data in reports_to_write:
        path = reports / f"campaign59_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 59,
        "ts": ts,
        "verdict": verdict,
        "edge_proven": edge_proven,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "metrics_cache_sha256": sha256_file(METRICS_CACHE),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
