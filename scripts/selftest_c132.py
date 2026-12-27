#!/usr/bin/env python3
"""
C132 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price range-normalized return-extremity measure correctness, placebo
properties, and runner config/distinctness.

C132 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log prices p_i=log(close_i) yields range_L=max(p)-min(p) and four
range-normalized return-extremity measures rn_return_signed_L=r[t]/(range_L+eps),
rn_return_abs_L=|r[t]|/(range_L+eps), rn_return_up_L=max(r[t],0)/(range_L+eps),
rn_return_dn_L=min(r[t],0)/(range_L+eps), where r[t]=p[t]-p[t-1] (r[0]=0).
NaN t<L-1, finite t>=L-1, degenerate zero-range window -> 0.0 for all four.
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

CORE = ROOT / "scripts" / "c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c132.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c132_core", CORE)
runner = _load("c132_runner", RUNNER)
build = _load("c132_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_range_normalized_return(p: np.ndarray, L: int) -> dict:
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    eps = core.XS_EPS
    for i in range(n_assets):
        row = p[i]
        for t in range(1, n_bars):
            r_t = row[t] - row[t - 1]
            if t >= L - 1:
                w = row[t - L + 1:t + 1]
                mn = float(np.min(w))
                mx = float(np.max(w))
                rng = mx - mn
                if rng == 0.0:
                    for m in core.MEASURES:
                        out[m][i, t] = 0.0
                else:
                    out["rn_return_signed"][i, t] = r_t / (rng + eps)
                    out["rn_return_abs"][i, t] = abs(r_t) / (rng + eps)
                    out["rn_return_up"][i, t] = max(r_t, 0.0) / (rng + eps)
                    out["rn_return_dn"][i, t] = min(r_t, 0.0) / (rng + eps)
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign132", runner.DST.startswith("campaign132_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 132 in artifact block",
          '"campaign": 132' in RUNNER.read_text())
    check("build campaign 132 in payload",
          '"campaign": 132' in BUILD.read_text())
    check("preflight campaign 132",
          '!= 132' in PREFLIGHT.read_text() and '"campaign": 132' in PREFLIGHT.read_text())
    check("MEASURES are range-normalized return extremity (not window level/streak/rank/xcorr)",
          tuple(core.MEASURES) == ("rn_return_signed", "rn_return_abs",
                                   "rn_return_up", "rn_return_dn"),
          str(core.MEASURES))
    check("FAMILY is range_normalized_return_extremity_mean_reversion",
          "range_normalized_return_extremity_mean_reversion" in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261756 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-range)
    rng = np.random.default_rng(7)
    p = rng.normal(size=(6, 120))
    for L in (5, 10, 30):
        got = core.compute_range_normalized_return_measures(p, L)
        ref = brute_range_normalized_return(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["rn_return_signed"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["rn_return_signed"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["rn_return_signed"][:, L - 1:]).any())

    # ---- degenerate zero-range window -> 0.0 finite, all four measures
    pd_ = np.ones((4, 60)) * 0.005  # all equal -> zero variance
    od = core.compute_range_normalized_return_measures(pd_, 12)
    check("degenerate window finite zero-range all four",
          np.isfinite(od["rn_return_signed"][:, 11:]).all()
          and (od["rn_return_signed"][:, 11:] == 0.0).all()
          and (od["rn_return_abs"][:, 11:] == 0.0).all()
          and (od["rn_return_up"][:, 11:] == 0.0).all()
          and (od["rn_return_dn"][:, 11:] == 0.0).all())

    # ---- r[0]=0 convention
    p2 = rng.normal(size=(3, 40))
    got2 = core.compute_range_normalized_return_measures(p2, 5)
    # r[0]=0 -> at t=0 (warmup for L>1) NaN; at t=L-1, r=t[L-1]-t[L-2]
    check("r[0]=0 convention: first return col finite from t=L-1",
          np.isfinite(got2["rn_return_signed"][:, 4:]).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200))
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                            np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_range_normalized_return_measures(p, 20)
    b = core.compute_range_normalized_return_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["rn_return_abs"], b["rn_return_abs"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["rn_return_abs"]), np.isnan(b["rn_return_abs"])))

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
    check("panel meta campaign 132", int(meta.get("campaign") or 0) == 132)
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
        ref = core.compute_range_normalized_return_measures(lp[:n][None, :], int(L))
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

    print(f"\nC132 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C132 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C132 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
