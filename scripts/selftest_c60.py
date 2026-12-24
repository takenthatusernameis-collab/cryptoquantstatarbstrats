#!/usr/bin/env python3
"""C60 selftest: pre-registered grid arithmetic, vectorized MF-DFA vs an
independent naive explicit per-segment reference (maxdiff < 1e-12), white-noise
/ multifractal sanity, NaN propagation, determinism, scoring/positions, and
kernel-distinctness vs the C59 R/S Hurst and C58 efficiency families. Writes no
campaign artifacts. Validation only -- never campaign progress and never a
substitute for the full literal sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c60_dfa_features.py"
RUNNER = ROOT / "scripts" / "run_c60_dfa_xsec_oos.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _dfa_naive_window(y: np.ndarray, scales, qs) -> dict:
    """Independent naive MF-DFA: explicit per-segment loops and np.polyfit."""
    n = len(y)
    out = {}
    for q in qs:
        logs = []
        logf = []
        for s in scales:
            nseg = n // s
            if nseg < 4:
                continue
            fvals = []
            for i in range(nseg):
                seg = y[i * s:(i + 1) * s]
                x = np.arange(s, dtype=float)
                xc = x - x.mean()
                coef = np.polyfit(xc, seg, 1)
                fit = np.polyval(coef, xc)
                e = seg - fit
                a = np.abs(e)
                if q == 0:
                    f = float(np.exp(np.mean(np.log(np.maximum(a, 1e-300)))))
                else:
                    f = float(np.mean(a ** q) ** (1.0 / q))
                fvals.append(f)
            fvals = np.asarray(fvals, dtype=float)
            if q == 0:
                val = float(np.exp(np.mean(np.log(np.maximum(fvals, 1e-300)))))
            else:
                val = float(np.mean(fvals ** q) ** (1.0 / q))
            if np.isfinite(val) and val > 0:
                logs.append(math.log(float(s)))
                logf.append(math.log(val))
        if len(logs) >= 3:
            lx = np.asarray(logs)
            ly = np.asarray(logf)
            xm = lx.mean()
            ym = ly.mean()
            out[f"dfa_h{int(q)}"] = float(np.dot(lx - xm, ly - ym) / np.dot(lx - xm, lx - xm))
        else:
            out[f"dfa_h{int(q)}"] = float("nan")
    out["dfa_spread"] = out["dfa_h0"] - out["dfa_h2"]
    return out


def _rng_walk(n: int, seed: int, arma: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0, 0.0025, size=n)
    if arma:
        for t in range(1, n):
            r[t] += arma * r[t - 1]
    return r


def main() -> int:
    b = _load(BUILDER, "c60_build")
    r = _load(RUNNER, "c60_runner")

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
    assert not any("hurst" in s for s in r.SIGNALS)
    assert set(r.MEASURE_KEYS) == {"dfa_h0", "dfa_h1", "dfa_h2", "dfa_spread"}

    # ---- vectorized vs naive explicit reference (maxdiff < 1e-12) ----
    scales = (4, 8, 16, 32, 64, 128)
    qs = (0, 1, 2)
    worst = 0.0
    for seed in (11, 12, 13, 14):
        for arma in (0.0, 0.2, 0.6):
            y = np.cumsum(_rng_walk(4096, seed, arma))
            win = y[-1024:]
            got = b._dfa_measures_window(win, scales, qs)
            want = _dfa_naive_window(win, scales, qs)
            for k in want:
                if np.isfinite(got[k]) and np.isfinite(want[k]):
                    worst = max(worst, abs(float(got[k]) - float(want[k])))
    assert worst < 1e-12, f"DFA maxdiff vs naive = {worst}"
    print(f"[C60 selftest] vectorized vs naive DFA maxdiff = {worst:.3e}")

    # ---- white-noise sanity: all alphas ~0.5, spread ~0 (W=1024) ----
    w = np.random.default_rng(20261460).normal(0.0, 1.0, 300000)
    yw = np.cumsum(w)
    white = b._dfa_measures_window(yw[-1024:], scales, qs)
    assert abs(white["dfa_h2"] - 0.5) < 0.12, white
    assert abs(white["dfa_h0"] - 0.5) < 0.12, white
    assert abs(white["dfa_h1"] - 0.5) < 0.12, white
    assert abs(white["dfa_spread"]) < 0.12, white
    print(f"[C60 selftest] white noise W=1024: " +
          ", ".join(f"{k}={white[k]:.4f}" for k in ("dfa_h0", "dfa_h1", "dfa_h2", "dfa_spread")))

    # ---- multifractal sanity: positive spread, h0 > h2 ----
    rng = np.random.default_rng(31337)
    n = 300000
    w = rng.normal(0.0, 1.0, n)
    f = np.exp(rng.normal(0.0, 0.8, n))
    ymf = np.cumsum(w * f)
    multi = b._dfa_measures_window(ymf[-1024:], scales, qs)
    assert multi["dfa_spread"] > 0.02, multi
    assert multi["dfa_h0"] > multi["dfa_h2"], multi
    print(f"[C60 selftest] multifractal synthetic: " +
          ", ".join(f"{k}={multi[k]:.4f}" for k in ("dfa_h0", "dfa_h1", "dfa_h2", "dfa_spread")))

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
        assert np.isfinite(real1[k][b.W_DFA - 1:]).any()
        assert np.array_equal(real1[k], real2[k], equal_nan=True), k
        assert np.array_equal(placebo1[k], placebo2[k], equal_nan=True), k
        assert np.isfinite(real1[k][b.W_DFA - 1:]).mean() > 0.9
    # placebo is an i.i.d. surrogate: its DFA is finite and distinct from the
    # real series on this trending input
    assert not np.allclose(real1["dfa_h2"], placebo1["dfa_h2"], equal_nan=True)
    # NaN policy: first W_dfa-1 bars are NaN, later bars defined
    assert np.isnan(real1["dfa_h2"][: b.W_DFA - 1]).all()
    assert np.isfinite(real1["dfa_h2"][b.W_DFA - 1]).all()
    print("[C60 selftest] full _asset_features shapes/NaNs/determinism OK")

    # ---- scoring/positions determinism and finiteness ----
    rng2 = np.random.default_rng(20261459)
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
    pos = r.xsec_positions(scores[("dfa_h2_dev", 60)], r.FRAC, 4)
    assert pos.shape == (4, 4000)
    assert np.isfinite(pos).all()
    print("[C60 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- kernel distinctness vs C59 R/S Hurst and C58 efficiency ----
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

    y = np.cumsum(_rng_walk(4096, 777, arma=0.4))[-1024:]
    dfa_h2 = b._dfa_measures_window(y, scales, qs)["dfa_h2"]
    rs_hurst = _rs_hurst_window(y, (4, 8, 16, 32, 64))
    assert np.isfinite(dfa_h2) and np.isfinite(rs_hurst)
    assert abs(dfa_h2 - rs_hurst) > 1e-6, (dfa_h2, rs_hurst)
    # C58-style fixed-block efficiency is a different scalar entirely: a
    # random-walk efficiency near 0 vs DFA exponent near 0.5
    eff = abs(y[-1] - y[0]) / np.sum(np.abs(np.diff(y))) if len(y) > 1 else float("nan")
    assert np.isfinite(eff)
    assert abs(dfa_h2 - eff) > 1e-6
    print(f"[C60 selftest] kernel distinctness: dfa_h2={dfa_h2:.6f} "
          f"rs_hurst={rs_hurst:.6f} efficiency={eff:.6f}")

    print("C60 SELFTEST OK: 2592-config grid, naive DFA equality maxdiff<1e-12, "
          "white-noise/multifractal sanity, NaN/determinism, scoring, kernel distinctness")
    return 0


if __name__ == "__main__":
    sys.exit(main())