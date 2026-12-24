#!/usr/bin/env python3
"""C69 selftest: pre-registered grid arithmetic, vectorized rolling empirical
copula tail dependence vs an independent naive explicit per-bar reference
(maxdiff < 1e-12 on the well-conditioned trailing region t >= W_COP-1; the
first W_COP-1 bars are 0 in both), aggregation across thresholds, circular-
shift placebo sanity, pure-noise null, NaN policy, determinism, scoring/
positions, and kernel-distinctness vs the C68 rolling dynamic-hedge-ratio
residual (cointegration), C67 rolling higher-moment, C66 volatility-scaled
time-series momentum/reversal, C65 autocorrelation / Ljung-Box Q, C64
cross-asset lead-lag, C61 return-sign run-length, C62 absolute-excursion vol
run-length, and C60 MF-DFA.  Writes no campaign artifacts.  Validation only
-- never campaign progress and never a substitute for the full literal
2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c69_copula_taildep_features.py"
RUNNER = ROOT / "scripts" / "run_c69_copula_taildep_xsec_oos.py"
C68_BUILDER = ROOT / "scripts" / "build_c68_cointegration_features.py"
C67_BUILDER = ROOT / "scripts" / "build_c67_highermoment_features.py"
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


def _rng_walk(n: int, seed: int, arma: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0, 0.0025, size=n)
    if arma:
        for t in range(1, n):
            r[t] += arma * r[t - 1]
    return r


def _naive_tail_dependence(x: np.ndarray, y: np.ndarray, W: int,
                          taus: tuple[float, ...]) -> tuple[np.ndarray, np.ndarray]:
    """Independent naive explicit per-bar reference.  Per bar t with a full
    window [t-W+1, t], empirical quantiles at tau and 1-tau, upper/lower tail
    dependence with 0 on a zero/non-finite basket-tail denominator; first W-1
    bars 0.  Matches the production vectorized implementation."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    T = len(x)
    n_tau = len(taus)
    upper = np.zeros((T, n_tau), dtype=float)
    lower = np.zeros((T, n_tau), dtype=float)
    for t in range(T):
        if t + 1 < W:
            continue
        s = t - W + 1
        xw = x[s:t + 1]
        yw = y[s:t + 1]
        for k, tau in enumerate(taus):
            qx_u = float(np.quantile(xw, tau))
            qy_u = float(np.quantile(yw, tau))
            mu_u = float(np.mean((xw >= qx_u) & (yw >= qy_u)))
            du = float(np.mean(yw >= qy_u))
            upper[t, k] = mu_u / du if du > 0 else 0.0
            qx_l = float(np.quantile(xw, 1.0 - tau))
            qy_l = float(np.quantile(yw, 1.0 - tau))
            mu_l = float(np.mean((xw <= qx_l) & (yw <= qy_l)))
            dl = float(np.mean(yw <= qy_l))
            lower[t, k] = mu_l / dl if dl > 0 else 0.0
    return upper, lower


def _naive_asset_tail(R: np.ndarray, i: int, W: int, taus: tuple[float, ...]) -> dict:
    """Naive reference for _asset_task real aggregations: asset i vs the
    equal-weight other-9 basket, same thresholds/aggregations."""
    R = np.asarray(R, dtype=float)
    x = R[i]
    y = np.mean(np.delete(R, i, axis=0), axis=0)
    upper, lower = _naive_tail_dependence(x, y, W, taus)
    agg = {
        "u_mean": np.mean(upper, axis=1),
        "u_best": np.max(upper, axis=1),
        "u_median": np.median(upper, axis=1),
        "u_min": np.min(upper, axis=1),
        "l_mean": np.mean(lower, axis=1),
        "l_best": np.max(lower, axis=1),
        "l_median": np.median(lower, axis=1),
        "l_min": np.min(lower, axis=1),
    }
    return agg


def _circular_offsets(n_assets: int, n_bars: int, seed: int = 20261464) -> np.ndarray:
    return np.asarray([
        int(np.random.default_rng((seed, int(i))).integers(0, n_bars))
        for i in range(n_assets)
    ], dtype=np.int64)


def main() -> int:
    b = _load(BUILDER, "c69_build")
    r = _load(RUNNER, "c69_runner")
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
    assert all(s.endswith("_dev") for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.PLACEBO_SIGNALS) & set(r.SIGNALS))
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.PLACEBO_FAMILY) == set(r.PLACEBO_SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == set(b.DEV_KEYS)
    assert set(r.PLACEBO_BASE_KEYS) == set(b.PLACEBO_KEYS)
    forbidden = ("skew_", "kurt_", "ac_", "hurst", "dfa", "efficiency", "entropy",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_", "rv_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.W_COP == 256 and b.MIN_WINDOW == 64
    assert tuple(b.TAUS) == (0.90, 0.95, 0.99)
    assert b.PLACEBO_SEED == 20261464
    assert b.SIGNALS_DEV == tuple(k + "_dev" for k in b.DEV_KEYS)
    assert b.SIGNALS_PLACEBO == b.PLACEBO_KEYS
    print("[C69 selftest] grid 2592 / 8 DEV *_dev signals / 4 placebo / copula "
          "W_COP=256 taus 0.90/0.95/0.99 / seed 20261464 OK")

    # ---- vectorized rolling tail dependence vs naive explicit reference ----
    worst = 0.0
    for seed in (21, 22, 23, 24):
        for arma in (0.0, 0.3, 0.7):
            x = _rng_walk(3000, seed, arma)
            y = _rng_walk(3000, seed + 1000, arma)
            got_u, got_l = b._rolling_tail_dependence(x, y, b.W_COP, b.TAUS)
            want_u, want_l = _naive_tail_dependence(x, y, b.W_COP, b.TAUS)
            m = np.isfinite(got_u) & np.isfinite(want_u)
            assert np.array_equal(np.isfinite(got_u), np.isfinite(want_u)), (seed, arma)
            assert np.array_equal(np.isfinite(got_l), np.isfinite(want_l)), (seed, arma)
            assert np.allclose(got_u[:b.W_COP - 1], 0.0) and np.allclose(got_l[:b.W_COP - 1], 0.0)
            mc = m.copy()
            mc[:b.W_COP - 1] = False
            if mc.any():
                worst = max(worst, float(np.max(np.abs(got_u[mc] - want_u[mc]))),
                            float(np.max(np.abs(got_l[mc] - want_l[mc]))))
    assert worst < 1e-12, f"_rolling_tail_dependence maxdiff vs naive = {worst}"
    print(f"[C69 selftest] _rolling_tail_dependence maxdiff vs naive = {worst:.3e}")

    # ---- aggregation across thresholds vs naive ----
    x = _rng_walk(2000, 31, 0.4)
    y = _rng_walk(2000, 32, 0.4)
    upper, lower = b._rolling_tail_dependence(x, y, b.W_COP, b.TAUS)
    agg = b._aggregate_tail(upper, lower)
    nu, nl = _naive_tail_dependence(x, y, b.W_COP, b.TAUS)
    nagg = {
        "u_mean": np.mean(nu, axis=1),
        "u_best": np.max(nu, axis=1),
        "u_median": np.median(nu, axis=1),
        "u_min": np.min(nu, axis=1),
        "l_mean": np.mean(nl, axis=1),
        "l_best": np.max(nl, axis=1),
        "l_median": np.median(nl, axis=1),
        "l_min": np.min(nl, axis=1),
    }
    for k, v in agg.items():
        assert np.allclose(v, nagg[k], equal_nan=True), k
    pl = b._placebo_aggregate(agg)
    assert set(pl) == set(b.PLACEBO_KEYS)
    assert np.array_equal(pl["p_u_mean"], agg["u_mean"])
    assert np.array_equal(pl["p_u_best"], agg["u_best"])
    assert np.array_equal(pl["p_l_mean"], agg["l_mean"])
    assert np.array_equal(pl["p_l_best"], agg["l_best"])
    print("[C69 selftest] threshold aggregations + placebo mapping vs naive OK")

    # ---- full per-asset features: shapes, NaNs, determinism, placebo ----
    n_assets, T = 3, 6000
    R = np.empty((n_assets, T), dtype=np.float64)
    offsets = _circular_offsets(n_assets, T)
    for i in range(n_assets):
        R[i] = _rng_walk(T, 100 + i, arma=0.25)
    i1, real1, placebo1 = b._asset_task((0, R, offsets))
    i2, real2, placebo2 = b._asset_task((0, R, offsets))
    assert i1 == 0
    for k in b.DEV_KEYS:
        assert real1[k].shape == (T,)
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.isfinite(real1[k]).mean() > 0.5, k
        assert np.all(real1[k][:b.W_COP - 1] == 0.0), k
    for k in b.PLACEBO_KEYS:
        assert placebo1[k].shape == (T,)
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(placebo1[k]).mean() > 0.5, k
    naive0 = _naive_asset_tail(R, 0, b.W_COP, b.TAUS)
    for k in b.DEV_KEYS:
        mc = np.isfinite(real1[k]) & np.isfinite(naive0[k])
        mc[:b.W_COP - 1] = False
        if mc.any():
            assert float(np.max(np.abs(real1[k][mc] - naive0[k][mc]))) < 1e-12, k
    assert not np.allclose(real1["u_mean"], placebo1["p_u_mean"])
    print("[C69 selftest] full _asset_task shapes/NaNs/determinism/naive equality OK")

    # ---- circular-shift placebo destroys cross-asset structure on independent series ----
    indep = np.vstack([_rng_walk(200000, 500 + i) for i in range(4)])
    real_agg = b._asset_task((0, indep, _circular_offsets(4, 200000)))[1]
    pl_offsets = _circular_offsets(4, 200000)
    placebo_agg = b._asset_task((0, indep, pl_offsets))[2]
    for pk, rk in zip(b.PLACEBO_KEYS, ("u_mean", "u_best", "l_mean", "l_best")):
        assert np.isfinite(np.nanmean(real_agg[rk])), pk
        assert np.isfinite(np.nanmean(placebo_agg[pk])), pk
        assert abs(float(np.nanmean(real_agg[rk]) - np.nanmean(placebo_agg[pk]))) < 0.1, pk
    print("[C69 selftest] independent-series copula placebo sanity OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261464)
    synth = rng2.normal(0.0, 0.0025, size=(4, 4000))
    synth[:, 1:] += 0.15 * synth[:, :-1]
    bucket = (np.arange(4000) // 300) % (7 * 288)
    underlying = {
        "real": {k: synth.copy() for k in b.DEV_KEYS},
        "placebo": {k: np.roll(synth, 1, axis=1) for k in b.PLACEBO_KEYS},
    }
    scores = r.build_scores(underlying, bucket)
    assert len(scores) == (len(r.SIGNALS) + len(r.PLACEBO_SIGNALS)) * len(r.LOOKBACKS) == 72
    for key, v in scores.items():
        assert v.shape == (4, 4000), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_scores(underlying, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("u_mean_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C69 selftest] build_scores 72 panels / positions / determinism OK")

    # ---- kernel distinctness vs C68/C67/C66/C65/C64/C61/C62/C60 ----
    zwin = _rng_walk(4096, 777, arma=0.4)
    y = np.cumsum(zwin)[-1024:]
    Rl = np.vstack([zwin, _rng_walk(4096, 888, 0.0), _rng_walk(4096, 999, 0.0),
                    _rng_walk(4096, 1111, 0.0)])
    offsets = _circular_offsets(4, 4096)
    _, c69_real, _ = b._asset_task((0, Rl, offsets))
    c69_tail = float(np.nanmean(c69_real["u_mean"][b.W_COP - 1:]))
    c68_rv = float(np.nanmean(
        c68b._aggregate_asset(Rl, offsets, 0, (c68b.W_LONG,))["rv_long_mean"][c68b.W_LONG - 1:]))
    c67_skew = float(np.nanmean(c67b._highermoment_bases(zwin)["skew_short"][b.W_COP - 1:]))
    c67_kurt = float(np.nanmean(c67b._highermoment_bases(zwin)["kurt_long"][b.W_COP - 1:]))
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
    dfa_h2 = c60._dfa_measures_window(y, (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]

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
            R = cums.max(axis=1) - cums.min(axis=1)
            S = blocks.std(axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                rs = np.where((S > 0) & np.isfinite(S) & np.isfinite(R) & (R > 0),
                              R / np.maximum(S, 1e-300), np.nan)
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

    rs_hurst = _rs_hurst_window(y, (4, 8, 16, 32, 64))
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(c69_tail)
    assert np.isfinite(c68_rv) and np.isfinite(c67_skew) and np.isfinite(c67_kurt)
    assert np.isfinite(tsmom2) and np.isfinite(ac2)
    assert np.isfinite(ll2) and np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    for other, name in ((c68_rv, "c68_rv_long_mean"), (tsmom2, "c66_mom_short"),
                        (ac2, "c65_ac_2"), (ll2, "c64_ll_2"),
                        (c61_persist, "c61_rl_u15_persist"),
                        (c62_persist, "c62_vr_u15"), (rs_hurst, "rs_hurst"),
                        (dfa_h2, "dfa_h2"), (eff, "efficiency"),
                        (c67_skew, "c67_skew_short"), (c67_kurt, "c67_kurt_long")):
        assert abs(c69_tail - other) > 1e-6, (c69_tail, other, name)
    print(f"[C69 selftest] kernel distinctness: c69_tail_mean={c69_tail:.6f} "
          f"c68_rv_long_mean={c68_rv:.6f} c67_skew_short={c67_skew:.6f} "
          f"c67_kurt_long={c67_kurt:.6f} c66_mom_short={tsmom2:.6f} "
          f"c65_ac_2={ac2:.6f} c64_ll_2={ll2:.6f} "
          f"c61_rl_u15_persist={c61_persist:.6f} c62_vr_u15={c62_persist:.6f} "
          f"rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C69 SELFTEST OK: 2592-config grid, naive rolling copula tail dependence "
          "maxdiff<1e-12, aggregations/placebo mapping, independent-series placebo "
          "sanity, NaN policy, determinism, scoring, kernel distinctness vs "
          "C68/C67/C66/C65/C64/C61/C62/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())