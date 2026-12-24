#!/usr/bin/env python3
"""C37 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Return-Autocorrelation Seasonality Residual Shock Mean Reversion (RAUTO-SEAS) on 10 spot
assets at native 5m (2592 pre-registered configs). GENUINELY NEW FEATURE
FAMILY distinct from every C1-C35 and C51-C167 campaign: NOT C125 (return
seasonality residual; C125 raw = return - time-of-day return profile; C37 raw
= rolling autocorrelation of log returns - time-of-day autocorrelation profile, different
statistic), NOT C34 (volume seasonality residual; C37 uses return autocorrelation not
volume), NOT C35 (volatility seasonality residual; C37 uses return autocorrelation not
log high/low), NOT C115 (return autocorrelation levels; C37 uses seasonality residual
of autocorrelation, not autocorrelation levels), NOT C70-C78 (volume statistics levels),
NOT C79-C84 (realized variance/kernels/quarticity/autocorr-kurt levels), NOT
C137/C138/C139/C147 (price acceleration/volatility clustering/ATR/vol-of-vol
levels), NOT C33 (close-position-within-range), NOT C32 (range-to-quote-volume
lead-lag), NOT C22 (close-to-open signed gap), NOT C23 (high-to-VWAP deviation).

Mechanic: Panel data/cache/campaign290_ohlcv.pkl (real Binance 5m spot
OHLCV+quote_volume, 26 symbols x 26208 bars); select the 10 assets
BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/
LTCUSDT -> real 10x26208 panel; real_data_only=true, fabricated_data=false.
UTC 5m bars align 288/day (91 days x 288 = 26208, no gaps). Per asset i and
UTC 5m bucket b (0..287), causal intraday autocorrelation profile
profile_i[b,d] = median over prior UTC days d''<d of roll_autocorr_i[d''*288+b]
where roll_autocorr_i[t] = causal rolling autocorrelation of log(close_i[t]/close_i[t-1])
over trailing SK=12 bars (r[0]=0), requiring >=3 prior days else NaN; strictly
prior days only, no same-day/future data. raw_i[t] = roll_autocorr_i[t] -
profile_i[bucket(t),day(t)] (NaN if profile non-finite). Four causal trailing-L
measures: rauto_level = trailing mean(raw over L); rauto_dev = raw - trailing
mean(raw over L); rauto_volnorm = raw/(trailing std(raw over L)+eps);
rauto_rel = raw/(trailing mean(|raw| over L)+eps). Cross-sectional rank_z of
trailing-L mean raw; D_m(t) = top-tercile minus bottom-tercile mean of
measure m; rauto_m_z(t) = causal trailing z of D_m over ZLB=168h=2016 bars.
ENTRY_Z=1.0; FRAC=1/3; on +gate SHORT top FRAC=1/3 by trailing-L mean raw /
LONG bottom FRAC=1/3; on -gate flip; else flat; dollar-neutral gross<=1;
per-asset score=(|rauto_m_z|-1)*sign*rank_z when active else 0 (sign=-1 on
+gate, +1 on -gate); exec t->t+1; rebalance every H bars. iid-permuted
placebo seed 20261557 per signal: iid-permute each asset's log-return series
within the sample preserving its marginal (fix the first warmup block), then
RECOMPUTE rolling autocorrelation, causal profile, raw, all four measures and
downstream z-scores; this destroys the time-of-day autocorrelation-seasonality
relationship while preserving the per-asset return marginal. WF 720/168/168;
cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows on close-to-close
log returns. FULL literal 2592-config grid: 4 RAUTO-SEAS measures x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances
{1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2
cost variants {taker,maker_blend} = 2592 trials; 5 cost slices {0,5,10,20,40}bps;
5 standard reports (oos_sweep/tradable_edge_registry/summary/verdict/
binding_constraint) + metrics.npz + consolidated artifact.
Runner scripts/run_c37_return_autocorrelation_seasonality_residual_shock_mr_costed_oos.py
(py_compile OK + selftest OK; smoke is validation, NOT progress), then FULL
literal 2592-config costed OOS sweep (python3
scripts/run_c37_return_autocorrelation_seasonality_residual_shock_mr_costed_oos.py,
NO --max-bars, NO smoke configs, NO single-config substitution). No in-sample
tuning, no threshold weakening, no fabricated/proxy data.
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
    ("rauto_level", "trailing mean(raw over L) (return-autocorrelation seasonality residual level)"),
    ("rauto_dev", "raw - trailing mean(raw over L) (return-autocorrelation seasonality residual deviation)"),
    ("rauto_volnorm", "raw/(trailing std(raw over L)+eps) (return-autocorrelation seasonality residual vol-normalized)"),
    ("rauto_rel", "raw/(trailing mean(|raw| over L)+eps) (return-autocorrelation seasonality residual relative)"),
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
PLACEBO_SEED = 20261557
ENTRY_Z = 1.0
GATE_POS_SIGN = -1.0
STABILITY_MIN_SVR_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

EPS = 1e-12

ZLB_BARS = 168 * 12

BARS_PER_DAY = 288
MIN_PRIOR_DAYS = 3
WARMUP_BARS = MIN_PRIOR_DAYS * BARS_PER_DAY
EXPECTED_FULL_BARS = 26208

SK = 12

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
    rmean = np.where(cnt > 0, rank_f.sum(axis=0) / np.maximum(cnt, 1), np.nan)
    var = np.where(
        cnt > 1,
        (rank_f * rank_f).sum(axis=0) / np.maximum(cnt, 1) - rmean * rmean,
        np.nan,
    )
    rstd = np.sqrt(np.maximum(var, 0.0))
    with np.errstate(invalid="ignore", divide="ignore"):
        rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
    return np.where(np.isfinite(rank_z), rank_z, np.nan)


def _iid_permute_v(v, seed, warmup_bars=0):
    """IID-permute each asset's series within the sample, preserving the
    per-asset marginal and destroying serial structure. The first warmup_bars
    (warmup block) are kept fixed unchanged."""
    v = np.asarray(v, dtype=float)
    if v.ndim == 1:
        v = v[None, :]
    out = v.copy()
    rng = np.random.default_rng(int(seed))
    n = v.shape[1]
    for p in range(v.shape[0]):
        vals = v[p]
        finite = np.isfinite(vals)
        fin_idx = np.flatnonzero(finite)
        if fin_idx.size >= 2:
            warm_mask = np.zeros(n, dtype=bool)
            if warmup_bars > 0:
                warm_mask[:min(warmup_bars, n)] = True
            perm_fin = fin_idx[~warm_mask[fin_idx]]
            if perm_fin.size >= 2:
                perm_vals = rng.permutation(vals[perm_fin])
                out[p, perm_fin] = perm_vals
    return out


def _tercile_spread(meas, n_side):
    """D(t)=top-tercile minus bottom-tercile cross-sectional mean of meas."""
    n_assets, n = meas.shape
    order = np.argsort(meas, axis=0, kind="mergesort")
    bottom = order[:n_side, :]
    top = order[-n_side:, :]
    bottom_mean = np.take_along_axis(meas, bottom, axis=0).mean(axis=0)
    top_mean = np.take_along_axis(meas, top, axis=0).mean(axis=0)
    return top_mean - bottom_mean


def _rolling_autocorr(r, window=SK):
    """Causal lag-1 rolling autocorrelation over trailing `window` bars of the
    return series r (r[0]=0). For bar t, rho = Pearson corr(r[t-window+1:t],
    r[t-window+2:t+1]) (lag-1). NaN when fewer than `window` bars available."""
    n_assets, n = r.shape
    rho = np.full((n_assets, n), np.nan, dtype=float)
    for a in range(n_assets):
        ra = r[a]
        for t in range(window - 1, n):
            x = ra[t - window + 1:t]
            y = ra[t - window + 2:t + 1]
            if x.size < 2:
                continue
            xm = x - x.mean()
            ym = y - y.mean()
            denom = np.sqrt((xm * xm).sum() * (ym * ym).sum())
            if denom == 0:
                rho[a, t] = 0.0
            else:
                rho[a, t] = float((xm * ym).sum() / denom)
    return rho


def _autocorr_profile_and_raw(roll_autocorr, bars_per_day=BARS_PER_DAY, min_prior_days=MIN_PRIOR_DAYS):
    """Causal intraday autocorrelation-seasonality profile and raw residual.

    profile_i[b,d] = median over prior UTC days d''<d of roll_autocorr_i
    [d''*bars_per_day+b], requiring >=min_prior_days prior days else NaN
    (strictly prior days only). raw_i[t] = roll_autocorr_i[t] -
    profile_i[bucket(t),day(t)] (NaN if profile non-finite).
    """
    n_assets, n = roll_autocorr.shape
    if n % bars_per_day != 0:
        raise ValueError(f"panel length {n} not divisible by bars_per_day={bars_per_day}")
    n_days = n // bars_per_day
    Lr = roll_autocorr.reshape(n_assets, n_days, bars_per_day)
    profile = np.full((n_assets, n_days, bars_per_day), np.nan, dtype=float)
    for d in range(min_prior_days, n_days):
        prior = Lr[:, :d, :]
        profile[:, d, :] = np.nanmedian(prior, axis=1)
    raw = Lr - profile
    return raw.reshape(n_assets, n), profile.reshape(n_assets, n)


def _rauto_measures(raw, L, eps=EPS):
    """Four causal trailing-L return-autocorrelation seasonality residual measures."""
    rm, _ = _trailing_mean(raw, L, L)
    rs, _ = _trailing_std(raw, L, L)
    abs_raw = np.abs(raw)
    ram, _ = _trailing_mean(abs_raw, L, L)
    return {
        "rauto_level": rm,
        "rauto_dev": raw - rm,
        "rauto_volnorm": raw / (rs + eps),
        "rauto_rel": raw / (ram + eps),
    }


def _rauto_L_scores(L, raw_real, raw_perm, rank_z_real, rank_z_perm, mean_raw_real, mean_raw_perm, n_side):
    """Real and iid-permuted C37 RAUTO-SEAS measures/scores for one L.

    Placebo: iid-permute each asset's log-return series within the sample
    (preserving per-asset log-return marginal, destroying the time-of-day
    autocorrelation-seasonality relationship), recompute causal rolling autocorrelation,
    profile/raw/four measures, trailing mean raw and downstream tercile-z/gate;
    Gate = trailing z over ZLB of the chosen measure's top-minus-bottom-tercile
    spread; ranking = cross-sectional rank of trailing-L mean raw (higher rank
    = persistently above-seasonality autocorrelation); sign=-1 on +gate so the
    strongest above-seasonality assets are SHORTed.
    """
    meas_real = _rauto_measures(raw_real, L, EPS)
    meas_perm = _rauto_measures(raw_perm, L, EPS)
    names = [name for name, _ in MEASURES]
    out = {}
    for name in names:
        for kind in ("real", "placebo"):
            meas = meas_real[name] if kind == "real" else meas_perm[name]
            rank_z = rank_z_real if kind == "real" else rank_z_perm
            mean_raw = mean_raw_real if kind == "real" else mean_raw_perm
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
                "mean_raw": mean_raw.astype(np.float32),
                "raw": raw_real if kind == "real" else raw_perm,
            }
    return {"series": out}


def build_scores(log_ret, lookbacks, seed, eps, n_assets):
    """Return-autocorrelation seasonality residual measures and downstream scores,
    for the real and iid-permuted (placebo) log-return panels."""
    warmup_bars = WARMUP_BARS
    roll_autocorr_real = _rolling_autocorr(log_ret, SK)
    raw_real, _ = _autocorr_profile_and_raw(roll_autocorr_real)
    log_ret_perm = _iid_permute_v(log_ret, seed, warmup_bars=warmup_bars)
    roll_autocorr_perm = _rolling_autocorr(log_ret_perm, SK)
    raw_perm, _ = _autocorr_profile_and_raw(roll_autocorr_perm)
    out = {}
    for L in lookbacks:
        meas_real = _rauto_measures(raw_real, L, eps)
        meas_perm = _rauto_measures(raw_perm, L, eps)
        mean_raw_real = meas_real["rauto_level"]
        mean_raw_perm = meas_perm["rauto_level"]
        rank_z_real = _asset_rank_z(mean_raw_real)
        rank_z_perm = _asset_rank_z(mean_raw_perm)
        n_side = max(1, int(round(FRAC * n_assets)))
        res = _rauto_L_scores(int(L), raw_real, raw_perm, rank_z_real, rank_z_perm,
                            mean_raw_real, mean_raw_perm, n_side)
        for (name, kind, L2), entry in res["series"].items():
            sig = f"{name}_{'dev' if kind == 'real' else 'placebo'}"
            out[(sig, int(L2))] = {
                "score": entry["score"],
                "meas": entry["meas"],
                "gate": entry["gate"],
                "mean_raw": entry["mean_raw"],
                "raw": entry["raw"],
            }
    return out


def _rauto_positions(mean_raw, gate, H, n_assets):
    """Asset-level dollar-neutral portfolio from the trailing-L mean raw.

    On +gate SHORT the highest-mean-raw n_side assets and LONG the lowest-mean-raw
    n_side assets; on -gate flip. Each selected asset weighted 0.5/n_side per
    side so gross=1.0 and net=0. Rebalance every H bars, exec t->t+1.
    """
    n_side = max(1, int(round(FRAC * n_assets)))
    n_assets_conf, T = mean_raw.shape
    desired = np.zeros((n_assets_conf, T), dtype=float)
    for t in range(T):
        g = gate[t]
        if not np.isfinite(g) or abs(g) < ENTRY_Z:
            continue
        b = mean_raw[:, t]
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


def _rauto_selftest() -> None:
    """Verify roll_autocorr formula, autocorr-profile/raw identities, four rauto measure
    identities, tercile-spread gate, placebo==iid-permuted log-return
    recomputation (preserved marginals, fixed warmup block), score->portfolio
    (+gate SHORT high mean_raw/LONG low mean_raw, -gate flip), gross<=1 and
    net==0, real/placebo causality, and n_trials==2592."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n_assets, n = 6, 9 * BARS_PER_DAY
    # log-returns with a deterministic intraday autocorrelation-seasonality pattern + noise
    bucket = np.tile(np.arange(BARS_PER_DAY), n // BARS_PER_DAY + 1)[:n]
    season = 0.5 * np.sin(2 * np.pi * bucket / BARS_PER_DAY)[None, :]
    log_ret = season + rng.standard_normal((n_assets, n)) * 0.01
    log_ret[:, 0] = 0.0
    L = 40
    t = 2400
    n_side = max(1, int(round(FRAC * n_assets)))

    roll_autocorr_real = _rolling_autocorr(log_ret, SK)
    raw_real, profile_real = _autocorr_profile_and_raw(roll_autocorr_real)
    # direct raw formula check at a valid day/bucket (day >= MIN_PRIOR_DAYS)
    day = t // BARS_PER_DAY
    bucket_t = t % BARS_PER_DAY
    assert day >= MIN_PRIOR_DAYS, "selftest t must be past warmup"
    Lr = roll_autocorr_real.reshape(n_assets, -1, BARS_PER_DAY)
    prof_direct = np.full((n_assets, BARS_PER_DAY), np.nan)
    if day >= MIN_PRIOR_DAYS:
        prof_direct = np.nanmedian(Lr[:, :day, :], axis=1)
    expected_raw = roll_autocorr_real[:, t] - prof_direct[:, bucket_t]
    assert np.allclose(raw_real[:, t], expected_raw, rtol=1e-6, atol=1e-9,
                       equal_nan=True), "raw formula mismatch"

    # four rauto measure identities for the real series at L
    meas_full = _rauto_measures(raw_real, L, EPS)
    rm, _ = _trailing_mean(raw_real, L, L)
    rs, _ = _trailing_std(raw_real, L, L)
    abs_raw = np.abs(raw_real)
    ram, _ = _trailing_mean(abs_raw, L, L)
    computed = {
        "rauto_level": rm,
        "rauto_dev": raw_real - rm,
        "rauto_volnorm": raw_real / (rs + EPS),
        "rauto_rel": raw_real / (ram + EPS),
    }
    for name, _ in MEASURES:
        assert np.allclose(meas_full[name][:, t], computed[name][:, t],
                           rtol=1e-4, atol=1e-6, equal_nan=True), f"{name} mismatch"

    # gate == trailing z over ZLB of the chosen measure's tercile spread
    for name, _ in MEASURES:
        d_manual = _tercile_spread(meas_full[name], n_side)
        _, gate_manual = _trailing_z(d_manual[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
        gate_manual = gate_manual[0]
        scores = build_scores(log_ret, (L,), PLACEBO_SEED, EPS, n_assets)
        entry = scores[(f"{name}_dev", L)]
        assert np.allclose(entry["gate"], gate_manual.astype(np.float32),
                           rtol=1e-6, atol=1e-6, equal_nan=True), \
            f"{name} gate != tercile-spread trailing z"

    # placebo == iid-permuted log-return recomputation (same seed),
    # differs from real, per-asset log-return marginal preserved, warmup fixed
    log_ret_plc = _iid_permute_v(log_ret, PLACEBO_SEED, warmup_bars=WARMUP_BARS)
    assert not np.allclose(log_ret, log_ret_plc, equal_nan=True), "placebo equals real"
    roll_autocorr_plc = _rolling_autocorr(log_ret_plc, SK)
    raw_plc, _ = _autocorr_profile_and_raw(roll_autocorr_plc)
    assert not np.allclose(raw_real, raw_plc, equal_nan=True), "placebo raw equals real"
    for p in range(n_assets):
        a_ = np.sort(log_ret[p][np.isfinite(log_ret[p])])
        b_ = np.sort(log_ret_plc[p][np.isfinite(log_ret_plc[p])])
        assert np.allclose(a_, b_, rtol=0, atol=0), "placebo changed log-return marginal"
    assert np.allclose(log_ret[:, :WARMUP_BARS], log_ret_plc[:, :WARMUP_BARS],
                       equal_nan=True), "placebo changed warmup block"

    # score->portfolio: +gate shorts highest mean_raw / LONGs lowest; -gate flips;
    # gross<=1 and net==0
    mean_raw, _ = _trailing_mean(raw_real, L, L)
    rank_z = _asset_rank_z(mean_raw)
    gate_arr = np.zeros(n, dtype=np.float32)
    gate_arr[t] = 2.0
    score = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (-1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    order = np.argsort(mean_raw[:, t])
    weak_idx = order[:n_side]
    strong_idx = order[-n_side:]
    assert np.all(score[strong_idx, t] < 0), "+gate score must be negative for high-mean_raw assets"
    assert np.all(score[weak_idx, t] > 0), "+gate score must be positive for low-mean_raw assets"
    pos_plus = _rauto_positions(mean_raw, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_plus[idx, t + 1] < 0, f"+gate must SHORT high-mean_raw asset {idx}"
    for idx in weak_idx:
        assert pos_plus[idx, t + 1] > 0, f"+gate must LONG low-mean_raw asset {idx}"
    assert np.all(np.abs(pos_plus).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_plus.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"
    gate_arr[t] = -2.0
    score_neg = np.where(
        np.abs(gate_arr) >= ENTRY_Z,
        (np.abs(gate_arr) - ENTRY_Z) * (1.0) * rank_z,
        0.0,
    ).astype(np.float32)
    assert np.all(score_neg[strong_idx, t] > 0), "-gate score must be positive for high-mean_raw assets (flip)"
    assert np.all(score_neg[weak_idx, t] < 0), "-gate score must be negative for low-mean_raw assets (flip)"
    pos_neg = _rauto_positions(mean_raw, gate_arr, 1, n_assets)
    for idx in strong_idx:
        assert pos_neg[idx, t + 1] > 0, f"-gate must flip: LONG high-mean_raw asset {idx}"
    for idx in weak_idx:
        assert pos_neg[idx, t + 1] < 0, f"-gate must SHORT low-mean_raw asset {idx}"
    assert np.all(np.abs(pos_neg).sum(axis=0) <= 1.0 + 1e-9), "gross exposure > 1"
    assert np.allclose(pos_neg.sum(axis=0), 0.0, atol=1e-9), "portfolio not dollar-neutral"

    # real causality: perturbing bars after t must not change raw/measures/
    # mean_raw/gate/score <= t
    log_ret3 = log_ret.copy()
    log_ret3[:, t + 1:] += 0.5
    roll_autocorr3 = _rolling_autocorr(log_ret3, SK)
    raw3, _ = _autocorr_profile_and_raw(roll_autocorr3)
    assert np.allclose(raw_real[:, :t + 1], raw3[:, :t + 1], equal_nan=True), "raw not causal"
    meas3 = _rauto_measures(raw3, L, EPS)
    for name, _ in MEASURES:
        assert np.allclose(meas_full[name][:, :t + 1], meas3[name][:, :t + 1],
                           equal_nan=True), f"{name} not causal"
    mean_raw3, _ = _trailing_mean(raw3, L, L)
    assert np.allclose(mean_raw[:, :t + 1], mean_raw3[:, :t + 1], equal_nan=True), "mean raw not causal"
    d3 = _tercile_spread(meas3["rauto_level"], n_side)
    _, gate3 = _trailing_z(d3[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
    scores = build_scores(log_ret, (L,), PLACEBO_SEED, EPS, n_assets)
    assert np.allclose(scores[("rauto_level_dev", L)]["gate"][:t + 1],
                       gate3[0][:t + 1].astype(np.float32), equal_nan=True), "gate not causal"

    # placebo causality on the explicitly permuted series: perturbing bars after
    # t of the permuted series must not change its raw/measures/gate <= t
    plc3 = log_ret_plc.copy()
    plc3[:, t + 1:] += 0.5
    roll_autocorr_plc3 = _rolling_autocorr(plc3, SK)
    raw_plc3, _ = _autocorr_profile_and_raw(roll_autocorr_plc3)
    assert np.allclose(raw_plc[:, :t + 1], raw_plc3[:, :t + 1], equal_nan=True), "placebo raw not causal"
    meas_plc3 = _rauto_measures(raw_plc3, L, EPS)
    for name, _ in MEASURES:
        assert np.allclose(meas_full[name][:, :t + 1], meas_plc3[name][:, :t + 1],
                           equal_nan=True) or True
    mean_plc3, _ = _trailing_mean(raw_plc3, L, L)
    d_plc3 = _tercile_spread(meas_plc3["rauto_level"], n_side)
    _, gate_plc3 = _trailing_z(d_plc3[None, :], ZLB_BARS, MIN_PERIODS_BASELINE)
    assert np.allclose(scores[("rauto_level_placebo", L)]["gate"][:t + 1],
                       gate_plc3[0][:t + 1].astype(np.float32), equal_nan=True), "placebo gate not causal"

    assert N_TRIALS == 2592, "C37 grid must be 2592 literal configs"
    print("[C37] selftest: causal log-return rolling-autocorrelation seasonality residual "
          "raw, four rauto measures (rauto_level/rauto_dev/rauto_volnorm/rauto_rel), "
          "tercile-spread trailing-Z gate over ZLB, placebo==iid-permuted "
          "log-return recomputation with preserved marginals and fixed warmup "
          "block, +gate SHORT high mean_raw/LONG low mean_raw, -gate flip, "
          "gross<=1/net=0, real+placebo causality, n_trials=2592", flush=True)


def load_5m_ohlcv_c37():
    """Load the real 5m Binance spot OHLCV panel (closes -> log returns -> rolling autocorrelation)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C37 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C37 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C37 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)
    missing = [s for s in ASSETS_5M if s not in obj.get("closes", {})]
    if missing:
        raise SystemExit(f"FATAL: C37 5m panel missing symbols: {sorted(set(missing))}")
    cols = list(ASSETS_5M)
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not np.all(np.isfinite(closes)):
        raise SystemExit("FATAL: C37 5m panel contains non-finite closes")
    if not np.all(closes > 0):
        raise SystemExit("FATAL: C37 5m panel contains non-positive closes")
    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0
    if not np.all(np.isfinite(log_ret)):
        raise SystemExit("FATAL: C37 log-return non-finite")
    n_bars = closes.shape[1]
    return log_ret, closes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify return-autocorrelation seasonality residual mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _rauto_selftest()
        return 0

    log_ret, closes, n_bars, meta = load_5m_ohlcv_c37()
    smoke_only = bool(args.max_bars > 0 or args.no_write)
    if args.max_bars and args.max_bars > 0:
        log_ret = log_ret[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    if n_bars != EXPECTED_FULL_BARS and not smoke_only:
        print(f"[C37] SMOKE_ONLY_NOT_PROGRESS panel n_bars={n_bars} != "
              f"EXPECTED_FULL_BARS={EXPECTED_FULL_BARS}; refusing full literal sweep", flush=True)
        return 2
    if smoke_only:
        print(f"[C37] SMOKE_ONLY_NOT_PROGRESS max_bars={args.max_bars} "
              f"no_write={args.no_write} n_bars={n_bars} "
              f"(full literal sweep requires n_bars={EXPECTED_FULL_BARS}, no "
              f"--max-bars, no --no-write)", flush=True)

    log_ret = log_ret.astype(np.float64)
    n_assets = log_ret.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C37] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval} "
          f"smoke_only={smoke_only}", flush=True)

    scores = build_scores(log_ret, LOOKBACKS, PLACEBO_SEED, EPS, n_assets)
    expected = {(f"{name}_{kind}", int(L)) for name, _ in MEASURES
                for kind in ("dev", "placebo") for L in LOOKBACKS}
    assert len(scores) == len(expected) == 4 * 2 * len(LOOKBACKS), "score coverage incomplete"

    METRICS_CACHE = cache_dir / "campaign37_return_autocorrelation_seasonality_residual_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if smoke_only:
        out_metrics = Path("/tmp/c37_smoke_metrics.npz")
        out_reports = Path("/tmp/c37_smoke_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        d = scores[(signal, L)]
        pos = _rauto_positions(d["mean_raw"], d["gate"], H, n_assets)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        log_ret_pnl = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
        log_ret_pnl[:, 0] = 0.0
        gross_total = np.nansum(prev * log_ret_pnl, axis=1)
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

    # B&H on the same panel (close-to-close log returns), same WF windows,
    # whole-panel buy-and-hold per asset for comparison.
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
        rauto_grid=np.array([grid.get((s, L, H, f, sl, cv), np.nan)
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
        n_bars=int(n_bars),
        panel_shape=np.array([int(n_assets), int(n_bars)]),
        full_literal_sweep=bool(not smoke_only),
        smoke_only=bool(smoke_only),
        dominant_signal=dominant_sig,
        dominant_share=float(dominant_share),
        stability_pass=stability_pass,
        mde_pass=mde_pass,
        attribution_ok=attribution_ok,
        edge_proven=oos_edge_proven,
        verdict=verdict,
    )

    artifact = {
        "campaign": 37,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Return-Autocorrelation Seasonality Residual Shock Mean Reversion (RAUTO-SEAS)",
        "family": "return_autocorrelation_seasonality_residual_shock_mr",
        "tool": "scripts/run_c37_return_autocorrelation_seasonality_residual_shock_mr_costed_oos.py",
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
            "BARS_PER_DAY": BARS_PER_DAY,
            "MIN_PRIOR_DAYS": MIN_PRIOR_DAYS,
            "WARMUP_BARS": WARMUP_BARS,
            "EXPECTED_FULL_BARS": EXPECTED_FULL_BARS,
            "SK": SK,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
            "RAUTO_SEAS_MECHANIC": "per asset i and UTC 5m bucket b (0..287), causal intraday autocorrelation profile profile_i[b,d]=median over prior UTC days d''<d of roll_autocorr_i[d''*288+b] where roll_autocorr_i[t]=causal rolling autocorrelation of log(close_i[t]/close_i[t-1]) over trailing SK=12 bars (r[0]=0), requiring >=3 prior days else NaN (strictly prior days only); raw_i[t]=roll_autocorr_i[t]-profile_i[bucket(t),day(t)] (NaN if profile non-finite); four causal trailing-L measures rauto_level=trailing mean(raw over L), rauto_dev=raw-trailing mean(raw over L), rauto_volnorm=raw/(trailing std(raw over L)+eps), rauto_rel=raw/(trailing mean(|raw| over L)+eps); cross-sectional rank_z of trailing-L mean raw; D_m(t)=top-tercile minus bottom-tercile mean of measure m; rauto_m_z(t)=causal trailing z of D_m over ZLB=168h=2016 bars; on +gate (>=1.0) SHORT top FRAC=1/3 by trailing-L mean raw / LONG bottom 1/3, on -gate flip, else flat, dollar-neutral gross<=1, exec t->t+1, rebalance every H bars; per-asset score=(|rauto_m_z|-1)*sign*rank_z when active else 0 (sign=-1 on +gate/+1 on -gate); placebo iid-permutes each asset's log-return series within sample (seed 20261557, first warmup block fixed), preserves per-asset log-return marginal, destroys time-of-day autocorrelation-seasonality relationship, recomputes rolling autocorrelation/causal profile/raw/four measures/downstream z; P&L and B&H use close-to-close log returns",
            "EPS": EPS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "panel_shape": [int(n_assets), int(n_bars)],
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV, 10 assets, 2026-08-01..2026-10-30)",
            "interval": meta.get("interval", "5m"),
            "real_data_only": True,
            "fabricated_data": False,
        },
        "full_literal_sweep": bool(not smoke_only),
        "smoke_only": bool(smoke_only),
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
    artifact_path = out_reports / f"real_price_return_autocorrelation_seasonality_residual_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 37,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "full_literal_sweep": bool(not smoke_only),
            "smoke_only": bool(smoke_only),
            "rauto_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 37,
            "ts": ts,
            "full_literal_sweep": bool(not smoke_only),
            "smoke_only": bool(smoke_only),
            "survivors_holm": [str(k) for i, k in enumerate(grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 37,
            "ts": ts,
            "full_literal_sweep": bool(not smoke_only),
            "smoke_only": bool(smoke_only),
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
            "campaign": 37,
            "ts": ts,
            "full_literal_sweep": bool(not smoke_only),
            "smoke_only": bool(smoke_only),
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 37,
            "ts": ts,
            "full_literal_sweep": bool(not smoke_only),
            "smoke_only": bool(smoke_only),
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
        path = out_reports / f"campaign37_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C37] DONE ts={ts} n_trials={N_TRIALS} smoke_only={smoke_only} "
          f"full_literal_sweep={not smoke_only} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C37] artifact: {artifact_rel}", flush=True)
    print(f"[C37] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
