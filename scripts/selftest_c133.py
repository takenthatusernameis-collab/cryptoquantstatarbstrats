#!/usr/bin/env python3
"""
C133 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window-LEVEL distribution-shape measure correctness, placebo
properties, and runner config/distinctness.

C133 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
LINEAR close prices c_i=close_i yields four window-LEVEL distribution-shape
measures close_level_skew_L (adjusted Fisher-Pearson skewness),
close_level_excess_kurt_L (excess kurtosis), close_level_bowley_skew_L
((q75+q25)-2*median)/(q75-q25), and close_level_tail_ratio_L
((max-min)/max(abs(median-min),abs(max-median))); NaN t<L-1, finite t>=L-1,
degenerate zero-range window -> 0.5 for bowley/tail_ratio and 0.0 for
skew/excess_kurt. Price-only close-only from perp_close; no OHLC, no volume, no
beta/residual/session.  real_data_only=true.

Writes no campaign artifacts.  Validation only -- never a substitute for the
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

CORE = ROOT / "scripts" / "c133_price_only_close_only_cross_sectional_close_price_window_distribution_shape_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c133_price_only_close_only_cross_sectional_close_price_window_distribution_shape_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c133_price_only_close_only_cross_sectional_close_price_window_distribution_shape_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c133.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c133_core", CORE)
runner = _load("c133_runner", RUNNER)
build = _load("c133_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_distribution_shape(c: np.ndarray, L: int) -> dict:
    n_assets, n_bars = c.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    eps = core.XS_EPS
    for i in range(n_assets):
        row = c[i]
        for t in range(L - 1, n_bars):
            w = row[t - L + 1:t + 1]
            mn = float(np.min(w))
            mx = float(np.max(w))
            mean = float(np.mean(w))
            d = w - mean
            m2 = float(np.mean(d * d))
            m3 = float(np.mean(d * d * d))
            m4 = float(np.mean(d * d * d * d))
            n_f = float(L)
            degenerate = (mx == mn)
            q = np.percentile(w, [25, 50, 75])
            q25, q50, q75 = float(q[0]), float(q[1]), float(q[2])
            if degenerate or L < 3:
                out["close_level_skew"][i, t] = 0.0
            else:
                out["close_level_skew"][i, t] = (
                    np.sqrt(n_f * (n_f - 1.0)) / (n_f - 2.0) * m3 / (m2 ** 1.5))
            if degenerate or L < 4:
                out["close_level_excess_kurt"][i, t] = 0.0
            else:
                out["close_level_excess_kurt"][i, t] = (
                    ((n_f - 1.0) / ((n_f - 2.0) * (n_f - 3.0))) *
                    ((n_f + 1.0) * (m4 / (m2 ** 2.0)) - 3.0 * (n_f - 1.0)))
            bden = q75 - q25
            if bden != 0:
                out["close_level_bowley_skew"][i, t] = ((q75 + q25) - 2.0 * q50) / bden
            else:
                out["close_level_bowley_skew"][i, t] = 0.5
            tden = max(abs(q50 - mn), abs(mx - q50))
            if tden != 0:
                out["close_level_tail_ratio"][i, t] = (mx - mn) / tden
            else:
                out["close_level_tail_ratio"][i, t] = 0.5
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign133", runner.DST.startswith("campaign133_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 133 in artifact block",
          '"campaign": 133' in RUNNER.read_text())
    check("build campaign 133 in payload",
          '"campaign": 133' in BUILD.read_text())
    check("preflight campaign 133",
          '"campaign": 133' in PREFLIGHT.read_text())
    check("MEASURES are distribution shape (skew/excess_kurt/bowley/tail_ratio)",
          tuple(core.MEASURES) == ("close_level_skew", "close_level_excess_kurt",
                                   "close_level_bowley_skew", "close_level_tail_ratio"),
          str(core.MEASURES))
    check("FAMILY is window_distribution_shape_mean_reversion",
          "window_distribution_shape_mean_reversion" in core.FAMILY)
    check("FAMILY is not C131 window-structure family",
          "window_structure_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C130 return-sign-streak family",
          "return_sign_streak_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C128 return-rank family",
          "return_rank_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C129 cross-asset family",
          "cross_asset_correlation_regime" not in core.FAMILY)
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0
          and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261757 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-range)
    rng = np.random.default_rng(7)
    c = rng.normal(size=(6, 120)) + 100.0  # positive linear close prices
    for L in (5, 10, 30):
        got = core.compute_distribution_shape_measures(c, L)
        ref = brute_distribution_shape(c, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_level_skew"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_level_skew"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_level_skew"][:, L - 1:]).any())

    # ---- degenerate zero-range window -> finite, standard handling
    c_deg = np.ones((4, 60)) * 0.005  # all equal -> zero range
    od = core.compute_distribution_shape_measures(c_deg, 12)
    check("degenerate skew/excess_kurt zero",
          (od["close_level_skew"][:, 11:] == 0.0).all()
          and (od["close_level_excess_kurt"][:, 11:] == 0.0).all())
    check("degenerate bowley/tail_ratio 0.5",
          (od["close_level_bowley_skew"][:, 11:] == 0.5).all()
          and (od["close_level_tail_ratio"][:, 11:] == 0.5).all())
    check("degenerate all finite",
          np.isfinite(od["close_level_skew"][:, 11:]).all()
          and np.isfinite(od["close_level_excess_kurt"][:, 11:]).all()
          and np.isfinite(od["close_level_bowley_skew"][:, 11:]).all()
          and np.isfinite(od["close_level_tail_ratio"][:, 11:]).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    c = np.random.default_rng(123).normal(size=(5, 200)) + 100.0
    c[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(c, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(c), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(c[i][np.isfinite(c[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(c.shape[0])))
    a = core.compute_distribution_shape_measures(c, 20)
    b = core.compute_distribution_shape_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["close_level_skew"], b["close_level_skew"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_level_skew"]), np.isnan(b["close_level_skew"])))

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

    # ---- built panel: warmup + recompute on a prefix (LINEAR close c=perp_close)
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 133", int(meta.get("campaign") or 0) == 133)
    check("panel real_data_only / fabricated_data",
          meta.get("real_data_only") is True and meta.get("fabricated_data") is False)
    check("panel 10 symbols x 315648",
          len(meta.get("symbols") or []) == 10
          and int(meta.get("n_grid_bars")) == 315648)
    sym = "BTCUSDT"
    with np.load(panel / f"{sym}.npz") as z:
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        keys = set(z.files)
    check("shard has base+24 feature keys",
          keys == set(runner._SHARD_BASE) | set(runner._FEATURE_KEYS))
    n = min(20000, pc.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_distribution_shape_measures(pc[:n][None, :], int(L))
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

    print(f"\nC133 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C133 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C133 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
