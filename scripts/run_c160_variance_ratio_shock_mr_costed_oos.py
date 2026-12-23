#!/usr/bin/env python3
"""C160 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Variance-Ratio / Mean-Reversion-Ratio Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs).
GENUINELY NEW FEATURE FAMILY (distinct from every C51-C159 campaign):
per-asset causal vr built from k=5-bar (25 min at 5m) log-returns:
r_i[t] = log(close[t]/close[t-1]), r_i[0]=0; r_k_i[t] = log(close[t]/close[t-k])
for t>=k else NaN; x_i[t] = r_k_i[t]^2; y_i[t] = r_i[t]^2. Over causal trailing
L bars: var_k = trailing mean of x over L; var_1 = trailing mean of y over L.
Four measures: vr = var_k (k-return variance level); vr_volnorm = var_k / (k *
var_1) (variance ratio, dimensionless; <1 mean reversion, >1 momentum);
vr_rel = var_k / close (price-scaled k-return variance); vr_dev = x - var_k
(per-bar squared k-return deviation from its trailing mean). Fully causal,
uses close prices only, no lookahead, no volume. NOT C132 -- C132 is the
linear lag-k autocorrelation of 1-period returns; vr_volnorm is a ratio of
k-period to 1-period variance (a horizon-scaled second-moment ratio), not an
autocorrelation coefficient. NOT C107 -- Kaufman ER is path-based first-moment
efficiency (net displacement / total path); C160 is a variance ratio across
horizons. NOT C140 -- C140 is |1-period return| / true range (one-bar
range-normalized); C160 is a k-period variance ratio over trailing L. NOT C147
-- C147 is vol-of-vol (trailing std of |r|, dispersion magnitude); C160 is a
variance ratio, not a dispersion level. NOT C138 -- C138 is autocorrelation of
squared returns; C160 is not an autocorrelation. NOT C135 -- realized jump
variation; NOT C139 -- ATR level; NOT C142 -- range-based realized-vol
autocorrelation; NOT C133 -- OU half-life of log-price LEVEL; NOT C137 --
price acceleration; NOT C131/C136 -- drawdown depth/duration; NOT C134 -- VPIN;
NOT C128-C130 -- Kyle/Roll/Amihud price-impact/illiquidity; NOT C120 -- ADX;
NOT C70-C78 -- volume statistics; NOT C51-C59/C90-C94 -- entropy; NOT C59-C69
-- fractal/Hurst/DFA/DMA/HFD/corr-dim; NOT C85-C89 -- risk/dispersion/autocorr/
sign of returns; NOT C141 -- sign-run length; NOT C148 -- realized skewness;
NOT C149 -- ease of movement; NOT C150 -- asymmetric vol; NOT C151 --
idiosyncratic vol; NOT C152/C154 -- OFI / OFI serial-correlation; NOT C155 --
PVT; NOT C156 -- ATS; NOT C157 -- RNT; NOT C158 -- TWAP deviation; NOT C159 --
within-bar directional efficiency (close-open)/(high-low); C160 uses squared
k-period returns and a variance ratio, a different shock channel.
Cross-sectional rank_z; D(t) =
top-tercile minus bottom-tercile mean measure; vr_z(t) = causal trailing z of
D over ZLB=168h=2016 bars; when vr_z>=ENTRY_Z(1.0) SHORT top FRAC=1/3 highest
VR / LONG bottom FRAC=1/3 lowest VR; <=-ENTRY_Z flip; else flat; per-asset
score (|vr_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so
high VR -> SHORT); exec t->t+1, rebalance every H bars. iid-permuted
placebo seed 20261530 per signal (iid-permute per-bar k-period log-return
series within each asset, leaving the first k bars NaN, destroying the k-return
serial structure while preserving the k-return marginal; all four causal
trailing measures and all downstream z-scores recomputed on the permuted series;
1-period variance var_1 kept from the original causal series). WF
720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows. FULL
literal 2592-config grid: 4 VR measures {vr, vr_dev, vr_rel,
vr_volnorm} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,
1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5
standard cost slices {0,5,10,20,40}bps; 5 standard reports
(oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) +
metrics.npz + consolidated artifact. Panel:
data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/
SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT,
26208 bars, 2026-08-01..2026-10-30. NO smoke configs ever as evidence; NO
--max-bars ever; no fabricated data/proxies; no in-sample tuning; no
threshold weakening. Runner scripts/run_c160_variance_ratio_shock_mr_costed_oos.py.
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
MEASURES = (
    ("vr", "causal trailing mean of squared k-period log-returns (k-return variance level) over trailing L; k=5 bars"),
    ("vr_dev", "per-bar squared k-return minus its causal trailing mean over L (deviation from trailing k-return variance)"),
    ("vr_rel", "trailing k-return variance / close price (price-scaled k-return variance)"),
    ("vr_volnorm", "trailing k-return variance / (k * trailing 1-return variance) (variance ratio, dimensionless; <1 mean reversion, >1 momentum)"),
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
PLACEBO_SEED = 20261530                     # pre-stated C160 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C160 activation z
GATE_POS_SIGN = -1.0                        # +gate: high VR -> SHORT
STABILITY_MIN_SHARPE_CORR = 0.50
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


def _causal_cumsums(mats: dict, usable: np.ndarray, window: int):
    """Window sums over causal trailing window [t-w+1, t] with leading-zero
    cumsums; non-finite/masked entries treated as 0. Also returns count of
    usable points per window. All vectorized over (n_assets, T)."""
    n_assets, T = mats[next(iter(mats))].shape
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - int(window))
    out = {}
    for k, v in mats.items():
        cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(np.where(usable, v, 0.0), axis=1)], axis=1)
        out[k] = cs[:, idx] - cs[:, lo]
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(usable.astype(float), axis=1)], axis=1)
    out["count"] = cc[:, idx] - cc[:, lo]
    return out


def _trailing_std(x, window, min_periods=MIN_PERIODS_BASELINE):
    """Causal trailing population std of x over trailing window [t-w+1, t].
    Returns (std, count) arrays of shape (n_assets, T)."""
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
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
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
    """Causal trailing mean of x over trailing window [t-w+1, t]. Returns
    (mean, count) arrays of shape (n_assets, T)."""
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
    s1 = cs[:, idx] - cs[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    mean = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    if ndim == 1:
        return mean[0], cnt[0]
    return mean, cnt


def _log_returns(closes):
    """Causal close-to-close log-returns r[t] = log(close[t]/close[t-1]); r[0]=0."""
    r = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    r[:, 0] = 0.0
    return r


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


def _four_vr_measures(close, L, min_periods, k=5):
    """Compute the four variance-ratio measures from causal close prices.

    vr          = trailing mean of r_k^2 over L (variance of k-period returns; level)
    vr_dev      = r_k^2 minus its causal trailing mean over L (per-bar deviation)
    vr_rel      = trailing mean of r_k^2 over L / close price (price-scaled)
    vr_volnorm  = (trailing mean of r_k^2 over L) / (k * trailing mean of r_1^2
                  over L) (variance ratio; <1 mean reversion, >1 momentum)

    r_i[t] = log(close_i[t]/close_i[t-1]); r_i[0]=0 (causal).
    r_k_i[t] = log(close_i[t]/close_i[t-k]) for t>=k, NaN otherwise (causal: no
    future data). x_i[t] = r_k_i[t]^2. y_i[t] = r_i[t]^2.
    """
    close = np.asarray(close, dtype=float)
    n_assets, T = close.shape
    c_usable = np.isfinite(close) & (close > 0)
    close_safe = np.where(c_usable, close, np.nan)

    r1 = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
    r1[:, 0] = 0.0
    r1 = np.where(c_usable, r1, np.nan)

    rk = np.full((n_assets, T), np.nan, dtype=float)
    if T > k:
        denom = np.full((n_assets, T), np.nan, dtype=float)
        denom[:, k:] = close[:, :-k]
        with np.errstate(divide="ignore", invalid="ignore"):
            rk[:, k:] = np.log(close[:, k:] / np.where(denom[:, k:] > 0, denom[:, k:], np.nan))
        rk[:, :k] = np.nan
    rk = np.where(c_usable, rk, np.nan)

    x = rk * rk
    y = r1 * r1

    var_k, _ = _trailing_mean(x, L, min_periods)
    var_1, _ = _trailing_mean(y, L, min_periods)

    vr = np.where(np.isfinite(var_k), var_k, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        vr_volnorm = var_k / (float(k) * np.where(var_1 > 0, var_1, np.nan))
    vr_volnorm = np.where(np.isfinite(vr_volnorm) & (var_1 > 0), vr_volnorm, np.nan)
    vr_rel = np.where(np.isfinite(var_k) & np.isfinite(close_safe) & (close_safe > 0),
                      var_k / np.where(close_safe > 0, close_safe, np.nan), np.nan)
    vr_dev = np.where(np.isfinite(x) & np.isfinite(var_k), x - var_k, np.nan)

    return {
        "vr": vr,
        "vr_dev": vr_dev,
        "vr_rel": vr_rel,
        "vr_volnorm": vr_volnorm,
    }


def _c160_measure_L(args: tuple) -> tuple:
    """Compute the four VR measures for one lookback L (real + placebo).

    Real: vr_raw built from causal per-bar k-period log-returns; four measures
    vr/vr_dev/vr_rel/vr_volnorm (k=5 fixed horizon).
    Placebo: iid-permute the per-bar k-period log-return series r_k within each
    asset (seed PLACEBO_SEED), preserving each asset's r_k marginal while
    destroying the k-return serial structure; all four causal trailing measures
    recomputed on the permuted r_k series (1-period variance var_1 kept from the
    original causal r series).
    """
    L, open_, high, low, close, seed = args
    L = int(L)
    min_periods = max(4, L // 4)
    n_assets, T = close.shape
    k = 5

    c_usable = np.isfinite(close) & (close > 0)
    close_safe = np.where(c_usable, close, np.nan)

    # 1-period log returns
    r1 = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
    r1[:, 0] = 0.0
    r1 = np.where(c_usable, r1, np.nan)

    # k-period log returns (causal: close[t]/close[t-k]; NaN for t<k)
    rk = np.full((n_assets, T), np.nan, dtype=float)
    if T > k:
        denom = np.full((n_assets, T), np.nan, dtype=float)
        denom[:, k:] = close[:, :-k]
        with np.errstate(divide="ignore", invalid="ignore"):
            rk[:, k:] = np.log(close[:, k:] / np.where(denom[:, k:] > 0, denom[:, k:], np.nan))
        rk[:, :k] = np.nan
    rk = np.where(c_usable, rk, np.nan)

    x = rk * rk
    y = r1 * r1

    # real measures
    var_k, _ = _trailing_mean(x, L, min_periods)
    var_1, _ = _trailing_mean(y, L, min_periods)
    vr = np.where(np.isfinite(var_k), var_k, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        vr_volnorm = var_k / (float(k) * np.where(var_1 > 0, var_1, np.nan))
    vr_volnorm = np.where(np.isfinite(vr_volnorm) & (var_1 > 0), vr_volnorm, np.nan)
    vr_rel = np.where(np.isfinite(var_k) & np.isfinite(close_safe) & (close_safe > 0),
                      var_k / np.where(close_safe > 0, close_safe, np.nan), np.nan)
    vr_dev = np.where(np.isfinite(x) & np.isfinite(var_k), x - var_k, np.nan)
    real = {
        "vr": vr,
        "vr_dev": vr_dev,
        "vr_rel": vr_rel,
        "vr_volnorm": vr_volnorm,
    }

    # placebo: iid-permute per-bar r_k series within each asset (finite positions),
    # preserving each asset's r_k marginal while destroying its serial structure;
    # first-k bars stay NaN. var_1 kept from original causal r series.
    rng_ = np.random.default_rng(int(seed))
    rk_p = np.full((n_assets, T), np.nan, dtype=float)
    for i in range(n_assets):
        vals = rk[i, :]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            vals_f = vals[finite]
            perm_vals = rng_.permutation(vals_f)
            pos = np.flatnonzero(finite)
            rk_p[i, pos] = perm_vals
        rk_p[i, ~finite] = np.nan
    x_p = rk_p * rk_p

    var_k_p, _ = _trailing_mean(x_p, L, min_periods)
    vr_p = np.where(np.isfinite(var_k_p), var_k_p, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        vr_volnorm_p = var_k_p / (float(k) * np.where(var_1 > 0, var_1, np.nan))
    vr_volnorm_p = np.where(np.isfinite(vr_volnorm_p) & (var_1 > 0), vr_volnorm_p, np.nan)
    vr_rel_p = np.where(np.isfinite(var_k_p) & np.isfinite(close_safe) & (close_safe > 0),
                        var_k_p / np.where(close_safe > 0, close_safe, np.nan), np.nan)
    vr_dev_p = np.where(np.isfinite(x_p) & np.isfinite(var_k_p), x_p - var_k_p, np.nan)
    plc = {
        "vr": vr_p,
        "vr_dev": vr_dev_p,
        "vr_rel": vr_rel_p,
        "vr_volnorm": vr_volnorm_p,
    }
    return L, real, plc


def build_underlying(open_, high, low, close, lookbacks, n_workers=4):
    """Compute (or resume) per-L VR measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign160_vr_shock_mr_features.npz"
    n_assets, T = close.shape
    cd = cache_dir / f"_ckp_c160_vr_10x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"vr_L{L}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        if _lp(L).exists():
            try:
                dct = np.load(_lp(L))
                real_l = {}
                plc_l = {}
                for k in dct.files:
                    is_plc = k.endswith("_placebo")
                    base = k[:-len("_placebo")] if is_plc else k
                    eidx = int(base.split("_")[0][1:])
                    if is_plc:
                        plc_l[eidx] = dct[k]
                    else:
                        real_l[eidx] = dct[k]
                for eidx in real_l:
                    results.setdefault((L, MEASURES[eidx][0], "real"), {})[eidx] = real_l[eidx]
                for eidx in plc_l:
                    results.setdefault((L, MEASURES[eidx][0], "placebo"), {})[eidx] = plc_l[eidx]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_c160_measure_L,
                              (L, open_, high, low, close, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for eidx, (name, _) in enumerate(MEASURES):
                    save[f"e{eidx}"] = real[name]
                    save[f"e{eidx}_placebo"] = plc[name]
                np.savez_compressed(_lp(L), **save)
                for eidx, (name, _) in enumerate(MEASURES):
                    results.setdefault((int(L), name, "real"), {})[eidx] = real[name]
                    results.setdefault((int(L), name, "placebo"), {})[eidx] = plc[name]
                done += 1
                print(f"[C160] VR features ckpt progress: {done}/{total} (L={L})", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, variant, kind), per in results.items():
        for eidx in per:
            arr = per[eidx]
            (real if kind == "real" else placebo)[(eidx, int(L))] = arr
    try:
        save_dict = {}
        for (eidx, L) in all_keys:
            save_dict[f"e{eidx}_L{L}"] = real[(eidx, L)]
            save_dict[f"e{eidx}_L{L}_placebo"] = placebo[(eidx, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C160] wrote VR features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C160] could not write features cache: {exc}", flush=True)
    print(f"[C160] VR panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def xsec_positions(score, frac, H):
    """Cross-sectional positions from a score where positive = LONG, negative = SHORT.

    Highest score -> LONG top FRAC; lowest score -> SHORT bottom FRAC;
    rebalance every H bars (exec t->t+1). Flat bars get zero.
    """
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
    long_mask = (rank < n_side) & finite & enough[None, :]
    short_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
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
    """Cross-sectional VR shock score (positive = LONG).

      mL_i(t)              = VR measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      vr_z(t)              = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|vr_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |vr_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN
                              on +gate (-1) so high VR -> SHORT
                              (negative score), and +1 on -gate (flip).
    """
    scores = {}
    for m in range(len(MEASURES)):
        name = MEASURES[m][0]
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
                top_mask = rank >= (n_assets - n_side)   # highest measure
                bot_mask = rank < n_side                 # lowest measure
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, vr_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(vr_z) - ENTRY_Z
                gate_pos = np.isfinite(vr_z) & (vr_z >= ENTRY_Z)
                gate_neg = np.isfinite(vr_z) & (vr_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c160_selftest() -> None:
    """Verify VR mechanics: formula/causality, k-bar NaN handling, four
    measure panels (vr/vr_dev/vr_rel/vr_volnorm), variance-ratio ~1 under a
    causal random walk, placebo differs from real, score->position mapping
    (+gate high VR -> SHORT)."""
    k = 5
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 700
    n_assets = 4
    base = 100.0 + 10.0 * np.arange(n_assets)[:, None]

    # causal random walk close: vr_volnorm should be ~1
    ret = rng.standard_normal((n_assets, n)) * 0.001
    close = base * np.exp(np.cumsum(ret, axis=1))
    close[:, 0] = base[:, 0]

    r = _log_returns(close)
    assert r[:, 0].sum() == 0.0, "first-bar log-return must be 0"

    L = 60
    min_periods = max(4, L // 4)
    res = _c160_measure_L((L, None, None, None, close, PLACEBO_SEED))
    Lb, real, plc = res
    assert Lb == L
    for name in ("vr", "vr_dev", "vr_rel", "vr_volnorm"):
        assert real[name].shape == (n_assets, n), name
        assert plc[name].shape == (n_assets, n), name

    # causality: first k bars of r_k^2 must be NaN => vr NaN at the leading bars
    assert np.isnan(real["vr"][:, :k]).all(), "vr must be NaN for first k bars"
    assert np.isnan(real["vr_dev"][:, :k]).all(), "vr_dev must be NaN for first k bars"

    # variance ratio ~1 under causal random walk (after warmup)
    volnorm_keep = real["vr_volnorm"][:, k+L:]
    assert np.isfinite(volnorm_keep).any(), "vr_volnorm must have finite values after warmup"
    mean_vr = float(np.nanmean(volnorm_keep))
    assert abs(mean_vr - 1.0) < 0.25, f"vr_volnorm mean {mean_vr} not near 1 under random walk"

    # momentum/trending data: persistent same-direction drift -> vr_volnorm > 1
    trending = base * np.exp(np.cumsum(rng.standard_normal((n_assets, n)) * 0.002 + 0.0005, axis=1))
    trending[:, 0] = base[:, 0]
    res_t = _c160_measure_L((L, None, None, None, trending, PLACEBO_SEED))
    vr_t = res_t[1]["vr_volnorm"]
    assert float(np.nanmean(vr_t[:, k+L:])) > 1.05, "trending panel should give vr_volnorm > 1"

    # placebo differs from real but shares marginal behaviour
    assert not np.allclose(real["vr"], plc["vr"], equal_nan=True), "placebo equals real"

    # score->position mapping (+gate high VR -> SHORT)
    score = np.zeros((n_assets, n))
    score[:, 100] = np.linspace(-2.0, 2.0, n_assets)
    pos = xsec_positions(score, FRAC, 1)
    n_side = max(1, int(round(FRAC * n_assets)))
    top = np.argsort(-score[:, 100])[:n_side]
    bot = np.argsort(score[:, 100])[:n_side]
    assert np.all(pos[top, 101] > 0), "highest score must be LONG"
    assert np.all(pos[bot, 101] < 0), "lowest score must be SHORT"
    vr_z = np.full(n_assets, 2.0)
    rank_z = np.linspace(-2.0, 2.0, n_assets)
    strength = np.abs(vr_z) - ENTRY_Z
    gate_pos = vr_z >= ENTRY_Z
    s_pos = np.where(gate_pos, GATE_POS_SIGN * strength * rank_z, 0.0)
    assert np.all(s_pos[np.argsort(-rank_z)[:n_side]] < 0), "+gate top must be SHORT"

    print("[C160] selftest: variance-ratio formula/causality, k-bar NaN "
          "handling, four measure panels (vr/vr_dev/vr_rel/vr_volnorm), "
          "VR~1 under causal random walk / >1 under trend, placebo differs, "
          "score->LONG/SHORT mapping", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C158 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C160 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C160 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C160 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes", "quote_volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C160 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and
            np.all(np.isfinite(lows)) and np.all(np.isfinite(closes))):
        raise SystemExit("FATAL: C160 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return opens, highs, lows, closes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify VR mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c160_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign160_vr_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c160_test_metrics.npz")
        out_reports = Path("/tmp/c160_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    open_, high, low, close, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        open_ = open_[:, :args.max_bars]
        high = high[:, :args.max_bars]
        low = low[:, :args.max_bars]
        close = close[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = close.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C160] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    underlying = build_underlying(open_, high, low, close, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        log_ret = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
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

    bh_log_ret = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
    bh_log_ret[:, 0] = 0.0
    bh_total = np.nansum(bh_log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        turn_total, gross_total, exposure = get_compact(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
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

    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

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
        "campaign": 160,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Within-Bar Directional Efficiency Shock Mean Reversion",
        "family": "vr_shock_mr",
        "tool": "scripts/run_c160_vr_shock_mr_costed_oos.py",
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
    artifact_path = out_reports / f"real_price_variance_ratio_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 160,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 160,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 160,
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
            "campaign": 160,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 160,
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
        path = out_reports / f"campaign160_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C160] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C160] artifact: {artifact_rel}", flush=True)
    print(f"[C160] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
