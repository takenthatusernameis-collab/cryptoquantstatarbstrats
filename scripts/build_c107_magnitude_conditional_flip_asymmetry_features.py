#!/usr/bin/env python3
"""C107 feature build -- real USDT-M linear perp price-only MAGNITUDE-
CONDITIONED SIGN-REVERSAL ASYMMETRY DISPERSION SHOCK MEAN REVERSION inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C106)
------------------------------------------------------------------------
C107 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For each
asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.

Prior-bar magnitude regime g_i[u] = 1{|r_i[u]| > causal trailing median of
|r_i| over [u-W+1, u]} with W=24 and min_periods=8 (g=0 when the median is
insufficient/NaN); equivalently g_i[t-1] = 1{|r_i[t-1]| > median(|r_i| over
[t-W, t-1])} with W=24 and min_periods=8.

For each outer lookback L in {60,120,240,480,960,1920}, over [t-L+1, t] with
t>=L:
    flip_t = 1{s_i[t] != s_i[t-1]}
    F_hi_i,t = sum(flip_t * g_i[tau-1]) / sum(g_i[tau-1])
    F_lo_i,t = sum(flip_t * (1-g_i[tau-1])) / sum(1-g_i[tau-1])
    denom==0 -> 0.0
Four measures: mag_flip_diff_L=F_hi-F_lo;
mag_flip_logratio_L=log((F_hi+eps)/(F_lo+eps));
mag_flip_absdiff_L=|F_hi-F_lo|; mag_flip_high_L=F_hi.
Higher measure => fade extremity (SHORT high / LONG low, dollar-neutral,
relative-value).  Per bar: cross-sectional z across 10 assets, then causal
trailing z over ZLB=2016 bars; NaN-score bars flat.  Eight DEV signals = 4
measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of
finite r_i (seed 20261735, per-asset offsets), preserving marginal/NaN pattern
and destroying serial/magnitude-regime structure.  The runner runs the 2592-config
costed OOS grid.  Single-leg dollar-neutral perp PnL with costs on turnover.

Distinctness: C103 is the sign-REVERSAL probability P(flip|prev sign)
unconditional on magnitude; C106 is trailing dispersion of four UNCONDITIONAL
sign-transition SHARES; C104 is the level sign-count imbalance; C105 its
trailing dispersion; C101/C102 are sign-conditioned return-value
autocorrelations; C100 is turning-point/run-length rate; C126 is sign-run
length.  C107 conditions the flip probability on the PRIOR BAR's |return|
magnitude regime (above/below trailing median) and uses the high-vs-low
magnitude reversal-probability difference/logratio/absdiff/high level -- a
magnitude-conditioned reversal asymmetry, not a sign-conditioned probability and
not an unconditional transition-share dispersion.  NOT the legacy Kaufman ER
C107, NOT overnight-intraday C108, NOT CUSUM C109, NOT C101-C106, NOT
volume/entropy/fractal/other reserved families.  real_data_only=true;
fabricated_data=false.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives raw log-returns,
computes the 24 causal magnitude-conditioned sign-reversal asymmetry measure
arrays per asset (4 measures x 6 lookbacks) using only perp_close (price-only,
volume-free), and writes one compressed per-asset shard:

    data/cache/campaign107_magnitude_conditional_flip_asymmetry_5m/<SYM>.npz
        index_ms            int64   common 5m grid (ms)
        perp_close          float32 real 5m kline close (execution price)
        log_price           float64 log(perp_close) (real, price-only)
        log_return          float32 log(close[t]/close[t-1]), 0 at t=0
        {mag_flip_diff,mag_flip_logratio,mag_flip_absdiff,mag_flip_high}_L{L}
                            float32, NaN only for t<L, finite (possibly 0.0)
                            for t>=L, no interior/gap NaN

Total cache is under the 400 MB budget and every shard is under the 100 MB
GitHub push limit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import c107_magnitude_conditional_flip_asymmetry_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m"
DST_META = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m.provenance.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 400_000_000
BAR_MS = 300_000
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
W_BASE = core.W_BASE
MIN_PERIODS_MEDIAN = core.MIN_PERIODS_MEDIAN
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
SIGNALS_DEV = core.REAL_SIGNALS
SIGNALS_PLACEBO = core.PLACEBO_SIGNALS
PLACEBO_SEED = core.PLACEBO_SEED
XS_EPS = core.XS_EPS
N_MEASURES = len(MEASURES)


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
                L = int(k.rsplit("_L", 1)[1])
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
    if int(meta.get("campaign") or 0) != 107:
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
    sym, src_sha, src_bytes = args
    sp = SRC_DIR / f"{sym}.npz"
    with np.load(sp) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
    if not (np.isfinite(pc).all() and (pc > 0).all()):
        raise SystemExit(f"FATAL: C107 source perp_close non-finite/non-positive for {sym}")
    if not np.isfinite(lp).all():
        raise SystemExit(f"FATAL: C107 source log_price non-finite for {sym}")
    if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
        raise SystemExit(f"FATAL: C107 source log_price != log(perp_close) for {sym}")
    lr = np.empty_like(pc)
    lr[0] = 0.0
    lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
    if not np.isfinite(lr).all():
        raise SystemExit(f"FATAL: C107 derived log_return non-finite for {sym}")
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
            "note": "C107 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 107,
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

    # aligned raw log-return matrix (n_assets, n_bars) in symbol order
    log_returns = np.empty((len(symbols), len(grid)), dtype=np.float64)
    closes = np.empty((len(symbols), len(grid)), dtype=np.float64)
    log_prices = np.empty((len(symbols), len(grid)), dtype=np.float64)
    pos = {int(g): k for k, g in enumerate(grid.tolist())}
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
            raise SystemExit(f"FATAL: C107 aligned log_return non-finite for {s}")
        log_returns[i] = lr

    # measure panels per L from the raw returns (NO beta/residual/moments)
    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.magnitude_conditional_flip_measures_from_r(
            log_returns.astype(np.float32).astype(np.float64), int(L))
        for i, s in enumerate(symbols):
            for m in MEASURES:
                feat_store[s][f"{m}_L{L}"] = feats[m][i].astype(np.float32)
        print(f"[C107] computed {len(MEASURES)} measures x L={L}", flush=True)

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
            raise SystemExit(f"FATAL: C107 aligned log_return mismatch for {s}")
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
            "warmup_policy": "g uses W=24 trailing |return| median with "
                             "min_periods=8 (g=0 when insufficient); each "
                             "mag_flip_*_L{L} is NaN for t<L and finite (possibly "
                             "0.0) for t>=L; no interior/gap NaN on the gap-free "
                             "panel",
        }
        print(f"[C107] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    if max_shard >= PUSH_LIMIT_BYTES or total >= CACHE_BUDGET_BYTES:
        raise SystemExit(f"FATAL: C107 cache budget exceeded (max {max_shard} / "
                         f"total {total} bytes)")

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 107,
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
        "c107_params": {
            "magnitude_window_bars": W_BASE,
            "magnitude_min_periods": MIN_PERIODS_MEDIAN,
            "sign_reversal_window_equals_outer_lookback": True,
            "inner_base_window_bars": 0,
            "measure": "price_only_cross_sectional_magnitude_conditioned_sign_reversal_asymmetry_dispersion_shock_mean_reversion",
            "universe": "per-asset causal raw-return prior-bar magnitude regime g_i[u]=1{|r_i[u]| > trailing median |r_i| over [u-W+1,u]} with W=24/min_periods=8; per outer lookback L, flip_t=1{s_t!=s_{t-1}} over [t-L+1,t], F_hi=sum(flip*g_prev)/sum(g_prev), F_lo=sum(flip*(1-g_prev))/sum(1-g_prev), denom==0 -> 0; four measures diff/logratio/absdiff/high; SHORT high-measure / LONG low-measure; higher measure => fade extremity; no beta, no residual, no moment power, no median/MAD deviation, no turning-point/run-length statistic, not a sign-conditioned probability and not an unconditional transition-share dispersion",
            "log_return_definition": "log_return_i[t]=log(perp_close_i[t]/perp_close_i[t-1]); 0 at t=0; real, price-only, volume-free",
            "beta": "none (raw returns, no market hedge, no residual)",
            "sign_state": "s_i[t]=sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0",
            "magnitude_regime": "g_i[u]=1{|r_i[u]| > causal trailing median of |r_i| over [u-W+1,u]} with W=24 and min_periods=8; g=0 when the median is NaN/insufficient; g_i[t-1] is the prior-bar regime used in F_hi/F_lo",
            "flip_definition": "flip_t=1{s_i[t]!=s_i[t-1]} for t>=1 (sign state incl. 0)",
            "measure_definitions": {
                "mag_flip_diff_L": "F_hi - F_lo over [t-L+1,t]",
                "mag_flip_logratio_L": "log((F_hi+eps)/(F_lo+eps)) over [t-L+1,t]",
                "mag_flip_absdiff_L": "|F_hi - F_lo| over [t-L+1,t]",
                "mag_flip_high_L": "F_hi over [t-L+1,t]",
            },
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": max(LOOKBACKS),
            "warmup_policy": "g is finite/defined from the min_periods=8 median window (full W=24 window from t>W); each mag_flip_*_L{L} is NaN for t<L and finite (possibly 0.0) for t>=L; no interior/gap NaN on the real panel",
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "xsd_eps": XS_EPS,
            "placebo": "runner_per_asset_iid_permute_of_finite_log_return",
            "standardization": "runner per-bar cross-sectional z of each magnitude-conditioned measure across the 10 assets, then causal trailing z over ZLB_BARS=2016 (168h at 5m); eight DEV signals (4 measures x dev/placebo); rank-based cross-sectional tercile positions; fade short top/long bottom; dollar-neutral; costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
            "zlb_bars": core.ZLB_BARS,
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; 24 causal magnitude-conditioned sign-reversal asymmetry measure arrays "
            "(4 measures x 6 lookbacks) float32, NaN only for t<L.  For each L, over "
            "[t-L+1,t]: flip_t=1{s_t!=s_{t-1}}; g_prev=g[t-1] with g[u]=1{|r[u]| > trailing "
            "median |r| over [u-W+1,u]} (W=24, min_periods=8); F_hi=sum(flip*g_prev)/sum(g_prev); "
            "F_lo=sum(flip*(1-g_prev))/sum(1-g_prev); denom==0 -> 0.  mag_flip_diff=F_hi-F_lo; "
            "mag_flip_logratio=log((F_hi+eps)/(F_lo+eps)); mag_flip_absdiff=|F_hi-F_lo|; "
            "mag_flip_high=F_hi.  This is a magnitude-conditioned reversal asymmetry, not a "
            "sign-conditioned probability (C103), not a transition-share dispersion (C106), "
            "not a level imbalance (C104), not its dispersion (C105), not return-value "
            "autocorrelation (C101/C102), and not a turning-point/run-length rate (C100).  "
            "Runner applies a per-bar cross-sectional z across the 10 assets and a causal "
            "trailing z over ZLB_BARS=2016 (168h at 5m), then builds real + "
            "iid-permuted-placebo signals (seed 20261735), eight DEV signals, and runs the "
            "2592-config costed OOS grid.  Single-leg dollar-neutral perp PnL with costs on "
            "turnover.  Gates: cost slices {0,5,10,20,40}bps, exposure, OOS net beats B&H on "
            "WF 12/3/3 test windows; fail-closed.  PRE-REGISTERED NaN policy: measures NaN "
            "only for t<L; runner z NaN where baseline degenerate; NaN-score bars weight 0."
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
        "campaign": 107,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C70 USDT-M 5m perp_close/log_price derivation)",
        "note": "C107 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close); log_return=log(close[t]/close[t-1]), 0 at t=0). "
                "Computes 24 causal magnitude-conditioned sign-reversal asymmetry measure arrays "
                "per asset (4 measures x 6 lookbacks) using only perp_close (price-only, "
                "volume-free), no network, no fabrication, no resampling.  For each L, over "
                "[t-L+1,t]: flip_t=1{s_t!=s_{t-1}}; g_prev=g[t-1] with "
                "g[u]=1{|r[u]| > causal trailing median |r| over [u-W+1,u]} (W=24, "
                "min_periods=8, g=0 when insufficient); F_hi=sum(flip*g_prev)/sum(g_prev); "
                "F_lo=sum(flip*(1-g_prev))/sum(1-g_prev); denom==0 -> 0.  mag_flip_diff=F_hi-F_lo; "
                "mag_flip_logratio=log((F_hi+eps)/(F_lo+eps)); mag_flip_absdiff=|F_hi-F_lo|; "
                "mag_flip_high=F_hi.  Higher measure => fade extremity (SHORT high / LONG low).  Placebo is runner-side recomputation from an "
                "iid-permuted raw-return matrix (seed 20261735) with per-bar "
                "cross-sectional z and the same trailing z.",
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
        "campaign": 107,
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