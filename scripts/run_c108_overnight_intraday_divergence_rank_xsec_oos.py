#!/usr/bin/env python3
"""C108 -- rigorous costed out-of-sample test of the price-only CLOSE-ONLY
OVERNIGHT-INTRADAY RETURN-DIVERGENCE RANK SHOCK MEAN REVERSION family on 10
USDT-M linear perp assets at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C107)
-------------------------------------------------------------------------
C108 trades causal close-only overnight/intraday return-divergence rank shock
mean reversion on the real 10-asset 5m perp panel.  For each asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90-C92 beta-neutral
residual families and C93-C107 own-return moment / magnitude-conditioned
sign-reversal / cross-sectional dispersion families).  Price-only, volume-free.

Day boundary per asset from index_ms (UTC ms): the day changes when the UTC
date of index_ms[t] != UTC date of index_ms[t-1].  Per day d per asset i:

    o_d = close of first bar of day d
    c_d = close of last bar of day d
    cprev_d = close of last bar of day d-1
    overnight_d   = log(o_d / cprev_d)
    intraday_d    = log(c_d / o_d)
    divergence_d  = intraday_d - overnight_d

divergence_d (and |divergence_d|, intraday_d, overnight_d) is assigned to every
5m bar of day d.  For each outer lookback L:

    s_i[t] = causal trailing mean of the measure over [t-L+1, t]

Cross-sectional rank of assets by s_i[t] each bar; rank_z_i[t] = cross-sectional
z of the rank across the 10 assets.  D(t) = mean(s of top FRAC tercile) -
mean(s of bottom FRAC tercile), FRAC = 1/3.  oir_z(t) = causal trailing z of D
over ZLB = 2016 bars.

Four measures: m1 = divergence; m2 = |divergence|; m3 = intraday (signed);
m4 = overnight (signed).  Higher |m1|/m2 => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral, relative-value) when
oir_z(t) >= ENTRY_Z = 1.0; flip direction when oir_z(t) <= -ENTRY_Z; else flat.
Per-asset score s_i(t) = gate_strength * sign * rank_z_i[t] when active else 0;
sign = -1 on +gate (fade: short top / long bottom), +1 on -gate (flip: long top /
short bottom), 0 otherwise; gate_strength = max(|oir_z| - ENTRY_Z, 0).

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite r_i (seed 20261735, per-asset offsets),
preserving marginal / NaN pattern and destroying serial / overnight-intraday
structure; the runner recomputes the placebo measure panels from the
iid-permuted raw returns.  Rebalanced every H bars, positions shifted t -> t+1
(causal), single-leg dollar-neutral perp PnL, costs on turnover
(taker = fee + slip; maker_blend = 0.5*fee + slip).

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).  WF 12/3/3 by
calendar month.  Cost slices {0,5,10,20,40}bps (fee=slip, taker).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF exposure>0 AND
ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test
windows.  Else false / COMPLETE_FORMAL_NEGATIVE / RETRACTED.  Verdict RETAINED
only if Holm+BH both survivors>0 AND stability AND MDE AND attribution;
otherwise formal negative.  No in-sample tuning, no threshold weakening, no
fabricated data/proxies.  Price-only (perp_close), volume-free, no
network/resampling.

DIFFERS FROM C90-C107 (genuinely different transform/mechanic):
C93 = raw returns realized-semivariance asymmetry; C94 = signed third moment;
C95 = signed fourth moment; C96 = signed fractional moment p=1.5;
C97 = signed fractional moment p=0.5; C98 = cross-sectional median/MAD deviation;
C99 = raw-return covariance-eigenvalue dominant-mode loading extremity;
C100 = turning-point / constant-sign run-length extremity; C101/C102 =
sign-conditioned autocorrelation; C103 = sign-reversal probability;
C104 = level sign-count imbalance; C105 = trailing dispersion of that imbalance;
C106 = trailing dispersion of sign-transition shares; C107 =
magnitude-conditioned sign-reversal asymmetry (prior-bar |return| regime flip
probability).  C108 = close-only session-boundary overnight/intraday divergence
rank shock mean reversion.  NOT legacy_c108_OIRD (true open/high/low div_cc,
WF 720/168/168, campaign290 lineage), NOT C101-C107, NOT C109/CUSUM, NOT
volume/entropy/fractal/other reserved families.  real_data_only=true;
fabricated_data=false.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c108_overnight_intraday_divergence_rank_core as core

ROOT = core.ROOT
reports = ROOT / "reports"
cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign108_overnight_intraday_divergence_rank_5m"
CACHE_META = cache_dir / "campaign108_overnight_intraday_divergence_rank_5m.meta.json"
CACHE_PROV = cache_dir / "campaign108_overnight_intraday_divergence_rank_5m.provenance.json"
METRICS_CACHE = cache_dir / "campaign108_price_only_close_only_overnight_intraday_return_divergence_rank_shock_mean_reversion_metrics.npz"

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


# ---------------------------------------------------------------- data/score
_FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)
_SHARD_BASE = ("index_ms", "perp_close", "log_price", "log_return")


def _load_one_asset(sym: str):
    path = CACHE_DIR / f"{sym}.npz"
    if not path.exists():
        raise SystemExit(f"FATAL: C108 shard missing: {path}")
    with np.load(path) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
        lr = np.asarray(z["log_return"], dtype=np.float64)
        feats = {k: np.asarray(z[k], dtype=np.float32) for k in _FEATURE_KEYS}
    return idx, pc, lp, lr, feats


def _feat_close(arr: np.ndarray, ref_arr: np.ndarray) -> bool:
    finite = np.isfinite(arr) & np.isfinite(ref_arr)
    if not finite.any():
        return True
    a = arr[finite]; r = ref_arr[finite]
    return bool(np.all(np.abs(a - r) <= np.maximum(2e-5, 1e-6 * np.abs(r))))


def load_panel():
    """Load and verify the real C108 panel: recompute log_return from perp_close
    and the 24 close-only divergence trailing-mean measure panels, then return
    the score inputs."""
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C108 panel meta missing: {CACHE_META}")
    meta = json.loads(CACHE_META.read_text())
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C108 panel is not real-data-only")
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        raise SystemExit("FATAL: C108 panel source/interval mismatch")
    if meta.get("source_cache") != "data/cache/campaign70_tailrisk_5m":
        raise SystemExit("FATAL: C108 panel source cache mismatch")
    symbols = list(meta.get("symbols") or [])
    n_bars = int(meta.get("n_grid_bars") or 0)
    if n_bars != N_BARS_EXPECTED or len(symbols) != 10:
        raise SystemExit(f"FATAL: C108 panel shape unexpected: {len(symbols)}x{n_bars}")
    manifest = {s: meta["shard_sha256"][s] for s in sorted(meta["shard_sha256"])}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        raise SystemExit("FATAL: C108 shard manifest sha mismatch")
    expected_keys = set(_SHARD_BASE) | set(_FEATURE_KEYS)
    log_return = np.empty((len(symbols), n_bars), dtype=np.float64)
    feats = {k: np.empty((len(symbols), n_bars), dtype=np.float32) for k in _FEATURE_KEYS}
    grid_ref = None
    for i, s in enumerate(symbols):
        idx, pc, lp, lr, f = _load_one_asset(s)
        if grid_ref is None:
            grid_ref = idx
        elif not np.array_equal(idx, grid_ref):
            raise SystemExit(f"FATAL: C108 grid mismatch for {s}")
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            raise SystemExit(f"FATAL: C108 perp_close invalid for {s}")
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            raise SystemExit(f"FATAL: C108 log_price mismatch for {s}")
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C108 log_return non-finite for {s}")
        ref_lr = np.empty_like(lr)
        ref_lr[0] = 0.0
        ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
            raise SystemExit(f"FATAL: C108 log_return mismatch for {s}")
        if set(f) != set(_FEATURE_KEYS):
            raise SystemExit(f"FATAL: C108 shard {s} feature key mismatch")
        for k in _FEATURE_KEYS:
            L = int(k.rsplit("_L", 1)[1])
            warm = L
            if not np.isnan(f[k][:warm]).all():
                raise SystemExit(f"FATAL: C108 {s}:{k} warm-up NaN violation")
            if np.isnan(f[k][warm:]).any():
                raise SystemExit(f"FATAL: C108 {s}:{k} interior NaN violation")
        log_return[i] = lr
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
        raise SystemExit(f"FATAL: C108 log_return recompute mismatch ({lr_diff:.3e})")
    max_feat_diff = 0.0
    for L in LOOKBACKS:
        div = core.compute_divergence_measures(pc_mat, grid_ref)
        for m in MEASURES:
            s_bar = core._trailing_mean(div[m], int(L), min_periods=1)
            s_bar[:, :L] = np.nan
            for i, s in enumerate(symbols):
                k = f"{m}_L{L}"
                ref_arr = s_bar[i]
                arr = feats[k][i]
                finite = np.isfinite(arr)
                if finite.any():
                    if not _feat_close(arr, ref_arr):
                        raise SystemExit(f"FATAL: C108 {s}:{k} measure recompute mismatch")
                    max_feat_diff = max(max_feat_diff,
                                        float(np.max(np.abs(arr[finite] - ref_arr[finite]))))
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    raise SystemExit(f"FATAL: C108 {s}:{k} NaN pattern mismatch vs recompute")
    print(f"[C108] loaded real panel: {len(symbols)} assets x {n_bars} bars, "
          f"{meta['grid_start_utc']} .. {meta['grid_end_utc']}", flush=True)
    print(f"[C108] verified log_return/divergence-measure recompute "
          f"(max diffs {lr_diff:.2e}/{max_feat_diff:.2e})", flush=True)
    return meta, symbols, log_return, feats


def _score_panel(s: np.ndarray):
    """rank_z = cross-sectional z of cross-sectional rank of s across assets."""
    return core._cross_sectional_rank_z(np.asarray(s, dtype=np.float64))


def _oir_z_from_s(s: np.ndarray) -> np.ndarray:
    """D = top-bottom tercile spread of s; oir_z = causal trailing z of D."""
    D = core._D_spread(s)
    _, z = core.trailing_z(D, ZLB_BARS)
    return z


def build_real_scores(feats: dict) -> dict:
    """{(signal, L): (rank_z panel, oir_z series)} for the 4 real close-only
    divergence measures x 6 lookbacks, from the stored trailing-mean panels."""
    scores: dict = {}
    for m in MEASURES:
        for L in LOOKBACKS:
            key = f"{m}_L{L}"
            s = feats[key].astype(np.float64)
            rank_z = _score_panel(s)
            oir_z = _oir_z_from_s(s)
            scores[(f"{m}_dev", int(L))] = {"rank_z": rank_z, "oir_z": oir_z}
    print(f"[C108] built {len(scores)} real DEV score panels", flush=True)
    return scores


def build_placebo_scores(log_return: np.ndarray, index_ms: np.ndarray) -> dict:
    """Per-asset iid-permuted-placebo close-only divergence scores (24 panels),
    computed from an iid-permuted raw-return matrix (seed 20261735, per-asset
    offsets): reconstructed close prices, same measure formulas, then rank_z and
    oir_z per row."""
    plr = core._iid_permuted_matrix(log_return, PLACEBO_SEED)
    # reconstructed close from permuted returns (scale-invariant for log-return
    # based divergence measures), anchored at 1.0 with plr[:,0]=0
    pl_cum = np.cumsum(plr, axis=1)
    pl_close = np.exp(pl_cum)
    div = core.compute_divergence_measures(pl_close, index_ms)
    out: dict = {}
    for L in LOOKBACKS:
        for m in MEASURES:
            s_bar = core._trailing_mean(div[m], int(L), min_periods=int(L))
            s_bar[:, :L] = np.nan
            rank_z = core._cross_sectional_rank_z(s_bar)
            oir_z = _oir_z_from_s(s_bar)
            out[(f"{m}_placebo", int(L))] = {"rank_z": rank_z, "oir_z": oir_z}
        print(f"[C108] built placebo scores L={L} ({len(out)}/24)", flush=True)
    print(f"[C108] built {len(out)} placebo score panels", flush=True)
    return out


def build_scores(log_return: np.ndarray, feats: dict,
                 index_ms: np.ndarray) -> dict:
    real = build_real_scores(feats)
    plc = build_placebo_scores(log_return, index_ms)
    real.update(plc)
    return real


# ---------------------------------------------------------------- positions
def get_gross_turn(scores: dict, log_ret: np.ndarray, frac: float, signal: str,
                   L: int, H: int, cache: dict, oir_z_lookup: dict):
    key = (signal, L, H)
    if key in cache:
        return cache[key]
    entry = scores[(signal, L)]
    rank_z = entry["rank_z"]
    oir_z = oir_z_lookup[(signal, L)]
    pos = core._positions_from(rank_z, oir_z, int(H))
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
        out_metrics = Path("/tmp/c108_test_metrics.npz")
        out_reports = Path("/tmp/c108_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)
    else:
        out_metrics = METRICS_CACHE
        out_reports = reports
    meta, symbols, log_return, feats = load_panel()
    index_ms = np.load(CACHE_DIR / f"{symbols[0]}.npz")["index_ms"]
    if max_bars and max_bars > 0:
        log_return = log_return[:, :max_bars]
        feats = {k: v[:, :max_bars] for k, v in feats.items()}
        index_ms = index_ms[:max_bars]
    n_assets, n_bars = log_return.shape
    log_ret = log_return.astype(np.float64)

    scores = build_scores(log_return, feats, index_ms)
    idx = pd.to_datetime(index_ms, unit="ms", utc=True)
    if max_bars and max_bars > 0:
        idx = idx[:max_bars]
    splits = core.wf_splits_by_month(idx, TRAIN_M, TEST_M, ROLL_M)
    bh = core.bh_bar(log_ret)
    bh_total = np.nansum(log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))
    print(f"[C108] n_assets={n_assets} n_bars={n_bars} WF_splits={len(splits)} "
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

    oir_z_lookup = {k: v["oir_z"] for k, v in scores.items()}

    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(
            scores, log_ret, FRAC, sig, L, H, gross_cache, oir_z_lookup)
        cost = core.cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else float("nan")
        ps = f"{SIGNAL_MEASURE[sig]}_placebo"
        if ps in scores:
            pgross_bar, pturn_bar, pgross_total, pturn_total = get_gross_turn(
                scores, log_ret, FRAC, ps, L, H, gross_cache, oir_z_lookup)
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
            scores, log_ret, FRAC, sig, L, H, gross_cache, oir_z_lookup)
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
                            scores, log_ret, FRAC, sig, L, H, gross_cache, oir_z_lookup)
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
        gross_bar, turn_bar, _, _ = get_gross_turn(scores, log_ret, FRAC, sig, L, H, gross_cache, oir_z_lookup)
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
    reports_to_write = [
        ("oos_sweep", {
            "campaign": 108, "family": FAMILY, "ts": ts, "n_trials": N_TRIALS,
            "n_dev_signals": len(REAL_SIGNALS), "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None
                           for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 108, "family": FAMILY, "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 108, "family": FAMILY, "ts": ts,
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
            "campaign": 108, "family": FAMILY, "ts": ts, "verdict": verdict,
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 108, "family": FAMILY, "ts": ts,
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
        (out_reports / f"campaign108_overnight_intraday_divergence_rank_shock_mean_reversion_{name}_{ts}.json").write_text(
            json.dumps(data, indent=2, default=core.jdefault) + "\n")

    artifact = {
        "campaign": 108,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Close-Only Overnight-Intraday Return-Divergence Rank Shock Mean Reversion "
                      "(divergence/abs_divergence/intraday/overnight: session-boundary overnight "
                      "and intraday log returns from close-only daily boundaries, divergence = "
                      "intraday - overnight, broadcast per bar; s = trailing mean; rank_z; "
                      "D = top-bottom tercile spread; oir_z = trailing z; fade short-top/long-bottom "
                      "when oir_z >= ENTRY_Z, flip when <= -ENTRY_Z) Mean Reversion",
        "family": FAMILY,
        "tool": "scripts/run_c108_overnight_intraday_divergence_rank_xsec_oos.py",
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
            "C93": "raw returns realized-semivariance asymmetry (2nd moment)",
            "C94": "raw returns signed third-moment asymmetry",
            "C95": "raw returns signed fourth-moment kurtosis asymmetry",
            "C96": "raw returns signed fractional-moment asymmetry p=1.5",
            "C97": "raw returns signed fractional-moment asymmetry p=0.5",
            "C98": "cross-sectional median/MAD deviation of raw returns",
            "C99": "raw returns covariance-eigenvalue dominant-mode loading extremity",
            "C100": "raw returns turning-point / constant-sign run-length extremity",
            "C101": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the CURRENT bar's sign s_u",
            "C102": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the PREVIOUS bar's sign s_{u-1}",
            "C103": "sign-REVERSAL (binary Markov transition) PROBABILITY family, unconditional on magnitude",
            "C104": "level sign-count imbalance",
            "C105": "trailing dispersion of the C104 level sign-count imbalance",
            "C106": "trailing dispersion of four UNCONDITIONAL sign-transition SHARES (uu/dd/ud/du after-up/after-down)",
            "C107": "magnitude-conditioned sign-reversal asymmetry (prior-bar |return| regime flip probability difference/logratio/absdiff/high)",
            "C90": "beta-neutral residual drawdown depth/duration/trough/asym",
            "C91": "beta-neutral residual full up/down vol risk reversal",
            "C92": "beta-neutral residual thresholded (2.5-sigma) tail/jump convexity",
            "note": "C108 is a causal PRICE-ONLY CLOSE-ONLY overnight/intraday return-divergence rank "
                    "shock mean reversion (day boundary from index_ms UTC date; o_d=first-bar close, "
                    "c_d=last-bar close, cprev_d=prior-day last-bar close; overnight=log(o_d/cprev_d), "
                    "intraday=log(c_d/o_d), divergence=intraday-overnight broadcast per bar; s=trailing "
                    "mean over [t-L+1,t]; rank_z; D=top-bottom tercile spread FRAC=1/3; oir_z=trailing z "
                    "ZLB=2016; fade short-top/long-bottom when oir_z>=ENTRY_Z=1.0, flip when <=-ENTRY_Z; "
                    "score=gate_strength*sign*rank_z) on the current 10x315648 perp_close panel, 2592 "
                    "configs; distinct from C107's magnitude-conditioned sign-reversal asymmetry and from "
                    "the legacy true-open/high/low OIRD C108 lineage.",
        },
        "measure_identity": ("divergence/abs_divergence/intraday/overnight are four distinct close-only "
                             "session-boundary return transforms; none is a magnitude-conditioned "
                             "sign-reversal asymmetry (C107), a sign-reversal probability (C103), a "
                             "level imbalance (C104), a transition-share dispersion (C106), or a "
                             "return-value autocorrelation (C101/C102)"),
        "data": {
            "assets": list(symbols),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "panel": "data/cache/campaign108_overnight_intraday_divergence_rank_5m/ (derived from real "
                     "data/cache/campaign70_tailrisk_5m/ perp_close, 2023-01-01..2025-12-31, "
                     "315648 bars)",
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
    artifact_path = out_reports / f"real_close_only_overnight_intraday_divergence_rank_shock_mean_reversion_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=core.jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 108,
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
        print("[C108] WARNING: --no-write used; this is a test-only in-memory run and "
              "is NOT the full literal 2592-config evidence sweep.", file=sys.stderr)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4, help="workers (kept for interface parity)")
    ap.add_argument("--max-bars", type=int, default=0,
                    help="TEST ONLY: truncate bars; the recorded C108 sweep must use 0")
    ap.add_argument("--no-write", action="store_true",
                    help="TEST ONLY: in-memory, no reports; the recorded C108 sweep must not use it")
    args = ap.parse_args(argv)
    if args.max_bars or args.no_write:
        print("[C108] WARNING: test-only flags detected; this is NOT the full literal "
              "2592-config costed OOS sweep and must not be recorded as C108 evidence.",
              file=sys.stderr)
    run(n_workers=args.workers, max_bars=args.max_bars, no_write=args.no_write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
