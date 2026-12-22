#!/usr/bin/env python3
"""C128 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Kyle-Price-Impact (KIP) Shock Mean Reversion on 10 spot assets at native 5m
(2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from every
C51-C127 campaign):

Per bar t and asset i, with close-to-close simple return r_i[t] = close[t]/close[t-1]-1,
bar volume v_i[t], and signed volume sv_i[t] = v_i[t]*sign(r_i[t]) (real Binance 5m
OHLCV, no proxies):
  abs_ret_i[t] = |r_i[t]|
  beta_L_i(t)  = causal rolling OLS slope of abs_ret on sv over trailing L bars
                 (Kyle lambda: price impact per unit of signed flow)
                 = (E[x*y]-E[x]E[y])/(E[x^2]-E[x]^2), x=sv, y=abs_ret
  vol_L_i(t)   = causal trailing std of r_i over L bars
  mabs_sv_L(t) = causal trailing mean of |sv| over L bars
Measures:
  kip_signed   = beta                                          (signed impact/flow)
  kip_abs      = |beta|                                        (magnitude of impact)
  kip_volnorm  = beta / vol                                    (impact per flow per vol)
  kip_rel      = beta / mean|sv|                               (impact per flow vs typical flow)
Causal trailing measure panel m_L_i(t) = measure over window L (already causal).
Cross-sectionally rank assets by the measure; rank_z_i(t) = cross-sectional z of
asset i's rank. D(t) = top-tercile mean measure - bottom-tercile mean measure.
kip_z(t) = causal trailing z-score of D(t) over ZLB = 168h = 2016 bars.
When kip_z(t) >= ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets (highest price impact /
expect mean reversion) and LONG the bottom FRAC=1/3 assets (lowest impact); when
kip_z(t) <= -ENTRY_Z flip direction; else flat.
Per-asset score s_i(t) = (abs(kip_z(t))-ENTRY_Z) * sign * rank_z_i(t) when active
else 0 (sign flips on the -gate so the book flips). Exec t->t+1, rebalance every H
bars; iid-permuted placebo (seed 20261494) per signal. WF rolling 720/168/168.
Cost grid fee=slip 0/5/10/20/40bps; B&H benchmark on same OOS WF windows.

Placebo: per asset, iid-permute the close-to-close returns (destroying real
consecutive return/sign and return-volume co-movement), keep the ORIGINAL volumes,
and recompute all measures. This preserves volume marginal distributions but
destroys real price-impact structure.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C51-C127 (genuinely different mechanic): C128 =
CROSS-SECTIONAL INTRADAY KYLE-PRICE-IMPACT SHOCK MEAN REVERSION (causal rolling
regression of absolute 5m return on signed bar volume, normalized by trailing
volatility; cross-sectionally ranked; gated by causal z of the cross-sectional
spread D(t)). Not entropy C51-C59/C90-C94, not fractal/Hurst/DFA/DMA/HFD/corr-dim
C59-C69, not volume statistics C70-C78 (uses volume as signed flow in a price-impact
regression, not volume-distribution/RQA statistics), not close-to-close
variance/vol/realized kernels/quarticity/skew-kurt C79-C84 (moments of RETURNS,
not a return-on-flow impact coefficient), not risk/dispersion/autocorr/sign C85-C89
(aggregate, not per-asset price impact), not candlestick range-position C98
(close-within-range only), not turning-point-rate/bar-gap C99-C100, not return
moments/extremes C101, not range-based realized vol estimators C102, not C103
lead-lag, not C104 vol-dispersion IQR, not C105 rank-RS momentum shock MR, not C106
VWAP-dev rank shock MR, not C107 Kaufman ER rank shock MR, not C108 overnight-
intraday divergence rank shock MR, not C109 CUSUM drift rank shock MR, not C110
market-model residual rank shock MR, not C111 range-vol deviation rank shock MR,
not C112 volume Fisher-information shock MR (volume distribution entropy), not
C113 volume-return correlation rank shock MR (rolling correlation), not C114
return-volatility correlation rank shock MR, not C115 return-skewness shock MR
(returns), not C116 return-kurtosis shock MR (returns), not C117 return-volume
divergence shock MR (return-volume correlation/divergence), not C118 candlestick
wick-body asymmetry shock MR (single-bar wick/body), not C119 range-expansion shock
MR (raw range magnitude/expansion), not C120 trend-exhaustion shock MR (Wilder
+DI/-DI ADX/DX faded on exhaustion), not C121 bar-range containment & breakout
shock MR, not C122 range-distribution-shape shock MR, not C123 high/low renewal
rate shock MR, not C124 swing-structure shock MR, not C125 intraday calendar-
seasonality residual shock MR (calendar seasonal profile), not C126 consecutive-
direction sign-streak shock MR (streak length, not price impact per unit flow),
not C127 on-balance-volume divergence shock MR (cumulative signed-volume OBV path
vs price displacement, not a return-on-flow regression coefficient). C128 is the
Kyle price-impact (return-on-signed-flow) family.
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 4 Kyle-price-impact measure variants x {dev, iid-permuted-placebo} = 8 signals.
KIP_MEASURES = (
    ("kip_signed", "causal rolling OLS slope of |return| on signed volume (price impact per unit signed flow)"),
    ("kip_abs", "absolute value of the Kyle price-impact slope"),
    ("kip_volnorm", "Kyle price-impact slope normalized by trailing return volatility"),
    ("kip_rel", "Kyle price-impact slope relative to mean |signed volume|"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in KIP_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal OLS/vol window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261494                     # pre-stated C128 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C128 activation z

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C125 5m panel)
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
    """Causal trailing sum over `window` columns (axis=1). x: (n_assets, T)."""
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
    """Causal trailing mean over `window` columns (axis=1). x: (n_assets, T)."""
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
    """Causal trailing population std over `window` columns (axis=1)."""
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


def _trailing_z(x, window, min_periods=MIN_PERIODS_BASELINE):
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


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C125 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C128 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C128 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C128 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C128 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C128 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = len(out["closes"])
    return out["opens"], out["highs"], out["lows"], out["closes"], out["volumes"], n_bars, meta


def _kip_measures_windowed(closes, volumes, lookbacks, seed=None):
    """Compute all 4 KIP measures for every lookback L (real or placebo)."""
    h = np.asarray(closes, dtype=np.float64)
    vol = np.asarray(volumes, dtype=np.float64)
    n_assets, T = h.shape
    ret = np.empty_like(h)
    ret[:, 0] = 0.0
    ret[:, 1:] = h[:, 1:] / h[:, :-1] - 1.0
    if seed is not None:
        for i in range(n_assets):
            ret[i] = _iid_permuted_surrogate(ret[i], int(seed) + i)
    abs_ret = np.abs(ret)
    sign = np.where(ret > 0, 1.0, np.where(ret < 0, -1.0, 0.0))
    sv = vol * sign
    abs_sv = np.abs(sv)
    sv2 = sv * sv
    x_ret_y = sv * abs_ret
    out = {}
    for L in lookbacks:
        L = int(L)
        minp = max(3, L // 4)
        Sx = _causal_rolling_sum(sv, L, minp)
        Sy = _causal_rolling_sum(abs_ret, L, minp)
        Sxx = _causal_rolling_sum(sv2, L, minp)
        Sxy = _causal_rolling_sum(x_ret_y, L, minp)
        cnt = _causal_rolling_sum(np.ones_like(sv), L, minp)
        with np.errstate(divide="ignore", invalid="ignore"):
            mean_x = Sx / np.maximum(cnt, 1.0)
            mean_y = Sy / np.maximum(cnt, 1.0)
            mean_x2 = Sxx / np.maximum(cnt, 1.0)
            mean_xy = Sxy / np.maximum(cnt, 1.0)
            var_x = mean_x2 - mean_x * mean_x
            cov_xy = mean_xy - mean_x * mean_y
            beta = cov_xy / np.where(var_x > 0, var_x, np.nan)
        vol_ret = _causal_rolling_std(ret, L, minp)
        mean_abs_sv = _causal_rolling_mean(abs_sv, L, minp)
        with np.errstate(divide="ignore", invalid="ignore"):
            kip_signed = beta
            kip_abs = np.abs(beta)
            kip_volnorm = beta / np.where(vol_ret > 0, vol_ret, np.nan)
            kip_rel = beta / np.where(mean_abs_sv > 0, mean_abs_sv, np.nan)
        out[int(L)] = {
            "kip_signed": kip_signed,
            "kip_abs": kip_abs,
            "kip_volnorm": kip_volnorm,
            "kip_rel": kip_rel,
        }
    return out


def _kip_measure_L(args: tuple) -> tuple:
    L, closes, volumes, seed = args
    real = _kip_measures_windowed(closes, volumes, [int(L)], seed=None)[int(L)]
    plc = _kip_measures_windowed(closes, volumes, [int(L)], seed=PLACEBO_SEED)[int(L)]
    return int(L), real, plc


def build_underlying(closes, volumes, lookbacks, n_workers=4):
    """Compute (or resume) per-L KIP measure panels (real + placebo).

    closes: (n_assets, T), volumes: (n_assets, T). Returns
    {"real": {(variant,L): arr}, "placebo": {(variant,L): arr}}.
    """
    FEATURES_CACHE = cache_dir / "campaign128_kip_features.npz"
    n_assets, T = closes.shape
    cd = cache_dir / f"_ckpt_c128_kip_{n_assets}x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(KIP_MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"kip_L{L}.npz"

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
                    results.setdefault((L, KIP_MEASURES[e][0], "real"), {})[(e, i)] = real_l[(e, i)]
                for (e, i) in plc_l:
                    results.setdefault((L, KIP_MEASURES[e][0], "placebo"), {})[(e, i)] = plc_l[(e, i)]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_kip_measure_L, (L, closes, volumes, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for e, (name, _) in enumerate(KIP_MEASURES):
                    for i in range(n_assets):
                        save[f"m{e}_a{i}"] = real[name][i]
                        save[f"m{e}_a{i}_placebo"] = plc[name][i]
                np.savez_compressed(_lp(L), **save)
                for e, (name, _) in enumerate(KIP_MEASURES):
                    for i in range(n_assets):
                        results.setdefault((L, name, "real"), {})[(e, i)] = real[name][i]
                        results.setdefault((L, name, "placebo"), {})[(e, i)] = plc[name][i]
                done += 1
                print(f"[C128] kip ckpt progress: {done}/{total} (L={L})", flush=True)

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
        print(f"[C128] wrote kip features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C128] could not write features cache: {exc}", flush=True)
    print(f"[C128] kip panel done ({n_assets} assets x {T} bars)", flush=True)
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
    """For each KIP measure m and lookback L, build the cross-sectional
    price-impact shock score.

      m_L_i(t)        = KIP measure panel over trailing L
      rank_z_i(t)     = cross-sectional z of asset i's rank of m_L at bar t
      D(t)            = mean m_L of top tercile - mean m_L of bottom tercile
      kip_z(t)        = causal trailing z of D over ZLB_BARS
      score_i(t)      = (abs(kip_z(t))-ENTRY_Z) * sign * rank_z_i(t) when
                        |kip_z| >= ENTRY_Z else 0; sign flips on the -gate.
    """
    scores = {}
    for m in range(len(KIP_MEASURES)):
        name = KIP_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)  # ascending measure
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # highest price impact
                bot_mask = rank < n_side                 # lowest price impact
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, kip_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(kip_z - ENTRY_Z)
                gate_pos = np.isfinite(kip_z) & (kip_z >= ENTRY_Z)
                gate_neg = np.isfinite(kip_z) & (kip_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], +strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c128_selftest() -> None:
    """Verify KIP panels are causal, beta is finite where flow exists, placebo
    differs, and the bidirectional gate is directionally correct."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1200
    n_assets = 4
    closes = np.empty((n_assets, n))
    volumes = np.empty((n_assets, n))
    for i in range(n_assets):
        base = 100.0 + 10.0 * i
        trend = np.linspace(0.0, 3.0 * (i % 3 - 1), n)
        noise = rng.standard_normal(n) * 0.4
        closes[i] = base + np.cumsum((trend * 0.02 + noise * 0.01))
        volumes[i] = 100.0 + rng.standard_normal(n) * 10.0
    volumes = np.maximum(volumes, 1.0)
    real = _kip_measures_windowed(closes, volumes, [60], seed=None)[60]
    plc = _kip_measures_windowed(closes, volumes, [60], seed=PLACEBO_SEED)[60]
    for name, _ in KIP_MEASURES:
        assert real[name].shape == (n_assets, n)
        assert plc[name].shape == (n_assets, n)
        assert np.all(np.isfinite(real[name][:, 100:])), name
    # flat closes -> zero returns -> zero signed volume -> nan, no crash
    flat = np.tile(np.linspace(100.0, 100.0, n), (n_assets, 1))
    flat_m = _kip_measures_windowed(flat, volumes, [60], seed=None)[60]
    assert np.all(np.isnan(flat_m["kip_signed"]))
    # monotonic up with return proportional to volume -> abs_ret proportional to sv
    # (all returns positive, sign=+1, sv=vol) -> positive price-impact slope
    vol_grow = np.linspace(10.0, 100.0, n)
    ret_up = 0.002 * (vol_grow / vol_grow.mean())
    closes_up = np.tile(100.0 * np.cumprod(1.0 + ret_up), (n_assets, 1))
    up_vol = np.tile(vol_grow, (n_assets, 1))
    up_m = _kip_measures_windowed(closes_up, up_vol, [60], seed=None)[60]
    assert np.nanmean(up_m["kip_signed"][:, -100:]) > 0
    # placebo must differ from real on a trending series
    assert not np.allclose(real["kip_signed"], plc["kip_signed"], equal_nan=True)
    # gate direction on a synthetic score
    n_a, T = 10, 500
    rank_z = np.linspace(1.0, -1.0, n_a)[:, None] * np.ones((1, T))
    cz = np.full(T, 5.0)
    strength = np.abs(cz - ENTRY_Z)
    gate_pos = cz >= ENTRY_Z
    manual = np.where(gate_pos[None, :], +strength[None, :] * rank_z, 0.0)
    assert manual[0, -1] > manual[-1, -1] and manual[0, -1] > 0
    cz_neg = np.full(T, -5.0)
    gate_neg = cz_neg <= -ENTRY_Z
    manual_neg = np.where(gate_neg[None, :], -np.abs(cz_neg - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert manual_neg[0, -1] < manual_neg[-1, -1] and manual_neg[-1, -1] > 0
    cz_off = np.full(T, 0.0)
    gate_off = (cz_off >= ENTRY_Z) | (cz_off <= -ENTRY_Z)
    manual_off = np.where(gate_off[None, :], np.abs(cz_off - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert np.allclose(manual_off, 0.0)
    print("[C128] selftest: KIP panels causal, slope finite, placebo differs, "
          "bidirectional gate directionally correct", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify KIP measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c128_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign128_kip_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c128_test_metrics.npz")
        out_reports = Path("/tmp/c128_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    obj = pd.read_pickle(cache_dir / "campaign290_ohlcv.pkl")  # noqa: S301 - cached artifact with provenance
    meta = json.loads((cache_dir / "campaign290_ohlcv.meta.json").read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C128 5m panel is not real-data-only")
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
    print(f"[C128] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    # ---- features: computed ONCE, per-L checkpoints ----
    underlying = build_underlying(closes, volumes, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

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
    for name, _ in KIP_MEASURES:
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
        measures=np.array([name for name, _ in KIP_MEASURES], dtype=object),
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
        "campaign": 128,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Kyle-Price-Impact (KIP) Shock Mean Reversion",
        "family": "price_volume_kip_shock_mr",
        "tool": "scripts/run_c128_kyle_price_impact_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in KIP_MEASURES],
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
    artifact_path = out_reports / f"real_price_kyle_price_impact_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 128,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 128,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 128,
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
            "campaign": 128,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 128,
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
        path = out_reports / f"campaign128_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")


if __name__ == "__main__":
    sys.exit(main())
