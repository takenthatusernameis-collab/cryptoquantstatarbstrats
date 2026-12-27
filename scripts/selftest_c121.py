#!/usr/bin/env python3
"""
C121 selftest: pre-registered grid arithmetic, causal price-only close-only
cross-sectional close-log-price DRIFT T-STATISTIC measures
(r=log(close[t]/close[t-1]); trailing window [t-L+1,t]; mu=mean(r),
sd=std(r,ddof=1); tstat=mu/(sd/sqrt(L)+eps), 0.0 if sd<=0;
t_raw/t_z/t_volnorm/t_rel; NaN t<L-1, finite t>=L-1), cross-sectional
rank_z, D=top-bottom tercile spread (FRAC=1/3), oir_z=causal trailing z over
ZLB=2016, fade/flip tercile positions scaled by
gate_strength=max(|oir_z|-ENTRY_Z,0), walk-forward 12/3/3 splits, cost
arithmetic, iid-permuted placebo (deterministic, marginal/NaN-preserving,
serial/drift destroying), and transform distinctness (C121 drift t-statistic
rank shock MR != C121 trailing peak-drawdown != C119 trailing median/MAD
deviation != C118 rolling range-volatility != C117 rolling range-position !=
C116 expanding-median trend deviation != C115 drawdown depth != C114
trailing-linear-trend deviation != C113 trailing-mean spread != C112
close-log-price deviation-from-trailing-mean level reversion != C111 return
gain-loss asymmetry != C110 variance ratio != C109 realized-volatility
dispersion != C108 overnight/intraday divergence != C107 magnitude-conditioned
sign reversal != C106 sign-transition share dispersion != C98 median/MAD
deviation of RETURNS != C93-C97 return moments != C137 price acceleration
(second difference) != legacy CUSUM drift != legacy market-model residual !=
legacy_c112 Volume Fisher Info != legacy_c118 candlestick wick/body OHLC !=
legacy_c117 return-volume divergence).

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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c121_drift_tstat_core as core  # noqa: E402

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
def brute_drift_tstat_row(r_row: np.ndarray, L: int) -> dict:
    """Brute-force close-log-price drift t-stat measures for one asset return
    row, matching the core convention (sd ddof=1; tstat=0 when sd<=0; t_z via
    trailing_z_finite -> zero-var window -> 0.0; t_volnorm/t_rel via trailing
    std/mean of tstat + eps)."""
    r_row = np.asarray(r_row, dtype=float)
    n = len(r_row)
    warmup = L - 1
    tstat = np.full(n, np.nan)
    for t in range(warmup, n):
        win = r_row[t - L + 1:t + 1]
        fin = win[np.isfinite(win)]
        if len(fin) < 2:
            tstat[t] = 0.0
            continue
        mu = float(np.mean(fin))
        sd = float(np.std(fin, ddof=1))
        tstat[t] = 0.0 if sd <= 0 else mu / (sd / math.sqrt(L) + core.XS_EPS)
    # trailing mean/std of tstat over L via cumsum, matching core helpers
    t_z = np.full(n, np.nan)
    t_std = np.full(n, np.nan)
    t_mean = np.full(n, np.nan)
    finite_t = np.isfinite(tstat)
    t_f = np.where(finite_t, tstat, 0.0)
    zero = np.zeros(1)
    cs1 = np.concatenate([zero, np.cumsum(t_f)])
    cs2 = np.concatenate([zero, np.cumsum(t_f * t_f)])
    cnt = np.concatenate([zero, np.cumsum(finite_t.astype(float))])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - L)
    s1 = cs1[idx] - cs1[lo]
    s2 = cs2[idx] - cs2[lo]
    c = cnt[idx] - cnt[lo]
    mean_all = s1 / np.maximum(c, 1.0)
    var_all = s2 / np.maximum(c, 1.0) - mean_all * mean_all
    sd_all = np.sqrt(np.maximum(var_all, 0.0))
    sd_all = np.where(c >= 1, sd_all, np.nan)
    mean_all = np.where(c >= 1, mean_all, np.nan)
    for t in range(warmup, n):
        if not np.isfinite(tstat[t]):
            continue
        mu = float(mean_all[t]); sd = float(sd_all[t])
        t_z[t] = 0.0 if sd <= 0 else (tstat[t] - mu) / sd
        t_std[t] = sd
        t_mean[t] = mu
    full = np.zeros(n, dtype=bool)
    full[warmup:] = True
    t_volnorm = tstat / (t_std + core.XS_EPS)
    t_rel = tstat / (np.abs(t_mean) + core.XS_EPS)
    return {
        "t_raw": np.where(full, tstat, np.nan),
        "t_z": np.where(full, t_z, np.nan),
        "t_volnorm": np.where(full, t_volnorm, np.nan),
        "t_rel": np.where(full, t_rel, np.nan),
    }


def brute_drift_tstat_measures(r: np.ndarray, L: int) -> dict:
    r = np.asarray(r, dtype=float)
    if r.ndim == 1:
        return brute_drift_tstat_row(r, L)
    return {m: np.column_stack([brute_drift_tstat_row(r[i], L)[m]
                                for i in range(r.shape[0])]).T
            for m in core.MEASURES}


def brute_rank_z(s: np.ndarray) -> np.ndarray:
    s = np.asarray(s, dtype=float)
    n = len(s)
    finite = np.isfinite(s)
    out = np.full(n, np.nan)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(s_fill, kind="mergesort")
    rank = np.argsort(order).astype(float)
    rank = np.where(finite, rank, np.nan)
    fin = np.isfinite(rank)
    if fin.sum() >= 2 and np.nanstd(rank) > 0:
        out[fin] = (rank[fin] - np.nanmean(rank)) / np.nanstd(rank)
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


def brute_positions(s: np.ndarray, oir_z: np.ndarray, H: int,
                    entry_z: float = core.ENTRY_Z) -> np.ndarray:
    s = np.asarray(s, dtype=float)
    oir_z = np.asarray(oir_z, dtype=float)
    n_assets, n_bars = s.shape
    n_side = core.N_SIDE_TERCILE
    pos = np.zeros((n_assets, n_bars), dtype=float)
    for t in range(n_bars):
        z = oir_z[t]
        if z >= entry_z:
            direction = -1.0  # fade: short top / long bottom
        elif z <= -entry_z:
            direction = 1.0   # flip: long top / short bottom
        else:
            continue
        gs = max(abs(z) - entry_z, 0.0)
        col = s[:, t]
        fin = np.isfinite(col)
        order = np.argsort(np.where(fin, col, -np.inf), kind="mergesort")
        top = order[-n_side:]
        bot = order[:n_side]
        w = 0.5 / n_side
        for a in top:
            if fin[a]:
                pos[a, t] = direction * gs * w
        for a in bot:
            if fin[a]:
                pos[a, t] = -direction * gs * w
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return pos_held


def load_runner():
    path = ROOT / "scripts" / "run_c121_drift_tstat_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c121_runner", path)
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
    check("4 drift t-statistic measures exact", tuple(core.MEASURES) ==
          ("t_raw", "t_z", "t_volnorm", "t_rel"))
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
    check("placebo seed 20261745", core.PLACEBO_SEED == 20261745)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is close-only close-price drift t-statistic rank shock MR",
          core.FAMILY ==
          "price_only_close_only_cross_sectional_close_price_"
          "drift_t_statistic_rank_shock_mean_reversion")
    check("family is NOT the C119 trailing median/MAD deviation family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_median_mad_deviation_rank_shock_mean_reversion")
    check("family is NOT the C118 rolling range-volatility family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "rolling_range_volatility_rank_shock_mean_reversion")
    check("family is NOT the C117 rolling range-position family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "rolling_range_position_rank_shock_mean_reversion")
    check("family is NOT the C116 expanding-median trend deviation family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "expanding_median_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT the C115 drawdown depth family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_drawdown_"
          "depth_rank_shock_mean_reversion")
    check("family is NOT the C114 trailing-linear-trend deviation family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_linear_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT the C113 trailing-mean spread momentum-decay family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_mean_spread_momentum_decay_rank_shock_mean_reversion")
    check("family is NOT the C112 close-log-price deviation-from-trailing-mean level reversion",
          core.FAMILY !=
          "price_only_close_only_close_log_price_"
          "deviation_from_trailing_mean_spread_mean_reversion")
    check("family is NOT the C111 return gain-loss asymmetry family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_return_gain_loss_"
          "asymmetry_rank_shock_mean_reversion")
    check("family is NOT the C108 overnight/intraday divergence family",
          core.FAMILY !=
          "price_only_close_only_overnight_intraday_return_divergence_rank_"
          "shock_mean_reversion")
    check("family is NOT the legacy C109 CUSUM drift rank shock MR",
          core.FAMILY != "price_only_cross_sectional_cusum_drift_rank_shock_mean_reversion")
    check("family is NOT the legacy C110 market-model residual rank shock MR",
          core.FAMILY != "price_only_beta_neutral_market_model_residual_rank_shock_mean_reversion")
    check("family is NOT the legacy_c112 Volume Fisher Info family",
          core.FAMILY != "close_only_cross_sectional_volume_fisher_information_shock_mean_reversion")
    check("family is NOT the legacy_c118 candlestick wick/body OHLC family",
          core.FAMILY != "close_only_cross_sectional_candlestick_wick_body_ohlc_rank_shock_mean_reversion")
    check("family is NOT the legacy_c117 return-volume divergence family",
          core.FAMILY != "close_only_cross_sectional_return_volume_divergence_rank_shock_mean_reversion")


# --------------------------------------------- close-log-price drift t-stat measures
def test_drift_tstat_measures() -> None:
    rng = np.random.default_rng(55)
    n_assets, T = 4, 1200
    r = rng.normal(0.0002, 0.004, (n_assets, T))
    for L in (60, 240, 480):
        feat = core.compute_drift_tstat_measures(r, L)
        ref = brute_drift_tstat_measures(r, L)
        for m in core.MEASURES:
            check(f"t measure {m} L={L} matches brute force",
                  close(feat[m], ref[m], 1e-9))
    feat60 = core.compute_drift_tstat_measures(r, 60)
    check("t measures finite for t>=L-1 (r finite)",
          all(np.isfinite(v[:, 59:]).all() for v in feat60.values()))
    check("t measures NaN warm-up while window not full (t<59)",
          all(np.isnan(v[:, :59]).all() for v in feat60.values()))
    # degenerate constant return window -> sd=0 -> tstat=0, all finite for t>=L-1
    rc = np.zeros((2, 300))
    featc = core.compute_drift_tstat_measures(rc, 60)
    check("constant-return t_raw/t_z/t_volnorm/t_rel ~0 finite for t>=L-1",
          all(not np.isnan(featc[m][:, 59:]).any() for m in core.MEASURES)
          and all(float(np.nanmax(np.abs(featc[m][:, 59:]))) < 1e-12
                  for m in core.MEASURES))


def test_shift_invariance() -> None:
    # drift t-stat uses log returns, so a constant shift of log price (which
    # leaves returns unchanged) must not change the measures.
    rng = np.random.default_rng(31)
    n_assets, T = 3, 600
    p = np.cumsum(rng.normal(0.004, 0.004, (n_assets, T)), axis=1) + 10.0
    r = np.empty_like(p); r[:, 0] = 0.0; r[:, 1:] = np.diff(p, axis=1)
    a = core.compute_drift_tstat_measures(r, 120)
    p2 = p + 100.0
    r2 = np.empty_like(p2); r2[:, 0] = 0.0; r2[:, 1:] = np.diff(p2, axis=1)
    b = core.compute_drift_tstat_measures(r2, 120)
    for m in core.MEASURES:
        if m == "t_volnorm":
            # t_volnorm divides by the trailing std of tstat; near-zero
            # denominators amplify roundoff, so compare only where the
            # denominator is well-conditioned and check the NaN pattern always.
            ta = core.trailing_std(a["t_raw"], 120)
            tb = core.trailing_std(b["t_raw"], 120)
            mask = (np.isfinite(a["t_volnorm"]) & np.isfinite(b["t_volnorm"])
                    & (ta > 1e-8) & (tb > 1e-8))
            ok = (np.array_equal(np.isnan(a["t_volnorm"]), np.isnan(b["t_volnorm"]))
                  and bool(np.allclose(a["t_volnorm"][mask], b["t_volnorm"][mask],
                                      rtol=1e-9, atol=1e-9)))
        else:
            ok = close(a[m], b[m], 1e-9)
        check(f"{m} invariant to constant shift of p (returns unchanged)", ok)


def test_rank_z() -> None:
    rng = np.random.default_rng(17)
    s = rng.normal(0, 1, (10, 400))
    got = core._cross_sectional_rank_z(s)
    ref = np.column_stack([brute_rank_z(s[:, t]) for t in range(s.shape[1])])
    check("rank_z vs brute force", close(got, ref, 1e-12))
    s2 = s.copy()
    s2[0, :50] = np.nan
    got2 = core._cross_sectional_rank_z(s2)
    ref2 = np.column_stack([brute_rank_z(s2[:, t]) for t in range(s2.shape[1])])
    check("rank_z NaN-aware vs brute force", close(got2, ref2, 1e-12))


def test_D_spread() -> None:
    rng = np.random.default_rng(18)
    s = rng.normal(0, 1, (10, 300))
    got = core._D_spread(s)
    ref = brute_D_2d(s)
    check("D=top-bottom tercile spread vs brute force", close(got, ref, 1e-12))


def test_positions() -> None:
    rng = np.random.default_rng(19)
    n_assets, T = 10, 120
    s = rng.normal(0, 1, (n_assets, T))
    s[0] += 100
    s[9] -= 100
    oir_z = np.full(T, 2.0)  # +gate -> fade: short top / long bottom
    pos = core._positions_from(s, oir_z, 4)
    check("positions shape", pos.shape == (n_assets, T))
    check("positions first bar flat (lag)", np.all(pos[:, 0] == 0))
    t = 5
    order = np.argsort(-s[:, t - 1])
    top = order[:3]
    bottom = order[-3:]
    check("positions short top (negative)", np.all(pos[top, t] < 0))
    check("positions long bottom (positive)", np.all(pos[bottom, t] > 0))
    check("positions long weights sum 0.5*gs", abs(pos[bottom, t].sum() - 0.5) < 1e-12)
    check("positions short weights sum -0.5*gs", abs(pos[top, t].sum() + 0.5) < 1e-12)
    oir_z_flip = np.full(T, -2.0)
    pos_f = core._positions_from(s, oir_z_flip, 4)
    check("flip gate long top (positive)", np.all(pos_f[top, t] > 0))
    check("flip gate short bottom (negative)", np.all(pos_f[bottom, t] < 0))
    oir_z_flat = np.zeros(T)
    pos_flat = core._positions_from(s, oir_z_flat, 4)
    check("flat gate all zero", np.all(pos_flat == 0))
    check("positions H=4 holds segment", close(pos[:, 6], pos[:, 5], 1e-15))
    rng2 = np.random.default_rng(21)
    s2 = rng2.normal(0, 1, (10, 200))
    oir2 = rng2.normal(0, 2, 200)
    got = core._positions_from(s2, oir2, 3)
    ref = brute_positions(s2, oir2, 3)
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
    # placebo destroys lag-1 return autocorrelation -> destroys drift structure
    n_assets, T = 6, 600
    eps = rng.normal(0, 0.004, (n_assets, T))
    r = np.zeros_like(eps)
    for i in range(n_assets):
        for t in range(1, T):
            r[i, t] = 0.9 * r[i, t - 1] + eps[i, t]
    rp = core._iid_permuted_matrix(r, core.PLACEBO_SEED)
    def ac1(x):
        x = x - x.mean()
        return float(np.sum(x[:-1] * x[1:]) / np.sum(x * x))
    check("placebo destroys lag-1 return autocorrelation",
          all(abs(ac1(rp[i])) < 0.25 for i in range(n_assets))
          and abs(ac1(r[0])) > 0.5)
    # placebo return path yields finite t measures (no new NaN pattern)
    q_orig = core.compute_drift_tstat_measures(r, 60)
    q_plc = core.compute_drift_tstat_measures(rp, 60)
    for m in core.MEASURES:
        check(f"placebo {m} NaN pattern matches original",
              np.array_equal(np.isnan(q_plc[m]), np.isnan(q_orig[m])))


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
    # trailing_z_finite is finite wherever x is finite (zero-var -> 0).
    x = np.ones(100)
    z = core.trailing_z_finite(x, 20)
    check("trailing_z_finite constant -> 0 finite", np.all(np.isfinite(z)) and float(np.nanmax(np.abs(z))) == 0.0)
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
    s = rng.normal(0, 1, (n_assets, T))
    oir_z = rng.normal(0, 1, T)
    cache = {}
    sig = "t_raw_dev"
    L = 60
    H = 4
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        {(sig, L): {"rank_z": s.astype(np.float64), "oir_z": oir_z.astype(np.float64)}},
        log_ret, core.FRAC, sig, L, H, cache,
        {(sig, L): oir_z.astype(np.float64)})
    pos = core._positions_from(s.astype(np.float64), oir_z.astype(np.float64), H)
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
    r = np.empty_like(pc); r[:, 0] = 0.0; r[:, 1:] = np.diff(p, axis=1)
    L = 60
    feat = core.compute_drift_tstat_measures(r, L)
    # t_raw != per-bar absolute return (drift t-stat, not vol of returns)
    check("t_raw != per-bar absolute return",
          not np.allclose(feat["t_raw"][:, L - 1:], np.abs(r[:, L - 1:]),
                          equal_nan=True, atol=1e-9))
    # t measures depend only on r (deterministic and r-only)
    check("t measures depend only on r (deterministic)",
          close(core.compute_drift_tstat_measures(r, 60)["t_raw"],
                feat["t_raw"], 1e-15))
    # t measures are not the per-bar log return
    check("t_raw != per-bar log return",
          not np.allclose(feat["t_raw"][:, L - 1:], r[:, L - 1:],
                          equal_nan=True, atol=1e-9))
    # positions flat when flat gate
    oir_z_flat = np.zeros(T)
    s_dummy = rng.normal(0, 1, (n_assets, T))
    pos_flat = core._positions_from(s_dummy, oir_z_flat, 4)
    check("positions flat under flat gate", np.all(pos_flat == 0))


def main() -> int:
    print("C121 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_drift_tstat_measures()
    test_shift_invariance()
    test_rank_z()
    test_D_spread()
    test_positions()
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
    print("C121 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
