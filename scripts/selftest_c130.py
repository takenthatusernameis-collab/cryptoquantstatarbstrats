#!/usr/bin/env python3
"""
C130 selftest: pre-registered grid arithmetic, causal price-only close-only
return sign-streak measure correctness, placebo properties, and runner
config/distinctness.

C130 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log returns r_i=log(close_i[t]/close_i[t-1]) (r_i[0]=0); signs s_j=sign(r_j),
zeros break a run; streak_cur=signed run length ending at t, streak_max=max run
length, streak_mean=mean run length, streak_nrun=number of sign-runs; degenerate
zero-variance window -> 0.0.  Price-only close-only from perp_close; no OHLC,
no volume, no beta/residual/session.  real_data_only=true.

Writes no campaign artifacts.  Validation only -- never a substitute for the
full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CORE = ROOT / "scripts" / "c130_price_only_close_only_cross_sectional_close_price_return_sign_streak_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c130_price_only_close_only_cross_sectional_close_price_return_sign_streak_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c130_price_only_close_only_cross_sectional_close_price_return_sign_streak_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c130.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c130_core", CORE)
runner = _load("c130_runner", RUNNER)
build = _load("c130_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_streak(r: np.ndarray, L: int) -> dict:
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        s = np.sign(r[i])
        run_start = np.full(n_bars, -1)
        run_end = np.full(n_bars, -1)
        cur_start = -1
        cur_sign = 0
        for j in range(n_bars):
            sj = s[j]
            if sj != 0:
                if cur_sign != sj:
                    cur_start = j
                    cur_sign = sj
                run_start[j] = cur_start
            else:
                cur_sign = 0
                cur_start = -1
        cur_end = -1
        cur_sign = 0
        for j in range(n_bars - 1, -1, -1):
            sj = s[j]
            if sj != 0:
                if cur_sign != sj:
                    cur_end = j
                    cur_sign = sj
                run_end[j] = cur_end
            else:
                cur_sign = 0
                cur_end = -1
        for t in range(L - 1, n_bars):
            a = t - L + 1
            window_s = s[a:t + 1]
            window_r = r[i, a:t + 1]
            # degenerate zero-variance
            if np.max(window_r) == np.min(window_r):
                for m in core.MEASURES:
                    out[m][i, t] = 0.0
                continue
            # streak_cur
            if s[t] == 0:
                sc = 0.0
            elif run_start[t] <= a:
                sc = float(L) * float(s[t])
            else:
                sc = float(t - run_start[t] + 1) * float(s[t])
            out["streak_cur"][i, t] = sc
            # runs within window
            runs = []
            j = a
            while j <= t:
                if window_s[j - a] != 0:
                    rs = run_start[j]
                    re_ = run_end[j]
                    rs = max(rs, a)
                    re_ = min(re_, t)
                    runs.append(re_ - rs + 1)
                    j = re_ + 1
                else:
                    j += 1
            if runs:
                out["streak_max"][i, t] = float(max(runs))
                out["streak_mean"][i, t] = float(sum(runs) / len(runs))
                out["streak_nrun"][i, t] = float(len(runs))
            else:
                out["streak_max"][i, t] = 0.0
                out["streak_mean"][i, t] = 0.0
                out["streak_nrun"][i, t] = 0.0
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign130", runner.DST.startswith("campaign130_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 130 in artifact block",
          '"campaign": 130' in RUNNER.read_text())
    check("build campaign 130 in payload",
          '"campaign": 130' in BUILD.read_text())
    check("preflight campaign 130",
          '!= 130' in PREFLIGHT.read_text() and '"campaign": 130' in PREFLIGHT.read_text())
    check("MEASURES are sign-streak (not rnk autocorr / xcorr)",
          tuple(core.MEASURES) == ("streak_cur", "streak_max", "streak_mean", "streak_nrun"),
          str(core.MEASURES))
    check("FAMILY is return_sign_streak_mean_reversion", "return_sign_streak_mean_reversion" in core.FAMILY)
    check("FAMILY is not C128 return-rank family", "return_rank_autocorrelation" not in core.FAMILY)
    check("FAMILY is not C129 cross-asset family", "cross_asset_correlation_regime" not in core.FAMILY)
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0 and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261753 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(7)
    r = rng.normal(size=(6, 120))
    for L in (5, 10, 30):
        got = core.compute_streak_measures(r, L)
        ref = brute_streak(r, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12))
        check(f"warmup NaN L={L}", np.isnan(got["streak_cur"][:, :L - 1]).all())
        check(f"finite after warmup L={L}", np.isfinite(got["streak_cur"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["streak_cur"][:, L - 1:]).any())

    # ---- degenerate / zero-variance window -> 0.0 finite
    rd = np.ones((4, 60)) * 0.005  # all equal -> zero variance
    od = core.compute_streak_measures(rd, 12)
    check("degenerate window finite zero",
          np.isfinite(od["streak_cur"][:, 11:]).all()
          and (od["streak_cur"][:, 11:] == 0.0).all()
          and (od["streak_max"][:, 11:] == 0.0).all()
          and (od["streak_mean"][:, 11:] == 0.0).all()
          and (od["streak_nrun"][:, 11:] == 0.0).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200))
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                            np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_streak_measures(p, 20)
    b = core.compute_streak_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["streak_cur"], b["streak_cur"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["streak_cur"]), np.isnan(b["streak_cur"])))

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
    import json
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 130", int(meta.get("campaign") or 0) == 130)
    check("panel real_data_only / fabricated_data",
          meta.get("real_data_only") is True and meta.get("fabricated_data") is False)
    check("panel 10 symbols x 315648",
          len(meta.get("symbols") or []) == 10 and int(meta.get("n_grid_bars")) == 315648)
    sym = "BTCUSDT"
    with np.load(panel / f"{sym}.npz") as z:
        lr = np.asarray(z["log_return"], dtype=np.float64)
        keys = set(z.files)
    check("shard has base+24 feature keys",
          keys == set(runner._SHARD_BASE) | set(runner._FEATURE_KEYS))
    n = min(20000, lr.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_streak_measures(lr[:n][None, :], int(L))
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

    print(f"\nC130 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C130 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C130 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
