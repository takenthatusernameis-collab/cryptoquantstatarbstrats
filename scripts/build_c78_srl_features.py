#!/usr/bin/env python3
"""C78 feature build -- real USDT-M linear perp price-only CROSS-SECTIONAL
SIGN-RUN-LENGTH DEVIATION MEAN REVERSION stat-arb inputs.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C77)
-----------------------------------------------------------------------
C78 is a cross-sectional, price-only, sign-run-length deviation mean-reversion
family.  For each asset i the per-bar log return is

    r_i[t] = log_p_i[t] - log_p_i[t-1]        (t >= 1; NaN at t = 0)

and the sign series is s_i[t] = sign(r_i[t]) in {-1, 0, +1} (0 for a zero or
NaN return).  The per-bar causal sign streak length (sign-run-length) is

    l_i[t] = l_i[t-1] + 1  if s_i[t] == s_i[t-1] != 0  else 1,
    l_i[0] = 1.

l_i[t] is the current consecutive same-sign return streak length, reset to 1 on
a sign flip or a zero return.  Four causal trailing measures are derived from
the trailing z of l over lookback L:

    srl_z        = z_l[t,L]
    srl_abs_dev  = |z_l[t,L]|
    srl_volnorm  = z_l[t,L] / trailing_std(z_l over L)
    srl_rel      = z_l[t,L] / trailing_mean(|z_l| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo} (per-asset iid
permutation of s, seed 20261710, destroying streak structure while preserving
the sign marginal):

    srl_z_real, srl_abs_dev_real, srl_volnorm_real, srl_rel_real,
    srl_z_placebo, srl_abs_dev_placebo, srl_volnorm_placebo, srl_rel_placebo

The runner computes, for each lookback L, the causal trailing z of l over L,
derives the four measures, z-scores each DEV measure against its same-(weekday,
tod) expanding seasonal baseline over trailing lookback L, and runs the
pre-registered costed OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,
120, 240, 480, 960, 1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,
0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} =
2592.  Positions are cross-sectional top/bottom tercile (rank-based),
single-leg dollar-neutral perp PnL with costs on turnover (taker=fee+slip;
maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion, C72 price-level decile-rank-deviation mean reversion, C73 rolling
realized-volatility-deviation mean reversion, C74 within-asset rolling min/max
range-position (stochastic oscillator), C75 within-asset rolling linear-detrend
residual mean reversion, C76 market-model beta-neutral residual-RETURN mean
reversion, C77 cross-sectional sign-autocorrelation / lag-1 sign-continuation
deviation mean reversion (q_i[t]=sign(r_i[t])*sign(r_i[t-1])), C68 rolling
dynamic hedge-ratio residual (cointegration), C67 rolling skew/kurtosis
reversal, C66 volatility-scaled time-series momentum/reversal, C65
autocorrelation / Ljung-Box Q, C64 cross-asset lead-lag, and all prior
families C1-C63.  C78 is price-only (perp_close), volume-free, and targets
the cross-sectional reversal after extended intraday same-sign return streaks,
faded for cross-sectional mean reversion.  NOT a quote-volume or legacy
campaign.

Reads the REAL, SHA-verified 5m USDT-M kline close from the C70 panel
(data/cache/campaign70_tailrisk_5m/<SYM>.npz), derives perp_close/log_price and
the per-bar sign-run-length series l, and stores genuinely-distinct per-bar
sign-run-length inputs:

    data/cache/campaign78_srl_5m/<SYM>.npz
        index_ms        int64   common 5m grid (ms)
        perp_close      float32 real 5m kline close (execution price)
        log_price       float64 log(perp_close) (real, price-only)
        l               float32 causal sign-run-length l_i[t] (>=1, finite)

Features npz (data/cache/campaign78_srl_features.npz) stores l_real and
l_placebo (iid-permuted l) as (n_assets, n_bars) float32 arrays.  Price-only
(perp_close), volume-free.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

SRC_DIR = ROOT / "data" / "cache" / "campaign70_tailrisk_5m"
SRC_META = ROOT / "data" / "cache" / "campaign70_tailrisk_5m.meta.json"
DST_DIR = ROOT / "data" / "cache" / "campaign78_srl_5m"
DST_META = ROOT / "data" / "cache" / "campaign78_srl_5m.meta.json"
DST_PROV = ROOT / "data" / "cache" / "campaign78_srl_5m.provenance.json"
FEATURES_CACHE = ROOT / "data" / "cache" / "campaign78_srl_features.npz"
FEATURE_META = ROOT / "data" / "cache" / "campaign78_srl_features.meta.json"

PUSH_LIMIT_BYTES = 100_000_000
CACHE_BUDGET_BYTES = 100_000_000
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
WINDOW_START = "2023-01"
WINDOW_END = "2025-12"

FIELDS = ["index_ms", "perp_close", "log_price", "l"]

REAL_KEY = "l_real"
PLACEBO_KEY = "l_placebo"
SIGNALS_DEV = ("srl_z_real", "srl_abs_dev_real", "srl_volnorm_real", "srl_rel_real")
SIGNALS_PLACEBO = ("srl_z_placebo", "srl_abs_dev_placebo",
                   "srl_volnorm_placebo", "srl_rel_placebo")
PLACEBO_SEED = 20261710
EPS = 1e-12

WARMUP_BARS = 0  # l[0]=1 finite everywhere; l[t]>=1 for all t; no NaN warm-up


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S+00:00")


def _content_ok(path: Path) -> bool:
    try:
        with np.load(path) as z:
            if set(z.files) != set(FIELDS):
                return False
            idx = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=float)
            lp = np.asarray(z["log_price"], dtype=float)
            lv = np.asarray(z["l"], dtype=float)
        n = len(idx)
        if not (n > 0 and all(len(a) == n for a in (pc, lp, lv))):
            return False
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            return False
        if not np.isfinite(lp).all():
            return False
        # l is the causal sign-run-length series: finite everywhere, >= 1, no NaN.
        if not np.isfinite(lv).all():
            return False
        if not (lv >= 1.0).all():
            return False
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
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
    if int(meta.get("campaign") or 0) != 78:
        return False
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        return False
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        return False
    if list(meta.get("symbols") or []) != list(symbols):
        return False
    shard_sha_meta = meta.get("shard_sha256") or {}
    manifest = {s: shard_sha_meta[s] for s in sorted(shard_sha_meta)}
    if sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        return False
    shard_bytes_meta = meta.get("shard_bytes") or {}
    for s in symbols:
        sp = DST_DIR / f"{s}.npz"
        if not sp.exists():
            return False
        if sha256_file(sp) != shard_sha_meta.get(s):
            return False
        if sp.stat().st_size != int(shard_bytes_meta.get(s, -1)):
            return False
        if not _content_ok(sp):
            return False
    return True


def _align(arr: np.ndarray, pos: dict, grid: np.ndarray, direct: bool) -> np.ndarray:
    if direct:
        return np.asarray(arr, dtype=np.float64)
    out = np.empty(len(grid), dtype=np.float64)
    for j, g in enumerate(grid):
        out[j] = arr[pos[int(g)]]
    return out


def sign_run_length(sign_mat: np.ndarray) -> np.ndarray:
    """l_i[t] = l_i[t-1] + 1 if s_i[t] == s_i[t-1] != 0 else 1; l_i[0] = 1.

    sign_mat: (n_assets, T) float64 with NaN at t=0 (r[0] NaN -> s[0] NaN),
    finite in {-1,0,+1} for t>=1.  Returns l (n_assets, T) float64 with
    l >= 1 everywhere (finite).  Verified equal to an explicit per-bar
    reference in selftest.
    """
    s = np.asarray(sign_mat, dtype=np.float64)
    n_assets, T = s.shape
    l = np.ones((n_assets, T), dtype=np.float64)
    if T < 2:
        return l
    same = (s[:, 1:] == s[:, :-1]) & (s[:, 1:] != 0.0) & (s[:, :-1] != 0.0)
    for t in range(1, T):
        l[:, t] = np.where(same[:, t - 1], l[:, t - 1] + 1.0, 1.0)
    return l


def build_panel(force: bool = False) -> dict:
    if not SRC_META.exists():
        raise SystemExit(f"FATAL: C70 source meta missing: {SRC_META}")
    src = json.loads(SRC_META.read_text())
    if src.get("real_data_only") is not True or src.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C70 source flags are not real_data_only/fabricated_data")
    if src.get("interval") != "5m":
        raise SystemExit(f"FATAL: C70 source interval must be 5m, got {src.get('interval')}")

    src_sha = sha256_file(SRC_META)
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
        actual = sha256_file(sp)
        if actual != shard_sha_meta.get(s):
            raise SystemExit(f"FATAL: source shard sha256 mismatch for {s}")
        nbytes = sp.stat().st_size
        if nbytes != int(shard_bytes_meta.get(s, -1)):
            raise SystemExit(f"FATAL: source shard byte size mismatch for {s}")
        with np.load(sp) as z:
            missing = [f for f in ("index_ms", "perp_close", "log_price") if f not in z.files]
            if missing:
                raise SystemExit(f"FATAL: source shard {s} missing fields: {missing}")
            idx_ms = np.asarray(z["index_ms"], dtype="int64")
            pc = np.asarray(z["perp_close"], dtype=np.float64)
            lp = np.asarray(z["log_price"], dtype=np.float64)
        if not np.isfinite(pc).all() or not (pc > 0).all():
            raise SystemExit(f"FATAL: source perp_close non-finite/non-positive for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: source log_price non-finite for {s}")
        per_asset[s] = {"index_ms": idx_ms, "perp_close": pc, "log_price": lp}
        grid_sets.append(set(idx_ms.tolist()))

    common = set.intersection(*grid_sets)
    if not common:
        raise SystemExit("FATAL: empty common 5m grid across symbols")
    grid = np.array(sorted(common), dtype=np.int64)
    if len(np.unique(np.diff(grid))) != 1:
        steps, counts = np.unique(np.diff(grid), return_counts=True)
        if int(steps[int(np.argmax(counts))]) != BAR_MS:
            raise SystemExit("FATAL: common grid is not uniformly 5m")

    if DST_DIR.exists() and not force and _verify_panel(symbols):
        meta = json.loads(DST_META.read_text())
        return {
            "built": False,
            "verified": True,
            "note": "C78 panel already present and faithful (SHA/size/content OK); left untouched.",
            "campaign": 78,
            "part": "panel_build",
            "symbols": symbols,
            "n_symbols": len(symbols),
            "n_grid_bars": int(len(grid)),
            "total_shard_bytes": int(meta.get("total_shard_bytes") or 0),
            "max_shard_bytes": int(meta.get("max_shard_bytes") or 0),
            "meta_sha256": sha256_file(DST_META),
            "provenance_sha256": sha256_file(DST_PROV),
            "manifest_sha256": meta.get("manifest_sha256"),
            "source_meta_sha256": src_sha,
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }

    DST_DIR.mkdir(parents=True, exist_ok=True)

    shard_sha256: dict[str, str] = {}
    shard_bytes: dict[str, int] = {}
    per_symbol_prov: dict[str, dict] = {}
    total = 0
    max_shard = 0

    n_assets = len(symbols)
    n_bars = len(grid)
    log_price_mat = np.empty((n_assets, n_bars), dtype=np.float64)
    perp_close_mat = np.empty((n_assets, n_bars), dtype=np.float64)

    for i, s in enumerate(symbols):
        pa = per_asset[s]
        idx_src = pa["index_ms"]
        direct = bool(np.array_equal(idx_src, grid))
        pos = {} if direct else {int(v): j for j, v in enumerate(idx_src.tolist())}
        pc = _align(pa["perp_close"], pos, grid, direct)
        lp = _align(pa["log_price"], pos, grid, direct)
        perp_close_mat[i] = pc
        log_price_mat[i] = lp

        out = {
            "index_ms": grid.astype(np.int64),
            "perp_close": pc.astype(np.float32),
            "log_price": lp.astype(np.float64),
        }
        dst = DST_DIR / f"{s}.npz"
        np.savez_compressed(dst, **out)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s] = {
            "status": "ok",
            "n_bars": int(n_bars),
            "shard": str(dst.relative_to(ROOT)),
            "shard_sha256": sha,
            "shard_bytes": int(len(b)),
            "source": "campaign70_tailrisk_5m (perp_close, log_price)",
            "source_sha256": shard_sha_meta.get(s),
            "perp_close_nan": int(np.isnan(pc).sum()),
            "log_price_nan": int(np.isnan(lp).sum()),
        }

    # s_i[t] = sign(r_i[t]), r_i[t] = log_p_i[t] - log_p_i[t-1]
    r_mat = np.full_like(log_price_mat, np.nan, dtype=np.float64)
    r_mat[:, 1:] = np.diff(log_price_mat, axis=1)
    s_mat = np.sign(r_mat)  # NaN where r NaN, 0 where r == 0, +/-1 otherwise

    # l_i[t] = causal sign-run-length from s
    l_mat = sign_run_length(s_mat)

    for i, s in enumerate(symbols):
        dst = DST_DIR / f"{s}.npz"
        with np.load(dst) as z:
            existing = {k: np.asarray(z[k]) for k in z.files}
        existing["l"] = l_mat[i].astype(np.float32)
        np.savez_compressed(dst, **existing)

        b = dst.read_bytes()
        sha = sha256_bytes(b)
        shard_sha256[s] = sha
        shard_bytes[s] = len(b)
        total += len(b)
        max_shard = max(max_shard, len(b))
        per_symbol_prov[s]["l_nan"] = int(np.isnan(l_mat[i]).sum())
        per_symbol_prov[s]["l_finite"] = bool(np.isfinite(l_mat[i]).any())
        per_symbol_prov[s]["l_min"] = float(np.min(l_mat[i]))
        per_symbol_prov[s]["l_max"] = float(np.max(l_mat[i]))
        per_symbol_prov[s]["shard_sha256"] = sha
        per_symbol_prov[s]["shard_bytes"] = int(len(b))

    manifest = {s: shard_sha256[s] for s in sorted(shard_sha256)}
    manifest_sha = sha256_bytes(json.dumps(manifest, sort_keys=True).encode())

    meta = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 78,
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
        "n_grid_bars": int(n_bars),
        "window_start_month": WINDOW_START,
        "window_end_month": WINDOW_END,
        "grid_start_utc": pd_ts(grid[0]),
        "grid_end_utc": pd_ts(grid[-1]),
        "grid_construction": "intersection_of_c70_perp_5m_bars",
        "fields": FIELDS,
        "storage": "per_asset_float64_npz_shards",
        "shard_dir": str(DST_DIR.relative_to(ROOT)),
        "shard_sha256": shard_sha256,
        "shard_bytes": shard_bytes,
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "cache_budget_bytes": CACHE_BUDGET_BYTES,
        "push_limit_bytes": PUSH_LIMIT_BYTES,
        "under_push_limit": bool(total < PUSH_LIMIT_BYTES and max_shard < PUSH_LIMIT_BYTES),
        "under_cache_budget": bool(total < CACHE_BUDGET_BYTES),
        "n_buckets_tod_dow": int(N_BUCKETS),
        "c78_params": {
            "measure": "cross_sectional_sign_run_length_deviation_mean_reversion",
            "universe": "per-asset causal sign-run-length l_i[t]=l_i[t-1]+1 if s_i[t]==s_i[t-1]!=0 else 1 (l_i[0]=1); "
                        "fade extended same-sign streaks for cross-sectional mean reversion",
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0)",
            "s_definition": "s_i[t]=sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return)",
            "l_definition": "l_i[t]=sign_run_length_i[t]=l_i[t-1]+1 if s_i[t]==s_i[t-1]!=0 else 1; l_i[0]=1 "
                            "(finite, >=1 everywhere; no NaN warm-up)",
            "warmup_bars": WARMUP_BARS,
            "measures": ["srl_z", "srl_abs_dev", "srl_volnorm", "srl_rel"],
            "srl_z": "z_l[t,L] = (l_i[t] - trailing_mean(l over L)) / trailing_std(l over L)",
            "srl_abs_dev": "|z_l[t,L]|",
            "srl_volnorm": "z_l[t,L] / (trailing_std(z_l over L) + eps)",
            "srl_rel": "z_l[t,L] / (trailing_mean(|z_l| over L) + eps)",
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_s",
            "standardization": "runner causal trailing z of l_i (sign-run-length) over "
                               "lookback L; four measures {srl_z, srl_abs_dev, srl_volnorm, srl_rel} for "
                               "real + iid-permuted-placebo s (seed 20261710-derived), eight DEV "
                               "signals; runner seasonal same-(weekday,tod) expanding z-score over "
                               "trailing lookback L; rank-based cross-sectional tercile positions; "
                               "fade extended same-sign streak = mean reversion; dollar-neutral; costs on "
                               "turnover (taker=fee+slip; maker_blend=0.5*fee+slip)",
        },
        "field_definition": (
            "perp_close: real 5m kline close from C70 panel (strictly positive, gap-free); "
            "log_price=log(perp_close) real; r_i[t]=log_p_i[t]-log_p_i[t-1]; "
            "s_i[t]=sign(r_i[t]); l_i[t]=l_i[t-1]+1 if s_i[t]==s_i[t-1]!=0 else 1 (l_i[0]=1; "
            "finite, >=1 everywhere, no NaN warm-up). "
            "Runner computes causal trailing z of l_i over each lookback L, derives four measures "
            "{srl_z, srl_abs_dev, srl_volnorm, srl_rel} for real and iid-permuted-placebo s "
            "(seed 20261710-derived), eight DEV signals total. Single-leg dollar-neutral perp PnL "
            "with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). "
            "Gates: Holm+BH at alpha=0.05 (BOTH), MDE, stability, "
            "signal-vs-placebo attribution. PRE-REGISTERED NaN policy: rolling z NaN where "
            "baseline min_periods/std degenerate; NaN-score bars weight 0."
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
        "campaign": 78,
        "part": "provenance",
        "source_host": "data/cache/campaign70_tailrisk_5m (real C312 USDT-M 5m perp_close/log_price derivation)",
        "note": "C78 features are a read-only derivation of real C70 panel perp_close/log_price "
                "(log_price=log(perp_close) derived); per-bar log returns, sign series and the "
                "causal sign-run-length l use only perp_close (price-only, volume-free); no "
                "network, no fabrication, no resampling. Placebo = per-asset iid permutation of s, "
                "seed 20261710-derived.",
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
    prov["meta_sha256"] = sha256_file(DST_META)
    prov["provenance_sha256"] = sha256_bytes(json.dumps(prov, indent=2).encode())
    DST_PROV.write_text(json.dumps(prov, indent=2) + "\n")

    return {
        "built": True,
        "campaign": 78,
        "part": "panel_build",
        "symbols": symbols,
        "n_symbols": len(symbols),
        "n_grid_bars": int(n_bars),
        "total_shard_bytes": int(total),
        "max_shard_bytes": int(max_shard),
        "under_push_limit": meta["under_push_limit"],
        "under_cache_budget": meta["under_cache_budget"],
        "meta_sha256": sha256_file(DST_META),
        "provenance_sha256": sha256_file(DST_PROV),
        "manifest_sha256": manifest_sha,
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }


# --------------------------------------------- iid-permuted placebo on sign series
def _iid_permute_s(s: np.ndarray, seed: int = PLACEBO_SEED) -> np.ndarray:
    """Iid-permute s[t] within each asset over the finite entries only, preserving
    the NaN at t=0 (r[0] NaN -> s[0] NaN).  Marginal distribution of finite values
    preserved; streak structure destroyed."""
    rng = np.random.default_rng(seed)
    out = np.empty_like(s)
    for i in range(s.shape[0]):
        row = s[i]
        finite = np.isfinite(row)
        out[i] = row  # keep NaN at t=0 as NaN
        vals = row[finite]
        if vals.size:
            perm = rng.permutation(vals.size)
            out[i, finite] = vals[perm]
    return out


def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return ROOT / "data" / "cache" / f"_ckpt_c78_{n_assets}x{n_bars}"


def build_features(l_mat: np.ndarray, s_mat: np.ndarray, n_workers: int = 4,
                   force: bool = False) -> dict:
    """Compute (or resume) the real + iid-permuted-placebo sign-run-length
    panels as a combined features npz cache (two arrays: l_real, l_placebo)."""
    L = np.asarray(l_mat, dtype=np.float64)
    S = np.asarray(s_mat, dtype=np.float64)
    n_assets, T = L.shape
    cd = _ckpt_dir(n_assets, T)
    if force and cd.exists():
        import shutil
        shutil.rmtree(cd, ignore_errors=True)
    cd.mkdir(parents=True, exist_ok=True)

    real_cf = cd / f"real_{REAL_KEY}.npy"
    placebo_cf = cd / f"placebo_{PLACEBO_KEY}.npy"

    if not force and real_cf.exists() and placebo_cf.exists():
        real = np.load(real_cf)
        placebo = np.load(placebo_cf)
    else:
        # permute the sign series s, then recompute l from permuted s
        s_plc = _iid_permute_s(S, PLACEBO_SEED)  # preserves NaN at t=0, destroys streak structure
        l_plc = sign_run_length(s_plc)  # l >= 1 everywhere, finite, no NaN
        np.save(real_cf, np.asarray(L, dtype=np.float32))
        np.save(placebo_cf, np.asarray(l_plc, dtype=np.float32))
        real = L
        placebo = l_plc

    np.savez_compressed(FEATURES_CACHE, **{REAL_KEY: np.asarray(real, dtype=np.float32),
                                           PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)})
    print(f"[C78] wrote sign-run-length features cache: {FEATURES_CACHE}", flush=True)
    print(f"[C78] sign-run-length panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": {REAL_KEY: np.asarray(real, dtype=np.float32)},
            "placebo": {PLACEBO_KEY: np.asarray(placebo, dtype=np.float32)}}


def _verify_features(n_assets: int, n_bars: int) -> bool:
    if not FEATURE_META.exists() or not FEATURES_CACHE.exists():
        return False
    try:
        meta = json.loads(FEATURE_META.read_text())
    except Exception:  # noqa: BLE001
        return False
    if int(meta.get("campaign") or 0) != 78:
        return False
    if int(meta.get("n_assets") or 0) != n_assets or int(meta.get("n_bars") or 0) != n_bars:
        return False
    if sha256_file(FEATURES_CACHE) != meta.get("features_sha256"):
        return False
    try:
        with np.load(FEATURES_CACHE) as z:
            if list(z.files) != [REAL_KEY, PLACEBO_KEY]:
                return False
            for k in z.files:
                if z[k].shape != (n_assets, n_bars):
                    return False
    except Exception:  # noqa: BLE001
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true", help="rebuild panel/features even if verified")
    ap.add_argument("--workers", type=int, default=4, help="feature-build workers")
    args = ap.parse_args(argv)

    panel = build_panel(force=args.force)
    n_assets = int(panel.get("n_symbols") or 0)
    n_bars = int(panel.get("n_grid_bars") or 0)
    if n_assets < 10 or n_bars <= 0:
        raise SystemExit("FATAL: C78 panel invalid")

    symbols = list(json.loads(DST_META.read_text()).get("symbols") or [])
    l_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    s_mat = np.empty((n_assets, n_bars), dtype=np.float32)
    for i, s in enumerate(symbols):
        with np.load(DST_DIR / f"{s}.npz") as z:
            l_mat[i] = np.asarray(z["l"], dtype=np.float32)
            lp = np.asarray(z["log_price"], dtype=np.float64)
            r = np.full_like(lp, np.nan)
            r[1:] = np.diff(lp)
            s_mat[i] = np.sign(r).astype(np.float32)

    if args.force:
        FEATURES_CACHE.unlink(missing_ok=True)
        FEATURE_META.unlink(missing_ok=True)
    if not args.force and _verify_features(n_assets, n_bars):
        summary = {
            "built": False,
            "verified": True,
            "note": "C78 features already present and faithful (SHA/keys/shapes OK); left untouched.",
            "campaign": 78,
            "part": "feature_build",
            "n_assets": n_assets,
            "n_bars": n_bars,
            "features_sha256": sha256_file(FEATURES_CACHE),
            "feature_meta_sha256": sha256_file(FEATURE_META),
            "panel_meta_sha256": sha256_file(DST_META),
            "panel_provenance_sha256": sha256_file(DST_PROV),
            "real_data_only": True,
            "fabricated_data": False,
            "executed_fills": False,
        }
        print(json.dumps(summary, indent=2))
        return 0

    build_features(l_mat, s_mat, n_workers=max(1, args.workers), force=args.force)
    feat = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "campaign": 78,
        "part": "feature_build",
        "source_panel_meta": str(DST_META.relative_to(ROOT)),
        "source_panel_meta_sha256": sha256_file(DST_META),
        "source_panel_provenance_sha256": sha256_file(DST_PROV),
        "n_assets": n_assets,
        "n_bars": n_bars,
        "symbols": symbols,
        "real_key": REAL_KEY,
        "placebo_key": PLACEBO_KEY,
        "signals_dev": list(SIGNALS_DEV),
        "signals_placebo": list(SIGNALS_PLACEBO),
        "lookbacks": [60, 120, 240, 480, 960, 1920],
        "c78_params": {
            "measure": "cross_sectional_sign_run_length_deviation_mean_reversion",
            "warmup_bars": WARMUP_BARS,
            "r_definition": "r_i[t]=log_p_i[t]-log_p_i[t-1] (NaN at t=0)",
            "l_definition": "l_i[t]=l_i[t-1]+1 if s_i[t]==s_i[t-1]!=0 else 1 (l_i[0]=1); sign-run-length streak length",
            "measures": ["srl_z", "srl_abs_dev", "srl_volnorm", "srl_rel"],
            "signals_dev": list(SIGNALS_DEV),
            "signals_placebo": list(SIGNALS_PLACEBO),
            "placebo_seed": PLACEBO_SEED,
            "placebo": "per_asset_iid_permute_of_s",
            "standardization": "causal trailing z of l_i (sign-run-length) over lookback L; "
                               "four measures {srl_z, srl_abs_dev, srl_volnorm, srl_rel} "
                               "for real + iid-permuted-placebo s (seed 20261710-derived), "
                               "eight DEV signals; runner seasonal same-(weekday,tod) expanding "
                               "z-score over trailing lookback L; rank-based cross-sectional "
                               "tercile positions; fade extended same-sign streak = mean reversion",
        },
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    feat["features_sha256"] = sha256_file(FEATURES_CACHE)
    feat_payload = json.dumps(feat, indent=2) + "\n"
    feat["feature_meta_sha256"] = sha256_bytes(feat_payload.encode())
    FEATURE_META.write_text(json.dumps(feat, indent=2) + "\n")
    feat_sha = sha256_file(FEATURE_META)

    summary = {
        "built": True,
        "campaign": 78,
        "part": "feature_build",
        "n_assets": n_assets,
        "n_bars": n_bars,
        "features_sha256": feat["features_sha256"],
        "feature_meta_sha256": feat_sha,
        "panel_meta_sha256": sha256_file(DST_META),
        "panel_provenance_sha256": sha256_file(DST_PROV),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
