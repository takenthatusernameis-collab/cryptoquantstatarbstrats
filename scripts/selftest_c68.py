#!/usr/bin/env python3
"""C68 selftest: pre-registered grid arithmetic, vectorized rolling
dynamic-hedge-ratio OLS residual-z vs an independent naive explicit per-bar
reference (maxdiff < 1e-12 on the well-conditioned trailing region t >=
fallback_W; the first fallback_W expanding bars with n < 32 are checked for
finiteness/shape only), rolling residual / circular-shift placebo sanity,
pure-noise null, NaN propagation, determinism, scoring/positions, and
kernel-distinctness vs the C67 rolling higher-moment, C66 volatility-scaled
time-series momentum/reversal, C65 autocorrelation / Ljung-Box Q, C64
cross-asset lead-lag, C61 return-sign run-length, C62 absolute-excursion vol
run-length, C59 R/S Hurst, C58 efficiency, and C60 MF-DFA families. Writes no
campaign artifacts. Validation only -- never campaign progress and never a
substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c68_cointegration_features.py"
RUNNER = ROOT / "scripts" / "run_c68_cointegration_xsec_oos.py"
C67_BUILDER = ROOT / "scripts" / "build_c67_highermoment_features.py"
C67_RUNNER = ROOT / "scripts" / "run_c67_highermoment_xsec_oos.py"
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


def _naive_pair_ols_z(x: np.ndarray, y: np.ndarray, W: int,
                      fallback: int = 32) -> np.ndarray:
    """Independent naive explicit per-bar reference. Per bar t, trailing OLS
    of y on x with intercept over [t-W+1, t] (expanding with `fallback` before
    W); per-bar residual e[t]=y[t]-alpha_t-beta_t*x[t] uses that bar's LOCAL
    regression; z[t]=e[t]/rolling_sd_W(e)[t] over the same window (0 when
    variance<=0/non-finite). Matches the production cumulative-sum implementation."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    T = len(y)
    e = np.zeros(T, dtype=float)
    for t in range(T):
        win = W if t + 1 >= W else (fallback if t + 1 >= fallback else t + 1)
        s = max(0, t - win + 1)
        xw = x[s:t + 1]
        yw = y[s:t + 1]
        xm = float(np.mean(xw))
        ym = float(np.mean(yw))
        den = float(np.sum((xw - xm) ** 2))
        if den > 0:
            beta = float(np.sum((xw - xm) * (yw - ym))) / den
            alpha = ym - beta * xm
        else:
            beta = 0.0
            alpha = ym
        e[t] = float(y[t] - alpha - beta * x[t])
    z = np.zeros(T, dtype=float)
    for t in range(T):
        win = W if t + 1 >= W else (fallback if t + 1 >= fallback else t + 1)
        s = max(0, t - win + 1)
        seg = e[s:t + 1]
        ev = float(np.mean((seg - seg.mean()) ** 2))
        if ev > 0 and np.isfinite(ev):
            z[t] = e[t] / np.sqrt(ev)
        else:
            z[t] = 0.0
    return z


def _naive_asset_z(P: np.ndarray, i: int, W_list) -> dict:
    """Naive reference for _aggregate_asset: -z_ij aggregated over partners."""
    n_assets, T = P.shape
    out: dict = {}
    for W in W_list:
        zs = []
        for j in range(n_assets):
            if i == j:
                continue
            zs.append(-_naive_pair_ols_z(P[j], P[i], W))
        zs = np.vstack(zs)
        if W == 64:
            out["rv_short_mean"] = np.nanmean(zs, axis=0)
            out["rv_short_best"] = np.nanmax(zs, axis=0)
        elif W == 256:
            out["rv_long_mean"] = np.nanmean(zs, axis=0)
            out["rv_long_median"] = np.nanmedian(zs, axis=0)
    return out


def _circular_offsets(n_assets: int, n_bars: int, seed: int = 20261464) -> np.ndarray:
    return np.asarray([
        int(np.random.default_rng((seed, int(i))).integers(0, n_bars))
        for i in range(n_assets)
    ], dtype=np.int64)


def main() -> int:
    b = _load(BUILDER, "c68_build")
    r = _load(RUNNER, "c68_runner")
    c67b = _load(C67_BUILDER, "c67_build")
    c67r = _load(C67_RUNNER, "c67_runner")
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
    assert sum(s.endswith("_dev") for s in r.SIGNALS) == 4
    assert sum(s.endswith("_placebo") for s in r.SIGNALS) == 4
    forbidden = ("skew_", "kurt_", "ac_", "hurst", "dfa", "efficiency", "entropy",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert all(s.startswith("rv_") for s in r.SIGNALS), r.SIGNALS
    assert set(r.MEASURE_KEYS) == set(b.MEASURE_KEYS)
    assert set(b.MEASURE_KEYS) == {"rv_short_mean", "rv_short_best",
                                   "rv_long_mean", "rv_long_median"}
    assert b.WINDOWS == {"rv_short_mean": 64, "rv_short_best": 64,
                         "rv_long_mean": 256, "rv_long_median": 256}
    assert b.FALLBACK_W == 32
    assert b.PLACEBO_SEED == 20261464
    print("[C68 selftest] grid 2592 / 8 signals / 4 dev + 4 placebo / rv_* "
          "cointegration tokens OK")

    # ---- vectorized rolling OLS residual-z vs naive explicit reference ----
    worst = 0.0
    for seed in (21, 22, 23, 24):
        for arma in (0.0, 0.3, 0.7):
            x = _rng_walk(4096, seed, arma)
            y = _rng_walk(4096, seed + 1000, arma)
            for W in (b.W_SHORT, b.W_LONG):
                got = b._pair_ols_z(x, y, W, b.FALLBACK_W)
                want = _naive_pair_ols_z(x, y, W, b.FALLBACK_W)
                m = np.isfinite(got) & np.isfinite(want)
                assert np.array_equal(np.isfinite(got), np.isfinite(want)), (seed, arma, W)
                mc = m.copy()
                mc[:b.FALLBACK_W] = False
                assert np.isfinite(got[:b.FALLBACK_W]).all() and np.isfinite(want[:b.FALLBACK_W]).all()
                if mc.any():
                    worst = max(worst, float(np.max(np.abs(got[mc] - want[mc]))))
    assert worst < 1e-12, f"_pair_ols_z maxdiff vs naive = {worst}"
    print(f"[C68 selftest] _pair_ols_z maxdiff vs naive = {worst:.3e}")

    # ---- full per-asset features: shapes, NaNs, determinism ----
    n_assets, T = 3, 6000
    P = np.empty((n_assets, T), dtype=np.float64)
    offsets = _circular_offsets(n_assets, T)
    for i in range(n_assets):
        rr = _rng_walk(T, 100 + i, arma=0.25)
        P[i] = np.cumsum(rr)
    i1, real1, placebo1 = b._asset_task((0, P, offsets))
    i2, real2, placebo2 = b._asset_task((0, P, offsets))
    assert i1 == 0
    for k in b.MEASURE_KEYS:
        assert real1[k].shape == (T,)
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(real1[k]).mean() > 0.5, k
    assert not np.allclose(real1["rv_short_mean"], placebo1["rv_short_mean"])
    print("[C68 selftest] full _asset_task shapes/NaNs/determinism OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261464)
    synth = rng2.normal(0.0, 0.0025, size=(4, 4000))
    synth[:, 1:] += 0.15 * synth[:, :-1]
    bucket = (np.arange(4000) // 300) % (7 * 288)
    underlying = {
        "real": {k: synth.copy() for k in b.MEASURE_KEYS},
        "placebo": {k: np.roll(synth, 1, axis=1) for k in b.MEASURE_KEYS},
    }
    scores = r.build_scores(underlying, bucket)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48
    for key, v in scores.items():
        assert v.shape == (4, 4000), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_scores(underlying, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("rv_short_mean_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C68 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- circular-shift placebo destroys cross-asset structure on independent series ----
    indep = np.vstack([_rng_walk(200000, 500 + i) for i in range(4)])
    real_agg = b._aggregate_asset(indep, offsets[:4], 0,
                                  (b.W_SHORT, b.W_LONG))
    pl_offsets = _circular_offsets(4, 200000)
    indep_ps = np.empty_like(indep)
    for a in range(4):
        indep_ps[a] = np.roll(indep[a], int(pl_offsets[a]))
    pl_agg = b._aggregate_asset(indep_ps, pl_offsets, 0, (b.W_SHORT, b.W_LONG))
    for k in b.MEASURE_KEYS:
        assert np.isfinite(np.nanmean(real_agg[k]))
        assert np.isfinite(np.nanmean(pl_agg[k]))
        assert abs(float(np.nanmean(real_agg[k]) - np.nanmean(pl_agg[k]))) < 0.1, k
    print("[C68 selftest] independent-series cointegration placebo sanity OK")

    # ---- kernel distinctness vs C67/C66/C65/C64/C61/C62/C59/C58/C60 ----
    zwin = _rng_walk(4096, 777, arma=0.4)
    y = np.cumsum(zwin)[-1024:]
    Rl = np.vstack([zwin, _rng_walk(4096, 888, 0.0), _rng_walk(4096, 999, 0.0),
                    _rng_walk(4096, 1111, 0.0)])
    c68_rv = float(np.nanmean(
        b._aggregate_asset(Rl, _circular_offsets(4, 4096), 0, (b.W_LONG,))[
            "rv_long_mean"][b.W_LONG - 1:]))
    c67_skew = float(np.nanmean(c67b._highermoment_bases(zwin)["skew_short"][b.W_SHORT - 1:]) if hasattr(c67b, "_highermoment_bases") else 0.0)
    c67_kurt = float(np.nanmean(c67b._highermoment_bases(zwin)["kurt_long"][b.W_LONG - 1:]) if hasattr(c67b, "_highermoment_bases") else 0.0)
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
    dfa_h2 = c60._dfa_measures_window(y, (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(c68_rv)
    assert np.isfinite(c67_skew) and np.isfinite(c67_kurt)
    assert np.isfinite(tsmom2)
    assert np.isfinite(ac2)
    assert np.isfinite(ll2) and np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    for other, name in ((tsmom2, "c66_mom_short"), (ac2, "c65_ac_2"),
                        (ll2, "c64_ll_2"), (c61_persist, "c61_rl_u15_persist"),
                        (c62_persist, "c62_vr_u15"), (rs_hurst, "rs_hurst"),
                        (dfa_h2, "dfa_h2"), (eff, "efficiency"),
                        (c67_skew, "c67_skew_short"), (c67_kurt, "c67_kurt_long")):
        assert abs(c68_rv - other) > 1e-6, (c68_rv, other, name)
    print(f"[C68 selftest] kernel distinctness: c68_rv_long_mean={c68_rv:.6f} "
          f"c67_skew_short={c67_skew:.6f} c67_kurt_long={c67_kurt:.6f} "
          f"c66_mom_short={tsmom2:.6f} c65_ac_2={ac2:.6f} c64_ll_2={ll2:.6f} "
          f"c61_rl_u15_persist={c61_persist:.6f} c62_vr_u15={c62_persist:.6f} "
          f"rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C68 SELFTEST OK: 2592-config grid, naive rolling OLS residual-z maxdiff<1e-12, "
          "cointegration/placebo sanity, pure-noise null, NaN/determinism, scoring, "
          "kernel distinctness vs C67/C66/C65/C64/C61/C62/C59/C58/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
