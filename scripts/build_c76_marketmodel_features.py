#!/usr/bin/env python3
"""C76 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
MARKET-MODEL BETA-NEUTRAL RESIDUAL-RETURN MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C75)
------------------------------------------------------------------------
C76 is a cross-sectional, price-only, market-model beta-neutral residual-RETURN
mean-reversion family.  For each asset i the per-bar log return is

    r_i[t] = log_p_i[t] - log_p_i[t-1]        (t >= 1; NaN at t = 0)

and the equal-weighted market return is the cross-sectional mean

    m[t] = mean_i(r_i[t]).

For each asset a causal trailing OLS beta of r_i on m is estimated over
WINDOW=240 bars (20h) with expanding min_window=32 before a full window:

    beta_i[t] = argmin_b sum_{s=t-W+1..t} (r_i[s] - b*m[s])^2   (causal)

using only finite (r_i, m) pairs, requiring at least min_window=32 valid pairs
and a positive market-return variance in the window.  The market-model residual
return is

    e_i[t] = r_i[t] - beta_i[t] * m[t],

i.e. the part of the asset's 5m return not explained by its rolling exposure to
the equal-weighted market (beta-neutral).  Four causal trailing measures are
derived from the trailing z of e over lookback L:

    mz_z        = z_i[t,L]
    mz_abs_dev  = |z_i[t,L]|
    mz_volnorm  = z_i[t,L] / trailing_std(z_i over L)
    mz_rel      = z_i[t,L] / trailing_mean(|z_i| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}:

    mz_z_real, mz_abs_dev_real, mz_volnorm_real, mz_rel_real,
    mz_z_placebo, mz_abs_dev_placebo, mz_volnorm_placebo, mz_rel_placebo

The iid-permuted placebo preserves each asset's e_i marginal distribution while
destroying its serial structure (per-asset iid permutation of the finite e_i
values, seed 20261709-derived), keeping the pre-registered leading warm-up NaN
mask, then stores e_placebo.  The runner computes, for each lookback L, the
causal trailing z of e over L, derives the four measures, z-scores each DEV
measure against its same-(weekday,tod) expanding seasonal baseline over trailing
lookback L, and runs the pre-registered costed OOS grid over the 8 DEV signals:
8 x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592.  Positions are cross-sectional top/bottom tercile
(rank-based), single-leg dollar-neutral perp PnL with costs on turnover
(taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion, C72 cross-sectional price-level decile-rank-deviation mean reversion,
C73 rolling realized-volatility-deviation mean reversion (r = 240-bar rolling
std of log returns), C74 within-asset rolling min/max range position
(stochastic oscillator), C75 within-asset rolling linear-detrend (local-trend-
removal) residual mean reversion (log price minus a causal trailing OLS line in
time), C68 rolling dynamic hedge-ratio residual (cointegration-style,
cross-asset pairs/basket), C67 rolling skew/kurtosis reversal, C66
volatility-scaled time-series momentum/reversal, C65 autocorrelation /
Ljung-Box Q, C64 cross-asset lead-lag / information flow, and all prior families
C1-C63.  C76 is price-only (perp_close), volume-free, and targets the per-bar
return residual after removing each asset's rolling beta exposure to the
equal-weighted market (market-model / CAPM-style beta neutrality), faded for
mean reversion.  NOT the stale legacy quote-volume c76 block
(Theil-L / MLD shock MR on data/cache/volume_1h_full.pkl; non-evidence).

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price and
the per-bar log return, estimates the causal trailing market-model beta, and
stores genuinely-distinct per-bar residual returns:

    data/cache/campaign76_marketmodel_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        e               float32 market-model beta-neutral residual return
                         e_i[t] = r_i[t] - beta_i[t]*m[t]

Features npz (data/cache/campaign76_marketmodel_features.npz) stores e_real and
e_placebo (iid-permuted e) as (n_assets, n_bars) float32 arrays.  Price-only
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
DST_DIR = ROOT / "data" / "cache" / "campaign76_marketmodel_5m"
DST_META = ROOT / "data" / "cache" / "campaign76_marketmodel_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign76_marketmodel_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign76_marketmodel_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign76_marketmodel_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price", "e"]

REAL_KEY = "e_real"
PLACEBO_KEY = "e_placebo"
SIGNALS_DEV = ("mz_z_real", "mz_abs_dev_real", "mz_volnorm_real", "mz_rel_real")
SIGNALS_PLACEBO = ("mz_z_placebo", "mz_abs_dev_placebo",
                   "mz_volnorm_placebo", "mz_rel_placebo")
PLACEBO_SEED = 20261709
EPS = 1e-12

WINDOW = 240
MIN_WINDOW = 32
WARMUP_BARS = MIN_WINDOW  # leading NaN warm-up: r_i[0] is NaN (no prior bar), so the
                          # first MIN_WINDOW bars are warm-up before beta/e are estimable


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
            e = np.asarray(z["e"], dtype=float)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp, e))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lp).all():
            return False
        # e is the market-model beta-neutral residual return: NaN only in the
        # pre-registered leading warm-up (WARMUP_BARS bars); finite thereafter.
        if not np.isfinite(e[WARMUP_BARS:]).all():
            return False
        if not np.isnan(e[:WARMUP_BARS]).all():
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
    if int(meta.get("campaign") or 0) != 76:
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


def rolling_beta_residual(log_price_mat: np.ndarray, window: int = WINDOW,
                          min_window: int = MIN_WINDOW) -> tuple[np.ndarray, np.ndarray]:
    """Causal trailing market-model beta and beta-neutral residual return.

    log_price_mat: (n_assets, T) float64.  Returns (beta, e) where

        r_i[t] = log_p_i[t] - log_p_i[t-1]              (NaN at t = 0)
        m[t]   = mean_i(r_i[t])                          (equal-weighted)
        beta_i[t] from the causal trailing OLS of r_i on m over
                  [t-window+1, t], expanding from index 0 with min_window
                  (at least min_window finite (r_i, m) pairs and positive
                  market-return variance)
        e_i[t] = r_i[t] - beta_i[t] * m[t]

    NaN where fewer than min_window valid pairs are available (leading
    warm-up).  Vectorized over assets/time via cumulative sums; verified equal
    to an explicit per-bar reference in selftest.
    """
    lp = np.asarray(log_price_mat, dtype=np.float64)
    n_assets, T = lp.shape
    beta = np.full((n_assets, T), np.nan, dtype=np.float64)
    e = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T == 0:
        return beta, e

    # per-bar log returns (NaN at t = 0)
    r = np.full_like(lp, np.nan, dtype=np.float64)
    if T > 1:
        r[:, 1:] = np.diff(lp, axis=1)

    # equal-weighted market return (NaN when no asset has a finite return)
    counts_m = np.isfinite(r).sum(axis=0)
    m = np.sum(np.where(np.isfinite(r), r, 0.0), axis=0) / np.maximum(counts_m, 1)
    m = np.where(counts_m > 0, m, np.nan)

    # valid pair masks (r_i finite and m finite)
    valid = np.isfinite(r) & np.isfinite(m)[None, :]
    rf = np.where(valid, r, 0.0)
    mf = np.broadcast_to(np.where(np.isfinite(m), m, 0.0), (n_assets, T))

    # cumulative sums over time (leading zeros for slicing)
    zero = np.zeros((n_assets, 1), dtype=np.float64)
    SR = np.concatenate([zero, np.cumsum(rf, axis=1)], axis=1)
    SR2 = np.concatenate([zero, np.cumsum(rf * rf, axis=1)], axis=1)
    SM = np.concatenate([zero, np.cumsum(mf, axis=1)], axis=1)
    SM2 = np.concatenate([zero, np.cumsum(mf * mf, axis=1)], axis=1)
    SRM = np.concatenate([zero, np.cumsum(rf * mf, axis=1)], axis=1)
    S = np.concatenate([zero, np.cumsum(valid.astype(np.float64), axis=1)], axis=1)

    t = np.arange(T, dtype=np.int64)
    s_full = t - window + 1
    s_exp = np.zeros(T, dtype=np.int64)
    n_exp = (t + 1).astype(np.float64)
    full_mask = t >= (window - 1)
    exp_mask = (t >= (min_window - 1)) & (t < (window - 1))
    valid_t = full_mask | exp_mask
    if not valid_t.any():
        return beta, e

    s_t = np.where(full_mask, s_full, s_exp)
    # per-asset window count of valid (r_i, m) pairs
    n_col = S[:, t + 1] - S[:, s_t]
    # window sums (local k = j - s; use global sums with s_t indexing)
    Sy = SR[:, t + 1] - SR[:, s_t]
    Syy = SR2[:, t + 1] - SR2[:, s_t]
    sumy = SM[:, t + 1] - SM[:, s_t]
    sumyy = SM2[:, t + 1] - SM2[:, s_t]
    sumym = SRM[:, t + 1] - SRM[:, s_t]
    # centered sums: sum((y-ybar)(x-xbar)) and sum((x-xbar)^2) with intercept
    cov = n_col * sumym - Sy * sumy
    var = n_col * sumyy - sumy * sumy
    with np.errstate(divide="ignore", invalid="ignore"):
        b = np.where((n_col >= min_window) & (var > 0), cov / np.where(var > 0, var, np.nan), np.nan)
    a = np.where(np.isfinite(b), (Sy - b * sumy) / np.where(n_col > 0, n_col, np.nan), np.nan)
    resid = r - (a + b * m[None, :])
    beta = np.where(valid_t[None, :] & np.isfinite(b), b, np.nan)
    e = np.where(valid_t[None, :] & np.isfinite(resid), resid, np.nan)
    return beta, e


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
            "note": "C76 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 76,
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

    # e_i[t] = r_i[t] - beta_i[t]*m[t], causal trailing market-model beta
    beta_mat, e_mat = rolling_beta_residual(log_price_mat, WINDOW, MIN_WINDOW)

    for i, s in enumerate(symbols):
        dst = DST_DIR / f"{s}.npz"
        with np.load(dst) as z:
            existing = {k: np.asarray(z[k]) for k in z.files}
        existing["e"] = e_mat[i].astype(np.float32)
        np.savez_compressed(dst, **existing)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s]["e_nan"] = int(np.isnan(e_mat[i]).sum())
        per_symbol_prov[s]["e_finite"] = bool(np.isfinite(e_mat[i]).any())
        per_symbol_prov[s]["shard_sha256"] = sha
        per_symbol_prov[s]["shard_bytes"] = int(len(b))

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 76,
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
        "c76_params": {
            "measure": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "universe": "per-asset equal-weighted market return m[t]=mean_i(r_i[t]); causal trailing "
                        "OLS beta_i[t] of r_i on m over WINDOW=240 (expanding min_window=32); "
                        "residual return e_i[t]=r_i[t]-beta_i[t]*m[t]",
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0); "
                            "m[t]=mean_i(r_i[t]) (equal-weighted, NaN if all NaN)",
            "beta_definition": "causal trailing OLS of r_i on m over [t-WINDOW+1, t] with expanding "
                              "min_window=32 before a full window; at least MIN_WINDOW finite "
                              "(r_i,m) pairs and positive market-return variance in the window",
            "window": WINDOW,
            "min_window": MIN_WINDOW,
            "e_definition": "e_i[t] = r_i[t] - beta_i[t]*m[t] (market-model beta-neutral residual return)",
            "measures": ["mz_z", "mz_abs_dev", "mz_volnorm", "mz_rel"],
            "mz_z": "z_i[t,L] = (e_i[t] - trailing_mean(e_i over L)) / trailing_std(e_i over L)",
            "mz_abs_dev": "|z_i[t,L]|",
            "mz_volnorm": "z_i[t,L] / (trailing_std(z_i over L) + eps)",
            "mz_rel": "z_i[t,L] / (trailing_mean(|z_i| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_e",
            "standardization": "runner causal trailing z of e_i (market-model residual return) over "
                               "lookback L; four measures {mz_z, mz_abs_dev, mz_volnorm, mz_rel} for "
                               "real + iid-permuted-placebo e (seed 20261709-derived), eight DEV "
                               "signals; runner seasonal same-(weekday,tod) expanding z-score over "
                               "trailing lookback L; rank-based cross-sectional tercile positions; "
                               "short top tercile / long bottom tercile (fade market-model residual "
                               "return = mean reversion); dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; r_i[t]=log_p_i[t]-log_p_i[t-1]; "
            "m[t]=mean_i(r_i[t]) equal-weighted market return; "
            "beta_i[t] causal trailing OLS of r_i on m over WINDOW=240 (expanding min_window=32); "
            "e_i[t]=r_i[t]-beta_i[t]*m[t] (beta-neutral residual return; NaN in the "
            "MIN_WINDOW=32 leading warm-up (bar 0 return is NaN), finite thereafter). "
            "Runner computes causal trailing z of e_i over each lookback L, derives four measures "
            "{mz_z, mz_abs_dev, mz_volnorm, mz_rel} for real and iid-permuted-placebo e "
            "(seed 20261709-derived), eight DEV signals total. Single-leg dollar-neutral perp PnL "
            "with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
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
        "campaign": 76,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C76 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); per-bar log returns and the equal-weighted "
                "market return use only perp_close (price-only, volume-free); the causal trailing "
                "market-model beta and beta-neutral residual return use no network, no fabrication, "
                "no resampling. Placebo = per-asset iid permutation of e, seed 20261709-derived.",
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
        "campaign": 76,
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
def _iid_permute_e(e: np.ndarray, seed: int = PLACEBO_SEED) -> np.ndarray:
    """Iid-permute e[t] within each asset over the finite entries only, preserving
    the pre-registered leading warm-up NaN mask (WARMUP_BARS) and destroying serial
    structure.  Marginal distribution of finite values preserved."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(e)
    for i in range(e.shape[0]):
        row = e[i]
        finite = np.isfinite(row)
        out[i] = row  # keep NaN warm-up positions as NaN
        vals = row[finite]
        if vals.size:
            perm = rng.permutation(vals.size)
            out[i, finite] = vals[perm]
    return out


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c76_{n_assets}x{n_bars}"


def build_features(r_mat: np.ndarray, n_workers: int = 4,
                   force: bool = False) -> dict:
    """Compute (or resume) the real + iid-permuted-placebo residual-return panels
    as a combined features npz cache (two arrays: e_real, e_placebo).  No git commits."""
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
        placebo = _iid_permute_e(R, PLACEBO_SEED)
        np.save(real_cf, np.asarray(R, dtype=np.float32))
        np.save(placebo_cf, np.asarray(placebo, dtype=np.float32))
        real = R

    np.savez_compressed(FEATURES_CACHE, **{REAL_KEY: np.asarray(real, dtype=np.float32),
                                           PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)})
    print(f"[C76] wrote market-model residual-return features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C76] market-model residual panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {REAL_KEY: np.asarray(real, dtype=np.float32)},
            "placebo": {PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 76:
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
        raise SystemExit("FATAL: C76 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    e_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            e_mat[i] = np.asarray(z["e"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C76 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 76,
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

    build_features(e_mat, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 76,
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
        "c76_params": {
            "measure": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "window": WINDOW,
            "min_window": MIN_WINDOW,
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0); "
                            "m[t]=mean_i(r_i[t]) equal-weighted market return",
            "beta_definition": "causal trailing OLS of r_i on m over WINDOW=240 (expanding "
                              "min_window=32 before a full window); at least MIN_WINDOW finite "
                              "(r_i,m) pairs and positive market-return variance",
            "e_definition": "e_i[t]=r_i[t]-beta_i[t]*m[t] (market-model beta-neutral residual return)",
            "measures": ["mz_z", "mz_abs_dev", "mz_volnorm", "mz_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_e",
            "standardization": "causal trailing z of e_i (market-model residual return) over lookback L; "
                               "four measures {mz_z, mz_abs_dev, mz_volnorm, mz_rel} "
                               "for real + iid-permuted-placebo e (seed 20261709-derived), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding "
                               "z-score over trailing lookback L; rank-based cross-sectional "
                               "tercile positions; fade residual return = mean reversion",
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
        "campaign": 76,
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