#!/usr/bin/env python3
"""C108 feature build -- real USDT-M linear perp price-only OVERNIGHT-INTRADAY
RETURN-DIVERGENCE-RANK SHOCK MEAN REVERSION inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C107)
------------------------------------------------------------------------
C108 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  Day
boundary per asset from index_ms (UTC midnight): a new UTC day starts when the
UTC date of index_ms[t] differs from index_ms[t-1].  Per day d per asset i:

    o_d  = close of first bar of day d   (log-price level)
    c_d  = close of last bar of day d
    cprev_d = close of last bar of day d-1 (day 0: cprev_0 = o_0 -> overnight_0 = 0)
    overnight_d = log(o_d / cprev_d)
    intraday_d  = log(c_d / o_d)
    divergence_d = intraday_d - overnight_d

overnight / intraday / divergence assigned to every 5m bar of their day.
NO beta, NO market hedge, NO residual, NO volume (distinct from C90-C107 and
the legacy C108 OIRD open/high/low family).  Four measures:

    m1 = divergence
    m2 = |divergence|
    m3 = intraday (signed)
    m4 = overnight (signed)

For each outer lookback L in {60,120,240,480,960,1920}:

    s_i[t] = causal trailing mean of the measure over [t-L+1, t]
             (NaN only for t < L; finite for t >= L)

Cross-sectional rank of assets by s_i[t] each bar; rank_z_i[t] = cross-sectional
z of the rank across the 10 assets.  D(t) = mean(s of top FRAC tercile) -
mean(s of bottom FRAC tercile), FRAC = 1/3.  oir_z(t) = causal trailing z of D
over ZLB = 2016 bars.  sign(t) = +1 if oir_z(t) >= ENTRY_Z (=1.0), -1 if
oir_z(t) <= -ENTRY_Z, else flat.  score_i[t] = sign(t) * rank_z_i[t] when active
else NaN; fade extremity (SHORT top tercile / LONG bottom tercile) on +gate, flip
direction on -gate, flat otherwise.  Eight DEV signals = 4 measures x {real,
iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed
20261735, per-asset offsets).  The runner runs the pre-registered 2592-config
costed OOS grid.  Single-leg dollar-neutral perp PnL with costs on turnover.

Distinctness: C107 = magnitude-conditioned sign-reversal asymmetry.  C108 =
close-only session-boundary overnight/intraday divergence rank shock MR.
NOT legacy_c108_OIRD (true open/high/low div_cc, WF 720/168/168, campaign290
lineage), NOT C101-C107, NOT C109/CUSUM, NOT volume/entropy/fractal.
real_data_only=true; fabricated_data=false.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives log-returns and the
close-only overnight/intraday divergence measures, computes the trailing-mean
panel per measure per lookback (4 measures x 6 lookbacks) using only perp_close
/log_price (price-only, volume-free), and writes one compressed per-asset shard:

    data/cache/campaign108_overnight_intraday_divergence_rank_shock_5m/<SYM>.npz
        index_ms            int64   common 5m grid (ms)
        perp_close          float32 real 5m kline close (execution price)
        log_price           float64 log(perp_close) (real, price-only)
        log_return          float32 log(close[t]/close[t-1]), 0 at t=0
        {divergence,abs_divergence,intraday,overnight}_L{L}
                            float32, NaN only for t<L, finite for t>=L

Total cache under the 400 MB budget; every shard under the 100 MB GitHub push
limit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import c108_overnight_intraday_divergence_rank_shock_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign108_overnight_intraday_divergence_rank_shock_5m"
DST_META = ROOT / "data" / "cache" / "campaign108_overnight_intraday_divergence_rank_shock_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign108_overnight_intraday_divergence_rank_shock_5m.provenance.json"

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
XS_EPS = core.XS_EPS
ENTRY_Z = core.ENTRY_Z
ZLB_BARS = core.ZLB_BARS
FRAC = core.FRAC


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            expected = {"index_ms", "perp_close", "log_price", "log_return", *FEATURE_KEYS}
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
            if not np.isfinite(lp).all() or not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
                return False
            if not np.isfinite(lr).all():
                return False
            ref_lr = np.empty_like(lr)
            ref_lr[0] = 0.0
            ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
            if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
                return False
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=float)
                if arr.shape != (n,):
                    return False
                m, L = k.rsplit("_L", 1)
                L = int(L)
                warmup = L
                if not np.isnan(arr[:warmup]).all():
                    return False
                if np.isnan(arr[warmup:]).any():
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
    if int(meta.get("campaign") or 0) != 108:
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


def _build_one(sym: str):
    sp = SRC_DIR / f"{sym}.npz"
    with np.load(sp) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
    if not (np.isfinite(pc).all() and (pc > 0).all()):
        raise SystemExit(f"FATAL: C108 source perp_close non-finite/non-positive for {sym}")
    if not np.isfinite(lp).all():
        raise SystemExit(f"FATAL: C108 source log_price non-finite for {sym}")
    if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
        raise SystemExit(f"FATAL: C108 source log_price != log(perp_close) for {sym}")
    lr = np.empty_like(pc)
    lr[0] = 0.0
    lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
    if not np.isfinite(lr).all():
        raise SystemExit(f"FATAL: C108 derived log_return non-finite for {sym}")
    return {
        "symbol": sym,
        "idx": idx,
        "perp_close": pc.astype(np.float32),
        "log_price": lp.astype(np.float64),
        "log_return": lr.astype(np.float32),
        "source_sha256": core.sha256_file(sp),
        "source_bytes": int(sp.stat().st_size),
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
            idx = np.asarray(z["index_ms"], dtype=np.int64)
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
            "note": "C108 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 108,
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

    pos = {int(g): k for k, g in enumerate(grid.tolist())}
    log_returns = np.empty((len(symbols), len(grid)), dtype=np.float64)
    closes = np.empty((len(symbols), len(grid)), dtype=np.float64)
    log_prices = np.empty((len(symbols), len(grid)), dtype=np.float64)
    for i, s in enumerate(symbols):
        d = per_asset[s]
        if not np.array_equal(d["index_ms"], grid):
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
            raise SystemExit(f"FATAL: C108 aligned log_return non-finite for {s}")
        log_returns[i] = lr

    # measure trailing-mean panels per (measure, L) from log_prices (price-only)
    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        for m in MEASURES:
            panels = np.empty((len(symbols), len(grid)), dtype=np.float64)
            for i, s in enumerate(symbols):
                panels[i] = core.measure_trailing_panel(log_prices, grid, m, int(L))
            for i, s in enumerate(symbols):
                feat_store[s][f"{m}_L{L}"] = panels[i].astype(np.float32)
        print(f"[C108] computed {len(MEASURES)} measure trailing-panels x L={L}", flush=True)

    DST_DIR.mkdir(parents=True, exist_ok=True)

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
        if not np.array_equal(idx, grid):
            j = np.array([pos[int(g)] for g in idx], dtype=np.int64)
            idx = idx[j]
            pc = pc[j]
            lp = lp[j]
        lr = np.empty_like(pc)
        lr[0] = 0.0
        lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        lr32 = log_returns[i].astype(np.float32)
        if not np.array_equal(lr32, lr.astype(np.float32)):
            raise SystemExit(f"FATAL: C108 aligned log_return mismatch for {s}")
        out = {
            "index_ms": idx.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "log_return": lr32,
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
            "warmup_policy": "each measure trailing mean is NaN for t<L and finite "
                             "for t>=L; day-0 overnight gap = 0 (no prior close); "
                             "no interior/gap NaN on the gap-free panel",
        }
        print(f"[C108] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    if max_shard >= PUSH_LIMIT_BYTES or total >= CACHE_BUDGET_BYTES:
        raise SystemExit(f"FATAL: C108 cache budget exceeded (max {max_shard} / "
                         f"total {total} bytes)")

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 108,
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
        "c108_params": {
            "measure": "price_only_overnight_intraday_return_divergence_rank_shock_mean_reversion",
            "universe": "per-asset close-only overnight/intraday divergence from daily session "
                        "boundaries on perp_close/log_price (price-only, volume-free)",
            "day_boundary": "new UTC day when UTC date of index_ms changes vs previous bar; "
                            "o_d=log close of first bar of day d; c_d=log close of last bar of day d; "
                            "cprev_d=log close of last bar of day d-1 (day0 cprev_0=o_0 -> overnight_0=0); "
                            "overnight_d=log(o_d/cprev_d); intraday_d=log(c_d/o_d); "
                            "divergence_d=intraday_d-overnight_d; assigned to every 5m bar of day d",
            "measures": {
                "divergence": "intraday - overnight",
                "abs_divergence": "|divergence|",
                "intraday": "log(c_d/o_d) (signed)",
                "overnight": "log(o_d/cprev_d) (signed)",
            },
            "lookbacks": list(LOOKBACKS),
            "trailing_mean": "s_i[t] = mean of the measure over [t-L+1, t]; NaN for t<L, finite for t>=L",
            "rank_z": "cross-sectional z of cross-sectional rank of s_i[t] across the 10 assets each bar",
            "D": "mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile), FRAC=1/3 (n_side=3)",
            "oir_z": "causal trailing z of D over ZLB_BARS=2016 (168h at 5m)",
            "gate": "sign(t)=+1 if oir_z(t)>=ENTRY_Z=1.0; -1 if oir_z(t)<=-ENTRY_Z; else 0 (flat)",
            "score": "score_i[t]=sign(t)*rank_z_i[t] when active else NaN; fade extremity (short top "
                     "tercile / long bottom tercile) on +gate, flip direction on -gate; positions "
                     "shifted t->t+1, rebalanced every H bars",
            "signals": "4 measures x {real, iid-permuted-placebo} = 8 DEV signals",
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner per-asset iid permute of finite log_return",
            "eps": XS_EPS,
            "entry_z": ENTRY_Z,
            "frac": FRAC,
            "zlb_bars": ZLB_BARS,
            "lookbacks": list(LOOKBACKS),
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; 24 trailing-mean measure arrays (4 measures x 6 lookbacks) float32, NaN only "
            "for t<L.  Measures from daily session boundaries: overnight_d=log(o_d/cprev_d), "
            "intraday_d=log(c_d/o_d), divergence_d=intraday_d-overnight_d, abs_divergence=|divergence|; "
            "day-0 overnight gap = 0.  Runner applies per-bar cross-sectional rank -> z, then D = "
            "top-tercile mean s minus bottom-tercile mean s (FRAC=1/3), then causal trailing z over "
            "ZLB_BARS=2016 to form oir_z; gate sign=+1 if oir_z>=1.0, -1 if oir_z<=-1.0 else flat; "
            "score_i=sign*rank_z_i; short top tercile / long bottom tercile on +gate, flipped on -gate, "
            "flat otherwise; costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip); "
            "fail-closed: oos_edge_proven=true IFF exposure>0 AND all cost-grid slices OOS net>0 AND "
            "OOS net beats B&H on WF 12/3/3 test windows.  PRE-REGISTERED grid 4 measures x dev/placebo "
            "x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants = 2592; cost slices "
            "{0,5,10,20,40}bps; no beta, no residual, no volume, no open/high/low."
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
        "campaign": 108,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C70 USDT-M 5m perp_close/log_price derivation)",
        "note": "C108 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close); log_return=log(close[t]/close[t-1]), 0 at t=0). "
                "Computes close-only overnight/intraday divergence measures from daily UTC session "
                "boundaries and 24 trailing-mean measure arrays per asset (4 measures x 6 lookbacks) "
                "using only perp_close/log_price (price-only, volume-free), no network, no "
                "fabrication, no resampling.  Day boundary: new UTC day when UTC date of index_ms "
                "changes.  o_d=log close first bar of day, c_d=log close last bar of day, "
                "cprev_d=log close last bar of day-1 (day0 cprev_0=o_0); overnight_d=log(o_d/cprev_d), "
                "intraday_d=log(c_d/o_d), divergence_d=intraday_d-overnight_d.  Per measure m and "
                "lookback L, s_i[t]=trailing mean of m over [t-L+1,t] (NaN t<L).  rank_z=cross-sectional "
                "z of rank of s; D=top-tercile mean s minus bottom-tercile mean s (FRAC=1/3); "
                "oir_z=causal trailing z of D over ZLB_BARS=2016; sign=+1 if oir_z>=1.0, -1 if oir_z<=-1.0, "
                "else flat; score_i=sign*rank_z_i; positions short top tercile/long bottom tercile on +gate, "
                "flipped on -gate, flat otherwise, shifted t->t+1, rebalanced every H bars.  Placebo is "
                "runner-side recomputation from an iid-permuted raw-return matrix (seed 20261735).",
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
        "campaign": 108,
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
