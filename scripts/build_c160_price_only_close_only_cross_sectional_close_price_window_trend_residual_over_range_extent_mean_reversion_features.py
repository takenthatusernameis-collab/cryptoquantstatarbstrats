#!/usr/bin/env python3
"""
Build the derived C160 feature cache: per-asset float32 .npz shards holding the
24 causal close-only close-price WINDOW TREND-RESIDUAL EXCURSION-OVER-RANGE trailing-panel
arrays (4 measures x 6 outer lookbacks) derived ONLY from the real C70
data/cache/campaign70_tailrisk_5m/ perp_close/log_price.
Price-only, volume-free, no network, no fabrication, no resampling.

C160 mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing
window of prices [t-L+1,t]; L prices and t>=L-1). Four scale-free
close-only close-price WINDOW TREND-RESIDUAL EXCURSION-OVER-RANGE measures (all
scale-free shares of the window; these measure HOW FAR residuals sit outside
fixed bands around the fitted trend line, measured in units of the window's
residual standard deviation, not the magnitude of any excursion):

  close_trend_residual_max_abs_over_range_L   = mean_j 1[|r_j| > 0.5*sd_j], in [0,1]
  close_trend_residual_mean_abs_over_range_L   = mean_j 1[|r_j| > 1.0*sd_j], in [0,1]
  close_trend_residual_max_above_over_range_L = mean_j 1[|r_j| > 2.0*sd_j], in [0,1]
  close_trend_residual_max_below_over_range_L = longest run of |r_j| > 1.0*sd_j / L, in [0,1]

where r_j are OLS trend residuals of p_j = a + b*x_j over x_j=j-(t-L+1) in
0..L-1 and sd_j is the population std (ddof=0) of the residuals in the window.
Degenerate constant window (sd_j==0, all residuals zero) -> 0.0 for all four;
NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => larger residual excursion from the fitted trend / longer
outside-band runs => recent overextension relative to trend => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral). The uniform ac_z
fade/flip rule supplies the symmetric bias; higher measure => more extreme =>
fade.

GENUINELY DISTINCT from C158 (trend residual SIGN residency: above/below
fractions, longest one-sided sign run, signed squared-residual energy share),
C157 (window price-extreme bands within one window std of Wmax/Wmin and the
longest near-extreme run), C150 (single OLS trend fit slope/tstat/r2/resid_std
over whole window), C126 (linear-trend detrended LEVEL residual AUTOCORRELATION
— C160 uses residual band occupancy/streaks, not autocorrelation), C156/C146
(drawdown/drawup extent/duration from running peak/trough), C144 (window
extreme-timing), C145 (signed third-moment path concentration d*|d|^2 share),
C143 (three-epoch drift term structure), C142 (return sign-magnitude asymmetry),
C141 (two-epoch trend-shift: drift/activity), C140 (within-window volatility
clustering), C139 (directional choppiness), C138 (path efficiency),
C134/C135/C136/C137 (path-concentration shares of |d|^k), C133 (window-LEVEL
distribution shape of the level), C132 (range-normalized return), C131
(window-LEVEL point structure), C122 (log-price level moments), C130 (return
sign-streak), C128 (return rank autocorrelation), C129 (cross-asset correlation
of returns), C127 (cardinal return autocorrelation), C125/C124 (level
rank/level autocorrelation), C123 (quantile-ratio extremity), C121 (drift
t-statistic), C120 (trailing peak-drawdown), and all prior/legacy lineages
INCLUDING legacy_c152 (spot OHLCV order-flow imbalance shock MR, different
panel/frequency/statistic). No OHLC/open/high/low/volume/funding input;
price-only close-only from perp_close.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import c160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_core as core

ROOT = core.ROOT
SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = (ROOT / "data" / "cache" /
           "campaign160_price_only_close_only_cross_sectional_close_price_"
           "window_trend_residual_over_range_extent_mean_reversion_5m")
DST_META = (ROOT / "data" / "cache" /
            "campaign160_price_only_close_only_cross_sectional_close_price_"
            "window_trend_residual_over_range_extent_mean_reversion_5m.meta.json")
DST_PROV = (ROOT / "data" / "cache" /
            "campaign160_price_only_close_only_cross_sectional_close_price_"
            "window_trend_residual_over_range_extent_mean_reversion_5m.provenance.json")

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 400_000_000
BAR_MS = core.BAR_MS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

MEASURES = core.MEASURES
LOOKBACKS = core.LOOKBACKS
FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)  # 24
PLACEBO_SEED = core.PLACEBO_SEED
XS_EPS = core.XS_EPS


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            expected = {"index_ms", "perp_close", "log_price", "log_return",
                        *FEATURE_KEYS}
            if set(z.files) != expected:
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
    if int(meta.get("campaign") or 0) != 160:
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


def build_panel(force: bool = False) -> dict:
    if not SRC_META.exists():
        raise SystemExit(f"FATAL: C70 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = core.sha256_file(SRC_META)
    shard_sha_meta = src.get("shard_sha256") or {}
    shard_bytes_meta = src.get("shard_bytes") or {}
    symbols = list(src.get("symbols") or [])
    if len(symbols) < 10:
        raise SystemExit(f"FATAL: need >= 10 symbols, got {len(symbols)}")

    per_asset: dict[str, dict] = {}
    grid_sets: list[set] = []
    for s in symbols:
        sp = SRC_DIR / f"{s}.npz"
        if not sp.exists():
            raise SystemExit(f"FATAL: source shard missing: {sp}")
        actual = core.sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            raise SystemExit(f"FATAL: source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx = np.asarray(z["index_ms"], dtype=np.int64)
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: source log_price non-finite for {s}")
        per_asset[s] = {"index_ms": idx, "perp_close": pc, "log_price": lp}
        grid_sets.append(set(idx.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        raise SystemExit("FATAL: empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != BAR_MS:
            raise SystemExit("FATAL: common grid is not uniformly 5m")
    if len(grid) != int(src.get("n_grid_bars") or -1):
        raise SystemExit(f"FATAL: common grid {len(grid)} != C70 n_grid_bars "
                         f"{src.get('n_grid_bars')}")

    if DST_DIR.exists() and not force and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C160 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 160,
            "part": "panel_build",
            "symbols": symbols,
            "n_symbols": len(symbols),
            "n_grid_bars": int(len(grid)),
            "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
            "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
            "meta_sha256": core.sha256_file(DST_META),
            "provenance_sha256": core.sha256_file(DST_PROV),
            "manifest_sha256": meta.get("manifest_sha256"),
            "source_meta_sha256": src_sha,
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }

    closes = np.empty((len(symbols), len(grid)), dtype=np.float64)
    log_prices = np.empty((len(symbols), len(grid)), dtype=np.float64)
    index_ms_grid = grid
    pos = {int(g): k for k, g in enumerate(grid.tolist())}
    for i, s in enumerate(symbols):
        d = per_asset[s]
        if not np.array_equal(d["index_ms"], grid):
            j = np.array([pos[int(g)] for g in d["index_ms"]], dtype=np.int64)
            closes[i] = d["perp_close"][j]
            log_prices[i] = d["log_price"][j]
        else:
            closes[i] = d["perp_close"]
            log_prices[i] = d["log_price"]

    lr = np.empty_like(closes)
    lr[:, 0] = 0.0
    lr[:, 1:] = np.log(closes[:, 1:]) - np.log(closes[:, :-1])
    lp_matrix = log_prices.copy()
    if not np.isfinite(lr).all():
        raise SystemExit("FATAL: C160 aligned log_return non-finite")
    lr32 = lr.astype(np.float32)

    feat_store: dict[str, dict[str, np.ndarray]] = {s: {} for s in symbols}
    for L in LOOKBACKS:
        t_measures = core.compute_c160_trend_residual_over_range_measures(lp_matrix, int(L))
        for m in MEASURES:
            s_bar = t_measures[m]
            warmup = int(L) - 1
            s_bar[:, :int(warmup)] = np.nan
            for i, sym in enumerate(symbols):
                feat_store[sym][f"{m}_L{L}"] = s_bar[i].astype(np.float32)
        print(f"[C160] computed {len(MEASURES)} close-price window trend-residual/excursion-over-range "
              f"measure panels x L={L}", flush=True)

    DST_DIR.mkdir(parents=True, exist_ok=True)

    shard_sha256: dict[str, str] = {}
    shard_bytes: dict[str, int] = {}
    per_symbol_prov: dict[str, dict] = {}
    total = 0
    max_shard = 0
    for i, s in enumerate(symbols):
        d = per_asset[s]
        idx = d["index_ms"]
        pc = d["perp_close"]
        lp = d["log_price"]
        if not np.array_equal(idx, grid):
            j = np.array([pos[int(g)] for g in idx], dtype=np.int64)
            idx = idx[j]
            pc = pc[j]
            lp = lp[j]
        lr_s = np.empty_like(pc)
        lr_s[0] = 0.0
        lr_s[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        lr_out = lr32[i]
        if not np.array_equal(lr_out, lr_s.astype(np.float32)):
            raise SystemExit(f"FATAL: C160 aligned log_return mismatch for {s}")
        out = {
            "index_ms": idx.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
            "log_return": lr_out,
            **feat_store[s],
        }
        dst = DST_DIR / f"{s}.npz"
        np.savez_compressed(dst, **out)
        b = dst.read_bytes()
        shard_sha256[s] = core.sha256_bytes(b)
        shard_bytes[s] = int(len(b))
        total += int(len(b))
        max_shard = max(max_shard, int(len(b)))
        per_symbol_prov[s] = {
            "n_bars": int(len(idx)),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": shard_sha256[s],
            "shard_bytes": int(len(b)),
            "source": "campaign70_tailrisk_5m (perp_close/log_price)",
            "source_sha256": shard_sha_meta.get(s),
            "source_bytes": int(shard_bytes_meta.get(s, -1)),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_price_nan": int(np.isnan(lp).sum()),
            "log_return_nan": int(np.isnan(lr_s).sum()),
            "feature_nan_total": int(sum(np.isnan(feat_store[s][k]).sum()
                                         for k in FEATURE_KEYS)),
            "warmup_policy": "each {measure}_L{L} is NaN for t<L-1 and finite "
                             "(0.0 on a degenerate constant window) for t>=L-1; "
                             "no interior/gap NaN on the gap-free panel; measures "
                             "are close-price trailing window trend-residual "
                             "excursion-over-range arrays (close_trend_residual_"
                             "max_abs_over_range_L / "
                             "close_trend_residual_mean_abs_over_range_L / "
                             "close_trend_residual_max_above_over_range_L / "
                             "close_trend_residual_max_below_over_range_L) "
                             "of the causal trailing L-price window around the "
                             "fitted OLS trend line",
        }
        print(f"[C160] built {s}: {len(b)} bytes, {len(idx)} bars", flush=True)

    if max_shard >= PUSH_LIMIT_BYTES or total >= CACHE_BUDGET_BYTES:
        raise SystemExit(f"FATAL: C160 cache budget exceeded (max {max_shard} / "
                         f"total {total} bytes)")

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 160,
        "part": "panel_build",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "source_interval": "usdt_m_5m_klines_taker_delta_ms",
        "source_campaign": 70,
        "source_cache": str(SRC_DIR.relative_to(ROOT)),
        "source_meta": str(SRC_META.relative_to(ROOT)),
        "source_meta_sha256": src_sha,
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_universe": len(symbols),
        "n_grid_bars": int(len(grid)),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c70_perp_5m_bars",
        "fields": ["index_ms", "perp_close", "log_price", "log_return", *FEATURE_KEYS],
        "storage": "per_asset_compressed_float32_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "c160_params": {
            "measure": core.FAMILY,
            "universe": "per-asset causal price-only close-only close-price "
                        "WINDOW TREND-RESIDUAL EXCURSION-OVER-RANGE mean reversion: "
                        "p_i[t]=log(close_i[t]); for each asset i and bar "
                        "t>=L-1 the causal trailing window of prices "
                        "p_i[t-L+1..t] is used; an OLS line p_j=a+b*x_j "
                        "(x_j=j-(t-L+1)) is fitted over the window; with "
                        "residuals r_j and window residual population std sd_j "
                        "four measures of residual excursion from the fitted trend relative to the window range "
                        "around the fitted line: close_trend_residual_"
                        "max_abs_over_range_L (= max_j |r_j| / (range_L + eps)), "
                        "close_trend_residual_mean_abs_over_range_L "
                        "(= mean_j |r_j| / (range_L + eps)), "
                        "close_trend_residual_max_above_over_range_L "
                        "(= max_j max(r_j,0) / (range_L + eps)), "
                        "close_trend_residual_max_below_over_range_L "
                        "(= max_j max(-r_j,0) / (range_L + eps)); degenerate "
                        "constant window -> 0.0 for all four; NaN for t<L-1, "
                        "finite for t>=L-1; per-bar cross-sectional z of each "
                        "measure across the 10 assets; D=mean(top tercile "
                        "measure)-mean(bottom tercile measure), FRAC=1/3; "
                        "ac_z=causal trailing z of D over ZLB=2016 bars; "
                        "fade short-top/long-bottom when ac_z>=ENTRY_Z=1.0, "
                        "flip when ac_z<=-ENTRY_Z, else flat; per-asset "
                        "score=gate_strength*sign*z_i with "
                        "gate_strength=max(|ac_z|-ENTRY_Z,0), sign=-1 on "
                        "+gate/+1 on -gate; no beta, no residual, no volume, "
                        "no session boundary",
            "close_definition": "close_i[t]=perp_close_i[t] LINEAR real price-only, volume-free",
            "log_price_definition": "p_i[t]=log_price_i[t]=log(perp_close_i[t]); real, price-only, volume-free",
            "log_return_definition": "log_return_i[t]=log(perp_close_i[t]/perp_close_i[t-1]) with 0 at t=0; real, price-only, volume-free",
            "beta": "none (raw close levels, no market hedge, no residual)",
            "lookbacks": list(LOOKBACKS),
            "measures": list(MEASURES),
            "feature_keys": list(FEATURE_KEYS),
            "placebo_seed": PLACEBO_SEED,
            "xsd_eps": XS_EPS,
            "placebo": "runner_per_asset_iid_permute_of_finite_log_close",
            "standardization": "runner per-bar cross-sectional z of each "
                               "close-price window trend-residual excursion-over-range "
                               "measure across the 10 assets, then D=top-bottom "
                               "tercile spread, then causal trailing z over "
                               "ZLB_BARS=2016 (168h at 5m); eight DEV signals "
                               "(4 measures x dev/placebo); gate ac_z vs "
                               "ENTRY_Z=1.0; fade/flip positions "
                               "gate_strength*sign*z_i with "
                               "gate_strength=max(|ac_z|-ENTRY_Z,0); "
                               "dollar-neutral; costs on turnover "
                               "(taker=fee+slip; maker_blend=0.5*fee+slip)",
            "zlb_bars": core.ZLB_BARS,
            "entry_z": core.ENTRY_Z,
            "frac": core.FRAC,
            "n_side_tercile": core.N_SIDE_TERCILE,
            "signals_dev": list(core.REAL_SIGNALS),
            "signals_placebo": list(core.PLACEBO_SIGNALS),
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; log_return=log(close[t]/close[t-1]) with 0 at "
            "t=0; 24 causal close-only close-price WINDOW TREND-RESIDUAL EXCURSION-OVER-RANGE "
            "arrays (4 measures x 6 lookbacks) float32, NaN only for t<L-1.  "
            "For each asset i and bar t>=L-1 the causal trailing window [t-L+1,t] of "
            "log prices p=log(close) is fitted by an OLS line p_j=a+b*x_j with "
            "x_j=j-(t-L+1) in 0..L-1; let r_j be the residuals and sd_j the "
            "population std (ddof=0) of the residuals in the window; four measures: "
            "close_trend_residual_max_abs_over_range_L (mean_j "
            "1[|r_j| > 0.5*sd_j]), close_trend_residual_mean_abs_over_range_L "
            "(= mean_j |r_j| / (range_L + eps)), "
            "close_trend_residual_max_above_over_range_L (mean_j "
            "1[|r_j| > 2.0*sd_j]), close_trend_residual_max_below_over_range_L "
            "(= max_j max(-r_j,0) / (range_L + eps)); degenerate constant window "
            "-> 0.0 for all four; NaN for t<L-1, finite for t>=L-1; no "
            "interior/gap NaN.  Runner applies a per-bar cross-sectional z "
            "across the 10 assets, D=mean(top FRAC tercile)-mean(bottom FRAC "
            "tercile) with FRAC=1/3, a causal trailing z over ZLB_BARS=2016 "
            "(168h at 5m), then real + iid-permuted-placebo signals "
            "(seed 20261782, per-asset offsets of finite log close), eight DEV "
            "signals, and the 2592-config costed OOS grid.  Single-leg "
            "dollar-neutral perp PnL with costs on turnover.  Gates: cost "
            "slices {0,5,10,20,40}bps, exposure, OOS net beats B&H on WF "
            "12/3/3 test windows; fail-closed.  PRE-REGISTERED NaN policy: "
            "measures NaN only for t<L-1; runner z NaN where baseline degenerate; "
            "NaN-score bars weight 0."
        ),
        "funding_source": "not_applicable_price_only",
        "network_ingest": False,
        "resample": False,
        "real_data_only": True,
        "fabricated_data": False,
        "fetch_real_data_only": True,
        "fetch_fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    DST_META.write_text(json.dumps(meta, indent=2) + "\n")

    prov = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 160,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C70 USDT-M 5m perp_close/log_price derivation)",
        "note": "C160 features are a read-only derivation of real C70 panel "
                "perp_close/log_price (log_price=log(perp_close); "
                "log_return=log(close[t]/close[t-1]), 0 at t=0). Computes 24 causal "
                "close-only close-price WINDOW TREND-RESIDUAL EXCURSION-OVER-RANGE arrays per "
                "asset (4 measures x 6 lookbacks) using only perp_close "
                "(price-only, volume-free), no network, no fabrication, no "
                "resampling. For each asset i and bar t>=L-1 let an OLS line "
                "p_j=a+b*x_j be fitted over the causal trailing L-price window "
                "[t-L+1,t]; with residuals r_j and sd_j the population std "
                "(ddof=0) of the residuals, four measures of residual excursion "
                "from the fitted trend relative to the window range around the fitted line: "
                "close_trend_residual_max_abs_over_range_L (mean_j "
                "1[|r_j| > 0.5*sd_j]), close_trend_residual_mean_abs_over_range_L "
                "(= mean_j |r_j| / (range_L + eps)), "
                "close_trend_residual_max_above_over_range_L "
                "(= max_j max(r_j,0) / (range_L + eps)), close_trend_residual_"
                "max_below_over_range_L (longest run of "
                "|r_j| > 1.0*sd_j / L); degenerate constant window -> 0.0 for "
                "all four; NaN for t<L-1. "
                "Family: price_only_close_only_cross_sectional_close_price_"
                "window_trend_residual_over_range_extent_mean_reversion "
                "(cross-sectional z, D=top-bottom tercile spread, ac_z=trailing z, "
                "fade/flip); no CUSUM/statistic-change statistic, no session "
                "boundary, no beta, no residual, no volume.",
        "interval": "5m",
        "bar_ms": BAR_MS,
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "n_months": 36,
        "symbols": symbols,
        "per_symbol": per_symbol_prov,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
        "manifest_sha256": manifest_sha,
    }
    prov["meta_sha256"] = core.sha256_file(DST_META)
    prov["provenance_sha256"] = core.sha256_bytes(json.dumps(prov, indent=2).encode())
    DST_PROV.write_text(json.dumps(prov, indent=2) + "\n")

    return {
        "built": True,
        "campaign": 160,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(len(grid)),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": core.sha256_file(DST_META),
        "provenance_sha256": core.sha256_file(DST_PROV),
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel even if verified")
    args = ap.parse_args(argv)
    panel = build_panel(force=args.force)
    print(json.dumps(panel, indent=2, default=core.jdefault))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
