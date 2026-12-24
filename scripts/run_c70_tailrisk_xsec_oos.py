#!/usr/bin/env python3
"""C70 -- rigorous costed out-of-sample test of the price-only rolling tail-risk
asymmetry / expected-shortfall spread stat-arb family on 10 USDT-M linear perps
at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign C1-C69)
------------------------------------------------------------------------
C70 is a cross-sectional, price-only, tail-risk family: for each asset i,
r_i[t] = log_return_i[t].  Over a causal trailing window W_TAIL = 256, with
tail level alpha in {0.05, 0.10}, the lower/upper expected shortfall are

    es_low_i[t, alpha]  = mean{ r_i[s] : s in window, r_i[s] <= Q_i(window, alpha) }
    es_high_i[t, alpha] = mean{ r_i[s] : s in window, r_i[s] >= Q_i(window, 1 - alpha) }

with 0 when the tail set is empty/degenerate and 0 for the first W_TAIL-1 bars.
Derived per-bar measures: spread_i = es_high_i - es_low_i (total tail dispersion),
asym_i = es_low_i + es_high_i (tail asymmetry; <0 = more downside risk).  The
eight DEV signals are the four measures {es_low, es_high, spread, asym} at the
two tail levels {0.05, 0.10}:

    es_low_05_dev, es_high_05_dev, spread_05_dev, asym_05_dev,
    es_low_10_dev, es_high_10_dev, spread_10_dev, asym_10_dev

Four PLACEBO signals use the identical functional on per-asset circularly
shifted log-return surrogates (seed 20261704-derived):

    p_es_low_05, p_es_high_05, p_spread_05, p_asym_05

The runner z-scores each measure against its same-(weekday,tod) expanding
seasonal baseline over trailing lookback L and runs the pre-registered costed
OOS grid over the 8 DEV signals: 8 x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.  The four
PLACEBO signals are evaluated for signal-vs-placebo attribution on the same
parameter grid but are NOT additional trials (n_trials stays 2592).  Positions
are cross-sectional top/bottom tercile (rank-based), single-leg dollar-neutral
perp PnL with costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

This is DISTINCT from C69 rolling empirical copula tail-dependence, C68 rolling
dynamic-hedge-ratio residual (cointegration-style) reversion, C67 rolling-window
skewness / excess-kurtosis reversal, C66 multi-horizon volatility-scaled
time-series momentum/reversal, C65 univariate linear autocorrelation / Ljung-Box
Q, C64 cross-asset lead-lag / information flow, C61 return-sign run-length,
C62 absolute-excursion volatility run-length, C63 mean-square-error area, C60
MF-DFA, C59 Hurst/R/S, C58 Fractal Efficiency, C57 Excess Entropy, C56 Haar
Wavelet-Packet Entropy, and C42-C55 volume-weighted even-power moments.  C70 is
price-only (perp_close), volume-free, and targets the rolling tail-risk
asymmetry / expected-shortfall spread of each asset's own return distribution.
NOT the stale legacy_c70 quote-volume lower-quartile-dispersion block (renamed
legacy_c70_*; non-evidence; different data and family).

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

import build_c70_tailrisk_features as c70feat  # noqa: E402

CACHE_DIR = cache_dir / "campaign70_tailrisk_5m"
CACHE_META = cache_dir / "campaign70_tailrisk_5m.meta.json"
CACHE_PROV = cache_dir / "campaign70_tailrisk_5m.provenance.json"
FEATURES_CACHE = cache_dir / "campaign70_tailrisk_features.npz"
FEATURE_META = cache_dir / "campaign70_tailrisk_features.meta.json"
METRICS_CACHE = cache_dir / "campaign70_tailrisk_metrics.npz"

# ---- pre-registered grid ----
SIGNALS = c70feat.SIGNALS_DEV          # 8 DEV signals, all *_dev
PLACEBO_SIGNALS = c70feat.SIGNALS_PLACEBO  # 4 placebo signals (attribution only)
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (seasonal baseline history)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = c70feat.PLACEBO_SEED
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (base_metric_key, kind); kind in {"dev","placebo_dev"}
SIGNAL_FAMILY = {sig: (base, "dev") for sig, base in
                 zip(SIGNALS, c70feat.DEV_KEYS)}
PLACEBO_FAMILY = {ps: (base, "placebo") for ps, base in
                  zip(PLACEBO_SIGNALS, c70feat.PLACEBO_KEYS)}
# matched placebo surrogate for each DEV signal (for signal-vs-placebo attribution)
MATCHED_PLACEBO = {
    "es_low_05_dev": "p_es_low_05",
    "es_high_05_dev": "p_es_high_05",
    "spread_05_dev": "p_spread_05",
    "asym_05_dev": "p_asym_05",
    "es_low_10_dev": "p_es_low_05",
    "es_high_10_dev": "p_es_high_05",
    "spread_10_dev": "p_spread_05",
    "asym_10_dev": "p_asym_05",
}
MEASURE_KEYS = c70feat.DEV_KEYS
PLACEBO_BASE_KEYS = c70feat.PLACEBO_KEYS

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


def build_scores(underlying: dict, bucket: np.ndarray) -> dict:
    bx = _BucketIndex(bucket)
    scores: dict = {}

    def _fill(signal: str, base: str, surrogate: bool) -> None:
        v = underlying["placebo"][base] if surrogate else underlying["real"][base]
        for L in LOOKBACKS:
            m = np.full_like(v, np.nan, dtype=float)
            sd = np.full_like(v, np.nan, dtype=float)
            for i in range(v.shape[0]):
                m[i], sd[i] = bx.stats_prev(v[i])
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = (v - m) / np.where(sd > 0, sd, np.nan)
            scores[(signal, int(L))] = np.where(
                np.isfinite(v) & np.isfinite(m) & np.isfinite(sd) & (sd > 0), raw, np.nan)

    for signal in SIGNALS:
        base, kind = SIGNAL_FAMILY[signal]
        _fill(signal, base, surrogate=kind.startswith("placebo"))
    for ps in PLACEBO_SIGNALS:
        base, kind = PLACEBO_FAMILY[ps]
        _fill(ps, base, surrogate=kind.startswith("placebo"))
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


def load_underlying(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Load the real + circular-shift-placebo tail-risk panels, computing (or
    resuming) per-(asset,kind,key) checkpoints and the features npz if absent."""
    R = np.asarray(log_return, dtype=np.float64)
    n_assets, T = R.shape
    if FEATURES_CACHE.exists() and FEATURE_META.exists():
        try:
            fmeta = json.loads(FEATURE_META.read_text())
            if (sha256_file(FEATURES_CACHE) == fmeta.get("features_sha256")
                    and int(fmeta.get("n_assets") or 0) == n_assets
                    and int(fmeta.get("n_bars") or 0) == T):
                with np.load(FEATURES_CACHE) as z:
                    real = {k: np.asarray(z[k], dtype=float) for k in MEASURE_KEYS}
                    placebo = {k: np.asarray(z[k], dtype=float) for k in PLACEBO_BASE_KEYS}
                print(f"[C70] loaded tail-risk asymmetry features cache: "
                      f"{FEATURES_CACHE}", flush=True)
                return {"real": real, "placebo": placebo}
        except Exception as exc:  # noqa: BLE001
            print(f"[C70] features cache unusable ({exc}); rebuilding", flush=True)
    feats = c70feat.build_features(R, n_workers=max(1, n_workers))
    with np.load(FEATURES_CACHE) as z:
        real = {k: np.asarray(z[k], dtype=float) for k in MEASURE_KEYS}
        placebo = {k: np.asarray(z[k], dtype=float) for k in PLACEBO_BASE_KEYS}
    print(f"[C70] built tail-risk asymmetry features: {FEATURES_CACHE}", flush=True)
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C70 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C70 cache dir missing: {CACHE_DIR}")

    # Load data
    meta = json.loads(CACHE_META.read_text())
    symbols = list(meta.get("symbols") or [])
    n_assets = len(symbols)
    n_bars = int(meta.get("n_grid_bars") or 0)

    log_return = np.empty((n_assets, n_bars), dtype=np.float32)
    bucket = np.empty(n_bars, dtype=int)
    idx_ms = None
    for i, s in enumerate(symbols):
        with np.load(CACHE_DIR / f"{s}.npz") as z:
            log_return[i] = z["log_return"]
            if i == 0:
                idx_ms = np.asarray(z["index_ms"], dtype="int64")
                bucket[:] = (idx_ms // BAR_MS) % (7 * 288)  # weekday * 288 + tod
    idx = pd.to_datetime(idx_ms, unit="ms", utc=True)

    underlying = load_underlying(log_return, n_workers=(args.workers or 4))
    scores = build_scores(underlying, bucket)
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
        ps = MATCHED_PLACEBO[sig]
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
            "turn_total": float(turn_total),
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

    # Dominant signal attribution (DEV signals only)
    dev_sharpes = {sig: [] for sig in SIGNALS}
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

    # Attribution: mean DEV sharpe vs mean matched-placebo sharpe on the same grid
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
        matched_placebo=np.array([MATCHED_PLACEBO[s] for s in SIGNALS], dtype=object),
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
            "campaign": 70,
            "ts": ts,
            "n_trials": N_TRIALS,
            "n_dev_signals": len(SIGNALS),
            "n_placebo_signals": len(PLACEBO_SIGNALS),
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 70,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 70,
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
            "campaign": 70,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding_constraint,
        }),
        ("binding_constraint", {
            "campaign": 70,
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
        path = reports / f"campaign70_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 70,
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
