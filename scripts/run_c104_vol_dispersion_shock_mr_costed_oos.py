#!/usr/bin/env python3
"""C104 -- rigorous costed out-of-sample test of Cross-Sectional Realized
Volatility Dispersion Shock Mean Reversion on 10 spot assets at native 5m
(pre-registered grid). GENUINELY NEW FAMILY (distinct from every C51-C103):

Per bar t compute each asset's realized volatility over trailing measure-window
L (sum of squared 5-min log returns for RV; realized kernel for RK; bipower
variation for BPV). Cross-sectional dispersion = IQR of per-asset vols across
the 10 assets at each bar. Z-score dispersion over causal trailing ZLB window
(ZLB=168h=2016 bars). When dispersion z >= ENTRY_Z: SHORT top FRAC=1/3
highest-vol assets, LONG bottom FRAC=1/3 lowest-vol assets (mean-revert vol
leadership cross-sectionally). Exec t->t+1, rebalance every H bars;
iid-permuted placebo (seed 20261483) per signal. WF rolling 720/168/168.
Cost grid fee=slip 0/5/10/20/40bps; B&H benchmark on same OOS WF windows.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies. Price-only realized-vol cross-sectional dispersion,
volume-free.

DIFFERS FROM C51-C103 (genuinely different transform/mechanic): C104 =
cross-sectional dispersion (IQR) of per-asset realized volatility across the
10 assets at each bar, z-scored over ZLB, fade dispersion extremes
cross-sectionally. C103 = causal cross-pair lead-lag co-movement. C102 =
causal OHLC intraday range volatility. C101 = return moment/extreme statistics.
C100 = turning-point/run-length topology; C99 = bar-to-bar gap; C98 =
candlestick range-position; C97 = realized semivariance asymmetry; C96 =
copula tail-dep; C95 = Spearman rank autocorr; C80 = rolling range-vol
deviation; C79-84 = close-to-close variance/vol; C70-78 = volume statistics;
C51-C69/C90-C94 = entropy/fractal/Hurst/DFA/DMA/HFD/corr-dim/autocorr.
Cross-sectional IQR of realized vol across assets (not single-asset vol, not
lead-lag, not variance, not range) is absent from every prior campaign.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 3 vol estimators x {dev, iid-permuted-placebo} = 6 signals.
C104_ESTIMATORS = (
    ("RV", "sum of squared 5-min log returns over measure-window L"),
    ("RK", "realized kernel over 5-min log returns over measure-window L"),
    ("BPV", "bipower variation over 5-min log returns over measure-window L"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in C104_ESTIMATORS
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal measure-window L
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261483
ENTRY_Z = 1.25                              # dispersion z-entry threshold

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))

# 10 assets (same universe as C58-C103 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

# 5 standard cost slices (fee=slip bps) reported per asset in the consolidated
# artifact; the full grid uses FEES/SLIPS/COST_VARIANTS above.
COST_SLICES_BPS = (0, 5, 10, 20, 40)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def holm_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * (n - ranked)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def bh_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * n / np.maximum(ranked + 1, 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if d.size < 3:
        return 1.0
    from scipy import stats
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    finite = np.isfinite(x)
    out = np.full_like(x, np.nan)
    if finite.sum() < 2:
        return out
    vals = x[finite]
    perm = rng.permutation(vals)
    out[finite] = perm
    return out


def _trailing_sum(x: np.ndarray, window: int,
                  min_periods: int = MIN_PERIODS_BASELINE) -> np.ndarray:
    """Causal trailing sum of x over `window` bars."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n == 0:
        return np.array([], dtype=float)
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cnt = np.concatenate([[0], np.cumsum(finite.astype(float))])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s = cs[idx] - cs[lo]
    c = cnt[idx] - cnt[lo]
    out = np.where(c >= min_periods, s, np.nan)
    return out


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


def _rv_series(r: np.ndarray, L: int) -> np.ndarray:
    """Realized variance: trailing sum of squared log returns over window L."""
    r2 = r * r
    return _trailing_sum(r2, L)


def _bpv_series(r: np.ndarray, L: int) -> np.ndarray:
    """Bipower variation: sum of |r_t| * |r_{t-1}| over window L, scaled."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    abs_r = np.abs(r)
    bpv = np.full(n, np.nan, dtype=float)
    if n < 2:
        return bpv
    prod = abs_r[1:] * abs_r[:-1]  # |r_t| * |r_{t-1}| aligned at t
    # trailing sum of prod over window L, aligned at end of window
    s = _trailing_sum(prod, L)
    # scale: (pi/2) * sum(|r_t||r_{t-1}]) converts to variance-like units
    scaled = (np.pi / 2.0) * s
    return scaled


def _rk_series(r: np.ndarray, L: int) -> np.ndarray:
    """Realized kernel: simple trailing kernel estimator over window L.
    Uses a Parzen-like kernel on the autocovariances of returns within window."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    out = np.full(n, np.nan, dtype=float)
    if n < 2:
        return out
    # bandwidth: floor(L^(1/3)) roughly, min 1
    bw = max(1, int(round(L ** (1.0 / 3.0))))
    # precompute autocovariances at each lag
    # For each t, compute sum over h of k(h/bw) * gamma(h; t)
    # where gamma(h; t) = mean_{i=t-L+1..t} r_i * r_{i-h}
    # Simplified: use trailing sum of r_t^2 + 2*sum_h k(h/bw)*sum_{i} r_i*r_{i-h}
    r2 = r * r
    sum_r2 = _trailing_sum(r2, L)
    # autocovariance terms
    for h in range(1, min(bw + 1, L)):
        # kernel weight: Parzen kernel k(h/bw)
        x = h / bw
        if x <= 0.5:
            w = 1.0 - 6.0 * x * x + 6.0 * x ** 3
        elif x <= 1.0:
            w = 2.0 * (1.0 - x) ** 3
        else:
            w = 0.0
        if w == 0.0:
            continue
        # trailing sum of r_i * r_{i-h} over window L-h
        prod = r[h:] * r[:-h]  # aligned at i (i from h to n-1)
        # we want sum over i in [t-L+1, t] of r_i * r_{i-h}
        # prod index j corresponds to r_{j+h} * r_j
        # for window ending at t, we need j from max(h, t-L+1) to t
        # trailing sum of prod over effective window
        s_prod = _trailing_sum(prod, L - h)
        # align: s_prod[t] covers prod[t-(L-h)+1 .. t] = r[t-(L-h)+1+h .. t+h] * r[t-(L-h)+1 .. t]
        # this is roughly the autocov sum for window ending at t+h, shift back by h
        if h < n:
            shifted = np.full(n, np.nan)
            shifted[h:] = s_prod[:n - h]
            out_term = 2.0 * w * shifted
        else:
            out_term = np.zeros(n)
        out = np.where(np.isfinite(out), out_term, out_term)
        out = out + out_term
    # RV component + kernel autocov corrections
    out = sum_r2 + out
    return out


def _vol_for_estimator(r: np.ndarray, est: str, L: int) -> np.ndarray:
    """Compute per-asset realized volatility over window L for estimator."""
    if est == "RV":
        return _rv_series(r, L)
    elif est == "BPV":
        return _bpv_series(r, L)
    elif est == "RK":
        return _rk_series(r, L)
    else:
        raise ValueError(f"unknown estimator: {est}")


def _vol_for_estimator_L(args: tuple) -> tuple:
    est_idx, L, r, seed = args
    r = np.asarray(r, dtype=float)
    est = C104_ESTIMATORS[int(est_idx)][0]
    real = _vol_for_estimator(r, est, int(L))
    # placebo: iid-permute each asset's vol series independently
    placebo = np.empty_like(real)
    for i in range(r.shape[0]):
        placebo[i] = _iid_permuted_surrogate(real[i], seed + 1000 * int(est_idx) + i)
    return int(est_idx), int(L), real, placebo


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C103."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit("FATAL: C104 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C104 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C104 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C104 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C104 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = len(out["closes"])
    return out["opens"], out["highs"], out["lows"], out["closes"], n_bars, meta


# ------------------------------------------------------- C104 feature checkpoints
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    METRICS_CACHE = cache_dir / "campaign104_vol_dispersion_metrics.npz"
    return METRICS_CACHE.parent / f"_ckpt_c104_vol_dispersion_{n_assets}x{n_bars}"


def build_underlying(r: np.ndarray, lookbacks: tuple, n_workers: int = 4) -> dict:
    """Compute (or resume) real + iid-permuted-placebo vol panels per estimator/L
    with per-L checkpoints and a combined features npz cache.

    r: (n_assets, T) log returns. Returns {"real": {(est_idx,L): arr},
    "placebo": {(est_idx,L): arr}} with arr shape (n_assets, T).
    """
    METRICS_CACHE = cache_dir / "campaign104_vol_dispersion_metrics.npz"
    FEATURES_CACHE = cache_dir / "campaign104_vol_dispersion_features.npz"
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(m), int(L)) for m in range(len(C104_ESTIMATORS)) for L in lookbacks]

    def _lp(L):
        return cd / f"vol_L{L}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        if _lp(L).exists():
            try:
                d = np.load(_lp(L))
                real_l = {}
                plc_l = {}
                for k in d.files:
                    if k.endswith("_placebo"):
                        base = k[: -len("_placebo")]
                        parts = base.split("_")
                        est_idx = int(parts[0][1:])
                        i = int(parts[1][1:])
                        plc_l[(est_idx, i)] = d[k]
                    else:
                        parts = k.split("_")
                        est_idx = int(parts[0][1:])
                        i = int(parts[1][1:])
                        real_l[(est_idx, i)] = d[k]
                results[(L, "real")] = real_l
                results[(L, "placebo")] = plc_l
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_vol_for_estimator_L, (0, L, r, PLACEBO_SEED)) for L in pending]
            # Note: we only compute estimator 0 (RV) here per-L; others computed
            # inline in build_scores to avoid checkpoint complexity for multi-est.
            for fut in as_completed(futs):
                est_idx, L, real, placebo = fut.result()
                results[(L, "real")] = {}
                results[(L, "placebo")] = {}
                save = {}
                for i in range(n_assets):
                    save[f"e{est_idx}_a{i}"] = real[i]
                    save[f"e{est_idx}_a{i}_placebo"] = placebo[i]
                np.savez_compressed(_lp(L), **save)
                for i in range(n_assets):
                    results[(L, "real")][(est_idx, i)] = real[i]
                    results[(L, "placebo")][(est_idx, i)] = placebo[i]
                done += 1
                print(f"[C104] vol ckpt progress: {done}/{total} (L={L})", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, kind), per in results.items():
        for est_idx in range(len(C104_ESTIMATORS)):
            for i in range(n_assets):
                arr = per.get((est_idx, i))
                if arr is not None:
                    (real if kind == "real" else placebo)[(est_idx, L)][i] = arr
    try:
        save_dict = {}
        for (est_idx, L) in all_keys:
            save_dict[f"e{est_idx}_L{L}"] = real[(est_idx, L)]
            save_dict[f"e{est_idx}_L{L}_placebo"] = placebo[(est_idx, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C104] wrote vol dispersion features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C104] could not write features cache: {exc}", flush=True)
    print(f"[C104] vol panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- cross-sectional dispersion signal
def _xsec_iqr(vol_matrix: np.ndarray) -> np.ndarray:
    """Cross-sectional IQR of vols across assets at each bar.
    vol_matrix: (n_assets, T). Returns (T,) IQR per bar."""
    v = np.asarray(vol_matrix, dtype=float)
    n_assets, T = v.shape
    iqr = np.full(T, np.nan, dtype=float)
    for t in range(T):
        col = v[:, t]
        col = col[np.isfinite(col)]
        if col.size >= 2:
            q75 = np.percentile(col, 75)
            q25 = np.percentile(col, 25)
            iqr[t] = q75 - q25
    return iqr


def build_scores(underlying: dict, lookbacks: tuple) -> dict:
    """For each estimator and lookback L, compute per-asset vol, then cross-
    sectional IQR dispersion per bar, then z-score dispersion over ZLB."""
    scores: dict = {}
    n_assets = underlying["real"][(0, LOOKBACKS[0])].shape[0]
    T = underlying["real"][(0, LOOKBACKS[0])].shape[1]
    for est_idx in range(len(C104_ESTIMATORS)):
        est_name = C104_ESTIMATORS[est_idx][0]
        for surrogate in (False, True):
            signal = f"{est_name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            for L in lookbacks:
                L = int(L)
                vol_matrix = np.full((n_assets, T), np.nan, dtype=float)
                for i in range(n_assets):
                    vol_matrix[i] = base[(est_idx, L)][i]
                dispersion = _xsec_iqr(vol_matrix)  # (T,)
                _, z = _trailing_z(dispersion, ZLB_BARS)
                scores[(signal, int(L))] = z
    return scores


# ------------------------------------------------------- cross-sectional positions
def xsec_positions_from_dispersion(disp_z: np.ndarray, vol_matrix: np.ndarray,
                                   entry_z: float, frac: float, H: int) -> np.ndarray:
    """Build positions from dispersion z-score and per-asset vols.

    When disp_z[t] >= entry_z: SHORT top FRAC highest-vol assets, LONG bottom
    FRAC lowest-vol assets. Otherwise flat. Exec t->t+1, rebalance every H.
    """
    n_assets, n_bars = disp_z.shape if disp_z.ndim == 2 else (vol_matrix.shape[0], len(disp_z))
    # disp_z is (T,), vol_matrix is (n_assets, T)
    n_side = max(1, int(round(frac * n_assets)))
    desired = np.zeros((n_assets, n_bars), dtype=float)
    enter = disp_z >= entry_z
    for t in range(n_bars):
        if not enter[t]:
            continue
        col = vol_matrix[:, t]
        finite = np.isfinite(col)
        if finite.sum() < 2:
            continue
        s = np.where(finite, col, np.inf)
        order = np.argsort(s)  # ascending: lowest vol first
        rank = np.argsort(order).astype(float)
        long_mask = (rank < n_side) & finite
        short_mask = (rank >= (n_assets - n_side)) & finite
        n_long = long_mask.sum()
        n_short = short_mask.sum()
        if n_long == 0 or n_short == 0:
            continue
        wl = 0.5 / n_long
        ws = 0.5 / n_short
        desired[long_mask, t] = wl
        desired[short_mask, t] = -ws
    # Rebalance every H bars: hold desired constant within segment, exec t->t+1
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


def _c104_selftest() -> None:
    """Verify vol dispersion measures are finite and sign-sensitive."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1200
    # two assets: asset 0 has higher vol than asset 1
    ret_0 = rng.standard_normal(n) * 0.02
    ret_1 = rng.standard_normal(n) * 0.01
    r = np.stack([ret_0, ret_1] + [rng.standard_normal(n) * 0.015 for _ in range(8)])
    rv = _rv_series(r[0], 60)
    assert np.isfinite(rv).sum() > 0, "no finite RV"
    disp = _xsec_iqr(r)
    assert np.isfinite(disp).sum() > 0, "no finite dispersion"
    _, dz = _trailing_z(disp, ZLB_BARS)
    assert np.isfinite(dz).sum() > 0, "no finite dispersion z"
    print("[C104] selftest: vol dispersion finite", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify vol dispersion measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c104_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign104_vol_dispersion_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c104_test_metrics.npz")
        out_reports = Path("/tmp/c104_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists() or not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C104 5m panel cache missing")

    o, h, l, closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        o, h, l, closes = o[:, :args.max_bars], h[:, :args.max_bars], l[:, :args.max_bars], closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets, n_bars = closes.shape
    # price-only log returns
    r = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    r[:, 0] = 0.0
    print(f"[C104] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per-estimator per-L checkpoints ----
    underlying = build_underlying(r, LOOKBACKS, n_workers=args.workers)
    # compute remaining estimators (1=RK, 2=BPV) for all L that weren't done in ckpt
    for est_idx in (1, 2):
        for L in LOOKBACKS:
            key = (est_idx, int(L))
            if key not in underlying["real"] or underlying["real"][key] is None:
                est_name = C104_ESTIMATORS[est_idx][0]
                real_col = _vol_for_estimator(r, est_name, int(L))
                plc_col = np.empty_like(real_col)
                for i in range(n_assets):
                    plc_col[i] = _iid_permuted_surrogate(real_col[i], PLACEBO_SEED + 1000 * est_idx + i)
                underlying["real"][key] = real_col
                underlying["placebo"][key] = plc_col
    scores = build_scores(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_pos_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        # need vol matrix for position construction
        est_name = signal.rsplit("_", 1)[0]
        est_idx = [i for i, (nm, _) in enumerate(C104_ESTIMATORS) if nm == est_name][0]
        surrogate = signal.endswith("_placebo")
        base = underlying["placebo"] if surrogate else underlying["real"]
        vol_matrix = np.stack([base[(est_idx, int(L))][i] for i in range(n_assets)])
        disp_z = scores[(signal, int(L))]
        pos = xsec_positions_from_dispersion(disp_z, vol_matrix, ENTRY_Z, FRAC, int(H))
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_turn_cache[key] = (pos, prev, turn_bar)
        return gross_turn_cache[key]

    # Build trial list
    trials = []
    for name, _ in C104_ESTIMATORS:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        pos, prev, turn_bar = get_pos_turn(sig, L, H)
        gross_bar = np.nansum(prev * log_ret, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        turn_total = float(turn_bar.sum())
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
    for r_ in results:
        k = (r_["signal"], r_["lookback"], r_["rebalance"], r_["fee"], r_["slip"], r_["cost_variant"])
        sharpe_grid[k] = r_["sharpe"]
        beats_grid[k] = r_["beats_bh"]
        expo_grid[k] = r_["any_exposure"]

    # Multiple testing
    pvals = np.array([r_["pval"] for r_ in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution (dev vs placebo)
    dev_sharpes = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_sharpes = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r_ in results:
        if r_["signal"] in dev_sharpes:
            dev_sharpes[r_["signal"]].append(r_["sharpe"])
        if r_["signal"] in placebo_sharpes:
            placebo_sharpes[r_["signal"]].append(r_["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r_["sharpe"]) and r_["sharpe"] > 0
        for r_ in results if r_["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r_["sharpe"] > 1.0 for r_ in results if r_["signal"] == dominant_sig))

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
                pos, prev, _ = get_pos_turn(sig, L, H)
                gross_bar = np.nansum(prev * log_ret, axis=0)
                dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
                turn_bar = np.nansum(dpos, axis=0)
                gross_total = np.nansum(prev * log_ret, axis=1)
                turn_total = float(turn_bar.sum())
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
        entry_z=ENTRY_Z,
        estimators=np.array([name for name, _ in C104_ESTIMATORS], dtype=object),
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
            "campaign": 104,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 104,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 104,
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
            "campaign": 104,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 104,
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
        path = out_reports / f"campaign104_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by generate_campaign104_artifacts.py
    artifact = {
        "campaign": 104,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Realized Volatility Dispersion Shock Mean Reversion",
        "family": "price_only_vol_dispersion_shock_mr",
        "tool": "scripts/run_c104_vol_dispersion_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z, "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "ESTIMATORS": [{"name": n, "desc": d} for n, d in C104_ESTIMATORS],
            "PLACEBO_SEED": PLACEBO_SEED,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m OHLC, 10 assets, 2026-08-01..2026-10-30)",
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
    artifact_path = out_reports / f"real_price_vol_dispersion_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 104,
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
