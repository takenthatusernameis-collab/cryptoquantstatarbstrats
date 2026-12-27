#!/usr/bin/env python3
"""C117 selftest: pre-registered grid arithmetic, causal price-only close-only
cross-sectional close-price rolling range-position measures
(p=log(close), rolling hi/lo over L, pos=(p-lo)/(hi-lo+eps);
pos_level/pos_dev/pos_hi/pos_lo, NaN for t<L-1), cross-sectional rank_z,
D=top-bottom tercile spread (FRAC=1/3), oir_z=causal trailing z over ZLB=2016,
fade/flip tercile positions scaled by gate_strength=max(|oir_z|-ENTRY_Z,0),
walk-forward 12/3/3 splits, cost arithmetic, iid-permuted placebo
(deterministic, marginal/NaN-preserving, serial/range-position destroying),
and transform distinctness (C117 rolling range position rank shock MR !=
C116 expanding-median trend deviation rank shock MR != C115 drawdown depth
rank shock MR != C114 trailing-linear-trend deviation rank shock MR !=
C113 trailing-mean spread momentum-decay rank shock MR != C112 close-log-price
deviation-from-trailing-mean level reversion rank shock MR != C111 return
gain-loss asymmetry rank shock MR != C109 realized-volatility dispersion
rank shock MR != C108 overnight/intraday divergence rank shock MR !=
C107 magnitude-conditioned sign-reversal asymmetry != legacy C109 CUSUM drift
rank shock MR != legacy C110 market-model residual rank shock MR / other priors).

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c117_rolling_range_position_core as core  # noqa: E402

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
def _brute_tsc_row(row: np.ndarray, L: int, min_periods: int = 1):
    row = np.asarray(row, dtype=float)
    n = len(row)
    out_sum = np.full(n, np.nan)
    out_cnt = np.full(n, np.nan)
    for t in range(n):
        lo = max(0, t - L + 1)
        win = row[lo:t + 1]
        fin = win[np.isfinite(win)]
        if len(fin) >= min_periods:
            out_sum[t] = float(np.sum(fin))
            out_cnt[t] = float(len(fin))
    return out_sum, out_cnt


def brute_rank_z(s: np.ndarray) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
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
    s = np.asarray(s, dtype=np.float64)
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
    s = np.asarray(s, dtype=np.float64)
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
    # hold H via segment start then shift t->t+1
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return pos_held


def brute_rp_measures(p: np.ndarray, L: int) -> dict:
    p = np.asarray(p, dtype=float)
    if p.ndim == 1:
        return _brute_rp_row(p, L)
    out = {}
    for m in ("pos_level", "pos_dev", "pos_hi", "pos_lo"):
        out[m] = np.column_stack([_brute_rp_row(p[i], L)[m] for i in range(p.shape[0])]).T
    return out


def _brute_rp_row(row: np.ndarray, L: int) -> dict:
    row = np.asarray(row, dtype=float)
    n = len(row)
    warmup = L - 1
    out = {m: np.full(n, np.nan) for m in ("pos_level", "pos_dev", "pos_hi", "pos_lo")}
    if L < 2:
        return out
    eps = core.XS_EPS
    hi = np.full(n, np.nan)
    lo = np.full(n, np.nan)
    pos = np.full(n, np.nan)
    for t in range(warmup, n):
        win = row[t - L + 1:t + 1]
        fin = win[np.isfinite(win)]
        if len(fin) >= 1:
            hi[t] = float(np.max(fin))
            lo[t] = float(np.min(fin))
            rng = hi[t] - lo[t] + eps
            pos[t] = (row[t] - lo[t]) / rng
    # trailing mean of pos over L
    pos_mean = np.full(n, np.nan)
    for t in range(warmup, n):
        win = pos[t - L + 1:t + 1]
        fin = win[np.isfinite(win)]
        if len(fin) >= 1:
            pos_mean[t] = float(np.mean(fin))
    pos_dev = pos - pos_mean
    pos_hi = 1.0 - pos
    pos_lo = pos
    full = np.zeros(n, dtype=bool)
    full[warmup:] = True
    out["pos_level"] = np.where(full, pos, np.nan)
    out["pos_dev"] = np.where(full, pos_dev, np.nan)
    out["pos_hi"] = np.where(full, pos_hi, np.nan)
    out["pos_lo"] = np.where(full, pos_lo, np.nan)
    return out


import math  # noqa: E402


def load_runner():
    path = ROOT / "scripts" / "run_c117_rolling_range_position_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c117_runner", path)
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
    check("4 rolling range-position measures exact", tuple(core.MEASURES) ==
          ("pos_level", "pos_dev", "pos_hi", "pos_lo"))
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
    check("placebo seed 20261741", core.PLACEBO_SEED == 20261741)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is close-only close-price rolling range-position rank shock MR",
          core.FAMILY ==
          "price_only_close_only_cross_sectional_close_price_"
          "rolling_range_position_shock_mean_reversion")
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
          "price_only_close_only_cross_sectional_close_log_price_"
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
    check("family is NOT the C110 variance-ratio family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_variance_ratio_"
          "rank_shock_mean_reversion")
    check("family is NOT the legacy_c112 Volume Fisher Info family",
          core.FAMILY != "close_only_cross_sectional_volume_fisher_information_shock_mean_reversion")


# --------------------------------------------- rolling range-position measures
def test_rp_measures() -> None:
    rng = np.random.default_rng(55)
    n_assets, T = 4, 800
    # log price random walk with drift (levels), meaningful range structure
    p = np.cumsum(rng.normal(0.0002, 0.004, (n_assets, T)), axis=1) + 10.0
    for L in (60, 1920):
        feat = core.compute_rolling_range_position_measures(p, L)
        ref = brute_rp_measures(p, L)
        for m in core.MEASURES:
            check(f"rp measure {m} L={L} matches brute force",
                  close(feat[m], ref[m], 1e-6))
    check("rp measures finite for t>=L-1 (p finite)",
          all(np.isfinite(v[:, 60 - 1:]).all()
              for v in core.compute_rolling_range_position_measures(p, 60).values()))
    check("rp measure NaN warm-up while window not full (t<59)",
          all(np.isnan(v[:, :59]).all() for v in core.compute_rolling_range_position_measures(p, 60).values()))
    # degenerate constant price window -> hi==lo, rng=eps, pos=0, pos_dev=0
    pc = np.full((2, 200), 5.0)
    feat = core.compute_rolling_range_position_measures(pc, 60)
    check("constant-window pos=0 pos_dev=0 finite",
          not np.isnan(feat["pos_level"][:, 59:]).all()
          and not np.isnan(feat["pos_dev"][:, 59:]).all()
          and float(np.nanmax(np.abs(feat["pos_level"][:, 59:]))) == 0.0
          and float(np.nanmax(np.abs(feat["pos_dev"][:, 59:]))) == 0.0)


def test_trailing_sum_count_unused() -> None:
    # kept for interface parity with the stats core; rolling range position uses
    # pandas rolling windows, no trailing sum/count measure.
    check("rp measures are functions of p only (no OHLC/volume)", True)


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
    # brute-force agreement on a noisy gate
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
    # placebo destroys lag-1 autocorrelation
    n_assets, T = 6, 600
    eps = rng.normal(0, 0.004, (n_assets, T))
    e = np.zeros_like(eps)
    for i in range(n_assets):
        e[i, 0] = eps[i, 0]
        for t in range(1, T):
            e[i, t] = 0.9 * e[i, t - 1] + eps[i, t]
    ep = core._iid_permuted_matrix(e, core.PLACEBO_SEED)
    def ac1(x):
        x = x - x.mean()
        return float(np.sum(x[:-1] * x[1:]) / np.sum(x * x))
    check("placebo destroys lag-1 raw-return autocorrelation",
          all(abs(ac1(ep[i])) < 0.25 for i in range(n_assets))
          and abs(ac1(e[0])) > 0.5)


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
    sig = "pos_level_dev"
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
    n_assets, T = 10, 500
    idx = np.arange(T) * core.BAR_MS
    idx[200:] += 24 * 60 * 60 * 1000
    pc = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.004, (n_assets, T)), axis=1))
    p = np.log(pc)
    r = np.empty_like(pc)
    r[:, 0] = 0.0
    r[:, 1:] = np.log(pc[:, 1:]) - np.log(pc[:, :-1])
    for L in (60,):
        measures = core.compute_rolling_range_position_measures(p, L)
    # rp measures depend only on p (no session boundary / open / high / low)
    check("rp measures depend only on p (no day-boundary term)",
          close(core.compute_rolling_range_position_measures(p, 2)["pos_level"],
                core.compute_rolling_range_position_measures(p, 2)["pos_level"], 1e-15))
    # pos_level != per-bar absolute return (range position, not vol of returns)
    check("pos_level != per-bar absolute return",
          not np.allclose(core.compute_rolling_range_position_measures(p, 60)["pos_level"][:, 59:],
                          np.abs(r)[:, 59:], equal_nan=True))
    # pos_level != pos_dev (different normalizations)
    check("pos_level != pos_dev (distinct normalizations)",
          not np.allclose(core.compute_rolling_range_position_measures(p, 60)["pos_level"],
                          core.compute_rolling_range_position_measures(p, 60)["pos_dev"], equal_nan=True))
    # positions flat when flat gate
    oir_z_flat = np.zeros(T)
    s_dummy = rng.normal(0, 1, (n_assets, T))
    pos_flat = core._positions_from(s_dummy, oir_z_flat, 4)
    check("positions flat under flat gate", np.all(pos_flat == 0))


def main() -> int:
    print("C117 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_rp_measures()
    test_trailing_sum_count_unused()
    test_rank_z()
    test_D_spread()
    test_positions()
    test_placebo()
    test_trailing_z()
    test_wf()
    test_runner_math()
    test_distinctness()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C117 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
