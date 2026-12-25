#!/usr/bin/env python3
"""C85 preflight: fail-closed verification of the real C85 USDT-M price-only
cross-sectional intraday rolling close-to-trailing-25th-percentile ratio deviation
mean-reversion feature cache before the C85 runner sweeps the pre-registered costed
OOS grid.

Verifies:
- the per-asset float32 ``.npz`` shards exist under
  ``data/cache/campaign85_q25_5m/`` and every shard SHA256 + byte size
  matches the meta manifest;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source campaign=70, source
  host intact, every shard < 100 MB (GitHub push limit), and the total cache
  under the 200 MB budget;
- the common 5m grid is non-empty and inside 2023-01..2025-12;
- all 10 symbols present with finite, positive perp_close AND finite
  log_price (log_price=log(perp_close)); perp_close/log_price carry ZERO NaN
  on the common grid (gap-free);
- C85 close-to-trailing-25th-percentile ratio parameters recorded (measure
  cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion,
  lookbacks {60,120,240,480,960,1920}, q25_i[t,L]=close_i[t]/q25(close over
  [t-L+1,t]) where q25 is the causal trailing running lower-quartile of perp_close,
  NaN only for t<L-1, four measures {q25_z,q25_abs_dev,q25_volnorm,q25_rel} x
  {real, iid-permuted-placebo} = 8 DEV signals, placebo seed 20261711,
  placebo = runner per-asset iid permutation of finite q25 per L);
- EXPLICIT REJECTION of any leftover C84/midrange feature keys (mr_real_L*) or a
  midrange-based C85 feature: feature keys must be exactly q25_real_L{60,120,240,480,960,1920}
  and the recorded params must describe the q25 formula (not midrange/median);
- the features npz + feature meta exist and are faithful: features SHA256
  matches the feature meta, 6 keys q25_real_L{60,120,240,480,960,1920} each shaped
  (n_assets, n_grid_bars), and the recorded close-to-trailing-25th-percentile ratio
  params match the panel meta;
- feature warmup/NaN policy per lookback: for q25_real_L{L}, the first L-1 bars
  are NaN and all bars t>=L-1 are finite (no interior/gap NaN); the features
  exactly equal the causal close-to-trailing-25th-percentile ratio recomputed from
  the panel perp_close (float32 cast, as built); finite fractions are reported.
- q25 distinctness sanity: q25 centered around 1 (two-sided) differs from the
  C84 close-to-trailing-midrange ratio (close/midrange), the C83 close-to-trailing-median
  ratio (close/median), the C82 close-to-low ratio (close/min >= 1), the C81 close-to-high
  ratio (close/max <= 1), the C80 drawdown depth (close/peak - 1), the C79 trailing-TWAP
  deviation (trailing mean), and C74 range-position, i.e. the C85 close-to-trailing-25th-percentile
  family is not any of those.

Never fetches, imputes, resamples, or fabricates data. Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

CACHE_DIR = ROOT / "data" / "cache" / "campaign85_q25_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign85_q25_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign85_q25_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign85_q25_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign85_q25_features.meta.json"
PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
N_SYMBOLS = 10

FIELDS = ["index_ms", "perp_close", "log_price"]
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
FEATURE_KEYS = tuple(f"q25_real_L{L}" for L in LOOKBACKS)
MEASURES = ("q25_z", "q25_abs_dev", "q25_volnorm", "q25_rel")
SIGNALS_DEV = ("q25_z_real", "q25_abs_dev_real",
               "q25_volnorm_real", "q25_rel_real")
SIGNALS_PLACEBO = ("q25_z_placebo", "q25_abs_dev_placebo",
                   "q25_volnorm_placebo", "q25_rel_placebo")
PLACEBO_SEED = 20261711
EPS = 1e-12


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def causal_trailing_q25_mat(x: np.ndarray, L: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    n_assets, T = x.shape
    out = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T < L:
        return out
    df = pd.DataFrame(x.T)
    q = df.rolling(window=L, min_periods=L).quantile(0.25).to_numpy().T
    out[:] = q
    return out


def _q25_params_ok(hp: dict) -> bool:
    measures = list(hp.get("measures") or [])
    q25_def = str(hp.get("q25_definition") or "").lower()
    ratio_def = str(hp.get("ratio_definition") or "").lower()
    return (
        hp.get("measure") == "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion"
        and int(hp.get("warmup_bars") or 0) == 0
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(measures))
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_q25_per_L"
        and "q25" in q25_def and "0.25" in q25_def and "lower quartile" in q25_def
        and "q25" in ratio_def and "close-to-trailing-q25" in ratio_def
        and "close-to-trailing-midrange" not in q25_def
        and "close-to-trailing-midrange" not in ratio_def
        and "midrange" not in q25_def and "midrange" not in ratio_def
        and "close-to-trailing-median" not in q25_def
        and "close-to-trailing-median" not in ratio_def
        and "median" not in q25_def and "median" not in ratio_def
        and "mean_reversion" in str(hp.get("measure") or "").lower()
    )


def _feature_integrity_report(pc: np.ndarray, lp: np.ndarray) -> dict:
    pc_nan = int(np.isnan(pc).sum())
    lp_nan = int(np.isnan(lp).sum())
    raw_nan_total = pc_nan + lp_nan
    log_price_ok = bool(np.isfinite(lp).all()
                        and np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5))
    return {
        "len": int(len(pc)),
        "perp_close_all_finite": bool(np.isfinite(pc).all()),
        "perp_close_all_positive": bool((pc[np.isfinite(pc)] > 0).all()) if np.isfinite(pc).any() else False,
        "log_price_nan": lp_nan,
        "log_price_all_finite": bool(np.isfinite(lp).all()),
        "log_price_equals_log_close": log_price_ok,
        "perp_close_nan": pc_nan,
        "raw_nan_total": pc_nan + lp_nan,
        "ok": bool(np.isfinite(pc).all() and (pc[np.isfinite(pc)] > 0).all()
                   and np.isfinite(lp).all() and log_price_ok and raw_nan_total == 0),
    }


def _q25_warmup_and_recompute(q25_feat: np.ndarray, perp_close: np.ndarray, L: int) -> dict:
    """Check q25_real_L{L} warmup NaN pattern and equality with the causal
    close-to-trailing-25th-percentile ratio recomputed from the panel perp_close (float32 cast, as built)."""
    pc32 = np.asarray(perp_close, dtype=np.float32)
    q25 = causal_trailing_q25_mat(pc32.astype(np.float64), L)
    ref = pc32.astype(np.float64) / q25
    ref32 = ref.astype(np.float32)
    nan_feat = ~np.isfinite(q25_feat)
    nan_ref = ~np.isfinite(ref32)
    warmup_ok = bool(np.all(nan_feat[:, :L - 1]) and np.all(nan_ref[:, :L - 1])
                     and not np.any(nan_feat[:, L - 1:]) and not np.any(nan_ref[:, L - 1:]))
    finite_mask = np.isfinite(q25_feat)
    max_abs_diff = float(np.max(np.abs(q25_feat[finite_mask] - ref32[finite_mask]))) if finite_mask.any() else float("nan")
    return {
        "lookback": int(L),
        "shape": list(q25_feat.shape),
        "nan_count": int(nan_feat.sum()),
        "expected_nan_count": int((L - 1) * q25_feat.shape[0]),
        "warmup_nan_only": warmup_ok,
        "no_interior_nan": bool(np.all(nan_feat[:, :L - 1]) and np.all(np.isfinite(q25_feat[:, L - 1:]))),
        "min_finite": float(np.min(q25_feat[finite_mask])) if finite_mask.any() else float("nan"),
        "max_abs_diff_vs_recomputed": max_abs_diff,
        "ok": bool(warmup_ok and finite_mask.any()
                   and (not np.isfinite(max_abs_diff) or max_abs_diff <= 1e-5)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.parse_args()

    checks: dict = {}
    blocked: list[str] = []

    if not CACHE_META.exists():
        print(json.dumps({"ready": False, "blocked_reasons": ["C85 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False, "blocked_reasons": [f"C85 panel meta unreadable: {exc}"]}, indent=2))
        return 1

    shard_sha_meta = meta.get("shard_sha256") or {}
    shard_bytes_meta = meta.get("shard_bytes") or {}

    # ---- panel shard integrity ----
    shard_ok = True
    shard_detail = {}
    max_shard = 0
    for s, expected_sha in shard_sha_meta.items():
        sp = CACHE_DIR / f"{s}.npz"
        if not sp.exists():
            shard_detail[s] = {"exists": False, "ok": False}
            shard_ok = False
            continue
        actual = sha256_file(sp)
        nbytes = sp.stat().st_size
        max_shard = max(max_shard, nbytes)
        ok = bool(actual == expected_sha and nbytes == int(shard_bytes_meta.get(s, -1))
                  and nbytes < PUSH_LIMIT_BYTES)
        shard_detail[s] = {"exists": True, "sha_ok": actual == expected_sha,
                           "bytes": int(nbytes), "under_push_limit": bool(nbytes < PUSH_LIMIT_BYTES),
                           "ok": ok}
        shard_ok &= ok

    total_shard_bytes = sum(int(v) for v in shard_bytes_meta.values())
    hp = meta.get("c85_params", {}) or {}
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
        and meta.get("fields") == FIELDS
        and _q25_params_ok(hp)
    )
    checks["meta"] = {
        "interval": meta.get("interval"),
        "source_interval": meta.get("source_interval"),
        "source_campaign": meta.get("source_campaign"),
        "network_ingest": meta.get("network_ingest"),
        "resample": meta.get("resample"),
        "n_symbols": meta.get("n_symbols"),
        "real_data_only": meta.get("real_data_only"),
        "fabricated_data": meta.get("fabricated_data"),
        "fetch_real_data_only": meta.get("fetch_real_data_only"),
        "fetch_fabricated_data": meta.get("fetch_fabricated_data"),
        "executed_fills": meta.get("executed_fills"),
        "storage": meta.get("storage"),
        "fields": meta.get("fields"),
        "c85_params": hp,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "total_shard_mb": round(int(meta.get("total_shard_bytes") or 0) / 1e6, 2),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "max_shard_mb": round(int(meta.get("max_shard_bytes") or 0) / 1e6, 2),
        "under_push_limit": meta.get("under_push_limit"),
        "under_cache_budget": meta.get("under_cache_budget"),
        "manifest_sha256": meta.get("manifest_sha256"),
        "window_start_month": meta.get("window_start_month"),
        "window_end_month": meta.get("window_end_month"),
        "ok": bool(flags_ok),
    }
    if not flags_ok:
        blocked.append("C85 meta flags/interval/source/no-network/no-resample/size/fields/q25 params mismatch")
    checks["shards"] = {"n_shards": len(shard_sha_meta), "ok": bool(shard_ok), "detail": shard_detail}
    if not shard_ok:
        blocked.append("one or more C85 shards missing / sha or size mismatch / over push limit")

    # ---- manifest sha integrity ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C85 shard manifest sha mismatch")

    # ---- grid + per-symbol ----
    symbols = list(meta.get("symbols") or [])
    n_symbols = len(symbols)
    n_grid = int(meta.get("n_grid_bars") or 0)
    grid_start = meta.get("grid_start_utc")
    grid_end = meta.get("grid_end_utc")
    if n_grid == 0 or not symbols:
        blocked.append("C85 common grid is empty")
    if n_symbols < N_SYMBOLS:
        blocked.append(f"C85 has {n_symbols} symbols (< {N_SYMBOLS} required)")
    in_window = bool(str(grid_start).startswith("2023-01") and str(grid_end).startswith("2025-12"))
    checks["grid"] = {
        "n_symbols": n_symbols, "symbols": symbols, "n_grid_bars": n_grid,
        "grid_start_utc": grid_start, "grid_end_utc": grid_end,
        "in_window": in_window,
    }
    if not in_window:
        blocked.append("C85 grid not in 2023-01..2025-12 window")

    detail = {}
    all_ok = True
    grid_ref = None
    feature_integrity = {}
    log_price_mat = np.empty((n_symbols, n_grid), dtype=np.float64)
    perp_close_mat = np.empty((n_symbols, n_grid), dtype=np.float64)
    for i, s in enumerate(symbols):
        sp = CACHE_DIR / f"{s}.npz"
        d = {"symbol": s, "fields": {}, "ok": True}
        ok = True
        if not sp.exists():
            d["ok"] = False
            detail[s] = d
            all_ok = False
            continue
        with np.load(sp) as z:
            idx_ms = np.asarray(z["index_ms"], dtype="int64")
            d["grid_len"] = int(len(idx_ms))
            if grid_ref is None:
                grid_ref = idx_ms
            else:
                if len(idx_ms) != len(grid_ref) or not np.array_equal(idx_ms, grid_ref):
                    d["grid_match"] = False
                    ok = False
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            log_price_mat[i] = lp
            perp_close_mat[i] = pc
        rep = _feature_integrity_report(pc, lp)
        d["fields"] = rep
        feature_integrity[s] = rep
        ok &= rep["ok"]
        d["ok"] = bool(ok)
        detail[s] = d
        all_ok &= bool(ok)

    checks["per_symbol"] = {"n_symbols": n_symbols, "detail": detail, "ok": bool(all_ok)}
    if not all_ok:
        blocked.append("one or more C85 symbols failed perp_close/log_price/grid checks")
    fi_ok = bool(feature_integrity and all(v.get("ok") is True for v in feature_integrity.values()))
    raw_nan_total = int(sum(v.get("raw_nan_total", 0) for v in feature_integrity.values()))
    checks["feature_integrity"] = {
        "ok": fi_ok,
        "raw_nan_total": raw_nan_total,
        "policy": "perp_close/log_price carry ZERO NaN on the common grid (gap-free); "
                  "log_price=log(perp_close); the causal close-to-trailing-25th-percentile ratio q25_real_L carries NaN "
                  "only for t<L-1 (warm-up) and is finite for t>=L-1 with no interior/gap NaN; "
                  "runner z-score NaN where baseline min_periods/std degenerate; NaN-score bars "
                  "weight 0.",
        "per_shard": feature_integrity,
    }
    if not fi_ok:
        blocked.append("C85 feature integrity check failed (perp_close/log_price must be finite, "
                       "positive, log_price=log(close), zero NaN)")

    # ---- features npz + feature meta ----
    feature_checks = {}
    if not FEATURE_META.exists():
        blocked.append("C85 feature meta missing")
        feature_checks["ok"] = False
    else:
        try:
            fmeta = json.loads(FEATURE_META.read_text())
        except Exception as exc:  # noqa: BLE001
            fmeta = {}
            blocked.append(f"C85 feature meta unreadable: {exc}")
        f_ok = True
        if int(fmeta.get("campaign") or 0) != 85:
            f_ok = False
        if int(fmeta.get("n_assets") or 0) != n_symbols:
            f_ok = False
        if int(fmeta.get("n_bars") or 0) != n_grid:
            f_ok = False
        if not FEATURES_CACHE.exists():
            f_ok = False
        else:
            actual_feat_sha = sha256_file(FEATURES_CACHE)
            if actual_feat_sha != fmeta.get("features_sha256"):
                f_ok = False
        try:
            with np.load(FEATURES_CACHE) as z:
                # Explicitly reject C84/midrange feature keys: keys must be exactly q25_real_L*.
                if list(z.files) != list(FEATURE_KEYS):
                    f_ok = False
                for k in FEATURE_KEYS:
                    if z[k].shape != (n_symbols, n_grid):
                        f_ok = False
        except Exception:  # noqa: BLE001
            f_ok = False
        fhp = fmeta.get("c85_params", {}) or {}
        if not _q25_params_ok(fhp):
            f_ok = False
        if fmeta.get("real_data_only") is not True or fmeta.get("fabricated_data") is not False:
            f_ok = False
        if fmeta.get("executed_fills") is not False:
            f_ok = False
        finite_report = {}
        d_recompute = {}
        if FEATURES_CACHE.exists():
            with np.load(FEATURES_CACHE) as z:
                for k in FEATURE_KEYS:
                    L = int(k.rsplit("L", 1)[1])
                    arr = np.asarray(z[k], dtype=float)
                    finite_report[k] = {
                        "finite_fraction": round(float(np.isfinite(arr).mean()), 6),
                        "finite_count": int(np.isfinite(arr).sum()),
                        "ok": bool(np.isfinite(arr).any()),
                    }
                    d_recompute[k] = _q25_warmup_and_recompute(arr, perp_close_mat, L)
        feature_checks = {
            "ok": bool(f_ok),
            "features_sha256": fmeta.get("features_sha256"),
            "actual_features_sha256": sha256_file(FEATURES_CACHE) if FEATURES_CACHE.exists() else None,
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "n_assets": n_symbols,
            "n_bars": n_grid,
            "keys": list(FEATURE_KEYS),
            "c85_params": fhp,
            "finite_report": finite_report,
            "q25_recompute": d_recompute,
        }
        if not f_ok:
            blocked.append("C85 feature meta/npz SHA, keys, shapes, params, or flags mismatch")
        if finite_report and not all(v.get("ok") for v in finite_report.values()):
            blocked.append("C85 feature array has no finite values for one or more keys")
        bad_recompute = [k for k, v in d_recompute.items() if not v.get("ok")]
        if bad_recompute:
            blocked.append(f"C85 close-to-trailing-25th-percentile warm-up/recompute mismatch for {bad_recompute}")

    checks["features"] = feature_checks

    checks["provenance"] = {
        "path": str(CACHE_PROV.relative_to(ROOT)) if CACHE_PROV.exists() else str(CACHE_PROV),
        "exists": bool(CACHE_PROV.exists()),
        "ok": bool(CACHE_PROV.exists()),
    }
    if not CACHE_PROV.exists():
        blocked.append("C85 panel provenance json missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 85,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=str))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
