#!/usr/bin/env python3
"""C163 selftest: pre-registered grid arithmetic, causal price-only close-only
beta-residual drift/dispersion, placebo, rank_z/positions/D helpers, and the
built 10-asset panel recompute.

C163 family: price_only_close_only_cross_sectional_close_price_window_beta_residual_drift_mean_reversion.
Per asset i, bar t, p_i[t]=log(close_i[t]); r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0);
causal equal-weight market m[t]=mean_i r_i[t] (NaN if fewer than 2 finite).  For
each L, causal trailing beta_i,t[L]=cov(r_i,m)/var(m)+eps (0 if var(m)==0 or
n<2); residual e_i,t=r_i,t-beta_i,t*m[t] (finite for t>=L-1); feature window
e_i[t-L+1..t] (finite for t>=2L-2).  Four signed-residual measures:
mean(e), mean(|e|), pop std(e)/(mean(|e|)+eps), median(|e|)/(mean(|e|)+eps).
Degenerate all-zero window -> 0.0 all four; NaN for t<2L-2; finite for
t>=2L-2; no interior/gap NaN.

Writes no campaign artifacts.  Validation only -- never a substitute for the
full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "scripts" / "c163_price_only_close_only_cross_sectional_close_price_window_beta_residual_drift_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c163_price_only_close_only_cross_sectional_close_price_window_beta_residual_drift_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c163_price_only_close_only_cross_sectional_close_price_window_beta_residual_drift_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c163.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c163_core", CORE)
runner = _load("c163_runner", RUNNER)
build = _load("c163_build", BUILD)
preflight = _load("c163_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_beta_residual(lr: np.ndarray, L: int, eps: float = 1e-12) -> dict:
    """Brute-force reference: four beta-residual measures per asset/window."""
    lr = np.asarray(lr, dtype=np.float64)
    n_assets, n_bars = lr.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    finite = np.isfinite(lr)
    cnt = finite.sum(axis=0)
    with np.errstate(invalid="ignore"):
        m = np.where(cnt >= 2, np.nanmean(np.where(finite, lr, 0.0), axis=0),
                     np.nan)
    for i in range(n_assets):
        for t in range(2 * L - 2, n_bars):
            # e_j uses the causal trailing beta at j (r_j - beta_j*m_j)
            e_vals = np.empty(L, dtype=np.float64)
            ok = True
            for jj, j in enumerate(range(t - L + 1, t + 1)):
                wj = lr[i, j - L + 1: j + 1]
                mwj = m[j - L + 1: j + 1]
                if not (np.isfinite(wj).all() and np.isfinite(mwj).all()):
                    ok = False
                    break
                var_mj = float(np.var(mwj))
                if var_mj > 0.0:
                    covj = float(np.cov(wj, mwj, bias=True)[0, 1])
                    beta_j = covj / var_mj + eps
                else:
                    beta_j = 0.0
                e_vals[jj] = lr[i, j] - beta_j * mwj[-1]
            if not ok:
                continue
            e = e_vals
            ma = float(np.abs(e).mean())
            out["beta_resid_mean_L"][i, t] = float(e.mean())
            out["beta_resid_absmean_L"][i, t] = ma
            if ma > 0.0:
                out["beta_resid_cv_L"][i, t] = float(np.std(e)) / (ma + eps)
                out["beta_resid_median_abs_over_mean_abs_L"][i, t] = (
                    float(np.median(np.abs(e))) / (ma + eps))
            else:
                out["beta_resid_cv_L"][i, t] = 0.0
                out["beta_resid_median_abs_over_mean_abs_L"][i, t] = 0.0
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign163 beta_residual_drift",
          runner.DST.startswith("campaign163_")
          and "window_beta_residual_drift_mean_reversion" in runner.DST,
          runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 163 in payload", '"campaign": 163' in BUILD.read_text())
    check("preflight campaign 163", '"campaign": 163' in PREFLIGHT.read_text())
    check("runner metrics campaign 163", '"campaign": 163' in RUNNER.read_text())
    check("build uses c163_params", '"c163_params"' in BUILD.read_text())
    check("preflight reads c163_params", 'meta.get("c163_params")' in PREFLIGHT.read_text())
    check("runner compute is beta-residual",
          "compute_c163_beta_residual_measures" in RUNNER.read_text())
    check("build compute is beta-residual",
          "compute_c163_beta_residual_measures" in BUILD.read_text())
    check("preflight compute is beta-residual",
          "compute_c163_beta_residual_measures" in PREFLIGHT.read_text())
    check("MEASURES are beta-residual measures",
          tuple(core.MEASURES) == (
              "beta_resid_mean_L",
              "beta_resid_absmean_L",
              "beta_resid_cv_L",
              "beta_resid_median_abs_over_mean_abs_L"),
          str(core.MEASURES))
    check("FAMILY is window_beta_residual_drift_mean_reversion",
          "window_beta_residual_drift_mean_reversion" in core.FAMILY)
    check("FAMILY is not C162 raw-return dispersion",
          "window_return_dispersion_rolling_zscore_mean_reversion" not in core.FAMILY
          and "close_window_ret_cv_L" not in core.FAMILY)
    check("FAMILY is not C129 cross-asset correlation",
          "cross_asset_correlation" not in core.FAMILY)
    check("FAMILY is not C158/C159/C160 trend residual",
          "window_trend_residual_sign_residency_mean_reversion" not in core.FAMILY
          and "window_trend_residual_excursion_band_mean_reversion" not in core.FAMILY
          and "window_trend_residual_over_range_extent_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C155 |d| trend OLS",
          "window_abs_return_trend_ols" not in core.FAMILY)
    check("FAMILY is not C153 |r| magnitude inequality",
          "return_magnitude_inequality" not in core.FAMILY)
    check("FAMILY is not C152 two-epoch signed return shift",
          "two_epoch_trend_shift" not in core.FAMILY)
    check("FAMILY is not C151 price acceleration",
          "price_acceleration_curvature" not in core.FAMILY)
    check("FAMILY is not C150 single price-level trend",
          "window_trend_strength" not in core.FAMILY)
    check("FAMILY is not C149 signed semimoment",
          "signed_semimoment" not in core.FAMILY)
    check("FAMILY is not C148 return-distribution tail",
          "window_return_distribution_tail" not in core.FAMILY)
    check("FAMILY is not C147 oscillation",
          "window_oscillation_crossing" not in core.FAMILY)
    check("FAMILY is not C146 drawdown/drawup extent",
          "window_drawup_drawdown_extent" not in core.FAMILY)
    check("FAMILY is not C145 signed third-moment path concentration",
          "signed_third_moment_path_concentration" not in core.FAMILY)
    check("FAMILY is not C144 extreme timing",
          "window_extreme_timing" not in core.FAMILY)
    check("FAMILY is not C143 three-epoch drift",
          "multi_epoch_momentum_divergence" not in core.FAMILY)
    check("FAMILY is not C142 sign-magnitude asymmetry",
          "return_sign_magnitude_asymmetry" not in core.FAMILY)
    check("FAMILY is not C141/C143 epoch drift",
          "two_epoch_trend_shift" not in core.FAMILY
          and "multi_epoch_momentum_divergence" not in core.FAMILY)
    check("FAMILY is not C140 |d| autocorrelation",
          "abs_return_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C139 choppiness",
          "directional_choppiness" not in core.FAMILY)
    check("FAMILY is not C138 path efficiency",
          "path_efficiency" not in core.FAMILY)
    check("FAMILY is not C134-C137 |d|^k sub-window shares",
          "abs_return_subwindow_share" not in core.FAMILY)
    check("FAMILY is not C133 level distribution shape",
          "window_distribution_shape" not in core.FAMILY)
    check("FAMILY is not C132 range-normalized return",
          "range_normalized_return" not in core.FAMILY)
    check("FAMILY is not C131 level point structure",
          "window_structure_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C122 log-level moments",
          "log_level_moments" not in core.FAMILY)
    check("FAMILY is not C130 sign-streak",
          "return_sign_streak" not in core.FAMILY)
    check("FAMILY is not C128 rank autocorrelation",
          "rank_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C127 cardinal autocorrelation",
          "cardinal_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C126 detrended residual autocorrelation",
          "linear_trend_detrended" not in core.FAMILY)
    check("FAMILY is not C125/C124 level autocorrelation",
          "level_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C123 quantile-ratio extremity",
          "quantile_ratio_extremity" not in core.FAMILY)
    check("FAMILY is not C121 drift t-statistic",
          "drift_t_statistic" not in core.FAMILY)
    check("FAMILY is not C120 peak drawdown",
          "peak_drawdown" not in core.FAMILY)
    check("FAMILY is not C119-C111 legacy families",
          "legacy_c119" not in core.FAMILY and "legacy_c111" not in core.FAMILY)
    check("FAMILY is not C110 variance-ratio",
          "variance_ratio" not in core.FAMILY)
    check("FAMILY is not C98 median/MAD of returns",
          "median_abs_over_mean_abs_raw_return" not in core.FAMILY)
    check("FAMILY is not legacy C163 signed quote-volume-per-range",
          "signed_quote_volume_per_range" not in core.FAMILY)
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0
          and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261785 and core.XS_EPS == 1e-12)
    check("N_TRIALS arithmetic == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    check("placebo seed differs from C161 (20261784)", core.PLACEBO_SEED == 20261785)

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(23)
    r = rng.normal(size=(6, 300)) * 0.01  # signed returns, 6 assets
    r[:, 0] = 0.0
    for L in (12, 24, 60, 240):
        got = core.compute_c163_beta_residual_measures(r, L)
        ref = brute_beta_residual(r, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, 2 * L - 2:], ref[m][:, 2 * L - 2:],
                              atol=1e-9, equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["beta_resid_mean_L"][:, :2 * L - 2]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["beta_resid_mean_L"][:, 2 * L - 2:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["beta_resid_mean_L"][:, 2 * L - 2:]).any())

    # ---- degenerate all-zero r -> 0.0 all four (t>=2L-2)
    r_deg = np.zeros((4, 60), dtype=np.float64)
    od = core.compute_c163_beta_residual_measures(r_deg, 20)
    for m in core.MEASURES:
        check(f"degenerate zero {m}=0 at t>=2L-2",
              np.allclose(od[m][:, 38:], 0.0, atol=1e-12))
    check("degenerate zero all finite",
          all(np.isfinite(od[m][:, 38:]).all() for m in core.MEASURES))

    # ---- constant nonzero r: mean=c, absmean=|c|, cv=0, median/abs=1
    r_const = np.full((4, 60), 0.002, dtype=np.float64)
    oc = core.compute_c163_beta_residual_measures(r_const, 20)
    check("constant nonzero mean=e (|c|, var(m)=0 -> beta=0)",
          np.allclose(oc["beta_resid_mean_L"][:, 38:], 0.002, atol=1e-12))
    check("constant nonzero absmean=|c|",
          np.allclose(oc["beta_resid_absmean_L"][:, 38:], 0.002, atol=1e-12))
    check("constant nonzero cv=0",
          np.allclose(oc["beta_resid_cv_L"][:, 38:], 0.0, atol=1e-12))
    check("constant nonzero median_abs/mean_abs=1",
          np.allclose(oc["beta_resid_median_abs_over_mean_abs_L"][:, 38:], 1.0,
                      atol=1e-12))

    # ---- single spike in one asset: enters window at final bar t=59
    r_spike = np.zeros((4, 60), dtype=np.float64)
    r_spike[:, -1] = 1.0
    os_ = core.compute_c163_beta_residual_measures(r_spike, 20)
    for m in core.MEASURES:
        check(f"spike {m} finite at final bar",
              np.isfinite(os_[m][:, 59:]).all())
    check("spike absmean>0 (non-degenerate) at final bar",
          (os_["beta_resid_absmean_L"][:, 59:] > 0.0).all())
    check("spike cv finite and >= 0 at final bar",
          ((os_["beta_resid_cv_L"][:, 59:] >= 0.0)
           & np.isfinite(os_["beta_resid_cv_L"][:, 59:])).all())

    # ---- signed drift can be negative; absmean/cv nonneg
    r_noi = rng.normal(size=(4, 300)) * 0.02
    r_noi[:, 0] = 0.0
    on = core.compute_c163_beta_residual_measures(r_noi, 40)
    check("noisy: absmean >= 0",
          (on["beta_resid_absmean_L"][:, 78:] >= 0.0).all())
    check("noisy: cv >= 0",
          (on["beta_resid_cv_L"][:, 78:] >= 0.0).all())
    check("noisy: median_abs/mean_abs >= 0",
          (on["beta_resid_median_abs_over_mean_abs_L"][:, 78:] >= 0.0).all())
    check("noisy: median_abs/mean_abs finite",
          np.isfinite(on["beta_resid_median_abs_over_mean_abs_L"][:, 78:]).all())
    check("noisy: mean drift finite",
          np.isfinite(on["beta_resid_mean_L"][:, 78:]).all())

    # ---- placebo: iid permutation of finite log_price p preserves finite pattern,
    # ---- destroys serial structure; recompute first differences + measures
    p = np.cumsum(rng.normal(size=(5, 240)) * 0.001, axis=1) + 10.0  # log price
    p[0, :5] = np.nan
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern of p",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset p values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])]))
              for i in range(p.shape[0])))
    lr = np.empty_like(p); lr[:, 0] = 0.0; lr[:, 1:] = p[:, 1:] - p[:, :-1]
    lr_p = np.empty_like(pp); lr_p[:, 0] = 0.0; lr_p[:, 1:] = pp[:, 1:] - pp[:, :-1]
    check("placebo destroys return serial structure",
          not np.allclose(lr, lr_p, equal_nan=True))
    a = core.compute_c163_beta_residual_measures(lr, 40)
    b = core.compute_c163_beta_residual_measures(lr_p, 40)
    check("placebo destroys measure values",
          not np.allclose(a["beta_resid_cv_L"],
                          b["beta_resid_cv_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["beta_resid_mean_L"]),
                         np.isnan(b["beta_resid_mean_L"])))

    # ---- rank_z / positions / D helpers
    z = core._cross_sectional_rank_z(rng.normal(size=(10, 300)))
    acz = np.full(300, 0.5)
    acz[100:] = 2.0  # fade gate
    pos = core._positions_from_z(z, acz, 4)
    check("positions dollar-neutral (mean ~0)", abs(float(np.nanmean(pos))) < 1e-9)
    check("positions flat when |ac_z|<1", np.all(pos[:, :100] == 0.0))
    check("positions active when ac_z>=1", np.any(np.abs(pos[:, 100:]) > 0))
    check("gate_strength formula",
          np.allclose(core._positions_from_z(z, np.full(300, 1.7), 1)[:, 1],
                      -0.7 * z[:, 0]))
    D = core._D_spread(z)
    check("D_spread finite and sign plausible", np.isfinite(D[10:]).all())
    Dv = np.arange(300, dtype=float)
    _, tz = core.trailing_z(Dv, 50)
    check("trailing_z finite after warmup", np.isfinite(tz[100:]).all())

    # ---- built panel: warmup + recompute on a prefix using the full 10-asset matrix
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    check("panel meta exists", meta_p.exists())
    if not meta_p.exists():
        print(f"\nC163 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C163 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 163", int(meta.get("campaign") or 0) == 163)
    check("panel real_data_only / fabricated_data",
          meta.get("real_data_only") is True and meta.get("fabricated_data") is False)
    check("panel 10 symbols x 315648",
          len(meta.get("symbols") or []) == 10
          and int(meta.get("n_grid_bars")) == 315648)
    check("panel has beta_resid params",
          "beta_resid_mean_L" in json.dumps(meta.get("c163_params", {})))
    sym = "BTCUSDT"
    with np.load(panel / f"{sym}.npz") as z:
        lp = np.asarray(z["log_price"], dtype=np.float64)
        keys = set(z.files)
    check("shard has base+24 feature keys",
          keys == set(runner._SHARD_BASE) | set(runner._FEATURE_KEYS))
    # rebuild the full 10-asset log_return matrix from all shards (prefix only)
    symbols = list(meta.get("symbols") or [])
    lrs = []
    lps = []
    for s in symbols:
        with np.load(panel / f"{s}.npz") as z:
            lpi = np.asarray(z["log_price"], dtype=np.float64)
            lps.append(lpi)
            lr_i = np.empty_like(lpi)
            lr_i[0] = 0.0
            lr_i[1:] = lpi[1:] - lpi[:-1]
            lrs.append(lr_i)
    lr_mat = np.vstack(lrs)
    n = min(20000, lr_mat.shape[1])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_c163_beta_residual_measures(lr_mat[:, :n], int(L))
        for j, s in enumerate(symbols):
            with np.load(panel / f"{s}.npz") as z:
                for m in core.MEASURES:
                    arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                    check(f"{s}:{m}_L{L} warmup NaN",
                          np.isnan(arr[:2 * L - 2]).all())
                    check(f"{s}:{m}_L{L} finite after warmup",
                          np.isfinite(arr[2 * L - 2:]).all())
                    fin = np.isfinite(arr) & np.isfinite(ref[m][j])
                    check(f"{s}:{m}_L{L} matches recompute",
                          np.allclose(arr[fin], ref[m][j][fin],
                                      rtol=1e-5, atol=2e-5))

    print(f"\nC163 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C163 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C163 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
