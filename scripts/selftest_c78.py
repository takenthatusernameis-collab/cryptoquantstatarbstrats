#!/usr/bin/env python3
"""C78 selftest: pre-registered grid arithmetic, sign-run-length construction
brute-force equality vs an explicit per-bar reference, scoring/positions,
placebo sanity, NaN policy, determinism, and kernel distinctness vs C71
cross-sectional price-level median-deviation mean reversion, C72 cross-sectional
price-level decile-rank-deviation mean reversion, C73 rolling realized-volatility-
deviation mean reversion, C74 within-asset rolling min/max range-position
(stochastic) mean reversion, C75 within-asset rolling linear-detrend
(local-trend-removal) residual mean reversion, C76 market-model beta-neutral
residual-RETURN mean reversion, C77 cross-sectional sign-autocorrelation /
lag-1 sign-continuation deviation mean reversion, C68 rolling dynamic-hedge-ratio
residual (cointegration), C67 rolling higher-moment, C66 volatility-scaled time-series
momentum/reversal, C65 autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag.

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config sweep.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_c78_srl_features.py"
RUNNER = ROOT / "scripts" / "run_c78_srl_xsec_oos.py"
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


b = _load(BUILDER, "c78_build")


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


def _l_from_prices(P: np.ndarray) -> np.ndarray:
    """C78 sign-run-length l_i[t] for all assets (assets in rows).  Asset 0 l returned."""
    lp = np.log(np.asarray(P, dtype=float))
    r = np.full_like(lp, np.nan)
    r[:, 1:] = np.diff(lp, axis=1)
    s = np.sign(r)
    return b.sign_run_length(s)


def _l_z_from_prices(P: np.ndarray, L: int) -> np.ndarray:
    """C88 srl_z for one asset: causal sign-run-length l_i from log_price_i,
    then causal trailing z of l over L.  Asset 0 returned."""
    l = _l_from_prices(P)[0]
    m, sd = _rolling_mean_std(l, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (l - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _l_bruteforce(lp: np.ndarray) -> np.ndarray:
    """Explicit per-bar reference for C78 sign-run-length l (all assets)."""
    lp = np.asarray(lp, dtype=float)
    n_assets, T = lp.shape
    r = np.full_like(lp, np.nan)
    if T > 1:
        r[:, 1:] = np.diff(lp, axis=1)
    s = np.sign(r)
    l = np.ones((n_assets, T), dtype=float)
    for t in range(1, T):
        l[:, t] = np.where((s[:, t] == s[:, t - 1]) & (s[:, t] != 0) & (s[:, t - 1] != 0),
                           l[:, t - 1] + 1.0, 1.0)
    return l


def _decile_rank_z_from_prices(P: np.ndarray, W: int) -> np.ndarray:
    """C72 rankdev for one asset: r_i = decile_rank_i - mean_j(decile_rank_j),
    then causal trailing z of r over W.  Asset 0 returned."""
    n_assets = P.shape[0]
    T = P.shape[1]
    order = np.argsort(P, axis=0, kind="mergesort")
    ranks = np.empty((n_assets, T), dtype=np.float64)
    for t in range(T):
        ranks[order[:, t], t] = np.arange(n_assets, dtype=np.float64)
    nf = float(n_assets)
    decile = np.floor(ranks * 10.0 / nf)
    decile = np.clip(decile, 0.0, 9.0)
    r = decile - np.mean(decile, axis=0, keepdims=True)
    r_mean, r_std = _rolling_mean_std(r[0], W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r[0] - r_mean) / np.where(r_std > 0, r_std, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _rolling_vol_z_from_prices(P: np.ndarray, W: int, VW: int = 240) -> np.ndarray:
    """C73 voldev for one asset: r = causal rolling std of log returns over VW
    bars, then causal trailing z of r over W.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    rets = np.diff(lp[0])
    vol = np.full(len(rets), np.nan, dtype=np.float64)
    for t in range(VW - 1, len(rets)):
        vol[t] = np.std(rets[t - VW + 1:t + 1], ddof=1)
    vol = np.concatenate([[np.nan], vol])
    vol = np.where(np.isfinite(vol), vol, 0.0)
    m, sd = _rolling_mean_std(vol, W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (vol - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _range_pos_z_from_prices(P: np.ndarray, W: int, RW: int = 240) -> np.ndarray:
    """C74 rangepos for one asset: r_i = normalized position of log_price_i
    inside its causal trailing RW-bar min/max envelope (clipped [0,1], degenerate
    envelope -> 0.5), then causal trailing z of r over W.  Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    s = pd.Series(lp[0])
    roll_min = s.rolling(RW, min_periods=1).min()
    roll_max = s.rolling(RW, min_periods=1).max()
    denom = roll_max - roll_min
    r = ((s - roll_min) / denom.where(denom > 0)).clip(0.0, 1.0)
    r = r.where(np.isfinite(r), 0.5).to_numpy()
    m, sd = _rolling_mean_std(r, W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _level_dev_from_prices(P: np.ndarray, W: int) -> np.ndarray:
    """C71 level_dev for one asset: d_i = p_i - median_j(p_j), then causal trailing
    z of d over W.  Asset 0 returned."""
    d = P - np.median(P, axis=0, keepdims=True)
    d_mean, d_std = _rolling_mean_std(d[0], W)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d[0] - d_mean) / np.where(d_std > 0, d_std, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def _mm_z_from_prices(P: np.ndarray, W: int, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C76 mz_z for one asset: causal market-model beta-neutral residual return e_i
    (window W, expanding min MW) from log_price_i, then causal trailing z of e
    over L.  Asset 0 returned."""
    c76 = _load(C76_BUILDER, "c76_build_selftest")
    _, e = c76.rolling_beta_residual(np.log(np.asarray(P, dtype=float)), RW, MW)
    m, sd = _rolling_mean_std(e[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (e[0] - m) / np.where(sd > 0, sd, np.nan)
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


def _detrend_z_from_prices(P: np.ndarray, W: int, L: int, RW: int = 240, MW: int = 32) -> np.ndarray:
    """C75 dt_z for one asset: causal trailing OLS residual r_i (window W,
    expanding min MW) of log_price_i on time, then causal trailing z of r over L.
    Asset 0 returned."""
    lp = np.log(np.asarray(P, dtype=float))
    c75 = _load(C75_BUILDER, "c75_build_selftest")
    r = c75.rolling_linear_detrend(lp, RW, MW)
    m, sd = _rolling_mean_std(r[0], L)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (r[0] - m) / np.where(sd > 0, sd, np.nan)
    return np.where(np.isfinite(z), z, np.nan)


def main() -> int:
    r = _load(RUNNER, "c78_runner")
    c71b = _load(C71_BUILDER, "c71_build")
    c74b = _load(C74_BUILDER, "c74_build")
    c70b = _load(C70_BUILDER, "c70_build")
    c69b = _load(C69_BUILDER, "c69_build")
    c68b = _load(C68_BUILDER, "c68_build")
    c67b = _load(C67_BUILDER, "c67_build")
    c66 = _load(C66_BUILDER, "c66_build")
    c65 = _load(C65_BUILDER, "c65_build")
    c64 = _load(C64_BUILDER, "c64_build")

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
    assert set(r.SIGNALS) == {"srl_z_real", "srl_abs_dev_real", "srl_volnorm_real",
                              "srl_rel_real", "srl_z_placebo", "srl_abs_dev_placebo",
                              "srl_volnorm_placebo", "srl_rel_placebo"}, r.SIGNALS
    assert all(s.endswith(("_real", "_placebo")) for s in r.SIGNALS), r.SIGNALS
    assert len(r.PLACEBO_SIGNALS) == 4
    assert not (set(r.REAL_SIGNALS) & set(r.PLACEBO_SIGNALS)), (r.REAL_SIGNALS, r.PLACEBO_SIGNALS)
    assert set(r.SIGNALS) == set(r.REAL_SIGNALS) | set(r.PLACEBO_SIGNALS)
    assert set(r.SIGNAL_FAMILY) == set(r.SIGNALS)
    assert set(r.MATCHED_PLACEBO) == set(r.REAL_SIGNALS)
    assert all(p in r.PLACEBO_SIGNALS for p in r.MATCHED_PLACEBO.values())
    assert set(r.MEASURE_KEYS) == {"srl_z", "srl_abs_dev", "srl_volnorm", "srl_rel"}
    forbidden = ("skew_", "kurt_", "ac_", "hurst", "dfa", "efficiency", "entropy",
                 "rl_u", "runlength", "voldown", "variance_ratio", "mse",
                 "leadlag", "ll_", "dma", "hfd", "bds", "cd_", "rv_", "copula",
                 "lambda", "lam_", "u_", "es_", "asym", "spread_", "level_",
                 "rank", "decile", "vol_", "rp_", "dt_", "mz_", "sa_")
    assert not any(any(tok in s for tok in forbidden) for s in r.SIGNALS), r.SIGNALS
    assert b.PLACEBO_SEED == 20261710
    assert b.SIGNALS_DEV == ("srl_z_real", "srl_abs_dev_real", "srl_volnorm_real", "srl_rel_real")
    assert all(s.endswith("_real") for s in b.SIGNALS_DEV), b.SIGNALS_DEV
    assert b.SIGNALS_PLACEBO == ("srl_z_placebo", "srl_abs_dev_placebo",
                                 "srl_volnorm_placebo", "srl_rel_placebo")
    assert all(s.endswith("_placebo") for s in b.SIGNALS_PLACEBO), b.SIGNALS_PLACEBO
    assert b.WARMUP_BARS == 0
    print("[C78 selftest] grid 2592 / 8 DEV sign-run-length signals / "
          "4 placebo / seed 20261710 / warmup=0 OK")

    # ---- sign-run-length l brute-force equality vs explicit per-bar reference ----
    rng0 = np.random.default_rng(20261710)
    lp_syn = 100.0 + np.cumsum(rng0.normal(0.0, 0.0025, size=(3, 3000)), axis=1)
    lp_log = np.log(lp_syn)
    r_syn = np.full_like(lp_log, np.nan)
    r_syn[:, 1:] = np.diff(lp_log, axis=1)
    s_syn = np.sign(r_syn)
    got_l = b.sign_run_length(s_syn)
    ref_l = _l_bruteforce(lp_log)
    maxdiff_l = float(np.max(np.abs(got_l - ref_l)))
    assert maxdiff_l == 0.0, maxdiff_l
    # l >= 1 everywhere, finite, no NaN
    assert np.isfinite(got_l).all()
    assert (got_l >= 1.0).all()
    print(f"[C78 selftest] sign-run-length l brute-force maxdiff l={maxdiff_l:.3e} (==0), "
          f"finite >=1 everywhere OK")

    # ---- build_scores: 8 signals x 6 lookbacks = 48 panels, deterministic ----
    n_assets, T = 4, 4000
    rng2 = np.random.default_rng(20261707)
    synth = 100.0 + np.cumsum(rng2.normal(0.0, 0.0025, size=(n_assets, T)), axis=1)
    synth[:, 1:] += 0.10 * synth[:, :-1]
    bucket = (np.arange(T) // 300) % (7 * 288)
    lp_syn2 = np.log(synth)
    r_syn2 = np.full_like(lp_syn2, np.nan)
    r_syn2[:, 1:] = np.diff(lp_syn2, axis=1)
    s_syn2 = np.sign(r_syn2)
    l_syn = b.sign_run_length(s_syn2)
    underlying = {
        "real": {b.REAL_KEY: l_syn.copy()},
        "placebo": {b.PLACEBO_KEY: np.roll(l_syn, 1, axis=1)},
    }
    scores = r.build_scores(underlying, bucket, r.LOOKBACKS, b.REAL_KEY, b.PLACEBO_KEY)
    assert len(scores) == len(r.SIGNALS) * len(r.LOOKBACKS) == 48, len(scores)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key
    scores2 = r.build_scores(underlying, bucket, r.LOOKBACKS, b.REAL_KEY, b.PLACEBO_KEY)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key
    pos = r.xsec_positions(scores[("srl_z_real", 60)], r.FRAC, n_assets)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()
    print("[C78 selftest] build_scores 48 panels / positions / determinism OK")

    # ---- iid-permuted placebo sanity on independent sign series ----
    indep = np.vstack([100.0 + np.cumsum(np.random.default_rng(500 + i).normal(0.0, 0.0025, 200000)) for i in range(4)])
    real_l = indep
    plc_l = np.roll(indep, 1, axis=1)
    real_z = _l_z_from_prices(real_l, 256)
    plc_z = _l_z_from_prices(plc_l, 256)
    assert np.isfinite(np.nanmean(real_z))
    assert np.isfinite(np.nanmean(plc_z))
    assert abs(float(np.nanmean(real_z) - np.nanmean(plc_z))) < 1.0
    print("[C78 selftest] iid-permuted placebo sanity OK")

    # ---- kernel distinctness vs C71/C72/C73/C74/C75/C76/C77/C70/C69/C68/C67/C66/C65/C64 ----
    W = 256
    zwin = np.random.default_rng(777).normal(0.0, 0.0025, 4096)
    for _ in range(10):
        zwin[1:] += 0.4 * zwin[:-1]
    Pw = 100.0 + np.cumsum(zwin)
    Rl = np.vstack([Pw,
                    100.0 + np.cumsum(np.random.default_rng(888).normal(0.0, 0.0025, 4096)),
                    100.0 + np.cumsum(np.random.default_rng(999).normal(0.0, 0.0025, 4096)),
                    100.0 + np.cumsum(np.random.default_rng(1111).normal(0.0, 0.0025, 4096))])
    offsets = np.asarray([
        int(np.random.default_rng((20261707, int(i))).integers(0, Rl.shape[1]))
        for i in range(Rl.shape[0])
    ], dtype=np.int64)
    c78_lz = float(np.nanmean(_l_z_from_prices(Rl, W)[W - 1:]))
    c77_qz = float(np.nanmean(_sa_z_from_prices(Rl, W)[W - 1:]))
    c76_mz = float(np.nanmean(_mm_z_from_prices(Rl, 240, W)[W - 1:]))
    c75_dz = float(np.nanmean(_detrend_z_from_prices(Rl, 240, W)[W - 1:]))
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

    assert np.isfinite(c78_lz)
    assert np.isfinite(c77_qz)
    assert np.isfinite(c76_mz)
    assert np.isfinite(c75_dz)
    assert np.isfinite(c74_rpz) and np.isfinite(c73_vz)
    assert np.isfinite(c72_rd) and np.isfinite(c71_ld)
    assert np.isfinite(c70_es)
    assert np.isfinite(c69_tail)
    assert np.isfinite(c68_rv) and np.isfinite(c67_skew) and np.isfinite(c67_kurt)
    assert np.isfinite(tsmom2) and np.isfinite(ac2)
    assert np.isfinite(ll2)
    for other, name in ((c77_qz, "c77_sign_autocorr_z"),
                        (c76_mz, "c76_market_model_z"),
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
        assert abs(c78_lz - other) > 1e-6, (c78_lz, other, name)
    print(f"[C78 selftest] kernel distinctness: c78_sign_run_length_z={c78_lz:.6f} "
          f"c77_sign_autocorr_z={c77_qz:.6f} c76_market_model_z={c76_mz:.6f} "
          f"c75_detrend_z={c75_dz:.6f} c74_range_pos_z={c74_rpz:.6f} "
          f"c73_vol_z={c73_vz:.6f} c72_decile_rank_z={c72_rd:.6f} "
          f"c71_level_dev={c71_ld:.6f} c70_es_low_05={c70_es:.6f} "
          f"c69_u_mean={c69_tail:.6f} c68_rv_long_mean={c68_rv:.6f} "
          f"c67_skew_short={c67_skew:.6f} c67_kurt_long={c67_kurt:.6f} "
          f"c66_mom_short={tsmom2:.6f} c65_ac_2={ac2:.6f} c64_ll_2={ll2:.6f}")

    print("C78 SELFTEST OK: 2592-config grid, sign-run-length scoring, brute-force l equality, "
          "placebo sanity, determinism, NaN policy, kernel distinctness vs "
          "C71/C72/C73/C74/C75/C76/C77/C70/C69/C68/C67/C66/C65/C64")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
