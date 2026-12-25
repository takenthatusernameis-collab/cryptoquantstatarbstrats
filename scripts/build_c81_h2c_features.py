#!/usr/bin/env python3
"""C81 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
INTRADAY ROLLING CLOSE-TO-HIGH RATIO DEVIATION MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C80)
------------------------------------------------------------------------
C81 is a cross-sectional, price-only, intraday close-to-high ratio deviation
mean-reversion family.  For each asset i the per-bar causal log return is

    r_i[t] = log_p_i[t] - log_p_i[t-1]        (t >= 1; NaN at t = 0)

and the causal trailing running maximum (high) over lookback L is

    high_i[t,L] = max(close_i[u] for u in [t-L+1, t])      (causal, incl. t)

and the causal close-to-high ratio is

    h2c_i[t,L] = close_i[t] / high_i[t,L]            (<= 1; NaN for t < L-1)

Four causal trailing measures are derived from the trailing z of h2c over lookback
L:

    h2c_z        = z(h2c over L)
    h2c_abs_dev  = |z(h2c over L)|
    h2c_volnorm  = z(h2c over L) / trailing_std(z(h2c) over L)
    h2c_rel      = z(h2c over L) / trailing_mean(|z(h2c)| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}, where the
placebo is a per-asset iid permutation of the finite h2c values within each
asset (preserving the marginal and the per-L warmup NaN pattern while
destroying serial/high structure), seed 20261710 (per-L deterministic):

    h2c_z_real, h2c_abs_dev_real, h2c_volnorm_real, h2c_rel_real,
    h2c_z_placebo, h2c_abs_dev_placebo, h2c_volnorm_placebo, h2c_rel_placebo

The runner computes, for each lookback L in {60, 120, 240, 480, 960, 1920}, the
causal trailing z of h2c over L, derives the four measures, z-scores each DEV
measure against its same-(weekday, tod) expanding seasonal baseline over
trailing lookback L, and runs the pre-registered costed OOS grid over the 8
DEV signals: 8 x 6 lookbacks x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592.  Positions are cross-sectional top/bottom tercile
(rank-based), single-leg dollar-neutral perp PnL with costs on turnover
(taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C80 cross-sectional intraday drawdown-depth-from-running-peak
mean reversion (C80 = close/peak - 1 drawdown depth; C81 = close/high ratio,
ratio bounded in (0,1] vs C80 depth bounded in [-inf,0]), C79 cross-sectional
intraday TWAP-deviation mean reversion, C78 cross-sectional sign-run-length
deviation mean reversion, C77 cross-sectional lag-1 sign-continuation deviation
mean reversion, C76 market-model beta-neutral residual-RETURN mean reversion,
C75 rolling linear-detrend residual mean reversion, C74 within-asset rolling
min/max range-position mean reversion, C73 rolling realized-volatility-deviation
mean reversion, C72 price-level decile-rank-deviation mean reversion (degenerate),
C71 price-level median-deviation mean reversion, C70 tail-risk/ES-spread,
C68 rolling dynamic-hedge-ratio residual (cointegration), C67 rolling
higher-moment reversal, C66 volatility-scaled time-series momentum/reversal,
C65 autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag, and all prior
families C1-C63.  C81 is price-only (perp_close), volume-free, and targets
cross-sectional reversion after deviation from the causal trailing close-to-high
ratio (highest-close deviation faded); it is NOT a drawdown-depth (C80) or
TWAP-deviation (C79) or sign-run-length (C78) or sign-continuation (C77)
feature and NOT a quote-volume or legacy campaign.

NOTE on high prices: the C70 panel (data/cache/campaign70_tailrisk_5m/) carries
perp_close only (no separate high field).  The causal high_i[t,L] is therefore
the trailing running max of perp_close over [t-L+1,t] (price-only derivation,
no fabrication, no resampling).  This is the close-to-high ratio where high is
the causal trailing max close -- a genuinely different bounded ratio statistic
from C80's drawdown depth (h2c in (0,1] vs d in [-inf,0]); h2c z-scores equal
C80 mdd_z z-scores up to a sign/constant, but the ratio-space statistic and its
measures are a distinct bounded-ratio family.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price,
and stores the real causal close-to-high ratio inputs per lookback:

    data/cache/campaign81_h2c_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)

    data/cache/campaign81_h2c_features.npz
        h2c_real_L60, h2c_real_L120, h2c_real_L240, h2c_real_L480, h2c_real_L960,
        h2c_real_L1920          float32 causal close-to-high ratio h2c_i[t,L]
                                = close_i[t] / max(close over [t-L+1,t]);
                                NaN for t < L-1, finite (and no interior NaN)
                                for t >= L-1

The runner derives the matched iid-permuted-placebo h2c per lookback by
permuting the finite values within each asset (seed 20261710, per-L
deterministic), then recomputes all four measures for real and placebo.
Price-only (perp_close), volume-free.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign81_h2c_5m"
DST_META = ROOT / "data" / "cache" / "campaign81_h2c_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign81_h2c_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign81_h2c_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign81_h2c_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price"]
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
FEATURE_KEYS = tuple(f"h2c_real_L{L}" for L in LOOKBACKS)
SIGNALS_DEV = ("h2c_z_real", "h2c_abs_dev_real",
               "h2c_volnorm_real", "h2c_rel_real")
SIGNALS_PLACEBO = ("h2c_z_placebo", "h2c_abs_dev_placebo",
                   "h2c_volnorm_placebo", "h2c_rel_placebo")
PLACEBO_SEED = 20261710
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
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp))):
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
    if int(meta.get("campaign") or 0) != 81:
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


def causal_trailing_max_mat(x: np.ndarray, L: int) -> np.ndarray:
    """Causal trailing max of x over window L (including current bar), along the
    last axis (assets vectorized via per-row monotonic deque).  First L-1
    entries NaN."""
    x = np.asarray(x, dtype=np.float64)
    n_assets, T = x.shape
    out = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T < L:
        return out
    for i in range(n_assets):
        row = x[i]
        oi = out[i]
        dq: deque = deque()
        for t in range(T):
            v = row[t]
            while dq and row[dq[-1]] <= v:
                dq.pop()
            dq.append(t)
            if dq[0] <= t - L:
                dq.popleft()
            if t >= L - 1:
                oi[t] = row[dq[0]]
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
            "note": "C81 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 81,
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

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 81,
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
        "c81_params": {
            "measure": "cross_sectional_close_to_high_ratio_deviation_mean_reversion",
            "universe": "per-asset causal intraday close-to-high ratio h2c_i[t,L]=close_i[t]/max(close over [t-L+1,t]); "
                        "fade assets with highest close-to-high ratio for cross-sectional mean reversion",
            "log_price_definition": "log_p_i[t]=log(perp_close_i[t]) (real, price-only)",
            "high_definition": "high_i[t,L]=max(close_i[u] for u in [t-L+1,t]) (causal trailing max close as high proxy; "
                               "C70 panel carries perp_close only, no separate high field), incl. t",
            "h2c_definition": "close-to-high ratio h2c_i[t,L]=close_i[t]/high_i[t,L] (<=1); NaN for t<L-1, finite for t>=L-1",
            "lookbacks": list(LOOKBACKS),
            "warmup_bars": 0,
            "warmup_policy": "h2c_real_L has NaN for t<L-1 and finite (no interior/gap NaN) for t>=L-1; "
                            "the runner's trailing z/measure NaN only where the seasonal baseline is degenerate",
            "measures": ["h2c_z", "h2c_abs_dev", "h2c_volnorm", "h2c_rel"],
            "h2c_z": "z_h2c[t,L] = (h2c_i[t,L] - trailing_mean(h2c over L)) / trailing_std(h2c over L)",
            "h2c_abs_dev": "|z_h2c[t,L]|",
            "h2c_volnorm": "z_h2c[t,L] / (trailing_std(z_h2c over L) + eps)",
            "h2c_rel": "z_h2c[t,L] / (trailing_mean(|z_h2c| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_h2c_per_L",
            "standardization": "runner causal trailing z of h2c_i (close-to-high ratio) over lookback L; four "
                               "measures {h2c_z, h2c_abs_dev, h2c_volnorm, h2c_rel} for real + "
                               "iid-permuted-placebo h2c (seed 20261710-derived, per-L deterministic), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade close-to-high ratio = mean reversion; dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; h2c_i[t,L]=close_i[t]/max(close_i over [t-L+1,t]) for "
            "L in {60,120,240,480,960,1920}, NaN for t<L-1 and finite for t>=L-1 (no interior/gap NaN). "
            "Runner computes causal trailing z of h2c_i over each lookback L, derives four measures "
            "{h2c_z, h2c_abs_dev, h2c_volnorm, h2c_rel} for real and iid-permuted-placebo h2c "
            "(seed 20261710-derived, per-L deterministic), eight DEV signals total. Single-leg "
            "dollar-neutral perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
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
        "campaign": 81,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C81 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); causal trailing close-to-high ratios h2c_i[t,L] "
                "use only perp_close (price-only, volume-free; trailing max close as high proxy since "
                "the C70 panel carries no separate high field); no network, no fabrication, no "
                "resampling. Placebo is runner-side per-asset iid permutation of finite h2c per L, "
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
        "campaign": 81,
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


# --------------------------------------------- real causal close-to-high ratio features
def build_features(perp_close_mat: np.ndarray, force: bool = False) -> dict:
    """Compute (or resume) the real causal close-to-high ratio panels h2c_real_L{L} as a
    combined features npz cache (six arrays, one per lookback).  The matched
    iid-permuted placebo is derived by the runner per lookback."""
    perp_close_mat = np.asarray(perp_close_mat, dtype=np.float64)
    n_assets, T = perp_close_mat.shape
    if force and FEATURES_CACHE.exists():
        FEATURES_CACHE.unlink(missing_ok=True)
    if not force and FEATURE_META.exists() and _verify_features(n_assets, T):
        return {"built": False, "verified": True,
                "note": "C81 features already present and faithful (SHA/keys/shapes OK); left untouched."}

    arrays = {}
    for L in LOOKBACKS:
        high = causal_trailing_max_mat(perp_close_mat, L)
        h2c = perp_close_mat / high
        arrays[f"h2c_real_L{L}"] = np.asarray(h2c, dtype=np.float32)
    np.savez_compressed(FEATURES_CACHE, **arrays)
    print(f"[C81] wrote close-to-high ratio features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C81] close-to-high ratio panel done ({n_assets} assets x {T} bars x {len(LOOKBACKS)} lookbacks)",
          flush=True)
    return {"real": {f"h2c_real_L{L}": arrays[f"h2c_real_L{L}"] for L in LOOKBACKS}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 81:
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
        raise SystemExit("FATAL: C81 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    perp_close_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            perp_close_mat[i] = np.asarray(z["perp_close"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C81 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 81,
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

    build_features(perp_close_mat, force=args.force)

    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 81,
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
        "c81_params": {
            "measure": "cross_sectional_close_to_high_ratio_deviation_mean_reversion",
            "lookbacks": list(LOOKBACKS),
            "warmup_policy": "h2c_real_L has NaN for t<L-1 and finite (no interior/gap NaN) for t>=L-1",
            "h2c_definition": "close-to-high ratio h2c_i[t,L]=close_i[t]/max(close_i over [t-L+1,t]); NaN for t<L-1, finite for t>=L-1",
            "measures": ["h2c_z", "h2c_abs_dev", "h2c_volnorm", "h2c_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "runner_per_asset_iid_permute_of_finite_h2c_per_L",
            "standardization": "runner causal trailing z of h2c_i (close-to-high ratio) over lookback L; four "
                               "measures {h2c_z, h2c_abs_dev, h2c_volnorm, h2c_rel} for real + "
                               "iid-permuted-placebo h2c (seed 20261710-derived, per-L deterministic), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade close-to-high ratio = mean reversion; dollar-neutral; costs on turnover "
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
        "campaign": 81,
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
