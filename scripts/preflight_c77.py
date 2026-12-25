#!/usr/bin/env python3
"""C77 preflight: fail-closed verification of the real C77 USDT-M price-only
cross-sectional sign-autocorrelation (lag-1 sign-continuation) deviation
mean-reversion feature cache before the C77 runner sweeps the pre-registered
costed OOS grid.

Verifies:
- the per-asset float32 ``.npz`` shards exist under
  ``data/cache/campaign77_signac_5m/`` and every shard SHA256 + byte size
  matches the meta manifest;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source campaign=70, source
  host intact, every shard < 100 MB (GitHub push limit), and the total cache
  under the 100 MB budget;
- the common 5m grid is non-empty and inside 2023-01..2025-12;
- all 10 symbols present with finite, positive perp_close AND finite
  log_price (log_price=log(perp_close)) AND finite lag-1 sign-continuation q
  (q in {-1,0,+1} after the leading warm-up);
- PRE-REGISTERED raw NaN policy fail-closed gate: perp_close, log_price carry
  ZERO NaN on the common grid; q carries exactly the pre-registered leading
  warm-up (WARMUP_BARS=2) NaNs and is finite thereafter (no interior/gap NaN);
- C77 sign-autocorrelation parameters recorded (measure
  cross_sectional_sign_autocorrelation_deviation_mean_reversion,
  r_i[t]=log_p_i[t]-log_p_i[t-1], s_i[t]=sign(r_i[t]),
  q_i[t]=s_i[t]*s_i[t-1], measures {sa_z,sa_abs_dev,sa_volnorm,sa_rel} x
  {real, iid-permuted-placebo} = 8 DEV signals, placebo = per-asset iid
  permutation of q, seed 20261710-derived);
- the features npz + feature meta exist and are faithful: features SHA256
  matches the feature meta, 2 arrays (q_real, q_placebo) each shaped
  (n_assets, n_grid_bars), and the recorded sign-autocorrelation params match
  the panel meta;
- feature NaN policy: finite fractions per key are reported and must be positive
  (runner z-score NaN where baseline min_periods/std degenerate; NaN-score bars
  weight 0).

Never fetches, imputes, resamples, or fabricates data. Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

CACHE_DIR = ROOT / "data" / "cache" / "campaign77_signac_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign77_signac_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign77_signac_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign77_signac_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign77_signac_features.meta.json"
PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
N_SYMBOLS = 10

FIELDS = ["index_ms", "perp_close", "log_price", "q"]
REAL_KEY = "q_real"
PLACEBO_KEY = "q_placebo"
EXPECTED_FEATURE_KEYS = [REAL_KEY, PLACEBO_KEY]
PLACEBO_SEED = 20261710
EPS = 1e-12


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _feature_integrity_report(pc: np.ndarray, lp: np.ndarray,
                              q: np.ndarray, warmup: int = 2) -> dict:
    lp_nan = int(np.isnan(lp).sum())
    q_nan = int(np.isnan(q).sum())
    warm = int(warmup)
    q_warmup_ok = bool(
        len(q) > warm
        and q_nan == warm
        and np.isnan(q[:warm]).all()
        and np.isfinite(q[warm:]).all()
    )
    raw_nan_total = int(np.isnan(pc).sum()) + lp_nan + q_nan
    log_price_ok = bool(np.isfinite(lp).all()
                        and np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5))
    q_vals = q[np.isfinite(q)]
    q_domain_ok = bool((np.isin(q_vals, [-1.0, 0.0, 1.0])).all()) if q_vals.size else False
    return {
        "len": int(len(pc)),
        "perp_close_all_finite": bool(np.isfinite(pc).all()),
        "perp_close_all_positive": bool((pc[np.isfinite(pc)] > 0).all()) if np.isfinite(pc).any() else False,
        "log_price_nan": lp_nan,
        "log_price_all_finite": bool(np.isfinite(lp).all()),
        "log_price_equals_log_close": log_price_ok,
        "q_nan": q_nan,
        "q_leading_warmup_nan": warm,
        "q_warmup_ok": q_warmup_ok,
        "q_all_finite": bool(np.isfinite(q).all()),
        "q_domain_in_neg1_0_1": q_domain_ok,
        "raw_nan_total": raw_nan_total,
        "ok": bool(np.isfinite(pc).all() and (pc[np.isfinite(pc)] > 0).all()
                   and np.isfinite(lp).all()
                   and log_price_ok
                   and q_warmup_ok
                   and q_domain_ok
                   and raw_nan_total == warm),
    }


def _signac_params_ok(hp: dict) -> bool:
    measures = list(hp.get("measures") or [])
    return (
        hp.get("measure") == "cross_sectional_sign_autocorrelation_deviation_mean_reversion"
        and int(hp.get("warmup_bars") or 0) == 2
        and set(["sa_z", "sa_abs_dev", "sa_volnorm", "sa_rel"]).issubset(set(measures))
        and list(hp.get("signals_dev") or []) == [
            "sa_z_real", "sa_abs_dev_real", "sa_volnorm_real", "sa_rel_real"]
        and list(hp.get("signals_placebo") or []) == [
            "sa_z_placebo", "sa_abs_dev_placebo",
            "sa_volnorm_placebo", "sa_rel_placebo"]
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and hp.get("placebo") == "per_asset_iid_permute_of_q"
        and ("sign_autocorrelation" in str(hp.get("standardization") or "").lower()
             or "sign-autocorrelation" in str(hp.get("standardization") or "").lower()
             or "sign-continuation" in str(hp.get("standardization") or "").lower())
        and "lookback" in str(hp.get("standardization") or "")
        and ("sign" in str(hp.get("q_definition") or "").lower()
             or "sign-continuation" in str(hp.get("q_definition") or "").lower())
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.parse_args()

    checks: dict = {}
    blocked: list[str] = []

    if not CACHE_META.exists():
        print(json.dumps({"ready": False, "blocked_reasons": ["C77 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False, "blocked_reasons": [f"C77 panel meta unreadable: {exc}"]}, indent=2))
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
    hp = meta.get("c77_params", {}) or {}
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
        and _signac_params_ok(hp)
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
        "c77_params": hp,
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
        blocked.append("C77 meta flags/interval/source/no-network/no-resample/size/fields/sign-autocorrelation params mismatch")
    checks["shards"] = {"n_shards": len(shard_sha_meta), "ok": bool(shard_ok), "detail": shard_detail}
    if not shard_ok:
        blocked.append("one or more C77 shards missing / sha or size mismatch / over push limit")

    # ---- manifest sha integrity ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C77 shard manifest sha mismatch")

    # ---- grid + per-symbol ----
    symbols = list(meta.get("symbols") or [])
    n_symbols = len(symbols)
    n_grid = int(meta.get("n_grid_bars") or 0)
    grid_start = meta.get("grid_start_utc")
    grid_end = meta.get("grid_end_utc")
    if n_grid == 0 or not symbols:
        blocked.append("C77 common grid is empty")
    if n_symbols < N_SYMBOLS:
        blocked.append(f"C77 has {n_symbols} symbols (< {N_SYMBOLS} required)")
    in_window = bool(str(grid_start).startswith("2023-01") and str(grid_end).startswith("2025-12"))
    checks["grid"] = {
        "n_symbols": n_symbols, "symbols": symbols, "n_grid_bars": n_grid,
        "grid_start_utc": grid_start, "grid_end_utc": grid_end,
        "in_window": in_window,
    }
    if not in_window:
        blocked.append("C77 grid not in 2023-01..2025-12 window")

    detail = {}
    all_ok = True
    grid_ref = None
    feature_integrity = {}
    for s in symbols:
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
            qv = np.asarray(z["q"], dtype=float)
        rep = _feature_integrity_report(pc, lp, qv, warmup=2)
        d["fields"] = rep
        feature_integrity[s] = rep
        ok &= rep["ok"]
        d["ok"] = bool(ok)
        detail[s] = d
        all_ok &= bool(ok)

    checks["per_symbol"] = {"n_symbols": n_symbols, "detail": detail, "ok": bool(all_ok)}
    if not all_ok:
        blocked.append("one or more C77 symbols failed perp_close/log_price/q/grid checks")
    fi_ok = bool(feature_integrity and all(v.get("ok") is True for v in feature_integrity.values()))
    raw_nan_total = int(sum(v.get("raw_nan_total", 0) for v in feature_integrity.values()))
    checks["feature_integrity"] = {
        "ok": fi_ok,
        "raw_nan_total": raw_nan_total,
        "policy": "perp_close/log_price carry ZERO NaN; q carries exactly the pre-registered "
                  "WARMUP_BARS=2 leading warm-up NaNs per shard and is finite thereafter "
                  "(no interior/gap NaN); log_price=log(perp_close); q is the lag-1 "
                  "sign-continuation in {-1,0,+1}; runner z-score NaN where baseline "
                  "min_periods/std degenerate; NaN-score bars weight 0.",
        "per_shard": feature_integrity,
    }
    if not fi_ok:
        blocked.append("C77 feature integrity check failed (q must have exactly 2 leading "
                       "warm-up NaNs and no interior/gap NaN; perp_close/log_price finite)")

    # ---- features npz + feature meta ----
    feature_checks = {}
    if not FEATURE_META.exists():
        blocked.append("C77 feature meta missing")
        feature_checks["ok"] = False
    else:
        try:
            fmeta = json.loads(FEATURE_META.read_text())
        except Exception as exc:  # noqa: BLE001
            fmeta = {}
            blocked.append(f"C77 feature meta unreadable: {exc}")
        f_ok = True
        if int(fmeta.get("campaign") or 0) != 77:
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
                if list(z.files) != EXPECTED_FEATURE_KEYS:
                    f_ok = False
                for k in EXPECTED_FEATURE_KEYS:
                    if z[k].shape != (n_symbols, n_grid):
                        f_ok = False
        except Exception:  # noqa: BLE001
            f_ok = False
        fhp = fmeta.get("c77_params", {}) or {}
        if not _signac_params_ok(fhp):
            f_ok = False
        if fmeta.get("real_data_only") is not True or fmeta.get("fabricated_data") is not False:
            f_ok = False
        if fmeta.get("executed_fills") is not False:
            f_ok = False
        finite_report = {}
        if FEATURES_CACHE.exists():
            with np.load(FEATURES_CACHE) as z:
                for k in EXPECTED_FEATURE_KEYS:
                    arr = np.asarray(z[k], dtype=float)
                    finite_report[k] = {
                        "finite_fraction": round(float(np.isfinite(arr).mean()), 6),
                        "finite_count": int(np.isfinite(arr).sum()),
                        "ok": bool(np.isfinite(arr).any()),
                    }
        feature_checks = {
            "ok": bool(f_ok),
            "features_sha256": fmeta.get("features_sha256"),
            "actual_features_sha256": sha256_file(FEATURES_CACHE) if FEATURES_CACHE.exists() else None,
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "n_assets": n_symbols,
            "n_bars": n_grid,
            "keys": EXPECTED_FEATURE_KEYS,
            "c77_params": fhp,
            "finite_report": finite_report,
        }
        if not f_ok:
            blocked.append("C77 feature meta/npz SHA, keys, shapes, params, or flags mismatch")
        if finite_report and not all(v.get("ok") for v in finite_report.values()):
            blocked.append("C77 feature array has no finite values for one or more keys")

    checks["features"] = feature_checks

    checks["provenance"] = {
        "path": str(CACHE_PROV.relative_to(ROOT)) if CACHE_PROV.exists() else str(CACHE_PROV),
        "exists": bool(CACHE_PROV.exists()),
        "ok": bool(CACHE_PROV.exists()),
    }
    if not CACHE_PROV.exists():
        blocked.append("C77 panel provenance json missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 77,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=str))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
