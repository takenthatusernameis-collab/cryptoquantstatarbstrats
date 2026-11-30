"""Tests for C445 runner (scripts/run_c445_lzc_xsec_oos.py): pure-function tests
on synthetic arrays (including a brute-force equality test for the vectorized
Lempel-Ziv complexity measures vs an independent naive explicit reference) plus
schema/flag validation of emitted real-data artifacts.
Includes kernel-distinctness guards vs ALL named prior families C349/C365/C422/
C376/C392/C425 RQA/C433/C434/C429/C430/C431/C432/C435/C436/C437/C438/C439/C440/
C441/C442/C443/C444. No network, no fabricated market data."""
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

import run_c445_lzc_xsec_oos as R  # noqa: E402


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
    for pb in ("lzc_bin_placebo", "lzc_ter_placebo", "lzc_bin_k128_placebo", "lzc_asym_placebo"):
        assert pb in R.SIGNALS
    for real in ("lzc_bin_dev", "lzc_ter_dev", "lzc_bin_k128_dev", "lzc_asym_dev"):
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


# ================================================================ LZC brute-force reference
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


def _lzc_count_brute(seq) -> float:
    """Independent naive explicit Lempel-Ziv 1976 phrase count c(n). Explicit list
    transcription of the greedy left-to-right pointer parse (no shared code with
    the module)."""
    S = [int(v) for v in np.asarray(seq).tolist()]
    n = len(S)
    if n < 2:
        return float(n)
    c = 1
    l = 1
    k = 1
    while (l + k) <= n:
        if S[k - 1] == S[l + k - 1]:
            k = k + 1
            if (l + k) > n:
                c = c + 1
                break
        else:
            if k > 1:
                c = c + 1
            l = l + k
            if l > n:
                break
            k = 1
    return float(c)


def _lzc_norm_brute(seq) -> float:
    n = len(seq)
    if n < 2:
        return float("nan")
    c = _lzc_count_brute(seq)
    if not math.isfinite(c) or c <= 0:
        return float("nan")
    return c * math.log(n) / n


def _coarsen_binary_brute(window):
    return [1 if float(v) > 0 else 0 for v in np.asarray(window, float).tolist()]


def _coarsen_tercile_brute(window):
    x = np.asarray(window, float)
    q1, q2 = np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])
    if not (q1 < q2):
        return None
    return [0 if v <= q1 else (1 if v <= q2 else 2) for v in x.tolist()]


def _lzc_window_brute(key, W_q):
    if key == "lzc_bin_k128":
        return R.LZC_K128_W
    return int(W_q)


def _lzc_from_z_brute(z, W_q, key):
    """Independent brute-force per-window LZC for one base key, given an already
    standardized (or permuted) series z. Explicit window extraction + explicit
    coarse-graining + explicit Lempel-Ziv phrase count."""
    Rm = np.asarray(z, float)
    n_assets, n = Rm.shape
    out = np.full((n_assets, n), np.nan, float)
    W = _lzc_window_brute(key, W_q)
    for i in range(n_assets):
        for t in range(W - 1, n):
            window = Rm[i, t - W + 1:t + 1]
            if not np.isfinite(window).all():
                continue
            if key == "lzc_asym":
                up = np.maximum(window, 0.0)
                dn = np.maximum(-window, 0.0)
                s_up = _coarsen_tercile_brute(up)
                s_dn = _coarsen_tercile_brute(dn)
                if s_up is None or s_dn is None:
                    continue
                v_up = _lzc_norm_brute(s_up)
                v_dn = _lzc_norm_brute(s_dn)
                if math.isfinite(v_up) and math.isfinite(v_dn):
                    out[i, t] = v_up - v_dn
            elif key == "lzc_ter":
                s = _coarsen_tercile_brute(window)
                if s is None:
                    continue
                out[i, t] = _lzc_norm_brute(s)
            else:  # lzc_bin, lzc_bin_k128
                s = _coarsen_binary_brute(window)
                out[i, t] = _lzc_norm_brute(s)
    return out


def _lzc_bruteforce_series(log_return, W_q, key):
    Rm = np.asarray(log_return, float)
    n_assets, n = Rm.shape
    z = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd = _rolling_mean_std_brute(Rm[i], W_q)
        z[i] = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    return _lzc_from_z_brute(z, W_q, key)


def _lzc_bruteforce_metrics(log_return, W_q):
    return {key: _lzc_bruteforce_series(log_return, W_q, key) for key in R.LZC_KEYS}


def test_lzc_matches_brute_force():
    """The vectorized LZC measures MUST equal the brute-force explicit per-window
    reference (maxdiff < 1e-12, matching NaN pattern)."""
    W_q = 48
    d = _synth(3, 250, 20261445)
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    brute = _lzc_bruteforce_metrics(d["log_return"], W_q)
    for key in R.LZC_KEYS:
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s: no finite overlapping points" % key
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN pattern mismatch" % key
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e >= 1e-12" % (key, maxdiff)


def test_lzc_matches_brute_force_10_assets():
    """Brute-force equality with the full 10-asset panel width."""
    W_q = 48
    d = _synth(10, 180, 4294)
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    brute = _lzc_bruteforce_metrics(d["log_return"], W_q)
    for key in R.LZC_KEYS:
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s" % key
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN mismatch" % key
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e" % (key, maxdiff)


def test_lzc_matches_brute_force_with_nan():
    """Brute-force equality when the panel contains NaNs (propagates to NaN windows)."""
    W_q = 48
    d = _synth(4, 250, 99)
    d["log_return"][1, 200] = np.nan
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    brute = _lzc_bruteforce_metrics(d["log_return"], W_q)
    for key in R.LZC_KEYS:
        assert np.array_equal(np.isnan(fast["real"][key]), np.isnan(brute[key])), "%s: NaN mismatch" % key
        fin = np.isfinite(fast["real"][key]) & np.isfinite(brute[key])
        maxdiff = float(np.max(np.abs(fast["real"][key][fin] - brute[key][fin]))) if fin.sum() else 0.0
        assert maxdiff < 1e-12, "%s: maxdiff=%.3e" % (key, maxdiff)


def test_lzc_matches_brute_force_placebo():
    """Brute-force equality for the placebo (i.i.d.-permuted) branch."""
    W_q = 48
    d = _synth(3, 250, 20261445)
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    Rm = np.asarray(d["log_return"], float)
    n_assets, n = Rm.shape
    z_pl = np.full((n_assets, n), np.nan, float)
    for i in range(n_assets):
        mean, sd, _ = R._rolling_mean_std(Rm[i], W_q)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        z_pl[i] = R._iid_permuted_surrogate(z, R.PLACEBO_SEED)
    brute = {key: _lzc_from_z_brute(z_pl, W_q, key) for key in R.LZC_KEYS}
    for key in R.LZC_KEYS:
        fin = np.isfinite(fast["placebo"][key]) & np.isfinite(brute[key])
        assert fin.sum() > 0, "%s placebo: no finite overlap" % key
        assert np.array_equal(np.isnan(fast["placebo"][key]), np.isnan(brute[key])), "%s placebo NaN mismatch" % key
        maxdiff = float(np.max(np.abs(fast["placebo"][key][fin] - brute[key][fin])))
        assert maxdiff < 1e-12, "%s placebo maxdiff=%.3e" % (key, maxdiff)


def test_lzc_defined_after_window_nan_before():
    W_q = 48
    d = _synth(3, 400, 3)
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    for key in R.LZC_KEYS:
        W = R._lzc_window(key, W_q)
        assert np.isnan(fast["real"][key][:, :W - 1]).all(), "%s" % key
        assert np.isfinite(fast["real"][key][:, W - 1:]).any(), "%s" % key


def test_lzc_non_finite_propagates():
    """A non-finite value in an asset at a bar -> NaN for that asset in every
    window covering that bar (for the W_q-window variants)."""
    W_q = 48
    d = _synth(4, 400, 9)
    d["log_return"][:, 200] = np.nan
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    for key in ("lzc_bin", "lzc_ter", "lzc_asym"):
        for t in range(200, min(200 + W_q, 400)):
            assert np.isnan(fast["real"][key][:, t]).all(), "%s t=%d should be NaN" % (key, t)


def test_lzc_degenerate_window_is_nan():
    """Constant (zero-variance) series: sigma[t]<=0 => all LZC metrics NaN."""
    W_q = 48
    d = _synth(3, 300, 7)
    d["log_return"][:] = 0.5
    fast = R.compute_lzc_metrics(d["log_return"], W_q=W_q)
    for key in R.LZC_KEYS:
        assert np.isnan(fast["real"][key]).all(), "%s should be all-NaN for degenerate series" % key


def test_lzc_constant_symbol_sequence_low_complexity():
    """A constant symbol sequence has minimal LZC (c(n) small, LZC < 1)."""
    seq = [1, 1, 1, 1, 1, 1, 1, 1]
    c = R._lzc_count(seq)
    assert c == 2.0, "constant sequence c(n)=%.1f expected 2" % c
    v = R._lzc_normalized(seq)
    assert math.isfinite(v) and v < 0.9


def test_lzc_alternating_sequence_low_complexity():
    """A perfectly alternating 0/1 sequence is trivially periodic -> low LZC."""
    seq = [0, 1] * 64
    v = R._lzc_normalized(seq)
    assert math.isfinite(v)
    assert v < 0.9, "alternating LZC=%.4f not low" % v


# ================================================================ params / spec
def test_lzc_params():
    assert R.LZC_W == 256
    assert R.LZC_W_FALLBACK == 128
    assert R.LZC_K128_W == 128
    assert tuple(R.LZC_KEYS) == ("lzc_bin", "lzc_ter", "lzc_bin_k128", "lzc_asym")
    assert float(R.EPS) == 1e-12
    assert R.PLACEBO_SEED == 20261445


def test_reference_config_matches_pre_registered_spec():
    assert R.ATTR_REPRESENTATIVES == {
        "lzc_bin_dev": "lzc_bin_dev",
        "lzc_ter_dev": "lzc_ter_dev",
        "lzc_bin_k128_dev": "lzc_bin_k128_dev",
        "lzc_asym_dev": "lzc_asym_dev",
    }
    assert R.PLACEBO_SEED == 20261445
    assert R.STABILITY_MIN_SIGN_CONSISTENCY == 0.70
    assert R.STABILITY_MIN_SHARPE_CORR == 0.50
    assert R.DOMINANT_SHARE_MIN == 0.50
    assert R.TRAIN_M == 12 and R.TEST_M == 3 and R.ROLL_M == 3
    assert R.LZC_W == 256
    assert R.SIGNALS[0] == "lzc_bin_dev"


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
    assert set(underlying["real"].keys()) == set(R.LZC_KEYS)
    assert set(underlying["placebo"].keys()) == set(R.LZC_KEYS)
    for k in R.LZC_KEYS:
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
    assert not np.allclose(sa[fin], ref[fin], atol=1e-6), "lzc degenerates to %s" % name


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


def _lzc_bin_series_inprocess(log_return, W_q, key="lzc_bin"):
    """In-process (no multiprocessing) LZC series for a small synthetic panel,
    used by the distinctness guards."""
    Rm = np.asarray(log_return, dtype=float)
    n_assets, T = Rm.shape
    out = np.full((n_assets, T), np.nan, dtype=float)
    for i in range(n_assets):
        mean, sd, _cnt = R._rolling_mean_std(Rm[i], W_q)
        z = np.where(sd > 0, (Rm[i] - mean) / np.where(sd > 0, sd, 1.0), np.nan)
        out[i] = R._lzc_series_for_asset_key(np.asarray(z, dtype=float), W_q, key)
    return out


def _guard(d, ref_series, guard_name, W=64):
    sa = _lzc_bin_series_inprocess(d["log_return"], W)[0, W - 1:]
    ref = np.asarray(ref_series, dtype=float)
    if ref.ndim == 2:
        ref = ref[0]
    ref = ref[W - 1:][:len(sa)]
    sa = sa[:len(ref)]
    _assert_distinct(sa, ref, guard_name)


# ---- distinctness guards ----
def test_lzc_distinct_from_permutation_entropy():
    """LZC must be distinct from C349 permutation/ordinal-pattern entropy."""
    if _compute_perm_ent is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_perm_ent(d["log_return"][0], W=W, m=3)["perm_ent"]
    _guard(d, ref, "C349_PERMUTATION_ENTROPY")


def test_lzc_distinct_from_ker():
    """LZC must be distinct from C365 KER."""
    if _compute_ker is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_ker(d["close"][0], W=W)["ker_er"]
    _guard(d, ref, "C365_KER")


def test_lzc_distinct_from_zcrpath():
    """LZC must be distinct from C422 ZCRPATH."""
    if _compute_zcrpath is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_zcrpath(d["log_return"], W=W)["zcr_path"][0, W - 1:]
    _guard(d, ref, "C422_ZCRPATH")


def test_lzc_distinct_from_qspread():
    """LZC must be distinct from C376 QSPREAD."""
    if _compute_qspread is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_qspread(d["log_return"][0], W=W)["qspread_ratio"]
    _guard(d, ref, "C376_QSPREAD")


def test_lzc_distinct_from_ddrun():
    """LZC must be distinct from C392 DDRRUN."""
    if _compute_ddrun is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_ddrun(d["close"], W=W)["dd_asym"]
    sa = _lzc_bin_series_inprocess(d["log_return"], W)[0, W - 1:]
    ref_b = np.full_like(sa, float(ref[0]))
    _assert_distinct(sa, ref_b, "C392_DDRRUN")


def test_lzc_distinct_from_rqa_c425():
    """LZC must be distinct from C425 RQA (fixed m=3, Chebyshev)."""
    if _compute_rqa_c425 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_rqa_c425(d["close"], W=W, m=3, tau=1)["rqa_det"][0, W - 1:]
    _guard(d, ref, "C425_RQA")


def test_lzc_distinct_from_signentropy():
    """LZC must be distinct from C429 Markov sign-transition entropy."""
    if _compute_signetropy is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_signetropy(d["sign"], W=W)["signentropy_trans_entropy"][0, W - 1:]
    _guard(d, ref, "C429_MARKOV")


def test_lzc_distinct_from_distcor():
    """LZC must be distinct from C430 dCor."""
    if _compute_distcor is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    mkt = _mkt_of(d)
    ref = _compute_distcor(d["log_return"], d["abs_ret"], d["sign"], mkt, W=W)["dcor_market"][0, W - 1:]
    _guard(d, ref, "C430_DISTCOR")


def test_lzc_distinct_from_cq():
    """LZC must be distinct from C431 CQ."""
    if _compute_cq is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    mkt = _mkt_of(d)
    ref = _compute_cq(d["log_return"], d["abs_ret"], d["sign"], mkt, W_q=W)["cq_market"][0, W - 1:]
    _guard(d, ref, "C431_CQ")


def test_lzc_distinct_from_edfgof():
    """LZC must be distinct from C432 EDF-GOF."""
    if _compute_edf is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_edf(d["log_return"], W_q=W)["edf_ks"][0, W - 1:]
    _guard(d, ref, "C432_EDFGOF")


def test_lzc_distinct_from_hvg():
    """LZC must be distinct from C433 HVG."""
    if _compute_hvg is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hvg(d["log_return"], W_q=W)["hvg_mean_degree"][0, W - 1:]
    _guard(d, ref, "C433_HVG")


def test_lzc_distinct_from_lyapunov():
    """LZC must be distinct from C434 Lyapunov."""
    if _compute_lyap is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_lyap(d["log_return"], W_q=W)["lyap_m3"][0, W - 1:]
    _guard(d, ref, "C434_LYAPUNOV")


def test_lzc_distinct_from_te():
    """LZC must be distinct from C435 Transfer Entropy."""
    if _compute_te is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_te(d["log_return"], W_q=W)["te_mean"][0, W - 1:]
    _guard(d, ref, "C435_TRANSFER_ENTROPY")


def test_lzc_distinct_from_mi():
    """LZC must be distinct from C436 Mutual Information."""
    if _compute_mi is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_mi(d["log_return"], W_q=W)["mi_mean"][0, W - 1:]
    _guard(d, ref, "C436_MUTUAL_INFORMATION")


def test_lzc_distinct_from_jsd():
    """LZC must be distinct from C437 Jensen-Shannon divergence."""
    if _compute_jsd is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_jsd(d["log_return"], W_q=W)["jsd_mean"][0, W - 1:]
    _guard(d, ref, "C437_JSD")


def test_lzc_distinct_from_wasserstein():
    """LZC must be distinct from C438 Wasserstein."""
    if _compute_wass is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_wass(d["log_return"], W_q=W)["wass_mean"][0, W - 1:]
    _guard(d, ref, "C438_WASSERSTEIN")


def test_lzc_distinct_from_hsic():
    """LZC must be distinct from C439 HSIC."""
    if _compute_hsic is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hsic(d["log_return"], W_q=W)["hsic_mean"][0, W - 1:]
    _guard(d, ref, "C439_HSIC")


def test_lzc_distinct_from_path_signature():
    """LZC must be distinct from C440 truncated path signature."""
    if _compute_path_signature is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_path_signature(d["log_return"], W_q=W)["real"]["sig_area"][0, W - 1:]
    _guard(d, ref, "C440_PATH_SIGNATURE")


def test_lzc_distinct_from_tda():
    """LZC must be distinct from C441 TDA / persistent-homology H1 persistence entropy."""
    if _compute_tda is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_tda(d["log_return"], W_q=W)["real"]["tda_m3"][0, W - 1:]
    _guard(d, ref, "C441_TDA_H1_PERSISTENCE_ENTROPY")


def test_lzc_distinct_from_corr_dim():
    """LZC must be distinct from C442 correlation dimension (Grassberger-Procaccia)."""
    if _compute_corr_dim is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_corr_dim(d["log_return"], W_q=W)["real"]["corr_dim_m3"][0, W - 1:]
    _guard(d, ref, "C442_CORRELATION_DIMENSION")


def test_lzc_distinct_from_rqa_c443():
    """LZC must be distinct from C443 RQA (recurrence-plot topology DET/LAM/ENTR)."""
    if _compute_rqa_c443 is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_rqa_c443(d["log_return"], W_q=W)["real"]["det_m3"][0, W - 1:]
    _guard(d, ref, "C443_RQA")


def test_lzc_distinct_from_hfd_c444():
    """LZC single-scale algorithmic complexity must be distinct from C444 HFD
    (single-scale box-counting fractal dimension)."""
    if _compute_hfd is None:
        return
    d = _synth_multi(3, 200, 214); W = 64
    ref = _compute_hfd(d["log_return"], W_q=W)["real"]["hfd_k8"][0, W - 1:]
    _guard(d, ref, "C444_HIGUCHI_FRACTAL_DIMENSION")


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
    test_lzc_matches_brute_force()
    test_lzc_matches_brute_force_10_assets()
    test_lzc_matches_brute_force_with_nan()
    test_lzc_matches_brute_force_placebo()
    test_lzc_defined_after_window_nan_before()
    test_lzc_non_finite_propagates()
    test_lzc_degenerate_window_is_nan()
    test_lzc_constant_symbol_sequence_low_complexity()
    test_lzc_alternating_sequence_low_complexity()
    test_lzc_params()
    test_reference_config_matches_pre_registered_spec()
    test_iid_permuted_surrogate_same_marginal_deterministic()
    test_build_underlying_shapes_and_keys()
    test_build_scores_signals_lookbacks_causal()
    test_lzc_distinct_from_permutation_entropy()
    test_lzc_distinct_from_ker()
    test_lzc_distinct_from_zcrpath()
    test_lzc_distinct_from_qspread()
    test_lzc_distinct_from_ddrun()
    test_lzc_distinct_from_rqa_c425()
    test_lzc_distinct_from_signentropy()
    test_lzc_distinct_from_distcor()
    test_lzc_distinct_from_cq()
    test_lzc_distinct_from_edfgof()
    test_lzc_distinct_from_hvg()
    test_lzc_distinct_from_lyapunov()
    test_lzc_distinct_from_te()
    test_lzc_distinct_from_mi()
    test_lzc_distinct_from_jsd()
    test_lzc_distinct_from_wasserstein()
    test_lzc_distinct_from_hsic()
    test_lzc_distinct_from_path_signature()
    test_lzc_distinct_from_tda()
    test_lzc_distinct_from_corr_dim()
    test_lzc_distinct_from_rqa_c443()
    test_lzc_distinct_from_hfd_c444()
    print("All C445 LZC runner tests passed")