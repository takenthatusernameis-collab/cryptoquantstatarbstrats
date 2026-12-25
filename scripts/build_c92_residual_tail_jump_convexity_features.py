#!/usr/bin/env python3
"""C92 feature build -- real USDT-M linear perp price-only BETA-NEUTRAL
RESIDUAL TAIL/JUMP CONVEXITY mean-reversion inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C91)
------------------------------------------------------------------------
C92 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For each
asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    m[t]   = mean_j r_j[t]                                   (equal-weight market)
    beta_i[t] = trailing OLS beta of r_i on m over WINDOW=240 bars
                (expanding min_window=32 before a full window; undefined when
                the pair count < 32 or var(m) <= 0; undefined beta -> 0, so
                e_i = r_i with no hedge on warm-up)
    e_i[t]    = r_i[t] - beta_i[t] * m[t]                    (beta-neutral residual)

Undefined beta is treated as 0 (no hedge, e_i = r_i) so e stays causal and
finite on the warm-up; this uses no future data.  For each lookback L in
{60,120,240,480,960,1920} and trailing window [t-L+1, t]:

    sigma = sqrt(mean(e^2)) over the window                (RMS; require >0/finite)
    tail_up   = sqrt(mean(e^2 * 1{e > 2.5*sigma}))         (upside tail/jump vol)
    tail_down = sqrt(mean(e^2 * 1{e < -2.5*sigma}))        (downside tail/jump vol)
    empty side -> 0; require finite and tail_up+tail_down>0

    Degenerate fallback: if both tail sums are zero, use full up/dn residual
    vols; if sigma<=0 or all e zero -> NaN.

    rj_asym     = (tail_up - tail_down)/(tail_up + tail_down)     in [-1,1]
    rj_ratio    = log((tail_up+eps)/(tail_down+eps))
    rj_share    = tail_up^2/(tail_up^2 + tail_down^2)             in (0,1)
    rj_bar      = (tail_up - tail_down)/sqrt(tail_up^2+tail_down^2) in [-1,1]

All four are NaN for t<L-1 and finite afterwards (fallback ensures no interior/
gap NaN).  Higher = stronger positive residual tail/jump convexity /
risk-reversal shock => SHORT top / LONG bottom (fade).

The placebo is runner-side per-asset iid permutation of the finite e_i values
(seed 20261713, per-asset deterministic offsets), preserving each asset's
marginal and warm-up NaN pattern; beta/m are unchanged.  This build stores the
real e_i and the placebo e_i plus the 24 real measure panels (4 measures x 6
lookbacks); the runner recomputes the 24 placebo measure panels from
resid_e_placebo and derives all eight DEV signals.

Distinctness from frozen prior campaigns (required by the pre-registration):
C80 = raw close-to-running-peak drawdown depth; C136 = raw drawdown duration on
spot; C76 = market-model residual RETURN; C68 = cointegration/pairs residual;
C75 = linear-detrend residual; C79 = TWAP deviation; C88 = raw
serial-correlation/vol-clustering shock; C89 = cross-sectional return-
correlation regime; C90 = beta-neutral residual DRAWDOWN depth/duration/trough/
asym (residual level S, not conditional vol); C91 = beta-neutral residual FULL
up/down vol risk reversal; C151 = non-beta idio vol on older spot data;
C409 = beta-adjusted residual vol/skew (stale pre-current 1296-config lineage);
C284 = Kalman dynamic-hedge-ratio pairs (outside C1-C89, old spot pairs).  C92
is a causal BETA-NEUTRAL residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity
(up vs down extreme-return mass) on the current 10x315648 perp_close panel,
2592 configs, no seasonal dislocation.  None is a causal beta-neutral residual
tail/jump convexity shock.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives beta/residual returns,
computes the 24 real causal beta-neutral residual tail/jump convexity measure
arrays per asset (4 measures x 6 lookbacks) using only perp_close (price-only,
volume-free), and writes one compressed per-asset shard:

    data/cache/campaign92_residual_tail_jump_convexity_5m/<SYM>.npz
        index_ms            int64   common 5m grid (ms)
        perp_close          float32 real 5m kline close (execution price)
        log_price           float64 log(perp_close) (real, price-only)
        log_return          float32 log(close[t]/close[t-1]), 0 at t=0
        beta                float32 causal trailing beta (NaN warm-up)
        resid_e             float32 beta-neutral residual return e (finite)
        resid_e_placebo     float32 iid-permuted e (seed 20261713, per asset)
        rj_{measure}_L{L}   float32 causal residual tail/jump convexity measure,
                            NaN for t<L-1, finite for t>=L-1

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

import c92_residual_tail_jump_convexity_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign92_residual_tail_jump_convexity_5m"
DST_META = ROOT / "data" / "cache" / "campaign92_residual_tail_jump_convexity_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign92_residual_tail_jump_convexity_5m.provenance.json"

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
RJ_EPS = core.RJ_EPS
TAIL_K = core.TAIL_K
BETA_WINDOW = core.BETA_WINDOW
BETA_MIN_WINDOW = core.BETA_MIN_WINDOW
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
                        "beta", "resid_e", "resid_e_placebo", *FEATURE_KEYS}
            if set(z.files) != expected:
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            lr = np.asarray(z["log_return"], dtype=float)
            beta = np.asarray(z["beta"], dtype=float)
            e = np.asarray(z["resid_e"], dtype=float)
            ep = np.asarray(z["resid_e_placebo"], dtype=float)
            n = len(idx)
            if not (n > 0 and all(len(a) == n for a in (pc, lp, lr, beta, e, ep))):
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
            if not np.isfinite(e).all() or not np.isfinite(ep).all():
                return False
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=float)
                if arr.shape != (n,):
                    return False
                L = int(k.rsplit("_L", 1)[1])
                if not np.isnan(arr[:L - 1]).all():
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
    if int(meta.get("campaign") or 0) != 92:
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
        raise SystemExit(f"FATAL: C92 source perp_close non-finite/non-positive for {sym}")
    if not np.isfinite(lp).all():
        raise SystemExit(f"FATAL: C92 source log_price non-finite for {sym}")
    if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
        raise SystemExit(f"FATAL: C92 source log_price != log(perp_close) for {sym}")
    lr = np.empty_like(pc)
    lr[0] = 0.0
    lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
    if not np.isfinite(lr).all():
        raise SystemExit(f"FATAL: C92 derived log_return non-finite for {sym}")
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
            "note": "C92 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 92,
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

    # aligned log-return matrix (n_assets, n_bars) in symbol order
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
            raise SystemExit(f"FATAL: C92 aligned log_return non-finite for {s}")
        log_returns[i] = lr

    market = np.mean(log_returns, axis=0)
    beta = core.rolling_beta(log_returns, market, window=BETA_WINDOW,
                             min_window=BETA_MIN_WINDOW)
    resid_e = core.resid_returns(log_returns, market, beta)
    placebo_e = core._iid_permuted_matrix(resid_e, PLACEBO_SEED)

    # measure panels per L from the real residual returns
    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.rj_measures_from_e(resid_e, int(L))
        for i, s in enumerate(symbols):
            for m in MEASURES:
                feat_store[s][f"{m}_L{L}"] = feats[m][i].astype(np.float32)
        print(f"[C92] computed {len(MEASURES)} measures x L={L}", flush=True)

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
        out = {
            "index_ms": idx.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "log_return": lr.astype(np.float32),
            "beta": beta[i].astype(np.float32),
            "resid_e": resid_e[i].astype(np.float32),
            "resid_e_placebo": placebo_e[i].astype(np.float32),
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
            "beta_nan": int(np.isnan(beta[i]).sum()),
            "resid_e_nan": int(np.isnan(resid_e[i]).sum()),
            "resid_e_placebo_nan": int(np.isnan(placebo_e[i]).sum()),
            "feature_nan_total": int(sum(np.isnan(feat_store[s][k]).sum()
                                         for k in FEATURE_KEYS)),
            "warmup_policy": "rj_{measure}_L has NaN for t<L-1 and finite for t>=L-1; "
                             "beta is NaN on the warm-up/degenerate-variance bars and is "
                             "substituted by 0 when forming resid_e; resid_e and "
                             "resid_e_placebo are finite; no interior/gap NaN (degenerate "
                             "fallback applied when both tail sums are zero)",
            "asym_identity": "rj_asym/rj_ratio/rj_share/rj_bar are four distinct transforms "
                             "of the same conditional up/down residual tail/jump (2.5-sigma) "
                             "split; none is an algebraic duplicate of another",
        }
        print(f"[C92] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    if max_shard >= PUSH_LIMIT_BYTES or total >= CACHE_BUDGET_BYTES:
        raise SystemExit(f"FATAL: C92 cache budget exceeded (max {max_shard} / "
                         f"total {total} bytes)")

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 92,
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
        "fields": ["index_ms", "perp_close", "log_price", "log_return", "beta",
                   "resid_e", "resid_e_placebo", *FEATURE_KEYS],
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
        "c92_params": {
            "measure": "price_only_beta_neutral_residual_tail_jump_convexity_mean_reversion",
            "universe": "per-asset causal beta-neutral residual tail/jump convexity "
                        "(up vs down 2.5-sigma extreme-return mass) over trailing windows L; "
                        "fade the strongest positive tail/jump-convexity shocks SHORT top / "
                        "LONG bottom",
            "log_return_definition": "log_return_i[t]=log(perp_close_i[t]/perp_close_i[t-1]); "
                                     "0 at t=0; real, price-only, volume-free",
            "market_definition": "m[t]=mean_i r_i[t] equal-weight across the 10 assets",
            "beta_window": BETA_WINDOW,
            "beta_min_window": BETA_MIN_WINDOW,
            "beta_definition": "causal trailing OLS beta of r_i on m over WINDOW=240 bars "
                              "(20h), expanding min_window=32 before a full window; NaN when "
                              "pair count < 32 or var(m)<=0, substituted by 0 in e (no hedge)",
            "resid_e_definition": "e_i=r_i-beta_i*m; undefined beta substituted by 0 "
                                  "(no hedge) so e stays causal/finite on warm-up",
            "rj_definitions": {
                "rj_asym": "(tail_up-tail_down)/(tail_up+tail_down) in [-1,1]",
                "rj_ratio": "log((tail_up+eps)/(tail_down+eps))",
                "rj_share": "tail_up^2/(tail_up^2+tail_down^2) in (0,1)",
                "rj_bar": "(tail_up-tail_down)/sqrt(tail_up^2+tail_down^2) in [-1,1]",
            },
            "rj_side_rule": "sigma=sqrt(mean(e^2)) over [t-L+1,t]; "
                            "tail_up=sqrt(mean(e^2*1{e>2.5*sigma})), "
                            "tail_down=sqrt(mean(e^2*1{e<-2.5*sigma})); empty side -> 0; "
                            "require finite and tail_up+tail_down>0; if both tail sums are "
                            "zero, fallback to full up/dn residual vols; if sigma<=0 or all "
                            "e zero -> NaN",
            "tail_k": TAIL_K,
            "rj_eps": RJ_EPS,
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": 0,
            "warmup_policy": "rj_{measure}_L has NaN for t<L-1 and finite for t>=L-1; "
                            "beta is NaN on warm-up/degenerate-variance bars and is "
                            "substituted by 0 when forming resid_e; resid_e and "
                            "resid_e_placebo are finite; no interior/gap NaN",
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_resid_e",
            "standardization": "runner causal trailing z of each residual tail/jump convexity "
                               "measure level over ZLB_BARS=2016 (168h at 5m); eight DEV signals "
                               "(4 measures x dev/placebo); rank-based cross-sectional "
                               "tercile positions; fade short top/long bottom; "
                               "dollar-neutral; costs on turnover (taker=fee+slip; "
                               "maker_blend=0.5*fee+slip)",
            "zlb_bars": core.ZLB_BARS,
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; beta=causal trailing 240-bar OLS beta of r_i on the equal-weight market "
            "m (min 32), NaN on warm-up/degenerate variance and substituted by 0 in e; "
            "resid_e=r_i-beta_i*m (beta-neutral residual return, finite); "
            "resid_e_placebo=per-asset iid permutation of resid_e (seed 20261713, finite); "
            "24 causal trailing beta-neutral residual tail/jump convexity measure arrays "
            "(4 measures x 6 lookbacks) float32, NaN only for t<L-1; rj_asym/rj_ratio/"
            "rj_share/rj_bar are four distinct transforms of the same conditional "
            "up/down residual tail/jump split. Runner derives trailing z over ZLB_BARS and builds "
            "real + iid-permuted-placebo signals (seed 20261713, per-asset deterministic "
            "offsets), eight DEV signals, and runs the 2592-config costed OOS grid. "
            "Single-leg dollar-neutral perp PnL with costs on turnover. "
            "Gates: cost slices {0,5,10,20,40}bps, exposure, OOS net beats B&H on WF "
            "12/3/3 test windows; fail-closed. "
            "PRE-REGISTERED NaN policy: measures NaN only for t<L-1; runner z NaN where "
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
        "campaign": 92,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C70 USDT-M 5m perp_close/log_price derivation)",
        "note": "C92 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close); log_return=log(close[t]/close[t-1]), 0 at t=0). "
                "Computes causal trailing 240-bar market betas, beta-neutral residual returns "
                "e, a per-asset iid-permuted placebo e (seed 20261713), and 24 real causal "
                "residual tail/jump convexity measure arrays per asset (4 measures x 6 lookbacks) using "
                "only perp_close (price-only, volume-free), no network, no fabrication, no "
                "resampling. rj_asym/rj_ratio/rj_share/rj_bar are four distinct transforms "
                "of the same conditional up/down residual tail/jump split; implemented literally. "
                "Placebo is runner-side recomputation from "
                "resid_e_placebo with the same measures/z.",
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
        "campaign": 92,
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
