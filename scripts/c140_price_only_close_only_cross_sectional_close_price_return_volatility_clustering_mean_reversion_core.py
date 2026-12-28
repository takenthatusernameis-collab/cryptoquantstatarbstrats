#!/usr/bin/env python3
"""
C140 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE RETURN-VOLATILITY
CLUSTERING MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C139 and
not any legacy lineage).  C140 is GENUINELY DISTINCT from:
  C139 (close-price WINDOW DIRECTIONAL / TREND-PERSISTENCE: max run length,
        directional bias, same-sign fraction, net drift -- sign persistence),
  C138 (close-price PATH-EFFICIENCY net-displacement-over-gross-path
        straightness / recency), C137 (share of trailing |d|^4 fourth-power
        path-concentration), C136 (|d|^2 second-moment path-concentration),
  C135 (|d|^3 third-moment path-concentration), C134 (|d| first-moment
        path-recency concentration), C133 (close-price window-LEVEL DISTRIBUTION
        SHAPE: moment skew / excess kurtosis / Bowley / tail ratio of the
        LINEAR close level), C132 (close-to-close RETURN normalized by trailing
        close-price RANGE -- range-normalized return extremity), C131
        (close-price WINDOW-LEVEL point structure: pct pos / rec high / time
        above mean / range position), C122 (close-LOG-price LEVEL moments),
        C130 (close-price RETURN SIGN-STREAK), C128 (return RANK
        autocorrelation), C129 (cross-asset Pearson correlation of returns),
        C127 (cardinal return autocorrelation), C126 (linear-trend detrended
        LEVEL residual autocorrelation), C125 (close-price LEVEL rank
        autocorrelation), C124 (close-price LEVEL autocorrelation), C123
        (close-price quantile-ratio extremity), C121 (close-log-price DRIFT
        T-STATISTIC), C120 (trailing peak-drawdown / drawdown-from-peak),
        C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/
        C98/C93-C97/C137, entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69,
        and all legacy lineages INCLUDING legacy_c131 drawdown-from-peak (spot
        OHLCV WF 720/168/168, campaign290 10x26208 -- C140 uses the price-only
        close-only campaign70 10x315648 perp_close/log_price panel and a
        completely different RETURN-MAGNITUDE / VOLATILITY-CLUSTERING statistic:
        within-window autocorrelation of |d| and |d|^2 at lags 1-2 plus the
        share of total absolute first-difference variation carried by the largest
        ~10% of moves; C127/C128 autocorrelate SIGNED returns, C140
        autocorrelates magnitudes). Price-only close-only from perp_close (no
        OHLC, no volume, no beta/residual/session). real_data_only=true;
        fabricated_data=false.

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1]
with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's
first differences are d_i[j] for j in [t-L+2,t] (n=L-1 differences)):
  Four scale-free close-only close-price RETURN-MAGNITUDE /
  VOLATILITY-CLUSTERING measures (no directional sign, no price levels as
  levels, no range normalization, no |d|^k recency-concentration shares):
    abs_ret_autocorr_lag1_L   = Pearson autocorrelation of {|d_i[j]|} at
                               lag 1 within [t-L+2,t]
    abs_ret_autocorr_lag2_L   = Pearson autocorrelation of {|d_i[j]|} at
                               lag 2 within [t-L+2,t]
    sq_ret_autocorr_lag1_L    = Pearson autocorrelation of
                               {|d_i[j]|^2} at lag 1 within [t-L+2,t]
    large_move_concentration_L = sum of the largest
                               m=max(1,floor((L-1)/10)) values of |d_i[j]| /
                               (sum_{j=t-L+2..t} |d_i[j]| + eps)
eps=1e-12; degenerate window (fewer than 2 differences, constant |d| series, or
total |d|==0) -> 0.0 for all four (no interior/gap NaN); NaN for t<L-1; finite
for t>=L-1 (lag2 is 0.0 where fewer than 3 differences exist, i.e. L<4).
Higher measure => recent price moves cluster in magnitude (large moves bunch
together / volatility persists) => recent overextension => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral).
Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top
FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D
over ZLB=2016 bars; NaN-score bars flat.
Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
(flip), 0 otherwise.
Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite p (seed 20261764, per-asset offsets),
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
  eps 1e-12; placebo seed 20261764.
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
MEASURES = (
    "abs_ret_autocorr_lag1_L",
    "abs_ret_autocorr_lag2_L",
    "sq_ret_autocorr_lag1_L",
    "large_move_concentration_L",
)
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
PLACEBO_SEED = 20261764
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
FAMILY = ("price_only_close_only_cross_sectional_close_price_"
          "return_volatility_clustering_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L-1, finite for t >= L-1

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


# -------------------------------------------- close-price return volatility
# clustering (magnitude autocorrelation / large-move concentration)
def _pearson_autocorr(x: np.ndarray, lag: int) -> np.ndarray:
    """Per-row Pearson autocorrelation at `lag`; 0.0 where the series has zero
    variance or is too short (degenerate -> 0.0, per spec)."""
    n = x.shape[1]
    out = np.zeros(x.shape[0], dtype=np.float64)
    if n - lag < 2:
        return out
    a = x[:, :n - lag]
    b = x[:, lag:]
    am = a - a.mean(axis=1, keepdims=True)
    bm = b - b.mean(axis=1, keepdims=True)
    da = np.sqrt((am * am).sum(axis=1))
    db = np.sqrt((bm * bm).sum(axis=1))
    ok = (da > 0) & (db > 0)
    denom = np.maximum(da * db, 1e-300)
    vals = (am * bm).sum(axis=1) / denom
    out[ok] = np.clip(vals[ok], -1.0, 1.0)
    return out


def compute_return_volatility_clustering_measures(p: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window CLOSE-PRICE RETURN-VOLATILITY-CLUSTERING
    mean reversion measures.

    p: (n_assets, n_bars) log close p=log(close[t]).  d[j]=p[j]-p[j-1],
    d[0]=0; for each asset i and bar t>=L-1 the causal trailing window of
    prices [t-L+1,t] has first differences d[t-L+2..t] (W=L-1 differences) and
    four scale-free return-magnitude / volatility-clustering measures:
      abs_ret_autocorr_lag1_L    = Pearson autocorrelation of {|d|} at lag 1
      abs_ret_autocorr_lag2_L    = Pearson autocorrelation of {|d|} at lag 2
      sq_ret_autocorr_lag1_L     = Pearson autocorrelation of {|d|^2} at lag 1
      large_move_concentration_L = sum of the largest
                                  m=max(1,floor(W/10)) |d| values /
                                  (sum |d| + eps)
    NaN for t<L-1; finite for t>=L-1; degenerate window (fewer than 2
    differences, constant |d| series, or total |d|==0) -> 0.0 for all four
    (lag2 is 0.0 where fewer than 3 differences exist, i.e. L<4); no
    interior/gap NaN.  Price-only close-only from perp_close (no OHLC, no
    volume, no beta/residual/session).
    """
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2:
        raise ValueError("compute_return_volatility_clustering_measures expects "
                         "a 2-D matrix")
    n_assets, n_bars = p.shape
    L = int(L)
    if L < 3:
        raise ValueError("window lookback must be >= 3")
    out = {m: np.full_like(p, np.nan) for m in MEASURES}
    if n_bars < L:
        return out
    d = np.empty_like(p)
    d[:, 0] = 0.0
    d[:, 1:] = p[:, 1:] - p[:, :-1]
    ad = np.abs(d)
    W = L - 1
    m = max(1, int(np.floor(W / 10)))
    c = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(ad, axis=1)], axis=1)
    chunk = 512
    t0 = L - 1
    while t0 < n_bars:
        t1 = min(t0 + chunk, n_bars)
        lo = t0 - L + 2          # first diff index for window starting at t0
        hi = t1                  # exclusive diff index for the last window
        seg = ad[:, lo:hi]
        x = np.lib.stride_tricks.sliding_window_view(seg, W, axis=1)
        total = c[:, t0 + 1:t1 + 1] - c[:, t0 - L + 2:t1 - L + 2]
        # large-move concentration (top-m sum per window)
        part = np.partition(x, W - m, axis=-1)[..., W - m:]
        top = part.sum(axis=-1)
        lmc = top / (total + XS_EPS)
        lmc = np.where(total > 0, lmc, 0.0)
        # magnitude autocorrelations per window (separate demeaning per
        # lagged series; axis=-1 is the window)
        def _acorr(xx, lag):
            a = xx[..., :-lag] if lag else xx
            b = xx[..., lag:]
            am = a - a.mean(axis=-1, keepdims=True)
            bm = b - b.mean(axis=-1, keepdims=True)
            va = (am * am).sum(axis=-1)
            vb = (bm * bm).sum(axis=-1)
            den = np.sqrt(np.maximum(va * vb, 1e-300))
            num = (am * bm).sum(axis=-1)
            return np.where((va > 0) & (vb > 0), num / den, 0.0)

        lag1 = np.clip(_acorr(x, 1), -1.0, 1.0)
        lag2 = np.clip(_acorr(x, 2), -1.0, 1.0) if W >= 3 else np.zeros_like(lag1)
        y = x * x
        lag1_sq = np.clip(_acorr(y, 1), -1.0, 1.0)
        out["abs_ret_autocorr_lag1_L"][:, t0:t1] = lag1
        out["abs_ret_autocorr_lag2_L"][:, t0:t1] = lag2
        out["sq_ret_autocorr_lag1_L"][:, t0:t1] = lag1_sq
        out["large_move_concentration_L"][:, t0:t1] = lmc
        t0 = t1
    return out
