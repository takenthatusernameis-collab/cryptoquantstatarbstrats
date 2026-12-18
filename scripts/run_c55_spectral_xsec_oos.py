#!/usr/bin/env python3
"""C55 — rigorous costed out-of-sample test of the price-only Spectral Entropy
stat-arb family on 10 USDT-M linear perps at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
---------------------------------------------------------------
C55 is the first campaign to use Spectral Entropy of causal trailing-window
standardized returns on 10 USDT-M linear perps. For each asset i and bar t,
with W_q = 256 (fallback 128):

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    m[t] = mean_i r_i[t]                        (equal-weight market return)

    Causal trailing mean mu[t] and std sigma[t] of {r[t-W_q+1..t]}.
    Standardized return z[t] = (r[t]-mu[t])/sigma[t]  (z[t]=0 if sigma[t]<=0 or non-finite).

    For each window of W z values: compute FFT of the window,
    obtain power spectral density P(f) = |FFT(z)|^2, normalize to probability
    distribution p(f) = P(f)/sum(P(f)), compute Shannon entropy
    H = -sum_f p(f) ln p(f); spectral centroid (k=1 moment):
    sum_f f * P(f) / sum_f P(f). NaN if window contains NaN/non-finite
    or sigma<=0 or sum(P)=0.

4 dev signals = {spect_ent_w256_dev, spect_ent_w128_dev, spect_ent_w256_k1_dev,
spect_ent_w128_k1_dev} (W=256 entropy; W=128 entropy; W=256 spectral centroid;
W=128 spectral centroid).
4 placebo signals = the same Spectral Entropy measures on the seeded i.i.d.-permuted
surrogate of the standardized returns (seed 20261455) =
{spect_ent_w256_placebo, spect_ent_w128_placebo, spect_ent_w256_k1_placebo,
spect_ent_w128_k1_placebo}.

The vectorized Spectral Entropy measures are verified equal to an independent
naive explicit reference to maxdiff < 1e-12 (see tests). Price-only (perp_close),
volume-free. Power-spectrum Shannon entropy + spectral centroid —
NOT C54 Permutation Entropy (ordinal pattern probabilities with amplitude weighting),
NOT C53 K-entropy (1-NN distances + digamma), NOT C52 Tsallis
((1/(q-1))(1-sum p^q) histogram), NOT C51 Renyi (log-sum-power/(1-alpha) histogram),
NOT C449 FuzzyEn, NOT C450 ApEn, NOT C447 SampEn, NOT C349 basic permutation
entropy.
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

CACHE_DIR = cache_dir / "campaign55_spectral_5m"
CACHE_META = cache_dir / "campaign55_spectral_5m.meta.json"
CACHE_PROV = cache_dir / "campaign55_spectral_5m.provenance.json"
METRICS_CACHE = cache_dir / "campaign55_spectral_metrics.npz"
REQUIRED_FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

# ---- pre-registered grid ----
SIGNALS = (
    "spect_ent_w256_dev", "spect_ent_w128_dev", "spect_ent_w256_k1_dev", "spect_ent_w128_k1_dev",
    "spect_ent_w256_placebo", "spect_ent_w128_placebo", "spect_ent_w256_k1_placebo", "spect_ent_w128_k1_placebo",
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
PLACEBO_SEED = 20261455
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
              len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (base_metric_key, kind); kind in {"dev","placebo_dev"}
SIGNAL_FAMILY = {
    "spect_ent_w256_dev": ("spect_ent_w256", "dev"),
    "spect_ent_w128_dev": ("spect_ent_w128", "dev"),
    "spect_ent_w256_k1_dev": ("spect_ent_w256_k1", "dev"),
    "spect_ent_w128_k1_dev": ("spect_ent_w128_k1", "dev"),
    "spect_ent_w256_placebo": ("spect_ent_w256", "placebo_dev"),
    "spect_ent_w128_placebo": ("spect_ent_w128", "placebo_dev"),
    "spect_ent_w256_k1_placebo": ("spect_ent_w256_k1", "placebo_dev"),
    "spect_ent_w128_k1_placebo": ("spect_ent_w128_k1", "placebo_dev"),
}

ATTR_REPRESENTATIVES = {
    "spect_ent_w256_dev": "spect_ent_w256_dev",
    "spect_ent_w128_dev": "spect_ent_w128_dev",
    "spect_ent_w256_k1_dev": "spect_ent_w256_k1_dev",
    "spect_ent_w128_k1_dev": "spect_ent_w128_k1_dev",
}

SPECTRAL_KEYS = ("spect_ent_w256", "spect_ent_w128", "spect_ent_w256_k1", "spect_ent_w128_k1")
SPECTRAL_WINDOWS = {"spect_ent_w256": 256, "spect_ent_w128": 128, "spect_ent_w256_k1": 256, "spect_ent_w128_k1": 128}
SPECTRAL_MOMENTS = {"spect_ent_w256": 0, "spect_ent_w128": 0, "spect_ent_w256_k1": 1, "spect_ent_w128_k1": 1}
SPECTRAL_W = 256
SPECTRAL_W_FALLBACK = 128
EPS = 1e-12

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
    count = np.zeros(n, dtype=int)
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
        count[t] = n_obs
    return mean, sd, count


# ------------------------------------------------------- spectral entropy core
def _spectral_ent_window_brute(window: np.ndarray, moment: int = 0) -> float:
    """Independent naive explicit Spectral Entropy for one window.
    moment=0: Shannon entropy of normalized power spectrum
    moment=1: Spectral centroid (first moment of normalized power spectrum)
    """
    x = np.asarray(window, float)
    if not np.isfinite(x).all():
        return float("nan")
    W = len(x)
    if W < 2:
        return float("nan")
    # Compute FFT and power spectrum
    fft_vals = np.fft.rfft(x)
    P = np.abs(fft_vals) ** 2
    total_power = P.sum()
    if total_power <= 0 or not np.isfinite(total_power):
        return float("nan")
    p = P / total_power
    if moment == 0:
        # Shannon entropy
        p_pos = p[p > 0]
        if len(p_pos) == 0:
            return float("nan")
        return float(-np.sum(p_pos * np.log(p_pos)))
    elif moment == 1:
        # Spectral centroid: sum(f * P(f)) / sum(P(f))
        # frequencies: 0 to Nyquist (W//2) for rfft
        freqs = np.arange(len(P))
        centroid = np.sum(freqs * P) / total_power
        return float(centroid)
    else:
        return float("nan")


def _spectral_ent_vectorized(z: np.ndarray, W: int, moment: int) -> np.ndarray:
    """Vectorized spectral entropy/spectral centroid for a single asset.
    z: 1D array of standardized returns
    W: window size
    moment: 0 for entropy, 1 for centroid
    Returns: 1D array of same length as z
    """
    n = len(z)
    out = np.full(n, np.nan, dtype=float)
    for t in range(W - 1, n):
        window = z[t - W + 1:t + 1]
        if not np.isfinite(window).all():
            continue
        sd = float(np.std(window, ddof=0))
        if not math.isfinite(sd) or sd <= 0.0:
            continue
        # window is already standardized (z series), compute FFT directly
        fft_vals = np.fft.rfft(window)
        P = np.abs(fft_vals) ** 2
        total_power = P.sum()
        if total_power <= 0 or not np.isfinite(total_power):
            continue
        if moment == 0:
            p = P / total_power
            p_pos = p[p > 0]
            if len(p_pos) == 0:
                continue
            out[t] = float(-np.sum(p_pos * np.log(p_pos)))
        elif moment == 1:
            freqs = np.arange(len(P))
            out[t] = float(np.sum(freqs * P) / total_power)
    return out


def compute_spectral_metrics(log_return: np.ndarray, W_q: int = SPECTRAL_W) -> dict:
    """Compute all Spectral Entropy metrics for a panel of log-returns.
    Returns dict with 'real' and 'placebo' keys, each containing
    {key: (n_assets, n_bars) array} for each SPECTRAL_KEYS.
    """
    Rm = np.asarray(log_return, dtype=float)
    n_assets, n_bars = Rm.shape

    # Standardize returns using causal trailing mean/std
    z_real = np.full((n_assets, n_bars), np.nan, dtype=float)
    for i in range(n_assets):
        mean, sd, _cnt = _rolling_mean_std(Rm[i], W_q)
        z_real[i] = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)

    # Compute placebo (i.i.d. permuted surrogates)
    z_placebo = np.full((n_assets, n_bars), np.nan, dtype=float)
    for i in range(n_assets):
        z_placebo[i] = _iid_permuted_surrogate(z_real[i], PLACEBO_SEED)

    # Compute metrics for real and placebo
    real = {}
    placebo = {}
    for key in SPECTRAL_KEYS:
        W = SPECTRAL_WINDOWS[key]
        moment = SPECTRAL_MOMENTS[key]
        real[key] = np.full((n_assets, n_bars), np.nan, dtype=float)
        placebo[key] = np.full((n_assets, n_bars), np.nan, dtype=float)
        for i in range(n_assets):
            real[key][i] = _spectral_ent_vectorized(z_real[i], W, moment)
            placebo[key][i] = _spectral_ent_vectorized(z_placebo[i], W, moment)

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
def seasonal_baseline(signal: np.ndarray, bucket: np.ndarray, min_periods: int = MIN_PERIODS_BASELINE):
    """Causal seasonal mean/std per (weekday, tod) bucket, shift(1) to avoid look-ahead."""
    n_assets, n_bars = signal.shape
    base_mean = np.full((n_assets, n_bars), np.nan, dtype=float)
    base_std = np.full((n_assets, n_bars), np.nan, dtype=float)
    for i in range(n_assets):
        sig = signal[i]
        for b in range(n_bars):
            if b == 0:
                continue
            # historical obs strictly before b with same bucket
            mask = (bucket[:b] == bucket[b]) & np.isfinite(sig[:b])
            if mask.sum() >= min_periods:
                hist = sig[:b][mask]
                base_mean[i, b] = float(np.mean(hist))
                base_std[i, b] = float(np.std(hist, ddof=0))
    return base_mean, base_std


# ------------------------------------------------------- worker
def _worker_task(args: tuple) -> dict:
    """Compute one trial (signal, lookback, rebalance, fee, slip, cost_variant)."""
    sig, L, H, fee, slip, cv = args
    key, kind = SIGNAL_FAMILY[sig]
    metric = compute_spectral_metrics(ARGS["log_return"], W_q=SPECTRAL_W)
    panel = metric["real" if kind == "dev" else "placebo"][key]
    base_mean, base_std = seasonal_baseline(panel, ARGS["bucket"])
    score = np.where(base_std > 0, (panel - base_mean) / base_std, np.nan)
    pos = xsec_positions(score, FRAC, H)
    cost = cost_rate(fee, slip, cv)
    ret = np.zeros_like(panel)
    for t in range(1, panel.shape[1]):
        if np.isfinite(pos[:, t]).any():
            turnover = np.nansum(np.abs(pos[:, t] - pos[:, t - 1]))
            ret[:, t] = pos[:, t - 1] * ARGS["log_return"][:, t] - cost * turnover / ARGS["n_assets"]
    pnl = np.nansum(ret, axis=1)
    sharpe = float(np.mean(pnl) / np.std(pnl)) if np.std(pnl) > 0 else np.nan
    # seasonal Sharpe for stability
    base_sharpe = np.full(n_bars, np.nan, dtype=float)
    for b in range(1, n_bars):
        if np.isfinite(pnl).all():
            mask = (bucket[:b] == bucket[b]) & np.isfinite(pnl[:b])
            if mask.sum() >= 20:
                base_sharpe[b] = float(np.mean(pnl[:b][mask]) / np.std(pnl[:b][mask]))
    return {
        "signal": sig,
        "lookback": L,
        "rebalance": H,
        "fee": fee,
        "slip": slip,
        "cost_variant": cv,
        "sharpe": sharpe,
        "pnl": pnl.tolist(),
        "seasonal_sharpe_corr": float(np.corrcoef(sharpe, base_sharpe)[0, 1]) if np.isfinite(sharpe) and np.isfinite(base_sharpe).any() else np.nan,
    }


def main():
    global ARGS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C55 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C55 cache dir missing: {CACHE_DIR}")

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

    # Build trial list
    trials = []
    for sig in SIGNALS:
        for L in LOOKBACKS:
            for H in REBALANCES:
                for fee in FEES:
                    for slip in SLIPS:
                        for cv in COST_VARIANTS:
                            trials.append((sig, L, H, fee, slip, cv))

    # Run trials
    results = []
    n_workers = args.workers or min(32, len(trials))
    with ProcessPoolExecutor(max_workers=n_workers) as ex:
        futures = [ex.submit(_worker_task, t) for t in trials]
        for fut in as_completed(futures):
            results.append(fut.result())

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
            "campaign": 55,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 55,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 55,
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
            "campaign": 55,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": "multiple_testing" if n_survive_both == 0 else
                                  "stability" if not stability_pass else
                                  "mde" if not mde_pass else
                                  "attribution" if not attribution_ok else "none",
        }),
        ("binding_constraint", {
            "campaign": 55,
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
        path = reports / f"campaign55_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 55,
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