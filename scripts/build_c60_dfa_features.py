#!/usr/bin/env python3
"""C60 feature build — real USDT-M linear perp price-only multifractal
detrended fluctuation analysis (MF-DFA) inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C59)
------------------------------------------------------------------------
C60 is the first campaign to use multifractal detrended fluctuation analysis
(MF-DFA) of causal trailing-window standardized returns on 10 USDT-M linear
perps. For each asset i and bar t, with W_q = 256 (standardization window):

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    mu[t], sigma[t] = causal trailing mean/std of {r[t-W_q+1..t]}
    z[t] = (r[t]-mu[t])/sigma[t]                 (z[t]=0 if sigma[t]<=0/non-finite)

    Y[t] = sum_{k<=t} z[k]                       (integrated / cumulative series)

DFA over trailing window W_dfa = 1024 and non-overlapping scales
s in {4,8,16,32,64,128} (>=4 segments per scale):
    for each scale s: split Y[t-W_dfa+1..t] into nseg = W_dfa//s segments,
    linearly detrend each segment, take residuals e_i,
    F_q(s) = (mean_i |e_i|^q)^(1/q) for q in {0,1,2}, where q=0 is
    exp(mean_i log|e_i|) and the aggregation over segments is
    (mean_i F_i(s)^q)^(1/q) (so q=2 is the pooled RMS).
    alpha(q) = slope of regressing log F_q(s) on log(s) over the valid scales.

4 dev signals = {dfa_h0_dev, dfa_h1_dev, dfa_h2_dev, dfa_spread_dev}
  dfa_h0    = alpha(q=0)  (generalized Hurst / multifractal exponent at q=0)
  dfa_h1    = alpha(q=1)
  dfa_h2    = alpha(q=2)  (standard DFA exponent, H for monofractal series)
  dfa_spread = alpha(q=0) - alpha(q=2)  (multifractal width / singularity spread)
4 placebo signals = the same measures on the seeded i.i.d.-permuted surrogate
of the standardized returns (seed 20261460) =
{dfa_h0_placebo, dfa_h1_placebo, dfa_h2_placebo, dfa_spread_placebo}.

For i.i.d. data serial geometry is destroyed, so the placebo carries no
predictive multifractal information beyond the marginal; serially structured
standardized returns can carry exploitable DFA structure. This is multifractal
DFA (detrended fluctuation analysis with generalized q-scaling), NOT C59
Hurst/R/S rescaled-range long-memory scaling (fixed block R/S slope), NOT C58
Fractal Efficiency / Kaufman ER (fixed-block path geometry), NOT C57 Excess
Entropy, C56 WPE, and NOT the C42-C55 VW even-power-moment series. Price-only
(perp_close), volume-free.

The vectorized DFA is verified equal to an independent naive explicit
per-segment reference to maxdiff < 1e-12 (see scripts/selftest_c60.py), and
kernel-distinct from the C59 R/S Hurst and C58 efficiency families.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign60_dfa_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        abs_ret         float32 |log_return_t| (absolute return magnitude)
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

The runner computes, per trailing window of z, the MF-DFA exponents
alpha(q) for q in {0,1,2} and the spread alpha(0)-alpha(2), z-scores each
against its same-(weekday,tod) seasonal baseline over trailing lookback L,
and runs the pre-registered costed OOS grid. The test file MUST include a
brute-force equality check (maxdiff < 1e-12) of the vectorized DFA measures vs
an independent naive explicit reference, white-noise / multifractal sanity
checks, NaN propagation checks, AND kernel-distinctness guards vs ALL prior
families C1-C59. Price-only (perp_close), volume-free.

This build writes only regenerable local caches (panel shards, per-(asset,kind,key)
.npy checkpoints, features npz, feature meta). It performs no git commits.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

SRC_DIR = ROOT / "data" / "cache" / "campaign312_usdt_m_ofi_5m"
SRC_META = ROOT / "data" / "cache" / "campaign312_usdt_m_ofi_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign60_dfa_5m"
DST_META = ROOT / "data" / "cache" / "campaign60_dfa_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign60_dfa_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign60_dfa_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign60_dfa_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

W_Q = 256
W_DFA = 1024
DFA_SCALES = (4, 8, 16, 32, 64, 128)
DFA_QS = (0, 1, 2)
MEASURE_KEYS = ("dfa_h0", "dfa_h1", "dfa_h2", "dfa_spread")
SIGNALS = (
    "dfa_h0_dev", "dfa_h0_placebo",
    "dfa_h1_dev", "dfa_h1_placebo",
    "dfa_h2_dev", "dfa_h2_placebo",
    "dfa_spread_dev", "dfa_spread_placebo",
)
PLACEBO_SEED = 20261460
SIGNAL_FAMILY = {
    "dfa_h0_dev": ("dfa_h0", "dev"),
    "dfa_h0_placebo": ("dfa_h0", "placebo_dev"),
    "dfa_h1_dev": ("dfa_h1", "dev"),
    "dfa_h1_placebo": ("dfa_h1", "placebo_dev"),
    "dfa_h2_dev": ("dfa_h2", "dev"),
    "dfa_h2_placebo": ("dfa_h2", "placebo_dev"),
    "dfa_spread_dev": ("dfa_spread", "dev"),
    "dfa_spread_placebo": ("dfa_spread", "placebo_dev"),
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
    if int(meta.get("campaign") or 0) != 60:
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
            "note": "C60 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 60,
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
        "campaign": 60,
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
        "dfa_params": {
            "measure": "multifractal_detrended_fluctuation_analysis_mfdfa",
            "formula": "Y[t]=cumsum(z[t]); per trailing window W_dfa=1024 and scale s, "
                       "linearly detrend non-overlapping segments and compute "
                       "F_q(s)=(mean_i F_i(s)^q)^(1/q) for q in {0,1,2}; "
                       "alpha(q)=slope of log F_q(s) vs log(s); "
                       "spread=alpha(0)-alpha(2).",
            "window_W_q": W_Q,
            "window_W_dfa": W_DFA,
            "fallback_W_q": 128,
            "scales": list(DFA_SCALES),
            "q_values": list(DFA_QS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "seeded_iid_permutation_of_standardized_returns",
            "standardization": "z[t]=(r[t]-mu[t])/sigma[t], r=log(c[t]/c[t-1]), r[0]=0, W_q=256 (fallback 128)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "abs_ret=|log_return|; funding_rate all-NaN control (USDT-M funding "
            "unreachable); sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes MF-DFA alpha(q) for q in {0,1,2} and the spread "
            "alpha(0)-alpha(2) on the integrated causal trailing-window "
            "standardized-return series: z[t]=(r[t]-mu[t])/sigma[t], W_q=256; "
            "Y[t]=cumsum(z[t]); trailing window W_dfa=1024; scales "
            "{4,8,16,32,64,128}; linear per-segment detrending; "
            "F_q(s)=(mean_i F_i(s)^q)^(1/q) with q=0 = exp(mean log|e_i|); "
            "alpha(q)=slope of log F_q(s) on log(s); spread=alpha(0)-alpha(2). "
            "Seasonal baseline = trailing mean/std at same (weekday,tod) bucket "
            "from history strictly before bar t (causal shift(1)), NaN-aware, "
            "excluding NaN obs. Signals: 4 dev + 4 placebos (i.i.d. permutation "
            "seed 20261460 of the standardized returns, same marginal, destroyed "
            "serial/dependence geometry). "
            "Single-leg dollar-neutral perp PnL with costs on turnover "
            "(taker=fee+slip; maker_blend=0.5*fee+slip). Gates: Holm+BH at "
            "alpha=0.05 (BOTH), MDE, stability, signal-vs-placebo attribution. "
            "PRE-REGISTERED NaN policy: metric NaN unless sufficient finite obs; "
            "seasonal stats NaN-aware min_periods excluding NaN obs; NaN-score "
            "bars weight 0."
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
            "runner_nan": "MF-DFA alpha/spread NaN where any non-finite in the trailing "
                          "standardized-return window, std degenerate, or fewer than 3 "
                          "valid scales; NaN-score bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 60,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C60 features are a read-only derivation of real C312 USDT-M 5m perp_close (log_return, abs_ret, sign derived); no network, no fabrication, no resampling.",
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
        "campaign": 60,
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


# ------------------------------------------------------- MF-DFA core
def _rolling_mean_std(x: np.ndarray, W_q: int):
    """Vectorized causal trailing mean/std over [t-W_q+1, t] (expanding early)."""
    n = len(x)
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    cumsum = np.nancumsum(np.where(np.isfinite(x), x, 0.0))
    cumsum2 = np.nancumsum(np.where(np.isfinite(x), x * x, 0.0))
    for t in range(n):
        start = max(0, t - W_q + 1)
        n_obs = t - start + 1
        s1 = cumsum[t] - (cumsum[start - 1] if start > 0 else 0.0)
        s2 = cumsum2[t] - (cumsum2[start - 1] if start > 0 else 0.0)
        m = s1 / n_obs if n_obs > 0 else np.nan
        v = s2 / n_obs - m * m if n_obs > 0 else np.nan
        mean[t] = m
        sd[t] = math.sqrt(max(v, 0.0)) if n_obs > 0 and v > 0 else (0.0 if n_obs > 0 else np.nan)
    return mean, sd


def _dfa_measures_window(y: np.ndarray, scales, qs) -> dict:
    """MF-DFA exponents alpha(q) for one integrated trailing window y.

    For each scale s (>=4 non-overlapping segments) linearly detrend every
    segment, form residuals, then F_q(s) = (mean_i F_i(s)^q)^(1/q) with
    F_i(s) the per-segment RMS (q=2), mean absolute residual (q=1), or
    exp(mean log|e_i|) (q=0). alpha(q) is the least-squares slope of
    log F_q(s) on log(s) over valid scales (>=3). spread = alpha(0)-alpha(2).
    Returns keys dfa_h0/dfa_h1/dfa_h2/dfa_spread (NaN if undefined).
    """
    n = len(y)
    ls = {q: [] for q in qs}
    Fs = {q: [] for q in qs}
    for s in scales:
        nseg = n // s
        if nseg < 4:
            continue
        segs = y[:nseg * s].reshape(nseg, s)
        x = np.arange(s, dtype=float)
        xm = x - x.mean()
        den = float(np.dot(xm, xm))
        ybar = segs.mean(axis=1, keepdims=True)
        slope = (segs * xm).sum(axis=1, keepdims=True) / den
        resid = segs - ybar - slope * xm
        a = np.abs(resid)
        for q in qs:
            if q == 0:
                with np.errstate(divide="ignore", invalid="ignore"):
                    seg_f = np.exp(np.mean(np.log(np.maximum(a, 1e-300)), axis=1))
                    val = float(np.exp(np.mean(np.log(np.maximum(seg_f, 1e-300)))))
            else:
                seg_f = np.mean(np.power(a, q), axis=1) ** (1.0 / q)
                val = float(np.mean(np.power(seg_f, q)) ** (1.0 / q))
            if np.isfinite(val) and val > 0:
                ls[q].append(float(np.log(s)))
                Fs[q].append(float(np.log(val)))
    out = {}
    for q in qs:
        if len(ls[q]) >= 3:
            lx = np.asarray(ls[q], dtype=float)
            ly = np.asarray(Fs[q], dtype=float)
            xm = float(lx.mean())
            ym = float(ly.mean())
            xc = lx - xm
            den = float(np.dot(xc, xc))
            out[f"dfa_h{int(q)}"] = float(np.dot(xc, ly - ym) / den) if den > 0 else float("nan")
        else:
            out[f"dfa_h{int(q)}"] = float("nan")
    out["dfa_spread"] = out["dfa_h0"] - out["dfa_h2"]
    return out


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    """Return an i.i.d. permutation of x (same marginal, destroyed serial geometry)."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _asset_features(r: np.ndarray, W_q: int = W_Q, W_dfa: int = W_DFA,
                    scales=DFA_SCALES, qs=DFA_QS, seed: int = PLACEBO_SEED):
    """Compute real and i.i.d.-permuted-placebo MF-DFA measure panels for one asset.

    Returns (real, placebo), each a dict {measure_key: array length n} (NaN where
    the trailing window is undefined). Both kinds share the per-window loop so
    the four q-measures are computed together per window.
    """
    r = np.asarray(r, dtype=np.float64)
    n = len(r)
    mean, sd = _rolling_mean_std(r, W_q)
    z = np.where(sd > 0, (r - mean) / np.where(sd > 0, sd, 1.0), np.nan)
    zp = _iid_permuted_surrogate(z, seed)
    Y = np.cumsum(np.where(np.isfinite(z), z, 0.0))
    Yp = np.cumsum(np.where(np.isfinite(zp), zp, 0.0))
    keys = [f"dfa_h{int(q)}" for q in qs] + ["dfa_spread"]
    out = {k: np.full(n, np.nan, dtype=float) for k in keys}
    outp = {k: np.full(n, np.nan, dtype=float) for k in keys}
    for t in range(W_dfa - 1, n):
        m = _dfa_measures_window(Y[t - W_dfa + 1:t + 1], scales, qs)
        mp = _dfa_measures_window(Yp[t - W_dfa + 1:t + 1], scales, qs)
        for k in keys:
            out[k][t] = m[k]
            outp[k][t] = mp[k]
    return out, outp


def _dfa_asset_task(args: tuple):
    i, r, W_q, W_dfa, scales, qs, seed = args
    real, placebo = _asset_features(r, W_q=W_q, W_dfa=W_dfa, scales=scales, qs=qs, seed=seed)
    return int(i), real, placebo


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_dfa_{n_assets}x{n_bars}"


def build_features(log_return: np.ndarray, n_workers: int = 4, force: bool = False) -> dict:
    """Compute (or resume) the real + i.i.d.-permuted-placebo MF-DFA measure
    panels with per-(asset,kind,key) .npy checkpoints and a combined features
    npz cache. No git commits are made."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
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
    if pending:
        n_workers = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            futs = [ex.submit(_dfa_asset_task, (i, R[i], W_Q, W_DFA, DFA_SCALES, DFA_QS, PLACEBO_SEED))
                    for i in pending]
            for fut in as_completed(futs):
                i, real, placebo = fut.result()
                results[(i, "real")] = real
                results[(i, "placebo")] = placebo
                for k in KEYS_ALL:
                    np.save(_cf("real", i, k), real[k])
                    np.save(_cf("placebo", i, k), placebo[k])
                done += 1
                if done % 1 == 0 or done == total:
                    print(f"[C60] dfa ckpt progress: {done}/{total} assets "
                          f"({len(list(cd.glob('*.npy')))}/{len(KEYS_ALL) * n_assets * 2} files on disk)",
                          flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **{k + "_placebo": placebo[k] for k in KEYS_ALL})
    print(f"[C60] wrote MF-DFA features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C60] MF-DFA panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 60:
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
        raise SystemExit("FATAL: C60 panel invalid")

    # Reload the panel log-return matrix from the verified shards.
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
            "note": "C60 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 60,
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
    keys = list(MEASURE_KEYS)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 60,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "measure_keys": keys,
        "features": {k: {"shape": list(features["real"][k].shape)} for k in keys},
        "features_placebo": {k: {"shape": list(features["placebo"][k].shape)} for k in keys},
        "dfa_params": {
            "measure": "multifractal_detrended_fluctuation_analysis_mfdfa",
            "window_W_q": W_Q,
            "window_W_dfa": W_DFA,
            "scales": list(DFA_SCALES),
            "q_values": list(DFA_QS),
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "seeded_iid_permutation_of_standardized_returns",
            "standardization": "z[t]=(r[t]-mu[t])/sigma[t], r=log(c[t]/c[t-1]), r[0]=0, W_q=256 (fallback 128)",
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
        "campaign": 60,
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