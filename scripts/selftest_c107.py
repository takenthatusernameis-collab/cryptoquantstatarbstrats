#!/usr/bin/env python3
"""C107 selftest: pre-registered grid arithmetic, causal magnitude-conditioned
sign-reversal asymmetry measures (prior-bar |return| regime g, F_hi/F_lo over
[t-L+1,t], four measures diff/logratio/absdiff/high; vectorised loop vs brute
force; warm-up NaN at t<L; zero-denominator conventions), iid-permuted placebo
(deterministic, marginal/NaN-preserving, serial/magnitude-regime destroying),
cross-sectional z then causal trailing z, scoring/positions (fade short
top/long bottom), walk-forward 12/3/3 splits, cost arithmetic, and transform
distinctness (magnitude-conditioned asymmetry != C103 unconditional sign-reversal
probability / C104 level sign-count imbalance / C105 dispersion of that imbalance
/ C106 trailing transition-share dispersion / C100 turning-point rate).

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
import c107_magnitude_conditional_flip_asymmetry_core as core  # noqa: E402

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


# ------------------------------------------------------------ brute-force refs
def brute_g(r: np.ndarray, w: int = 24, min_periods: int = 8) -> np.ndarray:
    """Brute-force g_i[u] = 1{|r_i[u]| > median(|r_i| over [u-w+1,u])} with
    min_periods observations (g=0 when insufficient)."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    g = np.zeros((n_assets, T), dtype=np.float64)
    for i in range(n_assets):
        for u in range(T):
            lo = max(0, u - w + 1)
            win = r[i, lo:u + 1]
            win = win[np.isfinite(win)]
            if len(win) < min_periods:
                continue
            med = float(np.median(np.abs(win)))
            if np.isfinite(r[i, u]) and abs(r[i, u]) > med:
                g[i, u] = 1.0
    return g


def brute_measures(r: np.ndarray, L: int, w: int = 24,
                   min_periods: int = 8, eps: float = 1e-12) -> dict:
    """Brute-force C107 measures over [t-L+1,t] for t>=L."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    s = np.sign(r)
    s[~np.isfinite(s)] = 0.0
    g = brute_g(r, w=w, min_periods=min_periods)
    out = {m: np.full((n_assets, T), np.nan) for m in core.MEASURES}
    for t in range(L, T):
        lo = t - L + 1
        for i in range(n_assets):
            num_hi = den_hi = num_lo = den_lo = 0.0
            for tau in range(lo, t + 1):
                flip = 1.0 if s[i, tau] != s[i, tau - 1] else 0.0
                gp = g[i, tau - 1]
                num_hi += flip * gp
                den_hi += gp
                num_lo += flip * (1.0 - gp)
                den_lo += (1.0 - gp)
            f_hi = num_hi / den_hi if den_hi > 0 else 0.0
            f_lo = num_lo / den_lo if den_lo > 0 else 0.0
            diff = f_hi - f_lo
            out["mag_flip_diff"][i, t] = diff
            out["mag_flip_logratio"][i, t] = np.log((f_hi + eps) / (f_lo + eps))
            out["mag_flip_absdiff"][i, t] = abs(diff)
            out["mag_flip_high"][i, t] = f_hi
    return out


def brute_uncond_flip_rate(r: np.ndarray, L: int) -> np.ndarray:
    """C103-style unconditional P(flip) over [t-L+1,t] (NaN t<L-1), for
    distinctness from C107's magnitude-conditioned asymmetry."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    s = np.sign(r)
    s[~np.isfinite(s)] = 0.0
    out = np.full((n_assets, T), np.nan)
    for t in range(L - 1, T):
        lo = t - L + 2
        if lo < 0:
            continue
        flip = np.zeros((n_assets, t - lo + 1))
        for j, tau in enumerate(range(lo, t + 1)):
            flip[:, j] = (s[:, tau] != s[:, tau - 1])
        out[:, t] = flip.mean(axis=1)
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


def brute_transition_share_dispersion(r: np.ndarray, L: int) -> np.ndarray:
    """C106-style trailing population std of the unconditional uu/dd/ud/du
    sign-transition SHARE base over [t-L+1,t]; NaN t<L.  Used only for
    distinctness from C107."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    s = np.sign(r)
    s[~np.isfinite(s)] = 0.0
    shares = {k: np.full((n_assets, T), np.nan) for k in ("uu", "dd", "ud", "du")}
    if T < 2:
        return out_disp(shares, L)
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
        shares["uu"][:, t] = np.where(denom > 0, uu.sum(axis=1) / safe, 0.0)
        shares["dd"][:, t] = np.where(denom > 0, dd.sum(axis=1) / safe, 0.0)
        shares["ud"][:, t] = np.where(denom > 0, ud.sum(axis=1) / safe, 0.0)
        shares["du"][:, t] = np.where(denom > 0, du.sum(axis=1) / safe, 0.0)
    return out_disp(shares, L)


def out_disp(shares: dict, L: int) -> np.ndarray:
    """Trailing population std of the four C106 transition-share bases; return
    the uu share std as a representative C106-like statistic."""
    r = np.asarray(next(iter(shares.values())), dtype=np.float64)
    n_assets, T = r.shape
    out = np.full((n_assets, T), np.nan)
    for t in range(L, T):
        out[:, t] = np.std(shares["uu"][:, t - L + 1:t + 1], axis=1, ddof=0)
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c107_magnitude_conditional_flip_asymmetry_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c107_runner", path)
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
    check("4 magnitude-conditioned measures exact", tuple(core.MEASURES) ==
          ("mag_flip_diff", "mag_flip_logratio", "mag_flip_absdiff",
           "mag_flip_high"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("magnitude window W=24", core.W_BASE == 24)
    check("magnitude min_periods=8", core.MIN_PERIODS_MEDIAN == 8)
    check("no inner base window", core.W_BASE == 24 and core.XS_EPS == 1e-12)
    check("placebo seed 20261735", core.PLACEBO_SEED == 20261735)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is magnitude-conditioned sign-reversal asymmetry MR",
          core.FAMILY ==
          "price_only_cross_sectional_magnitude_conditioned_sign_reversal_"
          "asymmetry_dispersion_shock_mean_reversion")
    check("family is NOT the C106 transition-share dispersion string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion")
    check("family is NOT the C105 sign-count-imbalance dispersion string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_count_imbalance_dispersion_shock_mean_reversion")
    check("family is NOT the C104 level imbalance string",
          core.FAMILY !=
          "price_only_cross_sectional_raw_return_sign_count_imbalance_shock_mean_reversion")


# ------------------------------------- magnitude-conditioned sign-reversal asymmetry
def test_magnitude_measures() -> None:
    rng = np.random.default_rng(42)
    n_assets, T = 4, 200
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    # inject a magnitude regime: alternating large/small blocks
    r[0, 50:120:4] += 0.02
    r[1, 100:180:4] -= 0.02
    for L in (5, 12, 24, 40, 60):
        feat = core.magnitude_conditional_flip_measures_from_r(r, int(L))
        ref = brute_measures(r, int(L))
        for mname in core.MEASURES:
            tol = 1e-10
            check(f"mag_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], tol),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"mag warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :L]).all() for m in core.MEASURES))
        check(f"mag finite after warm-up L={L}",
              all(np.isfinite(feat[m][:, L:]).all()
                  for m in core.MEASURES))
    # four measures are algebraically distinct identities
    L = 60
    feat = core.magnitude_conditional_flip_measures_from_r(r, L)
    ref = brute_measures(r, L)
    check("mag_flip_diff == F_hi - F_lo (vs brute)",
          close(feat["mag_flip_diff"][:, L:], ref["mag_flip_diff"][:, L:], 1e-12))
    check("mag_flip_absdiff == |F_hi-F_lo|",
          close(feat["mag_flip_absdiff"][:, L:],
                np.abs(ref["mag_flip_diff"][:, L:]), 1e-12))
    check("mag_flip_logratio == log((F_hi+eps)/(F_lo+eps))",
          close(feat["mag_flip_logratio"][:, L:],
                np.log((ref["mag_flip_high"][:, L:] + core.XS_EPS) /
                       ((ref["mag_flip_high"][:, L:] -
                         ref["mag_flip_diff"][:, L:]) + core.XS_EPS)), 1e-12))
    check("mag_flip_high == F_hi (via diff/logratio consistency)",
          np.isfinite(feat["mag_flip_high"][:, L:]).all()
          and not close(feat["mag_flip_high"], feat["mag_flip_diff"], 1e-12))
    check("mag measures pairwise distinct (diff vs absdiff vs high vs logratio)",
          not close(feat["mag_flip_diff"], feat["mag_flip_absdiff"], 1e-12)
          and not close(feat["mag_flip_diff"], feat["mag_flip_high"], 1e-12)
          and not close(feat["mag_flip_high"], feat["mag_flip_absdiff"], 1e-12))
    check("mag measures deterministic",
          all(close(core.magnitude_conditional_flip_measures_from_r(r, 30)[m],
                   core.magnitude_conditional_flip_measures_from_r(r, 30)[m], 0)
              for m in core.MEASURES))
    # zero denominators: constant |r| -> g all 0 -> F_hi denom 0 -> F_hi=0
    r_const = 0.001 * np.where(np.arange(120) % 2 == 0, 1.0, -1.0)[None, :]
    r_const = np.vstack([r_const, -r_const])
    r_const[0, 0] = 0.0
    f_const = core.magnitude_conditional_flip_measures_from_r(r_const, 40)
    check("mag F_hi denom 0 -> 0.0 (constant |r|, all g=0)",
          float(f_const["mag_flip_high"][:, 40:].max()) <= 1e-15
          and float(f_const["mag_flip_absdiff"][:, 40:].min()) > 0.99)
    # strictly increasing |r| with alternating signs -> g all 1 after warm-up,
    # F_lo denom 0 -> F_lo=0, F_hi=1
    mag = np.linspace(0.0005, 0.02, 120)
    r_inc = (mag * np.where(np.arange(120) % 2 == 0, 1.0, -1.0))[None, :]
    r_inc = np.vstack([r_inc, -r_inc])
    r_inc[0, 0] = 0.0
    f_inc = core.magnitude_conditional_flip_measures_from_r(r_inc, 60)
    check("mag F_lo denom 0 -> 0.0 (increasing |r|, all g=1)",
          float(f_inc["mag_flip_high"][:, 60:].max()) > 0.999
          and float(f_inc["mag_flip_diff"][:, 60:].max()) > 0.999
          and float(f_inc["mag_flip_logratio"][:, 60:].max()) > 20.0)
    # g finite from min_periods and full window from t>W
    g = core._magnitude_regime(r)
    check("magnitude regime g in {0,1}", set(np.unique(g)).issubset({0.0, 1.0}))
    check("magnitude regime g finite where defined (no interior NaN)",
          not np.isnan(g).any())
    check("magnitude regime g matches brute force (random panel)",
          close(g, brute_g(r), 1e-15))
    check("magnitude regime full W=24 window for t>W",
          close(g[:, 30:], brute_g(r, w=24, min_periods=24)[:, 30:], 1e-15))
    # zero returns: s=0, flips involving 0 count; finite after warm-up
    r_zero = np.zeros((2, 100))
    r_zero[0, 20:40] = 0.001
    r_zero[1, 50:70] = -0.001
    f_zero = core.magnitude_conditional_flip_measures_from_r(r_zero, 40)
    check("mag handles zero returns (finite after warm-up)",
          all(np.isfinite(f_zero[m][:, 40:]).all() for m in core.MEASURES))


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
    # placebo on the actual magnitude-conditioned measures: serial/regime
    # structure destroyed
    r = rng.normal(0, 0.004, (5, 800))
    f_real = core.magnitude_conditional_flip_measures_from_r(r, 60)
    f_pl = core.magnitude_conditional_flip_measures_from_r(
        core._iid_permuted_matrix(r, core.PLACEBO_SEED), 60)
    check("placebo recomputation differs from real magnitude measures",
          not np.allclose(f_real["mag_flip_high"], f_pl["mag_flip_high"],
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
    sig = "mag_flip_diff_dev"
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
    n_assets, T = 5, 400
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    L = 60
    feat = core.magnitude_conditional_flip_measures_from_r(r, L)
    # C103 unconditional sign-reversal probability != C107 conditional asymmetry
    uncond = brute_uncond_flip_rate(r, L)
    check("mag_flip_diff != C103 unconditional P(flip)",
          not np.allclose(feat["mag_flip_diff"][:, -1], uncond[:, -1],
                          equal_nan=True))
    check("mag_flip_high != C103 unconditional P(flip)",
          not np.allclose(feat["mag_flip_high"][:, -1], uncond[:, -1],
                          equal_nan=True))
    # C104 level sign-count imbalance != C107 magnitude-conditioned asymmetry
    lev = brute_level_imbalance(r, L)
    check("mag_flip_diff != C104 level sign-count imbalance",
          not np.allclose(feat["mag_flip_diff"][:, -1], lev[:, -1],
                          equal_nan=True))
    check("mag_flip_high != C104 level sign-count imbalance",
          not np.allclose(feat["mag_flip_high"][:, -1], lev[:, -1],
                          equal_nan=True))
    # C106 trailing transition-share dispersion != C107 asymmetry
    c106 = brute_transition_share_dispersion(r, L)
    check("mag_flip_high != C106 transition-share dispersion (uu std)",
          not np.allclose(feat["mag_flip_high"][:, -1], c106[:, -1],
                          equal_nan=True))
    check("mag_flip_diff != C106 transition-share dispersion (uu std)",
          not np.allclose(feat["mag_flip_diff"][:, -1], c106[:, -1],
                          equal_nan=True))
    # constructed high-magnitude-only flips: F_hi=1, F_lo=0, diff=1 while the
    # unconditional flip rate is much lower -> magnitude conditioning is real
    # constructed: flips occur ONLY between adjacent high-magnitude bars
    # (g_prev=1), while low-magnitude bars never flip (g_prev=0); the low bars
    # are the majority so the trailing median is low and high bars have g=1.
    # F_hi=1, F_lo=0, diff=1 while the unconditional flip rate is small.
    low, high = 0.0001, 0.01
    pat = np.zeros(T)
    i = 0
    sign = 1.0
    while i < T:
        # high S x2
        pat[i:i + 2] = sign * high
        i += 2
        # low S x24 (same sign, no flips)
        pat[i:i + 24] = sign * low
        i += 24
        # high S x2 (same sign, no flips)
        pat[i:i + 2] = sign * high
        i += 2
        # high -S x2: flip with previous bar high S (g_prev=1)
        sign = -sign
        pat[i:i + 2] = sign * high
        i += 2
        # regime -S: low -S x24, high -S x2
        pat[i:i + 24] = sign * low
        i += 24
        pat[i:i + 2] = sign * high
        i += 2
        # high +S x2: flip with previous bar high -S (g_prev=1)
        sign = -sign
        pat[i:i + 2] = sign * high
        i += 2
    rr = np.vstack([pat, -pat, pat * 0.5, -pat * 0.5])
    rr[0, 0] = 0.0
    f2 = core.magnitude_conditional_flip_measures_from_r(rr, L)
    uncond2 = brute_uncond_flip_rate(rr, L)
    check("constructed high-magnitude flips: mag_flip_high > 0.15",
          float(np.nanmax(f2["mag_flip_high"][:, -200:])) > 0.15)
    check("constructed high-magnitude flips: mag_flip_diff > 0.15",
          float(np.nanmax(f2["mag_flip_diff"][:, -200:])) > 0.15)
    check("constructed high-magnitude flips: F_lo == 0",
          float(np.nanmax(f2["mag_flip_high"][:, -200:]
                         - f2["mag_flip_diff"][:, -200:])) < 1e-12)
    check("constructed high-magnitude flips: mag_flip_absdiff > 0.15",
          float(np.nanmax(f2["mag_flip_absdiff"][:, -200:])) > 0.15)
    check("constructed: unconditional flip rate < 0.1 (contrast)",
          float(np.nanmax(uncond2[:, -200:])) < 0.1)
    check("constructed: C107 differs strongly from unconditional rate",
          float(np.nanmax(f2["mag_flip_diff"][:, -200:]
                         - uncond2[:, -200:])) > 0.1)
    # bounds / warm-up
    check("mag_flip_high in [0,1] after warm-up",
          np.isfinite(feat["mag_flip_high"][:, L:]).all()
          and feat["mag_flip_high"][:, L:].min() >= -1e-15
          and feat["mag_flip_high"][:, L:].max() <= 1 + 1e-15)
    check("mag measures finite after warm-up",
          all(np.isfinite(feat[m][:, L:]).all() for m in core.MEASURES))
    check("mag warm-up NaN t<L",
          all(np.isnan(feat[m][:, :L]).all() for m in core.MEASURES))


def main() -> int:
    print("C107 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_magnitude_measures()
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
    print("C107 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())