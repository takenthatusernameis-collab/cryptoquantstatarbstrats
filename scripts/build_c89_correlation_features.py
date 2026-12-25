#!/usr/bin/env python3
"""C89 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
CORRELATION-REGIME mean-reversion inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C88)
------------------------------------------------------------------------
C89 is a cross-sectional, price-only, intraday/trailing correlation-regime
deviation mean-reversion family.  For each asset i and evaluation bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)

For every unordered pair (i,j) the trailing Pearson correlation over window L is

    corr_ij[t] = corr( r_i[t-L+1..t], r_j[t-L+1..t] )

and each asset aggregates its correlations to the other n_assets-1 names into
four causal measures:

    corr_avg[t] = mean_j!=i corr_ij[t]
    corr_min[t] = min_j!=i corr_ij[t]
    corr_max[t] = max_j!=i corr_ij[t]
    corr_std[t] = population std_j!=i corr_ij[t]

The runner z-scores each measure level against its own causal trailing ZLB
window (168h = 2016 bars), forms eight DEV signals (4 measures x {real,
iid-permuted-placebo}; placebo = per-asset iid permutation of finite log-return
values, deterministic per-asset seed), and runs the pre-registered 2592-config
costed OOS grid: 8 signals x 6 lookbacks {60,120,240,480,960,1920} x 3
rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002}
x 2 cost variants {taker,maker_blend} = 2592.

This differs from C88 time-series lag-k serial-correlation (returns + squared
returns), C87 trailing full-return dispersion, C86 downside/negative-part risk,
C85 ES/CVaR tail mean, C84 realized skew/kurt, C83 quarticity, C82 realized-
kernel vol, C81 realized vol, C80 OHLC range vol, C79 bipower variation, C78
sign-run-length, C77 lag-1 sign continuation, C76 market-model residual RETURN,
C75 linear-detrend residual, C74 range-position, C72/C73 volume skewness,
C70/C71 volume dispersion, and all quote-volume/legacy blocks.  It is price-only
(perp_close), volume-free, causal, no network, no fabrication, no resampling.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price/
log_return, computes the 24 real causal cross-sectional correlation aggregates
per asset (4 measures x 6 lookbacks) using only perp_close (price-only,
volume-free), and stores one compressed per-asset shard:

    data/cache/campaign89_correlation_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        log_return      float32 log(close[t]/close[t-1]), 0 at t=0
        corr_avg_L{...}                     float32 trailing mean pairwise corr
        corr_min_L{...}                     float32 trailing min pairwise corr
        corr_max_L{...}                     float32 trailing max pairwise corr
        corr_std_L{...}                     float32 trailing std pairwise corr
        (NaN for t<L-1, finite for t>=L-1; no interior/gap NaN)

The placebo is runner-side per-asset iid permutation of finite log_return,
seed 20261471 (per-asset deterministic seed offsets).  Total cache is under the
400 MB budget and every shard is under the 100 MB GitHub push limit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import c89_correlation_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign89_correlation_5m"
DST_META = ROOT / "data" / "cache" / "campaign89_correlation_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign89_correlation_5m.provenance.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 400_000_000
BAR_MS = 300_000
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
SIGNALS_DEV = core.REAL_SIGNALS
SIGNALS_PLACEBO = core.PLACEBO_SIGNALS
PLACEBO_SEED = core.PLACEBO_SEED
N_MEASURES = len(MEASURES)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            expected = {"index_ms", "perp_close", "log_price", "log_return",
                        *FEATURE_KEYS}
            if set(z.files) != expected:
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            lr = np.asarray(z["log_return"], dtype=float)
            n = len(idx)
            if not (n > 0 and all(len(a) == n for a in (pc, lp, lr))):
                return False
            if not (np.isfinite(pc).all() and (pc > 0).all()):
                return False
            if not np.isfinite(lp).all():
                return False
            if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
                return False
            if not np.isfinite(lr).all():
                return False
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=float)
                if arr.shape != (n,):
                    return False
                # correlation warm-up is L-1 (no lag); finite after.
                L = int(k.rsplit("_L", 1)[1])
                if np.isnan(arr[:L - 1]).all() is False:
                    return False
                if np.isnan(arr[L - 1:]).any():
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
    if int(meta.get("campaign") or 0) != 89:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        return False
    if list(meta.get("symbols") or []) != list(symbols):
        return False
    shard_sha_meta = meta.get("shard_sha256") or {}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        return False
    shard_bytes_meta = meta.get("shard_bytes") or {}
    for s in symbols:
        sp = DST_DIR / f"{s}.npz"
        if not sp.exists():
            return False
        if core.sha256_file(sp) != shard_sha_meta.get(s):
            return False
        if sp.stat().st_size != int(shard_bytes_meta.get(s, -1)):
            return False
        if not _content_ok(sp):
            return False
    return True


def _build_one(args: tuple) -> dict:
    sym, dst_path, src_sha, src_bytes = args
    sp = SRC_DIR / f"{sym}.npz"
    with np.load(sp) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
    if not (np.isfinite(pc).all() and (pc > 0).all()):
        raise SystemExit(f"FATAL: C89 source perp_close non-finite/non-positive for {sym}")
    if not np.isfinite(lp).all():
        raise SystemExit(f"FATAL: C89 source log_price non-finite for {sym}")
    if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
        raise SystemExit(f"FATAL: C89 source log_price != log(perp_close) for {sym}")
    lr = np.empty_like(pc)
    lr[0] = 0.0
    lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
    if not np.isfinite(lr).all():
        raise SystemExit(f"FATAL: C89 derived log_return non-finite for {sym}")
    return {
        "symbol": sym,
        "idx": idx,
        "perp_close": pc.astype(np.float32),
        "log_price": lp.astype(np.float64),
        "log_return": lr.astype(np.float32),
        "source_sha256": src_sha,
        "source_bytes": int(src_bytes),
        "perp_close_nan": int(np.isnan(pc).sum()),
        "log_price_nan": int(np.isnan(lp).sum()),
        "log_return_nan": int(np.isnan(lr).sum()),
    }


def build_panel(force: bool = False) -> dict:
    if not SRC_META.exists():
        raise SystemExit(f"FATAL: C70 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = core.sha256_file(SRC_META)
    shard_sha_meta = src.get("shard_sha256") or {}
    shard_bytes_meta = src.get("shard_bytes") or {}
    symbols = list(src.get("symbols") or [])
    if len(symbols) < 10:
        raise SystemExit(f"FATAL: need >= 10 symbols, got {len(symbols)}")

    # verify source shards and common grid, load full return matrix
    per_asset: dict[str, dict] = {}
    grid_sets: list[set] = []
    for s in symbols:
        sp = SRC_DIR / f"{s}.npz"
        if not sp.exists():
            raise SystemExit(f"FATAL: source shard missing: {sp}")
        actual = core.sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            raise SystemExit(f"FATAL: source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: source log_price non-finite for {s}")
        per_asset[s] = {"index_ms": idx, "perp_close": pc, "log_price": lp}
        grid_sets.append(set(idx.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        raise SystemExit("FATAL: empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != BAR_MS:
            raise SystemExit("FATAL: common grid is not uniformly 5m")
    if len(grid) != int(src.get("n_grid_bars") or -1):
        raise SystemExit(f"FATAL: common grid {len(grid)} != C70 n_grid_bars "
                         f"{src.get('n_grid_bars')}")

    if DST_DIR.exists() and not force and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C89 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 89,
            "part": "panel_build",
            "symbols": symbols,
            "n_symbols": len(symbols),
            "n_grid_bars": int(len(grid)),
            "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
            "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
            "meta_sha256": core.sha256_file(DST_META),
            "provenance_sha256": core.sha256_file(DST_PROV),
            "manifest_sha256": meta.get("manifest_sha256"),
            "source_meta_sha256": src_sha,
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }

    # build the aligned log-return matrix (n_assets, n_bars) in symbol order
    log_returns = np.empty((len(symbols), len(grid)), dtype=np.float64)
    closes = np.empty((len(symbols), len(grid)), dtype=np.float64)
    log_prices = np.empty((len(symbols), len(grid)), dtype=np.float64)
    pos = {int(g): k for k, g in enumerate(grid.tolist())}
    for i, s in enumerate(symbols):
        d = per_asset[s]
        if not np.array_equal(d["index_ms"], grid):
            # align via position map (source is the same grid; this is a guard)
            j = np.array([pos[int(g)] for g in d["index_ms"]], dtype=np.int64)
            closes[i] = d["perp_close"][j]
            log_prices[i] = d["log_price"][j]
        else:
            closes[i] = d["perp_close"]
            log_prices[i] = d["log_price"]
        lr = np.empty_like(closes[i])
        lr[0] = 0.0
        lr[1:] = np.log(closes[i, 1:]) - np.log(closes[i, :-1])
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C89 aligned log_return non-finite for {s}")
        log_returns[i] = lr

    DST_DIR.mkdir(parents=True, exist_ok=True)

    # compute features per L for the full cross-section, then write shards
    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.rolling_corr_features(log_returns, L)
        for i, s in enumerate(symbols):
            for m in MEASURES:
                feat_store[s][f"{m}_L{L}"] = feats[m][i].astype(np.float32)
        print(f"[C89] computed {len(MEASURES)} measures x L={L}", flush=True)

    shard_sha256: dict[str, str] = {}
    shard_bytes: dict[str, int] = {}
    per_symbol_prov: dict[str, dict] = {}
    total = 0
    max_shard = 0
    for i, s in enumerate(symbols):
        d = per_asset[s]
        idx = d["index_ms"]
        pc = d["perp_close"]
        lp = d["log_price"]
        # align to the common grid (identity for the verified C70 grid)
        if not np.array_equal(idx, grid):
            j = np.array([pos[int(g)] for g in idx], dtype=np.int64)
            idx = idx[j]
            pc = pc[j]
            lp = lp[j]
        lr = np.empty_like(pc)
        lr[0] = 0.0
        lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        out = {
            "index_ms": idx.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "log_return": lr.astype(np.float32),
            **feat_store[s],
        }
        dst = DST_DIR / f"{s}.npz"
        np.savez_compressed(dst, **out)
        b = dst.read_bytes()
        shard_sha256[s] = core.sha256_bytes(b)
        shard_bytes[s] = int(len(b))
        total += int(len(b))
        max_shard = max(max_shard, int(len(b)))
        per_symbol_prov[s] = {
            "n_bars": int(len(idx)),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": shard_sha256[s],
            "shard_bytes": int(len(b)),
            "source": "campaign70_tailrisk_5m (perp_close/log_price)",
            "source_sha256": shard_sha_meta.get(s),
            "source_bytes": int(shard_bytes_meta.get(s, -1)),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_price_nan": int(np.isnan(lp).sum()),
            "log_return_nan": int(np.isnan(lr).sum()),
            "feature_nan_total": int(sum(np.isnan(feat_store[s][k]).sum()
                                        for k in FEATURE_KEYS)),
            "warmup_policy": "correlation_L has NaN for t<L-1 and finite for "
                            "t>=L-1; no interior/gap NaN",
        }
        print(f"[C89] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 89,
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
        "n_grid_bars": int(len(grid)),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c70_perp_5m_bars",
        "fields": ["index_ms", "perp_close", "log_price", "log_return", *FEATURE_KEYS],
        "storage": "per_asset_compressed_float32_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "n_buckets_tod_dow": core.N_BUCKETS,
        "c89_params": {
            "measure": "price_only_cross_sectional_correlation_regime_mean_reversion",
            "universe": "per-asset causal trailing cross-sectional pairwise-correlation "
                        "aggregates (mean/min/max/std over peers) deviation; fade strongest "
                        "positive deviation SHORT and strongest negative LONG",
            "log_return_definition": "log_return_i[t]=log(perp_close_i[t]/perp_close_i[t-1]); "
                                    "0 at t=0; real, price-only, volume-free",
            "correlation_definitions": {
                "corr_avg": "mean over j!=i of trailing Pearson corr(r_i, r_j) over L",
                "corr_min": "min over j!=i of trailing Pearson corr(r_i, r_j) over L",
                "corr_max": "max over j!=i of trailing Pearson corr(r_i, r_j) over L",
                "corr_std": "population std over j!=i of trailing Pearson corr(r_i, r_j) over L",
            },
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": 0,
            "warmup_policy": "correlation_L has NaN for t<L-1 and finite for t>=L-1; "
                            "no interior/gap NaN; runner z-score NaN where the trailing "
                            "ZLB baseline min_periods/std degenerate",
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_log_return",
            "standardization": "runner causal trailing z of each correlation-aggregate "
                               "measure level over ZLB_BARS=2016 (168h at 5m); eight DEV "
                               "signals; rank-based cross-sectional tercile positions; "
                               "fade short top/long bottom; dollar-neutral; costs on "
                               "turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
            "zlb_bars": core.ZLB_BARS,
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; 24 causal trailing cross-sectional pairwise-correlation aggregate arrays "
            "(4 measures x 6 lookbacks) float32, NaN only for t<L-1. Runner derives trailing "
            "z over ZLB_BARS and builds real + iid-permuted-placebo signals (seed 20261471, "
            "per-asset deterministic offsets), eight DEV signals, and runs the 2592-config "
            "costed OOS grid. Single-leg dollar-neutral perp PnL with costs on turnover. "
            "Gates: cost slices {0,5,10,20,40}bps, exposure, OOS net beats B&H on WF "
            "12/3/3 test windows; fail-closed. "
            "PRE-REGISTERED NaN policy: correlation NaN only for t<L-1; runner z NaN where "
            "baseline degenerate; NaN-score bars weight 0."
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
        "campaign": 89,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C89 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close); log_return=log(close[t]/close[t-1]), 0 at t=0). "
                "Computes 24 causal trailing cross-sectional pairwise-correlation aggregate "
                "arrays per asset (4 measures x 6 lookbacks) using only perp_close (price-only, "
                "volume-free), no network, no fabrication, no resampling. Placebo is runner-side "
                "per-asset iid permutation of finite log_return, seed 20261471.",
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
    prov["meta_sha256"] = core.sha256_file(DST_META)
    prov["provenance_sha256"] = core.sha256_bytes(json.dumps(prov, indent=2).encode())
    DST_PROV.write_text(json.dumps(prov, indent=2) + "\n")

    return {
        "built": True,
        "campaign": 89,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(len(grid)),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": core.sha256_file(DST_META),
        "provenance_sha256": core.sha256_file(DST_PROV),
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel even if verified")
    args = ap.parse_args(argv)
    panel = build_panel(force=args.force)
    print(json.dumps(panel, indent=2, default=core.jdefault))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())