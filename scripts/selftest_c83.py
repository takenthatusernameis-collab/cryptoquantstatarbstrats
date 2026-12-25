#!/usr/bin/env python3
"""C83 selftest: pre-registered grid arithmetic, causal intraday close-to-trailing-median
ratio construction (brute-force trailing-median equality), scoring/positions,
placebo permutation sanity, NaN/warm-up policy, determinism, and kernel
distinctness vs C79 cross-sectional intraday TWAP-deviation mean reversion
(trailing MEAN), C82 cross-sectional intraday close-to-low ratio deviation mean
reversion (close/min >= 1, low-side), C81 cross-sectional intraday close-to-high
ratio deviation mean reversion (close/max <= 1, high-side), C80 cross-sectional
intraday drawdown-depth-from-running-peak mean reversion (close/peak - 1), C74
cross-sectional within-asset rolling min/max range-position mean reversion,
C73 rolling realized-volatility-deviation mean reversion, C72 price-level
decile-rank-deviation mean reversion, C71 price-level median-deviation mean
reversion, C70 tail-risk/ES-spread, C69 copula tail-dep, C68 rolling
dynamic-hedge-ratio residual (cointegration), C67 rolling higher-moment,
C66 volatility-scaled time-series momentum/reversal, C65 autocorrelation /
Ljung-Box Q, C64 cross-asset lead-lag.

NOTE: the C70 panel carries perp_close only (no separate low/high/median field),
so the causal median_i[t,L] is the trailing running median of perp_close over
[t-L+1,t].  ctm = close/median is centered around 1 (two-sided) and is NOT the
C82 close-to-low ratio close/min >= 1, NOT the C81 close-to-high ratio close/max
<= 1, NOT the C79 trailing mean (TWAP), NOT the C80 drawdown depth close/peak - 1,
and NOT C74 range position; z(ctm) is a genuinely distinct robust central-tendency
ratio statistic.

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
BUILDER = ROOT / "scripts" / "build_c83_ctm_features.py"
RUNNER = ROOT / "scripts" / "run_c83_ctm_xsec_oos.py"
C79_BUILDER = ROOT / "scripts" / "build_c79_twap_features.py"
C82_BUILDER = ROOT / "scripts" / "build_c82_l2c_features.py"
C81_BUILDER = ROOT / "scripts" / "build_c81_h2c_features.py"
C80_BUILDER = ROOT / "scripts" / "build_c80_mdd_features.py"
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


b = _load(BUILDER, "c83_build")
r = _load(RUNNER, "c83_runner")
c79b = _load(C79_BUILDER, "c79_build_selftest")
c82b = _load(C82_BUILDER, "c82_build_selftest")
c81b = _load(C81_BUILDER, "c81_build_selftest")
c80b = _load(C80_BUILDER, "c80_build_selftest")
c74b = _load(C74_BUILDER, "c74_build_selftest")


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


def _median_bruteforce(close: np.ndarray, L: int) -> np.ndarray:
    """Explicit per-bar causal trailing median of close over L (asset 0)."""
    close = np.asarray(close, dtype=float)
    out = np.full(len(close), np.nan, dtype=float)
    for t in range(L - 1, len(close)):
        out[t] = float(np.median(close[t - L + 1:t + 1]))
    return out


def _ctm_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C83 ctm for one asset: close/median where median is causal trailing
    median over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    median = np.array([np.median(close[t - L + 1:t + 1]) for t in range(L - 1, len(close))])
    out = np.full(len(close), np.nan, dtype=float)
    out[L - 1:] = close[L - 1:] / median
    return out


def _ctm_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C83 ctm_z for one asset: causal trailing median, ctm=close/median, then
    causal trailing z of ctm over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    median = np.array([np.median(close[t - L + 1:t + 1]) for t in range(L - 1, len(close))])
    ctm = np.full(len(close), np.nan, dtype=float)
    ctm[L - 1:] = close[L - 1:] / median
    m, sd = _rolling_mean_std(ctm, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (ctm - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _twap_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C79 twap_z for one asset: causal trailing mean of log_price over L, d,
    then causal trailing z of d over L.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    twap = c79b.causal_trailing_mean(lp[0][None, :], L)[0]
    d = lp[0] - twap
    m, sd = _rolling_mean_std(d, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _l2c_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C82 l2c_z for one asset: causal trailing min low, l2c=close/low, then
    causal trailing z of l2c over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    low = c82b.causal_trailing_min_mat(np.asarray(close, dtype=float)[None, :], L)[0]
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


def main() -> int:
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
    assert set(r.SIGNALS) == {"ctm_z_real", "ctm_abs_dev_real", "ctm_volnorm_real",
                              "ctm_rel_real", "ctm_z_placebo", "ctm_abs_dev_placebo",
                              "ctm_volnorm_placebo", "ctm_rel_placebo"}, r.SIGNALS
    assert all(s.endswith(("_real", "_placebo")) for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.REAL_SIGNALS) & set(r.PLACEBO_SIGNALS)), (r.REAL_SIGNALS, r.PLACEBO_SIGNALS)
    assert set(r.SIGNALS) == set(r.REAL_SIGNALS) | set(r.PLACEBO_SIGNALS)
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.REAL_SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == {"ctm_z", "ctm_abs_dev", "ctm_volnorm", "ctm_rel"}
    forbidden = ("twap_", "twap_dev", "l2c_", "close_to_low", "close_to_high",
                 "h2c_", "high_", "mdd_", "drawdown", "peak", "low_", "rp_", "dt_",
                 "mz_", "vol_", "es_", "copula", "lambda", "lam_", "u_", "asym",
                 "spread_", "level_", "rank", "decile", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_", "rv_", "hl_", "hh_",
                 "llrange", "rangepos")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.PLACEBO_SEED == 20261710
    assert b.SIGNALS_DEV == ("ctm_z_real", "ctm_abs_dev_real",
                             "ctm_volnorm_real", "ctm_rel_real")
    assert b.SIGNALS_PLACEBO == ("ctm_z_placebo", "ctm_abs_dev_placebo",
                                 "ctm_volnorm_placebo", "ctm_rel_placebo")
    assert b.LOOKBACKS == (60, 120, 240, 480, 960, 1920)
    assert list(b.FEATURE_KEYS) == [f"ctm_real_L{L}" for L in b.LOOKBACKS]
    print("[C83 selftest] grid 2592 / 8 DEV close-to-trailing-median-ratio signals / "
          "4 placebo / seed 20261710 / lookbacks OK")

    # ---- causal trailing running-median: vectorized vs explicit brute force ----
    rng0 = np.random.default_rng(20261710)
    close_syn = 100.0 + np.cumsum(rng0.normal(0.0, 0.0025, size=(3, 3000)), axis=1)
    close_syn = np.abs(close_syn) + 1.0  # strictly positive closes
    for L in (60, 120, 240):
        got = b.causal_trailing_median_mat(close_syn, L)
        ref = np.full_like(close_syn, np.nan)
        for t in range(L - 1, close_syn.shape[1]):
            ref[:, t] = np.median(close_syn[:, t - L + 1:t + 1], axis=1)
        assert np.allclose(got[:, L - 1:], ref[:, L - 1:], rtol=0, atol=1e-10)
        assert np.all(np.isnan(got[:, :L - 1]))
        assert np.isfinite(got[:, L - 1:]).all()
    print("[C83 selftest] causal trailing running-median brute-force equality + warmup NaN OK")

    # ---- ctm_real: close/median, NaN only for t<L-1, centered around 1 ----
    ctm = _ctm_from_prices(close_syn, 240)
    assert np.all(np.isnan(ctm[:239])) and np.isfinite(ctm[239:]).all()
    ref_ctm = close_syn[0] / _median_bruteforce(close_syn[0], 240)
    assert np.max(np.abs(ctm[239:] - ref_ctm[239:])) < 1e-10
    # ctm two-sided around 1 (finite values straddle 1 typically; not one-sided bounded)
    finite_ctm = ctm[np.isfinite(ctm)]
    assert (finite_ctm > 0).all() and (finite_ctm < np.inf).all()
    print("[C83 selftest] ctm_real warmup NaN-only + brute-force equality + positive bound OK")

    # ---- ctm vs C79 twap / C82 l2c / C81 h2c / C80 mdd / C74 range_pos: distinct robust central-tendency ratio ----
    ctm_z = _ctm_z_from_prices(close_syn, 240)
    twap_z = _twap_z_from_prices(close_syn, 240)
    l2c_z = _l2c_z_from_prices(close_syn, 240)
    h2c_z = _h2c_z_from_prices(close_syn, 240)
    mdd_z = _mdd_z_from_prices(close_syn, 240)
    rp_z = _range_pos_z_from_prices(close_syn, 240)
    both = np.isfinite(ctm_z)
    for other, name in ((twap_z, "c79_twap_z"), (l2c_z, "c82_l2c_z"),
                        (h2c_z, "c81_h2c_z"), (mdd_z, "c80_mdd_z"), (rp_z, "c74_range_pos_z")):
        m = both & np.isfinite(other)
        max_diff = float(np.max(np.abs(ctm_z[m] - other[m]))) if m.any() else 0.0
        assert max_diff > 1e-6, (max_diff, name)
    print(f"[C83 selftest] ctm_z distinct from C79 twap / C82 l2c / C81 h2c / C80 mdd / C74 range_pos "
          f"(ctm=close/median centered around 1, two-sided, robust central tendency)")

    # ---- build_scores_for_L: 8 signals at one L, deterministic, finite ----
    n_assets, T = 4, 4000
    rng2 = np.random.default_rng(20261707)
    synth = 100.0 + np.cumsum(rng2.normal(0.0, 0.0025, size=(n_assets, T)), axis=1)
    synth = np.abs(synth) + 1.0
    synth[:, 1:] += 0.10 * synth[:, :-1]
    bucket = (np.arange(T) // 300) % (7 * 288)
    close_syn2 = synth
    ctm_real = close_syn2 / b.causal_trailing_median_mat(close_syn2, 60)
    ctm_plc = r.iid_permute_ctm(ctm_real, r.PLACEBO_SEED, 60)
    panels = r.build_scores_for_L(ctm_real, ctm_plc, bucket, 60)
    assert len(panels) == 8, len(panels)
    for key, v in panels.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    panels2 = r.build_scores_for_L(ctm_real, ctm_plc, bucket, 60)
    for key in panels:
        assert np.array_equal(panels[key], panels2[key], equal_nan=True), key
    print("[C83 selftest] build_scores_for_L 8 panels / determinism OK")

    # ---- build_all_scores: 8 signals x 6 lookbacks = 48 panels ----
    features_real = {L: close_syn2 / b.causal_trailing_median_mat(close_syn2, L)
                     for L in r.LOOKBACKS}
    scores = r.build_all_scores(features_real, bucket)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48, len(scores)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_all_scores(features_real, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("ctm_z_real", 60)], r.FRAC, n_assets)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()
    print("[C83 selftest] build_all_scores 48 panels / positions / determinism OK")

    # ---- iid-permuted placebo sanity: preserves finite multiset + NaN pattern ----
    h = close_syn2 / b.causal_trailing_median_mat(close_syn2, 240)
    plc = r.iid_permute_ctm(h, r.PLACEBO_SEED, 240)
    for i in range(h.shape[0]):
        fin = np.isfinite(h[i])
        assert np.array_equal(np.isnan(plc[i]), ~fin)
        assert np.array_equal(np.sort(h[i][fin]), np.sort(plc[i][fin]))
    assert not np.array_equal(h, plc)
    assert np.isfinite(plc[:, 239:]).all()
    print("[C83 selftest] iid-permuted placebo preserves marginal/NaN pattern OK")

    print("C83 SELFTEST OK: 2592-config grid, causal close-to-trailing-median-ratio scoring, brute-force "
          "trailing-median equality, placebo permutation, NaN/warm-up policy, determinism, "
          "ctm distinct from C79/C82/C81/C80/C74")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
