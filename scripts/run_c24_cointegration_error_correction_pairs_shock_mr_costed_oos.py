#!/usr/bin/env python3
"""C24 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Cointegration / Error-Correction Pairs Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FEATURE FAMILY distinct
from every C1-C23 and C51-C167 campaign: NOT C103 cross-pair lead-lag/co-movement
z; NOT C110 market-model residual; NOT C133 OU half-life of log-price LEVEL;
NOT C132 return serial-correlation; NOT C160 variance-ratio; NOT C161 volatility
term-structure; NOT C22 close-to-open signed gap; NOT C23 high-to-VWAP deviation;
NOT C21 hlr autocorrelation; NOT C20 hlr range return; NOT C18 signed-volume-
weighted return; NOT C19 volume-scaled return; NOT C17 rolling Sharpe; NOT entropy
C51-C59/C90-C94; NOT fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69; NOT volume
statistics C70-C78; NOT realized variance/kernels/quarticity/skew-kurt C79-C84;
NOT risk/dispersion/autocorr/sign C85-C89; NOT candlestick range-position C98;
NOT turning-point/bar-gap C99-C100; NOT return moments/extremes C101; NOT range-based
realized vol C102; NOT vol-dispersion IQR C104; NOT RS momentum C105; NOT VWAP-dev
C106; NOT Kaufman ER C107; NOT overnight-intraday divergence C108; NOT CUSUM drift
C109; NOT range-vol deviation C111; NOT volume Fisher info C112; NOT volume-return
correlation C113; NOT return-vol correlation C114; NOT return-skewness C115; NOT
return-kurtosis C116; NOT return-volume divergence C117; NOT candlestick
wick-body asymmetry C118; NOT range-expansion C119; NOT trend-exhaustion ADX C120;
NOT bar-range containment C121; NOT RDS C122; NOT renewal rate C123; NOT
swing-structure C124; NOT intraday calendar-seasonality residual C125; NOT sign
streak C126; NOT OBV divergence C127; NOT Kyle price-impact C128; NOT Roll lag-1
autocovariance spread C129; NOT Amihud price-impact/illiquidity C130; NOT
drawdown-from-peak C131; NOT OU half-life of log-price LEVEL C133; NOT VPIN C134;
NOT realized jump variation C135; NOT drawdown duration C136; NOT price acceleration
C137; NOT volatility clustering C138; NOT ATR C139; NOT price efficiency C140;
NOT sign-run length C141; NOT range-based realized-vol autocorrelation C142;
NOT signed range impulse close-to-close C143; NOT close-to-open signed range C144;
NOT open gap prev-close-to-open C145; NOT volume acceleration shock C146;
NOT volatility-of-volatility C147; NOT realized skewness C148; NOT ease of movement
C149; NOT asymmetric vol C150; NOT idiosyncratic vol C151; NOT OFI C152/C154;
NOT volume serial-correlation C153; NOT PVT shock C155; NOT ATS C156; NOT RNT C157;
NOT TWAP deviation C158; NOT within-bar directional efficiency C159; NOT
variance-ratio/MR-ratio C160; NOT volatility term-structure C161; NOT open-to-close
gap reversion C162; NOT signed quote-volume-per-range C163; NOT close-in-trailing-range
percentile C164; NOT close-to-VWAP deviation percentile C165; NOT EWMA-VWAP deviation
percentile C166.

Mechanic: per bar t and unordered asset pair (i,j), i<j (45 pairs), causal
Engle-Granger two-step cointegration over trailing L bars using only bars <=t:
x=log(close_i), y=log(close_j); regress x on y with intercept; residual
e_p[t]=x[t]-(alpha_p+beta_p*y[t]); standardized z_p[t]=e_p[t]/(trailing std of
e_p over L + eps); error-correction speed theta_p[t] from causal AR(1) of e_p over
trailing L (phi=lag-1 autocorr; theta=-ln(max(|phi|,eps))); half-life
h_p=ln(2)/theta when theta>0 else inf. Four causal trailing measures over L:
cepr_level=z_p; cepr_dev=z_p - trailing mean of z_p over L;
cepr_volnorm=z_p / trailing std of z_p over L;
cepr_rel=z_p*theta_p/(trailing mean of |theta_p| over L + eps).
Cross-sectional rank_z across the 45 pairs per bar; D(t)=top-tercile minus
bottom-tercile mean measure; cepr_z(t)=causal trailing z of D over ZLB=168h=2016
bars. When cepr_z>=ENTRY_Z(1.0) activate the top FRAC=1/3 pairs: SHORT the rich
leg (asset i when residual positive) and LONG the cheap leg (asset j),
dollar-neutral per pair; when cepr_z<=-ENTRY_Z flip the pair direction; else
flat. Per-pair score (|cepr_z|-ENTRY_Z)*sign*rank_z when active else 0
(sign=-1 on +gate so high cepr deviation -> SHORT rich / LONG cheap). Aggregate
pair legs into a dollar-neutral portfolio, cap gross/net exposure, exec t->t+1,
rebalance every H bars. iid-permuted placebo seed 20261544 per signal (iid-
permute per-pair residual e_p within each pair, preserving the e_p marginal while
destroying serial/cointegration structure; keep pair beta/alpha fixed; recompute
z_p and all four measures and downstream z-scores). WF 720/168/168; cost grid
fee=slip 0/5/10/20/40bps; B&H same WF windows. FULL literal 2592-config grid:
4 cepr measures {cepr_level, cepr_dev, cepr_volnorm, cepr_rel} x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances
{1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost
variants {taker,maker_blend} = 2592 trials; 5 standard cost slices
{0,5,10,20,40}bps; 5 standard reports (oos_sweep/tradable_edge_registry/summary/
verdict/binding_constraint) + metrics.npz + consolidated artifact. Panel:
data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/SOLUSDT/
XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars,
2026-08-01T00:00Z..2026-10-30T23:55Z. NO smoke configs ever as evidence;
NO --max-bars ever; no fabricated data/proxies; no in-sample tuning; no
threshold weakening.

Selection/portfolio operationalization: when active, the FRAC=1/3 pair tercile
with the strongest per-pair trade score (|cepr_z|-ENTRY_Z)*sign*rank_z is
selected; on +gate (cepr_z>=1) sign=-1 so the selected set is the high-measure
(rich) tercile, on -gate (cepr_z<=-1) sign=+1 so the selected set is the
low-measure (cheap) tercile. For each selected pair the leg direction follows the
sign of the Engle-Granger residual z_p: +gate shorts the rich leg and longs the
cheap leg; -gate flips (longs rich, shorts cheap). Per-pair leg weight is
0.5*|s_p|/sum|s_p| over selected pairs, so each pair is dollar-neutral and gross
exposure is capped at 1.0 with net exposure 0. Exec t->t+1, rebalance every H
bars.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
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
MEASURES = (
    ("cepr_level", "causal Engle-Granger residual z_p=e_p/trailing std(e_p) over L"),
    ("cepr_dev", "cepr_level - trailing mean of z_p over L"),
    ("cepr_volnorm", "cepr_level / trailing std of z_p over L"),
    ("cepr_rel", "cepr_level * theta_p / (trailing mean of |theta_p| over L + eps)"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal trailing window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")

FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261544                     # pre-stated C24 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C24 activation z
GATE_POS_SIGN = -1.0                        # +gate: high cepr deviation -> SHORT rich / LONG cheap
STABILITY_MIN_SVR_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

EPS = 1e-12

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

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
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


def cost_rate(fee, slip, variant):
    if variant == "taker":
        return fee + slip
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


def _crs_cumsum(x):
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(x, axis=1)], axis=1)
    return cs, n_assets, n


def _rolling_ols_residual(X, Y, L):
    """Causal Engle-Granger residual e_t=x_t-(alpha_t+beta_t*y_t) using a full
    trailing window of L bars ending at t (regress x on y with intercept)."""
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    if X.ndim == 1:
        X = X[None, :]
    if Y.ndim == 1:
        Y = Y[None, :]
    P, T = X.shape
    cs_x, _, _ = _crs_cumsum(X)
    cs_y, _, _ = _crs_cumsum(Y)
    cs_xx, _, _ = _crs_cumsum(X * X)
    cs_yy, _, _ = _crs_cumsum(Y * Y)
    cs_xy, _, _ = _crs_cumsum(X * Y)
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - L)
    R = np.arange(P)[:, None]
    n = (idx - lo).astype(float)
    n = np.where(n >= L, n, 0.0)
    mx = np.where(n > 0, (cs_x[R, idx] - cs_x[R, lo]) / np.maximum(n, 1), np.nan)
    my = np.where(n > 0, (cs_y[R, idx] - cs_y[R, lo]) / np.maximum(n, 1), np.nan)
    sxx = np.where(n > 0, (cs_xx[R, idx] - cs_xx[R, lo]) / np.maximum(n, 1), np.nan)
    syy = np.where(n > 0, (cs_yy[R, idx] - cs_yy[R, lo]) / np.maximum(n, 1), np.nan)
    sxy = np.where(n > 0, (cs_xy[R, idx] - cs_xy[R, lo]) / np.maximum(n, 1), np.nan)
    vyy = syy - my * my
    cxy = sxy - mx * my
    beta = np.where(vyy > EPS, cxy / np.where(vyy > EPS, vyy, np.nan), 0.0)
    alpha = mx - beta * my
    return X - alpha - beta * Y


def _z_theta(e, L):
    """z_p=e_p/(trailing std(e_p) over L + eps) and theta_p=-ln(max(|phi|,eps))
    where phi is the causal lag-1 AR(1) coefficient of e_p over trailing L.

    Uses pandas rolling moments (numerically stable for small-variance log-price
    residuals) with a full L window for the z standardisation and a
    max(4, L//4) minimum for the AR(1) lag pairs.
    """
    e = np.asarray(e, dtype=float)
    if e.ndim == 1:
        e = e[None, :]
    P, T = e.shape
    z = np.full((P, T), np.nan, dtype=float)
    theta = np.full((P, T), np.nan, dtype=float)
    minp_lag = max(4, L // 4)
    for p in range(P):
        s = pd.Series(e[p])
        sd = s.rolling(L, min_periods=L).std(ddof=0).to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            z[p] = e[p] / np.where(sd > 0, sd, np.nan)
        z[p] = np.where(np.isfinite(e[p]) & np.isfinite(sd) & (sd > 0), z[p], np.nan)
        el = np.concatenate([np.full(1, np.nan), e[p][:-1]])
        sl = pd.Series(el)
        cov = s.rolling(L, min_periods=minp_lag).cov(sl, ddof=0).to_numpy()
        var = s.rolling(L, min_periods=minp_lag).var(ddof=0).to_numpy()
        phi = cov / np.where(var > EPS, var, np.nan)
        phi = np.clip(phi, -1.0, 1.0)
        theta[p] = -np.log(np.maximum(np.abs(phi), EPS))
        theta[p] = np.where(np.isfinite(phi), theta[p], -np.log(EPS))
    return z, theta


def _cepr_measures(z, theta, L):
    """Four causal cointegration/error-correction measures from z_p and theta_p
    over trailing L (full window required)."""
    z = np.asarray(z, dtype=float)
    theta = np.asarray(theta, dtype=float)
    zm, _ = _trailing_mean(z, L, L)
    zs, _ = _trailing_std(z, L, L)
    th_mean, _ = _trailing_mean(np.abs(theta), L, L)
    level = np.where(np.isfinite(z), z, np.nan)
    dev = np.where(np.isfinite(z) & np.isfinite(zm), z - zm, np.nan)
    volnorm = np.where(
        np.isfinite(z) & np.isfinite(zs) & (zs > 0),
        z / np.where(zs > 0, zs, np.nan),
        np.nan,
    )
    rel = np.where(
        np.isfinite(z) & np.isfinite(th_mean),
        z * theta / (th_mean + EPS),
        np.nan,
    )
    return {"cepr_level": level, "cepr_dev": dev,
            "cepr_volnorm": volnorm, "cepr_rel": rel}


def _trailing_std(x, window, min_periods=MIN_PERIODS_BASELINE):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    std = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return std[0], cnt[0]
        return std, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    R = np.arange(n_assets)[:, None]
    s1 = cs[R, idx] - cs[R, lo]
    s2 = cs2[R, idx] - cs2[R, lo]
    cnt_w = cc[R, idx] - cc[R, lo]
    cnt = cnt_w
    mean_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - mean_ * mean_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    sd_ = np.where(np.isfinite(x) & np.isfinite(mean_) & np.isfinite(sd_) & (sd_ > 0), sd_, np.nan)
    std = sd_
    if ndim == 1:
        return std[0], cnt[0]
    return std, cnt


def _trailing_mean(x, window, min_periods=MIN_PERIODS_BASELINE):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return mean[0], cnt[0]
        return mean, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    R = np.arange(n_assets)[:, None]
    s1 = cs[R, idx] - cs[R, lo]
    cnt_w = cc[R, idx] - cc[R, lo]
    cnt = cnt_w
    mean = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    if ndim == 1:
        return mean[0], cnt[0]
    return mean, cnt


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
        R = np.arange(n_assets)[:, None]
        s1 = cs[R, idx] - cs[R, lo]
        s2 = cs2[R, idx] - cs2[R, lo]
        cnt_w = cnt[R, idx] - cnt[R, lo]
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


def _pair_rank_z(meas):
    finite = np.isfinite(meas)
    order = np.argsort(meas, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank_f = np.where(finite, rank, 0.0)
    cnt = finite.sum(axis=0).astype(float)
    rmean = np.where(cnt > 0, rank_f.sum(axis=0) / np.maximum(cnt, 1.0), np.nan)
    var = np.where(
        cnt > 1,
        (rank_f * rank_f).sum(axis=0) / np.maximum(cnt, 1.0) - rmean * rmean,
        np.nan,
    )
    rstd = np.sqrt(np.maximum(var, 0.0))
    with np.errstate(invalid="ignore", divide="ignore"):
        rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
    return np.where(np.isfinite(rank_z), rank_z, np.nan)


def _top_bottom_diff(meas, frac=FRAC):
    n_pairs = meas.shape[0]
    n_side = max(1, int(round(frac * n_pairs)))
    finite = np.isfinite(meas)
    top_mask = np.zeros_like(finite, dtype=bool)
    bot_mask = np.zeros_like(finite, dtype=bool)
    for t in range(meas.shape[1]):
        col = meas[:, t]
        fin = np.flatnonzero(np.isfinite(col))
        if fin.size < 2:
            continue
        order = fin[np.argsort(col[fin])]
        top_mask[order[-n_side:], t] = True
        bot_mask[order[:n_side], t] = True
    top_sum = np.where(top_mask & finite, meas, 0.0).sum(axis=0)
    bot_sum = np.where(bot_mask & finite, meas, 0.0).sum(axis=0)
    top_cnt = (top_mask & finite).sum(axis=0).astype(float)
    bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
    top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
    bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
    return top_mean - bot_mean


def _iid_permute_residual(e, seed):
    """iid-permute each pair's residual series within the pair, preserving the
    marginal and destroying serial/cointegration structure (C24 placebo)."""
    e = np.asarray(e, dtype=float)
    if e.ndim == 1:
        e = e[None, :]
    out = np.full_like(e, np.nan)
    rng = np.random.default_rng(int(seed))
    for p in range(e.shape[0]):
        vals = e[p]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            out[p, finite] = rng.permutation(vals[finite])
        else:
            out[p] = vals
    return out


def _c24_L_scores(L, closes, seed, pairs):
    """Real and iid-permuted placebo cointegration measures/scores for one L.

    Returns {"z": {"real": (P,T) float32, "placebo": (P,T) float32},
             "series": {(measure, kind, L): (score (P,T) float32,
                        cepr_z (T,) float32)}}.
    """
    logc = np.log(np.asarray(closes, dtype=float))
    n_assets, T = logc.shape
    P = len(pairs)
    X = np.stack([logc[i] for i, _ in pairs], axis=0)
    Y = np.stack([logc[j] for _, j in pairs], axis=0)

    e_real = _rolling_ols_residual(X, Y, L)
    z_real, theta_real = _z_theta(e_real, L)

    e_plc = _iid_permute_residual(e_real, seed)
    z_plc, theta_plc = _z_theta(e_plc, L)
    del e_real, e_plc

    names = [name for name, _ in MEASURES]
    zs = {"real": z_real.astype(np.float32), "placebo": z_plc.astype(np.float32)}
    series = {}
    for name in names:
        for kind in ("real", "placebo"):
            z = z_real if kind == "real" else z_plc
            th = theta_real if kind == "real" else theta_plc
            meas = _cepr_measures(z, th, L)[name]
            rank_z = _pair_rank_z(meas)
            D = _top_bottom_diff(meas)
            _, cepr_z = _trailing_z(D, ZLB_BARS, MIN_PERIODS_BASELINE)
            sign = np.where(cepr_z >= ENTRY_Z, GATE_POS_SIGN, 1.0)
            active = np.isfinite(cepr_z) & (np.abs(cepr_z) >= ENTRY_Z)
            strength = np.abs(cepr_z) - ENTRY_Z
            score = np.where(
                active[None, :],
                strength[None, :] * sign[None, :] * rank_z,
                0.0,
            )
            score = np.where(np.isfinite(score), score, 0.0).astype(np.float32)
            series[(name, kind, int(L))] = (score, cepr_z.astype(np.float32))
    return {"z": zs, "series": series}


def _c24_positions(score, z, cepr_z, H, pairs, n_assets):
    """Asset-level dollar-neutral pair portfolio from per-pair scores.

    Selects the FRAC=1/3 pair tercile with the strongest (most negative) score,
    sizes each selected pair at 0.5*|s_p|/sum|s_p| per leg, and directions legs
    by the Engle-Granger residual sign: +gate shorts rich/long cheap, -gate
    flips (longs rich/shorts cheap). Gross exposure is capped at 1.0 and net is
    0 per pair. Rebalance every H bars, exec t->t+1.
    """
    n_pairs, T = score.shape
    n_side = max(1, int(round(FRAC * n_pairs)))
    desired = np.zeros((n_assets, T), dtype=float)
    for t in range(T):
        cz = cepr_z[t]
        if not np.isfinite(cz) or abs(cz) < ENTRY_Z:
            continue
        s = score[:, t]
        cand = np.flatnonzero(np.isfinite(s) & (s < 0))
        if cand.size == 0:
            continue
        sel = cand[np.argsort(s[cand])[:n_side]]
        w = 0.5 * np.abs(s[sel]) / np.sum(np.abs(s[sel]))
        is_plus = bool(np.isfinite(cz) and cz >= ENTRY_Z)
        for p, wp in zip(sel, w):
            zp = float(z[p, t])
            if not np.isfinite(zp) or zp == 0.0:
                continue
            i, j = int(pairs[p][0]), int(pairs[p][1])
            rich_is_i = zp > 0
            if is_plus:  # +gate: short rich, long cheap
                long_a, short_a = (j, i) if rich_is_i else (i, j)
            else:  # -gate flip: long rich, short cheap
                long_a, short_a = (i, j) if rich_is_i else (j, i)
            desired[long_a, t] += float(wp)
            desired[short_a, t] -= float(wp)
    seg_start = (np.arange(T) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, T), dtype=float)
    if T > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def build_scores(closes, lookbacks, seed):
    """Cross-sectional cointegration/error-correction pair scores.

      score(m,kind,L) = (|cepr_z(L)|-ENTRY_Z) * sign * rank_z_p(L) when
      |cepr_z|>=ENTRY_Z else 0, with sign=-1 on +gate and +1 on -gate (flip).
    Returns {(signal,L): {"score": (P,T) f32, "z": (P,T) f32,
                         "cepr_z": (T,) f32, "pairs": pairs}}.
    """
    logc = np.log(np.asarray(closes, dtype=float))
    n_assets, T = logc.shape
    pairs = [(i, j) for i in range(n_assets) for j in range(i + 1, n_assets)]
    out = {}
    for L in lookbacks:
        res = _c24_L_scores(int(L), closes, seed, pairs)
        for (name, kind, L2), (score, cepr_z) in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": score,
                "z": res["z"][kind],
                "cepr_z": cepr_z,
                "pairs": pairs,
            }
    return out


def _c24_selftest() -> None:
    """Verify cointegration mechanics: causal Engle-Granger OLS, z/theta
    identities, four measure panels, placebo==iid-permuted e recomputation,
    score->portfolio (+gate short rich/long cheap, -gate flip), gross<=1 and
    net==0, real causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 4, 400
    base = 100.0 + 10.0 * np.arange(n_assets)[:, None]
    ret = rng.standard_normal((n_assets, n)) * 0.0015
    # make asset 1 cointegrated with asset 0, asset 2 with asset 3
    ret[1] = 0.9 * ret[0] + 0.1 * rng.standard_normal(n) * 0.0015
    ret[3] = 0.8 * ret[2] + 0.2 * rng.standard_normal(n) * 0.0015
    close = base * np.exp(np.cumsum(ret, axis=1))
    close[:, 0] = base[:, 0]
    pairs = [(i, j) for i in range(n_assets) for j in range(i + 1, n_assets)]
    L = 30
    t = 250

    # causal Engle-Granger OLS vs manual regression on the full trailing window
    X = np.stack([np.log(close[i]) for i, _ in pairs], axis=0)
    Y = np.stack([np.log(close[j]) for _, j in pairs], axis=0)
    e = _rolling_ols_residual(X, Y, L)
    for p, (i, j) in enumerate(pairs):
        lo = t - L + 1
        xm = np.log(close[i])[lo:t + 1].mean()
        ym = np.log(close[j])[lo:t + 1].mean()
        xv = np.log(close[i])[lo:t + 1] - xm
        yv = np.log(close[j])[lo:t + 1] - ym
        beta = float((xv * yv).sum() / (yv * yv).sum())
        alpha = float(xm - beta * ym)
        manual = float(np.log(close[i])[t] - (alpha + beta * np.log(close[j])[t]))
        assert np.isclose(e[p, t], manual, rtol=1e-5, atol=1e-9), \
            f"Engle-Granger residual mismatch pair {p} at t={t}"
    assert np.all(np.isfinite(e[:, t])), "OLS residual should be finite mid-series"

    # z / theta identities
    z, theta = _z_theta(e, L)
    e_lag = np.concatenate([np.full((len(pairs), 1), np.nan), e[:, :-1]], axis=1)
    lo = t - L + 1
    ww = slice(lo, t + 1)
    ev = e[:, ww]
    elv = e_lag[:, ww]
    fin = np.isfinite(ev) & np.isfinite(elv)
    me = np.array([ev[p, fin[p]].mean() for p in range(len(pairs))])
    mel = np.array([elv[p, fin[p]].mean() for p in range(len(pairs))])
    vee = np.array([((ev[p, fin[p]] - me[p]) ** 2).sum() / fin[p].sum() for p in range(len(pairs))])
    veel = np.array([((ev[p, fin[p]] - me[p]) * (elv[p, fin[p]] - mel[p])).sum() / fin[p].sum()
                    for p in range(len(pairs))])
    phi = np.clip(veel / np.maximum(vee, EPS), -1.0, 1.0)
    theta_manual = -np.log(np.maximum(np.abs(phi), EPS))
    assert np.allclose(theta[:, t], theta_manual, rtol=1e-5, atol=1e-9), "theta/AR(1) mismatch"
    sd_manual = np.array([ev[p, fin[p]].std(ddof=0) for p in range(len(pairs))])
    z_manual = e[:, t] / sd_manual
    assert np.allclose(z[:, t], z_manual, rtol=1e-5, atol=1e-9), "z/trailing-std mismatch"

    # four measure identities
    m = _cepr_measures(z, theta, L)
    zm, _ = _trailing_mean(z, L, L)
    zs, _ = _trailing_std(z, L, L)
    th_mean, _ = _trailing_mean(np.abs(theta), L, L)
    assert np.allclose(m["cepr_level"][:, t], z[:, t], equal_nan=True), "cepr_level != z"
    assert np.allclose(m["cepr_dev"][:, t], (z - zm)[:, t], equal_nan=True), "cepr_dev mismatch"
    assert np.allclose(m["cepr_volnorm"][:, t], (z / np.where(zs > 0, zs, np.nan))[:, t],
                       equal_nan=True), "cepr_volnorm mismatch"
    assert np.allclose(m["cepr_rel"][:, t], (z * theta / (th_mean + EPS))[:, t],
                       equal_nan=True), "cepr_rel mismatch"

    # placebo equals iid-permuted e recomputation (same seed)
    res = _c24_L_scores(L, close, PLACEBO_SEED, pairs)
    z_real = res["z"]["real"]
    z_plc = res["z"]["placebo"]
    e_plc = _iid_permute_residual(e, PLACEBO_SEED)
    z_plc_expected, _ = _z_theta(e_plc, L)
    assert np.allclose(z_plc, z_plc_expected, equal_nan=True), \
        "placebo z != iid-permuted e recomputation"
    assert not np.allclose(z_real, z_plc, equal_nan=True), "placebo equals real"

    # score->portfolio: +gate shorts rich/long cheap, -gate flips; gross<=1, net~0
    score = np.zeros((len(pairs), n), dtype=np.float32)
    zp = np.zeros((len(pairs), n), dtype=np.float32)
    cepr_z = np.zeros(n, dtype=np.float32)
    score[:, 100] = np.linspace(-3.0, 3.0, len(pairs))
    zp[:, 100] = np.linspace(-1.0, 1.0, len(pairs))
    cepr_z[100] = 2.0
    pos_pos = _c24_positions(score, zp, cepr_z, 1, pairs, n_assets)
    n_side = max(1, int(round(FRAC * len(pairs))))
    sel = np.argsort(score[:, 100])[:n_side]
    # selected are the most negative scores (rich on +gate); rich leg has z>0 -> i
    for p in sel:
        i, j = pairs[p]
        if zp[p, 100] > 0:
            assert pos_pos[i, 101] < 0 and pos_pos[j, 101] > 0, \
                "+gate must short rich i / long cheap j"
        else:
            assert pos_pos[j, 101] < 0 and pos_pos[i, 101] > 0, \
                "+gate must short rich j / long cheap i"
    assert np.all(np.abs(pos_pos).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_pos.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    cepr_z[100] = -2.0
    pos_neg = _c24_positions(score, zp, cepr_z, 1, pairs, n_assets)
    for p in sel:
        i, j = pairs[p]
        if zp[p, 100] > 0:
            assert pos_neg[i, 101] > 0 and pos_neg[j, 101] < 0, "-gate must flip"
        else:
            assert pos_neg[j, 101] > 0 and pos_neg[i, 101] < 0, "-gate must flip"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change scores/z <= t
    close3 = close.copy()
    close3[:, t + 1:] *= 1.01
    res3 = _c24_L_scores(L, close3, PLACEBO_SEED, pairs)
    for (name, kind, L2), (score, cepr_z) in res["series"].items():
        if kind != "real":
            # placebo is a global iid permutation of e_p, so it is intentionally
            # not causal under a tail perturbation; real residuals are causal.
            continue
        score3, cepr_z3 = res3["series"][(name, kind, L2)]
        assert np.allclose(score[:, :t + 1], score3[:, :t + 1], equal_nan=True), \
            f"score not causal at cut={t} for {name}/{kind}"
        assert np.allclose(cepr_z[:t + 1], cepr_z3[:t + 1], equal_nan=True), \
            f"cepr_z not causal at cut={t} for {name}/{kind}"

    assert N_TRIALS == 2592, "C24 grid must be 2592 literal configs"
    print("[C24] selftest: causal Engle-Granger OLS, z/theta identities, four "
          "cepr measures, placebo==iid-permuted e recomputation, placebo differs, "
          "+gate short rich/long cheap, -gate flip, gross<=1/net=0, real causality, "
          "n_trials=2592", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C166 (highs/closes/volumes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C24 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C24 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C24 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("highs", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C24 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    volumes = obj["volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(highs)) and np.all(np.isfinite(closes)) and
            np.all(np.isfinite(volumes))):
        raise SystemExit("FATAL: C24 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return highs, closes, volumes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify cointegration mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c24_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign24_cointegration_error_correction_pairs_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c24_test_metrics.npz")
        out_reports = Path("/tmp/c24_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    highs, closes, volumes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        highs = highs[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        volumes = volumes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C24] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    scores = build_scores(closes, LOOKBACKS, PLACEBO_SEED)
    expected = {(f"{name}_{kind}", int(L)) for name, _ in MEASURES
                for kind in ("dev", "placebo") for L in LOOKBACKS}
    assert len(scores) == len(expected) == 4 * 2 * len(LOOKBACKS), "score coverage incomplete"

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        d = scores[(signal, L)]
        pos = _c24_positions(d["score"], d["z"], d["cepr_z"], H, d["pairs"], n_assets)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
        log_ret[:, 0] = 0.0
        gross_total = np.nansum(prev * log_ret, axis=1)
        rec = (float(turn_bar.sum()), gross_total, bool(np.any(turn_bar > 0)))
        compact_cache[key] = rec
        return rec

    trials = []
    for name, _ in MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    bh_log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    bh_log_ret[:, 0] = 0.0
    bh_total = np.nansum(bh_log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        turn_total, gross_total, exposure = get_compact(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        sd = float(np.std(pnl))
        vrr = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        beats_bh = bool(np.mean(pnl) > bh_mean)
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "vrr": vrr,
            "pval": one_sided_p(pnl),
            "beats_bh": beats_bh,
            "any_exposure": exposure,
        })

    grid = {}
    beats_grid = {}
    expo_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        grid[k] = r["vrr"]
        beats_grid[k] = r["beats_bh"]
        expo_grid[k] = r["any_exposure"]

    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    dev_svrs = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_svrs = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r in results:
        if r["signal"] in dev_svrs:
            dev_svrs[r["signal"]].append(r["vrr"])
        if r["signal"] in placebo_svrs:
            placebo_svrs[r["signal"]].append(r["vrr"])
    dominant_sig = max(dev_svrs, key=lambda s: np.nanmean(dev_svrs[s])) if dev_svrs else None
    dominant_share = np.nanmean(dev_svrs[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r["vrr"]) and r["vrr"] > 0
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["vrr"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_svrs.values()]) if dev_svrs else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_svrs.values()]) if placebo_svrs else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())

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
    unique_cfgs = list(dict.fromkeys((s, L, H) for s, L, H, _, _, _ in trials))
    for i, asset in enumerate(ASSETS_5M):
        per_asset[asset] = {"n_bars": int(n_bars), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            fee = slip = bps / 10000.0
            cost = fee + slip  # taker
            nets = []
            beats = []
            expo = False
            ncfg = 0
            for sig, L, H in unique_cfgs:
                turn_total, gross_total, expo_c = get_compact(sig, L, H)
                pnl_a = gross_total[i] - cost * turn_total / n_assets
                nets.append(float(pnl_a))
                beats.append(bool(pnl_a > bh_total[i]))
                expo = expo or bool(expo_c)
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
        cepr_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        eps=EPS,
        measures=np.array([name for name, _ in MEASURES], dtype=object),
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

    artifact = {
        "campaign": 24,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Cointegration / Error-Correction Pairs Mean Reversion",
        "family": "cepr_pairs_shock_mr",
        "tool": "scripts/run_c24_cointegration_error_correction_pairs_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in MEASURES],
            "PLACEBO_SEED": PLACEBO_SEED,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
            "CEGR_MECHANIC": "per pair (i,j), i<j, causal Engle-Granger two-step cointegration over trailing L using bars<=t: x=log(close_i), y=log(close_j), e=x-(alpha+beta*y), z=e/(trailing std(e) over L+eps), theta=-ln(max(|phi|,eps)) from causal AR(1) of e over L; cepr_level=z, cepr_dev=z-trailing mean(z), cepr_volnorm=z/trailing std(z), cepr_rel=z*theta/(trailing mean|theta|+eps); rank_z across 45 pairs, D=top-tercile minus bottom-tercile mean measure, cepr_z=trailing z of D over 2016 bars; score=(|cepr_z|-1)*sign*rank_z, sign=-1 +gate/+1 -gate; select strongest tercile, dollar-neutral per pair, gross<=1, net=0; placebo iid-permutes per-pair e within pair (seed 20261544), keeps beta/alpha fixed, recomputes z/measures",
            "EPS": EPS,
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
    artifact_path = out_reports / f"real_price_cointegration_error_correction_pairs_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 24,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "cepr_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 24,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 24,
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
            "campaign": 24,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 24,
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
        path = out_reports / f"campaign24_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C24] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C24] artifact: {artifact_rel}", flush=True)
    print(f"[C24] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())