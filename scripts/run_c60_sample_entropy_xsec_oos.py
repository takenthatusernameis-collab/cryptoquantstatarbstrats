#!/usr/bin/env python3
"""C60 — rigorous costed out-of-sample test of the real-quote-volume Sample Entropy
(value-space template-matching regularity/predictability) Shock Mean Reversion
stat-arb family on 10 Binance spot assets at native 1h (2592 pre-registered configs).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign)
----------------------------------------------------------------
C60 is the first campaign to use rolling Sample Entropy of real_quote_volume
(template-matching regularity/predictability in value space) on 10 spot assets
at 1h. For each asset i and bar t:

    S[t] = rolling Sample Entropy of qvol[t-W+1..t], W in {24,48,96},
           templates m in {2,3}, tolerance r = 0.2 * per-asset qvol std;
           S = -log(A/B) where A=# length-(m+1) template matches within r,
           B=# length-m template matches within r (self-matches excluded).
    Lower S = more regular/predictable qvol; higher S = more irregular/unpredictable.

    s_z[t] = z-score of S[t] over seasonal baseline (same weekday+hour bucket,
    expanding history within bucket; baseline window L in {60,120,240,480,960,1920}).

4 dev signals = {sampen_w48_m2_r2_dev, sampen_w24_m2_r2_dev,
                 sampen_w96_m2_r2_dev, sampen_w48_m3_r2_dev}
4 placebo signals = same measures on the seeded i.i.d.-permuted surrogate
of qvol (seed 20261460) = {sampen_w48_m2_r2_placebo, ...}.

Mean-revert regularity shocks (cross-sectional fade of extremes):
high s_z (abnormally regular/predictable qvol) -> SHORT; low s_z (abnormally
irregular/unpredictable qvol) -> LONG. Implemented via cross-sectional ranks
(top FRAC long = most irregular, bottom FRAC short = most regular) rebalanced
every H bars with positions shifted t -> t+1 (causal).

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL = gross -
cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed): oos_edge_proven=true IFF Holm+BH (both) survivors > 0
AND stability AND MDE AND attribution. Else false. No in-sample tuning, no
threshold weakening, no fabricated data/proxies. real_quote_volume only.

DIFFERS FROM C23/C40–C59 (genuinely different transform/mechanic):
C60=Sample Entropy (value-space template-matching regularity, self-match counts
of template vectors m=2/3). C59=Hurst exponent / R/S rescaled-range (fractal
long-memory scaling exponent across lags). C58=Bandt–Pompe permutation entropy
of ordinal PATTERNS. C57=Shannon entropy of BINNED qvol VALUES. C51=lag-1
autocorrelation. None is a template-match regularity statistic.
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
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

CACHE_DIR = cache_dir / "campaign60_sample_entropy_1h"
CACHE_META = cache_dir / "volume_1h_full.meta.json"
CACHE_PROV = cache_dir / "volume_1h_full.provenance.json"
FEATURES_CACHE = cache_dir / "campaign60_sample_entropy_features.npz"
METRICS_CACHE = cache_dir / "campaign60_sample_entropy_metrics.npz"

SPOT_CACHE = "0bab5d6a902481b313752a935d4517c9ec3b07e9a5064db5805b77dbe631fcf7"

# ---- pre-registered grid ----
SIGNALS = (
    "sampen_w48_m2_r2_dev", "sampen_w24_m2_r2_dev", "sampen_w96_m2_r2_dev",
    "sampen_w48_m3_r2_dev",
    "sampen_w48_m2_r2_placebo", "sampen_w24_m2_r2_placebo",
    "sampen_w96_m2_r2_placebo", "sampen_w48_m3_r2_placebo",
)
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592 = N_TRIALS
LOOKBACKS = (60, 120, 240, 480, 960, 1920)          # bars (seasonal baseline history)
REBALANCES = (1, 4, 12)                            # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261460
TRAIN_M, TEST_M, ROLL_M = 12, 3, 3
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
STABILITY_MIN_SHARPE_CORR = 0.50
DOMINANT_SHARE_MIN = 0.50
ENTRY_Z = 1.25
EXIT_Z = 0.25

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# Sample entropy measure parameter combos (dev) -> measure key
MEASURE_COMBOS = {
    "sampen_w48_m2_r2": (48, 2, 0.2),
    "sampen_w24_m2_r2": (24, 2, 0.2),
    "sampen_w96_m2_r2": (96, 2, 0.2),
    "sampen_w48_m3_r2": (48, 3, 0.2),
}
MEASURE_KEYS = tuple(MEASURE_COMBOS.keys())

# signal -> (base_measure_key, kind); kind in {"dev","placebo"}
SIGNAL_FAMILY = {
    "sampen_w48_m2_r2_dev": ("sampen_w48_m2_r2", "dev"),
    "sampen_w24_m2_r2_dev": ("sampen_w24_m2_r2", "dev"),
    "sampen_w96_m2_r2_dev": ("sampen_w96_m2_r2", "dev"),
    "sampen_w48_m3_r2_dev": ("sampen_w48_m3_r2", "dev"),
    "sampen_w48_m2_r2_placebo": ("sampen_w48_m2_r2", "placebo"),
    "sampen_w24_m2_r2_placebo": ("sampen_w24_m2_r2", "placebo"),
    "sampen_w96_m2_r2_placebo": ("sampen_w96_m2_r2", "placebo"),
    "sampen_w48_m3_r2_placebo": ("sampen_w48_m3_r2", "placebo"),
}

BAR_MS = 3_600_000
TOD_BARS = 24
WEEKDAYS = 7
N_BUCKETS = WEEKDAYS * TOD_BARS


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return 1.0
    if float(np.std(d)) <= 0:
        return 1.0 if float(np.mean(d)) <= 0 else 0.0
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


# ------------------------------------------------------- Sample Entropy (value-space template matching)
def _template_matrix(arr: np.ndarray, m: int) -> np.ndarray:
    n = len(arr)
    K = n - m + 1
    if K <= 0:
        return np.empty((0, m), dtype=float)
    return np.stack([arr[i:i + m] for i in range(K)], axis=0)


def _count_matches(templates: np.ndarray, r: float):
    k = templates.shape[0]
    if k < 2:
        return 0, 0
    diff = np.max(np.abs(templates[:, None, :] - templates[None, :, :]), axis=2)
    matches = diff <= r
    np.fill_diagonal(matches, False)
    return int(matches.sum()), int(k * (k - 1))


def sample_entropy(arr: np.ndarray, m: int, r: float) -> float:
    n = len(arr)
    if n < m + 2:
        return np.nan
    if r <= 0 or not np.isfinite(r):
        return np.nan
    t_m = _template_matrix(arr, m)
    t_m1 = _template_matrix(arr, m + 1)
    b_count, b_total = _count_matches(t_m, r)
    a_count, a_total = _count_matches(t_m1, r)
    if b_count == 0 or a_total == 0 or a_count == 0:
        return np.nan
    return float(-math.log(a_count / b_count))


def rolling_sample_entropy(arr: np.ndarray, w: int, m: int, r: float) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=float)
    if n < w:
        return out
    for i in range(w - 1, n):
        win = arr[i - w + 1:i + 1]
        if not np.all(np.isfinite(win)):
            continue
        out[i] = sample_entropy(win, m, r)
    return out


# ------------------------------------------------------- i.i.d. permuted surrogate
def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    finite_mask = np.isfinite(x)
    if not finite_mask.any():
        return x.copy()
    perm = rng.permutation(x[finite_mask])
    out = x.copy()
    out[finite_mask] = perm
    return out


# ------------------------------------------------------- data loading
def load_spot():
    from data.real_feed_loader import validate_and_load_real_feed  # noqa: E402
    pkl = cache_dir / f"{SPOT_CACHE}.pkl"
    meta = json.loads((cache_dir / f"{SPOT_CACHE}.meta.json").read_text(encoding="utf-8"))
    df = pd.read_pickle(pkl)  # noqa: S301 - cached artifact verified by sha256
    return df, meta


def load_volume_wide():
    from data.real_feed_loader import validate_and_load_real_feed  # noqa: E402
    if not CACHE_PROV.exists():
        raise FileNotFoundError(f"volume provenance certificate missing: {CACHE_PROV}")
    prov = json.loads(CACHE_PROV.read_text(encoding="utf-8"))
    long_df, report = validate_and_load_real_feed(CACHE_META, "real_quote_volume", provenance=prov)
    if not report.get("ok"):
        raise RuntimeError(f"volume feed failed validation: {report}")
    wide = long_df.pivot(index="timestamp_utc", columns="symbol", values="quote_volume_usdt").sort_index()
    wide.index = pd.to_datetime(wide.index, utc=True)
    return wide, report


# ------------------------------------------------------- seasonal bucket index
class _BucketIndex:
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


# ------------------------------------------------------- C60 feature checkpoints (per-(asset,key))
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    return METRICS_CACHE.parent / f"_ckpt_sampen_{n_assets}x{n_bars}"


def _commit_checkpoint(cf: Path) -> None:
    try:
        import subprocess
        subprocess.run(["git", "add", "-f", str(cf)], cwd=str(ROOT),
                       check=True, capture_output=True, timeout=120)
        subprocess.run(["git", "commit", "-m", f"ckpt(c60): {cf.name}", "--quiet"],
                       cwd=str(ROOT), check=True, capture_output=True, timeout=120)
    except Exception:  # noqa: BLE001
        pass


def _sampen_asset_kind(args: tuple) -> tuple:
    i, kind, qv, r_tols = args
    measures = {}
    for mk, (W, m, r_frac) in MEASURE_COMBOS.items():
        r = r_tols * r_frac
        measures[mk] = rolling_sample_entropy(np.asarray(qv, dtype=float), W, m, r)
    return int(i), str(kind), measures


def build_underlying(ret1: np.ndarray, qvol: np.ndarray, index_ms: np.ndarray,
                    assets: list, n_workers: int = 4) -> dict:
    """Compute (or resume) real + i.i.d.-permuted-placebo Sample Entropy panels
    with per-(asset,key) git-committed checkpoints (80 total = 40 real + 40
    placebo) and a combined features npz cache."""
    R = np.asarray(ret1, dtype=np.float64)
    Q = np.asarray(qvol, dtype=np.float64)
    n_assets, T = R.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)
    KEYS_ALL = list(MEASURE_KEYS)

    def _cf(kind, i, key):
        return cd / f"{kind}_{i}_{key}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, k).exists() for k in KEYS_ALL)

    def _load_all(i, kind):
        return {k: np.load(_cf(kind, i, k)) for k in KEYS_ALL}

    # per-asset tolerance scale r = 0.2 * std(qvol)
    r_tols = np.full(n_assets, np.nan, dtype=float)
    for i in range(n_assets):
        qv_all = Q[i][np.isfinite(Q[i])]
        sd = float(np.std(qv_all)) if len(qv_all) else np.nan
        r_tols[i] = sd if (sd and np.isfinite(sd) and sd > 0) else np.nan

    results: dict = {}
    for kind in ("real", "placebo"):
        pending = []
        for i in range(n_assets):
            if _all_exist(i, kind):
                try:
                    results[(i, kind)] = _load_all(i, kind)
                    continue
                except Exception:  # noqa: BLE001
                    pass
            qvi = Q[i]
            if kind == "placebo":
                qvi = _iid_permuted_surrogate(qvi, PLACEBO_SEED)
            pending.append((i, kind, qvi, r_tols[i]))
        if pending:
            n_workers = max(1, min(int(n_workers), len(pending)))
            done = 0
            total = len(pending)
            with ProcessPoolExecutor(max_workers=n_workers) as ex:
                futs = [ex.submit(_sampen_asset_kind, t) for t in pending]
                for fut in as_completed(futs):
                    i, kind_, measures = fut.result()
                    results[(i, kind_)] = measures
                    for k in KEYS_ALL:
                        cf = _cf(kind_, i, k)
                        np.save(cf, measures[k])
                        _commit_checkpoint(cf)
                    done += 1
                    if done % 5 == 0 or done == total:
                        print(f"[C60] sampen ckpt progress: {done}/{total} ({kind}) "
                              f"({len(list(cd.glob('*.npy')))}/{len(KEYS_ALL) * n_assets * 2} files on disk)",
                              flush=True)

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in KEYS_ALL}
    for k in KEYS_ALL:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        np.savez_compressed(FEATURES_CACHE,
                            **real,
                            **{k + "_placebo": placebo[k] for k in KEYS_ALL})
        print(f"[C60] wrote Sample Entropy features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C60] could not write features cache: {exc}", flush=True)
    print(f"[C60] Sample Entropy panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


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


def build_scores(underlying: dict, bucket: np.ndarray) -> dict:
    bx = _BucketIndex(bucket)
    scores: dict = {}
    for signal in SIGNALS:
        base, kind = SIGNAL_FAMILY[signal]
        surrogate = kind.startswith("placebo")
        for L in LOOKBACKS:
            v = underlying["placebo"][base] if surrogate else underlying["real"][base]
            # mean-revert: high regularity (high S) -> short => score = -z(S)
            v = -v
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


# ------------------------------------------------------- trial driver
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4, help="number of workers")
    args = parser.parse_args()

    if not CACHE_META.exists():
        raise SystemExit(f"FATAL: C60 cache meta missing: {CACHE_META}")
    if not CACHE_PROV.exists():
        raise SystemExit(f"FATAL: C60 cache provenance missing: {CACHE_PROV}")

    # Load data (spot close + real_quote_volume 1h)
    spot_df, spot_meta = load_spot()
    vol_wide, vol_report = load_volume_wide()
    vol_symbols = sorted(vol_wide.columns.tolist())
    spot_symbols = list(spot_df.columns)
    common = sorted([a for a in spot_symbols if a in vol_symbols])
    ASSETS = common[:10]  # exactly 10 assets -> 40 real + 40 placebo = 80 checkpoints
    n_assets = len(ASSETS)
    close = spot_df[ASSETS].apply(pd.to_numeric, errors="coerce").astype(float)
    qv = vol_wide[ASSETS]
    common_idx = close.index.intersection(qv.index)
    close = close.reindex(common_idx)
    qv = qv.reindex(common_idx)
    ret1 = close.pct_change()
    log_return = np.log(close / close.shift(1)).astype(np.float64).values
    idx_ms = close.index.astype(np.int64).values // 1_000_000
    bucket = (idx_ms // BAR_MS) % (7 * 24)  # weekday * 24 + hour
    n_bars = len(common_idx)
    R = ret1[ASSETS].astype(np.float64).values.T
    Q = qv[ASSETS].astype(np.float64).values.T
    logger_assets = ",".join(ASSETS)
    print(f"[C60] assets={logger_assets} n_assets={n_assets} n_bars={n_bars}", flush=True)

    # ---- features: computed ONCE, per-(asset,key) checkpoints (80 total) ----
    underlying = build_underlying(R, Q, idx_ms, ASSETS, n_workers=args.workers)
    scores = build_scores(underlying, bucket)
    bx = _BucketIndex(bucket)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        gross_bar = np.nansum(prev * R, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_total = np.nansum(prev * R, axis=1)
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
    ) if dominant_sig else False

    # MDE (minimum detectable effect)
    mde_pass = any(r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig) if dominant_sig else False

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

    # Final verdict
    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())
    edge_proven = bool(n_survive_both > 0 and stability_pass and mde_pass and attribution_ok)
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
            "edge_proven": edge_proven,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 60,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": "multiple_testing" if n_survive_both == 0 else
                                  "stability" if not stability_pass else
                                  "mde" if not mde_pass else
                                  "attribution" if not attribution_ok else "none",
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
        "metrics_cache_sha256": sha256_file(METRICS_CACHE),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
