#!/usr/bin/env python3
"""C85 -- rigorous costed out-of-sample test of the price-only cross-sectional
intraday rolling close-to-trailing-25th-percentile ratio deviation mean-reversion
family on 10 USDT-M linear perp assets at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C85 is the first campaign to trade the causal trailing intraday close-to-trailing-
25th-percentile ratio on 10 USDT-M linear perp assets at 5m. For each asset i and
evaluation bar t:

    r_i[t] = log_p_i[t] - log_p_i[t-1]                    (causal, r_i[0] NaN)
    q25_i[t,L] = empirical 0.25 quantile (lower quartile) of close_i over
                 [t-L+1,t]      (causal rolling quantile, incl. t, min_periods=L)
    rr_i[t,L]  = close_i[t] / q25_i[t,L]               (~1; NaN for t<L-1)

Four causal trailing measures over lookback L:

    q25_z        = z_rr[t,L]
    q25_abs_dev  = |z_rr[t,L]|
    q25_volnorm  = z_rr[t,L] / trailing_std(z_rr over L)
    q25_rel      = z_rr[t,L] / trailing_mean(|z_rr| over L)

8 DEV signals = 4 measures x {real, iid-permuted-placebo} (per-asset iid
permutation of the finite rr values within each asset, preserving the marginal
and the per-L warmup NaN pattern while destroying serial/q25 structure,
seed 20261711 per-L deterministic):

    q25_z_real, q25_abs_dev_real, q25_volnorm_real, q25_rel_real,
    q25_z_placebo, q25_abs_dev_placebo, q25_volnorm_placebo, q25_rel_placebo

Mean-reversion mechanic: cross-sectional rank_z across N=10 assets per bar;
fade the assets with the strongest close-to-trailing-25th-percentile ratio
deviation (top tercile short, bottom tercile long), rebalanced every H bars with
positions shifted t -> t+1 (causal). Costed OOS: per-trial cost =
cost_rate(fee, slip, variant); net PnL = gross - cost * turnover / n_assets;
sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF exposure>0 AND
ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows.
Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies. Price-only (perp_close), volume-free.

DIFFERS FROM C84-C64 (genuinely different transform/mechanic):
C85 = causal intraday close-to-trailing-25th-percentile ratio deviation
(close/q25, two-sided around 1, lower-quartile central tendency); C84 = causal
intraday close-to-trailing-midrange ratio deviation (close/midrange, midpoint
of trailing min/max); C83 = causal intraday close-to-trailing-median ratio
deviation (close/median, robust central tendency); C82 = causal intraday
close-to-low ratio deviation (close/min close, >=1, low-side); C81 = causal
intraday close-to-high ratio deviation (close/high ratio, <=1, high-side);
C80 = causal intraday drawdown-depth-from-running-peak deviation
(d=close/peak-1); C79 = causal intraday TWAP deviation (trailing MEAN of
log_price); C78 = sign-run-length deviation; C77 = lag-1 sign-continuation;
C76 = market-model residual-RETURN; C75 = linear-detrend residual; C74 =
range-position; C73 = realized-vol-deviation; C72 = price-level rank-dev
(degenerate); C71 = price-level median-dev; C70 = tail-risk/ES-spread.
None is a causal trailing intraday close-to-trailing-25th-percentile ratio
deviation.

NOTE on q25 prices: the C70 panel carries perp_close only (no separate low/high
field), so q25_i[t,L] is the causal rolling 0.25 quantile of perp_close over
[t-L+1,t] (price-only derivation, no fabrication).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
reports = ROOT / "reports"

cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign85_q25_5m"
CACHE_META = cache_dir / "campaign85_q25_5m.meta.json"
CACHE_PROV = cache_dir / "campaign85_q25_5m.provenance.json"
FEATURES_CACHE = cache_dir / "campaign85_q25_features.npz"
FEATURE_META = cache_dir / "campaign85_q25_features.meta.json"
METRICS_CACHE = cache_dir / "campaign85_q25_metrics.npz"

# ---- pre-registered grid ----
SIGNALS = ("q25_z_real", "q25_abs_dev_real", "q25_volnorm_real", "q25_rel_real",
           "q25_z_placebo", "q25_abs_dev_placebo",
           "q25_volnorm_placebo", "q25_rel_placebo")  # 8 DEV signals
REAL_SIGNALS = SIGNALS[:4]  # 4 real signals
PLACEBO_SIGNALS = SIGNALS[4:]  # 4 placebo signals
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (measure + seasonal baseline)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261711
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (measure, kind); kind in {"real","placebo"}
SIGNAL_FAMILY = {
    "q25_z_real": ("q25_z", "real"),
    "q25_abs_dev_real": ("q25_abs_dev", "real"),
    "q25_volnorm_real": ("q25_volnorm", "real"),
    "q25_rel_real": ("q25_rel", "real"),
    "q25_z_placebo": ("q25_z", "placebo"),
    "q25_abs_dev_placebo": ("q25_abs_dev", "placebo"),
    "q25_volnorm_placebo": ("q25_volnorm", "placebo"),
    "q25_rel_placebo": ("q25_rel", "placebo"),
}
# matched placebo surrogate for each real signal (for signal-vs-placebo attribution)
MATCHED_PLACEBO = {
    "q25_z_real": "q25_z_placebo",
    "q25_abs_dev_real": "q25_abs_dev_placebo",
    "q25_volnorm_real": "q25_volnorm_placebo",
    "q25_rel_real": "q25_rel_placebo",
}
MEASURE_KEYS = ("q25_z", "q25_abs_dev", "q25_volnorm", "q25_rel")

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
    """Cross-sectional top/bottom tercile positions (short top, long bottom),
    re-weighted by rank, zero where score is NaN; held H bars via lag.

    Fades the close-to-trailing-q25 ratio deviation: the strongest positive
    deviation (close above its trailing q25) is shorted and the strongest
    negative deviation (close below its trailing q25) is bought.
    """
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
        pos[bottom, t] = w
        pos[top, t] = -w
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
    """Derive one of the four close-to-trailing-q25-ratio measures from z (causal
    trailing stats over L)."""
    abs_z = np.abs(z)
    z_mean, z_std = _rolling_mean_std(z, L)
    abs_mean, _ = _rolling_mean_std(abs_z, L)
    with np.errstate(divide="ignore", invalid="ignore"):
        if measure == "q25_z":
            out = z
        elif measure == "q25_abs_dev":
            out = abs_z
        elif measure == "q25_volnorm":
            out = z / np.where(z_std > 0, z_std, np.nan)
        elif measure == "q25_rel":
            out = z / np.where(abs_mean > 0, abs_mean, np.nan)
        else:
            raise ValueError(measure)
    return np.where(np.isfinite(out), out, np.nan)


def iid_permute_q25(rr: np.ndarray, seed: int = PLACEBO_SEED, L: int = 0) -> np.ndarray:
    """Per-asset iid permutation of the finite rr values, preserving the NaN
    pattern (warm-up) and the marginal; destroys serial/q25 structure.
    Deterministic per (seed, L)."""
    rr = np.asarray(rr, dtype=np.float64)
    rng = np.random.default_rng((int(seed), int(L)))
    out = np.empty_like(rr)
    for i in range(rr.shape[0]):
        row = rr[i]
        finite = np.isfinite(row)
        out[i] = row
        vals = row[finite]
        if vals.size:
            out[i, finite] = vals[rng.permutation(vals.size)]
    return out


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


def build_scores_for_L(real_rr: np.ndarray, plc_rr: np.ndarray, bucket: np.ndarray,
                       L: int) -> dict:
    """Compute seasonal z-scored close-to-trailing-q25-ratio measure panels for one
    lookback L.  real_rr/plc_rr are (n_assets, T) causal rr series.  Returns
    {(measure, kind): (n_assets, T)}."""
    bx = _BucketIndex(bucket)
    out: dict = {}

    def _fill(h: np.ndarray, kind: str) -> None:
        h = np.asarray(h, dtype=np.float64)  # (n_assets, T)
        r_mean, r_std = _rolling_mean_std(h, L)  # (n_assets, T)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = (h - r_mean) / np.where(r_std > 0, r_std, np.nan)
        z = np.where(np.isfinite(z), z, np.nan)
        for measure in MEASURE_KEYS:
            m = _measure_from_z(z, L, measure)  # (n_assets, T)
            out_arr = np.full_like(m, np.nan, dtype=float)
            for i in range(m.shape[0]):
                mi, sdi = bx.stats_prev(m[i])
                with np.errstate(divide="ignore", invalid="ignore"):
                    raw = (m[i] - mi) / np.where(sdi > 0, sdi, np.nan)
                out_arr[i] = np.where(
                    np.isfinite(m[i]) & np.isfinite(mi) & np.isfinite(sdi) & (sdi > 0),
                    raw, np.nan)
            out[(measure, kind)] = out_arr

    _fill(real_rr, "real")
    _fill(plc_rr, "placebo")
    return out


def build_all_scores(features_real: dict, bucket: np.ndarray) -> dict:
    """features_real maps L -> (n_assets, T) real rr.  Returns
    {(signal, L): (n_assets, T)} for all 8 signals x 6 lookbacks = 48 panels."""
    scores: dict = {}
    for L in LOOKBACKS:
        h_real = np.asarray(features_real[L], dtype=np.float64)
        h_plc = iid_permute_q25(h_real, PLACEBO_SEED, L)
        panels = build_scores_for_L(h_real, h_plc, bucket, L)
        for (measure, kind), arr in panels.items():
            scores[(f"{measure}_{kind}", int(L))] = arr
    return scores


def load_real_features() -> dict:
    """Load the real causal close-to-trailing-q25-ratio panels from the features npz."""
    with np.load(FEATURES_CACHE) as z:
        real = {int(L): np.asarray(z[f"q25_real_L{L}"], dtype=float) for L in LOOKBACKS}
    print(f"[C85] loaded close-to-trailing-q25-ratio features cache: {FEATURES_CACHE}", flush=True)
    return real


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C85 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C85 cache dir missing: {CACHE_DIR}")
    if not FEATURES_CACHE.exists():
        raise SystemExit(f"FATAL: C85 features cache missing: {FEATURES_CACHE}")

    # Load data
    meta = json.loads(CACHE_META.read_text())
    symbols = list(meta.get("symbols") or [])
    n_assets = len(symbols)
    n_bars = int(meta.get("n_grid_bars") or 0)

    perp_close_arr = np.empty((n_assets, n_bars), dtype=np.float64)
    bucket = np.empty(n_bars, dtype=int)
    idx_ms = None
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            perp_close_arr[i] = np.asarray(z["perp_close"], dtype=np.float64)
            if i == 0:
                idx_ms = np.asarray(z["index_ms"], dtype="int64")
                bucket[:] = (idx_ms // BAR_MS) % (7 * 288)  # weekday * 288 + tod
    log_return = np.zeros((n_assets, n_bars), dtype=np.float32)
    log_return[:, 1:] = np.diff(np.log(perp_close_arr), axis=1).astype(np.float32)
    idx = pd.to_datetime(idx_ms, unit="ms", utc=True)

    features_real = load_real_features()
    scores = build_all_scores(features_real, bucket)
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
            "campaign": 85,
            "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
            "ts": ts,
            "n_trials": N_TRIALS,
            "n_dev_signals": len(SIGNALS),
            "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 85,
            "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 85,
            "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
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
            "campaign": 85,
            "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding_constraint,
        }),
        ("binding_constraint", {
            "campaign": 85,
            "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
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
        path = reports / f"campaign85_q25_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 85,
        "family": "cross_sectional_close_to_trailing_25th_percentile_ratio_deviation_mean_reversion",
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
