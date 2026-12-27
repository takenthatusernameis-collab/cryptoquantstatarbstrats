#!/usr/bin/env python3
"""
C130 core -- PRICE-ONLY CLOSE-ONLY CROSS-SECTIONAL CLOSE-PRICE RETURN SIGN
STREAK MEAN REVERSION.

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C129 and
not any legacy lineage).  C130 is GENUINELY DISTINCT from:
  C128 (return RANK autocorrelation -- C130 measures consecutive same-sign
        return RUN LENGTH, not rank autocorrelation);
  C129 (cross-asset Pearson correlation of returns with peers -- C130 is a
        per-asset sign-run-length statistic, no cross-asset correlation);
  C127 (cardinal autocorrelation of RETURNS), C126 (linear-trend detrended
  LEVEL residual autocorrelation), C125 (close-price LEVEL rank autocorrelation),
  C124 (close-price LEVEL autocorrelation), C123 (close-price quantile-ratio
  extremity), C122 (close-log-price LEVEL iqr/cv/skew/kurt), C121
  (close-log-price DRIFT T-STATISTIC), C120/C119/C118/C117/C116/C115/C114/
  C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/
  C90-C94, fractal/Hurst/DFA C59-C69, and all legacy lineages INCLUDING
  legacy_c126 sign-streak (OHLCV record-rate, 10x26208 -- C130 uses close-only
  5m RETURN sign runs, not OHLCV record rate) and legacy_c128 Kyle price impact
  (10x26208 OHLCV). Price-only close-only from perp_close (no OHLC, no volume,
  no beta/residual/session). real_data_only=true; fabricated_data=false.

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]), r_i[t]=p_i[t]-p_i[t-1]
for t>=1, r_i[0]=0; causal trailing window of returns [t-L+1,t]; signs
s_j=sign(r_j), zeros break a run):
  streak_cur  = signed length of the run ending at t (+ℓ if the trailing ℓ
      returns are all +1, -ℓ if all -1, 0 if r_t=0).
  streak_max  = maximum run length (unsigned) in the window.
  streak_mean = mean run length over sign-runs in the window (0.0 if none).
  streak_nrun = number of sign-runs in the window.
  NaN for t<L-1; finite for t>=L-1; no interior/gap NaN; degenerate
  zero-variance window -> 0.0 for all four.
  Four measures: ret_sign_streak_cur_L, ret_sign_streak_max_L,
  ret_sign_streak_mean_L, ret_sign_streak_nrun_L.
  Longer same-sign return streak => stronger short-term trend => fade extremity
  (SHORT top tercile / LONG bottom tercile of the signed streak measure,
  dollar-neutral).
  Per bar: cross-sectional z of each measure across 10 assets; D=mean(top FRAC
  tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over
  ZLB=2016 bars; NaN-score bars flat.
  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.
  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0;
  gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate
  (flip), 0 otherwise.
  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo =
  per-asset iid permutation of finite p (seed 20261753, per-asset offsets),
  preserving price marginal/NaN pattern and destroying serial/level/trend
  structure; recompute r, signs, and all four streak measures from the permuted
  price path.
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
MEASURES = ("streak_cur", "streak_max", "streak_mean", "streak_nrun")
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
PLACEBO_SEED = 20261753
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
          "return_sign_streak_mean_reversion")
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


# ------------------------------------------------ close-price sign-streak measures
def _run_structure(s: np.ndarray):
    """Run-length structure of a sign array s in {-1,0,+1}.

    Returns (run_start, run_end, run_len, run_start_flag, is_run_start) where:
      run_start[j] = start index of the non-zero sign run containing j (j if s[j]==0)
      run_end[j]   = end index   of the non-zero sign run containing j (j if s[j]==0)
      run_len[j]   = run length (j - run_start[j] + 1) if s[j]!=0 else 0
      run_start_flag[j] = 1 if j starts a new non-zero run else 0
    All computed in O(n) via a single forward pass.
    """
    n = s.shape[-1]
    run_start = np.empty(n, dtype=np.int64)
    run_end = np.empty(n, dtype=np.int64)
    run_len = np.zeros(n, dtype=np.int64)
    run_start_flag = np.zeros(n, dtype=np.int64)
    cur_start = -1
    cur_sign = 0
    starts = []
    for j in range(n):
        sj = s[j]
        if sj != 0:
            if cur_sign != sj:
                # new run starts at j
                cur_start = j
                cur_sign = sj
                starts.append(j)
                run_start_flag[j] = 1
            run_start[j] = cur_start
            run_len[j] = j - cur_start + 1
        else:
            cur_sign = 0
            cur_start = -1
            run_start[j] = j
    # fill run_end via backward pass
    cur_end = -1
    cur_sign = 0
    for j in range(n - 1, -1, -1):
        sj = s[j]
        if sj != 0:
            if cur_sign != sj:
                cur_end = j
                cur_sign = sj
            run_end[j] = cur_end
        else:
            cur_sign = 0
            cur_end = -1
            run_end[j] = j
    return run_start, run_end, run_len, run_start_flag, np.asarray(starts, dtype=np.int64)


class _SparseTableMax:
    """Immutable sparse table for range-maximum queries over a 1-D array.
    Build O(n log n), query O(1).  Returns -inf for empty ranges."""
    def __init__(self, arr: np.ndarray):
        arr = np.asarray(arr, dtype=np.float64)
        self.n = int(arr.shape[0])
        if self.n == 0:
            self.log = 0
            self.table = [arr]
            return
        self.log = int(math.floor(math.log2(self.n))) + 1
        self.table = [arr]
        k = 1
        while (1 << k) <= self.n:
            prev = self.table[k - 1]
            step = 1 << (k - 1)
            width = self.n - (1 << k) + 1
            self.table.append(np.maximum(prev[:width], prev[step:step + width]))
            k += 1

    def query(self, l: int, r: int) -> float:
        """max of arr[l..r] inclusive; -inf if l > r or out of range."""
        if l > r or self.n == 0:
            return -np.inf
        l = max(l, 0)
        r = min(r, self.n - 1)
        if l > r:
            return -np.inf
        length = r - l + 1
        k = int(math.floor(math.log2(length)))
        return float(max(self.table[k][l], self.table[k][r - (1 << k) + 1]))


def compute_streak_measures(r: np.ndarray, L: int) -> dict:
    """Per-asset causal trailing-window RETURN SIGN-STREAK measures.

    r: (n_assets, n_bars) log-return matrix r_i[t]=log(close_i[t]/close_i[t-1]),
    0 at t=0.  For each asset i and bar t>=L-1 the causal trailing window of L
    returns [t-L+1,t] is used; signs s_j=sign(r_j), zeros break a run.  Four
    per-asset measures:
        streak_cur_L  = signed length of the run ending at t (+ℓ if the
                        trailing ℓ returns in the window are all +1, -ℓ if all
                        -1, 0 if r_t=0).
        streak_max_L  = maximum run length (unsigned) in the window.
        streak_mean_L = mean run length over sign-runs in the window
                        (0.0 if none).
        streak_nrun_L = number of sign-runs in the window.
    Degenerate zero-variance window (all L returns equal) -> 0.0 for all four.
    NaN for t<L-1; finite for t>=L-1; no interior/gap NaN on the gap-free
    panel.  Four measures: streak_cur, streak_max, streak_mean, streak_nrun.
    Price-only close-only (no OHLC, no volume, no beta/residual/session).
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("compute_streak_measures expects a 2-D matrix")
    n_assets, n_bars = r.shape
    L = int(L)
    if L < 2:
        raise ValueError("streak lookback must be >= 2")
    out = {m: np.full_like(r, np.nan) for m in MEASURES}
    if n_bars < L:
        return out

    for i in range(n_assets):
        row = r[i]
        s = np.sign(row)  # -1/0/+1
        run_start, run_end, run_len, run_start_flag, run_starts = _run_structure(s)
        # run_len_at_pos: FULL run length at run-start positions, 0 elsewhere
        # (run_len[j] is the offset within the run, not the full length.)
        full_run_len = run_end - run_start + 1
        run_len_at_pos = np.where(run_start_flag == 1, full_run_len.astype(np.float64), 0.0)
        st_len = _SparseTableMax(run_len_at_pos)
        # prefix counts
        pref_run_start = np.concatenate([[0], np.cumsum(run_start_flag.astype(np.float64))])
        pref_nonzero = np.concatenate([[0], np.cumsum((s != 0).astype(np.float64))])

        streak_cur = np.full(n_bars, np.nan)
        streak_max = np.full(n_bars, np.nan)
        streak_mean = np.full(n_bars, np.nan)
        streak_nrun = np.full(n_bars, np.nan)

        # rolling max/min of returns for degenerate zero-variance detection
        # zero-variance iff rolling max == rolling min over [t-L+1, t]
        # compute via deque-based rolling max/min
        from collections import deque
        maxdq = deque()
        mindq = deque()
        roll_max = np.full(n_bars, np.nan)
        roll_min = np.full(n_bars, np.nan)
        for t in range(n_bars):
            v = row[t]
            while maxdq and row[maxdq[-1]] <= v:
                maxdq.pop()
            maxdq.append(t)
            while mindq and row[mindq[-1]] >= v:
                mindq.pop()
            mindq.append(t)
            a = t - L + 1
            if a >= 0:
                while maxdq and maxdq[0] < a:
                    maxdq.popleft()
                while mindq and mindq[0] < a:
                    mindq.popleft()
                roll_max[t] = row[maxdq[0]]
                roll_min[t] = row[mindq[0]]

        for t in range(L - 1, n_bars):
            a = t - L + 1
            degenerate = bool(roll_max[t] == roll_min[t])
            if degenerate:
                streak_cur[t] = 0.0
                streak_max[t] = 0.0
                streak_mean[t] = 0.0
                streak_nrun[t] = 0.0
                continue
            # streak_cur: signed run length ending at t within window
            if s[t] == 0:
                sc = 0.0
            elif run_start[t] <= a:
                sc = float(L) * float(s[t])
            else:
                sc = float(t - run_start[t] + 1) * float(s[t])
            streak_cur[t] = sc
            # streak_nrun: run starts in [a,t] + (1 if run covering a started before a)
            nrun = int(pref_run_start[t + 1] - pref_run_start[a])
            if s[a] != 0 and run_start[a] < a:
                nrun += 1
            streak_nrun[t] = float(nrun)
            # streak_max: max within-window run length
            A = 0.0
            if s[a] != 0:
                A = float(min(run_end[a], t) - a + 1)
            C = 0.0
            rs_t = int(run_start[t])
            if s[t] != 0 and rs_t > a:
                C = float(t - rs_t + 1)
            if row[t] != row[t] or False:
                pass
            if (rs_t >= a and rs_t <= t) and run_end[rs_t] > t:
                B1 = st_len.query(a, rs_t - 1) if rs_t - 1 >= a else -np.inf
                B2 = st_len.query(rs_t + 1, t) if rs_t + 1 <= t else -np.inf
                B = max(B1, B2, 0.0)
            else:
                B = max(st_len.query(a, t), 0.0)
            streak_max[t] = max(A, B, C)
            # streak_mean: mean within-window run length = nonzero count / nrun
            nz = int(pref_nonzero[t + 1] - pref_nonzero[a])
            if nrun > 0:
                streak_mean[t] = float(nz) / float(nrun)
            else:
                streak_mean[t] = 0.0

        out["streak_cur"][i] = streak_cur
        out["streak_max"][i] = streak_max
        out["streak_mean"][i] = streak_mean
        out["streak_nrun"][i] = streak_nrun
    return out


def compute_cross_measures(r: np.ndarray, L: int) -> dict:
    """Alias: per-asset causal trailing-window RETURN SIGN-STREAK measures.

    Kept as compute_cross_measures so the runner/build/preflight can share the
    same call site as the C128/C129 toolset (measure keyed by name).  Returns a
    dict {measure_name: (n_assets, n_bars) panel}.
    """
    return compute_streak_measures(r, L)
