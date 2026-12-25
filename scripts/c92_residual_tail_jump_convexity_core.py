#!/usr/bin/env python3
"""C92 shared statistical core -- BETA-NEUTRAL RESIDUAL TAIL/JUMP CONVEXITY
MEAN REVERSION (RJ).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C91)
------------------------------------------------------------------------
C92 is a price-only, causal, volume-free cross-sectional mean-reversion family
built on the real 10-asset USDT-M linear perp 5m panel.  For each asset i and
evaluation bar t:

    r_i[t] = log(close_i[t]) - log(close_i[t-1])             (causal, real)
    m[t]   = mean_j r_j[t]                                   (equal-weight market)
    beta_i[t] = trailing OLS slope of r_i on m over WINDOW=240 bars
                (expanding min_window=32 before a full window; beta is undefined
                when the pair count is < 32 or var(m) <= 0; undefined beta is
                treated as 0, so e_i = r_i with no hedge on warm-up)
    e_i[t]    = r_i[t] - beta_i[t] * m[t]                    (beta-neutral residual)

For each lookback L in {60,120,240,480,960,1920} and trailing window
[t-L+1, t]:

    sigma = sqrt(mean(e^2)) over the window                (RMS; require >0/finite)
    tail_up   = sqrt(mean(e^2 * 1{e > 2.5*sigma}))         (upside tail/jump vol)
    tail_down = sqrt(mean(e^2 * 1{e < -2.5*sigma}))        (downside tail/jump vol)
    empty side -> 0; require finite and tail_up+tail_down>0

    Degenerate fallback (guarantees no interior NaN on the real panel):
    if both tail sums are zero, set tail_up/tail_down to the full up/dn residual
    vols (sqrt(mean(e^2*1{e>0}))/sqrt(mean(e^2*1{e<0})));
    if sigma<=0 or all e are zero in the window -> NaN.

    rj_asym     = (tail_up - tail_down)/(tail_up + tail_down)     in [-1,1]
    rj_ratio    = log((tail_up+eps)/(tail_down+eps))
    rj_share    = tail_up^2/(tail_up^2 + tail_down^2)             in (0,1)
    rj_bar      = (tail_up - tail_down)/sqrt(tail_up^2+tail_down^2) in [-1,1]

All four are NaN for t<L-1 and finite afterwards (fallback ensures no interior/
gap NaN on the gap-free panel).  Higher = stronger positive residual tail/jump
convexity / risk-reversal shock => SHORT top / LONG bottom (fade).

Per bar, each measure is z-scored cross-sectionally across the 10 assets, then
a causal trailing z over ZLB=2016 bars (168h at 5m) forms the signal.
NaN-score bars are flat.  Eight DEV signals = 4 measures x {real,
iid-permuted-placebo}; the placebo is a per-asset iid permutation of the finite
e_i values (deterministic seed 20261713 with per-asset seed offsets), preserving
each asset's marginal and the (empty, since e is finite) warm-up NaN pattern.
Beta/m are unchanged by the placebo, which destroys residual serial/vol
structure but not market beta.

Pre-registered grid (exactly 2592 configs):
    8 signals (4 measures x dev/placebo) x 6 lookbacks {60,120,240,480,960,1920}
    x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
    {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.
WF 12/3/3 by calendar month.  Cost slices {0,5,10,20,40}bps (fee=slip, taker).
Fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid
slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows.
Else COMPLETE_FORMAL_NEGATIVE / RETRACTED.

Distinctness from frozen prior campaigns (required by the pre-registration):
C80 = raw close-to-running-peak drawdown depth; C136 = raw drawdown duration on
spot; C76 = market-model residual RETURN; C68 = cointegration/pairs residual;
C75 = linear-detrend residual; C79 = TWAP deviation; C88 = raw
serial-correlation/vol-clustering shock; C89 = cross-sectional return-
correlation regime; C90 = beta-neutral residual DRAWDOWN depth/duration/trough/
asym (residual level S, not conditional vol); C91 = beta-neutral residual FULL
up/down vol risk reversal; C151 = non-beta idio vol on older spot data;
C409 = beta-adjusted residual vol/skew (stale pre-current 1296-config lineage);
C284 = Kalman dynamic-hedge-ratio pairs (outside C1-C89, old spot pairs).  C92
is a causal BETA-NEUTRAL residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity
(up vs down extreme-return mass) on the current 10x315648 perp_close panel,
2592 configs, no seasonal dislocation.  None is a causal beta-neutral residual
tail/jump convexity shock.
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
MEASURES = ("rj_asym", "rj_ratio", "rj_share", "rj_bar")
LOOKBACKS = (60, 120, 240, 480, 960, 1920)      # bars -> trailing RJ window L
SIGNALS = tuple(f"{m}_{kind}" for m in MEASURES for kind in ("dev", "placebo"))
REAL_SIGNALS = tuple(f"{m}_dev" for m in MEASURES)
PLACEBO_SIGNALS = tuple(f"{m}_placebo" for m in MEASURES)
SIGNAL_MEASURE = {}
for _s in SIGNALS:
    _suffix = "_dev" if _s.endswith("_dev") else "_placebo"
    SIGNAL_MEASURE[_s] = _s[: -len(_suffix)]
REBALANCES = (1, 4, 12)                          # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
ZLB_BARS = 168 * 12                              # 168h at 5m = 2016 bars
PLACEBO_SEED = 20261713
BETA_WINDOW = 240                                # 20h at 5m
BETA_MIN_WINDOW = 32
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3               # walk-forward 12/3/3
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

# ---- family-specific constants ------------------------------------------
FAMILY = "price_only_beta_neutral_residual_tail_jump_convexity_mean_reversion"
RJ_EPS = 1e-12
TAIL_K = 2.5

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
    """Per-asset iid permutation of finite residual returns (each asset uses
    its own deterministic seed offset).  Preserves each row's marginal/NaN
    pattern and destroys serial/cross-asset structure while keeping the panel
    grid/finite pattern identical."""
    x = np.asarray(x, dtype=np.float64)
    out = x.copy()
    n_assets = x.shape[0]
    for i in range(n_assets):
        out[i] = _iid_permuted_surrogate(x[i], seed + 100003 * i)
    return out


# ------------------------------------------------------ beta-neutral residual
def rolling_beta(r: np.ndarray, m: np.ndarray, window: int = BETA_WINDOW,
                 min_window: int = BETA_MIN_WINDOW) -> np.ndarray:
    """Causal trailing OLS beta of each r_i on the common market return m.

    r is (n_assets, T); m is (T,) or (n_assets, T) with identical rows.  For
    t >= min_window-1 the window is [max(0, t+1-window), t] with expanding
    count min(t+1, window); beta is NaN when the count < min_window,
    var(m) <= 0, or any required sum is non-finite.  Undefined beta is not
    filled here; callers substitute 0 (no hedge) when forming e.
    """
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 2:
        raise ValueError("rolling_beta expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = r.shape
    m = np.asarray(m, dtype=np.float64)
    if m.ndim == 2:
        if m.shape != r.shape:
            raise ValueError("rolling_beta: m shape must match r")
        if not np.allclose(m, m[0:1], rtol=0, atol=0):
            raise ValueError("rolling_beta: m rows must be identical (common market)")
        m1 = m[0]
    elif m.ndim == 1:
        if len(m) != n_bars:
            raise ValueError("rolling_beta: m length mismatch")
        m1 = m
    else:
        raise ValueError("rolling_beta: m must be 1-D or 2-D")
    beta = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
    if n_bars < min_window:
        return beta
    cs_m = np.concatenate([[0.0], np.cumsum(m1)])
    cs_m2 = np.concatenate([[0.0], np.cumsum(m1 * m1)])
    t = np.arange(min_window - 1, n_bars, dtype=np.int64)
    end = t + 1
    start = np.maximum(0, end - window)
    cnt = (end - start).astype(np.float64)          # min(t+1, window)
    m_sum = cs_m[end] - cs_m[start]
    m2_sum = cs_m2[end] - cs_m2[start]
    mean_m = m_sum / cnt
    var_m = m2_sum / cnt - mean_m * mean_m
    ok_m = (cnt >= min_window) & np.isfinite(var_m) & (var_m > 0)
    for i in range(n_assets):
        cs1 = np.concatenate([[0.0], np.cumsum(r[i])])
        cs2 = np.concatenate([[0.0], np.cumsum(r[i] * r[i])])
        csrm = np.concatenate([[0.0], np.cumsum(r[i] * m1)])
        s1 = cs1[end] - cs1[start]
        s2 = cs2[end] - cs2[start]
        srm = csrm[end] - csrm[start]
        mean_r = s1 / cnt
        var_r = s2 / cnt - mean_r * mean_r
        cov = srm / cnt - mean_r * mean_m
        ok = ok_m & np.isfinite(var_r) & np.isfinite(cov)
        b = np.full(len(t), np.nan, dtype=np.float64)
        np.divide(cov, var_m, out=b, where=ok)
        beta[i, t] = b
    return beta


def resid_returns(r: np.ndarray, m: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """e_i = r_i - beta_i*m, with undefined (NaN) beta treated as 0 (no hedge,
    e_i = r_i) so the residual level S stays causal and finite on warm-up."""
    r = np.asarray(r, dtype=np.float64)
    beta = np.asarray(beta, dtype=np.float64)
    if beta.shape != r.shape:
        raise ValueError("resid_returns: beta shape must match r")
    m = np.asarray(m, dtype=np.float64)
    if m.ndim == 2:
        m1 = m[0]
    else:
        m1 = m
    b = np.where(np.isfinite(beta), beta, 0.0)
    return r - b * m1[None, :]


# ----------------------------------------------- rolling RJ tail/jump measures
def _rj_tail_parts(e: np.ndarray, L: int) -> dict:
    """Tail-up/tail-down parts for one trailing lookback L over a finite
    residual matrix e (n_assets, T).

    sigma = sqrt(mean(e^2)) over [t-L+1, t]; require sigma>0/finite.
    tail_up   = sqrt(mean(e^2 * 1{e > TAIL_K*sigma}))
    tail_down = sqrt(mean(e^2 * 1{e < -TAIL_K*sigma}))
    empty side -> 0.
    Degenerate fallback: if both tail sums are zero, use full up/dn residual
    vols; if sigma<=0 (all e zero) -> NaN.

    Returns {tail_up, tail_down, sigma, fallback, mean_e2}, each (n_assets, T)
    with NaN where invalid; fallback is a bool mask where the degenerate
    fallback was applied.
    """
    e = np.asarray(e, dtype=np.float64)
    if e.ndim != 2:
        raise ValueError("_rj_tail_parts expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = e.shape
    nan = np.full((n_assets, n_bars), np.nan, dtype=np.float64)
    tail_up = nan.copy()
    tail_down = nan.copy()
    sigma = nan.copy()
    mean_e2 = nan.copy()
    fallback = np.zeros((n_assets, n_bars), dtype=bool)
    if n_bars < L:
        return {"tail_up": tail_up, "tail_down": tail_down, "sigma": sigma,
                "fallback": fallback, "mean_e2": mean_e2}
    if not np.isfinite(e).all():
        raise ValueError("_rj_tail_parts requires a finite, gap-free e matrix")
    e2 = e * e
    up_mask = e > 0.0
    dn_mask = e < 0.0
    cs_e2 = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(e2, axis=1)], axis=1)
    cs_up = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(np.where(up_mask, e2, 0.0), axis=1)], axis=1)
    cs_dn = np.concatenate([np.zeros((n_assets, 1), dtype=np.float64),
                            np.cumsum(np.where(dn_mask, e2, 0.0), axis=1)], axis=1)
    t = np.arange(L - 1, n_bars, dtype=np.int64)
    sum_e2 = cs_e2[:, t + 1] - cs_e2[:, t + 1 - L]          # (n_assets, n_valid)
    mean_e2_v = sum_e2 / float(L)
    sigma_v = np.sqrt(np.maximum(mean_e2_v, 0.0))
    sigma_ok = np.isfinite(sigma_v) & (sigma_v > 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        for j, tt in enumerate(t):
            s_ok = sigma_ok[:, j]
            if not s_ok.any():
                continue
            win_e = e[s_ok][:, tt - L + 1:tt + 1]
            win_e2 = e2[s_ok][:, tt - L + 1:tt + 1]
            thr = (TAIL_K * sigma_v[s_ok, j])[:, None]
            tu_sum = np.mean(np.where(win_e > thr, win_e2, 0.0), axis=1)
            td_sum = np.mean(np.where(win_e < -thr, win_e2, 0.0), axis=1)
            tu = np.sqrt(np.maximum(tu_sum, 0.0))
            td = np.sqrt(np.maximum(td_sum, 0.0))
            full_up_sum = np.mean(np.where(up_mask[s_ok][:, tt - L + 1:tt + 1],
                                           win_e2, 0.0), axis=1)
            full_dn_sum = np.mean(np.where(dn_mask[s_ok][:, tt - L + 1:tt + 1],
                                           win_e2, 0.0), axis=1)
            full_up = np.sqrt(np.maximum(full_up_sum, 0.0))
            full_dn = np.sqrt(np.maximum(full_dn_sum, 0.0))
            deg = (tu_sum == 0.0) & (td_sum == 0.0)
            tu = np.where(deg, full_up, tu)
            td = np.where(deg, full_dn, td)
            ok_final = np.isfinite(tu) & np.isfinite(td) & ((tu + td) > 0.0)
            tail_up[s_ok, tt] = np.where(ok_final, tu, np.nan)
            tail_down[s_ok, tt] = np.where(ok_final, td, np.nan)
            sigma[s_ok, tt] = sigma_v[s_ok, j]
            mean_e2[s_ok, tt] = mean_e2_v[s_ok, j]
            fallback[s_ok, tt] = np.where(ok_final, deg, False)
    return {"tail_up": tail_up, "tail_down": tail_down, "sigma": sigma,
            "fallback": fallback, "mean_e2": mean_e2}


def rj_measures_from_e(e: np.ndarray, L: int,
                       eps: float = RJ_EPS,
                       tail_k: float = TAIL_K) -> dict:
    """Causal beta-neutral residual tail/jump convexity measures from a finite
    residual return matrix e (n_assets, T), for one trailing lookback L.

    Returns {rj_asym, rj_ratio, rj_share, rj_bar}, each (n_assets, T) float64
    with NaN for t<L-1 and finite afterwards (the degenerate fallback ensures
    no interior/gap NaN on the real gap-free panel).
    """
    e = np.asarray(e, dtype=np.float64)
    if e.ndim != 2:
        raise ValueError("rj_measures_from_e expects a 2-D (n_assets, n_bars) matrix")
    n_assets, n_bars = e.shape
    out = {m: np.full((n_assets, n_bars), np.nan, dtype=np.float64)
           for m in MEASURES}
    if n_bars < L:
        return out
    parts = _rj_tail_parts(e, L)
    tail_up = parts["tail_up"]
    tail_down = parts["tail_down"]
    up2 = tail_up * tail_up
    dn2 = tail_down * tail_down
    den_sum = tail_up + tail_down
    den_sq = up2 + dn2
    ok = (np.isfinite(tail_up) & np.isfinite(tail_down)
          & (den_sum > 0.0) & (den_sq > 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = {
            "rj_asym": (tail_up - tail_down) / den_sum,
            "rj_ratio": np.log((tail_up + eps) / (tail_down + eps)),
            "rj_share": up2 / den_sq,
            "rj_bar": (tail_up - tail_down) / np.sqrt(den_sq),
        }
    for name, arr in vals.items():
        out[name] = np.where(ok, arr, np.nan)
    return out


# ------------------------------------------------------- rolling z / positions
def trailing_z(x: np.ndarray, window: int,
               min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars (NaN-aware)."""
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
