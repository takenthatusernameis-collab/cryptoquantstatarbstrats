#!/usr/bin/env python3
"""
C133 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE WINDOW-LEVEL
DISTRIBUTION-SHAPE MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C132 and
not any legacy lineage).  C133 is GENUINELY DISTINCT from:
  C132 (close-to-close RETURN normalized by trailing close-price RANGE -- C132
        measures range-normalized return extremity, not CLOSE-PRICE window
        distribution shape),
  C131 (close-price WINDOW-LEVEL point structure: percentile position / record
        high count / time above mean / range position -- C133 measures the
        window's full DISTRIBUTION SHAPE: skewness, excess kurtosis, Bowley
        quartile skewness, tail ratio),
  C122 (close-LOG-price LEVEL iqr/cv/skew/kurt -- C133 uses the LINEAR close
        price c=close[t], not log_price, and a distribution-shape statistic
        including Bowley quartile skewness and tail ratio),
  C130 (close-price RETURN SIGN-STREAK mean reversion), C128 (return RANK
  autocorrelation), C129 (cross-asset Pearson correlation of returns),
  C127 (cardinal return autocorrelation), C126 (linear-trend detrended LEVEL
  residual autocorrelation), C125 (close-price LEVEL rank autocorrelation),
  C124 (close-price LEVEL autocorrelation), C123 (close-price quantile-ratio
  extremity), C121 (close-log-price DRIFT T-STATISTIC), C120 (trailing
  peak-drawdown / drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/
  C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/C90-C94,
  fractal/Hurst/DFA C59-C69, and all legacy lineages INCLUDING legacy_c131
  drawdown-from-peak (spot OHLCV WF 720/168/168, campaign290 10x26208 -- C133
  uses the price-only close-only campaign70 10x315648 perp_close/log_price
  panel and a completely different close-price WINDOW-LEVEL DISTRIBUTION-SHAPE
  statistic). Price-only close-only from perp_close (no OHLC, no volume, no
  beta/residual/session). real_data_only=true; fabricated_data=false.

Mechanic (per asset i, bar t, c_i[t]=close_i[t] LINEAR close; causal trailing
window of closes [t-L+1,t]; four close-only close-price window-LEVEL
distribution-shape measures):
  close_level_skew_L          = adjusted Fisher-Pearson skewness of the window
                                closes c (bias-corrected; 0.0 if degenerate).
  close_level_excess_kurt_L   = excess kurtosis of the window closes c
                                (bias-corrected, Fisher normal=0; 0.0 if
                                degenerate).
  close_level_bowley_skew_L   = ((q75+q25)-2*median)/(q75-q25); 0.5 if
                                q75==q25.
  close_level_tail_ratio_L    = (max-min)/max(abs(median-min), abs(max-median));
                                0.5 if the denominator is degenerate (0).
  NaN for t<L-1 (need full window); finite for t>=L-1; no interior/gap NaN;
  degenerate zero-range window -> 0.5 for tail_ratio and bowley (when q75==q25)
  and 0.0 for skew/excess_kurt; the others computed normally when well-defined.
  Four measures: close_level_skew, close_level_excess_kurt,
  close_level_bowley_skew, close_level_tail_ratio.
  Higher measure => window distribution shape more extreme/asymmetric => fade
  extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).
  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top
  FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of
  D over ZLB=2016 bars; NaN-score bars flat.
  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
  gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
  (flip), 0 otherwise.
  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
  per-asset iid permutation of finite c (seed 20261757, per-asset offsets),
  preserving price marginal/NaN pattern and destroying serial/level/trend
  structure; recompute all four measures from the permuted close path.
  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg
  dollar-neutral perp PnL, costs on turnover (taker=fee+slip;
  maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):
  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
  rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,
  0.0002} x 2 cost variants {taker,maker_blend} = 2592.
  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0;
  eps 1e-12; placebo seed 20261757.
  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Fail-closed edge rule (pre-stated, not tunable):
  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0
  AND OOS net beats B&H on same WF 12/3/3 test windows; else
  COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# ---- pre-registered grid ------------------------------------------------
MEASURES = ("close_level_skew", "close_level_excess_kurt",
            "close_level_bowley_skew", "close_level_tail_ratio")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
SIGNAL_MEASURE = {}
for _s in SIGNALS:
    _suffix = "_dev" if _s.endswith("_dev") else "_placebo"
    SIGNAL_MEASURE[_s] = _s[: -len(_suffix)]
REBALANCES = (1, 4, 12)
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12
PLACEBO_SEED = 20261757
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
COST_SLICES_BPS = (0, 5, 10, 20, 40)
BAR_MS = 300_000
N_SIDE_TERCILE = 3
ENTRY_Z = 1.0
N_TRIALS = (len(MEASURES) * 2 * len(LOOKBACKS) * len(REBALANCES) *
            len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = ("ADAUSDT", "AVAXUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT",
             "DOTUSDT", "ETHUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")

# ---- family-specific constants ------------------------------------------
FAMILY = ("price_only_close_only_cross_sectional_close_price_window_"
          "distribution_shape_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1
PCT_CHUNK = 512  # rows per chunk in the exact window scan

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jdefault(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, pd.Timestamp):
        return str(o)
    raise TypeError(str(type(o)))


def pd_ts(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S+00:00")


# ---------------------------------------------------------------- multiple testing
def holm_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    factors = (m - np.arange(m)).astype(float)
    adj = np.maximum.accumulate(ranked * factors)
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out, out <= ALPHA


def bh_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    ranks = np.arange(1, m + 1).astype(float)
    adj = ranked * m / ranks
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out, out <= ALPHA


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return 1.0
    mean = float(np.mean(d))
    sd = float(np.std(d))
    if sd <= 0:
        return 1.0 if mean <= 0 else 0.0
    t = mean / (sd / math.sqrt(len(d)))
    return float(stats.t.sf(t, len(d) - 1))


# ------------------------------------------------------- iid placebo
def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _iid_permuted_matrix(x: np.ndarray, seed: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# -------------------------------------------------------------- trailing z
def cross_sectional_z(x: np.ndarray) -> np.ndarray:
    """Per-bar cross-sectional z-score across assets (NaN-aware)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("cross_sectional_z expects a 2-D matrix")
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - mu[None, :]) / np.where(sd[None, :] > 0, sd[None, :], np.nan)
    return np.where(np.isfinite(x) & np.isfinite(mu)[None, :]
                    & np.isfinite(sd)[None, :] & (sd[None, :] > 0), z, np.nan)


def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware),
    computed along the last axis (bar axis).

    Returns (mean, z).  z is NaN where the trailing window has fewer than
    `min_periods` finite values or zero variance; otherwise finite.  Once x is
    finite on the gap-free panel, z stays finite (no interior/gap NaN).
    """
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    mean = np.full_like(x, np.nan, dtype=float)
    sd = np.full_like(x, np.nan, dtype=float)
    z = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return mean, z
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cs2 = np.concatenate([zero, np.cumsum(xf * xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    s2 = cs2[..., idx] - cs2[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((c >= min_periods) & (var > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        zz = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    zz = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0),
                  zz, np.nan)
    return m, zz


def trailing_z_finite(x: np.ndarray, window: int) -> np.ndarray:
    """Causal trailing z that is finite wherever x is finite (c>=1).

    Degenerate zero-variance windows yield z=0.0 rather than NaN, so the
    output is finite for every t where x is finite on the gap-free panel.
    Computed along the last axis (bar axis).
    """
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    out = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cs2 = np.concatenate([zero, np.cumsum(xf * xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    s2 = cs2[..., idx] - cs2[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    m = s1 / np.maximum(c, 1.0)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        zz = np.where(sd_ > 0, (x - m) / np.where(sd_ > 0, sd_, 1.0), 0.0)
    out = np.where(finite, zz, np.nan)
    return out


def trailing_mean(x: np.ndarray, window: int) -> np.ndarray:
    """Causal trailing mean of x over `window` bars (min_periods=1),
    computed along the last axis (bar axis).
    """
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    out = np.full_like(x, np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    zero = np.zeros_like(x[..., :1])
    cs = np.concatenate([zero, np.cumsum(xf, axis=-1)], axis=-1)
    cnt = np.concatenate([zero, np.cumsum(finite.astype(float), axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[..., idx] - cs[..., lo]
    c = cnt[..., idx] - cnt[..., lo]
    out = np.where(finite, s1 / np.maximum(c, 1.0), np.nan)
    return out


def _cross_sectional_rank_z(s: np.ndarray) -> np.ndarray:
    """rank_z_i[t] = cross-sectional z of the cross-sectional rank of s across
    assets.  Higher s -> higher rank value.  NaN s -> excluded."""
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    finite = np.isfinite(s)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(s_fill, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank = np.where(finite, rank, np.nan)
    return cross_sectional_z(rank)


def _D_spread(s: np.ndarray, frac: float = FRAC) -> np.ndarray:
    """D(t) = mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile)."""
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(s)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(-s_fill, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank = np.where(finite, rank, np.nan)
    top_mask = (rank < n_side) & finite
    bot_mask = (rank >= (n_assets - n_side)) & finite
    top_sum = np.where(top_mask, s_fill, 0.0).sum(axis=0)
    top_cnt = top_mask.sum(axis=0).astype(float)
    bot_sum = np.where(bot_mask, s_fill, 0.0).sum(axis=0)
    bot_cnt = bot_mask.sum(axis=0).astype(float)
    top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
    bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
    out = top_mean - bot_mean
    return np.where((top_cnt >= 1) & (bot_cnt >= 1), out, np.nan)


def _positions_from_z(z: np.ndarray, oir_z: np.ndarray, H: int) -> np.ndarray:
    """Fade/flip tercile positions scaled by gate_strength and the per-asset
    cross-sectional z, held H bars and shifted t -> t+1 (causal).

    sign = -1 on +gate (fade: short top tercile / long bottom tercile),
    +1 on -gate (flip: long top tercile / short bottom tercile), 0 otherwise;
    gate_strength = max(|oir_z| - ENTRY_Z, 0).
    pos_i(t) = gate_strength * sign * z_i[t] for every asset i (z has
    cross-sectional mean 0, so positions are exactly dollar-neutral).
    """
    z = np.asarray(z, dtype=np.float64)
    oir_z = np.asarray(oir_z, dtype=float)
    n_assets, n_bars = z.shape
    fade_gate = oir_z >= ENTRY_Z
    flip_gate = oir_z <= -ENTRY_Z
    dir_bar = np.where(fade_gate, -1.0, np.where(flip_gate, 1.0, 0.0))
    gate_strength = np.maximum(np.abs(oir_z) - ENTRY_Z, 0.0)
    pos = (dir_bar[None, :] * gate_strength[None, :]) * z
    # hold H bars via segment-start, then shift t -> t+1
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return np.where(np.isfinite(pos_held), pos_held, 0.0)


def cost_rate(fee: float, slip: float, variant: str) -> float:
    if variant == "taker":
        return fee + slip
    if variant == "maker_blend":
        return 0.5 * fee + slip
    raise ValueError(f"unknown cost variant: {variant}")


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int,
                       roll_m: int):
    """Walk-forward splits by calendar month.  Returns (tr_start, tr_end,
    te_s, te_e) bar indices into the common 5m grid."""
    stamps = index.to_series()
    first = stamps.iloc[0].to_period("M")
    last = stamps.iloc[-1].to_period("M")
    months = pd.period_range(first, last, freq="M")
    splits = []
    i = 0
    while i + train_m + test_m <= len(months):
        tr_start = months[i].start_time
        tr_end = months[i + train_m - 1].end_time
        te_start = months[i + train_m].start_time
        te_end = months[i + train_m + test_m - 1].end_time
        te_s = int(stamps.searchsorted(pd.Timestamp(te_start, tz="UTC")))
        te_e = int(stamps.searchsorted(pd.Timestamp(te_end, tz="UTC"),
                                       side="right"))
        if 0 <= te_s < te_e <= len(stamps):
            splits.append((i, i + train_m - 1, te_s, te_e))
        i += roll_m
    return splits


def bh_bar(log_ret: np.ndarray) -> np.ndarray:
    """Equal-weight buy-and-hold per-bar log-return (mean across assets)."""
    return np.nanmean(log_ret, axis=0)


def cumulative_beats_bh(net_bar: np.ndarray, bh: np.ndarray,
                        splits) -> bool:
    """True iff strategy cumulative net beats cumulative B&H on EVERY WF test
    window (causal t -> t+1 positions already in net_bar)."""
    cn = np.concatenate([[0.0], np.cumsum(np.nan_to_num(net_bar, nan=0.0))])
    cb = np.concatenate([[0.0], np.cumsum(np.nan_to_num(bh, nan=0.0))])
    if len(splits) == 0:
        return False
    return all((cn[te_e] - cn[te_s]) > (cb[te_e] - cb[te_s])
               for (_tr_s, _tr_e, te_s, te_e) in splits)


# ------------------------------------------------ close-price distribution shape
def _window_chunk_distribution(row: np.ndarray, L: int, chunk: int = PCT_CHUNK):
    """Exact per-bar window-distribution-shape statistics for one asset and
    lookback.  Returns four length-n_bars arrays (NaN for t<L-1):
      skew          = adjusted Fisher-Pearson skewness (bias-corrected;
                      0.0 if degenerate / variance==0)
      excess_kurt   = excess kurtosis (bias-corrected, normal=0;
                      0.0 if degenerate / variance==0)
      bowley_skew   = ((q75+q25)-2*median)/(q75-q25); 0.5 if q75==q25
      tail_ratio    = (max-min)/max(abs(median-min), abs(max-median));
                      0.5 if the denominator is degenerate (0)
    The scan is chunked with sliding_window_view so the per-window statistics
    are vectorised without materialising a full (n, L) matrix beyond one chunk.
    """
    n = int(row.shape[0])
    skew = np.full(n, np.nan, dtype=float)
    ekurt = np.full(n, np.nan, dtype=float)
    bowley = np.full(n, np.nan, dtype=float)
    tail_ratio = np.full(n, np.nan, dtype=float)
    if n < L:
        return skew, ekurt, bowley, tail_ratio
    sw = np.lib.stride_tricks.sliding_window_view(row, L)  # (n-L+1, L)
    ts = np.arange(L - 1, n)
    n_f = float(L)
    for c0 in range(0, int(ts.size), int(chunk)):
        tt = ts[c0:c0 + int(chunk)]
        W = sw[tt - (L - 1)]  # (k, L) copy
        m = W.mean(axis=1)
        d = W - m[:, None]
        m2 = np.mean(d * d, axis=1)
        m3 = np.mean(d * d * d, axis=1)
        m4 = np.mean(d * d * d * d, axis=1)
        q = np.percentile(W, [25, 50, 75], axis=1)
        q25 = q[0]; q50 = q[1]; q75 = q[2]
        mn = W.min(axis=1)
        mx = W.max(axis=1)
        degenerate = (mx == mn)  # zero-range window per the pre-registered degenerate policy
        with np.errstate(divide="ignore", invalid="ignore"):
            # adjusted Fisher-Pearson skewness g1 = sqrt(L*(L-1))/(L-2) * m3/m2^1.5
            g1 = np.where(
                (~degenerate) & (L >= 3),
                np.sqrt(n_f * (n_f - 1.0)) / (n_f - 2.0) * m3 / np.power(m2, 1.5),
                0.0)
            # bias-corrected excess kurtosis g2 (normal=0)
            g2 = np.where(
                (~degenerate) & (L >= 4),
                ((n_f - 1.0) / ((n_f - 2.0) * (n_f - 3.0))) *
                ((n_f + 1.0) * (m4 / np.power(m2, 2.0)) - 3.0 * (n_f - 1.0)),
                0.0)
            bden = q75 - q25
            b = np.where(bden != 0, ((q75 + q25) - 2.0 * q50) / np.where(bden != 0, bden, 1.0), 0.5)
            tden = np.maximum(np.abs(q50 - mn), np.abs(mx - q50))
            tr = np.where(tden != 0, (mx - mn) / np.where(tden != 0, tden, 1.0), 0.5)
        skew[tt] = g1
        ekurt[tt] = g2
        bowley[tt] = b
        tail_ratio[tt] = tr
    return skew, ekurt, bowley, tail_ratio


def compute_distribution_shape_measures(c: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window CLOSE-PRICE WINDOW-LEVEL
    DISTRIBUTION-SHAPE measures.

    c: (n_assets, n_bars) LINEAR close price c=close[t].  For each asset i and
    bar t>=L-1 the causal trailing window of closes [t-L+1,t] yields four
    close-only close-price window-LEVEL distribution-shape measures:
      close_level_skew_L          adjusted Fisher-Pearson skewness (0.0 if degenerate)
      close_level_excess_kurt_L   excess kurtosis (0.0 if degenerate)
      close_level_bowley_skew_L   ((q75+q25)-2*median)/(q75-q25); 0.5 if q75==q25
      close_level_tail_ratio_L    (max-min)/max(abs(median-min),abs(max-median));
                                  0.5 if degenerate denominator
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.  Degenerate
    zero-range window -> 0.5 for tail_ratio and bowley (when q75==q25) and
    0.0 for skew/excess_kurt.  Price-only close-only (no OHLC, no volume,
    no beta/residual/session).  Uses LINEAR close c, not log_price.
    """
    c = np.asarray(c, dtype=np.float64)
    if c.ndim != 2:
        raise ValueError("compute_distribution_shape_measures expects a 2-D matrix")
    n_assets, n_bars = c.shape
    L = int(L)
    if L < 2:
        raise ValueError("window lookback must be >= 2")
    out = {m: np.full_like(c, np.nan) for m in MEASURES}
    if n_bars < L:
        return out
    for i in range(n_assets):
        row = c[i]
        s, e, b, tr = _window_chunk_distribution(row, L)
        out["close_level_skew"][i] = s
        out["close_level_excess_kurt"][i] = e
        out["close_level_bowley_skew"][i] = b
        out["close_level_tail_ratio"][i] = tr
    return out
