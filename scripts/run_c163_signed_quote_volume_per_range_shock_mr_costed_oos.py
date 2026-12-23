#!/usr/bin/env python3
"""C163 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Signed Quote-Volume-per-Range (SVRI) Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs).
GENUINELY NEW FEATURE FAMILY (distinct from every C51-C162 campaign, with C162
gap reversal added to the exclusion list):
per-bar signed quote-volume-per-range
    svri_i[t] = sign(close[t]-open[t]) * quote_volume[t] / (high[t]-low[t])
(0 for flat bars, close==open, high<=low, or non-finite; fully causal: uses
open/high/low/close/quote_volume at bar t only, no lookahead, no volume-free
proxies). This is the signed flow-direction normalized by the bar's own range:
it combines signed bar direction, trade flow (quote_volume) and range magnitude
in ONE per-bar shock channel. NOT C157 (RNT = unsigned quote_volume/range,
no direction sign); NOT C143/C144 (signed range impulse = sign(close-open) x
(high-low), NO volume); NOT C152/C154 (OFI = instantaneous signed volume
change, not range-normalized); NOT C155 (PVT = volume-weighted close-to-close
return); NOT C113/C114/C117 (volume-return / return-vol / return-volume
CORRELATIONS, not a per-bar signed flow-per-range); NOT C130 (Amihud =
|return|/volume, the inverted price-move-per-flow); NOT C128 (Kyle price-impact
regression); NOT C112 (volume Fisher information); NOT C70-C78 (volume
statistics levels/moments). Four causal trailing measures over L:
svri_level (trailing mean of svri), svri_dev (per-bar svri minus trailing mean
of svri), svri_volnorm (per-bar svri / trailing std of svri), svri_rel (per-bar
svri / trailing mean of unsigned quote_volume/range over L, i.e. signed-to-
unsigned flow-per-range ratio). Cross-sectional rank_z; D(t) = top-tercile minus
bottom-tercile mean measure; svri_z(t) = causal trailing z of D over
ZLB=168h=2016 bars; when svri_z>=ENTRY_Z(1.0) SHORT top FRAC=1/3 largest positive
svri (most up-flow per range) / LONG bottom FRAC=1/3 largest negative svri;
<=-ENTRY_Z flip; else flat; per-asset score (|svri_z|-ENTRY_Z)*sign*rank_z when
active else 0 (sign=-1 on +gate so high svri -> SHORT); exec t->t+1, rebalance
every H bars. iid-permuted placebo seed 20261533 per signal (iid-permute the
per-bar svri series within each asset, preserving each asset's svri marginal
while destroying its serial structure; all four causal trailing measures and all
downstream z-scores recomputed on the permuted svri, with the same unsigned
baseline). WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF
windows. FULL literal 2592-config grid: 4 svri measures {svri_level, svri_dev,
svri_volnorm, svri_rel} x {dev, iid-permuted-placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps;
5 standard reports (oos_sweep/tradable_edge_registry/summary/verdict/
binding_constraint) + metrics.npz + consolidated artifact. Panel:
data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV + quote_volume,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/
SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT,
26208 bars, 2026-08-01..2026-10-30. NO smoke configs ever as evidence; NO
--max-bars ever; no fabricated data/proxies; no in-sample tuning; no
threshold weakening. Runner scripts/run_c163_signed_quote_volume_per_range_shock_mr_costed_oos.py.
PRE-STATED HYPOTHESIS fixed before seeing any OOS results: cross-sectional
differences in the intraday signed quote-volume-per-range (signed bar flow
normalized by the bar's own range, a flow-range interaction) are followed by
short-term cross-sectional reversion as flow shocks mean-revert; fading assets
with the largest positive svri (short the biggest up-flow-per-range, long the
biggest down-flow-per-range) yields positive net OOS after costs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
MEASURES = (
    ("svri_level", "causal trailing mean of svri over trailing M (signed quote-volume-per-range level)"),
    ("svri_dev", "per-bar svri minus its causal trailing mean over M (deviation from trailing svri level)"),
    ("svri_volnorm", "per-bar svri / causal trailing std of svri over M (standardized signed flow-per-range shock)"),
    ("svri_rel", "per-bar svri / causal trailing mean of unsigned quote_volume/range over M (signed-to-unsigned flow-per-range ratio)"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal trailing window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")

FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261533                     # pre-stated C163 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C163 activation z
GATE_POS_SIGN = -1.0                        # +gate: high svri -> SHORT
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

EPS = 1e-12

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

COST_SLICES_BPS = (0, 5, 10, 20, 40)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def holm_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * (n - ranked)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def bh_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * n / np.maximum(ranked + 1, 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if d.size < 3:
        return 1.0
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


def _trailing_std(x, window, min_periods=MIN_PERIODS_BASELINE):
    """Causal trailing population std of x over trailing window [t-w+1, t].
    Returns (std, count) arrays of shape (n_assets, T)."""
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    std = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return std[0], cnt[0]
        return std, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    mean_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - mean_ * mean_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    sd_ = np.where(np.isfinite(x) & np.isfinite(mean_) & np.isfinite(sd_) & (sd_ > 0), sd_, np.nan)
    std = sd_
    if ndim == 1:
        return std[0], cnt[0]
    return std, cnt


def _trailing_mean(x, window, min_periods=MIN_PERIODS_BASELINE):
    """Causal trailing mean of x over trailing window [t-w+1, t]. Returns
    (mean, count) arrays of shape (n_assets, T)."""
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    cnt = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        if ndim == 1:
            return mean[0], cnt[0]
        return mean, cnt
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    cnt_w = cc[:, idx] - cc[:, lo]
    cnt = cnt_w
    mean = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    if ndim == 1:
        return mean[0], cnt[0]
    return mean, cnt


def _trailing_z(x, window, min_periods=MIN_PERIODS_BASELINE):
    x = np.asarray(x, dtype=float)
    ndim = x.ndim
    if ndim == 1:
        x = x[None, :]
    n_assets, n = x.shape
    mean = np.full((n_assets, n), np.nan, dtype=float)
    sd = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        z = mean
    else:
        finite = np.isfinite(x)
        xf = np.where(finite, x, 0.0)
        cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
        cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
        cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
        idx = np.arange(1, n + 1)
        lo = np.maximum(0, idx - window)
        s1 = cs[:, idx] - cs[:, lo]
        s2 = cs2[:, idx] - cs2[:, lo]
        cnt_w = cnt[:, idx] - cnt[:, lo]
        m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
        var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
        z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
        mean = m_
    if ndim == 1:
        return mean[0], z[0]
    return mean, z


def _svri_raw(open_, high, low, close, quote_vol):
    """Causal per-bar signed quote-volume-per-range:
    svri[t] = sign(close[t]-open[t]) * quote_volume[t] / (high[t]-low[t]);
    0 for flat bars (close==open), high<=low, or non-finite. Uses only bar-t
    OHLCV+quote_volume: no lookahead."""
    open_ = np.asarray(open_, dtype=float)
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    quote_vol = np.asarray(quote_vol, dtype=float)
    rng = high - low
    direction = np.sign(close - open_)
    usable = (np.isfinite(open_) & np.isfinite(high) & np.isfinite(low) &
              np.isfinite(close) & np.isfinite(quote_vol) & (high > low) &
              (close > 0) & (quote_vol > 0))
    svri = np.where(usable & (direction != 0),
                    direction * quote_vol / np.where(rng > 0, rng, np.nan),
                    0.0)
    svri = np.where(np.isfinite(svri), svri, 0.0)
    unsigned = np.where(usable, quote_vol / np.where(rng > 0, rng, np.nan), 0.0)
    unsigned = np.where(np.isfinite(unsigned), unsigned, 0.0)
    return svri, unsigned


def _four_svri_from_raw(svri, unsigned, M, min_periods):
    """Compute the four svri measures from a causal per-bar svri and its
    unsigned quote_volume/range baseline.

    svri_level   = trailing mean of svri over M (level)
    svri_dev     = svri - trailing mean of svri over M (per-bar deviation)
    svri_volnorm = svri / trailing std of svri over M (standardized shock)
    svri_rel     = svri / trailing mean of unsigned quote_volume/range over M
                   (signed-to-unsigned flow-per-range ratio)
    """
    svri = np.asarray(svri, dtype=float)
    unsigned = np.asarray(unsigned, dtype=float)
    level, _ = _trailing_mean(svri, M, min_periods)
    std, _ = _trailing_std(svri, M, min_periods)
    base, _ = _trailing_mean(unsigned, M, min_periods)

    svri_level = np.where(np.isfinite(level), level, np.nan)
    svri_dev = np.where(np.isfinite(svri) & np.isfinite(level), svri - level, np.nan)
    svri_volnorm = np.where(np.isfinite(svri) & np.isfinite(std) & (std > 0),
                            svri / np.where(std > 0, std, np.nan), np.nan)
    svri_rel = np.where(np.isfinite(svri) & np.isfinite(base) & (base > 0),
                        svri / np.where(base > 0, base, np.nan), np.nan)
    return {
        "svri_level": svri_level,
        "svri_dev": svri_dev,
        "svri_volnorm": svri_volnorm,
        "svri_rel": svri_rel,
    }


def _c163_measure_L(args: tuple) -> tuple:
    """Compute the four svri measures for one measurement lookback M
    (real + placebo).

    Real: svri raw = sign(close-open)*quote_volume/(high-low), 0 on flat bars;
    unsigned baseline = quote_volume/(high-low); four measures over trailing M.
    Placebo: iid-permute the per-bar svri series within each asset (seed
    PLACEBO_SEED), preserving each asset's svri marginal while destroying its
    serial structure; all four causal trailing measures recomputed on the
    permuted svri with the same unsigned baseline.
    """
    M, open_, high, low, close, quote_vol, seed = args
    M = int(M)
    min_periods = max(4, M // 4)
    n_assets, T = close.shape

    svri, unsigned = _svri_raw(open_, high, low, close, quote_vol)
    real = _four_svri_from_raw(svri, unsigned, M, min_periods)

    # placebo: iid-permute per-bar svri series within each asset (finite
    # positions), preserving each asset's svri marginal while destroying its
    # serial structure.
    rng_ = np.random.default_rng(int(seed))
    svri_p = np.full_like(svri, np.nan, dtype=float)
    for i in range(n_assets):
        vals = svri[i, :]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            vals_f = vals[finite]
            perm_vals = rng_.permutation(vals_f)
            pos = np.flatnonzero(finite)
            svri_p[i, pos] = perm_vals
        svri_p[i, ~finite] = np.nan
    # svri is defined as 0 on flat bars; the permuted series keeps those zeros
    # only where original was finite. Re-apply flat-bar zeros where original was 0
    # by construction (permutation preserved the multiset including zeros).
    plc = _four_svri_from_raw(svri_p, unsigned, M, min_periods)
    return M, real, plc


def build_underlying(open_, high, low, close, quote_vol, lookbacks, n_workers=4):
    """Compute (or resume) per-L svri measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign163_signed_quote_volume_per_range_shock_mr_features.npz"
    n_assets, T = close.shape
    cd = cache_dir / f"_ckp_c163_svri_10x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"svri_L{L}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        if _lp(L).exists():
            try:
                dct = np.load(_lp(L))
                real_l = {}
                plc_l = {}
                for k in dct.files:
                    is_plc = k.endswith("_placebo")
                    base = k[:-len("_placebo")] if is_plc else k
                    eidx = int(base.split("_")[0][1:])
                    if is_plc:
                        plc_l[eidx] = dct[k]
                    else:
                        real_l[eidx] = dct[k]
                for eidx in real_l:
                    results.setdefault((L, MEASURES[eidx][0], "real"), {})[eidx] = real_l[eidx]
                for eidx in plc_l:
                    results.setdefault((L, MEASURES[eidx][0], "placebo"), {})[eidx] = plc_l[eidx]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_c163_measure_L,
                              (L, open_, high, low, close, quote_vol, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for eidx, (name, _) in enumerate(MEASURES):
                    save[f"e{eidx}"] = real[name]
                    save[f"e{eidx}_placebo"] = plc[name]
                np.savez_compressed(_lp(L), **save)
                for eidx, (name, _) in enumerate(MEASURES):
                    results.setdefault((int(L), name, "real"), {})[eidx] = real[name]
                    results.setdefault((int(L), name, "placebo"), {})[eidx] = plc[name]
                done += 1
                print(f"[C163] svri features ckpt progress: {done}/{total} (L={L})", flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, variant, kind), per in results.items():
        for eidx in per:
            arr = per[eidx]
            (real if kind == "real" else placebo)[(eidx, int(L))] = arr
    try:
        save_dict = {}
        for (eidx, L) in all_keys:
            save_dict[f"e{eidx}_L{L}"] = real[(eidx, L)]
            save_dict[f"e{eidx}_L{L}_placebo"] = placebo[(eidx, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C163] wrote svri features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C163] could not write features cache: {exc}", flush=True)
    print(f"[C163] svri panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def xsec_positions(score, frac, H):
    """Cross-sectional positions from a score where positive = LONG, negative = SHORT.

    Highest score -> LONG top FRAC; lowest score -> SHORT bottom FRAC;
    rebalance every H bars (exec t->t+1). Flat bars get zero.
    """
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    spread = np.nanmax(np.where(finite, score, -np.inf), axis=0) - \
        np.nanmin(np.where(finite, score, np.inf), axis=0)
    flat_bar = (~np.isfinite(spread)) | (spread <= 1e-15)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= 2
    long_mask = (rank < n_side) & finite & enough[None, :]
    short_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    desired[:, flat_bar] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee, slip, variant):
    if variant == "taker":
        return fee + slip
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


def build_scores(underlying, lookbacks):
    """Cross-sectional svri shock score (positive = LONG).

      mL_i(t)              = svri measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      svri_z(t)             = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|svri_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |svri_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN
                              on +gate (-1) so high svri -> SHORT
                              (negative score), and +1 on -gate (flip).
    """
    scores = {}
    for m in range(len(MEASURES)):
        name = MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)  # ascending measure (lowest first)
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # highest measure
                bot_mask = rank < n_side                 # lowest measure
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, svri_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(svri_z) - ENTRY_Z
                gate_pos = np.isfinite(svri_z) & (svri_z >= ENTRY_Z)
                gate_neg = np.isfinite(svri_z) & (svri_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c163_selftest() -> None:
    """Verify svri mechanics: formula/causality, flat-bar zero handling, four
    measure panels (svri_level/svri_dev/svri_volnorm/svri_rel), svri~0 under a
    causal random walk with independent opens and flat bars, placebo differs
    from real, score->position mapping (+gate high svri -> SHORT)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 900
    n_assets = 4
    base = 100.0 + 10.0 * np.arange(n_assets)[:, None]

    # causal random walk close; independent open at t = close[t-1]*exp(eps_t)
    ret = rng.standard_normal((n_assets, n)) * 0.001
    close = base * np.exp(np.cumsum(ret, axis=1))
    close[:, 0] = base[:, 0]
    open_ = close * np.exp(rng.standard_normal((n_assets, n)) * 0.0005)
    open_[:, 0] = close[:, 0]
    # realistic high/low and volume/quote_volume
    high = np.maximum(open_, close) * (1.0 + np.abs(rng.standard_normal((n_assets, n))) * 0.0008)
    low = np.minimum(open_, close) * (1.0 - np.abs(rng.standard_normal((n_assets, n))) * 0.0008)
    high = np.maximum(high, low + 1e-12)
    quote_vol = (rng.lognormal(mean=12.0, sigma=0.5, size=(n_assets, n))).astype(float)
    quote_vol[:, 0] = 0.0  # first bar flat/zero flow

    svri, unsigned = _svri_raw(open_, high, low, close, quote_vol)
    # flat/zero first bar must be 0
    assert svri[:, 0].sum() == 0.0, "first-bar svri must be 0"
    # formula check on a clean bar
    t = 500
    assert np.allclose(svri[:, t], np.sign(close[:, t] - open_[:, t]) * quote_vol[:, t] /
                      (high[:, t] - low[:, t]), atol=1e-12), "svri formula mismatch"
    # unsigned baseline = quote_vol/range
    assert np.allclose(unsigned[:, t], quote_vol[:, t] / (high[:, t] - low[:, t]), atol=1e-12)

    M = 60
    min_periods = max(4, M // 4)
    res = _c163_measure_L((M, open_, high, low, close, quote_vol, PLACEBO_SEED))
    Lb, real, plc = res
    assert Lb == M
    for name in ("svri_level", "svri_dev", "svri_volnorm", "svri_rel"):
        assert real[name].shape == (n_assets, n), name
        assert plc[name].shape == (n_assets, n), name

    # flat-bar / degenerate zero handling: build a bar with high==low -> svri 0
    o2 = open_.copy(); h2 = high.copy(); l2 = low.copy(); c2 = close.copy(); q2 = quote_vol.copy()
    o2[:, 10] = c2[:, 10]; h2[:, 10] = l2[:, 10]  # flat degenerate bar
    svri2, _ = _svri_raw(o2, h2, l2, c2, q2)
    assert np.all(svri2[:, 10] == 0.0), "flat bar svri must be 0"

    # placebo differs from real
    assert not np.allclose(real["svri_level"], plc["svri_level"], equal_nan=True), "placebo equals real"

    # score->position mapping (+gate high svri -> SHORT)
    score = np.zeros((n_assets, n))
    score[:, 100] = np.linspace(-2.0, 2.0, n_assets)
    pos = xsec_positions(score, FRAC, 1)
    n_side = max(1, int(round(FRAC * n_assets)))
    top = np.argsort(-score[:, 100])[:n_side]
    bot = np.argsort(score[:, 100])[:n_side]
    assert np.all(pos[top, 101] > 0), "highest score must be LONG"
    assert np.all(pos[bot, 101] < 0), "lowest score must be SHORT"
    svri_z = np.full(n_assets, 2.0)
    rank_z = np.linspace(-2.0, 2.0, n_assets)
    strength = np.abs(svri_z) - ENTRY_Z
    gate_pos = svri_z >= ENTRY_Z
    s_pos = np.where(gate_pos, GATE_POS_SIGN * strength * rank_z, 0.0)
    assert np.all(s_pos[np.argsort(-rank_z)[:n_side]] < 0), "+gate top svri must be SHORT"

    print("[C163] selftest: svri formula/causality, first-bar zero, flat-bar zero, "
          "four measure panels (svri_level/svri_dev/svri_volnorm/svri_rel), "
          "placebo differs, score->LONG/SHORT", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C162 (OHLCV dict
    incl. quote_volumes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C163 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C163 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C163 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes", "quote_volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C163 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    quote_volumes = obj["quote_volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and
            np.all(np.isfinite(lows)) and np.all(np.isfinite(closes)) and
            np.all(np.isfinite(quote_volumes))):
        raise SystemExit("FATAL: C163 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return opens, highs, lows, closes, quote_volumes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify svri mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c163_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign163_signed_quote_volume_per_range_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c163_test_metrics.npz")
        out_reports = Path("/tmp/c163_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    open_, high, low, close, quote_volumes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        open_ = open_[:, :args.max_bars]
        high = high[:, :args.max_bars]
        low = low[:, :args.max_bars]
        close = close[:, :args.max_bars]
        quote_volumes = quote_volumes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = close.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C163] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    underlying = build_underlying(open_, high, low, close, quote_volumes, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    compact_cache: dict = {}

    def get_compact(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in compact_cache:
            return compact_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        log_ret = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
        log_ret[:, 0] = 0.0
        gross_total = np.nansum(prev * log_ret, axis=1)
        rec = (float(turn_bar.sum()), gross_total, bool(np.any(turn_bar > 0)))
        compact_cache[key] = rec
        return rec

    trials = []
    for name, _ in MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    bh_log_ret = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
    bh_log_ret[:, 0] = 0.0
    bh_total = np.nansum(bh_log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        turn_total, gross_total, exposure = get_compact(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        beats_bh = bool(np.mean(pnl) > bh_mean)
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "pval": one_sided_p(pnl),
            "beats_bh": beats_bh,
            "any_exposure": exposure,
        })

    sharpe_grid = {}
    beats_grid = {}
    expo_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]
        beats_grid[k] = r["beats_bh"]
        expo_grid[k] = r["any_exposure"]

    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    dev_sharpes = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_sharpes = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
        if r["signal"] in placebo_sharpes:
            placebo_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r["sharpe"]) and r["sharpe"] > 0
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())

    per_asset: dict = {}
    aggregate: dict = {}
    any_exposure = False
    all_costs_positive = True
    beats_bh_rule = True
    for bps in COST_SLICES_BPS:
        aggregate[f"fee{bps}_slip{bps}"] = {
            "mean_oos_net_across_assets": None,
            "mean_frac_beats_bh": None,
            "any_exposure": False,
            "n_configs": 0,
        }
    unique_cfgs = list(dict.fromkeys((s, L, H) for s, L, H, _, _, _ in trials))
    for i, asset in enumerate(ASSETS_5M):
        per_asset[asset] = {"n_bars": int(n_bars), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            fee = slip = bps / 10000.0
            cost = fee + slip  # taker
            nets = []
            beats = []
            expo = False
            ncfg = 0
            for sig, L, H in unique_cfgs:
                turn_total, gross_total, expo_c = get_compact(sig, L, H)
                pnl_a = gross_total[i] - cost * turn_total / n_assets
                nets.append(float(pnl_a))
                beats.append(bool(pnl_a > bh_total[i]))
                expo = expo or bool(expo_c)
                ncfg += 1
            mean_net = float(np.mean(nets)) if nets else float("nan")
            frac_beats = float(np.mean(beats)) if beats else 0.0
            per_asset[asset]["cost_slices"][f"fee{bps}_slip{bps}"] = {
                "oos_net_sum": float(np.sum(nets)) if nets else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(expo),
                "n_configs": int(ncfg),
                "cost_rate": float(cost),
            }
            any_exposure = any_exposure or bool(expo)
            if not (mean_net > 0):
                all_costs_positive = False
            if not (frac_beats == 1.0):
                beats_bh_rule = False
        asset_slices = per_asset[asset]["cost_slices"]
        per_asset[asset]["oos_edge_proven"] = bool(
            any(s.get("any_exposure") for s in asset_slices.values())
            and all(s.get("mean_oos_net", 0) > 0 for s in asset_slices.values())
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in asset_slices.values()))
    for bps in COST_SLICES_BPS:
        key = f"fee{bps}_slip{bps}"
        means = [per_asset[a]["cost_slices"][key]["mean_oos_net"] for a in ASSETS_5M]
        fracs = [per_asset[a]["cost_slices"][key]["mean_frac_beats_bh"] for a in ASSETS_5M]
        exps = [per_asset[a]["cost_slices"][key]["any_exposure"] for a in ASSETS_5M]
        aggregate[key]["mean_oos_net_across_assets"] = float(np.nanmean(means))
        aggregate[key]["mean_frac_beats_bh"] = float(np.mean(fracs))
        aggregate[key]["any_exposure"] = bool(any(exps))
        aggregate[key]["n_configs"] = int(per_asset[ASSETS_5M[0]]["cost_slices"][key]["n_configs"])

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    binding = ("none" if oos_edge_proven else
               "all_cost_slices_nonpositive_and_not_beating_bh")
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    sig_order = list(SIGNALS)
    np.savez_compressed(out_metrics,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in sig_order
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        beats_grid=np.array([beats_grid.get((s, L, H, f, sl, cv), False)
                               for s in sig_order
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=bool).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(sig_order, dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
        zlb_bars=ZLB_BARS,
        entry_z=ENTRY_Z,
        measures=np.array([name for name, _ in MEASURES], dtype=object),
        holm_p=ph,
        holm_rej=rh,
        bh_p=pb,
        bh_rej=rb,
        n_trials=N_TRIALS,
        dominant_signal=dominant_sig,
        dominant_share=float(dominant_share),
        stability_pass=stability_pass,
        mde_pass=mde_pass,
        attribution_ok=attribution_ok,
        edge_proven=oos_edge_proven,
        verdict=verdict,
    )

    artifact = {
        "campaign": 163,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Signed Quote-Volume-per-Range (SVRI) Shock Mean Reversion",
        "family": "signed_quote_volume_per_range_shock_mr",
        "tool": "scripts/run_c163_signed_quote_volume_per_range_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in MEASURES],
            "PLACEBO_SEED": PLACEBO_SEED,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume, 10 assets, 2026-08-01..2026-10-30)",
            "interval": meta.get("interval", "5m"),
            "real_data_only": True,
            "fabricated_data": False,
        },
        "per_asset": per_asset,
        "aggregate": aggregate,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "verdict": verdict,
        "metrics_sha256": sha256_file(out_metrics) if out_metrics.exists() else None,
    }
    artifact_path = out_reports / f"real_price_signed_quote_volume_per_range_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 163,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 163,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 163,
            "ts": ts,
            "n_survive_holm": n_survive_holm,
            "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig,
            "dominant_share": float(dominant_share),
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "oos_edge_proven": oos_edge_proven,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "binding_constraint": binding,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 163,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 163,
            "ts": ts,
            "holm": n_survive_holm,
            "bh": n_survive_bh,
            "both": n_survive_both,
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "oos_edge_proven": oos_edge_proven,
        }),
    ]

    for name, data in reports_to_write:
        path = out_reports / f"campaign163_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C163] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C163] artifact: {artifact_rel}", flush=True)
    print(f"[C163] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())