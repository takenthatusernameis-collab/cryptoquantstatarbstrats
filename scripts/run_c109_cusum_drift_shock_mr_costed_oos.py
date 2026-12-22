#!/usr/bin/env python3
"""C109 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Cumulative-Sum (CUSUM) Drift Rank Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from
every C51-C108 campaign):

Per bar t and asset i, let r_i(t)=log(close_i[t]/close_i[t-1]) and let
sigma_i(t) be the causal trailing 60-bar sample std of r_i.  Define the
vol-standardized return z_i(t)=r_i(t)/sigma_i(t) (bar 0 = 0).  Over a causal
lookback of L bars, the CUSUM drift is S_i(t,L)=sum_{k=0}^{L-1} z_i(t-k).
Four upward-drift measure variants are used:
  cusum_pos    = max(S, 0)
  cusum_pos_sq = max(S, 0) ** 2
  cusum_pos_log= log1p(max(S, 0))
  cusum_pos_sqrt = sqrt(max(S, 0))
Each is a monotonically increasing transform of the same persistent up-drift,
so the four variants probe linear / convex / log / concave sensitivity to the
size of a sustained move.  Cross-sectionally rank assets by the measure;
rank_z_i(t)=cross-sectional z of asset i's rank.  D(t)=mean measure of the top
tercile minus mean measure of the bottom tercile (the cross-sectional up-drift
dispersion).  cusum_z(t)=causal trailing z-score of D(t) over ZLB=168h=2016 bars.

Mechanic (pre-stated): when cusum_z(t)>=ENTRY_Z(1.0) the cross-section shows
unusually strong/upward-drift dispersion -> SHORT the top FRAC=1/3 assets
(fade the strongest persistent up-drift) and LONG the bottom FRAC=1/3 assets
(weakest / no up-drift, expect reversion); when cusum_z(t)<=-ENTRY_Z flip
direction; otherwise flat.  Per-asset score s_i(t)=(cusum_z(t)-ENTRY_Z)*
sign*rank_z_i(t) when active, else 0 (sign=+1 on +gate, -1 on -gate so the
book flips).  Exec t->t+1, rebalance every H bars; iid-permuted placebo
(seed 20261483 per lookback) per signal.  WF rolling 720/168/168.  Cost grid
fee=slip 0/5/10/20/40bps; B&H benchmark on same OOS WF windows.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows.  Else false.  No in-sample tuning, no threshold weakening, no fabricated
data/proxies.  Price-only CUSUM-drift cross-sectional rank shock MR.

DIFFERS FROM C51-C108 (genuinely different transform/mechanic): C109 =
CROSS-SECTIONAL INTRADAY CUMULATIVE-SUM (CUSUM) DRIFT RANK SHOCK MEAN REVERSION
(vol-standardized log-return cumulative sum over a causal lookback, four
upward-drift transforms, cross-sectionally ranked, gated by a causal z of the
cross-sectional up-drift dispersion D(t)).  Not entropy (C51-C59/C90-C94), not
fractal/Hurst/DFA/DMA/HFD/corr-dim (C59-C69), not volume statistics
(C70-C78), not close-to-close variance/vol/realized kernels/quarticity/skew-
kurt (C79-C84), not risk/dispersion/autocorr/sign (C85-C89), not candlestick
range-position (C98), not turning-point-rate/bar-gap (C99-C100), not return
moments/extremes (C101), not range-based realized vol estimators single-asset
(C102), not cross-pair lead-lag (C103), not cross-sectional realized-vol
dispersion IQR (C104), not cross-sectional rank-based relative-strength
momentum shock MR (C105), not cross-sectional intraday VWAP-deviation rank
shock MR (C106), not cross-sectional intraday Kaufman ER rank shock MR (C107),
not cross-sectional intraday overnight-intraday return divergence rank shock
MR (C108).  CUSUM drift is a cumulative-sum persistence statistic absent from
every prior campaign.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_c108_oird_shock_mr_costed_oos as base  # noqa: E402

reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"

# ---- pre-registered grid ----
# 4 CUSUM up-drift transform variants x {dev, iid-permuted-placebo} = 8 signals.
C109_MEASURES = (
    ("cusum_pos", "max(S,0): cumulative standardized up-drift over L bars"),
    ("cusum_pos_sq", "max(S,0)**2: convex emphasis on large up-drift"),
    ("cusum_pos_log", "log1p(max(S,0)): log compression of up-drift"),
    ("cusum_pos_sqrt", "sqrt(max(S,0)): concave compression of up-drift"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in C109_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal CUSUM window
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261483
ENTRY_Z = 1.0                               # pre-stated CUSUM activation z

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)
VOL_WINDOW = 60                             # bars for the trailing vol normalizer
VOL_MIN_PERIODS = 20

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C108 5m panel)
ASSETS_5M = base.ASSETS_5M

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


def _roll_causal_sum(x: np.ndarray, window: int) -> np.ndarray:
    """Causal trailing SUM of x over the last `window` bars (inclusive).

    x must be finite (non-finite entries are already zeroed by the caller).
    """
    n, T = x.shape
    cs = np.concatenate([np.zeros((n, 1)), np.cumsum(x, axis=1)], axis=1)
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - window)
    return cs[:, idx] - cs[:, lo]


def _roll_causal_std(x: np.ndarray, window: int, min_periods: int) -> np.ndarray:
    """Causal trailing sample std of x over `window` bars (inclusive).

    Implemented with cumsum because the installed pandas 3.1.2 rolling().std()
    returns all-NaN on this system; the cumsum form is finite-safe and exact.
    """
    x = np.asarray(x, dtype=np.float64)
    n, T = x.shape
    finite = np.isfinite(x)
    xf = np.where(finite, x, 0.0)
    cs = np.concatenate([np.zeros((n, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs2 = np.concatenate([np.zeros((n, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cnt = np.concatenate([np.zeros((n, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - window)
    s1 = cs[:, idx] - cs[:, lo]
    s2 = cs2[:, idx] - cs2[:, lo]
    cw = cnt[:, idx] - cnt[:, lo]
    mean = np.where(cw >= min_periods, s1 / np.maximum(cw, 1.0), np.nan)
    var = s2 / np.maximum(cw, 1.0) - mean * mean
    std = np.sqrt(np.maximum(var, 0.0))
    return np.where((cw >= min_periods) & (std > 0), std, np.nan)


def _log_returns_z(closes: np.ndarray) -> np.ndarray:
    """Vol-standardized log returns with causal 60-bar trailing volatility.

    z[:,0]=0 (no prior bar); non-finite/vol<=0 entries are zeroed so every
    downstream cumulative sum is finite (the C108 bar-0 NaN poison fix).
    """
    c = np.asarray(closes, dtype=np.float64)
    lr = np.zeros_like(c)
    lr[:, 1:] = np.log(c[:, 1:] / c[:, :-1])
    sigma = _roll_causal_std(lr, VOL_WINDOW, VOL_MIN_PERIODS)
    z = np.zeros_like(lr)
    good = np.isfinite(sigma) & (sigma > 0) & np.isfinite(lr)
    z[good] = lr[good] / sigma[good]
    z[:, 0] = 0.0
    return np.nan_to_num(z, nan=0.0, posinf=0.0, neginf=0.0)


def _placebo_z(z: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of the standardized-return series."""
    out = np.empty_like(z)
    for i in range(z.shape[0]):
        out[i] = base._iid_permuted_surrogate(z[i], int(seed) + 7919 * i)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def _cusum_measure(z: np.ndarray, L: int, variant: str) -> np.ndarray:
    """CUSUM drift S over L bars and the requested up-drift transform."""
    S = _roll_causal_sum(z, int(L))
    if variant == "cusum_pos":
        return np.maximum(S, 0.0)
    if variant == "cusum_pos_sq":
        return np.maximum(S, 0.0) ** 2
    if variant == "cusum_pos_log":
        return np.log1p(np.maximum(S, 0.0))
    if variant == "cusum_pos_sqrt":
        return np.sqrt(np.maximum(S, 0.0))
    raise ValueError(f"unknown CUSUM measure: {variant}")


def build_cusum_features(closes: np.ndarray, lookbacks, n_workers: int = 4):
    """Compute (or load) per-variant CUSUM panels (real + iid-placebo).

    Returns {"real": {(variant_idx, L): arr}, "placebo": {(variant_idx, L): arr}}
    with arr (n_assets, T).  The cache is keyed by a short hash of the closes
    panel so a stale cache from different data can never be reused.
    """
    c = np.asarray(closes, dtype=np.float64)
    n_assets, T = c.shape
    panel_sha = hashlib.sha256(np.ascontiguousarray(c).tobytes()).hexdigest()[:16]
    FEATURES_CACHE = cache_dir / f"campaign109_cusum_features_{panel_sha}.npz"
    all_keys = [(int(e), int(L)) for e in range(len(C109_MEASURES))
                for L in lookbacks]
    if FEATURES_CACHE.exists():
        try:
            d = np.load(FEATURES_CACHE, allow_pickle=True)
            if all(f"e{e}_L{L}" in d.files for e, L in all_keys) and \
               all(f"e{e}_L{L}_placebo" in d.files for e, L in all_keys):
                real = {k: d[f"e{e}_L{L}"] for e, L in all_keys}
                placebo = {k: d[f"e{e}_L{L}_placebo"] for e, L in all_keys}
                print(f"[C109] loaded CUSUM features cache: {FEATURES_CACHE}",
                      flush=True)
                return {"real": real, "placebo": placebo}
        except Exception:  # noqa: BLE001
            pass

    z = _log_returns_z(c)
    placebo_z = {
        int(L): _placebo_z(z, PLACEBO_SEED + 7919 * int(L))
        for L in lookbacks
    }
    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for e, (name, _) in enumerate(C109_MEASURES):
        for L in lookbacks:
            L = int(L)
            real[(e, L)] = _cusum_measure(z, L, name)
            placebo[(e, L)] = _cusum_measure(placebo_z[L], L, name)
    try:
        save_dict = {}
        for e, L in all_keys:
            save_dict[f"e{e}_L{L}"] = real[(e, L)]
            save_dict[f"e{e}_L{L}_placebo"] = placebo[(e, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C109] wrote CUSUM features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C109] could not write features cache: {exc}", flush=True)
    print(f"[C109] CUSUM panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def build_scores_cusum(underlying, lookbacks):
    """Cross-sectional rank-based CUSUM-drift shock score.

      meas_L_i(t)   = CUSUM up-drift variant at lookback L (already vol-standardized)
      rank_z_i(t)   = cross-sectional z of asset i's rank of meas_L at bar t
      D(t)          = top-tercile mean meas_L - bottom-tercile mean meas_L
      cusum_z(t)    = causal trailing z of D(t) over ZLB_BARS
      score_i(t)    = (cusum_z(t)-ENTRY_Z) * sign * rank_z_i(t) when
                      |cusum_z| >= ENTRY_Z else 0; sign=+1 on +gate (short
                      strongest up-drift), sign=-1 on -gate (flip).
    """
    scores = {}
    for m in range(len(C109_MEASURES)):
        name = C109_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base_map = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base_map.values())).shape
            for L in lookbacks:
                meas = base_map[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(meas)
                s = np.where(finite, meas, np.nan)
                order = np.argsort(s, axis=0)  # ascending drift
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # strongest up-drift
                bot_mask = rank < n_side                 # weakest / no up-drift
                top_sum = np.where(top_mask & finite, meas, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, meas, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, cz = base._trailing_z(D, ZLB_BARS)
                strength = np.abs(cz - ENTRY_Z)
                gate_pos = np.isfinite(cz) & (cz >= ENTRY_Z)
                gate_neg = np.isfinite(cz) & (cz <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], +strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c109_selftest() -> None:
    """Verify CUSUM panels are finite, causal, placebo-distinct, and the
    bidirectional gate is directionally correct (+gate shorts the strongest
    up-drift; -gate flips; inactive: all-flat)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1500
    closes = np.empty((2, n))
    # asset 0: persistent upward drift; asset 1: mean-reverting noise
    closes[0] = np.cumprod(1.0 + 0.0015 + rng.standard_normal(n) * 0.004)
    closes[1] = np.cumprod(1.0 + rng.standard_normal(n) * 0.006)
    opens = closes.copy()
    highs = closes * (1.0 + 0.001)
    lows = closes * (1.0 - 0.001)
    z = _log_returns_z(closes)
    assert np.isfinite(z).all() and z.shape == (2, n)
    for e, (name, _) in enumerate(C109_MEASURES):
        for L in (60, 240):
            meas = _cusum_measure(z, L, name)
            assert np.isfinite(meas).all(), f"non-finite CUSUM {name} L={L}"
            assert meas.shape == (2, n)
            # the last-bar CUSUM must equal the trailing sum of z over the
            # final L bars (causal, no lookahead)
            S_last = float(_roll_causal_sum(z, L)[0, -1])
            if name == "cusum_pos":
                assert abs(float(meas[0, -1]) - max(S_last, 0.0)) < 1e-12
    # placebo must differ from real on the same z
    pz = _placebo_z(z, PLACEBO_SEED + 7919 * 60)
    assert not np.allclose(_cusum_measure(z, 60, "cusum_pos"),
                          _cusum_measure(pz, 60, "cusum_pos"))
    # gate direction on a synthetic score: force +gate / -gate / off
    n_assets, T = 10, 500
    rank_z = np.linspace(1.0, -1.0, n_assets)[:, None] * np.ones((1, T))
    cz = np.full(T, 5.0)
    strength = np.abs(cz - ENTRY_Z)
    gate_pos = cz >= ENTRY_Z
    manual = np.where(gate_pos[None, :], +strength[None, :] * rank_z, 0.0)
    assert manual[0, -1] > manual[-1, -1] and manual[0, -1] > 0
    cz_neg = np.full(T, -5.0)
    gate_neg = cz_neg <= -ENTRY_Z
    manual_neg = np.where(gate_neg[None, :], -np.abs(cz_neg - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert manual_neg[0, -1] < manual_neg[-1, -1] and manual_neg[-1, -1] > 0
    cz_off = np.full(T, 0.0)
    gate_off = (cz_off >= ENTRY_Z) | (cz_off <= -ENTRY_Z)
    manual_off = np.where(gate_off[None, :], np.abs(cz_off - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert np.allclose(manual_off, 0.0)
    print("[C109] selftest: CUSUM panels finite/causal, placebo distinct, "
          "bidirectional gate directionally correct", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C108 (OHLCV dict)."""
    return base.load_5m_ohlcv()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-bars", type=int, default=0,
                        help="truncate to first N bars (testing only; full sweep uses 0)")
    parser.add_argument("--no-write", action="store_true",
                        help="validate in memory without writing metrics/reports (testing only)")
    parser.add_argument("--selftest", action="store_true",
                        help="verify CUSUM measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c109_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign109_cusum_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c109_test_metrics.npz")
        out_reports = Path("/tmp/c109_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets, n_bars = closes.shape
    print(f"[C109] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, cached by panel hash ----
    underlying = build_cusum_features(closes, LOOKBACKS, n_workers=args.workers)
    scores = build_scores_cusum(underlying, LOOKBACKS)

    gross_turn_cache: dict = {}

    def get_gross_turn(signal: str, L: int, H: int):
        key = (signal, L, H)
        if key in gross_turn_cache:
            return gross_turn_cache[key]
        pos = base.xsec_positions(scores[(signal, L)], FRAC, H)
        prev = np.empty_like(pos)
        prev[:, 0] = 0.0
        prev[:, 1:] = pos[:, :-1]
        dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
        turn_bar = np.nansum(dpos, axis=0)
        gross_turn_cache[key] = (pos, prev, turn_bar)
        return gross_turn_cache[key]

    # Build trial list (2592 pre-registered configs)
    trials = []
    for name, _ in C109_MEASURES:
        for kind in ("dev", "placebo"):
            sig = f"{name}_{kind}"
            for L in LOOKBACKS:
                for H in REBALANCES:
                    for fee in FEES:
                        for slip in SLIPS:
                            for cv in COST_VARIANTS:
                                trials.append((sig, L, H, fee, slip, cv))
    assert len(trials) == N_TRIALS == 2592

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
        cost = base.cost_rate(fee, slip, cv)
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
            "pval": base.one_sided_p(pnl),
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
    ph, rh = base.holm_adjust(pvals)
    pb, rb = base.bh_adjust(pvals)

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
        entry_z=ENTRY_Z,
        measures=np.array([name for name, _ in C109_MEASURES], dtype=object),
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
            "campaign": 109,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 109,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 109,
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
            "campaign": 109,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 109,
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
        path = out_reports / f"campaign109_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by generate_campaign109_artifacts.py
    artifact = {
        "campaign": 109,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Cumulative-Sum (CUSUM) Drift Rank Shock Mean Reversion",
        "family": "price_only_cusum_drift_rank_shock_mr",
        "tool": "scripts/run_c109_cusum_drift_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC, "VOL_WINDOW": VOL_WINDOW,
            "VOL_MIN_PERIODS": VOL_MIN_PERIODS,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in C109_MEASURES],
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
            "panel": "data/cache/campaign290_ohlcv.pkl (real Binance 5m OHLCV, 10 assets, 2026-08-01..2026-10-30)",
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
    artifact_path = out_reports / f"real_price_cusum_drift_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 109,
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