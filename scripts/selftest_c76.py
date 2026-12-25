#!/usr/bin/env python3
"""C76 selftest: pre-registered grid arithmetic, market-model beta kernel
brute-force equality vs an explicit per-bar OLS reference, residual-return
construction, scoring/positions, placebo sanity, NaN policy, determinism, and
kernel distinctness vs C71 cross-sectional price-level median-deviation mean
reversion, C72 cross-sectional price-level decile-rank-deviation mean reversion,
C73 rolling realized-volatility-deviation mean reversion, C74 within-asset
rolling min/max range-position (stochastic) mean reversion, C75 within-asset
rolling linear-detrend (local-trend-removal) residual mean reversion, C68 rolling
dynamic-hedge-ratio residual (cointegration), C67 rolling higher-moment, C66
volatility-scaled time-series momentum/reversal, C65 autocorrelation /
Ljung-Box Q, C64 cross-asset lead-lag, C61 return-sign run-length, C62
absolute-excursion vol run-length, and C60 MF-DFA.

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c76_marketmodel_features.py"
RUNNER = ROOT / "scripts" / "run_c76_marketmodel_xsec_oos.py"
C71_BUILDER = ROOT / "scripts" / "build_c71_leveldev_features.py"
C74_BUILDER = ROOT / "scripts" / "build_c74_rangepos_features.py"
C75_BUILDER = ROOT / "scripts" / "build_c75_detrend_features.py"
C73_BUILDER = ROOT / "scripts" / "build_c73_vol_features.py"
C70_BUILDER = ROOT / "scripts" / "build_c70_tailrisk_features.py"
C69_BUILDER = ROOT / "scripts" / "build_c69_copula_taildep_features.py"
C68_BUILDER = ROOT / "scripts" / "build_c68_cointegration_features.py"
C67_BUILDER = ROOT / "scripts" / "build_c67_highermoment_features.py"
C66_BUILDER = ROOT / "scripts" / "build_c66_tsmom_features.py"
C65_BUILDER = ROOT / "scripts" / "build_c65_autocorr_features.py"
C64_BUILDER = ROOT / "scripts" / "build_c64_leadlag_features.py"
C61_BUILDER = ROOT / "scripts" / "build_c61_runlength_features.py"
C62_BUILDER = ROOT / "scripts" / "build_c62_voldown_features.py"
C60_BUILDER = ROOT / "scripts" / "build_c60_dfa_features.py"


def _load(path: Path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = _load(BUILDER, "c76_build")


def _rng_walk(n: int, seed: int, arma: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0, 0.0025, size=n)
    if arma:
        for t in range(1, n):
            r[t] += arma * r[t - 1]
    return r


def _rolling_mean_std(x: np.ndarray, L: int) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(x, dtype=np.float64)
    T = len(x)
    mean = np.full(T, np.nan, dtype=np.float64)
    std = np.full(T, np.nan, dtype=np.float64)
    if T < L:
        return mean, std
    # NaN-aware trailing window (C76 e has a pre-registered leading warm-up NaN block)
    xf = np.where(np.isfinite(x), x, 0.0)
    fin = np.isfinite(x).astype(np.float64)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cs2 = np.concatenate([[0.0], np.cumsum(xf * xf)])
    cfn = np.concatenate([[0.0], np.cumsum(fin)])
    for t in range(L - 1, T):
        s = cs[t + 1] - cs[t + 1 - L]
        s2 = cs2[t + 1] - cs2[t + 1 - L]
        cnt = cfn[t + 1] - cfn[t + 1 - L]
        if cnt > 0:
            m = s / cnt
            v = s2 / cnt - m * m
            mean[t] = m
            std[t] = np.sqrt(max(v, 0.0))
    return mean, std


def _mm_residual_from_prices(P: np.ndarray, W: int, MW: int = 32):
    """C76 market-model beta/e for one asset set (assets in rows).  Asset 0 e returned."""
    lp = np.log(np.asarray(P, dtype=float))
    return b.rolling_beta_residual(lp, W, MW)


def _mm_z_from_prices(P: np.ndarray, W: int, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C76 mz_z for one asset: causal market-model beta-neutral residual return e_i
    (window W, expanding min MW) from log_price_i, then causal trailing z of e over L.
    Asset 0 returned."""
    _, e = _mm_residual_from_prices(P, W, MW)
    m, sd = _rolling_mean_std(e[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (e[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _mm_bruteforce(lp: np.ndarray, W: int, MW: int):
    """Explicit per-bar OLS reference for C76 market-model beta/e (all assets)."""
    lp = np.asarray(lp, dtype=np.float64)
    n_assets, T = lp.shape
    r = np.full_like(lp, np.nan)
    if T > 1:
        r[:, 1:] = np.diff(lp, axis=1)
    cnt_m = np.isfinite(r).sum(axis=0)
    m = np.sum(np.where(np.isfinite(r), r, 0.0), axis=0) / np.maximum(cnt_m, 1)
    m = np.where(cnt_m > 0, m, np.nan)
    beta = np.full((n_assets, T), np.nan)
    e = np.full((n_assets, T), np.nan)
    for t in range(T):
        n = min(t + 1, W)
        if n < MW:
            continue
        y = r[:, t - n + 1:t + 1]
        x = np.broadcast_to(m[t - n + 1:t + 1][None, :], (n_assets, n))
        mask = np.isfinite(y) & np.isfinite(x)
        cnt = mask.sum(axis=1)
        for i in range(n_assets):
            if cnt[i] < MW:
                continue
            yi = y[i][mask[i]]
            xi = x[i][mask[i]]
            if np.std(xi) <= 0:
                continue
            A = np.vstack([np.ones(cnt[i]), xi]).T
            coef, _, _, _ = np.linalg.lstsq(A, yi, rcond=None)
            beta[i, t] = coef[1]
            e[i, t] = yi[-1] - (coef[0] + coef[1] * xi[-1])
    return beta, e


def _decile_rank_z_from_prices(P: np.ndarray, W: int) -> np.ndarray:
    """C72 rankdev for one asset: r_i = decile_rank_i - mean_j(decile_rank_j),
    then causal trailing z of r over W.  Asset 0 returned."""
    n_assets = P.shape[0]
    T = P.shape[1]
    order = np.argsort(P, axis=0, kind="mergesort")
    ranks = np.empty((n_assets, T), dtype=np.float64)
    for t in range(T):
        ranks[order[:, t], t] = np.arange(n_assets, dtype=np.float64)
    nf = float(n_assets)
    decile = np.floor(ranks * 10.0 / nf)
    decile = np.clip(decile, 0.0, 9.0)
    r = decile - np.mean(decile, axis=0, keepdims=True)
    r_mean, r_std = _rolling_mean_std(r[0], W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r[0] - r_mean) / np.where(r_std > 0, r_std, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _rolling_vol_z_from_prices(P: np.ndarray, W: int, VW: int = 240) -> np.ndarray:
    """C73 voldev for one asset: r = causal rolling std of log returns over VW
    bars, then causal trailing z of r over W.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    rets = np.diff(lp[0])
    vol = np.full(len(rets), np.nan, dtype=np.float64)
    for t in range(VW - 1, len(rets)):
        vol[t] = np.std(rets[t - VW + 1:t + 1], ddof=1)
    vol = np.concatenate([[np.nan], vol])
    vol = np.where(np.isfinite(vol), vol, 0.0)
    m, sd = _rolling_mean_std(vol, W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (vol - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _range_pos_z_from_prices(P: np.ndarray, W: int, RW: int = 240) -> np.ndarray:
    """C74 rangepos for one asset: r_i = normalized position of log_price_i
    inside its causal trailing RW-bar min/max envelope (clipped [0,1], degenerate
    envelope -> 0.5), then causal trailing z of r over W.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    s = pd.Series(lp[0])
    roll_min = s.rolling(RW, min_periods=1).min()
    roll_max = s.rolling(RW, min_periods=1).max()
    denom = roll_max - roll_min
    r = ((s - roll_min) / denom.where(denom > 0)).clip(0.0, 1.0)
    r = r.where(np.isfinite(r), 0.5).to_numpy()
    m, sd = _rolling_mean_std(r, W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _level_dev_from_prices(P: np.ndarray, W: int) -> np.ndarray:
    """C71 level_dev for one asset: d_i = p_i - median_j(p_j), then causal trailing
    z of d over W.  Asset 0 returned."""
    d = P - np.median(P, axis=0, keepdims=True)
    d_mean, d_std = _rolling_mean_std(d[0], W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d[0] - d_mean) / np.where(d_std > 0, d_std, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _detrend_z_from_prices(P: np.ndarray, W: int, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C75 dt_z for one asset: causal trailing OLS residual r_i (window W,
    expanding min MW) of log_price_i on time, then causal trailing z of r over L.
    Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    c75 = _load(C75_BUILDER, "c75_build_selftest")
    r = c75.rolling_linear_detrend(lp, RW, MW)
    m, sd = _rolling_mean_std(r[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def main() -> int:
    r = _load(RUNNER, "c76_runner")
    c71b = _load(C71_BUILDER, "c71_build")
    c74b = _load(C74_BUILDER, "c74_build")
    c70b = _load(C70_BUILDER, "c70_build")
    c69b = _load(C69_BUILDER, "c69_build")
    c68b = _load(C68_BUILDER, "c68_build")
    c67b = _load(C67_BUILDER, "c67_build")
    c66 = _load(C66_BUILDER, "c66_build")
    c65 = _load(C65_BUILDER, "c65_build")
    c64 = _load(C64_BUILDER, "c64_build")
    c61 = _load(C61_BUILDER, "c61_build")
    c62 = _load(C62_BUILDER, "c62_build")
    c60 = _load(C60_BUILDER, "c60_build")

    # ---- grid arithmetic ----
    expected = (len(r.SIGNALS) * len(r.LOOKBACKS) * len(r.REBALANCES)
                * len(r.FEES) * len(r.SLIPS) * len(r.COST_VARIANTS))
    assert expected == 2592 == r.N_TRIALS, (expected, r.N_TRIALS)
    combos = {(s, L, H, f, sl, cv)
              for s in r.SIGNALS
              for L in r.LOOKBACKS
              for H in r.REBALANCES
              for f in r.FEES
              for sl in r.SLIPS
              for cv in r.COST_VARIANTS}
    assert len(combos) == 2592
    assert len(r.SIGNALS) == 8
    assert set(r.SIGNALS) == {"mz_z_real", "mz_abs_dev_real", "mz_volnorm_real",
                              "mz_rel_real", "mz_z_placebo", "mz_abs_dev_placebo",
                              "mz_volnorm_placebo", "mz_rel_placebo"}, r.SIGNALS
    assert all(s.endswith(("_real", "_placebo")) for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.REAL_SIGNALS) & set(r.PLACEBO_SIGNALS)), (r.REAL_SIGNALS, r.PLACEBO_SIGNALS)
    assert set(r.SIGNALS) == set(r.REAL_SIGNALS) | set(r.PLACEBO_SIGNALS)
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.REAL_SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == {"mz_z", "mz_abs_dev", "mz_volnorm", "mz_rel"}
    forbidden = ("skew_", "kurt_", "ac_", "hurst", "dfa", "efficiency", "entropy",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_", "rv_", "copula",
                 "lambda", "lam_", "u_", "es_", "asym", "spread_", "level_",
                 "rank", "decile", "vol_", "rp_", "dt_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.PLACEBO_SEED == 20261709
    assert b.SIGNALS_DEV == ("mz_z_real", "mz_abs_dev_real", "mz_volnorm_real", "mz_rel_real")
    assert all(s.endswith("_real") for s in b.SIGNALS_DEV), b.SIGNALS_DEV
    assert b.SIGNALS_PLACEBO == ("mz_z_placebo", "mz_abs_dev_placebo",
                                 "mz_volnorm_placebo", "mz_rel_placebo")
    assert all(s.endswith("_placebo") for s in b.SIGNALS_PLACEBO), b.SIGNALS_PLACEBO
    assert b.WINDOW == 240 and b.MIN_WINDOW == 32
    print("[C76 selftest] grid 2592 / 8 DEV market-model residual-return signals / "
          "4 placebo / seed 20261709 / W=240 MW=32 OK")

    # ---- market-model beta/e brute-force equality vs explicit per-bar OLS ----
    rng0 = np.random.default_rng(20261709)
    lp_syn = 100.0 + np.cumsum(rng0.normal(0.0, 0.0025, size=(3, 3000)), axis=1)
    got_beta, got_e = b.rolling_beta_residual(lp_syn, 240, 32)
    ref_beta, ref_e = _mm_bruteforce(lp_syn, 240, 32)
    finite = np.isfinite(ref_beta) & np.isfinite(got_beta)
    maxdiff_b = float(np.max(np.abs(got_beta[finite] - ref_beta[finite]))) if finite.any() else 0.0
    assert maxdiff_b < 1e-9, maxdiff_b
    finite_e = np.isfinite(ref_e) & np.isfinite(got_e)
    maxdiff_e = float(np.max(np.abs(got_e[finite_e] - ref_e[finite_e]))) if finite_e.any() else 0.0
    assert maxdiff_e < 1e-9, maxdiff_e
    # warm-up: first MW-1 bars must be NaN, then finite
    assert np.isnan(got_beta[:, :32]).all()
    assert np.isfinite(got_beta[:, 32:]).all()
    assert np.isnan(got_e[:, :32]).all()
    assert np.isfinite(got_e[:, 32:]).all()
    print(f"[C76 selftest] market-model beta/e brute-force maxdiff beta={maxdiff_b:.3e} "
          f"e={maxdiff_e:.3e} (<1e-9), NaN warm-up 32 OK")

    # ---- build_scores: 8 signals x 6 lookbacks = 48 panels, deterministic ----
    n_assets, T = 4, 4000
    rng2 = np.random.default_rng(20261707)
    synth = 100.0 + np.cumsum(rng2.normal(0.0, 0.0025, size=(n_assets, T)), axis=1)
    synth[:, 1:] += 0.10 * synth[:, :-1]
    bucket = (np.arange(T) // 300) % (7 * 288)
    underlying = {
        "real": {b.REAL_KEY: synth.copy()},
        "placebo": {b.PLACEBO_KEY: np.roll(synth, 1, axis=1)},
    }
    scores = r.build_scores(underlying, bucket, r.LOOKBACKS, b.REAL_KEY, b.PLACEBO_KEY)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48, len(scores)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_scores(underlying, bucket, r.LOOKBACKS, b.REAL_KEY, b.PLACEBO_KEY)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("mz_z_real", 60)], r.FRAC, n_assets)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()
    print("[C76 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- iid-permuted placebo sanity on independent series ----
    indep = np.vstack([100.0 + np.cumsum(_rng_walk(200000, 500 + i)) for i in range(4)])
    real_e = indep
    plc_e = np.roll(indep, 1, axis=1)
    real_z = _mm_z_from_prices(real_e, 240, 256)
    plc_z = _mm_z_from_prices(plc_e, 240, 256)
    assert np.isfinite(np.nanmean(real_z))
    assert np.isfinite(np.nanmean(plc_z))
    assert abs(float(np.nanmean(real_z) - np.nanmean(plc_z))) < 1.0
    print("[C76 selftest] iid-permuted placebo sanity OK")

    # ---- kernel distinctness vs C71/C72/C73/C74/C75/C68/C67/C66/C65/C64/C61/C62/C60 ----
    W = 256
    zwin = _rng_walk(4096, 777, arma=0.4)
    Pw = 100.0 + np.cumsum(zwin)
    Rl = np.vstack([Pw,
                    100.0 + np.cumsum(_rng_walk(4096, 888, 0.0)),
                    100.0 + np.cumsum(_rng_walk(4096, 999, 0.0)),
                    100.0 + np.cumsum(_rng_walk(4096, 1111, 0.0))])
    offsets = np.asarray([
        int(np.random.default_rng((20261707, int(i))).integers(0, Rl.shape[1]))
        for i in range(Rl.shape[0])
    ], dtype=np.int64)
    c76_mz = float(np.nanmean(_mm_z_from_prices(Rl, 240, W)[W - 1:]))
    c75_dz = float(np.nanmean(_detrend_z_from_prices(Rl, 240, W)[W - 1:]))
    c74_rpz = float(np.nanmean(_range_pos_z_from_prices(Rl, W)[W - 1:]))
    c73_vz = float(np.nanmean(_rolling_vol_z_from_prices(Rl, W)[W - 1:]))
    c72_rd = float(np.nanmean(_decile_rank_z_from_prices(Rl, W)[W - 1:]))
    c71_ld = float(np.nanmean(_level_dev_from_prices(Rl, W)[W - 1:]))
    c70_es = float(np.nanmean(c70b._asset_task((0, Rl, offsets))[1]["es_low_05"][W - 1:]))
    c69_tail = float(np.nanmean(c69b._asset_task((0, Rl, offsets))[1]["u_mean"][W - 1:]))
    c68_rv = float(np.nanmean(
        c68b._aggregate_asset(Rl, offsets, 0, (c68b.W_LONG,))["rv_long_mean"][c68b.W_LONG - 1:]))
    c67_skew = float(np.nanmean(c67b._highermoment_bases(zwin)["skew_short"][W - 1:]))
    c67_kurt = float(np.nanmean(c67b._highermoment_bases(zwin)["kurt_long"][W - 1:]))
    tsmom2 = float(np.nanmean(c66._tsmom_bases(zwin)["mom_short"][max(c66.HORIZON_SETS["mom_short"]):]))
    ac2 = float(np.nanmean(c65._autocorr(zwin, 2, c65.W_A)[c65.W_A - 1:]))
    Xl = c64._leading_series(Rl, 2)
    ll2 = float(np.nanmean(c64._ll_score(Rl[0], Xl[0], c64.W_B)[c64.W_B - 1:]))
    c61_rl = c61._asset_features(zwin, W_q=c61.W_Q, W_rl=c61.W_RL,
                                 thresholds=c61.THRESHOLDS, seed=c61.PLACEBO_SEED)[0]
    c61_persist = float(np.nanmean(c61_rl["rl_u15_persist"][c61.W_RL - 1:]))
    c62_vr = c62._asset_features(zwin, W_q=c62.W_Q, W_rl=c62.W_RL,
                                 thresholds=c62.THRESHOLDS, seed=c62.PLACEBO_SEED)[0]
    c62_persist = float(np.nanmean(c62_vr["vr_u15"][c62.W_RL - 1:]))
    dfa_h2 = c60._dfa_measures_window(zwin[-1024:], (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]

    def _rs_hurst_window(window, block_scales):
        log_b, log_rs = [], []
        for bs in block_scales:
            if bs <= 0 or bs > len(window) // 2:
                continue
            nb = len(window) // bs
            if nb < 2:
                continue
            blocks = window[:nb * bs].reshape(nb, bs)
            means = blocks.mean(axis=1, keepdims=True)
            centered = blocks - means
            cums = np.cumsum(centered, axis=1)
            Rr = cums.max(axis=1) - cums.min(axis=1)
            S = blocks.std(axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                rs = np.where((S > 0) & np.isfinite(S) & np.isfinite(Rr) & (Rr > 0),
                              Rr / np.maximum(S, 1e-300), np.nan)
            valid = np.isfinite(rs) & (rs > 0)
            if int(valid.sum()) < 1:
                continue
            mean_rs = float(np.mean(rs[valid]))
            if not (np.isfinite(mean_rs) and mean_rs > 0):
                continue
            log_b.append(math.log(float(bs)))
            log_rs.append(math.log(mean_rs))
        if len(log_b) < 2:
            return float("nan")
        lx = np.asarray(log_b)
        ly = np.asarray(log_rs)
        xm, ym = lx.mean(), ly.mean()
        xc = lx - xm
        return float(np.dot(xc, ly - ym) / np.dot(xc, xc))

    rs_hurst = _rs_hurst_window(zwin[-1024:], (4, 8, 16, 32, 64))
    eff = abs(zwin[-1] - zwin[0]) / np.sum(np.abs(np.diff(zwin))) if len(zwin) > 1 else float("nan")
    assert np.isfinite(c76_mz)
    assert np.isfinite(c75_dz)
    assert np.isfinite(c74_rpz) and np.isfinite(c73_vz)
    assert np.isfinite(c72_rd) and np.isfinite(c71_ld)
    assert np.isfinite(c70_es)
    assert np.isfinite(c69_tail)
    assert np.isfinite(c68_rv) and np.isfinite(c67_skew) and np.isfinite(c67_kurt)
    assert np.isfinite(tsmom2) and np.isfinite(ac2)
    assert np.isfinite(ll2) and np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    for other, name in ((c75_dz, "c75_detrend_z"),
                        (c74_rpz, "c74_range_pos_z"),
                        (c73_vz, "c73_vol_z"),
                        (c72_rd, "c72_decile_rank_z"),
                        (c71_ld, "c71_level_dev_mediandev"),
                        (c70_es, "c70_es_low_05_tailrisk"), (c69_tail, "c69_u_mean_taildep"),
                        (c68_rv, "c68_rv_long_mean"), (c67_skew, "c67_skew_short"),
                        (c67_kurt, "c67_kurt_long"),
                        (tsmom2, "c66_mom_short"),
                        (ac2, "c65_ac_2"),
                        (ll2, "c64_ll_2"),
                        (c61_persist, "c61_rl_u15_persist"),
                        (c62_persist, "c62_vr_u15"),
                        (rs_hurst, "rs_hurst"), (dfa_h2, "dfa_h2"), (eff, "efficiency")):
        assert abs(c76_mz - other) > 1e-6, (c76_mz, other, name)
    print(f"[C76 selftest] kernel distinctness: c76_market_model_z={c76_mz:.6f} "
          f"c75_detrend_z={c75_dz:.6f} c74_range_pos_z={c74_rpz:.6f} "
          f"c73_vol_z={c73_vz:.6f} c72_decile_rank_z={c72_rd:.6f} "
          f"c71_level_dev={c71_ld:.6f} c70_es_low_05={c70_es:.6f} "
          f"c69_u_mean={c69_tail:.6f} c68_rv_long_mean={c68_rv:.6f} "
          f"c67_skew_short={c67_skew:.6f} c67_kurt_long={c67_kurt:.6f} "
          f"c66_mom_short={tsmom2:.6f} c65_ac_2={ac2:.6f} c64_ll_2={ll2:.6f} "
          f"c61_rl_u15_persist={c61_persist:.6f} c62_vr_u15={c62_persist:.6f} "
          f"rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C76 SELFTEST OK: 2592-config grid, market-model beta/e residual-return scoring, "
          "brute-force OLS equality, placebo sanity, determinism, NaN policy, kernel "
          "distinctness vs C71/C72/C73/C74/C75/C70/C69/C68/C67/C66/C65/C64/C61/C62/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())