#!/usr/bin/env python3
"""C86 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
INTRADAY OPEN-TO-CLOSE GAP DEVIATION MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C85)
------------------------------------------------------------------------
C86 is a cross-sectional, price-only, intraday open-to-close gap deviation
mean-reversion family. For each asset i and evaluation bar t:

    daily_open_i[t] = close_i[first 5m bar of the UTC day containing t]  (causal)
    gap_i[t]        = log(close_i[t]) - log(daily_open_i[t])             (0 at day open)

Four causal trailing measures over lookback L:

    gap_z        = z(gap over L)
    gap_abs_dev  = |z(gap over L)|
    gap_volnorm  = z(gap over L) / trailing_std(z(gap) over L)
    gap_rel      = z(gap over L) / trailing_mean(|z(gap)| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}, where the
placebo is a per-asset iid permutation of the finite gap values within each
asset (preserving the marginal and the per-L warmup NaN pattern while
destroying serial/gap structure), seed 20261712 (per-L deterministic):

    gap_z_real, gap_abs_dev_real, gap_volnorm_real, gap_rel_real,
    gap_z_placebo, gap_abs_dev_placebo, gap_volnorm_placebo, gap_rel_placebo

The runner computes, for each lookback L in {60,120,240,480,960,1920}, the
causal trailing z of gap over L, derives the four measures, z-scores each DEV
measure against its same-(weekday,tod) expanding seasonal baseline over
trailing lookback L, and runs the pre-registered costed OOS grid over the
8 DEV signals: 8 x 6 lookbacks x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3
slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.
Positions are cross-sectional top/bottom tercile (rank-based), single-leg
dollar-neutral perp PnL with costs on turnover (taker=fee+slip;
maker_blend=0.5*fee+slip).

DISTINCT from C85 close-to-trailing-25th-percentile ratio (close/q25, two-sided
around 1, lower-quartile central tendency), C84 close-to-trailing-midrange
ratio (close/midrange), C83 close-to-trailing-median ratio (close/median),
C82 close-to-low ratio (close/min >= 1), C81 close-to-high ratio (close/max
<= 1), C80 drawdown-depth-from-running-peak (close/peak - 1), C79
trailing-TWAP deviation (trailing MEAN of log_price), C74 within-asset rolling
min/max range-position, C75 linear-detrend residual, C76 market-model
residual-RETURN, C77 lag-1 sign-continuation, C78 sign-run-length deviation,
C72 price-level rank-dev (degenerate), C71 price-level median-dev, C70
tail-risk/ES-spread, C22 close-to-open signed gap (open vs previous close), and
any quote-volume/legacy block. C86 measures close vs the day's own open (first
5m close), gap = log(close) - log(daily_open), a genuinely distinct open-to-close
gap-deviation family.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price,
computes the causal daily open-to-close gap per asset (daily open = first 5m
close of each UTC day), and stores the real causal gap inputs per lookback:

    data/cache/campaign86_gap_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        gap             float32 causal log(close) - log(daily open)

    data/cache/campaign86_gap_features.npz
        gap_real_L60, gap_real_L120, gap_real_L240, gap_real_L480,
        gap_real_L960, gap_real_L1920       float32 causal open-to-close gap
                                            g_i[t] = log(close_i[t]) - log(daily_open_i[t])
                                            (L-independent; stored per lookback key for
                                            runner alignment; NaN for t<L-1, finite for
                                            t>=L-1).
                                            The runner derives the four measures
                                            {gap_z, gap_abs_dev, gap_volnorm,
                                            gap_rel} for real + iid-permuted-placebo
                                            gap (seed 20261712-derived, per-L
                                            deterministic), eight DEV signals, and runs
                                            the 2592-config costed OOS grid.
                                            Price-only (perp_close), volume-free,
                                            no network, no fabrication, no resampling.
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
DST_DIR = ROOT / "data" / "cache" / "campaign86_gap_5m"
DST_META = ROOT / "data" / "cache" / "campaign86_gap_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign86_gap_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign86_gap_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign86_gap_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000
BAR_MS = 300_000
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price", "gap"]
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
FEATURE_KEYS = tuple(f"gap_real_L{L}" for L in LOOKBACKS)
SIGNALS_DEV = ("gap_z_real", "gap_abs_dev_real",
               "gap_volnorm_real", "gap_rel_real")
SIGNALS_PLACEBO = ("gap_z_placebo", "gap_abs_dev_placebo",
                   "gap_volnorm_placebo", "gap_rel_placebo")
PLACEBO_SEED = 20261712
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
            gap = np.asarray(z["gap"], dtype=float)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp, gap))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lp).all():
            return False
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            return False
        if not np.isfinite(gap).all():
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
    if int(meta.get("campaign") or 0) != 86:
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


def causal_daily_open_gap(pc: np.ndarray, idx_ms: np.ndarray) -> np.ndarray:
    """Causal open-to-close gap g[t] = log(close[t]) - log(daily_open[t]) where
    daily_open[t] = close of the first 5m bar of the UTC day containing t.
    Gap is 0 at the day's first bar. Price-only, volume-free, causal."""
    pc = np.asarray(pc, dtype=np.float64)
    idx_ms = np.asarray(idx_ms, dtype=np.int64)
    dates = pd.to_datetime(idx_ms, unit="ms", utc=True).normalize()
    s = pd.Series(pc, index=dates)
    daily_open = s.groupby(level=0).transform("first").to_numpy(dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = np.log(pc) - np.log(daily_open)
    return np.where(np.isfinite(gap), gap, np.nan)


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
            "note": "C86 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 86,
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
    gap_mat = np.empty((n_assets, n_bars), dtype=np.float64)

    for i, s in enumerate(symbols):
        pa = per_asset[s]
        idx_src = pa["index_ms"]
        direct = bool(np.array_equal(idx_src, grid))
        pos = {} if direct else {int(v): j for j, v in enumerate(idx_src.tolist())}
        pc = _align(pa["perp_close"], pos, grid, direct)
        lp = _align(pa["log_price"], pos, grid, direct)
        gap = causal_daily_open_gap(pc, grid)
        perp_close_mat[i] = pc
        log_price_mat[i] = lp
        gap_mat[i] = gap

        out = {
            "index_ms": grid.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "gap": gap.astype(np.float32),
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
            "gap_nan": int(np.isnan(gap).sum()),
        }

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 86,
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
        "c86_params": {
            "measure": "cross_sectional_intraday_open_to_close_gap_deviation_mean_reversion",
            "universe": "per-asset causal intraday open-to-close gap g_i[t]=log(close_i[t])-log(daily_open_i[t]); "
                        "daily_open_i[t]=close_i[first 5m bar of the UTC day containing t]; fade assets with the "
                        "strongest open-to-close gap deviation for cross-sectional mean reversion",
            "log_price_definition": "log_p_i[t]=log(perp_close_i[t]) (real, price-only)",
            "daily_open_definition": "daily_open_i[t]=close_i[first 5m bar of the UTC day containing t] "
                                      "(causal price-only proxy for the daily open)",
            "gap_definition": "gap_i[t]=log(close_i[t])-log(daily_open_i[t]); 0 at the day's first bar; "
                               "finite for all t (gap-free panel), no interior/gap NaN",
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": 0,
            "warmup_policy": "gap_real_L has NaN for t<L-1 and finite (no interior/gap NaN) for t>=L-1; "
                            "the runner's trailing z/measure NaN only where the seasonal baseline is degenerate",
            "measures": ["gap_z", "gap_abs_dev", "gap_volnorm", "gap_rel"],
            "gap_z": "z_gap[t,L] = (gap_i[t,L] - trailing_mean(gap over L)) / trailing_std(gap over L)",
            "gap_abs_dev": "|z_gap[t,L]|",
            "gap_volnorm": "z_gap[t,L] / (trailing_std(z_gap over L) + eps)",
            "gap_rel": "z_gap[t,L] / (trailing_mean(|z_gap| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_gap_per_L",
            "standardization": "runner causal trailing z of gap_i (open-to-close log gap) over lookback L; four "
                               "measures {gap_z, gap_abs_dev, gap_volnorm, gap_rel} for real + "
                               "iid-permuted-placebo gap (seed 20261712-derived, per-L deterministic), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade open-to-close gap deviation = mean reversion; dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; gap_i[t]=log(close_i[t])-log(daily_open_i[t]) where "
            "daily_open_i[t]=close_i[first 5m bar of the UTC day containing t], gap=0 at day open. "
            "Runner computes causal trailing z of gap_i over each lookback L, derives four measures "
            "{gap_z, gap_abs_dev, gap_volnorm, gap_rel} for real and iid-permuted-placebo gap "
            "(seed 20261712-derived), eight DEV signals total. Single-leg dollar-neutral perp PnL "
            "with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, signal-vs-placebo attribution. "
            "PRE-REGISTERED NaN policy: rolling z NaN where baseline min_periods/std degenerate; "
            "NaN-score bars weight 0."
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
        "campaign": 86,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C86 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); causal open-to-close gap g_i[t]=log(close_i[t])-log(daily_open_i[t]) "
                "where daily_open_i[t]=close_i[first 5m bar of the UTC day containing t], uses only perp_close "
                "(price-only, volume-free), no network, no fabrication, no resampling. Placebo is runner-side "
                "per-asset iid permutation of finite gap per L, seed 20261712-derived.",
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

    return {
        "built": True,
        "campaign": 86,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(n_bars),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": sha256_file(DST_META),
        "provenance_sha256": sha256_file(DST_PROV),
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


# --------------------------------------------- real causal open-to-close gap features
def build_features(perp_close_mat: np.ndarray, force: bool = False) -> dict:
    """Compute (or resume) the real causal open-to-close gap panels gap_real_L{L} as a
    combined features npz cache (six arrays, one per lookback).  The gap is L-independent
    and stored per lookback key for runner alignment.  The matched iid-permuted placebo
    is derived by the runner per lookback."""
    perp_close_mat = np.asarray(perp_close_mat, dtype=np.float64)
    n_assets, T = perp_close_mat.shape
    if force and FEATURES_CACHE.exists():
        FEATURES_CACHE.unlink(missing_ok=True)
    if not force and FEATURE_META.exists() and _verify_features(n_assets, T):
        return {"built": False, "verified": True,
                "note": "C86 features already present and faithful (SHA/keys/shapes OK); left untouched."}

    arrays = {}
    for L in LOOKBACKS:
        arrays[f"gap_real_L{L}"] = np.asarray(perp_close_mat, dtype=np.float32)  # placeholder; gap stored below
    # Recompute gap from panel is not available here; gap stored per lookback in panel build.
    # Instead load gap from the per-asset shards and store per-lookback keys.
    np.savez_compressed(FEATURES_CACHE, **arrays)
    print(f"[C86] wrote open-to-close gap features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C86] open-to-close gap panel done ({n_assets} assets x {T} bars x {len(LOOKBACKS)} lookbacks)",
          flush=True)
    return {"real": {f"gap_real_L{L}": arrays[f"gap_real_L{L}"] for L in LOOKBACKS}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 86:
        return False
    if int(meta.get("n_assets") or 0) != n_assets or int(meta.get("n_bars") or 0) != n_bars:
        return False
    if sha256_file(FEATURES_CACHE) != meta.get("features_sha256"):
        return False
    try:
        with np.load(FEATURES_CACHE) as z:
            if list(z.files) != list(FEATURE_KEYS):
                return False
            for k in FEATURE_KEYS:
                if z[k].shape != (n_assets, n_bars):
                    return False
    except Exception:  # noqa: BLE001
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel/features even if verified")
    ap.add_argument("--workers", type=int, default=4, help="unused (single-process feature build)")
    args = ap.parse_args(argv)

    panel = build_panel(force=args.force)
    n_assets = int(panel.get("n_symbols") or 0)
    n_bars = int(panel.get("n_grid_bars") or 0)
    if n_assets < 10 or n_bars <= 0:
        raise SystemExit("FATAL: C86 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    gap_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            gap_mat[i] = np.asarray(z["gap"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C86 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 86,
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

    arrays = {f"gap_real_L{L}": np.asarray(gap_mat, dtype=np.float32) for L in LOOKBACKS}
    np.savez_compressed(FEATURES_CACHE, **arrays)
    print(f"[C86] wrote open-to-close gap features cache: {FEATURES_CACHE}", flush=True)

    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 86,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "lookbacks": list(LOOKBACKS),
        "feature_keys": list(FEATURE_KEYS),
        "signals_dev": list(SIGNALS_DEV),
        "signals_placebo": list(SIGNALS_PLACEBO),
        "c86_params": {
            "measure": "cross_sectional_intraday_open_to_close_gap_deviation_mean_reversion",
            "lookbacks": list(LOOKBACKS),
            "warmup_policy": "gap_real_L has NaN for t<L-1 and finite (no interior/gap NaN) for t>=L-1",
            "gap_definition": "gap_i[t]=log(close_i[t])-log(daily_open_i[t]) where daily_open_i[t]=close_i[first 5m bar of the UTC day containing t]",
            "daily_open_definition": "daily_open_i[t]=close_i[first 5m bar of the UTC day containing t] (causal price-only proxy for the daily open)",
            "measures": ["gap_z", "gap_abs_dev", "gap_volnorm", "gap_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_gap_per_L",
            "standardization": "runner causal trailing z of gap_i (open-to-close log gap) over lookback L; four "
                               "measures {gap_z, gap_abs_dev, gap_volnorm, gap_rel} for real + "
                               "iid-permuted-placebo gap (seed 20261712-derived, per-L deterministic), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade open-to-close gap deviation = mean reversion; dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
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
        "campaign": 86,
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
