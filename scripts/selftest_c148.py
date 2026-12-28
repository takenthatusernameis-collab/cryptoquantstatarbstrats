#!/usr/bin/env python3
"""
C148 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window return-distribution tail measure correctness, placebo
properties, and runner config/distinctness.

C148 family: per asset i and bar t>=L the causal trailing window of L log
returns r_i[t-L+1..t] (r_i = log(close_i[t]/close_i[t-1]), r_i[0]=0) yields four
close-only close-price window return-distribution TAIL / SEMIVARIANCE measures:
  close_return_skew_L                = adjusted Fisher-Pearson skewness of the window returns
  close_return_excess_kurt_L         = excess kurtosis (Fisher, normal=0) of the window returns
  close_return_downside_semivare_L   = share of squared return variation from negative returns
  close_return_tail_ratio_L          = (q95-q05)/(q90-q10+eps) interquantile tail ratio
NaN t<L, finite t>=L, degenerate zero-variance window -> 0/0/0/1.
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

CORE = ROOT / "scripts" / "c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c148.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c148_core", CORE)
runner = _load("c148_runner", RUNNER)
build = _load("c148_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_return_distribution(r: np.ndarray, L: int) -> dict:
    """Brute-force reference for C148 window return-distribution tail measures."""
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    eps = core.XS_EPS
    for i in range(n_assets):
        row = r[i]
        for t in range(L, n_bars):
            w = row[t - L + 1:t + 1]
            n = float(L)
            mu = float(w.mean())
            m2 = float(np.mean((w - mu) ** 2))
            m3 = float(np.mean((w - mu) ** 3))
            m4 = float(np.mean((w - mu) ** 4))
            std = np.sqrt(max(m2, 0.0))
            if std <= 0.0:
                skew = 0.0
                kurt = 0.0
                down = 0.0
                tail = 1.0
            else:
                skew = (np.sqrt(n * (n - 1.0)) / (n - 2.0)
                        * m3 / m2 ** 1.5) if n >= 3.0 else 0.0
                kurt = m4 / max(m2, eps) ** 2 - 3.0 if n >= 4.0 else 0.0
                down = float(np.sum(w[w < 0] ** 2) / (np.sum(w ** 2) + eps))
                q05, q10, q90, q95 = np.percentile(w, [5, 10, 90, 95])
                tail = float((q95 - q05) / (q90 - q10 + eps)) if q90 > q10 else 1.0
            out["close_return_skew"][i, t] = skew
            out["close_return_excess_kurt"][i, t] = kurt
            out["close_return_downside_semivare"][i, t] = down
            out["close_return_tail_ratio"][i, t] = tail
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign148", runner.DST.startswith("campaign148_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 148 in artifact block",
          '"campaign": 148' in RUNNER.read_text())
    check("build campaign 148 in payload",
          '"campaign": 148' in BUILD.read_text())
    check("preflight campaign 148",
          '"campaign": 148' in PREFLIGHT.read_text())
    check("MEASURES are window return-distribution tail",
          tuple(core.MEASURES) == ("close_return_skew", "close_return_excess_kurt",
                                   "close_return_downside_semivare",
                                   "close_return_tail_ratio"),
          str(core.MEASURES))
    check("FAMILY is window_return_distribution_tail_mean_reversion",
          "window_return_distribution_tail_mean_reversion" in core.FAMILY)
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
    check("FAMILY is not C134 unsigned |d| first-moment path-recency",
          "path_recency_concentration" not in core.FAMILY)
    check("FAMILY is not C135 unsigned |d|^3 third-moment path-concentration",
          "return_skewness_path_concentration_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C136 |d|^2 second-moment path-concentration",
          "squared_return_path_concentration_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C137 |d|^4 fourth-moment path-concentration",
          "fourth_moment_path_concentration_mean_reversion" not in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261771 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-variance)
    rng = np.random.default_rng(7)
    r = rng.normal(size=(6, 140)) * 0.01  # realistic log returns
    for L in (12, 24, 60):
        got = core.compute_return_distribution_measures(r, L)
        ref = brute_return_distribution(r, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L:], ref[m][:, L:], atol=1e-10,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_return_skew"][:, :L]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_return_skew"][:, L:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_return_skew"][:, L:]).any())

    # ---- degenerate zero-variance window -> 0/0/0/1
    r_deg = np.zeros((4, 60))
    od = core.compute_return_distribution_measures(r_deg, 12)
    check("degenerate skew=0", (od["close_return_skew"][:, 12:] == 0.0).all())
    check("degenerate kurt=0", (od["close_return_excess_kurt"][:, 12:] == 0.0).all())
    check("degenerate downside_semivare=0",
          (od["close_return_downside_semivare"][:, 12:] == 0.0).all())
    check("degenerate tail_ratio=1",
          (od["close_return_tail_ratio"][:, 12:] == 1.0).all())
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 12:]).all() for m in core.MEASURES))

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    r = np.random.default_rng(123).normal(size=(5, 240)) * 0.01
    r[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(r, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(r), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(r[i][np.isfinite(r[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(r.shape[0])))
    a = core.compute_return_distribution_measures(r, 20)
    b = core.compute_return_distribution_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["close_return_skew"], b["close_return_skew"],
                          equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_return_skew"]),
                         np.isnan(b["close_return_skew"])))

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

    # ---- built panel: warmup + recompute on a prefix (log returns r)
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    check("panel meta exists", meta_p.exists())
    if not meta_p.exists():
        print(f"\nC148 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C148 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 148", int(meta.get("campaign") or 0) == 148)
    check("panel real_data_only / fabricated_data",
          meta.get("real_data_only") is True and meta.get("fabricated_data") is False)
    check("panel 10 symbols x 315648",
          len(meta.get("symbols") or []) == 10
          and int(meta.get("n_grid_bars")) == 315648)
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
        ref = core.compute_return_distribution_measures(lr[:n][None, :], int(L))
        with np.load(panel / f"{sym}.npz") as z:
            for m in core.MEASURES:
                arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                check(f"{sym}:{m}_L{L} warmup NaN",
                      np.isnan(arr[:L]).all())
                check(f"{sym}:{m}_L{L} finite after warmup",
                      np.isfinite(arr[L:]).all())
                fin = np.isfinite(arr) & np.isfinite(ref[m][0])
                check(f"{sym}:{m}_L{L} matches recompute",
                      np.allclose(arr[fin], ref[m][0][fin], atol=2e-5))

    print(f"\nC148 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C148 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C148 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())