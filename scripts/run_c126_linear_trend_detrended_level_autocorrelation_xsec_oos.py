#!/usr/bin/env python3
"""
C126 runner -- full literal 2592-config costed out-of-sample sweep for
PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE LINEAR-TREND DETRENDED LEVEL
AUTOCORRELATION MEAN REVERSION on the real 10x315648 5m USDT-M perp panel.

Grid: 4 measures (ltd_ac1/ltd_ac2/ltd_ac1_abs/ltd_ac1_sq) x {dev, placebo}
x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592.
WF 12/3/3 by calendar month; cost slices {0,5,10,20,40}bps; FRAC=1/3;
ZLB=2016; ENTRY_Z=1.0; eps 1e-12; single-leg dollar-neutral perp PnL;
costs on turnover; positions shifted t->t+1; rebalanced every H bars.
Placebo = per-asset iid permutation of finite log_price p (seed 20261749,
per-asset offsets): the OLS linear-trend detrended level autocorrelation
measures are recomputed from the permuted price path, preserving the price
marginal while destroying serial/level/trend structure.
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else
COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

NOT C124 close-price level autocorrelation (C126 uses the residual PATH's
autocorrelation of an OLS linear-trend fit, not within-asset demeaned LEVEL
autocorrelation); NOT C125 cross-sectional RANK autocorrelation (C126 uses
within-asset CARDINAL detrended levels); NOT C114 trailing-linear-trend
residual LEVEL (C126 uses the residual PATH's autocorrelation); NOT C122
close-log-price LEVEL iqr/cv/skew/kurt; NOT C121 close-log-price drift
t-statistic; NOT C120 trailing peak-drawdown; NOT C119 trailing median/MAD
level deviation; NOT C118 rolling range-volatility; NOT C117 rolling range-
position; NOT C116 expanding-median trend deviation; NOT C115 drawdown depth;
NOT C113 trailing-mean spread; NOT C112 close-log-price deviation-from-
trailing-MEAN level reversion; NOT C111 return gain-loss asymmetry; NOT C110
variance ratio; NOT C109 realized-volatility dispersion; NOT C108
overnight/intraday divergence; NOT C107 magnitude-conditioned sign reversal;
NOT C106 sign-transition share; NOT C93-C97 return moments; NOT C98
median/MAD deviation of RETURNS; NOT C137 price acceleration; NOT legacy
CUSUM drift; NOT legacy market-model/beta-neutral residual; NOT
legacy_c112 Volume Fisher Info; NOT legacy_c118 candlestick wick/body OHLC;
NOT legacy_c117 return-volume divergence; NOT any C121-C450 close-only legacy
lineage INCLUDING legacy_c126 sign-streak. Price-only close-only from
perp_close (no OHLC).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c126_linear_trend_detrended_level_autocorrelation_core as core  # noqa: E402

reports = ROOT / "reports"
cache_dir = ROOT / "data" / "cache"
DST = ("campaign126_price_only_close_only_cross_sectional_close_price_"
       "linear_trend_detrended_level_autocorrelation_mean_reversion_5m")
CACHE_DIR = cache_dir / DST
CACHE_META = cache_dir / f"{DST}.meta.json"
CACHE_PROV = cache_dir / f"{DST}.provenance.json"
METRICS_CACHE = cache_dir / f"{DST.rsplit('_5m', 1)[0]}_metrics.npz"

MEASURES = core.MEASURES
SIGNALS = core.SIGNALS
REAL_SIGNALS = core.REAL_SIGNALS
PLACEBO_SIGNALS = core.PLACEBO_SIGNALS
SIGNAL_MEASURE = core.SIGNAL_MEASURE
LOOKBACKS = core.LOOKBACKS
REBALANCES = core.REBALANCES
FEES = core.FEES
SLIPS = core.SLIPS
COST_VARIANTS = core.COST_VARIANTS
FRAC = core.FRAC
ALPHA = core.ALPHA
ZLB_BARS = core.ZLB_BARS
PLACEBO_SEED = core.PLACEBO_SEED
TRAIN_M, TEST_M, ROLL_M = core.TRAIN_M, core.TEST_M, core.ROLL_M
STABILITY_MIN_SHARPE_CORR = core.STABILITY_MIN_SHARPE_CORR
DOMINANT_SHARE_MIN = core.DOMINANT_SHARE_MIN
COST_SLICES_BPS = core.COST_SLICES_BPS
N_TRIALS = core.N_TRIALS
N_BARS_EXPECTED = 315648
BAR_MS = core.BAR_MS
ENTRY_Z = core.ENTRY_Z
FAMILY = core.FAMILY
XS_EPS = core.XS_EPS


# ---------------------------------------------------------------- utilities
def _safe_nanmean(vals) -> float:
    arr = np.asarray(vals, dtype=float)
    if arr.size == 0 or not np.isfinite(arr).any():
        return 0.0
    return float(np.nanmean(arr))


def _feat_close(arr: np.ndarray, ref_arr: np.ndarray) -> bool:
    finite = np.isfinite(arr) & np.isfinite(ref_arr)
    if not finite.any():
        return True
    a = arr[finite]; r = ref_arr[finite]
    return bool(np.all(np.abs(a - r) <= np.maximum(2e-5, 1e-6 * np.abs(r))))


# ---------------------------------------------------------------- data/score
_FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)
_SHARD_BASE = ("index_ms", "perp_close", "log_price", "log_return")


def _load_one_asset(sym: str):
    path = CACHE_DIR / f"{sym}.npz"
    if not path.exists():
        raise SystemExit(f"FATAL: C126 shard missing: {path}")
    with np.load(path) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
        lr = np.asarray(z["log_return"], dtype=np.float64)
        feats = {k: np.asarray(z[k], dtype=np.float32) for k in _FEATURE_KEYS}
    return idx, pc, lp, lr, feats


def load_panel():
    """Load and verify the real C126 panel: recompute log_return from
    perp_close and the 24 close-only close-price linear-trend detrended level
    autocorrelation measure panels from log_price, then return the score
    inputs."""
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C126 panel meta missing: {CACHE_META}")
    meta = json.loads(CACHE_META.read_text())
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C126 panel is not real-data-only")
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        raise SystemExit("FATAL: C126 panel source/interval mismatch")
    if meta.get("source_cache") != "data/cache/campaign70_tailrisk_5m":
        raise SystemExit("FATAL: C126 panel source cache mismatch")
    symbols = list(meta.get("symbols") or [])
    n_bars = int(meta.get("n_grid_bars") or 0)
    if n_bars != N_BARS_EXPECTED or len(symbols) != 10:
        raise SystemExit(f"FATAL: C126 panel shape unexpected: {len(symbols)}x{n_bars}")
    manifest = {s: meta["shard_sha256"][s] for s in sorted(meta["shard_sha256"])}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        raise SystemExit("FATAL: C126 shard manifest sha mismatch")
    expected_keys = set(_SHARD_BASE) | set(_FEATURE_KEYS)
    log_return = np.empty((len(symbols), n_bars), dtype=np.float64)
    log_price = np.empty((len(symbols), n_bars), dtype=np.float64)
    feats = {k: np.empty((len(symbols), n_bars), dtype=np.float32) for k in _FEATURE_KEYS}
    grid_ref = None
    for i, s in enumerate(symbols):
        idx, pc, lp, lr, f = _load_one_asset(s)
        if grid_ref is None:
            grid_ref = idx
        elif not np.array_equal(idx, grid_ref):
            raise SystemExit(f"FATAL: C126 grid mismatch for {s}")
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            raise SystemExit(f"FATAL: C126 perp_close invalid for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: C126 log_price non-finite for {s}")
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            raise SystemExit(f"FATAL: C126 log_price mismatch for {s}")
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C126 log_return non-finite for {s}")
        ref_lr = np.empty_like(lr)
        ref_lr[0] = 0.0
        ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
            raise SystemExit(f"FATAL: C126 log_return mismatch for {s}")
        if set(f) != set(_FEATURE_KEYS):
            raise SystemExit(f"FATAL: C126 shard {s} feature key mismatch")
        for k in _FEATURE_KEYS:
            L = int(k.rsplit("_L", 1)[1])
            warmup = int(L) - 1
            if not np.isnan(f[k][:warmup]).all():
                raise SystemExit(f"FATAL: C126 {s}:{k} warm-up NaN violation")
            finite = np.isfinite(f[k])
            if finite.any():
                first_finite = int(np.argmax(finite))
                if np.isnan(f[k][first_finite:]).any():
                    raise SystemExit(f"FATAL: C126 {s}:{k} interior NaN violation")
        log_return[i] = lr
        log_price[i] = lp
        for k in _FEATURE_KEYS:
            feats[k][i] = f[k]
    pc_mat = np.empty_like(log_return)
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            pc_mat[i] = np.asarray(z["perp_close"], dtype=np.float64)
    ref_lr = np.empty_like(log_return)
    ref_lr[:, 0] = 0.0
    ref_lr[:, 1:] = np.log(pc_mat[:, 1:]) - np.log(pc_mat[:, :-1])
    lr_diff = float(np.max(np.abs(log_return - ref_lr)))
    if lr_diff > 1e-6:
        raise SystemExit(f"FATAL: C126 log_return recompute mismatch ({lr_diff:.3e})")
    # fresh close-only close-price linear-trend detrended level autocorrelation
    # panels from log_price
    max_feat_diff = 0.0
    for L in LOOKBACKS:
        q_measures = core.compute_linear_trend_detrended_ac_measures(log_price, int(L))
        for m in MEASURES:
            s_bar = q_measures[m]
            for i, s in enumerate(symbols):
                k = f"{m}_L{L}"
                ref_arr = s_bar[i]
                arr = feats[k][i]
                finite = np.isfinite(arr)
                if finite.any():
                    if not _feat_close(arr, ref_arr):
                        raise SystemExit(f"FATAL: C126 {s}:{k} measure recompute mismatch")
                    max_feat_diff = max(max_feat_diff,
                                        float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    raise SystemExit(f"FATAL: C126 {s}:{k} NaN pattern mismatch vs recompute")
    print(f"[C126] loaded real panel: {len(symbols)} assets x {n_bars} bars, "
          f"{meta['grid_start_utc']} .. {meta['grid_end_utc']}", flush=True)
    print(f"[C126] verified log_return/detrended-level-autocorrelation recompute "
          f"(max diffs {lr_diff:.2e}/{max_feat_diff:.2e})", flush=True)
    return meta, symbols, log_return, log_price, feats


def _z_panel(s: np.ndarray) -> np.ndarray:
    """Cross-sectional z of the measure across assets per bar."""
    return core.cross_sectional_z(np.asarray(s, dtype=np.float64))


def _ac_z_from_s(s: np.ndarray) -> np.ndarray:
    """D = top-bottom tercile spread of s; ac_z = causal trailing z of D."""
    D = core._D_spread(s)
    _, z = core.trailing_z(D, ZLB_BARS)
    return z


def build_real_scores(feats: dict) -> dict:
    """{(signal, L): (z panel, ac_z series)} for the 4 real trailing close-price
    linear-trend detrended level-autocorrelation measures x 6 lookbacks, from
    the stored panels."""
    scores: dict = {}
    for m in MEASURES:
        for L in LOOKBACKS:
            key = f"{m}_L{L}"
            s = feats[key].astype(np.float64)
            z = _z_panel(s)
            ac_z = _ac_z_from_s(s)
            scores[(f"{m}_dev", int(L))] = {"z": z, "ac_z": ac_z}
    print(f"[C126] built {len(scores)} real DEV score panels", flush=True)
    return scores


def build_placebo_scores(log_price: np.ndarray) -> dict:
    """Per-asset iid-permuted-placebo close-price linear-trend detrended
    level-autocorrelation scores (24 panels), computed from an iid-permuted
    log-price matrix (seed 20261749, per-asset offsets): the OLS detrend +
    all four measures are recomputed from the permuted price path."""
    pp = core._iid_permuted_matrix(log_price, PLACEBO_SEED)
    out: dict = {}
    for L in LOOKBACKS:
        pl_measures = core.compute_linear_trend_detrended_ac_measures(pp, int(L))
        for m in MEASURES:
            s_bar = pl_measures[m]
            z = core.cross_sectional_z(s_bar)
            ac_z = _ac_z_from_s(s_bar)
            out[(f"{m}_placebo", int(L))] = {"z": z, "ac_z": ac_z}
        print(f"[C126] built placebo scores L={L} ({len(out)}/24)", flush=True)
    print(f"[C126] built {len(out)} placebo score panels", flush=True)
    return out


def build_scores(log_return: np.ndarray, log_price: np.ndarray, feats: dict,
                 index_ms: np.ndarray) -> dict:
    real = build_real_scores(feats)
    plc = build_placebo_scores(log_price)
    real.update(plc)
    return real


# ---------------------------------------------------------------- positions
def get_gross_turn(scores: dict, log_ret: np.ndarray, frac: float, signal: str,
                   L: int, H: int, cache: dict, ac_z_lookup: dict):
    key = (signal, L, H)
    if key in cache:
        return cache[key]
    entry = scores[(signal, L)]
    z = entry["z"]
    ac_z = ac_z_lookup[(signal, L)]
    pos = core._positions_from_z(z, ac_z, int(H))
    prev = np.empty_like(pos)
    prev[:, 0] = 0.0
    prev[:, 1:] = pos[:, :-1]
    gross_bar = np.nansum(prev * log_ret, axis=0)
    dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
    turn_bar = np.nansum(dpos, axis=0)
    gross_total = np.nansum(prev * log_ret, axis=1)
    turn_total = float(turn_bar.sum())
    cache[key] = (gross_bar, turn_bar, gross_total, turn_total)
    return cache[key]


# -------------------------------------------------------------------- runner
def run(n_workers: int = 4, max_bars: int = 0, no_write: bool = False) -> dict:
    if max_bars or no_write:
        out_metrics = Path("/tmp/c126_test_metrics.npz")
        out_reports = Path("/tmp/c126_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)
    else:
        out_metrics = METRICS_CACHE
        out_reports = reports
    meta, symbols, log_return, log_price, feats = load_panel()
    index_ms = np.load(CACHE_DIR / f"{symbols[0]}.npz")["index_ms"]
    if max_bars and max_bars > 0:
        log_return = log_return[:, :max_bars]
        log_price = log_price[:, :max_bars]
        feats = {k: v[:, :max_bars] for k, v in feats.items()}
        index_ms = index_ms[:max_bars]
    n_assets, n_bars = log_return.shape
    log_ret = log_return.astype(np.float64)

    scores = build_scores(log_return, log_price, feats, index_ms)
    idx = pd.to_datetime(index_ms, unit="ms", utc=True)
    if max_bars and max_bars > 0:
        idx = idx[:max_bars]
    splits = core.wf_splits_by_month(idx, TRAIN_M, TEST_M, ROLL_M)
    bh = core.bh_bar(log_ret)
    bh_total = np.nansum(log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))
    print(f"[C126] n_assets={n_assets} n_bars={n_bars} WF_splits={len(splits)} "
          f"trials={N_TRIALS}", flush=True)

    gross_cache: dict = {}
    trials = []
    for sig in SIGNALS:
        for L in LOOKBACKS:
            for H in REBALANCES:
                for fee in FEES:
                    for slip in SLIPS:
                        for cv in COST_VARIANTS:
                            trials.append((sig, int(L), int(H), float(fee),
                                            float(slip), cv))
    assert len(trials) == N_TRIALS == 2592

    ac_z_lookup = {k: v["ac_z"] for k, v in scores.items()}

    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(
            scores, log_ret, FRAC, sig, L, H, gross_cache, ac_z_lookup)
        cost = core.cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else float("nan")
        ps = f"{SIGNAL_MEASURE[sig]}_placebo"
        if ps in scores:
            pgross_bar, pturn_bar, pgross_total, pturn_total = get_gross_turn(
                scores, log_ret, FRAC, ps, L, H, gross_cache, ac_z_lookup)
            pnl_p = pgross_total - cost * pturn_total / n_assets
            psd = float(np.std(pnl_p))
            psharpe = float(np.mean(pnl_p) / psd) if psd > 0 else float("nan")
        else:
            psharpe = float("nan")
        results.append({
            "signal": sig, "lookback": L, "rebalance": H,
            "fee": fee, "slip": slip, "cost_variant": cv,
            "sharpe": sharpe, "placebo_sharpe": psharpe,
            "pval": core.one_sided_p(pnl),
            "pnl_total": float(np.nansum(pnl)),
            "gross_total": float(np.nansum(gross_total)),
            "turn_total": turn_total,
            "any_exposure": bool(np.any(np.abs(turn_bar) > 0)),
            "seasonal_sharpe_corr": float("nan"),
        })

    weekday = idx.day_of_week.to_numpy()
    tod = (idx.hour.to_numpy() * 12 + idx.minute.to_numpy() // 5) % 288
    bucket = (weekday * 288 + tod) % (7 * 288)
    for r in results:
        sig, L, H, fee, slip, cv = (r["signal"], r["lookback"], r["rebalance"],
                                    r["fee"], r["slip"], r["cost_variant"])
        gross_bar, turn_bar, _, _ = get_gross_turn(
            scores, log_ret, FRAC, sig, L, H, gross_cache, ac_z_lookup)
        cost = core.cost_rate(fee, slip, cv)
        net_bar = gross_bar - cost * turn_bar / n_assets
        r["seasonal_sharpe_corr"] = float("nan")

    sharpe_grid, beats_grid, expo_grid, pval_grid = {}, {}, {}, {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]
        beats_grid[k] = bool(r["pnl_total"] > bh_mean)
        expo_grid[k] = bool(r["any_exposure"])
        pval_grid[k] = r["pval"]
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = core.holm_adjust(pvals)
    pb, rb = core.bh_adjust(pvals)

    dev_sharpes = {s: [] for s in REAL_SIGNALS}
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = _safe_nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r["sharpe"]) and r["sharpe"] > 0
        and np.isfinite(r["seasonal_sharpe_corr"])
        and r["seasonal_sharpe_corr"] >= STABILITY_MIN_SHARPE_CORR
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig))

    placebo_sharpes = {}
    for r in results:
        ps = f"{SIGNAL_MEASURE[r['signal']]}_placebo"
        placebo_sharpes.setdefault(ps, []).append(r["placebo_sharpe"])
    dev_mean = _safe_nanmean([_safe_nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0.0
    placebo_mean = _safe_nanmean([_safe_nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0.0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    per_asset_slices: dict = {}
    aggregate_slices: dict = {}
    any_exposure = False
    all_costs_positive = True
    for bps in COST_SLICES_BPS:
        fee = slip = bps / 10000.0
        cost = fee + slip
        aggregate_slices[f"fee{bps}_slip{bps}"] = {
            "mean_oos_net_across_assets": None,
            "mean_frac_beats_bh": None,
            "any_exposure": False,
            "n_configs": 0,
        }
        asset_means = []
        asset_fracs = []
        asset_expo = []
        for i, asset in enumerate(symbols):
            nets, beats, expo, ncfg = [], [], False, 0
            seen = set()
            for sig in SIGNALS:
                for L in LOOKBACKS:
                    for H in REBALANCES:
                        if (sig, L, H) in seen:
                            continue
                        seen.add((sig, L, H))
                        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(
                            scores, log_ret, FRAC, sig, L, H, gross_cache, ac_z_lookup)
                        pnl_a = gross_total[i] - cost * turn_total / n_assets
                        nets.append(float(pnl_a))
                        beats.append(bool(pnl_a > bh[i]))
                        expo = expo or bool(np.any(np.abs(turn_bar) > 0))
                        ncfg += 1
            mean_net = float(np.mean(nets)) if nets else float("nan")
            frac_beats = float(np.mean(beats)) if beats else 0.0
            per_asset_slices.setdefault(asset, {})[f"fee{bps}_slip{bps}"] = {
                "oos_net_sum": float(np.sum(nets)) if nets else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(expo),
                "n_configs": int(ncfg),
                "cost_rate": float(cost),
            }
            asset_means.append(mean_net)
            asset_fracs.append(frac_beats)
            asset_expo.append(bool(expo))
            any_exposure = any_exposure or bool(expo)
            if not (mean_net > 0):
                all_costs_positive = False
        aggregate_slices[f"fee{bps}_slip{bps}"] = {
            "mean_oos_net_across_assets": float(np.nanmean(asset_means)),
            "mean_frac_beats_bh": float(np.mean(asset_fracs)),
            "any_exposure": bool(any(asset_expo)),
            "n_configs": int(per_asset_slices[symbols[0]][f"fee{bps}_slip{bps}"]["n_configs"]),
        }
        if not (aggregate_slices[f"fee{bps}_slip{bps}"]["mean_oos_net_across_assets"] > 0):
            all_costs_positive = False

    dom_records = [r for r in results if r["signal"] == dominant_sig]
    rep = max(dom_records, key=lambda r: r["sharpe"]) if dom_records else None
    beats_bh_rule = False
    dominant_config = None
    n_windows_beaten = 0
    if rep is not None:
        sig, L, H = rep["signal"], rep["lookback"], rep["rebalance"]
        fee, slip, cv = rep["fee"], rep["slip"], rep["cost_variant"]
        cost = core.cost_rate(fee, slip, cv)
        gross_bar, turn_bar, _, _ = get_gross_turn(scores, log_ret, FRAC, sig, L, H, gross_cache, ac_z_lookup)
        net_bar = gross_bar - cost * turn_bar / n_assets
        beats_bh_rule = bool(core.cumulative_beats_bh(net_bar, bh, splits))
        n_windows_beaten = int(sum(
            1 for (_tr_s, _tr_e, te_s, te_e) in splits
            if (np.nansum(net_bar[te_s:te_e]) > np.nansum(bh[te_s:te_e])))
        )
        dominant_config = {
            "signal": sig, "lookback": int(L), "rebalance": int(H),
            "fee": float(fee), "slip": float(slip), "cost_variant": cv,
            "sharpe": float(rep["sharpe"]),
            "pnl_total": float(rep["pnl_total"]),
            "n_wf_test_windows": int(len(splits)),
            "n_windows_beating_bh": n_windows_beaten,
        }

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    if not any_exposure:
        binding = "exposure"
    elif not all_costs_positive:
        binding = "cost_slices"
    elif not beats_bh_rule:
        binding = "bh"
    else:
        binding = "none"
    multiple_testing_binding = ("multiple_testing" if int(rh.sum()) == 0 else "none")

    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())

    sig_order = [f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo")]
    flat_sharpe = np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                           for s in sig_order for L in LOOKBACKS for H in REBALANCES
                           for f in FEES for sl in SLIPS for cv in COST_VARIANTS],
                          dtype=float).reshape(
        len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS))
    flat_beats = np.array([beats_grid.get((s, L, H, f, sl, cv), False)
                          for s in sig_order for L in LOOKBACKS for H in REBALANCES
                          for f in FEES for sl in SLIPS for cv in COST_VARIANTS],
                         dtype=bool).reshape(
        len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS))
    flat_expo = np.array([expo_grid.get((s, L, H, f, sl, cv), False)
                         for s in sig_order for L in LOOKBACKS for H in REBALANCES
                         for f in FEES for sl in SLIPS for cv in COST_VARIANTS],
                        dtype=bool).reshape(
        len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS))
    np.savez_compressed(
        out_metrics,
        sharpe_grid=flat_sharpe, beats_grid=flat_beats, exposure_grid=flat_expo,
        signals=np.array(sig_order, dtype=object),
        lookbacks=np.array(LOOKBACKS), rebalances=np.array(REBALANCES),
        fees=np.array(FEES), slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED, zlb_bars=ZLB_BARS,
        xsd_eps=XS_EPS, eps=XS_EPS,
        n_trials=N_TRIALS,
        dominant_signal=dominant_sig, dominant_share=float(dominant_share),
        stability_pass=stability_pass, mde_pass=mde_pass, attribution_ok=attribution_ok,
        exposure=bool(any_exposure), all_cost_slices_positive=bool(all_costs_positive),
        beats_bh_rule=bool(beats_bh_rule), oos_edge_proven=bool(oos_edge_proven),
        binding_constraint=binding, verdict=verdict,
    )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    family_slug = DST.replace("campaign126_", "").replace("_5m", "")
    reports_to_write = [
        ("oos_sweep", {
            "campaign": 126, "family": FAMILY, "ts": ts, "n_trials": N_TRIALS,
            "n_dev_signals": len(REAL_SIGNALS), "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None
                           for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 126, "family": FAMILY, "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 126, "family": FAMILY, "ts": ts,
            "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig, "dominant_share": float(dominant_share),
            "dominant_config": dominant_config,
            "stability_pass": stability_pass, "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "exposure": bool(any_exposure),
            "all_cost_slices_positive": bool(all_costs_positive),
            "beats_bh_rule": bool(beats_bh_rule),
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding, "verdict": verdict,
            "cost_slices": aggregate_slices,
        }),
        ("verdict", {
            "campaign": 126, "family": FAMILY, "ts": ts, "verdict": verdict,
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 126, "family": FAMILY, "ts": ts,
            "holm": n_survive_holm, "bh": n_survive_bh, "both": n_survive_both,
            "stability_pass": stability_pass, "mde_pass": mde_pass,
            "attribution_ok": attribution_ok, "exposure": bool(any_exposure),
            "all_cost_slices_positive": bool(all_costs_positive),
            "beats_bh_rule": bool(beats_bh_rule),
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding,
        }),
    ]
    for name, data in reports_to_write:
        (out_reports / f"campaign126_{family_slug}_{name}_{ts}.json").write_text(
            json.dumps(data, indent=2, default=core.jdefault) + "\n")

    artifact = {
        "campaign": 126,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Close-Only Cross-Sectional Close-Price Linear-Trend Detrended "
                      "Level Autocorrelation Mean Reversion (per-bar causal trailing "
                      "window [t-L+1,t] on log price p=log(close); x_j=j; OLS p=a+b*x, "
                      "residual e=p-(a+b*x); ltd_ac1/ltd_ac2/ltd_ac1_abs/ltd_ac1_sq = "
                      "lag-1/lag-2 autocorr of e and lag-1 autocorr of |e| and e^2; "
                      "cross-sectional z of each measure across assets; D=top-bottom "
                      "tercile spread; ac_z=trailing z; fade short-top/long-bottom "
                      "when ac_z>=ENTRY_Z, flip when <=-ENTRY_Z) Mean Reversion",
        "family": FAMILY,
        "tool": "scripts/run_c126_linear_trend_detrended_level_autocorrelation_xsec_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": ("oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices "
                                 "OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; "
                                 "else false."),
        "config": {
            "ZLB_BARS": ZLB_BARS, "FRAC": FRAC, "ENTRY_Z": ENTRY_Z,
            "WF_TRAIN_M": TRAIN_M, "WF_TEST_M": TEST_M, "WF_ROLL_M": ROLL_M,
            "MEASURES": list(MEASURES), "PLACEBO_SEED": PLACEBO_SEED,
            "grid": ("8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 "
                     "cost variants = 2592"),
            "cost_slices_bps": list(COST_SLICES_BPS),
        },
        "distinctness": {
            "C93": "raw returns realized-semivariance asymmetry (2nd own moment)",
            "C94": "raw returns signed third-moment asymmetry",
            "C95": "raw returns signed fourth-moment kurtosis asymmetry",
            "C96": "raw returns signed fractional-moment asymmetry p=1.5",
            "C97": "raw returns signed fractional-moment asymmetry p=0.5",
            "C98": "cross-sectional median/MAD deviation of RAW RETURNS (C126 uses "
                   "linear-trend detrended close-price LEVEL autocorrelation, not returns)",
            "C99": "raw returns covariance-eigenvalue dominant-mode loading extremity",
            "C100": "raw returns turning-point / constant-sign run-length extremity",
            "C101": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the "
                    "CURRENT bar's sign s_u",
            "C102": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the "
                    "PREVIOUS bar's sign s_{u-1}",
            "C103": "sign-REVERSAL (binary Markov transition) PROBABILITY family, "
                    "unconditional on magnitude",
            "C104": "level sign-count imbalance",
            "C105": "trailing dispersion of the C104 level sign-count imbalance",
            "C106": "trailing dispersion of four UNCONDITIONED sign-transition SHARES "
                    "(uu/dd/ud/du after-up/after-down)",
            "C107": "magnitude-conditioned sign-reversal asymmetry "
                    "(prior-bar |return| regime flip probability difference/logratio/"
                    "absdiff/high)",
            "C108": "close-only overnight/intraday return-divergence rank shock MR "
                    "(session-boundary)",
            "C109": "close-only cross-sectional realized-volatility dispersion rank "
                    "shock MR (per-bar |r|/r^2/log1p|r|/surprise)",
            "C110": "close-only multi-horizon variance-ratio rank shock MR "
                    "(cumulative-return variance ratios)",
            "C111": "close-only cross-sectional return gain-loss asymmetry rank shock "
                    "MR (first-moment measures)",
            "C112": "close-only cross-sectional close-log-price "
                    "deviation-from-trailing-MEAN level reversion (p-ma(L))",
            "C113": "close-only cross-sectional close-price trailing-mean spread "
                    "momentum-decay rank shock MR (ma_f(L)-ma_s(2L))",
            "C114": "close-only cross-sectional close-price trailing-linear-trend "
                    "deviation rank shock MR (p-trend_at_t) -- C126 uses the residual "
                    "PATH's autocorrelation, not the residual level",
            "C115": "close-only cross-sectional close-price drawdown-depth rank shock "
                    "MR (p - max(p[0..t]) global running peak)",
            "C116": "close-only cross-sectional close-price expanding-median "
                    "trend-deviation rank shock MR (p - median(p[0..t]))",
            "C117": "close-only cross-sectional close-price rolling range-position "
                    "rank shock MR ((p-lo)/rng)",
            "C118": "close-only cross-sectional close-price rolling range-volatility "
                    "rank shock MR (rng/(sigma+eps))",
            "C119": "close-price trailing median/MAD deviation of the close log-price "
                    "LEVEL ((p-med)/(mad+eps))",
            "C120": "close-price trailing peak-drawdown "
                    "(p - max(p[t-L+1:t+1]))",
            "C121": "close-log-price drift t-statistic rank shock MR "
                    "(mu/(sd/sqrt(L)+eps) of mean log-returns)",
            "C122": "close-log-price LEVEL iqr/cv/skew/kurt (central dispersion/shape "
                    "moments; C126 uses detrended level autocorrelation)",
            "C123": "close-price quantile-ratio extremity (Q90/Q10, Q95/Q05 and logs)",
            "C124": "close-price LEVEL autocorrelation (within-asset demeaned LEVEL "
                    "ac1/ac2/ac1_abs/ac1_sq; C126 uses OLS linear-trend detrended "
                    "level autocorrelation)",
            "C125": "cross-sectional close-price LEVEL RANK autocorrelation "
                    "(cross-sectional rank of p, ordinal; C126 uses within-asset "
                    "CARDINAL detrended levels)",
            "C137": "price acceleration (second difference of p)",
            "legacy_c109": "CUSUM/statistic-change drift rank shock MR (not used)",
            "legacy_c110": "beta-neutral market-model residual rank shock MR (not used)",
            "legacy_c111": "OHLC range-vol deviation / quote-volume SVD entropy "
                    "(campaign290_ohlcv.pkl, not used)",
            "legacy_c112": "Volume Fisher Information shock MR (not used)",
            "legacy_c117": "return-volume divergence (not used)",
            "legacy_c118": "candlestick wick/body asymmetry OHLC (not used)",
            "legacy_c122": "OHLC range-distribution-shape (not used)",
            "legacy_c123": "renewal-rate OHLC High/Low record-rate (not used)",
            "legacy_c126": "sign-streak (10x26208 OHLCV, RETRACTED 2026-12-22, not used)",
            "note": "C126 is a causal PRICE-ONLY CLOSE-ONLY cross-sectional "
                "close-price LINEAR-TREND DETRENDED LEVEL AUTOCORRELATION mean "
                "reversion: p=log(close[t]); trailing window [t-L+1,t], x_j=j; OLS "
                "p=a+b*x, residual e=p-(a+b*x); ltd_ac1=sum(e[1:]*e[:-1])/sum(e*e), "
                "ltd_ac2=sum(e[2:]*e[:-2])/sum(e*e), ltd_ac1_abs=sum(|e|[1:]*|e|[:-1])/"
                "sum(|e|*|e|), ltd_ac1_sq=sum((e^2)[1:]*(e^2)[:-1])/sum((e^2)*(e^2)); "
                "degenerate constant-residual window -> 0.0; four measures "
                "ltd_ac1/ltd_ac2/ltd_ac1_abs/ltd_ac1_sq; cross-sectional z of each "
                "measure across the 10 assets; D=top-bottom tercile spread FRAC=1/3; "
                "ac_z=trailing z ZLB=2016; fade short-top/long-bottom when "
                "ac_z>=ENTRY_Z=1.0, flip when <=-ENTRY_Z, else flat; "
                "score=gate_strength*sign*z_i, "
                "gate_strength=max(|ac_z|-ENTRY_Z,0), "
                "sign=-1 on +gate/+1 on -gate; dollar-neutral relative-value perp "
                "PnL, costs on turnover, positions shifted t->t+1; 2592 configs; "
                "distinct from C124 (within-asset demeaned LEVEL autocorrelation), "
                "C125 (cross-sectional RANK autocorrelation), C114 (residual LEVEL, "
                "not residual PATH autocorrelation), C122 (IQR/CV/skew/kurt central "
                "LEVEL moments), C121 (drift t-stat of mean log-returns), C120 "
                "(trailing peak-drawdown), C119 (trailing median/MAD level "
                "deviation), C118 (rolling range-volatility), C117 (rolling "
                "range-position), C116 (expanding-median trend deviation), C115 "
                "(drawdown depth), C113 (trailing-mean spread), C112 "
                "(trailing-MEAN level reversion p-ma(L)), C111 (first-moment "
                "gain/loss asymmetry of returns), C109 (per-bar realized-vol "
                "dispersion), C110 (multi-horizon variance-ratio), C108 (session "
                "boundary), C107 (magnitude-conditioned sign-reversal asymmetry), "
                "C93-C97 (own-return moments), C98 (median/MAD deviation of RETURNS "
                "-- C126 uses detrended close-price LEVEL autocorrelation), C137 "
                "(price acceleration = second difference), legacy CUSUM/"
                "statistic-change drift, legacy market-model/beta-neutral residual, "
                "legacy_c112 Volume Fisher Info, legacy_c118 candlestick wick/body "
                "OHLC, legacy_c117 return-volume divergence, legacy_c122 RDS, "
                "legacy_c123 renewal-rate, legacy_c126 sign-streak, and all "
                "C121-C450 close-only legacy lineages.",
        },
        "measure_identity": ("ltd_ac1/ltd_ac2/ltd_ac1_abs/ltd_ac1_sq are four distinct "
                             "close-price LINEAR-TREND DETRENDED LEVEL autocorrelation "
                             "measures (p=log(close[t]); trailing window [t-L+1,t], "
                             "x_j=j; OLS p=a+b*x, residual e=p-(a+b*x); ltd_ac1 "
                             "lag-1 autocorr of e; ltd_ac2 lag-2 autocorr of e; "
                             "ltd_ac1_abs lag-1 autocorr of |e|; ltd_ac1_sq lag-1 "
                             "autocorr of e^2; degenerate constant-residual window "
                             "-> 0.0); none is a within-asset demeaned LEVEL "
                             "autocorrelation (C124 ac1/ac2/ac1_abs/ac1_sq), a "
                             "central LEVEL dispersion moment (C122 iqr/cv/skew/kurt), "
                             "a mean-return drift t-stat (C121), a trailing-MEAN level "
                             "reversion p-ma(L) (C112), a rolling range-position "
                             "(C117), a rolling range-volatility (C118), an "
                             "expanding-median trend deviation (C116), a drawdown "
                             "depth (C115), a trailing-linear-trend LEVEL deviation "
                             "(C114 -- C126 autocorrelates the residual PATH, not the "
                             "residual level), a trailing-mean spread (C113), a "
                             "first-moment gain/loss asymmetry of returns (C111), an "
                             "own-return moment (C93-C97), a median/MAD deviation of "
                             "RETURNS (C98), a sign-transition share (C106), a "
                             "magnitude-conditioned sign-reversal probability (C107), "
                             "a session-boundary overnight/intraday divergence "
                             "(C108), a per-bar realized-volatility dispersion "
                             "(C109), a multi-horizon variance-ratio (C110), a "
                             "trailing median/MAD deviation (C119), a trailing "
                             "peak-drawdown (C120), a price acceleration second "
                             "difference (C137), a CUSUM/statistic-change drift "
                             "(legacy_c109), a beta-neutral market-model residual "
                             "(legacy_c110), a Volume Fisher Information measure "
                             "(legacy_c112), or an OHLC/volume-based measure"),
        "data": {
            "assets": list(symbols),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "panel": f"data/cache/{DST}/  (derived from real data/cache/campaign70_tailrisk_5m/ perp_close, "
                     "2023-01-01..2025-12-31, 315648 bars)",
            "interval": meta.get("interval", "5m"),
            "real_data_only": True,
            "fabricated_data": False,
        },
        "dominant_config": dominant_config,
        "per_asset_cost_slices": per_asset_slices,
        "aggregate_cost_slices": aggregate_slices,
        "oos_edge_proven": bool(oos_edge_proven),
        "any_exposure": bool(any_exposure),
        "all_cost_slices_positive": bool(all_costs_positive),
        "beats_bh_rule": bool(beats_bh_rule),
        "binding_constraint": binding,
        "multiple_testing_binding": multiple_testing_binding,
        "verdict": verdict,
        "metrics_sha256": core.sha256_file(out_metrics),
    }
    artifact_path = out_reports / f"real_close_only_cross_sectional_close_price_linear_trend_detrended_level_autocorrelation_mean_reversion_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=core.jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 126,
        "family": FAMILY,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": bool(oos_edge_proven),
        "any_exposure": bool(any_exposure),
        "all_cost_slices_positive": bool(all_costs_positive),
        "beats_bh_rule": bool(beats_bh_rule),
        "binding_constraint": binding,
        "multiple_testing_binding": multiple_testing_binding,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "dominant_config": dominant_config,
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "n_assets": int(n_assets),
        "n_bars": int(n_bars),
        "n_trials": N_TRIALS,
        "n_wf_splits": int(len(splits)),
        "metrics_cache_sha256": core.sha256_file(out_metrics),
        "artifact": artifact_rel,
        "artifact_sha256": core.sha256_file(artifact_path),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    print(json.dumps(summary, indent=2, default=core.jdefault))
    if no_write:
        print("[C126] WARNING: --no-write used; this is a test-only in-memory run and "
              "is NOT the full literal 2592-config evidence sweep.", file=sys.stderr)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4, help="workers (kept for interface parity)")
    ap.add_argument("--max-bars", type=int, default=0,
                    help="TEST ONLY: truncate bars; the recorded C126 sweep must use 0")
    ap.add_argument("--no-write", action="store_true",
                    help="TEST ONLY: in-memory, no reports; the recorded C126 sweep must not use it")
    args = ap.parse_args(argv)
    if args.max_bars or args.no_write:
        print("[C126] WARNING: test-only flags detected; this is NOT the full literal "
              "2592-config costed OOS sweep and must not be recorded as C126 evidence.",
              file=sys.stderr)
    run(n_workers=args.workers, max_bars=args.max_bars, no_write=args.no_write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
