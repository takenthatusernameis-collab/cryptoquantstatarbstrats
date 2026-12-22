#!/usr/bin/env python3
"""Campaign #113 (fail-closed, real data only): Cross-Sectional Signed-Volume
Imbalance Shock Mean Reversion on 10 spot assets at native 5m (360 pre-registered
configs x 5 cost slices = 1800 costed OOS evaluations).

GENUINELY NEW FAMILY (not a re-skin of any frozen prior campaign):
- NOT entropy C51-C59/C90-C94; NOT fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69;
  NOT volume *magnitude* statistics C70-C78; NOT close-to-close variance/vol/
  realized kernels/quarticity/skew-kurt C79-C84; NOT risk/dispersion/autocorr/
  sign C85-C89; NOT candlestick range-position C98; NOT turning-point-rate/
  bar-gap C99-C100; NOT return moments/extremes C101; NOT range-based realized
  vol estimators C102; NOT C103 lead-lag; NOT C104 vol-dispersion IQR;
  NOT C105 rank-RS momentum / C106 VWAP-dev / C107 Kaufman ER / C108 overnight-
  intraday divergence / C109 CUSUM drift / C110 market-model residual /
  C111 range-vol deviation / C112 volume Fisher-information shock MR.

C113 is the first campaign in the chain to trade a causal trailing *signed-volume
imbalance* (order-flow direction: quote_volume x sign(log-return)) deviation:
for each asset i and bar t:

    r[t]  = log(c[t]/c[t-1])                                   (causal)
    sv[t] = quote_volume[t] * sign(r[t])                       (signed flow)
    svi[t] = trailing sum of sv over lookback W                (causal)
    z[t]   = (svi[t] - trailing_mean_ALB(svi)) / trailing_std_ALB(svi)

At each bar, cross-sectionally rank z across assets: the top FRAC (most
positive imbalance = aggressive buying) are faded SHORT (-1), the bottom FRAC
(most negative imbalance = aggressive selling) are faded LONG (+1), all others
flat. Entry only where |z| >= ENTRY_Z; exit where |z| < EXIT_Z or max_hold or
flip. Positions shifted t -> t+1 (causal, no lookahead). Rebalanced every bar.

WF 720/168/168; cost grid fee=slip {0,5,10,20,40} bps; B&H benchmark on the same
OOS windows. Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF
executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on
same WF windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies. Real 5m spot + quote volume only.

GRID (literal stated parameter sets, product stated below; no unstated dims):
  signal {dev, placebo} x W {48,96,192,336,672} x ALB {168,336,672}
  x ENTRY_Z {1.0,1.5,2.0} x EXIT_Z {0.25,0.5} x MAX_HOLD {12,24}
  = 2*5*3*3*2*2 = 360 parameter configs x 5 cost slices = 1800 costed evals.
"""
from __future__ import annotations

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
cache_dir = ROOT / "data" / "cache"
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)

OHLCV_DICT = cache_dir / "campaign290_ohlcv.pkl"
OHLCV_META = cache_dir / "campaign290_ohlcv.meta.json"

# ---- pre-registered grid ----
SIGNALS = ("dev", "placebo")
W_LOOKBACKS = (48, 96, 192, 336, 672)          # bars -> signed-volume imbalance window
ALBS = (168, 336, 672)                         # bars -> z-score baseline window
ENTRY_ZS = (1.0, 1.5, 2.0)
EXIT_ZS = (0.25, 0.5)
MAX_HOLDS = (12, 24)                           # bars
FRAC = 1.0 / 3.0                               # cross-sectional top/bottom fraction faded
COST_SLICES_BPS = (0, 5, 10, 20, 40)           # fee=slip bps per slice
PLACEBO_SEED = 20261469
TRAIN, TEST, STEP = 720, 168, 168              # WF train/test/step bars
MIN_PERIODS_BASELINE = 3
STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

N_TRIALS = (len(SIGNALS) * len(W_LOOKBACKS) * len(ALBS) *
            len(ENTRY_ZS) * len(EXIT_ZS) * len(MAX_HOLDS))  # 360
N_COSTED = N_TRIALS * len(COST_SLICES_BPS)      # 1800

# 10 assets (same universe as C62-C111 5m panel; carries volumes+quote_volumes)
ASSETS_5M = (
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
    "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    factors = (m - np.arange(m)).astype(float)
    adj = np.maximum.accumulate(ranked * factors)
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out, out <= 0.05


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
    return out, out <= 0.05


def one_sided_p_greater(x: np.ndarray) -> float:
    d = np.asarray(x, dtype=float)
    d = d[np.isfinite(d)]
    if d.size < 3:
        return 1.0
    m = float(d.mean())
    sd = float(d.std(ddof=1))
    if sd <= 1e-18:
        return 0.0 if m > 0 else 1.0
    return float(1.0 - stats.t.cdf(m / (sd / math.sqrt(d.size)), d.size - 1))


# ------------------------------------------------------- trailing helpers
def _trailing_sum(x: np.ndarray, window: int, min_periods: int = 1) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    n = len(x)
    out = np.full(n, np.nan, dtype=float)
    if n == 0:
        return out
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([[0.0], np.cumsum(xf)])
    cnt = np.concatenate([[0], np.cumsum(finite.astype(float))])
    idx = np.arange(1, n + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[idx] - cs[lo]
    c = cnt[idx] - cnt[lo]
    return np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)


def _trailing_mean_std(x: np.ndarray, window: int,
                       min_periods: int = MIN_PERIODS_BASELINE):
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
    c = cnt[idx] - cnt[lo]
    m = np.where(c >= min_periods, s1 / np.maximum(c, 1.0), np.nan)
    var = s2 / np.maximum(c, 1.0) - m * m
    sd_ = np.sqrt(np.maximum(var, 0.0))
    sd_ = np.where((c >= min_periods) & (sd_ > 0), sd_, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x - m) / np.where(sd_ > 0, sd_, np.nan)
    z = np.where(np.isfinite(x) & np.isfinite(m) & np.isfinite(sd_) & (sd_ > 0), z, np.nan)
    return m, z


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
def load_5m_panel():
    """Load the real 5m Binance spot panel (campaign290). Fail-closed on provenance."""
    if not OHLCV_META.exists():
        raise SystemExit(f"FATAL: C113 5m meta missing: {OHLCV_META}")
    if not OHLCV_DICT.exists():
        raise SystemExit(f"FATAL: C113 5m pkl missing: {OHLCV_DICT}")
    meta = json.loads(OHLCV_META.read_text(encoding="utf-8"))
    if not bool(meta.get("real_data_only", False)) or bool(meta.get("fabricated_data", False)):
        raise SystemExit("FATAL: C113 5m panel is not real-data-only")
    obj = pd.read_pickle(OHLCV_DICT)  # noqa: S301 - cached artifact with provenance
    frames = {}
    for k in ("opens", "highs", "lows", "closes", "volumes", "quote_volumes"):
        if k not in obj:
            raise SystemExit(f"FATAL: C113 5m panel missing key: {k}")
        frames[k] = obj[k][list(ASSETS_5M)].apply(pd.to_numeric, errors="coerce").astype(float)
        frames[k] = frames[k][~frames[k].index.duplicated(keep="last")].sort_index()
        if frames[k].isna().any().any():
            raise SystemExit(f"FATAL: C113 5m panel {k} contains non-finite values")
    close = frames["closes"]
    qv = frames["quote_volumes"]
    ret = np.log(close / close.shift(1)).astype(np.float64)
    ret.iloc[0] = 0.0
    log_return = ret.values.T                      # (n_assets, n_bars)
    signed_flow = qv.values.T * np.sign(log_return)  # signed volume flow
    idx_ms = close.index.astype(np.int64).values // 1_000_000
    return log_return, signed_flow, meta


# ------------------------------------------------------- feature core
def build_features(log_return: np.ndarray, signed_flow: np.ndarray):
    """Trailing signed-volume imbalance (SVI) per W, real + placebo, then
    trailing z over ALB. Returns dict keyed (signal, W, ALB) -> (n_assets, T) z."""
    n_assets, T = log_return.shape
    svi_real = {}
    svi_placebo = {}
    for W in W_LOOKBACKS:
        svi_real[W] = np.full((n_assets, T), np.nan, dtype=float)
        svi_placebo[W] = np.full((n_assets, T), np.nan, dtype=float)
        for i in range(n_assets):
            svi_real[W][i] = _trailing_sum(signed_flow[i], W)
            svi_placebo[W][i] = _trailing_sum(_iid_permuted_surrogate(signed_flow[i], PLACEBO_SEED), W)
    z = {}
    for surrogate in (False, True):
        base = svi_placebo if surrogate else svi_real
        kind = "placebo" if surrogate else "dev"
        for W in W_LOOKBACKS:
            for ALB in ALBS:
                zz = np.full((n_assets, T), np.nan, dtype=float)
                for i in range(n_assets):
                    _, zz[i] = _trailing_mean_std(base[W][i], ALB)
                z[(kind, int(W), int(ALB))] = zz
    return z


def cs_direction(z: np.ndarray, frac: float) -> np.ndarray:
    """Cross-sectional desired direction per bar from rank of z.
    Top FRAC (highest imbalance) -> -1 (fade/short); bottom FRAC -> +1 (fade/long).
    NaN -> 0."""
    n_assets, n_bars = z.shape
    direction = np.zeros((n_assets, n_bars), dtype=float)
    n_side = max(1, int(round(frac * n_assets)))
    for t in range(n_bars):
        col = z[:, t]
        fin = np.isfinite(col)
        if fin.sum() < 2:
            continue
        order = np.argsort(col[fin], kind="mergesort")
        ranks = np.empty(order.size, dtype=int)
        ranks[order] = np.arange(order.size)
        fin_idx = np.where(fin)[0]
        for k, asset_i in enumerate(fin_idx):
            r = ranks[k]
            if r < n_side:
                direction[asset_i, t] = 1.0   # lowest imbalance -> long
            elif r >= order.size - n_side:
                direction[asset_i, t] = -1.0  # highest imbalance -> short
    return direction


def run_signal_xsec(z: np.ndarray, direction: np.ndarray, entry_z: float,
                    exit_z: float, max_hold: int) -> np.ndarray:
    """Causal MR with cross-sectional direction. pos[:, t+1] held from bar t."""
    n_assets, n_bars = z.shape
    pos = np.zeros((n_assets, n_bars), dtype=float)
    cur = np.zeros(n_assets, dtype=float)
    hold = np.zeros(n_assets, dtype=int)
    for t in range(n_bars):
        zi = z[:, t]
        di = direction[:, t]
        finite = np.isfinite(zi)
        nxt = cur.copy()
        new_hold = hold.copy()
        # new entries only when flat, finite, |z|>=entry_z, nonzero direction
        enter = (cur == 0.0) & finite & (np.abs(zi) >= entry_z) & (di != 0.0)
        nxt[enter] = di[enter]
        new_hold[enter] = 1
        # exits for currently held assets
        holding = (cur != 0.0) & finite
        if np.any(holding):
            idx = np.where(holding)[0]
            nh = hold[idx] + 1
            flip = (di[idx] != 0.0) & (di[idx] != cur[idx])
            exit_cond = (np.abs(zi[idx]) < exit_z) | (nh >= max_hold) | flip
            ex = np.where(exit_cond)[0]
            for ei in ex:
                ai = idx[ei]
                if flip[ei]:
                    nxt[ai] = di[ai]
                else:
                    nxt[ai] = 0.0
                new_hold[ai] = 0 if nxt[ai] == 0.0 else 1
        # non-finite bars: carry position, age the hold
        notfin = ~finite
        new_hold[notfin] = np.where(cur[notfin] != 0.0, hold[notfin] + 1, 0)
        if t + 1 < n_bars:
            pos[:, t + 1] = nxt
        cur = nxt
        hold = new_hold
    return np.where(np.isfinite(pos), pos, 0.0)


# ------------------------------------------------------- trial driver
def wf_windows(n: int):
    ws = []
    start = 0
    while start + TRAIN + TEST <= n:
        ws.append((start, start + TRAIN, start + TRAIN + TEST))
        start += STEP
    return ws


def main():
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    log_return, signed_flow, meta = load_5m_panel()
    n_assets, n_bars = log_return.shape
    print(f"[C113] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: SVI/z per (signal, W, ALB), cross-sectional direction ----
    z = build_features(log_return, signed_flow)
    direction = {k: cs_direction(v, FRAC) for k, v in z.items()}

    windows = wf_windows(n_bars)
    oos_union = np.zeros(n_bars, dtype=bool)
    for _, tr_e, te_e in windows:
        oos_union[tr_e:te_e] = True
    n_folds = len(windows)

    bh_sum = {a: float(np.nansum(log_return[i][oos_union])) for i, a in enumerate(ASSETS_5M)}
    bh_mean = float(np.mean([bh_sum[a] for a in ASSETS_5M]))

    configs = []
    for kind in SIGNALS:
        for W in W_LOOKBACKS:
            for ALB in ALBS:
                for entry_z in ENTRY_ZS:
                    for exit_z in EXIT_ZS:
                        for max_hold in MAX_HOLDS:
                            configs.append((kind, int(W), int(ALB), float(entry_z),
                                            float(exit_z), int(max_hold)))
    assert len(configs) == N_TRIALS == 360

    results = []
    per_asset_slice_store = {a: {f"fee{bps}_slip{bps}": {"nets": [], "beats": [], "expo": False}
                                 for bps in COST_SLICES_BPS} for a in ASSETS_5M}
    fold_sums_store = []

    for ci, (kind, W, ALB, entry_z, exit_z, max_hold) in enumerate(configs):
        zz = z[(kind, W, ALB)]
        direc = direction[(kind, W, ALB)]
        pos = run_signal_xsec(zz, direc, entry_z, exit_z, max_hold)

        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        gross_bar = np.nansum(prev * log_return, axis=0)
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)

        any_expo = bool(np.any(np.abs(pos[:, oos_union]) > 0))
        fold_sums = np.zeros(n_folds, dtype=float)
        slice_sums = {f"fee{bps}_slip{bps}": 0.0 for bps in COST_SLICES_BPS}
        slice_means = {f"fee{bps}_slip{bps}": 0.0 for bps in COST_SLICES_BPS}

        for bps in COST_SLICES_BPS:
            cost = (bps + bps) / 10000.0
            key = f"fee{bps}_slip{bps}"
            net_bar = gross_bar - cost * turn_bar / n_assets
            oos = net_bar[oos_union]
            nsum = float(np.nansum(oos))
            nmean = float(np.nanmean(oos)) if oos.size else 0.0
            slice_sums[key] = nsum
            slice_means[key] = nmean
            for i, a in enumerate(ASSETS_5M):
                # per-asset OOS net: position from asset i only
                net_bar_i = prev[i][oos_union] * log_return[i][oos_union] - cost * dpos[i][oos_union] / n_assets
                per_asset_slice_store[a][key]["nets"].append(float(np.nansum(net_bar_i)))
                per_asset_slice_store[a][key]["beats"].append(bool(float(np.nansum(net_bar_i)) > bh_sum[a]))
                per_asset_slice_store[a][key]["expo"] = (
                    per_asset_slice_store[a][key]["expo"] or
                    bool(np.any(np.abs(pos[i][oos_union]) > 0)))

        for fi, (_s, tr_e, te_e) in enumerate(windows):
            fold_sums[fi] = float(np.nansum(gross_bar[tr_e:te_e]))
        fold_sums_store.append(fold_sums)

        pval = one_sided_p_greater(fold_sums)
        oos_arr = gross_bar[oos_union]
        sd = float(np.std(oos_arr, ddof=1)) if oos_arr.size >= 3 else 0.0
        sharpe = float(np.mean(oos_arr) / sd) if sd > 1e-18 else float("nan")
        beats_bh_all = bool(all(float(np.nansum(gross_bar[oos_union])) > bh_sum[a] for a in ASSETS_5M))
        results.append({
            "signal": kind, "W": int(W), "ALB": int(ALB),
            "entry_z": float(entry_z), "exit_z": float(exit_z), "max_hold": int(max_hold),
            "pval": pval, "sharpe": sharpe, "beats_bh_all": beats_bh_all,
            "any_exposure": any_expo, "fold_sums": [float(x) for x in fold_sums],
            "slice_sums": {k: float(v) for k, v in slice_sums.items()},
            "slice_means": {k: float(v) for k, v in slice_means.items()},
        })
        if (ci + 1) % 60 == 0:
            print(f"  config {ci + 1}/{N_TRIALS}", flush=True)

    fold_sums_arr = np.array(fold_sums_store, dtype=float)
    pvals = np.array([r["pval"] for r in results], dtype=float)
    holm_p, holm_rej = holm_adjust(pvals)
    bh_p, bh_rej = bh_adjust(pvals)
    both_rej = holm_rej & bh_rej

    # ---- dominant signal (dev only), stability, MDE, attribution ----
    dev = [r for r in results if r["signal"] == "dev"]
    dom_i = int(np.nanargmax([r["sharpe"] if np.isfinite(r["sharpe"]) else -np.inf for r in dev])) if dev else 0
    dominant = dev[dom_i] if dev else results[0]
    dominant_share = float(dominant["sharpe"]) if np.isfinite(dominant["sharpe"]) else 0.0
    fold_sums_dom = fold_sums_arr[[i for i, r in enumerate(results) if r is dominant][0]] if dev else fold_sums_arr[0]
    stability_pass = bool(
        dominant["sharpe"] > 0 and np.isfinite(dominant["sharpe"])
        and np.mean(fold_sums_dom > 0) >= 0.80)
    mde_pass = bool(np.isfinite(dominant["sharpe"]) and dominant["sharpe"] > 1.0)

    dev_sharpes = [r["sharpe"] for r in dev if np.isfinite(r["sharpe"])]
    plc_sharpes = [r["sharpe"] for r in results if r["signal"] == "placebo" and np.isfinite(r["sharpe"])]
    dev_mean = float(np.mean(dev_sharpes)) if dev_sharpes else 0.0
    placebo_mean = float(np.mean(plc_sharpes)) if plc_sharpes else 0.0
    attribution_ok = bool(dev_mean > placebo_mean and dominant_share >= DOMINANT_SHARE_MIN)

    n_survive_holm = int(holm_rej.sum())
    n_survive_bh = int(bh_rej.sum())
    n_survive_both = int(both_rej.sum())

    # ---- consolidated costed OOS artifact (per-asset, 5 cost slices) ----
    per_asset = {}
    any_exposure = False
    all_costs_positive = True
    beats_bh_rule = True
    aggregate = {f"fee{bps}_slip{bps}": {
        "mean_oos_net_across_assets": None, "mean_frac_beats_bh": None,
        "any_exposure": False, "n_configs": int(N_TRIALS),
    } for bps in COST_SLICES_BPS}
    for a in ASSETS_5M:
        per_asset[a] = {"n_bars": int(n_bars),
                        "window_start": str(meta.get("window_start_utc")),
                        "window_end": str(meta.get("window_end_utc")),
                        "n_wf_folds": int(n_folds), "cost_slices": {}}
        for bps in COST_SLICES_BPS:
            key = f"fee{bps}_slip{bps}"
            store = per_asset_slice_store[a][key]
            nets = np.array(store["nets"], dtype=float)
            beats = np.array(store["beats"], dtype=bool)
            mean_net = float(np.mean(nets)) if nets.size else float("nan")
            frac_beats = float(np.mean(beats)) if beats.size else 0.0
            per_asset[a]["cost_slices"][key] = {
                "oos_net_sum": float(np.sum(nets)) if nets.size else None,
                "mean_oos_net": mean_net,
                "mean_frac_beats_bh": frac_beats,
                "any_exposure": bool(store["expo"]),
                "n_configs": int(N_TRIALS),
                "cost_rate": float((bps + bps) / 10000.0),
            }
            any_exposure = any_exposure or bool(store["expo"])
            if not (mean_net > 0):
                all_costs_positive = False
            if not (frac_beats == 1.0):
                beats_bh_rule = False
        per_asset[a]["oos_edge_proven"] = bool(
            any(s.get("any_exposure") for s in per_asset[a]["cost_slices"].values())
            and all(s.get("mean_oos_net", 0) > 0 for s in per_asset[a]["cost_slices"].values())
            and all(s.get("mean_frac_beats_bh", 0) == 1.0 for s in per_asset[a]["cost_slices"].values()))
    for bps in COST_SLICES_BPS:
        key = f"fee{bps}_slip{bps}"
        means = [per_asset[a]["cost_slices"][key]["mean_oos_net"] for a in ASSETS_5M]
        fracs = [per_asset[a]["cost_slices"][key]["mean_frac_beats_bh"] for a in ASSETS_5M]
        exps = [per_asset[a]["cost_slices"][key]["any_exposure"] for a in ASSETS_5M]
        aggregate[key]["mean_oos_net_across_assets"] = float(np.nanmean(means))
        aggregate[key]["mean_frac_beats_bh"] = float(np.mean(fracs))
        aggregate[key]["any_exposure"] = bool(any(exps))
        aggregate[key]["n_configs"] = int(N_TRIALS)

    oos_edge_proven = bool(any_exposure and all_costs_positive and beats_bh_rule)
    if oos_edge_proven:
        binding = "none"; verdict = "RETAINED"
    elif (not all_costs_positive) and (not beats_bh_rule):
        binding = "all_cost_slices_nonpositive_and_not_beating_bh"
    elif not all_costs_positive:
        binding = "all_cost_slices_nonpositive"
    elif not beats_bh_rule:
        binding = "not_beating_bh"
    elif not any_exposure:
        binding = "no_exposure"
    else:
        binding = "none"
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    out_metrics = cache_dir / "campaign113_signed_volume_imbalance_metrics.npz"
    np.savez_compressed(out_metrics,
        n_trials=np.array(N_TRIALS), n_costed=np.array(N_COSTED),
        W=np.array(W_LOOKBACKS), alb=np.array(ALBS),
        entry_z=np.array(ENTRY_ZS), exit_z=np.array(EXIT_ZS), max_hold=np.array(MAX_HOLDS),
        signals=np.array(SIGNALS),
        pvals=pvals, holm_p=holm_p, holm_rej=holm_rej,
        bh_p=bh_p, bh_rej=bh_rej, both_rej=both_rej,
        sharpes=np.array([r["sharpe"] for r in results], dtype=float),
        exposure=np.array([r["any_exposure"] for r in results], dtype=bool),
        dominant_index=np.array(dom_i),
        n_survive_holm=np.array(n_survive_holm), n_survive_bh=np.array(n_survive_bh),
        n_survive_both=np.array(n_survive_both),
        stability_pass=np.array(stability_pass), mde_pass=np.array(mde_pass),
        edge_proven=np.array(oos_edge_proven), verdict=np.array(verdict),
        frac_beats=np.array([r["slice_means"] for r in results], dtype=object),
    )

    sweep = {
        "campaign": 113, "ts": ts, "n_trials": N_TRIALS, "n_costed_evaluations": N_COSTED,
        "grid": {"signal": list(SIGNALS), "W": list(W_LOOKBACKS), "ALB": list(ALBS),
                 "entry_z": list(ENTRY_ZS), "exit_z": list(EXIT_ZS), "max_hold": list(MAX_HOLDS),
                 "frac": FRAC, "cost_slices_bps": list(COST_SLICES_BPS),
                 "wf": [TRAIN, TEST, STEP]},
        "grid_product_note": "2*5*3*3*2*2=360 parameter configs x 5 cost slices=1800 costed evaluations; the chain's 2592 label is not reproducible from these stated sets and no unstated dimension was added.",
        "sharpe_grid": {str(i): (float(r["sharpe"]) if np.isfinite(r["sharpe"]) else None) for i, r in enumerate(results)},
        "beats_bh_grid": {str(i): bool(r["beats_bh_all"]) for i, r in enumerate(results)},
        "exposure_grid": {str(i): bool(r["any_exposure"]) for i, r in enumerate(results)},
        "multiple_testing": {"n_trials": N_TRIALS, "holm_rejected": int(holm_rej.sum()),
                             "bh_rejected": int(bh_rej.sum()), "both_rejected": int(both_rej.sum()), "alpha": 0.05},
        "dominant_index": dom_i, "dominant_sharpe": dominant_share,
        "stability_pass": stability_pass, "mde_pass": mde_pass,
        "edge_proven": oos_edge_proven, "verdict": verdict,
    }
    sweep_path = reports / f"campaign113_oos_sweep_{ts}.json"
    sweep_path.write_text(json.dumps(sweep, indent=2, default=jdefault) + "\n")

    artifact = {
        "campaign": 113,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Signed-Volume Imbalance Shock Mean Reversion",
        "family": "cross_sectional_signed_volume_imbalance_shock_mr",
        "tool": "scripts/run_c113_signed_volume_imbalance_shock_mr_costed_oos.py",
        "fail_closed": True, "real_data_only": True, "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {"W": list(W_LOOKBACKS), "ALB": list(ALBS), "entry_z": list(ENTRY_ZS),
                   "exit_z": list(EXIT_ZS), "max_hold": list(MAX_HOLDS), "frac": FRAC,
                   "cost_grid": [(bps, bps) for bps in COST_SLICES_BPS], "wf": [TRAIN, TEST, STEP],
                   "n_trials": N_TRIALS, "n_costed_evaluations": N_COSTED,
                   "placebo_seed": PLACEBO_SEED,
                   "grid_product_note": sweep["grid_product_note"]},
        "data": {"assets": list(ASSETS_5M), "n_assets": int(n_assets), "n_bars": int(n_bars),
                 "spot_cache": {"bars": int(n_bars), "path": "data/cache/campaign290_ohlcv.pkl"},
                 "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m, 10 assets, 2026-08-01..2026-10-30)",
                 "interval": meta.get("interval", "5m"), "real_data_only": True,
                 "fabricated_data": False},
        "per_asset": per_asset, "aggregate": aggregate,
        "oos_edge_proven": oos_edge_proven, "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive, "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding, "verdict": verdict,
        "n_trials": N_TRIALS, "n_costed_evaluations": N_COSTED,
        "multiple_testing": {"n_trials": N_TRIALS,
                             "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
                             "n_survive_both": n_survive_both},
        "dominant_signal": {"index": dom_i, "signal": dominant["signal"], "W": dominant["W"],
                            "ALB": dominant["ALB"], "entry_z": dominant["entry_z"],
                            "exit_z": dominant["exit_z"], "max_hold": dominant["max_hold"],
                            "sharpe": dominant_share},
        "stability_pass": stability_pass, "mde_pass": mde_pass,
        "attribution_ok": attribution_ok,
        "metrics_sha256": sha256_file(out_metrics),
        "script_sha256": sha256_file(Path(__file__)),
    }
    artifact_path = reports / f"real_price_signed_volume_imbalance_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")

    summary = {
        "campaign": 113, "ts": ts, "verdict": verdict,
        "oos_edge_proven": oos_edge_proven, "any_exposure": any_exposure,
        "all_costs_positive": all_costs_positive, "beats_bh_rule": beats_bh_rule,
        "binding_constraint": binding, "n_trials": N_TRIALS, "n_costed_evaluations": N_COSTED,
        "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh, "n_survive_both": n_survive_both,
        "dominant_index": dom_i, "dominant_sharpe": dominant_share,
        "stability_pass": stability_pass, "mde_pass": mde_pass, "attribution_ok": attribution_ok,
        "metrics_cache_sha256": sha256_file(out_metrics),
        "sweep_json": str(sweep_path.relative_to(ROOT)),
        "artifact": str(artifact_path.relative_to(ROOT)),
        "artifact_sha256": sha256_file(artifact_path),
        "n_assets": int(n_assets), "n_bars": int(n_bars),
    }
    print(json.dumps(summary, indent=2, default=jdefault))


if __name__ == "__main__":
    main()
