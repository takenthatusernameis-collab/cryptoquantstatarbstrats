#!/usr/bin/env python3
"""C74 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
ROLLING-RANGE-POSITION (STOCHASTIC) MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C73)
------------------------------------------------------------------------
C74 is a cross-sectional, price-only, within-asset rolling-range-position
mean-reversion family: for each asset i, log_price_i[t] is positioned inside
its own causal trailing min/max envelope over WINDOW=240 bars (20h):

    r_i[t] = (log_p_i[t] - min_{t-W+1..t} log_p_i)
             / (max_{t-W+1..t} log_p_i - min_{t-W+1..t} log_p_i)

clipped to [0,1] (causal: only bars <= t; expanding min/max with
min_periods=1 gives a finite warm-up; degenerate envelopes max==min fall back
to 0.5).  This is a stochastic-oscillator range position, continuous and
non-degenerate (not a rank, not a cross-sectional level deviation, not a
volatility deviation).  The causal trailing z-score of r_i over a trailing
lookback L is

    z_i[t, L] = (r_i[t] - mean(r_i over [t-L+1, t])) / std(r_i over [t-L+1, t])

Four causal trailing measures are derived from z:

    rp_z     = z_i                                    (deviation z-score)
    rp_abs_dev = |z_i|                                  (absolute deviation)
    rp_volnorm = z_i / (trailing std of z_i over L + eps)   (vol-normalized)
    rp_rel     = z_i / (trailing mean of |z_i| over L + eps) (relative deviation)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}:

    rp_z_real, rp_abs_dev_real, rp_volnorm_real, rp_rel_real,
    rp_z_placebo, rp_abs_dev_placebo, rp_volnorm_placebo, rp_rel_placebo

The iid-permuted placebo preserves each asset's r_i marginal distribution while
destroying its serial structure (iid-permute r_i[t] within each asset, seed
20261708-derived), then recomputes all four measures and downstream z-scores.

The runner computes, for each lookback L, the causal trailing z of r over L,
derives the four measures, z-scores each DEV measure against its same-(weekday,tod)
expanding seasonal baseline over trailing lookback L, and runs the pre-registered
costed OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  Positions
are cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion (log_price minus cross-sectional median log_price), C72 cross-
sectional price-level decile-rank deviation mean reversion, C73 rolling
realized-volatility-deviation mean reversion (r = 240-bar rolling std of log
returns), C70 rolling tail-risk asymmetry / expected-shortfall spread, C69
rolling empirical copula tail-dependence, C68 rolling dynamic hedge-ratio
residual (cointegration-style) reversion, C67 rolling-window skewness /
excess-kurtosis reversal, C66 multi-horizon volatility-scaled time-series
momentum/reversal, C65 univariate linear autocorrelation / Ljung-Box Q,
C64 cross-asset lead-lag / information flow, and all prior families C1-C63.
C74 is price-only (perp_close), volume-free, and targets the within-asset
normalized position of each asset's own log price inside its trailing min/max
range envelope, faded for mean reversion.  NOT the stale legacy_c73
quote-volume block (renamed legacy_c73_*; non-evidence; different data and
family), and NOT the stale 2026-12-19 quote-volume C74 block (non-evidence).

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price,
computes the within-asset rolling range position r_i[t] per bar, and stores
genuinely-distinct per-bar raw inputs:

    data/cache/campaign74_rangepos_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        r               float32 within-asset rolling range position r_i[t]

Features npz (data/cache/campaign74_rangepos_features.npz) stores r_real and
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
DST_DIR = ROOT / "data" / "cache" / "campaign74_rangepos_5m"
DST_META = ROOT / "data" / "cache" / "campaign74_rangepos_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign74_rangepos_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign74_rangepos_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign74_rangepos_features.meta.json"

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
SIGNALS_DEV = ("rp_z_real", "rp_abs_dev_real", "rp_volnorm_real",
               "rp_rel_real")
SIGNALS_PLACEBO = ("rp_z_placebo", "rp_abs_dev_placebo",
                   "rp_volnorm_placebo", "rp_rel_placebo")
PLACEBO_SEED = 20261708
EPS = 1e-12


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
    if int(meta.get("campaign") or 0) != 74:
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
            "note": "C74 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 74,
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

    RANGE_WINDOW = 240
    # r_i[t] = causal within-asset normalized position of log_price_i[t] inside
    # its trailing min/max envelope over RANGE_WINDOW bars (20h), clipped to
    # [0,1].  Expanding min/max (min_periods=1) gives a finite warm-up;
    # degenerate envelopes (max==min) fall back to 0.5.
    r_mat = np.empty((n_assets, n_bars), dtype=np.float64)
    for i in range(n_assets):
        lp = pd.Series(log_price_mat[i])
        roll_min = lp.rolling(RANGE_WINDOW, min_periods=1).min()
        roll_max = lp.rolling(RANGE_WINDOW, min_periods=1).max()
        denom = roll_max - roll_min
        r = (lp - roll_min) / denom.where(denom > 0)
        r = r.clip(0.0, 1.0)
        r = r.where(np.isfinite(r), 0.5)
        r_mat[i] = r.to_numpy(dtype=np.float64)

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
        per_symbol_prov[s]["shard_sha256"] = sha
        per_symbol_prov[s]["shard_bytes"] = int(len(b))

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 74,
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
        "c74_params": {
            "measure": "cross_sectional_rolling_range_position_stochastic_mean_reversion",
            "universe": "per-asset log_price position inside its own causal trailing 240-bar min/max envelope (price-only, volume-free)",
            "r_definition": "r_i[t] = (log_p_i[t] - min_{t-W+1..t} log_p_i) / (max_{t-W+1..t} log_p_i - min_{t-W+1..t} log_p_i), clipped [0,1], W=240, causal (only bars <= t), expanding min/max warm-up, degenerate envelope -> 0.5",
            "z_definition": "z_i[t,L] = (r_i[t] - trailing_mean(r_i over L)) / trailing_std(r_i over L) (causal trailing z over lookback L)",
            "measures": ["rp_z", "rp_abs_dev", "rp_volnorm", "rp_rel"],
            "rp_z": "z_i[t,L]",
            "rp_abs_dev": "|z_i[t,L]|",
            "rp_volnorm": "z_i[t,L] / (trailing_std(z_i over L) + eps)",
            "rp_rel": "z_i[t,L] / (trailing_mean(|z_i| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_r",
            "standardization": "runner causal trailing z of r over lookback L; four measures "
                               "{rp_z, rp_abs_dev, rp_volnorm, rp_rel} for real + "
                               "iid-permuted-placebo = eight DEV signals; runner seasonal "
                               "same-(weekday,tod) expanding z-score over trailing lookback L; "
                               "rank-based cross-sectional tercile positions; short top tercile / "
                               "long bottom tercile (fade range position = mean reversion); dollar-neutral; "
                               "costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; r=within-asset rolling range position of log_price in the trailing 240-bar min/max envelope (clipped [0,1], expanding warm-up, degenerate -> 0.5). "
            "Runner computes causal trailing z of r over each lookback L, derives four "
            "measures {rp_z, rp_abs_dev, rp_volnorm, rp_rel} for real and "
            "iid-permuted-placebo r (seed 20261708-derived), eight DEV signals total. "
            "Single-leg dollar-neutral perp PnL with costs on turnover "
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
        "campaign": 74,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close derivation)",
        "note": "C74 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); within-asset rolling range-position "
                "deviation uses only perp_close (price-only, volume-free); no network, no fabrication, "
                "no resampling. Placebo = per-asset iid permutation of r, seed 20261708-derived.",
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
        "campaign": 74,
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
    """Iid-permute r[t] within each asset, preserving marginal, destroying serial structure."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(r)
    for i in range(r.shape[0]):
        perm = rng.permutation(r.shape[1])
        out[i] = r[i, perm]
    return out


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c73_{n_assets}x{n_bars}"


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
    print(f"[C74] wrote rank-dev features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C74] rank-dev panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {REAL_KEY: np.asarray(real, dtype=np.float32)},
            "placebo": {PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 74:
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
        raise SystemExit("FATAL: C74 panel invalid")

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
            "note": "C74 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 74,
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
        "campaign": 74,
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
        "c74_params": {
            "measure": "cross_sectional_rolling_range_position_stochastic_mean_reversion",
            "measures": ["rp_z", "rp_abs_dev", "rp_volnorm", "rp_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_r",
            "standardization": "causal trailing z of within-asset rolling range-position r over lookback L; "
                               "four measures {rp_z, rp_abs_dev, rp_volnorm, rp_rel} "
                               "for real + iid-permuted-placebo = eight DEV signals; runner seasonal "
                               "same-(weekday,tod) expanding z-score over trailing lookback L; "
                               "rank-based cross-sectional tercile positions",
        },
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    feat["features_sha256"] = sha256_file(FEATURES_CACHE)
    feat["feature_meta_sha256"] = sha256_bytes(json.dumps(feat, indent=2).encode())
    FEATURE_META.write_text(json.dumps(feat, indent=2) + "\n")
    feat_sha = sha256_file(FEATURE_META)

    summary = {
        "built": True,
        "campaign": 74,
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
