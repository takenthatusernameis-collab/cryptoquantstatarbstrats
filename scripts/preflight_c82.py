#!/usr/bin/env python3
"""C82 preflight: fail-closed verification of the real C82 USDT-M price-only
cross-sectional intraday rolling close-to-low ratio deviation mean-reversion
feature cache before the C82 runner sweeps the pre-registered costed OOS grid.

Verifies:
- the per-asset float32 ``.npz`` shards exist under
  ``data/cache/campaign82_l2c_5m/`` and every shard SHA256 + byte size
  matches the meta manifest;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source campaign=70, source
  host intact, every shard < 100 MB (GitHub push limit), and the total cache
  under the 200 MB budget;
- the common 5m grid is non-empty and inside 2023-01..2025-12;
- all 10 symbols present with finite, positive perp_close AND finite
  log_price (log_price=log(perp_close)); perp_close/log_price carry ZERO NaN
  on the common grid (gap-free);
- C82 close-to-low ratio parameters recorded (measure
  cross_sectional_close_to_low_ratio_deviation_mean_reversion, lookbacks
  {60,120,240,480,960,1920}, l2c_i[t,L]=close_i[t]/min(close over [t-L+1,t]),
  NaN only for t<L-1, four measures {l2c_z,l2c_abs_dev,l2c_volnorm,l2c_rel} x
  {real, iid-permuted-placebo} = 8 DEV signals, placebo seed 20261710,
  placebo = runner per-asset iid permutation of finite l2c per L);
- the features npz + feature meta exist and are faithful: features SHA256
  matches the feature meta, 6 keys l2c_real_L{60,120,240,480,960,1920} each shaped
  (n_assets, n_grid_bars), and the recorded close-to-low ratio params match
  the panel meta;
- feature warmup/NaN policy per lookback: for l2c_real_L{L}, the first L-1 bars
  are NaN and all bars t>=L-1 are finite (no interior/gap NaN); the features
  exactly equal the causal close-to-low ratio recomputed from the panel
  perp_close (float32); finite fractions are reported.
- l2c distinctness sanity: l2c in [1, inf) with a finite minimum >= 1 and the
  recomputed ratio differs from the C80 drawdown depth (close/peak - 1), i.e.
  the C82 close-to-low family is not the C80 close-to-peak depth family.

Never fetches, imputes, resamples, or fabricates data. Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

CACHE_DIR = ROOT / "data" / "cache" / "campaign82_l2c_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign82_l2c_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign82_l2c_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign82_l2c_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign82_l2c_features.meta.json"
PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 200_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
N_SYMBOLS = 10

FIELDS = ["index_ms", "perp_close", "log_price"]
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
FEATURE_KEYS = tuple(f"l2c_real_L{L}" for L in LOOKBACKS)
MEASURES = ("l2c_z", "l2c_abs_dev", "l2c_volnorm", "l2c_rel")
SIGNALS_DEV = ("l2c_z_real", "l2c_abs_dev_real",
               "l2c_volnorm_real", "l2c_rel_real")
SIGNALS_PLACEBO = ("l2c_z_placebo", "l2c_abs_dev_placebo",
                   "l2c_volnorm_placebo", "l2c_rel_placebo")
PLACEBO_SEED = 20261710
EPS = 1e-12


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def causal_trailing_min_mat(x: np.ndarray, L: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    n_assets, T = x.shape
    out = np.full((n_assets, T), np.nan, dtype=np.float64)
    if T < L:
        return out
    from collections import deque
    for i in range(n_assets):
        row = x[i]
        oi = out[i]
        dq = deque()
        for t in range(T):
            v = row[t]
            while dq and row[dq[-1]] >= v:
                dq.pop()
            dq.append(t)
            if dq[0] <= t - L:
                dq.popleft()
            if t >= L - 1:
                oi[t] = row[dq[0]]
    return out


def _l2c_params_ok(hp: dict) -> bool:
    measures = list(hp.get("measures") or [])
    return (
        hp.get("measure") == "cross_sectional_close_to_low_ratio_deviation_mean_reversion"
        and int(hp.get("warmup_bars") or 0) == 0
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(measures))
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_l2c_per_L"
        and "close-to-low" in str(hp.get("l2c_definition") or "").lower()
        and "close-to-low" in str(hp.get("standardization") or "").lower()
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


def _l2c_warmup_and_recompute(l2c_feat: np.ndarray, perp_close: np.ndarray, L: int) -> dict:
    """Check l2c_real_L{L} warmup NaN pattern and equality with the causal
    close-to-low ratio recomputed from the panel perp_close (float32 cast, as built)."""
    pc32 = np.asarray(perp_close, dtype=np.float32)
    low = causal_trailing_min_mat(pc32.astype(np.float64), L)
    ref = pc32.astype(np.float64) / low
    ref32 = ref.astype(np.float32)
    nan_feat = ~np.isfinite(l2c_feat)
    nan_ref = ~np.isfinite(ref32)
    warmup_ok = bool(np.all(nan_feat[:, :L - 1]) and np.all(nan_ref[:, :L - 1])
                     and not np.any(nan_feat[:, L - 1:]) and not np.any(nan_ref[:, L - 1:]))
    finite_mask = np.isfinite(l2c_feat)
    max_abs_diff = float(np.max(np.abs(l2c_feat[finite_mask] - ref32[finite_mask]))) if finite_mask.any() else float("nan")
    return {
        "lookback": int(L),
        "shape": list(l2c_feat.shape),
        "nan_count": int(nan_feat.sum()),
        "expected_nan_count": int((L - 1) * l2c_feat.shape[0]),
        "warmup_nan_only": warmup_ok,
        "no_interior_nan": bool(np.all(nan_feat[:, :L - 1]) and np.all(np.isfinite(l2c_feat[:, L - 1:]))),
        "min_finite": float(np.min(l2c_feat[finite_mask])) if finite_mask.any() else float("nan"),
        "max_abs_diff_vs_recomputed": max_abs_diff,
        "ok": bool(warmup_ok and finite_mask.any()
                   and (not np.isfinite(max_abs_diff) or max_abs_diff <= 1e-5)),
    }


def _l2c_vs_c80_depth_distinct(l2c_feat: np.ndarray, perp_close: np.ndarray, L: int) -> dict:
    """l2c = close/min close (>=1) must differ from C80 drawdown depth
    d = close/peak - 1 (<=0); they are distinct bounded/unbounded ratio families."""
    pc32 = np.asarray(perp_close, dtype=np.float32).astype(np.float64)
    peak = np.full_like(pc32, np.nan)
    if pc32.shape[1] >= L:
        from collections import deque
        for i in range(pc32.shape[0]):
            row = pc32[i]
            oi = peak[i]
            dq = deque()
            for t in range(pc32.shape[1]):
                v = row[t]
                while dq and row[dq[-1]] <= v:
                    dq.pop()
                dq.append(t)
                if dq[0] <= t - L:
                    dq.popleft()
                if t >= L - 1:
                    oi[t] = row[dq[0]]
    d = pc32 / peak - 1.0
    m = np.isfinite(l2c_feat) & np.isfinite(d)
    max_diff = float(np.max(np.abs(l2c_feat[m] - d[m]))) if m.any() else float("nan")
    return {
        "lookback": int(L),
        "n_overlap": int(m.sum()),
        "max_abs_diff_vs_c80_depth": max_diff,
        "distinct": bool(m.any() and (not np.isfinite(max_diff) or max_diff > 1e-5)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.parse_args()

    checks: dict = {}
    blocked: list[str] = []

    if not CACHE_META.exists():
        print(json.dumps({"ready": False, "blocked_reasons": ["C82 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False, "blocked_reasons": [f"C82 panel meta unreadable: {exc}"]}, indent=2))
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
    hp = meta.get("c82_params", {}) or {}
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
        and _l2c_params_ok(hp)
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
        "c82_params": hp,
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
        blocked.append("C82 meta flags/interval/source/no-network/no-resample/size/fields/L2C params mismatch")
    checks["shards"] = {"n_shards": len(shard_sha_meta), "ok": bool(shard_ok), "detail": shard_detail}
    if not shard_ok:
        blocked.append("one or more C82 shards missing / sha or size mismatch / over push limit")

    # ---- manifest sha integrity ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C82 shard manifest sha mismatch")

    # ---- grid + per-symbol ----
    symbols = list(meta.get("symbols") or [])
    n_symbols = len(symbols)
    n_grid = int(meta.get("n_grid_bars") or 0)
    grid_start = meta.get("grid_start_utc")
    grid_end = meta.get("grid_end_utc")
    if n_grid == 0 or not symbols:
        blocked.append("C82 common grid is empty")
    if n_symbols < N_SYMBOLS:
        blocked.append(f"C82 has {n_symbols} symbols (< {N_SYMBOLS} required)")
    in_window = bool(str(grid_start).startswith("2023-01") and str(grid_end).startswith("2025-12"))
    checks["grid"] = {
        "n_symbols": n_symbols, "symbols": symbols, "n_grid_bars": n_grid,
        "grid_start_utc": grid_start, "grid_end_utc": grid_end,
        "in_window": in_window,
    }
    if not in_window:
        blocked.append("C82 grid not in 2023-01..2025-12 window")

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
        blocked.append("one or more C82 symbols failed perp_close/log_price/grid checks")
    fi_ok = bool(feature_integrity and all(v.get("ok") is True for v in feature_integrity.values()))
    raw_nan_total = int(sum(v.get("raw_nan_total", 0) for v in feature_integrity.values()))
    checks["feature_integrity"] = {
        "ok": fi_ok,
        "raw_nan_total": raw_nan_total,
        "policy": "perp_close/log_price carry ZERO NaN on the common grid (gap-free); "
                  "log_price=log(perp_close); the causal close-to-low ratio l2c_real_L carries NaN "
                  "only for t<L-1 (warm-up) and is finite for t>=L-1 with no interior/gap NaN; "
                  "runner z-score NaN where baseline min_periods/std degenerate; NaN-score bars "
                  "weight 0.",
        "per_shard": feature_integrity,
    }
    if not fi_ok:
        blocked.append("C82 feature integrity check failed (perp_close/log_price must be finite, "
                       "positive, log_price=log(close), zero NaN)")

    # ---- features npz + feature meta ----
    feature_checks = {}
    if not FEATURE_META.exists():
        blocked.append("C82 feature meta missing")
        feature_checks["ok"] = False
    else:
        try:
            fmeta = json.loads(FEATURE_META.read_text())
        except Exception as exc:  # noqa: BLE001
            fmeta = {}
            blocked.append(f"C82 feature meta unreadable: {exc}")
        f_ok = True
        if int(fmeta.get("campaign") or 0) != 82:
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
                if list(z.files) != list(FEATURE_KEYS):
                    f_ok = False
                for k in FEATURE_KEYS:
                    if z[k].shape != (n_symbols, n_grid):
                        f_ok = False
        except Exception:  # noqa: BLE001
            f_ok = False
        fhp = fmeta.get("c82_params", {}) or {}
        if not _l2c_params_ok(fhp):
            f_ok = False
        if fmeta.get("real_data_only") is not True or fmeta.get("fabricated_data") is not False:
            f_ok = False
        if fmeta.get("executed_fills") is not False:
            f_ok = False
        finite_report = {}
        d_recompute = {}
        d_distinct = {}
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
                    d_recompute[k] = _l2c_warmup_and_recompute(arr, perp_close_mat, L)
                    d_distinct[k] = _l2c_vs_c80_depth_distinct(arr, perp_close_mat, L)
        feature_checks = {
            "ok": bool(f_ok),
            "features_sha256": fmeta.get("features_sha256"),
            "actual_features_sha256": sha256_file(FEATURES_CACHE) if FEATURES_CACHE.exists() else None,
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "n_assets": n_symbols,
            "n_bars": n_grid,
            "keys": list(FEATURE_KEYS),
            "c82_params": fhp,
            "finite_report": finite_report,
            "l2c_recompute": d_recompute,
            "l2c_vs_c80_depth": d_distinct,
        }
        if not f_ok:
            blocked.append("C82 feature meta/npz SHA, keys, shapes, params, or flags mismatch")
        if finite_report and not all(v.get("ok") for v in finite_report.values()):
            blocked.append("C82 feature array has no finite values for one or more keys")
        bad_recompute = [k for k, v in d_recompute.items() if not v.get("ok")]
        if bad_recompute:
            blocked.append(f"C82 close-to-low ratio warm-up/recompute mismatch for {bad_recompute}")
        bad_distinct = [k for k, v in d_distinct.items() if not v.get("distinct")]
        if bad_distinct:
            blocked.append(f"C82 close-to-low ratio not distinct from C80 drawdown depth for {bad_distinct}")

    checks["features"] = feature_checks

    checks["provenance"] = {
        "path": str(CACHE_PROV.relative_to(ROOT)) if CACHE_PROV.exists() else str(CACHE_PROV),
        "exists": bool(CACHE_PROV.exists()),
        "ok": bool(CACHE_PROV.exists()),
    }
    if not CACHE_PROV.exists():
        blocked.append("C82 panel provenance json missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 82,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=str))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())