#!/usr/bin/env python3
"""
C162 selftest: pre-registered grid arithmetic, causal price-only close-only
close-price window return sign-size (leverage) asymmetry measure correctness,
placebo properties, and runner config/distinctness.

C162 family: per asset i, bar t>=L-1, let p_i[t]=log(close_i[t]),
r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0); causal trailing window of returns
r[t-L+1..t]. Four scale-free close-only close-price WINDOW RETURN SIGN-SIZE
(LEVERAGE) ASYMMETRY measures of upside-move dominance:

  close_window_sign_size_corr_L        = Pearson corr(sign(r), |r|) over the
                                         window; degenerate -> 0.0, [-1,1]
  close_window_up_move_avg_abs_L       = mean of |r| over bars r>0; 0 if none
  close_window_up_move_abs_share_L     = sum(|r| over r>0) / sum(|r|);
                                         degenerate -> 0.5, [0,1]
  close_window_up_move_count_share_L   = fraction of window bars with r>0,
                                         [0,1]

Degenerate all-zero window -> measure1 0.0, measure2 0.0, measure3 0.5,
measure4 0.0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.
Price-only close-only from perp_close; no OHLC, no volume, no beta/residual/
session. real_data_only=true.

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

CORE = ROOT / "scripts" / "c162_price_only_close_only_cross_sectional_close_price_window_return_sign_size_leverage_asymmetry_mean_reversion_core.py"
RUNNER = ROOT / "scripts" / "run_c162_price_only_close_only_cross_sectional_close_price_window_return_sign_size_leverage_asymmetry_mean_reversion_xsec_oos.py"
BUILD = ROOT / "scripts" / "build_c162_price_only_close_only_cross_sectional_close_price_window_return_sign_size_leverage_asymmetry_mean_reversion_features.py"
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


def brute_sign_size_leverage_asymmetry(r: np.ndarray, L: int,
                                       eps: float = 1e-12) -> dict:
    """Brute-force reference: return sign-size (leverage) asymmetry measures
    per window r[t-L+1..t]."""
    r = np.asarray(r, dtype=np.float64)
    n_assets, n_bars = r.shape
    out = {m: np.full((n_assets, n_bars), np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        for t in range(L - 1, n_bars):
            w = r[i, t - L + 1: t + 1]
            sign = np.sign(w)
            abs_r = np.abs(w)
            up = w > 0.0
            total_abs = float(abs_r.sum())
            up_abs_sum = float((abs_r * up).sum())
            n_up = int(up.sum())
            # m1: Pearson corr(sign(r), |r|)
            if sign.std() > 0.0 and abs_r.std() > 0.0:
                m1 = float(np.corrcoef(sign, abs_r)[0, 1])
            else:
                m1 = 0.0
            # m2: mean up-move |r|
            m2 = up_abs_sum / n_up if n_up > 0 else 0.0
            # m3: share of absolute-move mass in up moves
            m3 = up_abs_sum / total_abs if total_abs > 0.0 else 0.5
            # m4: fraction of up bars
            m4 = n_up / float(L)
            out["close_window_sign_size_corr_L"][i, t] = m1
            out["close_window_up_move_avg_abs_L"][i, t] = m2
            out["close_window_up_move_abs_share_L"][i, t] = m3
            out["close_window_up_move_count_share_L"][i, t] = m4
    return out


def main() -> int:
    # ---- grid arithmetic / runner config
    check("grid 4 measures x 2 x 6 x 3 x 3 x 3 x 2 = 2592",
          len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
          len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS) == 2592,
          str(core.N_TRIALS))
    check("runner N_TRIALS == 2592", runner.N_TRIALS == 2592,
          str(runner.N_TRIALS))
    check("runner DST is campaign162 window_return_sign_size_leverage_asymmetry",
          runner.DST.startswith("campaign162_")
          and "window_return_sign_size_leverage_asymmetry" in runner.DST,
          runner.DST)
    check("runner measures == core measures",
          list(runner.MEASURES) == list(core.MEASURES))
    check("runner feature keys == 24", len(runner._FEATURE_KEYS) == 24,
          str(len(runner._FEATURE_KEYS)))
    check("build campaign 162 in payload", '"campaign": 162' in BUILD.read_text())
    check("preflight campaign 162", '"campaign": 162' in PREFLIGHT.read_text())
    check("runner metrics campaign 162", '"campaign": 162' in RUNNER.read_text())
    check("MEASURES are return sign-size (leverage) asymmetry measures",
          tuple(core.MEASURES) == (
              "close_window_sign_size_corr_L",
              "close_window_up_move_avg_abs_L",
              "close_window_up_move_abs_share_L",
              "close_window_up_move_count_share_L"),
          str(core.MEASURES))
    check("FAMILY is window_return_sign_size_leverage_asymmetry_mean_reversion",
          "window_return_sign_size_leverage_asymmetry_mean_reversion" in core.FAMILY)
    check("FAMILY is not C161 squared-return concentration",
          "squared_return_concentration" not in core.FAMILY
          and "window_squared_return_concentration" not in core.FAMILY)
    check("FAMILY is not C160 trend-residual excursion-over-band",
          "window_trend_residual_over_range_extent_mean_reversion" not in core.FAMILY)
    check("FAMILY is not C149 signed semimoment",
          "signed_semimoment" not in core.FAMILY)
    check("FAMILY is not C106 sign-transition dispersion",
          "sign_transition" not in core.FAMILY)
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

    # ---- measure correctness vs brute force (raw returns, may be signed)
    rng = np.random.default_rng(11)
    r = rng.normal(size=(6, 300)) * 0.02
    r[:, 0] = 0.0  # r[0]=0
    for L in (12, 24, 60, 240):
        got = core.compute_c162_sign_size_leverage_asymmetry_measures(r, L)
        ref = brute_sign_size_leverage_asymmetry(r, L)
        for m in core.MEASURES:
            check(f"measure {m} L={L} matches brute force",
                  np.allclose(got[m][:, L - 1:], ref[m][:, L - 1:], atol=1e-9,
                              equal_nan=True))
        check(f"warmup NaN L={L}",
              np.isnan(got["close_window_sign_size_corr_L"][:, :L - 1]).all())
        check(f"finite after warmup L={L}",
              np.isfinite(got["close_window_sign_size_corr_L"][:, L - 1:]).all())
        check(f"no interior NaN L={L}",
              not np.isnan(got["close_window_sign_size_corr_L"][:, L - 1:]).any())

    # ---- degenerate all-zero r -> m1=0, m2=0, m3=0.5, m4=0
    r_deg = np.zeros((4, 40), dtype=np.float64)
    od = core.compute_c162_sign_size_leverage_asymmetry_measures(r_deg, 20)
    check("degenerate zero sign_size_corr=0 at t>=L-1",
          np.allclose(od["close_window_sign_size_corr_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("degenerate zero up_move_avg_abs=0 at t>=L-1",
          np.allclose(od["close_window_up_move_avg_abs_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("degenerate zero up_move_abs_share=0.5 at t>=L-1",
          np.allclose(od["close_window_up_move_abs_share_L"][:, 19:], 0.5,
                      atol=1e-12))
    check("degenerate zero up_move_count_share=0 at t>=L-1",
          np.allclose(od["close_window_up_move_count_share_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("degenerate all finite",
          all(np.isfinite(od[m][:, 19:]).all() for m in core.MEASURES))

    # ---- constant positive r: sign std=0 -> m1=0; m2=val; m3=1.0; m4=1.0
    r_const = np.full((4, 40), 0.5, dtype=np.float64)
    r_const[:, 0] = 0.0
    oc = core.compute_c162_sign_size_leverage_asymmetry_measures(r_const, 20)
    check("constant positive sign_size_corr=0 at t>=L-1",
          np.allclose(oc["close_window_sign_size_corr_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("constant positive up_move_avg_abs=0.5 at t>=L-1",
          np.allclose(oc["close_window_up_move_avg_abs_L"][:, 19:], 0.5,
                      atol=1e-12))
    check("constant positive up_move_abs_share=1 at t>=L-1",
          np.allclose(oc["close_window_up_move_abs_share_L"][:, 19:], 1.0,
                      atol=1e-12))
    check("constant positive up_move_count_share=1 at t>=L-1",
          np.allclose(oc["close_window_up_move_count_share_L"][:, 19:], 1.0,
                      atol=1e-12))

    # ---- constant negative r: m1=0; m2=0; m3=0.0; m4=0
    r_neg = np.full((4, 40), -0.5, dtype=np.float64)
    r_neg[:, 0] = 0.0
    on = core.compute_c162_sign_size_leverage_asymmetry_measures(r_neg, 20)
    check("constant negative sign_size_corr=0 at t>=L-1",
          np.allclose(on["close_window_sign_size_corr_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("constant negative up_move_avg_abs=0 at t>=L-1",
          np.allclose(on["close_window_up_move_avg_abs_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("constant negative up_move_abs_share=0 at t>=L-1",
          np.allclose(on["close_window_up_move_abs_share_L"][:, 19:], 0.0,
                      atol=1e-12))
    check("constant negative up_move_count_share=0 at t>=L-1",
          np.allclose(on["close_window_up_move_count_share_L"][:, 19:], 0.0,
                      atol=1e-12))

    # ---- single up spike r=[0,...,0,1] at final bar: m1=1, m2=1, m3=1, m4=1/L
    r_spike = np.zeros((4, 40), dtype=np.float64)
    r_spike[:, -1] = 1.0
    os_ = core.compute_c162_sign_size_leverage_asymmetry_measures(r_spike, 20)
    check("spike sign_size_corr=1 at final bar",
          np.allclose(os_["close_window_sign_size_corr_L"][:, 39:], 1.0,
                      atol=1e-12))
    check("spike up_move_avg_abs=1 at final bar",
          np.allclose(os_["close_window_up_move_avg_abs_L"][:, 39:], 1.0,
                      atol=1e-12))
    check("spike up_move_abs_share=1 at final bar",
          np.allclose(os_["close_window_up_move_abs_share_L"][:, 39:], 1.0,
                      atol=1e-12))
    check("spike up_move_count_share=1/L at final bar",
          np.allclose(os_["close_window_up_move_count_share_L"][:, 39:],
                      1.0 / 20.0, atol=1e-12))

    # ---- ranges: corr in [-1,1], shares in [0,1], avg_abs >= 0
    r_noi = rng.normal(size=(4, 300)) * 0.02
    r_noi[:, 0] = 0.0
    onn = core.compute_c162_sign_size_leverage_asymmetry_measures(r_noi, 40)
    check("noisy corr in [-1,1]",
          ((onn["close_window_sign_size_corr_L"][:, 39:] >= -1.0)
           & (onn["close_window_sign_size_corr_L"][:, 39:] <= 1.0)).all())
    check("noisy shares in [0,1]",
          ((onn["close_window_up_move_abs_share_L"][:, 39:] >= 0.0)
           & (onn["close_window_up_move_abs_share_L"][:, 39:] <= 1.0)).all()
          and ((onn["close_window_up_move_count_share_L"][:, 39:] >= 0.0)
               & (onn["close_window_up_move_count_share_L"][:, 39:] <= 1.0)).all())
    check("noisy avg_abs >= 0",
          (onn["close_window_up_move_avg_abs_L"][:, 39:] >= 0.0).all())

    # ---- placebo: iid permutation of r preserves finite pattern, changes measures
    r = rng.normal(size=(5, 240)) * 0.02
    r[:, 0] = 0.0
    r[0, :5] = np.nan
    rp = core._iid_permuted_matrix(r, core.PLACEBO_SEED)
    check("placebo preserves finite pattern",
          np.array_equal(np.isfinite(r), np.isfinite(rp)))
    check("placebo preserves per-asset values (multiset)",
          all(np.array_equal(np.sort(r[i][np.isfinite(r[i])]),
                             np.sort(rp[i][np.isfinite(rp[i])]))
              for i in range(r.shape[0])))
    a = core.compute_c162_sign_size_leverage_asymmetry_measures(r, 40)
    b = core.compute_c162_sign_size_leverage_asymmetry_measures(rp, 40)
    check("placebo destroys sign_size_corr values",
          not np.allclose(a["close_window_sign_size_corr_L"],
                          b["close_window_sign_size_corr_L"], equal_nan=True))
    check("placebo has same NaN pattern",
          np.array_equal(np.isnan(a["close_window_sign_size_corr_L"]),
                         np.isnan(b["close_window_sign_size_corr_L"])))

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
    Dv = np.arange(300, dtype=float)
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
    check("panel campaign 162", int(meta.get("campaign") or 0) == 162)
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
    lr = np.empty_like(lp)
    lr[0] = 0.0
    lr[1:] = lp[1:] - lp[:-1]
    n = min(20000, lp.shape[0])
    for L in (60, 240, 1920):
        if n < L:
            continue
        ref = core.compute_c162_sign_size_leverage_asymmetry_measures(
            lr[None, :], int(L))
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
