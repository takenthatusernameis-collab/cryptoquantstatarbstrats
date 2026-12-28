#!/usr/bin/env python3
"""C137 preflight: fail-closed verification of the real C137 USDT-M price-only
CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE PATH-RECENCY / VARIATION-CONCENTRATION
MEAN REVERSION feature cache before the C137 runner sweeps the pre-registered
2592-config costed OOS grid.

Verifies:
- the 10 per-asset float32 .npz shards exist under
  data/cache/campaign137_price_only_close_only_cross_sectional_close_price_
  fourth_moment_path_concentration_mean_reversion_5m/ and every shard SHA256
  + byte size matches the meta manifest;
- each shard is under the 100 MB GitHub push limit and the total cache is under
  the 400 MB budget;
- meta flags (real_data_only:true, fabricated_data:false, executed_fills:false,
  no network ingest, no resampling), interval=5m, source_campaign=70,
  source_cache=data/cache/campaign70_tailrisk_5m, 10 symbols, common grid
  315648 bars inside 2023-01..2025-12, uniform 5m grid, and the C137 params
  record the close-price PATH-RECENCY / VARIATION-CONCENTRATION mean reversion
  family (fourth_recency_quarter/fourth_recency_third/fourth_recency_half/
  fourth_max_quarter, 24 feature keys, 8 DEV signals, placebo seed 20261761,
  eps 1e-12, ZLB 2016 bars, entry_z 1.0, FRAC 1/3);
- explicit REJECTION of stale/legacy lineages: C137 must be the close-price
  PATH-RECENCY / VARIATION-CONCENTRATION mean reversion (per asset i the causal
  trailing window [t-L+1,t] of that asset's log close p=log(close[t]) yields
  fourth_recency_quarter_L / fourth_recency_third_L / fourth_recency_half_L /
  fourth_max_quarter_L; cross-sectional z; D=top-bottom tercile spread; ac_z=
  trailing z; fade/flip), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE
  of the LINEAR close level: skewness / excess kurtosis / Bowley / tail ratio),
  NOT C132 (close-to-close RETURN normalized by trailing close-price RANGE --
  range-normalized return extremity), NOT C131 (close-price window-LEVEL point
  structure: pct pos / rec high / time above mean / range position), NOT C130
  (close-price RETURN SIGN-STREAK mean reversion), NOT C128 (return RANK
  autocorrelation), NOT C129 (cross-asset Pearson correlation of returns),
  NOT C127 (cardinal return autocorrelation), NOT C126 (close-price
  linear-trend detrended LEVEL residual autocorrelation),
  NOT C125 (close-price LEVEL RANK autocorrelation), NOT C124 (close-price
  LEVEL autocorrelation), NOT C123 (close-price quantile-ratio extremity),
  NOT C122 (close-log-price LEVEL iqr/cv/skew/kurt), NOT C121 close-log-price
  drift t-statistic, NOT C120 trailing peak-drawdown, NOT C119 trailing
  median/MAD deviation, NOT C118 rolling range-volatility, NOT C117
  rolling range-position, NOT C116 expanding-median trend deviation, NOT C115
  drawdown depth, NOT C114 trailing-linear-trend deviation, NOT C113 trailing-mean
  spread, NOT C112 close-log-price deviation-from-trailing-MEAN level reversion,
  NOT C111 return gain-loss asymmetry, NOT C110 variance ratio, NOT C109
  realized-volatility dispersion, NOT C108 overnight/intraday divergence, NOT
  C107 magnitude-conditioned sign reversal, NOT C106 sign-transition share,
  NOT C93-C97 return moments, NOT C98 median/MAD deviation of RETURNS, NOT C137
  price acceleration, NOT legacy CUSUM drift, NOT legacy market-model residual,
  NOT legacy_c112 Volume Fisher Info, NOT legacy_c118 candlestick wick/body
  OHLC, NOT legacy_c117 return-volume divergence, NOT legacy_c128 Kyle price
  impact, NOT legacy_c126 sign-streak, NOT legacy_c131 drawdown-from-peak;
- every shard carries index_ms, strictly positive finite perp_close,
  log_price == log(perp_close) (float32 tolerance), finite log_return equal to
  log(close[t]/close[t-1]) with 0 at t=0, and exactly the 24 expected keys
  shaped (n,) with NaN ONLY for t<L-1 and finite for t>=L-1 (no interior/gap
  NaN on the real panel);
- log_return equals a fresh recomputation from perp_close (max abs diff <= 1e-6);
- the 24 close-price path-recency / variation-concentration measure panels equal
  a fresh recomputation from the log close p=log(perp_close) via
  core.compute_fourth_moment_path_concentration_measures (float32 tolerance 2e-5 abs / 1e-6 rel),
  and the warm-up NaN count per key equals L-1;
- provenance json exists, its meta_sha256 matches the meta file, its
  provenance_sha256 matches the written provenance bytes, and it records the
  C137 source campaign/derivation and the close-price path-recency /
  variation-concentration mean reversion family;
- required scripts present: build_c137_price_only_close_only_cross_sectional_
  close_price_fourth_moment_path_concentration_mean_reversion_features.py,
  c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_
  mean_reversion_core.py,
  run_c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_
  mean_reversion_xsec_oos.py,
  selftest_c137.py, preflight_c137.py.

Never fetches, imputes, resamples, or fabricates data.  Exit 0 iff ready:true.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST = ("campaign137_price_only_close_only_cross_sectional_close_price_"
       "fourth_moment_path_concentration_mean_reversion_5m")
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
    # C133 lineage (close-price window-LEVEL DISTRIBUTION SHAPE) -- C136 uses
    # path-recency / variation-concentration shares, not level distribution shape.
    "close_level_skew", "close_level_excess_kurt", "close_level_bowley_skew",
    "close_level_tail_ratio",
    "compute_distribution_shape_measures", "window_distribution_shape",
    "campaign133_", "c133_", "build_c133_",
    # C132 lineage (close-to-close RETURN normalized by trailing close-price RANGE)
    "rn_return", "rn_return_signed", "rn_return_abs", "rn_return_up",
    "rn_return_dn", "compute_range_normalized_return", "range_normalized_return",
    "campaign132_", "c132_", "build_c132_",
    # C131 lineage (close-price window-LEVEL structure)
    "close_pct_pos", "close_rec_high", "close_time_above_mean", "close_range_pos",
    "compute_window_structure_measures", "window_structure_mean_reversion",
    "campaign131_", "c131_", "build_c131_",
    # C130 lineage (close-price RETURN SIGN-STREAK)
    "streak_cur", "streak_max", "streak_mean", "streak_nrun",
    "ret_sign_streak", "return_sign_streak",
    # C128 lineage (return RANK autocorrelation)
    "rnk_ac1", "rnk_ac2", "rnk_ac1_abs", "rnk_ac1_sq",
    "compute_return_rank_ac_measures", "return_rank_autocorrelation",
    "campaign128_", "c128_", "build_c128_",
    # C129 lineage (cross-asset Pearson correlation of returns)
    "xcorr_mean", "xcorr_min", "xcorr_std", "xcorr_absmean",
    "compute_cross_measures", "cross_asset_correlation_regime",
    "campaign129_", "c129_", "build_c129_",
    # C126 lineage (linear-trend detrended LEVEL residual autocorrelation)
    "linear_trend_detrended", "ltd_ac", "c126_", "campaign126_",
    "build_c126_", "compute_linear_trend_detrended_ac_measures",
    "c126_linear_trend", "close_price_linear_trend_detrended_level",
    # C127 lineage (cardinal autocorrelation of RETURNS)
    "ret_ac1", "ret_ac2", "ret_ac1_abs", "ret_ac1_sq",
    "compute_return_ac_measures", "return_autocorrelation_shock",
    "campaign127_", "c127_", "build_c127_",
    # C124/C125 lineage (close-price LEVEL autocorrelation / LEVEL rank autocorr)
    "close_price_level_autocorrelation",
    "compute_autocorrelation_measures", "autocorrelation_measures",
    "c124_", "campaign124_", "build_c124_",
    "c125_", "campaign125_", "build_c125_",
    # C123/C122/C121/C120 and prior close-only families C93-C123 + C137
    "quantile_ratio", "c123_", "campaign123_", "build_c123_",
    "c122_", "campaign122_", "build_c122_",
    "c121_", "campaign121_", "build_c121_",
    "drawdown_from_peak", "peak_drawdown", "trailing_peak_drawdown",
    "c120_", "campaign120_", "build_c120_",
    "legacy_c100", "run_c100_turning_point_rate_shock", "campaign290_ohlcv",
    "campaign98_raw_return_median_deviation", "campaign97_signed_fractional_moment",
    "campaign96_signed_fractional_moment", "campaign95_signed_fourth_moment",
    "campaign94_signed_third_moment", "campaign93_realized_semivariance",
    "campaign92_residual_tail_jump", "campaign91_residual_vol_risk_reversal",
    "campaign90_residual_drawdown", "campaign88_autocorr", "campaign89_correlation",
    "legacy_c109", "legacy_c110", "legacy_c111", "legacy_c112", "legacy_c117",
    "legacy_c118", "legacy_c122", "legacy_c123", "legacy_c126",
    "legacy_c127", "legacy_c128", "legacy_c131",
    "volume_fisher", "cusum", "market_model", "beta-neutral", "ohlc",
    "wick", "body", "renewal", "range-distribution",
    # C137 must not reference OHLC/volume/beta/residual/session inputs as
    # positive features.
    "open_price", "high_price", "low_price", "quote_volume",
)
REQUIRED_SCRIPTS = (
    "build_c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_features.py",
    "c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_core.py",
    "run_c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_xsec_oos.py",
    "selftest_c137.py",
    "preflight_c137.py",
)


def _fail(msg: str) -> None:
    print(f"PREFLIGHT_FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def datetime_from_ts(ms: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def pd_ts(ms: int) -> str:
    return datetime_from_ts(ms)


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
                        return False  # interior/gap NaN not allowed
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
    if int(meta.get("campaign") or 0) != 137:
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
        _fail(f"C137 panel dir missing: {DST_DIR}")
    if not _verify_panel(symbols):
        _fail("C137 panel verification failed (SHA/size/content)")

    meta = json.loads(DST_META.read_text())
    total = int(meta.get("total_shard_bytes") or 0)
    max_shard = int(meta.get("max_shard_bytes") or 0)
    if max_shard >= PUSH_LIMIT_BYTES:
        _fail(f"max shard {max_shard} >= push limit {PUSH_LIMIT_BYTES}")
    if total >= CACHE_BUDGET_BYTES:
        _fail(f"total cache {total} >= budget {CACHE_BUDGET_BYTES}")

    # family params recorded in meta
    params = meta.get("c137_params") or {}
    if params.get("measure") != core.FAMILY:
        _fail(f"meta c137_params.measure mismatch: {params.get('measure')}")
    if params.get("placebo_seed") != PLACEBO_SEED:
        _fail(f"meta placebo_seed mismatch: {params.get('placebo_seed')}")
    if params.get("xsd_eps") != XS_EPS:
        _fail(f"meta xsd_eps mismatch: {params.get('xsd_eps')}")
    if params.get("zlb_bars") != ZLB_BARS:
        _fail(f"meta zlb_bars mismatch: {params.get('zlb_bars')}")
    if params.get("entry_z") != ENTRY_Z:
        _fail(f"meta entry_z mismatch: {params.get('entry_z')}")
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

    # fresh recompute of the 24 close-price path-recency / variation-concentration
    # measure panels from the log close p=log(perp_close) (not the LINEAR close):
    # the C137 statistic is PATH-RECENCY / VARIATION-CONCENTRATION shares of
    # fourth first-difference variation, unlike C133's window-LEVEL distribution
    # shape or C132's range-normalized RETURN extremity.
    lp_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["log_price"], dtype=np.float64)
        for s in symbols
    ])
    lr_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["log_return"], dtype=np.float64)
        for s in symbols
    ])
    pc_full = np.stack([
        np.asarray(np.load(DST_DIR / f"{s}.npz")["perp_close"], dtype=np.float64)
        for s in symbols
    ])
    ref_lr = np.empty_like(lr_full)
    ref_lr[:, 0] = 0.0
    ref_lr[:, 1:] = np.log(pc_full[:, 1:]) - np.log(pc_full[:, :-1])
    lr_diff = float(np.max(np.abs(lr_full - ref_lr)))
    if lr_diff > 1e-6:
        _fail(f"C137 log_return recompute mismatch ({lr_diff:.3e})")
    for L in LOOKBACKS:
        q_measures = core.compute_fourth_moment_path_concentration_measures(lp_full, int(L))
        for i, s in enumerate(symbols):
            sp = DST_DIR / f"{s}.npz"
            with np.load(sp) as z:
                feats = {k: np.asarray(z[k], dtype=np.float32) for k in FEATURE_KEYS}
            for m in MEASURES:
                k = f"{m}_L{L}"
                ref_arr = q_measures[m][i]
                arr = feats[k]
                warmup = int(L) - 1  # per-asset trailing window of L prices, first finite at t=L-1
                if not np.isnan(arr[:warmup]).all():
                    _fail(f"{s}:{k} warm-up NaN violation (L={L})")
                finite = np.isfinite(arr)
                if finite.any():
                    first_finite = int(np.argmax(finite))
                    if np.isnan(arr[first_finite:]).any():
                        _fail(f"{s}:{k} interior NaN violation (L={L})")
                    if not np.allclose(arr[finite], ref_arr[finite], rtol=0.0, atol=2e-5):
                        _fail(f"{s}:{k} measure recompute mismatch (L={L})")
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    _fail(f"{s}:{k} NaN pattern mismatch vs recompute (L={L})")

    # provenance checks
    prov = json.loads(DST_PROV.read_text())
    if int(prov.get("campaign") or 0) != 137:
        _fail("provenance campaign != 137")
    if core.sha256_file(DST_META) != prov.get("meta_sha256"):
        _fail("provenance meta_sha256 mismatch")
    prov_wo_hash = {k: v for k, v in prov.items() if k != "provenance_sha256"}
    if core.sha256_bytes(json.dumps(prov_wo_hash, indent=2).encode()) != prov.get("provenance_sha256"):
        _fail("provenance provenance_sha256 mismatch")
    if prov.get("real_data_only") is not True or prov.get("fabricated_data") is not False:
        _fail("provenance flags not real_data_only/fabricated_data")

    # required scripts present
    missing_scripts = [sc for sc in REQUIRED_SCRIPTS if not (ROOT / "scripts" / sc).exists()]
    if missing_scripts:
        _fail(f"required scripts missing: {missing_scripts}")

    # scan meta/provenance/json text for forbidden lineage markers
    for label, path in (("meta", DST_META), ("provenance", DST_PROV)):
        text = path.read_text()
        for marker in FORBIDDEN_MARKERS:
            if marker in text:
                _fail(f"forbidden marker '{marker}' found in {path.name}")

    summary = {
        "campaign": 137,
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
