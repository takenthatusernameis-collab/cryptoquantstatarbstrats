#!/usr/bin/env python3
"""C99 selftest: pre-registered grid arithmetic, causal trailing raw-return
covariance-eigenvalue dominant-mode loading measures (vectorized loop vs brute
force, warm-up NaN, four distinct transforms, sign-fix determinism),
iid-permuted placebo (deterministic, marginal/NaN-preserving, serial-structure
destroying), cross-sectional z then causal trailing z, scoring/positions (fade
short top/long bottom), walk-forward 12/3/3 splits, cost arithmetic, and
transform distinctness (raw-return covariance-eigenvalue dominant-mode loading
extremity != C98 median-deviation extremity / C93 realized semivariance /
C91 vol risk reversal).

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
import c99_price_only_cross_sectional_raw_return_covariance_eigenvalue_dominant_mode_loading_extremity_core as core  # noqa: E402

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


def brute_cov_eigen(r: np.ndarray, L: int, eps: float = 1e-12) -> dict:
    """Brute-force reference for C99 covariance-eigenvalue dominant-mode loading measures."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, T = r.shape
    out = {x: np.full((n_assets, T), np.nan) for x in core.MEASURES}
    z_store = np.full((n_assets, T), np.nan)
    for t in range(L - 1, T):
        win = r[:, t - L + 1:t + 1]
        mu = win.mean(axis=1, keepdims=True)
        centered = win - mu
        Sigma = (centered @ centered.T) / float(L - 1)
        Sigma = Sigma + eps * np.eye(n_assets)
        lam, vec = np.linalg.eigh(Sigma)
        lam = lam[::-1]
        vec = vec[:, ::-1]
        v1 = vec[:, 0]
        k = int(np.argmax(np.abs(v1)))
        if v1[k] < 0:
            v1 = -v1
        total = float(lam.sum())
        if total > 0.0:
            er = float(lam[0] / total)
            epr = float((lam * lam).sum() / (total * total))
        else:
            er = np.nan
            epr = np.nan
        vmean = float(v1.mean())
        vsd = float(v1.std())
        z = (v1 - vmean) / vsd if vsd > 0.0 else np.full(n_assets, np.nan)
        out["eig_ratio"][:, t] = er
        out["eig_pr"][:, t] = epr
        z_store[:, t] = z
    out["eig_load_abs"][:, :] = np.abs(z_store)
    # eig_load_volnorm: z_i[t] / (std of finite z_i in trailing window L + eps),
    # per asset, min_periods=1 -> finite for every t>=L-1 (no interior/gap NaN).
    out["eig_load_volnorm"][:, :] = np.nan
    for i in range(n_assets):
        zi = z_store[i]
        for t in range(L - 1, T):
            w = zi[t - L + 1:t + 1]
            wf = w[np.isfinite(w)]
            if len(wf) >= 1 and np.isfinite(zi[t]):
                sd = float(np.std(wf))
                out["eig_load_volnorm"][i, t] = zi[t] / (sd + eps)
    return out


def load_runner():
    path = ROOT / "scripts" / "run_c99_price_only_cross_sectional_raw_return_covariance_eigenvalue_dominant_mode_loading_extremity_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c99_runner", path)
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
          ("eig_ratio", "eig_pr", "eig_load_abs", "eig_load_volnorm"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("placebo seed 20261727", core.PLACEBO_SEED == 20261727)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is raw-return covariance-eigenvalue dominant-mode loading extremity",
          core.FAMILY ==
          "price_only_cross_sectional_raw_return_covariance_eigenvalue_dominant_mode_loading_extremity_mean_reversion")


# ------------------------------------------------- covariance-eigenvalue measures
def test_cov_eigen_measures() -> None:
    rng = np.random.default_rng(42)
    n_assets, T = 4, 100
    r = rng.normal(0, 0.004, (n_assets, T))
    r[:, 0] = 0.0
    for L in (5, 12, 24, 40):
        feat = core.cov_eigen_measures_from_r(r, L)
        ref = brute_cov_eigen(r, L)
        for mname in core.MEASURES:
            tol = 1e-6 if mname == "eig_load_volnorm" else 1e-9
            check(f"cov_eigen_{mname} L={L} vs brute force",
                  close(feat[mname], ref[mname], tol),
                  f"max diff {np.nanmax(np.abs(feat[mname]-ref[mname])):.3e}")
        check(f"cov_eigen warm-up NaN L={L}",
              all(np.isnan(feat[m][:, :L - 1]).all() for m in core.MEASURES))
        check(f"cov_eigen finite after warm-up L={L}",
              all(np.isfinite(feat[m][:, L - 1:]).all() for m in core.MEASURES))
    # four distinct transforms; none is an algebraic duplicate of another
    L = 24
    feat = core.cov_eigen_measures_from_r(r, L)
    check("cov_eigen measures distinct (no exact duplicate)",
          not (close(feat["eig_ratio"], feat["eig_pr"], 1e-9)
               or close(feat["eig_ratio"], feat["eig_load_abs"], 1e-9)
               or close(feat["eig_ratio"], feat["eig_load_volnorm"], 1e-9)
               or close(feat["eig_pr"], feat["eig_load_abs"], 1e-9)
               or close(feat["eig_pr"], feat["eig_load_volnorm"], 1e-9)
               or close(feat["eig_load_abs"], feat["eig_load_volnorm"], 1e-9)))
    # deterministic
    a = core.cov_eigen_measures_from_r(r, 30)
    b = core.cov_eigen_measures_from_r(r, 30)
    check("cov_eigen_measures deterministic",
          all(close(a[m], b[m], 0) for m in core.MEASURES))
    # eig_ratio/eig_pr bounded in (0,1]; eig_load_abs >= 0
    check("eig_ratio in (0,1]",
          np.isfinite(feat["eig_ratio"][:, L - 1:]).all()
          and (np.nanmin(feat["eig_ratio"]) > 0)
          and (np.nanmax(feat["eig_ratio"]) <= 1.0 + 1e-9))
    check("eig_pr in (0,1]",
          np.isfinite(feat["eig_pr"][:, L - 1:]).all()
          and (np.nanmin(feat["eig_pr"]) > 0)
          and (np.nanmax(feat["eig_pr"]) <= 1.0 + 1e-9))
    check("eig_load_abs >= 0",
          np.isfinite(feat["eig_load_abs"][:, L - 1:]).all()
          and feat["eig_load_abs"][:, L - 1:].min() >= 0.0)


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
        scores, log_ret, core.FRAC, "eig_load_abs_dev", 60, 4, cache)
    pos = core.xsec_positions(scores[("eig_load_abs_dev", 60)], core.FRAC, 4)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    ps = f"{core.SIGNAL_MEASURE['eig_load_abs_dev']}_placebo"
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
    feat = core.cov_eigen_measures_from_r(r, L)
    eig_load_abs_last = feat["eig_load_abs"][:, -1]
    eig_ratio_last = feat["eig_ratio"][:, -1]
    # C98 median-deviation extremity bar != C99 eig_load_abs
    m = np.median(r, axis=0)
    mad = np.median(np.abs(r - m[None, :]), axis=0)
    dev = (r - m[None, :]) / np.maximum(mad[None, :], 1e-12)
    xsd_bar = (np.mean(np.maximum(dev[:, -L:], 0), axis=1)
               - np.mean(np.maximum(-dev[:, -L:], 0), axis=1))
    den = np.sqrt(np.mean(np.maximum(dev[:, -L:], 0), axis=1) ** 2
                  + np.mean(np.maximum(-dev[:, -L:], 0), axis=1) ** 2)
    xsd_bar = np.where(den > 0, xsd_bar / den, np.nan)
    check("eig_load_abs != C98 median-deviation extremity bar",
          not np.allclose(eig_load_abs_last, xsd_bar, equal_nan=True))
    # C93 realized-semivariance asym (2nd moment sign split) != C99 eig_ratio
    r2_up = np.mean(np.where(r > 0, r * r, 0.0), axis=1)
    r2_dn = np.mean(np.where(r < 0, r * r, 0.0), axis=1)
    rs_asym = np.where(r2_up + r2_dn > 0, (r2_up - r2_dn) / (r2_up + r2_dn), np.nan)
    check("eig_ratio != C93 realized-semivariance asym (2nd moment sign split)",
          not np.allclose(eig_ratio_last, rs_asym, equal_nan=True))
    # C91 full-vol risk reversal != C99 eig_pr
    up_vol = np.sqrt(np.mean(np.where(r > 0, r * r, 0.0), axis=1))
    dn_vol = np.sqrt(np.mean(np.where(r < 0, r * r, 0.0), axis=1))
    raw_rr = np.where(up_vol + dn_vol > 0, (up_vol - dn_vol) / (up_vol + dn_vol), np.nan)
    check("eig_pr != raw-return vol risk reversal (not C91)",
          not np.allclose(feat["eig_pr"][:, -1], raw_rr, equal_nan=True))
    # bounds
    check("eig_load_abs >= 0 after warm-up",
          np.isfinite(feat["eig_load_abs"][:, L - 1:]).all()
          and feat["eig_load_abs"][:, L - 1:].min() >= 0.0)
    check("eig_load_volnorm warm-up NaN",
          np.isnan(feat["eig_load_volnorm"][:, :L - 1]).all())


def main() -> int:
    print("C99 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_cov_eigen_measures()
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
    print("C99 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
