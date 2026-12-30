#!/usr/bin/env python3
"""
C162 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window return dispersion measure correctness, placebo properties,
and runner config/distinctness.

C162 family: per asset i, bar t>=L-1, let p_i[t]=log(close_i[t]),
r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0); causal trailing window of returns
r[t-L+1..t]; four scale-free close-only close-price WINDOW RETURN DISPERSION
measures of SIGNED returns:

  1. close_window_ret_cv_L                      = std(r) / (mean(|r|)+eps),
                                                  0 if mean|r|==0 or n<2
  2. close_window_ret_range_over_absmean_L      = (max(r)-min(r)) / (mean(|r|)+eps),
                                                  0 if mean|r|==0 or n<2
  3. close_window_ret_range_over_std_L          = (max(r)-min(r)) / (std(r)+eps),
                                                  0 if std==0 or n<2
  4. close_window_ret_median_abs_over_mean_abs_L= median(|r|) / (mean(|r|)+eps),
                                                  0 if mean|r|==0 or n<2;
                                                  1.0 for a constant nonzero window

eps=1e-12; degenerate all-zero window -> 0.0 all four; NaN for t<L-1; finite for
t>=L-1; no interior/gap NaN. Price-only close-only from perp_close; no OHLC, no
volume, no beta/residual/session. real_data_only=true. placebo seed 20261785.

Writes no campaign artifacts. Validation only -- never a substitute for the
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

CORE = ROOT / "scripts" / "c162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c162.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c162_core", CORE)
runner = _load("c162_runner", RUNNER)
build = _load("c162_build", BUILD)
preflight = _load("c162_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_ret_dispersion(r: np.ndarray, L: int, eps: float = 1e-12) -> dict:
    """Brute-force reference: return dispersion measures per window."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            w = r[i, t - L + 1: t + 1]
            a = np.abs(w)
            ma = float(a.mean())
            if ma <= 0.0:
                for m in core.MEASURES:
                    out[m][i, t] = 0.0
                continue
            sd = float(np.sqrt(np.mean((w - w.mean()) ** 2)))
            rng = float(w.max() - w.min())
            med_a = float(np.median(a))
            out["close_window_ret_cv_L"][i, t] = sd / (ma + eps)
            out["close_window_ret_range_over_absmean_L"][i, t] = rng / (ma + eps)
            if sd > 0.0:
                out["close_window_ret_range_over_std_L"][i, t] = rng / (sd + eps)
            else:
                out["close_window_ret_range_over_std_L"][i, t] = 0.0
            out["close_window_ret_median_abs_over_mean_abs_L"][i, t] = med_a / (ma + eps)
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign161 ... dispersion",
          runner.DST.startswith("campaign162_")
          and "window_return_dispersion_rolling_zscore" in runner.DST, runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 162 in payload", '"campaign": 162' in BUILD.read_text())
    check("preflight campaign 162", '"campaign": 162' in PREFLIGHT.read_text())
    check("runner metrics campaign 162", '"campaign": 162' in RUNNER.read_text())
    check("MEASURES are return dispersion measures",
          tuple(core.MEASURES) == (
              "close_window_ret_cv_L",
              "close_window_ret_range_over_absmean_L",
              "close_window_ret_range_over_std_L",
              "close_window_ret_median_abs_over_mean_abs_L"),
          str(core.MEASURES))
    check("FAMILY is window_return_dispersion_rolling_zscore_mean_reversion",
          "window_return_dispersion_rolling_zscore_mean_reversion" in core.FAMILY)
    check("FAMILY is not C161 squared-return concentration",
          "window_squared_return_concentration" not in core.FAMILY
          and "close_window_sq_ret_herfindahl_L" not in core.FAMILY)
    check("FAMILY is not C160 trend-residual excursion-over-band",
          "window_trend_residual_over_range_extent_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C158 trend residual sign residency",
          "window_trend_residual_sign_residency_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C157 window extreme residency",
          "window_extreme_residency" not in core.FAMILY)
    check("FAMILY is not C150 window trend strength",
          "window_trend_strength" not in core.FAMILY)
    check("FAMILY is not C126 trend-detrended residual autocorrelation",
          "linear_trend_detrended" not in core.FAMILY)
    check("FAMILY is not C146 drawdown/drawup extent",
          "window_drawup_drawdown_extent" not in core.FAMILY)
    check("FAMILY is not C144 extreme timing",
          "window_extreme_timing" not in core.FAMILY)
    check("FAMILY is not C141/C143 epoch drift",
          "two_epoch_trend_shift" not in core.FAMILY
          and "multi_epoch_momentum_divergence" not in core.FAMILY)
    check("FAMILY is not C145 signed third-moment path concentration",
          "signed_third_moment_path_concentration" not in core.FAMILY)
    check("FAMILY is not C149 signed semimoment",
          "signed_semimoment" not in core.FAMILY)
    check("FAMILY is not C148 return-distribution tail",
          "window_return_distribution_tail" not in core.FAMILY)
    check("FAMILY is not C147 oscillation/crossing",
          "window_oscillation_crossing" not in core.FAMILY)
    check("FAMILY is not C142 return sign-magnitude asymmetry",
          "return_sign_magnitude_asymmetry" not in core.FAMILY)
    check("FAMILY is not C139 directional choppiness",
          "directional_choppiness" not in core.FAMILY)
    check("FAMILY is not C138 path efficiency",
          "path_efficiency" not in core.FAMILY)
    check("FAMILY is not C133 window distribution shape",
          "window_distribution_shape" not in core.FAMILY)
    check("FAMILY is not C132 range-normalized return",
          "range_normalized_return" not in core.FAMILY)
    check("FAMILY is not C131 window structure",
          "window_structure_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C130 return sign-streak",
          "return_sign_streak" not in core.FAMILY)
    check("FAMILY is not stale C162 sign-size leverage asymmetry",
          "window_return_sign_size_leverage_asymmetry" not in core.FAMILY
          and "close_window_sign_size_corr_L" not in core.FAMILY)
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0
          and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261785 and core.XS_EPS == 1e-12)
    check("N_TRIALS arithmetic == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    check("placebo seed differs from C161 (20261784)", core.PLACEBO_SEED == 20261785)

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(23)
    r = rng.normal(size=(6, 300)) * 0.01  # signed returns
    r[:, 0] = 0.0  # r[0]=0
    for L in (12, 24, 60, 240):
        got = core.compute_c162_ret_dispersion_measures(r, L)
        ref = brute_ret_dispersion(r, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-9,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_window_ret_cv_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_window_ret_cv_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_window_ret_cv_L"][:, L - 1:]).any())

    # ---- degenerate all-zero r -> 0.0 for all four
    r_deg = np.zeros((4, 40), dtype=np.float64)
    od = core.compute_c162_ret_dispersion_measures(r_deg, 20)
    check("degenerate zero cv=0 at t>=L-1",
          np.allclose(od["close_window_ret_cv_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero range/absmean=0 at t>=L-1",
          np.allclose(od["close_window_ret_range_over_absmean_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero range/std=0 at t>=L-1",
          np.allclose(od["close_window_ret_range_over_std_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero median_abs/mean_abs=0 at t>=L-1",
          np.allclose(od["close_window_ret_median_abs_over_mean_abs_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- constant nonzero r: cv=0, range/absmean=0, range/std=0, median/mean=1
    r_const = np.full((4, 40), 0.002, dtype=np.float64)
    oc = core.compute_c162_ret_dispersion_measures(r_const, 20)
    L = 20
    check("constant nonzero cv=0",
          np.allclose(oc["close_window_ret_cv_L"][:, 19:], 0.0, atol=1e-12))
    check("constant nonzero range/absmean=0",
          np.allclose(oc["close_window_ret_range_over_absmean_L"][:, 19:], 0.0, atol=1e-12))
    check("constant nonzero range/std=0",
          np.allclose(oc["close_window_ret_range_over_std_L"][:, 19:], 0.0, atol=1e-12))
    check("constant nonzero median_abs/mean_abs=1",
          np.allclose(oc["close_window_ret_median_abs_over_mean_abs_L"][:, 19:], 1.0, atol=1e-12))

    # ---- single spike r=[0,...,0,1]: spike enters window only at final bar t=39
    r_spike = np.zeros((4, 40), dtype=np.float64)
    r_spike[:, -1] = 1.0
    os_ = core.compute_c162_ret_dispersion_measures(r_spike, 20)
    ma = float(np.abs(r_spike[:, -20:]).mean())
    sd = float(np.std(r_spike[:, -20:]))
    spike_rng = 1.0
    med_a = 0.0
    check("spike cv=sd/ma at final bar",
          np.allclose(os_["close_window_ret_cv_L"][:, 39:], sd / ma, atol=1e-9))
    check("spike range/absmean=1/ma at final bar",
          np.allclose(os_["close_window_ret_range_over_absmean_L"][:, 39:], spike_rng / ma, atol=1e-9))
    check("spike range/std=1/sd at final bar",
          np.allclose(os_["close_window_ret_range_over_std_L"][:, 39:], spike_rng / sd, atol=1e-9))
    check("spike median_abs/mean_abs=0 at final bar",
          np.allclose(os_["close_window_ret_median_abs_over_mean_abs_L"][:, 39:], 0.0, atol=1e-12))

    # ---- measures nonnegative for noisy signed r
    r_noi = rng.normal(size=(4, 300)) * 0.02
    r_noi[:, 0] = 0.0
    on = core.compute_c162_ret_dispersion_measures(r_noi, 40)
    check("noisy: all measures >= 0",
          all((on[m][:, 39:] >= 0.0).all() for m in core.MEASURES))

    # ---- measures bounded where expected: cv>=0, range ratios >=0
    check("noisy: range/absmean >= 0",
          (on["close_window_ret_range_over_absmean_L"][:, 39:] >= 0.0).all())
    check("noisy: median_abs/mean_abs >= 0 and finite",
          ((on["close_window_ret_median_abs_over_mean_abs_L"][:, 39:] >= 0.0)
           & np.isfinite(on["close_window_ret_median_abs_over_mean_abs_L"][:, 39:])).all())

    # ---- placebo: iid permutation of finite log_price p preserves finite pattern,
    # ---- destroys serial structure; recompute first differences + measures
    p = np.cumsum(rng.normal(size=(5, 240)) * 0.001, axis=1) + 10.0  # log price
    p[0, :5] = np.nan
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    check("placebo preserves finite pattern of p",
          np.array_equal(np.isfinite(p), np.isfinite(pp)))
    check("placebo preserves per-asset p values (multiset)",
          all(np.array_equal(np.sort(p[i][np.isfinite(p[i])]),
                             np.sort(pp[i][np.isfinite(pp[i])]))
              for i in range(p.shape[0])))
    # first differences of permuted p differ from original
    lr = np.empty_like(p); lr[:, 0] = 0.0; lr[:, 1:] = p[:, 1:] - p[:, :-1]
    lr_p = np.empty_like(pp); lr_p[:, 0] = 0.0; lr_p[:, 1:] = pp[:, 1:] - pp[:, :-1]
    check("placebo destroys return serial structure",
          not np.allclose(lr, lr_p, equal_nan=True))
    a = core.compute_c162_ret_dispersion_measures(lr, 40)
    b = core.compute_c162_ret_dispersion_measures(lr_p, 40)
    check("placebo destroys measure values",
          not np.allclose(a["close_window_ret_cv_L"],
                          b["close_window_ret_cv_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_window_ret_cv_L"]),
                         np.isnan(b["close_window_ret_cv_L"])))

    # ---- rank_z / positions / D helpers
    z = core._cross_sectional_rank_z(rng.normal(size=(10, 300)))
    acz = np.full(300, 0.5)
    acz[100:] = 2.0  # fade gate
    pos = core._positions_from_z(z, acz, 4)
    check("positions dollar-neutral (mean ~0)", abs(float(np.nanmean(pos))) < 1e-9)
    check("positions flat when |ac_z|<1", np.all(pos[:, :100] == 0.0))
    check("positions active when ac_z>=1", np.any(np.abs(pos[:, 100:]) > 0))
    check("gate_strength formula",
          np.allclose(core._positions_from_z(z, np.full(300, 1.7), 1)[:, 1],
                      -0.7 * z[:, 0]))
    D = core._D_spread(z)
    check("D_spread finite and sign plausible", np.isfinite(D[10:]).all())
    Dv = np.arange(300, dtype=float)  # strictly varying -> every window has variance
    _, tz = core.trailing_z(Dv, 50)
    check("trailing_z finite after warmup", np.isfinite(tz[100:]).all())

    # ---- built panel: warmup + recompute on a prefix
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    check("panel meta exists", meta_p.exists())
    if not meta_p.exists():
        print(f"\nC162 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C162 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 162", int(meta.get("campaign") or 0) == 162)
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
    # lp is already log(close); first differences of lp are the log returns
    lr = np.empty_like(lp)
    lr[0] = 0.0
    lr[1:] = lp[1:] - lp[:-1]
    rmat = lr[None, :]  # (1, n)
    n = min(20000, lp.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_c162_ret_dispersion_measures(rmat[:, :n], int(L))
        with np.load(panel / f"{sym}.npz") as z:
            for m in core.MEASURES:
                arr = np.asarray(z[f"{m}_L{L}"], dtype=np.float64)[:n]
                check(f"{sym}:{m}_L{L} warmup NaN",
                      np.isnan(arr[:L - 1]).all())
                check(f"{sym}:{m}_L{L} finite after warmup",
                      np.isfinite(arr[L - 1:]).all())
                fin = np.isfinite(arr) & np.isfinite(ref[m][0])
                check(f"{sym}:{m}_L{L} matches recompute",
                      np.allclose(arr[fin], ref[m][0][fin], rtol=1e-5, atol=2e-5))

    print(f"\nC162 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C162 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C162 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
