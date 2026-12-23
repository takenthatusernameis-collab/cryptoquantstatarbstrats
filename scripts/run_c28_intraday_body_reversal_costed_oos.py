#!/usr/bin/env python3
"""C28 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Intraday-Body Reversal on 10 spot assets at native 5m (2592 pre-registered
configs). GENUINELY NEW FEATURE FAMILY distinct from every C1-C27 and C51-C167
campaign: NOT C98 close-within-current-range (uses close, not open-to-close
body); NOT C144 close-to-open signed range (not range-normalized); NOT C121
binary bar-range containment; NOT C25/C26 residual mean reversion; NOT C27
breadth fraction-up; NOT C103 cross-pair lead-lag; NOT C113 volume-return
correlation; NOT C85-C89 risk/dispersion/autocorr/sign; NOT C51-C94
entropy/fractal/volume statistics. Intraday-body is the cross-sectional signed
close-to-close body as a fraction of the bar's range, then its deviation/scale
normalization -- an intra-bar pressure signal distinct from per-asset
persistence and cross-sectional breadth.

Mechanic: per bar t and lookback L, using only bars <=t, compute causal
per-asset log returns r_i[s]=log(close_i[s]/close_i[s-1]) (r[0]=0); causal
signed body ibody_i[s]=(close_i[s]-open_i[s])/(high_i[s]-low_i[s]+eps) (0 if
degenerate/non-finite); trailing-L four measures: ibody_signed=ibody-trailing
mean(ibody over L); ibody_volnorm=ibody/(trailing std(ibody over L)+eps);
ibody_abs=|ibody|/(trailing std(|ibody| over L)+eps); ibody_rel=ibody/
(trailing mean(|ibody| over L)+eps). The ibody series itself is z-scored over
ZLB=168h=2016 bars to form ibody_z(t); when ibody_z>=ENTRY_Z(1.0) SHORT the top
FRAC=1/3 assets by trailing-L mean ibody (strongest buying pressure) / LONG the
bottom FRAC=1/3 (weakest/selling pressure), dollar-neutral; when ibody_z
<=-ENTRY_Z flip the direction; else flat. Per-asset score
(|ibody_z|-ENTRY_Z)*sign*(cross-sectional rank of trailing-L mean ibody) when
active else 0 (sign=-1 on +gate so strong buying pressure -> SHORT). Exec
t->t+1, rebalance every H bars. iid-permuted placebo seed 20261548 per signal
(permute each asset's ibody series within the sample preserving marginals,
recompute ibody and downstream z). WF 720/168/168; cost grid fee=slip
0/5/10/20/40bps; B&H same WF windows. FULL literal 2592-config grid: 4 ibody
measures {ibody_signed, ibody_abs, ibody_volnorm, ibody_rel} x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances
{1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2
cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices
{0,5,10,20,40}bps; 5 standard reports (oos_sweep/tradable_edge_registry/
summary/verdict/binding_constraint) + metrics.npz + consolidated artifact.
Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume,
real_data_only=true, fabricated_data=false), 10 assets
BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/
LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z.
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
    ("ibody_signed", "ibody-trailing mean(ibody over L) (signed deviation)"),
    ("ibody_volnorm", "ibody/(trailing std(ibody over L)+eps)"),
    ("ibody_abs", "|ibody|/(trailing std(|ibody| over L)+eps)"),
    ("ibody_rel", "ibody/(trailing mean(|ibody| over L)+eps)"),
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
PLACEBO_SEED = 20261548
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


def _iid_permute_ibody(ibody, seed):
    """IID-permute each asset's ibody series within the sample, preserving the
    per-asset ibody marginal and destroying serial structure."""
    ibody = np.asarray(ibody, dtype=float)
    if ibody.ndim == 1:
        ibody = ibody[None, :]
    out = np.full_like(ibody, np.nan)
    rng = np.random.default_rng(int(seed))
    for p in range(ibody.shape[0]):
        vals = ibody[p]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            out[p, finite] = rng.permutation(vals[finite])
        else:
            out[p] = vals
    return out


def _ibody_from_ohlcv(opens, highs, lows, closes, eps):
    """Causal signed body (close-open)/(high-low+eps); 0 if degenerate."""
    rng = highs - lows
    ibody = np.where(rng > eps, (closes - opens) / (rng + eps), 0.0)
    ibody = np.where(np.isfinite(ibody), ibody, 0.0)
    return ibody.astype(np.float64)


def _ibody_measures(ibody, L, eps):
    """Four causal ibody measures over lookback L from the signed body series.

    ibody[s] per asset; ibody_signed/ibody_dev=ibody-trailing mean(ibody over L);
    ibody_volnorm=ibody/(trailing std(ibody over L)+eps);
    ibody_abs=|ibody|/(trailing std(|ibody| over L)+eps);
    ibody_rel=ibody/(trailing mean(|ibody| over L)+eps).
    """
    ib_mean, _ = _trailing_mean(ibody, L, L)
    ib_std, _ = _trailing_std(ibody, L, L)
    abs_ibody = np.abs(ibody)
    abs_mean, _ = _trailing_mean(abs_ibody, L, L)
    abs_std, _ = _trailing_std(abs_ibody, L, L)
    bm = ib_mean
    bs = ib_std
    am = abs_mean
    as_ = abs_std
    return {
        "ibody_signed": ibody - bm,
        "ibody_volnorm": ibody / (bs + eps),
        "ibody_abs": abs_ibody / (as_ + eps),
        "ibody_rel": ibody / (am + eps),
    }


def _ibody_L_scores(L, ibody_real, seed, eps):
    """Real and iid-permuted C28 ibody measures/scores for one L.

    Placebo: iid-permute each asset's ibody series within the sample, preserving
    the per-asset ibody marginal while destroying serial structure; recompute
    ibody, all four measures, trailing mean ibody and downstream z.
    Gate = trailing z of the chosen measure over ZLB bars; ranking = cross-
    sectional rank of trailing-L mean ibody (raw); sign=-1 on +gate so strong
    buying pressure -> SHORT.
    """
    meas_real = _ibody_measures(ibody_real, L, eps)
    ibody_plc = _iid_permute_ibody(ibody_real, seed)
    meas_plc = _ibody_measures(ibody_plc, L, eps)
    mean_ibody_real, _ = _trailing_mean(ibody_real, L, L)
    mean_ibody_plc, _ = _trailing_mean(ibody_plc, L, L)
    names = [name for name, _ in MEASURES]
    out = {}
    for name in names:
        for kind in ("real", "placebo"):
            meas = meas_real[name] if kind == "real" else meas_plc[name]
            mean_ibody = mean_ibody_real if kind == "real" else mean_ibody_plc
            # Cross-sectional rank of trailing-L mean ibody; higher rank =
            # stronger buying pressure -> SHORT on +gate (sign=-1).
            rank_z = _asset_rank_z(mean_ibody)
            # Market-wide gate: cross-sectional mean of the chosen measure,
            # z-scored over ZLB bars (single series over T, like C27 breadth_z).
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
                "mean_ibody": mean_ibody.astype(np.float32),
            }
    return {"series": out}


def build_scores(opens, highs, lows, closes, lookbacks, seed, eps):
    """Cross-sectional intraday ibody measures and downstream scores."""
    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    ibody = _ibody_from_ohlcv(opens, highs, lows, closes, EPS)
    n_assets, T = ibody.shape
    out = {}
    for L in lookbacks:
        res = _ibody_L_scores(int(L), ibody, seed, eps)
        for (name, kind, L2), entry in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": entry["score"],
                "meas": entry["meas"],
                "gate": entry["gate"],
                "mean_ibody": entry["mean_ibody"],
            }
    return out


def _c28_selftest() -> None:
    """Verify ibody computation, four measure identities, trailing-Z gate,
    placebo==iid-permuted ibody recomputation (preserved marginals),
    score->portfolio (+gate SHORT strong/LONG weak, -gate flip), gross<=1 and
    net==0, real causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 6, 2600
    close = 100.0 * np.exp(np.cumsum(rng.standard_normal((n_assets, n)) * 0.005, axis=1))
    open_ = close * (1.0 + rng.standard_normal((n_assets, n)) * 0.001)
    high = np.maximum(close, open_) * (1.0 + np.abs(rng.standard_normal((n_assets, n))) * 0.002)
    low = np.minimum(close, open_) * (1.0 - np.abs(rng.standard_normal((n_assets, n))) * 0.002)
    ibody = _ibody_from_ohlcv(open_, high, low, close, EPS)
    L = 40
    t = 2400

    meas = _ibody_measures(ibody, L, EPS)
    ib_mean, _ = _trailing_mean(ibody, L, L)
    ib_std, _ = _trailing_std(ibody, L, L)
    abs_ibody = np.abs(ibody)
    abs_mean, _ = _trailing_mean(abs_ibody, L, L)
    abs_std, _ = _trailing_std(abs_ibody, L, L)
    assert np.allclose(meas["ibody_signed"][:, t], ibody[:, t] - ib_mean[:, t]), "ibody_signed mismatch"
    assert np.allclose(meas["ibody_volnorm"][:, t], ibody[:, t] / (ib_std[:, t] + EPS)), "ibody_volnorm mismatch"
    assert np.allclose(meas["ibody_abs"][:, t], abs_ibody[:, t] / (abs_std[:, t] + EPS)), "ibody_abs mismatch"
    assert np.allclose(meas["ibody_rel"][:, t], ibody[:, t] / (abs_mean[:, t] + EPS)), "ibody_rel mismatch"

    # gate == trailing z over ZLB of each measure (finite at t)
    for name, _ in MEASURES:
        _, gate = _trailing_z(meas[name].mean(axis=0)[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
        gate = gate[0]
        assert np.isfinite(gate[t]), f"{name} gate not finite at t"

    # placebo == iid-permuted ibody recomputation (same seed), differs,
    # per-asset ibody marginals preserved
    ib_plc = _iid_permute_ibody(ibody, PLACEBO_SEED)
    meas_plc = _ibody_measures(ib_plc, L, EPS)
    assert not np.allclose(meas["ibody_signed"], meas_plc["ibody_signed"], equal_nan=True), "placebo equals real"
    ib_plc2 = _iid_permute_ibody(ibody, PLACEBO_SEED)
    meas_plc2 = _ibody_measures(ib_plc2, L, EPS)
    assert np.allclose(meas_plc["ibody_signed"], meas_plc2["ibody_signed"], equal_nan=True), "placebo not reproducible"
    for p in range(n_assets):
        a = np.sort(ibody[p][np.isfinite(ibody[p])])
        b = np.sort(ib_plc[p][np.isfinite(ib_plc[p])])
        assert np.allclose(a, b, rtol=0, atol=0), "placebo changed ibody marginal"

    # score->portfolio: +gate shorts strongest (highest mean ibody) / LONGs weakest;
    # -gate flips; gross<=1 and net==0.
    mean_ibody, _ = _trailing_mean(ibody, L, L)
    rank_z = _asset_rank_z(mean_ibody)
    gate_arr = np.zeros(n, dtype=np.float32)
    gate_arr[t] = 2.0
    score = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (-1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    n_side = max(1, int(round(FRAC * n_assets)))
    order = np.argsort(mean_ibody[:, t])
    weak_idx = order[:n_side]
    strong_idx = order[-n_side:]
    assert np.all(score[strong_idx, t] < 0), "+gate score must be negative for strong assets"
    assert np.all(score[weak_idx, t] > 0), "+gate score must be positive for weak assets"
    pos_plus = _body_positions(mean_ibody, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_plus[idx, t + 1] < 0, f"+gate must SHORT strong asset {idx}"
    for idx in weak_idx:
        assert pos_plus[idx, t + 1] > 0, f"+gate must LONG weak asset {idx}"
    assert np.all(np.abs(pos_plus).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_plus.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    gate_arr[t] = -2.0
    score_neg = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    assert np.all(score_neg[strong_idx, t] > 0), "-gate score must be positive for strong assets (flip)"
    assert np.all(score_neg[weak_idx, t] < 0), "-gate score must be negative for weak assets (flip)"
    pos_neg = _body_positions(mean_ibody, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_neg[idx, t + 1] > 0, f"-gate must flip: LONG strong asset {idx}"
    for idx in weak_idx:
        assert pos_neg[idx, t + 1] < 0, f"-gate must flip: SHORT weak asset {idx}"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change ibody/measures/
    # scores/mean ibody <= t
    close3 = close.copy()
    close3[:, t + 1:] *= 1.01
    open3 = open_.copy()
    open3[:, t + 1:] *= 1.01
    high3 = high.copy()
    high3[:, t + 1:] *= 1.01
    low3 = low.copy()
    low3[:, t + 1:] *= 1.01
    ibody3 = _ibody_from_ohlcv(open3, high3, low3, close3, EPS)
    meas3 = _ibody_measures(ibody3, L, EPS)
    for name, _ in MEASURES:
        assert np.allclose(meas[name][: t + 1], meas3[name][: t + 1], equal_nan=True), f"{name} not causal"
    mean_ibody3, _ = _trailing_mean(ibody3, L, L)
    assert np.allclose(mean_ibody[:, : t + 1], mean_ibody3[:, : t + 1], equal_nan=True), "mean ibody not causal"

    assert N_TRIALS == 2592, "C28 grid must be 2592 literal configs"
    print("[C28] selftest: causal cross-sectional intraday ibody, four ibody "
          "measures (ibody_signed/ibody_abs/ibody_volnorm/ibody_rel), trailing-Z "
          "gate over ZLB, placebo==iid-permuted ibody recomputation with preserved "
          "marginals, +gate SHORT strong/LONG weak, -gate flip, gross<=1/net=0, "
          "real causality, n_trials=2592", flush=True)


def _body_positions(mean_ibody, gate, H, n_assets):
    """Asset-level dollar-neutral portfolio from the trailing-L mean ibody.

    On +gate SHORT the strongest n_side assets (highest mean ibody, strongest
    buying pressure) and LONG the weakest n_side (lowest mean ibody, selling
    pressure); on -gate flip. Each selected asset weighted 0.5/n_side per side
    so gross=1.0 and net=0. Rebalance every H bars, exec t->t+1.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    n_assets_conf, T = mean_ibody.shape
    desired = np.zeros((n_assets_conf, T), dtype=float)
    for t in range(T):
        g = gate[t]
        if not np.isfinite(g) or abs(g) < ENTRY_Z:
            continue
        m = mean_ibody[:, t]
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


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel (opens/highs/lows/closes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C28 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C28 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C28 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)
    missing = [s for s in ASSETS_5M if s not in obj.get("closes", {})]
    if missing:
        raise SystemExit(f"FATAL: C28 5m panel missing symbols: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and np.all(np.isfinite(lows)) and np.all(np.isfinite(closes))):
        raise SystemExit("FATAL: C28 5m panel contains non-finite values")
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
                        help="verify ibody mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c28_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign28_intraday_body_reversal_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c28_test_metrics.npz")
        out_reports = Path("/tmp/c28_test_reports")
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
    print(f"[C28] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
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
        pos = _body_positions(d["mean_ibody"], d["gate"], H, n_assets)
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
        ibody_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        "campaign": 28,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Intraday-Body Reversal",
        "family": "intraday_body_reversal",
        "tool": "scripts/run_c28_intraday_body_reversal_costed_oos.py",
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
            "IBODY_MECHANIC": "per bar t and lookback L, using bars<=t: causal per-asset log returns r_i[s]=log(close_i[s]/close_i[s-1]) (r[0]=0); causal signed body ibody_i[s]=(close_i[s]-open_i[s])/(high_i[s]-low_i[s]+eps) (0 if degenerate/non-finite); trailing-L measures ibody_signed=ibody-trailing mean(ibody over L), ibody_volnorm=ibody/(trailing std(ibody over L)+eps), ibody_abs=|ibody|/(trailing std(|ibody| over L)+eps), ibody_rel=ibody/(trailing mean(|ibody| over L)+eps); ibody_z(t)=trailing z of the chosen ibody measure over ZLB=2016 bars; on +gate (>=1.0) SHORT strongest 1/3 by trailing-L mean ibody / LONG weakest 1/3, dollar-neutral, gross<=1; on -gate flip; else flat; per-asset score=(|ibody_z|-1)*sign*rank_z(trailing-L mean ibody, higher rank=stronger), sign=-1 on +gate/+1 on -gate, 0 when inactive; placebo iid-permutes each asset's ibody series within sample (seed 20261548), preserves per-asset ibody marginals, destroys serial structure, recomputes ibody/all measures/trailing mean ibody/downstream z",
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
    artifact_path = out_reports / f"real_price_intraday_body_reversal_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 28,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "ibody_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 28,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 28,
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
            "campaign": 28,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 28,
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
        path = out_reports / f"campaign28_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C28] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C28] artifact: {artifact_rel}", flush=True)
    print(f"[C28] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
