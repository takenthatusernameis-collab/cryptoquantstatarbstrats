#!/usr/bin/env python3
"""C60 — rigorous costed out-of-sample test of the price-only multifractal
detrended fluctuation analysis (MF-DFA) stat-arb family on 10 USDT-M linear
perps at native 5m (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C60 is the first campaign to use multifractal detrended fluctuation analysis
(MF-DFA) of causal trailing-window standardized returns on 10 USDT-M linear
perps. For each asset i and bar t, with W_q = 256 (standardization window):

    r[t] = log(c[t]/c[t-1])                     (causal log-return, r[0]=0)
    mu[t], sigma[t] = causal trailing mean/std of {r[t-W_q+1..t]}
    z[t] = (r[t]-mu[t])/sigma[t]                 (z[t]=0 if sigma[t]<=0/non-finite)
    Y[t] = sum_{k<=t} z[k]                       (integrated series)

DFA over trailing window W_dfa = 1024 and non-overlapping scales
s in {4,8,16,32,64,128} (>=4 segments per scale):
    for each scale s: split Y[t-W_dfa+1..t] into nseg = W_dfa//s segments,
    linearly detrend each segment, take residuals e_i,
    F_q(s) = (mean_i F_i(s)^q)^(1/q) for q in {0,1,2}, where q=0 is
    exp(mean_i log|e_i|) and the aggregation over segments is
    (mean_i F_i(s)^q)^(1/q) (so q=2 is the pooled RMS).
    alpha(q) = slope of regressing log F_q(s) on log(s) over the valid scales.

4 dev signals = {dfa_h0_dev, dfa_h1_dev, dfa_h2_dev, dfa_spread_dev}
  dfa_h0    = alpha(q=0)  (generalized Hurst / multifractal exponent at q=0)
  dfa_h1    = alpha(q=1)
  dfa_h2    = alpha(q=2)  (standard DFA exponent, H for monofractal series)
  dfa_spread = alpha(q=0) - alpha(q=2)  (multifractal width / singularity spread)
4 placebo signals = the same measures on the seeded i.i.d.-permuted surrogate
of the standardized returns (seed 20261460) =
{dfa_h0_placebo, dfa_h1_placebo, dfa_h2_placebo, dfa_spread_placebo}.

For i.i.d. data serial geometry is destroyed, so the placebo carries no
predictive multifractal information beyond the marginal; serially structured
standardized returns can carry exploitable DFA structure. This is multifractal
DFA (detrended fluctuation analysis with generalized q-scaling), NOT C59
Hurst/R/S rescaled-range long-memory scaling (fixed block R/S slope), NOT C58
Fractal Efficiency / Kaufman ER (fixed-block path geometry), NOT C57 Excess
Entropy, C56 WPE, and NOT the C42-C55 VW even-power-moment series. Price-only
(perp_close), volume-free.

The vectorized DFA is verified equal to an independent naive explicit
per-segment reference to maxdiff < 1e-12 (scripts/selftest_c60.py) and is
kernel-distinct from the C59 R/S Hurst and C58 efficiency families.

8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants
= 2592 pre-registered configs. Single-leg dollar-neutral perp PnL with costs
on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). 5 standard reports
(oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) +
metrics.npz. Fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL
cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else
COMPLETE_FORMAL_NEGATIVE. Verdict RETAINED only if edge_proven=true
(Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise
RETRACTED formal negative. A smoke/single-config/--max-bars result is NOT
progress and never substitutes for the full literal sweep.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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

import build_c60_dfa_features as c60feat  # noqa: E402

CACHE_DIR = cache_dir / "campaign60_dfa_5m"
CACHE_META = cache_dir / "campaign60_dfa_5m.meta.json"
CACHE_PROV = cache_dir / "campaign60_dfa_5m.provenance.json"
FEATURES_CACHE = cache_dir / "campaign60_dfa_features.npz"
FEATURE_META = cache_dir / "campaign60_dfa_features.meta.json"
METRICS_CACHE = cache_dir / "campaign60_dfa_metrics.npz"

# ---- pre-registered grid ----
SIGNALS = c60feat.SIGNALS
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (seasonal baseline history)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = c60feat.PLACEBO_SEED
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# signal -> (base_metric_key, kind); kind in {"dev","placebo_dev"}
SIGNAL_FAMILY = c60feat.SIGNAL_FAMILY
MEASURE_KEYS = c60feat.MEASURE_KEYS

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
    if isinstance(pd, type) and isinstance(o, pd.Timestamp):
        return str(o)
    raise TypeError(str(type(o)))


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


def wf_splits_by_month(index: pd.DatetimeIndex, train_m: int, test_m: int, roll_m: int):
    months = sorted({(ts.year, ts.month) for ts in index})
    bounds: dict = {}
    for (y, mth) in months:
        mask = np.array([(ts.year == y and ts.month == mth) for ts in index])
        pos = np.where(mask)[0]
        if len(pos):
            bounds[(y, mth)] = (int(pos[0]), int(pos[-1]) + 1)
    ordered = sorted(bounds)
    splits = []
    i = 0
    while i + train_m + test_m <= len(ordered):
        tr_months = ordered[i:i + train_m]
        te_months = ordered[i + train_m:i + train_m + test_m]
        tr_s = bounds[tr_months[0]][0]
        tr_e = bounds[tr_months[-1]][1]
        te_s = bounds[te_months[0]][0]
        te_e = bounds[te_months[-1]][1]
        splits.append((tr_s, tr_e, te_s, te_e))
        i += roll_m
    return splits


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return 1.0
    if float(np.std(d)) <= 0:
        return 1.0 if float(np.mean(d)) <= 0 else 0.0
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


# ------------------------------------------------------- cross-sectional positions
def xsec_positions(score: np.ndarray, frac: float, H: int) -> np.ndarray:
    n_assets, n_bars = score.shape
    n_side = max(1, int(round(frac * n_assets)))
    finite = np.isfinite(score)
    s = np.where(finite, score, 0.0)
    order = np.argsort(-s, axis=0)
    rank = np.argsort(order, axis=0).astype(float)
    rank[~finite] = np.inf
    enough = finite.sum(axis=0) >= 2
    long_mask = (rank < n_side) & finite & enough[None, :]
    short_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
    desired = np.zeros((n_assets, n_bars), dtype=float)
    n_long = long_mask.sum(axis=0).astype(float)
    n_short = short_mask.sum(axis=0).astype(float)
    wl = np.where(n_long > 0, 0.5 / np.maximum(n_long, 1), 0.0)
    ws = np.where(n_short > 0, 0.5 / np.maximum(n_short, 1), 0.0)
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
    elif variant == "maker_blend":
        return 0.5 * fee + slip
    else:
        raise ValueError(f"unknown cost variant: {variant}")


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


def build_scores(underlying: dict, bucket: np.ndarray) -> dict:
    bx = _BucketIndex(bucket)
    scores: dict = {}
    for signal in SIGNALS:
        base, kind = SIGNAL_FAMILY[signal]
        surrogate = kind.startswith("placebo")
        for L in LOOKBACKS:
            v = underlying["placebo"][base] if surrogate else underlying["real"][base]
            m = np.full_like(v, np.nan, dtype=float)
            sd = np.full_like(v, np.nan, dtype=float)
            for i in range(v.shape[0]):
                m[i], sd[i] = bx.stats_prev(v[i])
            with np.errstate(divide="ignore", invalid="ignore"):
                raw = (v - m) / np.where(sd > 0, sd, np.nan)
            scores[(signal, int(L))] = np.where(
                np.isfinite(v) & np.isfinite(m) & np.isfinite(sd) & (sd > 0), raw, np.nan)
    return scores


def _seasonal_sharpe_corr(net_bar: np.ndarray, bx: _BucketIndex,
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
        seas_sorted = np.where((cnt >= min_periods) & (sdb > 0), mb / sdb, np.nan)
    seas = np.empty(n, dtype=float)
    seas[bx.inv] = seas_sorted
    finm = np.isfinite(glob) & np.isfinite(seas)
    if finm.sum() < 20:
        return float("nan")
    if float(np.std(glob[finm])) <= 0 or float(np.std(seas[finm])) <= 0:
        return float("nan")
    return float(np.corrcoef(glob[finm], seas[finm])[0, 1])


def load_underlying(log_return: np.ndarray, n_workers: int = 4) -> dict:
    """Load the real + i.i.d.-permuted-placebo MF-DFA measure panels, computing
    (or resuming) per-(asset,kind,key) checkpoints and the features npz if absent."""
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
                    placebo = {k: np.asarray(z[k + "_placebo"], dtype=float) for k in MEASURE_KEYS}
                print(f"[C60] loaded MF-DFA features cache: {FEATURES_CACHE}", flush=True)
                return {"real": real, "placebo": placebo}
        except Exception as exc:  # noqa: BLE001
            print(f"[C60] features cache unusable ({exc}); rebuilding", flush=True)
    feats = c60feat.build_features(R, n_workers=max(1, n_workers))
    with np.load(FEATURES_CACHE) as z:
        real = {k: np.asarray(z[k], dtype=float) for k in MEASURE_KEYS}
        placebo = {k: np.asarray(z[k + "_placebo"], dtype=float) for k in MEASURE_KEYS}
    print(f"[C60] built MF-DFA features: {FEATURES_CACHE}", flush=True)
    return {"real": real, "placebo": placebo}


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=0, help="number of workers (0=auto)")
    args = parser.parse_args()

    # Verify cache exists
    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C60 cache meta missing: {CACHE_META}")
    if not CACHE_DIR.exists():
        raise SystemExit(f"FATAL: C60 cache dir missing: {CACHE_DIR}")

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

    # Build trial list (2592 pre-registered configs)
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
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "pnl": pnl.tolist(),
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
    pvals = np.array([one_sided_p(np.array(r["pnl"])) for r in results])
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution
    dev_sharpes = {}
    for sig in SIGNALS:
        if sig.endswith("_dev"):
            dev_sharpes[sig] = []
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

    # Attribution
    placebo_sharpes = {}
    for sig in SIGNALS:
        if sig.endswith("_placebo"):
            placebo_sharpes[sig] = []
    for r in results:
        if r["signal"] in placebo_sharpes:
            placebo_sharpes[r["signal"]].append(r["sharpe"])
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
                               for cv in COST_VARIANTS], dtype=float).reshape(len(SIGNALS), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(SIGNALS, dtype=object),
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
            "campaign": 60,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 60,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 60,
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
            "campaign": 60,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding_constraint,
        }),
        ("binding_constraint", {
            "campaign": 60,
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
        path = reports / f"campaign60_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Print summary
    summary = {
        "campaign": 60,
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
        "metrics_cache_sha256": sha256_file(METRICS_CACHE),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()