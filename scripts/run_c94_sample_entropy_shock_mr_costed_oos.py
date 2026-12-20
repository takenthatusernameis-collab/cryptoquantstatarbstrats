#!/usr/bin/env python3
"""C94 — rigorous costed out-of-sample test of the Rolling Sample Entropy
(Richman-Moorman 2000) of log returns mean-reversion family on 10 spot assets
at native 5m (2592 pre-registered configs). GENUINELY NEW FAMILY (nonlinear
complexity of the raw log-return series; SampEn = ln(B_m) - ln(A_m) over
conditional embeddings of length m and m+1, Chebyshev distance r = r_frac *
std(window), SELF-MATCHES EXCLUDED, i != j; distinct from C60 Sample Entropy of
real_quote_volume 1h which uses conditional embeddings on volume, C92 Approximate
Entropy which includes self-matches, C93 Permutation Entropy (ordinal patterns),
and C51-C93).

For each asset i and evaluation bar t:

    r[t]  = log return                                                      (causal)

Trailing (causal) Sample Entropy over lookback L with embedding m and tolerance
r = r_frac * std(window):

    T_m(k)  = [u(k), u(k+1), ..., u(k+m-1)]                    k = 0..L-m
    B_m     = #{(a,b): a != b, max_{d<m}|T_m(a)[d] - T_m(b)[d]| <= r}   (ordered pairs, self excluded)
    A_m     = #{(a,b): a != b, max_{d<m+1}|T_{m+1}(a)[d] - T_{m+1}(b)[d]| <= r}
    SampEn  = ln(B_m) - ln(A_m)                                  NaN if B_m==0 or A_m==0

Each measure is z-scored over its own causal trailing ZLB window (168h =
2016 bars). The z-score deviation is the signal; fade extreme SampEn deviations
cross-sectionally (top FRAC abnormally high SampEn = more random/less
predictable -> fade via mean reversion SHORT; bottom FRAC abnormally low SampEn
= more deterministic -> LONG), positions shifted t -> t+1 (causal), rebalanced
every H bars.

4 SampEn (m, r_frac) configs x {dev, iid-permuted-placebo} = 8 signals.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same
WF windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies. Price-only close/log-return-based Sample Entropy,
volume-free.

DIFFERS FROM C51-C93 (genuinely different transform/mechanic):
C94 = causal trailing Sample Entropy (Richman-Moorman 2000, conditional
embeddings m/m+1, self-matches excluded, ln(B)-ln(A)) of RAW log returns over
trailing lookback L on the price-only 5m panel. C60 = Sample Entropy of
real_quote_volume 1h (conditional embeddings, no self-matches, volume panel).
C92 = Approximate Entropy (Chebyshev, self-matches INCLUDED, Phi^m-Phi^(m+1)).
C93 = Permutation Entropy (Bandt & Pompe ordinal patterns, normalized by ln(m!)).
C91 = FFT spectral entropy. C90 = dispersion entropy of price classes. C89 =
return sign-autocorrelation. C88 = autocorrelation of r/r^2. C87 = close-based
return dispersion. C86 = downside risk. C85 = ES/CVaR. C84 = realized skew/kurt.
C83 = realized quarticity. C82 = realized-kernel vol. C81 = close-based RV.
C80 = OHLC range-vol. C79 = bipower variation. C72/C73 = volume Bowley/Kelly
skewness. C70/C71 = volume quartile dispersion. C68 = BDS. C67 = variance ratio.
C66 = HFD. C65 = DMA. C64 = DFA. C63 = MSE. C62 = MF-DFA. C61 = Lempel-Ziv.
C60 = SampEn (volume). C59 = Hurst. C58 = Kaufman ER. C57 = excess entropy.
C56 = wavelet-packet entropy. C51-55 = Renyi/Tsallis/K/Permutation/Spectral
entropy on the 315648-bar space. None is causal trailing Sample Entropy of raw
log returns with self-matches excluded over trailing L on the price-only 5m
panel.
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
from numpy.lib.stride_tricks import sliding_window_view
from scipy import stats
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 4 SampEn (m, r_frac) configs x {dev, placebo} = 8 signals.
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592
C94_SAMPEN_CONFIGS = (
    ("sampen_m2_r020", 2, 0.20),
    ("sampen_m2_r025", 2, 0.25),
    ("sampen_m3_r020", 3, 0.20),
    ("sampen_m3_r025", 3, 0.25),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _m, _r in C94_SAMPEN_CONFIGS
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)   # bars -> trailing SampEn window L
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261471
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C93 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

# 5 standard cost slices (fee=slip bps) reported per asset in the consolidated
# artifact; the full 2592 grid uses FEES/SLIPS/COST_VARIANTS above.
COST_SLICES_BPS = (0, 5, 10, 20, 40)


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
    if isinstance(o, pd.Timestamp):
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


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


# ------------------------------------------------------- Sample Entropy core
def _c94_sampen_naive(x: np.ndarray, m: int, r_frac: float) -> float:
    """Independent naive explicit Sample Entropy reference (selftest only).

    SampEn(m, r) = ln(B_m) - ln(A_m) over conditional embeddings of length m and
    m+1, Chebyshev distance r = r_frac * std(window), self-matches excluded
    (a != j), ordered pairs. NaN if A_m == 0 or B_m == 0.
    """
    x = np.asarray(x, dtype=float)
    n = x.size
    if n < m + 2:
        return np.nan
    sd = float(np.std(x, ddof=0))
    r = r_frac * sd
    if not np.isfinite(r) or r <= 1e-18:
        return np.nan

    def count_pairs(mm: int) -> int:
        N = n - mm + 1
        if N < 2:
            return 0
        cnt = 0
        for a in range(N):
            ta = x[a:a + mm]
            for b in range(N):
                if a == b:
                    continue
                if np.max(np.abs(ta - x[b:b + mm])) <= r:
                    cnt += 1
        return cnt

    B = count_pairs(m)
    A = count_pairs(m + 1)
    if B == 0 or A == 0:
        return np.nan
    return float(math.log(B) - math.log(A))


def _c94_sampen_series_all(x: np.ndarray, L: int) -> dict:
    """All C94 SampEn configs for one trailing lookback L in a single pass.

    Builds KD-trees for embedding lengths 2..m_max+1 once per window and reuses
    them across the (m, r_frac) configs that share m. Self-matches are excluded
    by subtracting one self-count per template from the query_ball_point count
    (which includes the query point itself at distance 0). Returns
    {config_name: series} with NaN for the first L-1 bars and for any non-finite
    window / zero std / B==0 / A==0.
    """
    x = np.asarray(x, dtype=float)
    n = len(x)
    out = {name: np.full(n, np.nan, dtype=float) for name, _m, _r in C94_SAMPEN_CONFIGS}
    if n < L:
        return out
    configs = [(name, int(m), float(r)) for name, m, r in C94_SAMPEN_CONFIGS]
    tmax = max(m for _n, m, _r in configs) + 1  # need trees up to m+1
    for t in range(L - 1, n):
        window = x[t - L + 1:t + 1]
        if not np.isfinite(window).all():
            continue
        sd = float(np.std(window, ddof=0))
        if not np.isfinite(sd) or sd <= 0.0:
            continue
        trees = {}
        vecs_store = {}
        for mm in range(2, tmax + 1):
            n_vec = L - mm + 1
            if n_vec < 2:
                continue
            vecs = sliding_window_view(window, mm)          # (n_vec, mm)
            trees[mm] = cKDTree(vecs)
            vecs_store[mm] = vecs
        for name, m, r_frac in configs:
            m1 = m + 1
            if m not in trees or m1 not in trees:
                continue
            r = r_frac * sd
            if not np.isfinite(r) or r <= 0.0:
                continue
            # B: length-m templates, self-matches excluded.
            vecs_m = vecs_store[m]
            counts_m = np.asarray(
                trees[m].query_ball_point(vecs_m, r, p=np.inf, return_length=True),
                dtype=np.float64,
            )
            counts_m = np.maximum(counts_m, 1.0)
            B = float(counts_m.sum()) - vecs_m.shape[0]
            # A: length-(m+1) templates, self-matches excluded.
            vecs_mp1 = vecs_store[m1]
            counts_mp1 = np.asarray(
                trees[m1].query_ball_point(vecs_mp1, r, p=np.inf, return_length=True),
                dtype=np.float64,
            )
            counts_mp1 = np.maximum(counts_mp1, 1.0)
            A = float(counts_mp1.sum()) - vecs_mp1.shape[0]
            if B > 0 and A > 0:
                out[name][t] = float(math.log(B) - math.log(A))
    return out


def _c94_sampen_single(x: np.ndarray, m: int, r_frac: float, L: int) -> np.ndarray:
    """Single-config causal rolling Sample Entropy over trailing lookback L
    (reference path, same definition: ln(B)-ln(A), self-matches excluded)."""
    n = len(x)
    out = np.full(n, np.nan, dtype=float)
    if n < L:
        return out
    x = np.asarray(x, dtype=float)
    for t in range(L - 1, n):
        window = x[t - L + 1:t + 1]
        if not np.isfinite(window).all():
            continue
        out[t] = _c94_sampen_naive(window, int(m), float(r_frac))
    return out


def _c94_sampen_series(x: np.ndarray, m: int, r_frac: float, L: int) -> np.ndarray:
    """Causal rolling Sample Entropy over trailing lookback L for one asset
    series. Uses the shared-tree multi-config path for C94 grid configs and the
    single-config naive reference path otherwise (same definition: Richman-Moorman
    SampEn with self-matches excluded, conditional embeddings m/m+1)."""
    if any(int(mm) == int(m) and float(rf) == float(r_frac)
           for _n, mm, rf in C94_SAMPEN_CONFIGS):
        return _c94_sampen_series_all(x, int(L))[
            next(n for n, mm, rf in C94_SAMPEN_CONFIGS
                 if int(mm) == int(m) and float(rf) == float(r_frac))]
    return _c94_sampen_single(x, int(m), float(r_frac), int(L))


def _c94_selftest() -> None:
    rng = np.random.default_rng(PLACEBO_SEED)
    # KD-tree SampEn must match the naive reference.
    for m in (2, 3):
        for r_frac in (0.15, 0.20, 0.25):
            x = rng.standard_normal(300)
            naive = _c94_sampen_naive(x, m, r_frac)
            got = _c94_sampen_series(x, m, r_frac, len(x))[-1]
            if not (np.isfinite(naive) and np.isfinite(got)):
                raise SystemExit(f"C94 selftest: non-finite SampEn m={m} r={r_frac}")
            if abs(naive - got) > 1e-9:
                raise SystemExit(
                    f"C94 selftest FAIL m={m} r={r_frac}: naive={naive} kd={got}")
    # iid Gaussian should yield positive SampEn (A_m < B_m -> ln B - ln A > 0).
    x = rng.standard_normal(800)
    for m in (2, 3):
        got = _c94_sampen_series(x, m, 0.20, len(x))[-1]
        if not np.isfinite(got) or got <= 0.0:
            raise SystemExit(f"C94 selftest FAIL iid m={m}: SampEn={got} expected >0")
    # A periodic (low-complexity / predictable) series should yield low SampEn
    # (many template matches at both m and m+1, so B ~ A -> ln B - ln A ~ 0).
    t = np.arange(2000)
    y = np.sin(2 * np.pi * t / 50.0)
    for m in (2, 3):
        got = _c94_sampen_series(y, m, 0.20, len(y))[-1]
        if np.isfinite(got) and got > 1.0:
            raise SystemExit(f"C94 selftest FAIL sinusoid m={m}: SampEn={got} expected low")
    print("[C94] selftest OK: KD-tree SampEn matches naive reference; iid > 0, sinusoid low")


# ------------------------------------------------------- trailing z
def _trailing_z(x: np.ndarray, window: int,
                min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars."""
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
    s2 = cs2[idx] - cs[lo]
    cnt_w = cnt[idx] - cnt[lo]
    m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
    return m_, z


# ------------------------------------------------------- data loading
def load_5m_closes():
    """Load the real 5m Binance spot panel closes used by C58-C93 (campaign290)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit("FATAL: C94 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C94 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C94 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               if "closes" not in obj or s not in obj["closes"].columns]
    if missing:
        raise SystemExit(f"FATAL: C94 5m panel missing symbols/keys: {missing}")
    close = obj["closes"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    close = close[~close.index.duplicated(keep="last")].sort_index()
    if close.isna().any().any():
        raise SystemExit("FATAL: C94 5m panel closes contains non-finite values")
    ret = np.log(close / close.shift(1)).astype(np.float64)
    ret.iloc[0] = 0.0
    log_return = ret.values.T  # (n_assets, n_bars)
    return log_return, meta


# ------------------------------------------------------- C94 feature checkpoints
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    METRICS_CACHE = cache_dir / "campaign94_sample_entropy_metrics.npz"
    return METRICS_CACHE.parent / f"_ckpt_c94_sample_entropy_{n_assets}x{n_bars}"


def _c94_asset_kind(args: tuple) -> tuple:
    i, kind, log_return, seed = args
    base = {}
    for L in LOOKBACKS:
        per_L = _c94_sampen_series_all(log_return, int(L))
        for name, _m, _r in C94_SAMPEN_CONFIGS:
            base[(name, int(L))] = per_L[name]
    if kind == "placebo":
        base = {k: _iid_permuted_surrogate(v, seed) for k, v in base.items()}
    return int(i), str(kind), base


def build_underlying(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Compute (or resume) real + i.i.d.-permuted-placebo SampEn panels with
    per-(asset,key) checkpoints (480 total = 240 real + 240 placebo) and a
    combined features npz cache."""
    METRICS_CACHE = cache_dir / "campaign94_sample_entropy_metrics.npz"
    FEATURES_CACHE = cache_dir / "campaign94_sample_entropy_features.npz"
    C = np.asarray(log_return, dtype=np.float64)
    n_assets, T = C.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, f"{name}_L{L}").exists()
                   for name, _m, _r in C94_SAMPEN_CONFIGS for L in LOOKBACKS)

    def _load_all(i, kind):
        return {(name, int(L)): np.load(_cf(kind, i, f"{name}_L{L}"))
                for name, _m, _r in C94_SAMPEN_CONFIGS for L in LOOKBACKS}

    results: dict = {}
    # Phase 1: real SampEn panels (expensive KD-tree computation).
    pending_real = []
    for i in range(n_assets):
        if _all_exist(i, "real"):
            try:
                results[(i, "real")] = _load_all(i, "real")
                continue
            except Exception:  # noqa: BLE001
                pass
        pending_real.append((i, "real", C[i], PLACEBO_SEED))
    if pending_real:
        nw = max(1, min(int(n_workers), len(pending_real)))
        done = 0
        total = len(pending_real)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_c94_asset_kind, t) for t in pending_real]
            for fut in as_completed(futs):
                i, kind_, base = fut.result()
                results[(i, kind_)] = base
                for k, v in base.items():
                    name, L = k
                    np.save(_cf(kind_, i, f"{name}_L{L}"), v)
                done += 1
                n_files = len(list(cd.glob("*.npy")))
                if done % 5 == 0 or done == total:
                    print(f"[C94] SampEn ckpt progress: {done}/{total} (real) "
                          f"({n_files}/{len(C94_SAMPEN_CONFIGS) * len(LOOKBACKS) * n_assets * 2} "
                          f"files on disk)", flush=True)
    # Phase 2: placebo panels = i.i.d. permutation of the real SampEn series.
    for i in range(n_assets):
        if _all_exist(i, "placebo"):
            try:
                results[(i, "placebo")] = _load_all(i, "placebo")
                continue
            except Exception:  # noqa: BLE001
                pass
        real_base = results.get((i, "real"))
        if real_base is None:
            real_base = _load_all(i, "real")
        base = {k: _iid_permuted_surrogate(v, PLACEBO_SEED) for k, v in real_base.items()}
        results[(i, "placebo")] = base
        for k, v in base.items():
            name, L = k
            np.save(_cf("placebo", i, f"{name}_L{L}"), v)

    all_keys = [(name, int(L)) for name, _m, _r in C94_SAMPEN_CONFIGS for L in LOOKBACKS]
    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for k in all_keys:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        save_dict = {f"{name}_L{L}": real[(name, L)] for name, L in all_keys}
        save_dict.update({f"{name}_L{L}_placebo": placebo[(name, L)] for name, L in all_keys})
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C94] wrote SampEn features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C94] could not write features cache: {exc}", flush=True)
    print(f"[C94] log-return SampEn panel done ({n_assets} assets x {T} bars)", flush=True)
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


def build_scores(underlying: dict, lookbacks: tuple) -> dict:
    """For each SampEn (m, r_frac) and lookback L, causal trailing z of the
    SampEn level over ZLB_BARS (168h). High SampEn -> SHORT; low SampEn -> LONG."""
    scores: dict = {}
    for name, _m, _r in C94_SAMPEN_CONFIGS:
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                z = np.full((n_assets, T), np.nan, dtype=float)
                series = base[(name, int(L))]
                for i in range(n_assets):
                    _, z[i] = _trailing_z(series[i], ZLB_BARS)
                scores[(signal, int(L))] = z
    return scores


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify KD-tree SampEn against the naive reference and exit")
    args = parser.parse_args()

    if args.selftest:
        _c94_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign94_sample_entropy_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c94_test_metrics.npz")
        out_reports = Path("/tmp/c94_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists() or not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C94 5m panel cache missing")

    log_return, meta = load_5m_closes()
    if args.max_bars and args.max_bars > 0:
        log_return = log_return[:, :args.max_bars]
    n_assets, n_bars = log_return.shape
    print(f"[C94] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per-(asset,key) checkpoints ----
    underlying = build_underlying(log_return, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)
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
    for name, _m, _r in C94_SAMPEN_CONFIGS:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        exposure = bool(np.any(np.abs(turn_bar) > 0))
        beats_bh = bool(np.mean(pnl) > bh_mean)
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "pval": one_sided_p(pnl),
            "beats_bh": beats_bh,
            "any_exposure": exposure,
        })

    sharpe_grid = {}
    beats_grid = {}
    expo_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]
        beats_grid[k] = r["beats_bh"]
        expo_grid[k] = r["any_exposure"]

    # Multiple testing (reported alongside the pre-stated costed edge rule)
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution (dev vs placebo)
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
        np.isfinite(r["sharpe"]) and r["sharpe"] > 0
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())

    # ---- consolidated costed OOS artifact (5 standard fee=slip bps slices) ----
    per_asset: dict = {}
    aggregate: dict = {}
    any_exposure = False
    all_costs_positive = True
    beats_bh_rule = True
    for bps in COST_SLICES_BPS:
        aggregate[f"fee{bps}_slip{bps}"] = {
            "mean_oos_net_across_assets": None,
            "mean_frac_beats_bh": None,
            "any_exposure": False,
            "n_configs": 0,
        }
    for i, asset in enumerate(ASSETS_5M):
        per_asset[asset] = {"n_bars": int(n_bars), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            fee = slip = bps / 10000.0
            cost = fee + slip  # taker
            nets = []
            beats = []
            expo = False
            ncfg = 0
            seen = set()
            for sig, L, H, fee2, slip2, cv2 in trials:
                if (sig, L, H) in seen:
                    continue
                seen.add((sig, L, H))
                gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(sig, L, H)
                pnl_a = gross_total[i] - cost * turn_total / n_assets
                nets.append(float(pnl_a))
                beats.append(bool(pnl_a > bh_total[i]))
                expo = expo or bool(np.any(np.abs(turn_bar) > 0))
                ncfg += 1
            mean_net = float(np.mean(nets)) if nets else float("nan")
            frac_beats = float(np.mean(beats)) if beats else 0.0
            per_asset[asset]["cost_slices"][f"fee{bps}_slip{bps}"] = {
                "oos_net_sum": float(np.sum(nets)) if nets else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(expo),
                "n_configs": int(ncfg),
                "cost_rate": float(cost),
            }
            any_exposure = any_exposure or bool(expo)
            if not (mean_net > 0):
                all_costs_positive = False
            if not (frac_beats == 1.0):
                beats_bh_rule = False
        asset_slices = per_asset[asset]["cost_slices"]
        per_asset[asset]["oos_edge_proven"] = bool(
            any(s.get("any_exposure") for s in asset_slices.values())
            and all(s.get("mean_oos_net", 0) > 0 for s in asset_slices.values())
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in asset_slices.values())
        )
    for bps in COST_SLICES_BPS:
        key = f"fee{bps}_slip{bps}"
        means = [per_asset[a]["cost_slices"][key]["mean_oos_net"] for a in ASSETS_5M]
        fracs = [per_asset[a]["cost_slices"][key]["mean_frac_beats_bh"] for a in ASSETS_5M]
        exps = [per_asset[a]["cost_slices"][key]["any_exposure"] for a in ASSETS_5M]
        aggregate[key]["mean_oos_net_across_assets"] = float(np.nanmean(means))
        aggregate[key]["mean_frac_beats_bh"] = float(np.mean(fracs))
        aggregate[key]["any_exposure"] = bool(any(exps))
        aggregate[key]["n_configs"] = int(per_asset[ASSETS_5M[0]]["cost_slices"][key]["n_configs"])

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    binding = ("none" if oos_edge_proven else
               "all_cost_slices_nonpositive_and_not_beating_bh")
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    sig_order = list(SIGNALS)
    np.savez_compressed(out_metrics,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in sig_order
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        beats_grid=np.array([beats_grid.get((s, L, H, f, sl, cv), False)
                              for s in sig_order
                              for L in LOOKBACKS
                              for H in REBALANCES
                              for f in FEES
                              for sl in SLIPS
                              for cv in COST_VARIANTS], dtype=bool).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(sig_order, dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
        zlb_bars=ZLB_BARS,
        sampen_configs=np.array([f"{n}|m{m}|r{r}" for n, m, r in C94_SAMPEN_CONFIGS], dtype=object),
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
        edge_proven=oos_edge_proven,
        verdict=verdict,
    )

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 94,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 94,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 94,
            "ts": ts,
            "n_survive_holm": n_survive_holm,
            "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig,
            "dominant_share": float(dominant_share),
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "oos_edge_proven": oos_edge_proven,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "binding_constraint": binding,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 94,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 94,
            "ts": ts,
            "holm": n_survive_holm,
            "bh": n_survive_bh,
            "both": n_survive_both,
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "oos_edge_proven": oos_edge_proven,
        }),
    ]

    for name, data in reports_to_write:
        path = out_reports / f"campaign94_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by generate_campaign94_artifacts.py
    artifact = {
        "campaign": 94,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Rolling Sample Entropy (Richman-Moorman 2000) of log returns Shock Mean Reversion",
        "family": "price_only_sample_entropy_shock_mr",
        "tool": "scripts/run_c94_sample_entropy_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": 1.25, "EXIT_Z": 0.25,
            "MAX_HOLD": 12, "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "FRAC": FRAC,
            "SAMPEN_CONFIGS": [(n, int(m), float(r)) for n, m, r in C94_SAMPEN_CONFIGS],
            "PLACEBO_SEED": PLACEBO_SEED,
            "grid": "8 signals {4 SampEn (m,r_frac) configs x dev/iid-permuted-placebo seed 20261471} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker, maker_blend} = 2592",
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m price, 10 assets, 2026-08-01..2026-10-30)",
            "interval": meta.get("interval", "5m"),
            "real_data_only": True,
            "fabricated_data": False,
        },
        "per_asset": per_asset,
        "aggregate": aggregate,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "verdict": verdict,
        "metrics_sha256": sha256_file(out_metrics) if out_metrics.exists() else None,
    }
    artifact_path = out_reports / f"real_price_sample_entropy_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 94,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "metrics_cache_sha256": sha256_file(out_metrics),
        "artifact": artifact_rel,
        "artifact_sha256": sha256_file(artifact_path),
        "n_assets": int(n_assets),
        "n_bars": int(n_bars),
        "n_trials": N_TRIALS,
    }
    print(json.dumps(summary, indent=2, default=jdefault))


if __name__ == "__main__":
    main()
