#!/usr/bin/env python3
"""C75 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
ROLLING LINEAR-DETREND (LOCAL-TREND-REMOVAL) RESIDUAL MEAN REVERSION stat-arb
inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C74)
------------------------------------------------------------------------
C75 is a cross-sectional, price-only, within-asset rolling linear-detrend
(local-trend-removal) residual mean-reversion family: for each asset i,
log_price_i[t] is fitted with a causal trailing ordinary-least-squares line in
time over WINDOW=240 bars (20h), with an expanding min_window=32-bar fit before
W is available, and the OLS residual is stored:

    r_i[t] = log_p_i[t] - (a_i[t] + b_i[t] * t)

where a_i[t], b_i[t] are the intercept/slope of the causal trailing OLS of
log_p_i on the global time index t over [t-W+1, t] (expanding from index 0 when
t+1 < W, provided t+1 >= min_window=32).  The residual is exactly invariant to
the time-axis origin/offset.  The causal trailing z-score of r_i over lookback
L is

    z_i[t, L] = (r_i[t] - mean(r_i over [t-L+1, t])) / std(r_i over [t-L+1, t])

Four causal trailing measures are derived from z:

    dt_z       = z_i                                    (detrend residual z)
    dt_abs_dev = |z_i|                                  (absolute deviation)
    dt_volnorm = z_i / (trailing std of z_i over L + eps)   (vol-normalized)
    dt_rel     = z_i / (trailing mean of |z_i| over L + eps) (relative deviation)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}:

    dt_z_real, dt_abs_dev_real, dt_volnorm_real, dt_rel_real,
    dt_z_placebo, dt_abs_dev_placebo, dt_volnorm_placebo, dt_rel_placebo

The iid-permuted placebo preserves each asset's r_i marginal distribution while
destroying its serial structure (iid-permute r_i[t] within each asset, seed
20261709-derived), then recomputes all four measures and downstream z-scores.

The runner computes, for each lookback L, the causal trailing z of r over L,
derives the four measures, z-scores each DEV measure against its same-(weekday,tod)
expanding seasonal baseline over trailing lookback L, and runs the pre-registered
costed OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,
1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  Positions
are cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion (log_price minus cross-sectional median log_price), C72 cross-sectional
price-level decile-rank deviation mean reversion, C73 rolling realized-volatility-
deviation mean reversion (r = 240-bar rolling std of log returns), C74 within-
asset rolling min/max range position (stochastic oscillator), C68 rolling dynamic
hedge-ratio residual (cointegration-style, cross-asset pairs/basket), C67 rolling
window skewness / excess-kurtosis reversal, C66 multi-horizon volatility-scaled
time-series momentum/reversal, C65 univariate linear autocorrelation /
Ljung-Box Q, C64 cross-asset lead-lag / information flow, and all prior families
C1-C63.  C75 is price-only (perp_close), volume-free, and targets the residual
of a causal trailing local-linear-trend fit of each asset's own log price, faded
for mean reversion.  NOT the stale legacy_c74 quote-volume block
(renamed legacy_c74_*; non-evidence; different data and family).

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price,
computes the per-asset causal trailing linear-detrend residual r_i[t] per bar,
and stores genuinely-distinct per-bar raw inputs:

    data/cache/campaign75_detrend_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        r               float32 causal trailing linear-detrend residual of log_price

Features npz (data/cache/campaign75_detrend_features.npz) stores r_real and
r_placebo (iid-permuted r) as (n_assets, n_bars) float32 arrays.  Price-only
(perp_close), volume-free.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign75_detrend_5m"
DST_META = ROOT / "data" / "cache" / "campaign75_detrend_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign75_detrend_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign75_detrend_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign75_detrend_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price", "r"]

REAL_KEY = "r_real"
PLACEBO_KEY = "r_placebo"
SIGNALS_DEV = ("dt_z_real", "dt_abs_dev_real", "dt_volnorm_real", "dt_rel_real")
SIGNALS_PLACEBO = ("dt_z_placebo", "dt_abs_dev_placebo",
                   "dt_volnorm_placebo", "dt_rel_placebo")
PLACEBO_SEED = 20261709
EPS = 1e-12

WINDOW = 240
MIN_WINDOW = 32
WARMUP_BARS = MIN_WINDOW - 1  # leading NaN warm-up of the detrend residual (pre-registered)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            if set(z.files) != set(FIELDS):
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            r = np.asarray(z["r"], dtype=float)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp, r))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lp).all():
            return False
        # r is the causal trailing linear-detrend residual: NaN only in the
        # pre-registered leading warm-up (WARMUP_BARS bars); finite thereafter.
        if not np.isfinite(r[WARMUP_BARS:]).all():
            return False
        if not np.isnan(r[:WARMUP_BARS]).all():
            return False
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _verify_panel(symbols: list[str]) -> bool:
    if not DST_META.exists() or not DST_PROV.exists():
        return False
    try:
        meta = json.loads(DST_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 75:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        return False
    if list(meta.get("symbols") or []) != list(symbols):
        return False
    shard_sha_meta = meta.get("shard_sha256") or {}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    if sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        return False
    shard_bytes_meta = meta.get("shard_bytes") or {}
    for s in symbols:
        sp = DST_DIR / f"{s}.npz"
        if not sp.exists():
            return False
        if sha256_file(sp) != shard_sha_meta.get(s):
            return False
        if sp.stat().st_size != int(shard_bytes_meta.get(s, -1)):
            return False
        if not _content_ok(sp):
            return False
    return True


def _align(arr: np.ndarray, pos: dict, grid: np.ndarray, direct: bool) -> np.ndarray:
    if direct:
        return np.asarray(arr, dtype=np.float64)
    out = np.empty(len(grid), dtype=np.float64)
    for j, g in enumerate(grid):
        out[j] = arr[pos[int(g)]]
    return out


def rolling_linear_detrend(lp: np.ndarray, window: int = WINDOW,
                          min_window: int = MIN_WINDOW) -> np.ndarray:
    """Causal trailing OLS residual of each row of lp on the global time index.

    lp: (n_assets, T) float64.  Returns r: (n_assets, T) float64 = y_t - (a_t +
    b_t * t) from the causal trailing fit over [t-window+1, t], expanding from
    index 0 (with min_window) before a full window is available.  NaN where fewer
    than min_window observations are available.  Vectorized over assets/time via
    cumulative sums; verified equal to an explicit per-bar reference in selftest.
    """
    lp = np.asarray(lp, dtype=np.float64)
    n_assets, T = lp.shape
    r = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T == 0:
        return r
    j = np.arange(T, dtype=np.float64)
    # cumulative sums over time: G=sum y, K=sum y^2, J=sum j*y (global j)
    zero = np.zeros((n_assets, 1), dtype=np.float64)
    G = np.concatenate([zero, np.cumsum(lp, axis=1)], axis=1)
    K = np.concatenate([zero, np.cumsum(lp * lp, axis=1)], axis=1)
    J = np.concatenate([zero, np.cumsum(lp * j[None, :], axis=1)], axis=1)

    t = np.arange(T, dtype=np.int64)
    # window start s_t and length n_t per bar
    s_full = t - window + 1
    n_full = np.full(T, float(window))
    s_exp = np.zeros(T, dtype=np.int64)
    n_exp = (t + 1).astype(np.float64)
    # valid bars: full for t>=window-1; expanding for min_window-1<=t<window-1
    valid = np.zeros(T, dtype=bool)
    s_t = np.zeros(T, dtype=np.int64)
    n_t = np.zeros(T, dtype=np.float64)
    full_mask = t >= (window - 1)
    exp_mask = (t >= (min_window - 1)) & (t < (window - 1))
    s_t[full_mask] = s_full[full_mask]
    n_t[full_mask] = n_full[full_mask]
    s_t[exp_mask] = s_exp[exp_mask]
    n_t[exp_mask] = n_exp[exp_mask]
    valid = full_mask | exp_mask
    if not valid.any():
        return r

    # window sums via cumsums (local k = j - s avoids large-offset cancellation)
    t1 = t + 1  # exclusive end index into the (T+1)-length cumsum arrays
    Sy = G[:, t1] - G[:, s_t]                 # (n_assets, T) valid entries; s_t=0 where invalid
    Syy = K[:, t1] - K[:, s_t]
    sumj = J[:, t1] - J[:, s_t]               # sum of global j*y in window
    Syk = sumj - s_t[None, :] * Sy           # sum of local k*y, k = j - s
    n_col = n_t[None, :]
    Sk = n_col * (n_col - 1.0) / 2.0
    Skk = (n_col - 1.0) * n_col * (2.0 * n_col - 1.0) / 6.0
    denom = n_col * Skk - Sk * Sk
    with np.errstate(divide="ignore", invalid="ignore"):
        b = (n_col * Syk - Sk * Sy) / np.where(denom > 0, denom, np.nan)
        a = (Sy - b * Sk) / n_col
        resid = lp[:, t] - (a + b * (t[None, :] - s_t[None, :]))
    r = np.where(valid[None, :] & np.isfinite(resid), resid, np.nan)
    return r


def build_panel(force: bool = False) -> dict:
    if not SRC_META.exists():
        raise SystemExit(f"FATAL: C70 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = sha256_file(SRC_META)
    shard_sha_meta = src.get("shard_sha256") or {}
    shard_bytes_meta = src.get("shard_bytes") or {}
    symbols = list(src.get("symbols") or [])
    if len(symbols) < 10:
        raise SystemExit(f"FATAL: need >= 10 symbols, got {len(symbols)}")

    per_asset: dict[str, dict] = {}
    grid_sets: list[set] = []
    for s in symbols:
        sp = SRC_DIR / f"{s}.npz"
        if not sp.exists():
            raise SystemExit(f"FATAL: source shard missing: {sp}")
        actual = sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            raise SystemExit(f"FATAL: source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx_ms = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: source log_price non-finite for {s}")
        per_asset[s] = {"index_ms": idx_ms, "perp_close": pc, "log_price": lp}
        grid_sets.append(set(idx_ms.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        raise SystemExit("FATAL: empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != BAR_MS:
            raise SystemExit("FATAL: common grid is not uniformly 5m")

    if DST_DIR.exists() and not force and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C75 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 75,
            "part": "panel_build",
            "symbols": symbols,
            "n_symbols": len(symbols),
            "n_grid_bars": int(len(grid)),
            "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
            "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
            "meta_sha256": sha256_file(DST_META),
            "provenance_sha256": sha256_file(DST_PROV),
            "manifest_sha256": meta.get("manifest_sha256"),
            "source_meta_sha256": src_sha,
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }

    DST_DIR.mkdir(parents=True, exist_ok=True)

    shard_sha256: dict[str, str] = {}
    shard_bytes: dict[str, int] = {}
    per_symbol_prov: dict[str, dict] = {}
    total = 0
    max_shard = 0

    n_assets = len(symbols)
    n_bars = len(grid)
    log_price_mat = np.empty((n_assets, n_bars), dtype=np.float64)
    perp_close_mat = np.empty((n_assets, n_bars), dtype=np.float64)

    for i, s in enumerate(symbols):
        pa = per_asset[s]
        idx_src = pa["index_ms"]
        direct = bool(np.array_equal(idx_src, grid))
        pos = {} if direct else {int(v): j for j, v in enumerate(idx_src.tolist())}
        pc = _align(pa["perp_close"], pos, grid, direct)
        lp = _align(pa["log_price"], pos, grid, direct)
        perp_close_mat[i] = pc
        log_price_mat[i] = lp

        out = {
            "index_ms": grid.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
        }
        dst = DST_DIR / f"{s}.npz"
        np.savez_compressed(dst, **out)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s] = {
            "status": "ok",
            "n_bars": int(n_bars),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": sha,
            "shard_bytes": int(len(b)),
            "source": "campaign70_tailrisk_5m (perp_close, log_price)",
            "source_sha256": shard_sha_meta.get(s),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_price_nan": int(np.isnan(lp).sum()),
        }

    # r_i[t] = causal trailing linear-detrend residual of log_price_i on time,
    # WINDOW=240 (expanding min_window=32 before a full window).
    r_mat = rolling_linear_detrend(log_price_mat, WINDOW, MIN_WINDOW)

    for i, s in enumerate(symbols):
        dst = DST_DIR / f"{s}.npz"
        with np.load(dst) as z:
            existing = {k: np.asarray(z[k]) for k in z.files}
        existing["r"] = r_mat[i].astype(np.float32)
        np.savez_compressed(dst, **existing)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s]["r_nan"] = int(np.isnan(r_mat[i]).sum())
        per_symbol_prov[s]["r_finite"] = bool(np.isfinite(r_mat[i]).any())
        per_symbol_prov[s]["shard_sha256"] = sha
        per_symbol_prov[s]["shard_bytes"] = int(len(b))

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 75,
        "part": "panel_build",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "source_interval": "usdt_m_5m_klines_taker_delta_ms",
        "source_campaign": 70,
        "source_cache": str(SRC_DIR.relative_to(ROOT)),
        "source_meta": str(SRC_META.relative_to(ROOT)),
        "source_meta_sha256": src_sha,
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_universe": len(symbols),
        "n_grid_bars": int(n_bars),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c70_perp_5m_bars",
        "fields": FIELDS,
        "storage": "per_asset_float64_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(total < PUSH_LIMIT_BYTES and max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "n_buckets_tod_dow": int(N_BUCKETS),
        "c75_params": {
            "measure": "cross_sectional_rolling_linear_detrend_local_trend_removal_residual_mean_reversion",
            "universe": "per-asset causal trailing OLS residual of log_price on time (price-only, volume-free)",
            "r_definition": "r_i[t] = log_p_i[t] - (a_i[t] + b_i[t]*t) from the causal trailing OLS of log_p_i on the global time index over [t-W+1, t] (W=240, expanding from index 0 with min_window=32 before a full window); residual invariant to the time-axis offset",
            "window": WINDOW,
            "min_window": MIN_WINDOW,
            "z_definition": "z_i[t,L] = (r_i[t] - trailing_mean(r_i over L)) / trailing_std(r_i over L) (causal trailing z over lookback L)",
            "measures": ["dt_z", "dt_abs_dev", "dt_volnorm", "dt_rel"],
            "dt_z": "z_i[t,L]",
            "dt_abs_dev": "|z_i[t,L]|",
            "dt_volnorm": "z_i[t,L] / (trailing_std(z_i over L) + eps)",
            "dt_rel": "z_i[t,L] / (trailing_mean(|z_i| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_r",
            "standardization": "runner causal trailing z of r over lookback L; four measures "
                               "{dt_z, dt_abs_dev, dt_volnorm, dt_rel} for real + "
                               "iid-permuted-placebo r (seed 20261709-derived), eight DEV signals; runner seasonal "
                               "same-(weekday,tod) expanding z-score over trailing lookback L; "
                               "rank-based cross-sectional tercile positions; short top tercile / "
                               "long bottom tercile (fade detrend residual = mean reversion); dollar-neutral; "
                               "costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; r=causal trailing linear-detrend residual of log_price_i on time "
            "(WINDOW=240, expanding min_window=32, OLS residual of log_p on the global time index). "
            "Runner computes causal trailing z of r over each lookback L, derives four measures "
            "{dt_z, dt_abs_dev, dt_volnorm, dt_rel} for real and iid-permuted-placebo r (seed 20261709-derived), "
            "eight DEV signals total. Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: rolling z NaN where "
            "baseline min_periods/std degenerate; NaN-score bars weight 0."
        ),
        "funding_source": "not_applicable_price_only",
        "network_ingest": False,
        "resample": False,
        "real_data_only": True,
        "fabricated_data": False,
        "fetch_real_data_only": True,
        "fetch_fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 75,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close derivation)",
        "note": "C75 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); per-asset causal trailing linear-detrend residual "
                "uses only perp_close (price-only, volume-free); no network, no fabrication, no resampling. "
                "Placebo = per-asset iid permutation of r, seed 20261709-derived.",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "n_months": 36,
        "symbols": symbols,
        "per_symbol": per_symbol_prov,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    prov["meta_sha256"] = sha256_file(DST_META)
    prov["provenance_sha256"] = sha256_bytes(json.dumps(prov, indent=2).encode())
    DST_PROV.write_text(json.dumps(prov, indent=2) + "\n")
    prov_sha = sha256_file(DST_PROV)

    return {
        "built": True,
        "campaign": 75,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(n_bars),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": sha256_file(DST_META),
        "provenance_sha256": prov_sha,
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


# --------------------------------------------- iid-permuted placebo
def _iid_permute_r(r: np.ndarray, seed: int = PLACEBO_SEED) -> np.ndarray:
    """Iid-permute r[t] within each asset over the finite entries only, preserving
    the pre-registered leading warm-up NaN mask (WARMUP_BARS) and destroying serial
    structure.  Marginal distribution of finite values preserved."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(r)
    for i in range(r.shape[0]):
        row = r[i]
        finite = np.isfinite(row)
        out[i] = row  # keep NaN warm-up positions as NaN
        vals = row[finite]
        if vals.size:
            perm = rng.permutation(vals.size)
            out[i, finite] = vals[perm]
    return out


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c75_{n_assets}x{n_bars}"


def build_features(r_mat: np.ndarray, n_workers: int = 4,
                   force: bool = False) -> dict:
    """Compute (or resume) the real + iid-permuted-placebo r panels as a
    combined features npz cache (two arrays: r_real, r_placebo).  No git commits."""
    R = np.asarray(r_mat, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
        import shutil
        shutil.rmtree(cd, ignore_errors=True)
    cd.mkdir(parents=True, exist_ok=True)

    real_cf = cd / f"real_{REAL_KEY}.npy"
    placebo_cf = cd / f"placebo_{PLACEBO_KEY}.npy"

    if not force and real_cf.exists() and placebo_cf.exists():
        real = np.load(real_cf)
        placebo = np.load(placebo_cf)
    else:
        placebo = _iid_permute_r(R, PLACEBO_SEED)
        np.save(real_cf, np.asarray(R, dtype=np.float32))
        np.save(placebo_cf, np.asarray(placebo, dtype=np.float32))
        real = R

    np.savez_compressed(FEATURES_CACHE, **{REAL_KEY: np.asarray(real, dtype=np.float32),
                                           PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)})
    print(f"[C75] wrote detrend-residual features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C75] detrend panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {REAL_KEY: np.asarray(real, dtype=np.float32)},
            "placebo": {PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 75:
        return False
    if int(meta.get("n_assets") or 0) != n_assets or int(meta.get("n_bars") or 0) != n_bars:
        return False
    if sha256_file(FEATURES_CACHE) != meta.get("features_sha256"):
        return False
    try:
        with np.load(FEATURES_CACHE) as z:
            if list(z.files) != [REAL_KEY, PLACEBO_KEY]:
                return False
            for k in z.files:
                if z[k].shape != (n_assets, n_bars):
                    return False
    except Exception:  # noqa: BLE001
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel/features even if verified")
    ap.add_argument("--workers", type=int, default=4, help="feature-build workers")
    args = ap.parse_args(argv)

    panel = build_panel(force=args.force)
    n_assets = int(panel.get("n_symbols") or 0)
    n_bars = int(panel.get("n_grid_bars") or 0)
    if n_assets < 10 or n_bars <= 0:
        raise SystemExit("FATAL: C75 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    r_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            r_mat[i] = np.asarray(z["r"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C75 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 75,
            "part": "feature_build",
            "n_assets": n_assets,
            "n_bars": n_bars,
            "features_sha256": sha256_file(FEATURES_CACHE),
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "panel_meta_sha256": sha256_file(DST_META),
            "panel_provenance_sha256": sha256_file(DST_PROV),
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }
        print(json.dumps(summary, indent=2))
        return 0

    features = build_features(r_mat, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 75,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "real_key": REAL_KEY,
        "placebo_key": PLACEBO_KEY,
        "signals_dev": list(SIGNALS_DEV),
        "signals_placebo": list(SIGNALS_PLACEBO),
        "lookbacks": [60, 120, 240, 480, 960, 1920],
        "c75_params": {
            "measure": "cross_sectional_rolling_linear_detrend_local_trend_removal_residual_mean_reversion",
            "window": WINDOW,
            "min_window": MIN_WINDOW,
            "r_definition": "r_i[t] = log_p_i[t] - (a_i[t] + b_i[t]*t) from the causal trailing OLS of "
                           "log_p_i on the global time index over [t-W+1, t] (W=240, expanding from "
                           "index 0 with min_window=32 before a full window); residual invariant to "
                           "the time-axis offset",
            "measures": ["dt_z", "dt_abs_dev", "dt_volnorm", "dt_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_r",
            "standardization": "causal trailing z of within-asset rolling linear-detrend residual r over lookback L; "
                               "four measures {dt_z, dt_abs_dev, dt_volnorm, dt_rel} "
                               "for real + iid-permuted-placebo = eight DEV signals; runner seasonal "
                               "same-(weekday,tod) expanding z-score over trailing lookback L; "
                               "rank-based cross-sectional tercile positions",
        },
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    feat["features_sha256"] = sha256_file(FEATURES_CACHE)
    feat_payload = json.dumps(feat, indent=2) + "\n"
    feat["feature_meta_sha256"] = sha256_bytes(feat_payload.encode())
    FEATURE_META.write_text(json.dumps(feat, indent=2) + "\n")
    feat_sha = sha256_file(FEATURE_META)

    summary = {
        "built": True,
        "campaign": 75,
        "part": "feature_build",
        "n_assets": n_assets,
        "n_bars": n_bars,
        "features_sha256": feat["features_sha256"],
        "feature_meta_sha256": feat_sha,
        "panel_meta_sha256": sha256_file(DST_META),
        "panel_provenance_sha256": sha256_file(DST_PROV),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())