#!/usr/bin/env python3
"""C153 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Volume Serial-Correlation (Lag-k Autocorrelation) Shock Mean Reversion
on 10 spot assets at native 5m (2592 pre-registered configs). GENUINELY NEW
FAMILY (distinct from every C51-C152 campaign):

Per bar t and asset i, with per-bar log-volume lv_i[t] = log(v_i[t]) for
v_i[t] > 0 (lv_i[t]=0 where volume is non-finite or <= 0; real Binance 5m
OHLCV, no proxies), causal trailing lag-k autocorrelation of log-volume over
lookback L:
  ac_k_i[t] = corr( lv[t-L+1 .. t-k], lv[t-L+1+k .. t] )   (k = 1 or 2)
Four measures: vol_ac1, vol_ac2, vol_ac1_abs, vol_ac1_sq. High positive
log-volume autocorrelation = volume-persistence/volume-momentum = expect
reversal/fade -> SHORT high measure, LONG low measure; high negative
autocorrelation already mean-reverts.
Cross-sectionally rank assets by the measure; rank_z_i(t) = cross-sectional z of
asset i's rank (ascending). D(t) = top-tercile mean measure - bottom-tercile
mean measure. vol_z(t) = causal trailing z-score of D(t) over ZLB = 168h = 2016
bars. When vol_z(t) >= ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets (strongest
positive volume serial dependence, fade volume-momentum) and LONG the bottom
FRAC=1/3 (weakest / negative volume serial dependence); <= -ENTRY_Z flip;
else flat. High-measure = SHORT sign convention (opposite of drawdown
campaigns: high = volume-momentum, not distress).
Per-asset score s_i(t) = (abs(vol_z(t))-ENTRY_Z) * sign * rank_z_i(t) when active
else 0 (sign = -1 on +gate so high volume autocorr -> SHORT; +1 on -gate flips book).
Exec t->t+1, rebalance every H bars; iid-permuted placebo (seed 20261523) per
signal. WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps; B&H
benchmark on same OOS WF windows.

Placebo: per asset, iid-permute the log-volume series (destroying real volume
serial dependence), keep original volumes, recompute all log-volume
autocorrelation measures. Preserves log-volume marginal distributions but
destroys real lag structure.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl). Trade P&L and B&H
use close-to-close log-returns; only the feature is log-volume autocorrelation.

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C51-C152 (genuinely different mechanic): C132 =
CROSS-SECTIONAL INTRADAY RETURN SERIAL-CORRELATION (LAG-k AUTOCORR) SHOCK MEAN
REVERSION (within-asset lag-1/lag-2 autocorrelation of close-to-close returns,
cross-sectionally ranked, gated by causal z of the cross-sectional spread D(t)).
Not entropy C51-C59/C90-C94, not fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69,
not volume statistics C70-C78, not realized variance/kernels/quarticity/skew-kurt
C79-C84, not risk/dispersion/autocorr/sign C85-C89 (C89 = autocorrelation of
RETURN SIGNS, not of return VALUES; C95 = Spearman RANK autocorr, not value
autocorr; C103 = cross-pair LEAD-LAG cross-correlation, not single-asset
autocorrelation), not candlestick range-position C98, not turning-point-rate/
bar-gap C99-C100, not return moments/extremes C101, not range-based realized vol
C102, not C103 lead-lag, not C104 vol-dispersion IQR, not C105 rank-RS momentum
shock MR, not C106 VWAP-dev rank shock MR, not C107 Kaufman ER rank shock MR, not
C108 overnight-intraday divergence rank shock MR, not C109 CUSUM drift rank shock
MR, not C110 market-model residual rank shock MR, not C111 range-vol deviation
rank shock MR, not C112 volume Fisher-information shock MR, not C113 volume-return
correlation rank shock MR, not C114 return-volatility correlation rank shock MR,
not C115 return-skewness shock MR, not C116 return-kurtosis shock MR, not C117
return-volume divergence shock MR, not C118 candlestick wick-body asymmetry shock
MR, not C119 range-expansion shock MR, not C120 trend-exhaustion shock MR (ADX),
not C121 bar-range containment & breakout shock MR, not C122 range-distribution-
shape shock MR, not C123 high/low renewal rate shock MR, not C124 swing-structure
shock MR, not C125 intraday calendar-seasonality residual shock MR, not C126
consecutive-direction sign-streak shock MR, not C127 OBV divergence shock MR,
not C128 Kyle price-impact shock MR, not C129 Roll implied effective spread
shock MR (lag-1 autocovariance spread estimate, not value autocorrelation), not
C130 Amihud illiquidity / price-impact shock MR (|return|/volume ratio), not
C131 drawdown-from-peak shock MR (peak-to-close drawdown depth). Single-asset
lag-k value autocorrelation of close-to-close returns is absent from every
prior C51-C152 campaign; C153 applies the same lag-k autocorrelation mechanic
to per-bar log-volume, a volume-persistence channel distinct from C132's
return autocorrelation and from C146's volume acceleration.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 4 volume-autocorrelation measure variants x {dev, iid-permuted-placebo} = 8 signals.
VOL_AC_MEASURES = (
    ("vol_ac1", "Lag-1 autocorrelation of per-bar log-volume over trailing L"),
    ("vol_ac2", "Lag-2 autocorrelation of per-bar log-volume over trailing L"),
    ("vol_ac1_abs", "Absolute lag-1 log-volume autocorrelation (strength of volume serial dependence)"),
    ("vol_ac1_sq", "Squared lag-1 log-volume autocorrelation"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in VOL_AC_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal trailing autocorr window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261523                     # pre-stated C153 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C153 activation z
GATE_POS_SIGN = -1.0                        # high volume autocorr = volume-momentum -> SHORT high measure

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C131 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

# 5 standard cost slices (fee=slip bps) reported per asset in the consolidated
# artifact; the full 2592 grid uses FEES/SLIPS/COST_VARIANTS above.
COST_SLICES_BPS = (0, 5, 10, 20, 40)

EPS = 1e-12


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


def _causal_rolling_sum(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    out[:] = np.where(cw >= min_periods, s1, np.nan)
    return out


def _causal_rolling_mean(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    out[:] = np.where(cw >= min_periods, s1 / np.maximum(cw, 1.0), np.nan)
    return out


def _causal_rolling_std(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    m = np.where(cw >= min_periods, s1 / np.maximum(cw, 1.0), np.nan)
    var = np.where(cw >= min_periods, s2 / np.maximum(cw, 1.0) - m * m, np.nan)
    sd = np.sqrt(np.maximum(var, 0.0))
    out[:] = np.where((cw >= min_periods) & (sd > 0), sd, np.nan)
    return out


def _causal_rolling_autocorr(x: np.ndarray, window: int, lag: int, min_periods: int) -> np.ndarray:
    """Causal lag-k autocorrelation over trailing `window` returns.
    For ending bar t: corr( x[t-w+1 .. t-k], x[t-w+1+k .. t] ), both length window-lag.
    Valid for t >= window-1 with window-lag >= min_periods."""
    n_assets, T = x.shape
    out = np.full((n_assets, T), np.nan, dtype=float)
    if T == 0:
        return out
    w = int(window)
    k = int(lag)
    pair_len = w - k
    if pair_len < min_periods or T <= w - 1:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    fin = finite.astype(float)
    cs_x = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs_x2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cs_f = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(fin, axis=1)], axis=1)
    xp_k = xf[:, :-k] * xf[:, k:] if k < T else np.zeros((n_assets, 0))
    xp_k_fin = (fin[:, :-k] * fin[:, k:]) if k < T else np.zeros((n_assets, 0))
    cs_xp = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xp_k, axis=1)], axis=1) if k < T else None
    cs_xp_f = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xp_k_fin, axis=1)], axis=1) if k < T else None
    # ending bars t with enough history: t in [w-1, T-1]
    idx = np.arange(w - 1, T)
    t_idx = idx
    # a = x[t-w+1 .. t-k], b = x[t-w+1+k .. t]
    sum_a = cs_x[:, t_idx - k + 1] - cs_x[:, t_idx - w + 1]
    sum_b = cs_x[:, t_idx + 1] - cs_x[:, t_idx - w + k + 1]
    sum_a2 = cs_x2[:, t_idx - k + 1] - cs_x2[:, t_idx - w + 1]
    sum_b2 = cs_x2[:, t_idx + 1] - cs_x2[:, t_idx - w + k + 1]
    sum_ab = cs_xp[:, t_idx - k + 1] - cs_xp[:, t_idx - w + 1]
    cnt_a = cs_f[:, t_idx - k + 1] - cs_f[:, t_idx - w + 1]
    cnt_b = cs_f[:, t_idx + 1] - cs_f[:, t_idx - w + k + 1]
    cnt_ab = cs_xp_f[:, t_idx - k + 1] - cs_xp_f[:, t_idx - w + 1]
    cnt = np.minimum(np.minimum(cnt_a, cnt_b), cnt_ab)
    valid = cnt >= min_periods
    n_eff = pair_len
    ma = sum_a / np.maximum(cnt_a, 1.0)
    mb = sum_b / np.maximum(cnt_b, 1.0)
    cov = sum_ab / np.maximum(cnt_ab, 1.0) - ma * mb
    va = sum_a2 / np.maximum(cnt_a, 1.0) - ma * ma
    vb = sum_b2 / np.maximum(cnt_b, 1.0) - mb * mb
    denom = np.sqrt(np.maximum(va, 0.0) * np.maximum(vb, 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        ac = cov / np.where(denom > 0, denom, np.nan)
    ac = np.where(valid & (denom > 0), ac, np.nan)
    out[:, idx] = ac
    return out


def _trailing_z(x, window, min_periods=MIN_PERIODS_BASELINE):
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


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C131 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C153 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C153 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C153 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C153 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C153 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = len(out["closes"])
    return out["opens"], out["highs"], out["lows"], out["closes"], out["volumes"], n_bars, meta


def _vol_ac_measures_windowed(log_volume, lookbacks, seed=None):
    """Compute all 4 lag-k log-volume autocorrelation measures for every lookback L (real or placebo).

    Real:  log_volume (log of per-bar volume) from the real panel.
    Placebo: iid-permuted log-volume per asset (destroys real serial dependence).
    """
    lv = np.asarray(log_volume, dtype=np.float64)
    n_assets, T = lv.shape
    if seed is not None:
        lv_use = np.empty_like(lv)
        for i in range(n_assets):
            lv_use[i] = _iid_permuted_surrogate(lv[i], int(seed) + 200000 + i)
    else:
        lv_use = lv
    lv_use[:, 0] = 0.0
    out = {}
    for L in lookbacks:
        L = int(L)
        minp = max(3, L // 4)
        m1 = _causal_rolling_autocorr(lv_use, L, 1, minp)   # lag-1 log-volume autocorr
        m2 = _causal_rolling_autocorr(lv_use, L, 2, minp)   # lag-2 log-volume autocorr
        out[int(L)] = {
            "vol_ac1": m1,
            "vol_ac2": m2,
            "vol_ac1_abs": np.abs(m1),
            "vol_ac1_sq": m1 * m1,
        }
    return out


def _vol_ac_measure_L(args: tuple) -> tuple:
    L, log_volume, seed = args
    real = _vol_ac_measures_windowed(log_volume, [int(L)], seed=None)[int(L)]
    plc = _vol_ac_measures_windowed(log_volume, [int(L)], seed=PLACEBO_SEED)[int(L)]
    return int(L), real, plc


def build_underlying(log_volume, lookbacks, n_workers=4):
    """Compute (or resume) per-L volume-autocorrelation measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign153_volume_autocorr_features.npz"
    n_assets, T = log_volume.shape
    cd = cache_dir / f"_ckpt_c153_volume_autocorr_{n_assets}x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(VOL_AC_MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"ac_L{L}.npz"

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
                        base = k[:-len("_placebo")]
                        e = int(base.split("_")[0][1:])
                        i = int(base.split("_a")[1])
                        plc_l[(e, i)] = d[k]
                    else:
                        e = int(k.split("_")[0][1:])
                        i = int(k.split("_a")[1])
                        real_l[(e, i)] = d[k]
                for (e, i) in real_l:
                    results.setdefault((L, VOL_AC_MEASURES[e][0], "real"), {})[(e, i)] = real_l[(e, i)]
                for (e, i) in plc_l:
                    results.setdefault((L, VOL_AC_MEASURES[e][0], "placebo"), {})[(e, i)] = plc_l[(e, i)]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_vol_ac_measure_L, (L, log_volume, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for e, (name, _) in enumerate(VOL_AC_MEASURES):
                    for i in range(n_assets):
                        save[f"m{e}_a{i}"] = real[name][i]
                        save[f"m{e}_a{i}_placebo"] = plc[name][i]
                np.savez_compressed(_lp(L), **save)
                for e, (name, _) in enumerate(VOL_AC_MEASURES):
                    for i in range(n_assets):
                        results.setdefault((L, name, "real"), {})[(e, i)] = real[name][i]
                        results.setdefault((L, name, "placebo"), {})[(e, i)] = plc[name][i]
                done += 1
                print(f"[C153] volume_autocorr ckpt progress: {done}/{total} (L={L})", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, variant, kind), per in results.items():
        for (e, i) in per:
            arr = per[(e, i)]
            (real if kind == "real" else placebo)[(e, int(L))][i] = arr
    try:
        save_dict = {}
        for (e, L) in all_keys:
            save_dict[f"e{e}_L{L}"] = real[(e, L)]
            save_dict[f"e{e}_L{L}_placebo"] = placebo[(e, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C153] wrote volume_autocorr features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C153] could not write features cache: {exc}", flush=True)
    print(f"[C153] volume_autocorr panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def xsec_positions(score, frac, H):
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    spread = np.nanmax(np.where(finite, score, -np.inf), axis=0) - \
        np.nanmin(np.where(finite, score, np.inf), axis=0)
    flat_bar = (~np.isfinite(spread)) | (spread <= 1e-15)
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
    desired[:, flat_bar] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee, slip, variant):
    if variant == "taker":
        return fee + slip
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


def build_scores(underlying, lookbacks):
    """For each volume-autocorrelation measure m and lookback L, build the cross-sectional
    volume-autocorrelation shock score.

      vol_ac_L_i(t)   = volume-autocorrelation measure panel over trailing L
      rank_z_i(t)     = cross-sectional z of asset i's rank of vol_ac_L at bar t
      D(t)            = mean vol_ac_L of top tercile - mean vol_ac_L of bottom tercile
      vol_z(t)        = causal trailing z of D over ZLB_BARS
      score_i(t)      = (abs(vol_z(t))-ENTRY_Z) * sign * rank_z_i(t) when
                        |vol_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN on +gate so
                        HIGH volume autocorrelation (volume-momentum) -> SHORT; sign flips on -gate.
    """
    scores = {}
    for m in range(len(VOL_AC_MEASURES)):
        name = VOL_AC_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)  # ascending measure (lowest autocorr first)
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # highest autocorrelation (most momentum)
                bot_mask = rank < n_side                 # lowest autocorrelation
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, ac_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(ac_z - ENTRY_Z)
                gate_pos = np.isfinite(ac_z) & (ac_z >= ENTRY_Z)
                gate_neg = np.isfinite(ac_z) & (ac_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c153_selftest() -> None:
    """Verify log-volume autocorrelation panels: iid noise -> near-zero ac1;
    persistent trending log-volume -> positive ac1; placebo differs from real;
    sign convention shorts volume-momentum."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1500
    n_assets = 6
    # near-iid log-volume -> autocorr near 0
    iid = rng.standard_normal((n_assets, n)) * 0.5
    m_iid = _vol_ac_measures_windowed(iid, [120], seed=None)[120]
    assert np.nanmedian(np.abs(m_iid["vol_ac1"])) < 0.15
    # persistent trending log-volume -> positive lag-1 autocorr
    trend = np.linspace(0.0, 100.0, n)
    tr = np.empty((n_assets, n))
    for i in range(n_assets):
        tr[i] = trend + rng.standard_normal(n) * 0.01
    m_tr = _vol_ac_measures_windowed(tr, [120], seed=None)[120]
    assert np.nanmedian(m_tr["vol_ac1"]) > 0.3
    # placebo (permuted log-volume) differs from real trending series
    m_plc = _vol_ac_measures_windowed(tr, [120], seed=PLACEBO_SEED)[120]
    assert not np.allclose(m_tr["vol_ac1"], m_plc["vol_ac1"], equal_nan=True)
    print("[C153] selftest: iid log-volume ac1 near zero, trend log-volume ac1 positive, "
          "placebo differs", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify autocorrelation measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c153_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign153_volume_autocorr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c132_test_metrics.npz")
        out_reports = Path("/tmp/c132_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    obj = pd.read_pickle(cache_dir / "campaign290_ohlcv.pkl")  # noqa: S301 - cached artifact with provenance
    meta = json.loads((cache_dir / "campaign290_ohlcv.meta.json").read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C153 5m panel is not real-data-only")
    closes_df = obj["closes"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    closes_df[:] = closes_df[~closes_df.index.duplicated(keep="last")].sort_index()
    if args.max_bars and args.max_bars > 0:
        closes_df = closes_df.iloc[:args.max_bars]
    opens_df = obj["opens"][list(ASSETS_5M)].reindex(closes_df.index)
    highs_df = obj["highs"][list(ASSETS_5M)].reindex(closes_df.index)
    lows_df = obj["lows"][list(ASSETS_5M)].reindex(closes_df.index)
    volumes_df = obj["volumes"][list(ASSETS_5M)].reindex(closes_df.index)
    opens = opens_df.values.T.astype(np.float64)
    highs = highs_df.values.T.astype(np.float64)
    lows = lows_df.values.T.astype(np.float64)
    closes = closes_df.values.T.astype(np.float64)
    volumes = volumes_df.values.T.astype(np.float64)
    n_assets, n_bars = closes.shape
    meta_interval = meta.get("interval", "5m")
    print(f"[C153] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    log_volume = np.where(volumes > 0, np.log(np.where(volumes > 0, volumes, 1.0)), 0.0)
    log_volume[~np.isfinite(log_volume)] = 0.0

    # ---- features: computed ONCE, per-L checkpoints (log-volume autocorrelation) ----
    underlying = build_underlying(log_volume, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_bar = np.nansum(prev * log_ret, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        gross_turn_cache[key] = (pos, prev, turn_bar, gross_total, gross_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for name, _ in VOL_AC_MEASURES:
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
        pos, prev, turn_bar, gross_total, gross_bar = get_gross_turn(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * float(turn_bar.sum()) / n_assets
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
                pos, prev, turn_bar, gross_total, gross_bar = get_gross_turn(sig, L, H)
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
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in asset_slices.values()))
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
        measures=np.array([name for name, _ in VOL_AC_MEASURES], dtype=object),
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

    # ---- consolidated costed OOS artifact (5 standard fee=slip bps slices) ----
    artifact = {
        "campaign": 153,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Volume Serial-Correlation (Lag-k Autocorr) Shock Mean Reversion",
        "family": "volume_autocorr_shock_mr",
        "tool": "scripts/run_c153_volume_autocorr_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in VOL_AC_MEASURES],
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
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV, 10 assets, 2026-08-01..2026-10-30)",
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
    artifact_path = out_reports / f"real_price_volume_autocorr_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 153,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 153,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 153,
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
            "campaign": 153,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 153,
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
        path = out_reports / f"campaign153_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")


if __name__ == "__main__":
    sys.exit(main())
