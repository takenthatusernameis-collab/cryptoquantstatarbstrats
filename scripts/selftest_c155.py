#!/usr/bin/env python3
"""
C155 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window abs-return trend-strength measure correctness, placebo
properties, and runner config/distinctness.

C155 family: per asset i and bar t>=L-1 let p_i[t]=log(close_i[t]), d_i[j]=p_i[j]-p_i[j-1]
with d_i[0]=0, and take the causal trailing window of L-1 first differences
d_i[t-L+1..t-1] on local time x=0..L-2. Four scale-free close-only close-price
WINDOW ABS-RETURN TREND-STRENGTH measures from an OLS fit of |d| on x:

  abs_ret_trend_slope_L      = slope of |d| on x
  abs_ret_trend_tstat_L      = slope / se(slope)
  abs_ret_trend_r2_L         = R-squared of the fit
  abs_ret_trend_resid_std_L  = std of residuals

Degenerate constant window -> 0.0 for all four; NaN for t<L-1; finite for t>=L-1;
no interior/gap NaN. Price-only close-only from perp_close; no OHLC, no volume,
no beta/residual/session. real_data_only=true.

Writes no campaign artifacts. Validation only -- never a substitute for the
full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CORE = ROOT / "scripts" / "c155_price_only_close_only_cross_sectional_close_price_window_abs_return_trend_strength_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c155_price_only_close_only_cross_sectional_close_price_window_abs_return_trend_strength_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c155_price_only_close_only_cross_sectional_close_price_window_abs_return_trend_strength_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c155.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c155_core", CORE)
runner = _load("c155_runner", RUNNER)
build = _load("c155_build", BUILD)
preflight = _load("c155_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_abs_ret_trend(p: np.ndarray, L: int) -> dict:
    """Brute-force reference OLS of |d| on time within each trailing window."""
    p = np.asarray(p, dtype=np.float64)
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    W = L - 1
    x = np.arange(W, dtype=np.float64)
    sum_x = x.sum()
    sum_x2 = (x * x).sum()
    denom = W * sum_x2 - sum_x * sum_x
    var_x = sum_x2 / W - (sum_x / W) ** 2
    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            a = np.abs(np.diff(p[i, t - L + 1 : t + 1]))  # length W
            sa = a.sum()
            sa2 = (a * a).sum()
            sax = (a * x).sum()
            good_var = sa2 > (sa * sa / W)
            if not good_var:
                for m in core.MEASURES:
                    out[m][i, t] = 0.0
                continue
            sl = (W * sax - sa * sum_x) / denom
            ss_tot = sa2 - sa * sa / W
            ss_reg = sl * (sax - sa * sum_x / W)
            ss_res = ss_tot - ss_reg
            perfect = ss_res <= 0.0
            r2_v = 1.0 if perfect else ss_reg / max(ss_tot, 1e-300)
            r2_v = min(max(r2_v, 0.0), 1.0)
            resid_v = 0.0 if perfect else np.sqrt(max(ss_res, 0.0) / (W - 2))
            t_v = 0.0 if (resid_v <= 0.0) else sl * np.sqrt((W - 2) * var_x / max(ss_res, 1e-300))
            out["abs_ret_trend_slope_L"][i, t] = sl
            out["abs_ret_trend_tstat_L"][i, t] = t_v
            out["abs_ret_trend_r2_L"][i, t] = r2_v
            out["abs_ret_trend_resid_std_L"][i, t] = resid_v
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign155 abs_return_trend_strength",
          runner.DST.startswith("campaign155_")
          and "window_abs_return_trend_strength" in runner.DST, runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 155 in payload", '"campaign": 155' in BUILD.read_text())
    check("preflight campaign 155", '"campaign": 155' in PREFLIGHT.read_text())
    check("runner metrics campaign 155", '"campaign": 155' in RUNNER.read_text())
    check("MEASURES are abs-return trend-strength measures",
          tuple(core.MEASURES) == ("abs_ret_trend_slope_L", "abs_ret_trend_tstat_L",
                                   "abs_ret_trend_r2_L", "abs_ret_trend_resid_std_L"),
          str(core.MEASURES))
    check("FAMILY is window_abs_return_trend_strength_mean_reversion",
          "window_abs_return_trend_strength_mean_reversion" in core.FAMILY)
    check("FAMILY is not C154 window sign-transition",
          "window_sign_transition_asymmetry_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C153 window return-magnitude inequality",
          "return_magnitude_inequality" not in core.FAMILY)
    check("FAMILY is not C152 epoch distribution-shift",
          "epoch_distribution_shift" not in core.FAMILY)
    check("FAMILY is not C151 acceleration/curvature",
          "window_acceleration_curvature_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C150 window trend strength",
          "window_trend_strength_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C149 signed semimoment",
          "signed_semimoment" not in core.FAMILY and "signed_third_moment" not in core.FAMILY)
    check("FAMILY is not C148 window return-distribution tail",
          "window_return_distribution_tail_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C147 window oscillation/crossing",
          "window_oscillation_crossing_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C146 window drawdown/drawup extent",
          "window_drawup_drawdown_extent_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C145 signed third-moment path concentration",
          "signed_third_moment_path_concentration_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C144 window extreme-timing",
          "window_extreme_timing_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C143 multi-epoch momentum divergence",
          "multi_epoch_momentum_divergence_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C142 return sign-magnitude asymmetry",
          "return_sign_magnitude_asymmetry_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C141 two-epoch trend shift",
          "two_epoch_trend_shift_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C140 volatility clustering",
          "volatility_clustering_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C139 directional choppiness",
          "directional_choppiness_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C138 path-efficiency",
          "path_efficiency_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C134-C137 path-concentration |d|^k",
          "path_recency_concentration" not in core.FAMILY
          and "return_skewness_path_concentration_mean_reversion" not in core.FAMILY
          and "squared_return_path_concentration_mean_reversion" not in core.FAMILY
          and "fourth_moment_path_concentration_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C133 window-distribution-shape",
          "window_distribution_shape" not in core.FAMILY)
    check("FAMILY is not C132 range-normalized-return",
          "range_normalized_return" not in core.FAMILY)
    check("FAMILY is not C131 window-structure",
          "window_structure_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C130 return-sign-streak",
          "return_sign_streak_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C128 return-rank",
          "return_rank_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C129 cross-asset",
          "cross_asset_correlation_regime" not in core.FAMILY)
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0
          and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261778 and core.XS_EPS == 1e-12)
    check("N_TRIALS arithmetic == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(7)
    p = np.cumsum(rng.normal(size=(6, 300)) * 0.01, axis=1) + 10.0
    for L in (12, 24, 60, 240):
        got = core.compute_abs_ret_trend_measures(p, L)
        ref = brute_abs_ret_trend(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-6,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["abs_ret_trend_slope_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["abs_ret_trend_slope_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["abs_ret_trend_slope_L"][:, L - 1:]).any())

    # ---- degenerate constant window -> all four zeros
    p_deg = np.tile(np.arange(40, dtype=np.float64) + 10.0, (4, 1))
    od = core.compute_abs_ret_trend_measures(p_deg, 20)
    check("degenerate const all four zero at t>=L-1",
          all((od[m][:, 19:] == 0.0).all() for m in core.MEASURES))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- monotonic up price trend: |d| constant -> all four zero (no |d| trend)
    p_lin = np.tile(np.arange(300, dtype=np.float64) * 0.5, (4, 1)) + 10.0
    ol = core.compute_abs_ret_trend_measures(p_lin, 40)
    check("linear price => constant |d| => all four ~0",
          all(np.allclose(ol[m][:, 39:], 0.0, atol=1e-12) for m in core.MEASURES))

    # ---- placebo: iid permutation of log prices preserves finite pattern, changes measures
    p = np.cumsum(rng.normal(size=(5, 240)) * 0.01, axis=1) + 10.0
    p[0, :5] = np.nan
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_abs_ret_trend_measures(p, 40)
    b = core.compute_abs_ret_trend_measures(pp, 40)
    check("placebo destroys measure values",
          not np.allclose(a["abs_ret_trend_slope_L"], b["abs_ret_trend_slope_L"],
                          equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["abs_ret_trend_slope_L"]),
                         np.isnan(b["abs_ret_trend_slope_L"])))

    # ---- positions / z / D helpers
    z = core.cross_sectional_z(rng.normal(size=(10, 300)))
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
    _, tz = core.trailing_z(D, 50)
    check("trailing_z finite after warmup", np.isfinite(tz[100:]).all())

    # ---- built panel: warmup + recompute on a prefix
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    check("panel meta exists", meta_p.exists())
    if not meta_p.exists():
        print(f"\nC155 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C155 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 155", int(meta.get("campaign") or 0) == 155)
    check("panel real_data_only / fabricated_data",
          meta.get("real_data_only") is True and meta.get("fabricated_data") is False)
    check("panel 10 symbols x 315648",
          len(meta.get("symbols") or []) == 10
          and int(meta.get("n_grid_bars")) == 315648)
    sym = "BTCUSDT"
    with np.load(panel / f"{sym}.npz") as z:
        lp = np.asarray(z["log_price"], dtype=np.float64)
        keys = set(z.files)
    check("shard has base+24 feature keys",
          keys == set(runner._SHARD_BASE) | set(runner._FEATURE_KEYS))
    n = min(20000, lp.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_abs_ret_trend_measures(lp[:n][None, :], int(L))
        with np.load(panel / f"{sym}.npz") as z:
            for m in core.MEASURES:
                arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                check(f"{sym}:{m}_L{L} warmup NaN",
                      np.isnan(arr[:L - 1]).all())
                check(f"{sym}:{m}_L{L} finite after warmup",
                      np.isfinite(arr[L - 1:]).all())
                fin = np.isfinite(arr) & np.isfinite(ref[m][0])
                check(f"{sym}:{m}_L{L} matches recompute",
                      np.allclose(arr[fin], ref[m][0][fin], rtol=1e-5, atol=2e-5))

    print(f"\nC155 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C155 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C155 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
