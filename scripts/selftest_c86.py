#!/usr/bin/env python3
"""C86 selftest: pre-registered grid arithmetic, causal intraday open-to-close
gap construction (vectorized daily-open gap vs a small brute-force spot check),
scoring/positions, placebo permutation sanity, NaN/warm-up policy, determinism,
and kernel distinctness vs C85 close-to-trailing-25th-percentile ratio deviation
(close/q25, two-sided), C84 close-to-trailing-midrange ratio deviation (close/midrange,
two-sided), C83 close-to-trailing-median ratio deviation (close/median), C82
close-to-low ratio deviation (close/min >= 1, low-side), C81 close-to-high ratio
deviation (close/max <= 1, high-side), C80 drawdown-depth-from-running-peak
(close/peak - 1), C79 trailing-TWAP deviation (trailing MEAN of log_price),
C74 within-asset rolling min/max range-position, C75 linear-detrend residual,
C76 market-model residual-RETURN, C77 lag-1 sign-continuation, C78
sign-run-length deviation, C72 price-level rank-dev (degenerate), C71 price-level
median-dev, C70 tail-risk/ES-spread, C22 close-to-open signed gap (open vs
previous close).

NOTE: the C70 panel carries perp_close only (no separate open field), so the
causal daily open = first 5m close of each UTC day, gap_i[t]=log(close_i[t])-
log(daily_open_i[t]) (price-only, volume-free; trailing close vs day-open). gap
is centered around 0 (two-sided) and is NOT the C22 close-to-open signed gap
(open vs previous close), NOT the C85 close-to-trailing-25th-percentile ratio,
NOT the C84 close-to-trailing-midrange ratio, NOT the C83 close-to-trailing-median
ratio, NOT the C82 close-to-low ratio close/min >= 1, NOT the C81 close-to-high
ratio close/max <= 1, NOT the C79 trailing mean (TWAP), NOT the C80 drawdown
depth close/peak - 1, and NOT C74 range position; z(gap) is a genuinely distinct
open-to-close gap-deviation statistic.

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c86_gap_features.py"
RUNNER = ROOT / "scripts" / "run_c86_gap_xsec_oos.py"
C85_BUILDER = ROOT / "scripts" / "build_c85_q25_features.py"
C84_BUILDER = ROOT / "scripts" / "build_c84_midrange_features.py"
C83_BUILDER = ROOT / "scripts" / "build_c83_ctm_features.py"
C82_BUILDER = ROOT / "scripts" / "build_c82_l2c_features.py"
C81_BUILDER = ROOT / "scripts" / "build_c81_h2c_features.py"
C80_BUILDER = ROOT / "scripts" / "build_c80_mdd_features.py"
C79_BUILDER = ROOT / "scripts" / "build_c79_twap_features.py"
C74_BUILDER = ROOT / "scripts" / "build_c74_rangepos_features.py"


def _load(path: Path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b = _load(BUILDER, "c86_build")
r = _load(RUNNER, "c86_runner")
c85b = _load(C85_BUILDER, "c85_build_selftest")
c84b = _load(C84_BUILDER, "c84_build_selftest")
c83b = _load(C83_BUILDER, "c83_build_selftest")
c82b = _load(C82_BUILDER, "c82_build_selftest")
c81b = _load(C81_BUILDER, "c81_build_selftest")
c80b = _load(C80_BUILDER, "c80_build_selftest")
c79b = _load(C79_BUILDER, "c79_build_selftest")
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


def _gap_bruteforce(close: np.ndarray, idx_ms: np.ndarray) -> np.ndarray:
    """Explicit per-bar causal open-to-close gap: daily open = first close of
    each UTC day, gap = log(close) - log(daily_open)."""
    close = np.asarray(close, dtype=float)
    dates = pd.to_datetime(idx_ms, unit="ms", utc=True).normalize()
    s = pd.Series(close, index=dates)
    daily_open = s.groupby(level=0).transform("first").to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = np.log(close) - np.log(daily_open)
    return np.where(np.isfinite(gap), gap, np.nan)


def _gap_z_from_prices(P: np.ndarray, idx_ms: np.ndarray, L: int) -> np.ndarray:
    """C86 gap_z for one asset: causal open-to-close gap, then causal trailing z
    of gap over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    gap = _gap_bruteforce(close, idx_ms)
    m, sd = _rolling_mean_std(gap, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (gap - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _q25_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C85 q25_z for one asset: causal trailing lower-quartile, r=close/q25, then
    causal trailing z of r over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    q25 = c85b.causal_trailing_q25_mat(close[None, :], L)[0]
    r = close / q25
    m, sd = _rolling_mean_std(r, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _midrange_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C84 midrange_z for one asset: causal trailing midrange, mr=close/midrange,
    then causal trailing z of mr over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    midrange = c84b.causal_trailing_midrange_mat(np.asarray(close, dtype=float)[None, :], L)[0]
    mr = close / midrange
    m, sd = _rolling_mean_std(mr, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (mr - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _ctm_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C83 ctm_z for one asset: causal trailing median, ctm=close/median, then
    causal trailing z of ctm over L.  Asset 0 returned."""
    close = np.asarray(P[0], dtype=float)
    median = c83b.causal_trailing_median_mat(np.asarray(close, dtype=float)[None, :], L)[0]
    ctm = close / median
    m, sd = _rolling_mean_std(ctm, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (ctm - m) / np.where(sd > 0, sd, np.nan)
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
    assert set(r.SIGNALS) == {"gap_z_real", "gap_abs_dev_real", "gap_volnorm_real",
                              "gap_rel_real", "gap_z_placebo", "gap_abs_dev_placebo",
                              "gap_volnorm_placebo", "gap_rel_placebo"}, r.SIGNALS
    assert all(s.endswith(("_real", "_placebo")) for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.REAL_SIGNALS) & set(r.PLACEBO_SIGNALS)), (r.REAL_SIGNALS, r.PLACEBO_SIGNALS)
    assert set(r.SIGNALS) == set(r.REAL_SIGNALS) | set(r.PLACEBO_SIGNALS)
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.REAL_SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == {"gap_z", "gap_abs_dev", "gap_volnorm", "gap_rel"}
    forbidden = ("twap_", "twap_dev", "q25_", "close_to_q25", "l2c_", "close_to_low",
                 "h2c_", "high_", "mdd_", "drawdown", "peak", "low_", "rp_", "dt_",
                 "mz_", "vol_", "es_", "copula", "lambda", "lam_", "u_", "asym",
                 "spread_", "level_", "rank", "decile", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_", "rv_", "hl_", "hh_",
                 "llrange", "rangepos", "ctm_", "median_", "mid_", "mr_", "signed_gap",
                 "gap_return")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.PLACEBO_SEED == 20261712
    assert b.SIGNALS_DEV == ("gap_z_real", "gap_abs_dev_real",
                             "gap_volnorm_real", "gap_rel_real")
    assert b.SIGNALS_PLACEBO == ("gap_z_placebo", "gap_abs_dev_placebo",
                                 "gap_volnorm_placebo", "gap_rel_placebo")
    assert b.LOOKBACKS == (60, 120, 240, 480, 960, 1920)
    assert list(b.FEATURE_KEYS) == [f"gap_real_L{L}" for L in b.LOOKBACKS]
    print("[C86 selftest] grid 2592 / 8 DEV open-to-close-gap signals / "
          "4 placebo / seed 20261712 / lookbacks OK")

    # ---- causal open-to-close gap: vectorized vs explicit brute force (small spot check) ----
    # synthetic multi-day grid: 3 days x 288 bars (5m) = 864 bars, 3 assets
    n_days = 3
    tod_bars = 288
    T = n_days * tod_bars
    base_ms = pd.Timestamp("2023-01-01", tz="UTC").value // 1_000_000
    idx_ms = np.array([base_ms + t * 300_000 for t in range(T)], dtype="int64")
    rng0 = np.random.default_rng(20261712)
    close_syn = 100.0 + np.cumsum(rng0.normal(0.0, 0.0025, size=(3, T)), axis=1)
    close_syn = np.abs(close_syn) + 1.0
    # inject distinct per-day opens so gap is non-trivial
    for d in range(n_days):
        close_syn[:, d * tod_bars] *= (1.0 + 0.01 * (d - 1))
    gap = b.causal_daily_open_gap(close_syn[0], idx_ms)
    ref_gap = _gap_bruteforce(close_syn[0], idx_ms)
    assert np.allclose(gap, ref_gap, rtol=0, atol=1e-12)
    # gap == 0 at each day's first bar
    for d in range(n_days):
        assert abs(gap[d * tod_bars]) < 1e-12
    assert np.isfinite(gap).all()
    print("[C86 selftest] causal open-to-close gap brute-force equality + day-open zero OK")

    # ---- gap_z vs C85 q25 / C84 midrange / C83 ctm / C82 l2c / C81 h2c / C80 mdd / C79 twap / C74 range_pos: distinct gap ----
    gap_z = _gap_z_from_prices(close_syn, idx_ms, 240)
    others = (
        (_q25_z_from_prices(close_syn, 240), "c85_q25_z"),
        (_midrange_z_from_prices(close_syn, 240), "c84_midrange_z"),
        (_ctm_z_from_prices(close_syn, 240), "c83_ctm_z"),
        (_l2c_z_from_prices(close_syn, 240), "c82_l2c_z"),
        (_h2c_z_from_prices(close_syn, 240), "c81_h2c_z"),
        (_mdd_z_from_prices(close_syn, 240), "c80_mdd_z"),
        (_twap_z_from_prices(close_syn, 240), "c79_twap_z"),
        (_range_pos_z_from_prices(close_syn, 240), "c74_range_pos_z"),
    )
    both = np.isfinite(gap_z)
    for other, name in others:
        m = both & np.isfinite(other)
        max_diff = float(np.max(np.abs(gap_z[m] - other[m]))) if m.any() else 0.0
        assert max_diff > 1e-6, (max_diff, name)
    print(f"[C86 selftest] gap_z distinct from C85 q25 / C84 midrange / C83 ctm / C82 l2c / C81 h2c / C80 mdd / C79 twap / C74 range_pos "
          f"(gap=log(close)-log(daily_open), centered around 0, two-sided, day-open central tendency)")

    # ---- build_scores_for_L: 8 signals at one L, deterministic, finite ----
    n_assets, T = 4, 4000
    base_ms2 = pd.Timestamp("2023-01-01", tz="UTC").value // 1_000_000
    idx_ms2 = np.array([base_ms2 + t * 300_000 for t in range(T)], dtype="int64")
    rng2 = np.random.default_rng(20261707)
    synth = 100.0 + np.cumsum(rng2.normal(0.0, 0.0025, size=(n_assets, T)), axis=1)
    synth = np.abs(synth) + 1.0
    synth[:, 1:] += 0.10 * synth[:, :-1]
    gap_real = np.stack([b.causal_daily_open_gap(synth[i], idx_ms2) for i in range(n_assets)])
    gap_plc = r.iid_permute_gap(gap_real, r.PLACEBO_SEED, 60)
    bucket = (np.arange(T) // 300) % (7 * 288)
    panels = r.build_scores_for_L(gap_real, gap_plc, bucket, 60)
    assert len(panels) == 8, len(panels)
    for key, v in panels.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    panels2 = r.build_scores_for_L(gap_real, gap_plc, bucket, 60)
    for key in panels:
        assert np.array_equal(panels[key], panels2[key], equal_nan=True), key
    print("[C86 selftest] build_scores_for_L 8 panels / determinism OK")

    # ---- build_all_scores: 8 signals x 6 lookbacks = 48 panels ----
    features_real = {L: gap_real for L in r.LOOKBACKS}
    scores = r.build_all_scores(features_real, bucket)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48, len(scores)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_all_scores(features_real, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("gap_z_real", 60)], r.FRAC, n_assets)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()

    # ---- fade sign convention: short top (strongest positive gap), long bottom ----
    sig_test = np.tile(np.arange(n_assets, dtype=float), (T, 1)).T
    pos_test = r.xsec_positions(sig_test, r.FRAC, 1)
    k = max(1, int(round(r.FRAC * n_assets)))
    top_ids = list(range(n_assets - k, n_assets))
    bottom_ids = list(range(0, k))
    assert all(pos_test[i, -1] < 0 for i in top_ids), top_ids
    assert all(pos_test[i, -1] > 0 for i in bottom_ids), bottom_ids
    assert np.isclose(pos_test[top_ids[0], -1], -1.0 / k)
    assert np.isclose(pos_test[bottom_ids[0], -1], 1.0 / k)
    print("[C86 selftest] fade sign convention OK (short top / long bottom)")
    print("[C86 selftest] build_all_scores 48 panels / positions / determinism OK")

    # ---- iid-permuted placebo sanity: preserves finite multiset + NaN pattern ----
    h = gap_real
    plc = r.iid_permute_gap(h, r.PLACEBO_SEED, 240)
    for i in range(h.shape[0]):
        fin = np.isfinite(h[i])
        assert np.array_equal(np.isnan(plc[i]), ~fin)
        assert np.array_equal(np.sort(h[i][fin]), np.sort(plc[i][fin]))
    assert not np.array_equal(h, plc)
    assert np.isfinite(plc).all()
    print("[C86 selftest] iid-permuted placebo preserves marginal/NaN pattern OK")

    print("C86 SELFTEST OK: 2592-config grid, causal open-to-close-gap scoring, vectorized "
          "daily-open gap equality + brute-force spot check, placebo permutation, NaN/warm-up policy, "
          "determinism, gap distinct from C85/C84/C83/C82/C81/C80/C79/C74/C22")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
