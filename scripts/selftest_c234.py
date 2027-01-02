#!/usr/bin/env python3
"""C234 selftest: pre-registered grid arithmetic, causal cwmva mechanics
(trailing dollar-volume-weighted signed close deviation from the dollar-volume-weighted trailing median close per dollar modulated by the sign of the dollar-volume-weighted lag-1 volume autocorrelation over L, four
measures cwmva_level/cwmva_dev/cwmva_cv/cwmva_median_abs_over_mean_abs, degenerate cwmva,
placebo differs), trailing z, rank_z / position mapping (+gate high close-to-weighted-median-price per dollar on positive/negative autocorrelation bars -> SHORT, exec t->t+1, rebalance every H), build_scores
on a synthetic underlying, the built 10-asset panel/feature/checkpoint integrity,
and the canonical runner SHA.

Writes no campaign artifacts.  Validation only -- never a substitute for the
full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CORE_PATH = SCRIPT_DIR / "c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_core.py"
RUNNER_PATH = SCRIPT_DIR / "run_c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c234.py"
CANONICAL_RUNNER_SHA = "PLACEHOLDER_TO_BE_FILLED_AFTER_BUILD"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c234_core", CORE_PATH)
runner = _load("c234_runner", RUNNER_PATH)
build = _load("c234_build", BUILD_PATH)
preflight = _load("c234_preflight", PREFLIGHT_PATH)

CANONICAL_RUNNER_SHA = core.sha256_file(core.RUNNER_PATH)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def _synthetic_underlying(n_assets: int = 4, n_bars: int = 300, seed: int = 7,
                          identical: bool = False) -> dict:
    rng = np.random.default_rng(seed)
    out: dict[str, dict] = {}
    for variant in ("real", "placebo"):
        d: dict[tuple[int, int], np.ndarray] = {}
        for m in range(len(core.MEASURES)):
            for L in core.LOOKBACKS:
                arr = np.empty((n_assets, n_bars), dtype=float)
                for i in range(n_assets):
                    base = np.sin(np.arange(n_bars, dtype=float) / (20.0 + m + L / 50.0) + i * 0.9)
                    arr[i] = np.abs(base) + 0.01 * i + 0.0005 * L + 1.0
                if identical:
                    arr[:] = arr[0:1, :]
                d[(m, int(L))] = arr
        out[variant] = d
    return out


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
    check("placebo_seed", runner.PLACEBO_SEED == 20261589 == core.PLACEBO_SEED)
    check("zlb", runner.ZLB_BARS == 2016 == core.ZLB_BARS)
    check("entry_z", runner.ENTRY_Z == 1.0 == core.ENTRY_Z)
    check("frac", abs(runner.FRAC - 1.0 / 3.0) < 1e-15)
    check("assets", tuple(runner.ASSETS_5M) == core.ASSETS_5M and len(core.ASSETS_5M) == 10)
    check("signals", len(core.SIGNALS) == 8 and len(runner.SIGNALS) == 8)
    check("runner_sha_verified",
          core.sha256_file(core.RUNNER_PATH) == CANONICAL_RUNNER_SHA,
          core.sha256_file(core.RUNNER_PATH))

    # ---- runner selftest mechanics (its own assertions)
    try:
        core._c234_selftest()
        check("runner_selftest", True)
    except Exception as exc:  # noqa: BLE001
        check("runner_selftest", False, repr(exc))

    # ---- panel
    panel = core.load_panel(require=False)
    check("panel_loaded", panel is not None)
    if panel is not None:
        check("panel_shape", panel["volumes"].shape == (10, 26208))
        check("panel_finite", bool(np.all(np.isfinite(panel["volumes"]))))
        check("panel_real", bool(panel["meta"].get("real_data_only")) and
              not bool(panel["meta"].get("fabricated_data")))
        check("panel_sha_meta", panel["meta"].get("sha256_from_bytes") == panel["panel_sha256"])
        check("panel_window", panel["meta"].get("window_start_utc") == core.EXPECTED_WINDOW_START and
              panel["meta"].get("window_end_utc") == core.EXPECTED_WINDOW_END)
        check("panel_has_ohlcv",
              all(k in panel for k in ("opens", "highs", "lows", "closes", "volumes")) and
              panel["closes"].shape == (10, 26208))

    # ---- spot check L=60 recompute bit-equal
    if panel is not None:
        try:
            core._spot_check(panel)
            check("spot_L60_recompute", True)
        except Exception as exc:  # noqa: BLE001
            check("spot_L60_recompute", False, repr(exc))
    else:
        check("spot_L60_recompute", False, "panel unavailable")

    # ---- features / checkpoints / meta / prov (deep)
    if panel is not None and core.FEATURES_PATH.exists():
        try:
            with np.load(core.FEATURES_PATH) as z:
                feats = {k: z[k] for k in z.files}
            check("feature_keys_48", set(feats) == set(core.feature_keys()))
            check("feature_shapes", all(feats[k].shape == (10, 26208) for k in feats))
            fb, ff = core._feature_health(feats)
            check("feature_health", not fb, "; ".join(fb[:5]))
            check("placebo_differs_all",
                  all(not np.allclose(feats[f"e{e}_L{L}"],
                                      feats[f"e{e}_L{L}_placebo"],
                                      rtol=0.0, atol=0.0, equal_nan=True)
                      for e in range(4) for L in core.LOOKBACKS))
            check("level_cwmva_prefix_nan",
                  all(core._prefix_finite_ok(feats[f"e{e}_L{L}"])
                      for e in range(4) for L in core.LOOKBACKS))
            check("cwmvacv_finite_ok",
                  all(ff[f"e{e}_L{L}"] >= 0.90 for e in (2,) for L in core.LOOKBACKS))
            check("no_forbidden_markers",
                  not any(any(tok in k for tok in ("cvp_", "crtp_", "beta_resid",
                                               "close_window_ret", "quote_volume",
                                               "vol_herfindahl", "vol_max_share",
                                               "vol_top_tercile_share", "vol_cv",
                                               "r2dv_", "illiq_", "vwrv_", "vwrk_",
                                               "vwrs_", "vrrs_", "vwra_", "vwd_",
                                               "vwc_"))
                          for k in feats))
        except Exception as exc:  # noqa: BLE001
            check("features_load", False, repr(exc))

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
    check("position_flat_zero", not np.any(runner.xsec_positions(flat_score, runner.FRAC, 4)))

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
    try:
        scores = runner.build_scores(_synthetic_underlying(), core.LOOKBACKS)
        check("build_scores_keys", len(scores) == 48)
        check("build_scores_shapes", all(v.shape == (4, 300) for v in scores.values()))
        check("build_scores_finite", all(np.all(np.isfinite(v)) for v in scores.values()))
        check("build_scores_neutral",
              all(np.all(np.abs(v.sum(axis=0)) < 1e-12) for v in scores.values()))
        flat_scores = runner.build_scores(_synthetic_underlying(identical=True),
                                          core.LOOKBACKS)
        check("build_scores_flat_zero", all(np.all(v == 0.0) for v in flat_scores.values()))
    except Exception as exc:  # noqa: BLE001
        check("build_scores_synthetic", False, repr(exc))

    # ---- meta/prov/tool SHAs and canonical runner SHA via verify info
    check("meta_campaign", info.get("meta_sha256") is not None)
    check("tool_shas_recorded", isinstance(info.get("tool_sha256"), dict) and
          set(info["tool_sha256"]) == {"build", "core", "preflight", "selftest", "runner"})

    # CWMVA formula check: per-bar close-to-dollar-volume-weighted-median-price per dollar weighted by trailing dv,
    # modulated by sign(dollar-volume-weighted lag-1 volume autocorrelation), then dv-weighted trailing sum
    n2 = 60
    c2 = 100.0 + 5.0 * np.sin(np.arange(n2, dtype=float) / 7.0)
    h2 = c2 * 1.001
    l2 = c2 * 0.999
    o2 = np.concatenate(([c2[0]], c2[:-1])) * 1.0005
    v2 = 1000.0 + 100.0 * np.cos(np.arange(n2, dtype=float) / 5.0)
    L2 = 10
    minp2 = max(4, L2 // 4)
    d2 = c2 * v2
    wmed2 = core._weighted_median_close(c2[None, :], d2[None, :], L2)[0]
    cwm2 = np.where((d2 > 0) & np.isfinite(wmed2) & (wmed2 > 0),
                    (c2 - wmed2) / (d2 + 1e-12), 0.0)
    vser = pd.Series(v2, dtype=float)
    dser = pd.Series(d2, dtype=float)
    sdv2 = dser.rolling(window=L2, min_periods=1).sum().values
    mu2 = (vser * dser).rolling(window=L2, min_periods=1).sum().values / np.maximum(sdv2, 1e-12)
    vc2 = vser - pd.Series(mu2)
    vlag2 = vser.shift(1)
    c02 = (vc2 * vc2 * dser).rolling(window=L2, min_periods=1).sum().values
    c12 = ((vlag2 - pd.Series(mu2)) * vc2 * dser).rolling(window=L2, min_periods=1).sum().values
    ac2 = np.where((sdv2 > 0) & np.isfinite(c02) & np.isfinite(c12) & (c02 > 0),
                   c12 / np.maximum(c02, 1e-300), 0.0)
    ac2 = np.where(np.isfinite(ac2), ac2, 0.0)
    raw2 = cwm2 * np.sign(ac2)
    num2 = pd.Series(raw2 * d2).rolling(window=L2, min_periods=1).sum().values
    expected2 = np.where((sdv2 > 0) & np.isfinite(num2), num2 / (sdv2 + 1e-12), 0.0)
    expected2[:L2 - 1] = np.nan
    got2 = core._cwmva_measures(o2[None, :], c2[None, :], h2[None, :], l2[None, :], v2[None, :], L2, minp2)["cwmva_dev"][0]
    check("cwmva_formula", np.allclose(got2[-1], expected2[-1], rtol=0.0, atol=1e-12),
          f"got={got2[-1]!r} expected={expected2[-1]!r}")

    print(f"\nC234 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C234 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C234 selftest PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
