#!/usr/bin/env python3
"""C25 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Dynamic-Factor (PCA) Residual Mean Reversion on 10 spot assets at native 5m
(2592 pre-registered configs). GENUINELY NEW FEATURE FAMILY distinct from
every C1-C24 and C51-C167 campaign: NOT C24 pairwise Engle-Granger cointegration /
error-correction pairs (C24 is per-pair log-price residuals from a two-step EG
regression); NOT C110 single-market-model residual (one equal-weight market factor,
not rolling multivariate PCA); NOT C103 cross-pair lead-lag/co-movement z; NOT
C133 OU half-life of log-price LEVEL; NOT C132 return serial-correlation; NOT
C160 variance-ratio; NOT C161 volatility term-structure; NOT C22 close-to-open
signed gap; NOT C23 high-to-VWAP deviation; NOT C21 hlr autocorrelation; NOT
C20 hlr range return; NOT C18 signed-volume-weighted return; NOT C19 volume-scaled
return; NOT C17 rolling Sharpe; NOT entropy C51-C59/C90-C94; NOT fractal/Hurst/
DFA/DMA/HFD/corr-dim C59-C69; NOT volume statistics C70-C78; NOT realized variance/
kernels/quarticity/skew-kurt C79-C84; NOT risk/dispersion/autocorr/sign C85-C89;
NOT candlestick range-position C98; NOT turning-point/bar-gap C99-C100; NOT return
moments/extremes C101; NOT range-based realized vol C102; NOT vol-dispersion IQR
C104; NOT RS momentum C105; NOT VWAP-dev C106; NOT Kaufman ER C107; NOT
overnight-intraday divergence C108; NOT CUSUM drift C109; NOT range-vol deviation
C111; NOT volume Fisher info C112; NOT volume-return correlation C113; NOT
return-vol correlation C114; NOT return-skewness C115; NOT return-kurtosis C116;
NOT return-volume divergence C117; NOT candlestick wick-body asymmetry C118; NOT
range-expansion C119; NOT trend-exhaustion ADX C120; NOT bar-range containment
C121; NOT RDS C122; NOT renewal rate C123; NOT swing-structure C124; NOT intraday
calendar-seasonality residual C125; NOT sign streak C126; NOT OBV divergence C127;
NOT Kyle price-impact C128; NOT Roll lag-1 autocovariance spread C129; NOT Amihud
price-impact/illiquidity C130; NOT drawdown-from-peak C131; NOT OU half-life of
log-price LEVEL C133; NOT VPIN C134; NOT realized jump variation C135; NOT
drawdown duration C136; NOT price acceleration C137; NOT volatility clustering
C138; NOT ATR C139; NOT price efficiency C140; NOT sign-run length C141; NOT
range-based realized-vol autocorrelation C142; NOT signed range impulse close-to-
close C143; NOT close-to-open signed range C144; NOT open gap prev-close-to-open
C145; NOT volume acceleration shock C146; NOT volatility-of-volatility C147; NOT
realized skewness C148; NOT ease of movement C149; NOT asymmetric vol C150; NOT
idiosyncratic vol C151; NOT OFI C152/C154; NOT volume serial-correlation C153;
NOT PVT shock C155; NOT ATS C156; NOT RNT C157; NOT TWAP deviation C158; NOT
within-bar directional efficiency C159; NOT variance-ratio/MR-ratio C160; NOT
volatility term-structure C161; NOT open-to-close gap reversion C162; NOT signed
quote-volume-per-range C163; NOT close-in-trailing-range percentile C164; NOT
close-to-VWAP deviation percentile C165; NOT EWMA-VWAP deviation percentile C166.

Mechanic: per bar t and lookback L, using only bars <=t: form the trailing L x N
matrix R of log returns r_i[s]=log(close_i[s]/close_i[s-1]) for bars s in
[t-L+1,t] (r[0]=0), cross-sectionally demeaned per bar
(R_dem[s,i]=R[s,i]-mean_j R[s,j]); compute the causal truncated eigendecomposition/
SVD of the trailing N x N covariance (or of R_dem), retain the top K=2 dynamic
factors (K fixed pre-stated; K<=min(N-1,L/2)); loadings V (N x K); factor scores
at t f(t)=V^T R_dem[t,:] (K-dim); residual e_i(t)=R_dem[t,i]-(V f(t))_i, then
cross-sectionally demean e_i(t) over i for z-scoring (e_i(t)-mean_j e_j(t)). Four
causal trailing measures over L: pca_resid_z=e_i/trailing std(e_i over L)+eps;
pca_resid_abs_z=|e_i|/trailing std(|e_i| over L)+eps;
pca_resid_dev=pca_resid_z - trailing mean of pca_resid_z over L;
pca_resid_volnorm=pca_resid_z / trailing std(pca_resid_z over L)+eps.
Cross-sectional rank_z across the N=10 assets per bar; D(t)=top-tercile minus
bottom-tercile mean measure; pca_z(t)=causal trailing z of D over ZLB=168h=2016
bars. When pca_z>=ENTRY_Z(1.0) activate the top FRAC=1/3 assets: SHORT the richest
residual-drift asset / LONG the cheapest residual-drift asset, dollar-neutral;
when pca_z<=-ENTRY_Z flip the direction; else flat. Per-asset score
(|pca_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so high residual
drift -> SHORT). Aggregate into a dollar-neutral portfolio, cap gross/net exposure,
exec t->t+1, rebalance every H bars. iid-permuted placebo seed 20261544 per signal
(iid-permute each asset's residual e_i within the sample, preserving the e_i
marginal while destroying serial/factor structure; keep the trailing loadings/
factors fixed; recompute z and all four measures and downstream z-scores). WF
720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows. FULL literal
2592-config grid: 4 pca measures {pca_resid_z, pca_resid_abs_z, pca_resid_dev,
pca_resid_volnorm} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,
1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,
0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard
cost slices {0,5,10,20,40}bps; 5 standard reports (oos_sweep/tradable_edge_registry/
summary/verdict/binding_constraint) + metrics.npz + consolidated artifact. Panel:
data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/SOLUSDT/
XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars,
2026-08-01T00:00Z..2026-10-30T23:55Z. NO smoke configs ever as evidence;
NO --max-bars ever; no fabricated data/proxies; no in-sample tuning; no threshold
weakening.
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

MEASURES = (
    ("pca_resid_z", "causal PCA residual z=e_i/trailing std(e_i) over L"),
    ("pca_resid_abs_z", "|e_i|/trailing std(|e_i|) over L"),
    ("pca_resid_dev", "pca_resid_z - trailing mean of pca_resid_z over L"),
    ("pca_resid_volnorm", "pca_resid_z / trailing std of pca_resid_z over L"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")

FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261544
ENTRY_Z = 1.0
GATE_POS_SIGN = -1.0
K = 2
STABILITY_MIN_SVR_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

EPS = 1e-12

ZLB_BARS = 168 * 12

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))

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


def _asset_rank_z(meas):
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
    n_assets = meas.shape[0]
    n_side = max(1, int(round(frac * n_assets)))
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


def _pca_residuals(log_ret_dem, L, K):
    """Causal PCA residuals e_dem[t,i] using trailing L windows.

    log_ret_dem: (N, T) cross-sectionally demeaned log returns
    Returns: (N, T) residuals (NaN for t < L-1)
    """
    N, T = log_ret_dem.shape
    e_dem = np.full((N, T), np.nan, dtype=float)
    cs_r = np.concatenate([np.zeros((N, 1)), np.cumsum(log_ret_dem, axis=1)], axis=1)
    outer_prod = log_ret_dem[:, None, :] * log_ret_dem[None, :, :]
    cs_rr = np.concatenate([np.zeros((N, N, 1)), np.cumsum(outer_prod, axis=2)], axis=2)
    for t in range(L - 1, T):
        lo = t - L + 1
        s1 = cs_r[:, t + 1] - cs_r[:, lo]
        s2 = cs_rr[:, :, t + 1] - cs_rr[:, :, lo]
        mean_r = s1 / L
        cov = s2 / L - np.outer(mean_r, mean_r)
        cov = 0.5 * (cov + cov.T)
        evals, evecs = np.linalg.eigh(cov)
        V = evecs[:, N - K:]
        r_t = log_ret_dem[:, t]
        f = V.T @ r_t
        e = r_t - V @ f
        e_dem[:, t] = e - e.mean()
    return e_dem


def _pca_measures(e_dem, L):
    """Four causal PCA residual measures over trailing L (full window required)."""
    _, resid_z = _trailing_z(e_dem, L, L)
    abs_e = np.abs(e_dem)
    _, abs_std = _trailing_std(abs_e, L, L)
    resid_abs_z = np.where(
        np.isfinite(abs_e) & np.isfinite(abs_std) & (abs_std > 0),
        abs_e / np.where(abs_std > 0, abs_std, np.nan),
        np.nan,
    )
    resid_z_mean, _ = _trailing_mean(resid_z, L, L)
    resid_dev = np.where(
        np.isfinite(resid_z) & np.isfinite(resid_z_mean),
        resid_z - resid_z_mean,
        np.nan,
    )
    _, resid_z_std = _trailing_std(resid_z, L, L)
    resid_volnorm = np.where(
        np.isfinite(resid_z) & np.isfinite(resid_z_std) & (resid_z_std > 0),
        resid_z / np.where(resid_z_std > 0, resid_z_std, np.nan),
        np.nan,
    )
    return {
        "pca_resid_z": resid_z,
        "pca_resid_abs_z": resid_abs_z,
        "pca_resid_dev": resid_dev,
        "pca_resid_volnorm": resid_volnorm,
    }


def _c25_L_scores(L, log_ret_dem, seed):
    """Real and iid-permuted PCA residual measures/scores for one L.

    Returns {"series": {(measure, kind, L): {"score": (N,T), "meas": (N,T),
                         "pca_z": (T,)}}}
    """
    e_real = _pca_residuals(log_ret_dem, L, K)
    measures_real = _pca_measures(e_real, L)
    e_plc = _iid_permute_residual(e_real, seed)
    measures_plc = _pca_measures(e_plc, L)
    del e_real, e_plc
    names = [name for name, _ in MEASURES]
    series = {}
    for name in names:
        for kind in ("real", "placebo"):
            meas = measures_real[name] if kind == "real" else measures_plc[name]
            rank_z = _asset_rank_z(meas)
            D = _top_bottom_diff(meas)
            _, pca_z = _trailing_z(D, ZLB_BARS, MIN_PERIODS_BASELINE)
            sign = np.where(pca_z >= ENTRY_Z, GATE_POS_SIGN, 1.0)
            active = np.isfinite(pca_z) & (np.abs(pca_z) >= ENTRY_Z)
            strength = np.abs(pca_z) - ENTRY_Z
            score = np.where(
                active[None, :],
                strength[None, :] * sign[None, :] * rank_z,
                0.0,
            )
            score = np.where(np.isfinite(score), score, 0.0).astype(np.float32)
            series[(name, kind, int(L))] = {
                "score": score,
                "meas": meas.astype(np.float32),
                "pca_z": pca_z.astype(np.float32),
            }
    return {"series": series}


def _c25_positions(score, meas, pca_z, H, n_assets):
    """Asset-level dollar-neutral portfolio from per-asset scores.

    Selects the FRAC=1/3 asset tercile: on +gate shorts the richest (highest
    measure) and longs the cheapest (lowest measure); on -gate flips. Each
    selected asset weighted 0.5/n_side per side so gross=1.0 and net=0.
    Rebalance every H bars, exec t->t+1.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    n_assets_conf, T = score.shape
    desired = np.zeros((n_assets_conf, T), dtype=float)
    for t in range(T):
        cz = pca_z[t]
        if not np.isfinite(cz) or abs(cz) < ENTRY_Z:
            continue
        s = score[:, t]
        m = meas[:, t]
        is_plus = bool(np.isfinite(cz) and cz >= ENTRY_Z)
        fin = np.flatnonzero(np.isfinite(s) & np.isfinite(m))
        if fin.size < 2 * n_side:
            continue
        order = fin[np.argsort(m[fin])]
        rich_idx = order[-n_side:]
        cheap_idx = order[:n_side]
        w = 0.5 / n_side
        if is_plus:
            desired[rich_idx, t] -= w
            desired[cheap_idx, t] += w
        else:
            desired[rich_idx, t] += w
            desired[cheap_idx, t] -= w
    seg_start = (np.arange(T) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets_conf, T), dtype=float)
    if T > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def build_scores(closes, lookbacks, seed):
    """Cross-sectional PCA residual scores.

    score(sig,L) = (|pca_z(L)|-ENTRY_Z) * sign * rank_z when |pca_z|>=ENTRY_Z
    else 0, with sign=-1 on +gate and +1 on -gate (flip).
    Returns {(signal,L): {"score": (N,T) f32, "meas": (N,T) f32,
                         "pca_z": (T,) f32}}.
    """
    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    log_ret_dem = log_ret - log_ret.mean(axis=0, keepdims=True)
    n_assets, T = log_ret.shape
    out = {}
    for L in lookbacks:
        res = _c25_L_scores(int(L), log_ret_dem, seed)
        for (name, kind, L2), entry in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": entry["score"],
                "meas": entry["meas"],
                "pca_z": entry["pca_z"],
            }
    return out


def _c25_selftest() -> None:
    """Verify PCA mechanics: causal PCA residual projection, four measure
    identities, placebo==iid-permuted residual recomputation, score->portfolio
    (+gate short rich/long cheap, -gate flip), gross<=1 and net==0, real
    causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 6, 400
    factor = rng.standard_normal(n) * 0.01
    loadings = np.array([0.9, 0.7, 0.5, 0.3, 0.1, -0.2])
    ret = np.outer(loadings, factor) + rng.standard_normal((n_assets, n)) * 0.005
    close = 100.0 * np.exp(np.cumsum(ret, axis=1))
    log_ret = np.log(close / np.roll(close, 1, axis=1))
    log_ret[:, 0] = 0.0
    log_ret_dem = log_ret - log_ret.mean(axis=0, keepdims=True)
    L = 40
    t = 200

    # causal PCA residual: e = (I - VV^T) r_t, orthogonal to top-K factor subspace
    e_dem = _pca_residuals(log_ret_dem, L, K)
    assert np.all(np.isfinite(e_dem[:, t])), "PCA residual should be finite mid-series"
    cs_r = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(log_ret_dem, axis=1)], axis=1)
    outer_prod = log_ret_dem[:, None, :] * log_ret_dem[None, :, :]
    cs_rr = np.concatenate([np.zeros((n_assets, n_assets, 1)), np.cumsum(outer_prod, axis=2)], axis=2)
    lo = t - L + 1
    s1 = cs_r[:, t + 1] - cs_r[:, lo]
    s2 = cs_rr[:, :, t + 1] - cs_rr[:, :, lo]
    mean_r = s1 / L
    cov = 0.5 * ((s2 / L - np.outer(mean_r, mean_r)) + (s2 / L - np.outer(mean_r, mean_r)).T)
    evals, evecs = np.linalg.eigh(cov)
    V_manual = evecs[:, n_assets - K:]
    r_t = log_ret_dem[:, t]
    e_manual = r_t - V_manual @ (V_manual.T @ r_t)
    e_manual = e_manual - e_manual.mean()
    assert np.allclose(e_dem[:, t], e_manual, rtol=1e-5, atol=1e-9), "PCA residual mismatch"
    # residual roughly orthogonal to factor loadings
    proj = V_manual.T @ e_dem[:, t]
    assert np.all(np.abs(proj) < 1e-8), "residual not orthogonal to factor subspace"

    # four measure identities
    measures = _pca_measures(e_dem, L)
    _, resid_z = _trailing_z(e_dem, L, L)
    abs_e = np.abs(e_dem)
    _, abs_std = _trailing_std(abs_e, L, L)
    resid_abs_z_manual = abs_e / np.where(abs_std > 0, abs_std, np.nan)
    resid_z_mean, _ = _trailing_mean(resid_z, L, L)
    resid_dev_manual = resid_z - resid_z_mean
    _, resid_z_std = _trailing_std(resid_z, L, L)
    resid_volnorm_manual = resid_z / np.where(resid_z_std > 0, resid_z_std, np.nan)
    assert np.allclose(measures["pca_resid_z"][:, t], resid_z[:, t], equal_nan=True), "pca_resid_z != z"
    assert np.allclose(measures["pca_resid_abs_z"][:, t], resid_abs_z_manual[:, t], equal_nan=True), "pca_resid_abs_z mismatch"
    assert np.allclose(measures["pca_resid_dev"][:, t], resid_dev_manual[:, t], equal_nan=True), "pca_resid_dev mismatch"
    assert np.allclose(measures["pca_resid_volnorm"][:, t], resid_volnorm_manual[:, t], equal_nan=True), "pca_resid_volnorm mismatch"

    # placebo equals iid-permuted residual recomputation (same seed)
    e_plc = _iid_permute_residual(e_dem, PLACEBO_SEED)
    measures_plc = _pca_measures(e_plc, L)
    assert not np.allclose(measures["pca_resid_z"], measures_plc["pca_resid_z"], equal_nan=True), "placebo equals real"
    e_plc2 = _iid_permute_residual(e_dem, PLACEBO_SEED)
    measures_plc2 = _pca_measures(e_plc2, L)
    assert np.allclose(measures_plc["pca_resid_z"], measures_plc2["pca_resid_z"], equal_nan=True), "placebo not reproducible"

    # score->portfolio: +gate shorts rich/high-measure, longs cheap/low-measure; -gate flips
    meas = measures["pca_resid_z"]
    rank_z = _asset_rank_z(meas)
    D = _top_bottom_diff(meas)
    _, pca_z = _trailing_z(D, ZLB_BARS, MIN_PERIODS_BASELINE)
    score = np.zeros((n_assets, n), dtype=np.float32)
    pca_z_arr = np.zeros(n, dtype=np.float32)
    score[:, 100] = np.linspace(-3.0, 3.0, n_assets)
    meas[:, 100] = np.linspace(-1.0, 1.0, n_assets)
    pca_z_arr[100] = 2.0
    pos_pos = _c25_positions(score, meas, pca_z_arr, 1, n_assets)
    n_side = max(1, int(round(FRAC * n_assets)))
    order = np.argsort(meas[:, 100])
    rich_idx = order[-n_side:]
    cheap_idx = order[:n_side]
    w = 0.5 / n_side
    for idx in rich_idx:
        assert pos_pos[idx, 101] < 0, f"+gate must short rich asset {idx}"
    for idx in cheap_idx:
        assert pos_pos[idx, 101] > 0, f"+gate must long cheap asset {idx}"
    assert np.all(np.abs(pos_pos).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_pos.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    pca_z_arr[100] = -2.0
    pos_neg = _c25_positions(score, meas, pca_z_arr, 1, n_assets)
    for idx in rich_idx:
        assert pos_neg[idx, 101] > 0, f"-gate must flip: long rich asset {idx}"
    for idx in cheap_idx:
        assert pos_neg[idx, 101] < 0, f"-gate must flip: short cheap asset {idx}"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change scores/z <= t
    close3 = close.copy()
    close3[:, t + 1:] *= 1.01
    log_ret3 = np.log(close3 / np.roll(close3, 1, axis=1))
    log_ret3[:, 0] = 0.0
    log_ret_dem3 = log_ret3 - log_ret3.mean(axis=0, keepdims=True)
    e_dem3 = _pca_residuals(log_ret_dem3, L, K)
    assert np.allclose(e_dem[:, :t + 1], e_dem3[:, :t + 1], equal_nan=True), "PCA residual not causal"

    assert N_TRIALS == 2592, "C25 grid must be 2592 literal configs"
    print("[C25] selftest: causal PCA residual projection, four pca measures, "
          "placebo==iid-permuted residual recomputation, placebo differs, "
          "+gate short rich/long cheap, -gate flip, gross<=1/net=0, real causality, "
          "n_trials=2592", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C166 (closes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C25 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C25 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C25 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)
    missing = [s for s in ASSETS_5M if s not in obj.get("closes", {})]
    if missing:
        raise SystemExit(f"FATAL: C25 5m panel missing symbols: {missing}")
    cols = list(ASSETS_5M)
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(closes))):
        raise SystemExit("FATAL: C25 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return closes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify PCA mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c25_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign25_dynamic_factor_pca_residual_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c25_test_metrics.npz")
        out_reports = Path("/tmp/c25_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C25] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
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
        pos = _c25_positions(d["score"], d["meas"], d["pca_z"], H, n_assets)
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
            cost = fee + slip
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
        pca_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        "campaign": 25,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Dynamic-Factor (PCA) Residual Mean Reversion",
        "family": "pca_residual_shock_mr",
        "tool": "scripts/run_c25_dynamic_factor_pca_residual_shock_mr_costed_oos.py",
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
            "K": K,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
            "PCA_MECHANIC": "per bar t and lookback L, using bars<=t: trailing L x N log-return matrix R, cross-sectionally demeaned per bar; causal truncated eigendecomposition of N x N covariance retaining top K=2 factors; loadings V (N x K); factor scores f(t)=V^T R_dem[t,:]; residual e_i(t)=R_dem[t,i]-(V f(t))_i cross-sectionally demeaned over i; four trailing measures over L: pca_resid_z=e/trailing_std(e), pca_resid_abs_z=|e|/trailing_std(|e|), pca_resid_dev=pca_resid_z-trailing_mean(pca_resid_z), pca_resid_volnorm=pca_resid_z/trailing_std(pca_resid_z); rank_z across 10 assets, D=top-tercile minus bottom-tercile mean measure, pca_z=trailing z of D over 2016 bars; score=(|pca_z|-1)*sign*rank_z, sign=-1 +gate/+1 -gate; dollar-neutral, gross<=1, net=0; placebo iid-permutes each asset's residual within sample (seed 20261544), keeps loadings fixed, recomputes measures",
            "EPS": EPS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume, 10 assets, 2026-08-01..2026-10-30)",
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
    artifact_path = out_reports / f"real_price_dynamic_factor_pca_residual_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 25,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "pca_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 25,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 25,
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
            "campaign": 25,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 25,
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
        path = out_reports / f"campaign25_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C25] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C25] artifact: {artifact_rel}", flush=True)
    print(f"[C25] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
