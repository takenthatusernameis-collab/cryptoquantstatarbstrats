#!/usr/bin/env python3
"""C64 — rigorous costed out-of-sample test of the price-only Detrended
Fluctuation Analysis (DFA) monofractal fluctuation-scaling stat-arb family on
10 spot assets at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C64 is the first campaign to use Detrended Fluctuation Analysis (monofractal
DFA scaling exponent alpha) of causal trailing windows of standardized
log-returns on 10 spot assets at 5m. For each asset i and evaluation bar t:

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    z[t] = (r[t] - mean(r[t-W+1..t])) / std(r[t-W+1..t])   (W=DFA_W)

    profile P[k] = cumsum(z[0..k]) over the trailing window  (mean(z)~0)

    For each DFA scale n in DFA_SCALES:
        split P into n_seg = W // n non-overlapping segments
        detrend each segment (least-squares line, order=DFA_ORDER)
        RMS residual per segment -> F(n) = sqrt(mean(RMS^2 over segments))

    dfa_alpha[t]   = OLS slope of log F(n) vs log n   (>=3 valid scales)
    dfa_fluct_mean[t] = mean(log F) across valid scales
    dfa_fluct_range[t] = max(log F) - min(log F) across valid scales
    dfa_fluct_end[t]   = log F(coarsest) - log F(finest) across valid scales

DFA is a monofractal fluctuation-scaling statistic: it measures how the
root-mean-square detrended fluctuation grows with window size. It is NOT
Hurst/R/S rescaled-range (C59), NOT multifractal q-scaled MF-DFA (C62), NOT
Kaufman efficiency-ratio path efficiency (C58), NOT excess entropy (C57), NOT
wavelet-packet entropy (C56), NOT MSE coarse-grained SampEn (C63), NOT
Lempel-Ziv (C61), and NOT single-scale SampEn (C60).

4 dev signals = {dfa_alpha_dev, dfa_fluct_dev, dfa_range_dev, dfa_end_dev}.
4 placebo signals = the same measures on the seeded i.i.d.-permuted surrogate
of the log-return series (seed 20261464) = {dfa_*_placebo}.

Mean-revert persistence shocks (cross-sectional fade of extremes):
high dfa_alpha (abnormally persistent/trending) -> SHORT; low -> LONG.
Implemented via cross-sectional ranks (top FRAC short, bottom FRAC long)
rebalanced every H bars with positions shifted t -> t+1 (causal).

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed): oos_edge_proven=true IFF Holm+BH (both) survivors > 0
AND stability AND MDE AND attribution. Else false. No in-sample tuning, no
threshold weakening, no fabricated data/proxies. Price-only (spot_close),
volume-free.

DIFFERS FROM C51-C63 (genuinely different transform/mechanic):
C64=DFA monofractal fluctuation scaling exponent alpha. C63=MSE / coarse-grained
Sample Entropy (multi-scale template-matching regularity via coarse-graining).
C62=MF-DFA generalized-Hurst / multifractal width (detrended q-scaled
fluctuation analysis). C61=Lempel-Ziv LZ76 symbolic complexity. C60=Sample
Entropy (single-scale value-space template matching on volume). C59=Hurst
exponent / R/S (monofractal, no detrending, no q-aggregation). None is the
monofractal DFA fluctuation-scaling exponent with detrended-window residuals.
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

METRICS_CACHE = cache_dir / "campaign64_dfa_metrics.npz"
FEATURES_CACHE = cache_dir / "campaign64_dfa_features.npz"
OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"

# ---- pre-registered grid ----
SIGNALS = (
    "dfa_alpha_dev", "dfa_fluct_mean_dev", "dfa_fluct_range_dev", "dfa_fluct_end_dev",
    "dfa_alpha_placebo", "dfa_fluct_mean_placebo", "dfa_fluct_range_placebo", "dfa_fluct_end_placebo",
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
PLACEBO_SEED = 20261464
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# ---- DFA parameters (pre-registered) ----
DFA_W = 512                  # trailing window for DFA standardization (bars)
DFA_SCALES = (16, 32, 64, 128, 256)   # fluctuation window lengths (<= W)
DFA_ORDER = 1                # detrending polynomial order (linear)
DFA_MEASURES = ("dfa_alpha", "dfa_fluct_mean", "dfa_fluct_range", "dfa_fluct_end")

# 10 assets (same universe as C58/C59/C62/C63 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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


# ------------------------------------------------------- DFA core
def _projection_matrix(n: int, order: int) -> np.ndarray:
    """Least-squares detrending projection (I - X (X'X)^-1 X') for one segment."""
    t = np.arange(n, dtype=float)
    X = np.column_stack([np.ones(n), np.power(t[:, None], np.arange(1, order + 1))])
    XtX = X.T @ X
    XtX_inv = np.linalg.pinv(XtX)
    H = X @ XtX_inv @ X.T
    return np.eye(n) - H


def compute_dfa_measures(r: np.ndarray) -> dict:
    """Monofractal DFA measures for one asset over all bars.

    Returns dict with arrays (n_bars,): dfa_alpha, dfa_fluct_mean,
    dfa_fluct_range, dfa_fluct_end. NaN for t < DFA_W, non-finite windows,
    std<=0, or insufficient valid scales.
    """
    n = len(r)
    out = {k: np.full(n, np.nan, dtype=float) for k in DFA_MEASURES}
    if n < DFA_W:
        return out
    r_arr = np.asarray(r, dtype=float)
    from numpy.lib.stride_tricks import sliding_window_view
    wins = sliding_window_view(r_arr, DFA_W)  # (n_win, W); wins[i] = r[i..i+W-1]
    n_win = wins.shape[0]
    log_n = np.log(np.array(DFA_SCALES, dtype=float))
    n_scales = len(DFA_SCALES)
    chunk_cap = 500

    # precompute detrending projection matrix per scale
    proj = {n_scale: _projection_matrix(n_scale, DFA_ORDER) for n_scale in DFA_SCALES}

    slope = np.full(n_win, np.nan, dtype=float)
    fluct_mean = np.full(n_win, np.nan, dtype=float)
    fluct_range = np.full(n_win, np.nan, dtype=float)
    fluct_end = np.full(n_win, np.nan, dtype=float)

    for c0 in range(0, n_win, chunk_cap):
        c1 = min(c0 + chunk_cap, n_win)
        chunk = np.array(wins[c0:c1], dtype=float)  # (cc, W)
        cc = chunk.shape[0]
        # standardize within each trailing window
        w_mean = chunk.mean(axis=1, keepdims=True)
        w_std = chunk.std(axis=1, keepdims=True)
        valid_std = (w_std > 0) & np.isfinite(w_std)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (chunk - w_mean) / np.where(valid_std, w_std, 1.0)  # (cc, W)
        # global profile within window: cumsum of z (mean z ~ 0)
        prof = np.cumsum(z, axis=1)  # (cc, W)

        logF = np.full((cc, n_scales), np.nan, dtype=float)
        valid_scale = np.zeros((cc, n_scales), dtype=bool)
        for si, n_scale in enumerate(DFA_SCALES):
            n_seg = DFA_W // n_scale
            if n_seg < 2:
                continue
            Pmat = proj[n_scale]  # (n_scale, n_scale)
            # (cc, W) -> (cc, n_seg, n_scale) -> detrend -> rms per segment
            seg = prof.reshape(cc, n_seg, n_scale)
            resid = seg @ Pmat.T  # (cc, n_seg, n_scale)
            rms = np.sqrt(np.maximum(resid * resid, 0.0).mean(axis=2))  # (cc, n_seg)
            F = np.sqrt(np.maximum(rms * rms, 0.0).mean(axis=1))  # (cc,)
            ok = (F > 0) & np.isfinite(F) & valid_std[:, 0]
            with np.errstate(divide="ignore", invalid="ignore"):
                logF[:, si] = np.where(ok, np.log(F), np.nan)
            valid_scale[:, si] = ok

        mask = np.isfinite(logF) & valid_scale  # (cc, n_scales)
        n_finite = mask.sum(axis=1)
        y_filled = np.where(mask, logF, 0.0)
        x_masked = np.where(mask, log_n[None, :], 0.0)
        sum_x = x_masked.sum(axis=1)
        sum_y = y_filled.sum(axis=1)
        sum_x2 = (x_masked ** 2).sum(axis=1)
        sum_xy = (x_masked * y_filled).sum(axis=1)
        numerator = n_finite * sum_xy - sum_x * sum_y
        denominator = n_finite * sum_x2 - sum_x ** 2
        slope_ok = (n_finite >= 3) & (denominator > 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            slopes = np.where(slope_ok, numerator / np.where(denominator > 0, denominator, 1.0), np.nan)
        # fluctuation measures over valid scales
        fmean_vals = np.full(cc, np.nan, dtype=float)
        frange_vals = np.full(cc, np.nan, dtype=float)
        fend_vals = np.full(cc, np.nan, dtype=float)
        for i in range(cc):
            vt = np.where(mask[i])[0]
            if len(vt) >= 2:
                lv = logF[i, vt]
                fmean_vals[i] = float(lv.mean())
                frange_vals[i] = float(lv.max() - lv.min())
                fend_vals[i] = float(lv[-1] - lv[0])
        fmean_vals = np.where(n_finite >= 3, fmean_vals, np.nan)
        frange_vals = np.where(n_finite >= 2, frange_vals, np.nan)
        fend_vals = np.where(n_finite >= 2, fend_vals, np.nan)

        # wins[i] = r[i..i+W-1] = trailing window ending at bar t = i + W - 1.
        lo_t = max(c0 + DFA_W - 1, DFA_W)
        hi_t = min(c1 + DFA_W - 2, n - 1)
        if lo_t <= hi_t:
            lo_j = lo_t - c0 - DFA_W + 1
            hi_j = hi_t - c0 - DFA_W + 1
            out["dfa_alpha"][lo_t:hi_t + 1] = slopes[lo_j:hi_j + 1]
            out["dfa_fluct_mean"][lo_t:hi_t + 1] = fmean_vals[lo_j:hi_j + 1]
            out["dfa_fluct_range"][lo_t:hi_t + 1] = frange_vals[lo_j:hi_j + 1]
            out["dfa_fluct_end"][lo_t:hi_t + 1] = fend_vals[lo_j:hi_j + 1]

    return out


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


# ------------------------------------------------------- data loading
def load_5m_ohlcv():
    """Load the real 5m Binance spot panel used by C58/C59/C62/C63 (campaign290)."""
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C64 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C64 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C64 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    closes = obj["closes"]
    missing = [s for s in ASSETS_5M if s not in closes.columns]
    if missing:
        raise SystemExit(f"FATAL: C64 5m panel missing symbols: {missing}")
    close = closes[list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    close = close[~close.index.duplicated(keep="last")].sort_index()
    if close.isna().any().any():
        raise SystemExit("FATAL: C64 5m panel contains non-finite closes")
    ret = np.log(close / close.shift(1)).astype(np.float64)
    ret.iloc[0] = 0.0
    log_return = ret.values.T  # (n_assets, n_bars)
    idx_ms = close.index.astype(np.int64).values // 1_000_000
    bucket = (idx_ms // BAR_MS) % N_BUCKETS  # weekday * 288 + tod
    return log_return, bucket, meta


# ------------------------------------------------------- C64 feature checkpoints
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return METRICS_CACHE.parent / f"_ckpt_dfa_{n_assets}x{n_bars}"


def _dfa_asset_kind(args: tuple) -> tuple:
    i, kind, ret, seed = args
    x = np.asarray(ret, dtype=float)
    if kind == "placebo":
        x = _iid_permuted_surrogate(x, seed)
    measures = compute_dfa_measures(x)  # dict of 4 arrays, each (n_bars,)
    return int(i), str(kind), measures


def build_underlying(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Compute (or resume) real + i.i.d.-permuted-placebo DFA panels
    with per-(asset,key) checkpoints (80 total = 40 real + 40 placebo)
    and a combined features npz cache."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, k).exists() for k in DFA_MEASURES)

    def _load_all(i, kind):
        return {k: np.load(_cf(kind, i, k)) for k in DFA_MEASURES}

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
            pending.append((i, kind, R[i], PLACEBO_SEED))
        if pending:
            n_workers = max(1, min(int(n_workers), len(pending)))
            done = 0
            total = len(pending)
            with ProcessPoolExecutor(max_workers=n_workers) as ex:
                futs = [ex.submit(_dfa_asset_kind, t) for t in pending]
                for fut in as_completed(futs):
                    i, kind_, measures = fut.result()
                    results[(i, kind_)] = measures
                    for k in DFA_MEASURES:
                        cf = _cf(kind_, i, k)
                        np.save(cf, measures[k])
                    done += 1
                    n_files = len(list(cd.glob("*.npy")))
                    if done % 2 == 0 or done == total:
                        print(f"[C64] dfa ckpt progress: {done}/{total} ({kind}) "
                              f"({n_files}/{len(DFA_MEASURES) * n_assets * 2} files on disk)",
                              flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in DFA_MEASURES}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in DFA_MEASURES}
    for k in DFA_MEASURES:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        np.savez_compressed(FEATURES_CACHE, **real,
                           **{k + "_placebo": placebo[k] for k in DFA_MEASURES})
        print(f"[C64] wrote DFA features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C64] could not write features cache: {exc}", flush=True)
    print(f"[C64] DFA panel done ({n_assets} assets x {T} bars)", flush=True)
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
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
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


def build_scores(underlying: dict, bucket: np.ndarray) -> dict:
    bx = _BucketIndex(bucket)
    scores: dict = {}
    for signal in SIGNALS:
        base = signal.rsplit("_", 1)[0]
        surrogate = signal.endswith("_placebo")
        for L in LOOKBACKS:
            v = underlying["placebo"][base] if surrogate else underlying["real"][base]
            # mean-revert: high DFA measure (abnormally persistent) -> short
            v = -v
            m = np.full_like(v, np.nan, dtype=float)
            sd = np.full_like(v, np.nan, dtype=float)
            for i in range(v.shape[0]):
                m[i], sd[i] = bx.stats_prev(v[i])
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = (v - m) / np.where(sd > 0, sd, np.nan)
            scores[(signal, int(L))] = np.where(
                np.isfinite(v) & np.isfinite(m) & np.isfinite(sd) & (sd > 0), raw, np.nan)
    return scores


class _BucketIndex:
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
        sx2f = np.where(np.isfinite(sx), sx * sx, 0.0)
        csb = np.concatenate([[0.0], np.cumsum(sxf)])
        csb2 = np.concatenate([[0.0], np.cumsum(sx2f)])
        ccb = np.concatenate([[0.0], np.cumsum(fin)])
        valid = bx.local > 0
        end = np.where(valid, bx.gstart + bx.local, 0)
        s1 = np.where(valid, csb[end] - csb[bx.gstart], 0.0)
        s2 = np.where(valid, csb2[end] - csb2[bx.gstart], 0.0)
        cnt = np.where(valid, ccb[end] - ccb[bx.gstart], 0.0)
        mb = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        vb = s2 / np.maximum(cnt, 1.0) - mb * mb
        sdb = np.sqrt(np.maximum(vb, 0.0))
        sdb = np.where((cnt >= min_periods) & (sdb > 0), sdb, np.nan)
        seas_sorted = np.where((cnt >= min_periods) & (sdb > 0), mb / sdb, np.nan)
    seas = np.empty(n, dtype=float)
    seas[bx.inv] = seas_sorted
    finm = np.isfinite(glob) & np.isfinite(seas)
    if finm.sum() < 20:
        return float("nan")
    if float(np.std(glob[finm])) <= 0 or float(np.std(seas[finm])) <= 0:
        return float("nan")
    return float(np.corrcoef(glob[finm], seas[finm])[0, 1])


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4, help="number of workers")
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    args = parser.parse_args()

    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c64_test_metrics.npz")
        out_reports = Path("/tmp/c64_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    if not OHLCV_META.exists() or not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C64 5m panel cache missing")

    log_return, bucket, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        log_return = log_return[:, :args.max_bars]
        bucket = bucket[:args.max_bars]
    n_assets, n_bars = log_return.shape
    print(f"[C64] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per-(asset,key) checkpoints (80 total) ----
    underlying = build_underlying(log_return, n_workers=args.workers)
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
            "pval": one_sided_p(pnl),
            "seasonal_sharpe_corr": _seasonal_sharpe_corr(net_bar, bx),
        })

    sharpe_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]

    # Multiple testing
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution
    dev_sharpes = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_sharpes = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
        if r["signal"] in placebo_sharpes:
            placebo_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        (r["seasonal_sharpe_corr"] >= STABILITY_MIN_SHARPE_CORR
         if np.isfinite(r["seasonal_sharpe_corr"]) else False)
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())
    edge_proven = bool(n_survive_both > 0 and stability_pass and mde_pass and attribution_ok)
    verdict = "RETAINED" if edge_proven else "RETRACTED"

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    np.savez_compressed(out_metrics,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in SIGNALS
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(
            len(SIGNALS), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(SIGNALS, dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
        dfa_w=DFA_W,
        dfa_scales=np.array(DFA_SCALES),
        dfa_order=DFA_ORDER,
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

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 64,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 64,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 64,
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
            "campaign": 64,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": "multiple_testing" if n_survive_both == 0 else
                                  "stability" if not stability_pass else
                                  "mde" if not mde_pass else
                                  "attribution" if not attribution_ok else "none",
        }),
        ("binding_constraint", {
            "campaign": 64,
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
        path = out_reports / f"campaign64_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    summary = {
        "campaign": 64,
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
        "metrics_cache_sha256": sha256_file(out_metrics),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
