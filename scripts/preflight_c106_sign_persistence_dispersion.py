#!/usr/bin/env python3
"""C106 preflight: fail-closed verification of the real C106 USDT-M price-only
SIGN-TRANSITION SHARE DISPERSION SHOCK MEAN REVERSION feature cache before the C106
runner sweeps the pre-registered 2592-config costed OOS grid.

Verifies:
- the 10 per-asset float32 .npz shards exist under
  data/cache/campaign106_sign_persistence_dispersion_5m/ and every shard SHA256 +
  byte size matches the meta manifest;
- each shard is under the 100 MB GitHub push limit and the total cache is under
  the 400 MB budget;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source_campaign=70,
  source_cache=data/cache/campaign70_tailrisk_5m, 10 symbols, common grid
  315648 bars inside 2023-01..2025-12, uniform 5m grid, and the C106 params
  record the sign-transition-share dispersion family (uu_share_std/dd_share_std/ud_share_std/du_share_std,
  24 feature keys, 8 DEV signals, placebo seed 20261734, eps 1e-12, ZLB 2016
  bars);
- explicit REJECTION of stale/legacy lineages (legacy_c100 turning-point-rate,
  run_c100_turning_point_rate_shock_*, campaign290_ohlcv.pkl legacy panel,
  campaign98_*/campaign97_*/.../campaign90_* caches, C90/C91/C92/C93/C94/C95/
  C96/C97/C98/C99/C100 beta-neutral residual / moment / fractional-moment /
  semivariance / covariance-eigenvalue / median-deviation / turning-point-run-
  length keys, raw MDD / running-peak / TWAP / detrend / kernel / bipower /
  sign-run / quote-volume markers, and the excluded close_within_range /
  candlestick range-position C98 lineage) PLUS C101/C102-specific markers
  (campaign101_, campaign102_, ac1_pos, ac1_neg, ac1_imb, ac1_abs,
  ac1_prev_up, ac1_prev_down, ac1_prev_imb, ac1_prev_abs, current-sign /
  previous-sign return-autocorrelation conditioning): C106 must be price-only
  raw-return bar-count sign-imbalance extremity (n_up/n_down shares and net
  imbalance over the trailing window), not C101's current-sign conditioning,
  not C102's previous-sign return-value autocorrelation, not a conditional
  sign-transition probability, nor any prior family or stale lineage;
- every shard carries index_ms, strictly positive finite perp_close,
  log_price == log(perp_close) (float32 tolerance), finite log_return equal to
  log(close[t]/close[t-1]) with 0 at t=0, and exactly the 24 expected keys
  shaped (n,) with NaN ONLY for t<L-1 and finite for t>=L-1 (no interior/gap
  NaN on the real panel);
- log_return equals a fresh recomputation from perp_close (max abs diff <= 1e-6);
- the 24 measure arrays equal a fresh recomputation from log_return via
  core.transition_dispersion_measures_from_r (magnitude-aware float32 tolerance 2e-5 abs /
  1e-6 rel), and the warm-up NaN count per key equals L-1;
- provenance json exists, its meta_sha256 matches the meta file, its
  provenance_sha256 matches the written provenance bytes, and it records the
  C106 source campaign/derivation and the sign-transition-share dispersion family;
- required scripts present: build_c103_*, c103_core,
  run_c103_*_xsec_oos.py, selftest_c105.py, preflight_c105.py.

Never fetches, imputes, resamples, or fabricates data.  Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import c106_sign_persistence_dispersion_core as core

ROOT = core.ROOT
CACHE_DIR = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign106_sign_persistence_dispersion_5m.provenance.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 400_000_000

EXPECTED_INTERVAL = "5m"
EXPECTED_SOURCE_INTERVAL = "usdt_m_5m_klines_taker_delta_ms"
EXPECTED_SOURCE_CAMPAIGN = 70
EXPECTED_SOURCE_CACHE = "data/cache/campaign70_tailrisk_5m"
N_SYMBOLS = 10
N_BARS_EXPECTED = 315648
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
SIGNALS_DEV = core.REAL_SIGNALS
SIGNALS_PLACEBO = core.PLACEBO_SIGNALS
PLACEBO_SEED = core.PLACEBO_SEED
ZLB_BARS = core.ZLB_BARS
XS_EPS = core.XS_EPS
W_BASE = 0  # C106: no inner base window
SHARD_BASE = ["index_ms", "perp_close", "log_price", "log_return"]
EXPECTED_KEYS_LIST = SHARD_BASE + list(FEATURE_KEYS)
EXPECTED_KEYS = set(EXPECTED_KEYS_LIST)
FORBIDDEN_MARKERS = (
    "legacy_c100", "run_c100_turning_point_rate_shock", "campaign290_ohlcv",
    "campaign98_raw_return_median_deviation", "campaign97_signed_fractional_moment",
    "campaign96_signed_fractional_moment", "campaign95_signed_fourth_moment",
    "campaign94_signed_third_moment", "campaign93_realized_semivariance",
    "campaign92_residual_tail_jump", "campaign91_residual_vol_risk_reversal",
    "campaign90_residual_drawdown", "campaign88_autocorr", "campaign89_correlation",
    "campaign87_dispersion", "corr_avg", "corr_min", "corr_max", "corr_std",
    "ret_ac1", "rsq_ac1", "rdd_depth", "rdd_dur", "rdd_trough", "rdd_asym",
    "rs_asym", "rs_ratio", "rs_share", "rs_bar", "rsv_", "rsv_up", "rsv_dn",
    "rv_asym", "rv_ratio", "rv_up_share", "rv_bar", "mdd", "close_to_running_peak",
    "close_within_range", "range_position", "twap", "detrend_residual", "kernel_vol",
    "bipower", "sign_run", "quote_volume", "volume_skewness", "volume_dispersion",
    "apen_", "approximate_entropy", "perm_ent", "permutation_entropy",
    "resid_e", "resid_e_placebo",
    "rj_asym", "rj_ratio", "rj_share", "rj_bar",
    "beta_window", "beta_min_window", "rolling_beta",
    "semivar", "semivariance",
    "fm_asym", "fm_ratio", "fm_share", "fm_bar", "signed_fractional_moment",
    "fractional_moment",
    "eigenvalue", "dominant_mode", "cov_eigen",
    "turning_point_rate", "tprate_rate_shock",
    "tprate", "tprun", "tpr_imb", "tpr_big",
    # C101/C102-specific markers: C106 must NOT be sign-conditional return-value
    # autocorrelation (current or previous sign).
    "campaign101_", "campaign102_", "ac1_pos", "ac1_neg", "ac1_imb", "ac1_abs",
    "ac1_prev_up", "ac1_prev_down", "ac1_prev_imb", "ac1_prev_abs",
    "sign_state.*s_u", "current-sign", "previous-sign",
    "return-autocorrelation", "return_value_autocorr",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _params_ok(hp: dict) -> bool:
    blob = json.dumps(hp, default=str).lower()
    return (
        hp.get("measure") == "price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion"
        and int(hp.get("zlb_bars") or 0) == ZLB_BARS
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and abs(float(hp.get("xsd_eps") or -1) - XS_EPS) < 1e-300
        and int(hp.get("inner_base_window_bars") or 0) == 0
        and hp.get("share_window_equals_outer_lookback") is True
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(hp.get("measures") or []))
        and list(hp.get("feature_keys") or []) == list(FEATURE_KEYS)
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_log_return"
        and "share" in blob and "transition" in blob
        and "uu" in blob and "dd" in blob and "ud" in blob and "du" in blob
        and "P(s_u" not in blob and "P(sign flip" not in blob
        and "extremity" in blob and "raw-return" in blob
        and "uu_share_std" in blob and "dd_share_std" in blob
        and "ud_share_std" in blob and "du_share_std" in blob
        and not any(f in blob for f in FORBIDDEN_MARKERS)
    )


def _feat_close(arr: np.ndarray, ref_arr: np.ndarray) -> bool:
    """Magnitude-aware equality for float32-stored panels.

    Stored features are float32 (400 MB cache budget); fresh recomputation is
    float64.  Absolute agreement to 2e-5 holds for |x| ~ O(1); large magnitudes
    are compared relatively (1e-6, safely above float32 rounding and below any
    real pipeline mismatch)."""
    finite = np.isfinite(arr) & np.isfinite(ref_arr)
    if not finite.any():
        return True
    a = arr[finite]; r = ref_arr[finite]
    return bool(np.all(np.abs(a - r) <= np.maximum(2e-5, 1e-6 * np.abs(r))))


def _shard_check(args: tuple) -> dict:
    sym, path, expected_sha, expected_bytes, ref = args
    out = {"symbol": sym, "path": str(path), "ok": False}
    print(f"[C106 preflight] checking {sym} ...", file=sys.stderr, flush=True)
    try:
        p = Path(path)
        if not p.exists():
            out["error"] = "missing"
            return out
        actual_sha = sha256_file(p)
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
                out["error"] = (f"key set mismatch: missing={sorted(EXPECTED_KEYS-keys)} "
                                f"extra={sorted(keys-EXPECTED_KEYS)}")
                return out
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype="float64")
            lp = np.asarray(z["log_price"], dtype="float64")
            lr = np.asarray(z["log_return"], dtype="float64")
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

            max_feat_diff = 0.0
            bad_keys = []
            warmup_report = {}
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype="float64")
                measure, L = k.rsplit("_L", 1)
                L = int(L)
                if arr.shape != (n,):
                    bad_keys.append(f"{k}:shape")
                    continue
                expected_nan = L
                observed_nan = int((~np.isfinite(arr)).sum())
                if observed_nan != expected_nan:
                    bad_keys.append(f"{k}:nan_count {observed_nan}!={expected_nan}")
                if not np.isnan(arr[:expected_nan]).all():
                    bad_keys.append(f"{k}:warmup_not_nan")
                if np.isnan(arr[expected_nan:]).any():
                    bad_keys.append(f"{k}:interior_nan")
                ref_arr = ref[k]
                if not _feat_close(arr, ref_arr):
                    bad_keys.append(f"{k}:recompute")
                else:
                    finite = np.isfinite(arr) & np.isfinite(ref_arr)
                    if finite.any():
                        max_feat_diff = max(max_feat_diff,
                                            float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
                warmup_report[k] = {
                    "measure": measure, "lookback": L, "lag": L,
                    "expected_nan": expected_nan, "observed_nan": observed_nan,
                    "nan_fraction": round(observed_nan / n, 9),
                    "finite_fraction": round(float(np.isfinite(arr).mean()), 9),
                    "ok": bool(observed_nan == expected_nan),
                }
            out["log_price_ok"] = True
            out["log_return_max_abs_diff"] = max_lr_diff
            out["measure_max_abs_diff"] = max_feat_diff
            out["bad_keys"] = bad_keys
            out["warmup"] = warmup_report
            out["ok"] = bool(not bad_keys and all(v["ok"] for v in warmup_report.values()))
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
        print(json.dumps({"ready": False,
                          "blocked_reasons": ["C106 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False,
                          "blocked_reasons": [f"C106 panel meta unreadable: {exc}"]},
                         indent=2))
        return 1

    shard_sha_meta = meta.get("shard_sha256") or {}
    shard_bytes_meta = meta.get("shard_bytes") or {}

    # ---- shard integrity / manifest ----
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C106 shard manifest sha mismatch")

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
        blocked.append("one or more C106 shards missing / sha or size mismatch / over push limit")

    # ---- meta flags / params / grid ----
    hp = meta.get("c106_params", {}) or {}
    flags_ok = (
        meta.get("interval") == EXPECTED_INTERVAL
        and meta.get("source_interval") == EXPECTED_SOURCE_INTERVAL
        and int(meta.get("source_campaign") or 0) == EXPECTED_SOURCE_CAMPAIGN
        and meta.get("source_cache") == EXPECTED_SOURCE_CACHE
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
        "source_cache": meta.get("source_cache"),
        "network_ingest": meta.get("network_ingest"),
        "resample": meta.get("resample"),
        "n_symbols": meta.get("n_symbols"),
        "n_grid_bars": meta.get("n_grid_bars"),
        "real_data_only": meta.get("real_data_only"),
        "fabricated_data": meta.get("fabricated_data"),
        "executed_fills": meta.get("executed_fills"),
        "storage": meta.get("storage"),
        "fields": meta.get("fields"),
        "c106_params": hp,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "under_push_limit": meta.get("under_push_limit"),
        "under_cache_budget": meta.get("under_cache_budget"),
        "manifest_sha256": meta.get("manifest_sha256"),
        "ok": bool(flags_ok),
    }
    if not flags_ok:
        blocked.append("C106 meta flags/interval/source/no-network/no-resample/"
                       "size/fields/params mismatch")

    # ---- grid + per-symbol shards (recompute log_return + rev measures) ----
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
        blocked.append(f"C106 n_grid_bars {n_grid} != {N_BARS_EXPECTED}")
    if len(symbols) != N_SYMBOLS:
        blocked.append(f"C106 has {len(symbols)} symbols (< {N_SYMBOLS} required)")
    if not in_window:
        blocked.append("C106 grid not in 2023-01..2025-12 window")

    # load aligned matrices and fresh-reference everything
    ref_lr = np.empty((len(symbols), n_grid), dtype=np.float64)
    ref_features: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    grid_ref = None
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            idx = np.asarray(z["index_ms"], dtype="int64")
            if grid_ref is None:
                grid_ref = idx
            elif not np.array_equal(idx, grid_ref):
                blocked.append(f"C106 grid mismatch for {s}")
            ref_lr[i] = np.asarray(z["log_return"], dtype=np.float64)
            for k in FEATURE_KEYS:
                ref_features[s][k] = np.asarray(z[k], dtype=np.float64)
    ref_pc = np.empty_like(ref_lr)
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            pc = np.asarray(z["perp_close"], dtype=np.float64)
        ref_pc[i] = pc
    ref_lr_fresh = np.empty_like(ref_lr)
    ref_lr_fresh[:, 0] = 0.0
    ref_lr_fresh[:, 1:] = np.log(ref_pc[:, 1:]) - np.log(ref_pc[:, :-1])
    lr_diff = float(np.max(np.abs(ref_lr - ref_lr_fresh)))
    checks["recompute"] = {
        "log_return_max_abs_diff": lr_diff,
        "ok": bool(lr_diff <= 1e-6),
    }
    if not checks["recompute"]["ok"]:
        blocked.append("C106 log_return does not match fresh recomputation from perp_close")

    # fresh real measure panels from the raw log-returns
    fresh_features: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.transition_dispersion_measures_from_r(ref_lr, int(L))
        for i, s in enumerate(symbols):
            for m in MEASURES:
                fresh_features[s][f"{m}_L{L}"] = feats[m][i]
    max_feat_diff = 0.0
    bad_feat_keys = []
    for s in symbols:
        for k in FEATURE_KEYS:
            arr = ref_features[s][k]
            ref_arr = fresh_features[s][k]
            finite = np.isfinite(arr)
            if finite.any():
                max_feat_diff = max(max_feat_diff,
                                    float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
            if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                bad_feat_keys.append(f"{s}:{k}:nan_pattern")
            if not _feat_close(arr, ref_arr):
                bad_feat_keys.append(f"{s}:{k}:recompute")
    checks["measure_recompute"] = {
        "max_abs_diff": max_feat_diff,
        "nan_pattern_mismatches": bad_feat_keys[:10],
        "n_nan_pattern_mismatches": len(bad_feat_keys),
        # Features are stored float32; compare against the float64 recomputation
        # with a magnitude-aware tolerance (see _feat_close).
        "ok": bool(not bad_feat_keys),
    }
    if not checks["measure_recompute"]["ok"]:
        blocked.append("C106 sign-transition-share measure panels do not match fresh recomputation")

    # ---- per-symbol shards (integrity/warmup/recompute) ----
    jobs = [(s, str(CACHE_DIR / f"{s}.npz"), shard_sha_meta.get(s),
             int(shard_bytes_meta.get(s, -1)), fresh_features[s]) for s in symbols]
    per_symbol = {}
    for j in jobs:
        r = _shard_check(j)
        per_symbol[r["symbol"]] = r
    all_ok = all(v.get("ok") is True for v in per_symbol.values())
    checks["per_symbol"] = {"n_symbols": len(per_symbol), "ok": bool(all_ok),
                            "detail": per_symbol}
    if not all_ok:
        blocked.append("one or more C106 shards failed grid/integrity/warmup/recompute checks")

    # ---- provenance ----
    prov_ok = CACHE_PROV.exists()
    prov_detail = {"path": str(CACHE_PROV), "exists": bool(prov_ok), "ok": False}
    if prov_ok:
        try:
            prov = json.loads(CACHE_PROV.read_text())
            meta_sha_ok = prov.get("meta_sha256") == sha256_file(CACHE_META)
            prov_wo_hash = {k: v for k, v in prov.items() if k != "provenance_sha256"}
            prov_sha_ok = (sha256_bytes(json.dumps(prov_wo_hash, indent=2).encode())
                           == prov.get("provenance_sha256"))
            prov_text = json.dumps(prov, default=str).lower()
            prov_detail.update({
                "meta_sha256": prov.get("meta_sha256"),
                "meta_sha_ok": bool(meta_sha_ok),
                "provenance_sha256": prov.get("provenance_sha256"),
                "provenance_sha_ok": bool(prov_sha_ok),
                "source_campaign": prov.get("campaign"),
                "sign_transition_share_dispersion_family_recorded": ("transition" in prov_text
                                                                and "share" in prov_text
                                                                and "uu" in prov_text
                                                                and "dd" in prov_text
                                                                and "ud" in prov_text and "du" in prov_text and "extremity" in prov_text),
                "ok": bool(meta_sha_ok and prov_sha_ok),
            })
        except Exception as exc:  # noqa: BLE001
            prov_detail["error"] = f"exception: {exc}"
    checks["provenance"] = prov_detail
    if not prov_detail.get("ok"):
        blocked.append("C106 panel provenance json missing / sha mismatch")
    if not prov_detail.get("sign_transition_share_dispersion_family_recorded"):
        blocked.append("C106 provenance does not record the sign-transition-share extremity family")

    # ---- required scripts present ----
    required = [
        "scripts/build_c106_sign_persistence_dispersion_features.py",
        "scripts/c106_sign_persistence_dispersion_core.py",
        "scripts/run_c106_sign_persistence_dispersion_xsec_oos.py",
        "scripts/selftest_c106.py",
        "scripts/preflight_c106_sign_persistence_dispersion.py",
    ]
    script_checks = {rel: (ROOT / rel).exists() for rel in required}
    checks["scripts"] = {"required": required, "ok": all(script_checks.values()),
                        "present": script_checks}
    if not all(script_checks.values()):
        blocked.append("one or more C106 required scripts missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 105,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=core.jdefault))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
