#!/usr/bin/env python3
"""C69 feature build -- real USDT-M linear perp price-only ROLLING EMPIRICAL
COPULA TAIL-DEPENDENCE / JOINT-EXTREME CO-MOVEMENT stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C68)
------------------------------------------------------------------------
C69 is a cross-sectional, price-only, copula/tail-dependence family: for each
asset i, let r_i[t] = log_return_i[t] and let
B_i[t] = mean_{j != i} r_j[t] be the equal-weight other-9 basket.  Over a
causal trailing window W_COP = 256 (first W_COP-1 bars are 0 / insufficient),
the upper empirical tail dependence of asset i versus its basket at threshold
tau is

    lam_U_i[t, tau] = P(r_i[t] >= Q_i[t, tau] and B_i[t] >= Q_B[t, tau])
                      / P(B_i[t] >= Q_B[t, tau])

and the lower counterpart uses the (1 - tau) quantiles:

    lam_L_i[t, tau] = P(r_i[t] <= Q_i[t, 1-tau] and B_i[t] <= Q_B[t, 1-tau])
                      / P(B_i[t] <= Q_B[t, 1-tau])

where Q_i/Q_B are the empirical quantiles of the trailing window.  Both are
0 when the basket-tail denominator is 0/non-finite (pre-registered NaN
policy).  Thresholds are tau in {0.90, 0.95, 0.99}.  Eight DEV signals are
the four upper aggregations (mean / best / median / min across the three
thresholds) and the four lower aggregations (mean / best / median / min):

    u_mean, u_best, u_median, u_min, l_mean, l_best, l_median, l_min

Four PLACEBO signals use the identical functional on per-asset circularly
shifted log-return surrogates (seed 20261464-derived), preserving each
asset's marginal distribution and serial dependence but destroying genuine
cross-asset alignment / joint-extreme co-movement:

    p_u_mean, p_u_best, p_l_mean, p_l_best

The runner z-scores each DEV measure against its same-(weekday,tod) expanding
seasonal baseline over trailing lookback L and runs the pre-registered costed
OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  The four
PLACEBO signals are evaluated for attribution on the same parameter grid but
are NOT additional trials (n_trials stays 2592).  Positions are
cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C68 rolling dynamic-hedge-ratio residual (cointegration)
reversion, C67 rolling-window skewness / excess-kurtosis reversal, C66
multi-horizon volatility-scaled time-series momentum/reversal, C65 univariate
linear autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag / information
flow, C61 return-sign run-length, C62 absolute-excursion volatility
run-length, C63 mean-square-error area, C60 MF-DFA, C59 Hurst/R/S, C58
Fractal Efficiency, C57 Excess Entropy, C56 Haar Wavelet-Packet Entropy, and
C42-C55 volume-weighted even-power moments.  C69 is price-only
(perp_close), volume-free, and targets the rolling empirical copula
tail-dependence / joint-extreme co-movement of each asset versus its
equal-weight other-9 basket.  It is NOT the stale legacy_c69_correlation_
dimension block (renamed legacy_c69_correlation_dimension_*; non-evidence).

The vectorized rolling tail-dependence computation is verified equal to an
independent naive explicit per-bar reference in scripts/selftest_c69.py, and
is kernel-distinct from all prior families C1-C68.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign69_copula_taildep_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        log_price       float64 log(perp_close) (real, price-only)
        abs_ret         float32 |log_return|
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

The runner loads the 8 real + 4 placebo tail-dependence aggregation panels
and z-scores each against its same-(weekday,tod) seasonal baseline over
trailing lookback L, then runs the pre-registered costed OOS grid.  The test
file MUST include a brute-force equality check (maxdiff < 1e-12) of the
vectorized rolling tail dependence vs an independent naive per-bar reference,
placebo sanity, NaN policy, determinism, scoring/positions, AND
kernel-distinctness vs ALL prior families C1-C68.  Price-only
(perp_close), volume-free.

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
DST_DIR = ROOT / "data" / "cache" / "campaign69_copula_taildep_5m"
DST_META = ROOT / "data" / "cache" / "campaign69_copula_taildep_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign69_copula_taildep_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign69_copula_taildep_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign69_copula_taildep_features.meta.json"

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

W_COP = 256
MIN_WINDOW = 64
TAUS = (0.90, 0.95, 0.99)
DEV_KEYS = ("u_mean", "u_best", "u_median", "u_min",
            "l_mean", "l_best", "l_median", "l_min")
PLACEBO_KEYS = ("p_u_mean", "p_u_best", "p_l_mean", "p_l_best")
SIGNALS_DEV = tuple(k + "_dev" for k in DEV_KEYS)
SIGNALS_PLACEBO = PLACEBO_KEYS
PLACEBO_SEED = 20261464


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
    if int(meta.get("campaign") or 0) != 69:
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
            "note": "C69 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 69,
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
        "campaign": 69,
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
        "copula_params": {
            "measure": "rolling_empirical_copula_tail_dependence",
            "basket": "equal_weight_other_9",
            "thresholds": list(TAUS),
            "window_W": W_COP,
            "min_window": MIN_WINDOW,
            "estimator": (
                "trailing empirical copula tail dependence of asset i log-return r_i "
                "vs equal-weight other-9 basket B_i over window W_COP=256; "
                "upper lam_U = P(r_i>=Q_i(tau) and B_i>=Q_B(tau)) / "
                "P(B_i>=Q_B(tau)); lower lam_L uses the (1-tau) quantiles; "
                "0 when the basket-tail denominator is 0/non-finite; "
                "first W_COP-1 bars are 0 (insufficient window)"),
            "aggregations": {
                "upper": ["mean", "best", "median", "min"],
                "lower": ["mean", "best", "median", "min"],
            },
            "dev_keys": list(DEV_KEYS),
            "placebo_keys": list(PLACEBO_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(PLACEBO_KEYS),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_return",
            "standardization": "causal log-return vs equal-weight other-9 basket; "
                               "trailing empirical copula tail dependence at "
                               "tau=0.90/0.95/0.99 with W_COP=256; four upper and "
                               "four lower aggregations across thresholds; "
                               "runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional "
                               "tercile positions",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "log_price=log(perp_close) real; abs_ret=|log_return|; "
            "funding_rate all-NaN control (USDT-M funding unreachable in this environment); "
            "sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes, per asset i, the equal-weight other-9 basket B_i and the "
            "trailing empirical copula upper/lower tail dependence at tau=0.90/0.95/0.99 "
            "over W_COP=256, then four upper and four lower aggregations across "
            "thresholds; the identical functional on per-asset circularly shifted "
            "log-return surrogates (seed 20261464-derived) gives the four PLACEBO "
            "signals. Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: first "
            "W_COP-1 bars are 0 (insufficient window); tail dependence 0 when the "
            "basket-tail denominator is 0/non-finite; runner z-score NaN where "
            "baseline min_periods/std degenerate; NaN-score bars weight 0."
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
            "runner_nan": "tail dependence 0 for the first W_COP-1 bars and when the "
                          "basket-tail denominator is 0/non-finite; seasonal z-score "
                          "NaN where baseline min_periods/std degenerate; NaN-score "
                          "bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 69,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C69 features are a read-only derivation of real C312 USDT-M 5m perp_close "
                "(log_return/log_price derived); rolling empirical copula tail dependence "
                "uses only perp_close (price-only, volume-free); no network, no fabrication, "
                "no resampling. Placebo = per-asset circular shift of log_return, "
                "seed 20261464-derived.",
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
        "campaign": 69,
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


# --------------------------------------------- rolling copula tail dependence
def _circular_offsets(n_assets: int, n_bars: int, seed: int = PLACEBO_SEED) -> np.ndarray:
    return np.asarray([
        int(np.random.default_rng((seed, int(i))).integers(0, n_bars))
        for i in range(n_assets)
    ], dtype=np.int64)


def _rolling_tail_dependence(x: np.ndarray, y: np.ndarray,
                            W: int = W_COP,
                            taus: tuple[float, ...] = TAUS
                            ) -> tuple[np.ndarray, np.ndarray]:
    """Trailing empirical copula tail dependence of x vs y at each tau.

    Returns (upper, lower), each shape (T, len(taus)).  The first W-1 bars
    are 0 (insufficient window).  For each full window [t-W+1, t]:
        upper[k] = P(x>=Q_x(tau_k) and y>=Q_y(tau_k)) / P(y>=Q_y(tau_k))
        lower[k] = P(x<=Q_x(1-tau_k) and y<=Q_y(1-tau_k)) / P(y<=Q_y(1-tau_k))
    with 0 when the y-tail denominator is 0/non-finite.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    T = len(x)
    n_tau = len(taus)
    upper = np.zeros((T, n_tau), dtype=np.float64)
    lower = np.zeros((T, n_tau), dtype=np.float64)
    if T < W:
        return upper, lower
    swx = np.lib.stride_tricks.sliding_window_view(x, W)  # (T-W+1, W)
    swy = np.lib.stride_tricks.sliding_window_view(y, W)
    n_win = T - W + 1
    chunk = 4096
    for s in range(0, n_win, chunk):
        e = min(s + chunk, n_win)
        wx = swx[s:e]
        wy = swy[s:e]
        for k, tau in enumerate(taus):
            qx_u = np.quantile(wx, tau, axis=1)
            qy_u = np.quantile(wy, tau, axis=1)
            qx_l = np.quantile(wx, 1.0 - tau, axis=1)
            qy_l = np.quantile(wy, 1.0 - tau, axis=1)
            mu_u = np.mean((wx >= qx_u[:, None]) & (wy >= qy_u[:, None]), axis=1)
            du = np.mean(wy >= qy_u[:, None], axis=1)
            upper[s + W - 1:e + W - 1, k] = np.where(du > 0, mu_u / du, 0.0)
            mu_l = np.mean((wx <= qx_l[:, None]) & (wy <= qy_l[:, None]), axis=1)
            dl = np.mean(wy <= qy_l[:, None], axis=1)
            lower[s + W - 1:e + W - 1, k] = np.where(dl > 0, mu_l / dl, 0.0)
    return upper, lower


def _aggregate_tail(upper: np.ndarray, lower: np.ndarray) -> dict[str, np.ndarray]:
    """Four upper + four lower aggregations across the three thresholds."""
    return {
        "u_mean": np.mean(upper, axis=1),
        "u_best": np.max(upper, axis=1),
        "u_median": np.median(upper, axis=1),
        "u_min": np.min(upper, axis=1),
        "l_mean": np.mean(lower, axis=1),
        "l_best": np.max(lower, axis=1),
        "l_median": np.median(lower, axis=1),
        "l_min": np.min(lower, axis=1),
    }


def _placebo_aggregate(agg: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    return {
        "p_u_mean": agg["u_mean"],
        "p_u_best": agg["u_best"],
        "p_l_mean": agg["l_mean"],
        "p_l_best": agg["l_best"],
    }


def _asset_task(args: tuple):
    """Compute real + circular-shift-placebo copula tail-dependence panels for
    one asset i.  args = (i, R, offsets); R is the (n_assets, T) log-return
    matrix (price-only)."""
    i, R, offsets = args
    i = int(i)
    R = np.asarray(R, dtype=np.float64)
    offsets = np.asarray(offsets, dtype=np.int64)
    Ps = np.empty_like(R)
    for a in range(R.shape[0]):
        Ps[a] = np.roll(R[a], int(offsets[a]))

    real_agg: dict[str, np.ndarray] = {}
    placebo_agg: dict[str, np.ndarray] = {}
    for kind, M in (("real", R), ("placebo", Ps)):
        x = M[i]
        others = np.delete(M, i, axis=0)
        y = np.mean(others, axis=0)
        upper, lower = _rolling_tail_dependence(x, y, W_COP, TAUS)
        agg = _aggregate_tail(upper, lower)
        if kind == "real":
            real_agg = agg
        else:
            placebo_agg = _placebo_aggregate(agg)
    return i, real_agg, placebo_agg


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c69_{n_assets}x{n_bars}"


def build_features(log_return: np.ndarray, n_workers: int = 4,
                  force: bool = False) -> dict:
    """Compute (or resume) the real + circular-shift-placebo copula
    tail-dependence panels with per-(asset,kind,key) .npy checkpoints and a
    combined features npz cache.  No git commits."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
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
        tasks = [(i, R, offsets) for i in pending]
        if n_workers and n_workers > 1:
            from multiprocessing import Pool

            with Pool(processes=int(n_workers)) as pool:
                for i2, real, placebo in pool.imap_unordered(_asset_task, tasks):
                    _save(i2, real, placebo)
                    results[(i2, "real")] = real
                    results[(i2, "placebo")] = placebo
                    done += 1
                    print(f"[C69] copula tail-dependence ckpt progress: {done}/{len(pending)} assets "
                          f"({len(list(cd.glob('*.npy')))}/{total_files} files on disk)", flush=True)
        else:
            for args in tasks:
                i2, real, placebo = _asset_task(args)
                _save(i2, real, placebo)
                results[(i2, "real")] = real
                results[(i2, "placebo")] = placebo
                done += 1
                print(f"[C69] copula tail-dependence ckpt progress: {done}/{len(pending)} assets "
                      f"({len(list(cd.glob('*.npy')))}/{total_files} files on disk)", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=np.float32) for k in real_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=np.float32) for k in placebo_keys}
    for i in range(n_assets):
        for k in real_keys:
            real[k][i] = results[(i, "real")][k]
        for k in placebo_keys:
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **placebo)
    print(f"[C69] wrote rolling empirical copula tail-dependence features cache: "
          f"{FEATURES_CACHE}", flush=True)
    print(f"[C69] copula tail-dependence panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 69:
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
        raise SystemExit("FATAL: C69 panel invalid")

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
            "note": "C69 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 69,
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
        "campaign": 69,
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
        "copula_params": {
            "measure": "rolling_empirical_copula_tail_dependence",
            "basket": "equal_weight_other_9",
            "thresholds": list(TAUS),
            "window_W": W_COP,
            "min_window": MIN_WINDOW,
            "aggregations": {
                "upper": ["mean", "best", "median", "min"],
                "lower": ["mean", "best", "median", "min"],
            },
            "dev_keys": list(DEV_KEYS),
            "placebo_keys": list(PLACEBO_KEYS),
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(PLACEBO_KEYS),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_circular_shift_of_log_return",
            "standardization": "causal log-return vs equal-weight other-9 basket; "
                               "trailing empirical copula tail dependence at "
                               "tau=0.90/0.95/0.99 with W_COP=256; four upper and "
                               "four lower aggregations across thresholds; "
                               "runner seasonal same-(weekday,tod) expanding z-score "
                               "over trailing lookback L; rank-based cross-sectional "
                               "tercile positions",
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
        "campaign": 69,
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