#!/usr/bin/env python3
"""C65 selftest: pre-registered grid arithmetic, vectorized univariate
autocorrelation vs an independent naive explicit per-bar reference
(maxdiff < 1e-12), autocorrelation / i.i.d.-permutation placebo sanity,
pure-noise null, NaN propagation, determinism, scoring/positions, and
kernel-distinctness vs the C64 cross-asset lead-lag, C61 return-sign
run-length, C62 absolute-excursion vol run-length, C59 R/S Hurst, C58
efficiency, and C60 MF-DFA families.  Writes no campaign artifacts.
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
BUILDER = ROOT / "scripts" / "build_c65_autocorr_features.py"
RUNNER = ROOT / "scripts" / "run_c65_autocorr_xsec_oos.py"
C64_BUILDER = ROOT / "scripts" / "build_c64_leadlag_features.py"
C61_BUILDER = ROOT / "scripts" / "build_c61_runlength_features.py"
C62_BUILDER = ROOT / "scripts" / "build_c62_voldown_features.py"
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


def _naive_autocorr(r: np.ndarray, k: int, W: int) -> np.ndarray:
    """Independent naive explicit per-bar trailing Pearson Corr(r[s], r[s-k])
    over [t-W+1, t] (expanding early); 0 if <2 valid obs or zero variance."""
    r = np.asarray(r, dtype=float)
    T = len(r)
    out = np.zeros(T, dtype=float)
    if T < 2 or k <= 0 or k >= T:
        return out
    for t in range(T):
        s0 = max(0, t - W + 1)
        xs, ys = [], []
        for s in range(s0, t + 1):
            if s >= k:
                xs.append(r[s])
                ys.append(r[s - k])
        n = len(xs)
        if n < 2:
            continue
        xa = np.asarray(xs, dtype=float)
        ya = np.asarray(ys, dtype=float)
        mx = float(np.mean(xa))
        my = float(np.mean(ya))
        vx = float(np.mean((xa - mx) ** 2))
        vy = float(np.mean((ya - my) ** 2))
        if vx <= 0 or vy <= 0:
            continue
        cov = float(np.mean((xa - mx) * (ya - my)))
        out[t] = cov / math.sqrt(vx * vy)
    return np.where(np.isfinite(out), out, 0.0)


def _synthetic_ar(n_assets: int, T: int, seed: int, phi: float = 0.7) -> np.ndarray:
    """Asset 0 is AR(1) with coefficient phi; others are white noise."""
    rng = np.random.default_rng(seed)
    R = np.zeros((n_assets, T), dtype=float)
    R[:, 1:] = rng.normal(0.0, 0.0025, size=(n_assets, T - 1))
    for t in range(1, T):
        R[0, t] = phi * R[0, t - 1] + rng.normal(0.0, 0.0025)
    R[0, 0] = 0.0
    return R


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 10:
        return float("nan")
    aa = a[m]
    bb = b[m]
    if float(np.std(aa)) <= 0 or float(np.std(bb)) <= 0:
        return float("nan")
    return float(np.corrcoef(aa, bb)[0, 1])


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
    b = _load(BUILDER, "c65_build")
    r = _load(RUNNER, "c65_runner")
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
    forbidden = ("hurst", "dfa", "efficiency", "entropy", "hurst_rs", "fractal",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert all(s.startswith("ac_") for s in r.SIGNALS), r.SIGNALS
    assert set(r.MEASURE_KEYS) == set(b.MEASURE_KEYS)
    assert b.SIGNAL_FAMILY == {s: b.SIGNAL_FAMILY[s] for s in b.SIGNALS}
    print("[C65 selftest] grid 2592 / 8 signals / 4 dev + 4 placebo / ac_ tokens OK")

    # ---- vectorized vs naive explicit reference (maxdiff < 1e-12) ----
    worst = 0.0
    for seed in (11, 12, 13, 14):
        for arma in (0.0, 0.2, 0.6):
            rr = _rng_walk(4096, seed, arma)
            for k in (1, 2, 4, 8):
                got = b._autocorr(rr, k, b.W_A)
                want = _naive_autocorr(rr, k, b.W_A)
                m = np.isfinite(got) & np.isfinite(want)
                if m.any():
                    worst = max(worst, float(np.max(np.abs(got[m] - want[m]))))
                assert np.array_equal(np.isfinite(got), np.isfinite(want)), (seed, arma, k)
    assert worst < 1e-12, f"_autocorr maxdiff vs naive = {worst}"
    print(f"[C65 selftest] _autocorr maxdiff vs naive = {worst:.3e}")

    # ---- autocorrelation / i.i.d.-permutation placebo sanity ----
    # AR(1) asset 0: the population ac_k = phi^k.  The measure must recover that
    # (real mean near phi^k, clearly positive) while the i.i.d.-permuted placebo
    # destroys the serial structure (mean near 0).  This is the correct kernel
    # sanity for a window-level autocorrelation statistic (it is a persistent
    # level, not a point-in-time return predictor; the forward PnL test is the
    # runner's empirical OOS sweep, not a selftest assertion).
    for k, phi in ((1, 0.7), (2, 0.7), (4, 0.7), (8, 0.7)):
        R = _synthetic_ar(4, 300000, 20261462 + k, phi=phi)
        real = b._autocorr(R[0], k, b.W_A)
        pl = b._autocorr(b._iid_permuted_surrogate(R[0], (b.PLACEBO_SEED, 0, k)), k, b.W_A)
        tail = slice(b.W_A - 1, None)
        real_mean = float(np.mean(real[tail]))
        pl_mean = float(np.mean(pl[tail]))
        theo = phi ** k
        assert 0.5 * theo < real_mean < 1.5 * theo, (k, real_mean, theo)
        assert abs(pl_mean) < 0.05, (k, pl_mean)
        assert real_mean > pl_mean + max(0.02, 0.3 * theo), (k, real_mean, pl_mean, theo)
    print("[C65 selftest] autocorrelation recovers AR(phi^k) real and placebo ~0 OK")

    # pure noise: real ~= placebo (no linear structure)
    Rn = np.vstack([_rng_walk(300000, 7, 0.0), _rng_walk(300000, 8, 0.0),
                    _rng_walk(300000, 9, 0.0), _rng_walk(300000, 10, 0.0)])
    for k in (1, 4):
        real_n = b._autocorr(Rn[0], k, b.W_A)
        pl_n = b._autocorr(b._iid_permuted_surrogate(Rn[0], (b.PLACEBO_SEED, 0, k)), k, b.W_A)
        assert abs(float(np.mean(real_n[b.W_A - 1:])) - float(np.mean(pl_n[b.W_A - 1:]))) < 0.02
    print("[C65 selftest] pure-noise real ~= placebo (no spurious autocorrelation) OK")

    # ---- full per-asset features: shapes, NaNs, determinism ----
    n_assets, T = 3, 6000
    log_return = np.empty((n_assets, T), dtype=np.float32)
    for i in range(n_assets):
        rr = _rng_walk(T, 100 + i, arma=0.25)
        rr[0] = 0.0
        log_return[i] = rr.astype(np.float32)
    R64 = log_return.astype(np.float64)
    i1, real1, placebo1 = b._asset_task((0, R64[0], None))
    i2, real2, placebo2 = b._asset_task((0, R64[0], None))
    assert i1 == 0
    for k in b.MEASURE_KEYS:
        assert real1[k].shape == (T,)
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(real1[k]).mean() > 0.9
    assert not np.allclose(real1["ac_2"], placebo1["ac_2"])
    print("[C65 selftest] full _asset_task shapes/NaNs/determinism OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261462)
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
    pos = r.xsec_positions(scores[("ac_2_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C65 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- kernel distinctness vs C64 lead-lag, C61 run-length, C62 vol
    #      run-length, C59 R/S Hurst, C58 efficiency, C60 MF-DFA ----
    zwin = _rng_walk(4096, 777, arma=0.4)
    y = np.cumsum(zwin)[-1024:]
    Rl = np.vstack([zwin, _rng_walk(4096, 888, 0.0), _rng_walk(4096, 999, 0.0),
                    _rng_walk(4096, 1111, 0.0)])
    # C65 ac_2 measure on zwin-ish series
    ac2 = float(np.nanmean(b._autocorr(zwin, 2, b.W_A)[b.W_A - 1:]))
    # C64 cross-asset lead-lag score on the same matrix (asset 0)
    Xl = c64._leading_series(Rl, 2)
    ll2 = float(np.nanmean(c64._ll_score(Rl[0], Xl[0], c64.W_B)[c64.W_B - 1:]))
    # C61 return-sign run-length persistence
    c61_rl = c61._asset_features(zwin, W_q=c61.W_Q, W_rl=c61.W_RL,
                                thresholds=c61.THRESHOLDS, seed=c61.PLACEBO_SEED)[0]
    c61_persist = float(np.nanmean(c61_rl["rl_u15_persist"][c61.W_RL - 1:]))
    # C62 absolute-excursion vol run-length
    c62_vr = c62._asset_features(zwin, W_q=c62.W_Q, W_rl=c62.W_RL,
                                thresholds=c62.THRESHOLDS, seed=c62.PLACEBO_SEED)[0]
    c62_persist = float(np.nanmean(c62_vr["vr_u15"][c62.W_RL - 1:]))
    # C59 R/S Hurst (level)
    rs_hurst = _rs_hurst_window(y, (4, 8, 16, 32, 64))
    # C60 MF-DFA h2 (integrated series)
    dfa_h2 = c60._dfa_measures_window(y, (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]
    # C58 Fractal Efficiency (integrated series)
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(ac2)
    assert np.isfinite(ll2) and np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    assert abs(ac2 - ll2) > 1e-6, (ac2, ll2)
    assert abs(ac2 - c61_persist) > 1e-6, (ac2, c61_persist)
    assert abs(ac2 - c62_persist) > 1e-6, (ac2, c62_persist)
    assert abs(ac2 - rs_hurst) > 1e-6, (ac2, rs_hurst)
    assert abs(ac2 - dfa_h2) > 1e-6, (ac2, dfa_h2)
    assert abs(ac2 - eff) > 1e-6, (ac2, eff)
    print(f"[C65 selftest] kernel distinctness: ac_2={ac2:.6f} c64_ll_2={ll2:.6f} "
          f"c61_rl_u15_persist={c61_persist:.6f} c62_vr_u15={c62_persist:.6f} "
          f"rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C65 SELFTEST OK: 2592-config grid, naive autocorrelation maxdiff<1e-12, "
          "autocorrelation/placebo sanity, pure-noise null, NaN/determinism, scoring, "
          "kernel distinctness vs C64/C61/C62/C59/C58/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())