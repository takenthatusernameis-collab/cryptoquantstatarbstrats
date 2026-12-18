"""Tests for C56 runner (scripts/run_c56_wpe_xsec_oos.py): pure-function tests
on synthetic arrays (including a brute-force equality test for the vectorized
Haar Wavelet-Packet Entropy measures vs an independent naive recursive
reference) plus schema/flag validation of emitted real-data artifacts.
Includes kernel-distinctness guards vs ALL named prior families C349/C449/
C450/C51 Renyi/C52 Tsallis/C53 K-entropy/C54 PermEnt/C55 SpectralEnt. No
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

import run_c56_wpe_xsec_oos as R  # noqa: E402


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
    for pb in ("wpe_d2_placebo", "wpe_d3_placebo", "wpe_d4_placebo", "wpe_d3_centroid_placebo"):
        assert pb in R.SIGNALS
    for real in ("wpe_d2_dev", "wpe_d3_dev", "wpe_d4_dev", "wpe_d3_centroid_dev"):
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


# ================================================================ Haar wavelet-packet brute force
def _rolling_mean_std_brute(r: np.ndarray, W_q: int):
    """Independent per-bar trailing mean/std over [t-W_q+1, t] (expanding early)."""
    T = len(r)
    mean = np.full(T, np.nan, float)
    sd = np.full(T, np.nan, float)
    for t in range(T):
        w = r[max(0, t - W_q + 1):t + 1]
        mean[t] = float(np.mean(w))
        sd[t] = float(np.std(w, ddof=0))
    return mean, sd


def _wpe_brute_measures(window: np.ndarray) -> dict:
    """Independent naive recursive Haar Wavelet-Packet decomposition for one
    window, returning the four pre-registered measures (or NaN)."""
    x = np.asarray(window, float)
    if not np.isfinite(x).all():
        return {k: float("nan") for k in R.MEASURE_KEYS}
    W = len(x)
    if W < 2:
        return {k: float("nan") for k in R.MEASURE_KEYS}
    sd = float(np.std(x, ddof=0))
    if not math.isfinite(sd) or sd <= 0.0:
        return {k: float("nan") for k in R.MEASURE_KEYS}
    a = (x[0::2] + x[1::2]) / np.sqrt(2.0)
    d = (x[0::2] - x[1::2]) / np.sqrt(2.0)
    nodes = [a, d]
    energies = {0: np.array([np.sum(x * x)]), 1: np.array([np.sum(a * a), np.sum(d * d)])}
    for depth in (2, 3, 4):
        new = []
        for nd in nodes:
            aa = (nd[0::2] + nd[1::2]) / np.sqrt(2.0)
            dd = (nd[0::2] - nd[1::2]) / np.sqrt(2.0)
            new.extend([aa, dd])
        nodes = new
        energies[depth] = np.array([np.sum(n * n) for n in nodes])
    out = {}
    for depth, key in ((2, "wpe_d2"), (3, "wpe_d3"), (4, "wpe_d4")):
        E = energies[depth]
        tot = float(E.sum())
        if tot <= 0:
            out[key] = float("nan")
            continue
        p = E / tot
        p_pos = p[p > 0]
        out[key] = float(-np.sum(p_pos * np.log(p_pos))) if len(p_pos) else float("nan")
    E3 = energies[3]
    tot3 = float(E3.sum())
    if tot3 <= 0:
        out["wpe_d3_centroid"] = float("nan")
    else:
        out["wpe_d3_centroid"] = float(np.sum(np.arange(E3.shape[0]) * E3) / tot3)
    return out


def _wpe_series_brute(z: np.ndarray, W: int) -> dict:
    """Independent brute-force per-window WPE measures for one asset."""
    z = np.asarray(z, float)
    n = len(z)
    out = {k: np.full(n, np.nan, float) for k in R.MEASURE_KEYS}
    for t in range(W - 1, n):
        window = z[t - W + 1:t + 1]
        if not np.isfinite(window).all():
            continue
        sd = float(np.std(window, ddof=0))
        if not math.isfinite(sd) or sd <= 0.0:
            continue
        vals = _wpe_brute_measures(window)
        for k in R.MEASURE_KEYS:
            out[k][t] = vals[k]
    return out


def _wpe_bruteforce_metrics(log_return: np.ndarray, W_q: int):
    """Independent brute-force WPE metrics for a panel (real branch; placebo via
    the runner's deterministic i.i.d. permutation)."""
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
        result[kind] = {k: np.array([_wpe_series_brute(zz[i], R.WPE_W)[k] for i in range(n_assets)])
                        for k in R.MEASURE_KEYS}
    return result


# ================================================================ WPE brute-force equality
def _assert_wpe_close(fast, brute, label):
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


def test_wpe_matches_brute_force():
    """The vectorized Haar Wavelet-Packet measures MUST equal the brute-force
    recursive per-window reference (maxdiff < 1e-12, matching NaN pattern)."""
    rng = np.random.default_rng(20261456)
    z = rng.standard_normal(400) * 0.001
    z[:10] = np.nan  # exercise NaN propagation
    W = 64
    fast = R._wpe_all_measures(z, W=W)
    brute = {k: _wpe_series_brute(z, W)[k] for k in R.MEASURE_KEYS}
    for k in R.MEASURE_KEYS:
        _assert_wpe_close(fast[k], brute[k], k)


def test_wpe_matches_brute_force_10_assets():
    """Brute-force equality with the full 10-asset panel width through
    compute_wpe_metrics (real branch, W_q=48)."""
    d = _synth(10, 400, 4294)
    fast = R.compute_wpe_metrics(d["log_return"], W_q=48)
    brute = _wpe_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_wpe_close(fast["real"][k], brute["real"][k], f"real/{k}")
        _assert_wpe_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k}")


def test_wpe_matches_brute_force_with_nan():
    """Brute-force equality when the panel contains NaNs (propagates to NaN windows)."""
    d = _synth(4, 400, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_wpe_metrics(d["log_return"], W_q=48)
    brute = _wpe_bruteforce_metrics(d["log_return"], 48)
    for k in R.MEASURE_KEYS:
        _assert_wpe_close(fast["real"][k], brute["real"][k], f"real/{k} NaN")
        _assert_wpe_close(fast["placebo"][k], brute["placebo"][k], f"placebo/{k} NaN")


def test_wpe_defined_after_window_nan_before():
    W = 64
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300) * 0.001
    fast = R._wpe_all_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast[k][:W - 1]).all(), k
        assert np.isfinite(fast[k][W - 1:]).any(), k


def test_wpe_non_finite_propagates():
    W = 64
    rng = np.random.default_rng(9)
    z = rng.standard_normal(300) * 0.001
    z[150] = np.nan
    fast = R._wpe_all_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        for t in range(150, min(150 + W, 300)):
            assert np.isnan(fast[k][t]), f"{k} t={t} should be NaN"


def test_wpe_zero_range_is_nan():
    W = 64
    z = np.full(300, 0.5)
    fast = R._wpe_all_measures(z, W=W)
    for k in R.MEASURE_KEYS:
        assert np.isnan(fast[k]).all(), f"{k} should be all-NaN for degenerate series"


def test_wpe_params():
    assert R.WPE_W == 256
    assert R.WPE_W_FALLBACK == 128
    assert tuple(R.WPE_DEPTHS) == (2, 3, 4)
    assert R.WPE_CENTROID_DEPTH == 3
    assert R.MEASURE_KEYS == ("wpe_d2", "wpe_d3", "wpe_d4", "wpe_d3_centroid")
    assert R.MEASURE_DEPTH == {"wpe_d2": 2, "wpe_d3": 3, "wpe_d4": 4, "wpe_d3_centroid": 3}
    assert R.MEASURE_IS_CENTROID == {"wpe_d2": False, "wpe_d3": False, "wpe_d4": False, "wpe_d3_centroid": True}
    assert float(R.EPS) == 1e-12
    assert R.PLACEBO_SEED == 20261456


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "wpe_d2_dev": "wpe_d2_dev",
        "wpe_d3_dev": "wpe_d3_dev",
        "wpe_d4_dev": "wpe_d4_dev",
        "wpe_d3_centroid_dev": "wpe_d3_centroid_dev",
    }
    assert R.PLACEBO_SEED == 20261456
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.SIGNALS[0] == "wpe_d2_dev"
    assert R.SIGNAL_FAMILY["wpe_d3_centroid_dev"] == ("wpe_d3_centroid", "dev")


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
    ckpts = sorted(p.name for p in (tmp / "_ckpt_wpe_3x400").glob("*.npy")) if (tmp / "_ckpt_wpe_3x400").exists() else []
    # 3 assets x 4 keys x 2 branches = 24 per-(asset,key) checkpoints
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
    # a real and placebo score for the same base key must differ somewhere
    for L in R.LOOKBACKS:
        a = scores[("wpe_d2_dev", L)]
        b = scores[("wpe_d2_placebo", L)]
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
    assert not np.allclose(sa[fin], ref_vals, atol=1e-6), "wpe degenerates to %s" % name


def _mkt_of(d):
    return d["log_return"].mean(0)


def _c56_wpe_series_inprocess(log_return: np.ndarray, W: int, key: str = "wpe_d2"):
    """Standardize each asset with causal W_q=W, then compute the C56 WPE measure
    with packet window W (matching the pre-registered window)."""
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd, _ = R._rolling_mean_std(Rm[i], W)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._wpe_all_measures(z, W=W)[key]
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


# ---- distinctness guards ----
def test_wpe_distinct_from_permutation_entropy_c349():
    """Haar Wavelet-Packet Entropy must be distinct from C349 basic permutation/ordinal-pattern entropy."""
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C349_PERMUTATION_ENTROPY")


def test_wpe_distinct_from_fuzzyent_c449():
    if _compute_fuzzyent_c449 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_fuzzyent_c449(d["log_return"], W_q=W)["real"]["fuzzy_m2"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C449_FUZZY_ENTROPY")


def test_wpe_distinct_from_apen_c450():
    if _compute_apen_c450 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_apen_c450(d["log_return"], W_q=W)["real"]["apen_m2"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C450_APPROXIMATE_ENTROPY")


def test_wpe_distinct_from_renyi_c51():
    """Haar Wavelet-Packet Entropy must be distinct from C51 Renyi Entropy."""
    if _compute_renyi_c51 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_renyi_c51(d["log_return"], W_q=W)["real"]["renyi_a05"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C51_RENYI_ENTROPY")


def test_wpe_distinct_from_tsallis_c52():
    if _compute_tsallis_c52 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tsallis_c52(d["log_return"], W_q=W)["real"]["tsallis_q05"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C52_TSALLIS_ENTROPY")


def test_wpe_distinct_from_kentropy_c53():
    if _compute_kentropy_c53 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_kentropy_c53(d["log_return"], W_q=W)["real"]["kentropy_w256"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C53_KENTROPY")


def test_wpe_distinct_from_perment_c54():
    if _compute_perment_c54 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perment_c54(d["log_return"], W_q=W)["real"]["perm_ent_m3"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C54_PERMUTATION_ENTROPY")


def test_wpe_distinct_from_spectral_c55():
    """Haar Wavelet-Packet Entropy must be distinct from C55 Spectral Entropy."""
    if _compute_spectral_c55 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_spectral_c55(d["log_return"], W_q=W)["real"]["spect_ent_w256"][0, W - 1:]
    sa = _c56_wpe_series_inprocess(d["log_return"], W, "wpe_d2")[0, W - 1:]
    _assert_distinct(sa, ref, "C55_SPECTRAL_ENTROPY")


def test_wpe_depth_measures_distinct_from_each_other():
    """The four WPE measures (d2 entropy, d3 entropy, d4 entropy, d3 centroid)
    must not collapse to the same series."""
    d = _synth_multi(3, 400, 77)
    fast = R.compute_wpe_metrics(d["log_return"], W_q=48)
    base = fast["real"]["wpe_d2"][0, 300:]
    for k in ("wpe_d3", "wpe_d4", "wpe_d3_centroid"):
        other = fast["real"][k][0, 300:]
        fin = np.isfinite(base) & np.isfinite(other)
        assert fin.sum() > 10
        assert not np.allclose(base[fin], other[fin], atol=1e-6), f"wpe_d2 == {k}"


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
    test_wpe_matches_brute_force()
    test_wpe_matches_brute_force_10_assets()
    test_wpe_matches_brute_force_with_nan()
    test_wpe_defined_after_window_nan_before()
    test_wpe_non_finite_propagates()
    test_wpe_zero_range_is_nan()
    test_wpe_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_wpe_distinct_from_permutation_entropy_c349()
    test_wpe_distinct_from_fuzzyent_c449()
    test_wpe_distinct_from_apen_c450()
    test_wpe_distinct_from_renyi_c51()
    test_wpe_distinct_from_tsallis_c52()
    test_wpe_distinct_from_kentropy_c53()
    test_wpe_distinct_from_perment_c54()
    test_wpe_distinct_from_spectral_c55()
    test_wpe_depth_measures_distinct_from_each_other()
    print("All C56 Haar Wavelet-Packet Entropy tests passed")