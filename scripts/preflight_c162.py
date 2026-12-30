#!/usr/bin/env python3
"""C162 preflight: fail-closed verification of the real C162 USDT-M price-only
CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE WINDOW RETURN DISPERSION feature cache
before the C162 runner sweeps the pre-registered 2592-config costed OOS grid.

Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import c162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST = ("campaign162_price_only_close_only_cross_sectional_close_price_"
       "window_return_dispersion_rolling_zscore_mean_reversion_5m")
CACHE_DIR = ROOT / "data" / "cache" / DST
DST_DIR = CACHE_DIR
CACHE_META = ROOT / "data" / "cache" / f"{DST}.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / f"{DST}.provenance.json"
DST_META = CACHE_META
DST_PROV = CACHE_PROV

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
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)
PLACEBO_SEED = core.PLACEBO_SEED
ZLB_BARS = core.ZLB_BARS
XS_EPS = core.XS_EPS
ENTRY_Z = core.ENTRY_Z
FRAC = core.FRAC
SHARD_BASE = ["index_ms", "perp_close", "log_price", "log_return"]
EXPECTED_KEYS = set(SHARD_BASE + list(FEATURE_KEYS))
# Markers of every other campaign/lineage that must NOT appear in the C162
# panel/meta/provenance. C162's own dispersion names are deliberately present.
FORBIDDEN_MARKERS = (
    "close_trend_residual_", "compute_c160_trend_residual_over_range_measures",
    "window_trend_residual_over_range_extent_mean_reversion", "campaign160_",
    "c160_", "build_c160_",
    "close_trend_residual_above_fraction", "close_trend_residual_below_fraction",
    "close_trend_residual_pos_energy_share", "close_trend_residual_max_abs_streak",
    "compute_c158_trend_residual_sign_residency_measures",
    "window_trend_residual_sign_residency_mean_reversion", "campaign158_",
    "c158_", "build_c158_",
    "window_trend_slope", "window_trend_tstat", "window_trend_r2",
    "window_trend_resid_std", "compute_window_trend_strength_measures",
    "window_trend_strength_mean_reversion", "campaign150_", "c150_", "build_c150_",
    "window_accel_mean_abs", "window_accel_mean_signed", "window_accel_max_abs",
    "window_accel_inflection", "compute_window_acceleration_curvature_measures",
    "window_acceleration_curvature_mean_reversion", "campaign151_", "c151_",
    "build_c151_",
    "close_return_skew", "close_return_excess_kurt", "return_distribution_tail",
    "campaign148_", "c148_", "build_c148_",
    "close_mean_cross_rate", "close_bars_since_mean_cross",
    "window_oscillation_crossing", "campaign147_", "c147_", "build_c147_",
    "close_window_max_drawdown_L", "close_window_max_drawup_L",
    "close_window_avg_drawdown_L", "close_window_avg_drawup_L",
    "window_drawup_drawdown_extent",
    "campaign146_", "c146_", "build_c146_",
    "signed3_recency", "signed_third_moment_path_concentration",
    "campaign145_", "c145_", "build_c145_",
    "max_position", "min_position", "window_extreme_timing",
    "campaign144_", "c144_", "build_c144_",
    "drift_acceleration", "multi_epoch", "campaign143_", "c143_", "build_c143_",
    "downside_upside", "sign_magnitude_asymmetry", "campaign142_", "c142_", "build_c142_",
    "trend_shift", "activity_shift", "two_epoch", "campaign141_", "c141_", "build_c141_",
    "abs_ret_autocorr", "sq_ret_autocorr", "large_move_concentration",
    "volatility_clustering", "campaign140_", "c140_", "build_c140_",
    "directional_choppiness", "close_price_max_run_length",
    "campaign139_", "c139_", "build_c139_",
    "path_efficiency", "campaign138_", "c138_", "build_c138_",
    "path_recency", "cubed_recency", "squared_recency", "fourth_recency",
    "campaign134_", "c134_", "build_c134_", "campaign135_", "c135_", "build_c135_",
    "campaign136_", "c136_", "build_c136_", "campaign137_", "c137_", "build_c137_",
    "close_level_skew", "window_distribution_shape", "campaign133_", "c133_", "build_c133_",
    "rn_return", "range_normalized_return", "campaign132_", "c132_", "build_c132_",
    "close_pct_pos", "close_rec_high", "window_structure", "campaign131_", "c131_", "build_c131_",
    "ret_sign_streak", "return_sign_streak", "return_rank_autocorrelation",
    "cross_asset_correlation_regime", "cardinal return autocorrelation",
    "linear_trend_detrended", "level autocorrelation", "quantile_ratio",
    "drift t-statistic", "trailing peak-drawdown", "drawdown_from_peak",
    "legacy_c131", "legacy_c137", "legacy_c153_volume_autocorr", "volume_fisher",
    "epoch_std_shift", "epoch_skew_shift", "epoch_kurt_shift", "epoch_downside_shift",
    "compute_epoch_distribution_shift_measures", "window_epoch_distribution_shift",
    "campaign152_", "c152_", "build_c152_", "ofi_shock", "volume_autocorr",
    "campaign153_", "abs_ret_gini", "return_magnitude_inequality",
    "campaign153_volume_autocorr", "_ckpt_c153_volume_autocorr", "campaign290_ohlcv",
    "cusum", "market_model",
    "drawdown_spell_current", "drawdown_time_share", "drawdown_spell_count",
    "drawdown_spell_max", "compute_drawdown_duration_measures",
    "window_drawdown_duration", "campaign156_drawdown_duration",
    "c156_drawdown_duration", "build_c156_drawdown_duration",
    "ohlc", "wick", "body", "renewal", "range-distribution",
    "open_price", "high_price", "low_price", "quote_volume",
    "campaign157_", "c157_", "build_c157_", "window_extreme_residency",
    "close_window_extreme_residency_", "near_high_fraction",
    "close_trend_residual_outside_half_std_fraction", "close_trend_residual_outside_full_std_fraction",
    "close_trend_residual_outside_double_std_fraction", "close_trend_residual_max_abs_outside_band_streak",
    "compute_c159_trend_residual_excursion_band_measures", "window_trend_residual_excursion_band_mean_reversion", "campaign159_",
    "c159_", "build_c159_",
    "near_low_fraction",
    "close_window_sq_ret_herfindahl_L", "close_window_sq_ret_max_share_L",
    "close_window_sq_ret_top_half_share_L", "close_window_sq_ret_gini_L",
    "window_squared_return_concentration", "compute_c161_sq_ret_concentration",
    "campaign161_", "c161_", "build_c161_",
    "close_window_sign_size_corr_L", "close_window_up_move_avg_abs_L",
    "close_window_up_move_abs_share_L", "close_window_up_move_count_share_L",
    "window_return_sign_size_leverage_asymmetry", "campaign162_sign_size",
    "build_c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_sign_size_leverage_asymmetry",
    "c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_sign_size_leverage_asymmetry",
    "run_c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_sign_size_leverage_asymmetry",
)
REQUIRED_SCRIPTS = (
    "build_c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_dispersion_rolling_zscore_mean_reversion_features.py",
    "c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_dispersion_rolling_zscore_mean_reversion_core.py",
    "run_c162_price_only_close_only_cross_sectional_close_price_"
    "window_return_dispersion_rolling_zscore_mean_reversion_xsec_oos.py",
    "selftest_c162.py",
    "preflight_c162.py",
)


def _fail(msg: str) -> None:
    print(f"PREFLIGHT_FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def datetime_from_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            if set(z.files) != EXPECTED_KEYS:
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            lr = np.asarray(z["log_return"], dtype=float)
            n = len(idx)
            if not (n > 0 and all(len(a) == n for a in (pc, lp, lr))):
                return False
            if not (np.isfinite(pc).all() and (pc > 0).all()):
                return False
            if not np.isfinite(lp).all() or not np.allclose(lp, np.log(pc),
                                                            rtol=0.0, atol=1e-5):
                return False
            if not np.isfinite(lr).all():
                return False
            ref_lr = np.empty_like(lr)
            ref_lr[0] = 0.0
            ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
            if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
                return False
            for k in FEATURE_KEYS:
                arr = np.asarray(z[k], dtype=float)
                if arr.shape != (n,):
                    return False
                nan_mask = ~np.isfinite(arr)
                finite_mask = ~nan_mask
                if finite_mask.any():
                    first_finite = int(np.argmax(finite_mask))
                    if nan_mask[first_finite:].any():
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
    if int(meta.get("campaign") or 0) != 162:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        return False
    if list(meta.get("symbols") or []) != list(symbols):
        return False
    shard_sha_meta = meta.get("shard_sha256") or {}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        return False
    shard_bytes_meta = meta.get("shard_bytes") or {}
    for s in symbols:
        sp = DST_DIR / f"{s}.npz"
        if not sp.exists():
            return False
        if core.sha256_file(sp) != shard_sha_meta.get(s):
            return False
        if sp.stat().st_size != int(shard_bytes_meta.get(s, -1)):
            return False
        if not _content_ok(sp):
            return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    args = ap.parse_args(argv)

    if not SRC_META.exists():
        _fail("C70 source meta missing")

    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        _fail("C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        _fail(f"C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = core.sha256_file(SRC_META)
    shard_sha_meta = src.get("shard_sha256") or {}
    shard_bytes_meta = src.get("shard_bytes") or {}
    symbols = list(src.get("symbols") or [])
    if len(symbols) < 10:
        _fail(f"need >= 10 symbols, got {len(symbols)}")

    grid_sets: list[set] = []
    for s in symbols:
        sp = SRC_DIR / f"{s}.npz"
        if not sp.exists():
            _fail(f"source shard missing: {sp}")
        actual = core.sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            _fail(f"source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            _fail(f"source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                _fail(f"source shard {s} missing fields: {missing}")
            idx = np.asarray(z["index_ms"], dtype=np.int64)
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            _fail(f"source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            _fail(f"source log_price non-finite for {s}")
        grid_sets.append(set(idx.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        _fail("empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != core.BAR_MS:
            _fail("common grid is not uniformly 5m")
    if len(grid) != int(src.get("n_grid_bars") or -1):
        _fail(f"common grid {len(grid)} != C70 n_grid_bars {src.get('n_grid_bars')}")

    if not DST_DIR.exists():
        _fail(f"C162 panel dir missing: {DST_DIR}")
    if not _verify_panel(symbols):
        _fail("C162 panel verification failed (SHA/size/content)")

    meta = json.loads(DST_META.read_text())
    total = int(meta.get("total_shard_bytes") or 0)
    max_shard = int(meta.get("max_shard_bytes") or 0)
    if max_shard >= PUSH_LIMIT_BYTES:
        _fail(f"max shard {max_shard} >= push limit {PUSH_LIMIT_BYTES}")
    if total >= CACHE_BUDGET_BYTES:
        _fail(f"total cache {total} >= budget {CACHE_BUDGET_BYTES}")

    params = meta.get("c162_params") or {}
    if params.get("measure") != core.FAMILY:
        _fail(f"meta c162_params.measure mismatch: {params.get('measure')}")
    if params.get("placebo_seed") != PLACEBO_SEED:
        _fail(f"meta placebo_seed mismatch: {params.get('placebo_seed')}")
    if params.get("xsd_eps") != XS_EPS:
        _fail(f"meta xsd_eps mismatch: {params.get('xsd_eps')}")
    if params.get("zlb_bars") != ZLB_BARS:
        _fail(f"meta zlb_bars mismatch: {params.get('zlb_bars')}")
    if abs(float(params.get("frac", -1)) - FRAC) > 1e-12:
        _fail(f"meta frac mismatch: {params.get('frac')}")
    if list(params.get("lookbacks") or []) != list(LOOKBACKS):
        _fail("meta lookbacks mismatch")
    if list(params.get("measures") or []) != list(MEASURES):
        _fail("meta measures mismatch")
    if list(params.get("signals_dev") or []) != list(core.REAL_SIGNALS):
        _fail("meta signals_dev mismatch")
    if list(params.get("signals_placebo") or []) != list(core.PLACEBO_SIGNALS):
        _fail("meta signals_placebo mismatch")

    lp_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["log_price"], dtype=np.float64)
        for s in symbols
    ])
    pc_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["perp_close"], dtype=np.float64)
        for s in symbols
    ])
    ref_lp = np.log(pc_full)
    lp_diff = float(np.max(np.abs(lp_full - ref_lp)))
    if lp_diff > 1e-5:
        _fail(f"C162 log_price recompute mismatch ({lp_diff:.3e})")
    lr_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["log_return"], dtype=np.float64)
        for s in symbols
    ])
    ref_lr = np.empty_like(lr_full)
    ref_lr[:, 0] = 0.0
    ref_lr[:, 1:] = np.log(pc_full[:, 1:]) - np.log(pc_full[:, :-1])
    lr_diff = float(np.max(np.abs(lr_full - ref_lr)))
    if lr_diff > 1e-6:
        _fail(f"C162 log_return recompute mismatch ({lr_diff:.3e})")
    for L in LOOKBACKS:
        s_measures = core.compute_c162_ret_dispersion_measures(lr_full, int(L))
        for i, s in enumerate(symbols):
            sp = DST_DIR / f"{s}.npz"
            with np.load(sp) as z:
                feats = {k: np.asarray(z[k], dtype=np.float32) for k in FEATURE_KEYS}
            for m in MEASURES:
                k = f"{m}_L{L}"
                ref_arr = s_measures[m][i]
                arr = feats[k]
                warmup = int(L) - 1
                if not np.isnan(arr[:warmup]).all():
                    _fail(f"{s}:{k} warm-up NaN violation (L={L})")
                finite = np.isfinite(arr)
                if finite.any():
                    first_finite = int(np.argmax(finite))
                    if np.isnan(arr[first_finite:]).any():
                        _fail(f"{s}:{k} interior NaN violation (L={L})")
                    if not np.allclose(arr[finite], ref_arr[finite], rtol=1e-3, atol=1e-3):
                        _fail(f"{s}:{k} measure recompute mismatch (L={L})")
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    _fail(f"{s}:{k} NaN pattern mismatch vs recompute (L={L})")

    prov = json.loads(DST_PROV.read_text())
    if int(prov.get("campaign") or 0) != 162:
        _fail("provenance campaign != 162")
    if core.sha256_file(DST_META) != prov.get("meta_sha256"):
        _fail("provenance meta_sha256 mismatch")
    prov_wo_hash = {k: v for k, v in prov.items() if k != "provenance_sha256"}
    if core.sha256_bytes(json.dumps(prov_wo_hash, indent=2).encode()) != prov.get("provenance_sha256"):
        _fail("provenance provenance_sha256 mismatch")
    if prov.get("real_data_only") is not True or prov.get("fabricated_data") is not False:
        _fail("provenance flags not real_data_only/fabricated_data")

    missing_scripts = [sc for sc in REQUIRED_SCRIPTS if not (ROOT / "scripts" / sc).exists()]
    if missing_scripts:
        _fail(f"required scripts missing: {missing_scripts}")

    for label, path in (("meta", DST_META), ("provenance", DST_PROV)):
        text = path.read_text()
        for marker in FORBIDDEN_MARKERS:
            if marker in text:
                _fail(f"forbidden marker '{marker}' found in {path.name}")

    summary = {
        "campaign": 162,
        "part": "preflight",
        "ready": True,
        "blocked_reasons": [],
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(len(grid)),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "meta_sha256": core.sha256_file(DST_META),
        "provenance_sha256": core.sha256_file(DST_PROV),
        "manifest_sha256": meta.get("manifest_sha256"),
        "source_meta_sha256": src_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "grid_start_utc": meta.get("grid_start_utc"),
        "grid_end_utc": meta.get("grid_end_utc"),
    }
    print(json.dumps(summary, indent=2, default=core.jdefault))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
