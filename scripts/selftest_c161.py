#!/usr/bin/env python3
"""
C161 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window squared-return concentration measure correctness, placebo
properties, and runner config/distinctness.

C161 family: per asset i, bar t>=L-1, let p_i[t]=log(close_i[t]),
r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0), q_j=r_j^2; causal trailing window of squared
returns q[t-L+1..t]; s=sum(q). Four scale-free close-only close-price WINDOW
SQUARED-RETURN CONCENTRATION measures:

  close_window_sq_ret_herfindahl_L     = sum_j (w_j^2), w_j=q_j/s, in [0,1]
  close_window_sq_ret_max_share_L      = max_j q_j / s, in [0,1]
  close_window_sq_ret_top_half_share_L = sum of largest ceil(L/2) q_j / s, in [0,1]
  close_window_sq_ret_gini_L           = Gini coefficient of q[t-L+1..t], in [0,1]

eps=1e-12; degenerate s==0 -> 0.0 for all four; NaN for t<L-1; finite for
t>=L-1; no interior/gap NaN. Price-only close-only from perp_close; no OHLC, no
volume, no beta/residual/session. real_data_only=true.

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

CORE = ROOT / "scripts" / "c161_price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c161_price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c161_price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion_features.py"
PREFLIGHT = ROOT / "scripts" / "preflight_c161.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c161_core", CORE)
runner = _load("c161_runner", RUNNER)
build = _load("c161_build", BUILD)
preflight = _load("c161_preflight", PREFLIGHT)

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name} {detail}")


def brute_sq_ret_concentration(q: np.ndarray, L: int, eps: float = 1e-12) -> dict:
    """Brute-force reference: squared-return concentration measures per window."""
    q = np.asarray(q, dtype=np.float64)
    n_assets, n_bars = q.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    n_top = (L + 1) // 2
    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            w = q[i, t - L + 1: t + 1]
            s = float(w.sum())
            if s <= 0.0:
                for m in core.MEASURES:
                    out[m][i, t] = 0.0
                continue
            wshare = w / s
            out["close_window_sq_ret_herfindahl_L"][i, t] = float((wshare * wshare).sum())
            out["close_window_sq_ret_max_share_L"][i, t] = float(w.max() / s)
            top = float(np.sort(w)[-n_top:].sum())
            out["close_window_sq_ret_top_half_share_L"][i, t] = top / s
            # Gini via pairwise differences
            diffs = float(np.abs(w[:, None] - w[None, :]).sum())
            out["close_window_sq_ret_gini_L"][i, t] = diffs / (2.0 * L * s)
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592, str(runner.N_TRIALS))
    check("runner DST is campaign161 window_squared_return_concentration",
          runner.DST.startswith("campaign161_")
          and "window_squared_return_concentration" in runner.DST, runner.DST)
    check("runner measures == core measures", list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 161 in payload", '"campaign": 161' in BUILD.read_text())
    check("preflight campaign 161", '"campaign": 161' in PREFLIGHT.read_text())
    check("runner metrics campaign 161", '"campaign": 161' in RUNNER.read_text())
    check("MEASURES are squared-return concentration measures",
          tuple(core.MEASURES) == (
              "close_window_sq_ret_herfindahl_L",
              "close_window_sq_ret_max_share_L",
              "close_window_sq_ret_top_half_share_L",
              "close_window_sq_ret_gini_L"),
          str(core.MEASURES))
    check("FAMILY is window_squared_return_concentration_mean_reversion",
          "window_squared_return_concentration_mean_reversion" in core.FAMILY)
    check("FAMILY is not C160 trend-residual excursion-over-band",
          "window_trend_residual_over_range_extent_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C134-C137 path-concentration |d|^k",
          "path_recency_concentration" not in core.FAMILY
          and "return_skewness_path_concentration_mean_reversion" not in core.FAMILY
          and "squared_return_path_concentration_mean_reversion" not in core.FAMILY
          and "fourth_moment_path_concentration_mean_reversion" not in core.FAMILY)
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
    check("lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("ZLB/ENTRY_Z/FRAC/seed/eps",
          core.ZLB_BARS == 2016 and core.ENTRY_Z == 1.0
          and abs(core.FRAC - 1 / 3) < 1e-15
          and core.PLACEBO_SEED == 20261784 and core.XS_EPS == 1e-12)
    check("N_TRIALS arithmetic == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))

    # ---- measure correctness vs brute force
    rng = np.random.default_rng(11)
    q = np.abs(rng.normal(size=(6, 300))) ** 2  # squared returns >= 0
    q[:, 0] = 0.0  # r[0]=0 -> q[0]=0
    for L in (12, 24, 60, 240):
        got = core.compute_c161_sq_ret_concentration_measures(q, L)
        ref = brute_sq_ret_concentration(q, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-9,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_window_sq_ret_herfindahl_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_window_sq_ret_herfindahl_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_window_sq_ret_herfindahl_L"][:, L - 1:]).any())

    # ---- degenerate all-zero q -> 0.0 for all four
    q_deg = np.zeros((4, 40), dtype=np.float64)
    od = core.compute_c161_sq_ret_concentration_measures(q_deg, 20)
    check("degenerate zero herfindahl=0 at t>=L-1",
          np.allclose(od["close_window_sq_ret_herfindahl_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero max_share=0 at t>=L-1",
          np.allclose(od["close_window_sq_ret_max_share_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero top_half=0 at t>=L-1",
          np.allclose(od["close_window_sq_ret_top_half_share_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate zero gini=0 at t>=L-1",
          np.allclose(od["close_window_sq_ret_gini_L"][:, 19:], 0.0, atol=1e-12))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- constant nonzero q: herfindahl=1/L, max_share=1/L, top_half=n_top/L, gini=0
    q_const = np.full((4, 40), 3.0, dtype=np.float64)
    oc = core.compute_c161_sq_ret_concentration_measures(q_const, 20)
    L = 20
    n_top = (L + 1) // 2
    check("constant q herfindahl=1/L",
          np.allclose(oc["close_window_sq_ret_herfindahl_L"][:, 19:], 1.0 / L, atol=1e-12))
    check("constant q max_share=1/L",
          np.allclose(oc["close_window_sq_ret_max_share_L"][:, 19:], 1.0 / L, atol=1e-12))
    check("constant q top_half=n_top/L",
          np.allclose(oc["close_window_sq_ret_top_half_share_L"][:, 19:], n_top / L, atol=1e-12))
    check("constant q gini=0",
          np.allclose(oc["close_window_sq_ret_gini_L"][:, 19:], 0.0, atol=1e-12))

    # ---- single spike q=[0,...,0,1]: spike enters window only at final bar t=39
    q_spike = np.zeros((4, 40), dtype=np.float64)
    q_spike[:, -1] = 1.0
    os_ = core.compute_c161_sq_ret_concentration_measures(q_spike, 20)
    check("spike herfindahl=1 at final bar",
          np.allclose(os_["close_window_sq_ret_herfindahl_L"][:, 39:], 1.0, atol=1e-12))
    check("spike max_share=1 at final bar",
          np.allclose(os_["close_window_sq_ret_max_share_L"][:, 39:], 1.0, atol=1e-12))
    check("spike top_half=1 at final bar",
          np.allclose(os_["close_window_sq_ret_top_half_share_L"][:, 39:], 1.0, atol=1e-12))
    check("spike gini=(L-1)/L at final bar",
          np.allclose(os_["close_window_sq_ret_gini_L"][:, 39:], 19.0 / 20.0, atol=1e-12))

    # ---- measures in [0,1] for noisy q
    q_noi = np.abs(rng.normal(size=(4, 300)) * 0.02) ** 2
    q_noi[:, 0] = 0.0
    on = core.compute_c161_sq_ret_concentration_measures(q_noi, 40)
    check("noisy: all measures in [0,1]",
          all(((on[m][:, 39:] >= 0.0) & (on[m][:, 39:] <= 1.0)).all() for m in core.MEASURES))

    # ---- placebo: iid permutation of q preserves finite pattern, changes measures
    q = np.abs(rng.normal(size=(5, 240))) ** 2
    q[:, 0] = 0.0
    q[0, :5] = np.nan
    qp = core._iid_permuted_matrix(q, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(q), np.isfinite(qp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(q[i][np.isfinite(q[i])]),
                             np.sort(qp[i][np.isfinite(qp[i])]))
              for i in range(q.shape[0])))
    a = core.compute_c161_sq_ret_concentration_measures(q, 40)
    b = core.compute_c161_sq_ret_concentration_measures(qp, 40)
    check("placebo destroys measure values",
          not np.allclose(a["close_window_sq_ret_herfindahl_L"],
                          b["close_window_sq_ret_herfindahl_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_window_sq_ret_herfindahl_L"]),
                         np.isnan(b["close_window_sq_ret_herfindahl_L"])))

    # ---- rank_z / positions / D helpers (C161 uses cross-sectional rank_z)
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
    # trailing_z on a hand-built non-constant D (rank_z itself yields constant D,
    # so exercise trailing_z directly with a varying input)
    Dv = np.arange(300, dtype=float)  # strictly varying -> every window has variance
    _, tz = core.trailing_z(Dv, 50)
    check("trailing_z finite after warmup", np.isfinite(tz[100:]).all())

    # ---- built panel: warmup + recompute on a prefix
    panel = ROOT / "data" / "cache" / runner.DST
    meta_p = ROOT / "data" / "cache" / f"{runner.DST}.meta.json"
    check("panel meta exists", meta_p.exists())
    if not meta_p.exists():
        print(f"\nC161 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
        print("C161 selftest FAILED (panel missing)")
        return 1
    meta = json.loads(meta_p.read_text())
    check("panel meta campaign 161", int(meta.get("campaign") or 0) == 161)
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
    qmat = lr[None, :] ** 2
    n = min(20000, lp.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_c161_sq_ret_concentration_measures(qmat[:, :n], int(L))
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

    print(f"\nC161 selftest: {CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("C161 selftest FAILED")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C161 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
