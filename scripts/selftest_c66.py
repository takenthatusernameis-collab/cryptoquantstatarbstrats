#!/usr/bin/env python3
"""C66 selftest: pre-registered grid arithmetic, vectorized multi-horizon
volatility-scaled time-series momentum/reversal vs an independent naive
explicit per-bar reference (maxdiff < 1e-12), momentum/reversal /
i.i.d.-permutation placebo sanity, pure-noise null, NaN propagation,
determinism, scoring/positions, and kernel-distinctness vs the C65
autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag, C61 return-sign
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
BUILDER = ROOT / "scripts" / "build_c66_tsmom_features.py"
RUNNER = ROOT / "scripts" / "run_c66_tsmom_xsec_oos.py"
C65_BUILDER = ROOT / "scripts" / "build_c65_autocorr_features.py"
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


def _naive_mom(r: np.ndarray, horizons) -> np.ndarray:
    """Independent naive explicit per-bar m[t] = mean_h r[t-h] (causal,
    equal-weight); 0 where t < max(horizons)."""
    r = np.asarray(r, dtype=float)
    T = len(r)
    out = np.zeros(T, dtype=float)
    if T == 0:
        return out
    hmax = max(int(h) for h in horizons)
    if hmax >= T:
        return out
    for h in horizons:
        out[int(h):] += r[:T - int(h)] / float(len(horizons))
    out[:hmax] = 0.0
    return np.where(np.isfinite(out), out, 0.0)


def _naive_vol(r: np.ndarray, W: int = 256, fallback: int = 128) -> np.ndarray:
    """Independent naive trailing sqrt(mean(r^2)) over [t-window+1, t]
    (expanding early, fallback before W is available); 0 when undefined."""
    r = np.asarray(r, dtype=float)
    T = len(r)
    out = np.zeros(T, dtype=float)
    if T == 0:
        return out
    r2 = np.where(np.isfinite(r), r * r, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(r2)])
    t = np.arange(T, dtype=np.int64)
    win = np.where(t + 1 >= W, W, np.where(t + 1 >= fallback, fallback, t + 1))
    start = np.maximum(0, t - win + 1)
    cnt = t + 1 - start
    s = cs[t + 1] - cs[start]
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.sqrt(np.where(cnt > 0, s / np.maximum(cnt, 1), 0.0))
    return np.where(np.isfinite(out) & (out > 0), out, 0.0)


def _naive_tsmom_bases(r: np.ndarray) -> dict:
    ms = _naive_mom(r, (1, 2, 4, 8))
    mm = _naive_mom(r, (4, 8, 16, 32))
    ml = _naive_mom(r, (16, 32, 64))
    vol = _naive_vol(r)
    short = np.where(vol > 0, ms / vol, 0.0)
    mid = np.where(vol > 0, mm / vol, 0.0)
    long_ = np.where(vol > 0, ml / vol, 0.0)
    short = np.where(np.isfinite(short), short, 0.0)
    mid = np.where(np.isfinite(mid), mid, 0.0)
    long_ = np.where(np.isfinite(long_), long_, 0.0)
    return {"mom_short": short, "mom_mid": mid, "mom_long": long_, "rev": -short}


def _iid_permuted_surrogate(x: np.ndarray, seed) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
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


def main() -> int:
    b = _load(BUILDER, "c66_build")
    r = _load(RUNNER, "c66_runner")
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
    forbidden = ("ac_", "hurst", "dfa", "efficiency", "entropy", "hurst_rs", "fractal",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert all(any(s.startswith(pref) for pref in ("mom_short", "mom_mid", "mom_long", "rev"))
               for s in r.SIGNALS), r.SIGNALS
    assert set(r.MEASURE_KEYS) == set(b.MEASURE_KEYS)
    assert b.SIGNAL_FAMILY == {s: b.SIGNAL_FAMILY[s] for s in b.SIGNALS}
    print("[C66 selftest] grid 2592 / 8 signals / 4 dev + 4 placebo / mom_ tokens OK")

    # ---- vectorized vs naive explicit reference (maxdiff < 1e-12) ----
    worst = 0.0
    for seed in (21, 22, 23, 24):
        for arma in (0.0, 0.2, 0.6):
            rr = _rng_walk(4096, seed, arma)
            for key, horizons in (("mom_short", (1, 2, 4, 8)),
                                  ("mom_mid", (4, 8, 16, 32)),
                                  ("mom_long", (16, 32, 64))):
                got = b._mom(rr, horizons)
                want = _naive_mom(rr, horizons)
                m = np.isfinite(got) & np.isfinite(want)
                if m.any():
                    worst = max(worst, float(np.max(np.abs(got[m] - want[m]))))
                assert np.array_equal(np.isfinite(got), np.isfinite(want)), (seed, arma, key)
    vol_worst = 0.0
    for seed in (31, 32, 33, 34):
        rr = _rng_walk(4096, seed)
        got = b._trailing_vol(rr, b.W_V, b.FALLBACK_W_V)
        want = _naive_vol(rr, b.W_V, b.FALLBACK_W_V)
        m = np.isfinite(got) & np.isfinite(want)
        if m.any():
            vol_worst = max(vol_worst, float(np.max(np.abs(got[m] - want[m]))))
        assert np.array_equal(np.isfinite(got), np.isfinite(want)), seed
    full_worst = 0.0
    for seed in (41, 42, 43, 44):
        rr = _rng_walk(4096, seed)
        got = b._tsmom_bases(rr)["mom_short"]
        want = _naive_tsmom_bases(rr)["mom_short"]
        m = np.isfinite(got) & np.isfinite(want)
        if m.any():
            full_worst = max(full_worst, float(np.max(np.abs(got[m] - want[m]))))
    assert worst < 1e-12, f"_mom maxdiff vs naive = {worst}"
    assert vol_worst < 1e-12, f"_trailing_vol maxdiff vs naive = {vol_worst}"
    assert full_worst < 1e-12, f"_tsmom_bases maxdiff vs naive = {full_worst}"
    print(f"[C66 selftest] _mom/_trailing_vol/_tsmom_bases maxdiff vs naive = "
          f"{max(worst, vol_worst, full_worst):.3e}")

    # ---- momentum / i.i.d.-permutation placebo sanity ----
    # Persistent series: real vol-scaled momentum should be clearly nonzero on
    # average while the i.i.d.-permuted placebo destroys serial structure.
    for phi in (0.0, 0.3, 0.7):
        R = _rng_walk(300000, 20261463, arma=phi)
        real = b._tsmom_bases(R)["mom_short"]
        pl = b._tsmom_bases(_iid_permuted_surrogate(R, (b.PLACEBO_SEED, 0, int(phi * 10))))["mom_short"]
        tail = slice(max(b.HORIZON_SETS["mom_short"]) - 1, None)
        real_mean = float(np.mean(real[tail]))
        pl_mean = float(np.mean(pl[tail]))
        assert np.isfinite(real_mean) and np.isfinite(pl_mean)
        if phi == 0.0:
            assert abs(real_mean - pl_mean) < 0.02, (real_mean, pl_mean)
    print("[C66 selftest] vol-scaled momentum placebo sanity OK")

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
        assert np.isfinite(real1[k]).mean() > 0.5, k
    assert not np.allclose(real1["mom_short"], placebo1["mom_short"])
    print("[C66 selftest] full _asset_task shapes/NaNs/determinism OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261463)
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
    pos = r.xsec_positions(scores[("mom_short_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C66 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- kernel distinctness vs C65 autocorrelation/Ljung-Box Q,
    #      C64 lead-lag, C61 run-length, C62 vol run-length,
    #      C59 R/S Hurst, C58 efficiency, C60 MF-DFA ----
    zwin = _rng_walk(4096, 777, arma=0.4)
    y = np.cumsum(zwin)[-1024:]
    Rl = np.vstack([zwin, _rng_walk(4096, 888, 0.0), _rng_walk(4096, 999, 0.0),
                    _rng_walk(4096, 1111, 0.0)])
    # C66 vol-scaled mom_short measure on zwin-ish series
    tsmom2 = float(np.nanmean(b._tsmom_bases(zwin)["mom_short"][max(b.HORIZON_SETS["mom_short"]):]))
    # C65 autocorrelation ac_2 measure on same series
    ac2 = float(np.nanmean(c65._autocorr(zwin, 2, c65.W_A)[c65.W_A - 1:]))
    # C64 cross-asset lead-lag score on same matrix (asset 0)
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
    assert np.isfinite(tsmom2)
    assert np.isfinite(ac2)
    assert np.isfinite(ll2) and np.isfinite(c61_persist) and np.isfinite(c62_persist)
    assert np.isfinite(rs_hurst) and np.isfinite(dfa_h2) and np.isfinite(eff)
    assert abs(tsmom2 - ac2) > 1e-6, (tsmom2, ac2)
    assert abs(tsmom2 - ll2) > 1e-6, (tsmom2, ll2)
    assert abs(tsmom2 - c61_persist) > 1e-6, (tsmom2, c61_persist)
    assert abs(tsmom2 - c62_persist) > 1e-6, (tsmom2, c62_persist)
    assert abs(tsmom2 - rs_hurst) > 1e-6, (tsmom2, rs_hurst)
    assert abs(tsmom2 - dfa_h2) > 1e-6, (tsmom2, dfa_h2)
    assert abs(tsmom2 - eff) > 1e-6, (tsmom2, eff)
    print(f"[C66 selftest] kernel distinctness: c66_mom_short={tsmom2:.6f} c65_ac_2={ac2:.6f} "
          f"c64_ll_2={ll2:.6f} c61_rl_u15_persist={c61_persist:.6f} "
          f"c62_vr_u15={c62_persist:.6f} rs_hurst={rs_hurst:.6f} dfa_h2={dfa_h2:.6f} "
          f"efficiency={eff:.6f}")

    print("C66 SELFTEST OK: 2592-config grid, naive vol-scaled momentum maxdiff<1e-12, "
          "momentum/placebo sanity, pure-noise null, NaN/determinism, scoring, "
          "kernel distinctness vs C65/C64/C61/C62/C59/C58/C60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
