#!/usr/bin/env python3
"""C77 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
SIGN-AUTOCORRELATION DEVIATION MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C76)
------------------------------------------------------------------------
C77 is a cross-sectional, price-only, sign-autocorrelation mean-reversion
family.  For each asset i the per-bar log return is

    r_i[t] = log_p_i[t] - log_p_i[t-1]        (t >= 1; NaN at t = 0)

and the sign series is s_i[t] = sign(r_i[t]) in {-1, 0, +1} (0 for a zero or
NaN return).  The per-bar lag-1 sign-continuation (sign-autocorrelation proxy)
is

    q_i[t] = s_i[t] * s_i[t-1]                (t >= 1; NaN at t = 0, 1)

q_i[t] = +1 when consecutive 5m returns keep the same sign (sign streak /
momentum in signs), -1 when they flip (sign reversal), 0 when either return is
zero.  Four causal trailing measures are derived from the trailing z of q over
lookback L:

    sa_z        = z_q[t,L]
    sa_abs_dev  = |z_q[t,L]|
    sa_volnorm  = z_q[t,L] / trailing_std(z_q over L)
    sa_rel      = z_q[t,L] / trailing_mean(|z_q| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}:

    sa_z_real, sa_abs_dev_real, sa_volnorm_real, sa_rel_real,
    sa_z_placebo, sa_abs_dev_placebo, sa_volnorm_placebo, sa_rel_placebo

The runner computes, for each lookback L, the causal trailing z of q over L,
derives the four measures, z-scores each DEV measure against its same-(weekday,
tod) expanding seasonal baseline over trailing lookback L, and runs the
pre-registered costed OOS grid over the 8 DEV signals:
8 x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592.  Positions are cross-sectional top/bottom tercile
(rank-based), single-leg dollar-neutral perp PnL with costs on turnover
(taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion, C72 price-level decile-rank-deviation mean reversion, C73 rolling
realized-volatility-deviation mean reversion, C74 within-asset rolling min/max
range-position (stochastic oscillator), C75 within-asset rolling linear-detrend
residual mean reversion, C76 market-model beta-neutral residual-RETURN mean
reversion, C68 rolling dynamic hedge-ratio residual (cointegration),
C67 rolling skew/kurtosis reversal, C66 volatility-scaled time-series
momentum/reversal, C65 autocorrelation / Ljung-Box Q (C65 autocorrelates RAW
returns; C77 autocorrelates the SIGN of returns), C64 cross-asset lead-lag,
and all prior families C1-C63.  C77 is price-only (perp_close), volume-free,
and targets the persistence/reversal of the sign of 5m returns, faded for
cross-sectional mean reversion.  NOT a quote-volume or legacy campaign.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price and
the per-bar sign-continuation series q, and stores genuinely-distinct per-bar
sign-autocorrelation inputs:

    data/cache/campaign77_signac_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        q               float32 lag-1 sign-continuation q_i[t]=sign(r_i[t])*sign(r_i[t-1])

Features npz (data/cache/campaign77_signac_features.npz) stores q_real and
q_placebo (iid-permuted q) as (n_assets, n_bars) float32 arrays.  Price-only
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
DST_DIR = ROOT / "data" / "cache" / "campaign77_signac_5m"
DST_META = ROOT / "data" / "cache" / "campaign77_signac_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign77_signac_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign77_signac_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign77_signac_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price", "q"]

REAL_KEY = "q_real"
PLACEBO_KEY = "q_placebo"
SIGNALS_DEV = ("sa_z_real", "sa_abs_dev_real", "sa_volnorm_real", "sa_rel_real")
SIGNALS_PLACEBO = ("sa_z_placebo", "sa_abs_dev_placebo",
                   "sa_volnorm_placebo", "sa_rel_placebo")
PLACEBO_SEED = 20261710
EPS = 1e-12

WARMUP_BARS = 2  # q[0]=NaN (r[0] NaN), q[1]=s[1]*s[0]=NaN (s[0] NaN); finite t>=2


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
            q = np.asarray(z["q"], dtype=float)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp, q))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lp).all():
            return False
        # q is the lag-1 sign-continuation series: NaN only in the pre-registered
        # leading warm-up (WARMUP_BARS=2 bars); finite thereafter.
        if not np.isfinite(q[WARMUP_BARS:]).all():
            return False
        if not np.isnan(q[:WARMUP_BARS]).all():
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
    if int(meta.get("campaign") or 0) != 77:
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


def sign_continuation(log_price_mat: np.ndarray) -> np.ndarray:
    """q_i[t] = sign(r_i[t]) * sign(r_i[t-1]), r_i[t] = log_p_i[t] - log_p_i[t-1].

    log_price_mat: (n_assets, T) float64.  Returns q (n_assets, T) float64 with
    NaN at t = 0 and t = 1 (leading warm-up) and finite values in {-1, 0, +1}
    for t >= 2.  Vectorized; verified equal to an explicit per-bar reference in
    selftest.
    """
    lp = np.asarray(log_price_mat, dtype=np.float64)
    n_assets, T = lp.shape
    q = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T < 2:
        return q
    r = np.full_like(lp, np.nan, dtype=np.float64)
    r[:, 1:] = np.diff(lp, axis=1)
    s = np.sign(r)  # NaN where r NaN, 0 where r == 0, +/-1 otherwise
    q[:, 1:] = s[:, 1:] * s[:, :-1]  # q[t] = s[t] * s[t-1] for t >= 1
    # q[:, 0] stays NaN; q[:, 1] = s[1] * s[0] = NaN because s[0] is NaN.
    return q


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
            "note": "C77 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 77,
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

    # q_i[t] = sign(r_i[t]) * sign(r_i[t-1]), causal lag-1 sign-continuation
    q_mat = sign_continuation(log_price_mat)

    for i, s in enumerate(symbols):
        dst = DST_DIR / f"{s}.npz"
        with np.load(dst) as z:
            existing = {k: np.asarray(z[k]) for k in z.files}
        existing["q"] = q_mat[i].astype(np.float32)
        np.savez_compressed(dst, **existing)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s]["q_nan"] = int(np.isnan(q_mat[i]).sum())
        per_symbol_prov[s]["q_finite"] = bool(np.isfinite(q_mat[i]).any())
        per_symbol_prov[s]["shard_sha256"] = sha
        per_symbol_prov[s]["shard_bytes"] = int(len(b))

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 77,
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
        "c77_params": {
            "measure": "cross_sectional_sign_autocorrelation_deviation_mean_reversion",
            "universe": "per-asset lag-1 sign-continuation q_i[t]=sign(r_i[t])*sign(r_i[t-1]); "
                        "fade persistent sign-continuation (q>0) for cross-sectional mean reversion",
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0)",
            "s_definition": "s_i[t]=sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return)",
            "q_definition": "q_i[t]=sign_cont_i[t]=s_i[t]*s_i[t-1] where s_i[t]=sign(r_i[t]) (NaN at t=0,1 leading warm-up; finite in {-1,0,+1} t>=2)",
            "warmup_bars": WARMUP_BARS,
            "measures": ["sa_z", "sa_abs_dev", "sa_volnorm", "sa_rel"],
            "sa_z": "z_q[t,L] = (q_i[t] - trailing_mean(q over L)) / trailing_std(q over L)",
            "sa_abs_dev": "|z_q[t,L]|",
            "sa_volnorm": "z_q[t,L] / (trailing_std(z_q over L) + eps)",
            "sa_rel": "z_q[t,L] / (trailing_mean(|z_q| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_q",
            "standardization": "runner causal trailing z of q_i (lag-1 sign-continuation) over "
                               "lookback L; four measures {sa_z, sa_abs_dev, sa_volnorm, sa_rel} for "
                               "real + iid-permuted-placebo q (seed 20261710-derived), eight DEV "
                               "signals; runner seasonal same-(weekday,tod) expanding z-score over "
                               "trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade sign-continuation = mean reversion; dollar-neutral; costs on "
                               "turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; r_i[t]=log_p_i[t]-log_p_i[t-1]; "
            "s_i[t]=sign(r_i[t]); q_i[t]=s_i[t]*s_i[t-1] (lag-1 sign-continuation; NaN in the "
            "WARMUP_BARS=2 leading warm-up, finite thereafter). "
            "Runner computes causal trailing z of q_i over each lookback L, derives four measures "
            "{sa_z, sa_abs_dev, sa_volnorm, sa_rel} for real and iid-permuted-placebo q "
            "(seed 20261710-derived), eight DEV signals total. Single-leg dollar-neutral perp PnL "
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
        "campaign": 77,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C77 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); per-bar log returns, sign series and the "
                "lag-1 sign-continuation q use only perp_close (price-only, volume-free); no "
                "network, no fabrication, no resampling. Placebo = per-asset iid permutation of q, "
                "seed 20261710-derived.",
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
        "campaign": 77,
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


# --------------------------------------------- iid-permuted placebo
def _iid_permute_q(q: np.ndarray, seed: int = PLACEBO_SEED) -> np.ndarray:
    """Iid-permute q[t] within each asset over the finite entries only, preserving
    the pre-registered leading warm-up NaN mask (WARMUP_BARS) and destroying serial
    structure.  Marginal distribution of finite values preserved."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(q)
    for i in range(q.shape[0]):
        row = q[i]
        finite = np.isfinite(row)
        out[i] = row  # keep NaN warm-up positions as NaN
        vals = row[finite]
        if vals.size:
            perm = rng.permutation(vals.size)
            out[i, finite] = vals[perm]
    return out


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c77_{n_assets}x{n_bars}"


def build_features(q_mat: np.ndarray, n_workers: int = 4,
                   force: bool = False) -> dict:
    """Compute (or resume) the real + iid-permuted-placebo sign-continuation
    panels as a combined features npz cache (two arrays: q_real, q_placebo)."""
    Q = np.asarray(q_mat, dtype=np.float64)
    n_assets, T = Q.shape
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
        placebo = _iid_permute_q(Q, PLACEBO_SEED)
        np.save(real_cf, np.asarray(Q, dtype=np.float32))
        np.save(placebo_cf, np.asarray(placebo, dtype=np.float32))
        real = Q

    np.savez_compressed(FEATURES_CACHE, **{REAL_KEY: np.asarray(real, dtype=np.float32),
                                           PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)})
    print(f"[C77] wrote sign-continuation features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C77] sign-continuation panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {REAL_KEY: np.asarray(real, dtype=np.float32)},
            "placebo": {PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 77:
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
        raise SystemExit("FATAL: C77 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    q_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            q_mat[i] = np.asarray(z["q"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C77 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 77,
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

    build_features(q_mat, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 77,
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
        "c77_params": {
            "measure": "cross_sectional_sign_autocorrelation_deviation_mean_reversion",
            "warmup_bars": WARMUP_BARS,
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0)",
            "q_definition": "q_i[t]=sign(r_i[t])*sign(r_i[t-1]) (lag-1 sign-continuation)",
            "measures": ["sa_z", "sa_abs_dev", "sa_volnorm", "sa_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_q",
            "standardization": "causal trailing z of q_i (lag-1 sign-continuation) over lookback L; "
                               "four measures {sa_z, sa_abs_dev, sa_volnorm, sa_rel} "
                               "for real + iid-permuted-placebo q (seed 20261710-derived), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding "
                               "z-score over trailing lookback L; rank-based cross-sectional "
                               "tercile positions; fade sign-continuation = mean reversion",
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
        "campaign": 77,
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
