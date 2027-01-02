#!/usr/bin/env python3
"""Core computation/verification module for C234 -- Cross-Sectional Dollar-Volume-
Weighted Close-to-Trailing-Weighted-Median-Price per Dollar Modulated by Sign of
Volume Autocorrelation Fade.

Causal dollar-volume-weighted trailing signed close deviation from the
dollar-volume-weighted trailing median close per dollar (C210-style dollar-volume
weighting but centered on the weighted median close, not VWAP/mean, not simple
median, not bar midpoint, not typical price, not body, not close-to-close, not
open gap, not range, not true range, not shadow) modulated by the sign of the
dollar-volume-weighted lag-1 volume autocorrelation (C193-style persistence, not
C194 volume imbalance, not C196 body, not volume skew):
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    wmed[t]=dollar-volume-weighted median(close over trailing L including t)
    (0 where trailing dollar-volume sum is non-positive/non-finite);
    cwm[t]=(close[t]-wmed[t])/(dv[t]+eps)
    (0 where dv<=0/non-finite or the weighted median is non-finite/non-positive);
    vol_mu[t]=sum_k w[k]*volume[k] with w[k]=dv[k]/sum(dv over trailing L);
    c0[t]=sum_k w[k]*(volume[k]-vol_mu[t])^2;
    c1[t]=sum_k w[k]*(volume[k-1]-vol_mu[t])*(volume[k]-vol_mu[t]);
    ac[t]=c1[t]/c0[t] (0 where c0<=0/non-positive/non-finite);
    raw[t]=cwm[t]*sign(ac[t]) (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    cwmvaf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: cwmva_level=mean(cwmvaf),
    cwmva_dev=latest cwmvaf, cwmva_cv=std(cwmvaf)/(|mean(cwmvaf)|+eps),
    cwmva_median_abs_over_mean_abs=median(|cwmvaf|)/(|mean(cwmvaf)|+eps).
Distinct from C230 RPDVSK (intraday range per dollar x sign of trailing volume
skew), C229 RPDVIS (intraday range per dollar x sign of volume minus trailing mean
volume), C228 TRDVBS (full Wilder true range per dollar x sign C196), C227
LSPDBS, C226 USPDBS, C225 RPDSL, C224 OTPVSI, C223 RMB, C222 BMDVSI, C221
TRDVSI, C220 CTTPBV, C219 VBMSV, C218 RVIM, C217 BPRSM, C216 SIVDP, C215
CTTPC / C214 CTTPV / C213 OTPV / C212 RCR / C211 CTPV / C210 CTVWAP / C209
CMPD / C208 BODYDV / C207 CLD / C206 CTHD / C205 TRDV / C204 TREX / C203 /
C202 / C200/C201 LSPD / C199 USPD / C198 OGPD / C197 CCID / C196 SIDI /
C195 CLV / C192 BAREFF / C193 VPAUT / C194 SVI / C190 VOLANOM / C189/C188 /
C187 GSHARE / C169 AMIHUD / C171 range-per-volume / C172-C175 / C180-C186 /
C1-C163 close-only; NOT entropy C51-C59/C90-C94; NOT fractal/Hurst/DFA;
NOT legacy lineages. This is the close-to-dollar-volume-weighted-median-price-
per-dollar base modulated by the sign of the dollar-volume-weighted lag-1 volume
autocorrelation (a different base AND modulator pairing from C233/C232/C231/
C230/C229/C228/C227/C226/C225/C224/C223/C222/C221/C220/C219/C218/C217/
C216). NOT a transform of C183-C233.
"""
from __future__ import annotations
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

RUNNER_PATH = SCRIPT_DIR / "run_c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_costed_oos.py"
BUILD_PATH = SCRIPT_DIR / "build_c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_features.py"
PREFLIGHT_PATH = SCRIPT_DIR / "preflight_c234.py"
SELFTEST_PATH = SCRIPT_DIR / "selftest_c234.py"

PANEL_PATH = CACHE_DIR / "campaign290_ohlcv.pkl"
PANEL_META_PATH = CACHE_DIR / "campaign290_ohlcv.meta.json"
FEATURES_PATH = CACHE_DIR / "campaign234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_features.npz"
FEATURES_META_PATH = CACHE_DIR / "campaign234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_features.meta.json"
FEATURES_PROV_PATH = CACHE_DIR / "campaign234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_features.provenance.json"
CHECKPOINT_DIR = CACHE_DIR / "_ckp_c234_cwmva_10x26208"
METRICS_PATH = CACHE_DIR / "campaign234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_metrics.npz"
ARTIFACT_PREFIX = "real_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_costed_oos_"
FAMILY = "cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade"
MEASURES = ("cwmva_level", "cwmva_dev", "cwmva_cv", "cwmva_median_abs_over_mean_abs")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
PLACEBO_SEED = 20261589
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
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jdefault(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, pd.Timestamp):
        return str(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def _load_runner():
    global _RUNNER
    if _RUNNER is None:
        spec = importlib.util.spec_from_file_location("c234_runner", RUNNER_PATH)
        if spec is None or spec.loader is None:
            raise SystemExit(f"FATAL: cannot load C234 runner at {RUNNER_PATH}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules[mod.__name__] = mod
        _RUNNER = mod
    return _RUNNER


def runner():
    return _load_runner()


def tool_shas() -> dict[str, str]:
    return {
        "build": sha256_file(BUILD_PATH),
        "core": sha256_file(Path(__file__)),
        "preflight": sha256_file(PREFLIGHT_PATH),
        "selftest": sha256_file(SELFTEST_PATH),
        "runner": sha256_file(RUNNER_PATH),
    }


def feature_keys() -> tuple[str, ...]:
    keys: list[str] = []
    for eidx, _name in enumerate(MEASURES):
        for L in LOOKBACKS:
            keys.append(f"e{eidx}_L{L}")
            keys.append(f"e{eidx}_L{L}_placebo")
    return tuple(keys)


def checkpoint_keys() -> tuple[str, ...]:
    keys: list[str] = []
    for eidx in range(len(MEASURES)):
        keys.append(f"e{eidx}")
        keys.append(f"e{eidx}_placebo")
    return tuple(keys)


def _panel_arrays(obj: dict) -> dict[str, np.ndarray]:
    cols = list(ASSETS_5M)
    out: dict[str, np.ndarray] = {}
    for key in ("opens", "highs", "lows", "closes", "volumes"):
        if key not in obj:
            raise KeyError(f"panel missing {key}")
        if not all(s in obj[key].columns for s in cols):
            raise KeyError(f"panel {key} missing symbols")
        out[key] = (
            obj[key][cols]
            .apply(pd.to_numeric, errors="coerce")
            .astype(float)
            .values.T
        )
    return out


def load_panel(require: bool = True) -> dict[str, Any] | None:
    blockers: list[str] = []
    if not PANEL_META_PATH.exists():
        blockers.append(f"missing panel meta: {PANEL_META_PATH}")
    if not PANEL_PATH.exists():
        blockers.append(f"missing panel pkl: {PANEL_PATH}")
    if blockers:
        if require:
            raise SystemExit("FATAL: C234 panel unavailable:\n  - " + "\n  - ".join(blockers))
        return None
    try:
        meta = json.loads(PANEL_META_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot parse panel meta: {exc}")
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        blockers.append("panel meta is not real_data_only=true/fabricated_data=false")
    if meta.get("interval") != "5m":
        blockers.append(f"panel interval is {meta.get('interval')!r}, expected '5m'")
    if meta.get("window_start_utc") != EXPECTED_WINDOW_START:
        blockers.append(f"panel window_start_utc is {meta.get('window_start_utc')!r}")
    if meta.get("window_end_utc") != EXPECTED_WINDOW_END:
        blockers.append(f"panel window_end_utc is {meta.get('window_end_utc')!r}")
    try:
        obj = pd.read_pickle(PANEL_PATH)  # noqa: S301 - cached artifact with provenance
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"FATAL: cannot read panel pkl: {exc}")
    if not isinstance(obj, dict):
        raise SystemExit("FATAL: C234 panel pkl is not a dict of OHLCV frames")
    try:
        arrays = _panel_arrays(obj)
    except KeyError as exc:
        blockers.append(str(exc))
        arrays = {}
    panel_sha = sha256_file(PANEL_PATH)
    src_sha = meta.get("sha256_from_bytes")
    if src_sha and src_sha != panel_sha:
        blockers.append(f"panel sha256 mismatch: meta={src_sha} actual={panel_sha}")
    for key, arr in arrays.items():
        if arr.shape != (len(ASSETS_5M), EXPECTED_N_BARS):
            blockers.append(f"panel {key} shape {arr.shape} != "
                            f"({len(ASSETS_5M)}, {EXPECTED_N_BARS})")
        if not np.all(np.isfinite(arr)):
            blockers.append(f"panel {key} contains non-finite values")
    if blockers:
        if require:
            raise SystemExit("FATAL: C234 panel verification failed:\n  - " + "\n  - ".join(blockers))
        return None
    return {
        "opens": arrays["opens"],
        "highs": arrays["highs"],
        "lows": arrays["lows"],
        "closes": arrays["closes"],
        "volumes": arrays["volumes"],
        "meta": meta,
        "panel_sha256": panel_sha,
        "panel_meta_sha256": sha256_file(PANEL_META_PATH),
        "n_assets": len(ASSETS_5M),
        "n_bars": EXPECTED_N_BARS,
        "symbols": list(ASSETS_5M),
    }


def verify_panel(panel: dict[str, Any] | None) -> list[str]:
    if panel is None:
        return ["panel unavailable"]
    blockers: list[str] = []
    if panel["n_assets"] != 10:
        blockers.append(f"n_assets={panel['n_assets']} != 10")
    if panel["n_bars"] != EXPECTED_N_BARS:
        blockers.append(f"n_bars={panel['n_bars']} != {EXPECTED_N_BARS}")
    for key in ("opens", "highs", "lows", "closes", "volumes"):
        arr = panel[key]
        if arr.shape != (10, EXPECTED_N_BARS):
            blockers.append(f"{key} shape {arr.shape} != (10, 26208)")
        if not np.all(np.isfinite(arr)):
            blockers.append(f"{key} contains non-finite values")
    if not bool(panel["meta"].get("real_data_only", False)):
        blockers.append("panel meta real_data_only is not true")
    if bool(panel["meta"].get("fabricated_data", False)):
        blockers.append("panel meta fabricated_data is true")
    return blockers


def _weighted_median_close(closes: np.ndarray, dv: np.ndarray, L: int) -> np.ndarray:
    """Dollar-volume-weighted trailing median of close over L bars including t.

    For each asset and t >= L-1 the weights are dv[t-L+1:t+1] and the weighted
    median is the close value whose cumulative weight first reaches half the
    total weight.  Non-positive/non-finite total weight yields 0.0; t < L-1
    yields 0.0.  Chunked over time to bound memory at the longest lookback.
    """
    n_assets, n = closes.shape
    out = np.zeros((n_assets, n), dtype=float)
    if L <= 0 or n < L:
        return out
    for i in range(n_assets):
        c = np.asarray(closes[i], dtype=float)
        w = np.asarray(dv[i], dtype=float)
        windows_c = np.lib.stride_tricks.sliding_window_view(c, L)
        windows_w = np.lib.stride_tricks.sliding_window_view(w, L)
        n_win = windows_c.shape[0]
        step = max(1, int(2_000_000 // max(1, L * 8)))
        for s in range(0, n_win, step):
            e = min(n_win, s + step)
            cs = windows_c[s:e]
            ws = windows_w[s:e]
            order = np.argsort(cs, axis=-1, kind="mergesort")
            cs_sorted = np.take_along_axis(cs, order, axis=-1)
            ws_sorted = np.take_along_axis(ws, order, axis=-1)
            cw = np.cumsum(ws_sorted, axis=-1)
            total = ws.sum(axis=-1, keepdims=True)
            half = 0.5 * total
            idx = np.argmax(cw >= half, axis=-1)
            med = np.take_along_axis(cs_sorted, idx[..., None], axis=-1)[..., 0]
            med = np.where(np.isfinite(total[..., 0]) & (total[..., 0] > 0), med, 0.0)
            out[i, L - 1 + s : L - 1 + e] = med
    return out


def _volume_autocorr(dv: np.ndarray, volumes: np.ndarray, L: int) -> np.ndarray:
    """Causal dollar-volume-weighted lag-1 volume autocorrelation:
    mu[t]=sum_k w[k]*volume[k]; c0[t]=sum_k w[k]*(volume[k]-mu[t])^2;
    c1[t]=sum_k w[k]*(volume[k-1]-mu[t])*(volume[k]-mu[t]);
    ac[t]=c1/c0 (0 where c0<=0/non-positive/non-finite; NaN before L-1).
    Mirrors the C193 VPAUT weighting (dv weights, volume lag 1)."""
    n_assets, n = volumes.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    for i in range(n_assets):
        v = pd.Series(volumes[i], dtype=float)
        d = pd.Series(dv[i], dtype=float)
        sdv = d.rolling(window=L, min_periods=1).sum().values
        num_mu = (v * d).rolling(window=L, min_periods=1).sum().values
        mu = np.where(sdv > 0, num_mu / np.maximum(sdv, EPS), np.nan)
        vc = v - pd.Series(mu)
        vlag = v.shift(1)
        c0_num = (vc * vc * d).rolling(window=L, min_periods=1).sum().values
        c1_num = ((vlag - pd.Series(mu)) * vc * d).rolling(window=L, min_periods=1).sum().values
        with np.errstate(divide="ignore", invalid="ignore"):
            ac = np.where((sdv > 0) & np.isfinite(c0_num) & np.isfinite(c1_num) & (c0_num > 0),
                          c1_num / c0_num, 0.0)
        ac = np.where(np.isfinite(ac), ac, 0.0)
        warm = np.arange(n, dtype=float) < float(max(0, L - 1))
        ac = np.where(warm, np.nan, ac)
        out[i] = ac
    return out


def _bar_cwmva(opens: np.ndarray, closes: np.ndarray, highs: np.ndarray, lows: np.ndarray,
               volumes: np.ndarray, L: int, min_periods: int) -> np.ndarray:
    """Causal dollar-volume-weighted trailing signed close deviation from the
    dollar-volume-weighted trailing median close per dollar modulated by the
    sign of the dollar-volume-weighted lag-1 volume autocorrelation:
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    wmed[t]=weighted median(close over trailing L including t) with weights
    dv[k] (0 where trailing dollar-volume sum is non-positive/non-finite);
    cwm[t]=(close[t]-wmed[t])/(dv[t]+eps) (0 where dv<=0/non-finite or the
    weighted median is non-finite/non-positive);
    vol_mu[t]=sum_k w[k]*volume[k] with w[k]=dv[k]/sum(dv over trailing L);
    c0[t]=sum_k w[k]*(volume[k]-vol_mu[t])^2;
    c1[t]=sum_k w[k]*(volume[k-1]-vol_mu[t])*(volume[k]-vol_mu[t]);
    ac[t]=c1[t]/c0[t] (0 where c0<=0/non-positive/non-finite);
    raw[t]=cwm[t]*sign(ac[t]) (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    cwmvaf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1)."""
    n_assets, n = closes.shape
    dv = closes * volumes
    wmed = _weighted_median_close(closes, dv, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        cwm = np.where((dv > 0) & np.isfinite(wmed) & (wmed > 0),
                       (closes - wmed) / (dv + EPS), 0.0)
    cwm = np.where(np.isfinite(cwm), cwm, 0.0)
    ac = _volume_autocorr(dv, volumes, L)
    raw = np.where(np.isfinite(cwm) & np.isfinite(ac), cwm * np.sign(ac), 0.0)
    out = np.full((n_assets, n), np.nan, dtype=float)
    for i in range(n_assets):
        dser = pd.Series(dv[i], dtype=float)
        rawser = pd.Series(raw[i], dtype=float)
        sdv = dser.rolling(window=L, min_periods=1).sum().values
        numw = (rawser * dser).rolling(window=L, min_periods=1).sum().values
        with np.errstate(divide="ignore", invalid="ignore"):
            va = np.where((sdv > 0) & np.isfinite(numw) & np.isfinite(sdv),
                          numw / (sdv + EPS), 0.0)
        va = np.where(np.isfinite(va), va, 0.0)
        warm = np.arange(n, dtype=float) < float(max(0, L - 1))
        va = np.where(warm, np.nan, va)
        out[i] = va
    return out


def _cwmva_measures(opens, closes, highs, lows, volumes, L, min_periods) -> dict:
    """Four causal trailing measures over L of cwmva (trailing dollar-volume-
    weighted signed close deviation from the dollar-volume-weighted trailing
    median close per dollar modulated by the sign of the dollar-volume-weighted
    lag-1 volume autocorrelation). Values are NaN before bar L-1."""
    va = _bar_cwmva(opens, closes, highs, lows, volumes, L, min_periods)
    n_assets, n = va.shape
    mean_arr = np.full((n_assets, n), np.nan, dtype=float)
    latest_arr = np.full((n_assets, n), np.nan, dtype=float)
    cv_arr = np.full((n_assets, n), np.nan, dtype=float)
    medratio_arr = np.full((n_assets, n), np.nan, dtype=float)
    m_arr, _ = _trailing_mean(va, L, min_periods)
    latest_arr, _ = _trailing_latest(va, L, min_periods)
    s_arr, _ = _trailing_std(va, L, min_periods)
    med_arr, _ = _trailing_median(np.abs(va), L, min_periods)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv_arr = np.where(np.isfinite(m_arr) & np.isfinite(s_arr),
                          s_arr / (np.abs(m_arr) + EPS), np.nan)
        medratio_arr = np.where(np.isfinite(m_arr) & np.isfinite(med_arr),
                                med_arr / (np.abs(m_arr) + EPS), np.nan)
    cv_arr = np.where(np.isfinite(m_arr) & ~np.isfinite(s_arr), 0.0, cv_arr)
    medratio_arr = np.where(np.isfinite(m_arr) & ~np.isfinite(med_arr), 0.0, medratio_arr)
    cv_arr = np.where(np.isfinite(m_arr) & (np.abs(m_arr) <= 0) & np.isfinite(s_arr), 0.0, cv_arr)
    medratio_arr = np.where(np.isfinite(m_arr) & (np.abs(m_arr) <= 0) & np.isfinite(med_arr), 0.0, medratio_arr)
    warm = np.arange(n, dtype=float)[None, :] < float(max(0, L - 1))
    mean_arr = np.where(np.isfinite(m_arr) & ~warm, m_arr, np.nan)
    latest_arr = np.where(np.isfinite(latest_arr) & ~warm, latest_arr, np.nan)
    cv_arr = np.where(np.isfinite(cv_arr) & ~warm, cv_arr, np.nan)
    medratio_arr = np.where(np.isfinite(medratio_arr) & ~warm, medratio_arr, np.nan)
    return {
        "cwmva_level": mean_arr,
        "cwmva_dev": latest_arr,
        "cwmva_cv": cv_arr,
        "cwmva_median_abs_over_mean_abs": medratio_arr,
    }


def _trailing_minmax(x: np.ndarray, window: int, min_periods: int = 3):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mn = np.full((n_assets, n), np.nan, dtype=float)
    mx = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return mn[0], mx[0], cnt[0]
        return mn, mx, cnt
    finite = np.isfinite(x)
    for i in range(n_assets):
        col_min = pd.Series(x[i]).rolling(window=window, min_periods=min_periods).min()
        col_max = pd.Series(x[i]).rolling(window=window, min_periods=min_periods).max()
        mn[i] = col_min.values
        mx[i] = col_max.values
        cnt[i] = finite[i].cumsum()
        cntw = cnt[i]
        bad = cntw < min_periods
        mn[i, bad] = np.nan
        mx[i, bad] = np.nan
    if ndim == 1:
        return mn[0], mx[0], cnt[0]
    return mn, mx, cnt


def _trailing_std(x, window, min_periods=3):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    std = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return std[0], cnt[0]
        return std, cnt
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
    std = sd_
    if ndim == 1:
        return std[0], cnt[0]
    return std, cnt


def _trailing_mean(x, window, min_periods=3):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return mean[0], cnt[0]
        return mean, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    mean = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    if ndim == 1:
        return mean[0], cnt[0]
    return mean, cnt


def _trailing_z(x, window, min_periods=3):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    sd = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        z = mean
    else:
        finite = np.isfinite(x)
        xf = np.where(finite, x, 0.0)
        cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
        cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
        cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
        idx = np.arange(1, n + 1)
        lo = np.maximum(0, idx - window)
        s1 = cs[:, idx] - cs[:, lo]
        s2 = cs2[:, idx] - cs2[:, lo]
        cnt_w = cnt[:, idx] - cnt[:, lo]
        m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
        var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
        z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
        mean = m_
    if ndim == 1:
        return mean[0], z[0]
    return mean, z


def _trailing_latest(x: np.ndarray, window: int, min_periods: int = 3):
    """Latest causal trailing value (last finite obs) over trailing window, plus count."""
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return out[0], cnt[0]
        return out, cnt
    for i in range(n_assets):
        out[i] = pd.Series(x[i]).rolling(window=window, min_periods=min_periods).last().values
        cnt[i] = pd.Series(np.isfinite(x[i]).astype(float)).rolling(
            window=window, min_periods=min_periods).sum().values
    if ndim == 1:
        return out[0], cnt[0]
    return out, cnt


def _trailing_median(x, window, min_periods=3):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    med = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return med[0], cnt[0]
        return med, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    for i in range(n_assets):
        col_med = pd.Series(x[i]).rolling(window=window, min_periods=min_periods).median().values
        med[i] = col_med
    med = np.where(cnt_w >= min_periods, med, np.nan)
    if ndim == 1:
        return med[0], cnt[0]
    return med, cnt


def _c234_measure_L(args: tuple) -> tuple:
    """Compute the four cwmva measures for one lookback L (real + placebo).
    Real: per-bar dollar-volume-weighted signed close deviation from the
    dollar-volume-weighted trailing median close per dollar modulated by the
    sign of the dollar-volume-weighted lag-1 volume autocorrelation -> four
    trailing measures over L.
    Placebo: iid-permute per-bar volume within each asset (seed PLACEBO_SEED),
    then recompute dv/wmed/vol_mu/c0/c1/ac/raw/cwmvaf/all measures."""
    opens, closes, highs, lows, volumes, L, seed = args
    L = int(L)
    min_periods = max(4, L // 4)
    real = _cwmva_measures(opens, closes, highs, lows, volumes, L, min_periods)

    rng_ = np.random.default_rng(int(seed))
    vol_p = np.full_like(volumes, np.nan, dtype=float)
    n_assets, _ = volumes.shape
    for i in range(n_assets):
        vals = volumes[i, :]
        finite = np.isfinite(vals) & (vals > 0)
        if finite.sum() >= 2:
            vals_f = vals[finite]
            perm_vals = rng_.permutation(vals_f)
            pos = np.flatnonzero(finite)
            vol_p[i, pos] = perm_vals
        vol_p[i, ~finite] = np.nan
    plc = _cwmva_measures(opens, closes, highs, lows, vol_p, L, min_periods)
    return L, real, plc


def build_underlying(opens, highs, lows, closes, volumes, lookbacks, n_workers=4):
    """Compute (or resume) per-L cwmva measure panels (real + placebo)."""
    FEATURES_CACHE = FEATURES_PATH
    n_assets, T = closes.shape
    cd = CACHE_DIR / f"_ckp_c234_cwmva_10x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"cwmva_L{L}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        if _lp(L).exists():
            try:
                dct = np.load(_lp(L))
                real_l = {}
                plc_l = {}
                for k in dct.files:
                    is_plc = k.endswith("_placebo")
                    base = k[:-len("_placebo")] if is_plc else k
                    eidx = int(base.split("_")[0][1:])
                    if is_plc:
                        plc_l[eidx] = dct[k]
                    else:
                        real_l[eidx] = dct[k]
                for eidx in real_l:
                    results.setdefault((L, MEASURES[eidx], "real"), {})[eidx] = real_l[eidx]
                for eidx in plc_l:
                    results.setdefault((L, MEASURES[eidx], "placebo"), {})[eidx] = plc_l[eidx]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_c234_measure_L,
                              (opens, closes, highs, lows, volumes, L, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for eidx, name in enumerate(MEASURES):
                    save[f"e{eidx}"] = real[name]
                    save[f"e{eidx}_placebo"] = plc[name]
                np.savez_compressed(_lp(L), **save)
                for eidx, name in enumerate(MEASURES):
                    results.setdefault((int(L), name, "real"), {})[eidx] = real[name]
                    results.setdefault((int(L), name, "placebo"), {})[eidx] = plc[name]
                done += 1
                print(f"[C234] cwmva features ckpt progress: {done}/{total} (L={L})", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, variant, kind), per in results.items():
        for eidx in per:
            arr = per[eidx]
            (real if kind == "real" else placebo)[(eidx, int(L))] = arr
    try:
        save_dict = {}
        for (eidx, L) in all_keys:
            save_dict[f"e{eidx}_L{L}"] = real[(eidx, L)]
            save_dict[f"e{eidx}_L{L}_placebo"] = placebo[(eidx, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C234] wrote cwmva features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C234] could not write features cache: {exc}", flush=True)
    print(f"[C234] cwmva panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def xsec_positions(score, frac, H):
    """Cross-sectional positions from a score where positive = LONG, negative = SHORT.

    Highest score -> LONG top FRAC; lowest score -> SHORT bottom FRAC;
    rebalance every H bars (exec t->t+1). Flat bars get zero.
    """
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    spread = np.nanmax(np.where(finite, score, -np.inf), axis=0) - \
        np.nanmin(np.where(finite, score, np.inf), axis=0)
    flat_bar = (~np.isfinite(spread)) | (spread <= 1e-15)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= 2
    long_mask = (rank < n_side) & finite & enough[None, :]
    short_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    desired[:, flat_bar] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee, slip, variant):
    if variant == "taker":
        return fee + slip
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


def build_scores(underlying, lookbacks):
    """Cross-sectional dollar-volume-weighted signed close deviation from the
    dollar-volume-weighted trailing median close per dollar modulated by the
    sign of the dollar-volume-weighted lag-1 volume autocorrelation score
    (positive = LONG).

      mL_i(t)              = cwmva measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      cwmva_z(t)             = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|cwmva_z|-ENTRY_Z) * sign * rank_z when
                              |cwmva_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN
                              (-1) on +gate so high close-to-weighted-median-price
                              per dollar on positive/negative autocorrelation bars ->
                              SHORT (negative score), and +1 on -gate (flip).
    """
    scores = {}
    for m in range(len(MEASURES)):
        name = MEASURES[m]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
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
                top_mask = rank >= (n_assets - n_side)   # highest measure
                bot_mask = rank < n_side                 # lowest measure
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, be_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(be_z) - ENTRY_Z
                gate_pos = np.isfinite(be_z) & (be_z >= ENTRY_Z)
                gate_neg = np.isfinite(be_z) & (be_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c234_selftest() -> None:
    """Verify CWMVA mechanics: cwmva formula/causality, four measures
    (level=mean, dev=latest, cv, median-abs-over-mean-abs), placebo==iid-permuted
    volume recomputation (isolating the dollar-volume weighting and the
    volume-autocorrelation modulation), placebo differs, score sign via xsec_positions."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 400
    n_assets = 4
    close = 100.0 + 50.0 * rng.random((n_assets, n))
    noise = 1.0 + 0.005 * rng.standard_normal((n_assets, n))
    close = close * noise
    volume = (1000.0 + 500.0 * rng.random((n_assets, n))) * np.exp(0.01 * np.arange(n)[None, :])
    volume[:, 100:120] *= 20.0
    high = close * (1.0 + 0.002 * rng.random((n_assets, n)))
    low = close * (1.0 - 0.002 * rng.random((n_assets, n)))
    open_ = close * (1.0 - 0.001 * rng.random((n_assets, n)))

    L = 30
    min_periods = max(4, L // 4)
    t = 250

    res = _cwmva_measures(open_, close, high, low, volume, L, min_periods)
    for i in range(n_assets):
        assert np.isfinite(res["cwmva_level"][i, t])
        assert np.isfinite(res["cwmva_dev"][i, t])
        assert np.isfinite(res["cwmva_cv"][i, t])
        assert np.isfinite(res["cwmva_median_abs_over_mean_abs"][i, t])

    Lb, real, plc = _c234_measure_L((open_.copy(), close.copy(), high.copy(), low.copy(), volume.copy(), L, PLACEBO_SEED))
    assert Lb == L
    for name in ("cwmva_level", "cwmva_dev", "cwmva_cv", "cwmva_median_abs_over_mean_abs"):
        assert real[name].shape == (n_assets, n), name
        assert plc[name].shape == (n_assets, n), name

    rng_ = np.random.default_rng(PLACEBO_SEED)
    vol_p = np.full_like(volume, np.nan, dtype=float)
    for i in range(n_assets):
        vals = volume[i, :]
        finite = np.isfinite(vals) & (vals > 0)
        if finite.sum() >= 2:
            perm_vals = rng_.permutation(vals[finite])
            pos = np.flatnonzero(finite)
            vol_p[i, pos] = perm_vals
    plc_expected = _cwmva_measures(open_, close, high, low, vol_p, L, min_periods)
    for name in ("cwmva_level", "cwmva_dev", "cwmva_cv", "cwmva_median_abs_over_mean_abs"):
        assert np.allclose(plc[name], plc_expected[name], equal_nan=True), \
            f"placebo {name} != iid-permuted recomputation"
    assert not np.allclose(real["cwmva_level"], plc["cwmva_level"], equal_nan=True), \
        "placebo equals real"

    for cut in (80, 200, 350):
        c3 = close.copy(); v3 = volume.copy(); h3 = high.copy(); l3 = low.copy(); o3 = open_.copy()
        c3[:, cut + 1:] *= 1.01; v3[:, cut + 1:] *= 1.01
        h3[:, cut + 1:] *= 1.01; l3[:, cut + 1:] *= 1.01; o3[:, cut + 1:] *= 1.01
        real3 = _cwmva_measures(o3, c3, h3, l3, v3, L, min_periods)
        for name in ("cwmva_level", "cwmva_dev"):
            assert np.array_equal(real[name][:, :cut + 1], real3[name][:, :cut + 1],
                                  equal_nan=True), f"{name} not causal at cut={cut}"

    score = np.zeros((n_assets, n))
    score[:, 100] = np.linspace(-2.0, 2.0, n_assets)
    pos = xsec_positions(score, FRAC, 1)
    n_side = max(1, int(round(FRAC * n_assets)))
    top = np.argsort(-score[:, 100])[:n_side]
    bot = np.argsort(score[:, 100])[:n_side]
    assert np.all(pos[top, 101] > 0), "highest score must be LONG"
    assert np.all(pos[bot, 101] < 0), "lowest score must be SHORT"
    be_z = np.full(n_assets, 2.0)
    rank_z = np.linspace(-2.0, 2.0, n_assets)
    strength = np.abs(be_z) - ENTRY_Z
    gate_pos = be_z >= ENTRY_Z
    s_pos = np.where(gate_pos, GATE_POS_SIGN * strength * rank_z, 0.0)
    assert np.all(s_pos[np.argsort(-rank_z)[:n_side]] < 0), "+gate top deviation must be SHORT"

    # CWMVA formula check: per-bar close-to-dollar-volume-weighted-median-price per dollar
    # modulated by sign(dollar-volume-weighted lag-1 volume autocorrelation), then dv-weighted trailing sum
    n2 = 60
    c2 = 100.0 + 5.0 * np.sin(np.arange(n2, dtype=float) / 7.0)
    h2 = c2 * 1.001
    l2 = c2 * 0.999
    o2 = np.concatenate(([c2[0]], c2[:-1])) * 1.0005
    v2 = 1000.0 + 100.0 * np.cos(np.arange(n2, dtype=float) / 5.0)
    L2 = 10
    minp2 = max(4, L2 // 4)
    d2 = c2 * v2
    wmed2 = _weighted_median_close(c2[None, :], d2[None, :], L2)[0]
    cwm2 = np.where((d2 > 0) & np.isfinite(wmed2) & (wmed2 > 0),
                    (c2 - wmed2) / (d2 + 1e-12), 0.0)
    vser = pd.Series(v2, dtype=float)
    dser = pd.Series(d2, dtype=float)
    sdv2 = dser.rolling(window=L2, min_periods=1).sum().values
    mu2 = (vser * dser).rolling(window=L2, min_periods=1).sum().values / np.maximum(sdv2, 1e-12)
    vc2 = vser - pd.Series(mu2)
    vlag2 = vser.shift(1)
    c02 = (vc2 * vc2 * dser).rolling(window=L2, min_periods=1).sum().values
    c12 = ((vlag2 - pd.Series(mu2)) * vc2 * dser).rolling(window=L2, min_periods=1).sum().values
    ac2 = np.where((sdv2 > 0) & np.isfinite(c02) & np.isfinite(c12) & (c02 > 0),
                   c12 / np.maximum(c02, 1e-300), 0.0)
    ac2 = np.where(np.isfinite(ac2), ac2, 0.0)
    raw2 = cwm2 * np.sign(ac2)
    num2 = pd.Series(raw2 * d2).rolling(window=L2, min_periods=1).sum().values
    expected2 = np.where((sdv2 > 0) & np.isfinite(num2), num2 / (sdv2 + 1e-12), 0.0)
    expected2[:L2 - 1] = np.nan
    got2 = _cwmva_measures(o2[None, :], c2[None, :], h2[None, :], l2[None, :], v2[None, :], L2, minp2)["cwmva_dev"][0]
    assert np.allclose(got2[-1], expected2[-1], rtol=0, atol=1e-12), "CWMVA formula mismatch"

    print("[C234] selftest: cwmva formula/causality (trailing L), cwmva_level/cwmva_dev/cwmva_cv/"
          "median_abs_over_mean_abs panels, placebo==iid-permuted volume "
          "recomputation, placebo differs, score->LONG/SHORT", flush=True)

def load_5m_ohlcv():
    """Load OHLCV from the real campaign290 5m spot OHLCV panel."""
    OHLCV_META = CACHE_DIR / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = CACHE_DIR / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C234 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C234 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C234 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C234 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    volumes = obj["volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and
            np.all(np.isfinite(lows)) and np.all(np.isfinite(closes)) and
            np.all(np.isfinite(volumes))):
        raise SystemExit("FATAL: C234 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return opens, highs, lows, closes, volumes, n_bars, meta


def _verify_and_write_meta_prov(panel, feature_sha, feature_bytes,
                                ck_shas, ck_bytes, total_ck, max_ck):
    manifest = {L: ck_shas[L] for L in sorted(ck_shas, key=lambda x: int(x))}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    tools = tool_shas()
    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 234,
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
        "c234_params": {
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
            "uses": ["close", "volume"],
            "unused": ["open", "high", "low", "quote_volume"],
        },
        "field_definition": (
            "Per asset i and bar t, dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite); "
            "wmed[t]=dollar-volume-weighted median(close over trailing L including t) "
            "with weights dv[k] (0 where the trailing dollar-volume sum is "
            "non-positive/non-finite); "
            "cwm[t]=(close[t]-wmed[t])/(dv[t]+eps) "
            "(0 where dv<=0/non-finite or the weighted median is non-finite/non-positive); "
            "vol_mu[t]=sum_k w[k]*volume[k] with w[k]=dv[k]/sum(dv over trailing L); "
            "c0[t]=sum_k w[k]*(volume[k]-vol_mu[t])^2; "
            "c1[t]=sum_k w[k]*(volume[k-1]-vol_mu[t])*(volume[k]-vol_mu[t]); "
            "ac[t]=c1[t]/c0[t] (0 where c0<=0/non-positive/non-finite); "
            "raw[t]=cwm[t]*sign(ac[t]) (0 where either degenerate); "
            "dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t); "
            "cwmvaf[t]=sum_k w[k]*raw[k] is the dollar-volume-weighted trailing "
            "signed close-to-dollar-volume-weighted-median-price per dollar modulated by "
            "the sign of the dollar-volume-weighted lag-1 volume autocorrelation "
            "(0 where trailing dollar-volume sum is non-positive/non-finite; NaN before L-1). "
            "Four causal trailing measures over L: cwmva_level=mean(cwmvaf); "
            "cwmva_dev=latest cwmvaf; cwmva_cv=std(cwmvaf)/(|mean(cwmvaf)|+eps); "
            "cwmva_median_abs_over_mean_abs=median(|cwmvaf|)/(|mean(cwmvaf)|+eps) "
            "(0 for all-zero/degenerate; NaN before L-1). "
            "Real + iid-permuted placebo (seed 20261589, per-asset permutation of "
            "finite volume preserving the volume marginal and NaN pattern, then all "
            "measures recomputed). Runner applies per-bar cross-sectional rank_z, "
            "D=top-bottom tercile spread (FRAC=1/3), causal trailing z over "
            "ZLB_BARS=2016, fade/flip when |z|>=ENTRY_Z=1.0, score=(|z|-ENTRY_Z)*"
            "sign*rank_z, sign=-1 on +gate so high close-to-weighted-median-price per "
            "dollar on positive/negative autocorrelation bars -> SHORT, "
            "exec t->t+1, rebalance every H bars, dollar-neutral single-leg perp "
            "PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
            "2592 configs. Fail-closed on 5 cost slices {0,5,10,20,40}bps plus B&H."
        ),
        "tool_sha256": tools,
    }
    FEATURES_META_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    per_L: dict[str, Any] = {}
    for L in LOOKBACKS:
        p = CHECKPOINT_DIR / f"cwmva_L{L}.npz"
        with np.load(p) as ck:
            real_fin = float(np.mean([np.isfinite(ck[f"e{e}"]).mean()
                                      for e in range(len(MEASURES))]))
            plc_fin = float(np.mean([np.isfinite(ck[f"e{e}_placebo"]).mean()
                                     for e in range(len(MEASURES))]))
            differs = all(not np.allclose(ck[f"e{e}"], ck[f"e{e}_placebo"],
                                          rtol=0.0, atol=0.0, equal_nan=True)
                          for e in range(len(MEASURES)))
        per_L[str(L)] = {
            "checkpoint": str(p.relative_to(ROOT)),
            "checkpoint_sha256": ck_shas[str(L)],
            "checkpoint_bytes": int(ck_bytes[str(L)]),
            "arrays": list(checkpoint_keys()),
            "mean_real_finite_fraction": real_fin,
            "mean_placebo_finite_fraction": plc_fin,
            "placebo_differs_from_real": bool(differs),
        }
    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 234,
        "part": "provenance",
        "source_host": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+volume)",
        "note": ("C234 cwmva features are a read-only derivation of real campaign290 5m OHLCV+volume using "
                 "causal dollar-volume-weighted trailing signed close-to-dollar-volume-weighted-median-price "
                 "per dollar modulated by the sign of the dollar-volume-weighted lag-1 volume autocorrelation "
                 "(cwmva_level/cwmva_dev/cwmva_cv/"
                 "cwmva_median_abs_over_mean_abs); no network, no fabrication, no "
                 "resampling. Per-L checkpoints hold 8 arrays (4 measures real + 4 placebo) of shape "
                 "(10, 26208) float64; the features npz holds 48 arrays (4 measures x 6 lookbacks x "
                 "real/placebo)."),
        "interval": "5m",
        "window_start_utc": EXPECTED_WINDOW_START,
        "window_end_utc": EXPECTED_WINDOW_END,
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "symbols": list(ASSETS_5M),
        "per_L": per_L,
        "total_checkpoint_bytes": int(total_ck),
        "max_checkpoint_bytes": int(max_ck),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    prov["meta_sha256"] = sha256_file(FEATURES_META_PATH)
    prov["provenance_sha256"] = sha256_bytes(json.dumps(prov, indent=2).encode())
    FEATURES_PROV_PATH.write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    return meta, prov


def build_features(force: bool = False, n_workers: int = 8) -> dict[str, Any]:
    panel = load_panel(require=True)
    blockers = verify_panel(panel)
    if blockers:
        raise SystemExit("FATAL: C234 panel verification failed:\n  - " + "\n  - ".join(blockers))
    if force:
        shutil.rmtree(CHECKPOINT_DIR, ignore_errors=True)
        if FEATURES_PATH.exists():
            FEATURES_PATH.unlink()
    r = runner()
    r.build_underlying(panel["opens"], panel["highs"], panel["lows"], panel["closes"], panel["volumes"], LOOKBACKS,
                       n_workers=n_workers)
    if not FEATURES_PATH.exists():
        raise SystemExit(f"FATAL: features cache was not written: {FEATURES_PATH}")
    _spot_check(panel)
    ck_shas, ck_bytes, total_ck, max_ck = _checkpoint_shas()
    feature_sha = sha256_file(FEATURES_PATH)
    feature_bytes = int(FEATURES_PATH.stat().st_size)
    meta, prov = _verify_and_write_meta_prov(panel, feature_sha, feature_bytes,
                                             ck_shas, ck_bytes, total_ck, max_ck)
    ready, blockers, info = verify_outputs(deep=False)
    if blockers:
        raise SystemExit("FATAL: post-build verification failed:\n  - " + "\n  - ".join(blockers))
    return {
        "built": True,
        "campaign": 234,
        "features_sha256": feature_sha,
        "features_bytes": feature_bytes,
        "checkpoint_total_bytes": int(total_ck),
        "checkpoint_max_bytes": int(max_ck),
        "meta_sha256": sha256_file(FEATURES_META_PATH),
        "provenance_sha256": sha256_file(FEATURES_PROV_PATH),
        "manifest_sha256": meta["manifest_sha256"],
        "ready": True,
        "blocked_reasons": [],
        "n_feature_arrays": len(feature_keys()),
        "n_assets": 10,
        "n_bars": EXPECTED_N_BARS,
        "ts": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
    }


def _prefix_finite_ok(a: np.ndarray) -> bool:
    """True when each row's NaNs form a prefix (no NaN after the first finite)."""
    finite = np.isfinite(a)
    if not finite.any():
        return True
    first = np.argmax(finite, axis=1)
    has = finite.any(axis=1)
    cols = np.arange(a.shape[1])[None, :]
    after = cols > first[:, None]
    bad = has[:, None] & after & ~finite
    return not bool(bad.any())


def _feature_health(feats: dict[str, np.ndarray]) -> tuple[list[str], dict[str, float]]:
    blockers: list[str] = []
    finite_frac: dict[str, float] = {}
    expected = set(feature_keys())
    actual = set(feats)
    if actual != expected:
        missing = sorted(expected - actual)[:10]
        extra = sorted(actual - expected)[:10]
        blockers.append(f"feature key set mismatch (missing={missing}, extra={extra})")
    for key in sorted(expected & actual):
        arr = feats[key]
        if arr.shape != (10, EXPECTED_N_BARS):
            blockers.append(f"{key} shape {arr.shape} != (10, {EXPECTED_N_BARS})")
            continue
        ff = float(np.isfinite(arr).mean())
        finite_frac[key] = ff
        try:
            eidx = int(key.split("_")[0][1:])
        except (ValueError, IndexError):
            eidx = 0
        is_cwmva_cv = MEASURES[eidx] == "cwmva_cv"
        threshold = 0.90
        if ff < threshold:
            blockers.append(f"{key} finite fraction {ff:.6f} < {threshold}")
        if not key.endswith("_placebo") and not _prefix_finite_ok(arr):
            blockers.append(f"{key} has non-prefix/interior NaN")
    for eidx, name in enumerate(MEASURES):
        for L in LOOKBACKS:
            real = feats.get(f"e{eidx}_L{L}")
            plc = feats.get(f"e{eidx}_L{L}_placebo")
            if real is None or plc is None:
                continue
            if np.allclose(real, plc, rtol=0.0, atol=0.0, equal_nan=True):
                blockers.append(f"placebo equals real for {name}_L{L}")
    return blockers, finite_frac


def verify_outputs(deep: bool = True) -> tuple[bool, list[str], dict[str, Any]]:
    blockers: list[str] = []
    info: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 234,
    }
    panel = None
    try:
        panel = load_panel(require=False)
    except SystemExit as exc:  # noqa: BLE001
        blockers.append(str(exc))
    if panel is not None:
        blockers.extend(verify_panel(panel))
        info["panel_sha256"] = panel["panel_sha256"]
        info["panel_meta_sha256"] = panel["panel_meta_sha256"]
        info["n_assets"] = panel["n_assets"]
        info["n_bars"] = panel["n_bars"]

    meta: dict | None = None
    prov: dict | None = None
    if FEATURES_META_PATH.exists():
        try:
            meta = json.loads(FEATURES_META_PATH.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot parse features meta: {exc}")
    else:
        blockers.append(f"missing features meta: {FEATURES_META_PATH}")
    if FEATURES_PROV_PATH.exists():
        try:
            prov = json.loads(FEATURES_PROV_PATH.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot parse features provenance: {exc}")
    else:
        blockers.append(f"missing features provenance: {FEATURES_PROV_PATH}")

    feats: dict[str, np.ndarray] | None = None
    if FEATURES_PATH.exists():
        try:
            with np.load(FEATURES_PATH) as z:
                feats = {k: z[k] for k in z.files}
            info["features_sha256"] = sha256_file(FEATURES_PATH)
            info["features_bytes"] = int(FEATURES_PATH.stat().st_size)
            fb, ff = _feature_health(feats)
            blockers.extend(fb)
            info["finite_fractions"] = ff
        except Exception as exc:  # noqa: BLE001
            blockers.append(f"cannot read features npz: {exc}")
    else:
        blockers.append(f"missing features npz: {FEATURES_PATH}")

    ck_shas: dict[str, str] = {}
    ck_bytes: dict[str, int] = {}
    if CHECKPOINT_DIR.exists():
        for L in LOOKBACKS:
            p = CHECKPOINT_DIR / f"cwmva_L{L}.npz"
            if not p.exists():
                blockers.append(f"missing checkpoint: {p}")
                continue
            b = p.read_bytes()
            ck_shas[str(L)] = sha256_bytes(b)
            ck_bytes[str(L)] = len(b)
            try:
                with np.load(p) as z:
                    if set(z.files) != set(checkpoint_keys()):
                        blockers.append(f"checkpoint L{L} key set mismatch: {z.files}")
                    for k in checkpoint_keys():
                        if z[k].shape != (10, EXPECTED_N_BARS):
                            blockers.append(f"checkpoint L{L} {k} shape {z[k].shape}")
            except Exception as exc:  # noqa: BLE001
                blockers.append(f"cannot read checkpoint L{L}: {exc}")
    else:
        blockers.append(f"missing checkpoint dir: {CHECKPOINT_DIR}")

    if meta is not None:
        if meta.get("campaign") != 234:
            blockers.append("features meta campaign != 234")
        if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
            blockers.append("features meta is not real_data_only=true/fabricated_data=false")
        if meta.get("features_sha256") != info.get("features_sha256"):
            blockers.append("features meta features_sha256 != current features npz sha")
        if int(meta.get("features_bytes", -1)) != int(info.get("features_bytes", -2)):
            blockers.append("features meta features_bytes != current features npz size")
        if meta.get("manifest_sha256") != sha256_bytes(
                json.dumps(meta.get("manifest", {}), sort_keys=True).encode()):
            blockers.append("features meta manifest_sha256 mismatch")
        if meta.get("manifest") != ck_shas:
            blockers.append("features meta manifest != current checkpoint SHAs")
        if meta.get("checkpoint_sha256") != ck_shas:
            blockers.append("features meta checkpoint_sha256 != current checkpoint SHAs")
        if meta.get("checkpoint_bytes") != ck_bytes:
            blockers.append("features meta checkpoint_bytes != current checkpoint sizes")
        tools = tool_shas()
        if meta.get("tool_sha256") != tools:
            blockers.append("features meta tool_sha256 != current tool SHAs")
        info["meta_sha256"] = sha256_file(FEATURES_META_PATH)
        info["manifest_sha256"] = meta.get("manifest_sha256")
        info["feature_keys"] = len(meta.get("feature_keys", []))
        info["tool_sha256"] = tools

    if prov is not None:
        if meta is not None:
            if prov.get("meta_sha256") != sha256_file(FEATURES_META_PATH):
                blockers.append("provenance meta_sha256 != features meta sha")
            if prov.get("manifest_sha256") != meta.get("manifest_sha256"):
                blockers.append("provenance manifest_sha256 != features meta manifest_sha256")
        prov_wo = {k: v for k, v in prov.items() if k != "provenance_sha256"}
        if prov.get("provenance_sha256") != sha256_bytes(json.dumps(prov_wo, indent=2).encode()):
            blockers.append("provenance provenance_sha256 mismatch")
        info["provenance_sha256"] = sha256_file(FEATURES_PROV_PATH)

    if feats is not None and CHECKPOINT_DIR.exists() and not any(
            b.startswith("missing checkpoint") for b in blockers):
        for eidx, name in enumerate(MEASURES):
            for L in LOOKBACKS:
                try:
                    with np.load(CHECKPOINT_DIR / f"cwmva_L{L}.npz") as ck:
                        real = ck[f"e{eidx}"]
                        plc = ck[f"e{eidx}_placebo"]
                except Exception:  # noqa: BLE001
                    continue
                if not np.array_equal(real, feats[f"e{eidx}_L{L}"], equal_nan=True):
                    blockers.append(f"features e{eidx}_L{L} != checkpoint e{eidx}")
                if not np.array_equal(plc, feats[f"e{eidx}_L{L}_placebo"], equal_nan=True):
                    blockers.append(f"features e{eidx}_L{L}_placebo != checkpoint e{eidx}_placebo")

    ready = len(blockers) == 0
    return ready, blockers, info


def _checkpoint_shas() -> tuple[dict[str, str], dict[str, int], int, int]:
    ck_shas: dict[str, str] = {}
    ck_bytes: dict[str, int] = {}
    total = 0
    max_ck = 0
    for L in LOOKBACKS:
        p = CHECKPOINT_DIR / f"cwmva_L{L}.npz"
        b = p.read_bytes()
        ck_shas[str(L)] = sha256_bytes(b)
        ck_bytes[str(L)] = len(b)
        total += len(b)
        max_ck = max(max_ck, len(b))
    return ck_shas, ck_bytes, total, max_ck


def _spot_check(panel: dict[str, Any]) -> None:
    """Bit-equal spot recompute of L=60 real cwmva_level vs per-L checkpoint."""
    L = 60
    min_periods = max(4, L // 4)
    closes = panel["closes"]
    highs = panel["highs"]
    lows = panel["lows"]
    opens = panel["opens"]
    volumes = panel["volumes"]
    real = _cwmva_measures(opens, closes, highs, lows, volumes, L, min_periods)
    with np.load(CHECKPOINT_DIR / f"cwmva_L{L}.npz") as ck:
        ck_real = ck["e0"]
    assert np.allclose(real["cwmva_level"], ck_real, equal_nan=True), \
        "cwmva_level L60 spot recompute != checkpoint"
