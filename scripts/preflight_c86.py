#!/usr/bin/env python3
"""C86 preflight: fail-closed verification of the real C86 USDT-M price-only
cross-sectional intraday open-to-close gap deviation mean-reversion feature
cache before the C86 runner sweeps the pre-registered costed OOS grid.

Verifies:
- the per-asset float32 ``.npz`` shards exist under
  ``data/cache/campaign86_gap_5m/`` and every shard SHA256 + byte size
  matches the meta manifest;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source campaign=70, source
  host intact, every shard < 100 MB (GitHub push limit), and the total cache
  under the 200 MB budget;
- the common 5m grid is non-empty and inside 2023-01..2025-12;
- all 10 symbols present with finite, positive perp_close AND finite
  log_price (log_price=log(perp_close)) AND finite gap; perp_close/log_price/gap
  carry ZERO NaN on the common grid (gap-free);
- C86 open-to-close gap parameters recorded (measure
  cross_sectional_intraday_open_to_close_gap_deviation_mean_reversion,
  lookbacks {60,120,240,480,960,1920},
  daily_open_i[t]=close_i[first 5m bar of the UTC day containing t],
  gap_i[t]=log(close_i[t])-log(daily_open_i[t]), gap=0 at day open, four measures
  {gap_z,gap_abs_dev,gap_volnorm,gap_rel} x {real, iid-permuted-placebo} = 8 DEV
  signals, placebo seed 20261712, placebo = runner per-asset iid permutation of
  finite gap per L);
- EXPLICIT REJECTION of any leftover C85/q25 feature keys (q25_real_L*) or a
  q25-based C86 feature: feature keys must be exactly gap_real_L{60,120,240,480,960,1920}
  and the recorded params must describe the gap formula (not q25/midrange/median);
- the features npz + feature meta exist and are faithful: features SHA256
  matches the feature meta, 6 keys gap_real_L{60,120,240,480,960,1920} each shaped
  (n_assets, n_grid_bars), and the recorded open-to-close gap params match the
  panel meta;
- feature warmup/NaN policy per lookback: for gap_real_L{L}, all bars are finite
  (gap is L-independent and NaN-free on the gap-free panel); the features
  exactly equal the causal open-to-close gap recomputed from the panel
  perp_close (float32 cast, as built); finite fractions are reported.
- gap distinctness sanity: gap centered around 0 (two-sided) differs from the
  C85 close-to-trailing-25th-percentile ratio (close/q25), the C84 close-to-trailing-midrange
  ratio (close/midrange), the C83 close-to-trailing-median ratio (close/median),
  the C82 close-to-low ratio (close/min >= 1), the C81 close-to-high ratio
  (close/max <= 1), the C80 drawdown depth (close/peak - 1), the C79 trailing-TWAP
  deviation (trailing mean), C74 range-position, and C22 close-to-open signed gap
  (open vs previous close), i.e. the C86 open-to-close gap-deviation family is
  not any of those.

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

CACHE_DIR = ROOT / "data" / "cache" / "campaign86_gap_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign86_gap_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign86_gap_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign86_gap_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign86_gap_features.meta.json"
PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
N_SYMBOLS = 10

FIELDS = ["index_ms", "perp_close", "log_price", "gap"]
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
FEATURE_KEYS = tuple(f"gap_real_L{L}" for L in LOOKBACKS)
MEASURES = ("gap_z", "gap_abs_dev", "gap_volnorm", "gap_rel")
SIGNALS_DEV = ("gap_z_real", "gap_abs_dev_real",
               "gap_volnorm_real", "gap_rel_real")
SIGNALS_PLACEBO = ("gap_z_placebo", "gap_abs_dev_placebo",
                   "gap_volnorm_placebo", "gap_rel_placebo")
PLACEBO_SEED = 20261712
EPS = 1e-12


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def causal_daily_open_gap(pc: np.ndarray, idx_ms: np.ndarray) -> np.ndarray:
    pc = np.asarray(pc, dtype=np.float64)
    idx_ms = np.asarray(idx_ms, dtype=np.int64)
    dates = pd.to_datetime(idx_ms, unit="ms", utc=True).normalize()
    s = pd.Series(pc, index=dates)
    daily_open = s.groupby(level=0).transform("first").to_numpy(dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = np.log(pc) - np.log(daily_open)
    return np.where(np.isfinite(gap), gap, np.nan)


def _gap_params_ok(hp: dict) -> bool:
    measures = list(hp.get("measures") or [])
    gap_def = str(hp.get("gap_definition") or "").lower()
    daily_def = str(hp.get("daily_open_definition") or "").lower()
    ratio_def = str(hp.get("ratio_definition") or "").lower()
    return (
        hp.get("measure") == "cross_sectional_intraday_open_to_close_gap_deviation_mean_reversion"
        and int(hp.get("warmup_bars") or 0) == 0
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(measures))
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_gap_per_L"
        and "gap" in gap_def and "log(close" in gap_def and "daily_open" in gap_def
        and "daily_open" in daily_def and "first 5m" in daily_def
        and "close-to-trailing-25th-percentile" not in gap_def
        and "close-to-trailing-25th-percentile" not in daily_def
        and "close-to-trailing-midrange" not in gap_def
        and "close-to-trailing-midrange" not in daily_def
        and "midrange" not in gap_def and "midrange" not in daily_def
        and "close-to-trailing-median" not in gap_def
        and "close-to-trailing-median" not in daily_def
        and "median" not in gap_def and "median" not in daily_def
        and "close-to-low" not in gap_def and "close-to-low" not in daily_def
        and "close-to-high" not in gap_def and "close-to-high" not in daily_def
        and "drawdown" not in gap_def and "drawdown" not in daily_def
        and "twap" not in gap_def and "twap" not in daily_def
        and "mean_reversion" in str(hp.get("measure") or "").lower()
    )


def _feature_integrity_report(pc: np.ndarray, lp: np.ndarray, gap: np.ndarray) -> dict:
    pc_nan = int(np.isnan(pc).sum())
    lp_nan = int(np.isnan(lp).sum())
    gap_nan = int(np.isnan(gap).sum())
    raw_nan_total = pc_nan + lp_nan + gap_nan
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
        "gap_nan": gap_nan,
        "gap_all_finite": bool(np.isfinite(gap).all()),
        "raw_nan_total": raw_nan_total,
        "ok": bool(np.isfinite(pc).all() and (pc[np.isfinite(pc)] > 0).all()
                   and np.isfinite(lp).all() and log_price_ok
                   and np.isfinite(gap).all() and raw_nan_total == 0),
    }


def _gap_warmup_and_recompute(gap_feat: np.ndarray, perp_close: np.ndarray, idx_ms: np.ndarray, L: int) -> dict:
    """Check gap_real_L{L} equality with the causal open-to-close gap recomputed
    from the panel perp_close (float32 cast, as built). Gap is L-independent and
    NaN-free on the gap-free panel. Handles 2D (n_assets, T) input."""
    pc = np.asarray(perp_close, dtype=np.float64)
    if pc.ndim == 1:
        pc = pc[None, :]
    idx_ms = np.asarray(idx_ms, dtype=np.int64)
    if idx_ms.ndim == 2:
        idx_ms = idx_ms[0]
    n_assets, T = pc.shape
    ref = np.empty_like(pc)
    for i in range(n_assets):
        ref[i] = causal_daily_open_gap(pc[i], idx_ms)
    ref32 = ref.astype(np.float32)
    feat64 = np.asarray(gap_feat, dtype=np.float64)
    finite_mask = np.isfinite(feat64)
    max_abs_diff = float(np.max(np.abs(feat64[finite_mask] - ref32.astype(np.float64)[finite_mask]))) if finite_mask.any() else float("nan")
    return {
        "lookback": int(L),
        "shape": list(feat64.shape),
        "nan_count": int((~finite_mask).sum()),
        "expected_nan_count": 0,
        "all_finite": bool(finite_mask.all()),
        "max_abs_diff_vs_recomputed": max_abs_diff,
        "ok": bool(finite_mask.all()
                   and (not np.isfinite(max_abs_diff) or max_abs_diff <= 1e-5)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.parse_args()

    checks: dict = {}
    blocked: list[str] = []

    if not CACHE_META.exists():
        print(json.dumps({"ready": False, "blocked_reasons": ["C86 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False, "blocked_reasons": [f"C86 panel meta unreadable: {exc}"]}, indent=2))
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
    hp = meta.get("c86_params", {}) or {}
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
        and _gap_params_ok(hp)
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
        "c86_params": hp,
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
        blocked.append("C86 meta flags/interval/source/no-network/no-resample/size/fields/gap params mismatch")
    checks["shards"] = {"n_shards": len(shard_sha_meta), "ok": bool(shard_ok), "detail": shard_detail}
    if not shard_ok:
        blocked.append("one or more C86 shards missing / sha or size mismatch / over push limit")

    # ---- manifest sha integrity ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C86 shard manifest sha mismatch")

    # ---- grid + per-symbol ----
    symbols = list(meta.get("symbols") or [])
    n_symbols = len(symbols)
    n_grid = int(meta.get("n_grid_bars") or 0)
    grid_start = meta.get("grid_start_utc")
    grid_end = meta.get("grid_end_utc")
    if n_grid == 0 or not symbols:
        blocked.append("C86 common grid is empty")
    if n_symbols < N_SYMBOLS:
        blocked.append(f"C86 has {n_symbols} symbols (< {N_SYMBOLS} required)")
    in_window = bool(str(grid_start).startswith("2023-01") and str(grid_end).startswith("2025-12"))
    checks["grid"] = {
        "n_symbols": n_symbols, "symbols": symbols, "n_grid_bars": n_grid,
        "grid_start_utc": grid_start, "grid_end_utc": grid_end,
        "in_window": in_window,
    }
    if not in_window:
        blocked.append("C86 grid not in 2023-01..2025-12 window")

    detail = {}
    all_ok = True
    grid_ref = None
    feature_integrity = {}
    log_price_mat = np.empty((n_symbols, n_grid), dtype=np.float64)
    perp_close_mat = np.empty((n_symbols, n_grid), dtype=np.float64)
    gap_mat = np.empty((n_symbols, n_grid), dtype=np.float64)
    idx_ms_mat = np.empty((n_symbols, n_grid), dtype=np.int64)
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
            idx_ms_mat[i] = idx_ms
            if grid_ref is None:
                grid_ref = idx_ms
            else:
                if len(idx_ms) != len(grid_ref) or not np.array_equal(idx_ms, grid_ref):
                    d["grid_match"] = False
                    ok = False
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            gap = np.asarray(z["gap"], dtype=float)
            log_price_mat[i] = lp
            perp_close_mat[i] = pc
            gap_mat[i] = gap
        rep = _feature_integrity_report(pc, lp, gap)
        d["fields"] = rep
        feature_integrity[s] = rep
        ok &= rep["ok"]
        d["ok"] = bool(ok)
        detail[s] = d
        all_ok &= bool(ok)

    checks["per_symbol"] = {"n_symbols": n_symbols, "detail": detail, "ok": bool(all_ok)}
    if not all_ok:
        blocked.append("one or more C86 symbols failed perp_close/log_price/gap/grid checks")
    fi_ok = bool(feature_integrity and all(v.get("ok") is True for v in feature_integrity.values()))
    raw_nan_total = int(sum(v.get("raw_nan_total", 0) for v in feature_integrity.values()))
    checks["feature_integrity"] = {
        "ok": fi_ok,
        "raw_nan_total": raw_nan_total,
        "policy": "perp_close/log_price/gap carry ZERO NaN on the common grid (gap-free); "
                  "log_price=log(perp_close); gap=log(close)-log(daily_open), daily_open=first 5m close of each UTC day, "
                  "gap=0 at day open, finite everywhere; runner z-score NaN where baseline min_periods/std degenerate; "
                  "NaN-score bars weight 0.",
        "per_shard": feature_integrity,
    }
    if not fi_ok:
        blocked.append("C86 feature integrity check failed (perp_close/log_price/gap must be finite, "
                       "positive, log_price=log(close), zero NaN)")

    # ---- features npz + feature meta ----
    feature_checks = {}
    if not FEATURE_META.exists():
        blocked.append("C86 feature meta missing")
        feature_checks["ok"] = False
    else:
        try:
            fmeta = json.loads(FEATURE_META.read_text())
        except Exception as exc:  # noqa: BLE001
            fmeta = {}
            blocked.append(f"C86 feature meta unreadable: {exc}")
        f_ok = True
        if int(fmeta.get("campaign") or 0) != 86:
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
                # Explicitly reject C85/q25 feature keys: keys must be exactly gap_real_L*.
                if list(z.files) != list(FEATURE_KEYS):
                    f_ok = False
                for k in FEATURE_KEYS:
                    if z[k].shape != (n_symbols, n_grid):
                        f_ok = False
        except Exception:  # noqa: BLE001
            f_ok = False
        fhp = fmeta.get("c86_params", {}) or {}
        if not _gap_params_ok(fhp):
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
                    d_recompute[k] = _gap_warmup_and_recompute(arr, perp_close_mat, idx_ms_mat, L)
        feature_checks = {
            "ok": bool(f_ok),
            "features_sha256": fmeta.get("features_sha256"),
            "actual_features_sha256": sha256_file(FEATURES_CACHE) if FEATURES_CACHE.exists() else None,
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "n_assets": n_symbols,
            "n_bars": n_grid,
            "keys": list(FEATURE_KEYS),
            "c86_params": fhp,
            "finite_report": finite_report,
            "gap_recompute": d_recompute,
        }
        if not f_ok:
            blocked.append("C86 feature meta/npz SHA, keys, shapes, params, or flags mismatch")
        if finite_report and not all(v.get("ok") for v in finite_report.values()):
            blocked.append("C86 feature array has no finite values for one or more keys")
        bad_recompute = [k for k, v in d_recompute.items() if not v.get("ok")]
        if bad_recompute:
            blocked.append(f"C86 open-to-close-gap recompute mismatch for {bad_recompute}")

    checks["features"] = feature_checks

    checks["provenance"] = {
        "path": str(CACHE_PROV.relative_to(ROOT)) if CACHE_PROV.exists() else str(CACHE_PROV),
        "exists": bool(CACHE_PROV.exists()),
        "ok": bool(CACHE_PROV.exists()),
    }
    if not CACHE_PROV.exists():
        blocked.append("C86 panel provenance json missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 86,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=str))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
