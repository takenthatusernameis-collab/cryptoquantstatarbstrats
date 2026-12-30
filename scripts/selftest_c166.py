#!/usr/bin/env python3
"""C166 selftest: pre-registered grid arithmetic, causal EW-CVP mechanics
(trailing EW-VWAP volume-weighted not simple mean, trailing min/max, cvp formula,
degenerate M<=m zero, four measures, placebo differs), trailing z, rank_z /
position mapping (+gate high cvp -> SHORT, exec t->t+1, rebalance every H),
build_scores on a synthetic underlying, the built 10-asset panel/feature/
checkpoint integrity, and the canonical runner SHA.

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
CORE_PATH = SCRIPT_DIR / "c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_core.py"
RUNNER_PATH = SCRIPT_DIR / "run_c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c166_exponentially_weighted_vwap_deviation_percentile_shock_mr_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c166.py"
CANONICAL_RUNNER_SHA = "81bde98f67fbc3418312f5c2f7b9197e0d637857baef160f4fd71b6ed48a9b37"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c166_core", CORE_PATH)
runner = _load("c166_runner", RUNNER_PATH)
build = _load("c166_build", BUILD_PATH)
preflight = _load("c166_preflight", PREFLIGHT_PATH)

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
    t = np.arange(n_bars, dtype=float)[None, :]
    out: dict[str, dict] = {}
    for variant in ("real", "placebo"):
        d: dict[tuple[int, int], np.ndarray] = {}
        for m in range(len(core.MEASURES)):
            for L in core.LOOKBACKS:
                arr = np.empty((n_assets, n_bars), dtype=float)
                for i in range(n_assets):
                    base = np.sin(t[0] / (20.0 + m + L / 50.0) + i * 0.9)
                    arr[i] = base + 0.01 * i + 0.0005 * L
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
    check("placebo_seed", runner.PLACEBO_SEED == 20261536 == core.PLACEBO_SEED)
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
        runner._c166_selftest()
        check("runner_selftest", True)
    except Exception as exc:  # noqa: BLE001
        check("runner_selftest", False, repr(exc))

    # ---- panel
    panel = core.load_panel(require=False)
    check("panel_loaded", panel is not None)
    if panel is not None:
        check("panel_shape", panel["highs"].shape == (10, 26208) and
              panel["closes"].shape == (10, 26208) and
              panel["volumes"].shape == (10, 26208))
        check("panel_finite", all(np.all(np.isfinite(panel[k])) for k in
                                  ("opens", "highs", "lows", "closes", "volumes")))
        check("panel_real", bool(panel["meta"].get("real_data_only")) and
              not bool(panel["meta"].get("fabricated_data")))
        check("panel_sha_meta", panel["meta"].get("sha256_from_bytes") == panel["panel_sha256"])
        check("panel_window", panel["meta"].get("window_start_utc") == core.EXPECTED_WINDOW_START and
              panel["meta"].get("window_end_utc") == core.EXPECTED_WINDOW_END)
        check("panel_has_volume", "volumes" in panel and panel["volumes"].shape == (10, 26208))

    # ---- features / checkpoints / meta / prov (deep)
    if panel is not None:
        try:
            core._spot_check(panel)
            check("spot_L60_recompute", True)
        except Exception as exc:  # noqa: BLE001
            check("spot_L60_recompute", False, repr(exc))
    else:
        check("spot_L60_recompute", False, "panel unavailable")

    if FEATURES_OK(panel):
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
            check("level_dev_rel_prefix_nan",
                  all(core._prefix_finite_ok(feats[f"e{e}_L{L}"])
                      for e in range(3) for L in core.LOOKBACKS))
            check("volnorm_finite_ok",
                  all(ff[f"e{e}_L{L}"] >= 0.90 for e in (2,) for L in core.LOOKBACKS))
            check("no_forbidden_markers",
                  not any(any(tok in k for tok in ("beta_resid", "close_window_ret",
                                                   "crtp_", "quote_volume"))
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
    _mean, z = runner._trailing_z(x, 50)
    z_ok = True
    for t in (49, 100, 199):
        seg = x[0, t - 49:t + 1]
        exp = (x[0, t] - seg.mean()) / seg.std()
        if not np.isclose(z[0, t], exp, rtol=0.0, atol=1e-12):
            z_ok = False
            break
    check("trailing_z_manual", z_ok)

    # ---- cvp causality vs explicit trailing EW-VWAP/range
    rng = np.random.default_rng(123)
    n_assets, n, L = 3, 200, 20
    close = 100.0 * np.exp(np.cumsum(rng.standard_normal((n_assets, n)) * 0.01, axis=1))
    volume = (1000.0 + 500.0 * rng.random((n_assets, n))) * np.exp(0.01 * np.arange(n)[None, :])
    hi_noise = np.abs(rng.standard_normal((n_assets, n)) * 0.002)
    lo_noise = np.abs(rng.standard_normal((n_assets, n)) * 0.002)
    high = np.maximum(close, close * np.exp(hi_noise))
    low = np.minimum(close, close * np.exp(-lo_noise))
    high = np.maximum(high, low + 1e-12)
    cvp = runner._cvp_raw(high, low, close, volume, L, max(4, L // 4))
    causality_ok = True
    decay = 0.5 ** (1.0 / float(L))
    for i in range(n_assets):
        for t in (L - 1, 50, 120, n - 1):
            tp = (high + low + close) / 3.0
            seg = slice(t - L + 1, t + 1)
            d = (t - np.arange(t - L + 1, t + 1)).astype(float)
            w = decay ** d
            valid = np.isfinite(tp[i, seg]) & np.isfinite(volume[i, seg]) & (volume[i, seg] > 0)
            manual_vwap = np.sum(w[valid] * tp[i, seg][valid] * volume[i, seg][valid]) / np.sum(w[valid] * volume[i, seg][valid])
            seg_lo = low[i, t - L + 1:t + 1]
            seg_hi = high[i, t - L + 1:t + 1]
            m, M = float(seg_lo.min()), float(seg_hi.max())
            expected = (close[i, t] - manual_vwap) / (M - m + core.EPS) if M > m else 0.0
            if not np.isclose(cvp[i, t], expected, rtol=0.0, atol=1e-12):
                causality_ok = False
                break
        if not causality_ok:
            break
    check("cvp_causality_explicit", causality_ok)

    # ---- degenerate M<=m -> cvp 0
    h2 = high.copy(); l2 = low.copy(); c2 = close.copy(); v2 = volume.copy()
    const = 100.0
    h2[:, 30:101] = const; l2[:, 30:101] = const; c2[:, 30:101] = const
    h2[:, 100] = const; l2[:, 100] = const; c2[:, 100] = const * 1.01
    cvp2 = runner._cvp_raw(h2, l2, c2, v2, L, max(4, L // 4))
    check("cvp_degenerate_zero", bool(np.all(cvp2[:, 100] == 0.0)))

    # ---- four measure identities
    cvp_syn = rng.random((4, 300))
    res = runner._four_cvp_from_cvp(cvp_syn, 50, max(4, 50 // 4))
    check("cvp_rel_identity", bool(np.allclose(res["cvp_rel"], res["cvp_level"] - 0.5,
                                               equal_nan=True)))
    check("cvp_dev_identity", bool(np.allclose(res["cvp_dev"],
                                               cvp_syn - res["cvp_level"],
                                               equal_nan=True)))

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

    print(f"\nC166 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C166 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C166 selftest PASSED")
    return 0


def FEATURES_OK(panel) -> bool:
    return panel is not None and core.FEATURES_PATH.exists()


if __name__ == "__main__":
    sys.exit(main())
