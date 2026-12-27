#!/usr/bin/env python3
"""
C131 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window-structure measure correctness, placebo properties, and runner
config/distinctness.

C131 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log prices p_i=log(close_i) yields close_pct_pos_L (percentile rank of p[t]
within the window, average ties), close_rec_high_L (count of record highs in
the window), close_time_above_mean_L (fraction of window bars above the window
mean), close_range_pos_L ((p[t]-min)/(max-min), 0.5 if degenerate).  NaN
t<L-1, finite t>=L-1.  Price-only close-only from perp_close; no OHLC, no
volume, no beta/residual/session.  real_data_only=true.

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

CORE = ROOT / "scripts" / "c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c131.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c131_core", CORE)
runner = _load("c131_runner", RUNNER)
build = _load("c131_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_window_structure(p: np.ndarray, L: int) -> dict:
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        row = p[i]
        for t in range(L - 1, n_bars):
            w = row[t - L + 1:t + 1]
            mn = float(np.min(w))
            mx = float(np.max(w))
            if mx == mn:
                out["close_range_pos"][i, t] = 0.5
            else:
                out["close_range_pos"][i, t] = (row[t] - mn) / (mx - mn)
            less = int(np.count_nonzero(w < row[t]))
            eq = int(np.count_nonzero(w == row[t]))
            out["close_pct_pos"][i, t] = (less + 0.5 * eq) / float(L)
            rec = 0
            run_max = -np.inf
            for j in range(t - L + 1, t + 1):
                if row[j] >= run_max:
                    rec += 1
                    run_max = row[j]
            out["close_rec_high"][i, t] = float(rec)
            m = float(np.mean(w))
            out["close_time_above_mean"][i, t] = (
                int(np.count_nonzero(w > m)) / float(L))
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign131", runner.DST.startswith("campaign131_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 131 in artifact block",
          '"campaign": 131' in RUNNER.read_text())
    check("build campaign 131 in payload",
          '"campaign": 131' in BUILD.read_text())
    check("preflight campaign 131",
          '!= 131' in PREFLIGHT.read_text() and '"campaign": 131' in PREFLIGHT.read_text())
    check("MEASURES are window structure (not streak/rank/xcorr)",
          tuple(core.MEASURES) == ("close_pct_pos", "close_rec_high",
                                   "close_time_above_mean", "close_range_pos"),
          str(core.MEASURES))
    check("FAMILY is window_structure_mean_reversion",
          "window_structure_mean_reversion" in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261755 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including average ties)
    rng = np.random.default_rng(7)
    p = rng.normal(size=(6, 120))
    # inject ties to exercise average-tie handling
    p[1, 40:50] = p[1, 30]
    for L in (5, 10, 30):
        got = core.compute_window_structure_measures(p, L)
        ref = brute_window_structure(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_range_pos"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_range_pos"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_range_pos"][:, L - 1:]).any())

    # ---- degenerate zero-range window -> range_pos 0.5 finite, others finite
    pd_ = np.ones((4, 60)) * 0.005  # all equal -> zero variance
    od = core.compute_window_structure_measures(pd_, 12)
    check("degenerate window finite zero-range",
          np.isfinite(od["close_range_pos"][:, 11:]).all()
          and (od["close_range_pos"][:, 11:] == 0.5).all()
          and np.isfinite(od["close_pct_pos"][:, 11:]).all()
          and np.isfinite(od["close_rec_high"][:, 11:]).all()
          and np.isfinite(od["close_time_above_mean"][:, 11:]).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200))
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                            np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_window_structure_measures(p, 20)
    b = core.compute_window_structure_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["close_pct_pos"], b["close_pct_pos"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_pct_pos"]), np.isnan(b["close_pct_pos"])))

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
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 131", int(meta.get("campaign") or 0) == 131)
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
        ref = core.compute_window_structure_measures(lp[:n][None, :], int(L))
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

    print(f"\nC131 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C131 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C131 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())