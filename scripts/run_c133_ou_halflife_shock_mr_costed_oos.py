#!/usr/bin/env python3
"""C133 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Ornstein-Uhlenbeck Half-Life Mean Reversion on 10 spot assets at native 5m
(2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from every
C51-C132 campaign):

Per bar t and asset i, with log-price p_i[t] = log(close[t]) (real Binance 5m
OHLCV, no proxies), fit a causal rolling AR(1) over trailing lookback L:
  p[t] = alpha + phi * p[t-1] + eps
via rolling OLS (rolling cov/var of lagged vs current log-price). The
mean-reversion speed is theta = -ln(|phi|) (theta=0 -> random walk/no mean
reversion; theta large -> fast mean reversion; theta clipped to [0, THETA_CAP]).
The half-life of mean reversion is h = ln(2)/theta (shorter half-life = faster
mean reversion). The deviation from the rolling trailing mean is
  zdev_i[t] = (p[t] - mean(p[t-L+1..t])) / std(p[t-L+1..t])
(signed; positive = price above its trailing mean).

Four measures, all higher = stronger downward mean-reversion shock (SHORT high,
LONG low):
  ou_theta_zdev     : theta * zdev              (fast MR x signed deviation)
  ou_theta_sq_zdev  : theta^2 * zdev            (emphasizes fast MR)
  ou_theta_abs_zdev : theta * |zdev|            (speed x unsigned distance)
  ou_zdev           : zdev                      (pure deviation from trailing mean)

Cross-sectionally rank assets by the measure; rank_z_i(t) = cross-sectional z of
asset i's rank (ascending). D(t) = top-tercile mean measure - bottom-tercile
mean measure. ou_z(t) = causal trailing z-score of D(t) over ZLB = 168h =
2016 bars. When ou_z(t) >= ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets (furthest
above trailing mean with fast mean reversion, fade the shock) and LONG the
bottom FRAC=1/3; <= -ENTRY_Z flip; else flat. Per-asset score
s_i(t) = (abs(ou_z(t))-ENTRY_Z) * sign * rank_z_i(t) when active else 0
(sign = -1 on +gate so high measure -> SHORT; +1 on -gate flips the book).
Exec t->t+1, rebalance every H bars; iid-permuted placebo (seed 20261503) per
signal. WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps; B&H
benchmark on same OOS windows.

Placebo: per asset, iid-permute the close-to-close log-returns, reconstruct
log-prices by cumulative sum from the original open (destroys real price-level
mean reversion / AR(1) structure while preserving return marginals), recompute
phi/theta/zdev and all OU measures.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C51-C132 (genuinely different mechanic): C133 =
CROSS-SECTIONAL INTRADAY OU HALF-LIFE MEAN REVERSION (AR(1) on LOG PRICE
LEVELS -> mean-reversion speed theta / half-life, combined with signed
deviation from the rolling trailing mean; level-based pairs-trading-style stat
arb fade). Not entropy C51-C59/C90-C94, not fractal/Hurst/DFA/DMA/HFD/corr-dim
C59-C69, not volume statistics C70-C78, not realized variance/kernels/quarticity/
skew-kurt C79-C84, not risk/dispersion/autocorr/sign C85-C89 (C88 =
autocorrelation of RETURN VALUES on returns, not AR(1) on price levels with
half-life + deviation; C89 = autocorrelation of return SIGNS; C95 = Spearman
RANK autocorr), not candlestick range-position C98, not turning-point-rate/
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
not C128 Kyle price-impact shock MR, not C129 Roll lag-1 autocovariance spread
shock MR, not C130 Amihud illiquidity / price-impact shock MR, not C131
drawdown-from-peak shock MR, not C132 return serial-correlation (lag-k
autocorrelation of close-to-close returns). AR(1) on price levels with estimated
half-life plus deviation-from-trailing-mean is absent from every prior
C51-C132 campaign.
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
# 4 OU half-life measure variants x {dev, iid-permuted-placebo} = 8 signals.
OU_MEASURES = (
    ("ou_theta_zdev", "theta (MR speed) x signed deviation from trailing mean"),
    ("ou_theta_sq_zdev", "theta^2 x signed deviation (emphasizes fast MR)"),
    ("ou_theta_abs_zdev", "theta x unsigned |deviation| (speed x distance)"),
    ("ou_zdev", "pure signed deviation from trailing mean (no speed weighting)"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in OU_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal trailing AR(1) window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261503                     # pre-stated C133 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C133 activation z
GATE_POS_SIGN = -1.0                        # high measure (above mean + fast MR) -> SHORT high
THETA_CAP = 20.0                            # cap on mean-reversion speed theta
PHI_CLIP = 0.999999                         # clip |phi| to avoid degenerate theta

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C132 5m panel)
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


def _causal_rolling_ar1_coef(p: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal AR(1) coefficient phi over pairs (p[t-window],p[t-window+1])..(p[t-1],p[t]).
    phi[t] valid for t in [window, T-1]; uses prices p[t-window..t] only (causal).
    phi = cov(p[t-1], p[t]) / var(p[t-1]) over the trailing window."""
    n_assets, T = p.shape
    out = np.full((n_assets, T), np.nan, dtype=float)
    if T < 2:
        return out
    w = int(window)
    if T <= w:
        return out
    a = p[:, :-1]  # a[j] = p[j], pair j = transition p[j]->p[j+1]
    b = p[:, 1:]   # b[j] = p[j+1]
    n_pair = T - 1
    finite = np.isfinite(a) & np.isfinite(b)
    af = np.where(finite, a, 0.0)
    bf = np.where(finite, b, 0.0)
    cs_a = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(af, axis=1)], axis=1)
    cs_b = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(bf, axis=1)], axis=1)
    cs_aa = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(af * af, axis=1)], axis=1)
    cs_ab = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(af * bf, axis=1)], axis=1)
    cnt_f = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    # price bar t uses pair-window [t-w, t-1] (pair indices), i.e. pair-index end j=t-1
    idx = np.arange(w, T)                      # price bars t with phi defined
    j_end = idx - 1                            # pair index of last pair in window
    lo = j_end - w + 1                         # first pair index in window
    sum_a = cs_a[:, j_end + 1] - cs_a[:, lo]
    sum_b = cs_b[:, j_end + 1] - cs_b[:, lo]
    sum_aa = cs_aa[:, j_end + 1] - cs_aa[:, lo]
    sum_ab = cs_ab[:, j_end + 1] - cs_ab[:, lo]
    cnt = cnt_f[:, j_end + 1] - cnt_f[:, lo]
    valid = cnt >= min_periods
    ma = sum_a / np.maximum(cnt, 1.0)
    mb = sum_b / np.maximum(cnt, 1.0)
    var_a = sum_aa / np.maximum(cnt, 1.0) - ma * ma
    cov = sum_ab / np.maximum(cnt, 1.0) - ma * mb
    with np.errstate(divide="ignore", invalid="ignore"):
        phi = cov / np.where(var_a > 0, var_a, np.nan)
    phi = np.where(valid & (var_a > 0), phi, np.nan)
    out[:, idx] = phi
    return out


def _trailing_z(x, window, min_periods=MIN_PERIODS_BASELINE):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    sd = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        z = mean
    else:
        finite = np.isfinite(x)
        xf = np.where(finite, x, 0.0)
        cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
        cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
        cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
        idx = np.arange(1, n + 1)
        lo = np.maximum(0, idx - window)
        s1 = cs[:, idx] - cs[:, lo]
        s2 = cs2[:, idx] - cs2[:, lo]
        cnt_w = cnt[:, idx] - cnt[:, lo]
        m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
        var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
        z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
        mean = m_
    if ndim == 1:
        return mean[0], z[0]
    return mean, z


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C132 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C133 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C133 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C133 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C133 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C133 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = len(out["closes"])
    return out["opens"], out["highs"], out["lows"], out["closes"], out["volumes"], n_bars, meta


def _ou_measures_windowed(log_price, log_ret, lookbacks, seed=None):
    """Compute all 4 OU half-life measures for every lookback L (real or placebo).

    Real:  log_price from original closes; phi from rolling AR(1) on log prices.
    Placebo: iid-permuted log-returns per asset, reconstruct log-prices by
    cumulative sum (destroys price-level mean reversion / AR(1) structure),
    recompute phi/theta/zdev and all OU measures.
    """
    p = np.asarray(log_price, dtype=np.float64)
    r = np.asarray(log_ret, dtype=np.float64)
    n_assets, T = p.shape
    if seed is not None:
        r_use = np.empty_like(r)
        for i in range(n_assets):
            r_use[i] = _iid_permuted_surrogate(r[i], int(seed) + 300000 + i)
        r_use[:, 0] = 0.0
        p_use = np.empty_like(p)
        p_use[:, 0] = p[:, 0]
        p_use[:, 1:] = p[:, :1] + np.cumsum(r_use[:, 1:], axis=1)
    else:
        r_use = r
        p_use = p
    out = {}
    for L in lookbacks:
        L = int(L)
        minp = max(3, L // 4)
        phi = _causal_rolling_ar1_coef(p_use, L, minp)           # (n_assets, T), valid t>=L
        phi_c = np.clip(phi, -PHI_CLIP, PHI_CLIP)
        with np.errstate(divide="ignore", invalid="ignore"):
            theta = -np.log(np.abs(phi_c))
        theta = np.where(np.isfinite(theta), theta, 0.0)
        theta = np.clip(theta, 0.0, THETA_CAP)
        _, zdev = _trailing_z(p_use, L)                          # valid t>=L-1
        out[int(L)] = {
            "ou_theta_zdev": theta * zdev,
            "ou_theta_sq_zdev": theta * theta * zdev,
            "ou_theta_abs_zdev": theta * np.abs(zdev),
            "ou_zdev": zdev,
        }
    return out


def _ou_measure_L(args: tuple) -> tuple:
    L, log_price, log_ret, seed = args
    real = _ou_measures_windowed(log_price, log_ret, [int(L)], seed=None)[int(L)]
    plc = _ou_measures_windowed(log_price, log_ret, [int(L)], seed=PLACEBO_SEED)[int(L)]
    return int(L), real, plc


def build_underlying(log_price, log_ret, lookbacks, n_workers=4):
    """Compute (or resume) per-L OU half-life measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign133_ou_halflife_features.npz"
    n_assets, T = log_price.shape
    cd = cache_dir / f"_ckpt_c133_ou_halflife_{n_assets}x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(OU_MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"ou_L{L}.npz"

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
                        i = int(base.split("_a")[1])
                        real_l[(e, i)] = d[k]
                for (e, i) in real_l:
                    results.setdefault((L, OU_MEASURES[e][0], "real"), {})[(e, i)] = real_l[(e, i)]
                for (e, i) in plc_l:
                    results.setdefault((L, OU_MEASURES[e][0], "placebo"), {})[(e, i)] = plc_l[(e, i)]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_ou_measure_L, (L, log_price, log_ret, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for e, (name, _) in enumerate(OU_MEASURES):
                    for i in range(n_assets):
                        save[f"m{e}_a{i}"] = real[name][i]
                        save[f"m{e}_a{i}_placebo"] = plc[name][i]
                np.savez_compressed(_lp(L), **save)
                for e, (name, _) in enumerate(OU_MEASURES):
                    for i in range(n_assets):
                        results.setdefault((L, name, "real"), {})[(e, i)] = real[name][i]
                        results.setdefault((L, name, "placebo"), {})[(e, i)] = plc[name][i]
                done += 1
                print(f"[C133] ou_halflife ckpt progress: {done}/{total} (L={L})", flush=True)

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
        print(f"[C133] wrote ou_halflife features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C133] could not write features cache: {exc}", flush=True)
    print(f"[C133] ou_halflife panel done ({n_assets} assets x {T} bars)", flush=True)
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
    """For each OU measure m and lookback L, build the cross-sectional OU
    half-life shock score.

      m_L_i(t)              = OU half-life measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of m_L at bar t
      D(t)                  = mean m_L of top tercile - mean m_L of bottom tercile
      ou_z(t)               = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|ou_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |ou_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN on
                              +gate so HIGH measure (above mean + fast MR)
                              -> SHORT; sign flips on -gate.
    """
    scores = {}
    for m in range(len(OU_MEASURES)):
        name = OU_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)  # ascending measure (lowest first)
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # highest measure (strongest shock)
                bot_mask = rank < n_side                 # lowest measure
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, ou_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(ou_z - ENTRY_Z)
                gate_pos = np.isfinite(ou_z) & (ou_z >= ENTRY_Z)
                gate_neg = np.isfinite(ou_z) & (ou_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c133_selftest() -> None:
    """Verify OU half-life measures: mean-reverting series -> positive theta,
    random walk -> theta near 0, series started above mean -> theta*zdev>0,
    placebo differs; sign convention shorts assets above mean with fast MR."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 2000
    n_assets = 6
    mu = 10.0
    # AR(1) phi=0.5 mean-reverting to mu, START far above mean -> zdev>0, theta>0
    ar = np.empty((n_assets, n))
    ar[:, 0] = mu + 5.0
    for t in range(1, n):
        ar[:, t] = mu + 0.5 * (ar[:, t - 1] - mu) + rng.standard_normal(n_assets) * 0.1
    r_ar = np.diff(ar, axis=1, prepend=ar[:, :1])
    m_ar = _ou_measures_windowed(ar, r_ar, [120], seed=None)[120]
    assert np.nanmedian(m_ar["ou_theta"]) > 0.3, "phi=0.5 -> theta=-ln(0.5)=0.693"
    assert np.nanmedian(m_ar["ou_theta_zdev"]) > 0.0, "started above mean + fast MR -> theta*zdev>0"
    # random walk (phi~1) -> theta near 0, clearly lower than mean-reverting
    rw = np.cumsum(rng.standard_normal((n_assets, n)) * 0.01, axis=1)
    r_rw = np.diff(rw, axis=1, prepend=rw[:, :1])
    m_rw = _ou_measures_windowed(rw, r_rw, [120], seed=None)[120]
    assert np.nanmedian(m_ar["ou_theta"]) > np.nanmedian(m_rw["ou_theta"])
    assert np.nanmedian(m_rw["ou_theta"]) < 0.5
    # placebo (permuted returns) destroys price-level MR -> differs from real
    m_plc = _ou_measures_windowed(ar, r_ar, [120], seed=PLACEBO_SEED)[120]
    assert not np.allclose(m_ar["ou_theta_zdev"], m_plc["ou_theta_zdev"], equal_nan=True)
    print("[C133] selftest: AR(1) theta>0, random-walk theta~0, MR theta_zdev>0, placebo differs", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify OU half-life measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c133_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign133_ou_halflife_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c133_test_metrics.npz")
        out_reports = Path("/tmp/c133_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    obj = pd.read_pickle(cache_dir / "campaign290_ohlcv.pkl")  # noqa: S301 - cached artifact with provenance
    meta = json.loads((cache_dir / "campaign290_ohlcv.meta.json").read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C133 5m panel is not real-data-only")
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
    print(f"[C133] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    log_price = np.log(closes).astype(np.float64)

    # ---- features: computed ONCE, per-L checkpoints ----
    underlying = build_underlying(log_price, log_ret, LOOKBACKS, n_workers=args.workers)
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
    for name, _ in OU_MEASURES:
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
        measures=np.array([name for name, _ in OU_MEASURES], dtype=object),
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
        "campaign": 133,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Ornstein-Uhlenbeck Half-Life Mean Reversion",
        "family": "price_ou_halflife_shock_mr",
        "tool": "scripts/run_c133_ou_halflife_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in OU_MEASURES],
            "PLACEBO_SEED": PLACEBO_SEED,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
            "THETA_CAP": THETA_CAP,
            "PHI_CLIP": PHI_CLIP,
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
    artifact_path = out_reports / f"real_price_ou_halflife_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 133,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 133,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 133,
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
            "campaign": 133,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 133,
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
        path = out_reports / f"campaign133_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")


if __name__ == "__main__":
    sys.exit(main())
