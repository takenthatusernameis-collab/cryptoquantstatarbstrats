#!/usr/bin/env python3
"""
C156 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window drawdown/drawup duration measure correctness, placebo
properties, and runner config/distinctness.

C156 family: per asset i, bar t>=L-1, let p_i[t]=log(close_i[t]); causal trailing
window of prices [t-L+1,t] with running_max[j]=max(p[t-L+1..j]) and
running_min[j]=min(p[t-L+1..j]). Four scale-free close-only close-price
WINDOW DRAWDOWN / DRAWUP DURATION / TIME-IN-EXTENT measures:

  close_window_max_drawdown_streak_L   = longest run of consecutive j with
      p[j] < running_max[j] / L, in [0,1]
  close_window_max_drawup_streak_L     = longest run of consecutive j with
      p[j] > running_min[j] / L, in [0,1]
  close_window_time_under_water_L      = fraction of j with p[j] < running_max[j]
  close_window_time_over_water_L       = fraction of j with p[j] > running_min[j]

Degenerate constant window -> 0.0 for all four; NaN for t<L-1; finite for
t>=L-1; no interior/gap NaN. Price-only close-only from perp_close; no OHLC,
no volume, no beta/residual/session. real_data_only=true.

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

CORE = ROOT / "scripts" / "c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c156.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c156_core", CORE)
runner = _load("c156_runner", RUNNER)
build = _load("c156_build", BUILD)
preflight = _load("c156_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_duration(p: np.ndarray, L: int) -> dict:
    """Brute-force reference: trailing window running max/min and durations."""
    p = np.asarray(p, dtype=np.float64)
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}

    def longest_run(mask: np.ndarray) -> int:
        best = cur = 0
        for b in mask:
            if b:
                cur += 1
                best = max(best, cur)
            else:
                cur = 0
        return best

    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            w = p[i, t - L + 1 : t + 1]
            rm = np.maximum.accumulate(w)
            rmin = np.minimum.accumulate(w)
            below = w < rm
            above = w > rmin
            out["close_window_max_drawdown_streak_L"][i, t] = longest_run(below) / L
            out["close_window_max_drawup_streak_L"][i, t] = longest_run(above) / L
            out["close_window_time_under_water_L"][i, t] = float(below.mean())
            out["close_window_time_over_water_L"][i, t] = float(above.mean())
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign156 drawdown_drawup_duration",
          runner.DST.startswith("campaign156_")
          and "window_drawdown_drawup_duration" in runner.DST, runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 156 in payload", '"campaign": 156' in BUILD.read_text())
    check("preflight campaign 156", '"campaign": 156' in PREFLIGHT.read_text())
    check("runner metrics campaign 156", '"campaign": 156' in RUNNER.read_text())
    check("MEASURES are close-price window drawdown/drawup duration measures",
          tuple(core.MEASURES) == ("close_window_max_drawdown_streak_L",
                                   "close_window_max_drawup_streak_L",
                                   "close_window_time_under_water_L",
                                   "close_window_time_over_water_L"),
          str(core.MEASURES))
    check("FAMILY is window_drawdown_drawup_duration_mean_reversion",
          "window_drawdown_drawup_duration_mean_reversion" in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261779 and core.XS_EPS == 1e-12)
    check("N_TRIALS arithmetic == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(7)
    p = np.cumsum(rng.normal(size=(6, 300)) * 0.01, axis=1) + 10.0
    for L in (12, 24, 60, 240):
        got = core.compute_c156_drawdown_duration_measures(p, L)
        ref = brute_duration(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-6,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_window_max_drawdown_streak_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_window_max_drawdown_streak_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_window_max_drawdown_streak_L"][:, L - 1:]).any())

    # ---- degenerate constant window -> all four zeros
    p_deg = np.tile(np.full(40, 10.0, dtype=np.float64), (4, 1))
    od = core.compute_c156_drawdown_duration_measures(p_deg, 20)
    check("degenerate const all four zero at t>=L-1",
          all((od[m][:, 19:] == 0.0).all() for m in core.MEASURES))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- strictly increasing price: never below running peak; above trough except oldest bar
    p_inc = np.tile(np.arange(300, dtype=np.float64) * 0.5, (4, 1)) + 10.0
    oi = core.compute_c156_drawdown_duration_measures(p_inc, 40)
    check("increasing price: max drawdown streak 0",
          np.allclose(oi["close_window_max_drawdown_streak_L"][:, 39:], 0.0, atol=1e-12))
    check("increasing price: time under water 0",
          np.allclose(oi["close_window_time_under_water_L"][:, 39:], 0.0, atol=1e-12))
    check("increasing price: max drawup streak (L-1)/L",
          np.allclose(oi["close_window_max_drawup_streak_L"][:, 39:], 39 / 40, atol=1e-12))
    check("increasing price: time over water (L-1)/L",
          np.allclose(oi["close_window_time_over_water_L"][:, 39:], 39 / 40, atol=1e-12))

    # ---- placebo: iid permutation of log prices preserves finite pattern, changes measures
    p = np.cumsum(rng.normal(size=(5, 240)) * 0.01, axis=1) + 10.0
    p[0, :5] = np.nan
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_c156_drawdown_duration_measures(p, 40)
    b = core.compute_c156_drawdown_duration_measures(pp, 40)
    check("placebo destroys measure values",
          not np.allclose(a["close_window_max_drawdown_streak_L"],
                          b["close_window_max_drawdown_streak_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_window_max_drawdown_streak_L"]),
                         np.isnan(b["close_window_max_drawdown_streak_L"])))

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
        print(f"\nC156 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C156 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 156", int(meta.get("campaign") or 0) == 156)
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
        ref = core.compute_c156_drawdown_duration_measures(lp[:n][None, :], int(L))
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

    print(f"\nC156 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C156 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C156 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
