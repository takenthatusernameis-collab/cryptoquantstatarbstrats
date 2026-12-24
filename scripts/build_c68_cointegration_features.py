#!/usr/bin/env python3
"""C68 feature build -- real USDT-M linear perp price-only ROLLING
DYNAMIC-HEDGE-RATIO RESIDUAL REVERSION (cointegration-style pairs/basket
stat-arb) inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C67)
------------------------------------------------------------------------
C68 is a cross-sectional, price-only relative-value / cointegration-style
family: for each ordered pair (i, j), i != j, the log price of asset i is
regressed on the log price of asset j over a trailing window W with an
intercept and a time-varying (rolling) hedge ratio beta_t:

    e_ij[t] = P_i[t] - alpha_t - beta_t * P_j[t]
    z_ij[t] = e_ij[t] / rolling_sd_W(e_ij)[t]

where beta_t/alpha_t are estimated by ordinary least squares on the causal
trailing window [t-W+1, t] (expanding with a 32-bar minimum before W is
available).  A negative z means asset i is cheap relative to its dynamic
hedge versus partner j (long i / short the hedge); a positive z means rich.
Per asset i, the nine partner z-scores are aggregated four ways:

    rv_short_mean  (W=64)   mean over partners of -z_ij   (cheap/reversion)
    rv_short_best  (W=64)   max over partners of -z_ij    (most cheap partner)
    rv_long_mean   (W=256)  mean over partners of -z_ij
    rv_long_median (W=256) median over partners of -z_ij

Four DEV signals are those four measures.  Four PLACEBO signals are the
identical functional on per-asset circularly shifted log-price surrogates
(seed 20261464-derived): each asset's log price is rolled by a random integer
offset, which preserves each asset's marginal distribution and serial
dependence (no cross-asset alignment) but destroys any genuine cointegration
/ lead-lag / cross-sectional relative-value structure.  The runner z-scores
each measure against its same-(weekday,tod) expanding seasonal baseline over
trailing lookback L and runs the pre-registered costed OOS grid.  Positions
are cross-sectional top/bottom tercile (rank-based).

This is DISTINCT from C64 cross-asset lead-lag / information flow (predicts
another asset's future return from this asset's past), C65 univariate linear
autocorrelation / Ljung-Box Q (second-moment linear predictability),
C66 multi-horizon volatility-scaled time-series momentum/reversal (first-
moment weighted trend + vol scaling), C67 rolling-window higher-moment
(skewness / excess-kurtosis) reversal (univariate distributional moments),
C61 return-sign run-length, C62 absolute-excursion volatility run-length,
C63 mean-square-error area, C60 MF-DFA, C59 Hurst/R/S, C58 Fractal
Efficiency, C57 Excess Entropy, C56 Haar Wavelet-Packet Entropy, and
C42-C55 volume-weighted even-power moments.  C68 is price-only
(perp_close), volume-free, and targets the residual of a rolling dynamic-
hedge-ratio regression (cointegration-style pairs/basket spread).  It is NOT
the stale legacy_c68_bds block (renamed legacy_c68_bds_*; non-evidence) or
the stale legacy_c69_correlation_dimension block (renamed
legacy_c69_correlation_dimension_*; non-evidence).

The vectorized rolling OLS / residual-z computation is verified equal to an
independent naive explicit per-bar reference (maxdiff < 1e-12) in
scripts/selftest_c68.py, and is kernel-distinct from all prior families
C1-C67.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign68_cointegration_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        log_price       float64 log(perp_close) (real, price-only)
        abs_ret         float32 |log_return|
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

The runner loads the 8 real/placebo residual-aggregation panels and z-scores
each against its same-(weekday,tod) seasonal baseline over trailing lookback
L, then runs the pre-registered costed OOS grid.  The test file MUST include
a brute-force equality check (maxdiff < 1e-12) of the vectorized rolling
OLS/residual-z vs an independent naive explicit reference, placebo sanity,
NaN propagation, determinism, scoring/positions, AND kernel-distinctness vs
ALL prior families C1-C67.  Price-only (perp_close), volume-free.

This build writes only regenerable local caches (panel shards, per-(asset,
kind, key) .npy checkpoints, features npz, feature meta).  It performs no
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
DST_DIR = ROOT / "data" / "cache" / "campaign68_cointegration_5m"
DST_META = ROOT / "data" / "cache" / "campaign68_cointegration_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign68_cointegration_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign68_cointegration_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign68_cointegration_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_return", "log_price",
          "abs_ret", "funding_rate", "sign"]

W_SHORT = 64
W_LONG = 256
FALLBACK_W = 32
WINDOWS = {"rv_short_mean": W_SHORT, "rv_short_best": W_SHORT,
           "rv_long_mean": W_LONG, "rv_long_median": W_LONG}
MEASURE_KEYS = ("rv_short_mean", "rv_short_best",
                "rv_long_mean", "rv_long_median")
BASES = MEASURE_KEYS
SIGNALS = tuple(b + "_dev" for b in BASES) + tuple(b + "_placebo" for b in BASES)
PLACEBO_SEED = 20261464
SIGNAL_FAMILY = {
    **{b + "_dev": (b, "dev") for b in BASES},
    **{b + "_placebo": (b, "placebo_dev") for b in BASES},
}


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
        # log_price must equal log(perp_close) on the real panel.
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
    if int(meta.get("campaign") or 0) != 68:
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
            idx_ms = np.asarray(z["index_ms"], dtype=np.int64)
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
            "note": "C68 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 68,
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
        "campaign": 68,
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
        "n_buckets_tod_dow": int(N_BUCKETS),
        "cointegration_params": {
            "measure": "rolling_dynamic_hedge_ratio_residual_reversion",
            "formula": "P_i[t]=log(perp_close_i[t]); for ordered pair (i,j), i!=j, "
                       "OLS of P_i on P_j with intercept over trailing window W: "
                       "e_ij[t]=P_i[t]-alpha_t-beta_t*P_j[t]; "
                       "z_ij[t]=e_ij[t]/rolling_sd_W(e_ij)[t]; "
                       "0 when rolling variance<=0/non-finite. "
                       "W_short=64, W_long=256, fallback_W=32 (expanding early). "
                       "Per-asset DEV: rv_short_mean=mean_j(-z_ij,W=64); "
                       "rv_short_best=max_j(-z_ij,W=64); "
                       "rv_long_mean=mean_j(-z_ij,W=256); "
                       "rv_long_median=median_j(-z_ij,W=256). "
                       "Placebo: per-asset circular shift of log_price by a random "
                       "integer offset (seed 20261464-derived), recompute identical.",
            "window_W_short": W_SHORT,
            "window_W_long": W_LONG,
            "fallback_W": FALLBACK_W,
            "windows": dict(WINDOWS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_price",
            "standardization": "causal log-price level; trailing OLS with intercept, "
                               "rolling dynamic hedge ratio; residual z / rolling sd; "
                               "W_short=64, W_long=256, fallback_W=32 (expanding early); "
                               "seasonal same-(weekday,tod) expanding z-score; "
                               "rank-based cross-sectional tercile positions",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "log_price=log(perp_close) real; abs_ret=|log_return|; "
            "funding_rate all-NaN control (USDT-M funding unreachable in this environment); "
            "sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes, per ordered pair (i,j), i!=j, and window in "
            "{W_short=64,W_long=256}, the trailing OLS with intercept of log_price_i "
            "on log_price_j, the residual e_ij, its rolling sd, and z_ij=e_ij/sd; "
            "then aggregates the nine partner z-scores per asset (mean / max / median) "
            "with sign flipped so negative z (cheap) is positive reversion. "
            "Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: metric 0 "
            "when the rolling window has n<2 or variance<=0/non-finite; seasonal "
            "stats NaN-aware min_periods excluding NaN obs; NaN-score bars weight 0."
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
            "runner_nan": "rolling OLS residual z finite when n>=2 and rolling variance>0 and finite; "
                          "0 otherwise (fallback_W=32 expanding early); seasonal z-score "
                          "NaN where baseline min_periods/std degenerate; NaN-score bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 68,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C68 features are a read-only derivation of real C312 USDT-M 5m perp_close "
                "(log_return/log_price derived); rolling dynamic-hedge-ratio residual reversion "
                "uses only perp_close (price-only, volume-free); no network, no fabrication, "
                "no resampling. Placebo = per-asset circular shift of log_price.",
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
        "campaign": 68,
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


# ------------------------------------------------------- rolling residual z
def _pair_ols_z(x: np.ndarray, y: np.ndarray, W: int,
                fallback: int = FALLBACK_W) -> np.ndarray:
    """Trailing OLS of y on x with intercept over [t-W+1,t] (expanding early
    with `fallback` before W), residual z = e / rolling_sd(e) over the same
    window; 0 when variance<=0/non-finite.  Vectorized via cumulative sums."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    T = len(y)
    t = np.arange(T, dtype=np.int64)
    win = np.where(t + 1 >= W, W, np.where(t + 1 >= fallback, fallback, t + 1))
    start = np.maximum(0, t - win + 1)
    n = (t + 1 - start).astype(np.float64)

    def cum(a: np.ndarray) -> np.ndarray:
        return np.concatenate([[0.0], np.cumsum(a)])

    Cx, Cy, Cxx, Cxy = cum(x), cum(y), cum(x * x), cum(x * y)
    sx = Cx[t + 1] - Cx[start]
    sy = Cy[t + 1] - Cy[start]
    sxx = Cxx[t + 1] - Cxx[start]
    sxy = Cxy[t + 1] - Cxy[start]
    den = n * sxx - sx * sx
    beta = np.where(den > 0, (n * sxy - sx * sy) / np.where(den > 0, den, 1.0), 0.0)
    alpha = np.where(n > 0, (sy - beta * sx) / np.where(n > 0, n, 1.0), 0.0)
    e = y - alpha - beta * x

    ce, ce2 = cum(e), cum(e * e)
    me = (ce[t + 1] - ce[start]) / np.where(n > 0, n, 1.0)
    var = (ce2[t + 1] - ce2[start]) / np.where(n > 0, n, 1.0) - me * me
    z = np.where(var > 0, e / np.sqrt(np.where(var > 0, var, 1.0)), 0.0)
    return z


def _circular_offsets(n_assets: int, n_bars: int, seed: int = PLACEBO_SEED) -> np.ndarray:
    return np.asarray([
        int(np.random.default_rng((seed, int(i))).integers(0, n_bars))
        for i in range(n_assets)
    ], dtype=np.int64)


def _aggregate_asset(P: np.ndarray, offsets: np.ndarray, i: int,
                    W_list: tuple[int, ...]) -> dict[str, np.ndarray]:
    """For asset i, aggregate -z_ij over partners j using window(s) in W_list.
    Returns keys rv_short_mean / rv_short_best / rv_long_mean /
    rv_long_median according to the window."""
    out: dict[str, np.ndarray] = {}
    n_assets = P.shape[0]
    for W in W_list:
        zs = []
        for j in range(n_assets):
            if i == j:
                continue
            zs.append(-_pair_ols_z(P[j], P[i], W))
        zs = np.vstack(zs)  # (n_assets-1, T)
        if W == W_SHORT:
            out["rv_short_mean"] = np.nanmean(zs, axis=0)
            out["rv_short_best"] = np.nanmax(zs, axis=0)
        elif W == W_LONG:
            out["rv_long_mean"] = np.nanmean(zs, axis=0)
            out["rv_long_median"] = np.nanmedian(zs, axis=0)
        else:
            raise ValueError(f"unsupported window {W}")
    return out


def _asset_task(args: tuple):
    """Compute real + circular-shift-placebo residual-aggregation panels for
    one asset i.  args = (i, P, offsets).  P is the (n_assets, T) log-price
    matrix (level differences are absorbed by the OLS intercept)."""
    i, P, offsets = args
    i = int(i)
    P = np.asarray(P, dtype=np.float64)
    offsets = np.asarray(offsets, dtype=np.int64)
    Ps = np.empty_like(P)
    for a in range(P.shape[0]):
        Ps[a] = np.roll(P[a], int(offsets[a]))
    real = _aggregate_asset(P, offsets, i, (W_SHORT, W_LONG))
    placebo = _aggregate_asset(Ps, offsets, i, (W_SHORT, W_LONG))
    return i, real, placebo


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c68_{n_assets}x{n_bars}"


def build_features(log_return: np.ndarray, n_workers: int = 4,
                  force: bool = False) -> dict:
    """Compute (or resume) the real + circular-shift-placebo rolling
    dynamic-hedge-ratio residual-aggregation panels with per-(asset,kind,key)
    .npy checkpoints and a combined features npz cache.  No git commits."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    # log-price levels; the OLS intercept absorbs the per-asset level offset.
    P = np.empty_like(R)
    P[:, 0] = 0.0
    if T > 1:
        P[:, 1:] = np.cumsum(R[:, 1:], axis=1)
    offsets = _circular_offsets(n_assets, T, PLACEBO_SEED)
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
        import shutil

        shutil.rmtree(cd, ignore_errors=True)
    cd.mkdir(parents=True, exist_ok=True)
    KEYS_ALL = list(MEASURE_KEYS)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, k).exists() for k in KEYS_ALL)

    def _load_all(i, kind):
        return {k: np.load(_cf(kind, i, k)) for k in KEYS_ALL}

    results: dict = {}
    pending = []
    for i in range(n_assets):
        if _all_exist(i, "real") and _all_exist(i, "placebo"):
            try:
                results[(i, "real")] = _load_all(i, "real")
                results[(i, "placebo")] = _load_all(i, "placebo")
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(i)

    total_files = len(KEYS_ALL) * n_assets * 2
    done = 0
    for i in pending:
        i2, real, placebo = _asset_task((i, P, offsets))
        for k in KEYS_ALL:
            np.save(_cf("real", i2, k), real[k])
            np.save(_cf("placebo", i2, k), placebo[k])
        results[(i2, "real")] = real
        results[(i2, "placebo")] = placebo
        done += 1
        print(f"[C68] cointegration residual-z ckpt progress: {done}/{len(pending)} assets "
              f"({len(list(cd.glob('*.npy')))}/{total_files} files on disk)", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **{k + "_placebo": placebo[k] for k in KEYS_ALL})
    print(f"[C68] wrote rolling dynamic-hedge-ratio residual-aggregation features cache: "
          f"{FEATURES_CACHE}", flush=True)
    print(f"[C68] cointegration residual-aggregation panel done "
          f"({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 68:
        return False
    if int(meta.get("n_assets") or 0) != n_assets or int(meta.get("n_bars") or 0) != n_bars:
        return False
    if sha256_file(FEATURES_CACHE) != meta.get("features_sha256"):
        return False
    try:
        with np.load(FEATURES_CACHE) as z:
            expected = list(MEASURE_KEYS) + [k + "_placebo" for k in MEASURE_KEYS]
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
    ap.add_argument("--workers", type=int, default=4, help="feature-build workers (reserved; sequential)")
    args = ap.parse_args(argv)

    panel = build_panel(force=args.force)
    n_assets = int(panel.get("n_symbols") or 0)
    n_bars = int(panel.get("n_grid_bars") or 0)
    if n_assets < 10 or n_bars <= 0:
        raise SystemExit("FATAL: C68 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    log_return = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            log_return[i] = np.asarray(z["log_return"], dtype=np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C68 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 68,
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

    features = build_features(log_return, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 68,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "measure_keys": list(MEASURE_KEYS),
        "features": {k: {"shape": list(features["real"][k].shape)} for k in MEASURE_KEYS},
        "features_placebo": {k: {"shape": list(features["placebo"][k].shape)} for k in MEASURE_KEYS},
        "cointegration_params": {
            "measure": "rolling_dynamic_hedge_ratio_residual_reversion",
            "window_W_short": W_SHORT,
            "window_W_long": W_LONG,
            "fallback_W": FALLBACK_W,
            "windows": dict(WINDOWS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_price",
            "standardization": "causal log-price level; trailing OLS with intercept, "
                               "rolling dynamic hedge ratio; residual z / rolling sd; "
                               "W_short=64, W_long=256, fallback_W=32 (expanding early); "
                               "seasonal same-(weekday,tod) expanding z-score; "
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
        "campaign": 68,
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