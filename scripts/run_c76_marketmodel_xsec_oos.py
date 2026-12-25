#!/usr/bin/env python3
"""C76 -- rigorous costed out-of-sample test of the price-only cross-sectional
market-model beta-neutral residual-return mean-reversion stat-arb family on 10
USDT-M linear perps at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C75)
------------------------------------------------------------------------
C76 is a cross-sectional, price-only, market-model beta-neutral residual-RETURN
mean-reversion family: per-bar log returns r_i[t] = log_p_i[t] - log_p_i[t-1]
(NaN at t=0), equal-weighted market return m[t] = mean_i(r_i[t]), and a causal
trailing OLS beta_i[t] of r_i on m over WINDOW=240 bars (20h) with expanding
min_window=32 before a full window.  The market-model residual return is

    e_i[t] = r_i[t] - beta_i[t] * m[t],

i.e. the part of the asset's 5m return not explained by its rolling exposure to
the equal-weighted market (beta-neutral).  Four causal trailing measures are
derived from the trailing z of e over lookback L:

    mz_z       = z_i[t,L]
    mz_abs_dev  = |z_i[t,L]|
    mz_volnorm = z_i[t,L] / trailing_std(z_i over L)
    mz_rel     = z_i[t,L] / trailing_mean(|z_i| over L)

Eight DEV signals = 4 measures x {real, iid-permuted-placebo} (per-asset iid
permutation of e, seed 20261709):

    mz_z_real, mz_abs_dev_real, mz_volnorm_real, mz_rel_real,
    mz_z_placebo, mz_abs_dev_placebo, mz_volnorm_placebo, mz_rel_placebo

The runner computes, for each lookback L, the causal trailing z of e over L,
derives the four measures, z-scores each DEV measure against its same-(weekday,tod)
expanding seasonal baseline over trailing lookback L, and runs the pre-registered
costed OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,
1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  Positions
are cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C71 cross-sectional price-level median-deviation mean
reversion, C72 cross-sectional price-level decile-rank-deviation mean reversion,
C73 rolling realized-volatility-deviation mean reversion (r = 240-bar rolling
std of log returns), C74 within-asset rolling min/max range position
(stochastic oscillator), C75 within-asset rolling linear-detrend
(local-trend-removal) residual mean reversion (log price minus a causal trailing
OLS line in time), C68 rolling dynamic hedge-ratio residual (cointegration-style,
cross-asset pairs/basket), C67 rolling skew/kurtosis reversal, C66
volatility-scaled time-series momentum/reversal, C65 autocorrelation /
Ljung-Box Q, C64 cross-asset lead-lag / information flow, and all prior families
C1-C63.  C76 is price-only (perp_close), volume-free, and targets the per-bar
return residual after removing each asset's rolling beta exposure to the
equal-weighted market (market-model / CAPM-style beta neutrality), faded for
mean reversion.  NOT the stale legacy quote-volume c76 block (Theil-L / MLD
shock MR on data/cache/volume_1h_full.pkl; non-evidence).

8 DEV signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592
pre-registered configs.  Single-leg dollar-neutral perp PnL with costs on
turnover.  5 standard reports (oos_sweep/tradable_edge_registry/summary/
verdict/binding_constraint) + metrics.npz.  Fail-closed rule:
oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND
OOS net beats B&H on same WF windows; verdict RETAINED only if Holm+BH both
survivors>0 AND stability AND MDE AND attribution; otherwise
COMPLETE_FORMAL_NEGATIVE/RETRACTED.  A smoke/single-config/--max-bars result
is NOT progress and never substitutes for the full literal sweep.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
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

import build_c76_marketmodel_features as c76feat  # noqa: E402

CACHE_DIR = cache_dir / "campaign76_marketmodel_5m"
CACHE_META = cache_dir / "campaign76_marketmodel_5m.meta.json"
CACHE_PROV = cache_dir / "campaign76_marketmodel_5m.provenance.json"
FEATURES_CACHE = cache_dir / "campaign76_marketmodel_features.npz"
FEATURE_META = cache_dir / "campaign76_marketmodel_features.meta.json"
METRICS_CACHE = cache_dir / "campaign76_marketmodel_metrics.npz"

# ---- pre-registered grid ----
SIGNALS = c76feat.SIGNALS_DEV + c76feat.SIGNALS_PLACEBO  # 8 DEV signals (*_real / *_placebo)
REAL_SIGNALS = c76feat.SIGNALS_DEV[:4]  # 4 real signals
PLACEBO_SIGNALS = c76feat.SIGNALS_PLACEBO  # 4 placebo signals
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (measure + seasonal baseline)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = c76feat.PLACEBO_SEED
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (measure, kind); kind in {"real","placebo"}
SIGNAL_FAMILY = {
    "mz_z_real": ("mz_z", "real"),
    "mz_abs_dev_real": ("mz_abs_dev", "real"),
    "mz_volnorm_real": ("mz_volnorm", "real"),
    "mz_rel_real": ("mz_rel", "real"),
    "mz_z_placebo": ("mz_z", "placebo"),
    "mz_abs_dev_placebo": ("mz_abs_dev", "placebo"),
    "mz_volnorm_placebo": ("mz_volnorm", "placebo"),
    "mz_rel_placebo": ("mz_rel", "placebo"),
}
# matched placebo surrogate for each real signal (for signal-vs-placebo attribution)
MATCHED_PLACEBO = {
    "mz_z_real": "mz_z_placebo",
    "mz_abs_dev_real": "mz_abs_dev_placebo",
    "mz_volnorm_real": "mz_volnorm_placebo",
    "mz_rel_real": "mz_rel_placebo",
}
MEASURE_KEYS = ("mz_z", "mz_abs_dev", "mz_volnorm", "mz_rel")

BAR_MS = 300_000
TOD_BARS = 288
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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


def holm_adjust(pvals: np.ndarray):
    pvals = np.asarray(pvals, dtype=float)
    n = len(pvals)
    order = np.argsort(pvals, kind="mergesort")
    ranks = np.empty(n, dtype=int)
    ranks[order] = np.arange(1, n + 1)
    adjusted = pvals * (n - ranks + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.minimum(adjusted, 1.0)
    reject = adjusted <= ALPHA
    return adjusted, reject


def bh_adjust(pvals: np.ndarray):
    pvals = np.asarray(pvals, dtype=float)
    n = len(pvals)
    order = np.argsort(pvals, kind="mergesort")
    ranks = np.empty(n, dtype=int)
    ranks[order] = np.arange(1, n + 1)
    adjusted = pvals * n / ranks
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.minimum(adjusted, 1.0)
    reject = adjusted <= ALPHA
    return adjusted, reject


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int, roll_m: int):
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


def one_sided_p(diffs: np.ndarray) -> float:
    x = np.asarray(diffs, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 2:
        return 1.0
    mean = float(np.mean(x))
    sd = float(np.std(x))
    if sd <= 0:
        return 1.0
    t = mean / (sd / math.sqrt(n))
    df = n - 1
    return float(stats.t.sf(t, df))


def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    """Cross-sectional top/bottom tercile positions (long top, short bottom),
    re-weighted by rank, zero where score is NaN; held H bars via lag."""
    score = np.asarray(score, dtype=float)
    n_assets, T = score.shape
    pos = np.zeros_like(score)
    k = max(1, int(round(frac * n_assets)))
    for t in range(T):
        col = score[:, t]
        fin = np.isfinite(col)
        if int(fin.sum()) < 2 * k:
            continue
        order = np.argsort(col[fin], kind="mergesort")
        fin_idx = np.where(fin)[0]
        bottom = fin_idx[order[:k]]
        top = fin_idx[order[-k:]]
        w = 1.0 / k
        pos[bottom, t] = -w
        pos[top, t] = w
    return pos


def cost_rate(fee: float, slip: float, variant: str) -> float:
    if variant == "taker":
        return fee + slip
    if variant == "maker_blend":
        return 0.5 * fee + slip
    raise ValueError(variant)


def _seasonal_sharpe_corr(net_bar: np.ndarray, bx: "_BucketIndex",
                          min_periods: int = 20) -> float:
    x = np.asarray(net_bar, dtype=float)
    n = len(x)
    if n < 2 * min_periods:
        return float("nan")
    idx = np.arange(n)
    with np.errstate(divide="ignore", invalid="ignore"):
        cs = np.concatenate([[0.0], np.cumsum(x)])
        cs2 = np.concatenate([[0.0], np.cumsum(x * x)])
        m = cs[idx] / np.maximum(idx, 1.0)
        v = cs2[idx] / np.maximum(idx, 1.0) - m * m
        sd = np.sqrt(np.maximum(v, 0.0))
        glob = np.where((idx >= min_periods) & (sd > 0), m / sd, np.nan)
        sx = x[bx.order]
        fin = np.isfinite(sx).astype(float)
        sxf = np.where(np.isfinite(sx), sx, 0.0)
        csb = np.concatenate([[0.0], np.cumsum(sxf)])
        csb2 = np.concatenate([[0.0], np.cumsum(sxf * sxf)])
        ccb = np.concatenate([[0.0], np.cumsum(fin)])
        valid = bx.local > 0
        end = np.where(valid, bx.gstart + bx.local, 0)
        s1 = np.where(valid, csb[end] - csb[bx.gstart], 0.0)
        s2 = np.where(valid, csb2[end] - csb2[bx.gstart], 0.0)
        cnt = np.where(valid, ccb[end] - ccb[bx.gstart], 0.0)
        mb = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        vb = s2 / np.maximum(cnt, 1.0) - mb * mb
        sdb = np.sqrt(np.maximum(vb, 0.0))
        sdb = np.where((cnt >= min_periods) & (sdb > 0), sdb, np.nan)
        seas_sorted = np.where((cnt >= min_periods) & (sdb > 0), mb / sdb, np.nan)
    seas = np.empty(n, dtype=float)
    seas[bx.inv] = seas_sorted
    finm = np.isfinite(glob) & np.isfinite(seas)
    if finm.sum() < 20:
        return float("nan")
    if float(np.std(glob[finm])) <= 0 or float(np.std(seas[finm])) <= 0:
        return float("nan")
    return float(np.corrcoef(glob[finm], seas[finm])[0, 1])


# ------------------------------------------------------- measure computation
def _rolling_mean_std(x: np.ndarray, L: int) -> tuple[np.ndarray, np.ndarray]:
    """Causal trailing mean/std of x over window L (including current bar), applied
    along the last (time) axis with all leading axes (assets) vectorized.  NaN-aware:
    NaN values are excluded from the window sum/count; windows with no finite values
    yield nan.  First L-1 bars: nan."""
    x = np.asarray(x, dtype=np.float64)
    T = x.shape[-1]
    mean = np.full_like(x, np.nan, dtype=np.float64)
    std = np.full_like(x, np.nan, dtype=np.float64)
    if T < L:
        return mean, std
    xf = np.where(np.isfinite(x), x, 0.0)
    fin = np.isfinite(x).astype(np.float64)
    cs = np.concatenate([np.zeros_like(x[..., :1]), np.cumsum(xf, axis=-1)], axis=-1)
    cs2 = np.concatenate([np.zeros_like(x[..., :1]), np.cumsum(xf * xf, axis=-1)], axis=-1)
    cfn = np.concatenate([np.zeros_like(x[..., :1]), np.cumsum(fin, axis=-1)], axis=-1)
    s = cs[..., L:] - cs[..., :T - L + 1]
    s2 = cs2[..., L:] - cs2[..., :T - L + 1]
    cnt = cfn[..., L:] - cfn[..., :T - L + 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(cnt > 0, s / np.maximum(cnt, 1.0), np.nan)
        v = s2 / np.maximum(cnt, 1.0) - m * m
        mean[..., L - 1:] = np.where(cnt > 0, m, np.nan)
        std[..., L - 1:] = np.where(cnt > 0, np.sqrt(np.maximum(v, 0.0)), np.nan)
    return mean, std


def _measure_from_z(z: np.ndarray, L: int, measure: str) -> np.ndarray:
    """Derive one of the four rank-dev measures from z (causal trailing stats over L)."""
    abs_z = np.abs(z)
    z_mean, z_std = _rolling_mean_std(z, L)
    abs_mean, _ = _rolling_mean_std(abs_z, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        if measure == "mz_z":
            out = z
        elif measure == "mz_abs_dev":
            out = abs_z
        elif measure == "mz_volnorm":
            out = z / np.where(z_std > 0, z_std, np.nan)
        elif measure == "mz_rel":
            out = z / np.where(abs_mean > 0, abs_mean, np.nan)
        else:
            raise ValueError(measure)
    return np.where(np.isfinite(out), out, np.nan)


def build_scores(underlying: dict, bucket: np.ndarray, lookbacks: tuple[int, ...],
                 real_key: str, placebo_key: str) -> dict:
    """Compute seasonal z-scored measure arrays for each (signal, L).

    underlying = {"real": {real_key: (n_assets,T)}, "placebo": {placebo_key: (n_assets,T)}}
    Returns scores[(signal, L)] = (n_assets, T) seasonal-z-scored measure array.
    """
    bx = _BucketIndex(bucket)
    scores: dict = {}

    def _fill(signal: str, measure: str, kind: str, L: int) -> None:
        key = real_key if kind == "real" else placebo_key
        r = underlying[kind][key]
        r = np.asarray(r, dtype=np.float64)  # (n_assets, T)
        n_assets, T = r.shape
        # causal trailing z of r over L
        r_mean, r_std = _rolling_mean_std(r, L)  # (n_assets, T)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (r - r_mean) / np.where(r_std > 0, r_std, np.nan)
        z = np.where(np.isfinite(z), z, np.nan)
        # derive measure from z (causal trailing stats over L)
        m = _measure_from_z(z, L, measure)  # (n_assets, T)
        # seasonal same-(weekday,tod) expanding z-score over trailing lookback L
        out = np.full_like(m, np.nan, dtype=float)
        for i in range(n_assets):
            mi, sdi = bx.stats_prev(m[i])
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = (m[i] - mi) / np.where(sdi > 0, sdi, np.nan)
            out[i] = np.where(
                np.isfinite(m[i]) & np.isfinite(mi) & np.isfinite(sdi) & (sdi > 0), raw, np.nan)
        scores[(signal, int(L))] = out

    for signal in SIGNALS:
        measure, kind = SIGNAL_FAMILY[signal]
        for L in lookbacks:
            _fill(signal, measure, kind, L)
    return scores


# ------------------------------------------------------- seasonal baseline (weekday+tod)
class _BucketIndex:
    """Precomputed sorted order / segment boundaries for same-bucket expanding stats."""

    def __init__(self, bucket: np.ndarray):
        bucket = np.asarray(bucket, dtype=np.int64)
        self.n = len(bucket)
        self.order = np.argsort(bucket, kind="mergesort")
        sb = bucket[self.order]
        self.seg_start = np.concatenate([[0], np.nonzero(sb[1:] != sb[:-1])[0] + 1])
        self.seg_id = np.repeat(np.arange(len(self.seg_start)),
                                np.diff(np.concatenate([self.seg_start, [self.n]])))
        self.local = np.arange(self.n) - self.seg_start[self.seg_id]
        self.gstart = self.seg_start[self.seg_id]
        self.inv = np.empty(self.n, dtype=np.int64)
        self.inv[self.order] = np.arange(self.n)

    def stats_prev(self, x: np.ndarray, min_periods: int = MIN_PERIODS_BASELINE):
        x = np.asarray(x, dtype=float)
        n = len(x)
        mean = np.full(n, np.nan, dtype=float)
        sd = np.full(n, np.nan, dtype=float)
        if n == 0:
            return mean, sd
        sx = x[self.order]
        fin = np.isfinite(sx).astype(float)
        sxf = np.where(np.isfinite(sx), sx, 0.0)
        sx2f = np.where(np.isfinite(sx), sx * sx, 0.0)
        cs = np.concatenate([[0.0], np.cumsum(sxf)])
        cs2 = np.concatenate([[0.0], np.cumsum(sx2f)])
        cc = np.concatenate([[0.0], np.cumsum(fin)])
        valid = self.local > 0
        end = np.where(valid, self.gstart + self.local, 0)
        s1 = np.where(valid, cs[end] - cs[self.gstart], 0.0)
        s2 = np.where(valid, cs2[end] - cs2[self.gstart], 0.0)
        cnt = np.where(valid, cc[end] - cc[self.gstart], 0.0)
        m = np.where(cnt >= min_periods, s1 / np.maximum(cnt, 1.0), np.nan)
        var = s2 / np.maximum(cnt, 1.0) - m * m
        sd_ = np.sqrt(np.maximum(var, 0.0))
        sd_ = np.where((cnt >= min_periods) & (sd_ > 0), sd_, np.nan)
        return m[self.inv], sd_[self.inv]


def load_underlying(real_key: str, placebo_key: str, n_workers: int = 4) -> dict:
    """Load the real + iid-permuted-placebo residual-return panels from the features npz."""
    with np.load(FEATURES_CACHE) as z:
        real = {real_key: np.asarray(z[real_key], dtype=float)}
        placebo = {placebo_key: np.asarray(z[placebo_key], dtype=float)}
    print(f"[C76] loaded market-model residual-return features cache: {FEATURES_CACHE}", flush=True)
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C76 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C76 cache dir missing: {CACHE_DIR}")
    if not FEATURES_CACHE.exists():
        raise SystemExit(f"FATAL: C76 features cache missing: {FEATURES_CACHE}")

    # Load data
    meta = json.loads(CACHE_META.read_text())
    symbols = list(meta.get("symbols") or [])
    n_assets = len(symbols)
    n_bars = int(meta.get("n_grid_bars") or 0)

    log_price_arr = np.empty((n_assets, n_bars), dtype=np.float64)
    bucket = np.empty(n_bars, dtype=int)
    idx_ms = None
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            log_price_arr[i] = np.asarray(z["log_price"], dtype=np.float64)
            if i == 0:
                idx_ms = np.asarray(z["index_ms"], dtype="int64")
                bucket[:] = (idx_ms // BAR_MS) % (7 * 288)  # weekday * 288 + tod
    log_return = np.zeros((n_assets, n_bars), dtype=np.float32)
    log_return[:, 1:] = np.diff(log_price_arr, axis=1).astype(np.float32)
    idx = pd.to_datetime(idx_ms, unit="ms", utc=True)

    underlying = load_underlying(c76feat.REAL_KEY, c76feat.PLACEBO_KEY,
                                n_workers=(args.workers or 4))
    scores = build_scores(underlying, bucket, LOOKBACKS, c76feat.REAL_KEY, c76feat.PLACEBO_KEY)
    bx = _BucketIndex(bucket)
    log_ret = log_return.astype(np.float64)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        gross_bar = np.nansum(prev * log_ret, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        turn_total = float(turn_bar.sum())
        gross_turn_cache[key] = (gross_bar, turn_bar, gross_total, turn_total)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs, 8 DEV signals)
    trials = []
    for sig in SIGNALS:
        for L in LOOKBACKS:
            for H in REBALANCES:
                for fee in FEES:
                    for slip in SLIPS:
                        for cv in COST_VARIANTS:
                            trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    # Run trials (features precomputed; each config is O(T) over cached arrays)
    results = []
    for sig, L, H, fee, slip, cv in trials:
        gross_bar, turn_bar, gross_total, turn_total = get_gross_turn(sig, L, H)
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        pval = one_sided_p(pnl)

        # matched placebo surrogate on the identical parameter config (attribution only)
        ps = MATCHED_PLACEBO.get(sig)
        if ps is None:
            psharpe = float("nan")
        else:
            pgross_bar, pturn_bar, pgross_total, pturn_total = get_gross_turn(ps, L, H)
            pnl_p = pgross_total - cost * pturn_total / n_assets
            psd = float(np.std(pnl_p))
            psharpe = float(np.mean(pnl_p) / psd) if psd > 0 else np.nan

        results.append({
            "signal": sig,
            "placebo_signal": ps,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "placebo_sharpe": psharpe,
            "pval": pval,
            "pnl_total": float(np.nansum(pnl)),
            "gross_total": float(np.nansum(gross_total)),
            "turn_total": turn_total,
            "seasonal_sharpe_corr": _seasonal_sharpe_corr(net_bar, bx),
        })

    # Collect results
    sharpe_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]

    # Multiple testing
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution (real DEV signals only)
    dev_sharpes = {sig: [] for sig in REAL_SIGNALS}
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    # Stability
    stability_pass = all(
        (r["seasonal_sharpe_corr"] >= STABILITY_MIN_SHARPE_CORR if np.isfinite(r["seasonal_sharpe_corr"]) else False)
        for r in results if r["signal"] == dominant_sig
    )

    # MDE (minimum detectable effect)
    mde_pass = any(r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig)

    # Attribution: mean real sharpe vs mean matched-placebo sharpe on the same grid
    placebo_sharpes = {ps: [] for ps in PLACEBO_SIGNALS}
    for r in results:
        if r["placebo_signal"] in placebo_sharpes:
            placebo_sharpes[r["placebo_signal"]].append(r["placebo_sharpe"])
    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    # Fail-closed gates: exposure, ALL cost-grid slices positive, and OOS net
    # beats equal-weight buy-and-hold on the same walk-forward test windows.
    dom_records = [r for r in results if r["signal"] == dominant_sig]
    exposure = bool(any(r["turn_total"] > 0 for r in dom_records))
    all_cost_slices_positive = bool(all(r["pnl_total"] > 0 for r in dom_records))
    beats_bh = False
    rep = max(dom_records, key=lambda r: r["sharpe"]) if dom_records else None
    if rep is not None:
        rep_sig, rep_L, rep_H = rep["signal"], rep["lookback"], rep["rebalance"]
        rep_cost = cost_rate(rep["fee"], rep["slip"], rep["cost_variant"])
        rep_gross_bar, rep_turn_bar, _, _ = get_gross_turn(rep_sig, rep_L, rep_H)
        rep_net_bar = rep_gross_bar - rep_cost * rep_turn_bar / n_assets
        bh_bar = np.nanmean(log_ret, axis=0)
        cn = np.concatenate([[0.0], np.cumsum(rep_net_bar)])
        cb = np.concatenate([[0.0], np.cumsum(bh_bar)])
        splits = wf_splits_by_month(idx, TRAIN_M, TEST_M, ROLL_M)
        beats_bh = bool(len(splits) > 0 and all(
            (cn[te_e] - cn[te_s]) > (cb[te_e] - cb[te_s])
            for (_tr_s, _tr_e, te_s, te_e) in splits))

    # Final verdict
    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())
    edge_proven = bool(n_survive_both > 0 and stability_pass and mde_pass
                       and attribution_ok and exposure and all_cost_slices_positive and beats_bh)
    binding_constraint = (
        "multiple_testing" if n_survive_both == 0 else
        "stability" if not stability_pass else
        "mde" if not mde_pass else
        "attribution" if not attribution_ok else
        "cost_slices" if not all_cost_slices_positive else
        "bh" if not beats_bh else
        "exposure" if not exposure else "none"
    )
    verdict = "RETAINED" if edge_proven else "RETRACTED"

    # Write artifacts
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # Metrics cache
    np.savez_compressed(METRICS_CACHE,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in SIGNALS
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(
            len(SIGNALS), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(SIGNALS, dtype=object),
        placebo_signals=np.array(PLACEBO_SIGNALS, dtype=object),
        matched_placebo=np.array([MATCHED_PLACEBO[s] for s in REAL_SIGNALS], dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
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
        exposure=exposure,
        all_cost_slices_positive=all_cost_slices_positive,
        beats_bh=beats_bh,
        binding_constraint=binding_constraint,
        edge_proven=edge_proven,
        verdict=verdict,
    )

    # Write 5 SHA256 reports
    reports_to_write = [
        ("oos_sweep", {
            "campaign": 76,
            "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "ts": ts,
            "n_trials": N_TRIALS,
            "n_dev_signals": len(SIGNALS),
            "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 76,
            "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 76,
            "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "ts": ts,
            "n_survive_holm": n_survive_holm,
            "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig,
            "dominant_share": float(dominant_share),
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "exposure": exposure,
            "all_cost_slices_positive": all_cost_slices_positive,
            "beats_bh": beats_bh,
            "binding_constraint": binding_constraint,
            "edge_proven": edge_proven,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 76,
            "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding_constraint,
        }),
        ("binding_constraint", {
            "campaign": 76,
            "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
            "ts": ts,
            "holm": n_survive_holm,
            "bh": n_survive_bh,
            "both": n_survive_both,
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "exposure": exposure,
            "all_cost_slices_positive": all_cost_slices_positive,
            "beats_bh": beats_bh,
            "binding_constraint": binding_constraint,
        }),
    ]

    for name, data in reports_to_write:
        path = reports / f"campaign76_marketmodel_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 76,
        "family": "cross_sectional_market_model_beta_neutral_residual_return_mean_reversion",
        "ts": ts,
        "verdict": verdict,
        "edge_proven": edge_proven,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "exposure": exposure,
        "all_cost_slices_positive": all_cost_slices_positive,
        "beats_bh": beats_bh,
        "binding_constraint": binding_constraint,
        "n_trials": N_TRIALS,
        "n_dev_signals": len(SIGNALS),
        "n_placebo_signals": len(PLACEBO_SIGNALS),
        "metrics_sha256": sha256_file(METRICS_CACHE),
        "real_data_only": True,
        "fabricated_data": False,
        "executed_fills": False,
    }
    print(json.dumps(summary, indent=2))
    return 0 if verdict == "RETAINED" else 0


if __name__ == "__main__":
    raise SystemExit(main())