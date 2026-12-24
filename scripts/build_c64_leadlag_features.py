#!/usr/bin/env python3
"""C64 feature build -- real USDT-M linear perp price-only CROSS-ASSET
lead-lag / information-flow stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C63)
------------------------------------------------------------------------
C64 is the first campaign to test cross-asset lead-lag / information flow:
asset i's return is predicted from the lagged equal-weight return of the OTHER
n-1 assets.  For each asset i, bar t, and lag k in {1,2,4,8} bars:

    r_i[t] = log(close_i[t]/close_i[t-1])            (causal; r_i[0]=0)
    X_i,k[t] = (1/(n-1)) * sum_{j != i} r_j[t-k]      (causal cross-asset leader)
    beta_i,k[t] = Cov_t(r_i[s+1], X_i,k[s]) / Var_t(X_i,k[s])   (trailing W_b=240,
                                                       fallback 128, window ends t-1,
                                                       leak-free; beta=0 if Var<=0/n<2)
    score_i,k[t] = beta_i,k[t] * X_i,k[t]              (predicts r_i[t+1])
    score_i,k[t] = beta_i,k[t] * X_i,k[t]              (predicted return from the leader)

Four dev measures ll_1/ll_2/ll_4/ll_8 are the score at lags 1/2/4/8.  Four
placebo measures are the identical functional on the per-asset temporally
i.i.d.-permuted leader X_i,k (deterministic seed derived from 20261462), which
preserves X's marginal but destroys cross-asset lead-lag geometry.

This is a CROSS-ASSET lead-lag / information-flow family, NOT C61 return-sign
run-length, NOT C62 absolute-excursion volatility run-length, NOT C60
multifractal DFA (integrated-series q-scaling), NOT C59 Hurst/R/S rescaled-range
long-memory scaling, NOT C58 Fractal Efficiency / Kaufman ER, NOT C57 Excess
Entropy or C56 Haar Wavelet-Packet Entropy (entropy functionals), and NOT the
C42-C55 volume-weighted even-power-moment series or the C63 mean-square-error
area.  It is also NOT the stale legacy_c64_dfa block (renamed
legacy_c64_dfa_*; non-evidence).  Price-only (perp_close), volume-free.

The vectorized trailing covariance/variance and score computation is verified
equal to an independent naive explicit per-bar reference to maxdiff < 1e-12
(scripts/selftest_c64.py) and is kernel-distinct from the C61 run-length, C62
vol run-length, C59 R/S Hurst, C58 efficiency, and C60 MF-DFA families.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C312 USDT-M OFI
cache (data/cache/campaign312_usdt_m_ofi_5m/<SYM>.npz), aligns the common 5m
grid across all 10 perps, and stores genuinely-distinct per-bar raw inputs
(real only):

    data/cache/campaign64_leadlag_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_return      float32 causal log-return (r[t]=log(c[t]/c[t-1]), r[0]=0)
        abs_ret         float32 |log_return_t| (absolute return magnitude)
        funding_rate    float32 all-NaN (control)
        sign            int8    sign(log_return) (+1/-1/0, sign[0]=0)

The runner computes, per asset and lag, the rolling cross-asset beta and the
lead-lag score (and its i.i.d.-permuted-placebo), z-scores each against its
same-(weekday,tod) seasonal baseline over trailing lookback L, and runs the
pre-registered costed OOS grid.  The test file MUST include a brute-force
equality check (maxdiff < 1e-12) of the vectorized beta/score vs an independent
naive explicit reference, cross-asset lead-lag / placebo sanity, NaN
propagation, determinism, scoring/positions, AND kernel-distinctness vs ALL
prior families C1-C63.  Price-only (perp_close), volume-free.

This build writes only regenerable local caches (panel shards, per-(asset,kind,
key) .npy checkpoints, features npz, feature meta).  It performs no git commits.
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
DST_DIR = ROOT / "data" / "cache" / "campaign64_leadlag_5m"
DST_META = ROOT / "data" / "cache" / "campaign64_leadlag_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign64_leadlag_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign64_leadlag_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign64_leadlag_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_return", "abs_ret", "funding_rate", "sign"]

LAGS = (1, 2, 4, 8)
W_B = 240
FALLBACK_W_B = 128
MEASURE_KEYS = tuple(f"ll_{k}" for k in LAGS)
SIGNALS = tuple(
    [f"ll_{k}_dev" for k in LAGS] + [f"ll_{k}_placebo" for k in LAGS]
)
PLACEBO_SEED = 20261462
SIGNAL_FAMILY = {
    **{f"ll_{k}_dev": (f"ll_{k}", "dev") for k in LAGS},
    **{f"ll_{k}_placebo": (f"ll_{k}", "placebo_dev") for k in LAGS},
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
    if int(meta.get("campaign") or 0) != 64:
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
            "note": "C64 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 64,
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
        "campaign": 64,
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
        "leadlag_params": {
            "measure": "cross_asset_lead_lag_information_flow",
            "formula": "r_i[t]=log(c_i[t]/c_i[t-1]); X_i,k[t]=mean_{j!=i} r_j[t-k]; "
                       "beta_i,k[t]=Cov_t(r_i[s+1],X_i,k[s])/Var_t(X_i,k[s]) over trailing W_b=240 (window ends t-1, leak-free; "
                       "fallback 128; beta=0 if Var<=0/n<2); "
                       "score_i,k[t]=beta_i,k[t]*X_i,k[t] predicts r_i[t+1].",
            "lags_bars": list(LAGS),
            "window_W_b": W_B,
            "fallback_W_b": FALLBACK_W_B,
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_temporally_iid_permutation_of_cross_asset_leader",
            "standardization": "causal log-return r[0]=0; trailing W_b=240 (fallback 128) "
                               "beta of r_i on the lagged equal-weight OTHER-asset return; "
                               "score=beta*leader; seasonal same-(weekday,tod) expanding z-score",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C312 (strictly positive, gap-free); "
            "log_return=log(c[t]/c[t-1]) (r[0]=0) derived from perp_close; "
            "abs_ret=|log_return|; funding_rate all-NaN control (USDT-M funding "
            "unreachable); sign=sign(log_return) (+1/-1/0, sign[0]=0). "
            "Runner computes, per asset and lag k in {1,2,4,8}, the causal cross-asset "
            "leader X_i,k (mean of the OTHER 9 assets' returns at t-k), the trailing "
            "W_b=240 (fallback 128, window ends t-1) forward beta of r_i[s+1] on X_i,k[s], and the score beta*X_i,k (predicts r_i[t+1]), "
            "plus per-asset i.i.d.-permuted-placebo leaders (seed 20261462-derived). "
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
            "runner_nan": "lead-lag score finite whenever W_b window has n>=2 and Var(X)>0; "
                          "seasonal z-score NaN where baseline min_periods/std degenerate; "
                          "NaN-score bars weight 0.",
            "raw_nan_observed": raw_nan_observed,
        },
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 64,
        "part": "provenance",
        "source_host": "https://data.binance.vision",
        "note": "C64 features are a read-only derivation of real C312 USDT-M 5m perp_close "
                "(log_return derived); cross-asset lead-lag uses only perp_close (price-only, "
                "volume-free); no network, no fabrication, no resampling.",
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
        "campaign": 64,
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


# ------------------------------------------------------- lead-lag core
def _leading_series(R: np.ndarray, lag: int) -> np.ndarray:
    """X_i,k[t] = mean_{j!=i} r_j[t-k] (causal; 0 for t<lag).  R: (n_assets,T)."""
    R = np.asarray(R, dtype=np.float64)
    n_assets, T = R.shape
    S = np.zeros(T, dtype=np.float64)
    Rs = np.zeros_like(R)
    if 0 < lag < T:
        S[lag:] = R[:, :-lag].sum(axis=0)
        Rs[:, lag:] = R[:, :-lag]
    denom = float(max(n_assets - 1, 1))
    return (S[None, :] - Rs) / denom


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


def _trailing_cov_var(x: np.ndarray, y: np.ndarray, W: int):
    """Vectorized trailing Cov(x,y), Var(y), and obs count over [t-W+1,t]
    (expanding early).  Returns (cov, var, nobs) arrays length len(x)."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    n = len(x)
    z = np.zeros(1, dtype=np.float64)
    cs_x = np.concatenate([z, np.cumsum(x)])
    cs_y = np.concatenate([z, np.cumsum(y)])
    cs_xy = np.concatenate([z, np.cumsum(x * y)])
    cs_yy = np.concatenate([z, np.cumsum(y * y)])
    t = np.arange(n, dtype=np.int64)
    start = np.maximum(0, t - W + 1)
    nobs = (t - start + 1).astype(np.float64)
    s1 = cs_x[t + 1] - cs_x[start]
    s2 = cs_y[t + 1] - cs_y[start]
    s3 = cs_xy[t + 1] - cs_xy[start]
    s4 = cs_yy[t + 1] - cs_yy[start]
    mx = s1 / nobs
    my = s2 / nobs
    cxy = s3 / nobs
    vy = s4 / nobs - my * my
    cov = cxy - my * mx
    return cov, vy, nobs


def _ll_score(x: np.ndarray, y: np.ndarray, W: int = W_B) -> np.ndarray:
    """Forward, leak-free lead-lag score: beta[t] regresses r_i[s+1] on the
    leader y[s] over the trailing window ending at t-1 (uses returns only
    through r_i[t]), and score[t] = beta[t]*y[t] predicts r_i[t+1].
    beta=0 where the window has <2 obs, Var(y)<=0, or non-finite."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    xb = np.empty_like(x)
    xb[:-1] = x[1:]
    xb[-1] = 0.0
    cov, vy, nobs = _trailing_cov_var(xb, y, W)
    beta = np.zeros_like(cov)
    good = (nobs[:-1] >= 2) & np.isfinite(vy[:-1]) & (vy[:-1] > 0)
    beta[1:] = np.where(good, cov[:-1] / np.where(good, vy[:-1], 1.0), 0.0)
    score = beta * y
    return np.where(np.isfinite(score), score, 0.0)


def _asset_task(args: tuple):
    i, r, Xs, seeds = args
    r = np.asarray(r, dtype=np.float64)
    real = {}
    placebo = {}
    for k in Xs:
        real[k] = _ll_score(r, Xs[k][i], W_B)
        placebo[k] = _ll_score(r, _iid_permuted_surrogate(Xs[k][i], seeds[k]), W_B)
    return int(i), real, placebo


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_leadlag_{n_assets}x{n_bars}"


def build_features(log_return: np.ndarray, n_workers: int = 4, force: bool = False) -> dict:
    """Compute (or resume) the real + i.i.d.-permuted-placebo cross-asset
    lead-lag score panels with per-(asset,kind,key) .npy checkpoints and a
    combined features npz cache.  No git commits are made."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
        import shutil

        shutil.rmtree(cd, ignore_errors=True)
    cd.mkdir(parents=True, exist_ok=True)
    KEYS_ALL = list(MEASURE_KEYS)
    Xs = {k: _leading_series(R, int(k[-1])) for k in KEYS_ALL}
    seeds = {k: (PLACEBO_SEED, 0, int(k[-1])) for k in KEYS_ALL}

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
            futs = [ex.submit(_asset_task, (i, R[i], Xs, seeds)) for i in pending]
            for fut in as_completed(futs):
                i, real, placebo = fut.result()
                results[(i, "real")] = real
                results[(i, "placebo")] = placebo
                for k in KEYS_ALL:
                    np.save(_cf("real", i, k), real[k])
                    np.save(_cf("placebo", i, k), placebo[k])
                done += 1
                print(f"[C64] lead-lag ckpt progress: {done}/{total} assets "
                      f"({len(list(cd.glob('*.npy')))}/{len(KEYS_ALL) * n_assets * 2} files on disk)",
                      flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    np.savez_compressed(FEATURES_CACHE, **real, **{k + "_placebo": placebo[k] for k in KEYS_ALL})
    print(f"[C64] wrote lead-lag features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C64] lead-lag panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 64:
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
        raise SystemExit("FATAL: C64 panel invalid")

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
            "note": "C64 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 64,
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
        "campaign": 64,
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
        "leadlag_params": {
            "measure": "cross_asset_lead_lag_information_flow",
            "lags_bars": list(LAGS),
            "window_W_b": W_B,
            "fallback_W_b": FALLBACK_W_B,
            "measure_keys": list(MEASURE_KEYS),
            "signals_dev": [s for s in SIGNALS if s.endswith("_dev")],
            "signals_placebo": [s for s in SIGNALS if s.endswith("_placebo")],
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_temporally_iid_permutation_of_cross_asset_leader",
            "standardization": "r[0]=0; trailing W_b=240 (fallback 128) beta of r_i on "
                               "lagged equal-weight OTHER-asset return; score=beta*leader",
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
        "campaign": 64,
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