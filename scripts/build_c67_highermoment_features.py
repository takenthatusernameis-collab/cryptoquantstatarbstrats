#!/usr/bin/env python3
"""C67 feature build -- real USDT-M linear perp price-only ROLLING-WINDOW
HIGHER-MOMENT (SKEWNESS / EXCESS-KURTOSIS) REVERSAL stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C66)
------------------------------------------------------------------------
C67 is a univariate, price-only higher-moment / distributional family: for
each asset i and bar t, the causal log-return r_i[t] = log(c_i[t]/c_i[t-1])
is summarized over a trailing window W by its sample skewness g1 and excess
kurtosis g2 (biased population moments, Gaussian-normalized):

    m1[t] = mean_t(r_i)
    m2[t] = mean_t(r_i^2)
    m3[t] = mean_t(r_i^3)
    m4[t] = mean_t(r_i^4)
    v[t]  = m2 - m1^2
    g1[t] = (m3 - 3 m1 m2 + 2 m1^3) / v^1.5            (skewness)
    g2[t] = (m4 - 4 m1 m3 + 6 m1^2 m2 - 3 m1^4) / v^2 - 3   (excess kurtosis)

Two window lengths are used: W_short=64 and W_long=256 bars (trailing, with a
32-bar expanding fallback before the window is available; the first 32 bars
use an expanding window).  Four DEV signals are skew_short (W=64),
skew_long (W=256), kurt_short (W=64), and kurt_long (W=256).  Four PLACEBO
signals are the identical functional on the per-asset temporally i.i.d.-permuted
return series (seed 20261464-derived), preserving the marginal distribution
but destroying serial dependence in the higher moments.  The panels are the
raw g1/g2 values (0 when v<=0/non-finite); the runner z-scores each against
its same-(weekday,tod) expanding seasonal baseline over trailing lookback L
and runs the pre-registered costed OOS grid.  Positions are cross-sectional
top/bottom tercile (rank-based), so extreme kurtosis values are rank-robust.

This is DISTINCT from C65 univariate linear autocorrelation / Ljung-Box Q
(second-moment linear predictability), C66 multi-horizon volatility-scaled
time-series momentum/reversal (first-moment weighted trend + vol scaling),
C64 cross-asset lead-lag / information flow (uses other assets), C61
return-sign run-length, C62 absolute-excursion volatility run-length, C63
mean-square-error area, C60 MF-DFA (integrated-series q-scaling), C59
Hurst/R/S rescaled-range long-memory scaling (level R/S slope), C58 Fractal
Efficiency, C57 Excess Entropy, C56 Haar Wavelet-Packet Entropy, and C42-C55
volume-weighted even-power moments (volume-weighted, cross-sectional, even
powers only).  C67 is price-only (perp_close), volume-free, and targets the
3rd/4th central moments (skewness / excess kurtosis) of the return
distribution over rolling windows.  NOT the stale legacy_c67_varratio block
(renamed legacy_c67_varratio_*; non-evidence).

The vectorized rolling-moment computation is verified equal to an independent
naive explicit per-bar reference (maxdiff < 1e-12) and to a brute-force
permutation check in scripts/selftest_c67.py, and is kernel-distinct from
the C66 TSMOM, C65 autocorrelation, C64 lead-lag, C61/C62 run-length, C59
R/S Hurst, C58 efficiency, and C60 MF-DFA families.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign67_highermoment_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        abs_ret         float32 |log_return_t| (absolute return magnitude)
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

The runner loads the 8 real/placebo higher-moment panels and z-scores each
against its same-(weekday,tod) seasonal baseline over trailing lookback L,
then runs the pre-registered costed OOS grid.  The test file MUST include
a brute-force equality check (maxdiff < 1e-12) of the vectorized rolling
skewness/excess-kurtosis vs an independent naive explicit reference,
placebo sanity, NaN propagation, determinism, scoring/positions, AND
kernel-distinctness vs ALL prior families C1-C66.  Price-only
(perp_close), volume-free.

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
DST_DIR = ROOT / "data" / "cache" / "campaign67_highermoment_5m"
DST_META = ROOT / "data" / "cache" / "campaign67_highermoment_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign67_highermoment_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign67_highermoment_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign67_highermoment_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

W_SHORT = 64
W_LONG = 256
FALLBACK_W = 32
WINDOWS = {"skew_short": W_SHORT, "skew_long": W_LONG,
           "kurt_short": W_SHORT, "kurt_long": W_LONG}
MEASURE_KEYS = ("skew_short", "skew_long", "kurt_short", "kurt_long")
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
            ar = np.asarray(z["abs_ret"], dtype=float)
            fr = np.asarray(z["funding_rate"], dtype=float)
            sg = np.asarray(z["sign"], dtype=int)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lr, ar, fr, sg))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lr).all():
            return False
        if not np.isfinite(ar).all():
            return False
        if not np.isnan(fr).all():
            return False
        if not np.isin(sg, [-1, 0, 1]).all():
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
    if int(meta.get("campaign") or 0) != 67:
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


def build_panel() -> dict:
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

    if DST_DIR.exists() and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C67 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 67,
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
        abs_ret = np.abs(log_return)
        sign = np.zeros_like(log_return, dtype=np.int8)
        sign[1:] = np.sign(log_return[1:]).astype(np.int8)
        funding = np.full(len(grid), np.nan, dtype=np.float64)

        out = {
            "index_ms": grid.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_return": log_return.astype(np.float32),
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
                "abs_ret": int(np.isnan(np.asarray(z["abs_ret"], dtype=float)).sum()),
                "sign": int(np.isnan(np.asarray(z["sign"], dtype=float)).sum()),
            }

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 67,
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
        "highermoment_params": {
            "measure": "rolling_window_higher_moment_skew_excess_kurtosis_reversal",
            "formula": "r_i[t]=log(c_i[t]/c_i[t-1]); trailing-window central moments "
                       "m1..m4 over [t-W+1,t]; v=m2-m1^2; "
                       "skew=(m3-3*m1*m2+2*m1^3)/v^1.5; "
                       "excess_kurt=(m4-4*m1*m3+6*m1^2*m2-3*m1^4)/v^2-3; "
                       "0 when v<=0/non-finite. W_short=64, W_long=256, "
                       "fallback_W=32 (expanding early). "
                       "Placebo: per-asset i.i.d. permutation of r_i (seed "
                       "20261464-derived), recompute the identical functional.",
            "window_W_short": W_SHORT,
            "window_W_long": W_LONG,
            "fallback_W": FALLBACK_W,
            "windows": dict(WINDOWS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_temporally_iid_permutation_of_return_series",
            "standardization": "causal log-return r[0]=0; trailing rolling skewness / "
                               "excess kurtosis over W_short=64 / W_long=256 with "
                               "fallback_W=32 expanding early; 0 when v<=0/non-finite; "
                               "seasonal same-(weekday,tod) expanding z-score; "
                               "rank-based cross-sectional tercile positions",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "abs_ret=|log_return|; funding_rate all-NaN control (USDT-M funding "
            "unreachable); sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes, per asset and window in {W_short=64,W_long=256}, the "
            "trailing rolling skewness and excess kurtosis of the causal log-return "
            "(fallback_W=32 expanding early; 0 when v<=0/non-finite), plus the "
            "identical functional on the per-asset i.i.d.-permuted-placebo return "
            "series (seed 20261464-derived). Single-leg dollar-neutral perp PnL "
            "with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: metric 0 "
            "when v<=0/non-finite (real, gap-free derived inputs); seasonal stats "
            "NaN-aware min_periods excluding NaN obs; NaN-score bars weight 0."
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
            "abs_ret": "|log_return|; always finite",
            "funding_rate": "all-NaN control only (USDT-M funding unreachable in this environment)",
            "sign": "sign(log_return) (+1/-1/0); always finite",
            "runner_nan": "rolling skew/kurt finite when the trailing window has n>0 and v>0; "
                          "0 otherwise (fallback_W=32 expanding early); seasonal z-score "
                          "NaN where baseline min_periods/std degenerate; NaN-score bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 67,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C67 features are a read-only derivation of real C312 USDT-M 5m perp_close "
                "(log_return derived); rolling-window skewness/excess-kurtosis uses only "
                "perp_close (price-only, volume-free); no network, no fabrication, no resampling.",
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
        "campaign": 67,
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


# ------------------------------------------------------- rolling higher moments
def _iid_permuted_surrogate(x: np.ndarray, seed) -> np.ndarray:
    """Return an i.i.d. permutation of x (same marginal, destroyed serial geometry)."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _rolling_moments(r: np.ndarray, W: int, fallback: int = FALLBACK_W):
    """Trailing mean / skewness / excess-kurtosis over [t-W+1,t] (expanding
    early with `fallback` before W is available); 0 when v<=0/non-finite.
    Vectorized via cumulative sums of r, r^2, r^3, r^4."""
    r = np.asarray(r, dtype=np.float64)
    T = len(r)
    m = np.zeros(T, dtype=np.float64)
    skew = np.zeros(T, dtype=np.float64)
    kurt = np.zeros(T, dtype=np.float64)
    if T == 0:
        return m, skew, kurt
    r2 = r * r
    r3 = r2 * r
    r4 = r2 * r2

    def cum(x):
        return np.concatenate([[0.0], np.cumsum(x)])

    C1, C2, C3, C4 = cum(r), cum(r2), cum(r3), cum(r4)
    t = np.arange(T, dtype=np.int64)
    win = np.where(t + 1 >= W, W, np.where(t + 1 >= fallback, fallback, t + 1))
    start = np.maximum(0, t - win + 1)
    cnt = (t + 1 - start).astype(np.float64)
    s1 = C1[t + 1] - C1[start]
    s2 = C2[t + 1] - C2[start]
    s3 = C3[t + 1] - C3[start]
    s4 = C4[t + 1] - C4[start]
    with np.errstate(divide="ignore", invalid="ignore"):
        m_ = s1 / cnt
        e2 = s2 / cnt
        e3 = s3 / cnt
        e4 = s4 / cnt
        v = e2 - m_ * m_
        s3c = e3 - 3.0 * m_ * e2 + 2.0 * m_ ** 3
        s4c = e4 - 4.0 * m_ * e3 + 6.0 * m_ * m_ * e2 - 3.0 * m_ ** 4
        skew_ = np.where(v > 0, s3c / np.power(v, 1.5), 0.0)
        kurt_ = np.where(v > 0, s4c / np.power(v, 2.0) - 3.0, 0.0)
    m = np.where(np.isfinite(m_), m_, 0.0)
    skew = np.where(np.isfinite(skew_), skew_, 0.0)
    kurt = np.where(np.isfinite(kurt_), kurt_, 0.0)
    return m, skew, kurt


def _highermoment_bases(r: np.ndarray) -> dict:
    """Return the four real bases (skew_short, skew_long, kurt_short,
    kurt_long) for one return series."""
    out = {}
    for key in MEASURE_KEYS:
        _, sk, ku = _rolling_moments(r, WINDOWS[key])
        out[key] = sk if key.startswith("skew") else ku
    return out


def _asset_task(args: tuple):
    i, r, seeds = args
    r = np.asarray(r, dtype=np.float64)
    real = _highermoment_bases(r)
    placebo = _highermoment_bases(_iid_permuted_surrogate(r, (PLACEBO_SEED, int(i))))
    return int(i), real, placebo


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c67_{n_assets}x{n_bars}"


def build_features(log_return: np.ndarray, n_workers: int = 4, force: bool = False) -> dict:
    """Compute (or resume) the real + i.i.d.-permuted-placebo rolling higher-
    moment panels with per-(asset,kind,key) .npy checkpoints and a combined
    features npz cache.  No git commits are made."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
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

    from concurrent.futures import ProcessPoolExecutor, as_completed

    if pending:
        n_workers = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            futs = [ex.submit(_asset_task, (i, R[i], None)) for i in pending]
            for fut in as_completed(futs):
                i, real, placebo = fut.result()
                results[(i, "real")] = real
                results[(i, "placebo")] = placebo
                for k in KEYS_ALL:
                    np.save(_cf("real", i, k), real[k])
                    np.save(_cf("placebo", i, k), placebo[k])
                done += 1
                print(f"[C67] higher-moment ckpt progress: {done}/{total} assets "
                      f"({len(list(cd.glob('*.npy')))}/{len(KEYS_ALL) * n_assets * 2} files on disk)",
                      flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **{k + "_placebo": placebo[k] for k in KEYS_ALL})
    print(f"[C67] wrote rolling higher-moment features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C67] higher-moment panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 67:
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
    ap.add_argument("--workers", type=int, default=4, help="feature-build workers (0=auto)")
    args = ap.parse_args(argv)

    panel = build_panel()
    n_assets = int(panel.get("n_symbols") or 0)
    n_bars = int(panel.get("n_grid_bars") or 0)
    if n_assets < 10 or n_bars <= 0:
        raise SystemExit("FATAL: C67 panel invalid")

    log_return = np.empty((n_assets, n_bars), dtype=np.float32)
    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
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
            "note": "C67 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 67,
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
        "campaign": 67,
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
        "highermoment_params": {
            "measure": "rolling_window_higher_moment_skew_excess_kurtosis_reversal",
            "window_W_short": W_SHORT,
            "window_W_long": W_LONG,
            "fallback_W": FALLBACK_W,
            "windows": dict(WINDOWS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_temporally_iid_permutation_of_return_series",
            "standardization": "r[0]=0; trailing rolling skewness / excess kurtosis "
                               "over W_short=64 / W_long=256 with fallback_W=32 expanding "
                               "early; 0 when v<=0/non-finite; seasonal same-(weekday,tod) "
                               "expanding z-score; rank-based cross-sectional tercile positions",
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
        "campaign": 67,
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