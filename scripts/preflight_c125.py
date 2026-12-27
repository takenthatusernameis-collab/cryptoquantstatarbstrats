#!/usr/bin/env python3
"""C125 preflight: fail-closed verification of the real C125 USDT-M price-only
CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE LEVEL RANK AUTOCORRELATION MEAN
REVERSION feature cache before the C125 runner sweeps the pre-registered
2592-config costed OOS grid.

Verifies:
- the 10 per-asset float32 .npz shards exist under
  data/cache/campaign125_price_only_close_only_cross_sectional_close_price_
  level_rank_autocorrelation_mean_reversion_5m/ and every shard
  SHA256 + byte size matches the meta manifest;
- each shard is under the 100 MB GitHub push limit and the total cache is under
  the 400 MB budget;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source_campaign=70,
  source_cache=data/cache/campaign70_tailrisk_5m, 10 symbols, common grid
  315648 bars inside 2023-01..2025-12, uniform 5m grid, and the C125 params
  record the cross-sectional close-price close-price level rank autocorrelation
  mean reversion family (rank_ac1/rank_ac2/rank_ac1_abs/rank_ac1_sq, 24 feature
  keys, 8 DEV signals, placebo seed 20261748, eps 1e-12, ZLB 2016 bars,
  entry_z 1.0, FRAC 1/3);
- explicit REJECTION of stale/legacy lineages: C125 must be the cross-sectional
  close-price level rank autocorrelation mean reversion (p=log(close),
  cross-sectional rank r of p across assets, u=r-5.5, trailing window
  demeaned rank; rank_ac1/rank_ac2/rank_ac1_abs/rank_ac1_sq; rank_z; D=top-bottom
  tercile spread; rank_z trailing z; fade/flip tercile),
  NOT C124 close-price level autocorrelation (within-asset demeaned LEVEL
  autocorrelation ac1/ac2/ac1_abs/ac1_sq), NOT C122 close-log-price LEVEL
  iqr/cv/skew/kurt, NOT C121 close-log-price drift t-statistic, NOT C120
  trailing peak-drawdown, NOT C119 trailing median/MAD level deviation, NOT C118
  rolling range-volatility, NOT C117 rolling range-position, NOT C116
  expanding-median trend deviation, NOT C115 drawdown depth, NOT C114
  trailing-linear-trend deviation, NOT C113 trailing-mean spread, NOT C112
  close-log-price deviation-from-trailing-MEAN level reversion, NOT C111
  return gain-loss asymmetry, NOT C110 variance ratio, NOT C109
  realized-volatility dispersion, NOT C108 overnight/intraday divergence,
  NOT C107 magnitude-conditioned sign reversal, NOT C106 sign-transition share,
  NOT C93-C97 return moments, NOT C98 median/MAD deviation of RETURNS,
  NOT C137 price acceleration, NOT legacy CUSUM drift, NOT legacy market-model
  residual, NOT legacy_c112 Volume Fisher Info, NOT legacy_c118 candlestick
  wick/body OHLC, NOT legacy_c117 return-volume divergence;
- every shard carries index_ms, strictly positive finite perp_close,
  log_price == log(perp_close) (float32 tolerance), finite log_return equal to
  log(close[t]/close[t-1]) with 0 at t=0, and exactly the 24 expected keys
  shaped (n,) with NaN ONLY for t<L-1 and finite for t>=L-1 (no interior/gap
  NaN on the real panel);
- log_return equals a fresh recomputation from perp_close (max abs diff <= 1e-6);
- the 24 measure panels equal a fresh recomputation from log_price via
  core.compute_rank_autocorrelation_measures on the cross-sectional rank of
  log_price (float32 tolerance 2e-5 abs / 1e-6 rel), and the warm-up NaN count
  per key equals L-1;
- provenance json exists, its meta_sha256 matches the meta file, its
  provenance_sha256 matches the written provenance bytes, and it records the
  C125 source campaign/derivation and the cross-sectional close-price level
  rank autocorrelation mean reversion family;
- required scripts present: build_c125_close_price_level_rank_autocorrelation_features.py,
  c125_close_price_level_rank_autocorrelation_core.py,
  run_c125_close_price_level_rank_autocorrelation_xsec_oos.py, selftest_c125.py,
  preflight_c125.py.

Never fetches, imputes, resamples, or fabricates data.  Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import c125_close_price_level_rank_autocorrelation_core as core

ROOT = core.ROOT
DST = ("campaign125_price_only_close_only_cross_sectional_close_price_"
       "level_rank_autocorrelation_mean_reversion_5m")
CACHE_DIR = ROOT / "data" / "cache" / DST
CACHE_META = ROOT / "data" / "cache" / f"{DST}.meta.json"
CACHE_PROV = ROOT / "data" / "cache" / f"{DST}.provenance.json"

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
ENTRY_Z = core.ENTRY_Z
FRAC = core.FRAC
SHARD_BASE = ["index_ms", "perp_close", "log_price", "log_return"]
EXPECTED_KEYS_LIST = SHARD_BASE + list(FEATURE_KEYS)
EXPECTED_KEYS = set(EXPECTED_KEYS_LIST)
FORBIDDEN_MARKERS = (
    # C124 lineage (within-asset demeaned LEVEL autocorrelation) -- C125 uses
    # cross-sectional RANK autocorrelation, must not be a C124 re-skin.
    "level_autocorrelation", "close_price_level_autocorrelation",
    "compute_autocorrelation_measures", "autocorrelation_measures",
    "c124_", "campaign124_", "build_c124_", "c124_close_price_level",
    "oir_z", "level_autocorr",
    # legacy / prior close-only families C93-C123 + C137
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
    "close_within_range", "twap", "drawdown depth dd_residual", "kernel_vol",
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
    "mag_flip_diff", "mag_flip_logratio", "mag_flip_absdiff", "mag_flip_high",
    "uu_share_std_", "dd_share_std_", "ud_share_std_", "du_share_std_",
    "sci_imb_", "sci_abs_imb_", "sci_up_share_", "sci_down_share_",
    "rev_up", "rev_down", "rev_imb", "rev_rate",
    # C111 lineage (return gain-loss asymmetry first-moment measures)
    "legacy_c111", "run_c111_return_gain_loss_asymmetry_xsec_oos",
    "campaign111_return_gain_loss", "gla_diff", "gla_ratio", "gla_share", "gla_bar",
    "gain_loss_asymmetry",
    # C112 lineage (close-log-price deviation-from-trailing-MEAN level reversion)
    "legacy_c112", "run_c112_close_deviation_spread_xsec_oos",
    "campaign112_close_only_cross_sectional_close_log_price",
    "close_deviation_spread", "close_log_price_deviation",
    # legacy C107 Kaufman ER lineage (price efficiency ratio rank shock MR)
    "legacy_c107", "run_c107_price_efficiency", "kaufman", "price_efficiency",
    "er_cc", "er_hl", "er_log", "er_range",
    # legacy C108 OIRD lineage (true open/high/low overnight-intraday divergence)
    "legacy_c108", "run_c108_oird_shock_mr_costed_oos", "run_legacy_c108", "oird",
    "div_cc", "div_hl", "div_tp", "div_abs",
    "campaign108_oird",
    # legacy C109 CUSUM drift rank shock MR lineage (CUSUM / statistic-change)
    "cusum", "cusum_drift", "legacy_c109", "run_c109_cusum",
    "campaign109_cusum", "statistic_change", "drift_shock",
    # legacy C110 market-model residual rank shock MR lineage
    "legacy_c110", "run_c110_market_model_residual_shock_mr_costed_oos",
    "campaign110_market_model", "market_model_residual", "beta_neutral_residual",
    "vol_abs", "vol_sq", "vol_log", "vol_surprise", "surprise_lookback",
    # legacy C111 range-vol deviation / quote-volume SVD entropy lineage
    "legacy_c111_rangevol", "run_c111_rangevol_dev_shock_mr_costed_oos", "run_legacy_c111",
    "rangevol", "range_vol", "garman_klass", "svd_entropy", "quote_volume_svd",
    # legacy_c112 Volume Fisher Info lineage
    "legacy_c112", "volume_fisher", "fisher_information", "w_fi",
    # C113 lineage (close-price trailing-mean spread momentum-decay rank shock MR)
    "legacy_c113", "run_c113_close_price_trailing_mean_spread_momentum_decay_xsec_oos",
    "campaign113_close_price_trailing_mean_spread", "spread_raw", "spread_z",
    "spread_abs", "spread_rel", "spread_momentum_decay", "trailing_mean_spread",
    "close_price_trailing_mean_spread",
    # C114 lineage (close-price trailing-linear-trend deviation rank shock MR)
    "legacy_c114", "run_c114_close_price_trailing_linear_trend_deviation_xsec_oos",
    "campaign114_close_price_trailing_linear_trend", "trend_dev_raw", "trend_dev_z",
    "trend_dev_abs", "trend_dev_rel", "trailing_linear_trend_deviation",
    "close_price_trailing_linear_trend_deviation",
    # C115 lineage (close-price drawdown-depth rank shock MR)
    "legacy_c115", "run_c115_close_price_drawdown_recovery_xsec_oos",
    "campaign115_close_price_drawdown", "dd_depth_raw", "dd_depth_z",
    "dd_depth_abs", "dd_depth_rel", "drawdown_depth", "running_peak",
    "close_price_drawdown_depth",
    # C116 lineage (close-price expanding-median trend deviation rank shock MR)
    "legacy_c116", "run_c116_expanding_median_trend_deviation_xsec_oos",
    "campaign116_price_only_close_only_cross_sectional_close_price_"
    "expanding_median_trend_deviation", "expmed_dev_raw", "expmed_dev_z",
    "expmed_dev_abs", "expmed_dev_rel", "expanding_median_trend_deviation",
    "close_price_expanding_median_trend_deviation",
    # C117 lineage (close-price rolling range-position rank shock MR)
    "legacy_c117", "run_c117_rolling_range_position_xsec_oos",
    "campaign117_price_only_close_only_cross_sectional_close_price_"
    "rolling_range_position", "pos_level", "pos_dev", "pos_hi", "pos_lo",
    "rolling_range_position",
    # C118 lineage (close-price rolling range-volatility rank shock MR)
    "legacy_c118", "run_c118_rolling_range_volatility_xsec_oos",
    "campaign118_price_only_close_only_cross_sectional_close_price_"
    "rolling_range_volatility", "rv_raw", "rv_dev", "rv_log", "rv_z",
    "rolling_range_volatility",
    # C119 lineage (close-price trailing median/MAD deviation rank shock MR)
    "legacy_c119", "run_c119_trailing_median_mad_deviation_xsec_oos",
    "campaign119_price_only_close_only_cross_sectional_close_price_"
    "trailing_median_mad_deviation", "medmad_dev_raw", "medmad_dev_z",
    "medmad_dev_abs", "medmad_dev_rel", "trailing_median_mad_deviation",
    "close_price_trailing_median_mad_deviation",
    # C120 lineage (close-price trailing peak-drawdown)
    "legacy_c120", "run_c120_trailing_peak_drawdown_xsec_oos",
    "campaign120_price_only_close_only_cross_sectional_close_price_"
    "trailing_peak_drawdown", "dd_raw", "dd_z", "dd_volnorm", "dd_rel",
    "trailing_peak_drawdown", "close_price_trailing_peak_drawdown",
    # C121 lineage (close-log-price drift t-statistic rank shock MR)
    "legacy_c121", "run_c121_drift_tstat_xsec_oos",
    "campaign121_price_only_close_only_cross_sectional_close_price_"
    "drift_t_statistic_rank_shock_mean_reversion", "t_raw", "t_z",
    "t_volnorm", "t_rel", "drift_t_statistic",
    "close_price_drift_t_statistic_rank_shock_mean_reversion",
    # C122 lineage (close-log-price LEVEL iqr/cv/skew/kurt)
    "legacy_c122", "run_c122_level_interquartile_range_xsec_oos",
    "campaign122_price_only_close_only_cross_sectional_close_price_"
    "level_interquartile_range_distributional_shape", "iqr_raw", "iqr_cv",
    "iqr_skew", "iqr_kurt", "interquartile_range", "distributional_shape",
    "close_price_level_interquartile_range_distributional_shape",
    # C121-C450 close-only legacy lineages to exclude
    "return_vol_corr", "return_vol_correlation", "c114", "campaign114",
    "trailing_linear_trend_deviation", "compute_trend_dev_measures", "sign_streak", "c126",
    "c141", "volatility_clustering", "c138", "price_efficiency_ratio", "c140",
    "asymmetric_vol", "c150", "volatility_term_structure", "c161",
    # C125 must not be a re-skin of any prior level/trend/range/drawdown/
    # moment/derivative lineage: enforce rejection of those key terms.
    "drawdown", "peak", "acceleration", "second difference",
    "range_position", "range_volatility", "median_mad", "expanding_median",
    "linear_trend", "trailing_mean_spread", "gain_loss", "variance_ratio",
    "realized_vol", "close_to_running_peak", "dd_depth", "trend_dev",
    "medmad_dev", "expmed_dev", "pos_level", "rv_raw", "spread_raw",
    "gla_", "fm_asym", "rv_asym", "tprate", "sign_run", "ccf",
    "cross_quantilogram", "leadlag", "minrv", "magnet", "ctes", "domfreq",
    "semicov", "tailmem", "halfrange", "prrough", "bandx", "madr",
    "xcoex", "turningpt", "extpos",
    "iqr_", "skew", "kurtosis", "distributional",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _params_ok(hp: dict) -> bool:
    blob = json.dumps(hp, default=str).lower()
    return (
        hp.get("measure") == core.FAMILY
        and int(hp.get("zlb_bars") or 0) == ZLB_BARS
        and int(hp.get("placebo_seed") or 0) == PLACEBO_SEED
        and abs(float(hp.get("xsd_eps") or -1) - XS_EPS) < 1e-300
        and float(hp.get("entry_z") or -1) == ENTRY_Z
        and abs(float(hp.get("frac") or -1) - FRAC) < 1e-300
        and int(hp.get("n_side_tercile") or -1) == core.N_SIDE_TERCILE
        and list(hp.get("lookbacks") or []) == list(LOOKBACKS)
        and set(MEASURES).issubset(set(hp.get("measures") or []))
        and list(hp.get("feature_keys") or []) == list(FEATURE_KEYS)
        and list(hp.get("signals_dev") or []) == list(SIGNALS_DEV)
        and list(hp.get("signals_placebo") or []) == list(SIGNALS_PLACEBO)
        and hp.get("placebo") == "runner_per_asset_iid_permute_of_finite_log_price"
        and "trailing" in blob and "rank_autocorrelation" in blob and "level" in blob
        and "cross_sectional" in blob and "rank" in blob
        and "mean_reversion" in blob and "close_only" in blob
        and "rank_ac1" in blob and "rank_ac2" in blob
        and "rank_ac1_abs" in blob and "rank_ac1_sq" in blob and "zlb_bars" in blob
        # C125 must NOT be the C124 within-asset level autocorrelation family:
        and "level_autocorrelation" not in blob
        and "close_price_level_autocorrelation" not in blob
        and "compute_autocorrelation_measures" not in blob
        and "oir_z" not in blob
        and not any(f in blob for f in FORBIDDEN_MARKERS)
    )


def _feat_close(arr: np.ndarray, ref_arr: np.ndarray) -> bool:
    finite = np.isfinite(arr) & np.isfinite(ref_arr)
    if not finite.any():
        return True
    a = arr[finite]; r = ref_arr[finite]
    return bool(np.all(np.abs(a - r) <= np.maximum(2e-5, 1e-6 * np.abs(r))))


def _cross_sectional_ranks(log_price: np.ndarray) -> np.ndarray:
    """1-based cross-sectional rank of log-price level across assets per bar
    (1 = cheapest ... N = richest), mergesort-stable."""
    order = np.argsort(log_price, axis=0, kind="mergesort")
    ranks = np.argsort(order, axis=0).astype(np.float64) + 1.0
    return ranks


def _shard_check(args: tuple) -> dict:
    sym, path, expected_sha, expected_bytes, ref = args
    out = {"symbol": sym, "path": str(path), "ok": False}
    print(f"[C125 preflight] checking {sym} ...", file=sys.stderr, flush=True)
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
                warmup = int(L) - 1
                if arr.shape != (n,):
                    bad_keys.append(f"{k}:shape")
                    continue
                nan_mask = ~np.isfinite(arr)
                finite_mask = ~nan_mask
                observed_nan = int(nan_mask.sum())
                has_interior = False
                if finite_mask.any():
                    first_finite = int(np.argmax(finite_mask))
                    has_interior = bool(nan_mask[first_finite:].any())
                if has_interior:
                    bad_keys.append(f"{k}:interior_nan")
                warmup_report[k] = {
                    "measure": measure, "lookback": L, "warmup": warmup,
                    "expected_nan": warmup, "observed_nan": observed_nan,
                    "nan_fraction": round(observed_nan / n, 9),
                    "finite_fraction": round(float(finite_mask.mean()), 9),
                    "ok": bool(not has_interior and observed_nan <= warmup),
                }
                ref_arr = ref[k]
                if not _feat_close(arr, ref_arr):
                    bad_keys.append(f"{k}:recompute")
                else:
                    finite = np.isfinite(arr) & np.isfinite(ref_arr)
                    if finite.any():
                        max_feat_diff = max(max_feat_diff,
                                            float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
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
                          "blocked_reasons": ["C125 panel meta missing"]}, indent=2))
        return 1
    try:
        meta = json.loads(CACHE_META.read_text())
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ready": False,
                          "blocked_reasons": [f"C125 panel meta unreadable: {exc}"]},
                         indent=2))
        return 1

    shard_sha_meta = meta.get("shard_sha256") or {}
    shard_bytes_meta = meta.get("shard_bytes") or {}

    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())
    checks["manifest"] = {"expected": meta.get("manifest_sha256"), "actual": manifest_sha,
                          "ok": bool(manifest_sha == meta.get("manifest_sha256"))}
    if manifest_sha != meta.get("manifest_sha256"):
        blocked.append("C125 shard manifest sha mismatch")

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
        blocked.append("one or more C125 shards missing / sha or size mismatch / over push limit")

    hp = meta.get("c125_params", {}) or {}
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
        "c125_params": hp,
        "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
        "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
        "under_push_limit": meta.get("under_push_limit"),
        "under_cache_budget": meta.get("under_cache_budget"),
        "manifest_sha256": meta.get("manifest_sha256"),
        "ok": bool(flags_ok),
    }
    if not flags_ok:
        blocked.append("C125 meta flags/interval/source/no-network/no-resample/"
                       "size/fields/params mismatch")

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
        blocked.append(f"C125 n_grid_bars {n_grid} != {N_BARS_EXPECTED}")
    if len(symbols) != N_SYMBOLS:
        blocked.append(f"C125 has {len(symbols)} symbols (< {N_SYMBOLS} required)")
    if not in_window:
        blocked.append("C125 grid not in 2023-01..2025-12 window")

    ref_lr = np.empty((len(symbols), n_grid), dtype=np.float64)
    ref_pc = np.empty((len(symbols), n_grid), dtype=np.float64)
    ref_lp = np.empty((len(symbols), n_grid), dtype=np.float64)
    grid_ref = None
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            idx = np.asarray(z["index_ms"], dtype="int64")
            if grid_ref is None:
                grid_ref = idx
            elif not np.array_equal(idx, grid_ref):
                blocked.append(f"C125 grid mismatch for {s}")
            ref_lr[i] = np.asarray(z["log_return"], dtype=np.float64)
            ref_pc[i] = np.asarray(z["perp_close"], dtype=np.float64)
            ref_lp[i] = np.asarray(z["log_price"], dtype=np.float64)
    ref_lr_fresh = np.empty_like(ref_lr)
    ref_lr_fresh[:, 0] = 0.0
    ref_lr_fresh[:, 1:] = np.log(ref_pc[:, 1:]) - np.log(ref_pc[:, :-1])
    lr_diff = float(np.max(np.abs(ref_lr - ref_lr_fresh)))
    checks["recompute"] = {
        "log_return_max_abs_diff": lr_diff,
        "ok": bool(lr_diff <= 1e-6),
    }
    if not checks["recompute"]["ok"]:
        blocked.append("C125 log_return does not match fresh recomputation from perp_close")

    # fresh close-only close-price level rank-autocorrelation panels from log_price
    ref_ranks = _cross_sectional_ranks(ref_lp)
    ref_features: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        q_measures = core.compute_rank_autocorrelation_measures(ref_ranks, int(L))
        for m in MEASURES:
            s_bar = q_measures[m]
            for i, s in enumerate(symbols):
                ref_features[s][f"{m}_L{L}"] = s_bar[i]

    max_feat_diff = 0.0
    bad_feat_keys = []
    stored_features: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for s in symbols:
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            for k in FEATURE_KEYS:
                stored_features[s][k] = np.asarray(z[k], dtype=np.float64)
    max_feat_diff = 0.0
    bad_feat_keys = []
    for s in symbols:
        for k in FEATURE_KEYS:
            arr = stored_features[s][k]
            ref_arr = ref_features[s][k]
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
        "ok": bool(not bad_feat_keys),
    }
    if not checks["measure_recompute"]["ok"]:
        blocked.append("C125 close-price level rank-autocorrelation measure panels do not match fresh recomputation")

    jobs = [(s, str(CACHE_DIR / f"{s}.npz"), shard_sha_meta.get(s),
             int(shard_bytes_meta.get(s, -1)), ref_features[s]) for s in symbols]
    per_symbol = {}
    for j in jobs:
        r = _shard_check(j)
        per_symbol[r["symbol"]] = r
    all_ok = all(v.get("ok") is True for v in per_symbol.values())
    checks["per_symbol"] = {"n_symbols": len(per_symbol), "ok": bool(all_ok),
                            "detail": per_symbol}
    if not all_ok:
        blocked.append("one or more C125 shards failed grid/integrity/warmup/recompute checks")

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
                "close_price_level_rank_autocorrelation_family_recorded": (
                    "trailing" in prov_text and "rank_autocorrelation" in prov_text
                    and "level" in prov_text
                    and "cross_sectional" in prov_text and "rank" in prov_text
                    and "mean_reversion" in prov_text and "close_only" in prov_text
                    and "rank_ac1" in prov_text and "rank_ac1_abs" in prov_text),
                "ok": bool(meta_sha_ok and prov_sha_ok),
            })
        except Exception as exc:  # noqa: BLE001
            prov_detail["error"] = f"exception: {exc}"
    checks["provenance"] = prov_detail
    if not prov_detail.get("ok"):
        blocked.append("C125 panel provenance json missing / sha mismatch")
    if not prov_detail.get("close_price_level_rank_autocorrelation_family_recorded"):
        blocked.append("C125 provenance does not record the cross-sectional close-price level rank autocorrelation mean reversion family")

    required = [
        "scripts/build_c125_close_price_level_rank_autocorrelation_features.py",
        "scripts/c125_close_price_level_rank_autocorrelation_core.py",
        "scripts/run_c125_close_price_level_rank_autocorrelation_xsec_oos.py",
        "scripts/selftest_c125.py",
        "scripts/preflight_c125.py",
    ]
    script_checks = {rel: (ROOT / rel).exists() for rel in required}
    checks["scripts"] = {"required": required, "ok": all(script_checks.values()),
                         "present": script_checks}
    if not all(script_checks.values()):
        blocked.append("one or more C125 required scripts missing")

    ready = not blocked
    result = {
        "ready": ready,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "campaign": 125,
        "part": "preflight",
        "checks": checks,
        "blocked_reasons": blocked,
    }
    print(json.dumps(result, indent=2, default=core.jdefault))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
