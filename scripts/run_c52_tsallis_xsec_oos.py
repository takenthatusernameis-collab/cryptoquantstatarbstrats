#!/usr/bin/env python3
"""C52 — rigorous costed out-of-sample test of the price-only Tsallis Entropy
stat-arb family on 10 USDT-M linear perps at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
---------------------------------------------------------------
C52 is the first campaign to use Tsallis Entropy (q-deformed generalization of
Shannon) of causal trailing-window standardized returns on 10 USDT-M perps.
For each asset i and bar t, with W_q = 256 (fallback 128):

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    m[t] = mean_i r_i[t]                        (equal-weight market return)

    Causal trailing mean mu[t] and std sigma[t] of {r[t-W_q+1..t]}.
    Standardized return z[t] = (r[t]-mu[t])/sigma[t]  (z[t]=0 if sigma[t]<=0 or non-finite).

    For order q>0, q!=1: bin the z window into B=10 equal-width bins,
    probabilities p_i = count_i/W, Tsallis S_q = (1/(q-1)) * (1 - sum_i p_i^q);
    NaN if window degenerate/non-finite/sigma<=0 or sum p_i^q>=1.

4 dev signals = {tsallis_q05_dev, tsallis_q2_dev, tsallis_q4_dev, tsallis_asym_dev}
(q=0.5,W256; q=2,W256; q=4,W128; q=2 up-minus-down on clipped z).
4 placebo signals = the same Tsallis-entropy measures on the seeded i.i.d.-permuted
surrogate of the standardized returns (seed 20261452) =
{tsallis_q05_placebo, tsallis_q2_placebo, tsallis_q4_placebo, tsallis_asym_placebo}.

The vectorized Tsallis-entropy measures are verified equal to an independent naive
explicit reference to maxdiff < 1e-12 (see tests). Price-only (perp_close),
volume-free. q-deformed log (1-x)/(q-1) of power sum -- NOT C51 Renyi
(log-sum-power/(1-alpha) histogram), NOT C447 SampEn (-ln(A/B) conditional count,
self-pairs excluded), NOT C448 DispEnt (symbolic class patterns), NOT C449 FuzzyEn
(continuous fuzzy-similarity log-ratio), NOT C450 ApEn (self-included Phi^m-Phi^(m+1)),
NOT C349 permutation entropy.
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
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign52_tsallis_5m"
CACHE_META = cache_dir / "campaign52_tsallis_5m.meta.json"
CACHE_PROV = cache_dir / "campaign52_tsallis_5m.provenance.json"
METRICS_CACHE = cache_dir / "campaign52_tsallis_metrics.npz"
REQUIRED_FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

# ---- pre-registered grid ----
SIGNALS = (
    "tsallis_q05_dev", "tsallis_q2_dev", "tsallis_q4_dev", "tsallis_asym_dev",
    "tsallis_q05_placebo", "tsallis_q2_placebo", "tsallis_q4_placebo", "tsallis_asym_placebo",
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
PLACEBO_SEED = 20261452
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
              len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (base_metric_key, kind); kind in {"dev","placebo_dev"}
SIGNAL_FAMILY = {
    "tsallis_q05_dev": ("tsallis_q05", "dev"),
    "tsallis_q2_dev": ("tsallis_q2", "dev"),
    "tsallis_q4_dev": ("tsallis_q4", "dev"),
    "tsallis_asym_dev": ("tsallis_asym", "dev"),
    "tsallis_q05_placebo": ("tsallis_q05", "placebo_dev"),
    "tsallis_q2_placebo": ("tsallis_q2", "placebo_dev"),
    "tsallis_q4_placebo": ("tsallis_q4", "placebo_dev"),
    "tsallis_asym_placebo": ("tsallis_asym", "placebo_dev"),
}

ATTR_REPRESENTATIVES = {
    "tsallis_q05_dev": "tsallis_q05_dev",
    "tsallis_q2_dev": "tsallis_q2_dev",
    "tsallis_q4_dev": "tsallis_q4_dev",
    "tsallis_asym_dev": "tsallis_asym_dev",
}

TSALLIS_KEYS = ("tsallis_q05", "tsallis_q2", "tsallis_q4", "tsallis_asym")
TSALLIS_Q = {"tsallis_q05": 0.5, "tsallis_q2": 2.0, "tsallis_q4": 4.0, "tsallis_asym": 2.0}
TSALLIS_W = 256
TSALLIS_W_FALLBACK = 128
TSALLIS_W_K128 = 128
TSALLIS_B = 10  # number of equal-width bins per window
EPS = 1e-12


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
    """i.i.d. permutation of x: same marginal distribution (the values themselves,
    reordered), serial geometry destroyed. NaN positions stay NaN. Deterministic
    seed. The placebo operates on the real return-derived standardized series
    (never market data, never fabricated), preserving the marginal of z while
    destroying its temporal/dependence geometry — the correct null for a
    Tsallis Entropy information strategy."""
    n = len(x)
    out = np.full(n, np.nan, dtype=float)
    fin = np.isfinite(x)
    k = int(fin.sum())
    if k < 2:
        return out
    xf = np.asarray(x[fin], dtype=float)
    rng = np.random.default_rng(int(seed))
    perm = rng.permutation(k)
    out[fin] = xf[perm]
    return out


# ------------------------------------------------------- same-(TOD x DOW) bucket helpers
def _bucket_of(index_ms: np.ndarray) -> np.ndarray:
    secs = index_ms // 1000
    tod = ((secs % 86400) // 300).astype(np.int64)
    idx = pd.DatetimeIndex(pd.to_datetime(index_ms, unit="ms", utc=True))
    weekday = idx.day_of_week.to_numpy(dtype=np.int64)  # Mon=0..Sun=6
    return weekday * 288 + tod  # 0..2015


def _same_bucket_stats_1d(bucket: np.ndarray, x: np.ndarray, window, min_periods: int):
    """Trailing (or expanding when window is None) same-bucket mean/std of x over
    strictly-previous observations. NaN unless count>=min_periods and std>0."""
    n = len(bucket)
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    if n == 0:
        return mean, sd
    order = np.argsort(bucket, kind="mergesort")
    sb = bucket[order]
    sx = np.asarray(x, dtype=float)[order]
    seg_start = np.concatenate([[0], np.nonzero(sb[1:] != sb[:-1])[0] + 1])
    seg_id = np.repeat(np.arange(len(seg_start)), np.diff(np.concatenate([seg_start, [n]])))
    local = np.arange(n) - seg_start[seg_id]
    fin = np.isfinite(sx).astype(float)
    sxf = np.where(np.isfinite(sx), sx, 0.0)
    sx2f = np.where(np.isfinite(sx), sx * sx, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(sxf)])
    cs2 = np.concatenate([[0.0], np.cumsum(sx2f)])
    cc = np.concatenate([[0.0], np.cumsum(fin)])
    if window is None:
        gstart = seg_start[seg_id]
        gend = seg_start[seg_id] + local
    else:
        win_start_local = np.maximum(local - int(window), 0)
        gstart = seg_start[seg_id] + win_start_local
        gend = seg_start[seg_id] + local
    cnt = cc[gend] - cc[gstart]
    s1 = cs[gend] - cs[gstart]
    s2 = cs2[gend] - cs2[gstart]
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        var = s2 / np.maximum(cnt, 1.0) - m * m
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt >= min_periods) & (sd_ > 0), sd_, np.nan)
    inv = np.empty(n, dtype=np.int64)
    inv[order] = np.arange(n)
    return m[inv], sd_[inv]


def _same_bucket_stats(bucket: np.ndarray, x: np.ndarray, window, min_periods: int):
    n_assets, n_b = x.shape
    out_m = np.full_like(x, np.nan, dtype=float)
    out_s = np.full_like(x, np.nan, dtype=float)
    for i in range(n_assets):
        out_m[i], out_s[i] = _same_bucket_stats_1d(bucket, x[i], window, min_periods)
    return out_m, out_s


# ------------------------------------------------------- rolling mean/std
def _rolling_mean_std(r: np.ndarray, W_q: int):
    """Causal trailing mean/std of r over window [t-W_q+1, t] (expanding for the
    first W_q-1 bars). Returns (mean, std, count). Population std (ddof=0).
    NaN-aware: window is NaN if it contains ANY NaN."""
    T = len(r)
    mean = np.full(T, np.nan, dtype=float)
    sd = np.full(T, np.nan, dtype=float)
    cnt = np.zeros(T, dtype=float)
    fin = np.isfinite(r)
    idx = np.arange(T)
    gstart = np.maximum(idx - (W_q - 1), 0)
    window_len = idx + 1 - gstart
    cf = np.concatenate([[0.0], np.cumsum(fin.astype(float))])
    cnt_finite = cf[idx + 1] - cf[gstart]
    window_all_finite = (cnt_finite == window_len)
    cnt[:] = window_len
    CH = 4096
    pre = idx < (W_q - 1)
    if pre.any():
        ts = np.where(pre & window_all_finite)[0]
        for t in ts:
            w = r[:t + 1]
            mean[t] = float(np.mean(w))
            sd[t] = float(np.std(w, ddof=0))
    full = np.where((idx >= (W_q - 1)) & window_all_finite)[0]
    if len(full):
        Wq_ar = np.arange(W_q)
        for c0 in range(0, len(full), CH):
            c1 = min(c0 + CH, len(full))
            ts = full[c0:c1]
            starts = ts - W_q + 1
            win = r[starts[:, None] + Wq_ar[None, :]]
            mean[ts] = win.mean(axis=1)
            sd[ts] = win.std(axis=1, ddof=0)
    return mean, sd, cnt


# ------------------------------------------------------- Tsallis Entropy kernel
def _tsallis_window_len(key: str, W_q: int) -> int:
    """Trailing-window length: the k128 variant (tsallis_q4) uses a fixed 128-bar
    window; the other variants follow W_q (256 in production)."""
    if key == "tsallis_q4":
        return TSALLIS_W_K128
    return int(W_q)


def _tsallis_s_q(counts: np.ndarray, W: int, q: float) -> float:
    """Tsallis entropy S_q = (1/(q-1)) * (1 - sum_i p_i^q) where
    p_i = count_i / W. Only non-zero probabilities contribute."""
    p = counts / float(W)
    p_pos = p[p > 0]
    if len(p_pos) == 0:
        return float('nan')
    sum_p_q = float(np.sum(np.power(p_pos, q)))
    if sum_p_q >= 1.0 or not np.isfinite(sum_p_q):
        return float('nan')
    return (1.0 / (q - 1.0)) * (1.0 - sum_p_q)


def _tsallis_s_q_matrix(counts_matrix: np.ndarray, W: int, q: float) -> np.ndarray:
    """Vectorized Tsallis S_q for each row of a counts matrix (n_rows, B)."""
    p = counts_matrix / float(W)
    p_pos = np.where(p > 0, p, 0.0)
    sum_p_q = np.sum(np.power(p_pos, q), axis=1)
    out = np.full(counts_matrix.shape[0], np.nan, dtype=float)
    valid = (sum_p_q < 1.0) & np.isfinite(sum_p_q)
    out[valid] = (1.0 / (q - 1.0)) * (1.0 - sum_p_q[valid])
    return out


def _tsallis_series_for_asset_key(z_asset: np.ndarray, W_q: int, key: str,
                                  q: float, B: int = TSALLIS_B) -> np.ndarray:
    """Tsallis-Entropy series (T,) for ONE asset's standardized return series
    z_asset and ONE base key. Efficient batched kernel: chunked vectorized
    per-window histograms via np.bincount/sliding_window_view, chunk <=512
    windows. NaN where t<W, any non-finite in the trailing window,
    sigma(window)<=0 or sum(p_i^q)>=1."""
    z_asset = np.asarray(z_asset, dtype=float)
    T = len(z_asset)
    out = np.full(T, np.nan, dtype=float)
    W = _tsallis_window_len(key, W_q)
    if T < W or W < 2:
        return out

    CHUNK = 512  # chunk size for vectorized per-window histograms

    for t0 in range(W - 1, T, CHUNK):
        t1 = min(t0 + CHUNK, T)
        ts = np.arange(t0, t1)
        valid_ts = []
        windows = []
        sds = []

        for t in ts:
            window = z_asset[t - W + 1:t + 1]
            if not np.isfinite(window).all():
                continue
            sd = float(np.std(window, ddof=0))
            if not np.isfinite(sd) or sd <= 0.0:
                continue
            valid_ts.append(t)
            windows.append(window)
            sds.append(sd)

        if not valid_ts:
            continue

        valid_ts = np.array(valid_ts, dtype=int)
        windows = np.array(windows, dtype=float)      # (n_valid, W)
        sds = np.array(sds, dtype=float)              # (n_valid,)

        n_valid = windows.shape[0]

        # Per-window equal-width binning into B bins
        wmin = windows.min(axis=1, keepdims=True)     # (n_valid, 1)
        wmax = windows.max(axis=1, keepdims=True)     # (n_valid, 1)
        wrange = wmax - wmin                          # (n_valid, 1)
        wrange = np.where(wrange <= 0, 1.0, wrange)   # avoid div by zero (degenerate -> sd already filtered)

        # Normalized bin index in [0, B]
        norm = (windows - wmin) / wrange * float(B)   # (n_valid, W)
        bins = np.clip(np.floor(norm).astype(np.int64), 0, B - 1)  # (n_valid, W)

        # Vectorized histogram per window via bincount with row offsets
        offsets = np.arange(n_valid, dtype=np.int64)[:, None] * B  # (n_valid, 1)
        flat_bins = (bins + offsets).ravel()                    # (n_valid * W,)
        hist = np.bincount(flat_bins, minlength=n_valid * B).reshape(n_valid, B)  # (n_valid, B)

        s_q = _tsallis_s_q_matrix(hist, W, q)  # (n_valid,)

        for j, t in enumerate(valid_ts):
            if np.isfinite(s_q[j]):
                out[t] = float(s_q[j])

    return out


def _tsallis_one_asset_key(args):
    """Multiprocessing worker: compute one Tsallis Entropy series for one
    (asset index, base key). Returns (i, key, series(T,))."""
    i, key, z_asset, W_q, q = args
    return (int(i), str(key),
            _tsallis_series_for_asset_key(np.asarray(z_asset, dtype=float), int(W_q), str(key), float(q)))


def _tsallis_asym_series(z_asset: np.ndarray, W_q: int, q: float = 2.0,
                          B: int = TSALLIS_B) -> np.ndarray:
    """Tsallis asymmetric: q up-minus-down on clipped z."""
    T = len(z_asset)
    out = np.full(T, np.nan, dtype=float)
    W = W_q
    if T < W:
        return out

    CHUNK = 512

    for t0 in range(W - 1, T, CHUNK):
        t1 = min(t0 + CHUNK, T)
        ts = np.arange(t0, t1)
        valid_ts = []
        windows = []
        sds = []

        for t in ts:
            window = z_asset[t - W + 1:t + 1]
            if not np.isfinite(window).all():
                continue
            sd = float(np.std(window, ddof=0))
            if not np.isfinite(sd) or sd <= 0.0:
                continue
            valid_ts.append(t)
            windows.append(window)
            sds.append(sd)

        if not valid_ts:
            continue

        valid_ts = np.array(valid_ts, dtype=int)
        windows = np.array(windows, dtype=float)
        sds = np.array(sds, dtype=float)

        n_valid = windows.shape[0]

        # Clip z to [-2*sd, 2*sd]
        clipped = np.clip(windows, -2.0 * sds[:, None], 2.0 * sds[:, None])

        # Split into up (positive) and down (negative, as positive magnitudes)
        up = np.clip(clipped, 0.0, None)
        down = np.clip(-clipped, 0.0, None)

        # Per-window binning for up and down
        def _s_for_matrix(mat):
            wmin = mat.min(axis=1, keepdims=True)
            wmax = mat.max(axis=1, keepdims=True)
            wrange = wmax - wmin
            wrange = np.where(wrange <= 0, 1.0, wrange)
            norm = (mat - wmin) / wrange * float(B)
            bins = np.clip(np.floor(norm).astype(np.int64), 0, B - 1)
            offsets = np.arange(n_valid, dtype=np.int64)[:, None] * B
            flat_bins = (bins + offsets).ravel()
            hist = np.bincount(flat_bins, minlength=n_valid * B).reshape(n_valid, B)
            return _tsallis_s_q_matrix(hist, W, q)

        s_up = _s_for_matrix(up)
        s_down = _s_for_matrix(down)

        for j, t in enumerate(valid_ts):
            if np.isfinite(s_up[j]) and np.isfinite(s_down[j]):
                out[t] = float(s_up[j] - s_down[j])

    return out


def compute_tsallis_metrics(log_return: np.ndarray, W_q: int = TSALLIS_W) -> dict:
    """Tsallis Entropy (q-deformed generalization of Shannon) for the full
    (n_assets, T) input matrix. Returns dict with matrices (n_assets, n_bars)
    for tsallis_q05, tsallis_q2, tsallis_q4, tsallis_asym (real) and the same four
    _placebo. NaN if t<W, any NaN/non-finite in window, sigma(window)<=0
    or sum(p_i^q)>=1. Matches the independent naive explicit reference
    (maxdiff < 1e-12) in tests.
    """
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in TSALLIS_KEYS}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in TSALLIS_KEYS}

    # Standardize each asset independently (causal trailing mean/std)
    z = np.full((n_assets, T), np.nan, dtype=float)
    for i in range(n_assets):
        mean, sd, _cnt = _rolling_mean_std(R[i], W_q)
        z[i] = np.where(sd > 0, (R[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)

    # Per-(asset,key) checkpointing
    ckpt_dir = METRICS_CACHE.parent / f"_ckpt_tsallis_{n_assets}x{T}"
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    def _ckpt_file(kind: str, i: int, key: str):
        return ckpt_dir / f"{kind}_{i}_{key}.npy"

    def _commit_checkpoint(cf) -> None:
        """Best-effort: persist a finished Tsallis series to git the instant it is
        written, so an environment reset resumes from the last committed checkpoint."""
        try:
            import subprocess
            subprocess.run(
                ["git", "add", "-f", str(cf)],
                cwd=str(ROOT), check=True, capture_output=True, timeout=120,
            )
            subprocess.run(
                ["git", "commit", "-m", f"ckpt(c52): {cf.name}", "--quiet"],
                cwd=str(ROOT), check=True, capture_output=True, timeout=120,
            )
        except Exception:  # noqa: BLE001
            pass

    def _run_pool(tasks: list, kind: str) -> dict:
        out: dict = {}
        pending = []
        for (i, key, z_i, w, q) in tasks:
            cf = _ckpt_file(kind, i, key)
            if cf.exists():
                try:
                    out[(i, key)] = np.load(cf)
                    continue
                except Exception:  # noqa: BLE001
                    pass
            pending.append((i, key, z_i, w, q))
        if pending:
            n_workers = min(4, len(pending))
            with ProcessPoolExecutor(max_workers=n_workers) as ex:
                futs = [ex.submit(_tsallis_one_asset_key, t) for t in pending]
                done = 0
                total = len(futs)
                for fut in as_completed(futs):
                    i, key, series = fut.result()
                    out[(i, key)] = series
                    np.save(_ckpt_file(kind, i, key), series)
                    _commit_checkpoint(_ckpt_file(kind, i, key))
                    done += 1
                    if done % 5 == 0 or done == total:
                        print(f"[C52] tsallis {kind} progress: {done}/{total} (asset,key) series done", flush=True)
        return out

    # Real signals
    tasks = []
    for i in range(n_assets):
        for key in TSALLIS_KEYS:
            q = TSALLIS_Q[key]
            if key == "tsallis_asym":
                cf = _ckpt_file("real", i, key)
                if cf.exists():
                    try:
                        real[key][i] = np.load(cf)
                        continue
                    except Exception:
                        pass
                series = _tsallis_asym_series(z[i], W_q, q=q)
                real[key][i] = series
                np.save(cf, series)
                _commit_checkpoint(cf)
            else:
                tasks.append((i, key, z[i], W_q, q))

    if tasks:
        results = _run_pool(tasks, "real")
        for i, key in [(i, key) for i in range(n_assets) for key in TSALLIS_KEYS if key != "tsallis_asym"]:
            real[key][i] = results[(i, key)]

    # Placebo: i.i.d.-permuted surrogate of z (per asset, same seed)
    z_pl = np.full((n_assets, T), np.nan, dtype=float)
    for i in range(n_assets):
        z_pl[i] = _iid_permuted_surrogate(z[i], PLACEBO_SEED)

    # Placebo signals
    tasks_pl = []
    for i in range(n_assets):
        for key in TSALLIS_KEYS:
            q = TSALLIS_Q[key]
            if key == "tsallis_asym":
                cf = _ckpt_file("placebo", i, key)
                if cf.exists():
                    try:
                        placebo[key][i] = np.load(cf)
                        continue
                    except Exception:
                        pass
                series = _tsallis_asym_series(z_pl[i], W_q, q=q)
                placebo[key][i] = series
                np.save(cf, series)
                _commit_checkpoint(cf)
            else:
                tasks_pl.append((i, key, z_pl[i], W_q, q))

    if tasks_pl:
        results_pl = _run_pool(tasks_pl, "placebo")
        for i, key in [(i, key) for i in range(n_assets) for key in TSALLIS_KEYS if key != "tsallis_asym"]:
            placebo[key][i] = results_pl[(i, key)]

    print(f"[C52] tsallis panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def build_underlying(bs: dict) -> dict:
    """Compute the causal per-bar Tsallis Entropy concept series (real +
    i.i.d.-permuted placebo) used by every signal. Returns dict with matrices
    (n_assets, n_bars): tsallis_q05, tsallis_q2, tsallis_q4, tsallis_asym (real)
    and the same four _placebo. Resumable via METRICS_CACHE."""
    n_assets = int(bs["n_assets"])
    n_bars = int(bs["n_bars"])
    log_return = np.asarray(bs["log_return"], dtype=float)
    KEYS_ALL = list(TSALLIS_KEYS) + [k + "_placebo" for k in TSALLIS_KEYS]

    if METRICS_CACHE.exists():
        try:
            with np.load(METRICS_CACHE) as zz:
                if all(k in zz.files and zz[k].shape == (n_assets, n_bars) for k in KEYS_ALL):
                    print(f"[C52] reusing cached tsallis metrics: {METRICS_CACHE}", flush=True)
                    real_c = {k: np.asarray(zz[k], dtype=float) for k in TSALLIS_KEYS}
                    placebo_c = {k: np.asarray(zz[k + "_placebo"], dtype=float) for k in TSALLIS_KEYS}
                    return {"real": real_c, "placebo": placebo_c}
        except Exception as exc:  # noqa: BLE001
            print(f"[C52] metrics cache unreadable ({exc}); recomputing", flush=True)

    real = {k: np.full((n_assets, n_bars), np.nan, dtype=float) for k in TSALLIS_KEYS}
    placebo = {k: np.full((n_assets, n_bars), np.nan, dtype=float) for k in TSALLIS_KEYS}

    W_q = TSALLIS_W
    underlying = compute_tsallis_metrics(log_return, W_q=W_q)
    for k in TSALLIS_KEYS:
        real[k] = underlying["real"][k]
        placebo[k] = underlying["placebo"][k]
    print(f"[C52] tsallis panel done ({n_assets} assets x {n_bars} bars)", flush=True)

    try:
        np.savez(METRICS_CACHE, **real, **{k + "_placebo": placebo[k] for k in TSALLIS_KEYS})
        print(f"[C52] wrote tsallis metrics cache: {METRICS_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C52] could not write metrics cache: {exc}", flush=True)

    return {"real": real, "placebo": placebo}


def build_scores(series: dict, bucket: np.ndarray) -> dict:
    """Compute causal score per (signal, seasonal_lookback).
    Returns {(signal, L): score(n_assets, n_bars)} shifted by 1 bar (causal).
    score = -(v - seasonal_mean) / seasonal_std."""
    scores: dict = {}
    for signal in SIGNALS:
        base, kind = SIGNAL_FAMILY[signal]
        surrogate = kind.startswith("placebo")
        for L in LOOKBACKS:
            v = series["placebo"][base] if surrogate else series["real"][base]
            m, sd = _same_bucket_stats(bucket, v, L, MIN_PERIODS_BASELINE)
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = -(v - m) / np.where(sd > 0, sd, np.nan)
            score = np.where((sd > 0) & np.isfinite(v) & np.isfinite(m) & np.isfinite(sd),
                             raw, np.nan)
            sc = np.full_like(score, np.nan)
            sc[:, 1:] = score[:, :-1]   # causal shift(1)
            scores[(signal, int(L))] = sc
    return scores


def verify_cache() -> tuple:
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C52 shard dir missing: {CACHE_DIR}")
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C52 meta missing: {CACHE_META}")
    meta_sha = sha256_file(CACHE_META)
    prov_sha = sha256_file(CACHE_PROV) if CACHE_PROV.exists() else None
    meta = json.loads(CACHE_META.read_text())
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        raise SystemExit("FATAL: dataset provenance flags not real_data_only/fabricated_data")
    if meta.get("executed_fills") is not False:
        raise SystemExit("FATAL: cache executed_fills must be false (model PnL only)")
    if meta.get("interval") != "5m":
        raise SystemExit(f"FATAL: cache interval must be 5m, got {meta.get('interval')}")
    if meta.get("network_ingest") is not False or meta.get("resample") is not False:
        raise SystemExit("FATAL: cache must be no-network, no-resample")
    if list(meta.get("fields") or []) != REQUIRED_FIELDS:
        raise SystemExit(f"FATAL: cache fields mismatch: {meta.get('fields')}")
    shard_sha_meta = meta.get("shard_sha256") or {}
    shard_bytes_meta = meta.get("shard_bytes") or {}
    per_asset = {}
    for s, expected in shard_sha_meta.items():
        sp = CACHE_DIR / f"{s}.npz"
        if not sp.exists():
            raise SystemExit(f"FATAL: shard missing: {sp}")
        if sha256_file(sp) != expected:
            raise SystemExit(f"FATAL: shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: shard byte size mismatch for {s}")
        if nbytes >= 100_000_000:
            raise SystemExit(f"FATAL: shard {s} exceeds 100 MB push limit")
        with np.load(sp) as z:
            per_asset[s] = {k: z[k] for k in z.files}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    if manifest_sha != meta.get("manifest_sha256"):
        raise SystemExit("FATAL: shard manifest sha256 mismatch")
    payload = {"symbols": list(meta.get("symbols") or []),
               "n_grid_bars": int(meta.get("n_grid_bars") or 0),
               "per_asset": per_asset}
    return payload, meta, manifest_sha, meta_sha, prov_sha


def build_series(payload: dict):
    symbols = list(payload.get("symbols") or [])
    n_assets = len(symbols)
    per_asset = payload.get("per_asset") or {}
    first = per_asset[symbols[0]]
    idx_ms = np.asarray(first["index_ms"], dtype="int64")
    index = pd.DatetimeIndex(pd.to_datetime(idx_ms, unit="ms", utc=True))
    n_b = len(index)
    if n_b == 0:
        raise SystemExit("FATAL: C52 common grid is empty")
    if n_b % 288 != 0:
        raise SystemExit("FATAL: C52 grid is not a whole number of 288-bar days")

    def mat(key):
        out = np.zeros((n_assets, n_b), dtype=float)
        for i, s in enumerate(symbols):
            out[i] = np.asarray(per_asset[s][key], dtype=float)
        return out

    perp_close = mat("perp_close")
    log_return = mat("log_return")
    abs_ret = mat("abs_ret")
    sign = mat("sign").astype(np.int8)

    if not (np.isfinite(perp_close).all() and (perp_close > 0).all()):
        raise SystemExit("FATAL: non-finite/non-positive perp_close")
    if not np.isfinite(log_return).all():
        raise SystemExit("FATAL: non-finite log_return in cache")
    if not np.isfinite(abs_ret).all():
        raise SystemExit("FATAL: non-finite abs_ret in cache")
    if not np.isfinite(sign.astype(float)).all():
        raise SystemExit("FATAL: non-finite sign in cache")

    bucket = _bucket_of(idx_ms)
    day_ord = (idx_ms // (86400 * 1000) - idx_ms[0] // (86400 * 1000)).astype(np.int64)
    n_days = n_b // 288
    if not np.array_equal(day_ord, np.repeat(np.arange(n_days), 288)):
        raise SystemExit("FATAL: day boundaries are not aligned to 288-bar UTC days")

    splits = wf_splits_by_month(index, TRAIN_M, TEST_M, ROLL_M)
    if not splits:
        raise SystemExit("FATAL: no OOS splits")

    return {"symbols": symbols, "n_assets": n_assets, "index": index, "n_bars": n_b,
             "n_days": n_days, "perp_close": perp_close, "log_return": log_return,
             "abs_ret": abs_ret, "sign": sign, "bucket": bucket, "splits": splits}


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


def cost_rate(fee: float, slip: float, cv: str) -> float:
    if cv == "taker":
        return fee + slip
    return 0.5 * fee + slip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference-config-only", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args(argv)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload, meta, cache_sha, meta_sha, prov_sha = verify_cache()
    bs = build_series(payload)
    symbols = bs["symbols"]
    index = bs["index"]
    n_b = bs["n_bars"]
    splits = bs["splits"]
    n_splits = len(splits)
    perp_ret = bs["log_return"]

    underlying = build_underlying(bs)
    scores = build_scores(underlying, bs["bucket"])

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        sc = scores[(signal, L)]
        pos = xsec_positions(sc, FRAC, H)
        gross = (pos * perp_ret).sum(axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn = dpos.sum(axis=0)
        gross_turn_cache[key] = (gross, turn)
        return gross, turn

    results: list[dict] = []

    def run_config(signal: str, L: int, H: int, fee: float, slip: float, cv: str):
        gross, turn = get_gross_turn(signal, L, H)
        cost_rate_val = cost_rate(fee, slip, cv)
        seg_gross, seg_turn, seg_len = [], [], []
        for (tr_s, tr_e, te_s, te_e) in splits:
            seg_gross.append(float(gross[te_s:te_e].sum()))
            seg_turn.append(float(turn[te_s:te_e].sum()))
            seg_len.append(int(te_e - te_s))
        net = [g - cost_rate_val * t for g, t in zip(seg_gross, seg_turn)]
        net_arr = np.array(net, dtype=float)
        net_sum = float(net_arr.sum())
        net_mean = float(net_arr.mean()) if len(net_arr) else 0.0
        p_val = one_sided_p(net_arr)
        all_pos = bool(len(net_arr) > 0 and (net_arr > 0).all() and net_sum > 0)
        sr = float(np.mean(net_arr) / np.std(net_arr)) if len(net_arr) > 1 and np.std(net_arr) > 0 else 0.0
        if n_splits > 1 and np.std(net_arr) > 0:
            s_std = float(np.std(net_arr, ddof=1))
            t_a = float(stats.t.ppf(1 - ALPHA / 2, df=n_splits - 1))
            t_b = float(stats.t.ppf(0.80, df=n_splits - 1))
            mde_bps = (t_a + t_b) * s_std / math.sqrt(n_splits) * 10000.0
        else:
            mde_bps = float("nan")
        per_split_bps = float(np.mean([g / max(l, 1) for g, l in zip(seg_gross, seg_len)])) * 10000.0 if seg_len else 0.0
        return {
            "signal": signal, "lookback": int(L), "rebalance": int(H),
            "selection": float(FRAC),
            "fee": float(fee), "slippage": float(slip), "cost_variant": cv,
            "n_splits": int(n_splits),
            "oos_net_sum": net_sum, "oos_net_mean": net_mean,
            "oos_net_per_split": [float(x) for x in net],
            "gross_sum": float(sum(seg_gross)), "turnover_total": float(sum(seg_turn)),
            "edge_proven": bool(all_pos), "p_value": float(p_val),
            "per_split_mean_bps": per_split_bps, "sharpe_obs": float(sr),
            "mde_bps": float(mde_bps),
            "cost_rate_bps_effective": float(cost_rate_val * 10000.0),
        }

    ref_cfg = dict(signal="tsallis_q2_dev", L=240, H=4,
                   fee=0.0007, slip=0.0001, cv="taker")
    if args.reference_config_only or args.smoke:
        run_config(ref_cfg["signal"], ref_cfg["L"], ref_cfg["H"],
                   ref_cfg["fee"], ref_cfg["slip"], ref_cfg["cv"])
    else:
        for signal in SIGNALS:
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                results.append(run_config(signal, L, H, fee, slip, cv))

    n_total = len(results)
    pvals = np.array([r["p_value"] for r in results], dtype=float)
    p_holm, rej_holm = holm_adjust(pvals)
    p_bh, rej_bh = bh_adjust(pvals)
    for r, ph, pb, rh, rb in zip(results, p_holm, p_bh, rej_holm, rej_bh):
        r["p_holm"] = float(ph)
        r["p_bh"] = float(pb)
        r["holm_reject"] = bool(rh)
        r["bh_reject"] = bool(rb)

    edge_idx = [i for i, r in enumerate(results) if r["edge_proven"]]
    n_edge = len(edge_idx)
    n_survive_holm = int(sum(1 for i in edge_idx if rej_holm[i]))
    n_survive_bh = int(sum(1 for i in edge_idx if rej_bh[i]))
    n_survive_both = int(sum(1 for i in edge_idx if rej_holm[i] and rej_bh[i]))

    # ---- signal-vs-placebo attribution ----
    signal_nets: dict = {s: [] for s in SIGNALS}
    for r in results:
        signal_nets[r["signal"]].append(r["oos_net_mean"])
    attrib = {s: abs(float(np.mean(signal_nets[s]))) if signal_nets[s] else 0.0 for s in SIGNALS}
    attrib_total = sum(attrib.values())
    if attrib_total > 0:
        attrib_share = {k: float(v / attrib_total) for k, v in attrib.items()}
    else:
        attrib_share = {k: 0.0 for k in SIGNALS}
    dominant = max(attrib_share, key=attrib_share.get) if attrib_total > 0 else None
    dominant_share = float(attrib_share[dominant]) if dominant else 0.0
    attribution_ok = bool(dominant in ATTR_REPRESENTATIVES
                          and dominant_share >= DOMINANT_SHARE_MIN)

    def stability():
        gross, turn = get_gross_turn(ref_cfg["signal"], ref_cfg["L"], ref_cfg["H"])
        cr = cost_rate(ref_cfg["fee"], ref_cfg["slip"], ref_cfg["cv"])
        seg_nets = []
        for (tr_s, tr_e, te_s, te_e) in splits:
            seg_nets.append(float(gross[te_s:te_e].sum() - cr * turn[te_s:te_e].sum()))
        seg_nets_arr = np.array(seg_nets, dtype=float)
        n = len(seg_nets_arr)
        sign_consistency = float(np.mean(seg_nets_arr > 0)) if n else 0.0
        half = n // 2
        first = seg_nets_arr[:half]
        second = seg_nets_arr[half:2 * half]

        def _sharpe(a):
            return float(np.mean(a) / np.std(a)) if len(a) > 1 and np.std(a) > 0 else 0.0

        sharpe_corr = float("nan")
        if len(first) == len(second) and len(first) >= 3:
            c1 = np.cumsum(first)
            c2 = np.cumsum(second)
            if np.std(c1) > 0 and np.std(c2) > 0:
                sharpe_corr = float(np.corrcoef(c1, c2)[0, 1])
        stable = bool(sign_consistency >= STABILITY_MIN_SIGN_CONSISTENCY
                      and np.isfinite(sharpe_corr)
                      and sharpe_corr >= STABILITY_MIN_SHARPE_CORR)
        return {
            "reference_config": ref_cfg,
            "per_split_net": [float(x) for x in seg_nets],
            "sign_consistency": sign_consistency,
            "first_half_sharpe": _sharpe(first),
            "second_half_sharpe": _sharpe(second),
            "sharpe_corr": sharpe_corr,
            "stable": stable,
        }

    stability_ref = stability()

    sc_ref = scores[(ref_cfg["signal"], ref_cfg["L"])]
    sc_ref_nan_share = float(1.0 - float(np.isfinite(sc_ref).mean()))

    if n_total and n_survive_both == 0:
        verdict = "RETRACTED"
        binding = "multiple_testing"
    elif n_survive_both > 0 and not attribution_ok:
        verdict = "RETRACTED"
        binding = "attribution"
    elif n_survive_both > 0 and not stability_ref["stable"]:
        verdict = "RETRACTED"
        binding = "stability"
    elif n_survive_both > 0 and attribution_ok and stability_ref["stable"]:
        verdict = "EDGE_PROVEN"
        binding = None
    else:
        verdict = "RETRACTED"
        binding = "multiple_testing"
    edge_proven = bool(edge_idx and verdict == "EDGE_PROVEN")

    obs_mean_bps = float(np.mean([results[i]["per_split_mean_bps"] for i in edge_idx])) if edge_idx else 0.0
    mde_vals = [results[i]["mde_bps"] for i in edge_idx if np.isfinite(results[i]["mde_bps"])]
    mde_bps = float(np.mean(mde_vals)) if mde_vals else float("nan")

    dataset_block = {
        "cache": str(CACHE_DIR.relative_to(ROOT)),
        "cache_sha256": cache_sha,
        "cache_meta": str(CACHE_META.relative_to(ROOT)),
        "cache_meta_sha256": meta_sha,
        "cache_provenance": str(CACHE_PROV.relative_to(ROOT)) if CACHE_PROV.exists() else None,
        "cache_provenance_sha256": prov_sha,
        "storage": "per_asset float32 npz shards",
        "source_campaign": int(meta.get("source_campaign") or 312),
        "network_ingest": False,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "under_push_limit": bool(meta.get("under_push_limit")),
        "real_data_only": True, "fabricated_data": False, "executed_fills": False,
    }

    sweep_obj = {
        "generated_at_utc": ts, "campaign": 52, "part": "oos_sweep",
        "analysis": "c52_tsallis_q05_q2_q4_asym_xsec_stat_arb_oos_5m",
        "verdict": verdict, "edge_proven": edge_proven,
        "real_data_only": True, "fabricated_data": False, "executed_fills": False,
        "fail_closed": True,
        "mandate": (
            "C52 — test the price-only Tsallis Entropy "
            "(q-deformed generalization of Shannon) stat-arb family on 10 "
            "USDT-M linear perps at native 5m (2592 pre-registered configs). "
            "Per-bar primitives: perp_close real 5m kline close; "
            "log_return=log(c[t]/c[t-1]) (r[0]=0); abs_ret=|log_return|; "
            "sign=sign(log_return) (+1/-1/0, sign[0]=0); m[t]=mean_i r_i[t] "
            "(equal-weight market return). Causal trailing mean mu[t] and std "
            "sigma[t] of {r[t-W_q+1..t]}, W_q=256 (fallback 128). Standardized "
            "return z[t]=(r[t]-mu[t])/sigma[t] (z[t]=0 if sigma[t]<=0 or "
            "non-finite). For order q>0, q!=1: bin the z window into "
            "B=10 equal-width bins, p_i = count_i/W, S_q = (1/(q-1)) * "
            "(1 - sum_i p_i^q); NaN if sigma<=0 or sum p_i^q>=1. "
            "Variants: q=0.5,W256 (tsallis_q05); q=2,W256 (tsallis_q2); "
            "q=4,W128 (tsallis_q4); q=2 up-minus-down on clipped z "
            "(tsallis_asym). "
            "Placebo: seeded iid permutation (seed 20261452) of the standardized "
            "returns, same marginal, destroyed serial/dependence geometry. "
            "Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). Gates: Holm+BH at "
            "alpha=0.05 (BOTH), MDE, stability, signal-vs-placebo attribution. "
            "PRE-REGISTERED NaN policy: metric NaN unless sufficient finite obs; "
            "seasonal stats NaN-aware min_periods excluding NaN obs; NaN-score "
            "bars weight 0."
        ),
        "preflight": dataset_block, "data_source": dataset_block,
        "universe": {"symbols": symbols, "n_assets": bs["n_assets"],
                     "common_grid_bars": int(n_b),
                     "common_grid_start_utc": str(index[0]),
                     "common_grid_end_utc": str(index[-1]),
                     "n_splits": int(n_splits)},
        "config": {
            "walk_forward": {"train_m": TRAIN_M, "test_m": TEST_M, "roll_m": ROLL_M},
            "signals": list(SIGNALS), "lookbacks_bars": list(LOOKBACKS),
            "rebalances_bars": list(REBALANCES),
            "fee": list(FEES), "slippage": list(SLIPS),
            "selection_frac": float(FRAC), "cost_variants": list(COST_VARIANTS),
            "placebo_seed": int(PLACEBO_SEED),
            "min_periods_baseline": MIN_PERIODS_BASELINE,
            "alpha": ALPHA,             "n_trials": N_TRIALS, "total_runs": n_total,
            "tsallis_params": {"window_W_q": TSALLIS_W, "fallback_W": TSALLIS_W_FALLBACK,
                               "k128_window_W": TSALLIS_W_K128,
                               "n_bins": TSALLIS_B,
                               "q_values": [0.5, 2.0, 4.0],
                               "tsallis_definition": "S_q = (1/(q-1)) * (1 - sum_i p_i^q); p_i = count_i/W; bin z window into B=10 equal-width bins; NaN if sigma<=0 or sum p_i^q>=1",
                               "scalar": "tsallis_q05_tsallis_q2_tsallis_q4_tsallis_asym",
                               "measures": list(TSALLIS_KEYS),
                               "placebo": "seeded_iid_permutation_of_standardized_returns"},
        },
        "gates": {
            "fail_closed": True,
            "multiple_testing": {"holm_alpha": ALPHA, "bh_alpha": ALPHA,
                                 "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
                                 "n_survive_both": n_survive_both, "n_edge_proven": n_edge},
            "tsallis_mde": {"n_splits": int(n_splits), "mde_bps_mean": mde_bps,
                            "observed_mean_bps_per_split": obs_mean_bps},
            "stability": stability_ref,
            "attribution": {
                "reference_config": ref_cfg,
                **{f"{s}_net": float(np.mean(signal_nets[s])) if signal_nets[s] else 0.0 for s in SIGNALS},
                "shares": attrib_share, "dominant": dominant,
                "dominant_share": dominant_share, "attribution_ok": attribution_ok,
                "placebo_seed": int(PLACEBO_SEED),
            },
            "data_quality": {
                "reference_signal": ref_cfg["signal"], "reference_lookback": int(ref_cfg["L"]),
                "reference_score_nan_share": sc_ref_nan_share,
                "note": "Tsallis measures NaN where t<W_q (or t<128 for k128) or any NaN/non-finite in window or sigma(window)<=0 or sum(p_i^q)>=1.",
            },
        },
        "methodology": {
            "buckets": "(weekday,tod)=dayofweek*288+seconds-of-day//300 (0..2015), exact 288 bars per UTC day.",
            "raw_features": "perp_close real 5m kline close from C312 (strictly positive, gap-free); log_return=log(c[t]/c[t-1]) (r[0]=0); abs_ret=|log_return|; sign=sign(log_return) (+1/-1/0, sign[0]=0).",
            "primitives": "causal trailing mean/std mu[t], sigma[t] of {r[t-W_q+1..t]}, W_q=256 (fallback 128); standardized return z[t]=(r[t]-mu[t])/sigma[t]; bin z window into B=10 equal-width bins; p_i=count_i/W; S_q=(1/(q-1))*(1-sum_i p_i^q); variants q=0.5/W256, q=2/W256, q=4/W128, q=2 asym on clipped z.",
            "signals": "tsallis_q05_dev/tsallis_q2_dev/tsallis_q4_dev/tsallis_asym_dev plus "
                       "i.i.d.-permutation-surrogate placebos over W_q=256 (seed 20261452); "
                       "score=-(v-m)/sd with m/sd trailing same-bucket mean/std "
                       "(min_periods=3, excluding NaN, causal shift(1)); "
                       "cross-sectional rank, dollar-neutral gross 1.0; "
                       "NaN-score assets weight 0.",
            "pnl": "single-leg perp: pnl = sum_i pos_i * perp_ret_i.",
            "costs": "charged on turnover; taker = fee+slip; maker_blend = 0.5*fee+slip.",
            "missing_data": "non-finite -> NaN; never impute/ffill; insufficient valid obs -> NaN -> not traded (fail-closed).",
            "multiple_testing": "one-sided paired t-test of per-split OOS net vs 0; Holm step-down AND Benjamini-Hochberg over all 2592 configs at alpha=0.05.",
            "mde": "two-sided alpha=0.05, power=0.80: (t_{0.975}+t_{0.80})*s/sqrt(n_splits).",
            "attribution": "mean |OOS net| per signal across all its configs; shares=|mean|/sum(|means|) over all 8 signals incl. placebos; dominant must be a real (non-placebo) signal with share >= 0.5 for attribution_ok.",
            "stability": "sign consistency >= 0.70 of splits AND first/second-half Sharpe corr >= 0.5.",
            "placebo": "i.i.d. permutation (seed 20261452) of the standardized returns z before the Tsallis Entropy pipeline; same marginal distribution, destroyed serial/dependence geometry; deterministic seed recorded; never market data, never fabricated.",
            "tsallis_vectorization_note": "per-asset Tsallis series via chunked vectorized per-window histograms (np.bincount, chunk <=512 windows), parallelized across (asset, key) with multiprocessing; results cached to campaign52_tsallis_metrics.npz; validated against an independent naive explicit reference with maxdiff < 1e-12 in tests.",
            "funding": "USDT-M funding unreachable (fapi 451) -> excluded (control leg).",
            "real_data_only": True, "fabricated_data": False, "executed_fills": False,
        },
        "results": results,
        "summary": {
            "n_total_runs": int(n_total), "n_with_exposure": int(sum(1 for r in results if r["turnover_total"] > 0)),
            "n_edge_proven_deterministic": int(n_edge),
            "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "verdict": verdict, "edge_proven": edge_proven, "binding_constraint": binding,
        },
    }

    slim = dict(sweep_obj)
    slim_results = []
    for r in results:
        rr = dict(r)
        rr.pop("oos_net_per_split", None)
        slim_results.append(rr)
    slim["results"] = slim_results
    op = reports / f"campaign52_oos_sweep_{ts}.json"
    op.write_text(json.dumps(slim, indent=2, default=jdefault) + "\n")
    sweep_sha = sha256_file(op)

    surviving = [results[i] for i in edge_idx if rej_holm[i] and rej_bh[i]]
    registry = {
        "generated_at_utc": ts, "campaign": 52, "part": "registry",
        "analysis": "tradable_edge_registry",
        "n_tradable": len(surviving),
        "n_edge_proven_deterministic": int(n_edge),
        "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "attribution_ok": attribution_ok,
        "attribution_shares": attrib_share,
        "tradable_configs": surviving,
        "oos_sweep_artifact": str(op.relative_to(ROOT)), "oos_sweep_sha256": sweep_sha,
        "verdict": verdict,
        "real_data_only": True, "fabricated_data": False, "executed_fills": False,
    }
    op_reg = reports / f"campaign52_tradable_edge_registry_{ts}.json"
    op_reg.write_text(json.dumps(registry, indent=2, default=jdefault) + "\n")
    reg_sha = sha256_file(op_reg)

    summary = {
        "generated_at_utc": ts, "campaign": 52, "part": "summary",
        "analysis": "validation_summary", "verdict": verdict, "edge_proven": edge_proven,
        "real_data_only": True, "fabricated_data": False, "executed_fills": False,
        "universe": sweep_obj["universe"], "config": sweep_obj["config"],
        "gates": sweep_obj["gates"],
        "artifacts": {"oos_sweep": {"path": str(op.relative_to(ROOT)), "sha256": sweep_sha},
                      "registry": {"path": str(op_reg.relative_to(ROOT)), "sha256": reg_sha}},
    }
    op_sum = reports / f"campaign52_summary_{ts}.json"
    op_sum.write_text(json.dumps(summary, indent=2, default=jdefault) + "\n")
    sum_sha = sha256_file(op_sum)

    verdict_obj = {
        "generated_at_utc": ts, "campaign": 52, "part": "verdict",
        "analysis": "final_verdict",
        "verdict": verdict, "edge_proven": edge_proven,
        "real_data_only": True, "fabricated_data": False, "executed_fills": False,
        "finding": f"C52 price-only Tsallis Entropy stat-arb edge {verdict.lower()} ({n_edge} deterministic edge configs, {n_survive_both} survive Holm+BH over 2592); binding constraint: {binding}; dominant attribution: {dominant} ({dominant_share:.4f}).",
        "basis": "c52_tsallis_q05_q2_q4_asym_xsec_stat_arb_oos_5m",
        "dataset": dataset_block,
        "oos_sweep_artifact": str(op.relative_to(ROOT)),
        "oos_sweep_sha256": sweep_sha,
        "registry_artifact": str(op_reg.relative_to(ROOT)),
        "registry_sha256": reg_sha,
        "summary_artifact": str(op_sum.relative_to(ROOT)),
        "summary_sha256": sum_sha,
        "binding_constraint": binding,
        "n_deterministic_edge": n_edge,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "attribution_shares": attrib_share,
        "dominant_attribution": dominant,
        "dominant_share": dominant_share,
        "hard_bans_honored": [
            "No synthetic/fabricated data; no relabeling existing caches as new",
            "No threshold/gate weakening; no cherry-picked windows/costs",
            "No edge claim unless the costed OOS test survives Holm+BH over all 2592 configs",
            "Real USDT-M linear 5m perp_close; funding excluded (control leg)",
            "Single-leg PnL with costs on turnover; executed_fills: false"
        ],
        "binding_constraint_artifact": f"reports/campaign52_binding_constraint_{ts}.json",
    }
    op_ver = reports / f"campaign52_verdict_{ts}.json"
    op_ver.write_text(json.dumps(verdict_obj, indent=2, default=jdefault) + "\n")
    ver_sha = sha256_file(op_ver)

    binding_obj = {
        "generated_at_utc": ts, "campaign": 52, "part": "binding_constraint",
        "analysis": "binding_constraint",
        "binding_constraint": binding,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "n_deterministic_edge": n_edge,
        "attribution_ok": attribution_ok,
        "dominant_attribution": dominant,
        "dominant_share": dominant_share,
        "oos_sweep_artifact": str(op.relative_to(ROOT)),
        "oos_sweep_sha256": sweep_sha,
        "verdict": verdict,
        "verdict_artifact": str(op_ver.relative_to(ROOT)),
        "verdict_sha256": ver_sha,
        "registry_artifact": str(op_reg.relative_to(ROOT)),
        "registry_sha256": reg_sha,
    }
    op_bind = reports / f"campaign52_binding_constraint_{ts}.json"
    op_bind.write_text(json.dumps(binding_obj, indent=2, default=jdefault) + "\n")
    bind_sha = sha256_file(op_bind)

    metrics_sha = sha256_file(METRICS_CACHE) if METRICS_CACHE.exists() else None
    print(json.dumps({
        "campaign": 52,
        "verdict": verdict,
        "edge_proven": edge_proven,
        "n_total": n_total,
        "n_edge": n_edge,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "binding": binding,
        "attribution_ok": attribution_ok,
        "dominant": dominant,
        "dominant_share": dominant_share,
        "artifacts": {
            "oos_sweep": str(op.relative_to(ROOT)),
            "oos_sweep_sha256": sweep_sha,
            "registry": str(op_reg.relative_to(ROOT)),
            "registry_sha256": reg_sha,
            "summary": str(op_sum.relative_to(ROOT)),
            "summary_sha256": sum_sha,
            "verdict": str(op_ver.relative_to(ROOT)),
            "verdict_sha256": ver_sha,
            "binding_constraint": str(op_bind.relative_to(ROOT)),
            "binding_constraint_sha256": bind_sha,
            "metrics": str(METRICS_CACHE.relative_to(ROOT)) if METRICS_CACHE.exists() else None,
            "metrics_sha256": metrics_sha,
        },
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
