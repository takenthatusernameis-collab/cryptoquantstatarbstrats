#!/usr/bin/env python3
"""C170 selftest: pre-registered grid arithmetic, causal ar1 mechanics (trailing
lag-1 autocorrelation of close-only log-returns over L, four measures
ar1_level/ar1_dev/ar1_cv/ar1_median_abs_over_mean_abs, degenerate range,
placebo differs), trailing z, rank_z / position mapping (+gate high autocorr ->
SHORT, exec t->t+1, rebalance every H), build_scores on a synthetic underlying,
the built 10-asset panel/feature/checkpoint integrity, and the canonical runner
SHA.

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
SCRIPT_DIR = Path(__file__).resolve().parent
CORE_PATH = SCRIPT_DIR / "c170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_core.py"
RUNNER_PATH = SCRIPT_DIR / "run_c170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c170.py"
CANONICAL_RUNNER_SHA = None  # filled after runner is written


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c170_core", CORE_PATH)
runner = _load("c170_runner", RUNNER_PATH)
build = _load("c170_build", BUILD_PATH)
preflight = _load("c170_preflight", PREFLIGHT_PATH)

CANONICAL_RUNNER_SHA = core.sha256_file(RUNNER_PATH)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def main() -> int:
    # ---- output integrity (panel, features, checkpoints, meta/prov/manifest, tools)
    ready, blockers, info = core.verify_outputs(deep=True)
    check("outputs_ready", ready, "; ".join(blockers[:5]))
    for b in blockers[:20]:
        check(f"output_blocker:{b[:60]}", False, b)

    # ---- canonical grid / constants
    check("grid_2592", core.N_TRIALS == 2592 == runner.N_TRIALS,
          f"{core.N_TRIALS} {runner.N_TRIALS}")
    check("grid_product",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          "product != 2592")
    check("lookbacks", tuple(runner.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(runner.REBALANCES) == (1, 4, 12))
    check("fees", tuple(runner.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(runner.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost_variants", tuple(runner.COST_VARIANTS) == ("taker", "maker_blend"))
    check("placebo_seed", runner.PLACEBO_SEED == 20261786 == core.PLACEBO_SEED)
    check("zlb", runner.ZLB_BARS == 2016 == core.ZLB_BARS)
    check("entry_z", runner.ENTRY_Z == 1.0 == core.ENTRY_Z)
    check("frac", abs(runner.FRAC - 1.0 / 3.0) < 1e-15)
    check("assets", tuple(runner.ASSETS_5M) == core.ASSETS_5M and len(core.ASSETS_5M) == 10)
    check("signals", len(core.SIGNALS) == 8 and len(runner.SIGNALS) == 8)
    check("runner_sha_verified",
          core.sha256_file(core.RUNNER_PATH) == CANONICAL_RUNNER_SHA,
          core.sha256_file(core.RUNNER_PATH))

    # ---- core selftest mechanics (its own assertions)
    try:
        core._c170_selftest()
        check("core_selftest", True)
    except Exception as exc:  # noqa: BLE001
        check("core_selftest", False, repr(exc))

    # ---- panel
    opens, highs, lows, closes, volumes, n_bars, meta = core.load_5m_ohlcv()
    check("panel_loaded", True)
    check("panel_shape", closes.shape == (10, 26208))
    check("panel_finite", bool(np.all(np.isfinite(closes))))
    check("panel_real", bool(meta.get("real_data_only")) and not bool(meta.get("fabricated_data")))

    # ---- spot check L=60 recompute bit-equal to checkpoint
    if core.CHECKPOINT_DIR.exists():
        try:
            L = 60
            min_periods = max(4, L // 4)
            res = core._ar1_measures_from_r(core._log_ret(closes), L, min_periods)
            ck_path = core.CHECKPOINT_DIR / f"ar1_L{L}.npz"
            with np.load(ck_path) as ck:
                check("spot_L60_recompute", bool(np.array_equal(res["ar1_level"], ck["e0"], equal_nan=True)))
        except Exception as exc:  # noqa: BLE001
            check("spot_L60_recompute", False, repr(exc))
    else:
        check("spot_L60_recompute", False, "checkpoint dir unavailable")

    # ---- features / checkpoints deep (if built)
    if core.FEATURES_PATH.exists():
        try:
            with np.load(core.FEATURES_PATH) as z:
                feats = {k: z[k] for k in z.files}
            check("feature_keys", set(feats) == set(core.feature_keys()))
            check("feature_shapes", all(feats[k].shape == (10, 26208) for k in feats))
            check("placebo_differs_all",
                  all(not np.allclose(feats[f"e{e}_L{L}"], feats[f"e{e}_L{L}_placebo"],
                                      rtol=0.0, atol=0.0, equal_nan=True)
                      for e in range(4) for L in core.LOOKBACKS))
            check("no_forbidden_markers",
                  not any(any(tok in k for tok in ("illiq_", "crtp_", "cvp_", "beta_resid",
                                                   "close_window_ret", "vol_herfindahl",
                                                   "vol_max_share", "vol_top_tercile_share",
                                                   "vol_cv", "tpvp_"))
                          for k in feats))
        except Exception as exc:  # noqa: BLE001
            check("features_load", False, repr(exc))
    else:
        check("feature_keys", False, "features npz not built yet")
        check("feature_shapes", False, "features npz not built yet")
        check("placebo_differs_all", False, "features npz not built yet")
        check("no_forbidden_markers", False, "features npz not built yet")

    # ---- xsec_positions: sign, dollar-neutrality, exec shift, rebalance, flat
    score = np.tile(np.array([-2.0, -1.0, 1.0, 2.0])[:, None], (1, 20))
    pos = runner.xsec_positions(score, runner.FRAC, 4)
    pos1 = runner.xsec_positions(score, runner.FRAC, 1)
    check("position_long_top", bool(np.all(pos[3:, 1:] > 0)))
    check("position_short_bottom", bool(np.all(pos[:1, 1:] < 0)))
    check("position_dollar_neutral", bool(np.all(np.abs(pos.sum(axis=0)) < 1e-12)))
    shift_ok = True
    for t in range(1, 20):
        expected = pos1[:, (t - 1) // 4 * 4 + 1]
        if not np.allclose(pos[:, t], expected, rtol=0.0, atol=0.0):
            shift_ok = False
            break
    check("position_exec_shift_rebalance", shift_ok)
    flat_score = np.ones((4, 20))
    check("position_flat_zero", not np.any(runner.xsec_positions(np.zeros((4, 20)), runner.FRAC, 4)))

    # ---- _trailing_z vs manual population z
    T = 200
    x = np.arange(T, dtype=float)[None, :]
    _mean, z = core._trailing_z(x, 50)
    z_ok = True
    for t in (49, 100, 199):
        seg = x[0, t - 49:t + 1]
        exp = (x[0, t] - seg.mean()) / seg.std()
        if not np.isclose(z[0, t], exp, rtol=0.0, atol=1e-12):
            z_ok = False
            break
    check("trailing_z_manual", z_ok)

    # ---- build_scores on synthetic underlying: shapes, finiteness, neutrality, flat-zero
    rng = np.random.default_rng(11)
    n_assets, n_b = 4, 300
    synth_real, synth_plc = {}, {}
    for m in range(len(core.MEASURES)):
        for L in core.LOOKBACKS:
            base = np.abs(np.sin(np.arange(n_b, dtype=float) / (20.0 + m + L / 50.0))) + 0.01
            synth_real[(m, int(L))] = np.tile(base[None, :], (n_assets, 1)) + 0.001 * np.arange(n_assets)[:, None]
            synth_plc[(m, int(L))] = synth_real[(m, int(L))].copy()
    synth = {"real": synth_real, "placebo": synth_plc}
    try:
        scores = runner.build_scores(synth, core.LOOKBACKS)
        check("build_scores_keys", len(scores) == 48)
        check("build_scores_shapes", all(v.shape == (4, 300) for v in scores.values()))
        check("build_scores_finite", all(np.all(np.isfinite(v)) for v in scores.values()))
        check("build_scores_neutral",
              all(np.all(np.abs(v.sum(axis=0)) < 1e-9) for v in scores.values()))
        flat_synth = {"real": {}, "placebo": {}}
        for m in range(len(core.MEASURES)):
            for L in core.LOOKBACKS:
                arr = np.ones((4, 300))
                flat_synth["real"][(m, int(L))] = arr
                flat_synth["placebo"][(m, int(L))] = arr
        flat_scores = runner.build_scores(flat_synth, core.LOOKBACKS)
        check("build_scores_flat_zero", all(np.all(v == 0.0) for v in flat_scores.values()))
    except Exception as exc:  # noqa: BLE001
        check("build_scores_synthetic", False, repr(exc))

    # ---- meta/prov/tool SHAs recorded
    check("tool_shas_recorded", isinstance(info.get("tool_sha256"), dict) and
          set(info["tool_sha256"]) == {"build", "core", "preflight", "selftest", "runner"})

    print(f"\nC170 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C170 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C170 selftest PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
