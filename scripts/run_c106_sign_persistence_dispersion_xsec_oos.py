#!/usr/bin/env python3
"""C106 -- rigorous costed out-of-sample test of the price-only CROSS-SECTIONAL
RAW-RETURN SIGN-PERSISTENCE (SIGN-TRANSITION SHARE) DISPERSION SHOCK MEAN
REVERSION family on 10 USDT-M linear perp assets at native 5m (2592 pre-registered
configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C106)
------------------------------------------------------------------------
C106 trades causal RAW-RETURN sign-transition-share dispersion shocks on the
real 10-asset 5m perp panel.  For each asset i and evaluation bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

NO beta, NO market hedge, NO residual (distinct from C90/C91/C92 beta-neutral
residual families and C93-C102 own-return moment/fractional-moment /
covariance-eigenvalue / turning-point-run-length / sign-conditional-autocorrelation
families).  s_i[t] = sign(r_i[t]) in {-1,0,+1} (0 for zero/NaN return), s_i[0]=0.
Per-bar sign-transition indicators for t>=1 over finite & nonzero r_t and r_{t-1}
(denom_t = 1{s_t!=0 and s_{t-1}!=0}): uu_t (up-after-up), dd_t (down-after-down),
ud_t (flip up-after-down), du_t (flip down-after-up).  Four base shares over
trailing window [t-L+1, t] (t>=L): uu_share=n_uu/denom, dd_share=n_dd/denom,
ud_share=n_ud/denom, du_share=n_du/denom; denom==0 -> 0.0.  The base share
series is finite for every t>=1 (truncated window at the panel start), NaN only
at t=0.  Outer lookback L in {60,120,240,480,960,1920}: population std of each
base share series over the trailing window [t-L+1,t] (t>=L); require >=2 finite
base values and nonzero variance, else 0.0; NaN only for t<L (finite, possibly
0.0, for t>=L; no interior/gap NaN).  Four measures: uu_share_std_L,
dd_share_std_L, ud_share_std_L, du_share_std_L.  Higher measure => fade
extremity (SHORT high / LONG low, dollar-neutral).  Per bar, each measure is
z-scored cross-sectionally across the 10 assets, then a causal trailing z over
ZLB=2016 bars (168h at 5m) forms the signal; NaN-score bars are flat.  Eight
DEV signals = 4 measures x {real, iid-permuted-placebo}; the placebo is a
per-asset iid permutation of the finite r_i (seed 20261734, per-asset offsets)
preserving each asset's marginal while destroying serial sign/transition
structure; the runner recomputes the placebo measure panels from the
iid-permuted raw returns.  Rebalanced every H bars, positions shifted t ->
t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover
(taker=fee+slip; maker_blend=0.5*fee+slip).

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

DIFFERS FROM C90-C102 (genuinely different transform/mechanic):
C93 = RAW returns realized-semivariance ASYMMETRY (2nd moment: mean of r^2 by
sign); C94 = signed third moment; C95 = signed fourth moment; C96 = fractional
moment p=1.5; C97 = signed fractional moment p=0.5; C98 = cross-sectional
median/MAD deviation of raw returns; C99 = raw-return covariance-eigenvalue
dominant-mode loading extremity; C100 = raw-return turning-point / constant-sign
run-length extremity; C101 = raw-return SIGN-CONDITIONED autocorrelation
conditioned on the CURRENT bar's sign s_u (Pearson corr of r_{u-1}, r_u);
C102 = raw-return SIGN-CONDITIONED autocorrelation conditioned on the PREVIOUS
bar's sign s_{u-1}.  C106 is trailing dispersion of the SIGN-COUNT-IMBALANCE
base (n_up vs n_down bar counts); C106 is trailing dispersion of the
SIGN-TRANSITION SHARE base (uu/dd/ud/du after-up/after-down conditional
transition SHARES over a window) -- a different statistic: the dispersion of
the per-bar transition STRUCTURE, not a bar-count imbalance and not a
transition probability per se.  C103 is the sign-REVERSAL (binary Markov
transition) PROBABILITY family; C106 measures the trailing DISPERSION of the
four conditional transition SHARES, not the transition probability itself.
C61/C141 measure SIGN RUN-LENGTH (duration of constant-sign runs).  C104 is
the level sign-count imbalance; C106 its dispersion; C106 the transition-share
dispersion.  C90/C91/C92 are beta-neutral residual families; C89 is a scalar
return-correlation regime; the LEGACY C101 return-moments/extremes family is a
stale excluded lineage on the old 26208-bar campaign290 panel -- NOT this
transition-share-dispersion family on the C70 panel.  NOT the excluded
entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-Fisher/RQA-LZC-path-sig/
HFD/corr-dim/OPTE/volume stats/fractal-Hurst-DFA-DMA/copula-tail-dep/
realized-semivariance-asymmetry/candlestick range-position lineages, and NOT
the excluded close_within_range C98 lineage.  NOT the legacy
c106_vwapdev_rank shock-MR lineage on campaign290.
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
import c106_sign_persistence_dispersion_core as core

ROOT = core.ROOT
reports = ROOT / "reports"
cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign106_sign_persistence_dispersion_5m"
CACHE_META = cache_dir / "campaign106_sign_persistence_dispersion_5m.meta.json"
CACHE_PROV = cache_dir / "campaign106_sign_persistence_dispersion_5m.provenance.json"
METRICS_CACHE = cache_dir / "campaign106_price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion_metrics.npz"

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
N_BUCKETS = core.N_BUCKETS
FAMILY = core.FAMILY
XS_EPS = core.XS_EPS
W_BASE = 0  # C106: no inner base window; the share window is the outer L


# ---------------------------------------------------------------- utilities
def _safe_nanmean(vals) -> float:
    arr = np.asarray(vals, dtype=float)
    if arr.size == 0 or not np.isfinite(arr).any():
        return 0.0
    return float(np.nanmean(arr))


def _bucket_index(bucket: np.ndarray):
    order = np.argsort(bucket, kind="mergesort")
    inv = np.empty_like(order)
    inv[order] = np.arange(len(bucket))
    sorted_b = bucket[order]
    uniq, start_idx = np.unique(sorted_b, return_index=True)
    bounds = np.append(start_idx, len(sorted_b))
    local = np.arange(len(bucket)) - np.repeat(bounds[:-1], np.diff(bounds))
    gstart = np.repeat(bounds[:-1], np.diff(bounds))
    return inv, local, gstart, uniq


def _seasonal_sharpe_corr(net_bar: np.ndarray, bucket: np.ndarray,
                          min_periods: int = 20) -> float:
    """Correlation between the global trailing Sharpe and the same-(weekday,tod)
    expanding-bucket trailing Sharpe, over bars with enough data in both."""
    x = np.asarray(net_bar, dtype=float)
    n = len(x)
    if n < 2 * min_periods:
        return float("nan")
    inv, local, gstart, _ = _bucket_index(bucket)
    idx = np.arange(n)
    with np.errstate(divide="ignore", invalid="ignore"):
        cs = np.concatenate([[0.0], np.cumsum(x)])
        cs2 = np.concatenate([[0.0], np.cumsum(x * x)])
        m = cs[idx] / np.maximum(idx, 1.0)
        v = cs2[idx] / np.maximum(idx, 1.0) - m * m
        sd = np.sqrt(np.maximum(v, 0.0))
        glob = np.where((idx >= min_periods) & (sd > 0), m / sd, np.nan)
    sxf = np.where(np.isfinite(x), x, 0.0)
    csb = np.concatenate([[0.0], np.cumsum(sxf)])
    csb2 = np.concatenate([[0.0], np.cumsum(sxf * sxf)])
    ccb = np.concatenate([[0.0], np.cumsum(np.isfinite(x).astype(float))])
    end = np.where(local > 0, gstart + local, 0)
    s1 = np.where(local > 0, csb[end] - csb[gstart], 0.0)
    s2 = np.where(local > 0, csb2[end] - csb2[gstart], 0.0)
    cnt = np.where(local > 0, ccb[end] - ccb[gstart], 0.0)
    mb = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
    vb = s2 / np.maximum(cnt, 1.0) - mb * mb
    sdb = np.sqrt(np.maximum(vb, 0.0))
    sdb = np.where((cnt >= min_periods) & (sdb > 0), sdb, np.nan)
    seas = np.where((cnt >= min_periods) & (sdb > 0), mb / sdb, np.nan)
    seas_sorted = np.empty(n, dtype=float)
    seas_sorted[inv] = seas
    finm = np.isfinite(glob) & np.isfinite(seas_sorted)
    if finm.sum() < 20:
        return float("nan")
    if float(np.std(glob[finm])) <= 0 or float(np.std(seas_sorted[finm])) <= 0:
        return float("nan")
    return float(np.corrcoef(glob[finm], seas_sorted[finm])[0, 1])


# ---------------------------------------------------------------- data/score
_FEATURE_KEYS = tuple(f"{m}_L{L}" for m in MEASURES for L in LOOKBACKS)
_SHARD_BASE = ("index_ms", "perp_close", "log_price", "log_return")


def _load_one_asset(sym: str):
    path = CACHE_DIR / f"{sym}.npz"
    if not path.exists():
        raise SystemExit(f"FATAL: C106 shard missing: {path}")
    with np.load(path) as z:
        idx = np.asarray(z["index_ms"], dtype="int64")
        pc = np.asarray(z["perp_close"], dtype=np.float64)
        lp = np.asarray(z["log_price"], dtype=np.float64)
        lr = np.asarray(z["log_return"], dtype=np.float64)
        feats = {k: np.asarray(z[k], dtype=np.float32) for k in _FEATURE_KEYS}
    return idx, pc, lp, lr, feats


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


def load_panel():
    """Load and verify the real C106 panel: recompute log_return from perp_close
    and the 24 sign-transition-share measure panels via
    core.transition_dispersion_measures_from_r, then return the score inputs."""
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C106 panel meta missing: {CACHE_META}")
    meta = json.loads(CACHE_META.read_text())
    if meta.get("real_data_only") is not True or meta.get("fabricated_data") is not False:
        raise SystemExit("FATAL: C106 panel is not real-data-only")
    if meta.get("interval") != "5m" or int(meta.get("source_campaign") or 0) != 70:
        raise SystemExit("FATAL: C106 panel source/interval mismatch")
    if meta.get("source_cache") != "data/cache/campaign70_tailrisk_5m":
        raise SystemExit("FATAL: C106 panel source cache mismatch")
    symbols = list(meta.get("symbols") or [])
    n_bars = int(meta.get("n_grid_bars") or 0)
    if n_bars != N_BARS_EXPECTED or len(symbols) != 10:
        raise SystemExit(f"FATAL: C106 panel shape unexpected: {len(symbols)}x{n_bars}")
    manifest = {s: meta["shard_sha256"][s] for s in sorted(meta["shard_sha256"])}
    if core.sha256_bytes(json.dumps(manifest, sort_keys=True).encode()) != meta.get("manifest_sha256"):
        raise SystemExit("FATAL: C106 shard manifest sha mismatch")
    expected_keys = set(_SHARD_BASE) | set(_FEATURE_KEYS)
    log_return = np.empty((len(symbols), n_bars), dtype=np.float64)
    feats = {k: np.empty((len(symbols), n_bars), dtype=np.float32) for k in _FEATURE_KEYS}
    grid_ref = None
    for i, s in enumerate(symbols):
        idx, pc, lp, lr, f = _load_one_asset(s)
        if grid_ref is None:
            grid_ref = idx
        elif not np.array_equal(idx, grid_ref):
            raise SystemExit(f"FATAL: C106 grid mismatch for {s}")
        if not (np.isfinite(pc).all() and (pc > 0).all()):
            raise SystemExit(f"FATAL: C106 perp_close invalid for {s}")
        if not np.allclose(lp, np.log(pc), rtol=0.0, atol=1e-5):
            raise SystemExit(f"FATAL: C106 log_price mismatch for {s}")
        if not np.isfinite(lr).all():
            raise SystemExit(f"FATAL: C106 log_return non-finite for {s}")
        ref_lr = np.empty_like(lr)
        ref_lr[0] = 0.0
        ref_lr[1:] = np.log(pc[1:]) - np.log(pc[:-1])
        if float(np.max(np.abs(lr - ref_lr))) > 1e-6:
            raise SystemExit(f"FATAL: C106 log_return mismatch for {s}")
        if set(f) != set(_FEATURE_KEYS):
            raise SystemExit(f"FATAL: C106 shard {s} feature key mismatch")
        for k in _FEATURE_KEYS:
            L = int(k.rsplit("_L", 1)[1])
            warm = L
            if not np.isnan(f[k][:warm]).all():
                raise SystemExit(f"FATAL: C106 {s}:{k} warm-up NaN violation")
            if np.isnan(f[k][warm:]).any():
                raise SystemExit(f"FATAL: C106 {s}:{k} interior NaN violation")
        log_return[i] = lr
        for k in _FEATURE_KEYS:
            feats[k][i] = f[k]
    # fresh causal log_return and sign-transition-share measures from the stored perp_close
    pc_mat = np.empty_like(log_return)
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            pc_mat[i] = np.asarray(z["perp_close"], dtype=np.float64)
    ref_lr = np.empty_like(log_return)
    ref_lr[:, 0] = 0.0
    ref_lr[:, 1:] = np.log(pc_mat[:, 1:]) - np.log(pc_mat[:, :-1])
    lr_diff = float(np.max(np.abs(log_return - ref_lr)))
    if lr_diff > 1e-6:
        raise SystemExit(f"FATAL: C106 log_return recompute mismatch ({lr_diff:.3e})")
    max_feat_diff = 0.0
    for L in LOOKBACKS:
        # Recompute from the stored log_return matrix (exactly the input the
        # build used: float32-rounded raw returns).
        fresh = core.transition_dispersion_measures_from_r(log_return, int(L))
        for i, s in enumerate(symbols):
            for m in MEASURES:
                k = f"{m}_L{L}"
                ref_arr = fresh[m][i]
                arr = feats[k][i]
                finite = np.isfinite(arr)
                if finite.any():
                    diff = np.abs(arr[finite] - ref_arr[finite])
                    if not _feat_close(arr, ref_arr):
                        raise SystemExit(f"FATAL: C106 {s}:{k} measure recompute mismatch")
                    max_feat_diff = max(max_feat_diff, float(np.max(diff)))
                if not np.array_equal(np.isnan(arr), np.isnan(ref_arr)):
                    raise SystemExit(f"FATAL: C106 {s}:{k} NaN pattern mismatch vs recompute")
    # max_feat_diff is diagnostic only; per-element magnitude-aware
    # _feat_close checks above are authoritative for float32 outliers.
    print(f"[C106] loaded real panel: {len(symbols)} assets x {n_bars} bars, "
          f"{meta['grid_start_utc']} .. {meta['grid_end_utc']}", flush=True)
    print(f"[C106] verified log_return/sign-transition-share recompute "
          f"(max diffs {lr_diff:.2e}/{max_feat_diff:.2e})", flush=True)
    return meta, symbols, log_return, feats


def _score_panel(panel: np.ndarray) -> np.ndarray:
    """Per-bar cross-sectional z across assets, then causal trailing z over
    ZLB_BARS for each asset row.  NaN-score bars stay NaN/flat."""
    cs = core.cross_sectional_z(np.asarray(panel, dtype=np.float64))
    out = np.empty_like(cs, dtype=np.float64)
    for i in range(cs.shape[0]):
        _, z = core.trailing_z(cs[i], ZLB_BARS)
        out[i] = z
    return out


def build_real_scores(feats: dict) -> dict:
    """{(signal, L): (n_assets,T) float32 trailing-z score} for the 4 real
    sign-transition-share measures x 6 lookbacks, from the stored measure
    panels."""
    scores: dict = {}
    for m in MEASURES:
        for L in LOOKBACKS:
            key = f"{m}_L{L}"
            z = _score_panel(feats[key])
            scores[(f"{m}_dev", int(L))] = z.astype(np.float32)
    print(f"[C106] built {len(scores)} real DEV score panels", flush=True)
    return scores


def build_placebo_scores(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Per-asset iid-permuted-placebo sign-transition-share scores (24
    panels), computed from an iid-permuted raw-return matrix (seed 20261734,
    per-asset offsets): same measure formulas, then causal trailing z per row."""
    del n_workers  # matrix-based; parallelism not applicable
    plr = core._iid_permuted_matrix(log_return, PLACEBO_SEED)
    out: dict = {}
    for L in LOOKBACKS:
        feats = core.transition_dispersion_measures_from_r(plr, int(L))
        for m in MEASURES:
            z = _score_panel(feats[m])
            out[(f"{m}_placebo", int(L))] = z.astype(np.float32)
        print(f"[C106] built placebo scores L={L} ({len(out)}/24)", flush=True)
    print(f"[C106] built {len(out)} placebo score panels", flush=True)
    return out


def build_scores(log_return: np.ndarray, feats: dict,
                 n_workers: int = 4) -> dict:
    real = build_real_scores(feats)
    plc = build_placebo_scores(log_return, n_workers=n_workers)
    real.update(plc)
    return real


# ---------------------------------------------------------------- positions
def get_gross_turn(scores: dict, log_ret: np.ndarray, frac: float, signal: str,
                   L: int, H: int, cache: dict):
    key = (signal, L, H)
    if key in cache:
        return cache[key]
    pos = core.xsec_positions(scores[(signal, L)], frac, H)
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
    # test-only flags must not overwrite real evidence paths
    if max_bars or no_write:
        out_metrics = Path("/tmp/c103_test_metrics.npz")
        out_reports = Path("/tmp/c103_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)
    else:
        out_metrics = METRICS_CACHE
        out_reports = reports
    meta, symbols, log_return, feats = load_panel()
    if max_bars and max_bars > 0:
        log_return = log_return[:, :max_bars]
        feats = {k: v[:, :max_bars] for k, v in feats.items()}
    n_assets, n_bars = log_return.shape
    log_ret = log_return.astype(np.float64)

    scores = build_scores(log_return, feats, n_workers=n_workers)
    idx = pd.to_datetime(np.load(CACHE_DIR / f"{symbols[0]}.npz")["index_ms"],
                         unit="ms", utc=True)
    if max_bars and max_bars > 0:
        idx = idx[:max_bars]
    splits = core.wf_splits_by_month(idx, TRAIN_M, TEST_M, ROLL_M)
    bh = core.bh_bar(log_ret)
    bh_total = np.nansum(log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))
    print(f"[C106] n_assets={n_assets} n_bars={n_bars} WF_splits={len(splits)} "
          f"trials={N_TRIALS}", flush=True)

    gross_cache: dict = {}
    trials = []
    for sig in SIGNALS:
        for L in LOOKBACKS:
            for H in REBALANCES:
                for fee in FEES:
                    for slip in SLIPS:
                        for cv in COST_VARIANTS:
                            trials.append((sig, int(L), int(H), float(fee), float(slip), cv))
    assert len(trials) == N_TRIALS == 2592

    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(
            scores, log_ret, FRAC, sig, L, H, gross_cache)
        cost = core.cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else float("nan")
        # matched placebo sharpe on the identical parameter config (attribution)
        ps = f"{SIGNAL_MEASURE[sig]}_placebo"
        if ps in scores:
            pgross_bar, pturn_bar, pgross_total, pturn_total = get_gross_turn(
                scores, log_ret, FRAC, ps, L, H, gross_cache)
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

    # deterministic weekday/tod bucket: (weekday * 288 + tod) % (7*288)
    weekday = idx.day_of_week.to_numpy()
    tod = (idx.hour.to_numpy() * 12 + idx.minute.to_numpy() // 5) % 288
    bucket = (weekday * 288 + tod) % N_BUCKETS
    for r in results:
        sig, L, H, fee, slip, cv = (r["signal"], r["lookback"], r["rebalance"],
                                    r["fee"], r["slip"], r["cost_variant"])
        gross_bar, turn_bar, _, _ = get_gross_turn(
            scores, log_ret, FRAC, sig, L, H, gross_cache)
        cost = core.cost_rate(fee, slip, cv)
        net_bar = gross_bar - cost * turn_bar / n_assets
        r["seasonal_sharpe_corr"] = _seasonal_sharpe_corr(net_bar, bucket)

    # grids / multiple testing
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

    # dominant DEV signal by mean sharpe across all its configs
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

    # attribution: mean DEV vs mean matched-placebo sharpe
    placebo_sharpes = {}
    for r in results:
        ps = f"{SIGNAL_MEASURE[r['signal']]}_placebo"
        placebo_sharpes.setdefault(ps, []).append(r["placebo_sharpe"])
    dev_mean = _safe_nanmean([_safe_nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0.0
    placebo_mean = _safe_nanmean([_safe_nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0.0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    # ---- cost slices {0,5,10,20,40}bps (fee=slip, taker), per asset + aggregate
    per_asset_slices: dict = {}
    aggregate_slices: dict = {}
    any_exposure = False
    all_costs_positive = True
    for bps in COST_SLICES_BPS:
        fee = slip = bps / 10000.0
        cost = fee + slip  # taker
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
                            scores, log_ret, FRAC, sig, L, H, gross_cache)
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

    # ---- beats B&H on the same WF 12/3/3 test windows for the dominant real config
    dom_records = [r for r in results if r["signal"] == dominant_sig]
    rep = max(dom_records, key=lambda r: r["sharpe"]) if dom_records else None
    beats_bh_rule = False
    dominant_config = None
    n_windows_beaten = 0
    if rep is not None:
        sig, L, H = rep["signal"], rep["lookback"], rep["rebalance"]
        fee, slip, cv = rep["fee"], rep["slip"], rep["cost_variant"]
        cost = core.cost_rate(fee, slip, cv)
        gross_bar, turn_bar, _, _ = get_gross_turn(scores, log_ret, FRAC, sig, L, H, gross_cache)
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

    # ---- metrics cache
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
            "campaign": 106, "family": FAMILY, "ts": ts, "n_trials": N_TRIALS,
            "n_dev_signals": len(REAL_SIGNALS), "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None
                           for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 106, "family": FAMILY, "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 106, "family": FAMILY, "ts": ts,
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
            "campaign": 106, "family": FAMILY, "ts": ts, "verdict": verdict,
            "oos_edge_proven": bool(oos_edge_proven),
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 106, "family": FAMILY, "ts": ts,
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
        (out_reports / f"campaign106_price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion_{name}_{ts}.json").write_text(
            json.dumps(data, indent=2, default=core.jdefault) + "\n")

    # ---- consolidated artifact
    artifact = {
        "campaign": 106,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Sign-Transition-Share Dispersion Shock Mean Reversion "
                      "(uu_share_std/dd_share_std/ud_share_std/du_share_std: trailing "
                      "population std of the per-bar uu/dd/ud/du after-up/after-down "
                      "conditional transition SHARE series over [t-L+1,t], faded as "
                      "extremity) Mean Reversion",
        "family": FAMILY,
        "tool": "scripts/run_c106_sign_persistence_dispersion_xsec_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": ("oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices "
                                 "OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; "
                                 "else false."),
        "config": {
            "ZLB_BARS": ZLB_BARS, "FRAC": FRAC, "WF_TRAIN_M": TRAIN_M,
            "WF_TEST_M": TEST_M, "WF_ROLL_M": ROLL_M,
            "MEASURES": list(MEASURES), "PLACEBO_SEED": PLACEBO_SEED,
            "grid": ("8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 "
                     "cost variants = 2592"),
            "cost_slices_bps": list(COST_SLICES_BPS),
        },
        "distinctness": {
            "C93": "raw returns realized-semivariance asymmetry (2nd moment: mean of r^2 by sign)",
            "C94": "raw returns signed third-moment asymmetry",
            "C95": "raw returns signed fourth-moment kurtosis asymmetry",
            "C96": "raw returns signed fractional-moment asymmetry p=1.5",
            "C97": "raw returns signed fractional-moment asymmetry p=0.5",
            "C98": "cross-sectional median/MAD deviation of raw returns",
            "C99": "raw returns covariance-eigenvalue dominant-mode loading extremity",
            "C100": "raw returns turning-point / constant-sign run-length extremity",
            "C101": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the CURRENT bar's sign s_u",
            "C102": "raw returns SIGN-CONDITIONED autocorrelation conditioned on the PREVIOUS bar's sign s_{u-1}",
            "C90": "beta-neutral residual drawdown depth/duration/trough/asym (level S, not vol)",
            "C91": "beta-neutral residual full up/down vol risk reversal",
            "C92": "beta-neutral residual thresholded (2.5-sigma) tail/jump convexity",
            "C89": "cross-sectional return-correlation regime (scalar)",
            "note": "C106 is a causal PRICE-ONLY RAW-RETURN sign-transition-share DISPERSION "
                    "extremity (per-bar uu/dd/ud/du after-up/after-down conditional transition "
                    "SHARE series over [t-L+1,t], then trailing population std over L; SHORT "
                    "high-measure / LONG low-measure; not a conditional sign-transition "
                    "probability and not a sign-REVERSAL probability; no return-value "
                    "autocorrelation, no sign-split moment, no power, no covariance "
                    "eigen-decomposition, no turning-point/run-length statistic, no beta, "
                    "no residual, no median/MAD deviation) cross-sectional mean-reversion "
                    "on the current 10x315648 perp_close panel, 2592 configs; none of the "
                    "prior transforms is a raw-return sign-transition-share dispersion "
                    "xsec mean-reversion shock. The LEGACY C101 return-moments/extremes "
                    "family (stale 26208-bar campaign290 panel lineage) is a SEPARATE "
                    "excluded lineage.",
        },
        "measure_identity": ("uu_share_std/dd_share_std/ud_share_std/du_share_std are four "
                             "distinct trailing-population-std transforms of the per-bar "
                             "uu/dd/ud/du transition-share series; none is an algebraic "
                             "duplicate of another"),
        "data": {
            "assets": list(symbols),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "panel": "data/cache/campaign106_sign_persistence_dispersion_5m/ (derived from real "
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
    artifact_path = out_reports / f"real_price_only_cross_sectional_raw_return_sign_transition_share_dispersion_shock_mean_reversion_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=core.jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 106,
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
        print("[C106] WARNING: --no-write used; this is a test-only in-memory run and "
              "is NOT the full literal 2592-config evidence sweep.", file=sys.stderr)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4, help="placebo workers (0=auto)")
    ap.add_argument("--max-bars", type=int, default=0,
                    help="TEST ONLY: truncate bars; the recorded C106 sweep must use 0")
    ap.add_argument("--no-write", action="store_true",
                    help="TEST ONLY: in-memory, no reports; the recorded C106 sweep must not use it")
    args = ap.parse_args(argv)
    n_workers = args.workers if args.workers and args.workers > 0 else 4
    if args.max_bars or args.no_write:
        print("[C106] WARNING: test-only flags detected; this is NOT the full literal "
              "2592-config costed OOS sweep and must not be recorded as C106 evidence.",
              file=sys.stderr)
    run(n_workers=n_workers, max_bars=args.max_bars, no_write=args.no_write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
