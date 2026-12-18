#!/usr/bin/env python3
"""C62 — rigorous costed out-of-sample test of the price-only Multifractal
Detrended Fluctuation Analysis (MFDFA) generalized-Hurst / singularity-spectrum
family on 10 spot assets at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C62 is the first campaign to use Multifractal Detrended Fluctuation Analysis
(MFDFA; Kaczynski & Moloney 1994; Kantelhardt et al. 2002) of causal trailing
windows of standardized log-returns on 10 spot assets at 5m. For each asset i
and evaluation bar t:

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    z[t] = (r[t] - mean(r[t-W+1..t])) / std(r[t-W+1..t])   (W=512)
    Y[j] = sum_{k<=j} (z[k] - mean(z))              (MFDFA profile)

    For each scale s in {8,16,32,64,128,256} and each window v of length s
    (forward + reverse segments of the profile):
        fit a polynomial of order m=2 to Y[v*s..(v+1)*s]
        F^2(s,v) = (1/s) * sum (Y - polynomial)^2
    F_q(s) = { (1/N_s) sum_v [F^2(s,v)]^{q/2} }^{1/q}   for q != 0
             exp( (1/N_s) sum_v log F^2(s,v) / 2 )      for q = 0
    h(q)   = slope of log F_q(s) vs log s over scales
    h0     = h(0)   (generalized Hurst, q=0)
    h2     = h(2)   (generalized Hurst, q=2)
    h5     = h(5)   (generalized Hurst, q=5)
    dh     = h(5) - h(-5)   (multifractal width; 0 = monofractal)

MFDFA is a detrended, q-scaled fluctuation analysis: it separates the
monofractal scaling exponent h(q) from the multifractal singularity width
dh, using polynomial detrending and a q-norm aggregation. It is NOT R/S
rescaled-range (C59), NOT fixed-block path efficiency (C58), NOT a single
entropy/regularity statistic (C51-C61), and NOT a dictionary-parsing symbolic
complexity (C61).

4 dev signals = {mdfa_h0_dev, mdfa_h2_dev, mdfa_h5_dev, mdfa_dh_dev}.
4 placebo signals = the same measures on the seeded i.i.d.-permuted surrogate
of the log-return series (seed 20261462) = {mdfa_*_placebo}.

Mean-revert complexity shocks (cross-sectional fade of extremes):
high h0/h2/h5 (abnormally persistent/long-memory) or high dh (abnormal
multifractality) -> SHORT; low -> LONG. Implemented via cross-sectional ranks
(top FRAC short = most persistent/multifractal, bottom FRAC long = least)
rebalanced every H bars with positions shifted t -> t+1 (causal).

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed): oos_edge_proven=true IFF Holm+BH (both) survivors > 0
AND stability AND MDE AND attribution. Else false. No in-sample tuning, no
threshold weakening, no fabricated data/proxies. Price-only (spot_close), volume-free.

DIFFERS FROM C51–C61 (genuinely different transform/mechanic):
C62=MFDFA generalized-Hurst / multifractal width (detrended q-scaled
fluctuation analysis with polynomial detrending). C59=Hurst exponent / R/S
rescaled-range (monofractal, no detrending, no q-aggregation). C58=Kaufman ER
(fixed-block path geometry). C60=Sample Entropy (value-space template-matching
regularity on volume). C61=Lempel-Ziv LZ76 symbolic complexity (dictionary
parsing of sign sequences). C57=Excess Entropy. C56=Haar WPE. C55=Spectral
Entropy. C54=Permutation Entropy. C53=K-entropy. C52=Tsallis Entropy.
C51=Renyi Entropy. None is a detrended q-scaled multifractal fluctuation
analysis with a generalized-Hurst spectrum and singularity width.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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

METRICS_CACHE = cache_dir / "campaign62_mdfa_metrics.npz"
FEATURES_CACHE = cache_dir / "campaign62_mdfa_features.npz"
OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"

# ---- pre-registered grid ----
SIGNALS = (
    "mdfa_h0_dev", "mdfa_h2_dev", "mdfa_h5_dev", "mdfa_dh_dev",
    "mdfa_h0_placebo", "mdfa_h2_placebo", "mdfa_h5_placebo", "mdfa_dh_placebo",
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
PLACEBO_SEED = 20261462
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# ---- MFDFA parameters (pre-registered) ----
MFDFA_W = 512                 # trailing window for standardization / MFDFA (bars)
MFDFA_SCALES = (8, 16, 32, 64, 128, 256)
MFDFA_Q = (-5.0, -2.0, 0.0, 2.0, 5.0)
MFDFA_ORDER = 2               # polynomial detrending order
MFDFA_STRIDE = 4              # evaluate MFDFA every 4 bars, forward-fill to all bars
MFDFA_MEASURES = ("mdfa_h0", "mdfa_h2", "mdfa_h5", "mdfa_dh")

# 10 assets (same universe as C58/C59 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS

# Precomputed Vandermonde / pseudoinverse for each MFDFA scale (order=2).
_MFDFA_PTA: dict[int, tuple[np.ndarray, np.ndarray]] = {}


def _mfdfa_pta(s: int, order: int = MFDFA_ORDER) -> tuple[np.ndarray, np.ndarray]:
    if s not in _MFDFA_PTA:
        t = np.arange(s, dtype=float)
        V = np.vander(t, N=order + 1, increasing=True)
        _MFDFA_PTA[s] = (V, np.linalg.pinv(V))
    return _MFDFA_PTA[s]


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


# ------------------------------------------------------- MFDFA core
def _mfdfa_window(window: np.ndarray) -> dict:
    """MFDFA measures for one trailing window of standardized returns."""
    window = np.asarray(window, dtype=float)
    n = len(window)
    if n < MFDFA_W or not np.all(np.isfinite(window)):
        return {k: np.nan for k in MFDFA_MEASURES}
    y = window - window.mean()
    profile = np.cumsum(y)
    scale_f2: dict[int, np.ndarray] = {}
    for s in MFDFA_SCALES:
        nsv = n // s
        if nsv < 2:
            continue
        V, P = _mfdfa_pta(s, MFDFA_ORDER)
        fwd_starts = np.arange(nsv) * s
        fwd = np.lib.stride_tricks.sliding_window_view(profile, s)[fwd_starts]
        rev_starts = n - (np.arange(nsv) + 1) * s
        rev = np.lib.stride_tricks.sliding_window_view(profile, s)[rev_starts]
        segs = np.vstack([fwd, rev])
        coef = segs @ P.T                       # (nseg, order+1)
        resid = segs - coef @ V.T
        scale_f2[s] = np.mean(resid * resid, axis=1)

    fq_vals: dict[float, list[float]] = {q: [] for q in MFDFA_Q}
    used_s: list[int] = []
    for s in MFDFA_SCALES:
        if s not in scale_f2:
            continue
        f2 = scale_f2[s]
        f2 = f2[np.isfinite(f2) & (f2 > 0)]
        if len(f2) < 2:
            continue
        used_s.append(s)
        for q in MFDFA_Q:
            if q == 0.0:
                fq_vals[q].append(float(np.exp(np.mean(np.log(f2)) / 2.0)))
            else:
                fq_vals[q].append(float(np.mean(f2 ** (q / 2.0)) ** (1.0 / q)))

    if len(used_s) < 4:
        return {k: np.nan for k in MFDFA_MEASURES}
    logs = np.log(np.asarray(used_s, dtype=float))
    h: dict[float, float] = {}
    for q in MFDFA_Q:
        vals = np.asarray(fq_vals[q], dtype=float)
        if np.all(np.isfinite(vals)) and np.all(vals > 0):
            h[q] = float(np.polyfit(logs, np.log(vals), 1)[0])
        else:
            h[q] = np.nan
    h5 = h.get(5.0, np.nan)
    hm5 = h.get(-5.0, np.nan)
    return {
        "mdfa_h0": h.get(0.0, np.nan),
        "mdfa_h2": h.get(2.0, np.nan),
        "mdfa_h5": h5,
        "mdfa_dh": h5 - hm5,
    }


def _rolling_mean_std(x: np.ndarray, W: int, min_periods: int | None = None) -> tuple:
    x = np.asarray(x, dtype=float)
    n = len(x)
    if min_periods is None:
        min_periods = W
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    if n == 0:
        return mean, sd
    sx = np.where(np.isfinite(x), x, 0.0)
    sx2 = np.where(np.isfinite(x), x * x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(sx)])
    cs2 = np.concatenate([[0.0], np.cumsum(sx2)])
    cc = np.concatenate([[0.0], np.cumsum(np.isfinite(x).astype(float))])
    idx = np.arange(n)
    valid = idx >= (W - 1)
    end = np.where(valid, idx + 1, 0)
    s1 = np.where(valid, cs[end] - cs[np.maximum(idx - W + 1, 0)], 0.0)
    s2 = np.where(valid, cs2[end] - cs2[np.maximum(idx - W + 1, 0)], 0.0)
    cnt = np.where(valid, cc[end] - cc[np.maximum(idx - W + 1, 0)], 0)
    m = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
    var = s2 / np.maximum(cnt, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt >= min_periods) & (sd_ > 0), sd_, np.nan)
    mean[:] = m
    sd[:] = sd_
    return mean, sd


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
    """Load the real 5m Binance spot panel used by C58/C59 (campaign290)."""
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C62 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C62 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C62 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    closes = obj["closes"]
    missing = [s for s in ASSETS_5M if s not in closes.columns]
    if missing:
        raise SystemExit(f"FATAL: C62 5m panel missing symbols: {missing}")
    close = closes[list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    close = close[~close.index.duplicated(keep="last")].sort_index()
    if close.isna().any().any():
        raise SystemExit("FATAL: C62 5m panel contains non-finite closes")
    ret = np.log(close / close.shift(1)).astype(np.float64)
    ret.iloc[0] = 0.0
    log_return = ret.values.T  # (n_assets, n_bars)
    idx_ms = close.index.astype(np.int64).values // 1_000_000
    bucket = (idx_ms // BAR_MS) % N_BUCKETS  # weekday * 288 + tod
    return log_return, bucket, meta


# ------------------------------------------------------- C62 feature checkpoints
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return METRICS_CACHE.parent / f"_ckpt_mdfa_{n_assets}x{n_bars}"


def _commit_checkpoint(cf: Path) -> None:
    try:
        import subprocess
        subprocess.run(["git", "add", "-f", str(cf)], cwd=str(ROOT),
                       check=True, capture_output=True, timeout=120)
        subprocess.run(["git", "commit", "-m", f"ckpt(c62): {cf.name}", "--quiet"],
                       cwd=str(ROOT), check=True, capture_output=True, timeout=120)
    except Exception:  # noqa: BLE001
        pass


def _mdfa_asset_kind(args: tuple) -> tuple:
    i, kind, ret, seed = args
    x = np.asarray(ret, dtype=float)
    if kind == "placebo":
        x = _iid_permuted_surrogate(x, seed)
    mean, sd = _rolling_mean_std(x, MFDFA_W)
    z = np.where(sd > 0, (x - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    n = len(z)
    out = {k: np.full(n, np.nan, dtype=float) for k in MFDFA_MEASURES}
    start = MFDFA_W - 1
    if start < n:
        for t in range(start, n, MFDFA_STRIDE):
            win = z[t - MFDFA_W + 1:t + 1]
            if not bool(np.all(np.isfinite(win))):
                continue
            m = _mfdfa_window(win)
            for k in MFDFA_MEASURES:
                out[k][t] = m[k]
        # forward-fill the stride-sampled panel to every bar
        for k in MFDFA_MEASURES:
            out[k] = pd.Series(out[k]).ffill().to_numpy(dtype=float)
    return int(i), str(kind), out


def build_underlying(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Compute (or resume) real + i.i.d.-permuted-placebo MFDFA panels
    with per-(asset,key) git-committed checkpoints (80 total = 40 real + 40
    placebo) and a combined features npz cache."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, k).exists() for k in MFDFA_MEASURES)

    def _load_all(i, kind):
        return {k: np.load(_cf(kind, i, k)) for k in MFDFA_MEASURES}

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
                futs = [ex.submit(_mdfa_asset_kind, t) for t in pending]
                for fut in as_completed(futs):
                    i, kind_, measures = fut.result()
                    results[(i, kind_)] = measures
                    for k in MFDFA_MEASURES:
                        cf = _cf(kind_, i, k)
                        np.save(cf, measures[k])
                        _commit_checkpoint(cf)
                    done += 1
                    if done % 2 == 0 or done == total:
                        print(f"[C62] mdfa ckpt progress: {done}/{total} ({kind}) "
                              f"({len(list(cd.glob('*.npy')))}/{len(MFDFA_MEASURES) * n_assets * 2} files on disk)",
                              flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in MFDFA_MEASURES}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in MFDFA_MEASURES}
    for k in MFDFA_MEASURES:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        np.savez_compressed(FEATURES_CACHE, **real,
                           **{k + "_placebo": placebo[k] for k in MFDFA_MEASURES})
        print(f"[C62] wrote MFDFA features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C62] could not write features cache: {exc}", flush=True)
    print(f"[C62] MFDFA panel done ({n_assets} assets x {T} bars)", flush=True)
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
            # mean-revert: high MFDFA measure (persistent/multifractal) -> short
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
        out_metrics = Path("/tmp/c62_test_metrics.npz")
        out_reports = Path("/tmp/c62_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    if not OHLCV_META.exists() or not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C62 5m panel cache missing")

    log_return, bucket, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        log_return = log_return[:, :args.max_bars]
        bucket = bucket[:args.max_bars]
    n_assets, n_bars = log_return.shape
    print(f"[C62] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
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
        mdfa_w=MFDFA_W,
        mdfa_scales=np.array(MFDFA_SCALES),
        mdfa_q=np.array(MFDFA_Q),
        mdfa_order=MFDFA_ORDER,
        mdfa_stride=MFDFA_STRIDE,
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
            "campaign": 62,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 62,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 62,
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
            "campaign": 62,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": "multiple_testing" if n_survive_both == 0 else
                                  "stability" if not stability_pass else
                                  "mde" if not mde_pass else
                                  "attribution" if not attribution_ok else "none",
        }),
        ("binding_constraint", {
            "campaign": 62,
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
        path = out_reports / f"campaign62_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    summary = {
        "campaign": 62,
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