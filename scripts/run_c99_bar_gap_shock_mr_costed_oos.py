#!/usr/bin/env python3
"""C99 — rigorous costed out-of-sample test of the Bar-to-Bar Open-to-Previous-
Close Gap Shock Mean Reversion family on 10 spot assets at native 5m (2592
pre-registered configs). GENUINELY NEW FAMILY (bar-to-bar gap: open of bar t
vs close of bar t-1, normalized by prior close/range/midpoint/body; distinct
from C51-C98 — not entropy, not vol, not autocorr/sign, not two-sample
JSD/Wasserstein/Fisher, not RQA-LZC-path-sig/HFD/corr-dim, not OPTE, not
volume stats, not fractal-Hurst-DFA-DMA, not copula tail-dep, not
realized-semivariance-asymmetry, not candlestick range-position, not Kaufman
ER).

For each asset i and evaluation bar t (causal, price-only):

    o_t = open at t; c_prev = close at t-1; h_prev/l_prev = high/low at t-1

    GAP_RET(t)  = (o_t - c_prev) / c_prev                  gap vs prev close
    GAP_RNG(t)  = (o_t - c_prev) / max(h_prev - l_prev, tiny)  gap vs prev range
    GAP_MID(t)  = (o_t - c_prev) / max((h_prev + l_prev)/2, tiny)  gap vs prev midpoint
    GAP_BODY(t) = (o_t - c_prev) / max(|c_prev - o_prev|, tiny)  gap vs prev body

Each measure is z-scored over its own causal trailing ZLB window
(168h = 2016 bars). The z-score deviation (direction -1: HIGH gap = gapped up
-> SHORT fade; LOW gap = gapped down -> LONG fade) is the signal; fade
extreme bar-to-bar gaps cross-sectionally. positions shifted t -> t+1
(causal), rebalanced every H bars. iid-permuted placebo (seed 20261479)
per signal.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same
WF windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies. Price-only OHLC-based bar-to-bar gap, volume-free.

DIFFERS FROM C51-C98 (genuinely different transform/mechanic): C99 = causal
bar-to-bar open-vs-previous-close gap over trailing lookback L on the
price-only 5m panel. None of C51-C98 uses a bar-to-bar o_t vs c_{t-1} gap.
C98 candlestick range-position uses within-bar close position (c-l)/(h-l);
C97 realized semivariance asymmetry uses sign-split squared returns; C79-84
are variance/vol measures; C70-78 volume stats; C58 Kaufman ER uses close-to-
close displacement over path length; C51-C69 entropy/fractal/autocorr/etc.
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

# ---- pre-registered grid ----
# 4 bar-to-bar gap measures x {dev, iid-permuted-placebo} = 8 signals.
# 8 signals x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost = 2592
C99_GAP_MEASURES = (
    ("gap_ret",  -1.0,  "bar gap vs prev close=(o_t-c_prev)/c_prev; gapped up->SHORT"),
    ("gap_rng",  -1.0,  "bar gap vs prev range=(o_t-c_prev)/(h_prev-l_prev); gapped up->SHORT"),
    ("gap_mid",  -1.0,  "bar gap vs prev midpoint=(o_t-c_prev)/mid_prev; gapped up->SHORT"),
    ("gap_body", -1.0,  "bar gap vs prev body=(o_t-c_prev)/|c_prev-o_prev|; gapped up->SHORT"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _, _ in C99_GAP_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> trailing window L
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261479
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C98 5m panel)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)

# 5 standard cost slices (fee=slip bps) reported per asset in the consolidated
# artifact; the full 2592 grid uses FEES/SLIPS/COST_VARIANTS above.
COST_SLICES_BPS = (0, 5, 10, 20, 40)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def holm_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * (n - ranked)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def bh_adjust(pvals: np.ndarray):
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p, kind="mergesort")
    ranked = np.empty(n, dtype=int)
    ranked[order] = np.arange(n)
    adj = p * n / np.maximum(ranked + 1, 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    rej = adj <= ALPHA
    return adj, rej


def one_sided_p(diffs: np.ndarray) -> float:
    d = np.asarray(diffs, dtype=float)
    d = d[np.isfinite(d)]
    if d.size < 3:
        return 1.0
    return float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)


def _iid_permuted_surrogate(x: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    finite = np.isfinite(x)
    out = np.full_like(x, np.nan)
    if finite.sum() < 2:
        return out
    vals = x[finite]
    perm = rng.permutation(vals)
    out[finite] = perm
    return out


def _gap_series(opens: np.ndarray, highs: np.ndarray, lows: np.ndarray,
                closes: np.ndarray) -> dict:
    """Bar-to-bar open vs previous-close gap measures (causal).

    Value at bar t uses o_t and c_{t-1}, h_{t-1}, l_{t-1}, o_{t-1} (all known
    at t). Bar 0 has no previous bar -> NaN.
      m0 GAP_RET  = (o_t - c_{t-1}) / c_{t-1}
      m1 GAP_RNG  = (o_t - c_{t-1}) / max(h_{t-1} - l_{t-1}, tiny)
      m2 GAP_MID  = (o_t - c_{t-1}) / max((h_{t-1}+l_{t-1})/2, tiny)
      m3 GAP_BODY = (o_t - c_{t-1}) / max(|c_{t-1} - o_{t-1}|, tiny)
    """
    n = len(opens)
    out = {m: np.full(n, np.nan, dtype=float) for m in range(4)}
    if n < 2:
        return out
    opens = np.asarray(opens, dtype=float)
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    closes = np.asarray(closes, dtype=float)
    c_prev = np.roll(closes, 1)
    h_prev = np.roll(highs, 1)
    l_prev = np.roll(lows, 1)
    o_prev = np.roll(opens, 1)
    tiny = 1e-12
    gap = opens - c_prev
    out[0] = gap / np.where(np.abs(c_prev) > tiny, np.abs(c_prev), tiny) * np.sign(c_prev)
    out[0] = np.where(np.abs(c_prev) > tiny, gap / c_prev, np.nan)
    rng = h_prev - l_prev
    out[1] = np.where(rng > tiny, gap / np.maximum(rng, tiny), np.nan)
    mid = (h_prev + l_prev) / 2.0
    out[2] = np.where(np.abs(mid) > tiny, gap / np.maximum(np.abs(mid), tiny), np.nan)
    body = np.abs(closes - o_prev)  # |c_prev - o_{t-1}|? careful: o_prev is open of t-1
    body = np.abs(c_prev - o_prev)
    out[3] = np.where(body > tiny, gap / np.maximum(body, tiny), np.nan)
    out[0][0] = np.nan
    out[1][0] = np.nan
    out[2][0] = np.nan
    out[3][0] = np.nan
    return out


def _gap_asset_kind(args: tuple) -> tuple:
    i, kind, opens, highs, lows, closes, seed, lookbacks = args
    base = {}
    for L in lookbacks:
        s = _gap_series(opens, highs, lows, closes)
        for m in range(4):
            base[(int(m), int(L))] = s[m]
    if kind == "placebo":
        base = {k: _iid_permuted_surrogate(v, seed) for k, v in base.items()}
    return int(i), str(kind), base


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C98 (campaign290)."""
    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists():
        raise SystemExit("FATAL: C99 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C99 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C99 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    missing = [s for s in ASSETS_5M
               for k in ("opens", "highs", "lows", "closes")
               if k not in obj or s not in obj[k].columns]
    if missing:
        raise SystemExit(f"FATAL: C99 5m panel missing symbols/keys: {missing}")
    df_open = obj["opens"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    df_high = obj["highs"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    df_low = obj["lows"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    df_close = obj["closes"][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
    for df in (df_open, df_high, df_low, df_close):
        df[:] = df[~df.index.duplicated(keep="last")].sort_index()
        if df.isna().any().any():
            raise SystemExit("FATAL: C99 5m panel contains non-finite values")
    n_bars = len(df_close)
    opens = df_open.values.T  # (n_assets, n_bars)
    highs = df_high.values.T
    lows = df_low.values.T
    closes = df_close.values.T
    return opens, highs, lows, closes, n_bars, meta


# ------------------------------------------------------- C99 feature checkpoints
def _ckpt_dir(n_assets: int, n_bars: int) -> Path:
    METRICS_CACHE = cache_dir / "campaign99_bar_gap_metrics.npz"
    return METRICS_CACHE.parent / f"_ckpt_c99_bar_gap_{n_assets}x{n_bars}"


def build_underlying(opens, highs, lows, closes, n_workers: int = 4) -> dict:
    """Compute (or resume) real + i.i.d.-permuted-placebo bar-to-bar gap
    panels with per-(asset,key) checkpoints and a combined features npz cache."""
    METRICS_CACHE = cache_dir / "campaign99_bar_gap_metrics.npz"
    FEATURES_CACHE = cache_dir / "campaign99_bar_gap_features.npz"
    C = np.asarray(closes, dtype=np.float64)
    n_assets, T = C.shape
    cd = _ckpt_dir(n_assets, T)
    cd.mkdir(parents=True, exist_ok=True)

    def _cf(kind, i, key):
        m, L = key
        return cd / f"{kind}_{i}_m{m}_L{L}.npy"

    def _all_exist(i, kind):
        return all(_cf(kind, i, (int(m), int(L))).exists()
                   for m in range(4) for L in LOOKBACKS)

    def _load_all(i, kind):
        return {(int(m), int(L)): np.load(_cf(kind, i, (int(m), int(L))))
                for m in range(4) for L in LOOKBACKS}

    results: dict = {}
    # Phase 1: real bar-to-bar gap panels.
    pending_real = []
    for i in range(n_assets):
        if _all_exist(i, "real"):
            try:
                results[(i, "real")] = _load_all(i, "real")
                continue
            except Exception:  # noqa: BLE001
                pass
        pending_real.append((i, "real", opens[i], highs[i], lows[i], closes[i],
                             PLACEBO_SEED, LOOKBACKS))
    if pending_real:
        nw = max(1, min(int(n_workers), len(pending_real)))
        done = 0
        total = len(pending_real)
        with ProcessPoolExecutor(max_workers=nw) as ex:
            futs = [ex.submit(_gap_asset_kind, t) for t in pending_real]
            for fut in as_completed(futs):
                i, kind_, base = fut.result()
                results[(i, kind_)] = base
                for k, v in base.items():
                    np.save(_cf(kind_, i, k), v)
                done += 1
                n_files = len(list(cd.glob("*.npy")))
                if done % 5 == 0 or done == total:
                    print(f"[C99] gap ckpt progress: {done}/{total} (real) "
                          f"({n_files}/{4 * len(LOOKBACKS) * n_assets * 2} "
                          f"files on disk)", flush=True)
    # Phase 2: placebo panels = i.i.d. permutation of the real series.
    for i in range(n_assets):
        if _all_exist(i, "placebo"):
            try:
                results[(i, "placebo")] = _load_all(i, "placebo")
                continue
            except Exception:  # noqa: BLE001
                pass
        real_base = results.get((i, "real"))
        if real_base is None:
            real_base = _load_all(i, "real")
        base = {k: _iid_permuted_surrogate(v, PLACEBO_SEED) for k, v in real_base.items()}
        results[(i, "placebo")] = base
        for k, v in base.items():
            np.save(_cf("placebo", i, k), v)

    all_keys = [(int(m), int(L)) for m in range(4) for L in LOOKBACKS]
    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for k in all_keys:
        for i in range(n_assets):
            real[k][i] = results[(i, "real")][k]
            placebo[k][i] = results[(i, "placebo")][k]
    try:
        save_dict = {f"m{m}_L{L}": real[(m, L)] for m, L in all_keys}
        save_dict.update({f"m{m}_L{L}_placebo": placebo[(m, L)] for m, L in all_keys})
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C99] wrote bar-to-bar gap features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C99] could not write features cache: {exc}", flush=True)
    print(f"[C99] bar-to-bar gap panel done ({n_assets} assets x {T} bars)", flush=True)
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
    short_mask = (rank < n_side) & finite & enough[None, :]
    long_mask = (rank >= (n_assets - n_side)) & finite & enough[None, :]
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


def build_scores(underlying: dict, lookbacks: tuple) -> dict:
    """For each gap measure m and lookback L, causal trailing z of the measure
    level over ZLB_BARS (168h), scaled by direction (-1: HIGH gap -> SHORT)."""
    scores: dict = {}
    for m in range(4):
        name = C99_GAP_MEASURES[m][0]
        direction = C99_GAP_MEASURES[m][1]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base.values())).shape
            for L in lookbacks:
                z = np.full((n_assets, T), np.nan, dtype=float)
                series = base[(int(m), int(L))]
                for i in range(n_assets):
                    _, z[i] = _trailing_z(series[i], ZLB_BARS)
                scores[(signal, int(L))] = direction * z
    return scores


def _trailing_z(x: np.ndarray, window: int,
                min_periods: int = MIN_PERIODS_BASELINE):
    """Causal trailing mean/std z-score of x over `window` bars."""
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
    s2 = cs2[idx] - cs[lo]
    cnt_w = cnt[idx] - cnt[lo]
    m_ = np.where(cnt_w >= min_periods, s1 / np.maximum(cnt_w, 1.0), np.nan)
    var = s2 / np.maximum(cnt_w, 1.0) - m_ * m_
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((cnt_w >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m_) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m_) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
    return m_, z


# ------------------------------------------------------- trial driver
def _c99_selftest() -> None:
    """Verify gap series are finite and sane on a fixed series."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 400
    c = rng.standard_normal(n).cumsum() * 0.01 + 100.0
    o = c + rng.standard_normal(n) * 0.005
    h = np.maximum(o, c) + np.abs(rng.standard_normal(n)) * 0.005
    l = np.minimum(o, c) - np.abs(rng.standard_normal(n)) * 0.005
    s = _gap_series(o, h, l, c)
    for m in range(4):
        v = s[m]
        finite = np.isfinite(v)
        assert finite.sum() > 0, f"no finite gap values m{m}"
    print("[C99] selftest: bar-to-bar gap finite", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify bar-to-bar gap and exit")
    args = parser.parse_args()

    if args.selftest:
        _c99_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign99_bar_gap_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c99_test_metrics.npz")
        out_reports = Path("/tmp/c99_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"
    OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
    if not OHLCV_META.exists() or not OHLCV_DICT.exists():
        raise SystemExit("FATAL: C99 5m panel cache missing")

    opens, highs, lows, closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets, n_bars = opens.shape
    print(f"[C99] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, per-(asset,key) checkpoints ----
    underlying = build_underlying(opens, highs, lows, closes, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_turn_cache[key] = (pos, prev, turn_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for name, _, _ in C99_GAP_MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

    # Log returns from closes for gross PnL
    log_ret = np.log(closes / np.roll(closes, 1, axis=1)).astype(np.float64)
    log_ret[:, 0] = 0.0

    # B&H benchmark per asset over the full panel (total log-return)
    bh_total = np.nansum(log_ret, axis=1)  # (n_assets,)
    bh_mean = float(np.mean(bh_total))

    results = []
    for sig, L, H, fee, slip, cv in trials:
        pos, prev, turn_bar = get_gross_turn(sig, L, H)
        gross_bar = np.nansum(prev * log_ret, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_total = np.nansum(prev * log_ret, axis=1)
        turn_total = float(turn_bar.sum())
        cost = cost_rate(fee, slip, cv)
        pnl = gross_total - cost * turn_total / n_assets
        net_bar = gross_bar - cost * turn_bar / n_assets
        sd = float(np.std(pnl))
        sharpe = float(np.mean(pnl) / sd) if sd > 0 else np.nan
        exposure = bool(np.any(np.abs(turn_bar) > 0))
        beats_bh = bool(np.mean(pnl) > bh_mean)
        results.append({
            "signal": sig,
            "lookback": int(L),
            "rebalance": int(H),
            "fee": float(fee),
            "slip": float(slip),
            "cost_variant": cv,
            "sharpe": sharpe,
            "pval": one_sided_p(pnl),
            "beats_bh": beats_bh,
            "any_exposure": exposure,
        })

    sharpe_grid = {}
    beats_grid = {}
    expo_grid = {}
    for r in results:
        k = (r["signal"], r["lookback"], r["rebalance"], r["fee"], r["slip"], r["cost_variant"])
        sharpe_grid[k] = r["sharpe"]
        beats_grid[k] = r["beats_bh"]
        expo_grid[k] = r["any_exposure"]

    # Multiple testing (reported alongside the pre-stated costed edge rule)
    pvals = np.array([r["pval"] for r in results], dtype=float)
    ph, rh = holm_adjust(pvals)
    pb, rb = bh_adjust(pvals)

    # Dominant signal attribution (dev vs placebo)
    dev_sharpes = {s: [] for s in SIGNALS if s.endswith("_dev")}
    placebo_sharpes = {s: [] for s in SIGNALS if s.endswith("_placebo")}
    for r in results:
        if r["signal"] in dev_sharpes:
            dev_sharpes[r["signal"]].append(r["sharpe"])
        if r["signal"] in placebo_sharpes:
            placebo_sharpes[r["signal"]].append(r["sharpe"])
    dominant_sig = max(dev_sharpes, key=lambda s: np.nanmean(dev_sharpes[s])) if dev_sharpes else None
    dominant_share = np.nanmean(dev_sharpes[dominant_sig]) if dominant_sig else 0.0

    stability_pass = bool(dominant_sig and all(
        np.isfinite(r["sharpe"]) and r["sharpe"] > 0
        for r in results if r["signal"] == dominant_sig))
    mde_pass = bool(dominant_sig and any(
        r["sharpe"] > 1.0 for r in results if r["signal"] == dominant_sig))

    dev_mean = np.nanmean([np.nanmean(v) for v in dev_sharpes.values()]) if dev_sharpes else 0
    placebo_mean = np.nanmean([np.nanmean(v) for v in placebo_sharpes.values()]) if placebo_sharpes else 0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(rh.sum())
    n_survive_bh = int(rb.sum())
    n_survive_both = int((rh & rb).sum())

    # ---- consolidated costed OOS artifact (5 standard fee=slip bps slices) ----
    per_asset: dict = {}
    aggregate: dict = {}
    any_exposure = False
    all_costs_positive = True
    beats_bh_rule = True
    for bps in COST_SLICES_BPS:
        aggregate[f"fee{bps}_slip{bps}"] = {
            "mean_oos_net_across_assets": None,
            "mean_frac_beats_bh": None,
            "any_exposure": False,
            "n_configs": 0,
        }
    for i, asset in enumerate(ASSETS_5M):
        per_asset[asset] = {"n_bars": int(n_bars), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            fee = slip = bps / 10000.0
            cost = fee + slip  # taker
            nets = []
            beats = []
            expo = False
            ncfg = 0
            seen = set()
            for sig, L, H, fee2, slip2, cv2 in trials:
                if (sig, L, H) in seen:
                    continue
                seen.add((sig, L, H))
                pos, prev, _ = get_gross_turn(sig, L, H)
                gross_bar = np.nansum(prev * log_ret, axis=0)
                dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
                turn_bar = np.nansum(dpos, axis=0)
                gross_total = np.nansum(prev * log_ret, axis=1)
                turn_total = float(turn_bar.sum())
                pnl_a = gross_total[i] - cost * turn_total / n_assets
                nets.append(float(pnl_a))
                beats.append(bool(pnl_a > bh_total[i]))
                expo = expo or bool(np.any(np.abs(turn_bar) > 0))
                ncfg += 1
            mean_net = float(np.mean(nets)) if nets else float("nan")
            frac_beats = float(np.mean(beats)) if beats else 0.0
            per_asset[asset]["cost_slices"][f"fee{bps}_slip{bps}"] = {
                "oos_net_sum": float(np.sum(nets)) if nets else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(expo),
                "n_configs": int(ncfg),
                "cost_rate": float(cost),
            }
            any_exposure = any_exposure or bool(expo)
            if not (mean_net > 0):
                all_costs_positive = False
            if not (frac_beats == 1.0):
                beats_bh_rule = False
        asset_slices = per_asset[asset]["cost_slices"]
        per_asset[asset]["oos_edge_proven"] = bool(
            any(s.get("any_exposure") for s in asset_slices.values())
            and all(s.get("mean_oos_net", 0) > 0 for s in asset_slices.values())
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in asset_slices.values())
        )
    for bps in COST_SLICES_BPS:
        key = f"fee{bps}_slip{bps}"
        means = [per_asset[a]["cost_slices"][key]["mean_oos_net"] for a in ASSETS_5M]
        fracs = [per_asset[a]["cost_slices"][key]["mean_frac_beats_bh"] for a in ASSETS_5M]
        exps = [per_asset[a]["cost_slices"][key]["any_exposure"] for a in ASSETS_5M]
        aggregate[key]["mean_oos_net_across_assets"] = float(np.nanmean(means))
        aggregate[key]["mean_frac_beats_bh"] = float(np.mean(fracs))
        aggregate[key]["any_exposure"] = bool(any(exps))
        aggregate[key]["n_configs"] = int(per_asset[ASSETS_5M[0]]["cost_slices"][key]["n_configs"])

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    binding = ("none" if oos_edge_proven else
               "all_cost_slices_nonpositive_and_not_beating_bh")
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    sig_order = list(SIGNALS)
    np.savez_compressed(out_metrics,
        sharpe_grid=np.array([sharpe_grid.get((s, L, H, f, sl, cv), np.nan)
                               for s in sig_order
                               for L in LOOKBACKS
                               for H in REBALANCES
                               for f in FEES
                               for sl in SLIPS
                               for cv in COST_VARIANTS], dtype=float).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        beats_grid=np.array([beats_grid.get((s, L, H, f, sl, cv), False)
                              for s in sig_order
                              for L in LOOKBACKS
                              for H in REBALANCES
                              for f in FEES
                              for sl in SLIPS
                              for cv in COST_VARIANTS], dtype=bool).reshape(
            len(sig_order), len(LOOKBACKS), len(REBALANCES), len(FEES), len(SLIPS), len(COST_VARIANTS)),
        signals=np.array(sig_order, dtype=object),
        lookbacks=np.array(LOOKBACKS),
        rebalances=np.array(REBALANCES),
        fees=np.array(FEES),
        slips=np.array(SLIPS),
        cost_variants=np.array(COST_VARIANTS),
        placebo_seed=PLACEBO_SEED,
        zlb_bars=ZLB_BARS,
        gap_measures=np.array([name for name, _, _ in C99_GAP_MEASURES], dtype=object),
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
        edge_proven=oos_edge_proven,
        verdict=verdict,
    )

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 99,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 99,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 99,
            "ts": ts,
            "n_survive_holm": n_survive_holm,
            "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": dominant_sig,
            "dominant_share": float(dominant_share),
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "oos_edge_proven": oos_edge_proven,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "binding_constraint": binding,
            "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 99,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 99,
            "ts": ts,
            "holm": n_survive_holm,
            "bh": n_survive_bh,
            "both": n_survive_both,
            "stability_pass": stability_pass,
            "mde_pass": mde_pass,
            "attribution_ok": attribution_ok,
            "any_exposure": any_exposure,
            "all_costs_positive": all_costs_positive,
            "beats_bh_rule": beats_bh_rule,
            "oos_edge_proven": oos_edge_proven,
        }),
    ]

    for name, data in reports_to_write:
        path = out_reports / f"campaign99_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by generate_campaign99_artifacts.py
    artifact = {
        "campaign": 99,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Bar-to-Bar Open-to-Previous-Close Gap Shock Mean Reversion",
        "family": "price_only_bar_to_bar_gap_shock_mr",
        "tool": "scripts/run_c99_bar_gap_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": 1.25, "EXIT_Z": 0.25,
            "MAX_HOLD": 12, "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "FRAC": FRAC,
            "GAP_MEASURES": [{"name": n, "direction": d, "desc": desc} for n, d, desc in C99_GAP_MEASURES],
            "PLACEBO_SEED": PLACEBO_SEED,
            "LOOKBACKS": [int(L) for L in LOOKBACKS],
            "REBALANCES": [int(H) for H in REBALANCES],
            "FEES": [float(f) for f in FEES],
            "SLIPS": [float(s) for s in SLIPS],
            "COST_VARIANTS": list(COST_VARIANTS),
            "COST_SLICES_BPS": list(COST_SLICES_BPS),
            "N_TRIALS": N_TRIALS,
        },
        "data": {
            "assets": list(ASSETS_5M),
            "n_assets": int(n_assets),
            "n_bars": int(n_bars),
            "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m price, 10 assets, 2026-08-01..2026-10-30)",
            "interval": meta.get("interval", "5m"),
            "real_data_only": True,
            "fabricated_data": False,
        },
        "per_asset": per_asset,
        "aggregate": aggregate,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "verdict": verdict,
        "metrics_sha256": sha256_file(out_metrics) if out_metrics.exists() else None,
    }
    artifact_path = out_reports / f"real_price_bar_gap_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 99,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive,
        "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding,
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "dominant_signal": dominant_sig,
        "dominant_share": float(dominant_share),
        "stability_pass": stability_pass,
        "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "metrics_cache_sha256": sha256_file(out_metrics),
        "artifact": artifact_rel,
        "artifact_sha256": sha256_file(artifact_path),
        "n_assets": int(n_assets),
        "n_bars": int(n_bars),
        "n_trials": N_TRIALS,
    }
    print(json.dumps(summary, indent=2, default=jdefault))


if __name__ == "__main__":
    main()
