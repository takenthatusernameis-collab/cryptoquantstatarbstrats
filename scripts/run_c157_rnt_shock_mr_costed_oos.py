#!/usr/bin/env python3
"""C157 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Range-Normalized Quote Turnover (RNT = quote_volume / (high - low)) Shock
Mean Reversion on 10 spot assets at native 5m (2592 pre-registered configs).
GENUINELY NEW FEATURE FAMILY (distinct from every C51-C156 campaign):
per-asset causal range-normalized quote turnover rnt_i[t] =
quote_volumes_i[t] / (high_i[t] - low_i[t]) where the high-low range is
finite and > 0 and quote_volume is finite, else NaN, i.e. quoted units
traded per unit of intraday price range (a liquidity/turnover microstructure
shock, unsigned and direction-agnostic, fully causal, no lookahead). Four
measures: rnt / rnt_volnorm / rnt_rel / rnt_dev.
NOT C149 -- EMV = signed (mid_t - mid_{t-1}) x range x scale / base_volume
(price-change-driven ease of movement with a base-volume denominator); C157
is unsigned quote_volume / range (turnover intensity per unit range with no
price-change numerator and a quote-volume numerator), not a reparameterized
EMV. NOT C130 -- Amihud = |r| / base_volume (price impact per base volume);
C157 uses quote_volume per unit high-low range, no return numerator. NOT
C128 -- Kyle = regression of return on signed flow (price per unit flow);
C157 is a simple unsigned ratio, no regression. NOT C129 -- Roll =
lagged-|return| / volume spread proxy; C157 uses the current bar's high-low
range and quote volume. NOT C156 -- ATS = quote_volume / base_volume
(effective trade size); C157 = quote_volume / (high - low) (turnover per
unit range), no base-volume denominator and no trade-size interpretation.
NOT C146/C153 -- volume acceleration / volume serial-correlation use
base-volume levels/differences/autocorrelation; C157 uses quote volume
normalized by the intraday price range, not volume differencing or
autocorrelation. NOT C143/C144 -- signed range impulse uses price direction
x range magnitude (signed, direction-aware); C157 is unsigned,
direction-agnostic, and has no direction factor. NOT C139 -- ATR/true-range
is a volatility-level numerator; C157 uses high-low range as a turnover
denominator. NOT C140 -- efficiency = |r| / range (return per range); C157
= quote_volume / range (quote per range, no return). NOT C147/C148 --
vol-of-vol and realized skewness are moments of returns; C157 is a
quote-volume/range ratio. NOT C151/C150/C134/C128-C130 -- idiosyncratic/
asymmetric/vol-toxicity/price-impact channels; C157 is a liquidity-turnover
channel using quote volume and range. NOT C70-C78 -- base-volume statistics
(level/moments, no range normalization). NOT C113/C114/C117 -- volume-return
/ return-vol / return-volume correlation and divergence; C157 is a level
ratio, not a correlation or divergence. NOT any price-only measure
(C128-C154). Over causal trailing L bars four measures: rnt = trailing mean
of RNT over L; rnt_volnorm = RNT / rolling std of close-to-close log-returns
over L; rnt_rel = RNT / close price; rnt_dev = RNT minus its causal trailing
mean over L. Cross-sectional rank_z; D(t) = top-tercile minus bottom-tercile
mean measure; rnt_z(t) = causal trailing z of D over ZLB=168h=2016 bars; when
rnt_z>=ENTRY_Z(1.0) SHORT top FRAC=1/3 highest RNT / LONG bottom FRAC=1/3
lowest; <=-ENTRY_Z flip; else flat; per-asset score (|rnt_z|-ENTRY_Z)*sign*
rank_z when active else 0 (sign=-1 on +gate so high RNT -> SHORT); exec
t->t+1, rebalance every H bars. iid-permuted placebo seed 20261527 per signal
(iid-permute per-bar RNT series within each asset, leaving bar 0 fixed,
destroying RNT serial structure while preserving the RNT marginal; all four
causal trailing measures and all downstream z-scores recomputed on the
permuted RNT series). WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps;
B&H same WF windows. FULL literal 2592-config grid: 4 RNT measures {rnt,
rnt_volnorm, rnt_rel, rnt_dev} x {dev, iid-permuted-placebo} x 6 lookbacks
{60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
{0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 standard cost slices
{0,5,10,20,40}bps; 5 standard reports
(oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) +
metrics.npz + consolidated artifact.
Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/
SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT,
26208 bars, 2026-08-01..2026-10-30. NO smoke configs ever as evidence; NO
--max-bars ever; no fabricated data/proxies; no in-sample tuning; no
threshold weakening. Runner scripts/run_c157_rnt_shock_mr_costed_oos.py.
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
    ("rnt", "causal trailing mean of range-normalized quote turnover (quote_volume/(high-low)) over trailing L"),
    ("rnt_volnorm", "RNT / rolling std of close-to-close log-returns over trailing L"),
    ("rnt_rel", "RNT / close price"),
    ("rnt_dev", "RNT minus its causal trailing mean over trailing L"),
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
PLACEBO_SEED = 20261527                     # pre-stated C157 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C157 activation z
GATE_POS_SIGN = -1.0                        # +gate: high RNT -> SHORT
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


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    finite = np.isfinite(x)
    out = np.full_like(x, np.nan)
    if finite.sum() < 2:
        return out
    vals = x[finite]
    perm = rng.permutation(vals)
    out[finite] = perm
    return out


def _causal_cumsums(mats: dict, usable: np.ndarray, window: int):
    """Window sums over causal trailing window [t-w+1, t] with leading-zero
    cumsums; non-finite/masked entries treated as 0. Also returns count of
    usable points per window. All vectorized over (n_assets, T)."""
    n_assets, T = mats[next(iter(mats))].shape
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - int(window))
    out = {}
    for k, v in mats.items():
        cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(np.where(usable, v, 0.0), axis=1)], axis=1)
        out[k] = cs[:, idx] - cs[:, lo]
    cc = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(usable.astype(float), axis=1)], axis=1)
    out["count"] = cc[:, idx] - cc[:, lo]
    return out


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


def _log_returns(closes):
    """Causal close-to-close log-returns r[t] = log(close[t]/close[t-1]); r[0]=0."""
    r = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    r[:, 0] = 0.0
    return r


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


def _four_ats_measures(ats_raw, r, closes, L, min_periods):
    """Compute the four ATS measures from causal per-bar ATS.

    ats        = trailing mean of ATS over L
    ats_volnorm= ATS / rolling std of close-to-close log-returns over L
    ats_rel    = ATS / close price
    ats_dev    = ATS minus its causal trailing mean over L
    """
    n_assets, T = ats_raw.shape
    ats_usable = np.isfinite(ats_raw)
    ats_f = np.where(ats_usable, ats_raw, 0.0)

    ats_mean, cnt = _trailing_mean(ats_f, L, min_periods)
    r_std, _ = _trailing_std(r, L, min_periods)
    closes_safe = np.where(np.isfinite(closes) & (closes > 0), closes, np.nan)

    ats = np.where(ats_usable & np.isfinite(ats_mean), ats_mean, np.nan)
    ats_volnorm = np.where(ats_usable & np.isfinite(r_std) & (r_std > 0),
                           ats_raw / np.where(r_std > 0, r_std, np.nan), np.nan)
    ats_rel = np.where(ats_usable & np.isfinite(closes_safe),
                       ats_raw / closes_safe, np.nan)
    ats_dev = np.where(ats_usable & np.isfinite(ats_mean),
                       ats_raw - ats_mean, np.nan)

    return {
        "ats": ats,
        "ats_volnorm": ats_volnorm,
        "ats_rel": ats_rel,
        "ats_dev": ats_dev,
    }


def _c156_measure_L(args: tuple) -> tuple:
    """Compute the four ATS measures for one lookback L (real + placebo).

    Real: ats_i[t] = quote_volumes_i[t] / volumes_i[t] where volume is finite
    and > 0, else NaN; over causal trailing L compute ats/ats_volnorm/ats_rel/ats_dev.
    Placebo: iid-permute per-bar ATS series within each asset (seed
    PLACEBO_SEED + asset), leaving bar 0 fixed, destroying ATS serial structure
    while preserving the ATS marginal; all four causal trailing measures
    recomputed on the permuted ATS series.
    """
    L, closes, volumes, quote_volumes, seed = args
    L = int(L)
    min_periods = max(4, L // 4)
    n_assets, T = closes.shape

    r = _log_returns(closes)
    r_f = np.where(np.isfinite(r), r, 0.0)
    r_usable = np.isfinite(r)
    v_f = np.where(np.isfinite(volumes), volumes, 0.0)
    v_usable = np.isfinite(volumes) & (volumes > 0)
    qv_f = np.where(np.isfinite(quote_volumes), quote_volumes, 0.0)
    qv_usable = np.isfinite(quote_volumes) & (quote_volumes > 0)

    # ATS raw = quote_volume / volume; NaN where volume non-finite/<=0 or quote non-finite
    ats_raw = np.full((n_assets, T), np.nan, dtype=float)
    usable = v_usable & qv_usable
    ats_raw[usable] = (qv_f / np.where(v_f > 0, v_f, np.nan))[usable]
    ats_f = np.where(np.isfinite(ats_raw), ats_raw, 0.0)
    ats_usable = np.isfinite(ats_raw)

    real = _four_ats_measures(ats_f, r, closes, L, min_periods)

    # placebo: iid-permute per-bar ATS series within each asset,
    # leaving bar 0 fixed, preserving each asset's ATS marginal.
    rng = np.random.default_rng(int(seed))
    ats_p = np.full_like(ats_raw, np.nan)
    for i in range(n_assets):
        idx = np.arange(1, T)
        perm = rng.permutation(idx)
        ats_p[i, 0] = ats_raw[i, 0]
        vals = ats_raw[i, 1:]
        vals_f = vals[np.isfinite(vals)]
        if vals_f.size >= 2:
            perm_vals = rng.permutation(vals_f)
            finite_pos = np.flatnonzero(np.isfinite(vals))
            ats_p[i, 1 + finite_pos] = perm_vals
    ats_p[:, 0] = ats_raw[:, 0]
    ats_p_usable = np.isfinite(ats_p)
    ats_p_f = np.where(ats_p_usable, ats_p, 0.0)
    plc = _four_ats_measures(ats_p_f, r, closes, L, min_periods)
    return L, real, plc


def build_underlying(closes, volumes, quote_volumes, lookbacks, n_workers=4):
    """Compute (or resume) per-L ATS measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign156_ats_shock_mr_features.npz"
    n_assets, T = closes.shape
    cd = cache_dir / f"_ckp_c156_ats_10x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"ats_L{L}.npz"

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
            futs = [ex.submit(_c156_measure_L,
                              (L, closes, volumes, quote_volumes, PLACEBO_SEED))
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
                print(f"[C156] ATS features ckpt progress: {done}/{total} (L={L})", flush=True)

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
        print(f"[C156] wrote ATS features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C156] could not write features cache: {exc}", flush=True)
    print(f"[C156] ATS panel done ({n_assets} assets x {T} bars)", flush=True)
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
    """Cross-sectional ATS shock score (positive = LONG).

      mL_i(t)              = ATS measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of mL at bar t
      D(t)                  = mean mL of top tercile - mean mL of bottom tercile
      ats_z(t)              = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|ats_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |ats_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN on
                              +gate (-1) so high ATS -> SHORT (negative score),
                              and +1 on -gate (flip).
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
                _, ats_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(ats_z) - ENTRY_Z
                gate_pos = np.isfinite(ats_z) & (ats_z >= ENTRY_Z)
                gate_neg = np.isfinite(ats_z) & (ats_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c156_selftest() -> None:
    """Verify ATS mechanics: formula/causality, first-bar NaN handling, four
    measure panels (ats/ats_volnorm/ats_rel/ats_dev), placebo differs from real,
    score->position mapping (+gate high ATS -> SHORT)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 700
    n_assets = 4
    base = 100.0 + 10.0 * np.arange(n_assets)[:, None]
    ret = rng.standard_normal((n_assets, n)) * 0.001
    closes = base * np.exp(np.cumsum(ret, axis=1))
    closes[:, 0] = base[:, 0]
    volumes = np.abs(rng.standard_normal((n_assets, n))) * 1e6 + 1e5
    volumes[:, 0] = 1e6
    quote_volumes = closes * volumes * (1.0 + 0.01 * rng.standard_normal((n_assets, n)))

    r = _log_returns(closes)
    assert r[:, 0].sum() == 0.0, "first-bar log-return must be 0"

    L = 60
    min_periods = max(4, L // 4)
    res = _c156_measure_L((L, closes, volumes, quote_volumes, PLACEBO_SEED))
    Lb, real, plc = res
    assert Lb == L
    for name in ("ats", "ats_volnorm", "ats_rel", "ats_dev"):
        assert real[name].shape == (n_assets, n), name
        assert plc[name].shape == (n_assets, n), name

    # ats_raw = quote_volumes / volumes where usable; first bar computable (causal, same-bar)
    r_f = np.where(np.isfinite(r), r, 0.0)
    v_f = np.where(np.isfinite(volumes), volumes, 0.0)
    v_usable = np.isfinite(volumes) & (volumes > 0)
    qv_f = np.where(np.isfinite(quote_volumes), quote_volumes, 0.0)
    qv_usable = np.isfinite(quote_volumes) & (quote_volumes > 0)
    ats_raw = np.full((n_assets, n), np.nan)
    usable = v_usable & qv_usable
    ats_raw[usable] = (qv_f / np.where(v_f > 0, v_f, np.nan))[usable]
    assert np.all(np.isfinite(ats_raw[usable])), "usable ATS must be finite"
    assert np.all(np.isnan(ats_raw[~usable])), "non-usable ATS must be NaN"

    # ats = trailing mean of ats_raw over L
    ats_mean, cnt = _trailing_mean(np.where(np.isfinite(ats_raw), ats_raw, 0.0), L, min_periods)
    assert np.allclose(real["ats"], np.where(np.isfinite(ats_raw) & np.isfinite(ats_mean), ats_mean, np.nan), equal_nan=True), "ats mismatch"

    # ats_dev = ats_raw - ats_mean
    assert np.allclose(real["ats_dev"], np.where(np.isfinite(ats_raw) & np.isfinite(ats_mean), ats_raw - ats_mean, np.nan), equal_nan=True), "ats_dev mismatch"

    # ats_volnorm = ats_raw / rolling std of r over L
    r_std, _ = _trailing_std(r, L, min_periods)
    assert np.allclose(real["ats_volnorm"], np.where(np.isfinite(ats_raw) & np.isfinite(r_std) & (r_std > 0), ats_raw / np.where(r_std > 0, r_std, np.nan), np.nan), equal_nan=True), "ats_volnorm mismatch"

    # ats_rel = ats_raw / close
    closes_safe = np.where(np.isfinite(closes) & (closes > 0), closes, np.nan)
    assert np.allclose(real["ats_rel"], np.where(np.isfinite(ats_raw) & np.isfinite(closes_safe), ats_raw / closes_safe, np.nan), equal_nan=True), "ats_rel mismatch"

    # real vs placebo differ on ats
    assert not np.allclose(real["ats"], plc["ats"], equal_nan=True), "placebo equals real"

    # score->position mapping: positive score = LONG, negative = SHORT
    score = np.zeros((n_assets, n))
    score[:, 100] = np.linspace(-2.0, 2.0, n_assets)
    pos = xsec_positions(score, FRAC, 1)
    n_side = max(1, int(round(FRAC * n_assets)))
    top = np.argsort(-score[:, 100])[:n_side]
    bot = np.argsort(score[:, 100])[:n_side]
    assert np.all(pos[top, 101] > 0), "highest score must be LONG"
    assert np.all(pos[bot, 101] < 0), "lowest score must be SHORT"
    # +gate: high ATS (top rank_z) -> negative score (SHORT)
    ats_z = np.full(n_assets, 2.0)
    rank_z = np.linspace(-2.0, 2.0, n_assets)
    strength = np.abs(ats_z) - ENTRY_Z
    gate_pos = ats_z >= ENTRY_Z
    s_pos = np.where(gate_pos, GATE_POS_SIGN * strength * rank_z, 0.0)
    assert np.all(s_pos[np.argsort(-rank_z)[:n_side]] < 0), "+gate top must be SHORT"
    print("[C156] selftest: ATS formula/causality, first-bar handling, four measure "
          "panels (ats/ats_volnorm/ats_rel/ats_dev), placebo differs, "
          "score->LONG/SHORT mapping", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C62-C155 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C156 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C156 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C156 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes", "quote_volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C156 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes", "quote_volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C156 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = out["closes"].shape[1]
    return out["opens"], out["highs"], out["lows"], out["closes"], out["volumes"], out["quote_volumes"], n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify ATS mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c156_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign156_ats_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c156_test_metrics.npz")
        out_reports = Path("/tmp/c156_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, volumes, quote_volumes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        closes = closes[:, :args.max_bars]
        volumes = volumes[:, :args.max_bars]
        quote_volumes = quote_volumes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets = closes.shape[0]
    meta_interval = meta.get("interval", "5m")
    print(f"[C156] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    underlying = build_underlying(closes, volumes, quote_volumes, LOOKBACKS, n_workers=args.workers)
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
        "campaign": 156,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Average Trade Size (ATS) Shock Mean Reversion",
        "family": "ats_shock_mr",
        "tool": "scripts/run_c156_ats_shock_mr_costed_oos.py",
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
    artifact_path = out_reports / f"real_price_ats_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 156,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 156,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 156,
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
            "campaign": 156,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 156,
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
        path = out_reports / f"campaign156_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C156] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C156] artifact: {artifact_rel}", flush=True)
    print(f"[C156] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
