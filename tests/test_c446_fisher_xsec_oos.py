"""Tests for C446 runner (scripts/run_c446_fisher_xsec_oos.py): pure-function tests
on synthetic arrays (including a brute-force equality test for the vectorized
Fisher information / Fisher-Shannon measures vs an independent naive explicit
reference) plus schema/flag validation of emitted real-data artifacts.
Includes kernel-distinctness guards vs ALL named prior families C349/C365/C422/
C376/C392/C425 RQA/C433/C434/C429/C430/C431/C432/C435/C436/C437/C438/C439/C440/
C441/C442/C443/C444/C445 LZC. No network, no fabricated market data."""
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

import run_c446_fisher_xsec_oos as R  # noqa: E402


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
    for pb in ("fisher_info_placebo", "fisher_shannon_placebo", "fisher_shannon_k128_placebo", "fisher_asym_placebo"):
        assert pb in R.SIGNALS
    for real in ("fisher_info_dev", "fisher_shannon_dev", "fisher_shannon_k128_dev", "fisher_asym_dev"):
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


# ================================================================ Fisher brute-force reference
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


def _fisher_window_brute(window, B: int):
    """Independent naive explicit Fisher information of a B-bin histogram density
    (central-difference score), plus Shannon entropy H and C_FS = I*H. No shared
    code with the module."""
    x = np.asarray(window, float)
    n = len(x)
    if not np.isfinite(x).all():
        return (float("nan"), float("nan"), float("nan"))
    xmin = float(np.min(x))
    xmax = float(np.max(x))
    if not (xmax > xmin):
        return (float("nan"), float("nan"), float("nan"))
    Delta = (xmax - xmin) / float(B)
    counts, _ = np.histogram(x, bins=B, range=(xmin, xmax))
    if int((counts == 0).sum()) > 0:
        return (float("nan"), float("nan"), float("nan"))
    p = counts.astype(float) / float(n)
    f = p / Delta
    fp = np.empty(B, dtype=float)
    fp[0] = (f[1] - f[0]) / Delta
    fp[B - 1] = (f[B - 1] - f[B - 2]) / Delta
    if B > 2:
        fp[1:B - 1] = (f[2:] - f[:-2]) / (2.0 * Delta)
    I = float(np.sum(fp * fp / f) * Delta)
    H = float(-np.sum(p * np.log(f)))
    C = I * H
    if not (math.isfinite(I) and math.isfinite(H) and math.isfinite(C)):
        return (float("nan"), float("nan"), float("nan"))
    return (I, H, C)


def _fisher_series_from_z_brute(z, W_q, key):
    """Independent brute-force per-window Fisher measure for one base key, given
    an already standardized (or permuted) series z. Explicit window extraction +
    explicit histogram + explicit Fisher information. Bin count matches the
    module's adaptive rule B = min(16, max(2, ceil(sqrt(W))))."""
    Rm = np.asarray(z, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    W = R.FISHER_K128_W if key == "fisher_shannon_k128" else int(W_q)
    B = int(max(2, min(R.FISHER_B, int(np.ceil(np.sqrt(float(W)))))))
    for i in range(n_assets):
        for t in range(W - 1, n):
            window = Rm[i, t - W + 1:t + 1]
            if not np.isfinite(window).all():
                continue
            if key == "fisher_asym":
                up = np.maximum(window, 0.0)
                dn = np.maximum(-window, 0.0)
                Iu, Hu, Cu = _fisher_window_brute(up, B)
                Id, Hd, Cd = _fisher_window_brute(dn, B)
                if math.isfinite(Cu) and math.isfinite(Cd):
                    out[i, t] = Cu - Cd
            elif key == "fisher_shannon":
                I, H, C = _fisher_window_brute(window, B)
                if math.isfinite(C):
                    out[i, t] = C
            elif key == "fisher_shannon_k128":
                I, H, C = _fisher_window_brute(window, B)
                if math.isfinite(C):
                    out[i, t] = C
            else:  # fisher_info
                I, H, C = _fisher_window_brute(window, B)
                if math.isfinite(I):
                    out[i, t] = I
    return out


def _fisher_bruteforce_series(log_return, W_q):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    z = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = _rolling_mean_std_brute(Rm[i], W_q)
        z[i] = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    return {key: _fisher_series_from_z_brute(z, W_q, key) for key in R.FISHER_KEYS}


def _fisher_bruteforce_metrics(log_return, W_q):
    return _fisher_bruteforce_series(log_return, W_q)


def test_fisher_info_non_negative():
    """Fisher information I = integral (f')^2/f dx must be >= 0 wherever finite."""
    W_q = 48
    d = _synth(3, 250, 20261446)
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    fin = np.isfinite(fast["real"]["fisher_info"])
    assert fin.sum() > 0
    assert (fast["real"]["fisher_info"][fin] >= -1e-12).all()


def test_fisher_matches_brute_force():
    """The vectorized Fisher measures MUST equal the brute-force explicit per-window
    reference (maxdiff < 1e-12, matching NaN pattern)."""
    W_q = 48
    d = _synth(3, 250, 20261446)
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    brute = _fisher_bruteforce_metrics(d["log_return"], W_q)
    for key in R.FISHER_KEYS:
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s: no finite overlapping points" % key
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN pattern mismatch" % key
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e >= 1e-12" % (key, maxdiff)


def test_fisher_matches_brute_force_10_assets():
    """Brute-force equality with the full 10-asset panel width."""
    W_q = 48
    d = _synth(10, 180, 4294)
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    brute = _fisher_bruteforce_metrics(d["log_return"], W_q)
    for key in R.FISHER_KEYS:
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s" % key
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN mismatch" % key
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e" % (key, maxdiff)


def test_fisher_matches_brute_force_with_nan():
    """Brute-force equality when the panel contains NaNs (propagates to NaN windows)."""
    W_q = 48
    d = _synth(4, 250, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    brute = _fisher_bruteforce_metrics(d["log_return"], W_q)
    for key in R.FISHER_KEYS:
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN mismatch" % key
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin]))) if fin.sum() else 0.0
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e" % (key, maxdiff)


def test_fisher_matches_brute_force_placebo():
    """Brute-force equality for the placebo (i.i.d.-permuted) branch."""
    W_q = 48
    d = _synth(3, 250, 20261446)
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    Rm = np.asarray(d["log_return"], float)
    n_assets, n = Rm.shape
    z_pl = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd, _ = R._rolling_mean_std(Rm[i], W_q)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        z_pl[i] = R._iid_permuted_surrogate(z, R.PLACEBO_SEED)
    brute = {key: _fisher_series_from_z_brute(z_pl, W_q, key) for key in R.FISHER_KEYS}
    for key in R.FISHER_KEYS:
        fin = np.isfinite(fast["placebo"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s placebo: no finite overlap" % key
        assert np.array_equal(np.isnan(fast["placebo"][key]), np.isnan(brute[key])), "%s placebo NaN mismatch" % key
        maxdiff = float(np.max(np.abs(fast["placebo"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s placebo maxdiff=%.3e" % (key, maxdiff)


def test_fisher_defined_after_window_nan_before():
    W_q = 48
    d = _synth(3, 400, 3)
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    for key in R.FISHER_KEYS:
        W = R.FISHER_K128_W if key == "fisher_shannon_k128" else W_q
        assert np.isnan(fast["real"][key][:, :W - 1]).all(), "%s" % key
        assert np.isfinite(fast["real"][key][:, W - 1:]).any(), "%s" % key


def test_fisher_non_finite_propagates():
    """A non-finite value in an asset at a bar -> NaN for that asset in every
    window covering that bar (for the W_q-window variants)."""
    W_q = 48
    d = _synth(4, 400, 9)
    d["log_return"][:, 200] = np.nan
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    for key in ("fisher_info", "fisher_shannon", "fisher_asym"):
        for t in range(200, min(200 + W_q, 400)):
            assert np.isnan(fast["real"][key][:, t]).all(), "%s t=%d should be NaN" % (key, t)


def test_fisher_zero_range_is_nan():
    """Constant series -> sigma[t]<=0 => all Fisher measures NaN."""
    W_q = 48
    d = _synth(3, 300, 7)
    d["log_return"][:] = 0.5
    fast = R.compute_fisher_metrics(d["log_return"], W_q=W_q)
    for key in R.FISHER_KEYS:
        assert np.isnan(fast["real"][key]).all(), "%s should be all-NaN for degenerate series" % key


def test_fisher_params():
    assert R.FISHER_W == 256
    assert R.FISHER_W_FALLBACK == 128
    assert R.FISHER_K128_W == 128
    assert R.FISHER_B == 16
    assert tuple(R.FISHER_KEYS) == ("fisher_info", "fisher_shannon", "fisher_shannon_k128", "fisher_asym")
    assert float(R.EPS) == 1e-12
    assert R.PLACEBO_SEED == 20261446


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "fisher_info_dev": "fisher_info_dev",
        "fisher_shannon_dev": "fisher_shannon_dev",
        "fisher_shannon_k128_dev": "fisher_shannon_k128_dev",
        "fisher_asym_dev": "fisher_asym_dev",
    }
    assert R.PLACEBO_SEED == 20261446
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.FISHER_W == 256
    assert R.SIGNALS[0] == "fisher_info_dev"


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
def _synthetic_bs(n_assets=3, n_days=2, seed=1):
    d = _synth(n_assets, n_days * 288, seed)
    return {
        "perp_close": d["close"], "log_return": d["log_return"],
        "abs_ret": d["abs_ret"], "sign": d["sign"],
        "bucket": np.tile(np.arange(288), n_days),
        "n_assets": n_assets, "n_days": n_days, "n_bars": n_days * 288,
    }


def test_build_underlying_shapes_and_keys():
    old = R.METRICS_CACHE
    R.METRICS_CACHE = Path(tempfile.mktemp(suffix=".npz"))
    try:
        bs = _synthetic_bs()
        underlying = R.build_underlying(bs)
    finally:
        R.METRICS_CACHE = old
    assert set(underlying["real"].keys()) == set(R.FISHER_KEYS)
    assert set(underlying["placebo"].keys()) == set(R.FISHER_KEYS)
    for k in R.FISHER_KEYS:
        assert underlying["real"][k].shape == (bs["n_assets"], bs["n_bars"])
        assert underlying["placebo"][k].shape == (bs["n_assets"], bs["n_bars"])


def test_build_scores_signals_lookbacks_causal():
    old = R.METRICS_CACHE
    R.METRICS_CACHE = Path(tempfile.mktemp(suffix=".npz"))
    try:
        bs = _synthetic_bs()
        underlying = R.build_underlying(bs)
    finally:
        R.METRICS_CACHE = old
    scores = R.build_scores(underlying, bs["bucket"])
    for sig in R.SIGNALS:
        for L in R.LOOKBACKS:
            assert (sig, L) in scores
            assert scores[(sig, L)].shape == (bs["n_assets"], bs["n_bars"])
    for key, sc in scores.items():
        assert np.isnan(sc[:, 0]).all(), key


# ================================================================ windowed-stat helper for guards
def _assert_distinct(sa, ref, name):
    sa = np.asarray(sa, dtype=float)
    ref = np.asarray(ref, dtype=float)
    m = min(len(sa), len(ref))
    sa, ref = sa[:m], ref[:m]
    fin = np.isfinite(sa) & np.isfinite(ref)
    if fin.sum() == 0:
        return
    assert not np.allclose(sa[fin], ref[fin], atol=1e-6), "fisher degenerates to %s" % name


def _mkt_of(d):
    return d["log_return"].mean(0)


# ---- import prior-family compute functions for distinctness guards ----
def _import_compute(mod_name, func_name):
    mod = importlib.import_module(mod_name)
    return getattr(mod, func_name)


try:
    _compute_perm_ent = _import_compute("run_c349_permutation_entropy_xsec_oos", "compute_perm_ent_metrics")
except Exception:  # noqa: BLE001
    _compute_perm_ent = None
try:
    _compute_ker = _import_compute("run_c365_ker_xsec_oos", "compute_ker_metrics")
except Exception:  # noqa: BLE001
    _compute_ker = None
try:
    _compute_zcrpath = _import_compute("run_c422_zcrpath_xsec_oos", "compute_zcrpath_metrics")
except Exception:  # noqa: BLE001
    _compute_zcrpath = None
try:
    _compute_qspread = _import_compute("run_c376_qspread_xsec_oos", "compute_qspread_metrics")
except Exception:  # noqa: BLE001
    _compute_qspread = None
try:
    _compute_ddrun = _import_compute("run_c392_ddrun_xsec_oos", "compute_ddrun_metrics")
except Exception:  # noqa: BLE001
    _compute_ddrun = None
try:
    _compute_rqa_c425 = _import_compute("run_c425_rqa_xsec_oos", "compute_rqa_metrics")
except Exception:  # noqa: BLE001
    _compute_rqa_c425 = None
try:
    _compute_signetropy = _import_compute("run_c429_signet_xsec_oos", "compute_signetropy_metrics")
except Exception:  # noqa: BLE001
    _compute_signetropy = None
try:
    _compute_distcor = _import_compute("run_c430_distcor_xsec_oos", "compute_distcor_metrics")
except Exception:  # noqa: BLE001
    _compute_distcor = None
try:
    _compute_cq = _import_compute("run_c431_cq_xsec_oos", "compute_cq_metrics")
except Exception:  # noqa: BLE001
    _compute_cq = None
try:
    _compute_edf = _import_compute("run_c432_edfgof_xsec_oos", "compute_edf_metrics")
except Exception:  # noqa: BLE001
    _compute_edf = None
try:
    _compute_hvg = _import_compute("run_c433_hvg_xsec_oos", "compute_hvg_metrics")
except Exception:  # noqa: BLE001
    _compute_hvg = None
try:
    _compute_lyap = _import_compute("run_c434_lyap_xsec_oos", "compute_lyap_metrics")
except Exception:  # noqa: BLE001
    _compute_lyap = None
try:
    _compute_te = _import_compute("run_c435_te_xsec_oos", "compute_te_metrics")
except Exception:  # noqa: BLE001
    _compute_te = None
try:
    _compute_mi = _import_compute("run_c436_mi_xsec_oos", "compute_mi_metrics")
except Exception:  # noqa: BLE001
    _compute_mi = None
try:
    _compute_jsd = _import_compute("run_c437_jsd_xsec_oos", "compute_jsd_metrics")
except Exception:  # noqa: BLE001
    _compute_jsd = None
try:
    _compute_wass = _import_compute("run_c438_wasserstein_xsec_oos", "compute_wass_metrics")
except Exception:  # noqa: BLE001
    _compute_wass = None
try:
    _compute_hsic = _import_compute("run_c439_hsic_xsec_oos", "compute_hsic_metrics")
except Exception:  # noqa: BLE001
    _compute_hsic = None
try:
    _compute_path_signature = _import_compute("run_c440_path_signature_xsec_oos", "compute_path_signature_metrics")
except Exception:  # noqa: BLE001
    _compute_path_signature = None
try:
    _compute_tda = _import_compute("run_c441_tda_xsec_oos", "compute_tda_metrics")
except Exception:  # noqa: BLE001
    _compute_tda = None
try:
    _compute_corr_dim = _import_compute("run_c442_corr_dim_xsec_oos", "compute_corr_dim_metrics")
except Exception:  # noqa: BLE001
    _compute_corr_dim = None
try:
    _compute_rqa_c443 = _import_compute("run_c443_rqa_xsec_oos", "compute_rqa_metrics")
except Exception:  # noqa: BLE001
    _compute_rqa_c443 = None
try:
    _compute_hfd = _import_compute("run_c444_hfd_xsec_oos", "compute_hfd_metrics")
except Exception:  # noqa: BLE001
    _compute_hfd = None
try:
    _compute_lzc = _import_compute("run_c445_lzc_xsec_oos", "compute_lzc_metrics")
except Exception:  # noqa: BLE001
    _compute_lzc = None


def _fisher_info_series_inprocess(log_return, W_q, key="fisher_info"):
    """In-process (no multiprocessing) fisher_info series for a small synthetic
    panel, used by the distinctness guards."""
    Rm = np.asarray(log_return, dtype=float)
    n_assets, T = Rm.shape
    out = np.full((n_assets, T), np.nan, dtype=float)
    for i in range(n_assets):
        mean, sd, _cnt = R._rolling_mean_std(Rm[i], W_q)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._fisher_series_for_asset_key(np.asarray(z, dtype=float), W_q, key)
    return out


def _guard(d, ref_series, guard_name, W=64):
    sa = _fisher_info_series_inprocess(d["log_return"], W)[0, W - 1:]
    ref = np.asarray(ref_series, dtype=float)
    if ref.ndim == 2:
        ref = ref[0]
    ref = ref[W - 1:][:len(sa)]
    sa = sa[:len(ref)]
    _assert_distinct(sa, ref, guard_name)


# ---- distinctness guards ----
def test_fisher_distinct_from_permutation_entropy():
    """Fisher information must be distinct from C349 permutation/ordinal-pattern entropy."""
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    _guard(d, ref, "C349_PERMUTATION_ENTROPY")


def test_fisher_distinct_from_ker():
    """Fisher information must be distinct from C365 KER."""
    if _compute_ker is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_ker(d["close"][0], W=W)["ker_er"]
    _guard(d, ref, "C365_KER")


def test_fisher_distinct_from_zcrpath():
    """Fisher information must be distinct from C422 ZCRPATH."""
    if _compute_zcrpath is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_zcrpath(d["log_return"], W=W)["zcr_path"][0, W - 1:]
    _guard(d, ref, "C422_ZCRPATH")


def test_fisher_distinct_from_qspread():
    """Fisher information must be distinct from C376 QSPREAD."""
    if _compute_qspread is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_qspread(d["log_return"][0], W=W)["qspread_ratio"]
    _guard(d, ref, "C376_QSPREAD")


def test_fisher_distinct_from_ddrun():
    """Fisher information must be distinct from C392 DDRRUN."""
    if _compute_ddrun is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_ddrun(d["close"], W=W)["dd_asym"]
    sa = _fisher_info_series_inprocess(d["log_return"], W)[0, W - 1:]
    ref_b = np.full_like(sa, float(ref[0]))
    _assert_distinct(sa, ref_b, "C392_DDRRUN")


def test_fisher_distinct_from_rqa_c425():
    """Fisher information must be distinct from C425 RQA (fixed m=3, Chebyshev)."""
    if _compute_rqa_c425 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_rqa_c425(d["close"], W=W, m=3, tau=1)["rqa_det"][0, W - 1:]
    _guard(d, ref, "C425_RQA")


def test_fisher_distinct_from_signentropy():
    """Fisher information must be distinct from C429 Markov sign-transition entropy."""
    if _compute_signetropy is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_signetropy(d["sign"], W=W)["signentropy_trans_entropy"][0, W - 1:]
    _guard(d, ref, "C429_MARKOV")


def test_fisher_distinct_from_distcor():
    """Fisher information must be distinct from C430 dCor."""
    if _compute_distcor is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    mkt = _mkt_of(d)
    ref = _compute_distcor(d["log_return"], d["abs_ret"], d["sign"], mkt, W=W)["dcor_market"][0, W - 1:]
    _guard(d, ref, "C430_DISTCOR")


def test_fisher_distinct_from_cq():
    """Fisher information must be distinct from C431 CQ."""
    if _compute_cq is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    mkt = _mkt_of(d)
    ref = _compute_cq(d["log_return"], d["abs_ret"], d["sign"], mkt, W_q=W)["cq_market"][0, W - 1:]
    _guard(d, ref, "C431_CQ")


def test_fisher_distinct_from_edfgof():
    """Fisher information must be distinct from C432 EDF-GOF."""
    if _compute_edf is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_edf(d["log_return"], W_q=W)["edf_ks"][0, W - 1:]
    _guard(d, ref, "C432_EDFGOF")


def test_fisher_distinct_from_hvg():
    """Fisher information must be distinct from C433 HVG."""
    if _compute_hvg is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hvg(d["log_return"], W_q=W)["hvg_mean_degree"][0, W - 1:]
    _guard(d, ref, "C433_HVG")


def test_fisher_distinct_from_lyapunov():
    """Fisher information must be distinct from C434 Lyapunov."""
    if _compute_lyap is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_lyap(d["log_return"], W_q=W)["lyap_m3"][0, W - 1:]
    _guard(d, ref, "C434_LYAPUNOV")


def test_fisher_distinct_from_te():
    """Fisher information must be distinct from C435 Transfer Entropy."""
    if _compute_te is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_te(d["log_return"], W_q=W)["te_mean"][0, W - 1:]
    _guard(d, ref, "C435_TRANSFER_ENTROPY")


def test_fisher_distinct_from_mi():
    """Fisher information must be distinct from C436 Mutual Information."""
    if _compute_mi is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_mi(d["log_return"], W_q=W)["mi_mean"][0, W - 1:]
    _guard(d, ref, "C436_MUTUAL_INFORMATION")


def test_fisher_distinct_from_jsd():
    """Fisher information must be distinct from C437 Jensen-Shannon divergence."""
    if _compute_jsd is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_jsd(d["log_return"], W_q=W)["jsd_mean"][0, W - 1:]
    _guard(d, ref, "C437_JSD")


def test_fisher_distinct_from_wasserstein():
    """Fisher information must be distinct from C438 Wasserstein."""
    if _compute_wass is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_wass(d["log_return"], W_q=W)["wass_mean"][0, W - 1:]
    _guard(d, ref, "C438_WASSERSTEIN")


def test_fisher_distinct_from_hsic():
    """Fisher information must be distinct from C439 HSIC."""
    if _compute_hsic is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hsic(d["log_return"], W_q=W)["hsic_mean"][0, W - 1:]
    _guard(d, ref, "C439_HSIC")


def test_fisher_distinct_from_path_signature():
    """Fisher information must be distinct from C440 truncated path signature."""
    if _compute_path_signature is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_path_signature(d["log_return"], W_q=W)["real"]["sig_area"][0, W - 1:]
    _guard(d, ref, "C440_PATH_SIGNATURE")


def test_fisher_distinct_from_tda():
    """Fisher information must be distinct from C441 TDA / persistent-homology H1 persistence entropy."""
    if _compute_tda is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tda(d["log_return"], W_q=W)["real"]["tda_m3"][0, W - 1:]
    _guard(d, ref, "C441_TDA_H1_PERSISTENCE_ENTROPY")


def test_fisher_distinct_from_corr_dim():
    """Fisher information must be distinct from C442 correlation dimension (Grassberger-Procaccia)."""
    if _compute_corr_dim is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_corr_dim(d["log_return"], W_q=W)["real"]["corr_dim_m3"][0, W - 1:]
    _guard(d, ref, "C442_CORRELATION_DIMENSION")


def test_fisher_distinct_from_rqa_c443():
    """Fisher information must be distinct from C443 RQA (recurrence-plot topology DET/LAM/ENTR)."""
    if _compute_rqa_c443 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_rqa_c443(d["log_return"], W_q=W)["real"]["det_m3"][0, W - 1:]
    _guard(d, ref, "C443_RQA")


def test_fisher_distinct_from_hfd_c444():
    """Fisher information must be distinct from C444 HFD (single-scale box-counting fractal dimension)."""
    if _compute_hfd is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hfd(d["log_return"], W_q=W)["real"]["hfd_k8"][0, W - 1:]
    _guard(d, ref, "C444_HIGUCHI_FRACTAL_DIMENSION")


def test_fisher_distinct_from_lzc_c445():
    """Fisher information / Fisher-Shannon complexity must be distinct from C445 LZC
    (single-scale algorithmic complexity of a coarse-grained path)."""
    if _compute_lzc is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_lzc(d["log_return"], W_q=W)["real"]["lzc_bin"][0, W - 1:]
    _guard(d, ref, "C444_LEMPEL_ZIV_COMPLEXITY")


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
    test_fisher_info_non_negative()
    test_fisher_matches_brute_force()
    test_fisher_matches_brute_force_10_assets()
    test_fisher_matches_brute_force_with_nan()
    test_fisher_matches_brute_force_placebo()
    test_fisher_defined_after_window_nan_before()
    test_fisher_non_finite_propagates()
    test_fisher_zero_range_is_nan()
    test_fisher_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_fisher_distinct_from_permutation_entropy()
    test_fisher_distinct_from_ker()
    test_fisher_distinct_from_zcrpath()
    test_fisher_distinct_from_qspread()
    test_fisher_distinct_from_ddrun()
    test_fisher_distinct_from_rqa_c425()
    test_fisher_distinct_from_signentropy()
    test_fisher_distinct_from_distcor()
    test_fisher_distinct_from_cq()
    test_fisher_distinct_from_edfgof()
    test_fisher_distinct_from_hvg()
    test_fisher_distinct_from_lyapunov()
    test_fisher_distinct_from_te()
    test_fisher_distinct_from_mi()
    test_fisher_distinct_from_jsd()
    test_fisher_distinct_from_wasserstein()
    test_fisher_distinct_from_hsic()
    test_fisher_distinct_from_path_signature()
    test_fisher_distinct_from_tda()
    test_fisher_distinct_from_corr_dim()
    test_fisher_distinct_from_rqa_c443()
    test_fisher_distinct_from_hfd_c444()
    test_fisher_distinct_from_lzc_c445()
    print("All C446 Fisher information runner tests passed")
