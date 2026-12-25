#!/usr/bin/env python3
"""C82 selftest: pre-registered grid arithmetic, causal intraday close-to-low
ratio construction (brute-force trailing-min equality), scoring/positions,
placebo permutation sanity, NaN/warm-up policy, determinism, and kernel
distinctness vs C81 cross-sectional intraday close-to-high ratio deviation mean
reversion, C80 cross-sectional intraday drawdown-depth-from-running-peak mean
reversion, C79 cross-sectional intraday TWAP-deviation mean reversion, C78
cross-sectional sign-run-length deviation mean reversion, C77 cross-sectional
lag-1 sign-continuation deviation mean reversion, C76 market-model beta-neutral
residual-RETURN mean reversion, C75 rolling linear-detrend residual mean reversion,
C74 within-asset rolling min/max range-position mean reversion, C73 rolling
realized-volatility-deviation mean reversion, C72 price-level decile-rank-deviation
mean reversion, C71 price-level median-deviation mean reversion, C70 tail-risk/
ES-spread, C69 copula tail-dep, C68 rolling dynamic-hedge-ratio residual
(cointegration), C67 rolling higher-moment, C66 volatility-scaled time-series
momentum/reversal, C65 autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag.

NOTE: the C70 panel carries perp_close only (no separate low field), so the
causal low_i[t,L] is the trailing running minimum of perp_close over
[t-L+1,t].  l2c = close/min close is bounded in [1, inf) and is NOT the C80
drawdown depth close/peak - 1 (<=0); z(l2c) is a genuinely distinct
low-side ratio statistic from C80's peak-side depth.

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c82_l2c_features.py"
RUNNER = ROOT / "scripts" / "run_c82_l2c_xsec_oos.py"
C81_BUILDER = ROOT / "scripts" / "build_c81_h2c_features.py"
C80_BUILDER = ROOT / "scripts" / "build_c80_mdd_features.py"
C79_BUILDER = ROOT / "scripts" / "build_c79_twap_features.py"
C78_BUILDER = ROOT / "scripts" / "build_c78_srl_features.py"
C77_BUILDER = ROOT / "scripts" / "build_c77_signac_features.py"
C76_BUILDER = ROOT / "scripts" / "build_c76_marketmodel_features.py"
C75_BUILDER = ROOT / "scripts" / "build_c75_detrend_features.py"
C74_BUILDER = ROOT / "scripts" / "build_c74_rangepos_features.py"
C73_BUILDER = ROOT / "scripts" / "build_c73_vol_features.py"
C72_BUILDER = ROOT / "scripts" / "build_c72_rankdev_features.py"
C71_BUILDER = ROOT / "scripts" / "build_c71_leveldev_features.py"
C70_BUILDER = ROOT / "scripts" / "build_c70_tailrisk_features.py"
C69_BUILDER = ROOT / "scripts" / "build_c69_copula_taildep_features.py"
C68_BUILDER = ROOT / "scripts" / "build_c68_cointegration_features.py"
C67_BUILDER = ROOT / "scripts" / "build_c67_highermoment_features.py"
C66_BUILDER = ROOT / "scripts" / "build_c66_tsmom_features.py"
C65_BUILDER = ROOT / "scripts" / "build_c65_autocorr_features.py"
C64_BUILDER = ROOT / "scripts" / "build_c64_leadlag_features.py"


def _load(path: Path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = _load(BUILDER, "c82_build")
r = _load(RUNNER, "c82_runner")
c81b = _load(C81_BUILDER, "c81_build_selftest")
c80b = _load(C80_BUILDER, "c80_build_selftest")


def _rolling_mean_std(x: np.ndarray, L: int) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(x, dtype=np.float64)
    T = len(x)
    mean = np.full(T, np.nan, dtype=np.float64)
    std = np.full(T, np.nan, dtype=np.float64)
    if T < L:
        return mean, std
    xf = np.where(np.isfinite(x), x, 0.0)
    fin = np.isfinite(x).astype(np.float64)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cs2 = np.concatenate([[0.0], np.cumsum(xf * xf)])
    cfn = np.concatenate([[0.0], np.cumsum(fin)])
    for t in range(L - 1, T):
        s = cs[t + 1] - cs[t + 1 - L]
        s2 = cs2[t + 1] - cs2[t + 1 - L]
        cnt = cfn[t + 1] - cfn[t + 1 - L]
        if cnt > 0:
            m = s / cnt
            v = s2 / cnt - m * m
            mean[t] = m
            std[t] = np.sqrt(max(v, 0.0))
    return mean, std


def _min_bruteforce(close: np.ndarray, L: int) -> np.ndarray:
    """Explicit per-bar causal trailing min of close over L (asset 0)."""
    close = np.asarray(close, dtype=float)
    out = np.full(len(close), np.nan, dtype=float)
    for t in range(L - 1, len(close)):
        out[t] = float(np.min(close[t - L + 1:t + 1]))
    return out


def _min_vec(close: np.ndarray, L: int) -> np.ndarray:
    return b.causal_trailing_min_mat(np.asarray(close, dtype=float)[None, :], L)[0]


def _l2c_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C82 l2c for one asset: close/low where low is causal trailing min
    over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    low = _min_vec(close, L)
    return close / low


def _l2c_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C82 l2c_z for one asset: causal trailing min low, l2c=close/low, then
    causal trailing z of l2c over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    low = _min_vec(close, L)
    l2c = close / low
    m, sd = _rolling_mean_std(l2c, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (l2c - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _h2c_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C81 h2c_z for one asset: causal trailing max high, h2c=close/high, then
    causal trailing z of h2c over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    high = c81b.causal_trailing_max_mat(np.asarray(close, dtype=float)[None, :], L)[0]
    h2c = close / high
    m, sd = _rolling_mean_std(h2c, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (h2c - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _mdd_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C80 mdd_z for one asset: causal trailing max peak, d=close/peak-1, then
    causal trailing z of d over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    peak = c80b.causal_trailing_max_mat(np.asarray(close, dtype=float)[None, :], L)[0]
    d = close / peak - 1.0
    m, sd = _rolling_mean_std(d, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _twap_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C79 twap_z for one asset: causal trailing mean of log_price over L, d,
    then causal trailing z of d over L.  Asset 0 returned."""
    c79 = _load(C79_BUILDER, "c79_build_selftest")
    lp = np.log(np.asarray(P, dtype=float))
    twap = c79.causal_trailing_mean(lp[0][None, :], L)[0]
    d = lp[0] - twap
    m, sd = _rolling_mean_std(d, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _l_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C78 srl_z for one asset: causal sign-run-length l_i from log_price_i,
    then causal trailing z of l over L.  Asset 0 returned."""
    c78 = _load(C78_BUILDER, "c78_build_selftest")
    lp = np.log(np.asarray(P, dtype=float))
    r = np.full_like(lp, np.nan)
    r[:, 1:] = np.diff(lp, axis=1)
    s = np.sign(r)
    l = c78.sign_run_length(s)
    m, sd = _rolling_mean_std(l[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (l[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _sa_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C77 sa_z for one asset: lag-1 sign-continuation q_i from log_price_i,
    then causal trailing z of q over L.  Asset 0 returned."""
    c77 = _load(C77_BUILDER, "c77_build_selftest")
    q = c77.sign_continuation(np.log(np.asarray(P, dtype=float)))[0]
    m, sd = _rolling_mean_std(q, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (q - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _mm_z_from_prices(P: np.ndarray, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C76 mz_z for one asset: causal market-model beta-neutral residual return e_i
    (window W, expanding min MW) from log_price_i, then causal trailing z of e
    over L.  Asset 0 returned."""
    c76 = _load(C76_BUILDER, "c76_build_selftest")
    _, e = c76.rolling_beta_residual(np.log(np.asarray(P, dtype=float)), RW, MW)
    m, sd = _rolling_mean_std(e[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (e[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _detrend_z_from_prices(P: np.ndarray, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C75 dt_z for one asset: causal trailing OLS residual r_i (window W,
    expanding min MW) of log_price_i on time, then causal trailing z of r over L.
    Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    c75 = _load(C75_BUILDER, "c75_build_selftest")
    rv = c75.rolling_linear_detrend(lp, RW, MW)
    m, sd = _rolling_mean_std(rv[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (rv[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _range_pos_z_from_prices(P: np.ndarray, L: int, RW: int = 240) -> np.ndarray:
    """C74 rangepos for one asset: r_i = normalized position of log_price_i
    inside its causal trailing RW-bar min/max envelope (clipped [0,1], degenerate
    envelope -> 0.5), then causal trailing z of r over L.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    s = pd.Series(lp[0])
    roll_min = s.rolling(RW, min_periods=1).min()
    roll_max = s.rolling(RW, min_periods=1).max()
    denom = roll_max - roll_min
    rv = ((s - roll_min) / denom.where(denom > 0)).clip(0.0, 1.0)
    rv = rv.where(np.isfinite(rv), 0.5).to_numpy()
    m, sd = _rolling_mean_std(rv, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (rv - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _rolling_vol_z_from_prices(P: np.ndarray, L: int, VW: int = 240) -> np.ndarray:
    """C73 voldev for one asset: r = causal rolling std of log returns over VW
    bars, then causal trailing z of r over L.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    rets = np.diff(lp[0])
    vol = np.full(len(rets), np.nan, dtype=np.float64)
    for t in range(VW - 1, len(rets)):
        vol[t] = np.std(rets[t - VW + 1:t + 1], ddof=1)
    vol = np.concatenate([[np.nan], vol])
    vol = np.where(np.isfinite(vol), vol, 0.0)
    m, sd = _rolling_mean_std(vol, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (vol - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _decile_rank_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C72 rankdev for one asset: r_i = decile_rank_i - mean_j(decile_rank_j),
    then causal trailing z of r over L.  Asset 0 returned."""
    n_assets = P.shape[0]
    T = P.shape[1]
    order = np.argsort(P, axis=0, kind="mergesort")
    ranks = np.empty((n_assets, T), dtype=np.float64)
    for t in range(T):
        ranks[order[:, t], t] = np.arange(n_assets, dtype=np.float64)
    nf = float(n_assets)
    decile = np.floor(ranks * 10.0 / nf)
    decile = np.clip(decile, 0.0, 9.0)
    rv = decile - np.mean(decile, axis=0, keepdims=True)
    m, sd = _rolling_mean_std(rv[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (rv[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _level_dev_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C71 level_dev for one asset: d_i = p_i - median_j(p_j), then causal trailing
    z of d over L.  Asset 0 returned."""
    d = P - np.median(P, axis=0, keepdims=True)
    d = d[0] - np.median(P, axis=0)
    m, sd = _rolling_mean_std(d, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def main() -> int:
    global c78, c76, c75
    c78 = _load(C78_BUILDER, "c78_build_selftest")
    c76 = _load(C76_BUILDER, "c76_build_selftest")
    c75 = _load(C75_BUILDER, "c75_build_selftest")
    c70b = _load(C70_BUILDER, "c70_build_selftest")
    c69b = _load(C69_BUILDER, "c69_build_selftest")
    c68b = _load(C68_BUILDER, "c68_build_selftest")
    c67b = _load(C67_BUILDER, "c67_build_selftest")
    c66 = _load(C66_BUILDER, "c66_build_selftest")
    c65 = _load(C65_BUILDER, "c65_build_selftest")
    c64 = _load(C64_BUILDER, "c64_build_selftest")

    # ---- grid arithmetic ----
    expected = (len(r.SIGNALS) * len(r.LOOKBACKS) * len(r.REBALANCES)
                * len(r.FEES) * len(r.SLIPS) * len(r.COST_VARIANTS))
    assert expected == 2592 == r.N_TRIALS, (expected, r.N_TRIALS)
    combos = {(s, L, H, f, sl, cv)
              for s in r.SIGNALS
              for L in r.LOOKBACKS
              for H in r.REBALANCES
              for f in r.FEES
              for sl in r.SLIPS
              for cv in r.COST_VARIANTS}
    assert len(combos) == 2592
    assert len(r.SIGNALS) == 8
    assert set(r.SIGNALS) == {"l2c_z_real", "l2c_abs_dev_real", "l2c_volnorm_real",
                              "l2c_rel_real", "l2c_z_placebo", "l2c_abs_dev_placebo",
                              "l2c_volnorm_placebo", "l2c_rel_placebo"}, r.SIGNALS
    assert all(s.endswith(("_real", "_placebo")) for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.REAL_SIGNALS) & set(r.PLACEBO_SIGNALS)), (r.REAL_SIGNALS, r.PLACEBO_SIGNALS)
    assert set(r.SIGNALS) == set(r.REAL_SIGNALS) | set(r.PLACEBO_SIGNALS)
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.REAL_SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == {"l2c_z", "l2c_abs_dev", "l2c_volnorm", "l2c_rel"}
    forbidden = ("twap_", "twap_dev", "srl_", "sign_run", "runlength", "sa_", "autocorr",
                 "hurst", "dfa", "efficiency", "entropy", "rl_u", "voldown",
                 "variance_ratio", "mse", "leadlag", "ll_", "dma", "hfd", "bds",
                 "cd_", "rv_", "copula", "lambda", "lam_", "u_", "es_", "asym",
                 "spread_", "level_", "rank", "decile", "vol_", "rp_", "dt_",
                 "mz_", "mdd_", "h2c_", "high_", "drawdown", "peak", "close_to_high")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.PLACEBO_SEED == 20261710
    assert b.SIGNALS_DEV == ("l2c_z_real", "l2c_abs_dev_real",
                             "l2c_volnorm_real", "l2c_rel_real")
    assert b.SIGNALS_PLACEBO == ("l2c_z_placebo", "l2c_abs_dev_placebo",
                                 "l2c_volnorm_placebo", "l2c_rel_placebo")
    assert b.LOOKBACKS == (60, 120, 240, 480, 960, 1920)
    assert list(b.FEATURE_KEYS) == [f"l2c_real_L{L}" for L in b.LOOKBACKS]
    print("[C82 selftest] grid 2592 / 8 DEV close-to-low-ratio signals / "
          "4 placebo / seed 20261710 / lookbacks OK")

    # ---- causal trailing running-min (low): vectorized vs explicit brute force ----
    rng0 = np.random.default_rng(20261710)
    close_syn = 100.0 + np.cumsum(rng0.normal(0.0, 0.0025, size=(3, 3000)), axis=1)
    close_syn = np.abs(close_syn) + 1.0  # strictly positive closes
    for L in (60, 120, 240):
        got = b.causal_trailing_min_mat(close_syn, L)
        ref = np.full_like(close_syn, np.nan)
        for t in range(L - 1, close_syn.shape[1]):
            ref[:, t] = np.min(close_syn[:, t - L + 1:t + 1], axis=1)
        assert np.allclose(got[:, L - 1:], ref[:, L - 1:], rtol=0, atol=1e-10)
        assert np.all(np.isnan(got[:, :L - 1]))
        assert np.isfinite(got[:, L - 1:]).all()
    print("[C82 selftest] causal trailing running-min (low) brute-force equality + warmup NaN OK")

    # ---- l2c_real: close/low, NaN only for t<L-1, >= 1 ----
    l2c = _l2c_from_prices(close_syn, 240)
    assert np.all(np.isnan(l2c[:239])) and np.isfinite(l2c[239:]).all()
    ref_l2c = close_syn[0] / _min_bruteforce(close_syn[0], 240)
    assert np.max(np.abs(l2c[239:] - ref_l2c[239:])) < 1e-10
    # l2c bounded in [1, inf)
    finite_l2c = l2c[np.isfinite(l2c)]
    assert (finite_l2c >= 1.0).all() and (finite_l2c < np.inf).all()
    print("[C82 selftest] l2c_real warmup NaN-only + brute-force equality + [1,inf) bound OK")

    # ---- l2c vs C80 mdd: distinct low-side ratio vs peak-side depth ----
    l2c_z = _l2c_z_from_prices(close_syn, 240)
    mdd_z = _mdd_z_from_prices(close_syn, 240)
    both = np.isfinite(l2c_z) & np.isfinite(mdd_z)
    max_diff = float(np.max(np.abs(l2c_z[both] - mdd_z[both]))) if both.any() else 0.0
    assert max_diff > 1e-6, (max_diff,)
    print(f"[C82 selftest] l2c_z distinct from C80 mdd_z (max_diff={max_diff:.6f}; "
          f"l2c=close/min>=1 vs C80 d=close/peak-1<=0)")

    # ---- build_scores_for_L: 8 signals at one L, deterministic, finite ----
    n_assets, T = 4, 4000
    rng2 = np.random.default_rng(20261707)
    synth = 100.0 + np.cumsum(rng2.normal(0.0, 0.0025, size=(n_assets, T)), axis=1)
    synth = np.abs(synth) + 1.0
    synth[:, 1:] += 0.10 * synth[:, :-1]
    bucket = (np.arange(T) // 300) % (7 * 288)
    close_syn2 = synth
    l2c_real = close_syn2 / b.causal_trailing_min_mat(close_syn2, 60)
    l2c_plc = r.iid_permute_l2c(l2c_real, r.PLACEBO_SEED, 60)
    panels = r.build_scores_for_L(l2c_real, l2c_plc, bucket, 60)
    assert len(panels) == 8, len(panels)
    for key, v in panels.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    panels2 = r.build_scores_for_L(l2c_real, l2c_plc, bucket, 60)
    for key in panels:
        assert np.array_equal(panels[key], panels2[key], equal_nan=True), key
    print("[C82 selftest] build_scores_for_L 8 panels / determinism OK")

    # ---- build_all_scores: 8 signals x 6 lookbacks = 48 panels ----
    features_real = {L: close_syn2 / b.causal_trailing_min_mat(close_syn2, L)
                     for L in r.LOOKBACKS}
    scores = r.build_all_scores(features_real, bucket)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48, len(scores)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_all_scores(features_real, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("l2c_z_real", 60)], r.FRAC, n_assets)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()
    print("[C82 selftest] build_all_scores 48 panels / positions / determinism OK")

    # ---- iid-permuted placebo sanity: preserves finite multiset + NaN pattern ----
    h = close_syn2 / b.causal_trailing_min_mat(close_syn2, 240)
    plc = r.iid_permute_l2c(h, r.PLACEBO_SEED, 240)
    for i in range(h.shape[0]):
        fin = np.isfinite(h[i])
        assert np.array_equal(np.isnan(plc[i]), ~fin)
        assert np.array_equal(np.sort(h[i][fin]), np.sort(plc[i][fin]))
    assert not np.array_equal(h, plc)
    assert np.isfinite(plc[:, 239:]).all()
    print("[C82 selftest] iid-permuted placebo preserves marginal/NaN pattern OK")

    # ---- kernel distinctness vs C81(h2c)/C80(mdd)/C79/C78/C77/C76/C75/C74/C73/C72/C71/C70/C69/C68/C67/C66/C65/C64 ----
    W = 256
    zwin = np.random.default_rng(777).normal(0.0, 0.0025, 4096)
    for _ in range(10):
        zwin[1:] += 0.4 * zwin[:-1]
    Pw = 100.0 + np.cumsum(zwin)
    Pw = np.abs(Pw) + 1.0
    Rl = np.vstack([Pw,
                    np.abs(100.0 + np.cumsum(np.random.default_rng(888).normal(0.0, 0.0025, 4096))) + 1.0,
                    np.abs(100.0 + np.cumsum(np.random.default_rng(999).normal(0.0, 0.0025, 4096))) + 1.0,
                    np.abs(100.0 + np.cumsum(np.random.default_rng(1111).normal(0.0, 0.0025, 4096))) + 1.0])
    offsets = np.asarray([
        int(np.random.default_rng((20261707, int(i))).integers(0, Rl.shape[1]))
        for i in range(Rl.shape[0])
    ], dtype=np.int64)
    c82_lz = float(np.nanmean(_l2c_z_from_prices(Rl, W)[W - 1:]))
    c81_hz = float(np.nanmean(_h2c_z_from_prices(Rl, W)[W - 1:]))
    c80_mz = float(np.nanmean(_mdd_z_from_prices(Rl, W)[W - 1:]))
    c79_tz = float(np.nanmean(_twap_z_from_prices(Rl, W)[W - 1:]))
    c78_lz = float(np.nanmean(_l_z_from_prices(Rl, W)[W - 1:]))
    c77_qz = float(np.nanmean(_sa_z_from_prices(Rl, W)[W - 1:]))
    c76_mz2 = float(np.nanmean(_mm_z_from_prices(Rl, W)[W - 1:]))
    c75_dz = float(np.nanmean(_detrend_z_from_prices(Rl, W)[W - 1:]))
    c74_rpz = float(np.nanmean(_range_pos_z_from_prices(Rl, W)[W - 1:]))
    c73_vz = float(np.nanmean(_rolling_vol_z_from_prices(Rl, W)[W - 1:]))
    c72_rd = float(np.nanmean(_decile_rank_z_from_prices(Rl, W)[W - 1:]))
    c71_ld = float(np.nanmean(_level_dev_from_prices(Rl, W)[W - 1:]))
    c70_es = float(np.nanmean(c70b._asset_task((0, Rl, offsets))[1]["es_low_05"][W - 1:]))
    c69_tail = float(np.nanmean(c69b._asset_task((0, Rl, offsets))[1]["u_mean"][W - 1:]))
    c68_rv = float(np.nanmean(
        c68b._aggregate_asset(Rl, offsets, 0, (c68b.W_LONG,))["rv_long_mean"][c68b.W_LONG - 1:]))
    c67_skew = float(np.nanmean(c67b._highermoment_bases(zwin)["skew_short"][W - 1:]))
    c67_kurt = float(np.nanmean(c67b._highermoment_bases(zwin)["kurt_long"][W - 1:]))
    tsmom2 = float(np.nanmean(c66._tsmom_bases(zwin)["mom_short"][max(c66.HORIZON_SETS["mom_short"]):]))
    ac2 = float(np.nanmean(c65._autocorr(zwin, 2, c65.W_A)[c65.W_A - 1:]))
    Xl = c64._leading_series(Rl, 2)
    ll2 = float(np.nanmean(c64._ll_score(Rl[0], Xl[0], c64.W_B)[c64.W_B - 1:]))

    assert np.isfinite(c82_lz)
    for other, name in ((c81_hz, "c81_h2c_z"),
                       (c80_mz, "c80_mdd_z"),
                       (c79_tz, "c79_twap_z"),
                       (c78_lz, "c78_sign_run_length_z"),
                       (c77_qz, "c77_sign_autocorr_z"),
                       (c76_mz2, "c76_market_model_z"),
                       (c75_dz, "c75_detrend_z"),
                       (c74_rpz, "c74_range_pos_z"),
                       (c73_vz, "c73_vol_z"),
                       (c72_rd, "c72_decile_rank_z"),
                       (c71_ld, "c71_level_dev_mediandev"),
                       (c70_es, "c70_es_low_05_tailrisk"), (c69_tail, "c69_u_mean_taildep"),
                       (c68_rv, "c68_rv_long_mean"), (c67_skew, "c67_skew_short"),
                       (c67_kurt, "c67_kurt_long"),
                       (tsmom2, "c66_mom_short"),
                       (ac2, "c65_ac_2"),
                       (ll2, "c64_ll_2")):
        assert abs(c82_lz - other) > 1e-6, (c82_lz, other, name)
    print(f"[C82 selftest] kernel distinctness: c82_l2c_z={c82_lz:.6f} "
          f"c81_h2c_z={c81_hz:.6f} c80_mdd_z={c80_mz:.6f} "
          f"c79_twap_z={c79_tz:.6f} c78_sign_run_length_z={c78_lz:.6f} "
          f"c77_sign_autocorr_z={c77_qz:.6f} c76_market_model_z={c76_mz2:.6f} "
          f"c75_detrend_z={c75_dz:.6f} c74_range_pos_z={c74_rpz:.6f} "
          f"c73_vol_z={c73_vz:.6f} c72_decile_rank_z={c72_rd:.6f} "
          f"c71_level_dev={c71_ld:.6f} c70_es_low_05={c70_es:.6f} "
          f"c69_u_mean={c69_tail:.6f} c68_rv_long_mean={c68_rv:.6f} "
          f"c67_skew_short={c67_skew:.6f} c67_kurt_long={c67_kurt:.6f} "
          f"c66_mom_short={tsmom2:.6f} c65_ac_2={ac2:.6f} c64_ll_2={ll2:.6f}")

    print("C82 SELFTEST OK: 2592-config grid, causal close-to-low-ratio scoring, brute-force "
          "trailing-min equality, placebo permutation, NaN/warm-up policy, determinism, "
          "l2c distinct from C81/C80/C79/C78/C77/C76/C75/C74/C73/C72/C71/C70/C69/C68/C67/C66/C65/C64")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())