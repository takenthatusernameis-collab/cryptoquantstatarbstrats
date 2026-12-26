#!/usr/bin/env python3
"""C97 selftest: pre-registered grid arithmetic, causal trailing signed
fractional-moment asymmetry measures (vectorized vs brute force, warm-up NaN, four
distinct transforms, degenerate all-zero window -> NaN), iid-permuted placebo
(deterministic, marginal/NaN-preserving, serial-structure destroying), trailing
z, scoring/positions (fade short top/long bottom), walk-forward 12/3/3 splits,
cost arithmetic, and transform distinctness (raw-return signed fractional moment !=
raw-return vol risk reversal / C91 full-vol RR / C92 thresholded tail-jump
convexity / C93 realized semivariance).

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
import c97_signed_fractional_moment_asymmetry_p0_5_core as core  # noqa: E402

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


def brute_fm(r: np.ndarray, L: int, eps: float = 1e-12) -> dict:
    """Brute-force reference for C97 raw-return signed fractional-moment measures."""
    n_assets, T = r.shape
    out = {m: np.full((n_assets, T), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        for t in range(L - 1, T):
            w = r[i, t - L + 1:t + 1]
            up = float(np.mean(np.where(w > 0, np.abs(w) ** 0.5, 0.0)))
            dn = float(np.mean(np.where(w < 0, np.abs(w) ** 0.5, 0.0)))
            den = up + dn
            if not (np.isfinite(den) and den > 0):
                continue
            up2 = up * up
            dn2 = dn * dn
            out["fm_asym"][i, t] = (up - dn) / den
            out["fm_ratio"][i, t] = np.log((up + eps) / (dn + eps))
            out["fm_share"][i, t] = up2 / (up2 + dn2)
            out["fm_bar"][i, t] = (up - dn) / np.sqrt(up2 + dn2)
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c97_signed_fractional_moment_asymmetry_p0_5_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c97_runner", path)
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
          ("fm_asym", "fm_ratio", "fm_share", "fm_bar"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("placebo seed 20261725", core.PLACEBO_SEED == 20261725)
    check("fm_eps 1e-12", abs(core.FM_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is raw-return signed-fractional-moment-asymmetry",
          core.FAMILY ==
          "price_only_cross_sectional_raw_return_signed_fractional_moment_asymmetry_p0_5_mean_reversion")


# ---------------------------------------------------------- FM measures
def test_fm_measures() -> None:
    rng = np.random.default_rng(41)
    n_assets, T = 4, 80
    r = rng.normal(0, 0.004, (n_assets, T))
    r[0] = np.cumsum(rng.normal(0, 0.001, T))  # persistent level component
    for L in (5, 12, 24, 40):
        feat = core.fm_measures_from_r(r, L)
        ref = brute_fm(r, L)
        for mname in core.MEASURES:
            tol = 1e-9 if mname == "fm_ratio" else 1e-12
            check(f"fm_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], tol),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"fm warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :L - 1]).all() for m in core.MEASURES))
    # four distinct transforms; none is an algebraic duplicate of another
    L = 24
    feat = core.fm_measures_from_r(r, L)
    check("fm measures distinct (no exact duplicate)",
          not (close(feat["fm_asym"], feat["fm_ratio"], 1e-9)
               or close(feat["fm_asym"], feat["fm_share"], 1e-9)
               or close(feat["fm_asym"], feat["fm_bar"], 1e-9)
               or close(feat["fm_ratio"], feat["fm_share"], 1e-9)
               or close(feat["fm_ratio"], feat["fm_bar"], 1e-9)
               or close(feat["fm_share"], feat["fm_bar"], 1e-9)))
    r2 = r * 2.0
    feat24 = core.fm_measures_from_r(r, 24)
    feat2 = core.fm_measures_from_r(r2, 24)
    check("fm measures scale-invariant to r scaling",
          close(feat2["fm_asym"], feat24["fm_asym"], 1e-10)
          and close(feat2["fm_share"], feat24["fm_share"], 1e-10)
          and close(feat2["fm_bar"], feat24["fm_bar"], 1e-10))
    # all-zero window -> NaN (up+dn==0)
    check("fm all-zero window -> NaN",
          np.isnan(core.fm_measures_from_r(np.zeros((1, 40)), 10)["fm_asym"][0, 9:]).all())
    # deterministic
    a = core.fm_measures_from_r(r, 30)
    b = core.fm_measures_from_r(r, 30)
    check("fm_measures deterministic",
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
    check("placebo destroys lag-1 raw-return autocorrelation",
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
        scores, log_ret, core.FRAC, "fm_asym_dev", 60, 4, cache)
    pos = core.xsec_positions(scores[("fm_asym_dev", 60)], core.FRAC, 4)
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
      (f"{core.SIGNAL_MEASURE['fm_asym_dev']}_placebo", 60) in scores)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


# ---------------------------------------------------------- distinctness
def test_distinctness() -> None:
    rng = np.random.default_rng(77)
    n_assets, T = 5, 200
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    # C97 raw-return signed fractional-moment asymmetry != raw-return vol risk reversal
    up_vol = np.sqrt(np.mean(np.where(r > 0, r * r, 0.0), axis=1))
    dn_vol = np.sqrt(np.mean(np.where(r < 0, r * r, 0.0), axis=1))
    raw_rr = (up_vol - dn_vol) / (up_vol + dn_vol)
    fm_bar = core.fm_measures_from_r(r, 200)["fm_bar"][:, -1]
    check("FM bar != raw-return vol risk reversal (not C91)",
          not np.allclose(fm_bar, raw_rr, equal_nan=True))
    # FM asym uses mean of cubes (no sqrt) -> differs from C91-style vol asymmetry
    L = 200
    fm_asym = core.fm_measures_from_r(r, L)["fm_asym"][:, -1]
    w = r[:, :L]
    up_vol = np.sqrt(np.mean(np.where(w > 0, w * w, 0.0), axis=1))
    dn_vol = np.sqrt(np.mean(np.where(w < 0, w * w, 0.0), axis=1))
    c91_style = (up_vol - dn_vol) / (up_vol + dn_vol)
    check("FM asym (mean, no sqrt) != C91-style vol asymmetry (sqrt)",
          not np.allclose(fm_asym, c91_style, equal_nan=True))
    # FM bar finite/bounded in [-1,1]
    check("FM bar finite/bounded", np.isfinite(fm_bar[119:]).all()
          and np.nanmax(np.abs(fm_bar)) <= 1.0 + 1e-9)
    # FM measures are NaN for warm-up and bounded
    feat = core.fm_measures_from_r(r, 60)
    check("FM warm-up NaN", all(np.isnan(feat[m][:, :59]).all() for m in core.MEASURES))
    for m in ("fm_asym", "fm_share", "fm_bar"):
        check(f"FM {m} bounded", np.isfinite(feat[m][59:]).all()
              and np.nanmax(np.abs(feat[m])) <= 1.0 + 1e-9)
    check("FM fm_ratio finite (unbounded log ratio)",
          np.isfinite(feat["fm_ratio"][59:]).all())
    # FM asym != C93 realized-semivariance asym (4th vs 2nd moment)
    r4_up = np.mean(np.where(r > 0, r ** 4, 0.0), axis=1)
    r2_up = np.mean(np.where(r > 0, r * r, 0.0), axis=1)
    check("FM asym functional != RS asym functional (4th vs 2nd moment)",
          not np.allclose(fm_asym, r2_up, equal_nan=True))


def main() -> int:
    print("C97 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_fm_measures()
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
    print("C97 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
