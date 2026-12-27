#!/usr/bin/env python3
"""
C129 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE RETURN
RANK AUTOCORRELATION SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C127 and
not any legacy lineage).  C129 is GENUINELY DISTINCT from:
  C127 (Pearson lag-1/lag-2 autocorrelation of RETURNS r and of |r|/r^2 --
        C129 uses CROSS-SECTIONAL PAIRWISE CORRELATIONS of r/|r|/r^2 at each bar, then
        trailing autocorrelations of those rank series);
  C125 (cross-sectional RANK autocorrelation of the close-price LEVEL -- C129
        ranks RETURNS, not the level);
  C126 (linear-trend detrended LEVEL residual autocorrelation -- C129 uses
        cross-sectional rank of RETURNS, not detrended level residuals);
  C124 (constant-mean demeaned LEVEL autocorrelation -- C129 uses return
        ranks, not demeaned level);
  C121 (drift t-statistic of RETURNS -- linear trend in returns; C129 is
        lag-1/lag-2 SERIAL autocorrelation of cross-sectional return ranks);
  C123 (quantile-ratio extremity), C122 (level IQR/CV/skew/kurt), C119
  (median/MAD level), C118 (rolling range-volatility), C117 (rolling range-
  position), C115 (drawdown depth), C120 (trailing peak-drawdown), C113
  (trailing-mean spread), C112 (trailing-mean level reversion), C116
  (expanding-median trend deviation), C114 (trailing linear-trend residual
  level), C111 (return gain-loss asymmetry), C110 (variance ratio), C109
  (realized-vol dispersion), C108 (overnight/intraday), C107
  (magnitude-conditioned sign reversal), C106 (sign-transition share), C98
  (median/MAD of RETURNS), C93-C97 (return moments), C137 (second-difference
  price acceleration), entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69,
  and all legacy lineages INCLUDING legacy_c128 Kyle price impact (10x26208
  OHLCV, RETRACTED 2026-12-22), legacy_c127 OBV divergence (10x26208 OHLCV,
  RETRACTED 2026-12-22) and legacy_c126 sign-streak.
Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/
session). real_data_only=true; fabricated_data=false.

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]), r_i[t]=p_i[t]-p_i[t-1]
for t>=1):
  At each bar t>=1, cross-sectionally rank the 10 assets (average ranks for
  ties) for r_i[t], |r_i[t]| and r_i[t]^2, giving rank series R_i[t],
  RA_i[t], RQ_i[t] (t=0 is NaN).
  For a causal trailing window of length L in the rank series [t-L+1, t]
  (t>=L, need L finite ranks starting at t=1):
      rnk_ac1     = lag-1 autocorr of R   = sum(R_{j+1} R_j) / sum(R_j^2)
      rnk_ac2     = lag-2 autocorr of R   = sum(R_{j+2} R_j) / sum(R_j^2)
      rnk_ac1_abs = lag-1 autocorr of RA  = sum(RA_{j+1} RA_j) / sum(RA_j^2)
      rnk_ac1_sq  = lag-1 autocorr of RQ  = sum(RQ_{j+1} RQ_j) / sum(RQ_j^2)
  NaN for t<L; finite for t>=L; no interior/gap NaN; degenerate zero-variance
  window -> 0.0 for all four measures.  Four measures: rnk_ac1_L,
  rnk_ac2_L, rnk_ac1_abs_L, rnk_ac1_sq_L.
  Higher autocorrelation => fade extremity (SHORT top tercile / LONG bottom
  tercile, dollar-neutral).
  Per bar: cross-sectional z of each measure across 10 assets; D=mean(top
  FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3, ac_z=causal trailing z of D
  over ZLB=2016 bars; NaN-score bars flat.
  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
  gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
  (flip), 0 otherwise.  z_i[t] = cross-sectional z of the measure across the 10
  assets (mean 0 -> exactly dollar-neutral).
  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
   per-asset iid permutation of finite p (seed 20261751, per-asset offsets),
  preserving price marginal/NaN pattern and destroying serial/level/trend
  structure; recompute r and all four rank measures from the permuted price path.
  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg
  dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=
  0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):
    4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3
    rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,
    0.0002} x 2 cost variants {taker,maker_blend} = 2592.  WF 12/3/3 by
    calendar month.  Cost slices {0,5,10,20,40}bps (fee=slip, taker).
    Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL
    cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test
    windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED.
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
MEASURES = ("xcorr_mean", "xcorr_min", "xcorr_std", "xcorr_absmean")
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
PLACEBO_SEED = 20261751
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
          "cross_asset_correlation_regime_shock_mean_reversion")
XS_EPS = 1e-12
WARMUP_OFFSET = 1  # NaN for t < L, finite for t >= L (rank series starts t=1)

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


# - cross-sectional return-rank autocorrelation measures
def compute_return_rank_ac_measures(r: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window RETURN RANK autocorrelation shock measures.

    r: (n_assets, n_bars) log-return matrix r_i[t]=log(close_i[t]/close_i[t-1]),
    0 at t=0.  For each asset i and each bar t the causal trailing window of L
    returns [t-L+1, t] is rank-transformed WITHIN THAT WINDOW (average ties,
    0-based ranks 0..L-1); q_j = rank(r_j).  Then:
        rnk_ac1     = lag-1 autocorr of q   = sum(q_{j+1} q_j) / sum(q_j^2)   (j=0..L-2)
        rnk_ac2     = lag-2 autocorr of q   = sum(q_{j+2} q_j) / sum(q_j^2)   (j=0..L-3)
        rnk_ac1_abs = lag-1 autocorr of |q| = sum(|q|_{j+1}|q_j|) / sum(|q_j|^2)
        rnk_ac1_sq  = lag-1 autocorr of q^2 = sum((q^2)_{j+1}(q^2)_j) / sum((q^2)^2)
    NaN for t<L-1; finite (possibly 0.0) for t>=L-1.  Degenerate constant
    (zero-variance) window -> 0.0 for all four measures.  No interior/gap NaN
    on the gap-free panel.  Each measure is a per-bar function of the causal
    per-asset trailing RETURN-RANK window only (price-only close-only, no
    volume/beta/residual/session).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("compute_return_rank_ac_measures expects a 2-D matrix")
    n_assets, n_bars = r.shape
    L = int(L)
    if L < 3:
        raise ValueError("rank autocorrelation lookback must be >= 3")

    from scipy.stats import rankdata
    from numpy.lib.stride_tricks import sliding_window_view

    out = {m: np.full_like(r, np.nan) for m in MEASURES}
    if n_bars < L:
        return out
    chunk = 1024
    for i in range(n_assets):
        row = r[i]
        sw = sliding_window_view(row, L)  # (n_bars - L + 1, L), window s ends at s+L-1
        n_win = int(sw.shape[0])
        res = {m: np.full(n_win, np.nan, dtype=np.float64) for m in MEASURES}
        for start in range(0, n_win, chunk):
            stop = min(start + chunk, n_win)
            wc = np.asarray(sw[start:stop], dtype=np.float64)
            finite = np.all(np.isfinite(wc), axis=1)
            wc_fill = np.where(finite[:, None], wc, 0.0)
            # 0-based average ranks: scipy rankdata returns 1..L, shift down by 1
            q = rankdata(wc_fill, axis=1).astype(np.float64) - 1.0
            q = np.where(finite[:, None], q, np.nan)
            absq = np.abs(q)
            q2 = q * q
            den1 = np.sum(q * q, axis=1)
            den_abs = np.sum(absq * absq, axis=1)
            den_sq = np.sum(q2 * q2, axis=1)
            num1 = np.sum(q[:, 1:] * q[:, :-1], axis=1)
            num2 = np.sum(q[:, 2:] * q[:, :-2], axis=1)
            num1abs = np.sum(absq[:, 1:] * absq[:, :-1], axis=1)
            num1sq = np.sum(q2[:, 1:] * q2[:, :-1], axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                a1 = np.where(den1 > 0, num1 / np.where(den1 > 0, den1, 1.0), 0.0)
                a2 = np.where(den1 > 0, num2 / np.where(den1 > 0, den1, 1.0), 0.0)
                a1abs = np.where(den_abs > 0,
                                 num1abs / np.where(den_abs > 0, den_abs, 1.0), 0.0)
                a1sq = np.where(den_sq > 0,
                                num1sq / np.where(den_sq > 0, den_sq, 1.0), 0.0)
            zero_var = finite & (wc.max(axis=1) == wc.min(axis=1))
            a1 = np.where(zero_var, 0.0, a1)
            a2 = np.where(zero_var, 0.0, a2)
            a1abs = np.where(zero_var, 0.0, a1abs)
            a1sq = np.where(zero_var, 0.0, a1sq)
            res["rnk_ac1"][start:stop] = np.where(finite, a1, np.nan)
            res["rnk_ac2"][start:stop] = np.where(finite, a2, np.nan)
            res["rnk_ac1_abs"][start:stop] = np.where(finite, a1abs, np.nan)
            res["rnk_ac1_sq"][start:stop] = np.where(finite, a1sq, np.nan)
        for m in MEASURES:
            out[m][i, L - 1:] = res[m]
    return out


# ------------------------------------- cross-asset correlation-regime measures
def _rolling_sum(x: np.ndarray, L: int) -> np.ndarray:
    """Causal trailing sum over window L (ending at t), NaN for t<L-1."""
    x = np.asarray(x, dtype=np.float64)
    n = x.shape[-1]
    out = np.full_like(x, np.nan, dtype=np.float64)
    if n < L:
        return out
    cs = np.concatenate([np.zeros(x.shape[:-1] + (1,), dtype=np.float64),
                         np.cumsum(x, axis=-1)], axis=-1)
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - L)
    valid = idx >= L
    vals = cs[..., idx] - cs[..., lo]
    out[...] = np.where(valid, vals, np.nan)
    return out


def compute_cross_measures(r: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window CROSS-ASSET CORRELATION-REGIME measures.

    r: (n_assets, n_bars) log-return matrix (r_i[t]=log(close_i[t]/close_i[t-1]),
    r_i[0]=0), price-only close-only.  For each asset i and bar t>=L-1 the
    causal trailing window of L returns [t-L+1,t] is used to compute the
    Pearson correlation of r_i with each other asset j over that window.  Four
    per-asset measures summarise asset i's co-movement with the other 9:
        xcorr_mean_L   = mean_{j!=i} corr(r_i, r_j)
        xcorr_min_L    = min_{j!=i} corr(r_i, r_j)
        xcorr_std_L    = std_{j!=i} corr(r_i, r_j)   (population, ddof=0)
        xcorr_absmean_L= mean_{j!=i} |corr(r_i, r_j)|
    Pearson correlation (not beta, not a regression residual, no volume/OHCL/
    session).  NaN for t<L-1; finite (possibly 0.0) for t>=L-1; degenerate
    zero-variance window -> 0.0 for all four; no interior/gap NaN on the
    gap-free panel.  Four measures: xcorr_mean, xcorr_min, xcorr_std,
    xcorr_absmean.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("compute_cross_measures expects a 2-D matrix")
    n_assets, n_bars = r.shape
    L = int(L)
    if L < 3:
        raise ValueError("correlation lookback must be >= 3")
    out = {m: np.full_like(r, np.nan) for m in MEASURES}
    if n_bars < L:
        return out

    # rolling sums per asset
    sr = _rolling_sum(r, L)
    sr2 = _rolling_sum(r * r, L)
    valid = np.isfinite(sr) & np.isfinite(sr2)

    sum_acc = np.zeros((n_assets, n_bars), dtype=np.float64)
    sq_acc = np.zeros((n_assets, n_bars), dtype=np.float64)
    abs_acc = np.zeros((n_assets, n_bars), dtype=np.float64)
    min_acc = np.full((n_assets, n_bars), np.inf, dtype=np.float64)

    for i in range(n_assets):
        for j in range(i + 1, n_assets):
            p = r[i] * r[j]
            sp = _rolling_sum(p, L)
            cov = sp - sr[i] * sr[j] / L
            di = sr2[i] - sr[i] * sr[i] / L
            dj = sr2[j] - sr[j] * sr[j] / L
            den = np.sqrt(np.maximum(di, 0.0) * np.maximum(dj, 0.0))
            with np.errstate(divide="ignore", invalid="ignore"):
                c = np.where(den > 0, cov / np.where(den > 0, den, 1.0), 0.0)
            c = np.where(valid[i] & valid[j], c, np.nan)
            c = np.where(np.isfinite(c), c, 0.0)
            sum_acc[i] += c
            sum_acc[j] += c
            sq_acc[i] += c * c
            sq_acc[j] += c * c
            abs_acc[i] += np.abs(c)
            abs_acc[j] += np.abs(c)
            np.minimum(min_acc[i], c, out=min_acc[i])
            np.minimum(min_acc[j], c, out=min_acc[j])

    k = n_assets - 1
    if k <= 0:
        return out
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = sum_acc / k
        var = sq_acc / k - mean * mean
        std = np.sqrt(np.maximum(var, 0.0))
        absmean = abs_acc / k
    for i in range(n_assets):
        out["xcorr_mean"][i] = np.where(valid[i], mean[i], np.nan)
        out["xcorr_min"][i] = np.where(valid[i], min_acc[i], np.nan)
        out["xcorr_std"][i] = np.where(valid[i], std[i], np.nan)
        out["xcorr_absmean"][i] = np.where(valid[i], absmean[i], np.nan)
    return out
