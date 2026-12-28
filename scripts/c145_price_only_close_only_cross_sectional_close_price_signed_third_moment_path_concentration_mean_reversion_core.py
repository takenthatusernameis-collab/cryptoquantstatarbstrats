#!/usr/bin/env python3
"""
C145 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE SIGNED THIRD-
MOMENT PATH-CONCENTRATION MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C145 and
not any legacy lineage).  C145 is GENUINELY DISTINCT from:
  C134 (share of trailing |d| first-moment absolute variation concentrated in
        a recent sub-window -- C145 uses the SIGNED quantity d*|d|^2 over an
        unsigned |d|^3 denominator, i.e. a direction-carrying third moment),
  C135 (share of trailing |d|^3 UNSIGNED third-moment absolute variation --
        C145's numerator carries sign via d*|d|^2, not |d|^3),
  C136 (share of trailing |d|^2 second-moment variation -- a second moment,
        not a signed third moment),
  C137 (share of trailing |d|^4 fourth-moment variation -- a fourth moment,
        not a signed third moment),
  C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew / excess
        kurtosis / Bowley quartile skewness / tail ratio of the LINEAR close
        level -- C145 measures signed third-moment path concentration, not
        level distribution shape),
  C132 (close-to-close RETURN normalized by trailing close-price RANGE --
        range-normalized return extremity; C145 uses signed third-moment
        path-concentration shares, no range normalization, no single return),
  C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time
        above mean / range position -- C145 uses signed third-moment path
        concentration, not point-in-window position),
  C122 (close-LOG-price LEVEL iqr/cv/skew/kurt -- C145 uses signed
        third-moment path shares, not log-price level moments),
  C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs
        upside absolute mean return difference -- C145 is a signed third-moment
        path-concentration share, not a mean difference),
  C141 (close-price TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift /
        activity -- C145 uses signed third-moment path concentration, not an
        epoch drift shift),
  C143 (close-price THREE-EPOCH drift term structure -- not a signed
        third-moment path-concentration share),
  C144 (close-price WINDOW EXTREME-TIMING / extrema location: when the max /
        min occurred -- C145 measures signed third-moment path concentration,
        not extrema timing),
  C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING:
        autocorrelation of |d| and |d|^2 plus largest-~10% move concentration),
  C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias /
        same-sign fraction / net drift over the whole window),
  C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness),
  C130 (close-price RETURN SIGN-STREAK run length), C128 (return RANK
  autocorrelation), C129 (cross-asset Pearson correlation of returns),
  C127 (cardinal return autocorrelation), C126 (linear-trend detrended LEVEL
  residual autocorrelation), C125 (close-price LEVEL rank autocorrelation),
  C124 (close-price LEVEL autocorrelation), C123 (close-price quantile-ratio
  extremity), C121 (close-log-price DRIFT T-STATISTIC), C120 (trailing
  peak-drawdown / drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/
  C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/C90-C94,
  fractal/Hurst/DFA C59-C69, and all legacy lineages INCLUDING legacy_c131
  drawdown-from-peak (spot OHLCV WF 720/168/168, campaign290 10x26208 -- C145
  uses the price-only close-only campaign70 10x315648 perp_close/log_price
  panel and a completely different close-price SIGNED THIRD-MOMENT PATH-
  CONCENTRATION statistic). Price-only close-only from perp_close (no OHLC, no
  volume, no beta/residual/session). real_data_only=true; fabricated_data=false.

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1]
with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's
first differences are d_i[j] for j in [t-L+2,t]; four close-only close-price
SIGNED THIRD-MOMENT PATH-CONCENTRATION measures, all scale-free signed shares
of total |d|^3 first-difference variation in the window; no range
normalization, no levels, no autocorrelation):

  signed3_recency_quarter_L = sum_{j=t-L/4+1..t} d[j]*|d[j]|^2
                             / (sum_{j=t-L+2..t}|d[j]|^3+eps)
  signed3_recency_third_L   = sum_{j=t-L/3+1..t} d[j]*|d[j]|^2
                             / (same+eps)
  signed3_recency_half_L    = sum_{j=t-L/2+1..t} d[j]*|d[j]|^2
                             / (same+eps)
  signed3_max_quarter_L     = max_{q=1..4} (sum_{j in quarter q} d[j]*|d[j]|^2)
                             / (same+eps)

where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are),
quarter/third/half sub-windows are the most recent contiguous blocks of the
window, eps=1e-12, and a zero-total-|d|^3 window yields 0.0 for all four
(no interior/gap NaN; NaN for t<L-1 as the window needs L prices). Each
signed3 measure lies in [-1,1] because |sum d*|d|^2| <= sum |d|^3.

Four measures: signed3_recency_quarter, signed3_recency_third,
signed3_recency_half, signed3_max_quarter.
Higher measure => recent signed third-moment price variation is positive and
concentrated in a short recent sub-window relative to the asset's own trailing
path => recent positive overextension/intensification => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral). Lower/negative
measure => recent negative third-moment variation => the uniform top-short/
bottom-long rule supplies the LONG bias in that regime.
Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top
FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D
over ZLB=2016 bars; NaN-score bars flat.
Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
(flip), 0 otherwise.
Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite p (seed 20261768, per-asset offsets),
preserving price marginal/NaN pattern and destroying serial/level/trend/path
structure; recompute all first differences and all four measures from the
permuted price path.
Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg
dollar-neutral perp PnL, costs on turnover (taker=fee+slip;
maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):
  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
  rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,
  0.0002} x 2 cost variants {taker,maker_blend} = 2592.
  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0;
  eps 1e-12; placebo seed 20261768.
  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Fail-closed edge rule (pre-stated, not tunable):
  oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0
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
MEASURES = ("signed3_recency_quarter", "signed3_recency_third",
            "signed3_recency_half", "signed3_max_quarter")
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
PLACEBO_SEED = 20261768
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
FAMILY = ("price_only_close_only_cross_sectional_close_price_signed_third_"
          "moment_path_concentration_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1
PCT_CHUNK = 512  # rows per chunk (kept for interface parity)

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


# ------------------------------------------ close-price signed third-moment path concentration
def compute_signed3_recency_measures(p: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window CLOSE-PRICE SIGNED THIRD-MOMENT
    PATH-CONCENTRATION measures.

    p: (n_assets, n_bars) log close p=log(close[t]).  d[j]=p[j]-p[j-1],
    d[0]=0.  For each asset i and bar t>=L-1 the causal trailing window of
    prices [t-L+1,t] has first differences d[t-L+2..t] (L-1 differences) and
    four scale-free signed shares of total |d|^3 first-difference variation:
      signed3_recency_quarter_L = sum_{j=t-L/4+1..t} d[j]*|d[j]|^2 / (total+eps)
      signed3_recency_third_L   = sum_{j=t-L/3+1..t} d[j]*|d[j]|^2 / (total+eps)
      signed3_recency_half_L    = sum_{j=t-L/2+1..t} d[j]*|d[j]|^2 / (total+eps)
      signed3_max_quarter_L     = max over 4 quarters of
                                  (sum d*|d|^2 in quarter)/(total+eps)
    total = sum_{j=t-L+2..t}|d[j]|^3; eps=1e-12.
    NaN for t<L-1; finite for t>=L-1; zero-total-|d|^3 window -> 0.0 for all
    four (no interior/gap NaN).  Each signed3 measure lies in [-1,1] because
    |sum d*|d|^2| <= sum |d|^3.  Price-only close-only (no OHLC, no volume,
    no beta/residual/session).  Uses log(close), not the LINEAR close.
    """
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_signed3_recency_measures expects a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 4:
        raise ValueError("window lookback must be >= 4")
    out = {m: np.full_like(p, np.nan) for m in MEASURES}
    if n_bars < L:
        return out
    d = np.empty_like(p)
    d[:, 0] = 0.0
    d[:, 1:] = p[:, 1:] - p[:, :-1]
    # unsigned |d|^3 total variation (denominator)
    cv3 = np.abs(d) ** 3
    # signed third-moment d * |d|^2 (numerator, carries direction in [-1,1] share)
    cv_signed = d * np.abs(d) ** 2
    # C3[k] = sum_{j=0}^{k-1} cv3[j]; sum_{j=a..b} cv3[j] = C3[b+1]-C3[a]
    C3 = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(cv3, axis=1)], axis=1)
    # CS[k] = sum_{j=0}^{k-1} cv_signed[j]
    CS = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(cv_signed, axis=1)], axis=1)
    ts = np.arange(L - 1, n_bars)
    q4 = L // 4
    q3 = L // 3
    q2 = L // 2
    three_q4 = 3 * q4
    # total unsigned |d|^3 variation over the window: j in [t-L+2, t]
    total = C3[:, ts + 1] - C3[:, ts - L + 2]
    # most-recent contiguous blocks: j in [t-k+1, t]
    quarter = CS[:, ts + 1] - CS[:, ts - q4 + 1]
    third = CS[:, ts + 1] - CS[:, ts - q3 + 1]
    half = CS[:, ts + 1] - CS[:, ts - q2 + 1]
    # four price-window quarters (partition of the L-1 differences):
    # Q4 newest: j in [t-L/4+1, t]
    # Q3: j in [t-L/2+1, t-L/4]
    # Q2: j in [t-3L/4+1, t-L/2]
    # Q1 oldest: j in [t-L+2, t-3L/4]
    q4_sum = CS[:, ts + 1] - CS[:, ts - q4 + 1]
    q3_sum = CS[:, ts - q4 + 1] - CS[:, ts - q2 + 1]
    q2_sum = CS[:, ts - q2 + 1] - CS[:, ts - three_q4 + 1]
    q1_sum = CS[:, ts - three_q4 + 1] - CS[:, ts - L + 2]
    max_q = np.maximum.reduce([q1_sum, q2_sum, q3_sum, q4_sum])
    denom = total + XS_EPS
    zero_var = total <= 0.0
    with np.errstate(divide="ignore", invalid="ignore"):
        pr_quarter = np.where(zero_var, 0.0, quarter / denom)
        pr_third = np.where(zero_var, 0.0, third / denom)
        pr_half = np.where(zero_var, 0.0, half / denom)
        max_quarter = np.where(zero_var, 0.0, max_q / denom)
    for m, arr in zip(MEASURES, (pr_quarter, pr_third, pr_half, max_quarter)):
        out[m][:, ts] = arr
    return out
