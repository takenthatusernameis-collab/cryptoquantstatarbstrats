#!/usr/bin/env python3
"""C92 selftest: pre-registered grid arithmetic, causal trailing beta and
beta-neutral residual returns (vs brute force), beta-neutral residual tail/jump
convexity measures (vectorized vs brute force, warm-up NaN, four distinct
transforms, degenerate-fallback behavior, iid-permuted placebo (deterministic,
marginal/NaN-preserving, serial-structure destroying), trailing z, scoring/
positions (fade short top/long bottom), runner gross/turnover, walk-forward
12/3/3 splits, cost arithmetic, and transform distinctness (beta-neutral residual
tail/jump convexity != raw return / raw vol risk-reversal / C91 full-vol RR).

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c92_residual_tail_jump_convexity_core as core  # noqa: E402

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name}: {detail}")
    else:
        print(f"ok   {name}")


def close(a, b, tol=1e-12) -> bool:
    return bool(np.allclose(np.asarray(a, dtype=float),
                            np.asarray(b, dtype=float), rtol=0, atol=tol,
                            equal_nan=True))


def brute_beta(r: np.ndarray, m: np.ndarray, window: int, min_window: int) -> np.ndarray:
    n_assets, T = r.shape
    beta = np.full((n_assets, T), np.nan)
    for i in range(n_assets):
        for t in range(min_window - 1, T):
            start = max(0, t + 1 - window)
            x = m[start:t + 1]
            y = r[i, start:t + 1]
            cnt = t + 1 - start
            if cnt < min_window:
                continue
            xm = x - x.mean()
            ym = y - y.mean()
            var = float(np.mean(xm * xm))
            if var <= 0:
                continue
            beta[i, t] = float(np.mean(xm * ym) / var)
    return beta


def brute_rj(e: np.ndarray, L: int, tail_k: float = 2.5) -> dict:
    """Brute-force reference for C92 residual tail/jump convexity measures."""
    n_assets, T = e.shape
    out = {m: np.full((n_assets, T), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        for t in range(L - 1, T):
            w = e[i, t - L + 1:t + 1]
            sigma = float(np.sqrt(np.mean(w * w)))
            if not (np.isfinite(sigma) and sigma > 0):
                continue
            thr = tail_k * sigma
            tu_sum = float(np.mean(np.where(w > thr, w * w, 0.0)))
            td_sum = float(np.mean(np.where(w < -thr, w * w, 0.0)))
            tu = float(np.sqrt(max(tu_sum, 0.0)))
            td = float(np.sqrt(max(td_sum, 0.0)))
            full_up = float(np.sqrt(max(np.mean(np.where(w > 0, w * w, 0.0)), 0.0)))
            full_dn = float(np.sqrt(max(np.mean(np.where(w < 0, w * w, 0.0)), 0.0)))
            if tu_sum == 0.0 and td_sum == 0.0:
                tu, td = full_up, full_dn
            if not (np.isfinite(tu) and np.isfinite(td) and tu + td > 0):
                continue
            den_sum = tu + td
            den_sq = tu * tu + td * td
            out["rj_asym"][i, t] = (tu - td) / den_sum
            out["rj_ratio"][i, t] = np.log((tu + 1e-12) / (td + 1e-12))
            out["rj_share"][i, t] = (tu * tu) / den_sq
            out["rj_bar"][i, t] = (tu - td) / np.sqrt(den_sq)
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c92_residual_tail_jump_convexity_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c92_runner", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ grid
def test_grid() -> None:
    check("N_TRIALS == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    n = (len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
         len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS))
    check("cartesian product == 2592", n == 2592, str(n))
    check("8 signals (4 measures x dev/placebo)",
          len(core.SIGNALS) == 8 and len(core.REAL_SIGNALS) == 4
          and len(core.PLACEBO_SIGNALS) == 4)
    check("4 measures exact", tuple(core.MEASURES) ==
          ("rj_asym", "rj_ratio", "rj_share", "rj_bar"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("beta window 240 / min 32",
          core.BETA_WINDOW == 240 and core.BETA_MIN_WINDOW == 32)
    check("placebo seed 20261713", core.PLACEBO_SEED == 20261713)
    check("tail_k 2.5", core.TAIL_K == 2.5)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))


# ------------------------------------------------------- beta / residuals
def test_beta_residuals() -> None:
    rng = np.random.default_rng(31)
    n_assets, T = 4, 120
    m = rng.normal(0, 0.004, T)
    r = np.empty((n_assets, T))
    for i in range(n_assets):
        r[i] = 0.8 * m + rng.normal(0, 0.004, T)
    r[0, 0] = 0.0
    r[1:, 0] = 0.0
    for window, min_window in ((20, 8), (40, 12)):
        beta = core.rolling_beta(r, m, window=window, min_window=min_window)
        ref = brute_beta(r, m, window, min_window)
        check(f"rolling_beta L={window}/{min_window} vs brute force",
              close(beta, ref, 1e-12),
              f"max diff {np.nanmax(np.abs(beta-ref)):.3e}")
        check(f"rolling_beta warm-up NaN L={window}/{min_window}",
              np.isnan(beta[:, :min_window - 1]).all())
        check(f"rolling_beta finite after min_window L={window}/{min_window}",
              np.isfinite(beta[:, min_window - 1:]).all())
    e = core.resid_returns(r, m, beta)
    beta20 = core.rolling_beta(r, m, window=20, min_window=8)
    e20 = core.resid_returns(r, m, beta20)
    check("resid_returns e==r-beta*m where beta finite",
          close(e20[:, 7:], r[:, 7:] - beta20[:, 7:] * m[None, 7:], 1e-12))
    check("resid_returns undefined beta -> e=r (no hedge)",
          close(e20[:, :7], r[:, :7], 0))
    check("resid_returns first bar zero", abs(float(e[0, 0])) < 1e-15)
    check("resid_returns differs from raw return",
          not np.allclose(e, r, equal_nan=True))


# ---------------------------------------------------------- RJ measures
def test_rj_measures() -> None:
    rng = np.random.default_rng(41)
    n_assets, T = 4, 80
    e = rng.normal(0, 0.004, (n_assets, T))
    e[0] = np.cumsum(rng.normal(0, 0.001, T))  # persistent level component
    for L in (5, 12, 24, 40):
        feat = core.rj_measures_from_e(e, L)
        ref = brute_rj(e, L)
        for mname in core.MEASURES:
            check(f"rj_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], 1e-12),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"rj warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :L - 1]).all() for m in core.MEASURES))
    # four distinct transforms; none is an algebraic duplicate of another
    L = 24
    feat = core.rj_measures_from_e(e, L)
    check("rj measures distinct (no exact duplicate)",
          not (close(feat["rj_asym"], feat["rj_ratio"], 1e-9)
               or close(feat["rj_asym"], feat["rj_share"], 1e-9)
               or close(feat["rj_asym"], feat["rj_bar"], 1e-9)
               or close(feat["rj_ratio"], feat["rj_share"], 1e-9)
               or close(feat["rj_ratio"], feat["rj_bar"], 1e-9)
               or close(feat["rj_share"], feat["rj_bar"], 1e-9)))
    # scale invariance: doubling e scales tail/full vols but leaves all four unchanged
    e2 = e * 2.0
    feat24 = core.rj_measures_from_e(e, 24)
    feat2 = core.rj_measures_from_e(e2, 24)
    check("rj measures scale-invariant to e scaling",
          close(feat2["rj_asym"], feat24["rj_asym"], 1e-10)
          and close(feat2["rj_share"], feat24["rj_share"], 1e-10)
          and close(feat2["rj_bar"], feat24["rj_bar"], 1e-10)
          and close(feat2["rj_ratio"][np.abs(feat24["rj_asym"]) < 1 - 1e-12],
                    feat24["rj_ratio"][np.abs(feat24["rj_asym"]) < 1 - 1e-12], 1e-6))
    # degenerate fallback: a window with |e| <= 2.5*sigma everywhere has both
    # tail sums zero -> fallback to full up/dn vols
    e_small = np.ones((1, 40)) * 0.001
    f_small = core.rj_measures_from_e(e_small, 10)
    check("rj degenerate window finite via fallback (not NaN)",
          all(np.isfinite(f_small[m][:, 9:]).all() for m in core.MEASURES))
    # all-zero window -> NaN (sigma==0)
    check("rj all-zero window -> NaN",
          np.isnan(core.rj_measures_from_e(np.zeros((1, 40)), 10)["rj_asym"][0, 9:]).all())
    # deterministic
    a = core.rj_measures_from_e(e, 30)
    b = core.rj_measures_from_e(e, 30)
    check("rj_measures deterministic",
          all(close(a[m], b[m], 0) for m in core.MEASURES))


# ---------------------------------------------------------------- placebo
def test_placebo() -> None:
    rng = np.random.default_rng(14)
    x = rng.normal(0, 0.004, 500)
    x[70:80] = np.nan
    p1 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    p2 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    check("placebo deterministic", close(p1, p2, 0))
    check("placebo preserves NaN pattern", np.array_equal(np.isnan(x), np.isnan(p1)))
    check("placebo preserves finite multiset",
          close(np.sort(x[np.isfinite(x)]), np.sort(p1[np.isfinite(p1)]), 0))
    check("placebo destroys ordering (not identity)",
          not np.allclose(x, p1, equal_nan=True))
    # matrix-level placebo preserves shape and per-row marginals/NaN pattern
    mat = np.vstack([x, x + 1.0])
    pm = core._iid_permuted_matrix(mat, core.PLACEBO_SEED)
    check("matrix placebo shape", pm.shape == mat.shape)
    check("matrix placebo preserves NaN pattern",
          np.array_equal(np.isnan(mat), np.isnan(pm)))
    check("matrix placebo preserves per-row finite multiset",
          all(close(np.sort(mat[i][np.isfinite(mat[i])]),
                   np.sort(pm[i][np.isfinite(pm[i])]), 0) for i in range(mat.shape[0])))
    # serial-structure destruction on a persistent per-asset panel
    n_assets, T = 6, 600
    eps = rng.normal(0, 0.004, (n_assets, T))
    e = np.zeros_like(eps)
    for i in range(n_assets):
        e[i, 0] = eps[i, 0]
        for t in range(1, T):
            e[i, t] = 0.9 * e[i, t - 1] + eps[i, t]
    ep = core._iid_permuted_matrix(e, core.PLACEBO_SEED)
    def ac1(x):
        x = x - x.mean()
        return float(np.sum(x[:-1] * x[1:]) / np.sum(x * x))
    check("placebo destroys lag-1 residual autocorrelation",
          all(abs(ac1(ep[i])) < 0.25 for i in range(n_assets))
          and abs(ac1(e[0])) > 0.5)


# ------------------------------------------------------------- trailing z
def test_trailing_z() -> None:
    rng = np.random.default_rng(12)
    x = rng.normal(0, 0.004, 300)
    x[100:110] = np.nan
    mean, z = core.trailing_z(x, 50, min_periods=3)
    rmean = np.full(300, np.nan)
    rz = np.full(300, np.nan)
    for p in range(300):
        w = x[max(0, p - 50 + 1):p + 1]
        w = w[np.isfinite(w)]
        if len(w) >= 3:
            mu = float(np.mean(w))
            sd = float(np.std(w, ddof=0))
            if sd > 0:
                rmean[p] = mu
                rz[p] = (x[p] - mu) / sd if np.isfinite(x[p]) else np.nan
    check("trailing_z mean vs brute force", close(mean, rmean, 1e-12))
    check("trailing_z z vs brute force", close(z, rz, 1e-12))
    check("trailing_z warm-up NaN (min_periods-1)", np.isnan(z[:2]).all())
    check("trailing_z finite after min_periods", np.isfinite(z[2]).all())
    c = np.ones(100)
    _, zc = core.trailing_z(c, 20)
    check("trailing_z zero-std -> NaN", np.isnan(zc[19:]).all())


# ------------------------------------------------------------- positions
def test_positions() -> None:
    rng = np.random.default_rng(13)
    n_assets, T = 10, 40
    score = rng.normal(0, 1, (n_assets, T))
    score[0] += 100
    score[9] -= 100
    pos = core.xsec_positions(score, 1 / 3, 4)
    check("positions shape", pos.shape == (n_assets, T))
    check("positions first bar flat (lag)", np.all(pos[:, 0] == 0))
    t = 5
    order = np.argsort(-score[:, t - 1])
    top = order[:3]
    bottom = order[-3:]
    middle = np.setdiff1d(np.arange(n_assets), np.concatenate([top, bottom]))
    check("positions short top (negative)", np.all(pos[top, t] < 0))
    check("positions long bottom (positive)", np.all(pos[bottom, t] > 0))
    check("positions middle flat", np.all(pos[middle, t] == 0))
    check("positions long weights sum 0.5", abs(pos[bottom, t].sum() - 0.5) < 1e-12)
    check("positions short weights sum -0.5", abs(pos[top, t].sum() + 0.5) < 1e-12)
    score2 = score.copy()
    score2[:, 10] = np.nan
    pos2 = core.xsec_positions(score2, 1 / 3, 1)
    check("positions NaN bar flat", np.all(pos2[:, 11] == 0))
    check("positions H=4 holds segment constant", close(pos[:, 6], pos[:, 5], 1e-15))


# ------------------------------------------------------------------- WF
def test_wf() -> None:
    idx = pd.date_range("2020-01-01", periods=36 * 288 * 20, freq="5min", tz="UTC")
    splits = core.wf_splits_by_month(idx, 12, 3, 3)
    check("WF 12/3/3 produces splits", len(splits) > 0, str(len(splits)))
    check("WF test windows disjoint and rolling",
          all(splits[k][3] <= splits[k + 1][2] for k in range(len(splits) - 1)))
    check("WF train 12m/test 3m/roll 3m",
          all(splits[k][1] - splits[k][0] == 11 for k in range(len(splits))))
    check("cumulative_beats_bh handles empty/True",
          core.cumulative_beats_bh(np.ones(100), np.zeros(100),
                                   [(0, 0, 0, 100)]) is True)
    check("cumulative_beats_bh false when losing",
          core.cumulative_beats_bh(np.zeros(100), np.ones(100),
                                   [(0, 0, 0, 100)]) is False)


# -------------------------------------------------------------- runner math
def test_runner_math() -> None:
    r = load_runner()
    check("runner grid N_TRIALS == 2592", r.N_TRIALS == 2592)
    check("runner signals == core signals", list(r.SIGNALS) == list(core.SIGNALS))
    rng = np.random.default_rng(19)
    n_assets, T = 6, 300
    log_ret = rng.normal(0, 0.003, (n_assets, T))
    scores = {}
    for mname in core.MEASURES:
        for L in core.LOOKBACKS[:2]:
            s = rng.normal(0, 1, (n_assets, T))
            s[0] += 50
            s[-1] -= 50
            scores[(f"{mname}_dev", int(L))] = s.astype(np.float32)
            scores[(f"{mname}_placebo", int(L))] = s.astype(np.float32)
    cache = {}
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        scores, log_ret, core.FRAC, "rj_asym_dev", 60, 4, cache)
    pos = core.xsec_positions(scores[("rj_asym_dev", 60)], core.FRAC, 4)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    check("runner matched placebo mapping",
      (f"{core.SIGNAL_MEASURE['rj_asym_dev']}_placebo", 60) in scores)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


# ---------------------------------------------------------- distinctness
def test_distinctness() -> None:
    rng = np.random.default_rng(77)
    n_assets, T = 5, 200
    m = rng.normal(0, 0.004, T)
    r = np.empty((n_assets, T))
    for i in range(n_assets):
        r[i] = 0.9 * m + rng.normal(0, 0.004, T)
    r[:, 0] = 0.0
    beta = core.rolling_beta(r, m, window=40, min_window=10)
    e = core.resid_returns(r, m, beta)
    check("beta-neutral residual != raw return (not C76 residual RETURN)",
          not np.allclose(e, r, equal_nan=True))
    # C80-style residual-level drawdown depth must differ from C92's rj asym
    S = np.cumsum(e, axis=1)
    raw_depth = np.full((n_assets, T), np.nan)
    for i in range(n_assets):
        for t in range(23, T):
            w = S[i, t - 23:t + 1]
            scale = float(np.sqrt(np.mean(e[i, t - 23:t + 1] ** 2)))
            if scale > 0:
                raw_depth[i, t] = (np.max(w) - S[i, t]) / scale
    rj_asym = core.rj_measures_from_e(e, 24)["rj_asym"]
    check("RJ asym != C80-style residual drawdown depth (not C80)",
          not np.allclose(rj_asym, raw_depth, equal_nan=True))
    # C92 tail/jump convexity != C91 full up/down vol risk reversal
    up_vol = np.sqrt(np.mean(np.where(e > 0, e * e, 0.0), axis=1))
    dn_vol = np.sqrt(np.mean(np.where(e < 0, e * e, 0.0), axis=1))
    c91_rr = (up_vol - dn_vol) / (up_vol + dn_vol)
    c92_bar = core.rj_measures_from_e(e, 200)["rj_bar"][:, -1]
    check("C92 RJ bar != C91 full-vol risk reversal (not C91)",
          not np.allclose(c92_bar, c91_rr, equal_nan=True))
    # C92 RJ bar != raw (non-beta-neutral) idio-vol risk reversal (not C151)
    up_r = np.sqrt(np.mean(np.where(r > 0, r * r, 0.0), axis=1))
    dn_r = np.sqrt(np.mean(np.where(r < 0, r * r, 0.0), axis=1))
    raw_rr = (up_r - dn_r) / (up_r + dn_r)
    check("C92 beta-neutral RJ != raw idio-vol RR (not C151)",
          not np.allclose(c92_bar, raw_rr, equal_nan=True))
    # RJ bar finite/bounded in [-1,1]
    check("RJ bar finite/bounded", np.isfinite(c92_bar[119:]).all()
          and np.nanmax(np.abs(c92_bar)) <= 1.0 + 1e-9)


def main() -> int:
    print("C92 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_beta_residuals()
    test_rj_measures()
    test_placebo()
    test_trailing_z()
    test_positions()
    test_wf()
    test_runner_math()
    test_distinctness()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C92 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
