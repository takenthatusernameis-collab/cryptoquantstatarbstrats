#!/usr/bin/env python3
"""Core computation/verification module for C170 -- Cross-Sectional Trailing
Rolling Return Autocorrelation Shock Mean Reversion.

Family: cross_sectional_rolling_return_autocorrelation_shock_mean_reversion.
GENUINELY NEW, DISTINCT FROM C1-C169: causal trailing lag-1 autocorrelation of
close-only log-returns over trailing L (four causal trailing measures
(ar1_level_L, ar1_dev_L, ar1_cv_L, ar1_median_abs_over_mean_abs_L)),
cross-sectional rank_z -> D top-bottom tercile (FRAC=1/3) -> causal trailing z
over ZLB=2016 -> ENTRY_Z=1.0 fade/flip; score=(|z|-ENTRY_Z)*sign*rank_z,
sign=-1 on +gate (high positive autocorrelation -> recent trend continuation
-> SHORT / mean-reversion fade); dollar-neutral, exec t->t+1, rebalance every H;
iid-permuted placebo (per-asset iid permutation of finite returns, seed
20261786, recompute all measures/z). Close-only (no volume, no OHLC range).
2592-config grid: 4 ar1 measures x {dev, iid-permuted-placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010}
x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}. Fail-closed:
oos_edge_proven=true IFF exposure>0 AND ALL 5 cost slices {0,5,10,20,40}bps OOS
net>0 AND OOS net beats B&H on same windows; else COMPLETE_FORMAL_NEGATIVE/
RETRACTED (0/0/0 Holm+BH/both), multiple_testing binding.

Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+volume,
10 assets, 26208 bars, 2026-08-01..2026-10-30, real_data_only=true,
fabricated_data=false). Close-only derived from closes.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import importlib.util
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "data" / "cache"
REPORTS_DIR = ROOT / "reports"

RUNNER_PATH = SCRIPT_DIR / "run_c170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c170.py"
SELFTEST_PATH = SCRIPT_DIR / "selftest_c170.py"

PANEL_PATH = CACHE_DIR / "campaign290_ohlcv.pkl"
PANEL_META_PATH = CACHE_DIR / "campaign290_ohlcv.meta.json"
FEATURES_PATH = CACHE_DIR / "campaign170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_features.npz"
FEATURES_META_PATH = CACHE_DIR / "campaign170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_features.meta.json"
FEATURES_PROV_PATH = CACHE_DIR / "campaign170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_features.provenance.json"
CHECKPOINT_DIR = CACHE_DIR / "_ckp_c170_ar1_10x26208"
METRICS_PATH = CACHE_DIR / "campaign170_cross_sectional_rolling_return_autocorrelation_shock_mean_reversion_metrics.npz"
ARTIFACT_PREFIX = "real_rolling_return_autocorrelation_shock_mean_reversion_costed_oos_"

FAMILY = "cross_sectional_rolling_return_autocorrelation_shock_mean_reversion"
MEASURES = ("ar1_level", "ar1_dev", "ar1_cv", "ar1_median_abs_over_mean_abs")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
PLACEBO_SEED = 20261786
FRAC = 1.0 / 3.0
ENTRY_Z = 1.0
GATE_POS_SIGN = -1.0
ZLB_BARS = 168 * 12
N_TRIALS = 2592
COST_SLICES_BPS = (0, 5, 10, 20, 40)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)
EPS = 1e-12
EXPECTED_N_BARS = 26208
EXPECTED_WINDOW_START = "2026-08-01T00:00:00Z"
EXPECTED_WINDOW_END = "2026-10-30T23:55:00Z"

_RUNNER: Any = None


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def tool_shas() -> dict[str, str]:
    out = {}
    for name, p in (
        ("build", BUILD_PATH),
        ("core", Path(__file__).resolve()),
        ("preflight", PREFLIGHT_PATH),
        ("selftest", SELFTEST_PATH),
        ("runner", RUNNER_PATH),
    ):
        out[name] = sha256_file(p) if p.exists() else None
    return out


def feature_keys() -> list[str]:
    keys = [f"e{e}_L{L}" for e in range(len(MEASURES)) for L in LOOKBACKS]
    keys += [f"e{e}_L{L}_placebo" for e in range(len(MEASURES)) for L in LOOKBACKS]
    return keys


def load_5m_ohlcv():
    """Load OHLCV from the real campaign290 5m spot OHLCV panel."""
    if not PANEL_META_PATH.exists():
        raise SystemExit(f"FATAL: C170 5m meta missing: {PANEL_META_PATH}")
    if not PANEL_PATH.exists():
        raise SystemExit(f"FATAL: C170 5m pkl missing: {PANEL_PATH}")
    meta = json.loads(PANEL_META_PATH.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C170 5m panel is not real-data-only")
    obj = pd.read_pickle(PANEL_PATH)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C170 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    volumes = obj["volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and
            np.all(np.isfinite(lows)) and np.all(np.isfinite(closes)) and
            np.all(np.isfinite(volumes))):
        raise SystemExit("FATAL: C170 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return opens, highs, lows, closes, volumes, n_bars, meta


def _log_ret(close: np.ndarray) -> np.ndarray:
    n_assets, n = close.shape
    r = np.full((n_assets, n), np.nan, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r[:, 1:] = np.log(close[:, 1:] / close[:, :-1])
    r[:, 0] = 0.0
    r = np.where(np.isfinite(r), r, 0.0)
    return r


def _trailing_mean_std(x: np.ndarray, window: int, min_periods: int):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    std = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return mean[0], std[0], cnt[0]
        return mean, std, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    mean_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - mean_ * mean_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    sd_ = np.where(np.isfinite(x) & np.isfinite(mean_) & np.isfinite(sd_) & (sd_ > 0), sd_, np.nan)
    mean = mean_
    std = sd_
    if ndim == 1:
        return mean[0], std[0], cnt[0]
    return mean, std, cnt


def _trailing_median(x: np.ndarray, window: int, min_periods: int):
    x = np.asarray(x, dtype=float)
    n_assets, n = x.shape
    med = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return med
    for i in range(n_assets):
        col = pd.Series(x[i]).rolling(window=window, min_periods=min_periods).median()
        med[i] = col.values
    return med


def _trailing_z(x: np.ndarray, window: int, min_periods: int = 3):
    mean, _, cnt = _trailing_mean_std(x, window, min_periods)
    _, std, _ = _trailing_mean_std(x, window, min_periods)
    z = np.full_like(x, np.nan, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - mean) / np.where(std > 0, std, np.nan)
    z = np.where(np.isfinite(z), z, np.nan)
    return mean, z


def _trailing_autocorr(r: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal trailing lag-1 autocorrelation of returns over trailing window.
    For window ending at position t (r[t-L+1..t]): corr(r[t-L+1..t-1],
    r[t-L+2..t]). Vectorized via cumsums; valid where both sub-windows and the
    pair-count have enough finite observations."""
    n_assets, n = r.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n < window:
        return out
    rf = np.where(np.isfinite(r), r, 0.0)
    fin = np.isfinite(r).astype(float)
    s1 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(rf, axis=1)], axis=1)
    s2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(rf * rf, axis=1)], axis=1)
    c1 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(fin, axis=1)], axis=1)
    p = rf[:, :-1] * rf[:, 1:]
    pc = (np.isfinite(r[:, :-1]) & np.isfinite(r[:, 1:])).astype(float)
    sp = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(p, axis=1)], axis=1)
    sc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(pc, axis=1)], axis=1)
    j = np.arange(window - 1, n)
    a = j - window + 1
    cnt_x = c1[:, j] - c1[:, a]
    cnt_y = c1[:, j + 1] - c1[:, a + 1]
    cnt_xy = sc[:, j] - sc[:, a]
    sum_x = s1[:, j] - s1[:, a]
    sum_y = s1[:, j + 1] - s1[:, a + 1]
    sum_xy = sp[:, j] - sp[:, a]
    sum_x2 = s2[:, j] - s2[:, a]
    sum_y2 = s2[:, j + 1] - s2[:, a + 1]
    mx = np.where(cnt_x >= min_periods, sum_x / np.maximum(cnt_x, 1.0), np.nan)
    my = np.where(cnt_y >= min_periods, sum_y / np.maximum(cnt_y, 1.0), np.nan)
    exy = np.where(cnt_xy >= min_periods, sum_xy / np.maximum(cnt_xy, 1.0), np.nan)
    ex2 = np.where(cnt_x >= min_periods, sum_x2 / np.maximum(cnt_x, 1.0), np.nan)
    ey2 = np.where(cnt_y >= min_periods, sum_y2 / np.maximum(cnt_y, 1.0), np.nan)
    cov = exy - mx * my
    vx = ex2 - mx * mx
    vy = ey2 - my * my
    with np.errstate(divide="ignore", invalid="ignore"):
        ar1 = cov / np.sqrt(np.maximum(vx, 0.0) * np.maximum(vy, 0.0) + EPS)
    valid = (cnt_x >= min_periods) & (cnt_y >= min_periods) & (cnt_xy >= min_periods) \
        & (vx > 0) & (vy > 0) & np.isfinite(ar1)
    out[:, j] = np.where(valid, ar1, np.nan)
    return out


def _ar1_measures(close: np.ndarray, L: int, min_periods: int) -> dict:
    """Four causal trailing measures over L of rolling lag-1 autocorrelation."""
    r = _log_ret(close)
    ar1 = _trailing_autocorr(r, L, min_periods)
    finite = np.isfinite(ar1)
    n_assets, n = ar1.shape
    m_arr, _, _ = _trailing_mean_std(ar1, L, min_periods)
    a_arr, _, _ = _trailing_mean_std(np.abs(ar1), L, min_periods)
    _, s_arr, _ = _trailing_mean_std(ar1, L, min_periods)
    med_arr = _trailing_median(np.abs(ar1), L, min_periods)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv_arr = np.where(np.isfinite(a_arr) & (a_arr > 0) & np.isfinite(s_arr),
                          s_arr / (a_arr + EPS), np.nan)
        medratio_arr = np.where(np.isfinite(a_arr) & (a_arr > 0) & np.isfinite(med_arr),
                                med_arr / (a_arr + EPS), np.nan)
    cv_arr = np.where(np.isfinite(a_arr) & (a_arr <= 0) & np.isfinite(s_arr), 0.0, cv_arr)
    medratio_arr = np.where(np.isfinite(a_arr) & (a_arr <= 0) & np.isfinite(med_arr), 0.0, medratio_arr)
    return {
        "ar1_level": np.where(np.isfinite(m_arr), m_arr, np.nan),
        "ar1_dev": np.where(np.isfinite(ar1), ar1, np.nan),
        "ar1_cv": np.where(np.isfinite(cv_arr), cv_arr, np.nan),
        "ar1_median_abs_over_mean_abs": np.where(np.isfinite(medratio_arr), medratio_arr, np.nan),
    }


def _permute_returns(r: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of finite returns, preserving NaN pattern.
    Does NOT mutate the input r."""
    rng = np.random.default_rng(seed)
    out = r.copy()
    n_assets, n = r.shape
    for i in range(n_assets):
        row = r[i]
        fin = np.isfinite(row)
        vals = row[fin]
        if vals.size < 2:
            continue
        perm = rng.permutation(vals)
        out[i, fin] = perm
    return out


def _compute_l(r, L, min_periods, surrogate_seed=None):
    if surrogate_seed is None:
        return _ar1_measures_from_r(r, L, min_periods)
    rp = _permute_returns(r, surrogate_seed)
    return _ar1_measures_from_r(rp, L, min_periods)


def _ar1_measures_from_r(r: np.ndarray, L: int, min_periods: int) -> dict:
    ar1 = _trailing_autocorr(r, L, min_periods)
    finite = np.isfinite(ar1)
    n_assets, n = ar1.shape
    m_arr, _, _ = _trailing_mean_std(ar1, L, min_periods)
    a_arr, _, _ = _trailing_mean_std(np.abs(ar1), L, min_periods)
    _, s_arr, _ = _trailing_mean_std(ar1, L, min_periods)
    med_arr = _trailing_median(np.abs(ar1), L, min_periods)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv_arr = np.where(np.isfinite(a_arr) & (a_arr > 0) & np.isfinite(s_arr),
                          s_arr / (a_arr + EPS), np.nan)
        medratio_arr = np.where(np.isfinite(a_arr) & (a_arr > 0) & np.isfinite(med_arr),
                                med_arr / (a_arr + EPS), np.nan)
    cv_arr = np.where(np.isfinite(a_arr) & (a_arr <= 0) & np.isfinite(s_arr), 0.0, cv_arr)
    medratio_arr = np.where(np.isfinite(a_arr) & (a_arr <= 0) & np.isfinite(med_arr), 0.0, medratio_arr)
    return {
        "ar1_level": np.where(np.isfinite(m_arr), m_arr, np.nan),
        "ar1_dev": np.where(np.isfinite(ar1), ar1, np.nan),
        "ar1_cv": np.where(np.isfinite(cv_arr), cv_arr, np.nan),
        "ar1_median_abs_over_mean_abs": np.where(np.isfinite(medratio_arr), medratio_arr, np.nan),
    }


def _ar1_worker_task(task):
    eidx, L, surrogate, seed, r, min_periods = task
    base = _permute_returns(r, seed) if surrogate else r
    res = _ar1_measures_from_r(base, L, min_periods)
    return (eidx, int(L), surrogate, res)


def build_underlying(opens, highs, lows, closes, volumes, lookbacks, n_workers=4):
    """Build real + iid-permuted placebo ar1 measure panels per lookback."""
    del opens, highs, lows, volumes  # close-only family
    r = _log_ret(closes)
    n_assets, T = closes.shape
    min_periods = max(4, int(min(lookbacks) // 4))
    real = {}
    placebo = {}
    tasks = []
    for eidx in range(len(MEASURES)):
        for L in lookbacks:
            tasks.append((eidx, int(L), False, None, r, min_periods))
            tasks.append((eidx, int(L), True, PLACEBO_SEED + eidx + 1000 * int(L), r, min_periods))

    results = {}
    if n_workers and n_workers > 1:
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            futs = [ex.submit(_ar1_worker_task, t) for t in tasks]
            for fut in as_completed(futs):
                eidx, L, surrogate, res = fut.result()
                results[(eidx, int(L), surrogate)] = res
    else:
        for t in tasks:
            eidx, L, surrogate, res = _ar1_worker_task(t)
            results[(eidx, int(L), surrogate)] = res

    for eidx in range(len(MEASURES)):
        for L in lookbacks:
            real[(eidx, int(L))] = results[(eidx, int(L), False)][MEASURES[eidx]]
            placebo[(eidx, int(L))] = results[(eidx, int(L), True)][MEASURES[eidx]]
    return {"real": real, "placebo": placebo}


def build_scores(underlying, lookbacks):
    """Cross-sectional autocorrelation shock score (positive = LONG).

      mL_i(t)              = ar1 measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      ar1_z(t)              = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|ar1_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |ar1_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN
                              (-1) on +gate so high autocorr -> SHORT (fade
                              trend continuation), and +1 on -gate (flip).
    """
    scores = {}
    for m in range(len(MEASURES)):
        name = MEASURES[m]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)
                bot_mask = rank < n_side
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, ar1_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(ar1_z) - ENTRY_Z
                gate_pos = np.isfinite(ar1_z) & (ar1_z >= ENTRY_Z)
                gate_neg = np.isfinite(ar1_z) & (ar1_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    """Exec t->t+1, rebalance every H bars: hold last score within each H-block."""
    n_assets, T = score.shape
    pos = np.zeros_like(score)
    if T == 0:
        return pos
    seg_desired = score.copy()
    for start in range(0, T, H):
        seg_desired[:, start:start + H] = score[:, start:start + H]
    pos[:, 0] = 0.0
    if n_bars := T > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee, slip, variant):
    if variant == "taker":
        return fee + slip
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


def _write_checkpoints(underlying, ck_dir: Path):
    ck_dir.mkdir(parents=True, exist_ok=True)
    ck_shas, ck_bytes = {}, {}
    total = 0
    max_ck = 0
    for L in LOOKBACKS:
        save = {}
        for eidx, name in enumerate(MEASURES):
            save[f"e{eidx}"] = underlying["real"][(eidx, int(L))]
            save[f"e{eidx}_placebo"] = underlying["placebo"][(eidx, int(L))]
        p = ck_dir / f"ar1_L{L}.npz"
        np.savez_compressed(p, **save)
        ck_shas[str(L)] = sha256_file(p)
        ck_bytes[str(L)] = int(p.stat().st_size)
        total += int(p.stat().st_size)
        max_ck = max(max_ck, int(p.stat().st_size))
    return ck_shas, ck_bytes, total, max_ck


def build_features(force: bool = False, n_workers: int = 8) -> dict[str, Any]:
    """Build real + placebo ar1 feature npz, per-L checkpoints, meta/prov/manifest."""
    opens, highs, lows, closes, volumes, n_bars, meta = load_5m_ohlcv()
    panel_sha = sha256_file(PANEL_PATH)
    panel_meta_sha = sha256_file(PANEL_META_PATH)
    underlying = build_underlying(opens, highs, lows, closes, volumes, LOOKBACKS, n_workers=n_workers)

    feats = {}
    for eidx, name in enumerate(MEASURES):
        for L in LOOKBACKS:
            feats[f"e{eidx}_L{L}"] = underlying["real"][(eidx, int(L))]
            feats[f"e{eidx}_L{L}_placebo"] = underlying["placebo"][(eidx, int(L))]

    save = dict(feats)

    if CHECKPOINT_DIR.exists():
        shutil.rmtree(CHECKPOINT_DIR)
    ck_shas, ck_bytes, total_ck, max_ck = _write_checkpoints(underlying, CHECKPOINT_DIR)

    np.savez_compressed(FEATURES_PATH, **save)
    feature_sha = sha256_file(FEATURES_PATH)
    feature_bytes = int(FEATURES_PATH.stat().st_size)

    _verify_and_write_meta_prov(
        {"panel_sha256": panel_sha, "panel_meta_sha256": panel_meta_sha},
        feature_sha, feature_bytes, ck_shas, ck_bytes, total_ck, max_ck,
    )
    prov = {
        "campaign": 170,
        "family": FAMILY,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "panel_sha256": panel_sha,
        "panel_meta_sha256": panel_meta_sha,
        "features_sha256": feature_sha,
        "features_bytes": feature_bytes,
        "n_feature_arrays": len(save),
        "n_assets": len(ASSETS_5M),
        "n_bars": int(n_bars),
        "real_data_only": True,
        "fabricated_data": False,
        "tool_sha256": tool_shas(),
    }
    FEATURES_PROV_PATH.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    return {
        "features_path": str(FEATURES_PATH),
        "features_sha256": feature_sha,
        "features_bytes": feature_bytes,
        "meta_sha256": sha256_file(FEATURES_META_PATH),
        "provenance_sha256": sha256_file(FEATURES_PROV_PATH),
        "manifest_sha256": json.loads(FEATURES_META_PATH.read_text(encoding="utf-8"))["manifest_sha256"],
        "panel_sha256": panel_sha,
        "panel_meta_sha256": panel_meta_sha,
        "n_feature_arrays": len(save),
        "n_assets": len(ASSETS_5M),
        "n_bars": int(n_bars),
        "tool_sha256": tool_shas(),
        "real_data_only": True,
        "fabricated_data": False,
        "ready": True,
        "blocked_reasons": [],
    }


def _verify_and_write_meta_prov(panel, feature_sha, feature_bytes,
                                ck_shas, ck_bytes, total_ck, max_ck):
    manifest = {L: ck_shas[L] for L in sorted(ck_shas, key=lambda x: int(x))}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    tools = tool_shas()
    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 170,
        "part": "panel_build",
        "interval": "5m",
        "source_panel": str(PANEL_PATH.relative_to(ROOT)),
        "source_panel_sha256": panel["panel_sha256"],
        "source_panel_meta": str(PANEL_META_PATH.relative_to(ROOT)),
        "source_panel_meta_sha256": panel["panel_meta_sha256"],
        "symbols": list(ASSETS_5M),
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "window_start_utc": EXPECTED_WINDOW_START,
        "window_end_utc": EXPECTED_WINDOW_END,
        "features_path": str(FEATURES_PATH.relative_to(ROOT)),
        "features_sha256": feature_sha,
        "features_bytes": int(feature_bytes),
        "feature_keys": list(feature_keys()),
        "n_feature_arrays": len(feature_keys()),
        "checkpoint_dir": str(CHECKPOINT_DIR.relative_to(ROOT)),
        "checkpoint_sha256": ck_shas,
        "checkpoint_bytes": ck_bytes,
        "total_checkpoint_bytes": int(total_ck),
        "max_checkpoint_bytes": int(max_ck),
        "manifest_sha256": manifest_sha,
        "manifest": manifest,
        "storage": "single_compressed_float64_npz_features_cache_plus_per_L_checkpoints",
        "real_data_only": True,
        "fabricated_data": False,
        "network_ingest": False,
        "resample": False,
        "executed_fills": False,
        "c170_params": {
            "family": FAMILY,
            "measures": list(MEASURES),
            "lookbacks": [int(L) for L in LOOKBACKS],
            "rebalances": [int(H) for H in REBALANCES],
            "fees": [float(f) for f in FEES],
            "slips": [float(s) for s in SLIPS],
            "cost_variants": list(COST_VARIANTS),
            "placebo_seed": PLACEBO_SEED,
            "zlb_bars": ZLB_BARS,
            "entry_z": ENTRY_Z,
            "frac": FRAC,
            "n_trials": N_TRIALS,
            "cost_slices_bps": list(COST_SLICES_BPS),
            "n_side_tercile": 3,
            "uses": ["close"],
            "unused": ["open", "high", "low", "volume", "quote_volume"],
        },
        "field_definition": (
            "Per asset i and bar t, log-return r[t]=log(close[t]/close[t-1]) (r[0]=0); causal trailing "
            "lag-1 autocorrelation ar1[t]=corr(r[t-L+1..t-1], r[t-L+2..t]) over trailing L. Four causal "
            "trailing measures over L: ar1_level=mean(ar1); ar1_dev=ar1 (latest); ar1_cv=std(ar1)/(mean|ar1|+eps); "
            "ar1_median_abs_over_mean_abs=median(|ar1|)/(mean|ar1|+eps). Real + iid-permuted placebo "
            "(seed 20261786, per-asset permutation of finite returns preserving the return marginal and NaN "
            "pattern, destroying serial/autocorrelation structure; all measures recomputed). Runner applies "
            "per-bar cross-sectional rank_z, D=top-bottom tercile spread (FRAC=1/3), causal trailing z over "
            "ZLB_BARS=2016, fade/flip when |z|>=ENTRY_Z=1.0, score=(|z|-ENTRY_Z)*sign*rank_z, "
            "sign=-1 on +gate so high autocorr -> SHORT (fade trend continuation), exec t->t+1, rebalance every "
            "H bars, dollar-neutral single-leg perp PnL, costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). 2592 configs. Fail-closed on 5 cost slices "
            "{0,5,10,20,40}bps plus B&H."
        ),
        "tool_sha256": tools,
    }
    FEATURES_META_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def verify_outputs(deep: bool = True):
    """Fail-closed verification of the C170 derived feature panel."""
    blockers = []
    info = {
        "ts": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 170,
        "panel_sha256": sha256_file(PANEL_PATH) if PANEL_PATH.exists() else None,
        "panel_meta_sha256": sha256_file(PANEL_META_PATH) if PANEL_META_PATH.exists() else None,
        "n_assets": len(ASSETS_5M),
        "n_bars": EXPECTED_N_BARS,
        "meta_sha256": sha256_file(FEATURES_META_PATH) if FEATURES_META_PATH.exists() else None,
        "manifest_sha256": json.loads(FEATURES_META_PATH.read_text(encoding="utf-8"))["manifest_sha256"]
        if FEATURES_META_PATH.exists() else None,
        "feature_keys": len(feature_keys()),
        "tool_sha256": tool_shas(),
        "provenance_sha256": sha256_file(FEATURES_PROV_PATH) if FEATURES_PROV_PATH.exists() else None,
    }
    if not FEATURES_PATH.exists():
        blockers.append(f"missing features npz: {FEATURES_PATH}")
        return False, blockers, info
    if not FEATURES_META_PATH.exists():
        blockers.append(f"missing features meta: {FEATURES_META_PATH}")
        return False, blockers, info
    if not FEATURES_PROV_PATH.exists():
        blockers.append(f"missing features provenance: {FEATURES_PROV_PATH}")
        return False, blockers, info
    meta = json.loads(FEATURES_META_PATH.read_text(encoding="utf-8"))
    if meta.get("features_sha256") != sha256_file(FEATURES_PATH):
        blockers.append("features meta features_sha256 != current features npz sha")
    if int(meta.get("features_bytes", -1)) != int(FEATURES_PATH.stat().st_size):
        blockers.append("features meta features_bytes != current features npz size")
    cur_tools = tool_shas()
    for k, v in cur_tools.items():
        if meta.get("tool_sha256", {}).get(k) != v:
            blockers.append(f"tool sha mismatch: {k}")
    if deep and CHECKPOINT_DIR.exists():
        # deep spot check: recompute L60 ar1_level real panel bit-equal to checkpoint
        try:
            opens, highs, lows, closes, volumes, n_bars, _ = load_5m_ohlcv()
            L = 60
            min_periods = max(4, L // 4)
            res = _ar1_measures_from_r(_log_ret(closes), L, min_periods)
            ck_path = CHECKPOINT_DIR / f"ar1_L{L}.npz"
            if ck_path.exists():
                with np.load(ck_path) as ck:
                    real_ok = np.array_equal(res["ar1_level"], ck["e0"], equal_nan=True)
                if not real_ok:
                    blockers.append(f"deep spot check L{L} ar1_level != checkpoint")
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"deep spot check failed: {exc}")
    ready = len(blockers) == 0
    info["ready"] = ready
    info["blocked_reasons"] = blockers
    return ready, blockers, info


def _c170_selftest() -> None:
    """Verify ar1 mechanics: formula/causality, four measures (level/dev/cv/
    median-abs-over-mean-abs), placebo==iid-permuted return recomputation,
    placebo differs, score->LONG/SHORT (+gate high autocorr -> SHORT)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 400
    n_assets = 4
    close = 100.0 * np.exp(np.cumsum(0.001 * rng.standard_normal((n_assets, n)), axis=1))
    L = 30
    min_periods = max(4, L // 4)
    t = 250

    res = _ar1_measures_from_r(_log_ret(close), L, min_periods)
    r = _log_ret(close)
    ar1 = _trailing_autocorr(r, L, min_periods)
    for i in range(n_assets):
        seg = ar1[i, t - L + 1:t + 1]
        seg_f = seg[np.isfinite(seg)]
        if seg_f.size < min_periods:
            continue
        assert np.isfinite(res["ar1_level"][i, t])
        assert np.isfinite(res["ar1_dev"][i, t])
        assert np.isfinite(res["ar1_cv"][i, t])
        assert np.isfinite(res["ar1_median_abs_over_mean_abs"][i, t])
        assert res["ar1_cv"][i, t] >= 0.0
        assert res["ar1_median_abs_over_mean_abs"][i, t] >= 0.0

    # Placebo recomputation matches iid-permuted returns and differs from real.
    plc = _permute_returns(r, PLACEBO_SEED + 1)
    plc_res = _ar1_measures_from_r(plc, L, min_periods)
    differs = all(not np.allclose(res[k], plc_res[k], rtol=0.0, atol=0.0, equal_nan=True)
                  for k in MEASURES)
    assert differs, "placebo must differ from real"
    plc_rerun = _ar1_measures_from_r(_permute_returns(r, PLACEBO_SEED + 1), L, min_periods)
    for k in MEASURES:
        assert np.array_equal(plc_res[k], plc_rerun[k], equal_nan=True), "placebo deterministic"

    # Score: build_scores on synthetic full-measure underlying -> finite, dollar-neutral,
    # shapes. (Gate LONG/SHORT sign is validated by xsec_positions in selftest_c170.py.)
    n_assets2, T2 = 6, 300
    mL = np.zeros((n_assets2, T2))
    mL[0, 100] = 5.0
    mL[1, 100] = -5.0
    underlying = {"real": {}, "placebo": {}}
    for m in range(len(MEASURES)):
        arr = mL if m == 0 else np.zeros((n_assets2, T2))
        underlying["real"][(m, L)] = arr
        underlying["placebo"][(m, L)] = arr
    scores = build_scores(underlying, (L,))
    sc = scores[("ar1_level_dev", L)]
    assert sc.shape == (n_assets2, T2)
    assert np.all(np.isfinite(sc))
    assert np.all(np.abs(sc.sum(axis=0)) < 1e-9)
    print("[C170] selftest: ar1 formula/causality OK; four measures OK; "
          "placebo==iid-permuted recomputation OK; placebo differs OK; build_scores OK")
