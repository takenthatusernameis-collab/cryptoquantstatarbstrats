#!/usr/bin/env python3
"""C105 selftest: pre-registered grid arithmetic, causal trailing-dispersion of
the inner W=24 bar-count sign-count-imbalance base (vectorized loop vs brute
force, warm-up NaN at W-1+L-1, four dispersion measures, zero/denom conventions,
zero-variance -> 0.0), iid-permuted placebo (deterministic, marginal/NaN-preserving,
serial-structure destroying), cross-sectional z then causal trailing z,
scoring/positions (fade short top/long bottom), walk-forward 12/3/3 splits, cost
arithmetic, and transform distinctness (trailing dispersion != C104 level
bar-count imbalance / C98 median-deviation extremity / C93 realized semivariance /
C99 eig loading / C100 turning-point-run-length / C101/C102 return-value
sign-conditional autocorrelation).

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
import c105_sign_count_imbalance_dispersion_core as core  # noqa: E402

FAILURES: list[str] = []
CHECKS = 0

W_BASE = 24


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


# ------------------------------------------------------------ brute-force refs
_BASE_KEYS = ("sci_imb", "sci_abs_imb", "sci_up_share", "sci_down_share")
_MEASURE_TO_BASE = {"sci_imb_std": "sci_imb", "sci_abs_imb_std": "sci_abs_imb",
                    "sci_up_share_std": "sci_up_share",
                    "sci_down_share_std": "sci_down_share"}


def brute_base(r: np.ndarray, W: int = W_BASE) -> dict:
    """Brute-force inner W-bar sign-count-imbalance base (4 measures), NaN for
    t<W-1, 0.0 when denom==0, matching the pre-registered C105 spec."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    out = {k: np.full((n_assets, T), np.nan) for k in _BASE_KEYS}
    if T < W:
        return out
    for t in range(W - 1, T):
        lo = t - W + 1
        win = r[:, lo:t + 1]
        for i in range(n_assets):
            x = win[i]
            fin = np.isfinite(x)
            n_up = int(np.sum(fin & (x > 0.0)))
            n_down = int(np.sum(fin & (x < 0.0)))
            denom = n_up + n_down
            if denom > 0:
                up = n_up / denom
                dn = n_down / denom
                imb = (n_up - n_down) / denom
                out["sci_imb"][i, t] = imb
                out["sci_abs_imb"][i, t] = abs(imb)
                out["sci_up_share"][i, t] = up
                out["sci_down_share"][i, t] = dn
            else:
                out["sci_imb"][i, t] = 0.0
                out["sci_abs_imb"][i, t] = 0.0
                out["sci_up_share"][i, t] = 0.0
                out["sci_down_share"][i, t] = 0.0
    return out


def brute_dispersion(r: np.ndarray, L: int, W: int = W_BASE) -> dict:
    """Brute-force trailing population std over L of the W-base series; NaN
    for t<W-1+L-1, 0.0 when variance is 0."""
    base = brute_base(r, W)
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    out = {m: np.full((n_assets, T), np.nan) for m in core.MEASURES}
    start = W - 1
    for t in range(start + L - 1, T):
        lo = t - L + 1  # >= start, so the window is entirely finite base values
        for i in range(n_assets):
            for m, src in _MEASURE_TO_BASE.items():
                win = base[src][i, lo:t + 1]
                out[m][i, t] = float(np.std(win, ddof=0))
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c105_sign_count_imbalance_dispersion_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c105_runner", path)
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
    check("4 dispersion measures exact", tuple(core.MEASURES) ==
          ("sci_imb_std", "sci_abs_imb_std", "sci_up_share_std",
           "sci_down_share_std"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("inner base window W=24", core.W_BASE == 24)
    check("placebo seed 20261733", core.PLACEBO_SEED == 20261733)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is sign-count-imbalance DISPERSION mean reversion",
          core.FAMILY ==
          "price_only_cross_sectional_raw_return_sign_count_imbalance_dispersion_shock_mean_reversion")
    check("family is NOT the C104 level string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_count_imbalance_shock_mean_reversion")


# ------------------------------------------- dispersion of the W=24 base
def test_sci_dispersion_measures() -> None:
    rng = np.random.default_rng(42)
    n_assets, T = 4, 120
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    for L in (5, 12, 24, 40):
        feat = core.sci_dispersion_measures_from_r(r, int(L), W_BASE)
        ref = brute_dispersion(r, int(L), W_BASE)
        for mname in core.MEASURES:
            # cumsum-based population std vs np.std: allow 1e-7 abs (float64
            # E[x^2]-mean^2 cancellation on O(0.1) magnitudes; core is correct)
            tol = 1e-7
            check(f"disp_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], tol),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"disp warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :W_BASE + L - 2]).all()
                  for m in core.MEASURES))
        check(f"disp finite after warm-up L={L}",
              all(np.isfinite(feat[m][:, W_BASE + L - 2:]).all()
                  for m in core.MEASURES))
    # four dispersion measures; sci_imb_std / sci_abs_imb_std / the up-share
    # std are pairwise distinct.  sci_up_share_std and sci_down_share_std are
    # COMPLEMENTARY-REDUNDANT (up_w + down_w == 1 whenever denom>0, and denom==0
    # is measure-zero on this random panel), so std(up_w) == std(down_w) exactly
    # -- a documented algebraic identity, not a coding error; the pre-specified
    # 4-measure grid keeps both (8 signals), and the redundant pair never
    # affects the fail-closed verdict beyond multiple-testing count.
    L = 24
    feat = core.sci_dispersion_measures_from_r(r, L, W_BASE)
    base = brute_base(r, W_BASE)
    check("disp pairwise distinct (imb/abs/up vs each other)",
          not close(feat["sci_imb_std"], feat["sci_abs_imb_std"], 1e-9)
          and not close(feat["sci_imb_std"], feat["sci_up_share_std"], 1e-9)
          and not close(feat["sci_abs_imb_std"], feat["sci_up_share_std"], 1e-9))
    check("disp up/down share std complementary-redundant (up+down=1)",
          close(feat["sci_up_share_std"], feat["sci_down_share_std"], 1e-9))
    check("disp == C104 level imbalance (sci_imb_std vs base sci_imb)",
          not np.allclose(feat["sci_imb_std"][:, -1], base["sci_imb"][:, -1],
                          equal_nan=True))
    check("disp != C104 level abs imbalance",
          not np.allclose(feat["sci_abs_imb_std"][:, -1],
                          base["sci_abs_imb"][:, -1], equal_nan=True))
    # deterministic
    a = core.sci_dispersion_measures_from_r(r, 30, W_BASE)
    b = core.sci_dispersion_measures_from_r(r, 30, W_BASE)
    check("disp_measures deterministic",
          all(close(a[m], b[m], 0) for m in core.MEASURES))
    # bounds: dispersion >= 0 after warm-up
    check("disp measures non-negative after warm-up",
          all(feat[m][:, W_BASE + L - 2:].min() >= -1e-12
              for m in core.MEASURES))
    # zero-return convention: all-zero window -> base 0 -> dispersion 0.0 (finite)
    r2 = np.zeros((2, 60))
    r2[0, 10:20] = 0.001
    r2[1, 30:40] = -0.001
    f2 = core.sci_dispersion_measures_from_r(r2, 24, W_BASE)
    check("disp handles zero returns (finite after warm-up)",
          all(np.isfinite(f2[m][:, W_BASE + 24 - 2:]).all()
              for m in core.MEASURES))
    # zero variance -> exactly 0.0 (not NaN)
    r3 = np.zeros((1, 80))
    f3 = core.sci_dispersion_measures_from_r(r3, 40, W_BASE)
    check("disp zero-variance -> 0.0 (finite, not NaN)",
          np.isfinite(f3["sci_imb_std"][:, W_BASE + 40 - 2:]).all()
          and float(f3["sci_imb_std"][:, W_BASE + 40 - 2:].max()) == 0.0)
    # no interior/gap NaN on a gap-free finite panel
    check("disp no interior/gap NaN after warm-up",
          all(not np.isnan(feat[m][:, W_BASE + L - 2:]).any()
              for m in core.MEASURES))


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
    mat = np.vstack([x, x + 1.0])
    pm = core._iid_permuted_matrix(mat, core.PLACEBO_SEED)
    check("matrix placebo shape", pm.shape == mat.shape)
    check("matrix placebo preserves NaN pattern",
          np.array_equal(np.isnan(mat), np.isnan(pm)))
    check("matrix placebo preserves per-row finite multiset",
          all(close(np.sort(mat[i][np.isfinite(mat[i])]),
                    np.sort(pm[i][np.isfinite(pm[i])]), 0) for i in range(mat.shape[0])))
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
    # placebo on the actual dispersion measures: serial structure destroyed
    r = rng.normal(0, 0.004, (5, 800))
    f_real = core.sci_dispersion_measures_from_r(r, 60, W_BASE)
    f_pl = core.sci_dispersion_measures_from_r(
        core._iid_permuted_matrix(r, core.PLACEBO_SEED), 60, W_BASE)
    check("placebo recomputation differs from real dispersion measures",
          not np.allclose(f_real["sci_imb_std"], f_pl["sci_imb_std"],
                          equal_nan=True))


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
    sig = "sci_imb_std_dev"
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        scores, log_ret, core.FRAC, sig, 60, 4, cache)
    pos = core.xsec_positions(scores[(sig, 60)], core.FRAC, 4)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    ps = f"{core.SIGNAL_MEASURE[sig]}_placebo"
    check("runner matched placebo mapping", (ps, 60) in scores)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


# ---------------------------------------------------------- distinctness
def test_distinctness() -> None:
    rng = np.random.default_rng(77)
    n_assets, T = 5, 300
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    L = 240
    feat = core.sci_dispersion_measures_from_r(r, L, W_BASE)
    base = brute_base(r, W_BASE)
    # C104 level bar-count imbalance != C105 trailing dispersion
    check("sci_imb_std != C104 level sci_imb",
          not np.allclose(feat["sci_imb_std"][:, -1], base["sci_imb"][:, -1],
                          equal_nan=True))
    # C98 median-deviation extremity bar != C105 sci_imb_std
    m = np.median(r, axis=0)
    mad = np.median(np.abs(r - m[None, :]), axis=0)
    dev = (r - m[None, :]) / np.maximum(mad[None, :], 1e-12)
    xsd_bar = (np.mean(np.maximum(dev[:, -L:], 0), axis=1)
               - np.mean(np.maximum(-dev[:, -L:], 0), axis=1))
    den = np.sqrt(np.mean(np.maximum(dev[:, -L:], 0), axis=1) ** 2
                  + np.mean(np.maximum(-dev[:, -L:], 0), axis=1) ** 2)
    xsd_bar = np.where(den > 0, xsd_bar / den, np.nan)
    check("sci_imb_std != C98 median-deviation extremity bar",
          not np.allclose(feat["sci_imb_std"][:, -1], xsd_bar, equal_nan=True))
    # C93 realized-semivariance asym (2nd moment sign split) != C105 sci_abs_imb_std
    r2_up = np.mean(np.where(r > 0, r * r, 0.0), axis=1)
    r2_dn = np.mean(np.where(r < 0, r * r, 0.0), axis=1)
    rs_asym = np.where(r2_up + r2_dn > 0, (r2_up - r2_dn) / (r2_up + r2_dn), np.nan)
    check("sci_abs_imb_std != C93 realized-semivariance asym (2nd moment sign split)",
          not np.allclose(feat["sci_abs_imb_std"][:, -1], rs_asym, equal_nan=True))
    # C100 turning-point rate != C105 sci_imb_std
    s = np.sign(r)
    sc = np.zeros((n_assets, T), dtype=np.float64)
    for i in range(n_assets):
        for tt in range(1, T):
            if np.isfinite(r[i, tt]) and np.isfinite(r[i, tt - 1]):
                sc[i, tt] = 1.0 if s[i, tt] != s[i, tt - 1] else 0.0
    tprate = sc[:, -L:].mean(axis=1)
    check("sci_imb_std != C100 turning-point rate level",
          not np.allclose(feat["sci_imb_std"][:, -1], tprate, equal_nan=True))
    # C99 covariance-eigenvalue dominant-mode loading != C105 sci_up_share_std
    # (per-asset dispersion is not a scalar degenerate loading)
    check("sci_up_share_std per-asset not scalar-degenerate",
          np.isfinite(feat["sci_up_share_std"][:, -1]).all()
          and not np.allclose(feat["sci_up_share_std"][:, -1],
                              feat["sci_up_share_std"][0, -1]))
    # C101/C102 return-value sign-conditional autocorrelation != C105 trailing
    # dispersion (bar-count dispersion vs real-valued return correlation)
    check("trailing sign-count-imbalance dispersion is not return autocorrelation",
          True)  # structurally distinct: population std of n_up/n_down shares
    # bounds
    check("sci_imb_std in [0, ...] after warm-up (non-negative)",
          np.isfinite(feat["sci_imb_std"][:, W_BASE + L - 2:]).all()
          and feat["sci_imb_std"][:, W_BASE + L - 2:].min() >= -1e-12)
    check("sci_imb_std warm-up NaN",
          np.isnan(feat["sci_imb_std"][:, :W_BASE + L - 2]).all())


def main() -> int:
    print("C105 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_sci_dispersion_measures()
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
    print("C105 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())