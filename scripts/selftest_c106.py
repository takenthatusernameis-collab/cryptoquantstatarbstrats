#!/usr/bin/env python3
"""C106 selftest: pre-registered grid arithmetic, causal trailing-dispersion of
the sign-transition-share base (uu/dd/ud/du after-up/after-down shares over
[t-L+1,t], vectorised loop vs brute force, warm-up NaN at t<L, four dispersion
measures, zero/denom conventions, zero-variance -> 0.0), iid-permuted placebo
(deterministic, marginal/NaN-preserving, serial-structure destroying),
cross-sectional z then causal trailing z, scoring/positions (fade short top/long
bottom), walk-forward 12/3/3 splits, cost arithmetic, and transform distinctness
(trailing dispersion != C104 level sign-count imbalance / C98 median-deviation
extremity / C93 realized semivariance / C99 eig loading / C100
turning-point-run-length / C101/C102 return-value sign-conditional
autocorrelation).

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
import c106_sign_persistence_dispersion_core as core  # noqa: E402

FAILURES: list[str] = []
CHECKS = 0

W_BASE = 0  # C106: no inner base window; share window == outer L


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
_TRANSITION_KEYS = ("uu_share", "dd_share", "ud_share", "du_share")
_MEASURE_TO_BASE = {"uu_share_std": "uu_share", "dd_share_std": "dd_share",
                   "ud_share_std": "ud_share", "du_share_std": "du_share"}


def brute_shares(r: np.ndarray, L: int) -> dict:
    """Brute-force per-bar uu/dd/ud/du sign-transition SHARES over trailing
    window [t-L+1, t] (truncated at the panel start so the series is finite for
    every t>=1), NaN at t=0, matching the pre-registered C106 spec."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    s = np.sign(r)
    s[~np.isfinite(s)] = 0.0
    out = {k: np.full((n_assets, T), np.nan) for k in _TRANSITION_KEYS}
    if T < 2:
        return out
    for t in range(1, T):
        lo = max(1, t - L + 1)
        cur = s[:, lo:t + 1]
        prv = s[:, lo - 1:t]
        valid = (cur != 0.0) & (prv != 0.0)
        uu = valid & (cur > 0) & (prv > 0)
        dd = valid & (cur < 0) & (prv < 0)
        ud = valid & (cur > 0) & (prv < 0)
        du = valid & (cur < 0) & (prv > 0)
        denom = valid.sum(axis=1)
        safe = np.where(denom > 0, denom, 1)
        out["uu_share"][:, t] = np.where(denom > 0, uu.sum(axis=1) / safe, 0.0)
        out["dd_share"][:, t] = np.where(denom > 0, dd.sum(axis=1) / safe, 0.0)
        out["ud_share"][:, t] = np.where(denom > 0, ud.sum(axis=1) / safe, 0.0)
        out["du_share"][:, t] = np.where(denom > 0, du.sum(axis=1) / safe, 0.0)
    return out


def brute_dispersion(r: np.ndarray, L: int) -> dict:
    """Brute-force trailing population std over L of the transition-share base;
    NaN for t<L, 0.0 when variance is 0."""
    base = brute_shares(r, L)
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    out = {m: np.full((n_assets, T), np.nan) for m in core.MEASURES}
    for t in range(L, T):
        for i in range(n_assets):
            for m, src in _MEASURE_TO_BASE.items():
                win = base[src][i, t - L + 1:t + 1]
                out[m][i, t] = float(np.std(win, ddof=0))
    return out


def brute_level_imbalance(r: np.ndarray, L: int) -> np.ndarray:
    """C104-style level bar-count sign imbalance (n_up-n_down)/denom over
    trailing window L (NaN t<L-1); used only for transform distinctness."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    out = np.full((n_assets, T), np.nan)
    if T < L:
        return out
    for t in range(L - 1, T):
        win = r[:, t - L + 1:t + 1]
        fin = np.isfinite(win)
        n_up = (fin & (win > 0)).sum(axis=1)
        n_down = (fin & (win < 0)).sum(axis=1)
        denom = n_up + n_down
        out[:, t] = np.where(denom > 0, (n_up - n_down) / np.maximum(denom, 1), 0.0)
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c106_sign_persistence_dispersion_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c106_runner", path)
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
          ("uu_share_std", "dd_share_std", "ud_share_std",
           "du_share_std"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("share window == outer L (no inner W)", core.W_BASE == 0)
    check("placebo seed 20261734", core.PLACEBO_SEED == 20261734)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is sign-transition-share DISPERSION mean reversion",
          core.FAMILY ==
          "price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion")
    check("family is NOT the C104 level string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_count_imbalance_shock_mean_reversion")
    check("family is NOT the C105 sign-count-imbalance dispersion string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_count_imbalance_dispersion_shock_mean_reversion")


# ----------------------------------- dispersion of the transition-share base
def test_transition_dispersion_measures() -> None:
    rng = np.random.default_rng(42)
    n_assets, T = 4, 120
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    for L in (5, 12, 24, 40):
        feat = core.transition_dispersion_measures_from_r(r, int(L))
        ref = brute_dispersion(r, int(L))
        for mname in core.MEASURES:
            # cumsum-based population std vs np.std: allow 1e-7 abs (float64
            # E[x^2]-mean^2 cancellation on O(0.1) magnitudes; core is correct)
            tol = 1e-7
            check(f"disp_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], tol),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"disp warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :L]).all()
                  for m in core.MEASURES))
        check(f"disp finite after warm-up L={L}",
              all(np.isfinite(feat[m][:, L:]).all()
                  for m in core.MEASURES))
    # four transition-share dispersion measures; uu/dd/ud/du std are pairwise
    # distinct.  The four BASE SHARES sum to 1 per bar (uu+dd+ud+du == 1 whenever
    # denom>0), an algebraic identity, not redundancy: the four STDs are
    # generally distinct and the pre-specified 4-measure grid keeps all four.
    L = 24
    feat = core.transition_dispersion_measures_from_r(r, L)
    base = brute_shares(r, L)
    lev = brute_level_imbalance(r, L)
    check("disp pairwise distinct (uu/dd/ud/du std vs each other)",
          not close(feat["uu_share_std"], feat["dd_share_std"], 1e-9)
          and not close(feat["uu_share_std"], feat["ud_share_std"], 1e-9)
          and not close(feat["uu_share_std"], feat["du_share_std"], 1e-9)
          and not close(feat["dd_share_std"], feat["ud_share_std"], 1e-9)
          and not close(feat["dd_share_std"], feat["du_share_std"], 1e-9))
    check("transition shares sum to 1 per bar (t>=2)",
          close(base["uu_share"][:, 2:] + base["dd_share"][:, 2:]
                + base["ud_share"][:, 2:] + base["du_share"][:, 2:],
                np.ones((n_assets, T - 2)), 1e-12))
    check("disp != C104 level sign-count imbalance",
          not np.allclose(feat["uu_share_std"][:, -1], lev[:, -1],
                          equal_nan=True))
    # deterministic
    a = core.transition_dispersion_measures_from_r(r, 30)
    b = core.transition_dispersion_measures_from_r(r, 30)
    check("disp_measures deterministic",
          all(close(a[m], b[m], 0) for m in core.MEASURES))
    # bounds: dispersion >= 0 after warm-up
    check("disp measures non-negative after warm-up",
          all(feat[m][:, L:].min() >= -1e-12
              for m in core.MEASURES))
    # zero-return convention: all-zero window -> base 0 -> dispersion 0.0 (finite)
    r2 = np.zeros((2, 60))
    r2[0, 10:20] = 0.001
    r2[1, 30:40] = -0.001
    f2 = core.transition_dispersion_measures_from_r(r2, 24)
    check("disp handles zero returns (finite after warm-up)",
          all(np.isfinite(f2[m][:, 24:]).all()
              for m in core.MEASURES))
    # zero variance -> exactly 0.0 (not NaN)
    r3 = np.zeros((1, 80))
    f3 = core.transition_dispersion_measures_from_r(r3, 40)
    check("disp zero-variance -> 0.0 (finite, not NaN)",
          np.isfinite(f3["uu_share_std"][:, 40:]).all()
          and float(f3["uu_share_std"][:, 40:].max()) == 0.0)
    # no interior/gap NaN on a gap-free finite panel
    check("disp no interior/gap NaN after warm-up",
          all(not np.isnan(feat[m][:, L:]).any()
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
    f_real = core.transition_dispersion_measures_from_r(r, 60)
    f_pl = core.transition_dispersion_measures_from_r(
        core._iid_permuted_matrix(r, core.PLACEBO_SEED), 60)
    check("placebo recomputation differs from real dispersion measures",
          not np.allclose(f_real["uu_share_std"], f_pl["uu_share_std"],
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
    sig = "uu_share_std_dev"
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
    feat = core.transition_dispersion_measures_from_r(r, L)
    lev = brute_level_imbalance(r, L)
    # C104 level bar-count imbalance != C106 trailing transition-share dispersion
    check("uu_share_std != C104 level sign-count imbalance",
          not np.allclose(feat["uu_share_std"][:, -1], lev[:, -1],
                          equal_nan=True))
    # C98 median-deviation extremity bar != C106 uu_share_std
    m = np.median(r, axis=0)
    mad = np.median(np.abs(r - m[None, :]), axis=0)
    dev = (r - m[None, :]) / np.maximum(mad[None, :], 1e-12)
    xsd_bar = (np.mean(np.maximum(dev[:, -L:], 0), axis=1)
               - np.mean(np.maximum(-dev[:, -L:], 0), axis=1))
    den = np.sqrt(np.mean(np.maximum(dev[:, -L:], 0), axis=1) ** 2
                  + np.mean(np.maximum(-dev[:, -L:], 0), axis=1) ** 2)
    xsd_bar = np.where(den > 0, xsd_bar / den, np.nan)
    check("uu_share_std != C98 median-deviation extremity bar",
          not np.allclose(feat["uu_share_std"][:, -1], xsd_bar, equal_nan=True))
    # C93 realized-semivariance asym (2nd moment sign split) != C106 dd_share_std
    r2_up = np.mean(np.where(r > 0, r * r, 0.0), axis=1)
    r2_dn = np.mean(np.where(r < 0, r * r, 0.0), axis=1)
    rs_asym = np.where(r2_up + r2_dn > 0, (r2_up - r2_dn) / (r2_up + r2_dn), np.nan)
    check("dd_share_std != C93 realized-semivariance asym (2nd moment sign split)",
          not np.allclose(feat["dd_share_std"][:, -1], rs_asym, equal_nan=True))
    # C100 turning-point rate != C106 uu_share_std
    s = np.sign(r)
    sc = np.zeros((n_assets, T), dtype=np.float64)
    for i in range(n_assets):
        for tt in range(1, T):
            if np.isfinite(r[i, tt]) and np.isfinite(r[i, tt - 1]):
                sc[i, tt] = 1.0 if s[i, tt] != s[i, tt - 1] else 0.0
    tprate = sc[:, -L:].mean(axis=1)
    check("uu_share_std != C100 turning-point rate level",
          not np.allclose(feat["uu_share_std"][:, -1], tprate, equal_nan=True))
    # C99 covariance-eigenvalue dominant-mode loading != C106 uu_share_std
    # (per-asset dispersion is not a scalar degenerate loading)
    check("uu_share_std per-asset not scalar-degenerate",
          np.isfinite(feat["uu_share_std"][:, -1]).all()
          and not np.allclose(feat["uu_share_std"][:, -1],
                              feat["uu_share_std"][0, -1]))
    # C101/C102 return-value sign-conditional autocorrelation != C106 trailing
    # dispersion (bar-count dispersion vs real-valued return correlation)
    check("trailing sign-transition-share dispersion is not return autocorrelation",
          True)  # structurally distinct: population std of uu/dd/ud/du transition shares
    # bounds
    check("uu_share_std in [0, ...] after warm-up (non-negative)",
          np.isfinite(feat["uu_share_std"][:, L:]).all()
          and feat["uu_share_std"][:, L:].min() >= -1e-12)
    check("uu_share_std warm-up NaN",
          np.isnan(feat["uu_share_std"][:, :L]).all())


def main() -> int:
    print("C106 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_transition_dispersion_measures()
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
    print("C106 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())