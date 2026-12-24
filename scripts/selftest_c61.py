#!/usr/bin/env python3
"""C61 selftest: pre-registered grid arithmetic, vectorized run-length measures
vs an independent naive explicit per-bar reference (maxdiff < 1e-12), white-noise
/ excursion sanity, i.i.d.-permutation placebo behavior, NaN propagation,
determinism, scoring/positions, and kernel-distinctness vs the C59 R/S Hurst,
C58 efficiency, and C60 MF-DFA families. Writes no campaign artifacts.
Validation only -- never campaign progress and never a substitute for the full
literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c61_runlength_features.py"
RUNNER = ROOT / "scripts" / "run_c61_runlength_xsec_oos.py"
C60_BUILDER = ROOT / "scripts" / "build_c60_dfa_features.py"


def _load(path: Path, name: str):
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


def _naive_z(r: np.ndarray, W_q: int) -> np.ndarray:
    n = len(r)
    z = np.full(n, np.nan, dtype=float)
    for t in range(n):
        start = max(0, t - W_q + 1)
        seg = r[start:t + 1]
        if len(seg) < 2:
            continue
        mu = float(np.mean(seg))
        sd = float(np.std(seg))
        if sd > 0:
            z[t] = (r[t] - mu) / sd
    return z


def _naive_run_lengths(z: np.ndarray, u: float):
    n = len(z)
    cU = np.zeros(n, dtype=float)
    cD = np.zeros(n, dtype=float)
    for t in range(1, n):
        cU[t] = cU[t - 1] + 1.0 if z[t] > u else 0.0
        cD[t] = cD[t - 1] + 1.0 if z[t] < -u else 0.0
    return cU, cD


def _naive_roll_mean(x: np.ndarray, W: int) -> np.ndarray:
    n = len(x)
    out = np.full(n, np.nan, dtype=float)
    for t in range(W - 1, n):
        out[t] = float(np.mean(x[t - W + 1:t + 1]))
    return out


def _naive_measures(z: np.ndarray, W_q: int, W_rl: int, thresholds, seed: int,
                    z_override: np.ndarray | None = None,
                    zp_override: np.ndarray | None = None) -> dict:
    if z_override is None:
        zz = _naive_z(z, W_q)
    else:
        zz = np.asarray(z_override, dtype=float).copy()
    if zp_override is None:
        zp = np.asarray(zz, dtype=float).copy()
        finite = np.isfinite(zp)
        if finite.any():
            rng = np.random.default_rng(seed)
            zp[finite] = rng.permutation(zp[finite])
    else:
        zp = np.asarray(zp_override, dtype=float).copy()

    def _kind(x):
        cU1, cD1 = _naive_run_lengths(x, thresholds[0])
        cU15, cD15 = _naive_run_lengths(x, thresholds[1])
        cU2, cD2 = _naive_run_lengths(x, thresholds[2])
        mU1, mD1 = _naive_roll_mean(cU1, W_rl), _naive_roll_mean(cD1, W_rl)
        mU15, mD15 = _naive_roll_mean(cU15, W_rl), _naive_roll_mean(cD15, W_rl)
        mU2, mD2 = _naive_roll_mean(cU2, W_rl), _naive_roll_mean(cD2, W_rl)
        return {
            "rl_u1_asym": np.log((mU1 + 1.0) / (mD1 + 1.0)),
            "rl_u15_asym": np.log((mU15 + 1.0) / (mD15 + 1.0)),
            "rl_u2_asym": np.log((mU2 + 1.0) / (mD2 + 1.0)),
            "rl_u15_persist": np.log(mU15 + 1.0),
        }

    return _kind(zz), _kind(zp)


def _rs_hurst_window(window: np.ndarray, block_scales) -> float:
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


def main() -> int:
    b = _load(BUILDER, "c61_build")
    r = _load(RUNNER, "c61_runner")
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
    forbidden = ("hurst", "dfa", "efficiency", "entropy", "hurst_rs", "fractal")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert set(r.MEASURE_KEYS) == set(b.MEASURE_KEYS)
    assert b.SIGNAL_FAMILY == {s: b.SIGNAL_FAMILY[s] for s in b.SIGNALS}
    print("[C61 selftest] grid 2592 / 8 signals / 4 dev + 4 placebo OK")

    # ---- vectorized vs naive explicit reference (maxdiff < 1e-12) ----
    # The run-length/rolling-mean/measure kernel is compared given the same
    # standardized inputs; the standardization itself is checked separately
    # below (cumsum vs per-window mean/std agree to ~3e-14, but a sub-1e-13
    # difference can flip a threshold membership and is not a kernel error).
    worst_z = 0.0
    worst = 0.0
    for seed in (11, 12, 13, 14):
        for arma in (0.0, 0.2, 0.6):
            rr = _rng_walk(4096, seed, arma)
            mean, sd = b._rolling_mean_std(rr, b.W_Q)
            z_build = np.where(sd > 0, (rr - mean) / np.where(sd > 0, sd, 1.0), np.nan)
            zp_build = b._iid_permuted_surrogate(z_build, b.PLACEBO_SEED)
            real, placebo = b._asset_features(rr, W_q=b.W_Q, W_rl=b.W_RL,
                                             thresholds=b.THRESHOLDS,
                                             seed=b.PLACEBO_SEED)
            want_real, want_placebo = _naive_measures(
                rr, b.W_Q, b.W_RL, b.THRESHOLDS, b.PLACEBO_SEED,
                z_override=z_build, zp_override=zp_build)
            zn = _naive_z(rr, b.W_Q)
            mz = np.isfinite(z_build) & np.isfinite(zn)
            if mz.any():
                worst_z = max(worst_z, float(np.max(np.abs(z_build[mz] - zn[mz]))))
            assert np.array_equal(np.isfinite(z_build), np.isfinite(zn))
            for kind, got, want in (("real", real, want_real), ("placebo", placebo, want_placebo)):
                for k in b.MEASURE_KEYS:
                    g = np.asarray(got[k], dtype=float)
                    w = np.asarray(want[k], dtype=float)
                    mask = np.isfinite(g) & np.isfinite(w)
                    if mask.any():
                        worst = max(worst, float(np.max(np.abs(g[mask] - w[mask]))))
                    assert np.array_equal(np.isfinite(g), np.isfinite(w)), (kind, k)
    assert worst_z < 1e-12, f"standardization maxdiff vs naive = {worst_z}"
    assert worst < 1e-12, f"run-length maxdiff vs naive = {worst}"
    print(f"[C61 selftest] z maxdiff vs naive = {worst_z:.3e}; "
          f"vectorized vs naive run-length maxdiff = {worst:.3e}")

    # ---- white-noise / excursion sanity: iid -> short runs, AR(1) -> longer runs ----
    white = _rng_walk(200000, 20261461, arma=0.0)
    ar = _rng_walk(200000, 20261461, arma=0.6)
    w_real, w_placebo = b._asset_features(white, W_q=b.W_Q, W_rl=b.W_RL,
                                         thresholds=b.THRESHOLDS,
                                         seed=b.PLACEBO_SEED)
    a_real, a_placebo = b._asset_features(ar, W_q=b.W_Q, W_rl=b.W_RL,
                                         thresholds=b.THRESHOLDS,
                                         seed=b.PLACEBO_SEED)
    sl = slice(b.W_RL - 1, None)
    w_persist = float(np.nanmean(w_real["rl_u15_persist"][sl]))
    a_persist = float(np.nanmean(a_real["rl_u15_persist"][sl]))
    a_pl_persist = float(np.nanmean(a_placebo["rl_u15_persist"][sl]))
    assert w_persist < a_persist, (w_persist, a_persist)
    assert a_pl_persist < a_persist, (a_pl_persist, a_persist)
    print(f"[C61 selftest] white persist={w_persist:.4f} AR(1) real={a_persist:.4f} "
          f"AR(1) placebo={a_pl_persist:.4f}")

    # ---- full per-asset features: shapes, NaNs, determinism ----
    n_assets, T = 3, 6000
    log_return = np.empty((n_assets, T), dtype=np.float32)
    for i in range(n_assets):
        rr = _rng_walk(T, 100 + i, arma=0.25)
        rr[0] = 0.0
        log_return[i] = rr.astype(np.float32)
    real1, placebo1 = b._asset_features(log_return[0])
    real2, placebo2 = b._asset_features(log_return[0])
    for k in b.MEASURE_KEYS:
        assert real1[k].shape == (T,)
        assert np.isfinite(real1[k][b.W_RL - 1:]).any()
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(real1[k][b.W_RL - 1:]).mean() > 0.9
    # placebo is an i.i.d. surrogate: its run-length measures are finite and
    # distinct from the real series on this autocorrelated input
    assert not np.allclose(real1["rl_u15_persist"], placebo1["rl_u15_persist"],
                          equal_nan=True)
    # NaN policy: first W_rl-1 bars are NaN, later bars defined
    assert np.isnan(real1["rl_u15_persist"][: b.W_RL - 1]).all()
    assert np.isfinite(real1["rl_u15_persist"][b.W_RL - 1]).all()
    print("[C61 selftest] full _asset_features shapes/NaNs/determinism OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261461)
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
    pos = r.xsec_positions(scores[("rl_u15_asym_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C61 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- kernel distinctness vs C59 R/S Hurst, C58 efficiency, C60 MF-DFA ----
    y = np.cumsum(_rng_walk(4096, 777, arma=0.4))[-1024:]
    # run-length measure on the standardized-return window (not integrated)
    zwin = _rng_walk(4096, 777, arma=0.4)[-1024:]
    rl = b._asset_features(zwin, W_q=b.W_Q, W_rl=b.W_RL,
                          thresholds=b.THRESHOLDS, seed=b.PLACEBO_SEED)[0]
    rl_u15_asym = float(np.nanmean(rl["rl_u15_asym"][b.W_RL - 1:]))
    rl_u15_persist = float(np.nanmean(rl["rl_u15_persist"][b.W_RL - 1:]))
    rs_hurst = _rs_hurst_window(y, (4, 8, 16, 32, 64))
    dfa_h2 = c60._dfa_measures_window(y, (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(rl_u15_asym) and np.isfinite(rl_u15_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    assert abs(rl_u15_asym - rs_hurst) > 1e-6, (rl_u15_asym, rs_hurst)
    assert abs(rl_u15_persist - dfa_h2) > 1e-6, (rl_u15_persist, dfa_h2)
    assert abs(rl_u15_asym - eff) > 1e-6, (rl_u15_asym, eff)
    print(f"[C61 selftest] kernel distinctness: rl_u15_asym={rl_u15_asym:.6f} "
          f"rl_u15_persist={rl_u15_persist:.6f} rs_hurst={rs_hurst:.6f} "
          f"dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C61 SELFTEST OK: 2592-config grid, naive run-length equality maxdiff<1e-12, "
          "white-noise/AR(1)/placebo excursion sanity, NaN/determinism, scoring, "
          "kernel distinctness vs C59 R/S, C58 efficiency, C60 MF-DFA")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())