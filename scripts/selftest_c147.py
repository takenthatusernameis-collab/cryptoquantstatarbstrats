#!/usr/bin/env python3
"""
C147 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window oscillation/crossing measure correctness, placebo
properties, and runner config/distinctness.

C147 family: per asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of
log close prices p_i=log(close_i) yields four close-price window oscillation /
MEAN-CROSSING / CENTRAL-TENDENCY DEVATION measures:
  close_mean_cross_rate_L        = fraction of adjacent bars straddling window mean
  close_bars_since_mean_cross_L  = bars since last mean-cross / L (1.0 if never)
  close_z_from_window_mean_L     = (p[t]-m_L[t]) / (s_L[t]+eps), standardized signed deviation from window mean
  close_oscillation_intensity_L  = share of |d| variation at mean-crossing bars
NaN t<L-1, finite t>=L-1, degenerate zero-variance window -> 0/1/0/0.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CORE = ROOT / "scripts" / "c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c147.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c147_core", CORE)
runner = _load("c147_runner", RUNNER)
build = _load("c147_build", BUILD)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_window_oscillation(p: np.ndarray, L: int) -> dict:
    """Brute-force reference for C147 window oscillation/crossing measures."""
    n_assets, n_bars = p.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    eps = core.XS_EPS
    for i in range(n_assets):
        row = p[i]
        for t in range(L - 1, n_bars):
            w = row[t - L + 1:t + 1]
            m = float(w.mean())
            s = float(w.std())
            demeaned = w - m
            sgn = np.sign(demeaned)
            # mean cross rate
            sign_change = (sgn[:-1] != sgn[1:])
            cross_count = int(sign_change.sum())
            cross_rate = cross_count / float(max(L - 2, 1))
            # bars since last mean cross
            pair_idx = np.arange(L - 1)
            cross_positions = np.where(sign_change, pair_idx + 1, -1)
            last_k_plus_1 = cross_positions.max()
            if last_k_plus_1 >= 0:
                last_cross_bar = t - L + 1 + last_k_plus_1
                bars_since = (t - last_cross_bar) / float(L)
            else:
                bars_since = 1.0
            # z from window mean
            if s <= 0.0:
                z_from_mean = 0.0
            else:
                z_from_mean = float((row[t] - m) / (s + eps))
            # oscillation intensity
            d = np.empty(L)
            d[0] = row[t - L + 1] - row[t - L] if t - L >= 0 else 0.0
            d[1:] = row[t - L + 2:t + 1] - row[t - L + 1:t]
            abs_d = np.abs(d)
            # sign_change corresponds to bars j in [t-L+2, t] where p[j] crosses mean
            # d[k] for k=1..L-1 corresponds to bar t-L+1+k
            cross_d = (abs_d[1:] * sign_change).sum()
            total_abs_d = abs_d[1:].sum()
            osc = cross_d / (total_abs_d + eps) if total_abs_d > 0 else 0.0
            # degenerate zero-variance
            if s <= 0.0:
                cross_rate = 0.0
                bars_since = 1.0
                z_from_mean = 0.0
                osc = 0.0
            out["close_mean_cross_rate"][i, t] = cross_rate
            out["close_bars_since_mean_cross"][i, t] = bars_since
            out["close_z_from_window_mean"][i, t] = z_from_mean
            out["close_oscillation_intensity"][i, t] = osc
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign147", runner.DST.startswith("campaign147_"), runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24",
          len(runner._FEATURE_KEYS) == 24, str(len(runner._FEATURE_KEYS)))
    check("runner campaign 147 in artifact block",
          '"campaign": 147' in RUNNER.read_text())
    check("build campaign 147 in payload",
          '"campaign": 147' in BUILD.read_text())
    check("preflight campaign 147",
          '"campaign": 147' in PREFLIGHT.read_text())
    check("MEASURES are window oscillation/crossing",
          tuple(core.MEASURES) == ("close_mean_cross_rate", "close_bars_since_mean_cross",
                                   "close_z_from_window_mean", "close_oscillation_intensity"),
          str(core.MEASURES))
    check("FAMILY is window_oscillation_crossing_mean_reversion",
          "window_oscillation_crossing_mean_reversion" in core.FAMILY)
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
          and core.PLACEBO_SEED == 20261770 and core.XS_EPS == 1e-12)

    # ---- measure correctness vs brute force (including degenerate zero-variance)
    rng = np.random.default_rng(7)
    p = rng.normal(size=(6, 120)) + 5.0  # positive log closes
    for L in (12, 24, 60):
        got = core.compute_window_oscillation_measures(p, L)
        ref = brute_window_oscillation(p, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-12,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_mean_cross_rate"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_mean_cross_rate"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_mean_cross_rate"][:, L - 1:]).any())

    # ---- degenerate zero-variance window -> 0/1/0/0
    p_deg = np.ones((4, 60)) * 0.005  # all equal -> zero variance
    od = core.compute_window_oscillation_measures(p_deg, 12)
    check("degenerate cross_rate=0",
          (od["close_mean_cross_rate"][:, 11:] == 0.0).all())
    check("degenerate bars_since=1.0",
          (od["close_bars_since_mean_cross"][:, 11:] == 1.0).all())
    check("degenerate z_from_mean=0",
          (od["close_z_from_window_mean"][:, 11:] == 0.0).all())
    check("degenerate osc_intensity=0",
          (od["close_oscillation_intensity"][:, 11:] == 0.0).all())
    check("degenerate all finite",
          np.isfinite(od["close_mean_cross_rate"][:, 11:]).all()
          and np.isfinite(od["close_bars_since_mean_cross"][:, 11:]).all()
          and np.isfinite(od["close_z_from_window_mean"][:, 11:]).all()
          and np.isfinite(od["close_oscillation_intensity"][:, 11:]).all())

    # ---- placebo: iid permutation preserves multiset/finite pattern, changes measures
    p = np.random.default_rng(123).normal(size=(5, 200)) + 5.0
    p[0, :5] = np.nan  # interior NaN pattern preservation test
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])])) for i in range(p.shape[0])))
    a = core.compute_window_oscillation_measures(p, 20)
    b = core.compute_window_oscillation_measures(pp, 20)
    check("placebo destroys measure values",
          not np.allclose(a["close_mean_cross_rate"], b["close_mean_cross_rate"],
                          equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_mean_cross_rate"]),
                         np.isnan(b["close_mean_cross_rate"])))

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
    check("panel meta campaign 147", int(meta.get("campaign") or 0) == 147)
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
        ref = core.compute_window_oscillation_measures(p_log[:n][None, :], int(L))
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

    print(f"\nC147 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C147 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C147 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
