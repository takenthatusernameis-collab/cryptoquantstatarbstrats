#!/usr/bin/env python3
"""C89 shared statistical core -- ASYMMETRIC (downside/upside) semivariance
autocorrelation shock mean reversion (leverage-effect volatility clustering).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C88)
------------------------------------------------------------------------
C89 trades causal trailing ASYMMETRIC SEMIVARIANCE autocorrelations on the
price-only 5m USDT-M perp panel.  For each asset i and evaluation bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)

Split the squared return into its downside and upside semivariance parts:

    rpos_i[t] = max(r_i[t], 0);  rneg_i[t] = min(r_i[t], 0)
    pos2_i[t] = rpos_i[t]^2;     neg2_i[t] = rneg_i[t]^2

Four causal trailing lag-k serial-correlation measures over lookback L:

    negsq_ac1[t] = lag-1 autocorr of neg2 (= r_-^2) over trailing L
    negsq_ac2[t] = lag-2 autocorr of neg2 over trailing L
    possq_ac1[t] = lag-1 autocorr of pos2 (= r_+^2) over trailing L
    possq_ac2[t] = lag-2 autocorr of pos2 over trailing L

These capture asymmetric volatility clustering / the leverage effect: whether
downside variance (neg2) or upside variance (pos2) is serially persistent, and
at lag 1 vs lag 2.  Each measure level is z-scored against its own causal
trailing ZLB window (168h = 2016 bars) to form the signal.  Cross-sectionally,
assets with the strongest positive deviation are SHORT and the strongest
negative deviation are LONG (fade / short top, long bottom), rebalanced every
H bars, positions shifted t -> t+1 (causal).  Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; the placebo is a per-asset iid permutation of the
finite log-return values (seed 20261471), preserving the marginal and the
warm-up NaN pattern while destroying serial structure.

This differs from C88 (symmetric lag-k autocorr of r^2, i.e. neg2+pos2 pooled),
C86 (downside/negative-part RISK LEVEL, not its autocorrelation), C97-stale
(semivariance asymmetry LEVEL, not autocorrelation), C147-stale (vol-of-vol),
C87 trailing full-return dispersion, C85 ES/CVaR tail mean, C84 realized
skew/kurt, C83 quarticity, C82 realized-kernel vol, C81 realized vol, C80
OHLC range vol, C79 bipower variation, C78 sign-run-length, C77 lag-1 sign
continuation, C76 market-model residual RETURN, C75 linear-detrend residual,
C74 range-position, C72/C73 volume skewness, C70/C71 volume dispersion, and
all quote-volume/legacy blocks.  It is price-only (perp_close), volume-free,
causal, and uses no network/resampling/fabrication.

PRE-REGISTERED NaN policy: each autocorr_L has NaN for t<L+k-1 (k=lag) and
finite for t>=L+k-1; no interior/gap NaN.  Runner z-score is NaN where the
trailing ZLB baseline min_periods/std degenerate; NaN-score bars weight 0.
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
from numpy.lib.stride_tricks import sliding_window_view

# ---- pre-registered grid ------------------------------------------------
MEASURES = ("negsq_ac1", "negsq_ac2", "possq_ac1", "possq_ac2")
LAGS = {"negsq_ac1": 1, "negsq_ac2": 2, "possq_ac1": 1, "possq_ac2": 2}
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)      # bars -> trailing window L
REBALANCES = (1, 4, 12)                          # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12                              # 168h at 5m = 2016 bars
PLACEBO_SEED = 20261471
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3               # walk-forward 12/3/3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
COST_SLICES_BPS = (0, 5, 10, 20, 40)
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) * len(REBALANCES) *
            len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = ("ADAUSDT", "AVAXUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT",
            "DOTUSDT", "ETHUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"


# ---------------------------------------------------------------- hashing/io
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


# ------------------------------------------------------- multiple testing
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


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of the finite values (marginal and NaN pattern
    preserved, serial structure destroyed).  Deterministic for a given seed."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


# ------------------------------------------------- rolling asymmetric semivariance autocorr core
def rolling_autocorr_features(x: np.ndarray, L: int,
                             chunk: int = 1024) -> dict[str, np.ndarray]:
    """Causal trailing lag-k asymmetric-semivariance autocorrelation measures
    over lookback L.

    negsq_ac1 / negsq_ac2 : lag-1/2 autocorr of neg2 = min(r,0)^2 over trailing L
    possq_ac1 / possq_ac2 : lag-1/2 autocorr of pos2 = max(r,0)^2 over trailing L

    For lag k and base series y (neg2 or pos2), each output at bar e uses the
    aligned pairs y[s], y[s+k] for s in [e-k-L+1, e-k]; the autocorr is computed
    on the L-pair window.  NaN only for e < k+L-1 (warm-up).  Chunked
    sliding_window_view keeps peak memory bounded (~chunk*L) while remaining
    equivalent to the full-window computation.
    """
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    out = {m: np.full(n, np.nan, dtype=np.float64) for m in MEASURES}
    if n < 3:
        return out
    rpos = np.maximum(x, 0.0)
    rneg = np.minimum(x, 0.0)
    pos2 = rpos * rpos
    neg2 = rneg * rneg
    for m in MEASURES:
        lag = int(LAGS[m])
        base = pos2 if m.startswith("possq") else neg2
        nx = n - lag
        if nx < L:
            continue
        ends = np.arange(lag + L - 1, n, dtype=np.int64)   # lagged-window ends
        for s in range(0, len(ends), chunk):
            e = min(s + chunk, len(ends))
            end_pos = ends[s:e]
            seg_start = int(end_pos[0]) - lag - L + 1
            seg_end = int(end_pos[-1]) + 1
            seg = base[seg_start:seg_end]
            wx = sliding_window_view(seg, L)            # lag-window (current y)
            wy = sliding_window_view(seg[lag:], L)      # lagged y
            ic = (end_pos - lag) - (seg_start + L - 1)
            il = end_pos - (seg_start + lag + L - 1)
            wx_c = wx[ic]
            wy_c = wy[il]
            mx = wx_c.mean(axis=1)
            my = wy_c.mean(axis=1)
            sx = wx_c.std(axis=1)
            sy = wy_c.std(axis=1)
            cov = (wx_c * wy_c).mean(axis=1) - mx * my
            with np.errstate(divide="ignore", invalid="ignore"):
                ac = cov / (sx * sy)
            ac = np.clip(ac, -1.0, 1.0)
            out[m][end_pos] = ac
    return out


def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware).

    Returns (mean, z); z is NaN where the window has < min_periods finite
    values or the trailing std is not strictly positive.  First window-1 bars
    are NaN (insufficient history)."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    mean = np.full(n, np.nan, dtype=np.float64)
    sd = np.full(n, np.nan, dtype=np.float64)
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
    c = cnt[idx] - cnt[lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((c >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0),
                 z, np.nan)
    return m, z


# ------------------------------------------------------- cross-sectional pos
def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    """Fade cross-sectional top/bottom tercile positions (short top, long bottom),
    equal weight within each side, held H bars via a t -> t+1 shift.  NaN-score
    bars are flat; a bar with fewer than 2*n_side finite names is flat."""
    score = np.asarray(score, dtype=np.float64)
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(np.float64)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= (2 * n_side)
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=np.float64)
    n_long = long_mask.sum(axis=0).astype(np.float64)
    n_short = short_mask.sum(axis=0).astype(np.float64)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1.0), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1.0), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    flat = (n_long == 0) | (n_short == 0)
    desired[:, flat] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=np.float64)
    if n_bars > 1:
        pos[:, 1:] = seg_desired[:, :-1]
    return np.where(np.isfinite(pos), pos, 0.0)


def cost_rate(fee: float, slip: float, variant: str) -> float:
    if variant == "taker":
        return fee + slip
    if variant == "maker_blend":
        return 0.5 * fee + slip
    raise ValueError(f"unknown cost variant: {variant}")


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int,
                      roll_m: int):
    """Walk-forward splits by calendar month: train train_m months, test test_m
    months, roll roll_m months.  Returns (tr_start_i, tr_end_i, te_s, te_e) bar
    indices into the common 5m grid."""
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
        te_e = int(stamps.searchsorted(pd.Timestamp(te_end, tz="UTC"), side="right"))
        if 0 <= te_s < te_e <= len(stamps):
            splits.append((i, i + train_m - 1, te_s, te_e))
        i += roll_m
    return splits


def bh_bar(log_ret: np.ndarray) -> np.ndarray:
    """Equal-weight buy-and-hold per-bar log-return (mean across assets)."""
    return np.nanmean(log_ret, axis=0)


def cumulative_beats_bh(net_bar: np.ndarray, bh: np.ndarray,
                       splits) -> bool:
    """True iff the strategy cumulative net beats cumulative B&H on EVERY WF
    test window (same windows, causal t -> t+1 positions already in net_bar)."""
    cn = np.concatenate([[0.0], np.cumsum(np.nan_to_num(net_bar, nan=0.0))])
    cb = np.concatenate([[0.0], np.cumsum(np.nan_to_num(bh, nan=0.0))])
    if len(splits) == 0:
        return False
    return all((cn[te_e] - cn[te_s]) > (cb[te_e] - cb[te_s])
               for (_tr_s, _tr_e, te_s, te_e) in splits)