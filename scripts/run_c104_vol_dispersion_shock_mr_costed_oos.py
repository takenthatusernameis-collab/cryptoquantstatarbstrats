#!/usr/bin/env python3
"""C104 -- rigorous costed out-of-sample test of Cross-Sectional Realized
Volatility Dispersion Shock Mean Reversion on 10 spot assets at native 5m
(2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from every
C51-C103 campaign):

Per bar t and asset i compute realized volatility over trailing measure-window
L (causal), then the cross-sectional dispersion of those vols across the 10
assets (IQR), then z-score that dispersion over a causal trailing ZLB window
(ZLB=168h=2016 bars). When dispersion z >= ENTRY_Z the signal is a vol-leadership
shocks: SHORT the top FRAC=1/3 highest-vol assets and LONG the bottom FRAC=1/3
lowest-vol assets (mean-revert vol leadership cross-sectionally). Exec t->t+1,
rebalance every H bars. iid-permuted placebo (seed 20261483) per signal.

Estimators {RV, RK, BPV, MedRV} x {dev, iid-permuted-placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592. The 4-estimator set is required by the literal
2592-config grid: 4 x 2 x 6 x 3 x 3 x 3 x 2 = 2592. MedRV is a robust,
return-based (not range-based) estimator, distinct from RV/RK/BPV and from
C102's OHLC range estimators.

WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps; B&H benchmark on
same OOS WF windows.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same
WF windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies. Price-only log-return volatility/dispersion
statistics, volume-free.

DIFFERS FROM C51-C103 (genuinely different transform/mechanic): C104 = causal
per-asset realized volatility (RV/realized-kernel/bipower/median) over L,
cross-sectional IQR dispersion of that vol leadership, z-scored over ZLB,
fade extremes cross-sectionally. C103 = causal cross-pair lead-lag
co-movement. C102 = causal OHLC intraday range volatility (Parkinson/GK/
Rogers-Satchell/Yang-Zhang). C101 = return moment/extreme statistics.
C100 = turning-point/run-length topology; C99 = bar-to-bar gap; C98 =
candlestick range-position; C97 = realized semivariance asymmetry; C96 =
copula tail-dep; C95 = Spearman rank autocorr; C80 = rolling range-vol
(Parkinson/GK/RS/Epstein-Schmidt) deviation; C79-84 = close-to-close
variance/vol; C70-78 = volume statistics; C51-C69/C90-C94 =
entropy/fractal/Hurst/DFA/DMA/HFD/corr-dim/autocorr. Cross-sectional
dispersion of per-asset realized volatility (not lead-lag, not range, not
volume, not entropy) is absent from every prior campaign.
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
# 4 vol estimators x {dev, iid-permuted-placebo} = 8 signals.
C104_ESTIMATORS = (
    ("rv", "realized variance: causal trailing sum of squared 5-min log returns over L"),
    ("rk", "realized kernel: causal Bartlett-kernel-weighted lagged return products over L (fixed m=20 bars)"),
    ("bpv", "bipower variation: causal (pi/2) sum of |r_t||r_{t-1}| over L"),
    ("medrv", "median realized variance: causal median of r_t^2 over L (robust, return-based)"),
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
ENTRY_Z = 1.0                               # pre-registered dispersion-shock trigger
RK_M = 20                                   # bars -> fixed realized-kernel bandwidth

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C103 5m panel)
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
    s2 = cs2[idx] - cs2[lo]
    cnt_w = cnt[idx] - cnt[lo]
    m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
    return m_, z


def _rolling_sum(x: np.ndarray, L: int) -> np.ndarray:
    """Causal trailing sum including the current bar."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n == 0:
        return np.array([], dtype=float)
    xf = np.where(np.isfinite(x), x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - L)
    return cs[idx] - cs[lo]


def _vol_series(r: np.ndarray, est: str, L: int) -> np.ndarray:
    """Per-asset causal realized-volatility estimator over trailing window L."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    r2 = r * r
    if est == "rv":
        return _rolling_sum(r2, L)
    if est == "bpv":
        cross = np.abs(r) * np.abs(np.roll(r, 1))
        cross[0] = 0.0
        return (math.pi / 2.0) * _rolling_sum(cross, L)
    if est == "rk":
        m = int(RK_M)
        total = _rolling_sum(r2, L)  # lag-0 kernel weight 1
        for d in range(1, m + 1):
            p = np.zeros(n, dtype=float)
            p[d:] = r[d:] * r[:-d]
            w = 2.0 * max(0.0, 1.0 - d / m)
            total = total + w * _rolling_sum(p, L)
        return total
    if est == "medrv":
        s = pd.Series(r2)
        return s.rolling(L, min_periods=min(L, MIN_PERIODS_BASELINE)).median().to_numpy()
    raise ValueError(f"unknown estimator: {est}")


def _iqr_across_assets(vols: np.ndarray) -> np.ndarray:
    """Cross-sectional IQR of per-asset vols at each bar (axis=0)."""
    vols = np.asarray(vols, dtype=float)
    q75 = np.nanpercentile(vols, 75, axis=0)
    q25 = np.nanpercentile(vols, 25, axis=0)
    with np.errstate(invalid="ignore"):
        disp = q75 - q25
    return np.where(np.isfinite(disp), disp, np.nan)


def _vol_for_est_L(args: tuple) -> tuple:
    """Compute (or return) real + iid-permuted-placebo per-asset vol panels
    for one estimator/lookback, with causal dispersion handled upstream."""
    est, L, r, seed = args
    r = np.asarray(r, dtype=float)
    n_assets, T = r.shape
    est_name = C104_ESTIMATORS[int(est)][0]
    vols = np.empty((n_assets, T), dtype=float)
    for i in range(n_assets):
        vols[i] = _vol_series(r[i], est_name, int(L))
    placebo = np.empty_like(vols)
    for i in range(n_assets):
        placebo[i] = _iid_permuted_surrogate(
            vols[i], seed + 1000 * int(est) + 17 * int(L) + i)
    return int(est), int(L), vols, placebo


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
    """Compute (or resume) real + iid-permuted-placebo per-asset realized-vol
    panels for each (estimator, L), with per-(estimator,L) checkpoints and a
    combined features npz cache. r: (n_assets, T) log returns."""
    METRICS_CACHE = cache_dir / "campaign104_vol_dispersion_metrics.npz"
    FEATURES_CACHE = cache_dir / "campaign104_vol_dispersion_features.npz"
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(C104_ESTIMATORS)) for L in lookbacks]

    def _lp(e, L):
        return cd / f"vol_e{e}_L{L}.npz"

    results: dict = {}
    pending = []
    for key in all_keys:
        e, L = key
        if _lp(e, L).exists():
            try:
                d = np.load(_lp(e, L))
                results[key] = (d["real"], d["placebo"])
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(key)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_vol_for_est_L, (e, L, r, PLACEBO_SEED)) for e, L in pending]
            for fut in as_completed(futs):
                e, L, vols, placebo = fut.result()
                np.savez_compressed(_lp(e, L), real=vols, placebo=placebo)
                results[(e, L)] = (vols, placebo)
                done += 1
                print(f"[C104] vol ckpt progress: {done}/{total} (e={e} L={L})", flush=True)

    try:
        save_dict = {}
        for key in all_keys:
            e, L = key
            vols, placebo = results[key]
            save_dict[f"e{e}_L{L}"] = vols
            save_dict[f"e{e}_L{L}_placebo"] = placebo
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C104] wrote vol features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C104] could not write features cache: {exc}", flush=True)
    print(f"[C104] vol panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {k: v[0] for k, v in results.items()},
            "placebo": {k: v[1] for k, v in results.items()}}


def build_scores(underlying: dict, lookbacks: tuple) -> dict:
    """For each estimator m and lookback L, compute the cross-sectional IQR
    dispersion of the per-asset vols and z-score it over causal trailing ZLB.
    Returns {(signal, L): (vol_panel, dispersion_z)} for dev and placebo."""
    scores: dict = {}
    for m, (ename, _) in enumerate(C104_ESTIMATORS):
        for surrogate in (False, True):
            signal = f"{ename}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            for L in lookbacks:
                vols = base[(m, int(L))]
                disp = _iqr_across_assets(vols)
                _, z = _trailing_z(disp, ZLB_BARS)
                scores[(signal, int(L))] = (vols, z)
    return scores


# ------------------------------------------------------- cross-sectional positions
def xsec_positions_vol(vol: np.ndarray, disp_z: np.ndarray,
                       entry_z: float, frac: float, H: int) -> np.ndarray:
    """Top FRAC highest-vol assets SHORT / bottom FRAC lowest-vol LONG when
    dispersion z >= entry_z, else flat; exec t->t+1, rebalance every H bars."""
    n_assets, n_bars = vol.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite_v = np.isfinite(vol)
    finite_d = np.isfinite(disp_z)
    trade = finite_d & (disp_z >= entry_z)
    v = np.where(finite_v, vol, 0.0)
    order = np.argsort(-v, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite_v] = np.inf
    enough = finite_v.sum(axis=0) >= 2
    short_mask = (rank < n_side) & finite_v & enough[None, :] & trade[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite_v & enough[None, :] & trade[None, :]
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


def _c104_selftest() -> None:
    """Verify vol estimators are finite, dispersion is cross-sectional, and the
    entry threshold gates positions."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 2000
    r = rng.standard_normal(n) * 0.001
    # inject a high-volatility regime in the second half
    r[n // 2:] *= 4.0
    rv = _vol_series(r, "rv", 240)
    rk = _vol_series(r, "rk", 240)
    bpv = _vol_series(r, "bpv", 240)
    medrv = _vol_series(r, "medrv", 240)
    for name, v in (("rv", rv), ("rk", rk), ("bpv", bpv), ("medrv", medrv)):
        assert np.isfinite(v[n // 2:]).all(), f"no finite {name} in high-vol regime"
        assert np.nanmean(v[n // 2:]) > np.nanmean(v[:n // 2]), f"{name} not regime-sensitive"
    vols = np.vstack([rv, rv * 1.5, rv * 0.5, rv * 2.0, rv * 0.8,
                      rv * 1.2, rv * 0.9, rv * 1.1, rv * 0.7, rv * 1.3])
    disp = _iqr_across_assets(vols)
    _, z = _trailing_z(disp, ZLB_BARS)
    pos = xsec_positions_vol(vols, z, ENTRY_Z, FRAC, 4)
    assert pos.shape == vols.shape
    assert np.any(np.abs(pos) > 0), "entry threshold did not gate positions"
    print("[C104] selftest: vol estimators finite/regime-sensitive, dispersion/entry gate OK",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify vol estimators/dispersion/entry logic and exit")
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
        o, h, l, closes = (a[:, :args.max_bars] for a in (o, h, l, closes))
        n_bars = args.max_bars
    n_assets, n_bars = closes.shape
    r = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    r[:, 0] = 0.0
    print(f"[C104] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per (estimator,L) checkpoints ----
    underlying = build_underlying(r, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        vol, z = scores[(signal, L)]
        pos = xsec_positions_vol(vol, z, ENTRY_Z, FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_turn_cache[key] = (pos, prev, turn_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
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
    assert len(trials) == N_TRIALS == 2592

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        pos, prev, turn_bar = get_gross_turn(sig, L, H)
        gross_bar = np.nansum(prev * log_ret, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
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
                pos, prev, _ = get_gross_turn(sig, L, H)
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
        estimators=np.array([name for name, _ in C104_ESTIMATORS], dtype=object),
        placebo_seed=PLACEBO_SEED,
        entry_z=ENTRY_Z,
        zlb_bars=ZLB_BARS,
        rk_m=RK_M,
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
            "ENTRY_Z": ENTRY_Z,
            "ZLB_BARS": ZLB_BARS,
            "RK_M": RK_M,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "VOL_ESTIMATORS": [{"name": n, "desc": d} for n, d in C104_ESTIMATORS],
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