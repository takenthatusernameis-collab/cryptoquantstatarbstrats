#!/usr/bin/env python3
"""
C128 selftest: pre-registered grid arithmetic, causal price-only close-only
cross-sectional close-price RETURN-RANK autocorrelation shock measures
(p=log(close[t]); r=p[t]-p[t-1]; at each t>=1 cross-sectionally rank the 10
assets (average ties) for r, |r| and r^2 giving rank series R/RA/RQ; trailing
window [t-L+1,t] of L ranks, rnk_ac1/rnk_ac2 lag-1/lag-2 autocorr of R,
rnk_ac1_abs lag-1 autocorr of RA, rnk_ac1_sq lag-1 autocorr of RQ; degenerate
constant window -> 0.0; NaN t<L, finite t>=L), cross-sectional z,
D=top-bottom tercile spread (FRAC=1/3), ac_z=causal trailing z over ZLB=2016,
fade/flip positions gate_strength*sign*z_i, walk-forward 12/3/3 splits, cost
arithmetic, iid-permuted placebo (deterministic, marginal/NaN-preserving,
serial/level/trend destroying, seed 20261751), and transform distinctness from
all frozen C93-C126 + legacy lineages.

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c128_price_only_close_only_cross_sectional_close_price_return_rank_autocorrelation_shock_mean_reversion_core as core  # noqa: E402

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name}: {detail}")
    else:
        print(f"ok   {name}")


def close(a, b, tol=1e-12) -> bool:
    return bool(np.allclose(np.asarray(a, dtype=float),
                            np.asarray(b, dtype=float), rtol=0, atol=tol,
                            equal_nan=True))


# ------------------------------------------------------------ brute-force refs
def brute_rank_ac_measures(r: np.ndarray, L: int) -> dict:
    """Brute-force cross-sectional return-rank autocorrelation shock measures.

    r: (n_assets, n_bars) log-return matrix.  At each bar t>=1 the returns are
    cross-sectionally ranked across assets (average ties); R[:,0]=NaN.  Over
    the causal trailing window [t-L+1,t] of L finite ranks (first finite at
    t=L): rnk_ac1/rnk_ac2 lag-1/lag-2 autocorr of R; rnk_ac1_abs lag-1
    autocorr of |R|; rnk_ac1_sq lag-1 autocorr of R^2; zero-variance window
    -> 0.0.
    """
    r = np.asarray(r, dtype=float)
    n_assets, T = r.shape
    L = int(L)
    R = np.full_like(r, np.nan)
    RA = np.full_like(r, np.nan)
    RQ = np.full_like(r, np.nan)
    for t in range(1, T):
        R[:, t] = rankdata(r[:, t], method="average")
        RA[:, t] = rankdata(np.abs(r[:, t]), method="average")
        RQ[:, t] = rankdata(r[:, t] * r[:, t], method="average")
    out = {m: np.full_like(r, np.nan) for m in core.MEASURES}
    for i in range(n_assets):
        for t in range(L, T):
            w1 = R[i, t - L + 1:t + 1]
            w2 = RA[i, t - L + 1:t + 1]
            w3 = RQ[i, t - L + 1:t + 1]
            series = (("rnk_ac1", w1), ("rnk_ac2", w1),
                      ("rnk_ac1_abs", w2), ("rnk_ac1_sq", w3))
            for name, win in series:
                den = float(np.sum(win * win))

                def safe(num: float, den: float) -> float:
                    return float(num / den) if den > 0 else 0.0

                if name == "rnk_ac2":
                    num = float(np.sum(win[2:] * win[:-2]))
                else:
                    num = float(np.sum(win[1:] * win[:-1]))
                out[name][i, t] = safe(num, den)
    return out


def brute_z(s: np.ndarray) -> np.ndarray:
    s = np.asarray(s, dtype=float)
    n = len(s)
    finite = np.isfinite(s)
    out = np.full(n, np.nan)
    if finite.sum() >= 2 and np.nanstd(s) > 0:
        mu = float(np.nanmean(s))
        sd = float(np.nanstd(s))
        out[finite] = (s[finite] - mu) / sd
    return out


def brute_D_2d(s: np.ndarray, frac: float = core.FRAC) -> np.ndarray:
    s = np.asarray(s, dtype=float)
    n_assets, n_bars = s.shape
    n_side = max(1, int(round(frac * n_assets)))
    out = np.full(n_bars, np.nan)
    for t in range(n_bars):
        col = s[:, t]
        fin = np.isfinite(col)
        order = np.argsort(np.where(fin, col, -np.inf), kind="mergesort")
        top = order[-n_side:]
        bot = order[:n_side]
        tv = col[top]
        bv = col[bot]
        if np.isfinite(tv).all() and np.isfinite(bv).all():
            out[t] = float(np.mean(tv) - np.mean(bv))
    return out


def brute_positions_z(z: np.ndarray, ac_z: np.ndarray, H: int,
                      entry_z: float = core.ENTRY_Z) -> np.ndarray:
    z = np.asarray(z, dtype=float)
    ac_z = np.asarray(ac_z, dtype=float)
    n_assets, n_bars = z.shape
    pos = np.zeros((n_assets, n_bars), dtype=float)
    for t in range(n_bars):
        az = ac_z[t]
        if az >= entry_z:
            direction = -1.0
        elif az <= -entry_z:
            direction = 1.0
        else:
            continue
        gs = max(abs(az) - entry_z, 0.0)
        pos[:, t] = direction * gs * z[:, t]
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return pos_held


def load_runner():
    path = ROOT / "scripts" / "run_c128_price_only_close_only_cross_sectional_close_price_return_rank_autocorrelation_shock_mean_reversion_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c128_runner", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ grid
def test_grid() -> None:
    check("N_TRIALS == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    n = (len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
         len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS))
    check("cartesian product == 2592", n == 2592, str(n))
    check("8 signals (4 measures x dev/placebo)",
          len(core.SIGNALS) == 8 and len(core.REAL_SIGNALS) == 4
          and len(core.PLACEBO_SIGNALS) == 4)
    check("4 return-rank autocorrelation shock measures exact",
          tuple(core.MEASURES) == ("rnk_ac1", "rnk_ac2", "rnk_ac1_abs", "rnk_ac1_sq"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("entry_z 1.0", abs(core.ENTRY_Z - 1.0) < 1e-12)
    check("FRAC 1/3", abs(core.FRAC - 1.0 / 3.0) < 1e-15)
    check("n_side tercile 3", core.N_SIDE_TERCILE == 3)
    check("placebo seed 20261751", core.PLACEBO_SEED == 20261751)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is close-price return-rank autocorrelation shock MR",
          core.FAMILY ==
          "price_only_close_only_cross_sectional_close_price_return_"
          "rank_autocorrelation_shock_mean_reversion")
    # distinctness vs each frozen family C93-C126 + all legacy lineages
    check("family is NOT C127 close-price return autocorrelation shock MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_return_"
          "autocorrelation_shock_mean_reversion")
    check("family is NOT C126 linear-trend detrended level autocorrelation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_linear_trend_"
          "detrended_level_autocorrelation_mean_reversion")
    check("family is NOT C125 close-price level rank autocorrelation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "level_rank_autocorrelation_mean_reversion")
    check("family is NOT C124 close-price level autocorrelation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "level_autocorrelation_mean_reversion")
    check("family is NOT C122 close-log-price LEVEL iqr/cv/skew/kurt MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "level_interquartile_range_distributional_shape_mean_reversion")
    check("family is NOT C121 close-log-price drift t-statistic MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "drift_t_statistic_rank_shock_mean_reversion")
    check("family is NOT C120 trailing peak-drawdown MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_peak_drawdown_rank_shock_mean_reversion")
    check("family is NOT C119 trailing median/MAD deviation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_median_mad_deviation_rank_shock_mean_reversion")
    check("family is NOT C118 rolling range-volatility MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "rolling_range_volatility_rank_shock_mean_reversion")
    check("family is NOT C117 rolling range-position MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "rolling_range_position_rank_shock_mean_reversion")
    check("family is NOT C116 expanding-median trend deviation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "expanding_median_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT C115 drawdown depth MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_drawdown_"
          "depth_rank_shock_mean_reversion")
    check("family is NOT C114 trailing-linear-trend deviation MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_linear_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT C113 trailing-mean spread momentum-decay MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_mean_spread_momentum_decay_rank_shock_mean_reversion")
    check("family is NOT C112 close-log-price deviation-from-trailing-mean level reversion",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_log_price_"
          "deviation_from_trailing_mean_spread_mean_reversion")
    check("family is NOT C111 return gain-loss asymmetry MR",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_return_gain_loss_"
          "asymmetry_rank_shock_mean_reversion")
    check("family is NOT C110 variance ratio MR",
          core.FAMILY != "price_only_cross_sectional_variance_ratio_rank_shock_mean_reversion")
    check("family is NOT C109 realized-volatility dispersion MR",
          core.FAMILY != "price_only_cross_sectional_realized_volatility_dispersion_rank_shock_mean_reversion")
    check("family is NOT C108 overnight/intraday divergence MR",
          core.FAMILY !=
          "price_only_close_only_overnight_intraday_return_divergence_rank_"
          "shock_mean_reversion")
    check("family is NOT legacy C109 CUSUM drift rank shock MR",
          core.FAMILY != "price_only_cross_sectional_cusum_drift_rank_shock_mean_reversion")
    check("family is NOT legacy C110 market-model residual rank shock MR",
          core.FAMILY != "price_only_beta_neutral_market_model_residual_rank_shock_mean_reversion")
    check("family is NOT legacy_c112 Volume Fisher Info family",
          core.FAMILY != "close_only_cross_sectional_volume_fisher_information_shock_mean_reversion")
    check("family is NOT legacy_c118 candlestick wick/body OHLC family",
          core.FAMILY != "close_only_cross_sectional_candlestick_wick_body_ohlc_rank_shock_mean_reversion")
    check("family is NOT legacy_c117 return-volume divergence family",
          core.FAMILY != "close_only_cross_sectional_return_volume_divergence_rank_shock_mean_reversion")
    check("family is NOT legacy_c128 OBV divergence family",
          core.FAMILY != "close_only_cross_sectional_obv_divergence_shock_mean_reversion")
    check("family is NOT legacy_c128 Kyle price impact family",
          core.FAMILY != "price_only_close_only_cross_sectional_kyle_price_impact_shock_mean_reversion")


# ----------------------------------- return-rank autocorrelation shock measures
def test_rank_measures() -> None:
    rng = np.random.default_rng(55)
    n_assets, T = 4, 1200
    r = rng.normal(0.004, 0.004, (n_assets, T))
    for L in (60, 240, 480):
        feat = core.compute_return_rank_ac_measures(r, L)
        ref = brute_rank_ac_measures(r, L)
        for m in core.MEASURES:
            check(f"rnk measure {m} L={L} matches brute force",
                  close(feat[m], ref[m], 1e-9))
    feat60 = core.compute_return_rank_ac_measures(r, 60)
    check("rnk measures finite for t>=L (need L returns)",
          all(np.isfinite(v[:, 60:]).all() for v in feat60.values()))
    check("rnk measures NaN warm-up while window not full (t<L)",
          all(np.isnan(v[:, :60]).all() for v in feat60.values()))
    # degenerate constant return window -> all four 0.0 finite
    rc = np.full((2, 300), 7.0)
    featc = core.compute_return_rank_ac_measures(rc, 60)
    check("constant-return rnk_ac1/rnk_ac2/rnk_ac1_abs/rnk_ac1_sq ==0.0 finite for t>=L",
          all(not np.isnan(featc[m][:, 60:]).any() for m in core.MEASURES)
          and all(float(np.nanmax(np.abs(featc[m][:, 60:]))) < 1e-15
                  for m in core.MEASURES))


def test_z_panel() -> None:
    rng = np.random.default_rng(17)
    s = rng.normal(0, 1, (10, 400))
    got = core.cross_sectional_z(s)
    ref = np.column_stack([brute_z(s[:, t]) for t in range(s.shape[1])])
    check("cross_sectional_z vs brute force", close(got, ref, 1e-12))
    s2 = s.copy()
    s2[0, :50] = np.nan
    got2 = core.cross_sectional_z(s2)
    ref2 = np.column_stack([brute_z(s2[:, t]) for t in range(s2.shape[1])])
    check("cross_sectional_z NaN-aware vs brute force", close(got2, ref2, 1e-12))


def test_D_spread() -> None:
    rng = np.random.default_rng(18)
    s = rng.normal(0, 1, (10, 300))
    got = core._D_spread(s)
    ref = brute_D_2d(s)
    check("D=top-bottom tercile spread vs brute force", close(got, ref, 1e-12))


def test_positions_z() -> None:
    rng = np.random.default_rng(19)
    n_assets, T = 10, 120
    z = rng.normal(0, 1, (n_assets, T))
    z -= z.mean(axis=0, keepdims=True)
    ac_z = np.full(T, 2.0)  # +gate -> fade: sign=-1
    pos = core._positions_from_z(z, ac_z, 4)
    check("positions shape", pos.shape == (n_assets, T))
    check("positions first bar flat (lag)", np.all(pos[:, 0] == 0))
    t = 5
    check("positions fade = -z (lagged, H=4)", close(pos[:, t], -z[:, t - 1], 1e-12))
    check("positions have both signs (short top/long bottom)",
          np.any(pos[:, t] < 0) and np.any(pos[:, t] > 0))
    check("positions dollar-neutral per bar", np.allclose(pos[:, t].sum(), 0.0, atol=1e-12))
    ac_z_flip = np.full(T, -2.0)
    pos_f = core._positions_from_z(z, ac_z_flip, 4)
    check("flip gate sign reversed", np.allclose(pos_f[:, t], -pos[:, t], atol=1e-12))
    ac_z_flat = np.zeros(T)
    pos_flat = core._positions_from_z(z, ac_z_flat, 4)
    check("flat gate all zero", np.all(pos_flat == 0))
    check("positions H=4 holds segment", close(pos[:, 6], pos[:, 5], 1e-15))
    rng2 = np.random.default_rng(21)
    z2 = rng2.normal(0, 1, (10, 200))
    oir2 = rng2.normal(0, 2, 200)
    got = core._positions_from_z(z2, oir2, 3)
    ref = brute_positions_z(z2, oir2, 3)
    check("positions vs brute force (noisy gate)", close(got, ref, 1e-12))


def test_placebo() -> None:
    rng = np.random.default_rng(14)
    x = rng.normal(0, 0.004, 500)
    x[70:80] = np.nan
    p1 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    p2 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    check("placebo deterministic", close(p1, p2, 0))
    check("placebo preserves NaN pattern", np.array_equal(np.isnan(x), np.isnan(p1)))
    check("placebo preserves finite multiset",
          close(np.sort(x[np.isfinite(x)]), np.sort(p1[np.isfinite(p1)]), 0))
    check("placebo destroys ordering (not identity)",
          not np.allclose(x, p1, equal_nan=True))
    mat = np.vstack([x, x + 1.0])
    pm = core._iid_permuted_matrix(mat, core.PLACEBO_SEED)
    check("matrix placebo shape", pm.shape == mat.shape)
    check("matrix placebo preserves NaN pattern",
          np.array_equal(np.isnan(mat), np.isnan(pm)))
    check("matrix placebo preserves per-row finite multiset",
          all(close(np.sort(mat[i][np.isfinite(mat[i])]),
                    np.sort(pm[i][np.isfinite(pm[i])]), 0) for i in range(mat.shape[0])))
    # placebo destroys serial/level/trend structure of p
    n_assets, T = 6, 600
    p = np.cumsum(rng.normal(0.004, 0.004, (n_assets, T)), axis=1) + 10.0
    pp = core._iid_permuted_matrix(p, core.PLACEBO_SEED)
    def lag1_corr(x):
        x = x - x.mean()
        return float(np.sum(x[:-1] * x[1:]) / np.sum(x * x))
    check("placebo destroys lag-1 price autocorrelation",
          all(abs(lag1_corr(pp[i])) < 0.25 for i in range(n_assets))
          and abs(lag1_corr(p[0])) > 0.1)
    # placebo price path yields finite return-rank measures (same NaN pattern)
    a_orig = core.compute_return_rank_ac_measures(np.diff(p, axis=1), 60)
    a_plc = core.compute_return_rank_ac_measures(np.diff(pp, axis=1), 60)
    for m in core.MEASURES:
        check(f"placebo {m} NaN pattern matches original",
              np.array_equal(np.isnan(a_plc[m]), np.isnan(a_orig[m])))


def test_trailing_z() -> None:
    rng = np.random.default_rng(12)
    x = rng.normal(0, 0.004, 300)
    x[100:110] = np.nan
    mean, z = core.trailing_z(x, 50, min_periods=3)
    rmean = np.full(300, np.nan)
    rz = np.full(300, np.nan)
    for p in range(300):
        w = x[max(0, p - 50 + 1):p + 1]
        w = w[np.isfinite(w)]
        if len(w) >= 3:
            mu = float(np.mean(w))
            sd = float(np.std(w, ddof=0))
            if sd > 0:
                rmean[p] = mu
                rz[p] = (x[p] - mu) / sd if np.isfinite(x[p]) else np.nan
    check("trailing_z mean vs brute force", close(mean, rmean, 1e-12))
    check("trailing_z z vs brute force", close(z, rz, 1e-12))
    check("trailing_z warm-up NaN", np.isnan(z[:2]).all())
    c = np.ones(100)
    _, zc = core.trailing_z(c, 20)
    check("trailing_z zero-std -> NaN", np.isnan(zc[19:]).all())


def test_trailing_z_finite() -> None:
    x = np.ones(100)
    z = core.trailing_z_finite(x, 20)
    check("trailing_z_finite constant -> 0 finite",
          np.all(np.isfinite(z)) and float(np.nanmax(np.abs(z))) == 0.0)
    x2 = np.arange(100, dtype=float)
    z2 = core.trailing_z_finite(x2, 20)
    check("trailing_z_finite finite for finite x", np.all(np.isfinite(z2)))


def test_wf() -> None:
    idx = pd.date_range("2020-01-01", periods=36 * 288 * 20, freq="5min", tz="UTC")
    splits = core.wf_splits_by_month(idx, 12, 3, 3)
    check("WF 12/3/3 produces splits", len(splits) > 0, str(len(splits)))
    check("WF test windows disjoint and rolling",
          all(splits[k][3] <= splits[k + 1][2] for k in range(len(splits) - 1)))
    check("WF train 12m/test 3m/roll 3m",
          all(splits[k][1] - splits[k][0] == 11 for k in range(len(splits))))
    check("cumulative_beats_bh handles empty/True",
          core.cumulative_beats_bh(np.ones(100), np.zeros(100),
                                   [(0, 0, 0, 100)]) is True)
    check("cumulative_beats_bh false when losing",
          core.cumulative_beats_bh(np.zeros(100), np.ones(100),
                                   [(0, 0, 0, 100)]) is False)


def test_runner_math() -> None:
    r = load_runner()
    check("runner grid N_TRIALS == 2592", r.N_TRIALS == 2592)
    check("runner signals == core signals", list(r.SIGNALS) == list(core.SIGNALS))
    rng = np.random.default_rng(23)
    n_assets, T = 6, 400
    log_ret = rng.normal(0, 0.003, (n_assets, T))
    z = rng.normal(0, 1, (n_assets, T))
    z -= z.mean(axis=0, keepdims=True)
    ac_z = rng.normal(0, 1, T)
    cache = {}
    sig = "rnk_ac1_dev"
    L = 60
    H = 4
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        {(sig, L): {"z": z.astype(np.float64), "ac_z": ac_z.astype(np.float64)}},
        log_ret, core.FRAC, sig, L, H, cache,
        {(sig, L): ac_z.astype(np.float64)})
    pos = core._positions_from_z(z.astype(np.float64), ac_z.astype(np.float64), H)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


def test_distinctness() -> None:
    rng = np.random.default_rng(77)
    n_assets, T = 10, 600
    pc = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.004, (n_assets, T)), axis=1))
    p = np.log(pc)
    r = np.diff(p, axis=1)
    L = 60
    feat = core.compute_return_rank_ac_measures(np.pad(r, ((0, 0), (1, 0)), constant_values=0.0), L)
    # return-rank autocorrelation measures are not per-bar absolute return
    check("rnk_ac1 != per-bar absolute return",
          not np.allclose(feat["rnk_ac1"][:, L - 1:],
                          np.abs(r[:, L - 2:]),
                          equal_nan=True, atol=1e-9))
    # return-rank autocorrelation measures deterministic
    full_r = np.pad(r, ((0, 0), (1, 0)), constant_values=0.0)
    check("rnk-ac measures deterministic",
          close(core.compute_return_rank_ac_measures(full_r, 60)["rnk_ac1"],
                feat["rnk_ac1"], 1e-15))
    # positions flat when flat gate
    ac_z_flat = np.zeros(T)
    z_dummy = rng.normal(0, 1, (n_assets, T))
    pos_flat = core._positions_from_z(z_dummy, ac_z_flat, 4)
    check("positions flat under flat gate", np.all(pos_flat == 0))


def main() -> int:
    print("C128 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_rank_measures()
    test_z_panel()
    test_D_spread()
    test_positions_z()
    test_placebo()
    test_trailing_z()
    test_trailing_z_finite()
    test_wf()
    test_runner_math()
    test_distinctness()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C128 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
