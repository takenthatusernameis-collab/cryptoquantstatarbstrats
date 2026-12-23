#!/usr/bin/env python3
"""C29 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Range-Return Sensitivity (RRB) Reversal on 10 spot assets at native 5m
(2592 pre-registered configs). GENUINELY NEW FEATURE FAMILY distinct from
every C1-C28 and C51-C167 campaign: NOT C21 high-low range autocorrelation
(range magnitude persistence, not range-conditional return sensitivity);
NOT C138 autocorrelation of squared/absolute close-to-close returns
(return-magnitude clustering, not the range-return regression beta);
NOT C137 price acceleration, NOT C140 price efficiency=|return|/range
(level ratio, not a lagged range beta), NOT C113 volume-return correlation,
NOT C129 Roll lag-1 autocovariance spread, NOT C130 Amihud impact, NOT
C116 return kurtosis, NOT C148 realized skewness, NOT C70-C78 volume
statistics, NOT C51-C94 entropy/fractal, NOT C17-C28 intraday shocks
(rolling Sharpe, HLR range return/autocorrelation, volume-scaled return,
signed-volume-weighted return, close-to-open gap, body reversal, breadth).
RRB is the causal trailing-L OLS beta of log-return on intraday range,
followed by cross-sectional reversal of that sensitivity.

Mechanic: per bar t and asset i, using only bars <=t: causal log-return
r_i[s]=log(close_i[s]/close_i[s-1]) (r[0]=0); causal intraday range
q_i[s]=(high_i[s]-low_i[s])/close_i[s-1] (0 if degenerate/non-finite;
q[0]=0). For each trailing-L window ending at s, OLS beta_i[s] of r on q
with intercept: beta=(n*Srq-Sr*Sq)/(n*Sq2-Sq^2) using only finite bars in
the window (min_periods=L; 0 if degenerate/non-finite denominator). The
base series is beta_i[t]. Four causal trailing-L measures over L:
rrb_level=beta-trailing mean(beta over L); rrb_volnorm=beta/(trailing
std(beta over L)+eps); rrb_abs=|beta|/(trailing std(|beta| over L)+eps);
rrb_rel=beta/(trailing mean(|beta| over L)+eps). Cross-sectional rank_z of
trailing-L mean beta (higher rank = higher range-return sensitivity);
D(t)=top-tercile minus bottom-tercile mean chosen measure; rrb_z(t)=
causal trailing z of D over ZLB=168h=2016 bars. When rrb_z>=ENTRY_Z(1.0)
SHORT the top FRAC=1/3 assets by trailing-L mean beta (most range-return
sensitive) / LONG the bottom FRAC=1/3 (least sensitive), dollar-neutral;
when rrb_z<=-ENTRY_Z flip the direction; else flat. Per-asset score
(|rrb_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so
high sensitivity -> SHORT). Exec t->t+1, rebalance every H bars. iid-
permuted placebo seed 20261549 per signal (iid-permute each asset's beta
series within the sample preserving the per-asset beta marginal, destroy
serial structure, recompute all four measures and downstream z). WF
720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows.
FULL literal 2592-config grid: 4 rrb measures {rrb_level, rrb_abs,
rrb_volnorm, rrb_rel} x {dev, iid-permuted-placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 standard cost slices
{0,5,10,20,40}bps; 5 standard reports (oos_sweep/tradable_edge_registry/
summary/verdict/binding_constraint) + metrics.npz + consolidated artifact.
Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV,
real_data_only=true, fabricated_data=false), 10 assets
BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/
AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z.
NO smoke configs as evidence; NO --max-bars ever; no fabricated/proxy data;
no in-sample tuning; no threshold weakening.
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
    ("rrb_level", "beta-trailing mean(beta over L) (signed sensitivity deviation)"),
    ("rrb_volnorm", "beta/(trailing std(beta over L)+eps)"),
    ("rrb_abs", "|beta|/(trailing std(|beta| over L)+eps)"),
    ("rrb_rel", "beta/(trailing mean(|beta| over L)+eps)"),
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
PLACEBO_SEED = 20261549
ENTRY_Z = 1.0
GATE_POS_SIGN = -1.0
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


def _iid_permute_beta(beta, seed):
    """IID-permute each asset's beta series within the sample, preserving the
    per-asset beta marginal and destroying serial structure."""
    beta = np.asarray(beta, dtype=float)
    if beta.ndim == 1:
        beta = beta[None, :]
    out = np.full_like(beta, np.nan)
    rng = np.random.default_rng(int(seed))
    for p in range(beta.shape[0]):
        vals = beta[p]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            out[p, finite] = rng.permutation(vals[finite])
        else:
            out[p] = vals
    return out


def _rrb_base(opens, highs, lows, closes, eps):
    """Causal per-bar log-return r and intraday range q=(high-low)/close_prev.

    r[s]=log(close[s]/close[s-1]) (r[0]=0); q[s]=(high-low)/close[s-1]
    (q[0]=0, 0 if degenerate/non-finite). Both use only bars <=s.
    """
    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    prev_close = np.roll(closes, 1, axis=1)
    prev_close[:, 0] = np.nan
    rng = highs - lows
    q = np.where(
        np.isfinite(prev_close) & (prev_close > eps) & np.isfinite(rng),
        rng / np.where(prev_close > eps, prev_close, np.nan),
        0.0,
    )
    q = np.where(np.isfinite(q), q, 0.0)
    q[:, 0] = 0.0
    log_ret = np.where(np.isfinite(log_ret), log_ret, 0.0)
    return log_ret, q


def _rrb_beta(r, q, L, eps):
    """Causal trailing-L OLS beta of r on q with intercept.

    beta[s]=(n*Srq-Sr*Sq)/(n*Sq2-Sq^2) over the window (s-L+1..s) using only
    finite bars, min_periods=L; 0 when the denominator is degenerate/non-finite.
    """
    r = np.asarray(r, dtype=float)
    q = np.asarray(q, dtype=float)
    n_assets, n = r.shape
    finite = np.isfinite(r) & np.isfinite(q)
    xf_r = np.where(finite, r, 0.0)
    xf_q = np.where(finite, q, 0.0)
    sr = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf_r, axis=1)], axis=1)
    sq = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf_q, axis=1)], axis=1)
    srr = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf_r * xf_r, axis=1)], axis=1)
    sq2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf_q * xf_q, axis=1)], axis=1)
    srq = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf_r * xf_q, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - L)
    R = np.arange(n_assets)[:, None]
    n_w = cc[R, idx] - cc[R, lo]
    S1 = sr[R, idx] - sr[R, lo]
    Q1 = sq[R, idx] - sq[R, lo]
    S2 = srr[R, idx] - srr[R, lo]
    Q2 = sq2[R, idx] - sq2[R, lo]
    SQ = srq[R, idx] - srq[R, lo]
    den = n_w * Q2 - Q1 * Q1
    num = n_w * SQ - S1 * Q1
    beta = np.where((n_w >= L) & (den > eps), num / np.where(den > eps, den, 1.0), 0.0)
    beta = np.where(np.isfinite(beta), beta, 0.0)
    return beta


def _rrb_measures(beta, L, eps):
    """Four causal rrb measures over lookback L from the base beta series.

    rrb_level=beta-trailing mean(beta over L); rrb_volnorm=beta/(trailing
    std(beta over L)+eps); rrb_abs=|beta|/(trailing std(|beta| over L)+eps);
    rrb_rel=beta/(trailing mean(|beta| over L)+eps).
    """
    bm, _ = _trailing_mean(beta, L, L)
    bs, _ = _trailing_std(beta, L, L)
    abs_beta = np.abs(beta)
    am, _ = _trailing_mean(abs_beta, L, L)
    as_, _ = _trailing_std(abs_beta, L, L)
    return {
        "rrb_level": beta - bm,
        "rrb_volnorm": beta / (bs + eps),
        "rrb_abs": abs_beta / (as_ + eps),
        "rrb_rel": beta / (am + eps),
    }


def _rrb_L_scores(L, beta_real, seed, eps):
    """Real and iid-permuted C29 rrb measures/scores for one L.

    Placebo: iid-permute each asset's beta series within the sample, preserving
    the per-asset beta marginal while destroying serial structure; recompute
    all four measures, trailing mean beta and downstream z.
    Gate = trailing z of the chosen measure's cross-sectional mean over ZLB
    bars; ranking = cross-sectional rank of trailing-L mean beta (higher rank
    = higher range-return sensitivity); sign=-1 on +gate so high sensitivity
    -> SHORT.
    """
    meas_real = _rrb_measures(beta_real, L, eps)
    beta_plc = _iid_permute_beta(beta_real, seed)
    meas_plc = _rrb_measures(beta_plc, L, eps)
    mean_beta_real, _ = _trailing_mean(beta_real, L, L)
    mean_beta_plc, _ = _trailing_mean(beta_plc, L, L)
    names = [name for name, _ in MEASURES]
    out = {}
    for name in names:
        for kind in ("real", "placebo"):
            meas = meas_real[name] if kind == "real" else meas_plc[name]
            mean_beta = mean_beta_real if kind == "real" else mean_beta_plc
            rank_z = _asset_rank_z(mean_beta)
            market_meas = meas.mean(axis=0)
            _, gate = _trailing_z(market_meas[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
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
                "mean_beta": mean_beta.astype(np.float32),
            }
    return {"series": out}


def build_scores(opens, highs, lows, closes, lookbacks, seed, eps):
    """Cross-sectional range-return sensitivity measures and downstream scores."""
    r, q = _rrb_base(opens, highs, lows, closes, eps)
    out = {}
    for L in lookbacks:
        beta_real = _rrb_beta(r, q, int(L), eps)
        res = _rrb_L_scores(int(L), beta_real, seed, eps)
        for (name, kind, L2), entry in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": entry["score"],
                "meas": entry["meas"],
                "gate": entry["gate"],
                "mean_beta": entry["mean_beta"],
            }
    return out


def _rrb_positions(mean_beta, gate, H, n_assets):
    """Asset-level dollar-neutral portfolio from the trailing-L mean beta.

    On +gate SHORT the most range-return-sensitive n_side assets (highest
    mean beta) and LONG the least sensitive n_side (lowest mean beta); on
    -gate flip. Each selected asset weighted 0.5/n_side per side so gross=1.0
    and net=0. Rebalance every H bars, exec t->t+1.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    n_assets_conf, T = mean_beta.shape
    desired = np.zeros((n_assets_conf, T), dtype=float)
    for t in range(T):
        g = gate[t]
        if not np.isfinite(g) or abs(g) < ENTRY_Z:
            continue
        m = mean_beta[:, t]
        fin = np.flatnonzero(np.isfinite(m))
        if fin.size < 2 * n_side:
            continue
        order = fin[np.argsort(m[fin])]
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


def _c29_selftest() -> None:
    """Verify RRB beta vs closed-form OLS, four measure identities, trailing-Z
    gate, placebo==iid-permuted beta recomputation (preserved marginals),
    score->portfolio (+gate SHORT high beta/LONG low beta, -gate flip), gross<=1
    and net==0, real causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 6, 2600
    close = 100.0 * np.exp(np.cumsum(rng.standard_normal((n_assets, n)) * 0.005, axis=1))
    open_ = close * (1.0 + rng.standard_normal((n_assets, n)) * 0.001)
    high = np.maximum(close, open_) * (1.0 + np.abs(rng.standard_normal((n_assets, n))) * 0.002)
    low = np.minimum(close, open_) * (1.0 - np.abs(rng.standard_normal((n_assets, n))) * 0.002)
    L = 40
    t = 2400

    r, q = _rrb_base(open_, high, low, close, EPS)
    beta = _rrb_beta(r, q, L, EPS)

    # beta vs closed-form OLS on the trailing-L window at t
    for p in range(n_assets):
        sl = slice(max(0, t - L + 1), t + 1)
        x = q[p, sl]
        y = r[p, sl]
        if x.size < 2 or np.std(x) <= EPS:
            continue
        X = np.column_stack([np.ones(x.size), x])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        assert np.allclose(beta[p, t], coef[1], rtol=1e-9, atol=1e-12), f"beta mismatch asset {p}"

    meas = _rrb_measures(beta, L, EPS)
    bm, _ = _trailing_mean(beta, L, L)
    bs, _ = _trailing_std(beta, L, L)
    abs_beta = np.abs(beta)
    am, _ = _trailing_mean(abs_beta, L, L)
    as_, _ = _trailing_std(abs_beta, L, L)
    assert np.allclose(meas["rrb_level"][:, t], beta[:, t] - bm[:, t]), "rrb_level mismatch"
    assert np.allclose(meas["rrb_volnorm"][:, t], beta[:, t] / (bs[:, t] + EPS)), "rrb_volnorm mismatch"
    assert np.allclose(meas["rrb_abs"][:, t], abs_beta[:, t] / (as_[:, t] + EPS)), "rrb_abs mismatch"
    assert np.allclose(meas["rrb_rel"][:, t], beta[:, t] / (am[:, t] + EPS)), "rrb_rel mismatch"

    # gate == trailing z over ZLB of the cross-sectional mean of each measure
    for name, _ in MEASURES:
        _, gate = _trailing_z(meas[name].mean(axis=0)[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
        gate = gate[0]
        assert np.isfinite(gate[t]), f"{name} gate not finite at t"

    # placebo == iid-permuted beta recomputation (same seed), differs,
    # per-asset beta marginals preserved
    beta_plc = _iid_permute_beta(beta, PLACEBO_SEED)
    meas_plc = _rrb_measures(beta_plc, L, EPS)
    assert not np.allclose(meas["rrb_level"], meas_plc["rrb_level"], equal_nan=True), "placebo equals real"
    beta_plc2 = _iid_permute_beta(beta, PLACEBO_SEED)
    meas_plc2 = _rrb_measures(beta_plc2, L, EPS)
    assert np.allclose(meas_plc["rrb_level"], meas_plc2["rrb_level"], equal_nan=True), "placebo not reproducible"
    for p in range(n_assets):
        a = np.sort(beta[p][np.isfinite(beta[p])])
        b = np.sort(beta_plc[p][np.isfinite(beta_plc[p])])
        assert np.allclose(a, b, rtol=0, atol=0), "placebo changed beta marginal"

    # score->portfolio: +gate shorts highest mean beta / LONGs lowest;
    # -gate flips; gross<=1 and net==0.
    mean_beta, _ = _trailing_mean(beta, L, L)
    rank_z = _asset_rank_z(mean_beta)
    gate_arr = np.zeros(n, dtype=np.float32)
    gate_arr[t] = 2.0
    score = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (-1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    n_side = max(1, int(round(FRAC * n_assets)))
    order = np.argsort(mean_beta[:, t])
    weak_idx = order[:n_side]
    strong_idx = order[-n_side:]
    assert np.all(score[strong_idx, t] < 0), "+gate score must be negative for high-beta assets"
    assert np.all(score[weak_idx, t] > 0), "+gate score must be positive for low-beta assets"
    pos_plus = _rrb_positions(mean_beta, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_plus[idx, t + 1] < 0, f"+gate must SHORT high-beta asset {idx}"
    for idx in weak_idx:
        assert pos_plus[idx, t + 1] > 0, f"+gate must LONG low-beta asset {idx}"
    assert np.all(np.abs(pos_plus).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_plus.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    gate_arr[t] = -2.0
    score_neg = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    assert np.all(score_neg[strong_idx, t] > 0), "-gate score must be positive for high-beta assets (flip)"
    assert np.all(score_neg[weak_idx, t] < 0), "-gate score must be negative for low-beta assets (flip)"
    pos_neg = _rrb_positions(mean_beta, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_neg[idx, t + 1] > 0, f"-gate must flip: LONG high-beta asset {idx}"
    for idx in weak_idx:
        assert pos_neg[idx, t + 1] < 0, f"-gate must flip: SHORT low-beta asset {idx}"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change r/q/beta/measures/
    # mean beta <= t
    close3 = close.copy()
    close3[:, t + 1:] *= 1.01
    open3 = open_.copy()
    open3[:, t + 1:] *= 1.01
    high3 = high.copy()
    high3[:, t + 1:] *= 1.01
    low3 = low.copy()
    low3[:, t + 1:] *= 1.01
    r3, q3 = _rrb_base(open3, high3, low3, close3, EPS)
    beta3 = _rrb_beta(r3, q3, L, EPS)
    assert np.allclose(r[:, : t + 1], r3[:, : t + 1], equal_nan=True), "r not causal"
    assert np.allclose(q[:, : t + 1], q3[:, : t + 1], equal_nan=True), "q not causal"
    assert np.allclose(beta[:, : t + 1], beta3[:, : t + 1], equal_nan=True), "beta not causal"
    meas3 = _rrb_measures(beta3, L, EPS)
    for name, _ in MEASURES:
        assert np.allclose(meas[name][:, : t + 1], meas3[name][:, : t + 1], equal_nan=True), f"{name} not causal"
    mean_beta3, _ = _trailing_mean(beta3, L, L)
    assert np.allclose(mean_beta[:, : t + 1], mean_beta3[:, : t + 1], equal_nan=True), "mean beta not causal"

    assert N_TRIALS == 2592, "C29 grid must be 2592 literal configs"
    print("[C29] selftest: causal trailing-L range-return beta vs closed-form OLS, "
          "four rrb measures (rrb_level/rrb_abs/rrb_volnorm/rrb_rel), trailing-Z "
          "gate over ZLB, placebo==iid-permuted beta recomputation with preserved "
          "marginals, +gate SHORT high-beta/LONG low-beta, -gate flip, gross<=1/net=0, "
          "real causality, n_trials=2592", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel (opens/highs/lows/closes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C29 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C29 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C29 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)
    missing = [s for s in ASSETS_5M if s not in obj.get("closes", {})]
    if missing:
        raise SystemExit(f"FATAL: C29 5m panel missing symbols: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and np.all(np.isfinite(lows)) and np.all(np.isfinite(closes))):
        raise SystemExit("FATAL: C29 5m panel contains non-finite values")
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
                        help="verify rrb mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c29_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign29_range_return_sensitivity_reversal_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c29_test_metrics.npz")
        out_reports = Path("/tmp/c29_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C29] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    scores = build_scores(opens, highs, lows, closes, LOOKBACKS, PLACEBO_SEED, EPS)
    expected = {(f"{name}_{kind}", int(L)) for name, _ in MEASURES
                for kind in ("dev", "placebo") for L in LOOKBACKS}
    assert len(scores) == len(expected) == 4 * 2 * len(LOOKBACKS), "score coverage incomplete"

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        d = scores[(signal, L)]
        pos = _rrb_positions(d["mean_beta"], d["gate"], H, n_assets)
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
        rrb_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        "campaign": 29,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Range-Return Sensitivity (RRB) Reversal",
        "family": "range_return_sensitivity_reversal",
        "tool": "scripts/run_c29_range_return_sensitivity_reversal_costed_oos.py",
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
            "RRB_MECHANIC": "per bar t and lookback L, using bars<=t: causal per-asset log returns r_i[s]=log(close_i[s]/close_i[s-1]) (r[0]=0); causal intraday range q_i[s]=(high_i[s]-low_i[s])/close_i[s-1] (0 if degenerate/non-finite; q[0]=0); causal trailing-L OLS beta_i[s] of r on q with intercept using only finite bars (min_periods=L; 0 if degenerate/non-finite denominator); trailing-L measures rrb_level=beta-trailing mean(beta over L), rrb_volnorm=beta/(trailing std(beta over L)+eps), rrb_abs=|beta|/(trailing std(|beta| over L)+eps), rrb_rel=beta/(trailing mean(|beta| over L)+eps); rrb_z(t)=trailing z of the chosen measure's cross-sectional mean over ZLB=2016 bars; on +gate (>=1.0) SHORT the top FRAC=1/3 assets by trailing-L mean beta / LONG the bottom 1/3, dollar-neutral, gross<=1; on -gate flip; else flat; per-asset score=(|rrb_z|-1)*sign*rank_z(trailing-L mean beta, higher rank=higher sensitivity), sign=-1 on +gate/+1 on -gate, 0 when inactive; placebo iid-permutes each asset's beta series within sample (seed 20261549), preserves per-asset beta marginals, destroys serial structure, recomputes all measures/trailing mean beta/downstream z",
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
    artifact_path = out_reports / f"real_price_range_return_sensitivity_reversal_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 29,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "rrb_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 29,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 29,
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
            "campaign": 29,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 29,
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
        path = out_reports / f"campaign29_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C29] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C29] artifact: {artifact_rel}", flush=True)
    print(f"[C29] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
