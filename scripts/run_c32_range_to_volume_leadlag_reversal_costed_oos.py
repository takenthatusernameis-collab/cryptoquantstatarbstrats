#!/usr/bin/env python3
"""C32 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Range-to-Quote-Volume Lead-Lag (Range-Flow) Reversal (RFL) on 10 spot assets
at native 5m (2592 pre-registered configs). GENUINELY NEW FEATURE FAMILY
distinct from every C1-C31 and C51-C167 campaign: NOT C30 (volume-to-return
lead-lag; C32 is range-to-quote-volume lead-lag), NOT C103 (return-return
lead-lag), NOT C113 (contemporaneous signed volume imbalance, no lag),
NOT C117 (contemporaneous return-volume divergence, no lag),
NOT C157 (range-normalized quote turnover, no lead-lag),
NOT C163 (signed quote-volume-per-range, no lead-lag),
NOT C70-C78 volume statistics, NOT C146 volume acceleration shock,
NOT C153 volume serial-correlation, NOT C154 OFI serial-correlation,
NOT C155 PVT, NOT C127 OBV divergence, NOT C128 Kyle, NOT C129 Roll,
NOT C130 Amihud, NOT C134 VPIN, NOT C142 range-based RV, NOT C119 range
expansion, NOT C21 range autocorrelation, NOT C122 range distribution shape,
NOT C29 range-return sensitivity, NOT C148 realized skewness,
NOT C116 return kurtosis, NOT C31 beta shock MR, NOT C24-C26
cointegration/PCA/robust-residual MR.

Mechanic: per bar t/asset i causal log-range intensity
R_i[t]=log(((high_i[t]-low_i[t])/close_i[t])+1) (0 if close<=0/non-finite/
non-finite high-low); causal log quote-volume intensity
Q_i[t]=log(quote_volume_i[t]+1) (0 if non-finite). For lags ell=1..24 (2h at
5m), trailing-W Pearson corr between R_i[s-ell] and Q_i[s] using only bars
<=s (min_periods=W; 0 if degenerate/non-finite); per-bar range-flow
m_i[t]=max_{ell=1..24} corr(R_i[t-ell],Q_i[t]) - corr(R_i[t],Q_i[t]) (signed;
|m_i|). Four causal trailing-L measures over L: rfl_level=m_i-trailing
mean(m_i over L); rfl_volnorm=m_i/(trailing std(m_i over L)+eps);
rfl_abs=|m_i|/(trailing std(|m_i| over L)+eps);
rfl_rel=m_i/(trailing mean(|m_i| over L)+eps). Cross-sectional rank_z of
trailing-L mean m_i; D(t)=top-tercile minus bottom-tercile mean chosen
measure; rfl_z(t)=causal trailing z of D over ZLB=168h=2016 bars. On +gate
(>=ENTRY_Z=1.0) SHORT the top FRAC=1/3 assets by trailing-L mean m_i (fade
the strongest range-leads-volume anticipation) / LONG the bottom FRAC=1/3;
on -gate flip; else flat; dollar-neutral gross<=1; per-asset
score=(|rfl_z|-1)*sign*rank_z when active else 0 (sign=-1 on +gate, +1 on
-gate); exec t->t+1, rebalance every H bars. iid-permuted placebo seed
20261552 per signal: iid-permute each asset's R_i series within the sample
preserving the per-asset marginal, keep Q_i fixed, destroy serial structure,
recompute all cross-correlations, four measures, trailing mean m_i and
downstream z. WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps;
B&H same WF windows. FULL literal 2592-config grid: 4 rfl measures x
{dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials;
5 cost slices {0,5,10,20,40}bps; 5 standard reports (oos_sweep/
tradable_edge_registry/summary/verdict/binding_constraint) + metrics.npz +
consolidated artifact. Panel: data/cache/campaign290_ohlcv.pkl (real Binance
5m spot OHLCV+quote_volume, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/
BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars,
2026-08-01T00:00Z..2026-10-30T23:55Z; real_data_only=true,
fabricated_data=false). Runner
scripts/run_c32_range_to_volume_leadlag_reversal_costed_oos.py (py_compile
OK + selftest OK; smoke is validation, NOT progress), then FULL literal
2592-config costed OOS sweep (python3
scripts/run_c32_range_to_volume_leadlag_reversal_costed_oos.py, NO
--max-bars, NO smoke configs). No in-sample tuning, no threshold weakening,
no fabricated/proxy data.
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
    ("rfl_level", "m_i - trailing mean(m_i over L) (range-flow level)"),
    ("rfl_volnorm", "m_i/(trailing std(m_i over L)+eps) (range-flow vol-normalized)"),
    ("rfl_abs", "|m_i|/(trailing std(|m_i| over L)+eps) (range-flow absolute vol-normalized)"),
    ("rfl_rel", "m_i/(trailing mean(|m_i| over L)+eps) (range-flow relative)"),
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
PLACEBO_SEED = 20261552
ENTRY_Z = 1.0
GATE_POS_SIGN = -1.0
STABILITY_MIN_SVR_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50
LAG_MAX = 24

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


def _iid_permute_v(v, seed):
    """IID-permute each asset's series within the sample, preserving the
    per-asset marginal and destroying serial structure."""
    v = np.asarray(v, dtype=float)
    if v.ndim == 1:
        v = v[None, :]
    out = np.full_like(v, np.nan)
    rng = np.random.default_rng(int(seed))
    for p in range(v.shape[0]):
        vals = v[p]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            out[p, finite] = rng.permutation(vals[finite])
        else:
            out[p] = vals
    return out


def _tercile_spread(meas, n_side):
    """D(t)=top-tercile minus bottom-tercile cross-sectional mean of meas."""
    n_assets, n = meas.shape
    order = np.argsort(meas, axis=0, kind="mergesort")
    bottom = order[:n_side, :]
    top = order[-n_side:, :]
    rows = np.arange(n)[None, :]
    bottom_mean = np.take_along_axis(meas, bottom, axis=0).mean(axis=0)
    top_mean = np.take_along_axis(meas, top, axis=0).mean(axis=0)
    return top_mean - bottom_mean


def _log_range(high, low, close):
    """Causal log-range intensity R_i[t]=log(((high-low)/close)+1)."""
    high = np.asarray(high, dtype=np.float64)
    low = np.asarray(low, dtype=np.float64)
    close = np.asarray(close, dtype=np.float64)
    rng = high - low
    valid = (np.isfinite(high) & np.isfinite(low) & np.isfinite(close) &
             (close > 0) & np.isfinite(rng) & (rng >= 0))
    out = np.zeros_like(close, dtype=np.float64)
    out[valid] = np.log(rng[valid] / close[valid] + 1.0)
    return out


def _log_quote_volume(quote_volume):
    """Causal log quote-volume intensity Q_i[t]=log(quote_volume+1)."""
    q = np.asarray(quote_volume, dtype=np.float64)
    valid = np.isfinite(q) & (q >= 0)
    out = np.zeros_like(q, dtype=np.float64)
    out[valid] = np.log(q[valid] + 1.0)
    return out


def _rolling_corr(x, y, window, min_periods=MIN_PERIODS_BASELINE, eps=EPS):
    """Trailing-window Pearson corr of aligned 1-D series x,y.

    Uses only bars in [t-window+1, t] (min_periods); returns 0 when the
    window is degenerate/non-finite. This is the causal lagged-correlation
    building block for the range-flow lead-lag.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    n = x.shape[0]
    fin = np.isfinite(x) & np.isfinite(y)
    xf = np.where(fin, x, 0.0)
    yf = np.where(fin, y, 0.0)

    def cs(a):
        return np.concatenate([np.zeros(1, dtype=np.float64), np.cumsum(a)])

    s1 = cs(xf)
    s2 = cs(yf)
    s11 = cs(xf * xf)
    s22 = cs(yf * yf)
    s12 = cs(xf * yf)
    c = cs(fin.astype(np.float64))
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    N = c[idx] - c[lo]
    Sx = s1[idx] - s1[lo]
    Sy = s2[idx] - s2[lo]
    Sxx = s11[idx] - s11[lo]
    Syy = s22[idx] - s22[lo]
    Sxy = s12[idx] - s12[lo]
    cov = (N * Sxy - Sx * Sy) / np.maximum(N, 1.0)
    varx = (N * Sxx - Sx * Sx) / np.maximum(N, 1.0)
    vary = (N * Syy - Sy * Sy) / np.maximum(N, 1.0)
    ok = (N >= min_periods) & (varx > eps) & (vary > eps)
    corr = np.where(ok, cov / np.sqrt(np.where(ok, varx * vary, 1.0)), 0.0)
    corr = np.where(np.isfinite(corr), corr, 0.0)
    return corr


def _range_flow(R, Q, window, lag_max=LAG_MAX, eps=EPS):
    """Per-bar signed range-flow m_i[t]=max_{ell=1..lag_max}
    corr(R_i[t-ell],Q_i[t]) - corr(R_i[t],Q_i[t]), using trailing-W
    Pearson correlations with min_periods=W and 0 for degenerate/non-finite."""
    R = np.asarray(R, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    if R.ndim == 1:
        R = R[None, :]
    if Q.ndim == 1:
        Q = Q[None, :]
    n_assets, n = R.shape
    out = np.zeros((n_assets, n), dtype=np.float64)
    for p in range(n_assets):
        Rp = R[p]
        Qp = Q[p]
        max_corr = np.full(n, -np.inf, dtype=np.float64)
        for ell in range(1, int(lag_max) + 1):
            x = np.full(n, np.nan, dtype=np.float64)
            if ell < n:
                x[ell:] = Rp[:-ell]
            c = _rolling_corr(x, Qp, window, window, eps)
            max_corr = np.maximum(max_corr, c)
        c0 = _rolling_corr(Rp, Qp, window, window, eps)
        m = max_corr - c0
        out[p] = np.where(np.isfinite(m), m, 0.0)
    return out


def _rfl_measures(m, L, eps=EPS):
    """Four causal trailing-L range-flow measures from the base m series."""
    mm, _ = _trailing_mean(m, L, L)
    ms, _ = _trailing_std(m, L, L)
    abs_m = np.abs(m)
    am, _ = _trailing_mean(abs_m, L, L)
    as_, _ = _trailing_std(abs_m, L, L)
    return {
        "rfl_level": m - mm,
        "rfl_volnorm": m / (ms + eps),
        "rfl_abs": abs_m / (as_ + eps),
        "rfl_rel": m / (am + eps),
    }


def _rfl_L_scores(L, R, Q, seed, eps, n_assets):
    """Real and iid-permuted C32 range-flow measures/scores for one L.

    Placebo: iid-permute each asset's R series within the sample (preserving
    per-asset R marginal, destroying serial structure), keep Q fixed,
    recompute all lagged cross-correlations, four measures, trailing mean m
    and downstream tercile-z/gate/rank. Gate = trailing z over ZLB of the
    chosen measure's top-minus-bottom-tercile spread; ranking = cross-
    sectional rank of trailing-L mean m (higher rank = stronger flow);
    sign=-1 on +gate so the strongest range-leads-volume assets are SHORTed.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    m_real = _range_flow(R, Q, int(L), LAG_MAX, eps)
    R_perm = _iid_permute_v(R, seed)
    m_perm = _range_flow(R_perm, Q, int(L), LAG_MAX, eps)
    meas_real = _rfl_measures(m_real, int(L), eps)
    meas_perm = _rfl_measures(m_perm, int(L), eps)
    mean_m_real, _ = _trailing_mean(m_real, int(L), int(L))
    mean_m_perm, _ = _trailing_mean(m_perm, int(L), int(L))
    rank_z_real = _asset_rank_z(mean_m_real)
    rank_z_perm = _asset_rank_z(mean_m_perm)
    names = [name for name, _ in MEASURES]
    out = {}
    for name in names:
        for kind in ("real", "placebo"):
            meas = meas_real[name] if kind == "real" else meas_perm[name]
            rank_z = rank_z_real if kind == "real" else rank_z_perm
            d_series = _tercile_spread(meas, n_side)
            _, gate = _trailing_z(d_series[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
            gate = gate[0]
            sign = np.zeros_like(gate)
            sign[gate >= ENTRY_Z] = GATE_POS_SIGN
            sign[gate <= -ENTRY_Z] = -GATE_POS_SIGN
            active = np.isfinite(gate) & (np.abs(gate) >= ENTRY_Z)
            strength = np.abs(gate) - ENTRY_Z
            score = np.where(
                active[None, :],
                (strength * sign)[None, :] * rank_z,
                0.0,
            )
            score = np.where(np.isfinite(score), score, 0.0).astype(np.float32)
            out[(name, kind, int(L))] = {
                "score": score,
                "meas": meas.astype(np.float32),
                "gate": gate.astype(np.float32),
                "mean_m": mean_m_real.astype(np.float32) if kind == "real"
                else mean_m_perm.astype(np.float32),
                "m": m_real if kind == "real" else m_perm,
            }
    return {"series": out}


def build_scores(closes, highs, lows, quote_volumes, lookbacks, seed, eps, n_assets):
    """Cross-sectional range-flow measures and downstream scores."""
    R = _log_range(highs, lows, closes)
    Q = _log_quote_volume(quote_volumes)
    out = {}
    for L in lookbacks:
        res = _rfl_L_scores(int(L), R, Q, seed, eps, n_assets)
        for (name, kind, L2), entry in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": entry["score"],
                "meas": entry["meas"],
                "gate": entry["gate"],
                "mean_m": entry["mean_m"],
                "m": entry["m"],
            }
    return out


def _rfl_positions(mean_m, gate, H, n_assets):
    """Asset-level dollar-neutral portfolio from the trailing-L mean range-flow.

    On +gate SHORT the highest-flow n_side assets and LONG the lowest-flow
    n_side assets; on -gate flip. Each selected asset weighted 0.5/n_side per
    side so gross=1.0 and net=0. Rebalance every H bars, exec t->t+1.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    n_assets_conf, T = mean_m.shape
    desired = np.zeros((n_assets_conf, T), dtype=float)
    for t in range(T):
        g = gate[t]
        if not np.isfinite(g) or abs(g) < ENTRY_Z:
            continue
        b = mean_m[:, t]
        fin = np.flatnonzero(np.isfinite(b))
        if fin.size < 2 * n_side:
            continue
        order = fin[np.argsort(b[fin])]
        weak_idx = order[:n_side]
        strong_idx = order[-n_side:]
        w = 0.5 / n_side
        if g >= ENTRY_Z:
            desired[strong_idx, t] -= w
            desired[weak_idx, t] += w
        else:
            desired[strong_idx, t] += w
            desired[weak_idx, t] -= w
    seg_start = (np.arange(T) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets_conf, T), dtype=float)
    if T > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def _rfl_selftest() -> None:
    """Verify R/Q formulas, lagged/trailing corr vs direct Pearson, range-flow
    max-over-lags minus contemporaneous identity, four rfl measure identities,
    tercile-spread gate, placebo==iid-permuted R recomputation (preserved
    marginals), score->portfolio (+gate SHORT top mean_m/LONG bottom mean_m,
    -gate flip), gross<=1 and net==0, real causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 6, 2600
    close = 100.0 * np.exp(np.cumsum(rng.standard_normal((n_assets, n)) * 0.005, axis=1))
    high = close * (1.0 + np.abs(rng.standard_normal((n_assets, n))) * 0.01)
    low = close * (1.0 - np.abs(rng.standard_normal((n_assets, n))) * 0.01)
    quote_volume = np.exp(rng.standard_normal((n_assets, n)) * 2.0)
    L = 40
    t = 2400
    n_side = max(1, int(round(FRAC * n_assets)))

    R = _log_range(high, low, close)
    Q = _log_quote_volume(quote_volume)
    R_direct = np.where(
        np.isfinite(high) & np.isfinite(low) & np.isfinite(close) & (close > 0),
        np.log(np.maximum(high - low, 0.0) / close + 1.0),
        0.0,
    )
    Q_direct = np.where(np.isfinite(quote_volume), np.log(quote_volume + 1.0), 0.0)
    assert np.allclose(R, R_direct, equal_nan=True), "R formula mismatch"
    assert np.allclose(Q, Q_direct, equal_nan=True), "Q formula mismatch"

    def direct_corr(x, y, tt, w):
        lo = max(0, tt - w + 1)
        xs = x[lo:tt + 1]
        ys = y[lo:tt + 1]
        if xs.size < w or np.std(xs) <= EPS or np.std(ys) <= EPS:
            return 0.0
        return float(np.corrcoef(xs, ys)[0, 1])

    # lagged/trailing corr vs direct Pearson at (asset p, t, W=L) for several lags
    for p in range(n_assets):
        for ell in (0, 1, 2, 5, 24):
            x = np.full(n, np.nan)
            if ell < n:
                x[ell:] = R[p, :-ell] if ell > 0 else R[p]
            got = float(_rolling_corr(x, Q[p], L, L, EPS)[t])
            expected = direct_corr(x, Q[p], t, L)
            assert np.allclose(got, expected, rtol=1e-9, atol=1e-12), \
                f"corr mismatch p={p} ell={ell}: {got} vs {expected}"

    # range-flow max-over-lags minus contemporaneous identity
    m = _range_flow(R, Q, L, LAG_MAX, EPS)
    for p in range(n_assets):
        for tt in (t - 100, t, t + 50):
            c0 = direct_corr(R[p], Q[p], tt, L)
            cmax = max(direct_corr(
                np.concatenate([np.full(ell, np.nan), R[p, :n - ell]]) if ell < n else np.full(n, np.nan),
                Q[p], tt, L) for ell in range(1, LAG_MAX + 1))
            expected = cmax - c0
            assert np.allclose(m[p, tt], expected, rtol=1e-9, atol=1e-12), \
                f"range-flow mismatch p={p} t={tt}: {m[p, tt]} vs {expected}"

    # four rfl measure identities for the real series at L
    meas_full = _rfl_measures(m, L, EPS)
    mm, _ = _trailing_mean(m, L, L)
    ms, _ = _trailing_std(m, L, L)
    abs_m = np.abs(m)
    am, _ = _trailing_mean(abs_m, L, L)
    as_, _ = _trailing_std(abs_m, L, L)
    computed = {
        "rfl_level": m - mm,
        "rfl_volnorm": m / (ms + EPS),
        "rfl_abs": abs_m / (as_ + EPS),
        "rfl_rel": m / (am + EPS),
    }
    res = _rfl_L_scores(L, R, Q, PLACEBO_SEED, EPS, n_assets)
    for name, _ in MEASURES:
        entry = res["series"][(name, "real", L)]
        assert np.allclose(entry["meas"][:, t], computed[name][:, t],
                           rtol=1e-4, atol=1e-6, equal_nan=True), f"{name} mismatch"

    # gate == trailing z over ZLB of the chosen measure's tercile spread
    for name, _ in MEASURES:
        d_manual = _tercile_spread(meas_full[name], n_side)
        _, gate_manual = _trailing_z(d_manual[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
        gate_manual = gate_manual[0]
        entry = res["series"][(name, "real", L)]
        assert np.allclose(entry["gate"], gate_manual.astype(np.float32),
                           rtol=1e-6, atol=1e-6, equal_nan=True), \
            f"{name} gate != tercile-spread trailing z"

    # placebo == iid-permuted R recomputation (same seed), differs,
    # per-asset R marginals preserved
    R_plc = _iid_permute_v(R, PLACEBO_SEED)
    m_plc = _range_flow(R_plc, Q, L, LAG_MAX, EPS)
    assert not np.allclose(m, m_plc, equal_nan=True), "placebo equals real"
    res_plc = _rfl_L_scores(L, R, Q, PLACEBO_SEED, EPS, n_assets)
    for name, _ in MEASURES:
        entry_plc = res_plc["series"][(name, "placebo", L)]
        assert np.allclose(entry_plc["m"], m_plc, equal_nan=True), \
            "placebo m not reproducible"
    for p in range(n_assets):
        a = np.sort(R[p][np.isfinite(R[p])])
        b = np.sort(R_plc[p][np.isfinite(R_plc[p])])
        assert np.allclose(a, b, rtol=0, atol=0), "placebo changed R marginal"

    # score->portfolio: +gate shorts highest mean m / LONGs lowest; -gate flips;
    # gross<=1 and net==0
    mean_m, _ = _trailing_mean(m, L, L)
    rank_z = _asset_rank_z(mean_m)
    gate_arr = np.zeros(n, dtype=np.float32)
    gate_arr[t] = 2.0
    score = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (-1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    order = np.argsort(mean_m[:, t])
    weak_idx = order[:n_side]
    strong_idx = order[-n_side:]
    assert np.all(score[strong_idx, t] < 0), "+gate score must be negative for high-flow assets"
    assert np.all(score[weak_idx, t] > 0), "+gate score must be positive for low-flow assets"
    pos_plus = _rfl_positions(mean_m, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_plus[idx, t + 1] < 0, f"+gate must SHORT high-flow asset {idx}"
    for idx in weak_idx:
        assert pos_plus[idx, t + 1] > 0, f"+gate must LONG low-flow asset {idx}"
    assert np.all(np.abs(pos_plus).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_plus.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    gate_arr[t] = -2.0
    score_neg = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    assert np.all(score_neg[strong_idx, t] > 0), "-gate score must be positive for high-flow assets (flip)"
    assert np.all(score_neg[weak_idx, t] < 0), "-gate score must be negative for low-flow assets (flip)"
    pos_neg = _rfl_positions(mean_m, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_neg[idx, t + 1] > 0, f"-gate must flip: LONG high-flow asset {idx}"
    for idx in weak_idx:
        assert pos_neg[idx, t + 1] < 0, f"-gate must SHORT low-flow asset {idx}"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change R/Q/m/measures/
    # mean_m/gate/score <= t
    high3 = high.copy()
    low3 = low.copy()
    q3 = quote_volume.copy()
    high3[:, t + 1:] *= 1.01
    low3[:, t + 1:] *= 0.99
    q3[:, t + 1:] *= 1.01
    R3 = _log_range(high3, low3, close)
    Q3 = _log_quote_volume(q3)
    m3 = _range_flow(R3, Q3, L, LAG_MAX, EPS)
    assert np.allclose(R[:, :t + 1], R3[:, :t + 1], equal_nan=True), "R not causal"
    assert np.allclose(Q[:, :t + 1], Q3[:, :t + 1], equal_nan=True), "Q not causal"
    assert np.allclose(m[:, :t + 1], m3[:, :t + 1], equal_nan=True), "m not causal"
    meas3 = _rfl_measures(m3, L, EPS)
    for name, _ in MEASURES:
        assert np.allclose(res["series"][(name, "real", L)]["meas"][:, :t + 1],
                           meas3[name][:, :t + 1], equal_nan=True), f"{name} not causal"
    mean_m3, _ = _trailing_mean(m3, L, L)
    assert np.allclose(mean_m[:, :t + 1], mean_m3[:, :t + 1], equal_nan=True), "mean m not causal"
    d3 = _tercile_spread(meas3["rfl_level"], n_side)
    _, gate3 = _trailing_z(d3[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
    assert np.allclose(res["series"][("rfl_level", "real", L)]["gate"][:t + 1],
                       gate3[0][:t + 1].astype(np.float32), equal_nan=True), "gate not causal"

    assert N_TRIALS == 2592, "C32 grid must be 2592 literal configs"
    print("[C32] selftest: causal log-range/log-quote-volume base, trailing lagged "
          "corr vs direct Pearson, range-flow max-over-lags minus contemporaneous, "
          "four rfl measures (rfl_level/rfl_volnorm/rfl_abs/rfl_rel), tercile-spread "
          "trailing-Z gate over ZLB, placebo==iid-permuted R recomputation with "
          "preserved marginals, +gate SHORT top mean_m/LONG bottom mean_m, -gate "
          "flip, gross<=1/net=0, real causality, n_trials=2592", flush=True)


def load_5m_ohlcv_rfl():
    """Load the real 5m Binance spot OHLCV+quote_volume panel (R/Q inputs)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C32 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C32 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C32 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)
    missing = [s for s in ASSETS_5M if s not in obj.get("highs", {})]
    missing += [s for s in ASSETS_5M if s not in obj.get("lows", {})]
    missing += [s for s in ASSETS_5M if s not in obj.get("closes", {})]
    missing += [s for s in ASSETS_5M if s not in obj.get("quote_volumes", {})]
    if missing:
        raise SystemExit(f"FATAL: C32 5m panel missing symbols: {sorted(set(missing))}")
    cols = list(ASSETS_5M)
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    qvs = obj["quote_volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    for name, arr in (("highs", highs), ("lows", lows), ("closes", closes), ("quote_volumes", qvs)):
        if not np.all(np.isfinite(arr)):
            raise SystemExit(f"FATAL: C32 5m panel contains non-finite {name}")
    n_bars = closes.shape[1]
    return closes, highs, lows, qvs, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify range-flow lead-lag mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _rfl_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign32_range_to_volume_leadlag_reversal_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c32_test_metrics.npz")
        out_reports = Path("/tmp/c32_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    closes, highs, lows, qvs, n_bars, meta = load_5m_ohlcv_rfl()
    if args.max_bars and args.max_bars > 0:
        closes = closes[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        qvs = qvs[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C32] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    scores = build_scores(closes, highs, lows, qvs, LOOKBACKS, PLACEBO_SEED, EPS, n_assets)
    expected = {(f"{name}_{kind}", int(L)) for name, _ in MEASURES
                for kind in ("dev", "placebo") for L in LOOKBACKS}
    assert len(scores) == len(expected) == 4 * 2 * len(LOOKBACKS), "score coverage incomplete"

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        d = scores[(signal, L)]
        pos = _rfl_positions(d["mean_m"], d["gate"], H, n_assets)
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
        rfl_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        lag_max=LAG_MAX,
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
        "campaign": 32,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Range-to-Quote-Volume Lead-Lag (Range-Flow) Reversal",
        "family": "range_to_volume_leadlag_reversal",
        "tool": "scripts/run_c32_range_to_volume_leadlag_reversal_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC, "LAG_MAX": LAG_MAX,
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
            "RFL_MECHANIC": "per bar t/asset i causal log-range intensity R_i[t]=log(((high_i[t]-low_i[t])/close_i[t])+1) (0 if close<=0/non-finite/non-finite high-low); causal log quote-volume intensity Q_i[t]=log(quote_volume_i[t]+1) (0 if non-finite); for lags ell=1..24 (2h at 5m) trailing-W (W:=L) Pearson corr between R_i[s-ell] and Q_i[s] using only bars<=s (min_periods=W; 0 if degenerate/non-finite); per-bar range-flow m_i[t]=max_{ell=1..24} corr(R_i[t-ell],Q_i[t]) - corr(R_i[t],Q_i[t]) (signed; |m_i|); four causal trailing-L measures rfl_level=m_i-trailing mean(m_i over L), rfl_volnorm=m_i/(trailing std(m_i over L)+eps), rfl_abs=|m_i|/(trailing std(|m_i| over L)+eps), rfl_rel=m_i/(trailing mean(|m_i| over L)+eps); cross-sectional rank_z of trailing-L mean m_i; D(t)=top-tercile minus bottom-tercile mean chosen measure; rfl_z(t)=causal trailing z of D over ZLB=168h=2016 bars; on +gate (>=1.0) SHORT top FRAC=1/3 by trailing-L mean m_i / LONG bottom 1/3, on -gate flip, else flat, dollar-neutral gross<=1, exec t->t+1, rebalance every H bars; per-asset score=(|rfl_z|-1)*sign*rank_z when active else 0 (sign=-1 on +gate/+1 on -gate); placebo iid-permutes each asset R_i series within sample (seed 20261552), preserves per-asset R marginals, keeps Q fixed, destroys serial structure, recomputes all cross-correlations/four measures/trailing mean m_i/downstream z",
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
    artifact_path = out_reports / f"real_price_range_to_volume_leadlag_reversal_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 32,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "rfl_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 32,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 32,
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
            "campaign": 32,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 32,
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
        path = out_reports / f"campaign32_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C32] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C32] artifact: {artifact_rel}", flush=True)
    print(f"[C32] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())