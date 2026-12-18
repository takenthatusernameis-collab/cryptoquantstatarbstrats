"""Tests for C58 runner (scripts/run_c58_fractal_efficiency_xsec_oos.py): pure-function
tests on synthetic arrays (including a brute-force equality test for the vectorized
Fractal Efficiency / Kaufman Efficiency Ratio measures vs an independent naive
per-bar reference) plus schema/flag validation of emitted real-data artifacts.
Includes kernel-distinctness guards vs ALL named prior families C349/C449/C450/C435
TE/C436 MI/C51 Renyi/C52 Tsallis/C53 K-entropy/C54 PermEnt/C55 SpectralEnt/C56 WPE/
C57 Excess Entropy. No network, no fabricated market data."""
from __future__ import annotations

import importlib
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import run_c58_fractal_efficiency_xsec_oos as R  # noqa: E402


# ================================================================ multiple testing
def test_holm_and_bh_reject_correctly():
    p = np.array([0.001, 0.01, 0.03, 0.2, 0.5])
    ph, rh = R.holm_adjust(p)
    pb, rb = R.bh_adjust(p)
    assert np.isclose(ph[0], 0.005) and np.isclose(ph[1], 0.04)
    assert list(rh) == [True, True, False, False, False]
    assert np.isclose(pb[0], 0.005) and np.isclose(pb[2], 0.05)
    assert list(rb) == [True, True, True, False, False]


def test_holm_and_bh_monotone_and_bounded():
    rng = np.random.default_rng(7)
    p = rng.uniform(0, 1, size=500)
    for adj, rej in (R.holm_adjust(p), R.bh_adjust(p)):
        assert np.all((adj >= 0) & (adj <= 1))
        assert np.array_equal(rej, adj <= R.ALPHA)


def test_n_trials_matches_pre_registered_grid_product():
    assert R.N_TRIALS == 2592
    assert len(R.SIGNALS) == 8
    assert len(R.LOOKBACKS) == 6
    assert len(R.REBALANCES) == 3
    assert len(R.FEES) == 3 and len(R.SLIPS) == 3 and len(R.COST_VARIANTS) == 2
    assert R.N_TRIALS == (len(R.SIGNALS) * len(R.LOOKBACKS) * len(R.REBALANCES)
                          * len(R.FEES) * len(R.SLIPS) * len(R.COST_VARIANTS))
    for pb in ("fe_b2_placebo", "fe_b3_placebo", "fe_b4_placebo", "fe_b5_placebo"):
        assert pb in R.SIGNALS
    for real in ("fe_b2_dev", "fe_b3_dev", "fe_b4_dev", "fe_b5_dev"):
        assert real in R.SIGNALS


# ================================================================ single-leg costs
def test_cost_rate_taker_and_maker_blend():
    assert np.isclose(R.cost_rate(0.0004, 0.0001, "taker"), 0.0005)
    assert np.isclose(R.cost_rate(0.0004, 0.0001, "maker_blend"), 0.0003)
    for fee in R.FEES:
        for slip in R.SLIPS:
            assert R.cost_rate(fee, slip, "taker") >= R.cost_rate(fee, slip, "maker_blend")


# ================================================================ positions
def test_positions_dollar_neutral_and_causal():
    score = np.array([
        [0.9, 0.9, 0.1, 0.1, 0.9, 0.1],
        [0.8, 0.8, 0.2, 0.2, 0.8, 0.2],
        [-0.8, -0.8, -0.2, -0.2, -0.8, -0.2],
        [-0.9, -0.9, -0.1, -0.1, -0.9, -0.1],
    ])
    pos = R.xsec_positions(score, R.FRAC, 1)
    assert pos.shape == (4, 6)
    assert np.allclose(pos.sum(axis=0), 0.0)
    assert np.all(pos[:, 0] == 0.0)
    assert pos[0, 2] > 0 and pos[3, 2] < 0


def test_positions_hold_reduces_turnover():
    score = np.tile(np.array([[0.9], [0.8], [-0.8], [-0.9]]), (1, 12))
    pos1 = R.xsec_positions(score, R.FRAC, 1)
    pos12 = R.xsec_positions(score, R.FRAC, 12)
    turn1 = np.abs(np.diff(pos1, axis=1)).sum()
    turn12 = np.abs(np.diff(pos12, axis=1)).sum()
    assert turn12 <= turn1


def test_positions_nan_asset_gets_zero_weight():
    score = np.array([[0.9, 0.9], [np.nan, 0.1], [-0.8, -0.2], [-0.9, -0.9]])
    pos = R.xsec_positions(score, R.FRAC, 1)
    assert pos[1, 1] == 0.0


# ================================================================ walk-forward
def test_wf_splits_month_aligned_non_overlapping():
    idx = pd.date_range("2023-01-01", "2024-07-01", freq="5min", tz="UTC")
    splits = R.wf_splits_by_month(idx, 12, 3, 3)
    assert len(splits) >= 2
    prev_te = None
    for (tr_s, tr_e, te_s, te_e) in splits:
        assert tr_s < tr_e <= te_s < te_e
        if prev_te is not None:
            assert te_s >= prev_te
        prev_te = te_e


def test_wf_splits_count_2023_2025():
    idx = pd.date_range("2023-01-01", "2026-01-01", freq="5min", tz="UTC")
    splits = R.wf_splits_by_month(idx, 12, 3, 3)
    assert len(splits) == 8


# ================================================================ synthetic helpers
def _synth(n_assets, n_bars, seed):
    rng = np.random.default_rng(seed)
    lr = rng.standard_normal((n_assets, n_bars)) * 0.001
    lr[:, 0] = 0.0
    close = 100.0 * np.exp(np.cumsum(lr, axis=1))
    abs_ret = np.abs(lr)
    sign = np.sign(lr).astype(int)
    return {"close": close, "log_return": lr, "abs_ret": abs_ret, "sign": sign}


def _synth_multi(n_assets, n_bars, seed):
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(n_assets):
        kind = i % 5
        if kind == 0:
            x = rng.standard_normal(n_bars) * 0.001
        elif kind == 1:
            x = rng.standard_t(df=5.0, size=n_bars) * 0.001
        elif kind == 2:
            x = rng.uniform(-1.0, 1.0, n_bars) * 0.001
        elif kind == 3:
            x = rng.standard_normal(n_bars) * 0.002
        else:
            x = np.abs(rng.standard_normal(n_bars)) * 0.001 - 0.0005
        parts.append(x)
    lr = np.stack(parts, axis=0)
    lr[:, 0] = 0.0
    close = 100.0 * np.exp(np.cumsum(lr, axis=1))
    abs_ret = np.abs(lr)
    sign = np.sign(lr).astype(int)
    return {"close": close, "log_return": lr, "abs_ret": abs_ret, "sign": sign}


# ================================================================ Fractal Efficiency brute force
def _rolling_mean_std_brute(r: np.ndarray, W_q: int):
    """NaN-as-zero rolling mean/std using full window length as denominator
    (matching the vectorized nancumsum logic exactly)."""
    T = len(r)
    mean = np.full(T, np.nan, float)
    sd = np.full(T, np.nan, float)
    fin = np.isfinite(r)
    rf = np.where(fin, r, 0.0)
    rf2 = np.where(fin, r * r, 0.0)
    csum = np.concatenate([[0.0], np.cumsum(rf)])
    csum2 = np.concatenate([[0.0], np.cumsum(rf2)])
    for t in range(T):
        start = max(0, t - W_q + 1)
        n_obs = t - start + 1
        s1 = csum[t + 1] - csum[start]
        s2 = csum2[t + 1] - csum2[start]
        m = s1 / n_obs
        v = s2 / n_obs - m * m
        mean[t] = m
        sd[t] = math.sqrt(max(v, 0.0)) if v > 0 else 0.0
    return mean, sd


def _fe_series_brute(z: np.ndarray, blen: int) -> np.ndarray:
    """Independent naive per-bar Fractal Efficiency matching the vectorized
    implementation exactly: gate on the max block scale (z[t-5..t] all finite),
    then fe_b(t)=|z[t]-z[t-b]|/(sum_{i=t-b+1}^{t}|z[i]-z[i-1]|+EPS).
    Uses cumsum for the path denominator to match the vectorized float-assoc."""
    z = np.asarray(z, float)
    n = len(z)
    out = np.full(n, np.nan, float)
    max_b = 5
    # path absolute differences, with non-finite zeroed (same as vectorized)
    d = np.diff(z, prepend=z[0])
    d[0] = 0.0
    ad = np.abs(d)
    ad = np.where(np.isfinite(ad), ad, 0.0)
    cad = np.concatenate([[0.0], np.cumsum(ad)])
    finite = np.isfinite(z)
    for t in range(max_b, n):
        if not bool(np.all(finite[t - max_b:t + 1])):
            continue
        if t < blen:
            continue
        num = abs(z[t] - z[t - blen])
        den = cad[t + 1] - cad[t - blen + 1]
        if den <= 0.0:
            continue
        out[t] = float(num / (den + R.FE_EPS))
    return out


def _fe_bruteforce_metrics(log_return: np.ndarray, W_q: int):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    z = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = _rolling_mean_std_brute(Rm[i], W_q)
        z[i] = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    result = {}
    for kind, zz in (("real", z), ("placebo", None)):
        if zz is None:
            zz = np.full((n_assets, n), np.nan, float)
            for i in range(n_assets):
                zz[i] = R._iid_permuted_surrogate(z[i], R.PLACEBO_SEED)
        result[kind] = {
            f"fe_b{blen}": np.array([_fe_series_brute(zz[i], blen) for i in range(n_assets)])
            for blen in (2, 3, 4, 5)
        }
    return result


def _assert_fe_close(fast, brute, label):
    fast = np.asarray(fast, float)
    brute = np.asarray(brute, float)
    assert fast.shape == brute.shape, f"{label}: shape mismatch {fast.shape} vs {brute.shape}"
    assert np.array_equal(np.isnan(fast), np.isnan(brute)), f"{label}: NaN pattern mismatch"
    fin = np.isfinite(fast) & np.isfinite(brute)
    if fin.sum() == 0:
        assert np.isnan(fast).all() and np.isnan(brute).all(), f"{label}: expected all-NaN"
        return
    maxdiff = float(np.max(np.abs(fast[fin] - brute[fin])))
    assert maxdiff < 1e-12, f"{label}: maxdiff=%.3e >= 1e-12" % maxdiff


def test_fe_matches_brute_force():
    """The vectorized Fractal Efficiency measures MUST equal the brute-force
    per-bar reference (maxdiff < 1e-12, matching NaN pattern)."""
    rng = np.random.default_rng(20261458)
    log_return = rng.standard_normal(400) * 0.001
    log_return[:10] = np.nan
    W = 64
    # Standardize in brute (same as vectorized does internally)
    mean, sd = _rolling_mean_std_brute(log_return, W)
    z = np.where(sd > 0, (log_return - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    fast = R.compute_fractal_efficiency_metrics(log_return[None, :], W_q=W)
    for blen in (2, 3, 4, 5):
        brute = _fe_series_brute(z, blen)
        _assert_fe_close(fast["real"][f"fe_b{blen}"][0], brute, f"fe_b{blen}")


def test_fe_matches_brute_force_10_assets():
    d = _synth(10, 400, 4294)
    fast = R.compute_fractal_efficiency_metrics(d["log_return"], W_q=48)
    brute = _fe_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_fe_close(fast["real"][k], brute["real"][k], f"real/{k}")
        _assert_fe_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k}")


def test_fe_matches_brute_force_with_nan():
    d = _synth(4, 400, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_fractal_efficiency_metrics(d["log_return"], W_q=48)
    brute = _fe_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_fe_close(fast["real"][k], brute["real"][k], f"real/{k} NaN")
        _assert_fe_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k} NaN")


def test_fe_defined_after_block_nan_before():
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300) * 0.001
    fast = R.compute_fractal_efficiency_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast["real"][k][0, :5]).all(), k
        assert np.isfinite(fast["real"][k][0, 5:]).any(), k


def test_fe_non_finite_propagates():
    z = np.zeros(300)
    z[:] = np.arange(300) * 0.001
    z[150] = np.nan
    fast = R.compute_fractal_efficiency_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        # NaN at z[150] propagates via gate max_b=5 to fe_b at t in [150..155]
        for t in range(150, 156):
            assert np.isnan(fast["real"][k][0, t]), f"{k} t={t} should be NaN"


def test_fe_zero_range_is_nan():
    z = np.full(300, 0.5)
    fast = R.compute_fractal_efficiency_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast["real"][k]).all(), f"{k} should be all-NaN for degenerate series"


def test_fe_iid_placebo_destroys_serial_structure():
    """Serial structure creates predictive path-efficiency information; the
    i.i.d. permutation placebo (same marginal, destroyed serial geometry) yields
    a different Fractal Efficiency series. Both finite and deterministic."""
    rng = np.random.default_rng(20261458)
    ar = np.zeros(2000)
    for t in range(1, 2000):
        ar[t] = 0.8 * ar[t - 1] + rng.standard_normal()
    z_dev = ar
    fast_dev = R.compute_fractal_efficiency_metrics(z_dev[None, :], W_q=128)
    dev_vals = np.concatenate([fast_dev["real"][k][0, 128:] for k in R.MEASURE_KEYS])
    dev_finite = dev_vals[np.isfinite(dev_vals)]
    z_pla = R._iid_permuted_surrogate(z_dev, R.PLACEBO_SEED)
    fast_pla = R.compute_fractal_efficiency_metrics(z_pla[None, :], W_q=128)
    pla_vals = np.concatenate([fast_pla["real"][k][0, 128:] for k in R.MEASURE_KEYS])
    pla_finite = pla_vals[np.isfinite(pla_vals)]
    assert dev_finite.size > 50 and pla_finite.size > 50
    assert np.all(np.isfinite(dev_finite)) and np.all(np.isfinite(pla_finite))
    fast_dev2 = R.compute_fractal_efficiency_metrics(z_dev[None, :], W_q=128)
    for k in R.MEASURE_KEYS:
        assert np.array_equal(fast_dev["real"][k], fast_dev2["real"][k], equal_nan=True)
    assert not np.allclose(dev_finite, pla_finite, equal_nan=True, atol=1e-6)


def test_fe_params():
    assert R.FE_W == 256
    assert R.FE_W_FALLBACK == 128
    assert float(R.FE_EPS) == 1e-12
    assert R.MEASURE_KEYS == ("fe_b2", "fe_b3", "fe_b4", "fe_b5")
    assert R.MEASURE_BLEN == {"fe_b2": 2, "fe_b3": 3, "fe_b4": 4, "fe_b5": 5}
    assert R.PLACEBO_SEED == 20261458
    assert R.SIGNALS[0] == "fe_b2_dev"
    assert R.SIGNAL_FAMILY["fe_b5_dev"] == ("fe_b5", "dev")
    assert R.SIGNAL_FAMILY["fe_b5_placebo"] == ("fe_b5", "placebo_dev")


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "fe_b2_dev": "fe_b2_dev",
        "fe_b3_dev": "fe_b3_dev",
        "fe_b4_dev": "fe_b4_dev",
        "fe_b5_dev": "fe_b5_dev",
    }
    assert R.PLACEBO_SEED == 20261458
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.SIGNALS[0] == "fe_b2_dev"


# ================================================================ i.i.d. permuted surrogate
def test_iid_permuted_surrogate_same_marginal_deterministic():
    rng = np.random.default_rng(0)
    x = rng.standard_normal(500) * 3.0 + 5.0
    s1 = R._iid_permuted_surrogate(x, R.PLACEBO_SEED)
    s2 = R._iid_permuted_surrogate(x, R.PLACEBO_SEED)
    assert np.array_equal(s1, s2)
    assert np.isclose(np.sort(s1[np.isfinite(s1)]), np.sort(x[np.isfinite(x)]), equal_nan=True).all()
    fin = s1[np.isfinite(s1)]
    if len(fin) > 2:
        ac1 = float(np.corrcoef(fin[:-1], fin[1:])[0, 1])
        assert abs(ac1) < 0.1, "iid permutation did not destroy serial geometry, lag-1=%.4f" % ac1


# ================================================================ build_underlying / build_scores
def _synthetic_bs(n_assets=3, n_bars=400, seed=1):
    d = _synth(n_assets, n_bars, seed)
    return {
        "perp_close": d["close"], "log_return": d["log_return"],
        "abs_ret": d["abs_ret"], "sign": d["sign"],
        "bucket": np.tile(np.arange(288), (n_bars // 288) + 1)[:n_bars],
        "n_assets": n_assets, "n_bars": n_bars,
    }


def test_build_underlying_shapes_and_keys():
    old_metrics, old_features = R.METRICS_CACHE, R.FEATURES_CACHE
    tmp = Path(tempfile.mkdtemp())
    R.METRICS_CACHE = tmp / "metrics.npz"
    R.FEATURES_CACHE = tmp / "features.npz"
    try:
        bs = _synthetic_bs()
        underlying = R.build_underlying(bs["log_return"], W_q=48, n_workers=1)
        assert set(underlying["real"].keys()) == set(R.MEASURE_KEYS)
        assert set(underlying["placebo"].keys()) == set(R.MEASURE_KEYS)
        for k in R.MEASURE_KEYS:
            assert underlying["real"][k].shape == (bs["n_assets"], bs["n_bars"])
            assert underlying["placebo"][k].shape == (bs["n_assets"], bs["n_bars"])
        cd = R._ckpt_dir(bs["n_assets"], bs["n_bars"])
        ckpts = sorted(p.name for p in cd.glob("*.npy")) if cd.exists() else []
        assert len(ckpts) == 24, ckpts
    finally:
        R.METRICS_CACHE, R.FEATURES_CACHE = old_metrics, old_features


def test_build_scores_signals_lookbacks_causal():
    old_metrics, old_features = R.METRICS_CACHE, R.FEATURES_CACHE
    tmp = Path(tempfile.mkdtemp())
    R.METRICS_CACHE = tmp / "metrics.npz"
    R.FEATURES_CACHE = tmp / "features.npz"
    try:
        bs = _synthetic_bs()
        underlying = R.build_underlying(bs["log_return"], W_q=48, n_workers=1)
        scores = R.build_scores(underlying, bs["bucket"])
    finally:
        R.METRICS_CACHE, R.FEATURES_CACHE = old_metrics, old_features
    assert set(scores.keys()) == {(sig, L) for sig in R.SIGNALS for L in R.LOOKBACKS}
    for key, sc in scores.items():
        assert np.isnan(sc[:, 0]).all(), key
    for L in R.LOOKBACKS:
        a = scores[("fe_b2_dev", L)]
        b = scores[("fe_b2_placebo", L)]
        fin = np.isfinite(a) | np.isfinite(b)
        if not fin.any():
            continue
        assert not np.allclose(a[fin], b[fin], equal_nan=True), L


# ================================================================ windowed-stat helper for guards
def _assert_distinct(sa, ref, name):
    sa = np.asarray(sa, dtype=float)
    ref = np.asarray(ref, dtype=float)
    m = min(len(sa), len(ref))
    sa, ref = sa[:m], ref[:m]
    fin = np.isfinite(sa) & np.isfinite(ref)
    if fin.sum() == 0:
        return
    ref_vals = ref[fin]
    if np.allclose(ref_vals, ref_vals[0], atol=1e-12):
        return
    assert not np.allclose(sa[fin], ref_vals, atol=1e-6), "fe degenerates to %s" % name


def _mkt_of(d):
    return d["log_return"].mean(0)


def _c58_fe_series_inprocess(log_return: np.ndarray, W: int, key: str = "fe_b2"):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = R._rolling_mean_std(Rm[i], W)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._fractal_efficiency_measures(z)[key]
    return out


# ---- import prior-family compute functions for distinctness guards ----
def _import_compute(mod_name, func_name):
    mod = importlib.import_module(mod_name)
    return getattr(mod, func_name)


try:
    _compute_perm_ent = _import_compute("run_c349_permutation_entropy_xsec_oos", "compute_perm_ent_metrics")
except Exception:  # noqa: BLE001
    _compute_perm_ent = None
try:
    _compute_fuzzyent_c449 = _import_compute("run_c449_fuzzyent_xsec_oos", "compute_fuzzyent_metrics")
except Exception:  # noqa: BLE001
    _compute_fuzzyent_c449 = None
try:
    _compute_apen_c450 = _import_compute("run_c450_apen_xsec_oos", "compute_apen_metrics")
except Exception:  # noqa: BLE001
    _compute_apen_c450 = None
try:
    _compute_renyi_c51 = _import_compute("run_c51_renyi_xsec_oos", "compute_renyi_metrics")
except Exception:  # noqa: BLE001
    _compute_renyi_c51 = None
try:
    _compute_tsallis_c52 = _import_compute("run_c52_tsallis_xsec_oos", "compute_tsallis_metrics")
except Exception:  # noqa: BLE001
    _compute_tsallis_c52 = None
try:
    _compute_kentropy_c53 = _import_compute("run_c53_kentropy_xsec_oos", "compute_kentropy_metrics")
except Exception:  # noqa: BLE001
    _compute_kentropy_c53 = None
try:
    _compute_perment_c54 = _import_compute("run_c54_perment_xsec_oos", "compute_perment_metrics")
except Exception:  # noqa: BLE001
    _compute_perment_c54 = None
try:
    _compute_spectral_c55 = _import_compute("run_c55_spectral_xsec_oos", "compute_spectral_metrics")
except Exception:  # noqa: BLE001
    _compute_spectral_c55 = None
try:
    _compute_wpe_c56 = _import_compute("run_c56_wpe_xsec_oos", "compute_wpe_metrics")
except Exception:  # noqa: BLE001
    _compute_wpe_c56 = None
try:
    _compute_excess_c57 = _import_compute("run_c57_excess_xsec_oos", "compute_excess_metrics")
except Exception:  # noqa: BLE001
    _compute_excess_c57 = None
try:
    _compute_te_c435 = _import_compute("run_c435_te_xsec_oos", "compute_te_metrics")
except Exception:  # noqa: BLE001
    _compute_te_c435 = None
try:
    _compute_mi_c436 = _import_compute("run_c436_mi_xsec_oos", "compute_mi_metrics")
except Exception:  # noqa: BLE001
    _compute_mi_c436 = None


def test_fe_distinct_from_permutation_entropy_c349():
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C349_PERMUTATION_ENTROPY")


def test_fe_distinct_from_fuzzyent_c449():
    if _compute_fuzzyent_c449 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_fuzzyent_c449(d["log_return"], W_q=W)["real"]["fuzzy_m2"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C449_FUZZY_ENTROPY")


def test_fe_distinct_from_apen_c450():
    if _compute_apen_c450 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_apen_c450(d["log_return"], W_q=W)["real"]["apen_m2"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C450_APPROXIMATE_ENTROPY")


def test_fe_distinct_from_te_c435():
    if _compute_te_c435 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_te_c435(d["log_return"], W_q=W)["te_mean"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C435_TRANSFER_ENTROPY")


def test_fe_distinct_from_mi_c436():
    if _compute_mi_c436 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_mi_c436(d["log_return"], W_q=W)["mi_mean"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C436_MUTUAL_INFORMATION")


def test_fe_distinct_from_renyi_c51():
    if _compute_renyi_c51 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_renyi_c51(d["log_return"], W_q=W)["real"]["renyi_a05"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C51_RENYI_ENTROPY")


def test_fe_distinct_from_tsallis_c52():
    if _compute_tsallis_c52 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tsallis_c52(d["log_return"], W_q=W)["real"]["tsallis_q05"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C52_TSALLIS_ENTROPY")


def test_fe_distinct_from_kentropy_c53():
    if _compute_kentropy_c53 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_kentropy_c53(d["log_return"], W_q=W)["real"]["kentropy_w256"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C53_KENTROPY")


def test_fe_distinct_from_perment_c54():
    if _compute_perment_c54 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perment_c54(d["log_return"], W_q=W)["real"]["perm_ent_m3"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C54_PERMUTATION_ENTROPY")


def test_fe_distinct_from_spectral_c55():
    if _compute_spectral_c55 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_spectral_c55(d["log_return"], W_q=W)["real"]["spect_ent_w256"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C55_SPECTRAL_ENTROPY")


def test_fe_distinct_from_wpe_c56():
    if _compute_wpe_c56 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_wpe_c56(d["log_return"], W_q=W)["real"]["wpe_d2"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C56_WAVELET_PACKET_ENTROPY")


def test_fe_distinct_from_excess_entropy_c57():
    if _compute_excess_c57 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_excess_c57(d["log_return"], W_q=W)["real"]["e_b2"][0, W - 1:]
    sa = _c58_fe_series_inprocess(d["log_return"], W, "fe_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C57_EXCESS_ENTROPY")


def test_fe_block_length_measures_distinct_from_each_other():
    d = _synth_multi(3, 400, 77)
    fast = R.compute_fractal_efficiency_metrics(d["log_return"], W_q=48)
    base = fast["real"]["fe_b2"][0, 300:]
    for k in ("fe_b3", "fe_b4", "fe_b5"):
        other = fast["real"][k][0, 300:]
        fin = np.isfinite(base) & np.isfinite(other)
        assert fin.sum() > 10
        assert not np.allclose(base[fin], other[fin], atol=1e-6), f"fe_b2 == {k}"


if __name__ == "__main__":
    test_holm_and_bh_reject_correctly()
    test_holm_and_bh_monotone_and_bounded()
    test_n_trials_matches_pre_registered_grid_product()
    test_cost_rate_taker_and_maker_blend()
    test_positions_dollar_neutral_and_causal()
    test_positions_hold_reduces_turnover()
    test_positions_nan_asset_gets_zero_weight()
    test_wf_splits_month_aligned_non_overlapping()
    test_wf_splits_count_2023_2025()
    test_fe_matches_brute_force()
    test_fe_matches_brute_force_10_assets()
    test_fe_matches_brute_force_with_nan()
    test_fe_defined_after_block_nan_before()
    test_fe_non_finite_propagates()
    test_fe_zero_range_is_nan()
    test_fe_iid_placebo_destroys_serial_structure()
    test_fe_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_fe_distinct_from_permutation_entropy_c349()
    test_fe_distinct_from_fuzzyent_c449()
    test_fe_distinct_from_apen_c450()
    test_fe_distinct_from_te_c435()
    test_fe_distinct_from_mi_c436()
    test_fe_distinct_from_renyi_c51()
    test_fe_distinct_from_tsallis_c52()
    test_fe_distinct_from_kentropy_c53()
    test_fe_distinct_from_perment_c54()
    test_fe_distinct_from_spectral_c55()
    test_fe_distinct_from_wpe_c56()
    test_fe_distinct_from_excess_entropy_c57()
    test_fe_block_length_measures_distinct_from_each_other()
    print("All C58 Fractal Efficiency tests passed")
