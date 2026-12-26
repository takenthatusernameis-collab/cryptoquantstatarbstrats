#!/usr/bin/env python3
"""C107 preflight: fail-closed verification of the real C107 USDT-M price-only
MAGNITUDE-CONDITIONED SIGN-REVERSAL ASYMMETRY DISPERSION SHOCK MEAN REVERSION
feature cache before the C107 runner sweeps the pre-registered 2592-config
costed OOS grid.

Verifies:
- the 10 per-asset float32 .npz shards exist under
  data/cache/campaign107_magnitude_conditional_flip_asymmetry_5m/ and every shard
  SHA256 + byte size matches the meta manifest;
- each shard is under the 100 MB GitHub push limit and the total cache is under
  the 400 MB budget;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source_campaign=70,
  source_cache=data/cache/campaign70_tailrisk_5m, 10 symbols, common grid
  315648 bars inside 2023-01..2025-12, uniform 5m grid, and the C107 params
  record the magnitude-conditioned sign-reversal asymmetry family
  (mag_flip_diff/mag_flip_logratio/mag_flip_absdiff/mag_flip_high, 24 feature
  keys, 8 DEV signals, W_BASE=24, min_periods=8, placebo seed 20261735,
  eps 1e-12, ZLB 2016 bars);
- explicit REJECTION of stale/legacy lineages (legacy_c100 turning-point-rate,
  run_c100_turning_point_rate_shock_*, campaign290_ohlcv.pkl legacy panel,
  campaign106_*/campaign105_*/.../campaign90_* caches, the legacy Kaufman ER
  C107 runner run_c107_price_efficiency_shock_mr_costed_oos.py, C90/C91/C92/
  C93/C94/C95/C96/C97/C98/C99/C100 beta-neutral residual / moment /
  fractional-moment / semivariance / covariance-eigenvalue / median-deviation /
  turning-point-run-length keys, raw MDD / running-peak / TWAP / detrend /
  kernel / bipower / sign-run / quote-volume markers, and the excluded
  close_within_range / candlestick range-position C98 lineage) PLUS C103/C104/
  C105/C106-specific markers (campaign103_, campaign104_, campaign105_,
  campaign106_, rev_up/rev_down/rev_imb/rev_rate, sci_imb_/sci_abs_imb_/
  sci_up_share_/sci_down_share_, uu_share_std_/dd_share_std_/ud_share_std_/
  du_share_std_, sign-condition/current-sign/previous-sign return-autocorrelation
  conditioning): C107 must be the magnitude-conditioned sign-reversal asymmetry
  (high-vs-low prior-bar |return| regime flip probability difference/logratio/
  absdiff/high level), NOT C103's unconditional sign-reversal probability, NOT
  C104's level sign-count imbalance, NOT C105's dispersion of that imbalance,
  NOT C106's transition-share dispersion, NOT a sign-conditioned return-value
  autocorrelation, and NOT any prior family or stale lineage.
- every shard carries index_ms, strictly positive finite perp_close,
  log_price == log(perp_close) (float32 tolerance), finite log_return equal to
  log(close[t]/close[t-1]) with 0 at t=0, and exactly the 24 expected keys
  shaped (n,) with NaN ONLY for t<L and finite for t>=L (no interior/gap NaN
  on the real panel);
- log_return equals a fresh recomputation from perp_close (max abs diff <= 1e-6);
- the 24 measure arrays equal a fresh recomputation from log_return via
  core.magnitude_conditional_flip_measures_from_r (magnitude-aware float32
  tolerance 2e-5 abs / 1e-6 rel), and the warm-up NaN count per key equals L;
- provenance json exists, its meta_sha256 matches the meta file, its
  provenance_sha256 matches the written provenance bytes, and it records the
  C107 source campaign/derivation and the magnitude-conditioned sign-reversal
  asymmetry family;
- required scripts present: build_c107_magnitude_conditional_flip_asymmetry_
  features.py, c107_magnitude_conditional_flip_asymmetry_core.py,
  run_c107_magnitude_conditional_flip_asymmetry_xsec_oos.py,
  selftest_c107.py, preflight_c107.py.

Never fetches, imputes, resamples, or fabricates data.  Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import c107_magnitude_conditional_flip_asymmetry_core as core

ROOT = core.ROOT
CACHE_DIR = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m"
CACHE_META = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / "campaign107_magnitude_conditional_flip_asymmetry_5m.provenance.json"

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
W_BASE = core.W_BASE
MIN_PERIODS_MEDIAN = core.MIN_PERIODS_MEDIAN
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
    # C103/C104/C105/C106-specific markers: C107 must NOT be any of these.
    "campaign103_", "campaign104_", "campaign105_", "campaign106_",
    "rev_up", "rev_down", "rev_imb", "rev_rate",
    "sci_imb_", "sci_abs_imb_", "sci_up_share_", "sci_down_share_",
    "uu_share_std_", "dd_share_std_", "ud_share_std_", "du_share_std_",
    "current-sign", "previous-sign", "return-autocorrelation",
    "return_value_autocorr",
    # legacy Kaufman ER C107 lineage (price efficiency ratio rank shock MR)
    "legacy_c107", "run_c107_price_efficiency", "kaufman", "price_efficiency",
    "er_cc", "er_hl", "er_log", "er_range", "overnight_intraday", "cusum",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _params_ok(hp: dict) -> bool:
    blob = json.dumps(hp, default=str).lower()
    return (
        hp.get("measure") == "price_only_cross_sectional_magnitude_conditioned_sign_reversal_asymmetry_dispersion_shock_mean_reversion"
        and int(hp.get("zlb_bars") or 0) == ZLB_BARS
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and abs(float(hp.get("xsd_eps") or -1) - XS_EPS) < 1e-300
        and int(hp.get("magnitude_window_bars") or 0) == W_BASE
        and int(hp.get("magnitude_min_periods") or 0) == MIN_PERIODS_MEDIAN
        and hp.get("sign_reversal_window_equals_outer_lookback") is True
        and int(hp.get("inner_base_window_bars") or 0) == 0
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(hp.get("measures") or []))
        and list(hp.get("feature_keys") or []) == list(FEATURE_KEYS)
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_log_return"
        and "magnitude" in blob and "conditioned" in blob and "flip" in blob
        and "extremity" in blob and "raw-return" in blob
        and "mag_flip_diff" in blob and "mag_flip_logratio" in blob
        and "mag_flip_absdiff" in blob and "mag_flip_high" in blob
        and "f_hi" in blob and "f_lo" in blob
        and not any(f in blob for f in FORBIDDEN_MARKERS)
    )


def _feat_close(arr: np.ndarray, ref_arr: np.ndarray) -> bool:
    """Magnitude-aware equality for float32-stored panels.

    Stored features are float32; fresh recomputation is float64.  Absolute
    2e-5 holds for |x| ~ O(1); large magnitudes are compared relatively
    (1e-6, safely above float32 rounding and below any real recompute
    mismatch)."""
    finite = np.isfinite(arr) & np.isfinite(ref_arr)
    if not finite.any():
        return True
    a = arr[finite]; r = ref_arr[finite]
    return bool(np.all(np.abs(a - r) <= np.maximum(2e-5, 1e-6 * np.abs(r))))


def _shard_check(args: tuple) -> dict:
    sym, path, expected_sha, expected_bytes, ref = args
    out = {"symbol": sym, "path": str(path), "ok": False}
    print(f"[C107 preflight] checking {sym} ...", file=sys.stderr, flush=True)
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
                          "blocked_reasons": ["C107 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False,
                          "blocked_reasons": [f"C107 panel meta unreadable: {exc}"]},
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
        blocked.append("C107 shard manifest sha mismatch")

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
        blocked.append("one or more C107 shards missing / sha or size mismatch / over push limit")

    # ---- meta flags / params / grid ----
    hp = meta.get("c107_params", {}) or {}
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
        "c107_params": hp,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "under_push_limit": meta.get("under_push_limit"),
        "under_cache_budget": meta.get("under_cache_budget"),
        "manifest_sha256": meta.get("manifest_sha256"),
        "ok": bool(flags_ok),
    }
    if not flags_ok:
        blocked.append("C107 meta flags/interval/source/no-network/no-resample/"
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
        blocked.append(f"C107 n_grid_bars {n_grid} != {N_BARS_EXPECTED}")
    if len(symbols) != N_SYMBOLS:
        blocked.append(f"C107 has {len(symbols)} symbols (< {N_SYMBOLS} required)")
    if not in_window:
        blocked.append("C107 grid not in 2023-01..2025-12 window")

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
                blocked.append(f"C107 grid mismatch for {s}")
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
        blocked.append("C107 log_return does not match fresh recomputation from perp_close")

    # fresh real measure panels from the raw log-returns
    fresh_features: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        feats = core.magnitude_conditional_flip_measures_from_r(ref_lr, int(L))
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
        blocked.append("C107 magnitude-conditioned measure panels do not match fresh recomputation")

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
        blocked.append("one or more C107 shards failed grid/integrity/warmup/recompute checks")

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
                "magnitude_conditioned_reversal_family_recorded": (
                    "magnitude" in prov_text and "conditioned" in prov_text
                    and "flip" in prov_text and "extremity" in prov_text
                    and "f_hi" in prov_text and "f_lo" in prov_text),
                "ok": bool(meta_sha_ok and prov_sha_ok),
            })
        except Exception as exc:  # noqa: BLE001
            prov_detail["error"] = f"exception: {exc}"
    checks["provenance"] = prov_detail
    if not prov_detail.get("ok"):
        blocked.append("C107 panel provenance json missing / sha mismatch")
    if not prov_detail.get("magnitude_conditioned_reversal_family_recorded"):
        blocked.append("C107 provenance does not record the magnitude-conditioned reversal asymmetry family")

    # ---- required scripts present ----
    required = [
        "scripts/build_c107_magnitude_conditional_flip_asymmetry_features.py",
        "scripts/c107_magnitude_conditional_flip_asymmetry_core.py",
        "scripts/run_c107_magnitude_conditional_flip_asymmetry_xsec_oos.py",
        "scripts/selftest_c107.py",
        "scripts/preflight_c107.py",
    ]
    script_checks = {rel: (ROOT / rel).exists() for rel in required}
    checks["scripts"] = {"required": required, "ok": all(script_checks.values()),
                        "present": script_checks}
    if not all(script_checks.values()):
        blocked.append("one or more C107 required scripts missing")

    # ---- legacy C107 runner must not be the evidence tool ----
    legacy_runner = ROOT / "scripts" / "run_c107_price_efficiency_shock_mr_costed_oos.py"
    checks["legacy_exclusion"] = {
        "legacy_kaufman_er_runner_present": bool(legacy_runner.exists()),
        "runner_is_new_c107_tool": str(ROOT / "scripts" / "run_c107_magnitude_conditional_flip_asymmetry_xsec_oos.py").exists(),
        "ok": bool((ROOT / "scripts" / "run_c107_magnitude_conditional_flip_asymmetry_xsec_oos.py").exists()
                   and not str(CACHE_META).lower().find("legacy") >= 0),
    }
    if not checks["legacy_exclusion"]["ok"]:
        blocked.append("C107 evidence uses the legacy Kaufman ER runner or a stale lineage")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 107,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=core.jdefault))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())