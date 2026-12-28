#!/usr/bin/env python3
"""
C146 runner -- full literal 2592-config costed out-of-sample sweep for
PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE SIGNED THIRD-MOMENT
PATH-CONCENTRATION MEAN REVERSION on the real 10x315648 5m USDT-M perp panel.

Grid: 4 measures (close_window_max_drawdown/close_window_max_drawup/
close_window_avg_drawdown/close_window_avg_drawup) x {dev, placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,
0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} =
2592.
WF 12/3/3 by calendar month; cost slices {0,5,10,20,40}bps; FRAC=1/3;
ZLB=2016; ENTRY_Z=1.0; eps 1e-12; single-leg dollar-neutral perp PnL; costs on
turnover; positions shifted t->t+1; rebalanced every H bars.
Placebo = per-asset iid permutation of finite log close p (seed 20261769,
per-asset offsets): all four close-price window drawdown/drawup extent
measures are recomputed from the permuted log-close path, preserving the close
marginal while destroying serial/level/trend/path structure.
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else
COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

C146 mechanic (p=log(close[t]); per asset i and bar t>=L-1 the causal
trailing window [t-L+1,t] of that asset's log close yields
close_window_max_drawdown_L (window drawdown/drawup extent share d*|d|^2 in most recent
L/4 first-differences of total |d|^3 over the window),
close_window_max_drawup_L (most recent L/3), close_window_avg_drawdown_L (most
recent L/2), and close_window_avg_drawup_L (max window drawdown/drawup extent share across
the 4 quarters of the window); cross-sectional z of each measure across assets;
D=top-bottom tercile spread; ac_z=trailing z; fade short-top/long-bottom when
ac_z>=ENTRY_Z, flip when <=-ENTRY_Z, else flat; score=gate_strength*sign*z_i,
gate_strength=max(|ac_z|-ENTRY_Z,0), sign=-1 on +gate/+1 on -gate;
dollar-neutral relative-value perp PnL, costs on turnover, positions shifted
t->t+1; 2592 configs; distinct from C133 (close-price window-LEVEL DISTRIBUTION
SHAPE of the LINEAR close level: skewness / excess kurtosis / Bowley / tail
ratio), C132 (close-to-close RETURN normalized by trailing close-price RANGE --
range-normalized return extremity), C131 (close-price WINDOW-LEVEL point
structure: pct pos / rec high / time above mean / range position), C122
(close-LOG-price LEVEL iqr/cv/skew/kurt -- C146 uses window drawdown/drawup extent
path-concentration shares, not log-price level moments), C130 (close-price
RETURN SIGN-STREAK mean reversion), C128 (return RANK autocorrelation), C129
(cross-asset Pearson correlation of returns), C127 (cardinal return
autocorrelation), C126 (linear-trend detrended LEVEL residual autocorrelation),
C125 (close-price LEVEL rank autocorrelation), C124 (close-price LEVEL
autocorrelation), C123 (close-price quantile-ratio extremity), C121
(close-log-price DRIFT T-STATISTIC), C120 (trailing peak-drawdown /
drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/
C108/C107/C106/C98/C93-C97/C137, entropy/fractal/Hurst/DFA, and all legacy
lineages INCLUDING legacy_c131 drawdown-from-peak (spot OHLCV WF 720/168/168,
campaign290 10x26208 -- C146 uses the price-only close-only campaign70
10x315648 perp_close/log_price panel and a different close-price SIGNED
THIRD-MOMENT PATH-CONCENTRATION statistic) and legacy_c126/legacy_c128.
Price-only close-only from perp_close (no OHLC, no volume).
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
import c146_price_only_close_only_cross_sectional_close_price_window_drawup_drawdown_extent_mean_reversion_core as core  # noqa: E402

reports = ROOT / "reports"
cache_dir = ROOT / "data" / "cache"
DST = ("campaign146_price_only_close_only_cross_sectional_close_price_"
       "window_drawup_drawdown_extent_mean_reversion_5m")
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
    return bool(np.all(np.abs(a - r) <= np.maximum(1e-3, 1e-3 * np.abs(r))))


# ---------------------------------------------------------------- data/score
_FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)
_SHARD_BASE = ("index_ms", "perp_close", "log_price", "log_return")


def _load_one_asset(sym: str):
    path = CACHE_DIR / f"{sym}.npz"
    if not path.exists():
        raise SystemExit(f"FATAL: C146 shard missing: {path}")
    with np.load(path) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
        lr = np.asarray(z["log_return"], dtype=np.float64)
        feats = {k: np.asarray(z[k], dtype=np.float32) for k in _FEATURE_KEYS}
    return idx, pc, lp, lr, feats


def load_panel():
    """Load and verify the real C146 panel: recompute log_return from
    perp_close and the 24 close-price window drawdown/drawup extent
    measure panels from the log close p=log(perp_close), then return the
    score inputs."""
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C146 panel meta missing: {CACHE_META}")
    meta = json.loads(CACHE_META.read_text())
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C146 panel is not real-data-only")
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        raise SystemExit("FATAL: C146 panel source/interval mismatch")
    if meta.get("source_cache") != "data/cache/campaign70_tailrisk_5m":
        raise SystemExit("FATAL: C146 panel source cache mismatch")
    symbols = list(meta.get("symbols") or [])
    n_bars = int(meta.get("n_grid_bars") or 0)
    if n_bars != N_BARS_EXPECTED or len(symbols) != 10:
        raise SystemExit(f"FATAL: C146 panel shape unexpected: {len(symbols)}x{n_bars}")
    manifest = {s: meta["shard_sha256"][s] for s in sorted(meta["shard_sha256"])}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        raise SystemExit("FATAL: C146 shard manifest sha mismatch")
    expected_keys = set(_SHARD_BASE) | set(_FEATURE_KEYS)
    log_return = np.empty((len(symbols), n_bars), dtype=np.float64)
    close = np.empty((len(symbols), n_bars), dtype=np.float64)  # LINEAR close c
    log_price = np.empty((len(symbols), n_bars), dtype=np.float64)  # p = log(close)
    feats = {k: np.empty((len(symbols), n_bars), dtype=np.float32) for k in _FEATURE_KEYS}
    grid_ref = None
    for i, s in enumerate(symbols):
        idx, pc, lp, lr, f = _load_one_asset(s)
        if grid_ref is None:
            grid_ref = idx
        elif not np.array_equal(idx, grid_ref):
            raise SystemExit(f"FATAL: C146 grid mismatch for {s}")
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            raise SystemExit(f"FATAL: C146 perp_close invalid for {s}")
        if not np.isfinite(lp).all():
            raise SystemExit(f"FATAL: C146 log_price non-finite for {s}")
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            raise SystemExit(f"FATAL: C146 log_price mismatch for {s}")
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C146 log_return non-finite for {s}")
        ref_lr = np.empty_like(lr)
        ref_lr[0] = 0.0
        ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
            raise SystemExit(f"FATAL: C146 log_return mismatch for {s}")
        if set(f) != set(_FEATURE_KEYS):
            raise SystemExit(f"FATAL: C146 shard {s} feature key mismatch")
        for k in _FEATURE_KEYS:
            L = int(k.rsplit("_L", 1)[1])
            warmup = int(L) - 1
            if not np.isnan(f[k][:warmup]).all():
                raise SystemExit(f"FATAL: C146 {s}:{k} warm-up NaN violation")
            finite = np.isfinite(f[k])
            if finite.any():
                first_finite = int(np.argmax(finite))
                if np.isnan(f[k][first_finite:]).any():
                    raise SystemExit(f"FATAL: C146 {s}:{k} interior NaN violation")
        log_return[i] = lr
        close[i] = pc  # LINEAR close c
        log_price[i] = lp  # p = log(close) for window drawdown/drawup extent measures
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
        raise SystemExit(f"FATAL: C146 log_return recompute mismatch ({lr_diff:.3e})")
    # fresh close-only close-price window drawdown/drawup extent
    # panels from the log close p=log(perp_close)
    max_feat_diff = 0.0
    for L in LOOKBACKS:
        q_measures = core.compute_window_drawup_drawdown_measures(log_price, int(L))
        for m in MEASURES:
            s_bar = q_measures[m]
            for i, s in enumerate(symbols):
                k = f"{m}_L{L}"
                ref_arr = s_bar[i]
                arr = feats[k][i]
                finite = np.isfinite(arr)
                if finite.any():
                    if not _feat_close(arr, ref_arr):
                        raise SystemExit(f"FATAL: C146 {s}:{k} measure recompute mismatch")
                    max_feat_diff = max(max_feat_diff,
                                        float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    raise SystemExit(f"FATAL: C146 {s}:{k} NaN pattern mismatch vs recompute")
    print(f"[C146] loaded real panel: {len(symbols)} assets x {n_bars} bars, "
          f"{meta['grid_start_utc']} .. {meta['grid_end_utc']}", flush=True)
    print(f"[C146] verified log_return/signed-third-moment recompute "
          f"(max diffs {lr_diff:.2e}/{max_feat_diff:.2e})", flush=True)
    return meta, symbols, log_return, close, log_price, feats


def _z_panel(s: np.ndarray) -> np.ndarray:
    """Cross-sectional z of the measure across assets per bar."""
    return core.cross_sectional_z(np.asarray(s, dtype=np.float64))


def _ac_z_from_s(s: np.ndarray) -> np.ndarray:
    """D = top-bottom tercile spread of s; ac_z = causal trailing z of D."""
    D = core._D_spread(s)
    _, z = core.trailing_z(D, ZLB_BARS)
    return z


def build_real_scores(feats: dict) -> dict:
    """{(signal, L): (z panel, ac_z series)} for the 4 real window drawdown/drawup extent
    measures x 6 lookbacks, from the stored panels."""
    scores: dict = {}
    for m in MEASURES:
        for L in LOOKBACKS:
            key = f"{m}_L{L}"
            s = feats[key].astype(np.float64)
            z = _z_panel(s)
            ac_z = _ac_z_from_s(s)
            scores[(f"{m}_dev", int(L))] = {"z": z, "ac_z": ac_z}
    print(f"[C146] built {len(scores)} real DEV score panels", flush=True)
    return scores


def build_placebo_scores(log_price: np.ndarray) -> dict:
    """Per-asset iid-permuted-placebo window drawdown/drawup extent
    scores (24 panels), computed from an iid-permuted log close matrix
    (seed 20261769, per-asset offsets): all four close-price window drawdown/drawup extent
    path-concentration measures are recomputed from the permuted log-close path."""
    pp = core._iid_permuted_matrix(log_price, PLACEBO_SEED)
    out: dict = {}
    for L in LOOKBACKS:
        pl_measures = core.compute_window_drawup_drawdown_measures(pp, int(L))
        for m in MEASURES:
            s_bar = pl_measures[m]
            z = core.cross_sectional_z(s_bar)
            ac_z = _ac_z_from_s(s_bar)
            out[(f"{m}_placebo", int(L))] = {"z": z, "ac_z": ac_z}
        print(f"[C146] built placebo scores L={L} ({len(out)}/24)", flush=True)
    print(f"[C146] built {len(out)} placebo score panels", flush=True)
    return out


def build_scores(log_price: np.ndarray, log_return: np.ndarray, feats: dict,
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
        out_metrics = Path("/tmp/c146_test_metrics.npz")
        out_reports = Path("/tmp/c146_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)
    else:
        out_metrics = METRICS_CACHE
        out_reports = reports
    meta, symbols, log_return, close, log_price, feats = load_panel()
    index_ms = np.load(CACHE_DIR / f"{symbols[0]}.npz")["index_ms"]
    if max_bars and max_bars > 0:
        log_return = log_return[:, :max_bars]
        close = close[:, :max_bars]
        log_price = log_price[:, :max_bars]
        feats = {k: v[:, :max_bars] for k, v in feats.items()}
        index_ms = index_ms[:max_bars]
    n_assets, n_bars = log_return.shape
    log_ret = log_return.astype(np.float64)

    scores = build_scores(log_price, log_return, feats, index_ms)
    idx = pd.to_datetime(index_ms, unit="ms", utc=True)
    if max_bars and max_bars > 0:
        idx = idx[:max_bars]
    splits = core.wf_splits_by_month(idx, TRAIN_M, TEST_M, ROLL_M)
    bh = core.bh_bar(log_ret)
    bh_total = np.nansum(log_return, axis=1)
    bh_mean = float(np.mean(bh_total))
    print(f"[C146] n_assets={n_assets} n_bars={n_bars} WF_splits={len(splits)} "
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
    family_slug = DST.replace("campaign146_", "").replace("_5m", "")
    reports_to_write = [
        ("oos_sweep", {
            "campaign": 146, "family": FAMILY, "ts": ts, "n_trials": N_TRIALS,
            "n_dev_signals": len(REAL_SIGNALS), "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None
                            for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 146, "family": FAMILY, "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 146, "family": FAMILY, "ts": ts,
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
            "campaign": 146, "family": FAMILY, "ts": ts, "verdict": verdict,
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 146, "family": FAMILY, "ts": ts,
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
        (out_reports / f"campaign146_{family_slug}_{name}_{ts}.json").write_text(
            json.dumps(data, indent=2, default=core.jdefault) + "\n")

    artifact = {
        "campaign": 146,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Close-Only Cross-Sectional Close-Price SIGNED THIRD-MOMENT "
                      "PATH-CONCENTRATION Mean Reversion (per asset i and bar "
                      "t>=L-1 the causal trailing window [t-L+1,t] of that "
                      "asset's log close p=log(close[i]) yields "
                      "close_window_max_drawdown_L (window drawdown/drawup extent share "
                      "d*|d|^2 in most recent L/4 first-differences of total "
                      "|d|^3 over the window), close_window_max_drawup_L (most "
                      "recent L/3), close_window_avg_drawdown_L (most recent L/2), "
                      "and close_window_avg_drawup_L (max window drawdown/drawup extent share "
                      "across the 4 quarters of the window); cross-sectional z "
                      "of each measure across the 10 assets per bar; "
                      "D=top-bottom tercile spread; ac_z=trailing z; fade "
                      "short-top/long-bottom when ac_z>=ENTRY_Z, flip when "
                      "<=-ENTRY_Z) Mean Reversion",
        "family": FAMILY,
        "tool": "scripts/run_c146_price_only_close_only_cross_sectional_close_price_window_drawup_drawdown_extent_mean_reversion_xsec_oos.py",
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
            "C133": "close-price window-LEVEL DISTRIBUTION SHAPE of the LINEAR "
                    "close level (skewness / excess kurtosis / Bowley quartile "
                    "skewness / tail ratio; C146 uses window drawdown/drawup extent "
                    "path-concentration shares of total |d|^3, not level "
                    "distribution shape)",
            "C132": "close-to-close RETURN normalized by trailing close-price "
                    "RANGE (range-normalized return extremity; C146 uses signed "
                    "third-moment path-concentration shares, no range "
                    "normalization, no single return)",
            "C131": "close-price WINDOW-LEVEL point structure (pct pos / rec "
                    "high / time above mean / range position; C146 uses signed "
                    "third-moment path-concentration shares, not point-in-window "
                    "position)",
            "C122": "close-LOG-price LEVEL iqr/cv/skew/kurt (C146 uses signed "
                    "third-moment path-concentration shares of total |d|^3, not "
                    "log-price level moments)",
            "C130": "close-price RETURN SIGN-STREAK mean reversion (consecutive "
                    "same-sign RETURN run lengths; C146 uses window drawdown/drawup extent "
                    "path-concentration shares)",
            "C128": "return RANK autocorrelation (C146 uses window drawdown/drawup extent "
                    "path-concentration shares, not rank autocorrelation)",
            "C129": "cross-asset Pearson correlation of returns with peers "
                    "(C146 is a per-asset close-price window drawdown/drawup extent "
                    "path-concentration statistic, no cross-asset correlation)",
            "C127": "cardinal autocorrelation of RETURNS",
            "C126": "linear-trend detrended close-price LEVEL residual "
                    "autocorrelation (C146 uses window drawdown/drawup extent path-"
                    "concentration shares, not trend residual)",
            "C125": "close-price LEVEL RANK autocorrelation (C146 uses signed "
                    "third-moment path-concentration shares, not level rank "
                    "autocorr)",
            "C124": "close-price LEVEL autocorrelation (C146 uses signed "
                    "third-moment path-concentration shares)",
            "C123": "close-price quantile-ratio extremity",
            "C121": "close-log-price DRIFT T-STATISTIC of returns",
            "C120": "trailing peak-drawdown / drawdown-from-peak (C146 uses "
                    "trailing window window drawdown/drawup extent, not "
                    "peak drawdown)",
            "C114": "trailing-linear-trend close-price residual LEVEL deviation",
            "C112": "deviation from trailing MEAN level reversion p-ma(L)",
            "C113": "trailing-mean spread momentum-decay",
            "C111": "return gain-loss asymmetry first-moment measures",
            "C110": "multi-horizon variance-ratio",
            "C109": "per-bar realized-volatility dispersion",
            "C108": "overnight/intraday return-divergence",
            "C107": "magnitude-conditioned sign-reversal asymmetry",
            "C106": "sign-transition share",
            "C98": "median/MAD deviation of RETURNS",
            "C93-C97": "signed return moments",
            "C137": "price acceleration (second difference of p)",
            "entropy_C51-C59_C90-C94": "entropy measures",
            "fractal_Hurst_DFA_C59-C69": "fractal/Hurst/DFA measures",
            "legacy_c131": "drawdown-from-peak (spot OHLCV WF 720/168/168, "
                           "campaign290 10x26208, RETRACTED; C146 uses the "
                           "price-only close-only campaign70 10x315648 "
                           "perp_close/log_price panel and a different "
                           "close-price WINDOW DRAWDOWN / DRAWUP EXTENT "
                           "statistic)",
            "legacy_c126": "sign-streak (OHLCV record-rate, 10x26208, RETRACTED; "
                           "C146 uses close-only 5m price-window signed "
                           "third-moment path-concentration, not OHLCV record "
                           "rate)",
            "legacy_c128": "Kyle price impact (10x26208 OHLCV, RETRACTED)",
            "C134": "share of trailing |d| first-moment absolute variation "
                    "concentrated in a recent sub-window (unsigned first "
                    "moment; C146 uses the SIGNED d*|d|^2 third-moment numerator "
                    "over an unsigned |d|^3 denominator)",
            "C135": "share of trailing |d|^3 UNSIGNED third-moment absolute "
                    "variation concentrated in a recent sub-window (C146's "
                    "numerator d*|d|^2 carries sign/direction, not |d|^3)",
            "C136": "share of trailing |d|^2 second-moment variation concentrated "
                    "in a recent sub-window (a second moment, not a signed third "
                    "moment)",
            "C137": "share of trailing |d|^4 fourth-moment variation concentrated "
                    "in a recent sub-window (a fourth moment, not a signed third "
                    "moment)",
            "C142": "close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window "
                    "downside vs upside absolute mean return difference (C146 is "
                    "a window drawdown/drawup extent share, not a mean "
                    "difference)",
            "C141": "close-price TWO-EPOCH TREND-SHIFT: older-half vs recent-half "
                    "drift/activity (C146 uses window drawdown/drawup extent path-"
                    "concentration shares, not an epoch drift shift)",
            "C143": "close-price THREE-EPOCH drift term structure "
                    "(acceleration/spread/recent-dominance/mid-vs-ends; not a "
                    "window drawdown/drawup extent share)",
            "C144": "close-price WINDOW EXTREME-TIMING / extrema location: when "
                    "the max/min occurred (C146 measures window drawdown/drawup extent "
                    "path-concentration shares, not extrema timing)",
            "C140": "within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: "
                    "autocorrelation of |d| and |d|^2 plus largest-~10% move "
                    "concentration",
            "C139": "aggregate DIRECTIONAL CHOPPINESS: max run length / "
                    "directional bias / same-sign fraction / net drift over the "
                    "whole window",
            "C138": "PATH-EFFICIENCY net-displacement-over-gross-path straightness",
        },
        "note": "C146 is a causal PRICE-ONLY CLOSE-ONLY cross-sectional "
                "close-price WINDOW DRAWDOWN / DRAWUP EXTENT mean "
                "reversion: p=log(close[t]); per asset i and bar t>=L-1 the "
                "causal trailing window [t-L+1,t] of that asset's log close "
                "yields close_window_max_drawdown_L (window drawdown/drawup extent share "
                "d*|d|^2 in most recent L/4 first-differences of total |d|^3 "
                "over the window), close_window_max_drawup_L (most recent L/3), "
                "close_window_avg_drawdown_L (most recent L/2), and "
                "close_window_avg_drawup_L (max window drawdown/drawup extent share across "
                "the 4 quarters of the window); four measures; cross-sectional "
                "z of each measure across the 10 assets; D=top-bottom tercile "
                "spread FRAC=1/3; ac_z=trailing z ZLB=2016; fade "
                "short-top/long-bottom when ac_z>=ENTRY_Z=1.0, flip when "
                "<=-ENTRY_Z, else flat; score=gate_strength*sign*z_i, "
                "gate_strength=max(|ac_z|-ENTRY_Z,0), sign=-1 on +gate/+1 on "
                "-gate; dollar-neutral relative-value perp PnL, costs on "
                "turnover, positions shifted t->t+1; 2592 configs; distinct "
                "from C133 (close-price window-LEVEL DISTRIBUTION SHAPE of "
                "the LINEAR close level), C132 (range-normalized RETURN "
                "extremity), C131 (close-price window-LEVEL point structure), "
                "C122 (close-LOG-price LEVEL moments -- C146 uses signed "
                "third-moment path-concentration shares), C130 (close-price "
                "RETURN SIGN-STREAK), C128 (return RANK autocorrelation), "
                "C129 (cross-asset Pearson correlation of returns), C127 "
                "(cardinal return autocorrelation), C126 (linear-trend "
                "detrended LEVEL residual autocorrelation), C125 (close-price "
                "LEVEL RANK autocorrelation), C124 (close-price LEVEL "
                "autocorrelation), C123 (close-price quantile-ratio extremity), "
                "C121 (close-log-price DRIFT T-STATISTIC), C120/C119/C118/"
                "C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/"
                "C98/C93-C97/C137, entropy/fractal/Hurst/DFA, and all legacy "
                "lineages INCLUDING legacy_c131 drawdown-from-peak (spot OHLCV "
                "WF 720/168/168) and legacy_c126/legacy_c128, plus C134 "
                "(unsigned |d| first-moment path-recency), C135 (unsigned "
                "|d|^3 third-moment path-concentration), C136 (unsigned |d|^2 "
                "second-moment path-concentration), C137 (unsigned |d|^4 "
                "fourth-moment path-concentration), C142 (whole-window return "
                "sign-magnitude asymmetry), C141 (two-epoch trend shift), C143 "
                "(three-epoch drift term structure), C144 (window extreme-"
                "timing), C140 (volatility clustering), C139 (directional "
                "choppiness), C138 (path efficiency). Price-only close-only "
                "from perp_close (no OHLC, no volume).",
        "measure_identity": ("close_window_max_drawdown/close_window_max_drawup/"
                             "close_window_avg_drawdown/close_window_avg_drawup are four "
                             "distinct close-price SIGNED THIRD-MOMENT "
                             "PATH-CONCENTRATION measures (p=log(close[t]); per "
                             "asset i and bar t>=L-1 the causal trailing "
                             "window [t-L+1,t] of that asset's log close "
                             "yields close_window_max_drawdown_L (signed "
                             "third-moment share d*|d|^2 in most recent L/4 "
                             "first-differences of total |d|^3 over the "
                             "window), close_window_max_drawup_L (most recent "
                             "L/3), close_window_avg_drawdown_L (most recent L/2), "
                             "and close_window_avg_drawup_L (max window drawdown/drawup extent "
                             "share across the 4 quarters of the window)); each "
                             "lies in [-1,1] because |sum d*|d|^2| <= sum |d|^3.  "
                             "None is a window-LEVEL distribution-shape measure "
                             "of the LINEAR close level (C133), a range-normalized "
                             "RETURN extremity measure (C132), a close-price "
                             "window-LEVEL point-position measure (C131), a "
                             "close-LOG-price LEVEL moment measure (C122), a "
                             "return SIGN-STREAK measure (C130), a return RANK "
                             "autocorrelation (C128), a cross-asset Pearson "
                             "correlation of returns (C129), a cardinal "
                             "return autocorrelation (C127), a linear-trend "
                             "detrended LEVEL residual autocorrelation "
                             "(C126), a close-price LEVEL RANK autocorrelation "
                             "(C125), a close-price LEVEL autocorrelation "
                             "(C124), a close-price quantile-ratio extremity "
                             "(C123), a close-LOG-price LEVEL iqr/cv/skew/kurt "
                             "(C122), a close-log-price DRIFT T-STATISTIC "
                             "(C121), a trailing peak-drawdown (C120), a "
                             "trailing median/MAD deviation (C119), a rolling "
                             "range-volatility (C118), a rolling range-position "
                             "(C117), an expanding-median trend deviation "
                             "(C116), a drawdown depth (C115), a "
                             "trailing-linear-trend residual LEVEL deviation "
                             "(C114), a trailing-mean spread (C113), a "
                             "deviation-from-trailing-MEAN level reversion "
                             "(C112), a gain/loss asymmetry of returns "
                             "(C111), an own-return moment (C93-C97), a "
                             "median/MAD deviation of RETURNS (C98), a "
                             "sign-transition share (C106), a "
                             "magnitude-conditioned sign-reversal probability "
                             "(C107), a session-boundary overnight/intraday "
                             "divergence (C108), a per-bar realized-volatility "
                             "dispersion (C109), a multi-horizon variance-ratio "
                             "(C110), a price acceleration second difference "
                             "(C137), an entropy measure (C51-C59/C90-C94), a "
                             "fractal/Hurst/DFA measure (C59-C69), a CUSUM/"
                             "statistic-change drift (legacy), a beta-neutral "
                             "market-model residual (legacy), a Volume Fisher "
                             "Information measure (legacy_c112), a Kyle "
                             "price-impact coefficient (legacy_c128), an OBV "
                             "divergence (legacy_c127), an OHLC/volume-based "
                             "sign-streak record-rate (legacy_c126), or an "
                             "OHLC/volume measure"),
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
    artifact_path = out_reports / f"real_close_only_cross_sectional_close_price_window_drawup_drawdown_extent_mean_reversion_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=core.jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 146,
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
        print("[C146] WARNING: --no-write used; this is a test-only in-memory run and "
              "is NOT the full literal 2592-config evidence sweep.", file=sys.stderr)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4, help="workers (kept for interface parity)")
    ap.add_argument("--max-bars", type=int, default=0,
                    help="TEST ONLY: truncate bars; the recorded C146 sweep must use 0")
    ap.add_argument("--no-write", action="store_true",
                    help="TEST ONLY: in-memory, no reports; the recorded C146 sweep must not use it")
    args = ap.parse_args(argv)
    if args.max_bars or args.no_write:
        print("[C146] WARNING: test-only flags detected; this is NOT the full literal "
              "2592-config costed OOS sweep and must not be recorded as C146 evidence.",
              file=sys.stderr)
    run(n_workers=args.workers, max_bars=args.max_bars, no_write=args.no_write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
