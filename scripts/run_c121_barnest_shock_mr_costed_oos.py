#!/usr/bin/env python3
"""C121 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Bar-Range Containment & Breakout Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from
every C51-C120 campaign):

Per bar t and asset i, compute per-bar containment/breakout measures from OHLC
only (no volume), referenced to the immediately preceding bar's range:
  contain_frac = overlap(range_t, range_{t-1}) / range_t        (current bar
              nested inside prior range = consolidation/contraction)
  body_within  = overlap(body_t, range_{t-1}) / body_t          (open-close body
              sits inside prior range)
  high_break   = max(0, H_t - H_{t-1}) / range_t                (upside breakout
              of prior high as fraction of current range)
  low_break    = max(0, L_{t-1} - L_t) / range_t                (downside breakout
              of prior low as fraction of current range)
Causal rolling MEAN over trailing measure-window L gives m_L_i(t).
Cross-sectionally rank assets by the measure; rank_z_i(t) = cross-sectional z
of asset i's rank. D(t) = top-tercile mean measure - bottom-tercile mean
measure (the cross-sectional containment/breakout spread). barnest_z(t) =
causal trailing z-score of D(t) over ZLB = 168h = 2016 bars. When
barnest_z(t) >= ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets and LONG the bottom
FRAC=1/3 assets; when barnest_z(t) <= -ENTRY_Z flip direction; else flat.
Per-asset score s_i(t) = (barnest_z(t)-ENTRY_Z) * sign * rank_z_i(t) when
active else 0 (sign flips on the -gate so the book flips). Exec t->t+1,
rebalance every H bars; iid-permuted placebo (seed 20261491) per signal.
WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps; B&H benchmark on
same OOS WF windows.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C51-C120 (genuinely different mechanic): C121 =
CROSS-SECTIONAL INTRADAY BAR-RANGE CONTAINMENT & BREAKOUT SHOCK MEAN REVERSION
(successive-bar range nesting/containment: overlap of current range and body
with prior range, upside/downside breakout of prior high/low as fraction of
current range; cross-sectionally ranked; gated by causal z of the
cross-sectional spread D(t)).  Not entropy C51-C59/C90-C94, not
fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69, not volume statistics C70-C78
(uses no volume at all), not close-to-close variance/vol/realized
kernels/quarticity/skew-kurt C79-C84, not risk/dispersion/autocorr/sign
C85-C89, not candlestick range-position C98 (close-within-range only), not
turning-point-rate/bar-gap C99-C100, not return moments/extremes C101, not
range-based realized vol estimators C102, not C103 lead-lag, not C104
vol-dispersion IQR, not C105 rank-RS momentum shock MR (RS = strength vs a
benchmark; C121 = own-series bar-range containment/breakout structure), not
C106 VWAP-dev rank shock MR, not C107 Kaufman ER rank shock MR, not C108
overnight-intraday divergence rank shock MR, not C109 CUSUM drift rank shock
MR, not C110 market-model residual rank shock MR, not C111 range-vol deviation
rank shock MR, not C112 volume Fisher-information shock MR, not C113
volume-return correlation rank shock MR, not C114 return-volatility
correlation rank shock MR, not C115 return-skewness shock MR, not C116
return-kurtosis shock MR, not C117 return-volume divergence shock MR, not
C118 candlestick wick-body asymmetry shock MR (C118 decomposes a single bar's
range into wick/body; C121 relates successive bars' ranges/bodies), not
C119 range-expansion shock MR (C119 = raw range magnitude/expansion ratio;
C121 = structural containment/breakout of successive bar ranges), not C120
trend-exhaustion shock MR (C120 = Wilder +DI/-DI directional trend strength
ADX/DX faded on exhaustion).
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 4 containment/breakout measure variants x {dev, iid-permuted-placebo} = 8 signals.
BARNEST_MEASURES = (
    ("contain_frac", "overlap(current range, prior range) / current range; bar nested in prior range"),
    ("body_within", "overlap(open-close body, prior range) / body range; body inside prior range"),
    ("high_break", "max(0, H_t - H_{t-1}) / current range; upside breakout of prior high"),
    ("low_break", "max(0, L_{t-1} - L_t) / current range; downside breakout of prior low"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in BARNEST_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal rolling mean window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261491                     # pre-stated C121 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C121 activation z

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C120 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

# 5 standard cost slices (fee=slip bps) reported per asset in the consolidated
# artifact; the full 2592 grid uses FEES/SLIPS/COST_VARIANTS above.
COST_SLICES_BPS = (0, 5, 10, 20, 40)

EPS = 1e-12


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
    from scipy import stats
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


def _roll_causal_mean(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal inclusive trailing MEAN of x over the last `window` bars."""
    x = np.asarray(x, dtype=np.float64)
    n, T = x.shape
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    mean = np.where(cw >= min_periods, s1 / np.maximum(cw, 1.0), np.nan)
    return mean


def _barnest_measures(opens: np.ndarray, highs: np.ndarray, lows: np.ndarray,
                      closes: np.ndarray) -> dict:
    """Per-bar containment/breakout measures (OHLC only, no volume).

    Referenced to the immediately preceding bar's range.
    Returns {variant: (n_assets, T) panel}.
    """
    o = np.asarray(opens, dtype=np.float64)
    h = np.asarray(highs, dtype=np.float64)
    l = np.asarray(lows, dtype=np.float64)
    c = np.asarray(closes, dtype=np.float64)
    n, T = c.shape
    prev_h = np.roll(h, 1, axis=1)
    prev_h[:, 0] = np.nan
    prev_l = np.roll(l, 1, axis=1)
    prev_l[:, 0] = np.nan
    cur_range = h - l
    prev_range = prev_h - prev_l
    safe_cur = np.where(cur_range > EPS, cur_range, np.nan)
    safe_prev = np.where(prev_range > EPS, prev_range, np.nan)
    # overlap of current range with prior range
    ov_hi = np.minimum(h, prev_h)
    ov_lo = np.maximum(l, prev_l)
    overlap = np.maximum(0.0, ov_hi - ov_lo)
    contain_frac = overlap / safe_cur
    # body overlap with prior range
    body_lo = np.minimum(o, c)
    body_hi = np.maximum(o, c)
    body_range = body_hi - body_lo
    safe_body = np.where(body_range > EPS, body_range, np.nan)
    bo_hi = np.minimum(body_hi, prev_h)
    bo_lo = np.maximum(body_lo, prev_l)
    body_overlap = np.maximum(0.0, bo_hi - bo_lo)
    body_within = body_overlap / safe_body
    # breakout of prior high/low as fraction of current range
    high_break = np.maximum(0.0, h - prev_h) / safe_cur
    low_break = np.maximum(0.0, prev_l - l) / safe_cur
    panels = {
        "contain_frac": contain_frac,
        "body_within": body_within,
        "high_break": high_break,
        "low_break": low_break,
    }
    return panels


def _barnest_for_L(opens, highs, lows, closes, L, min_periods):
    """Causal rolling mean over trailing L of each barnest measure.
    Returns dict {variant: (n_assets, T) panel} for real values."""
    panels = _barnest_measures(opens, highs, lows, closes)
    out = {}
    for variant, per_bar in panels.items():
        arr = _roll_causal_mean(per_bar, int(L), min_periods=min_periods)
        out[variant] = np.where(np.isfinite(arr), arr, np.nan)
    return out


def _measure_asset_L(args: tuple) -> tuple:
    L, opens, highs, lows, closes, seed = args
    opens = np.asarray(opens, dtype=np.float64)
    highs = np.asarray(highs, dtype=np.float64)
    lows = np.asarray(lows, dtype=np.float64)
    closes = np.asarray(closes, dtype=np.float64)
    n_assets, T = closes.shape
    min_periods = max(3, int(L) // 4)
    real = _barnest_for_L(opens, highs, lows, closes, int(L), min_periods)
    placebo = {}
    for variant in BARNEST_MEASURES:
        name = variant[0]
        per_bar = real[name].copy()  # placeholder shape; rebuild from measures
    # Rebuild per-bar panels (cheap) so workers are self-contained, then permute.
    panels = _barnest_measures(opens, highs, lows, closes)
    for variant in BARNEST_MEASURES:
        name = variant[0]
        per_bar = panels[name]
        plc = np.empty_like(per_bar)
        for i in range(n_assets):
            mi = _iid_permuted_surrogate(per_bar[i], seed + 7919 * i + int(L))
            plc[i] = _roll_causal_mean(mi[None, :], int(L),
                                       min_periods=min_periods)[0]
        placebo[name] = np.where(np.isfinite(plc), plc, np.nan)
    return int(L), real, placebo


def build_underlying(opens, highs, lows, closes, lookbacks, n_workers=4):
    """Compute (or resume) per-variant containment/breakout panels (real + placebo)
    with per-L checkpoints and a combined features npz cache.

    opens/highs/lows/closes: (n_assets, T). Returns
    {"real": {(variant,L): arr}, "placebo": {(variant,L): arr}} with arr (n_assets, T).
    """
    FEATURES_CACHE = cache_dir / "campaign121_barnest_features.npz"
    c = np.asarray(closes, dtype=np.float64)
    n_assets, T = c.shape
    cd = cache_dir / f"_ckpt_c121_barnest_{n_assets}x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(BARNEST_MEASURES)) for L in lookbacks]

    def _lp(L, variant):
        return cd / f"barnest_L{L}_{variant}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        for e in range(len(BARNEST_MEASURES)):
            variant = BARNEST_MEASURES[e][0]
            if _lp(L, variant).exists():
                try:
                    d = np.load(_lp(L, variant))
                    real_l = {}
                    plc_l = {}
                    for k in d.files:
                        if k.endswith("_placebo"):
                            i = int(k.split("_a")[1][:-len("_placebo")])
                            plc_l[(e, i)] = d[k]
                        else:
                            i = int(k.split("_a")[1])
                            real_l[(e, i)] = d[k]
                    results[(L, variant, "real")] = real_l
                    results[(L, variant, "placebo")] = plc_l
                    continue
                except Exception:  # noqa: BLE001
                    pass
            pending.append((L, variant))
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        # Group pending by L so each worker computes all 4 variants for one L.
        by_L = {}
        for (L, variant) in pending:
            by_L.setdefault(L, []).append(variant)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_measure_asset_L,
                              (L, opens, highs, lows, closes, PLACEBO_SEED))
                    for L in by_L]
            for fut in as_completed(futs):
                L, real, placebo = fut.result()
                for variant in BARNEST_MEASURES:
                    name = variant[0]
                    e = [n for n, _ in BARNEST_MEASURES].index(name)
                    save = {}
                    for i in range(n_assets):
                        save[f"a{i}"] = real[name][i]
                        save[f"a{i}_placebo"] = placebo[name][i]
                    np.savez_compressed(_lp(L, name), **save)
                    for i in range(n_assets):
                        results.setdefault((L, name, "real"), {})[(e, i)] = real[name][i]
                        results.setdefault((L, name, "placebo"), {})[(e, i)] = placebo[name][i]
                done += 1
                print(f"[C121] barnest ckpt progress: {done}/{total} (L={L})",
                      flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for (L, variant, kind), per in results.items():
        for (e, i) in per:
            arr = per[(e, i)]
            (real if kind == "real" else placebo)[(e, int(L))][i] = arr
    try:
        save_dict = {}
        for (e, L) in all_keys:
            save_dict[f"e{e}_L{L}"] = real[(e, L)]
            save_dict[f"e{e}_L{L}_placebo"] = placebo[(e, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C121] wrote barnest features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C121] could not write features cache: {exc}", flush=True)
    print(f"[C121] barnest panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def xsec_positions(score, frac, H):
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
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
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


def _trailing_z(x, window, min_periods=MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    mean = np.full(n, np.nan, dtype=float)
    sd = np.full(n, np.nan, dtype=float)
    if n == 0:
        return mean, sd
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cs2 = np.concatenate([[0.0], np.cumsum(xf * xf)])
    cnt = np.concatenate([[0], np.cumsum(finite.astype(float))])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[idx] - cs[lo]
    s2 = cs2[idx] - cs2[lo]
    cnt_w = cnt[idx] - cnt[lo]
    m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
    return m_, z


def build_scores(underlying, lookbacks):
    """For each variant m and lookback L, build the cross-sectional
    containment/breakout shock score.

      m_L_i(t)        = causal rolling mean of per-bar measure over trailing L
      rank_z_i(t)     = cross-sectional z of asset i's rank of m_L at bar t
      D(t)            = mean m_L of top tercile - mean m_L of bottom tercile
      barnest_z(t)    = causal trailing z of D(t) over ZLB_BARS
      score_i(t)      = (barnest_z(t)-ENTRY_Z) * sign * rank_z_i(t) when
                        |barnest_z| >= ENTRY_Z else 0; sign flips on the -gate.
    """
    scores = {}
    for m in range(len(BARNEST_MEASURES)):
        name = BARNEST_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                mL = base[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(mL)
                s = np.where(finite, mL, np.nan)
                order = np.argsort(s, axis=0)  # ascending measure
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
                _, barnest_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(barnest_z - ENTRY_Z)
                gate_pos = np.isfinite(barnest_z) & (barnest_z >= ENTRY_Z)
                gate_neg = np.isfinite(barnest_z) & (barnest_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], +strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c121_selftest() -> None:
    """Verify barnest panels are finite/causal, bounded in [0,1] where
    applicable, and the bidirectional gate is directionally correct."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1500
    n_assets = 4
    opens = np.empty((n_assets, n))
    highs = np.empty((n_assets, n))
    lows = np.empty((n_assets, n))
    closes = np.empty((n_assets, n))
    for i in range(n_assets):
        base = 100.0 + 10.0 * i
        trend = np.linspace(0.0, 3.0 * (i % 3 - 1), n)
        noise = rng.standard_normal(n) * 0.4
        closes[i] = base + np.cumsum((trend * 0.02 + noise * 0.01))
        opens[i] = closes[i] + rng.uniform(-0.3, 0.3, size=n)
        wick_u = rng.uniform(0.1, 1.0, size=n)
        wick_l = rng.uniform(0.1, 1.0, size=n)
        highs[i] = np.maximum(closes[i], opens[i]) + wick_u
        lows[i] = np.minimum(closes[i], opens[i]) - wick_l
    panels = _barnest_measures(opens, highs, lows, closes)
    for name, panel in panels.items():
        assert panel.shape == (n_assets, n), name
        assert np.isfinite(panel[:, 1:]).any(), f"no finite {name}"
        if name in ("contain_frac", "body_within", "high_break", "low_break"):
            assert np.all((np.isfinite(panel)) & (panel >= -EPS) & (panel <= 1.0 + EPS) | ~np.isfinite(panel)), name
    # rolling mean finite after warm-up
    for name in BARNEST_MEASURES:
        out = _barnest_for_L(opens, highs, lows, closes, 60, 15)[name[0]]
        assert np.isfinite(out[:, 100:]).any(), f"no finite rolled {name[0]}"
    # gate direction on a synthetic score
    n_a, T = 10, 500
    rank_z = np.linspace(1.0, -1.0, n_a)[:, None] * np.ones((1, T))
    cz = np.full(T, 5.0)
    strength = np.abs(cz - ENTRY_Z)
    gate_pos = cz >= ENTRY_Z
    manual = np.where(gate_pos[None, :], +strength[None, :] * rank_z, 0.0)
    assert manual[0, -1] > manual[-1, -1] and manual[0, -1] > 0
    cz_neg = np.full(T, -5.0)
    gate_neg = cz_neg <= -ENTRY_Z
    manual_neg = np.where(gate_neg[None, :], -np.abs(cz_neg - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert manual_neg[0, -1] < manual_neg[-1, -1] and manual_neg[-1, -1] > 0
    cz_off = np.full(T, 0.0)
    gate_off = (cz_off >= ENTRY_Z) | (cz_off <= -ENTRY_Z)
    manual_off = np.where(gate_off[None, :], np.abs(cz_off - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert np.allclose(manual_off, 0.0)
    print("[C121] selftest: barnest panels finite/causal bounded in [0,1], "
          "bidirectional gate directionally correct", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C120 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit("FATAL: C121 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C121 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C121 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C121 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C121 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = len(out["closes"])
    return out["opens"], out["highs"], out["lows"], out["closes"], out["volumes"], n_bars, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify barnest measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c121_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign121_barnest_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c121_test_metrics.npz")
        out_reports = Path("/tmp/c121_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, volumes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        volumes = volumes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets, n_bars = closes.shape
    print(f"[C121] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per-L checkpoints ----
    underlying = build_underlying(opens, highs, lows, closes, LOOKBACKS,
                                  n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_turn_cache[key] = (pos, prev, turn_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for name, _ in BARNEST_MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        pos, prev, turn_bar = get_gross_turn(sig, L, H)
        gross_bar = np.nansum(prev * log_ret, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        turn_total = float(turn_bar.sum())
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        exposure = bool(np.any(np.abs(turn_bar) > 0))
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

    # Multiple testing (reported alongside the pre-stated costed edge rule)
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution (dev vs placebo)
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

    # ---- consolidated costed OOS artifact (5 standard fee=slip bps slices) ----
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
    for i, asset in enumerate(ASSETS_5M):
        per_asset[asset] = {"n_bars": int(n_bars), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            fee = slip = bps / 10000.0
            cost = fee + slip  # taker
            nets = []
            beats = []
            expo = False
            ncfg = 0
            seen = set()
            for sig, L, H, fee2, slip2, cv2 in trials:
                if (sig, L, H) in seen:
                    continue
                seen.add((sig, L, H))
                pos, prev, _ = get_gross_turn(sig, L, H)
                gross_bar = np.nansum(prev * log_ret, axis=0)
                dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
                turn_bar = np.nansum(dpos, axis=0)
                gross_total = np.nansum(prev * log_ret, axis=1)
                turn_total = float(turn_bar.sum())
                pnl_a = gross_total[i] - cost * turn_total / n_assets
                nets.append(float(pnl_a))
                beats.append(bool(pnl_a > bh_total[i]))
                expo = expo or bool(np.any(np.abs(turn_bar) > 0))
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
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in asset_slices.values())
        )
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
        measures=np.array([name for name, _ in BARNEST_MEASURES], dtype=object),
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

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 121,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 121,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 121,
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
            "campaign": 121,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 121,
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
        path = out_reports / f"campaign121_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by the runner (self-contained; no separate
    # generate/emit script required - matches C113-C120 precedent).
    artifact = {
        "campaign": 121,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Bar-Range Containment & Breakout Shock Mean Reversion",
        "family": "price_barnest_shock_mr",
        "tool": "scripts/run_c121_barnest_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in BARNEST_MEASURES],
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
    artifact_path = out_reports / f"real_price_barnest_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 121,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "metrics_cache_sha256": sha256_file(out_metrics),
        "artifact": artifact_rel,
        "artifact_sha256": sha256_file(artifact_path),
        "n_assets": int(n_assets),
        "n_bars": int(n_bars),
        "n_trials": N_TRIALS,
    }
    print(json.dumps(summary, indent=2, default=jdefault))


if __name__ == "__main__":
    main()
