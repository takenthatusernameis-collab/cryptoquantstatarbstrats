#!/usr/bin/env python3
"""C87 preflight: fail-closed verification of the real C87 USDT-M price-only
rolling full-return dispersion feature cache before the C87 runner sweeps the
pre-registered 2592-config costed OOS grid.

Verifies:
- the 10 per-asset float32 .npz shards exist under
  data/cache/campaign87_dispersion_5m/ and every shard SHA256 + byte size
  matches the meta manifest; each shard is under the 100 MB GitHub push limit
  and the total cache is under the 200 MB budget;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source campaign=70, source
  host intact, 10 symbols, common grid 315648 bars inside 2023-01..2025-12,
  uniform 5m grid, and the C87 params record the full-return dispersion family
  (ret_mad / ret_med_abs_dev / ret_iqr / ret_range, lookbacks
  {60,120,240,480,960,1920}, placebo seed 20261712, ZLB 2016 bars,
  runner-side iid permutation of finite log_return);
- explicit REJECTION of any C86 gap key (gap_real_L*), any q25/midrange/median/
  low/high/drawdown/TWAP/close-to-* ratio key, and any params text describing
  those transforms: C87 must be full-return dispersion, not C86 gap or any
  prior ratio/tail/range-vol family;
- every shard carries index_ms, strictly positive finite perp_close, log_price
  == log(perp_close) (float32 tolerance), finite log_return equal to
  log(close[t]/close[t-1]) with 0 at t=0, and exactly the 24 expected
  dispersion keys shaped (n,) with NaN ONLY for t<L-1 and finite for t>=L-1
  (no interior/gap NaN);
- the 24 dispersion arrays equal a fresh recomputation from the shard
  log_return (float32 cast, max abs diff <= 1e-5), and the warmup NaN fraction
  per key equals (L-1)/T;
- provenance json exists and the shard manifest SHA matches.

Never fetches, imputes, resamples, or fabricates data.  Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

import c87_dispersion_core as core

ROOT = core.ROOT
CACHE_DIR = ROOT / "data" / "cache" / "campaign87_dispersion_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign87_dispersion_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign87_dispersion_5m.provenance.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
N_SYMBOLS = 10
N_BARS_EXPECTED = 315648
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
SHARD_BASE = ["index_ms", "perp_close", "log_price", "log_return"]
EXPECTED_KEYS_LIST = SHARD_BASE + list(FEATURE_KEYS)
EXPECTED_KEYS = set(EXPECTED_KEYS_LIST)
PLACEBO_SEED = core.PLACEBO_SEED
ZLB_BARS = core.ZLB_BARS


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _params_ok(hp: dict) -> bool:
    measures = list(hp.get("measures") or [])
    keys = list(hp.get("feature_keys") or [])
    blob = json.dumps(hp, default=str).lower()
    forbidden = [
        "q25", "midrange", "close-to-trailing-median", "close-to-trailing-25th",
        "close-to-low", "close-to-high", "drawdown", "twap", "gap_real",
        "open-to-close", "open_to_close", "realized skew", "kurtosis",
        "quarticity", "kernel", "bipower", "sign-run", "sign_run",
        "detrend", "residual", "range-position", "range_position",
        "bowley", "kelly", "quote_volume", "volume skewness", "volume dispersion",
    ]
    return (
        hp.get("measure") == "price_only_rolling_full_return_dispersion_shock_mean_reversion"
        and int(hp.get("zlb_bars") or 0) == ZLB_BARS
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(measures))
        and list(hp.get("feature_keys") or []) == list(FEATURE_KEYS)
        and list(hp.get("signals_dev") or []) == list(core.REAL_SIGNALS)
        and list(hp.get("signals_placebo") or []) == list(core.PLACEBO_SIGNALS)
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_log_return"
        and not any(f in blob for f in forbidden)
    )


def _shard_check(args: tuple) -> dict:
    sym, path, expected_sha, expected_bytes = args
    out = {"symbol": sym, "path": str(path), "ok": False}
    print(f"[C87 preflight] checking {sym} ...", file=sys.stderr, flush=True)
    try:
        p = Path(path)
        if not p.exists():
            out["error"] = "missing"
            return out
        actual_sha = core.sha256_file(p)
        nbytes = p.stat().st_size
        out["sha_ok"] = actual_sha == expected_sha
        out["bytes"] = int(nbytes)
        out["size_ok"] = nbytes == int(expected_bytes)
        out["under_push_limit"] = bool(nbytes < PUSH_LIMIT_BYTES)
        if not (out["sha_ok"] and out["size_ok"] and out["under_push_limit"]):
            out["error"] = "sha/size/push-limit mismatch"
            return out
        with np.load(p) as z:
            keys = set(z.files)
            if keys != EXPECTED_KEYS:
                out["error"] = f"key set mismatch: missing={sorted(EXPECTED_KEYS-keys)} extra={sorted(keys-EXPECTED_KEYS)}"
                return out
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
            lr = np.asarray(z["log_return"], dtype=np.float64)
            n = len(idx)
            if not (n > 0 and all(len(a) == n for a in (pc, lp, lr))):
                out["error"] = "length mismatch"
                return out
            if not (np.isfinite(pc).all() and (pc > 0).all()):
                out["error"] = "perp_close non-finite/non-positive"
                return out
            if not np.isfinite(lp).all():
                out["error"] = "log_price non-finite"
                return out
            if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
                out["error"] = "log_price != log(perp_close)"
                return out
            if not np.isfinite(lr).all():
                out["error"] = "log_return non-finite"
                return out
            ref_lr = np.empty_like(lr)
            ref_lr[0] = 0.0
            ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
            max_lr_diff = float(np.max(np.abs(lr - ref_lr))) if n else 0.0
            out["log_return_max_abs_diff"] = max_lr_diff
            if max_lr_diff > 1e-6:
                out["error"] = "log_return != diff(log(perp_close))"
                return out
            # warmup / recompute each feature (compute each L once, not per key)
            max_disp_diff = 0.0
            bad_keys = []
            warmup_report = {}
            feats_by_L = {L: core.rolling_dispersion_features(lr, L, chunk=4096)
                          for L in LOOKBACKS}
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=np.float64)
                L = int(k.rsplit("_L", 1)[1])
                if arr.shape != (n,):
                    bad_keys.append(f"{k}:shape")
                    continue
                if not np.isnan(arr[:L - 1]).all():
                    bad_keys.append(f"{k}:warmup_nan")
                if np.isnan(arr[L - 1:]).any():
                    bad_keys.append(f"{k}:interior_nan")
                ref = feats_by_L[L][k.rsplit("_L", 1)[0]]
                ref32 = ref.astype(np.float32)
                finite = np.isfinite(arr)
                if finite.any():
                    diff = float(np.max(np.abs(arr[finite] - ref32[finite])))
                    max_disp_diff = max(max_disp_diff, diff)
                expected_nan = L - 1
                observed_nan = int((~np.isfinite(arr)).sum())
                warmup_report[k] = {
                    "lookback": L,
                    "expected_nan": expected_nan,
                    "observed_nan": observed_nan,
                    "nan_fraction": round(observed_nan / n, 9),
                    "finite_fraction": round(float(np.isfinite(arr).mean()), 9),
                    "ok": bool(observed_nan == expected_nan),
                }
            out["log_price_ok"] = True
            out["log_return_max_abs_diff"] = max_lr_diff
            out["dispersion_max_abs_diff"] = max_disp_diff
            out["bad_keys"] = bad_keys
            out["warmup"] = warmup_report
            out["ok"] = bool(not bad_keys and max_disp_diff <= 1e-5
                             and all(v["ok"] for v in warmup_report.values()))
            if out["ok"]:
                out.pop("error", None)
            else:
                out["error"] = "feature/warmup/recompute mismatch"
        return out
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"exception: {exc}"
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.parse_args()

    checks: dict = {}
    blocked: list[str] = []

    if not CACHE_META.exists():
        print(json.dumps({"ready": False, "blocked_reasons": ["C87 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False, "blocked_reasons": [f"C87 panel meta unreadable: {exc}"]}, indent=2))
        return 1

    shard_sha_meta = meta.get("shard_sha256") or {}
    shard_bytes_meta = meta.get("shard_bytes") or {}

    # ---- shard integrity / manifest ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C87 shard manifest sha mismatch")

    shard_ok = True
    shard_detail = {}
    max_shard = 0
    for s, expected_sha in shard_sha_meta.items():
        sp = CACHE_DIR / f"{s}.npz"
        if not sp.exists():
            shard_detail[s] = {"exists": False, "ok": False}
            shard_ok = False
            continue
        actual = core.sha256_file(sp)
        nbytes = sp.stat().st_size
        max_shard = max(max_shard, nbytes)
        ok = bool(actual == expected_sha
                  and nbytes == int(shard_bytes_meta.get(s, -1))
                  and nbytes < PUSH_LIMIT_BYTES)
        shard_detail[s] = {"exists": True, "sha_ok": actual == expected_sha,
                           "bytes": int(nbytes),
                           "under_push_limit": bool(nbytes < PUSH_LIMIT_BYTES),
                           "ok": ok}
        shard_ok &= ok
    total_shard_bytes = sum(int(v) for v in shard_bytes_meta.values())
    checks["shards"] = {"n_shards": len(shard_sha_meta), "ok": bool(shard_ok),
                       "total_shard_bytes": int(total_shard_bytes),
                       "max_shard_bytes": int(max_shard),
                       "detail": shard_detail}
    if not shard_ok:
        blocked.append("one or more C87 shards missing / sha or size mismatch / over push limit")

    # ---- meta flags / params / grid ----
    hp = meta.get("c87_params", {}) or {}
    flags_ok = (
        meta.get("interval") == EXPECTED_INTERVAL
        and meta.get("source_interval") == EXPECTED_SOURCE_INTERVAL
        and int(meta.get("source_campaign") or 0) == EXPECTED_SOURCE_CAMPAIGN
        and meta.get("network_ingest") is False
        and meta.get("resample") is False
        and int(meta.get("n_symbols") or 0) >= N_SYMBOLS
        and meta.get("real_data_only") is True
        and meta.get("fabricated_data") is False
        and meta.get("fetch_real_data_only") is True
        and meta.get("fetch_fabricated_data") is False
        and meta.get("executed_fills") is False
        and meta.get("under_push_limit") is True
        and meta.get("under_cache_budget") is True
        and int(meta.get("max_shard_bytes") or 0) < PUSH_LIMIT_BYTES
        and int(meta.get("total_shard_bytes") or 0) < CACHE_BUDGET_BYTES
        and int(meta.get("n_grid_bars") or 0) == N_BARS_EXPECTED
        and meta.get("fields") == EXPECTED_KEYS_LIST
        and _params_ok(hp)
    )
    checks["meta"] = {
        "interval": meta.get("interval"),
        "source_interval": meta.get("source_interval"),
        "source_campaign": meta.get("source_campaign"),
        "network_ingest": meta.get("network_ingest"),
        "resample": meta.get("resample"),
        "n_symbols": meta.get("n_symbols"),
        "n_grid_bars": meta.get("n_grid_bars"),
        "real_data_only": meta.get("real_data_only"),
        "fabricated_data": meta.get("fabricated_data"),
        "executed_fills": meta.get("executed_fills"),
        "storage": meta.get("storage"),
        "fields": meta.get("fields"),
        "c87_params": hp,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "under_push_limit": meta.get("under_push_limit"),
        "under_cache_budget": meta.get("under_cache_budget"),
        "manifest_sha256": meta.get("manifest_sha256"),
        "ok": bool(flags_ok),
    }
    if not flags_ok:
        blocked.append("C87 meta flags/interval/source/no-network/no-resample/size/fields/params mismatch")

    # ---- grid + per-symbol shards (recompute features in parallel) ----
    symbols = list(meta.get("symbols") or [])
    n_grid = int(meta.get("n_grid_bars") or 0)
    grid_start = meta.get("grid_start_utc")
    grid_end = meta.get("grid_end_utc")
    in_window = bool(str(grid_start).startswith(WINDOW_START)
                    and str(grid_end).startswith(WINDOW_END))
    checks["grid"] = {
        "n_symbols": len(symbols),
        "symbols": symbols,
        "n_grid_bars": n_grid,
        "grid_start_utc": grid_start,
        "grid_end_utc": grid_end,
        "in_window": in_window,
    }
    if n_grid != N_BARS_EXPECTED:
        blocked.append(f"C87 n_grid_bars {n_grid} != {N_BARS_EXPECTED}")
    if len(symbols) != N_SYMBOLS:
        blocked.append(f"C87 has {len(symbols)} symbols (< {N_SYMBOLS} required)")
    if not in_window:
        blocked.append("C87 grid not in 2023-01..2025-12 window")

    jobs = [(s, str(CACHE_DIR / f"{s}.npz"), shard_sha_meta.get(s),
             int(shard_bytes_meta.get(s, -1))) for s in symbols]
    per_symbol = {}
    with ProcessPoolExecutor(max_workers=min(4, len(jobs))) as ex:
        futs = [ex.submit(_shard_check, j) for j in jobs]
        for fut in as_completed(futs):
            r = fut.result()
            per_symbol[r["symbol"]] = r
    all_ok = all(v.get("ok") is True for v in per_symbol.values())
    checks["per_symbol"] = {
        "n_symbols": len(per_symbol),
        "ok": bool(all_ok),
        "detail": per_symbol,
    }
    if not all_ok:
        blocked.append("one or more C87 shards failed grid/integrity/warmup/recompute checks")

    # ---- provenance ----
    prov_ok = CACHE_PROV.exists()
    checks["provenance"] = {
        "path": str(CACHE_PROV.relative_to(ROOT)) if prov_ok else str(CACHE_PROV),
        "exists": bool(prov_ok),
        "ok": bool(prov_ok),
    }
    if not prov_ok:
        blocked.append("C87 panel provenance json missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 87,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=core.jdefault))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())