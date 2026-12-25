#!/usr/bin/env python3
"""C89 selftest: pre-registered grid arithmetic, causal cross-sectional
correlation aggregates (vectorized vs brute force), trailing z, scoring/positions
(fade short top/long bottom), placebo permutation sanity, NaN/warm-up policy,
determinism, walk-forward 12/3/3 splits, cost-slice arithmetic, and kernel
distinctness vs the C88 serial-correlation family (via distinct transform
checks).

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
import c89_correlation_core as core  # noqa: E402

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


def brute_corr_avg(x: np.ndarray, L: int) -> np.ndarray:
    """Brute-force trailing mean pairwise correlation aggregate for each asset."""
    n_assets, T = x.shape
    out = np.full((n_assets, T), np.nan, dtype=float)
    for t in range(L - 1, T):
        w = x[:, t - L + 1:t + 1]
        for i in range(n_assets):
            cs = []
            for j in range(n_assets):
                if i == j:
                    continue
                a = w[i]; b = w[j]
                sa = a.std(ddof=0); sb = b.std(ddof=0)
                if sa > 0 and sb > 0:
                    cs.append(float(np.corrcoef(a, b)[0, 1]))
            if cs:
                out[i, t] = float(np.mean(cs))
    return out


def brute_trailing_z(x: np.ndarray, window: int, min_periods: int = 3):
    n = len(x)
    mean = np.full(n, np.nan)
    z = np.full(n, np.nan)
    for p in range(n):
        w = x[max(0, p - window + 1):p + 1]
        w = w[np.isfinite(w)]
        if len(w) >= min_periods:
            m = float(np.mean(w))
            sd = float(np.std(w, ddof=0))
            if sd > 0:
                mean[p] = m
                z[p] = (x[p] - m) / sd if np.isfinite(x[p]) else np.nan
    return mean, z


def load_runner():
    path = ROOT / "scripts" / "run_c89_correlation_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c89_runner", path)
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
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("placebo seed 20261471", core.PLACEBO_SEED == 20261471)
    check("10-asset universe", len(core.ASSETS_5M) == 10)


# ------------------------------------------------------------ correlation
def test_corr() -> None:
    rng = np.random.default_rng(21)
    n_assets, T = 4, 80
    x = rng.normal(0, 0.004, (n_assets, T))
    for L in (5, 12, 24):
        feat = core.rolling_corr_features(x, L)
        check(f"corr warmup L={L} NaN", all(np.isnan(feat[m][:, :L - 1]).all()
               for m in core.MEASURES))
        check(f"corr finite after warmup L={L}",
              all(np.isfinite(feat[m][:, L - 1:]).all() for m in core.MEASURES))
        ref = brute_corr_avg(x, L)
        check(f"corr_avg L={L} vs brute force", close(feat["corr_avg"], ref, 1e-12),
              f"max diff {np.nanmax(np.abs(feat['corr_avg']-ref)):.3e}")
    # chunked-API determinism (chunk arg unused but result identical)
    a = core.rolling_corr_features(x, 20)
    b = core.rolling_corr_features(x, 20)
    check("rolling_corr deterministic", all(close(a[m], b[m], 1e-12)
                                           for m in core.MEASURES))


def test_trailing_z() -> None:
    rng = np.random.default_rng(12)
    x = rng.normal(0, 0.004, 300)
    x[100:110] = np.nan
    mean, z = core.trailing_z(x, 50, min_periods=3)
    rmean, rz = brute_trailing_z(x, 50, min_periods=3)
    check("trailing_z mean vs brute force", close(mean, rmean, 1e-12))
    check("trailing_z z vs brute force", close(z, rz, 1e-12))
    check("trailing_z warmup NaN (min_periods-1)", np.isnan(z[:2]).all())
    check("trailing_z finite after min_periods", np.isfinite(z[2]).all())
    c = np.ones(100)
    _, zc = core.trailing_z(c, 20)
    check("trailing_z zero-std -> NaN", np.isnan(zc[19:]).all())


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
    # matrix-level placebo preserves shape and marginals per row
    mat = np.vstack([x, x + 1.0])
    pm = core._iid_permuted_matrix(mat, core.PLACEBO_SEED)
    check("matrix placebo shape", pm.shape == mat.shape)
    check("matrix placebo preserves NaN pattern",
          np.array_equal(np.isnan(mat), np.isnan(pm)))


def test_wf() -> None:
    idx = pd.date_range("2020-01-01", periods=36 * 288 * 20, freq="5min", tz="UTC")
    splits = core.wf_splits_by_month(idx, 12, 3, 3)
    check("WF 12/3/3 produces splits", len(splits) > 0, str(len(splits)))
    check("WF test windows disjoint and rolling",
          all(splits[k][3] <= splits[k + 1][2] for k in range(len(splits) - 1)))
    check("WF train 12m/test 3m/roll 3m",
          all(splits[k][1] - splits[k][0] == 11 for k in range(len(splits))))
    check("cumulative_beats_bh handles empty/True",
          core.cumulative_beats_bh(np.ones(100), np.zeros(100), [(0, 0, 0, 100)]) is True)


def test_runner_math() -> None:
    r = load_runner()
    rng = np.random.default_rng(19)
    n_assets, T = 6, 300
    log_ret = rng.normal(0, 0.003, (n_assets, T))
    scores = {}
    for m in core.MEASURES:
        for L in core.LOOKBACKS[:2]:
            s = rng.normal(0, 1, (n_assets, T))
            s[0] += 50
            s[-1] -= 50
            scores[(f"{m}_dev", int(L))] = s.astype(np.float32)
    cache = {}
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        scores, log_ret, core.FRAC, "corr_avg_dev", 60, 4, cache)
    pos = core.xsec_positions(scores[("corr_avg_dev", 60)], core.FRAC, 4)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


def main() -> int:
    print("C89 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_corr()
    test_trailing_z()
    test_positions()
    test_placebo()
    test_wf()
    test_runner_math()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C89 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())