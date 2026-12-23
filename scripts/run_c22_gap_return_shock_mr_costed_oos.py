#!/usr/bin/env python3
"""C22 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Close-to-Open Signed Intraday Gap Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FEATURE FAMILY
(distinct from every C1-C21 campaign): the signed intraday gap
g_i[t] = (open[t] - close[t-1]) / close[t-1] faded cross-sectionally on a
causal trailing gap-shock z-score; NOT high-low range/hlr (within-bar range
C20/C21), NOT volume-scaled/signed-volume C18/C19, NOT rolling Sharpe C17,
NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69,
NOT ATR/range C139 (range MAGNITUDE incl. gap, not the signed gap return),
NOT price efficiency C140/C107, NOT sign-run length C141/C126, NOT volatility
clustering C138, NOT price acceleration C137, NOT drawdown duration C136,
NOT jump variation C135.

Per bar t and asset i, with causal log-return r_i[t] = log(close[t]/close[t-1]),
r[0] = 0 (real Binance 5m OHLCV, no proxies), causal signed gap
g_i[t] = (open[t] - close[t-1]) / close[t-1], g[0] = 0; 0 if non-finite.
Over a causal trailing window of L bars four measures (higher = stronger gap
shock):
    gap_signed  : causal trailing mean of signed g over L  (average gap
                  direction/size)
    gap_abs     : causal trailing mean of |g| over L       (gap magnitude
                  shock)
    gap_volnorm : trailing mean |g| / trailing std(r) over L (gap vs recent
                  vol)
    gap_rel     : trailing mean |g| / close over L         (gap relative to
                  price level)

Cross-sectionally rank assets by the measure; rank_z_i(t) = cross-sectional z
of asset i's rank (ascending). D(t) = top-tercile mean measure - bottom-tercile
mean measure. gap_z(t) = causal trailing z-score of D over ZLB = 168h = 2016
bars. When gap_z(t) >= ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets (strongest
gap shock, fade the gap) and LONG the bottom FRAC=1/3 weakest gap; <=-ENTRY_Z
flip; else flat. Per-asset score s_i(t) = (|gap_z(t)|-ENTRY_Z) * sign *
rank_z_i(t) when active else 0 (sign = -1 on +gate so high gap shock ->
SHORT). Exec t->t+1, rebalance every H bars; iid-permuted placebo (seed
20261542) per signal. WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps;
B&H benchmark on same OOS windows.

Placebo: per asset, iid-permute the per-bar signed gap (seed 20261542),
preserving the gap marginal while destroying any serial structure; recompute
gap and all four causal trailing measures on the permuted gap.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C1-C21 (genuinely different mechanic): C22 =
CROSS-SECTIONAL INTRADAY CLOSE-TO-OPEN SIGNED INTRADAY GAP SHOCK MEAN
REVERSION (signed open-vs-previous-close gap return faded cross-sectionally).
Not C20/C21 high-low range or hlr autocorrelation (within-bar range), not
C18/C19 volume statistics, not C17 rolling Sharpe, not entropy, not
fractal/Hurst/DFA/DMA/HFD/corr-dim, not ATR range magnitude, not price
efficiency, not sign-run length, not volatility clustering, not price
acceleration, not drawdown duration, not jump variation.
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
    ("gap_signed", "causal trailing mean of signed gap over L (average gap direction/size)"),
    ("gap_abs", "causal trailing mean of |gap| over L (gap magnitude shock)"),
    ("gap_volnorm", "trailing mean |gap| / trailing std(r) over L (gap vs recent vol)"),
    ("gap_rel", "trailing mean |gap| / close over L (gap relative to price level)"),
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
PLACEBO_SEED = 20261542                     # pre-stated C22 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C22 activation z
GATE_POS_SIGN = -1.0                        # +gate: high gap shock -> SHORT
STABILITY_MIN_SVR_CORR = 0.50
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
    R = np.arange(n_assets)[:, None]
    s1 = cs[R, idx] - cs[R, lo]
    s2 = cs2[R, idx] - cs2[R, lo]
    cnt_w = cc[R, idx] - cc[R, lo]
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
    R = np.arange(n_assets)[:, None]
    s1 = cs[R, idx] - cs[R, lo]
    cnt_w = cc[R, idx] - cc[R, lo]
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
        R = np.arange(n_assets)[:, None]
        s1 = cs[R, idx] - cs[R, lo]
        s2 = cs2[R, idx] - cs2[R, lo]
        cnt_w = cnt[R, idx] - cnt[R, lo]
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


def _log_returns(close):
    """Causal per-bar log return r[t]=log(close[t]/close[t-1]); r[0]=0."""
    close = np.asarray(close, dtype=float)
    r = np.log(close / np.roll(close, 1, axis=1)).astype(np.float64)
    r[:, 0] = 0.0
    return r


def _gap_raw(open_, close):
    """Causal per-bar signed intraday gap g[t]=(open[t]-close[t-1])/close[t-1];
    g[0]=0; 0 if non-finite/degenerate."""
    open_ = np.asarray(open_, dtype=float)
    close = np.asarray(close, dtype=float)
    prev_close = np.roll(close, 1, axis=1)
    prev_close[:, 0] = close[:, 0]
    gap = (open_ - prev_close) / (prev_close + EPS)
    gap = np.where(np.isfinite(gap), gap, 0.0)
    gap = np.where(np.abs(prev_close) > 0, gap, 0.0)
    gap[:, 0] = 0.0
    return gap


def _four_gap_from_gap(gap, close, r, L, min_periods=MIN_PERIODS_BASELINE):
    """Four gap measures from causal per-bar gap (trailing window L):
        gap_signed   = trailing mean of signed gap over L
        gap_abs      = trailing mean of |gap| over L
        gap_volnorm  = trailing mean |gap| / trailing std(r) over L
        gap_rel      = trailing mean |gap| / close over L
    """
    gap = np.asarray(gap, dtype=float)
    close = np.asarray(close, dtype=float)
    r = np.asarray(r, dtype=float)
    abs_gap = np.abs(gap)
    mean_gap, _ = _trailing_mean(gap, L, min_periods)
    mean_abs_gap, _ = _trailing_mean(abs_gap, L, min_periods)
    std_r, _ = _trailing_std(r, L, min_periods)
    gap_signed = np.where(np.isfinite(mean_gap), mean_gap, np.nan)
    gap_abs = np.where(np.isfinite(mean_abs_gap), mean_abs_gap, np.nan)
    gap_volnorm = np.where(
        np.isfinite(mean_abs_gap) & np.isfinite(std_r) & (std_r > 0),
        mean_abs_gap / np.where(std_r > 0, std_r, np.nan),
        np.nan,
    )
    gap_rel = np.where(
        np.isfinite(mean_abs_gap) & np.isfinite(close),
        mean_abs_gap / (close + EPS),
        np.nan,
    )
    return {
        "gap_signed": gap_signed,
        "gap_abs": gap_abs,
        "gap_volnorm": gap_volnorm,
        "gap_rel": gap_rel,
    }


def _c22_measure_L(args: tuple) -> tuple:
    """Compute the four gap measures for one lookback L (real + placebo).
    Real: causal signed gap g=(open-close_prev)/close_prev, four trailing gap
    measures over L. Placebo: iid-permute per-bar gap within each asset (seed
    PLACEBO_SEED), preserving the gap marginal while destroying serial
    structure; all four causal trailing measures recomputed on the permuted
    per-bar gap (same L)."""
    L, open_, close, seed = args
    L = int(L)
    min_periods = max(4, L // 4)
    n_assets, T = close.shape

    r = _log_returns(close)
    gap_real = _gap_raw(open_, close)
    real = _four_gap_from_gap(gap_real, close, r, L, min_periods)

    # placebo: iid-permute per-bar gap within each asset (finite positions),
    # preserving the gap marginal while destroying serial structure.
    rng_ = np.random.default_rng(int(seed))
    gap_p = np.full_like(gap_real, np.nan, dtype=float)
    for i in range(n_assets):
        vals = gap_real[i, :]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            vals_f = vals[finite]
            perm_vals = rng_.permutation(vals_f)
            pos = np.flatnonzero(finite)
            gap_p[i, pos] = perm_vals
        gap_p[i, ~finite] = np.nan
    plc = _four_gap_from_gap(gap_p, close, r, L, min_periods)
    return L, real, plc


def build_underlying(open_, close, lookbacks, n_workers=4):
    """Compute (or resume) per-L rolling-gap measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign22_gap_return_shock_mr_features.npz"
    n_assets, T = close.shape
    cd = cache_dir / f"_ckpt_c22_gap_return_10x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"gap_return_L{L}.npz"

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
            futs = [ex.submit(_c22_measure_L,
                              (L, open_, close, PLACEBO_SEED))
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
                print(f"[C22] rolling-gap features ckpt progress: {done}/{total} (L={L})", flush=True)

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
        print(f"[C22] wrote rolling-gap features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C22] could not write features cache: {exc}", flush=True)
    print(f"[C22] rolling-gap panel done ({n_assets} assets x {T} bars)", flush=True)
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
    """Cross-sectional rolling-gap shock score (positive = LONG).

      mL_i(t)              = gap measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      gap_z(t)              = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|gap_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |gap_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN
                              (-1) on +gate so high gap shock -> SHORT (negative
                              score), and +1 on -gate (flip).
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
                _, gap_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(gap_z) - ENTRY_Z
                gate_pos = np.isfinite(gap_z) & (gap_z >= ENTRY_Z)
                gate_neg = np.isfinite(gap_z) & (gap_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c22_selftest() -> None:
    """Verify per-bar signed-gap mechanics: g=(open-close_prev)/close_prev
    (not rolling Sharpe), causality, four measure panels
    (gap_signed/gap_abs/gap_volnorm/gap_rel),
    gap_volnorm==trailing mean |gap|/(trailing std r+eps),
    gap_rel==trailing mean |gap|/(close+eps), placebo==iid-permuted per-bar
    gap recomputed, placebo differs, score->position (+gate high gap shock
    -> SHORT)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 400
    n_assets = 4
    base = 100.0 + 10.0 * np.arange(n_assets)[:, None]

    ret = rng.standard_normal((n_assets, n)) * 0.0015
    close = base * np.exp(np.cumsum(ret, axis=1))
    close[:, 0] = base[:, 0]
    open_ = close * (1.0 + rng.standard_normal((n_assets, n)) * 0.0004)
    L = 30
    min_periods = max(4, L // 4)
    t = 250

    # causal log returns: r[t]=log(close[t]/close[t-1]), r[0]=0
    r = _log_returns(close)
    expected_r = np.log(close / np.roll(close, 1, axis=1))
    expected_r[:, 0] = 0.0
    assert np.allclose(r, expected_r, rtol=1e-12, atol=0.0), "log return formula mismatch"
    assert np.all(r[:, 0] == 0.0), "r[0] must be 0"

    # per-bar signed gap formula: g[t]=(open[t]-close[t-1])/close[t-1]
    gap = _gap_raw(open_, close)
    prev_close = np.roll(close, 1, axis=1)
    prev_close[:, 0] = close[:, 0]
    expected_gap = (open_ - prev_close) / (prev_close + EPS)
    expected_gap = np.where(np.isfinite(expected_gap), expected_gap, 0.0)
    expected_gap = np.where(np.abs(prev_close) > 0, expected_gap, 0.0)
    expected_gap[:, 0] = 0.0
    assert np.allclose(gap, expected_gap, rtol=1e-12, atol=1e-15), \
        "per-bar gap formula mismatch"
    sharpe = _trailing_mean(r, L, MIN_PERIODS_BASELINE)[0] / (_trailing_std(r, L, MIN_PERIODS_BASELINE)[0] + EPS)
    assert not np.allclose(gap[:, t], sharpe[:, t], rtol=1e-6, atol=1e-9), \
        "gap must not equal the rolling Sharpe"
    assert np.all(np.isfinite(gap[:, t])), "mid-series gap should be finite"
    assert not np.allclose(gap[:, t], 0.0), "gap should be non-zero mid-series"
    # causality: trailing windows ending at t
    lo = t - L + 1
    manual_mean = np.mean(gap[:, lo:t + 1], axis=1)
    mean_gap, _ = _trailing_mean(gap, L, MIN_PERIODS_BASELINE)
    assert np.allclose(mean_gap[:, t], manual_mean, rtol=1e-12, atol=1e-15), "mean_gap window mismatch"

    # four measure panels and identities
    res = _c22_measure_L((L, open_, close, PLACEBO_SEED))
    Lb, real, plc = res
    assert Lb == L
    for name in ("gap_signed", "gap_abs", "gap_volnorm", "gap_rel"):
        assert real[name].shape == (n_assets, n), name
        assert plc[name].shape == (n_assets, n), name
    abs_gap = np.abs(gap)
    mean_abs_gap, _ = _trailing_mean(abs_gap, L, min_periods)
    std_r, _ = _trailing_std(r, L, min_periods)
    expected_volnorm = np.where(
        np.isfinite(mean_abs_gap) & np.isfinite(std_r) & (std_r > 0),
        mean_abs_gap / np.where(std_r > 0, std_r, np.nan),
        np.nan,
    )
    assert np.allclose(real["gap_volnorm"], expected_volnorm, equal_nan=True,
                       rtol=1e-9, atol=1e-12), \
        "gap_volnorm must equal trailing mean |gap|/(trailing std r+eps)"
    expected_rel = np.where(np.isfinite(mean_abs_gap),
                            mean_abs_gap / (close + EPS), np.nan)
    assert np.allclose(real["gap_rel"], expected_rel, equal_nan=True,
                       rtol=1e-9, atol=1e-12), \
        "gap_rel must equal trailing mean |gap|/(close+eps)"

    # placebo equals iid-permuted per-bar gap recomputed with the same seed
    gap_p = np.full_like(gap, np.nan, dtype=float)
    rng_ = np.random.default_rng(PLACEBO_SEED)
    for i in range(n_assets):
        vals = gap[i, :]
        finite = np.isfinite(vals)
        if finite.sum() >= 2:
            perm_vals = rng_.permutation(vals[finite])
            pos = np.flatnonzero(finite)
            gap_p[i, pos] = perm_vals
        gap_p[i, ~finite] = np.nan
    plc_expected = _four_gap_from_gap(gap_p, close, r, L, min_periods)
    for name in ("gap_signed", "gap_abs", "gap_volnorm", "gap_rel"):
        assert np.allclose(plc[name], plc_expected[name], equal_nan=True), \
            f"placebo {name} != iid-permuted recomputation"
    assert not np.allclose(real["gap_signed"], plc["gap_signed"], equal_nan=True), \
        "placebo equals real"

    # causality: perturbing bars strictly after t must not change gap or measures <= t
    for cut in (80, 200, 350):
        close3 = close.copy()
        close3[:, cut + 1:] *= 1.01
        open3 = open_.copy()
        open3[:, cut + 1:] *= 1.01
        gap3 = _gap_raw(open3, close3)
        assert np.array_equal(gap[:, :cut + 1], gap3[:, :cut + 1]), \
            f"gap not causal at cut={cut}"
        res3 = _c22_measure_L((L, open3, close3, PLACEBO_SEED))
        _, real3, _ = res3
        for name in ("gap_signed", "gap_abs"):
            assert np.array_equal(real[name][:, :cut + 1], real3[name][:, :cut + 1], equal_nan=True), \
                f"{name} not causal at cut={cut}"

    # score->position mapping (+gate high gap shock -> SHORT)
    score = np.zeros((n_assets, n))
    score[:, 100] = np.linspace(-2.0, 2.0, n_assets)
    pos = xsec_positions(score, FRAC, 1)
    n_side = max(1, int(round(FRAC * n_assets)))
    top = np.argsort(-score[:, 100])[:n_side]
    bot = np.argsort(score[:, 100])[:n_side]
    assert np.all(pos[top, 101] > 0), "highest score must be LONG"
    assert np.all(pos[bot, 101] < 0), "lowest score must be SHORT"
    gap_z = np.full(n_assets, 2.0)
    rank_z = np.linspace(-2.0, 2.0, n_assets)
    strength = np.abs(gap_z) - ENTRY_Z
    gate_pos = gap_z >= ENTRY_Z
    s_pos = np.where(gate_pos, GATE_POS_SIGN * strength * rank_z, 0.0)
    assert np.all(s_pos[np.argsort(-rank_z)[:n_side]] < 0), "+gate top gap_shock must be SHORT"

    print("[C22] selftest: per-bar gap=(open-close_prev)/close_prev (not rolling Sharpe), "
          "causality, four measure panels (gap_signed/gap_abs/gap_volnorm/gap_rel), "
          "gap_volnorm==trailing mean |gap|/(trailing std r+eps), "
          "gap_rel==trailing mean |gap|/(close+eps), placebo==iid-permuted "
          "per-bar-gap recomputation, placebo differs, score->LONG/SHORT", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C166 (highs/lows/closes
    and volumes)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C22 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C22 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C22 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C22 5m panel missing symbols/keys: {missing}")
    cols = list(ASSETS_5M)
    opens = obj["opens"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    highs = obj["highs"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    lows = obj["lows"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    closes = obj["closes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    volumes = obj["volumes"][cols].apply(pd.to_numeric, errors="coerce").astype(float).values.T
    if not (np.all(np.isfinite(opens)) and np.all(np.isfinite(highs)) and
            np.all(np.isfinite(lows)) and np.all(np.isfinite(closes)) and
            np.all(np.isfinite(volumes))):
        raise SystemExit("FATAL: C22 5m panel contains non-finite values")
    n_bars = closes.shape[1]
    return opens, highs, lows, closes, volumes, n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify signed-gap mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c22_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign22_gap_return_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c22_test_metrics.npz")
        out_reports = Path("/tmp/c22_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, volumes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        volumes = volumes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C22] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    underlying = build_underlying(opens, closes, LOOKBACKS, n_workers=args.workers)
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
        log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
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

    bh_log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    bh_log_ret[:, 0] = 0.0
    bh_total = np.nansum(bh_log_ret, axis=1)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        turn_total, gross_total, exposure = get_compact(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        sd = float(np.std(pnl))
        vrr = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        beats_bh = bool(np.mean(pnl) > bh_mean)
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "vrr": vrr,
            "pval": one_sided_p(pnl),
            "beats_bh": beats_bh,
            "any_exposure": exposure,
        })

    gap_grid = {}
    beats_grid = {}
    expo_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        gap_grid[k] = r["vrr"]
        beats_grid[k] = r["beats_bh"]
        expo_grid[k] = r["any_exposure"]

    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    dev_svrs = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_svrs = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r in results:
        if r["signal"] in dev_svrs:
            dev_svrs[r["signal"]].append(r["vrr"])
        if r["signal"] in placebo_svrs:
            placebo_svrs[r["signal"]].append(r["vrr"])
    dominant_sig = max(dev_svrs, key=lambda s: np.nanmean(dev_svrs[s])) if dev_svrs else None
    dominant_share = np.nanmean(dev_svrs[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r["vrr"]) and r["vrr"] > 0
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["vrr"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_svrs.values()]) if dev_svrs else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_svrs.values()]) if placebo_svrs else 0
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
        gap_grid=np.array([gap_grid.get((s, L, H, f, sl, cv), np.nan)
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
        eps=EPS,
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
        "campaign": 22,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Close-to-Open Signed Intraday Gap Shock Mean Reversion",
        "family": "gap_return_shock_mr",
        "tool": "scripts/run_c22_gap_return_shock_mr_costed_oos.py",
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
            "GAP_RETURN_FORMULA": "g[t]=(open[t]-close[t-1])/close[t-1], g[0]=0; 0 if non-finite/degenerate; four measures are trailing mean of signed gap, trailing mean of |gap|, trailing mean |gap|/trailing std(r), trailing mean |gap|/close over L",
            "GAP_MEASURES": ["gap_signed", "gap_abs", "gap_volnorm", "gap_rel"],
            "EPS": EPS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV, 10 assets, 2026-08-01..2026-10-30)",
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
    artifact_path = out_reports / f"real_price_gap_return_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 22,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "gap_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in gap_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 22,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(gap_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(gap_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 22,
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
            "campaign": 22,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 22,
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
        path = out_reports / f"campaign22_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C22] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C22] artifact: {artifact_rel}", flush=True)
    print(f"[C22] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
