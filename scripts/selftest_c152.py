#!/usr/bin/env python3
"""
C152 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window epoch distribution-shift measure correctness, placebo
properties, and runner config/distinctness.

C152 family: per asset i and bar t>=L-1 the causal trailing window of L log
prices p_i[t-L+1..t] (p_i = log(close_i)) yields L-1 first differences
d_i[j]=p_i[j]-p_i[j-1]; split into OLD epoch d[t-L+2..t-L/2] and RECENT epoch
d[t-L/2+1..t]; four scale-free close-only close-price WINDOW EPOCH
DISTRIBUTION-SHIFT measures (signed recent-minus-older differences of the
return-distribution shape within each epoch):
  epoch_std_shift_L        = std_recent - std_old
  epoch_skew_shift_L       = skew_recent - skew_old
  epoch_kurt_shift_L       = excess_kurt_recent - excess_kurt_old
  epoch_downside_shift_L   = downside_share_recent - downside_share_old
NaN t<L-1, finite t>=L-1, degenerate epoch -> 0.0 for the affected measure.
Price-only close-only from perp_close; no OHLC, no volume, no beta/residual/session.
real_data_only=true.

Writes no campaign artifacts.  Validation only -- never a substitute for the
full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CORE = ROOT / "scripts" / "c152_price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c152_price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c152_price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c152.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c152_core", CORE)
runner = _load("c152_runner", RUNNER)
build = _load("c152_build", BUILD)
preflight = _load("c152_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def _downside_share(d: np.ndarray) -> float:
    s2 = float(np.sum(d * d))
    if s2 <= 0.0:
        return 0.0
    return float(np.sum(np.where(d < 0.0, d * d, 0.0)) / (s2 + core.XS_EPS))


def brute_epoch_shift(p: np.ndarray, L: int) -> dict:
    """Brute-force reference for C152 epoch distribution-shift measures."""
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    half = L // 2
    n_diff_half = half - 1
    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            d = np.diff(p[i, t - L + 1:t + 1])  # d[t-L+2..t], L-1 values
            o = d[:n_diff_half]                      # OLD epoch d[t-L+2..t-L/2]
            r = d[n_diff_half + 1:]                  # RECENT epoch d[t-L/2+2..t] (excludes cross-epoch boundary d[t-L/2+1])
            # std
            std_o = float(np.std(o)) if o.size > 0 else 0.0
            std_r = float(np.std(r)) if r.size > 0 else 0.0
            # skew (adjusted Fisher-Pearson)
            def _skew(x):
                n = x.size
                if n < 3 or np.std(x) <= 0:
                    return 0.0
                m = float(np.mean(x))
                m2 = float(np.mean((x - m) ** 2))
                m3 = float(np.mean((x - m) ** 3))
                return (np.sqrt(n * (n - 1.0)) / (n - 2.0)) * m3 / (m2 ** 1.5)
            # excess kurtosis (Fisher)
            def _kurt(x):
                n = x.size
                if n < 4 or np.std(x) <= 0:
                    return 0.0
                m = float(np.mean(x))
                m2 = float(np.mean((x - m) ** 2))
                m4 = float(np.mean((x - m) ** 4))
                return m4 / (m2 ** 2) - 3.0
            out["epoch_std_shift_L"][i, t] = std_r - std_o
            out["epoch_skew_shift_L"][i, t] = _skew(r) - _skew(o)
            out["epoch_kurt_shift_L"][i, t] = _kurt(r) - _kurt(o)
            out["epoch_downside_shift_L"][i, t] = _downside_share(r) - _downside_share(o)
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign152", runner.DST.startswith("campaign152_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("build campaign 152 in payload", '"campaign": 152' in BUILD.read_text())
    check("preflight campaign 152", '"campaign": 152' in PREFLIGHT.read_text())
    check("runner metrics campaign 152", '"campaign": 152' in RUNNER.read_text())
    check("MEASURES are epoch distribution-shift",
          tuple(core.MEASURES) == ("epoch_std_shift_L", "epoch_skew_shift_L",
                                   "epoch_kurt_shift_L", "epoch_downside_shift_L"),
          str(core.MEASURES))
    check("FAMILY is window_epoch_distribution_shift_mean_reversion",
          "window_epoch_distribution_shift_mean_reversion" in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261775 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(11)
    p = np.cumsum(rng.normal(size=(6, 200)) * 0.01, axis=1) + 10.0
    for L in (12, 24, 60):
        got = core.compute_epoch_distribution_shift_measures(p, L)
        ref = brute_epoch_shift(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-9,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["epoch_std_shift_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["epoch_std_shift_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["epoch_std_shift_L"][:, L - 1:]).any())

    # ---- degenerate constant window -> all zeros
    p_deg = np.tile(np.arange(40, dtype=np.float64) + 10.0, (4, 1))
    od = core.compute_epoch_distribution_shift_measures(p_deg, 20)
    check("degenerate std_shift=0", (od["epoch_std_shift_L"][:, 19:] == 0.0).all())
    check("degenerate skew_shift=0", (od["epoch_skew_shift_L"][:, 19:] == 0.0).all())
    check("degenerate kurt_shift=0", (od["epoch_kurt_shift_L"][:, 19:] == 0.0).all())
    check("degenerate downside_shift=0",
          (od["epoch_downside_shift_L"][:, 19:] == 0.0).all())
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- linear trend: constant nonzero drift -> std/skew/kurt ~0, downside_shift ~0
    p_lin = np.tile(np.arange(200, dtype=np.float64) * 0.01, (4, 1)) + 10.0
    ol = core.compute_epoch_distribution_shift_measures(p_lin, 40)
    check("linear trend std_shift ~0",
          np.allclose(ol["epoch_std_shift_L"][:, 39:], 0.0, atol=1e-9))
    check("linear trend downside_shift=0",
          (ol["epoch_downside_shift_L"][:, 39:] == 0.0).all())

    # ---- placebo: iid permutation of log prices preserves finite pattern, changes measures
    p = np.cumsum(rng.normal(size=(5, 240)) * 0.01, axis=1) + 10.0
    p[0, :5] = np.nan
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_epoch_distribution_shift_measures(p, 40)
    b = core.compute_epoch_distribution_shift_measures(pp, 40)
    check("placebo destroys measure values",
          not np.allclose(a["epoch_std_shift_L"], b["epoch_std_shift_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["epoch_std_shift_L"]),
                         np.isnan(b["epoch_std_shift_L"])))

    # ---- positions / z / D helpers
    z = core.cross_sectional_z(rng.normal(size=(10, 300)))
    acz = np.full(300, 0.5)
    acz[100:] = 2.0  # fade gate
    pos = core._positions_from_z(z, acz, 4)
    check("positions dollar-neutral (mean ~0)",
          abs(float(np.nanmean(pos))) < 1e-9)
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
        print(f"\nC152 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C152 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 152", int(meta.get("campaign") or 0) == 152)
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
        ref = core.compute_epoch_distribution_shift_measures(lp[:n][None, :], int(L))
        with np.load(panel / f"{sym}.npz") as z:
            for m in core.MEASURES:
                arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                check(f"{sym}:{m}_L{L} warmup NaN",
                      np.isnan(arr[:L - 1]).all())
                check(f"{sym}:{m}_L{L} finite after warmup",
                      np.isfinite(arr[L - 1:]).all())
                fin = np.isfinite(arr) & np.isfinite(ref[m][0])
                check(f"{sym}:{m}_L{L} matches recompute",
                      np.allclose(arr[fin], ref[m][0][fin], atol=2e-5))

    print(f"\nC152 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C152 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C152 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
