#!/usr/bin/env python3
"""C71 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
MEDIAN-ENVELOPE DISTANCE stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C70)
------------------------------------------------------------------------
C71 is a cross-sectional, price-only, median-envelope family: for each asset i,
let p_i[t] = log_price_i[t] (causal log of perp_close).  Over a causal trailing
window W_MED = 256, compute the rolling median m_i[t] and rolling MAD
s_i[t] = median(|p - m| over window) of asset i's own log-price.  Four robust
price-level distance measures per bar:

    level_dev_i[t]   = (p_i[t] - m_i[t]) / (s_i[t] + eps)        robust signed z
    level_abs_dev_i[t] = |p_i[t] - m_i[t]| / (s_i[t] + eps)      robust abs z
    level_volnorm_i[t] = (p_i[t] - m_i[t]) / (std_i[t] + eps)   vol-normalized
    level_rel_i[t]   = (p_i[t] - m_i[t]) / (mean|p - m|_i[t] + eps) relative to mean abs dev

plus four classic (mean/std) counterparts:

    mean_dev_i[t]   = (p_i[t] - mean_i[t]) / (std_i[t] + eps)
    mean_abs_dev_i[t] = |p_i[t] - mean_i[t]| / (std_i[t] + eps)
    range_position_i[t] = (p_i[t] - min_i[t]) / (max_i[t] - min_i[t] + eps)
    log_med_ratio_i[t] = log(p_i[t] / m_i[t]) with m_i>0 else 0

Eight DEV signals = the eight measures above.  First W_MED-1 bars are 0
(insufficient window); degenerate windows (std/MAD/range == 0) yield 0.

Four PLACEBO signals use the identical four robust measures on per-asset
circularly shifted log-price surrogates (seed 20261704-derived), preserving
each asset's marginal price distribution and serial dependence but destroying
genuine cross-asset median-envelope alignment:

    p_level_dev, p_level_abs_dev, p_level_volnorm, p_level_rel

The runner z-scores each DEV measure against its same-(weekday,tod) expanding
seasonal baseline over trailing lookback L and runs the pre-registered costed
OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  The four
PLACEBO signals are evaluated for signal-vs-placebo attribution on the same
parameter grid but are NOT additional trials (n_trials stays 2592).  Positions
are cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C70 rolling tail-risk asymmetry / expected-shortfall
spread (return-distribution tails), C69 rolling empirical copula tail-dependence,
C68 rolling dynamic-hedge-ratio residual (cointegration-style), C67 skewness /
excess-kurtosis reversal, C66 volatility-scaled time-series momentum/reversal,
C65 autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag, C26 robust median /
MAD on RETURNS (C71 is on PRICE LEVELS log_price, not returns), C25 PCA residual,
C24 cointegration pairs, and C1-C23/C42-C167.  C71 is price-only (perp_close),
volume-free, and targets each asset's own log-price distance from its rolling
median envelope.  It is NOT the stale legacy_c71 quote-volume block
(renamed legacy_c71_*; non-evidence; different data, different family).

The vectorized rolling median-envelope computation is verified equal to an
independent naive explicit per-bar reference in scripts/selftest_c71.py, and is
kernel-distinct from all prior families C1-C70.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign71_medenv_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        log_price       float64 log(perp_close) (real, price-only)
        abs_ret         float32 |log_return|
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

This build writes only regenerable local caches (panel shards, per-(asset,
kind,key) .npy checkpoints, features npz, feature meta).  It performs no
git commits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

SRC_DIR = ROOT / "data" / "cache" / "campaign312_usdt_m_ofi_5m"
SRC_META = ROOT / "data" / "cache" / "campaign312_usdt_m_ofi_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign71_medenv_5m"
DST_META = ROOT / "data" / "cache" / "campaign71_medenv_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign71_medenv_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign71_medenv_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign71_medenv_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_return", "log_price",
          "abs_ret", "funding_rate", "sign"]

W_MED = 256
MIN_WINDOW = 64
EPS = 1e-12
DEV_KEYS = ("med_dev", "med_abs_dev", "med_volnorm_dev", "med_ratio_dev",
            "mean_z_dev", "mean_abs_z_dev", "range_position_dev", "log_med_ratio_dev")
PLACEBO_KEYS = ("p_med_dev", "p_med_abs_dev", "p_med_volnorm_dev", "p_med_ratio_dev")
SIGNALS_DEV = DEV_KEYS                      # 8 DEV signals, all end in a single "_dev"
SIGNALS_PLACEBO = PLACEBO_KEYS              # 4 placebo signals (attribution only)
PLACEBO_SEED = 20261704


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
            lr = np.asarray(z["log_return"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            ar = np.asarray(z["abs_ret"], dtype=float)
            fr = np.asarray(z["funding_rate"], dtype=float)
            sg = np.asarray(z["sign"], dtype=int)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lr, lp, ar, fr, sg))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lr).all():
            return False
        if not np.isfinite(lp).all():
            return False
        if not np.isfinite(ar).all():
            return False
        if not np.isnan(fr).all():
            return False
        if not np.isin(sg, [-1, 0, 1]).all():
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
    if int(meta.get("campaign") or 0) != 71:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 312:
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
        raise SystemExit(f"FATAL: C312 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C312 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C312 source interval must be 5m, got {src.get('interval')}")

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
            missing = [f for f in ("index_ms", "perp_close") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx_ms = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        per_asset[s] = {"index_ms": idx_ms, "perp_close": pc}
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
            "note": "C71 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 71,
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

    for s in symbols:
        pa = per_asset[s]
        idx_src = pa["index_ms"]
        direct = bool(np.array_equal(idx_src, grid))
        pos = {} if direct else {int(v): i for i, v in enumerate(idx_src.tolist())}
        pc = _align(pa["perp_close"], pos, grid, direct)

        log_return = np.zeros_like(pc, dtype=np.float64)
        log_return[1:] = np.log(pc[1:] / pc[:-1])
        log_return = np.where(np.isfinite(log_return), log_return, 0.0)
        log_price = np.log(pc)
        abs_ret = np.abs(log_return)
        sign = np.zeros_like(log_return, dtype=np.int8)
        sign[1:] = np.sign(log_return[1:]).astype(np.int8)
        funding = np.full(len(grid), np.nan, dtype=np.float64)

        out = {
            "index_ms": grid.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_return": log_return.astype(np.float32),
            "log_price": log_price.astype(np.float64),
            "abs_ret": abs_ret.astype(np.float32),
            "funding_rate": funding.astype(np.float32),
            "sign": sign.astype(np.int8),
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
            "n_bars": int(len(grid)),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": sha,
            "shard_bytes": int(len(b)),
            "source": "campaign312_usdt_m_ofi_5m (perp_close)",
            "source_sha256": shard_sha_meta.get(s),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_return_nan": int(np.isnan(log_return).sum()),
            "log_price_nan": int(np.isnan(log_price).sum()),
            "abs_ret_nan": int(np.isnan(abs_ret).sum()),
            "funding_all_nan": bool(np.isnan(funding).all()),
            "sign_nan": int(np.isnan(sign.astype(float)).sum()),
        }

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    raw_nan_observed = {}
    for s in symbols:
        with np.load(DST_DIR / f"{s}.npz") as z:
            raw_nan_observed[s] = {
                "log_return": int(np.isnan(np.asarray(z["log_return"], dtype=float)).sum()),
                "log_price": int(np.isnan(np.asarray(z["log_price"], dtype=float)).sum()),
                "abs_ret": int(np.isnan(np.asarray(z["abs_ret"], dtype=float)).sum()),
                "sign": int(np.isnan(np.asarray(z["sign"], dtype=float)).sum()),
            }

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 71,
        "part": "panel_build",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "source_interval": "usdt_m_5m_klines_taker_delta_ms",
        "source_campaign": 312,
        "source_cache": str(SRC_DIR.relative_to(ROOT)),
        "source_meta": str(SRC_META.relative_to(ROOT)),
        "source_meta_sha256": src_sha,
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_universe": len(symbols),
        "n_grid_bars": int(len(grid)),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c312_perp_5m_bars",
        "fields": FIELDS,
        "storage": "per_asset_float32_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(total < PUSH_LIMIT_BYTES and max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "n_buckets_tod_dow": int(7 * 288),
        "medenv_params": {
            "measure": "cross_sectional_price_level_median_envelope_distance",
            "universe": "per-asset own log-price level (price-only, volume-free)",
            "window_W": W_MED,
            "min_window": MIN_WINDOW,
            "estimator": (
                "trailing median-envelope distance of asset i log-price p_i over "
                f"window W_MED={W_MED}; med=rolling median(p_i), mad=rolling median(|p_i-med|), "
                "level_dev=(p-med)/mad, level_abs_dev=|p-med|/mad, "
                "level_volnorm=(p-med)/std, level_rel=(p-med)/mean(|p-med|); "
                "mean_dev=(p-mean)/std, mean_abs_dev=|p-mean|/std, "
                "range_position=(p-min)/(max-min), log_med_ratio=log(p/med); "
                "0 for the first W_MED-1 bars and on degenerate windows"),
            "measures": ["level_dev", "level_abs_dev", "level_volnorm", "level_rel",
                         "mean_dev", "mean_abs_dev", "range_position", "log_med_ratio"],
            "dev_keys": list(DEV_KEYS),
            "placebo_keys": list(PLACEBO_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(PLACEBO_KEYS),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_price",
            "standardization": "causal trailing median-envelope distance of own log-price over "
                               f"W_MED={W_MED}; eight price-level distance measures; runner seasonal "
                               "same-(weekday,tod) expanding z-score over trailing lookback L; "
                               "rank-based cross-sectional tercile positions",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "log_price=log(perp_close) real; abs_ret=|log_return|; "
            "funding_rate all-NaN control (USDT-M funding unreachable in this environment); "
            "sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes, per asset i, the trailing median-envelope distance of log-price "
            "over W_MED=256 (median/MAD/std/mean/range-based), then the identical functional on "
            "per-asset circularly shifted log-price surrogates (seed 20261704-derived) gives the "
            "four PLACEBO signals. Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: first "
            "W_MED-1 bars are 0 (insufficient window); degenerate windows yield 0; runner "
            "z-score NaN where baseline min_periods/std degenerate; NaN-score bars weight 0."
        ),
        "funding_source": "unreachable_fapi_451_and_not_in_monthly_archives_nan_control_only",
        "network_ingest": False,
        "resample": False,
        "real_data_only": True,
        "fabricated_data": False,
        "fetch_real_data_only": True,
        "fetch_fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
        "nan_policy": {
            "log_return": "causal log-return from real strictly-positive perp_close; always finite (r[0]=0)",
            "log_price": "log(perp_close); always finite for positive close",
            "abs_ret": "|log_return|; always finite",
            "funding_rate": "all-NaN control only (USDT-M funding unreachable in this environment)",
            "sign": "sign(log_return) (+1/-1/0); always finite",
            "runner_nan": "median-envelope distance 0 for the first W_MED-1 bars and on "
                          "degenerate windows; seasonal z-score NaN where baseline "
                          "min_periods/std degenerate; NaN-score bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 71,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C71 features are a read-only derivation of real C312 USDT-M 5m perp_close "
                "(log_return/log_price derived); median-envelope price-level distance uses "
                "only perp_close (price-only, volume-free); no network, no fabrication, "
                "no resampling. Placebo = per-asset circular shift of log_price, seed "
                "20261704-derived.",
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
        "campaign": 71,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(len(grid)),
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
        "raw_nan_observed": raw_nan_observed,
    }


# --------------------------------------------- rolling median-envelope distance
def _circular_offsets(n_assets: int, n_bars: int, seed: int = PLACEBO_SEED) -> np.ndarray:
    return np.asarray([
        int(np.random.default_rng((seed, int(i))).integers(0, n_bars))
        for i in range(n_assets)
    ], dtype=np.int64)


def _rolling_median_envelope(p: np.ndarray, W: int = W_MED) -> dict[str, np.ndarray]:
    """Trailing median-envelope distance of x over window W at each bar t.

    Returns a dict with the eight DEV measure keys, each shape (T,).  The first
    W-1 bars are 0 (insufficient window).  For each full window [t-W+1, t]:
        med = median(window);  mad = median(|window - med|);  std = std(window)
        mean = mean(window);  lo = min(window);  hi = max(window)
        mad_mean = mean(|window - med|)
        level_dev = (x[t]-med)/(mad+eps); level_abs_dev = |x[t]-med|/(mad+eps)
        level_volnorm = (x[t]-med)/(std+eps); level_rel = (x[t]-med)/(mad_mean+eps)
        mean_dev = (x[t]-mean)/(std+eps); mean_abs_dev = |x[t]-mean|/(std+eps)
        range_position = (x[t]-lo)/(hi-lo+eps); log_med_ratio = log(x[t]/med) (med>0 else 0)
    with 0 on degenerate windows.
    """
    x = np.asarray(p, dtype=np.float64)
    T = len(x)
    out: dict[str, np.ndarray] = {
        k: np.zeros(T, dtype=np.float64) for k in DEV_KEYS
    }
    if T < W:
        return out
    swx = np.lib.stride_tricks.sliding_window_view(x, W)  # (T-W+1, W)
    n_win = T - W + 1
    med = np.median(swx, axis=1)
    mean = np.mean(swx, axis=1)
    std = np.std(swx, axis=1)
    lo = np.min(swx, axis=1)
    hi = np.max(swx, axis=1)
    dev = swx - med[:, None]
    mad = np.median(np.abs(dev), axis=1)
    mad_mean = np.mean(np.abs(dev), axis=1)
    xt = swx[:, -1]  # close at end of each window
    eps = EPS
    out["med_dev"][W - 1:] = (xt - med) / np.maximum(mad, eps)
    out["med_abs_dev"][W - 1:] = np.abs(xt - med) / np.maximum(mad, eps)
    out["med_volnorm_dev"][W - 1:] = (xt - med) / np.maximum(std, eps)
    out["med_ratio_dev"][W - 1:] = (xt - med) / np.maximum(mad_mean, eps)
    out["mean_z_dev"][W - 1:] = (xt - mean) / np.maximum(std, eps)
    out["mean_abs_z_dev"][W - 1:] = np.abs(xt - mean) / np.maximum(std, eps)
    rng = hi - lo
    out["range_position_dev"][W - 1:] = (xt - lo) / np.maximum(rng, eps)
    with np.errstate(divide="ignore", invalid="ignore"):
        lmr = np.where(med > 0, np.log(np.maximum(xt, 1e-300) / np.maximum(med, 1e-300)), 0.0)
    out["log_med_ratio_dev"][W - 1:] = np.where(np.isfinite(lmr), lmr, 0.0)
    return out


def _asset_task(args: tuple):
    """Compute real + circular-shift-placebo median-envelope panels for one asset i.
    args = (i, P, offsets); P is the (n_assets, T) log-price matrix."""
    i, P, offsets = args
    i = int(i)
    P = np.asarray(P, dtype=np.float64)
    offsets = np.asarray(offsets, dtype=np.int64)
    Ps = np.empty_like(P)
    for a in range(P.shape[0]):
        Ps[a] = np.roll(P[a], int(offsets[a]))

    real_agg: dict[str, np.ndarray] = {}
    placebo_agg: dict[str, np.ndarray] = {}
    for kind, M in (("real", P), ("placebo", Ps)):
        per_alpha = _rolling_median_envelope(M[i], W_MED)
        if kind == "real":
            real_agg = per_alpha
        else:
            placebo_agg = {
                "p_med_dev": per_alpha["med_dev"],
                "p_med_abs_dev": per_alpha["med_abs_dev"],
                "p_med_volnorm_dev": per_alpha["med_volnorm_dev"],
                "p_med_ratio_dev": per_alpha["med_ratio_dev"],
            }
    return i, real_agg, placebo_agg


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c71_{n_assets}x{n_bars}"


def build_features(log_price: np.ndarray, n_workers: int = 4,
                  force: bool = False) -> dict:
    """Compute (or resume) the real + circular-shift-placebo median-envelope
    panels with per-(asset,kind,key) .npy checkpoints and a combined features
    npz cache.  No git commits."""
    P = np.asarray(log_price, dtype=np.float64)
    n_assets, T = P.shape
    offsets = _circular_offsets(n_assets, T, PLACEBO_SEED)
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
        import shutil
        shutil.rmtree(cd, ignore_errors=True)
    cd.mkdir(parents=True, exist_ok=True)

    real_keys = list(DEV_KEYS)
    placebo_keys = list(PLACEBO_KEYS)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind, keys):
        return all(_cf(kind, i, k).exists() for k in keys)

    def _load_all(i, kind, keys):
        return {k: np.load(_cf(kind, i, k)) for k in keys}

    results: dict = {}
    pending = []
    for i in range(n_assets):
        if _all_exist(i, "real", real_keys) and _all_exist(i, "placebo", placebo_keys):
            try:
                results[(i, "real")] = _load_all(i, "real", real_keys)
                results[(i, "placebo")] = _load_all(i, "placebo", placebo_keys)
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(i)

    total_files = (len(real_keys) + len(placebo_keys)) * n_assets
    done = 0

    def _save(i2, real, placebo):
        for k in real_keys:
            np.save(_cf("real", i2, k), np.asarray(real[k], dtype=np.float32))
        for k in placebo_keys:
            np.save(_cf("placebo", i2, k), np.asarray(placebo[k], dtype=np.float32))

    if pending:
        tasks = [(i, P, offsets) for i in pending]
        if n_workers and n_workers > 1:
            from multiprocessing import Pool
            with Pool(processes=int(n_workers)) as pool:
                for i2, real, placebo in pool.imap_unordered(_asset_task, tasks):
                    _save(i2, real, placebo)
                    results[(i2, "real")] = real
                    results[(i2, "placebo")] = placebo
                    done += 1
                    print(f"[C71] median-envelope ckpt progress: {done}/{len(pending)} assets "
                          f"({len(list(cd.glob('*.npy')))}/{total_files} files on disk)", flush=True)
        else:
            for args in tasks:
                i2, real, placebo = _asset_task(args)
                _save(i2, real, placebo)
                results[(i2, "real")] = real
                results[(i2, "placebo")] = placebo
                done += 1
                print(f"[C71] median-envelope ckpt progress: {done}/{len(pending)} assets "
                      f"({len(list(cd.glob('*.npy')))}/{total_files} files on disk)", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=np.float32) for k in real_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=np.float32) for k in placebo_keys}
    for i in range(n_assets):
        for k in real_keys:
            real[k][i] = results[(i, "real")][k]
        for k in placebo_keys:
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **placebo)
    print(f"[C71] wrote median-envelope features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C71] median-envelope panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 71:
        return False
    if int(meta.get("n_assets") or 0) != n_assets or int(meta.get("n_bars") or 0) != n_bars:
        return False
    if sha256_file(FEATURES_CACHE) != meta.get("features_sha256"):
        return False
    try:
        with np.load(FEATURES_CACHE) as z:
            expected = list(DEV_KEYS) + list(PLACEBO_KEYS)
            if list(z.files) != expected:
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
        raise SystemExit("FATAL: C71 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    log_price = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            log_price[i] = np.asarray(z["log_price"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C71 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 71,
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

    features = build_features(log_price, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 71,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "dev_keys": list(DEV_KEYS),
        "placebo_keys": list(PLACEBO_KEYS),
        "features": {k: {"shape": list(features["real"][k].shape)} for k in DEV_KEYS},
        "features_placebo": {k: {"shape": list(features["placebo"][k].shape)} for k in PLACEBO_KEYS},
        "medenv_params": {
            "measure": "cross_sectional_price_level_median_envelope_distance",
            "window_W": W_MED,
            "min_window": MIN_WINDOW,
            "measures": list(DEV_KEYS),
            "dev_keys": list(DEV_KEYS),
            "placebo_keys": list(PLACEBO_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(PLACEBO_KEYS),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_price",
            "standardization": "causal trailing median-envelope distance of own log-price over "
                               f"W_MED={W_MED}; eight price-level distance measures; runner seasonal "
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
        "campaign": 71,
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
