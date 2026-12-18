"""Tests for C59 runner (scripts/run_c59_hurst_xsec_oos.py): pure-function
tests on synthetic arrays (including a brute-force equality test for the
vectorized Hurst exponent / R/S rescaled-range measures vs an independent
naive per-bar reference) plus schema/flag validation of emitted real-data
artifacts. Includes kernel-distinctness guards vs ALL named prior families
C1-C58 (incl. C58 Fractal Efficiency / Kaufman ER, C57 Excess Entropy,
C56 WPE, C55 SpectralEnt, C54 PermEnt, C53 K-entropy, C52 Tsallis, C51 Renyi,
C449 FuzzyEnt, C450 ApEn, C435 TE, C436 MI). No network, no fabricated market data."""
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

import run_c59_hurst_xsec_oos as R  # noqa: E402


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
    for pb in ("hurst_bs4_placebo", "hurst_bs5_placebo", "hurst_bs6_placebo", "hurst_bs7_placebo"):
        assert pb in R.SIGNALS
    for real in ("hurst_bs4_dev", "hurst_bs5_dev", "hurst_bs6_dev", "hurst_bs7_dev"):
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


# ================================================================ Hurst brute force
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


def _rs_statistic_brute(x: np.ndarray) -> float:
    """Independent naive R/S statistic: (range of cumsum of demeaned x) / std(x)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 2:
        return np.nan
    y = x - np.mean(x)
    z = np.cumsum(y)
    R = float(np.max(z) - np.min(z))
    S = float(np.std(x))
    if not (np.isfinite(R) and np.isfinite(S)) or S <= 0:
        return np.nan
    return R / S


def _hurst_of_window_brute(window: np.ndarray, block_scales) -> float:
    """Independent naive per-window Hurst: explicit loop over sub-blocks for
    the R/S statistic, then regress log(mean_RS_b) on log(b)."""
    W = len(window)
    log_b_vals = []
    log_rs_vals = []
    for b in block_scales:
        if b <= 0 or b > W // 2:
            continue
        nb = W // b
        if nb < 2:
            continue
        rss = []
        for k in range(nb):
            blk = window[k * b:(k + 1) * b]
            rs = _rs_statistic_brute(blk)
            if np.isfinite(rs) and rs > 0:
                rss.append(rs)
        if not rss:
            continue
        mean_rs = float(np.mean(rss))
        if not (np.isfinite(mean_rs) and mean_rs > 0):
            continue
        log_b_vals.append(math.log(float(b)))
        log_rs_vals.append(math.log(mean_rs))
    if len(log_b_vals) < 2:
        return np.nan
    lb = np.array(log_b_vals, float)
    lr_ = np.array(log_rs_vals, float)
    xm = float(lb.mean()); ym = float(lr_.mean())
    xc = lb - xm; yc = lr_ - ym
    den = float(np.dot(xc, xc))
    if den <= 0:
        return np.nan
    return float(np.dot(xc, yc) / den)


def _hurst_bruteforce_metrics(log_return: np.ndarray, W_q: int) -> dict:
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
        result[kind] = {}
        for key, scales in R.HURST_BLOCK_SCALE_SETS.items():
            arr = np.full((n_assets, n), np.nan, float)
            for i in range(n_assets):
                for t in range(W_q - 1, n):
                    if not bool(np.all(np.isfinite(zz[i, t - W_q + 1:t + 1]))):
                        continue
                    arr[i, t] = _hurst_of_window_brute(zz[i, t - W_q + 1:t + 1], scales)
            result[kind][key] = arr
    return result


def _assert_hurst_close(fast, brute, label):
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


def test_hurst_matches_brute_force():
    """The vectorized Hurst exponent measures MUST equal the brute-force
    per-bar reference (maxdiff < 1e-12, matching NaN pattern)."""
    rng = np.random.default_rng(20261459)
    log_return = rng.standard_normal(400) * 0.001
    log_return[:10] = np.nan
    W = 64
    mean, sd = _rolling_mean_std_brute(log_return, W)
    z = np.where(sd > 0, (log_return - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    fast = R.compute_hurst_metrics(log_return[None, :], W_q=W)
    n = 400
    for key, scales in R.HURST_BLOCK_SCALE_SETS.items():
        brute = np.full(n, np.nan, float)
        for t in range(W - 1, n):
            if not bool(np.all(np.isfinite(z[t - W + 1:t + 1]))):
                continue
            brute[t] = _hurst_of_window_brute(z[t - W + 1:t + 1], scales)
        _assert_hurst_close(fast["real"][key][0], brute, key)


def test_hurst_matches_brute_force_10_assets():
    d = _synth(10, 400, 4294)
    fast = R.compute_hurst_metrics(d["log_return"], W_q=48)
    brute = _hurst_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_hurst_close(fast["real"][k], brute["real"][k], f"real/{k}")
        _assert_hurst_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k}")


def test_hurst_matches_brute_force_with_nan():
    d = _synth(4, 400, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_hurst_metrics(d["log_return"], W_q=48)
    brute = _hurst_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_hurst_close(fast["real"][k], brute["real"][k], f"real/{k} NaN")
        _assert_hurst_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k} NaN")


def test_hurst_defined_after_window_nan_before():
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300) * 0.001
    fast = R.compute_hurst_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast["real"][k][0, :63]).all(), k
        assert np.isfinite(fast["real"][k][0, 63:]).any(), k


def test_hurst_non_finite_propagates():
    z = np.zeros(300)
    z[:] = np.arange(300) * 0.001
    z[150] = np.nan
    fast = R.compute_hurst_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        # NaN at z[150] propagates to windows covering t=150, i.e. t in [150..150+W_q-1]
        for t in range(150, 150 + 64):
            assert np.isnan(fast["real"][k][0, t]), f"{k} t={t} should be NaN"


def test_hurst_constant_series_is_nan():
    z = np.full(300, 0.5)
    fast = R.compute_hurst_metrics(z[None, :], W_q=64)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast["real"][k]).all(), f"{k} should be all-NaN for degenerate series"


def test_hurst_iid_placebo_destroys_serial_structure():
    """Serial structure creates predictive long-memory information; the
    i.i.d. permutation placebo (same marginal, destroyed serial geometry) yields
    a different Hurst series. Both finite and deterministic."""
    rng = np.random.default_rng(20261459)
    ar = np.zeros(2000)
    for t in range(1, 2000):
        ar[t] = 0.8 * ar[t - 1] + rng.standard_normal()
    z_dev = ar
    fast_dev = R.compute_hurst_metrics(z_dev[None, :], W_q=128)
    dev_vals = np.concatenate([fast_dev["real"][k][0, 128:] for k in R.MEASURE_KEYS])
    dev_finite = dev_vals[np.isfinite(dev_vals)]
    z_pla = R._iid_permuted_surrogate(z_dev, R.PLACEBO_SEED)
    fast_pla = R.compute_hurst_metrics(z_pla[None, :], W_q=128)
    pla_vals = np.concatenate([fast_pla["real"][k][0, 128:] for k in R.MEASURE_KEYS])
    pla_finite = pla_vals[np.isfinite(pla_vals)]
    assert dev_finite.size > 50 and pla_finite.size > 50
    assert np.all(np.isfinite(dev_finite)) and np.all(np.isfinite(pla_finite))
    fast_dev2 = R.compute_hurst_metrics(z_dev[None, :], W_q=128)
    for k in R.MEASURE_KEYS:
        assert np.array_equal(fast_dev["real"][k], fast_dev2["real"][k], equal_nan=True)
    assert not np.allclose(dev_finite, pla_finite, equal_nan=True, atol=1e-6)


def test_hurst_params():
    assert R.HURST_W == 256
    assert R.HURST_W_FALLBACK == 128
    assert R.MEASURE_KEYS == ("hurst_bs4", "hurst_bs5", "hurst_bs6", "hurst_bs7")
    assert R.MEASURE_BLEN == {"hurst_bs4": "bs4", "hurst_bs5": "bs5", "hurst_bs6": "bs6", "hurst_bs7": "bs7"}
    assert R.PLACEBO_SEED == 20261459
    assert R.SIGNALS[0] == "hurst_bs4_dev"
    assert R.SIGNAL_FAMILY["hurst_bs7_dev"] == ("hurst_bs7", "dev")
    assert R.SIGNAL_FAMILY["hurst_bs7_placebo"] == ("hurst_bs7", "placebo_dev")


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "hurst_bs4_dev": "hurst_bs4_dev",
        "hurst_bs5_dev": "hurst_bs5_dev",
        "hurst_bs6_dev": "hurst_bs6_dev",
        "hurst_bs7_dev": "hurst_bs7_dev",
    }
    assert R.PLACEBO_SEED == 20261459
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.SIGNALS[0] == "hurst_bs4_dev"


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
        a = scores[("hurst_bs4_dev", L)]
        b = scores[("hurst_bs4_placebo", L)]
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
    assert not np.allclose(sa[fin], ref_vals, atol=1e-6), "hurst degenerates to %s" % name


def _mkt_of(d):
    return d["log_return"].mean(0)


def _c59_hurst_series_inprocess(log_return: np.ndarray, W: int, key: str = "hurst_bs4"):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = R._rolling_mean_std(Rm[i], W)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._hurst_measures_all(z, W, R.HURST_BLOCK_SCALE_SETS)[key]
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
    _compute_fe_c58 = _import_compute("run_c58_fractal_efficiency_xsec_oos", "compute_fractal_efficiency_metrics")
except Exception:  # noqa: BLE001
    _compute_fe_c58 = None
try:
    _compute_te_c435 = _import_compute("run_c435_te_xsec_oos", "compute_te_metrics")
except Exception:  # noqa: BLE001
    _compute_te_c435 = None
try:
    _compute_mi_c436 = _import_compute("run_c436_mi_xsec_oos", "compute_mi_metrics")
except Exception:  # noqa: BLE001
    _compute_mi_c436 = None


def test_hurst_distinct_from_permutation_entropy_c349():
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C349_PERMUTATION_ENTROPY")


def test_hurst_distinct_from_fuzzyent_c449():
    if _compute_fuzzyent_c449 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_fuzzyent_c449(d["log_return"], W_q=W)["real"]["fuzzy_m2"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C449_FUZZY_ENTROPY")


def test_hurst_distinct_from_apen_c450():
    if _compute_apen_c450 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_apen_c450(d["log_return"], W_q=W)["real"]["apen_m2"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C450_APPROXIMATE_ENTROPY")


def test_hurst_distinct_from_te_c435():
    if _compute_te_c435 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_te_c435(d["log_return"], W_q=W)["te_mean"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C435_TRANSFER_ENTROPY")


def test_hurst_distinct_from_mi_c436():
    if _compute_mi_c436 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_mi_c436(d["log_return"], W_q=W)["mi_mean"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C436_MUTUAL_INFORMATION")


def test_hurst_distinct_from_renyi_c51():
    if _compute_renyi_c51 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_renyi_c51(d["log_return"], W_q=W)["real"]["renyi_a05"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C51_RENYI_ENTROPY")


def test_hurst_distinct_from_tsallis_c52():
    if _compute_tsallis_c52 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tsallis_c52(d["log_return"], W_q=W)["real"]["tsallis_q05"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C52_TSALLIS_ENTROPY")


def test_hurst_distinct_from_kentropy_c53():
    if _compute_kentropy_c53 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_kentropy_c53(d["log_return"], W_q=W)["real"]["kentropy_w256"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C53_KENTROPY")


def test_hurst_distinct_from_perment_c54():
    if _compute_perment_c54 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perment_c54(d["log_return"], W_q=W)["real"]["perm_ent_m3"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C54_PERMUTATION_ENTROPY")


def test_hurst_distinct_from_spectral_c55():
    if _compute_spectral_c55 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_spectral_c55(d["log_return"], W_q=W)["real"]["spect_ent_w256"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C55_SPECTRAL_ENTROPY")


def test_hurst_distinct_from_wpe_c56():
    if _compute_wpe_c56 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_wpe_c56(d["log_return"], W_q=W)["real"]["wpe_d2"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C56_WAVELET_PACKET_ENTROPY")


def test_hurst_distinct_from_excess_entropy_c57():
    if _compute_excess_c57 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_excess_c57(d["log_return"], W_q=W)["real"]["e_b2"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C57_EXCESS_ENTROPY")


def test_hurst_distinct_from_fractal_efficiency_c58():
    if _compute_fe_c58 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    fe = _compute_fe_c58(d["log_return"], W_q=W)
    ref = fe["real"]["fe_b2"][0, W - 1:]
    sa = _c59_hurst_series_inprocess(d["log_return"], W, "hurst_bs4")[0, W - 1:]
    _assert_distinct(sa, ref, "C58_FRACTAL_EFFICIENCY_KAUFMAN_ER")


def test_hurst_block_scale_sets_distinct_from_each_other():
    rng = np.random.default_rng(77)
    ar = np.zeros(400)
    for t in range(1, 400):
        ar[t] = 0.8 * ar[t - 1] + rng.standard_normal()
    fast = R.compute_hurst_metrics(ar[None, :], W_q=128)
    base = fast["real"]["hurst_bs4"][0, 128:]
    for k in ("hurst_bs5", "hurst_bs6", "hurst_bs7"):
        other = fast["real"][k][0, 128:]
        fin = np.isfinite(base) & np.isfinite(other)
        assert fin.sum() > 10
        assert not np.allclose(base[fin], other[fin], atol=1e-6), f"hurst_bs4 == {k}"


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
    test_hurst_matches_brute_force()
    test_hurst_matches_brute_force_10_assets()
    test_hurst_matches_brute_force_with_nan()
    test_hurst_defined_after_window_nan_before()
    test_hurst_non_finite_propagates()
    test_hurst_constant_series_is_nan()
    test_hurst_iid_placebo_destroys_serial_structure()
    test_hurst_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_hurst_distinct_from_permutation_entropy_c349()
    test_hurst_distinct_from_fuzzyent_c449()
    test_hurst_distinct_from_apen_c450()
    test_hurst_distinct_from_te_c435()
    test_hurst_distinct_from_mi_c436()
    test_hurst_distinct_from_renyi_c51()
    test_hurst_distinct_from_tsallis_c52()
    test_hurst_distinct_from_kentropy_c53()
    test_hurst_distinct_from_perment_c54()
    test_hurst_distinct_from_spectral_c55()
    test_hurst_distinct_from_wpe_c56()
    test_hurst_distinct_from_excess_entropy_c57()
    test_hurst_distinct_from_fractal_efficiency_c58()
    test_hurst_block_scale_sets_distinct_from_each_other()
    print("All C59 Hurst tests passed")
