#!/usr/bin/env python3
"""
C143 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price multi-epoch momentum divergence measure correctness, placebo
properties, and runner config/distinctness.

C143 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log close prices p_i=log(close_i) contributes internal differences
d_i[j]=p_i[j]-p_i[j-1] for j in [t-L+2,t] (n=L-1). Split into three equal
epochs (each L/3-1 differences): OLD=d[t-L+2..t-2L/3],
MID=d[t-2L/3+2..t-L/3], RECENT=d[t-L/3+2..t]. Four close-only close-price
MULTI-EPOCH MOMENTUM-DIVERGENCE / DRIFT-TERM-STRUCTURE measures (all higher =
stronger recent momentum divergence / overextension => SHORT top tercile /
LONG bottom tercile):
  drift_acceleration_L      = drift_recent - 2*drift_mid + drift_old
  epoch_drift_spread_L      = max(drift_old,drift_mid,drift_recent)
                              - min(drift_old,drift_mid,drift_recent)
  recent_drift_dominance_L  = |drift_recent| / (|drift_old|+|drift_mid|+
                              |drift_recent|+eps)
  mid_vs_ends_drift_L       = drift_mid - (drift_old+drift_recent)/2
where drift_epoch = mean of d over the epoch's differences, d[0]=0,
eps=1e-12.  NaN t<L-1, finite t>=L-1, degenerate (all-zero epoch) -> 0.0 for
the affected measure. Price-only close-only from perp_close; no OHLC, no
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

CORE = ROOT / "scripts" / "c143_price_only_close_only_cross_sectional_close_price_multi_epoch_momentum_divergence_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c143_price_only_close_only_cross_sectional_close_price_multi_epoch_momentum_divergence_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c143_price_only_close_only_cross_sectional_close_price_multi_epoch_momentum_divergence_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c143.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c143_core", CORE)
runner = _load("c143_runner", RUNNER)
build = _load("c143_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_mepd(p: np.ndarray, L: int) -> dict:
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    eps = 1e-12
    two_thirds = 2 * L // 3
    one_third = L // 3
    for i in range(n_assets):
        row = p[i]
        d = np.empty_like(row)
        d[0] = 0.0
        d[1:] = row[1:] - row[:-1]
        for t in range(L - 1, n_bars):
            a_old = t - L + 2
            b_old = t - two_thirds
            a_mid = b_old + 2
            b_mid = t - one_third
            a_recent = b_mid + 2
            b_recent = t
            dw_old = d[a_old:b_old + 1]
            dw_mid = d[a_mid:b_mid + 1]
            dw_recent = d[a_recent:b_recent + 1]
            drift_old = float(dw_old.mean()) if (dw_old != 0).any() else 0.0
            drift_mid = float(dw_mid.mean()) if (dw_mid != 0).any() else 0.0
            drift_recent = float(dw_recent.mean()) if (dw_recent != 0).any() else 0.0
            drift_accel = drift_recent - 2.0 * drift_mid + drift_old
            drift_spread = max(drift_old, drift_mid, drift_recent) - min(drift_old, drift_mid, drift_recent)
            drift_dom = (abs(drift_recent) /
                         (abs(drift_old) + abs(drift_mid) + abs(drift_recent) + eps))
            mid_vs_ends = drift_mid - (drift_old + drift_recent) / 2.0
            vals = (drift_accel, drift_spread, drift_dom, mid_vs_ends)
            for mm, v in zip(core.MEASURES, vals):
                out[mm][i, t] = v
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign143", runner.DST.startswith("campaign143_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 143 in artifact block",
          '"campaign": 143' in RUNNER.read_text())
    check("build campaign 143 in payload",
          '"campaign": 143' in BUILD.read_text())
    check("preflight campaign 143",
          '"campaign": 143' in PREFLIGHT.read_text())
    check("MEASURES are multi-epoch momentum divergence",
          tuple(core.MEASURES) == ("drift_acceleration_L",
                                   "epoch_drift_spread_L",
                                   "recent_drift_dominance_L",
                                   "mid_vs_ends_drift_L"),
          str(core.MEASURES))
    check("FAMILY is multi_epoch_momentum_divergence_mean_reversion",
          "multi_epoch_momentum_divergence_mean_reversion" in core.FAMILY)
    check("FAMILY is not C142 return-sign-magnitude-asymmetry family",
          "return_sign_magnitude_asymmetry_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C141 two-epoch-trend-shift family",
          "two_epoch_trend_shift_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C140 return-volatility-clustering family",
          "return_volatility_clustering_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C139 directional-choppiness family",
          "directional_choppiness_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C138 path-efficiency family",
          "path_efficiency_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C137/C136/C135/C134 path-concentration family",
          "path_concentration" not in core.FAMILY)
    check("FAMILY is not C133 window-distribution-shape family",
          "window_distribution_shape" not in core.FAMILY)
    check("FAMILY is not C132 range-normalized-return family",
          "range_normalized_return" not in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261766 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-movement)
    rng = np.random.default_rng(7)
    p = rng.normal(size=(6, 120)) + 5.0  # positive log closes
    for L in (12, 24, 60):
        got = core.compute_multi_epoch_momentum_divergence_measures(p, L)
        ref = brute_mepd(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["drift_acceleration_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["drift_acceleration_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["drift_acceleration_L"][:, L - 1:]).any())

    # ---- degenerate zero/no-movement epoch -> policy values
    p_deg = np.ones((4, 60)) * 0.005  # all equal -> zero variation
    od = core.compute_multi_epoch_momentum_divergence_measures(p_deg, 12)
    check("degenerate all measures == 0",
          all(np.allclose(od[m][:, 11:], 0.0) for m in core.MEASURES))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 11:]).all() for m in core.MEASURES))

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200)) + 5.0
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_multi_epoch_momentum_divergence_measures(p, 20)
    b = core.compute_multi_epoch_momentum_divergence_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["drift_acceleration_L"],
                          b["drift_acceleration_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["drift_acceleration_L"]),
                         np.isnan(b["drift_acceleration_L"])))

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

    # ---- built panel: warmup + recompute on a prefix (log close p=log(perp_close))
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 143", int(meta.get("campaign") or 0) == 143)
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
    p_log = np.log(pc)
    n = min(20000, p_log.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_multi_epoch_momentum_divergence_measures(p_log[:n][None, :], int(L))
        with np.load(panel / f"{sym}.npz") as z:
            for m in core.MEASURES:
                arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                check(f"{sym}:{m}_L{L} warmup NaN",
                      np.isnan(arr[:L - 1]).all())
                check(f"{sym}:{m}_L{L} finite after warmup",
                      np.isfinite(arr[L - 1:]).all())
                fin = np.isfinite(arr) & np.isfinite(ref[m][0])
                check(f"{sym}:{m}_L{L} matches recompute",
                      np.allclose(arr[fin], ref[m][0][fin], rtol=1e-4, atol=1e-4))

    print(f"\nC143 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C143 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C143 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
