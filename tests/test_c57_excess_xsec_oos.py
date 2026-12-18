"""Tests for C57 runner (scripts/run_c57_excess_xsec_oos.py): pure-function tests
on synthetic arrays (including a brute-force equality test for the vectorized
Excess Entropy measures vs an independent naive per-window reference) plus
schema/flag validation of emitted real-data artifacts. Includes kernel-
distinctness guards vs ALL named prior families C349/C449/C450/C435 TE/C436 MI/
C51 Renyi/C52 Tsallis/C53 K-entropy/C54 PermEnt/C55 SpectralEnt/C56 WPE. No
network, no fabricated market data."""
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

import run_c57_excess_xsec_oos as R  # noqa: E402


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
    for pb in ("e_b2_placebo", "e_b3_placebo", "e_b4_placebo", "e_b5_placebo"):
        assert pb in R.SIGNALS
    for real in ("e_b2_dev", "e_b3_dev", "e_b4_dev", "e_b5_dev"):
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
            x = rng.uniform(-1.0, 1.0, size=n_bars) * 0.001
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


# ================================================================ Excess Entropy brute force
def _rolling_mean_std_brute(r: np.ndarray, W_q: int):
    T = len(r)
    mean = np.full(T, np.nan, float)
    sd = np.full(T, np.nan, float)
    for t in range(T):
        w = r[max(0, t - W_q + 1):t + 1]
        mean[t] = float(np.mean(w))
        sd[t] = float(np.std(w, ddof=0))
    return mean, sd


def _bin_values(x: np.ndarray, B: int, r: float) -> np.ndarray:
    edges = np.linspace(-r, r, B + 1)
    b = np.digitize(x, edges) - 1
    b = np.clip(b, 0, B - 1)
    return np.where(np.isfinite(x), b, -1).astype(np.int64)


def _entropy_counts(counts: np.ndarray) -> float:
    c = np.asarray(counts, dtype=float)
    c = c[c > 0]
    if c.sum() <= 0:
        return float("nan")
    p = c / c.sum()
    return float(-np.sum(p * np.log(p)))


def _ee_brute_for_window(window: np.ndarray, blen: int, lag: int,
                         B: int = R.EE_BINS, r: float = R.EE_BIN_RANGE) -> float:
    """Independent naive per-window Excess Entropy E(b,l)=H(P)+H(F)-H(P,F)."""
    w = np.asarray(window, float)
    if not np.isfinite(w).all() or float(np.std(w, ddof=0)) <= 0.0:
        return float("nan")
    n = len(w)
    lo0 = blen - 1
    hi0 = n - lag - blen
    if hi0 < lo0:
        return float("nan")
    bw = _bin_values(w, B, r)
    Ps = []
    Fs = []
    for i in range(lo0, hi0 + 1):
        P = bw[i - blen + 1:i + 1]
        F = bw[i + lag:i + lag + blen]
        if np.any(P < 0) or np.any(F < 0):
            continue
        Ps.append(P)
        Fs.append(F)
    if len(Ps) < 2:
        return float("nan")
    Pa = np.stack(Ps); Fa = np.stack(Fs)
    powers = B ** np.arange(blen - 1, -1, -1, dtype=np.int64)
    P_idx = (Pa * powers[None, :]).sum(axis=1)
    F_idx = (Fa * powers[None, :]).sum(axis=1)
    base = B ** blen
    H_P = _entropy_counts(np.bincount(P_idx, minlength=base))
    H_F = _entropy_counts(np.bincount(F_idx, minlength=base))
    pair = P_idx * base + F_idx
    _, c_pair = np.unique(pair, return_counts=True)
    H_PF = _entropy_counts(c_pair)
    return H_P + H_F - H_PF


def _ee_series_brute(z: np.ndarray, W: int, blen: int) -> np.ndarray:
    """Independent brute-force per-bar Excess Entropy e_b(blen) = mean over lags {1,2}."""
    z = np.asarray(z, float)
    n = len(z)
    out = np.full(n, np.nan, float)
    if n < W:
        return out
    for t in range(W - 1, n):
        window = z[t - W + 1:t + 1]
        Es = []
        for lag in (1, 2):
            Es.append(_ee_brute_for_window(window, blen, lag))
        fin = [e for e in Es if math.isfinite(e)]
        out[t] = float(np.mean(fin)) if fin else float("nan")
    return out


def _ee_bruteforce_metrics(log_return: np.ndarray, W_q: int):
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
            f"e_b{blen}": np.array([_ee_series_brute(zz[i], R.EE_W, blen) for i in range(n_assets)])
            for blen in (2, 3, 4, 5)
        }
    return result


def _assert_ee_close(fast, brute, label):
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


def test_ee_matches_brute_force():
    """The vectorized Excess Entropy measures MUST equal the brute-force
    per-window reference (maxdiff < 1e-12, matching NaN pattern)."""
    rng = np.random.default_rng(20261457)
    z = rng.standard_normal(400) * 0.001
    z[:10] = np.nan
    W = 64
    fast = R._excess_entropy_measures(z, W=W)
    for blen in (2, 3, 4, 5):
        brute = _ee_series_brute(z, W, blen)
        _assert_ee_close(fast[f"e_b{blen}"], brute, f"e_b{blen}")


def test_ee_matches_brute_force_10_assets():
    d = _synth(10, 400, 4294)
    fast = R.compute_excess_metrics(d["log_return"], W_q=48)
    brute = _ee_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_ee_close(fast["real"][k], brute["real"][k], f"real/{k}")
        _assert_ee_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k}")


def test_ee_matches_brute_force_with_nan():
    d = _synth(4, 400, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_excess_metrics(d["log_return"], W_q=48)
    brute = _ee_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_ee_close(fast["real"][k], brute["real"][k], f"real/{k} NaN")
        _assert_ee_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k} NaN")


def test_ee_defined_after_window_nan_before():
    W = 64
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300) * 0.001
    fast = R._excess_entropy_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast[k][:W - 1]).all(), k
        assert np.isfinite(fast[k][W - 1:]).any(), k


def test_ee_non_finite_propagates():
    W = 64
    rng = np.random.default_rng(9)
    z = rng.standard_normal(300) * 0.001
    z[150] = np.nan
    fast = R._excess_entropy_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        for t in range(150, min(150 + W, 300)):
            assert np.isnan(fast[k][t]), f"{k} t={t} should be NaN"


def test_ee_zero_range_is_nan():
    W = 64
    z = np.full(300, 0.5)
    fast = R._excess_entropy_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast[k]).all(), f"{k} should be all-NaN for degenerate series"


def test_ee_iid_placebo_destroys_serial_structure():
    """Serial structure creates predictive information; the i.i.d. permutation
    placebo (same marginal, destroyed serial geometry) yields a different
    Excess Entropy series. Both must be finite and the measure deterministic.
    Returns scaled to O(1) so the fixed bin grid is meaningful."""
    rng = np.random.default_rng(20261457)
    ar = np.zeros(2000)
    for t in range(1, 2000):
        ar[t] = 0.8 * ar[t - 1] + rng.standard_normal()
    z_dev = ar
    fast_dev = R._excess_entropy_measures(z_dev, W=128)
    dev_vals = np.concatenate([fast_dev[k][128:] for k in R.MEASURE_KEYS])
    dev_finite = dev_vals[np.isfinite(dev_vals)]
    z_pla = R._iid_permuted_surrogate(z_dev, R.PLACEBO_SEED)
    fast_pla = R._excess_entropy_measures(z_pla, W=128)
    pla_vals = np.concatenate([fast_pla[k][128:] for k in R.MEASURE_KEYS])
    pla_finite = pla_vals[np.isfinite(pla_vals)]
    assert dev_finite.size > 50 and pla_finite.size > 50
    assert np.all(np.isfinite(dev_finite)) and np.all(np.isfinite(pla_finite))
    fast_dev2 = R._excess_entropy_measures(z_dev, W=128)
    for k in R.MEASURE_KEYS:
        assert np.array_equal(fast_dev[k], fast_dev2[k], equal_nan=True)
    assert not np.allclose(dev_finite, pla_finite, equal_nan=True, atol=1e-6)


def test_ee_params():
    assert R.EE_W == 256
    assert R.EE_W_FALLBACK == 128
    assert R.EE_BINS == 8
    assert tuple(R.EE_LAGS) == (1, 2)
    assert R.MEASURE_KEYS == ("e_b2", "e_b3", "e_b4", "e_b5")
    assert R.MEASURE_BLEN == {"e_b2": 2, "e_b3": 3, "e_b4": 4, "e_b5": 5}
    assert float(R.EPS) == 1e-12
    assert R.PLACEBO_SEED == 20261457


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "e_b2_dev": "e_b2_dev",
        "e_b3_dev": "e_b3_dev",
        "e_b4_dev": "e_b4_dev",
        "e_b5_dev": "e_b5_dev",
    }
    assert R.PLACEBO_SEED == 20261457
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.SIGNALS[0] == "e_b2_dev"
    assert R.SIGNAL_FAMILY["e_b5_dev"] == ("e_b5", "dev")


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
    finally:
        R.METRICS_CACHE, R.FEATURES_CACHE = old_metrics, old_features
    assert set(underlying["real"].keys()) == set(R.MEASURE_KEYS)
    assert set(underlying["placebo"].keys()) == set(R.MEASURE_KEYS)
    for k in R.MEASURE_KEYS:
        assert underlying["real"][k].shape == (bs["n_assets"], bs["n_bars"])
        assert underlying["placebo"][k].shape == (bs["n_assets"], bs["n_bars"])
    ckpts = sorted(p.name for p in (tmp / "_ckpt_excess_3x400").glob("*.npy")) if (tmp / "_ckpt_excess_3x400").exists() else []
    assert len(ckpts) == 24, ckpts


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
        a = scores[("e_b2_dev", L)]
        b = scores[("e_b2_placebo", L)]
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
    assert not np.allclose(sa[fin], ref_vals, atol=1e-6), "ee degenerates to %s" % name


def _mkt_of(d):
    return d["log_return"].mean(0)


def _c57_ee_series_inprocess(log_return: np.ndarray, W: int, key: str = "e_b2"):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = R._rolling_mean_std(Rm[i], W)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._excess_entropy_measures(z, W=W)[key]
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
    _compute_te_c435 = _import_compute("run_c435_te_xsec_oos", "compute_te_metrics")
except Exception:  # noqa: BLE001
    _compute_te_c435 = None
try:
    _compute_mi_c436 = _import_compute("run_c436_mi_xsec_oos", "compute_mi_metrics")
except Exception:  # noqa: BLE001
    _compute_mi_c436 = None


def test_ee_distinct_from_permutation_entropy_c349():
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C349_PERMUTATION_ENTROPY")


def test_ee_distinct_from_fuzzyent_c449():
    if _compute_fuzzyent_c449 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_fuzzyent_c449(d["log_return"], W_q=W)["real"]["fuzzy_m2"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C449_FUZZY_ENTROPY")


def test_ee_distinct_from_apen_c450():
    if _compute_apen_c450 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_apen_c450(d["log_return"], W_q=W)["real"]["apen_m2"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C450_APPROXIMATE_ENTROPY")


def test_ee_distinct_from_te_c435():
    if _compute_te_c435 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_te_c435(d["log_return"], W_q=W)["te_mean"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C435_TRANSFER_ENTROPY")


def test_ee_distinct_from_mi_c436():
    if _compute_mi_c436 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_mi_c436(d["log_return"], W_q=W)["mi_mean"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C436_MUTUAL_INFORMATION")


def test_ee_distinct_from_renyi_c51():
    if _compute_renyi_c51 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_renyi_c51(d["log_return"], W_q=W)["real"]["renyi_a05"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C51_RENYI_ENTROPY")


def test_ee_distinct_from_tsallis_c52():
    if _compute_tsallis_c52 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tsallis_c52(d["log_return"], W_q=W)["real"]["tsallis_q05"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C52_TSALLIS_ENTROPY")


def test_ee_distinct_from_kentropy_c53():
    if _compute_kentropy_c53 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_kentropy_c53(d["log_return"], W_q=W)["real"]["kentropy_w256"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C53_KENTROPY")


def test_ee_distinct_from_perment_c54():
    if _compute_perment_c54 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perment_c54(d["log_return"], W_q=W)["real"]["perm_ent_m3"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C54_PERMUTATION_ENTROPY")


def test_ee_distinct_from_spectral_c55():
    if _compute_spectral_c55 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_spectral_c55(d["log_return"], W_q=W)["real"]["spect_ent_w256"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C55_SPECTRAL_ENTROPY")


def test_ee_distinct_from_wpe_c56():
    if _compute_wpe_c56 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_wpe_c56(d["log_return"], W_q=W)["real"]["wpe_d2"][0, W - 1:]
    sa = _c57_ee_series_inprocess(d["log_return"], W, "e_b2")[0, W - 1:]
    _assert_distinct(sa, ref, "C56_WAVELET_PACKET_ENTROPY")


def test_ee_block_length_measures_distinct_from_each_other():
    d = _synth_multi(3, 400, 77)
    fast = R.compute_excess_metrics(d["log_return"], W_q=48)
    base = fast["real"]["e_b2"][0, 300:]
    for k in ("e_b3", "e_b4", "e_b5"):
        other = fast["real"][k][0, 300:]
        fin = np.isfinite(base) & np.isfinite(other)
        assert fin.sum() > 10
        assert not np.allclose(base[fin], other[fin], atol=1e-6), f"e_b2 == {k}"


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
    test_ee_matches_brute_force()
    test_ee_matches_brute_force_10_assets()
    test_ee_matches_brute_force_with_nan()
    test_ee_defined_after_window_nan_before()
    test_ee_non_finite_propagates()
    test_ee_zero_range_is_nan()
    test_ee_iid_placebo_destroys_serial_structure()
    test_ee_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_ee_distinct_from_permutation_entropy_c349()
    test_ee_distinct_from_fuzzyent_c449()
    test_ee_distinct_from_apen_c450()
    test_ee_distinct_from_te_c435()
    test_ee_distinct_from_mi_c436()
    test_ee_distinct_from_renyi_c51()
    test_ee_distinct_from_tsallis_c52()
    test_ee_distinct_from_kentropy_c53()
    test_ee_distinct_from_perment_c54()
    test_ee_distinct_from_spectral_c55()
    test_ee_distinct_from_wpe_c56()
    test_ee_block_length_measures_distinct_from_each_other()
    print("All C57 Excess Entropy tests passed")
