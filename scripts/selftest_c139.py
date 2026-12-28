#!/usr/bin/env python3
"""
C139 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price directional-choppiness measure correctness, placebo properties, and
runner config/distinctness.

C139 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log close prices p_i=log(close_i) yields four directional / trend-persistence
measures:
  close_price_max_run_length_L       = longest same-sign run of d in [t-L+2,t] / L
  close_price_directional_bias_L     = (count d>0 - count d<0)/max(count d!=0,1)
  close_price_same_sign_fraction_L   = fraction of adjacent equal-sign diff pairs
  close_price_net_drift_L            = (p[t]-p[t-L+1]) / (L-1)
NaN t<L-1, finite t>=L-1, zero/no-movement window -> max_run=(L-1)/L,
directional_bias=0, same_sign_fraction=1, net_drift=0.
Price-only close-only from perp_close; no OHLC, no volume, no beta/residual/
session.  real_data_only=true.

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

CORE = ROOT / "scripts" / "c139_price_only_close_only_cross_sectional_close_price_directional_choppiness_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c139_price_only_close_only_cross_sectional_close_price_directional_choppiness_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c139_price_only_close_only_cross_sectional_close_price_directional_choppiness_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c139.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c139_core", CORE)
runner = _load("c139_runner", RUNNER)
build = _load("c139_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_directional_choppiness(p: np.ndarray, L: int) -> dict:
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        row = p[i]
        d = np.empty_like(row)
        d[0] = 0.0
        d[1:] = row[1:] - row[:-1]
        s = np.sign(d)
        for t in range(L - 1, n_bars):
            seg = slice(t - L + 2, t + 1)  # diffs in the window
            ds = d[seg]
            ss = s[seg]
            W = len(ds)
            # longest same-sign run
            best = 1
            cur = 1
            for k in range(1, W):
                if ss[k] == ss[k - 1]:
                    cur += 1
                else:
                    cur = 1
                if cur > best:
                    best = cur
            nz = int((ds != 0).sum())
            up = int((ds > 0).sum())
            dn = int((ds < 0).sum())
            bias = (up - dn) / max(nz, 1)
            # same-sign adjacent pairs j in [t-L+2, t-1]
            pairs = 0
            same = 0
            for k in range(t - L + 2, t):
                pairs += 1
                if s[k] == s[k + 1]:
                    same += 1
            same_frac = same / max(pairs, 1)
            net_drift = (row[t] - row[t - L + 1]) / (L - 1)
            vals = (best / float(L), bias, same_frac, net_drift)
            for m, v in zip(core.MEASURES, vals):
                out[m][i, t] = v
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign139", runner.DST.startswith("campaign139_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 139 in artifact block",
          '"campaign": 139' in RUNNER.read_text())
    check("build campaign 139 in payload",
          '"campaign": 139' in BUILD.read_text())
    check("preflight campaign 139",
          '"campaign": 139' in PREFLIGHT.read_text())
    check("MEASURES are directional-choppiness / trend-persistence",
          tuple(core.MEASURES) == ("close_price_max_run_length",
                                   "close_price_directional_bias",
                                   "close_price_same_sign_fraction",
                                   "close_price_net_drift"),
          str(core.MEASURES))
    check("FAMILY is directional_choppiness_mean_reversion",
          "directional_choppiness_mean_reversion" in core.FAMILY)
    check("FAMILY is not C138 path-efficiency family",
          "path_efficiency_mean_reversion" not in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261763 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-movement)
    rng = np.random.default_rng(7)
    p = rng.normal(size=(6, 120)) + 5.0  # positive log closes
    for L in (12, 24, 60):
        got = core.compute_directional_choppiness_measures(p, L)
        ref = brute_directional_choppiness(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_price_max_run_length"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_price_max_run_length"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_price_max_run_length"][:, L - 1:]).any())

    # ---- degenerate zero/no-movement window -> policy values
    p_deg = np.ones((4, 60)) * 0.005  # all equal -> zero variation
    od = core.compute_directional_choppiness_measures(p_deg, 12)
    check("degenerate max_run == (L-1)/L",
          np.allclose(od["close_price_max_run_length"][:, 11:], 11.0 / 12.0))
    check("degenerate directional_bias == 0",
          (od["close_price_directional_bias"][:, 11:] == 0.0).all())
    check("degenerate same_sign_fraction == 1",
          (od["close_price_same_sign_fraction"][:, 11:] == 1.0).all())
    check("degenerate net_drift == 0",
          (od["close_price_net_drift"][:, 11:] == 0.0).all())
    check("degenerate all finite",
          np.isfinite(od["close_price_max_run_length"][:, 11:]).all()
          and np.isfinite(od["close_price_directional_bias"][:, 11:]).all()
          and np.isfinite(od["close_price_same_sign_fraction"][:, 11:]).all()
          and np.isfinite(od["close_price_net_drift"][:, 11:]).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200)) + 5.0
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_directional_choppiness_measures(p, 20)
    b = core.compute_directional_choppiness_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["close_price_same_sign_fraction"],
                          b["close_price_same_sign_fraction"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_price_same_sign_fraction"]),
                         np.isnan(b["close_price_same_sign_fraction"])))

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
    check("panel meta campaign 139", int(meta.get("campaign") or 0) == 139)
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
        ref = core.compute_directional_choppiness_measures(p_log[:n][None, :], int(L))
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

    print(f"\nC139 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C139 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C139 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
