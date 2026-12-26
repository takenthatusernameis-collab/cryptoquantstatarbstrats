#!/usr/bin/env python3
"""
C108 shared statistical core -- PRICE-ONLY OVERNIGHT-INTRADAY RETURN-DIVERGENCE-
RANK SHOCK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C107)
------------------------------------------------------------------------
C108 is a causal, price-only (perp_close), volume-free cross-sectional
mean-reversion family built from the real C70 5m USDT-M perp panel.  For each
asset i and bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    r[0] = 0

Day boundary per asset from index_ms (UTC ms): a new UTC day starts when the
UTC date of index_ms[t] differs from index_ms[t-1]; the first 5m bar of each
UTC day is first_bar_of_day = 1.  Per day d per asset i:

    o_d  = close of first bar of day d   (log-price level)
    c_d  = close of last bar of day d
    cprev_d = close of last bar of day d-1 (day 0: cprev_0 = o_0 -> overnight_0 = 0)
    overnight_d = log(o_d / cprev_d)
    intraday_d  = log(c_d / o_d)
    divergence_d = intraday_d - overnight_d

overnight / intraday / divergence are assigned to every 5m bar of their day.
NO beta, NO market hedge, NO residual, NO volume (distinct from C90-C107 and
the legacy C108 OIRD open/high/low family).  Four measures:

    m1 = divergence
    m2 = |divergence|
    m3 = intraday (signed)
    m4 = overnight (signed)

For each outer lookback L in {60,120,240,480,960,1920}:

    s_i[t] = causal trailing mean of the measure over [t-L+1, t]
             (NaN only for t < L; finite for t >= L)

Cross-sectional rank of assets by s_i[t] each bar; rank_z_i[t] = cross-sectional
z of the rank across the 10 assets.

    D(t)[measure, L] = mean(s of top FRAC tercile) - mean(s of bottom FRAC tercile), FRAC = 1/3
    oir_z(t) = causal trailing z of D over ZLB = 2016 bars

Per-asset score when the shock gate is active:

    sign(t) = +1 if oir_z(t) >= ENTRY_Z (=1.0), -1 if oir_z(t) <= -ENTRY_Z, else 0 (flat)
    score_i[t] = sign(t) * rank_z_i[t]   (active bars), NaN otherwise

Higher |divergence| / |m2| => fade extremity: SHORT top tercile / LONG bottom
tercile (dollar-neutral, relative-value) when oir_z(t) >= ENTRY_Z; flip direction
(long top / short bottom) when oir_z(t) <= -ENTRY_Z; flat otherwise.  Positions
are shifted t -> t+1 and rebalanced every H bars.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
per-asset iid permutation of finite r_i (seed 20261735, per-asset offsets),
preserving marginal/NaN pattern and destroying serial/overnight-intraday
structure; the runner recomputes the placebo measure panels from the
iid-permuted raw returns.

Pre-registered grid (exactly 2592 configs):
    4 measures x {dev, placebo} x 6 lookbacks x 3 rebalances x 3 fees
    x 3 slips x 2 cost variants = 2592.  WF 12/3/3 by calendar month.
    Cost slices {0,5,10,20,40}bps (fee=slip, taker).
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows;
else COMPLETE_FORMAL_NEGATIVE/RETRACTED.

Distinctness: C107 = magnitude-conditioned sign-reversal asymmetry.  C108 =
close-only session-boundary overnight/intraday divergence rank shock MR.
NOT legacy_c108_OIRD (true open/high/low div_cc, WF 720/168/168, campaign290
lineage), NOT C101-C107, NOT C109/CUSUM, NOT volume/entropy/fractal.
real_data_only=true; fabricated_data=false.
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
MEASURES = ("divergence", "abs_divergence", "intraday", "overnight")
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
ENTRY_Z = 1.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12
PLACEBO_SEED = 20261735
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
COST_SLICES_BPS = (0, 5, 10, 20, 40)
BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS
N_TRIALS = (len(MEASURES) * 2 * len(LOOKBACKS) * len(REBALANCES) *
            len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

ASSETS_5M = ("ADAUSDT", "AVAXUSDT", "BNBUSDT", "BTCUSDT", "DOGEUSDT",
             "DOTUSDT", "ETHUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")

FAMILY = "price_only_overnight_intraday_return_divergence_rank_shock_mean_reversion"
XS_EPS = 1e-12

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
    """Per-asset iid permutation of the finite values (marginal and NaN pattern
    preserved, serial/joint structure destroyed).  Deterministic for a seed."""
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


def _iid_permuted_matrix(x: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of finite raw returns (each asset uses its own
    deterministic seed offset).  Preserves each row's marginal/NaN pattern and
    destroys serial/cross-asset structure while keeping the panel grid/finite
    pattern identical."""
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# ------------------------------------------- day-boundary overnight/intraday
def compute_day_measures(logp: np.ndarray, index_ms: np.ndarray):
    """logp: (n_assets, n_bars) log-close levels; index_ms: (n_bars,) UTC ms.
    Returns (overnight_bar, intraday_bar, divergence_bar), each (n_assets,
    n_bars), constant within each UTC day:

        overnight_d = log(o_d / cprev_d),   intraday_d = log(c_d / o_d),
        divergence_d = intraday_d - overnight_d

    Day 0 overnight gap = 0 (cprev_0 = o_0, no prior close).  A new UTC day
    starts when the UTC date of index_ms changes vs the previous bar."""
    logp = np.asarray(logp, dtype=np.float64)
    index_ms = np.asarray(index_ms, dtype=np.int64)
    if logp.ndim != 2:
        raise ValueError("compute_day_measures expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = logp.shape
    dates = pd.to_datetime(index_ms, unit="ms", utc=True)
    day_start = np.concatenate([[True], dates[1:].date != dates[:-1].date])
    day_id = np.cumsum(day_start) - 1
    first_bars = np.where(day_start)[0]
    last_bars = np.concatenate([first_bars[1:] - 1, [n_bars - 1]])
    n_days = len(first_bars)
    o = logp[:, first_bars]          # (n_assets, n_days) log close of first bar of day
    c = logp[:, last_bars]           # (n_assets, n_days) log close of last bar of day
    cprev = np.empty_like(o)
    cprev[:, 0] = o[:, 0]            # day 0: no prior close -> overnight gap = 0
    cprev[:, 1:] = c[:, :-1]
    overnight_per_day = o - cprev
    intraday_per_day = c - o
    divergence_per_day = intraday_per_day - overnight_per_day
    overnight_bar = overnight_per_day[:, day_id]      # (n_assets, n_bars)
    intraday_bar = intraday_per_day[:, day_id]
    divergence_bar = divergence_per_day[:, day_id]
    return overnight_bar, intraday_bar, divergence_bar


def trailing_mean(x: np.ndarray, L: int) -> np.ndarray:
    """Causal trailing mean of x over [t-L+1, t].  NaN for t < L, finite for
    t >= L.  x assumed finite (no interior NaN on the real panel)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("trailing_mean expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = x.shape
    out = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
    if n_bars < L:
        return out
    cs = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(x, axis=1)], axis=1)
    t_vals = np.arange(L, n_bars)
    a_vals = t_vals - L + 1
    out[:, L:] = (cs[:, t_vals + 1] - cs[:, a_vals]) / float(L)
    return out


def cross_sectional_z(x: np.ndarray) -> np.ndarray:
    """Per-bar cross-sectional z-score across assets (NaN-aware)."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 2:
        raise ValueError("cross_sectional_z expects a 2-D (n_assets, n_bars) matrix")
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - mu[None, :]) / np.where(sd[None, :] > 0, sd[None, :], np.nan)
    return np.where(np.isfinite(x) & np.isfinite(mu)[None, :]
                    & np.isfinite(sd)[None, :] & (sd[None, :] > 0), z, np.nan)


def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware)."""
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


def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    """Fade cross-sectional top/bottom tercile positions (short top, long bottom),
    equal weight within each side, held H bars via a t -> t+1 shift.  NaN-score
    bars are flat; a bar with fewer than 2*n_side finite names is flat."""
    score = np.asarray(score, dtype=float)
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0, kind="mergesort")
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= (2 * n_side)
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1.0), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1.0), 0.0)
    desired[long_mask] = np.broadcast_to(wl[None, :], desired.shape)[long_mask]
    desired[short_mask] = -np.broadcast_to(ws[None, :], desired.shape)[short_mask]
    flat = (n_long == 0) | (n_short == 0)
    desired[:, flat] = 0.0
    seg_start = (np.arange(n_bars) // H) * H
    seg_desired = desired[:, seg_start]
    pos = np.zeros((n_assets, n_bars), dtype=float)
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
    months, roll roll_m months.  Returns (tr_start, tr_end, te_s, te_e) bar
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


# -------------------------------------- overnight/intraday divergence rank score
def build_position_scores(logp: np.ndarray, index_ms: np.ndarray, L: int):
    """C108 position-score matrix for a single (measure, L) is built per measure
    by the caller; this helper returns the per-bar shock sign and rank_z for a
    given measure array, plus D and oir_z for inspection.

    Returns dict with keys:
      rank_z   : (n_assets, n_bars) cross-sectional z of rank of s
      D        : (n_bars,) top-tercile mean s minus bottom-tercile mean s
      oir_z    : (n_bars,) causal trailing z of D over ZLB_BARS
      sign     : (n_bars,) +1 if oir_z>=ENTRY_Z, -1 if oir_z<=-ENTRY_Z, else 0
      s        : (n_assets, n_bars) trailing mean of the measure over [t-L+1,t]
    """
    n_side = max(1, int(round(FRAC * logp.shape[0])))
    s = logp  # caller passes the trailing-mean panel already
    rank = np.argsort(np.argsort(-s, axis=0, kind="mergesort"), axis=0).astype(float)
    rank_z = cross_sectional_z(rank)
    order = np.argsort(-s, axis=0, kind="mergesort")
    top = order[:n_side]
    bottom = order[-n_side:]
    t_idx = np.arange(s.shape[1])[None, :]
    top_s = np.take_along_axis(s, top, axis=0)
    bot_s = np.take_along_axis(s, bottom, axis=0)
    D = top_s.mean(axis=0) - bot_s.mean(axis=0)
    _, oir_z = trailing_z(D, ZLB_BARS)
    oir_z = np.asarray(oir_z, dtype=float)
    sign = np.zeros(s.shape[1], dtype=float)
    finite = np.isfinite(oir_z)
    sign[finite & (oir_z >= ENTRY_Z)] = 1.0
    sign[finite & (oir_z <= -ENTRY_Z)] = -1.0
    active = sign != 0.0
    pos_score = np.full_like(rank_z, np.nan)
    pos_score[:, active] = (sign[active][None, :] * rank_z[:, active])
    return {"rank_z": rank_z, "D": D, "oir_z": oir_z, "sign": sign,
            "s": s, "pos_score": pos_score}


def measure_from_day(logp: np.ndarray, index_ms: np.ndarray, measure: str) -> np.ndarray:
    """Raw per-bar measure array (n_assets, n_bars), constant within each UTC day,
    computed only from logp (price-only).  Day 0 overnight gap = 0."""
    overnight_bar, intraday_bar, divergence_bar = compute_day_measures(logp, index_ms)
    if measure == "divergence":
        return divergence_bar
    if measure == "abs_divergence":
        return np.abs(divergence_bar)
    if measure == "intraday":
        return intraday_bar
    if measure == "overnight":
        return overnight_bar
    raise ValueError(f"unknown measure: {measure}")


def measure_trailing_panel(logp: np.ndarray, index_ms: np.ndarray, measure: str,
                           L: int) -> np.ndarray:
    """s_i[t] = causal trailing mean of `measure` over [t-L+1, t] (NaN t<L)."""
    raw = measure_from_day(logp, index_ms, measure)
    return trailing_mean(raw, int(L))
