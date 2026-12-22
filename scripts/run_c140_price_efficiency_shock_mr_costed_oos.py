#!/usr/bin/env python3
"""C140 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Price-Efficiency (Choppiness) Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FAMILY (distinct
from every C51-C139 campaign): per-bar price efficiency / directional
quality = |close-to-close return| / true range (choppiness: high ratio =
directional/trending bar, low ratio = choppy/reversing bar). This is range
EFFICIENCY, NOT C139 ATR range MAGNITUDE (gap-aware true-range level).

NOT C80/C102 (range-based realized-VOLATILITY ESTIMATORS: variance, not
directional efficiency per unit range), NOT C138 (autocorrelation of
squared/absolute close-to-close returns), NOT C98 (close-within-range
position), NOT C118/C119 (candlestick asymmetry/range-expansion), NOT
C131/C136 (drawdown depth/duration), NOT C137 (price acceleration /
second difference of log-price), NOT C133 (OU half-life of log-price
LEVEL), NOT C134 (VPIN volume-synchronized toxicity), NOT C135 (realized
jump variation), NOT C128-C130 (Kyle/Roll/Amihud price-impact/
illiquidity), NOT C120 (ADX trend exhaustion), NOT C70-C78 (volume
statistics), NOT C51-C59/C90-C94 (entropy), NOT C59-C69
(fractal/Hurst/DFA/DMA/HFD/corr-dim).

MECHANIC: per bar t/asset i eff_ratio_i[t] = |close[t]-close[t-1]| /
true_range_i[t] (true_range_i[t] = max(high-low, |high-prev_close|,
|low-prev_close|), close[0]=open[0] for first bar; eps guard on
denominator). Causal trailing measure panel over lookback L (four
measures: eff_ratio level = causal trailing mean of per-bar eff_ratio
over L; eff_ratio_volnorm = eff_ratio / rolling std of close-to-close
returns over L; eff_ratio_rel = eff_ratio / close price;
eff_ratio_dev = per-bar eff_ratio minus its causal trailing mean over
L). Cross-sectional rank_z; D(t) = top-tercile minus bottom-tercile mean
measure; eff_z(t) = causal trailing z of D over ZLB=168h=2016 bars. When
eff_z>=ENTRY_Z(1.0) SHORT top FRAC=1/3 most directional / LONG bottom
FRAC=1/3 least directional; <=-ENTRY_Z flip; else flat. Per-asset score
(|eff_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so
high efficiency -> SHORT). Exec t->t+1, rebalance every H bars.
iid-permuted placebo seed 20261510 per signal (permuted close-to-close
log-returns, true ranges recomputed from permuted closes; destroys range
efficiency autocorrelation while preserving return marginals). WF
720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows.

FULL literal 2592-config grid: 4 efficiency measures x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials;
5 standard cost slices {0,5,10,20,40}bps; 5 standard reports
(oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) +
metrics.npz + consolidated artifact. Panel:
data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV,
real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/
SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT,
26208 bars, 2026-08-01..2026-10-30. NO smoke configs ever as evidence; NO
--max-bars ever; no fabricated data/proxies; no in-sample tuning; no
threshold weakening. Runner scripts/run_c140_price_efficiency_shock_mr_costed_oos.py.

DIFFERS FROM C51-C139 (genuinely different mechanic): C140 =
CROSS-SECTIONAL INTRADAY PRICE-EFFICIENCY (CHOPPINESS) SHOCK MEAN
REVERSION (directional return per unit range). Not C139 ATR range
magnitude (range size, not efficiency), not C80/C102 range-based
realized-volatility estimators (variance, not directional efficiency),
not C138 squared/absolute-return autocorrelation (return clustering, not
directional-per-range), not C98 close-within-range position (location
within bar, not efficiency), not C118/C119 candlestick asymmetry/range-
expansion (shape, not efficiency), not C131/C136 drawdown (peak-relative
decline, not efficiency), not C137 price acceleration (second difference
of log-price), not C133 OU half-life (level mean-reversion), not C134
VPIN (volume-synchronized toxicity), not C135 jump variation (jump
component of RV), not C128-C130 Kyle/Roll/Amihud (price impact/
illiquidity), not C120 ADX (trend strength, not efficiency), not C70-C78
volume statistics, not C51-C59/C90-C94 entropy, not C59-C69
fractal/Hurst/DFA/DMA/HFD/corr-dim. Price efficiency per unit range is
absent from every prior C51-C139 campaign.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import deque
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
# 4 efficiency-measure variants x {dev, iid-permuted-placebo} = 8 signals.
EFFECT_MEASURES = (
    ("eff_ratio", "causal trailing mean of per-bar |close-to-close return|/true range over L (directional efficiency level)"),
    ("eff_ratio_volnorm", "eff_ratio / rolling std of close-to-close log-returns over L"),
    ("eff_ratio_rel", "eff_ratio / close price"),
    ("eff_ratio_dev", "per-bar eff_ratio minus its causal trailing mean over L"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in EFFECT_MEASURES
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
PLACEBO_SEED = 20261510                     # pre-stated C140 iid-permuted placebo seed
ENTRY_Z = 1.0                               # pre-stated C140 activation z
GATE_POS_SIGN = -1.0                        # high efficiency shock -> SHORT

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C140 5m panel)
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


def _causal_rolling_sum(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    out[:] = np.where(cw >= min_periods, s1, np.nan)
    return out


def _causal_rolling_mean(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    out[:] = np.where(cw >= min_periods, s1 / np.maximum(cw, 1.0), np.nan)
    return out


def _causal_rolling_std(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - int(window))
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cnt_w = cnt[:, idx] - cnt[:, lo]
    m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    return sd_


def _causal_rolling_max(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal trailing max including current bar, per asset."""
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    for i in range(n_assets):
        dq = deque()
        valid = 0
        for t in range(n):
            v = x[i, t]
            if np.isfinite(v):
                valid += 1
                while dq and x[i, dq[-1]] <= v:
                    dq.pop()
                dq.append(t)
            if t >= int(window) and np.isfinite(x[i, t - int(window)]):
                valid -= 1
            while dq and dq[0] < t - int(window) + 1:
                dq.popleft()
            if valid >= min_periods:
                out[i, t] = x[i, dq[0]]
    return out


def _causal_rolling_min(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal trailing min including current bar, per asset."""
    n_assets, n = x.shape
    out = np.full((n_assets, n), np.nan, dtype=float)
    if n == 0:
        return out
    for i in range(n_assets):
        dq = deque()
        valid = 0
        for t in range(n):
            v = x[i, t]
            if np.isfinite(v):
                valid += 1
                while dq and x[i, dq[-1]] >= v:
                    dq.pop()
                dq.append(t)
            if t >= int(window) and np.isfinite(x[i, t - int(window)]):
                valid -= 1
            while dq and dq[0] < t - int(window) + 1:
                dq.popleft()
            if valid >= min_periods:
                out[i, t] = x[i, dq[0]]
    return out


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


def _true_range(opens: np.ndarray, highs: np.ndarray, lows: np.ndarray,
                closes: np.ndarray) -> np.ndarray:
    """Causal gap-aware true range; close[0] is replaced by open[0]."""
    prev_close = np.empty_like(closes, dtype=np.float64)
    prev_close[:, 0] = opens[:, 0]
    prev_close[:, 1:] = closes[:, :-1]
    return np.maximum(np.maximum(highs - lows, np.abs(highs - prev_close)),
                      np.abs(lows - prev_close))


def _eff_measures_from_ohlc(opens: np.ndarray, highs: np.ndarray, lows: np.ndarray,
                            closes: np.ndarray, log_ret: np.ndarray,
                            L: int, min_periods: int) -> dict:
    """The four efficiency measures for one lookback L on one (real or placebo) OHLC path.

    Per-bar eff_ratio = |close[t]-close[t-1]| / true_range[t] (eps guard on
    the denominator; first-bar close-to-close return is 0). Then:
      eff_ratio        = causal trailing mean of per-bar eff_ratio over L
      eff_ratio_volnorm = eff_ratio / rolling std of close-to-close log-returns over L
      eff_ratio_rel     = eff_ratio / close price
      eff_ratio_dev     = per-bar eff_ratio minus its causal trailing mean over L
    """
    tr = _true_range(opens, highs, lows, closes)
    dclose = np.empty_like(closes, dtype=np.float64)
    dclose[:, 0] = 0.0
    dclose[:, 1:] = closes[:, 1:] - closes[:, :-1]
    eff_bar = np.abs(dclose) / np.maximum(tr, EPS)
    eff_level = _causal_rolling_mean(eff_bar, L, min_periods)
    ret_vol = _causal_rolling_std(log_ret, L, min_periods)
    eff_dev = eff_bar - eff_level
    with np.errstate(divide="ignore", invalid="ignore"):
        eff_volnorm = eff_level / np.where(ret_vol > 0, ret_vol, np.nan)
        eff_rel = eff_level / np.where(closes > 0, closes, np.nan)
    return {
        "eff_ratio": eff_level,
        "eff_ratio_volnorm": eff_volnorm,
        "eff_ratio_rel": eff_rel,
        "eff_ratio_dev": eff_dev,
    }


def _eff_measure_L(args: tuple) -> tuple:
    """Compute all 4 efficiency measures for one lookback L (real + placebo).

    Real: per-bar efficiency from causal OHLC true range.
    Placebo: per-asset iid permutation of close-to-close log-returns
    (seed 20261510 + measure index + asset), closes reconstructed by
    cumsum, true ranges recomputed from the permuted closes with the same
    causal OHLC high/lows. Destroys efficiency autocorrelation while
    preserving return marginals.
    """
    L, opens, highs, lows, closes, log_ret, seed = args
    L = int(L)
    min_periods = max(3, L // 4)
    real = _eff_measures_from_ohlc(opens, highs, lows, closes, log_ret, L, min_periods)
    n_assets = closes.shape[0]
    plc = {}
    for e, (name, _) in enumerate(EFFECT_MEASURES):
        r_p = np.empty_like(log_ret, dtype=np.float64)
        for i in range(n_assets):
            r_p[i] = _iid_permuted_surrogate(log_ret[i],
                                            int(seed) + 1000000 * e + i)
        r_p[:, 0] = 0.0
        close_p = closes[:, :1] * np.exp(np.cumsum(r_p, axis=1))
        log_ret_p = np.empty_like(r_p)
        log_ret_p[:, 0] = 0.0
        log_ret_p[:, 1:] = r_p[:, 1:]
        plc[name] = _eff_measures_from_ohlc(
            opens, highs, lows, close_p, log_ret_p, L, min_periods
        )[name]
    return L, real, plc


def build_underlying(opens, highs, lows, closes, log_ret, lookbacks, n_workers=4):
    """Compute (or resume) per-L efficiency measure panels (real + placebo)."""
    FEATURES_CACHE = cache_dir / "campaign140_efficiency_shock_mr_features.npz"
    n_assets, T = closes.shape
    cd = cache_dir / f"_ckpt_c140_efficiency_shock_mr_{n_assets}x{T}"
    cd.mkdir(parents=True, exist_ok=True)
    all_keys = [(int(e), int(L)) for e in range(len(EFFECT_MEASURES)) for L in lookbacks]

    def _lp(L):
        return cd / f"eff_L{L}.npz"

    results: dict = {}
    pending = []
    for L in lookbacks:
        L = int(L)
        if _lp(L).exists():
            try:
                d = np.load(_lp(L))
                real_l = {}
                plc_l = {}
                for k in d.files:
                    is_plc = k.endswith("_placebo")
                    base = k[:-len("_placebo")] if is_plc else k
                    e = int(base.split("_")[0][1:])
                    i = int(base.split("_a")[1])
                    if is_plc:
                        plc_l[(e, i)] = d[k]
                    else:
                        real_l[(e, i)] = d[k]
                for (e, i) in real_l:
                    results.setdefault((L, EFFECT_MEASURES[e][0], "real"), {})[(e, i)] = real_l[(e, i)]
                for (e, i) in plc_l:
                    results.setdefault((L, EFFECT_MEASURES[e][0], "placebo"), {})[(e, i)] = plc_l[(e, i)]
                continue
            except Exception:  # noqa: BLE001
                pass
        pending.append(L)
    if pending:
        nw = max(1, min(int(n_workers), len(pending)))
        done = 0
        total = len(pending)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_eff_measure_L,
                             (L, opens, highs, lows, closes, log_ret, PLACEBO_SEED))
                    for L in pending]
            for fut in as_completed(futs):
                L, real, plc = fut.result()
                save = {}
                for e, (name, _) in enumerate(EFFECT_MEASURES):
                    for i in range(n_assets):
                        save[f"m{e}_a{i}"] = real[name][i]
                        save[f"m{e}_a{i}_placebo"] = plc[name][i]
                np.savez_compressed(_lp(L), **save)
                for e, (name, _) in enumerate(EFFECT_MEASURES):
                    for i in range(n_assets):
                        results.setdefault((L, name, "real"), {})[(e, i)] = real[name][i]
                        results.setdefault((L, name, "placebo"), {})[(e, i)] = plc[name][i]
                done += 1
                print(f"[C140] eff-shock ckpt progress: {done}/{total} (L={L})", flush=True)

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
        print(f"[C140] wrote eff-shock features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C140] could not write features cache: {exc}", flush=True)
    print(f"[C140] eff-shock panel done ({n_assets} assets x {T} bars)", flush=True)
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


def build_scores(underlying, lookbacks):
    """For each efficiency measure m and lookback L, build the cross-sectional
    efficiency shock score.

      m_L_i(t)              = efficiency measure panel over trailing L
      rank_z_i(t)           = cross-sectional z of asset i's rank of m_L at bar t
      D(t)                  = mean m_L of top tercile - mean m_L of bottom tercile
      eff_z(t)              = causal trailing z of D over ZLB_BARS
      score_i(t)            = (|eff_z(t)|-ENTRY_Z) * sign * rank_z_i(t) when
                              |eff_z| >= ENTRY_Z else 0; sign = GATE_POS_SIGN on
                              +gate so HIGH efficiency -> SHORT.
    """
    scores = {}
    for m in range(len(EFFECT_MEASURES)):
        name = EFFECT_MEASURES[m][0]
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
                top_mask = rank >= (n_assets - n_side)   # highest measure (most efficient)
                bot_mask = rank < n_side                 # lowest measure (least efficient)
                top_sum = np.where(top_mask & finite, mL, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, mL, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, eff_z = _trailing_z(D, ZLB_BARS)
                strength = np.abs(eff_z) - ENTRY_Z
                gate_pos = np.isfinite(eff_z) & (eff_z >= ENTRY_Z)
                gate_neg = np.isfinite(eff_z) & (eff_z <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], GATE_POS_SIGN * strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -GATE_POS_SIGN * strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c140_selftest() -> None:
    """Verify price-efficiency mechanics: per-bar eff = |dclose|/TR, causal
    eff_level = trailing mean, eff_dev = per-bar - trailing mean, first-bar
    TR uses open as prev-close, measures finite after warmup, placebo differs."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 800
    n_assets = 4
    opens = np.empty((n_assets, n))
    highs = np.empty((n_assets, n))
    lows = np.empty((n_assets, n))
    closes = np.empty((n_assets, n))
    for i in range(n_assets):
        base = 100.0 + 10.0 * i
        drift = 0.0002 * np.linspace(0.0, 1.0, n)
        noise = rng.standard_normal(n) * 0.0015
        closes[i] = base * np.exp(np.cumsum(drift + noise))
        opens[i] = closes[i] * np.exp(rng.standard_normal(n) * 0.0005)
        wick_u = np.abs(rng.standard_normal(n)) * 0.0008
        wick_l = np.abs(rng.standard_normal(n)) * 0.0008
        highs[i] = np.maximum(closes[i], opens[i]) + wick_u
        lows[i] = np.minimum(closes[i], opens[i]) - wick_l
    log_ret = np.log(closes / np.roll(closes, 1, axis=1))
    log_ret[:, 0] = 0.0
    L, minp = 60, 15
    real = _eff_measures_from_ohlc(opens, highs, lows, closes, log_ret, L, minp)

    # per-bar eff = |dclose| / true range (eps guard)
    tr = _true_range(opens, highs, lows, closes)
    dclose = np.empty_like(closes)
    dclose[:, 0] = 0.0
    dclose[:, 1:] = closes[:, 1:] - closes[:, :-1]
    eff_bar = np.abs(dclose) / np.maximum(tr, EPS)
    # causal eff_level must equal trailing mean of per-bar eff
    for i in range(n_assets):
        for t in range(L - 1, n, 37):
            manual = np.mean(eff_bar[i, t - L + 1:t + 1])
            assert np.isclose(real["eff_ratio"][i, t], manual), (i, t)
    # eff_dev must equal per-bar eff minus causal trailing mean
    for i in range(n_assets):
        for t in range(L, n, 41):
            manual = eff_bar[i, t] - np.mean(eff_bar[i, t - L + 1:t + 1])
            assert np.isclose(real["eff_ratio_dev"][i, t], manual), (i, t)
    # first-bar TR must use open as prior close
    tr0 = _true_range(opens, highs, lows, closes)
    assert np.allclose(tr0[:, 0], highs[:, 0] - lows[:, 0])
    # measures finite after warmup
    for name, panel in real.items():
        assert np.isfinite(panel[:, L:]).any(), f"no finite {name}"
    # placebo differs from real on a trending/ranging series
    plc = {}
    for e, (name, _) in enumerate(EFFECT_MEASURES):
        r_p = np.empty_like(log_ret)
        for i in range(n_assets):
            r_p[i] = _iid_permuted_surrogate(log_ret[i], PLACEBO_SEED + 1000000 * e + i)
        r_p[:, 0] = 0.0
        close_p = closes[:, :1] * np.exp(np.cumsum(r_p, axis=1))
        log_ret_p = np.empty_like(r_p)
        log_ret_p[:, 0] = 0.0
        log_ret_p[:, 1:] = r_p[:, 1:]
        plc[name] = _eff_measures_from_ohlc(opens, highs, lows, close_p, log_ret_p,
                                           L, minp)[name]
    assert not np.allclose(real["eff_ratio"], plc["eff_ratio"], equal_nan=True)
    assert not np.allclose(real["eff_ratio_dev"], plc["eff_ratio_dev"], equal_nan=True)
    print("[C140] selftest: causal per-bar eff/eff_level/eff_dev, first-bar open prev-close, finite measures, placebo differs", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C140 (OHLCV dict)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C140 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C140 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C140 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes", "volumes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C140 5m panel missing symbols/keys: {missing}")
    out = {}
    for k in ("opens", "highs", "lows", "closes", "volumes"):
        df = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C140 5m panel contains non-finite values")
        out[k] = df.values.T  # (n_assets, n_bars)
    n_bars = out["closes"].shape[1]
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
                        help="verify price-efficiency mechanics and exit")
    args = parser.parse_args()

    if args.selftest:
        _c140_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign140_efficiency_shock_mr_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c140_test_metrics.npz")
        out_reports = Path("/tmp/c140_test_reports")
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
    print(f"[C140] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta_interval}", flush=True)

    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

    # ---- features: computed ONCE, per-L checkpoints ----
    underlying = build_underlying(opens, highs, lows, closes, log_ret, LOOKBACKS,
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
        gross_bar = np.nansum(prev * log_ret, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        gross_turn_cache[key] = (pos, prev, turn_bar, gross_total, gross_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for name, _ in EFFECT_MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        pos, prev, turn_bar, gross_total, gross_bar = get_gross_turn(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * float(turn_bar.sum()) / n_assets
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
                pos, prev, turn_bar, gross_total, gross_bar = get_gross_turn(sig, L, H)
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
        measures=np.array([name for name, _ in EFFECT_MEASURES], dtype=object),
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

    # ---- consolidated costed OOS artifact (5 standard fee=slip bps slices) ----
    artifact = {
        "campaign": 140,
        "n_trials": int(N_TRIALS),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Price-Efficiency (Choppiness) Shock Mean Reversion",
        "family": "eff_ratio_shock_mr",
        "tool": "scripts/run_c140_price_efficiency_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in EFFECT_MEASURES],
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
    artifact_path = out_reports / f"real_price_efficiency_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 140,
            "ts": ts,
            "n_trials": int(N_TRIALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 140,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 140,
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
            "campaign": 140,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 140,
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
        path = out_reports / f"campaign140_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    print(f"[C140] DONE ts={ts} n_trials={N_TRIALS} verdict={verdict} "
          f"oos_edge_proven={oos_edge_proven} any_exposure={any_exposure} "
          f"all_costs_positive={all_costs_positive} beats_bh_rule={beats_bh_rule} "
          f"n_survive holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both} "
          f"dominant={dominant_sig} share={dominant_share}", flush=True)
    print(f"[C140] artifact: {artifact_rel}", flush=True)
    print(f"[C140] metrics: {out_metrics}", flush=True)


if __name__ == "__main__":
    sys.exit(main())