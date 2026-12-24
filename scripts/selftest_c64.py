#!/usr/bin/env python3
"""C64 selftest: pre-registered grid arithmetic, vectorized cross-asset
lead-lag beta/score vs an independent naive explicit per-bar reference
(maxdiff < 1e-12), cross-asset lead-lag / i.i.d.-permutation placebo sanity,
NaN propagation, determinism, scoring/positions, and kernel-distinctness vs the
C61 run-length, C62 vol run-length, C59 R/S Hurst, C58 efficiency, and C60
MF-DFA families.  Writes no campaign artifacts.  Validation only -- never
campaign progress and never a substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c64_leadlag_features.py"
RUNNER = ROOT / "scripts" / "run_c64_leadlag_xsec_oos.py"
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


def _naive_leading_series(R: np.ndarray, lag: int) -> np.ndarray:
    R = np.asarray(R, dtype=float)
    n_assets, T = R.shape
    out = np.zeros((n_assets, T), dtype=float)
    for i in range(n_assets):
        for t in range(lag, T):
            vals = [R[j, t - lag] for j in range(n_assets) if j != i]
            out[i, t] = float(np.mean(vals))
    return out


def _naive_ll_score(x: np.ndarray, y: np.ndarray, W: int) -> np.ndarray:
    """Forward leak-free reference: beta[t] regresses r_i[s+1] on y[s] over the
    trailing window ending at t-1 (uses returns through r_i[t]); score[t]=beta[t]*y[t]."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    out = np.zeros(n, dtype=float)
    xb = np.empty(n, dtype=float)
    xb[:-1] = x[1:]
    xb[-1] = 0.0
    for t in range(n):
        s0 = max(0, t - W)
        s1 = t - 1
        if s1 - s0 + 1 < 2:
            continue
        xs = xb[s0:s1 + 1]
        ys = y[s0:s1 + 1]
        mx = float(np.mean(xs))
        my = float(np.mean(ys))
        vy = float(np.mean((ys - my) ** 2))
        if vy <= 0:
            continue
        cov = float(np.mean((xs - mx) * (ys - my)))
        beta = cov / vy
        out[t] = beta * y[t]
    return out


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


def _synthetic_leadlag(n_assets: int, T: int, seed: int, lead_bars: int, rho: float = 0.7):
    """Asset 0 follows asset 1 by `lead_bars` bars; others are noise.  Returns R."""
    rng = np.random.default_rng(seed)
    R = np.zeros((n_assets, T), dtype=float)
    R[:, 1:] = rng.normal(0.0, 0.0025, size=(n_assets, T - 1))
    for t in range(lead_bars, T):
        R[0, t] = rho * R[1, t - lead_bars] + 0.5 * R[0, t]
    R[0, :lead_bars] = 0.0
    return R


def main() -> int:
    b = _load(BUILDER, "c64_build")
    r = _load(RUNNER, "c64_runner")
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
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert all(s.startswith("ll_") for s in r.SIGNALS), r.SIGNALS
    assert set(r.MEASURE_KEYS) == set(b.MEASURE_KEYS)
    assert b.SIGNAL_FAMILY == {s: b.SIGNAL_FAMILY[s] for s in b.SIGNALS}
    print("[C64 selftest] grid 2592 / 8 signals / 4 dev + 4 placebo / ll_ tokens OK")

    # ---- vectorized vs naive explicit reference (maxdiff < 1e-12) ----
    worst_leader = 0.0
    worst_score = 0.0
    for seed in (11, 12, 13, 14):
        for arma in (0.0, 0.2, 0.6):
            rr = _rng_walk(4096, seed, arma)
            R = np.vstack([rr, _rng_walk(4096, seed + 100, arma), _rng_walk(4096, seed + 200, 0.0)])
            for lag in (1, 2, 4, 8):
                got_leader = b._leading_series(R, lag)
                want_leader = _naive_leading_series(R, lag)
                m = np.isfinite(got_leader) & np.isfinite(want_leader)
                if m.any():
                    worst_leader = max(worst_leader, float(np.max(np.abs(got_leader[m] - want_leader[m]))))
                assert np.array_equal(np.isfinite(got_leader), np.isfinite(want_leader))
                x = rr
                y = got_leader[0]
                got = b._ll_score(x, y, b.W_B)
                want = _naive_ll_score(x, y, b.W_B)
                ms = np.isfinite(got) & np.isfinite(want)
                if ms.any():
                    worst_score = max(worst_score, float(np.max(np.abs(got[ms] - want[ms]))))
                assert np.array_equal(np.isfinite(got), np.isfinite(want))
    assert worst_leader < 1e-12, f"leading_series maxdiff vs naive = {worst_leader}"
    assert worst_score < 1e-12, f"ll_score maxdiff vs naive = {worst_score}"
    print(f"[C64 selftest] leader maxdiff vs naive = {worst_leader:.3e}; "
          f"ll_score maxdiff vs naive = {worst_score:.3e}")

    # ---- cross-asset lead-lag / placebo sanity ----
    # For lag k, make asset 1 lead asset 0 by (k+1) bars so that the score at t
    # (leader t-k) predicts the forward return r0[t+1] = rho * r1[t-k].
    for k in b.LAGS:
        R = _synthetic_leadlag(4, 200000, 20261462 + k, lead_bars=k + 1, rho=0.7)
        Xs = {kk: b._leading_series(R, kk) for kk in b.LAGS}
        fwd = np.r_[R[0, 1:], 0.0]
        real = b._ll_score(R[0], Xs[k][0], b.W_B)
        pl = b._ll_score(R[0], b._iid_permuted_surrogate(Xs[k][0], (b.PLACEBO_SEED, 0, k)), b.W_B)
        c_real = _corr(real, fwd)
        c_pl = _corr(pl, fwd)
        assert c_real > c_pl + 0.05, (k, c_real, c_pl)
        assert c_real > 0.10, (k, c_real)
    print("[C64 selftest] cross-asset lead-lag real > placebo correlation with forward return OK")

    # pure noise: real ~= placebo (no lead-lag structure)
    Rn = np.vstack([_rng_walk(200000, 7, 0.0), _rng_walk(200000, 8, 0.0),
                    _rng_walk(200000, 9, 0.0), _rng_walk(200000, 10, 0.0)])
    Xsn = {k: b._leading_series(Rn, k) for k in b.LAGS}
    fn = np.r_[Rn[0, 1:], 0.0]
    real_n = b._ll_score(Rn[0], Xsn[2][0], b.W_B)
    pl_n = b._ll_score(Rn[0], b._iid_permuted_surrogate(Xsn[2][0], (b.PLACEBO_SEED, 0, 2)), b.W_B)
    assert abs(_corr(real_n, fn) - _corr(pl_n, fn)) < 0.05
    print("[C64 selftest] pure-noise real ~= placebo (no spurious lead-lag) OK")

    # ---- full per-asset features: shapes, NaNs, determinism ----
    n_assets, T = 3, 6000
    log_return = np.empty((n_assets, T), dtype=np.float32)
    for i in range(n_assets):
        rr = _rng_walk(T, 100 + i, arma=0.25)
        rr[0] = 0.0
        log_return[i] = rr.astype(np.float32)
    R64 = log_return.astype(np.float64)
    Xs64 = {k: b._leading_series(R64, int(k[-1])) for k in b.MEASURE_KEYS}
    seeds64 = {k: (b.PLACEBO_SEED, 0, int(k[-1])) for k in b.MEASURE_KEYS}
    i1, real1, placebo1 = b._asset_task((0, R64[0], Xs64, seeds64))
    i2, real2, placebo2 = b._asset_task((0, R64[0], Xs64, seeds64))
    assert i1 == 0
    for k in b.MEASURE_KEYS:
        assert real1[k].shape == (T,)
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(real1[k]).mean() > 0.9
    assert not np.allclose(real1["ll_2"], placebo1["ll_2"])
    print("[C64 selftest] full _asset_task shapes/NaNs/determinism OK")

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
    pos = r.xsec_positions(scores[("ll_2_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C64 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- kernel distinctness vs C61 run-length, C62 vol run-length, C59 R/S,
    #      C58 efficiency, C60 MF-DFA ----
    zwin = _rng_walk(4096, 777, arma=0.4)
    y = np.cumsum(zwin)[-1024:]
    # cross-asset lead-lag score on a synthetic matrix whose asset 0 == zwin-ish
    Rl = np.vstack([zwin, _rng_walk(4096, 888, 0.0), _rng_walk(4096, 999, 0.0),
                    _rng_walk(4096, 1111, 0.0)])
    Xl = b._leading_series(Rl, 2)
    ll2 = float(np.nanmean(b._ll_score(Rl[0], Xl[0], b.W_B)[b.W_B - 1:]))
    c61_rl = c61._asset_features(zwin, W_q=c61.W_Q, W_rl=c61.W_RL,
                                thresholds=c61.THRESHOLDS, seed=c61.PLACEBO_SEED)[0]
    c61_persist = float(np.nanmean(c61_rl["rl_u15_persist"][c61.W_RL - 1:]))
    c62_vr = c62._asset_features(zwin, W_q=c62.W_Q, W_rl=c62.W_RL,
                                thresholds=c62.THRESHOLDS, seed=c62.PLACEBO_SEED)[0]
    c62_persist = float(np.nanmean(c62_vr["vr_u15"][c62.W_RL - 1:]))
    rs_hurst = _rs_hurst_window(y, (4, 8, 16, 32, 64))
    dfa_h2 = c60._dfa_measures_window(y, (4, 8, 16, 32, 64, 128), (0, 1, 2))["dfa_h2"]
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(ll2)
    assert np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    assert abs(ll2 - c61_persist) > 1e-6, (ll2, c61_persist)
    assert abs(ll2 - c62_persist) > 1e-6, (ll2, c62_persist)
    assert abs(ll2 - rs_hurst) > 1e-6, (ll2, rs_hurst)
    assert abs(ll2 - dfa_h2) > 1e-6, (ll2, dfa_h2)
    assert abs(ll2 - eff) > 1e-6, (ll2, eff)
    print(f"[C64 selftest] kernel distinctness: ll_2={ll2:.6f} "
          f"c61_rl_u15_persist={c61_persist:.6f} c62_vr_u15={c62_persist:.6f} "
          f"rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} efficiency={eff:.6f}")

    print("C64 SELFTEST OK: 2592-config grid, naive lead-lag beta/score equality "
          "maxdiff<1e-12, cross-asset lead-lag/placebo sanity, pure-noise null, "
          "NaN/determinism, scoring, kernel distinctness vs C61/C62/C59/C58/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())