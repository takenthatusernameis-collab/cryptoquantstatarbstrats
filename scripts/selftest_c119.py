#!/usr/bin/env python3
"""C119 selftest: pre-registered grid arithmetic, causal price-only close-only
cross-sectional close-price trailing quadratic-trend residual (curvature)
measures (p=log(close); trailing OLS quadratic fit on design [1,x,x^2] over
[t-L+1,t], x=0..L-1; e_L[t]=p[t]-quad_fit_at_t via fixed FIR kernel;
qr_raw=e, qr_abs=|e|, qr_z=e/std_e, qr_norm=e/std_p; NaN t<L-1, finite
t>=L-1, 0.0 at t=L-1 for the ratios), cross-sectional rank_z,
D=top-bottom tercile spread (FRAC=1/3), oir_z=causal trailing z over ZLB=2016,
fade/flip tercile positions scaled by gate_strength=max(|oir_z|-ENTRY_Z,0),
walk-forward 12/3/3 splits, cost arithmetic, iid-permuted placebo
(deterministic, marginal/NaN-preserving, serial destroying),
and transform distinctness (C119 quadratic-trend residual != C114
trailing-linear-trend deviation != C116 expanding-median trend deviation !=
C137 raw second-difference acceleration (campaign290 OHLC) != legacy C119
range-expansion (campaign290 OHLCV) != C115 drawdown depth != C113
trailing-mean spread != C112 level reversion != C111 gain/loss asymmetry !=
C109 realized-vol dispersion != C110 variance ratio != C108 overnight/intraday
divergence != C107 magnitude-conditioned sign reversal != C106 sign-transition
share dispersion != C98 median/MAD deviation != C93-C97 return moments).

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
import c119_quadratic_trend_residual_core as core  # noqa: E402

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
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return pos_held


def brute_quadratic_row(row: np.ndarray, L: int) -> dict:
    """Brute-force trailing OLS quadratic residual and the four measures for one
    asset row, matching the core convention (std ddof=1, min_periods=2, and
    0.0 at t=L-1 for the z/norm ratios)."""
    row = np.asarray(row, dtype=float)
    n = len(row)
    warmup = L - 1
    e = np.full(n, np.nan)
    for t in range(warmup, n):
        win = row[t - L + 1:t + 1]
        x = np.arange(L, dtype=float)
        X = np.column_stack([np.ones(L), x, x * x])
        beta, *_ = np.linalg.lstsq(X, win, rcond=None)
        e[t] = win[-1] - X[-1] @ beta
    e_std = np.full(n, np.nan)
    p_std = np.full(n, np.nan)
    # trailing std of e and of p over L (ddof=1, min_periods=2)
    e_s = pd.Series(e)
    p_s = pd.Series(row)
    e_std[:] = e_s.rolling(L, min_periods=2).std().to_numpy()
    p_std[:] = p_s.rolling(L, min_periods=2).std().to_numpy()
    qr_raw = e.copy()
    qr_abs = np.abs(e)
    with np.errstate(divide="ignore", invalid="ignore"):
        qr_z = e / (e_std + core.XS_EPS)
        qr_norm = e / (p_std + core.XS_EPS)
    if n > warmup:
        qr_z[warmup] = 0.0
        qr_norm[warmup] = 0.0
    full = np.zeros(n, dtype=bool)
    full[warmup:] = True
    return {
        "qr_raw": np.where(full, qr_raw, np.nan),
        "qr_abs": np.where(full, qr_abs, np.nan),
        "qr_z": np.where(full, qr_z, np.nan),
        "qr_norm": np.where(full, qr_norm, np.nan),
    }


def brute_quadratic_measures(p: np.ndarray, L: int) -> dict:
    p = np.asarray(p, dtype=float)
    if p.ndim == 1:
        return brute_quadratic_row(p, L)
    return {m: np.column_stack([brute_quadratic_row(p[i], L)[m] for i in range(p.shape[0])]).T
            for m in core.MEASURES}


def load_runner():
    path = ROOT / "scripts" / "run_c119_quadratic_trend_residual_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c119_runner", path)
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
    check("4 quadratic-trend residual measures exact", tuple(core.MEASURES) ==
          ("qr_raw", "qr_abs", "qr_z", "qr_norm"))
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
    check("placebo seed 20261742", core.PLACEBO_SEED == 20261742)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is close-only close-price quadratic-trend residual curvature shock MR",
          core.FAMILY ==
          "price_only_close_only_cross_sectional_close_price_"
          "quadratic_trend_residual_shock_mean_reversion")
    check("family contains quadratic_trend_residual",
          "quadratic_trend_residual" in core.FAMILY)
    check("family is NOT the C114 trailing-linear-trend deviation family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "trailing_linear_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT the C116 expanding-median trend deviation family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_"
          "expanding_median_trend_deviation_rank_shock_mean_reversion")
    check("family is NOT the C115 drawdown depth family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_close_price_drawdown_"
          "depth_rank_shock_mean_reversion")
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
    check("family is NOT the C110 variance-ratio family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_variance_ratio_"
          "rank_shock_mean_reversion")
    check("family is NOT the C109 realized-vol dispersion family",
          core.FAMILY !=
          "price_only_close_only_cross_sectional_realized_vol_dispersion_rank_"
          "shock_mean_reversion")
    check("family is NOT the C108 overnight/intraday divergence family",
          core.FAMILY !=
          "price_only_close_only_overnight_intraday_return_divergence_rank_"
          "shock_mean_reversion")
    check("family is NOT the legacy C137 raw price-acceleration family",
          core.FAMILY !=
          "price_only_cross_sectional_price_acceleration_shock_mean_reversion")
    check("family is NOT the legacy C119 range-expansion family",
          core.FAMILY !=
          "price_only_cross_sectional_intraday_range_expansion_shock_mean_reversion")
    check("family is NOT the legacy C117 return-volume divergence family",
          core.FAMILY !=
          "close_only_cross_sectional_return_volume_divergence_rank_shock_mean_reversion")


# --------------------------------------------- quadratic-trend residual measures
def test_quadratic_measures() -> None:
    rng = np.random.default_rng(55)
    n_assets, T = 4, 1200
    # log price random walk with drift (levels), meaningful curvature structure
    p = np.cumsum(rng.normal(0.0002, 0.004, (n_assets, T)), axis=1) + 10.0
    for L in (60, 240, 480):
        feat = core.compute_quadratic_trend_residual_measures(p, L)
        ref = brute_quadratic_measures(p, L)
        # qr_raw/qr_abs are the raw residual/magnitude: compare exactly to brute
        check(f"qr measure qr_raw L={L} matches brute force",
              close(feat["qr_raw"], ref["qr_raw"], 1e-9))
        check(f"qr measure qr_abs L={L} matches brute force",
              close(feat["qr_abs"], ref["qr_abs"], 1e-9))
        # qr_z/qr_norm are e/std with the core trailing-std convention (ddof=1,
        # min_periods=2, 0.0 at t=L-1); rebuild the reference from core qr_raw
        # and brute-force trailing stds to avoid dividing amplified lstsq noise.
        e_core = feat["qr_raw"]
        e_std = np.full_like(e_core, np.nan)
        p_std = np.full_like(e_core, np.nan)
        for i in range(n_assets):
            e_std[i] = pd.Series(e_core[i]).rolling(L, min_periods=2).std().to_numpy()
            p_std[i] = pd.Series(p[i]).rolling(L, min_periods=2).std().to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            ref_z = e_core / (e_std + core.XS_EPS)
            ref_norm = e_core / (p_std + core.XS_EPS)
        ref_z[:, L - 1] = 0.0
        ref_norm[:, L - 1] = 0.0
        check(f"qr measure qr_z L={L} matches e/std_e convention",
              close(feat["qr_z"], ref_z, 1e-9))
        check(f"qr measure qr_norm L={L} matches e/std_p convention",
              close(feat["qr_norm"], ref_norm, 1e-9))
    # NaN only t<L-1 (prefix), finite t>=L-1, ratios 0.0 at t=L-1
    feat60 = core.compute_quadratic_trend_residual_measures(p, 60)
    check("qr_raw finite for t>=L-1 (p finite)",
          np.isfinite(feat60["qr_raw"][:, 59:]).all())
    check("qr_raw NaN warm-up while window not full (t<59)",
          np.isnan(feat60["qr_raw"][:, :59]).all())
    check("qr_z/qr_norm are 0.0 at t=L-1 (finite warmup)",
          float(feat60["qr_z"][0, 59]) == 0.0 and float(feat60["qr_norm"][0, 59]) == 0.0)
    check("qr_z/qr_norm NaN only t<L-1",
          np.array_equal(np.isnan(feat60["qr_z"]), np.isnan(feat60["qr_raw"]))
          and np.array_equal(np.isnan(feat60["qr_norm"]), np.isnan(feat60["qr_raw"])))
    # degenerate constant price window -> e=0, qr_raw/qr_abs=0, ratios 0
    pc = np.full((2, 300), 5.0)
    featc = core.compute_quadratic_trend_residual_measures(pc, 60)
    check("constant-price qr_raw/qr_abs ~0 finite for t>=L-1",
          not np.isnan(featc["qr_raw"][:, 59:]).any()
          and float(np.nanmax(np.abs(featc["qr_raw"][:, 59:]))) < 1e-12
          and float(np.nanmax(np.abs(featc["qr_abs"][:, 59:]))) < 1e-12)


def test_warmup_invariance() -> None:
    rng = np.random.default_rng(31)
    n_assets, T = 3, 600
    p = np.cumsum(rng.normal(0, 0.004, (n_assets, T)), axis=1) + 10.0
    a = core.compute_quadratic_trend_residual_measures(p, 120)
    b = core.compute_quadratic_trend_residual_measures(p + 100.0, 120)
    c = core.compute_quadratic_trend_residual_measures(2.0 * p, 120)
    # All four measures are invariant to a constant shift of p (the quadratic
    # fit absorbs the constant; std is shift-invariant).  qr_raw/qr_abs are
    # scale-variant (they scale with p); qr_z/qr_norm are scale-invariant
    # (ratios of e to a scale of p).
    check("qr_raw invariant to constant shift of p", close(a["qr_raw"], b["qr_raw"], 1e-9))
    check("qr_abs invariant to constant shift of p", close(a["qr_abs"], b["qr_abs"], 1e-9))
    check("qr_z invariant to constant shift of p", close(a["qr_z"], b["qr_z"], 1e-9))
    check("qr_norm invariant to constant shift of p", close(a["qr_norm"], b["qr_norm"], 1e-9))
    check("qr_raw scale-variant (p*2 != p)",
          not close(a["qr_raw"], c["qr_raw"], 1e-9))
    check("qr_abs scale-variant (p*2 != p)",
          not close(a["qr_abs"], c["qr_abs"], 1e-9))
    check("qr_z scale-invariant (p*2 == p)", _scale_inv(a["qr_z"], c["qr_z"], a["qr_raw"], 120))
    check("qr_norm scale-invariant (p*2 == p)", _scale_inv(a["qr_norm"], c["qr_norm"], a["qr_raw"], 120))


def _scale_inv(x2: np.ndarray, x1: np.ndarray, e_ref: np.ndarray, L: int,
               tol: float = 1e-6) -> bool:
    """Scale-invariance check masked to bars with non-degenerate residual scale
    (std of e over the lookback > tol), where the numerical eps guard does not
    dominate; the t=L-1 zeros and tiny-std bars are excluded."""
    e_std = np.full_like(e_ref, np.nan)
    for i in range(e_ref.shape[0]):
        e_std[i] = pd.Series(e_ref[i]).rolling(L, min_periods=2).std().to_numpy()
    m = np.isfinite(x1) & np.isfinite(x2) & (e_std > 1e-6)
    if not m.any():
        return False
    return bool(np.allclose(x1[m], x2[m], rtol=tol, atol=1e-12, equal_nan=True))


def test_kernel() -> None:
    # fixed FIR kernel reproduces the naive last-bar quadratic residual
    rng = np.random.default_rng(41)
    p = rng.normal(0, 1, (2, 300))
    for L in (60, 240):
        w = core._quadratic_residual_kernel(L)
        check(f"kernel length L={L}", len(w) == L)
        conv = np.convolve(p[0], w[::-1], mode="valid")
        e = np.full(300, np.nan)
        e[L - 1:] = conv
        # naive
        en = np.full(300, np.nan)
        for t in range(L - 1, 300):
            win = p[0, t - L + 1:t + 1]
            x = np.arange(L, dtype=float)
            X = np.column_stack([np.ones(L), x, x * x])
            beta, *_ = np.linalg.lstsq(X, win, rcond=None)
            en[t] = win[-1] - X[-1] @ beta
        check(f"kernel == naive quadratic residual L={L}", close(e, en, 1e-10))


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
    oir_z = np.full(T, 2.0)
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
    # placebo destroys lag-1 autocorrelation of the price path -> destroys
    # quadratic-trend / serial structure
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
    check("placebo destroys lag-1 price autocorrelation",
          all(abs(ac1(ep[i])) < 0.25 for i in range(n_assets))
          and abs(ac1(e[0])) > 0.5)
    # placebo price path yields finite qr measures (no new NaN pattern)
    q_orig = core.compute_quadratic_trend_residual_measures(e, 60)
    q_plc = core.compute_quadratic_trend_residual_measures(ep, 60)
    check("placebo qr_raw NaN pattern matches original",
          np.array_equal(np.isnan(q_plc["qr_raw"]), np.isnan(q_orig["qr_raw"])))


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
    sig = "qr_raw_dev"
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
    L = 60
    feat = core.compute_quadratic_trend_residual_measures(p, L)
    # qr_raw != naive linear-trend residual (C114): linear detrend differs from quadratic
    e_lin = np.full(T, np.nan)
    for t in range(L - 1, T):
        win = p[0, t - L + 1:t + 1]
        x = np.arange(L, dtype=float)
        X = np.column_stack([np.ones(L), x])
        beta, *_ = np.linalg.lstsq(X, win, rcond=None)
        e_lin[t] = win[-1] - X[-1] @ beta
    check("qr_raw != linear-trend residual (C114)",
          not np.allclose(feat["qr_raw"][0, L - 1:], e_lin[L - 1:], equal_nan=True, atol=1e-9))
    # qr_raw != naive second difference (C137 raw acceleration) at aligned bars
    e2 = np.full(T, np.nan)
    d = np.diff(p[0])
    e2[2:] = np.diff(d)
    check("qr_raw != raw second difference (C137)",
          not np.allclose(feat["qr_raw"][0, 2:], e2[2:], equal_nan=True, atol=1e-9))
    # measures depend only on p (recompute is deterministic and p-only)
    check("qr measures depend only on p (deterministic)",
          close(core.compute_quadratic_trend_residual_measures(p, 60)["qr_raw"],
                feat["qr_raw"], 1e-15))
    # positions flat when flat gate
    oir_z_flat = np.zeros(T)
    s_dummy = rng.normal(0, 1, (n_assets, T))
    pos_flat = core._positions_from(s_dummy, oir_z_flat, 4)
    check("positions flat under flat gate", np.all(pos_flat == 0))


def main() -> int:
    print("C119 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_quadratic_measures()
    test_warmup_invariance()
    test_kernel()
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
    print("C119 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())