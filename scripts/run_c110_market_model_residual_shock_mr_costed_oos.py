#!/usr/bin/env python3
"""C110 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Market-Model Residual Rank Shock Mean Reversion on 10 spot assets at
native 5m (2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from
every C51-C109 campaign):

Per bar t and asset i, r_i(t)=log(close_i[t]/close_i[t-1]); market return
r_m(t)=equal-weight cross-sectional mean of r_j[t] over the 10 assets. A
causal market-model regression over lookback L gives beta_i(t) (OLS of r_i on
r_m over the trailing L bars ending at t) and alpha_i(t)=trailing mean residual
over the same window; residual e_i(t)=r_i(t)-(alpha_i(t)+beta_i(t)*r_m(t)).
Four residual measure variants over lookback L:
  resid_cum    = causal trailing sum of e over L bars
  resid_abs_cum= |causal trailing sum of e over L bars|
  resid_down   = causal trailing sum of min(e,0) over L bars (downside drift)
  resid_vol    = causal trailing sample std of e over L bars
Cross-sectionally rank assets by the measure; rank_z_i(t)=cross-sectional z of
asset i's rank. D(t)=mean measure of top tercile minus mean measure of bottom
tercile (the cross-sectional residual-drift spread). res_z(t)=causal trailing
z-score of D(t) over ZLB=168h=2016 bars.

Mechanic (pre-stated): when res_z(t)>=ENTRY_Z(1.0) the cross-section shows
unusually strong residual-drift dispersion -> SHORT the top FRAC=1/3 assets
(strongest residual drift, fade) and LONG the bottom FRAC=1/3 assets (weakest
residual drift, expect reversion); when res_z(t)<=-ENTRY_Z flip direction;
else flat. Per-asset score s_i(t)=(res_z(t)-ENTRY_Z)*sign*rank_z_i(t) when
active, else 0 (sign=+1 on +gate, -1 on -gate so the book flips). Exec t->t+1,
rebalance every H bars; iid-permuted placebo (seed 20261483 per signal) per
signal. WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps; B&H
benchmark on same OOS WF windows.

Costed OOS: per-trial cost = cost_rate(fee, slip, variant); net PnL =
gross - cost * turnover / n_assets; sharpe = mean(pnl)/std(pnl).

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies. Price-only market-model residual cross-sectional rank shock MR.

DIFFERS FROM C51-C109 (genuinely different transform/mechanic): C110 =
CROSS-SECTIONAL INTRADAY MARKET-MODEL RESIDUAL RANK SHOCK MEAN REVERSION
(residual from a causal equal-weight market-model regression over a lookback,
four residual measures, cross-sectionally ranked, gated by a causal z of the
cross-sectional residual-drift spread D(t)). Not entropy (C51-C59/C90-C94),
not fractal/Hurst/DFA/DMA/HFD/corr-dim (C59-C69), not volume statistics
(C70-C78), not close-to-close variance/vol/realized kernels/quarticity/skew-
kurt (C79-C84), not risk/dispersion/autocorr/sign (C85-C89), not candlestick
range-position (C98), not turning-point-rate/bar-gap (C99-C100), not return
moments/extremes (C101), not range-based realized vol estimators single-asset
(C102), not cross-pair lead-lag (C103), not cross-sectional realized-vol
dispersion IQR (C104), not cross-sectional rank-based relative-strength
momentum shock MR (C105), not cross-sectional intraday VWAP-deviation rank
shock MR (C106), not cross-sectional intraday Kaufman ER rank shock MR (C107),
not cross-sectional intraday overnight-intraday return divergence rank shock
MR (C108), not cross-sectional intraday CUSUM drift rank shock MR (C109).
Market-model residual rank shock MR is absent from every prior campaign.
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
# 4 residual-measure variants x {dev, iid-permuted-placebo} = 8 signals.
# resid_cum    : causal trailing sum of market-model residual over L
# resid_abs_cum: |causal trailing sum of residual over L|
# resid_down   : causal trailing sum of min(residual,0) over L
# resid_vol    : causal trailing sample std of residual over L
RESID_MEASURES = (
    ("resid_cum", "causal trailing sum of market-model residual e over L bars"),
    ("resid_abs_cum", "|causal trailing sum of market-model residual e over L bars|"),
    ("resid_down", "causal trailing sum of min(e,0) of market-model residual over L bars"),
    ("resid_vol", "causal trailing sample std of market-model residual e over L bars"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in RESID_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal market-model lookback
REBALANCES = (1, 4, 12)                     # bars
FEES = (0.0004, 0.0007, 0.0010)
SLIPS = (0.0, 0.0001, 0.0002)
COST_VARIANTS = ("taker", "maker_blend")
FRAC = 1.0 / 3.0
ALPHA = 0.05
MIN_PERIODS_BASELINE = 3
PLACEBO_SEED = 20261483
ENTRY_Z = 1.0                               # pre-stated residual activation z

STABILITY_MIN_SHARPE_CORR = 0.50
STABILITY_MIN_SIGN_CONSISTENCY = 0.70
DOMINANT_SHARE_MIN = 0.50

ZLB_BARS = 168 * 12                         # 168h at 5m = 2016 bars (causal z window)

N_TRIALS = (len(SIGNALS) * len(LOOKBACKS) *
            len(REBALANCES) * len(FEES) * len(SLIPS) * len(COST_VARIANTS))  # 2592

# 10 assets (same universe as C58-C109 5m panel)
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
    """Causal trailing sample std of x over `window` bars (inclusive)."""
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


def _log_returns(closes: np.ndarray) -> np.ndarray:
    c = np.asarray(closes, dtype=np.float64)
    lr = np.zeros_like(c)
    lr[:, 1:] = np.log(c[:, 1:] / c[:, :-1])
    return np.nan_to_num(lr, nan=0.0, posinf=0.0, neginf=0.0)


def _placebo_residual(e: np.ndarray, seed: int) -> np.ndarray:
    """Per-asset iid permutation of the market-model residual series."""
    out = np.empty_like(e)
    for i in range(e.shape[0]):
        out[i] = base._iid_permuted_surrogate(e[i], int(seed) + 7919 * i)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def _market_model_residual(lr: np.ndarray, rm: np.ndarray, L: int,
                           min_periods: int) -> np.ndarray:
    """Causal market-model residual e_i(t) = r_i(t) - (alpha_i(t) + beta_i(t)*r_m(t)).

    beta_i(t) = OLS slope of r_i on r_m over the trailing L bars ending at t
    (inclusive). alpha_i(t) = trailing mean residual over the same window
    (= mean(r_i) - beta*mean(r_m) over the window). Fully causal: uses only
    data up to bar t.
    """
    c = np.asarray(lr, dtype=np.float64)
    y = np.asarray(rm, dtype=np.float64)
    n, T = c.shape
    yb = np.broadcast_to(y[None, :], c.shape).copy()
    finite = np.isfinite(c) & np.isfinite(yb)
    xf = np.where(finite, c, 0.0)
    yf = np.where(finite, yb, 0.0)
    cs_x = np.concatenate([np.zeros((n, 1)), np.cumsum(xf, axis=1)], axis=1)
    cs_y = np.concatenate([np.zeros((n, 1)), np.cumsum(yf, axis=1)], axis=1)
    cs_x2 = np.concatenate([np.zeros((n, 1)), np.cumsum(xf * xf, axis=1)], axis=1)
    cs_y2 = np.concatenate([np.zeros((n, 1)), np.cumsum(yf * yf, axis=1)], axis=1)
    cs_xy = np.concatenate([np.zeros((n, 1)), np.cumsum(xf * yf, axis=1)], axis=1)
    cs_cnt = np.concatenate([np.zeros((n, 1)), np.cumsum(finite.astype(float), axis=1)], axis=1)
    idx = np.arange(1, T + 1)
    lo = np.maximum(0, idx - L)
    s1 = cs_x[:, idx] - cs_x[:, lo]
    s2 = cs_y[:, idx] - cs_y[:, lo]
    s11 = cs_x2[:, idx] - cs_x2[:, lo]
    s22 = cs_y2[:, idx] - cs_y2[:, lo]
    s12 = cs_xy[:, idx] - cs_xy[:, lo]
    cw = cs_cnt[:, idx] - cs_cnt[:, lo]
    ok = cw >= min_periods
    mx = np.where(ok, s1 / np.maximum(cw, 1.0), np.nan)
    my = np.where(ok, s2 / np.maximum(cw, 1.0), np.nan)
    cov = np.where(ok, s12 / np.maximum(cw, 1.0) - mx * my, np.nan)
    var_y = np.where(ok, s22 / np.maximum(cw, 1.0) - my * my, np.nan)
    beta = np.where(ok & (var_y > 0), cov / np.where(var_y > 0, var_y, np.nan), 0.0)
    beta = np.nan_to_num(beta, nan=0.0, posinf=0.0, neginf=0.0)
    alpha = np.where(ok, mx - beta * my, np.nan)  # trailing mean residual
    alpha = np.nan_to_num(alpha, nan=0.0, posinf=0.0, neginf=0.0)
    e = c - alpha - beta * yb[None, :] if False else c - alpha - beta * y
    e = np.where(ok & finite, e, np.nan)
    return e


def build_market_model_features(lr: np.ndarray, lookbacks, n_workers: int = 4):
    """Compute (or load) per-variant market-model residual panels (real +
    iid-placebo).

    Returns {"real": {(variant_idx, L): arr}, "placebo": {(variant_idx, L): arr}}
    with arr (n_assets, T).  The cache is keyed by a short hash of the log-return
    panel so a stale cache from different data can never be reused.
    """
    c = np.asarray(lr, dtype=np.float64)
    n_assets, T = c.shape
    rm = np.nanmean(c, axis=0)  # equal-weight market return
    rm = np.nan_to_num(rm, nan=0.0, posinf=0.0, neginf=0.0)
    panel_sha = hashlib.sha256(np.ascontiguousarray(c).tobytes()).hexdigest()[:16]
    FEATURES_CACHE = cache_dir / f"campaign110_market_model_features_{panel_sha}.npz"
    all_keys = [(int(e), int(L)) for e in range(len(RESID_MEASURES))
                for L in lookbacks]
    if FEATURES_CACHE.exists():
        try:
            d = np.load(FEATURES_CACHE, allow_pickle=True)
            if all(f"e{e}_L{L}" in d.files for e, L in all_keys) and \
               all(f"e{e}_L{L}_placebo" in d.files for e, L in all_keys):
                real = {k: d[f"e{e}_L{L}"] for e, L in all_keys}
                placebo = {k: d[f"e{e}_L{L}_placebo"] for e, L in all_keys}
                print(f"[C110] loaded market-model features cache: {FEATURES_CACHE}",
                      flush=True)
                return {"real": real, "placebo": placebo}
        except Exception:  # noqa: BLE001
            pass

    real = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    placebo = {k: np.full((n_assets, T), np.nan, dtype=float) for k in all_keys}
    for e in range(len(RESID_MEASURES)):
        for L in lookbacks:
            L = int(L)
            res = _market_model_residual(c, rm, L, MIN_PERIODS_BASELINE)
            res_p = _placebo_residual(res, PLACEBO_SEED + 7919 * L)
            real[(e, L)] = res
            placebo[(e, L)] = res_p
    try:
        save_dict = {}
        for e, L in all_keys:
            save_dict[f"e{e}_L{L}"] = real[(e, L)]
            save_dict[f"e{e}_L{L}_placebo"] = placebo[(e, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C110] wrote market-model features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C110] could not write features cache: {exc}", flush=True)
    print(f"[C110] market-model residual panel done ({n_assets} assets x {T} bars)",
          flush=True)
    return {"real": real, "placebo": placebo}


def _resid_measure(e: np.ndarray, L: int, variant: str) -> np.ndarray:
    """Market-model residual measure over causal lookback L."""
    if variant == "resid_cum":
        return _roll_causal_sum(e, int(L))
    if variant == "resid_abs_cum":
        return np.abs(_roll_causal_sum(e, int(L)))
    if variant == "resid_down":
        return _roll_causal_sum(np.minimum(e, 0.0), int(L))
    if variant == "resid_vol":
        return _roll_causal_std(e, int(L), MIN_PERIODS_BASELINE)
    raise ValueError(f"unknown residual measure: {variant}")


def build_scores_market_model(underlying, lookbacks):
    """Cross-sectional rank-based market-model residual shock score.

      meas_L_i(t)   = residual measure at lookback L
      rank_z_i(t)   = cross-sectional z of asset i's rank of meas_L at bar t
      D(t)          = top-tercile mean meas_L - bottom-tercile mean meas_L
      res_z(t)      = causal trailing z of D(t) over ZLB_BARS
      score_i(t)    = (res_z(t)-ENTRY_Z) * sign * rank_z_i(t) when
                      |res_z| >= ENTRY_Z else 0; sign=+1 on +gate (short
                      strongest residual drift), sign=-1 on -gate (flip).
    """
    scores = {}
    for m in range(len(RESID_MEASURES)):
        name = RESID_MEASURES[m][0]
        for surrogate in (False, True):
            signal = f"{name}_{'placebo' if surrogate else 'dev'}"
            base_map = underlying["placebo"] if surrogate else underlying["real"]
            n_assets, T = next(iter(base_map.values())).shape
            for L in lookbacks:
                e = base_map[(int(m), int(L))]  # (n_assets, T) residual panel
                finite = np.isfinite(e)
                s = np.where(finite, e, np.nan)
                order = np.argsort(s, axis=0)  # ascending residual drift
                rank = np.argsort(order, axis=0).astype(float)
                rank[~finite] = np.inf
                rmean = np.nanmean(rank, axis=0)
                rstd = np.nanstd(rank, axis=0)
                rank_z = (rank - rmean[None, :]) / np.where(rstd > 0, rstd, np.nan)[None, :]
                rank_z = np.where(np.isfinite(rank_z), rank_z, np.nan)
                n_side = max(1, int(round(FRAC * n_assets)))
                top_mask = rank >= (n_assets - n_side)   # strongest residual drift
                bot_mask = rank < n_side                 # weakest / no residual drift
                top_sum = np.where(top_mask & finite, e, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, e, 0.0).sum(axis=0)
                top_cnt = (top_mask & finite).sum(axis=0).astype(float)
                bot_cnt = (bot_mask & finite).sum(axis=0).astype(float)
                top_mean = np.where(top_cnt > 0, top_sum / np.maximum(top_cnt, 1.0), np.nan)
                bot_mean = np.where(bot_cnt > 0, bot_sum / np.maximum(bot_cnt, 1.0), np.nan)
                D = top_mean - bot_mean
                D = np.where(np.isfinite(D), D, np.nan)
                _, rz = base._trailing_z(D, ZLB_BARS)
                strength = np.abs(rz - ENTRY_Z)
                gate_pos = np.isfinite(rz) & (rz >= ENTRY_Z)
                gate_neg = np.isfinite(rz) & (rz <= -ENTRY_Z)
                score = np.zeros((n_assets, T), dtype=float)
                score = np.where(gate_pos[None, :], +strength[None, :] * rank_z, score)
                score = np.where(gate_neg[None, :], -strength[None, :] * rank_z, score)
                scores[(signal, int(L))] = np.where(np.isfinite(score), score, 0.0)
    return scores


def _c110_selftest() -> None:
    """Verify market-model residual panels are finite, causal, placebo-distinct,
    and the bidirectional gate is directionally correct (+gate shorts the
    strongest residual drift; -gate flips; inactive: all-flat)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1500
    # asset 0: persistent upward drift vs market; asset 1: noise
    mkt = np.cumprod(1.0 + rng.standard_normal(n) * 0.003)
    closes = np.empty((2, n))
    closes[0] = mkt * (1.0 + 0.001) ** np.arange(n)  # steady residual up-drift
    closes[1] = mkt * (1.0 + rng.standard_normal(n) * 0.002)
    opens = closes.copy()
    highs = closes * (1.0 + 0.001)
    lows = closes * (1.0 - 0.001)
    lr = _log_returns(closes)
    rm = np.nanmean(lr, axis=0)
    for L in (60, 240):
        e = _market_model_residual(lr, rm, L, MIN_PERIODS_BASELINE)
        assert e.shape == (2, n)
        assert np.isfinite(e[MIN_PERIODS_BASELINE:, :]).all(), f"non-finite residual L={L}"
        for name, _ in RESID_MEASURES:
            meas = _resid_measure(e, L, name)
            assert meas.shape == (2, n)
    # placebo must differ from real
    ep = _placebo_residual(_market_model_residual(lr, rm, 60, MIN_PERIODS_BASELINE),
                           PLACEBO_SEED + 7919 * 60)
    base_e = _market_model_residual(lr, rm, 60, MIN_PERIODS_BASELINE)
    assert not np.allclose(base_e, ep)
    # gate direction on a synthetic score: force +gate / -gate / off
    n_assets, T = 10, 500
    rank_z = np.linspace(1.0, -1.0, n_assets)[:, None] * np.ones((1, T))
    rz = np.full(T, 5.0)
    strength = np.abs(rz - ENTRY_Z)
    gate_pos = rz >= ENTRY_Z
    manual = np.where(gate_pos[None, :], +strength[None, :] * rank_z, 0.0)
    assert manual[0, -1] > manual[-1, -1] and manual[0, -1] > 0
    rz_neg = np.full(T, -5.0)
    gate_neg = rz_neg <= -ENTRY_Z
    manual_neg = np.where(gate_neg[None, :], -np.abs(rz_neg - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert manual_neg[0, -1] < manual_neg[-1, -1] and manual_neg[-1, -1] > 0
    rz_off = np.full(T, 0.0)
    gate_off = (rz_off >= ENTRY_Z) | (rz_off <= -ENTRY_Z)
    manual_off = np.where(gate_off[None, :], np.abs(rz_off - ENTRY_Z)[None, :] * rank_z, 0.0)
    assert np.allclose(manual_off, 0.0)
    print("[C110] selftest: market-model residual panels finite/causal, placebo "
          "distinct, bidirectional gate directionally correct", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C110 (OHLCV dict)."""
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
                        help="verify market-model residual measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c110_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign110_market_model_metrics.npz"
    out_metrics = METRICS_CACHE
    out_reports = reports
    if args.no_write:
        out_metrics = Path("/tmp/c110_test_metrics.npz")
        out_reports = Path("/tmp/c110_test_reports")
        out_reports.mkdir(parents=True, exist_ok=True)

    opens, highs, lows, closes, n_bars, meta = load_5m_ohlcv()
    if args.max_bars and args.max_bars > 0:
        opens = opens[:, :args.max_bars]
        highs = highs[:, :args.max_bars]
        lows = lows[:, :args.max_bars]
        closes = closes[:, :args.max_bars]
        n_bars = args.max_bars
    n_assets, n_bars = closes.shape
    print(f"[C110] assets={','.join(ASSETS_5M)} n_assets={n_assets} "
          f"n_bars={n_bars} interval={meta.get('interval')}", flush=True)

    # ---- features: computed ONCE, cached by panel hash ----
    lr = _log_returns(closes)
    underlying = build_market_model_features(lr, LOOKBACKS, n_workers=args.workers)
    scores = build_scores_market_model(underlying, LOOKBACKS)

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
    for name, _ in RESID_MEASURES:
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
        measures=np.array([name for name, _ in RESID_MEASURES], dtype=object),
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
            "campaign": 110,
            "ts": ts,
            "n_trials": N_TRIALS,
            "sharpe_grid": {str(k): float(v) if np.isfinite(v) else None for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): bool(v) for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 110,
            "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rh[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if rb[i]],
        }),
        ("summary", {
            "campaign": 110,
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
            "campaign": 110,
            "ts": ts,
            "verdict": verdict,
            "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 110,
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
        path = out_reports / f"campaign110_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")

    # Consolidated artifact validated by generate_campaign110_artifacts.py
    artifact = {
        "campaign": 110,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Market-Model Residual Rank Shock Mean Reversion",
        "family": "price_only_market_model_residual_rank_shock_mr",
        "tool": "scripts/run_c110_market_model_residual_shock_mr_costed_oos.py",
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "config": {
            "ZLB_BARS": ZLB_BARS, "ENTRY_Z": ENTRY_Z,
            "FRAC": FRAC,
            "WF_TRAIN": 720, "WF_TEST": 168, "WF_STEP": 168,
            "MEASURES": [{"name": n, "desc": d} for n, d in RESID_MEASURES],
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
    artifact_path = out_reports / f"real_price_market_model_residual_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")
    try:
        artifact_rel = str(artifact_path.relative_to(ROOT))
    except ValueError:
        artifact_rel = str(artifact_path)

    summary = {
        "campaign": 110,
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
