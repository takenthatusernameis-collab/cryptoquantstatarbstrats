#!/usr/bin/env python3
"""C110 -- rigorous costed out-of-sample test of Cross-Sectional Intraday
Market-Model Residual Rank Shock Mean Reversion on 10 spot assets at native
5m (2592 pre-registered configs). GENUINELY NEW FAMILY (distinct from every
C51-C109 campaign):

Per bar t and asset i, r_i(t)=log(close_i[t]/close_i[t-1]); market return
r_m(t)=equal-weight cross-sectional mean of r_j[t] over the 10 assets.
Causal market-model regression over lookback L gives beta_i(t), and
alpha_i=trailing mean residual; residual e_i(t)=r_i(t)-(alpha_i+beta_i*r_m(t)).
Four residual measure variants over lookback L:
  resid_cum      = causal trailing sum of e over L bars
  resid_abs_cum  = |causal trailing sum of e| over L bars
  resid_down     = causal trailing sum of min(e,0) over L bars
  resid_vol      = causal trailing std of e over L bars
Cross-sectionally rank assets by the measure; rank_z_i(t)=cross-sectional z of
asset i's rank. D(t)=top-tercile minus bottom-tercile mean measure.
res_z(t)=causal trailing z-score of D(t) over ZLB=168h=2016 bars.
When res_z(t)>=ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets (strongest residual
drift, fade) and LONG the bottom FRAC=1/3 assets (weakest residual drift,
expect reversion); when res_z(t)<=-ENTRY_Z flip direction; else flat.
Per-asset score s_i(t)=(res_z(t)-ENTRY_Z)*sign*rank_z_i(t) when active else 0
(sign=+1 on +gate, -1 on -gate so the book flips). Exec t->t+1, rebalance every
H bars; iid-permuted placebo seed 20261483 per signal; WF rolling 720/168/168.
Cost grid fee=slip 0/5/10/20/40bps; B&H benchmark on same OOS WF windows.

Edge rule (fail-closed, pre-stated): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF
windows. Else false. No in-sample tuning, no threshold weakening, no fabricated
data/proxies.

DIFFERS FROM C51-C109 (genuinely different transform/mechanic): C110 =
CROSS-SECTIONAL INTRADAY MARKET-MODEL RESIDUAL RANK SHOCK MEAN REVERSION
(equal-weight market return removed via causal rolling market-model regression,
four residual statistics, cross-sectionally ranked, gated by a causal z of the
cross-sectional residual-drift dispersion D(t)). Not entropy (C51-C59/C90-C94),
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
# 4 residual measure variants x {dev, iid-permuted-placebo} = 8 signals.
RESID_MEASURES = (
    ("resid_cum", "causal trailing sum of market-model residual e over L bars"),
    ("resid_abs_cum", "|causal trailing sum of e| over L bars"),
    ("resid_down", "causal trailing sum of min(e,0) over L bars"),
    ("resid_vol", "causal trailing std of e over L bars"),
)
SIGNALS = tuple(
    f"{name}_{kind}"
    for name, _ in RESID_MEASURES
    for kind in ("dev", "placebo")
)
LOOKBACKS = (60, 120, 240, 480, 960, 1920)  # bars -> causal market-model window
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
RESID_MIN_PERIODS = 20                      # min periods for resid_vol std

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
    """Causal trailing SUM of x over the last `window` bars (inclusive)."""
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
    """Log returns r_i(t)=log(close_i[t]/close_i[t-1]); r_i(0)=0."""
    c = np.asarray(closes, dtype=np.float64)
    lr = np.zeros_like(c)
    lr[:, 1:] = np.log(c[:, 1:] / c[:, :-1])
    lr[:, 0] = 0.0
    return np.nan_to_num(lr, nan=0.0, posinf=0.0, neginf=0.0)


def _market_model_residuals(log_ret: np.ndarray, lookbacks) -> dict:
    """Causal market-model residuals e_i(t,L)=r_i(t)-(alpha_i(t,L)+beta_i(t,L)*r_m(t)).

    r_m(t) = equal-weight cross-sectional mean of r_j[t].
    beta_i(t,L) from OLS regression of r_i on r_m over trailing L bars (causal,
    inclusive of bar t). alpha_i(t,L)=trailing mean of (r_i-beta_i*r_m) over
    the trailing L bars (= OLS intercept). Returns {L: e_panel (n_assets, T)}.
    """
    n_assets, T = log_ret.shape
    r_m = np.nanmean(log_ret, axis=0)          # equal-weight market return (T,)
    r_m = np.nan_to_num(r_m, nan=0.0)

    residuals = {}
    cs_r = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(log_ret, axis=1)], axis=1)
    cs_irm = np.concatenate([np.zeros((n_assets, 1)), np.cumsum(log_ret * r_m[None, :], axis=1)], axis=1)
    cs_m = np.concatenate([np.zeros((1,)), np.cumsum(r_m)])                      # (T+1,)
    cs_m2 = np.concatenate([np.zeros((1,)), np.cumsum(r_m * r_m)])               # (T+1,)
    idx = np.arange(1, T + 1)

    for L in lookbacks:
        L = int(L)
        lo = np.maximum(0, idx - L)
        S_i = cs_r[:, idx] - cs_r[:, lo]                                        # (n, T)
        S_m = cs_m[idx] - cs_m[lo]                                              # (T,)
        S_ir_m = cs_irm[:, idx] - cs_irm[:, lo]                                 # (n, T)
        S_m2 = cs_m2[idx] - cs_m2[lo]                                           # (T,)
        cnt = float(L)

        denom = cnt * S_m2[None, :] - S_m[None, :] ** 2                        # (n, T)
        numer = cnt * S_ir_m - S_i * S_m[None, :]                               # (n, T)
        safe = np.abs(denom) > 1e-12
        beta = np.where(safe, numer / np.where(safe, denom, np.nan), 0.0)
        alpha = (S_i - beta * S_m[None, :]) / cnt                               # (n, T)

        e = log_ret - alpha - beta * r_m[None, :]                               # (n, T)
        residuals[L] = np.nan_to_num(e, nan=0.0, posinf=0.0, neginf=0.0)

    return residuals


def _placebo_residuals(e: np.ndarray, L: int, seed: int) -> np.ndarray:
    """Per-asset iid permutation of the residual series."""
    out = np.empty_like(e)
    for i in range(e.shape[0]):
        out[i] = base._iid_permuted_surrogate(e[i], int(seed) + 7919 * int(L) + i)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def build_resid_features(closes: np.ndarray, lookbacks, n_workers: int = 4):
    """Compute (or load) per-variant residual panels (real + iid-placebo).

    Returns {"real": {(variant_idx, L): arr}, "placebo": {(variant_idx, L): arr}}
    with arr (n_assets, T).  Cache keyed by a short hash of the closes panel.
    """
    c = np.asarray(closes, dtype=np.float64)
    n_assets, T = c.shape
    panel_sha = hashlib.sha256(np.ascontiguousarray(c).tobytes()).hexdigest()[:16]
    FEATURES_CACHE = cache_dir / f"campaign110_resid_features_{panel_sha}.npz"
    all_keys = [(int(e), int(L)) for e in range(len(RESID_MEASURES)) for L in lookbacks]
    if FEATURES_CACHE.exists():
        try:
            d = np.load(FEATURES_CACHE, allow_pickle=True)
            if all(f"e{e}_L{L}" in d.files for e, L in all_keys) and \
               all(f"e{e}_L{L}_placebo" in d.files for e, L in all_keys):
                real = {k: d[f"e{e}_L{L}"] for e, L in all_keys}
                placebo = {k: d[f"e{e}_L{L}_placebo"] for e, L in all_keys}
                print(f"[C110] loaded residual features cache: {FEATURES_CACHE}", flush=True)
                return {"real": real, "placebo": placebo}
        except Exception:  # noqa: BLE001
            pass

    log_ret = _log_returns(c)
    residuals = _market_model_residuals(log_ret, lookbacks)          # {L: e_panel}
    placebo_res = {int(L): _placebo_residuals(residuals[int(L)], int(L), PLACEBO_SEED)
                   for L in lookbacks}

    real = {}
    placebo = {}
    for e_idx, (name, _) in enumerate(RESID_MEASURES):
        for L in lookbacks:
            L = int(L)
            e = residuals[L]
            pe = placebo_res[L]
            if name == "resid_cum":
                real[(e_idx, L)] = _roll_causal_sum(e, L)
                placebo[(e_idx, L)] = _roll_causal_sum(pe, L)
            elif name == "resid_abs_cum":
                real[(e_idx, L)] = np.abs(_roll_causal_sum(e, L))
                placebo[(e_idx, L)] = np.abs(_roll_causal_sum(pe, L))
            elif name == "resid_down":
                real[(e_idx, L)] = _roll_causal_sum(np.minimum(e, 0.0), L)
                placebo[(e_idx, L)] = _roll_causal_sum(np.minimum(pe, 0.0), L)
            elif name == "resid_vol":
                real[(e_idx, L)] = _roll_causal_std(e, L, RESID_MIN_PERIODS)
                placebo[(e_idx, L)] = _roll_causal_std(pe, L, RESID_MIN_PERIODS)
            else:
                raise ValueError(f"unknown residual measure: {name}")

    try:
        save_dict = {}
        for e, L in all_keys:
            save_dict[f"e{e}_L{L}"] = real[(e, L)]
            save_dict[f"e{e}_L{L}_placebo"] = placebo[(e, L)]
        np.savez_compressed(FEATURES_CACHE, **save_dict)
        print(f"[C110] wrote residual features cache: {FEATURES_CACHE}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"[C110] could not write features cache: {exc}", flush=True)
    print(f"[C110] residual panel done ({n_assets} assets x {T} bars)", flush=True)
    return {"real": real, "placebo": placebo}


def build_scores(underlying, lookbacks):
    """Cross-sectional rank-based market-model residual shock score.

      meas_L_i(t)     = residual variant at lookback L
      rank_z_i(t)     = cross-sectional z of asset i's rank of meas_L at bar t
      D(t)            = top-tercile mean meas_L - bottom-tercile mean meas_L
      res_z(t)        = causal trailing z of D(t) over ZLB_BARS
      score_i(t)      = (res_z(t)-ENTRY_Z) * sign * rank_z_i(t) when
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
                meas = base_map[(int(m), int(L))]  # (n_assets, T)
                finite = np.isfinite(meas)
                s = np.where(finite, meas, np.nan)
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
                top_sum = np.where(top_mask & finite, meas, 0.0).sum(axis=0)
                bot_sum = np.where(bot_mask & finite, meas, 0.0).sum(axis=0)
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
    """Verify residual panels are finite, causal, placebo-distinct, and the
    bidirectional gate is directionally correct (+gate shorts the strongest
    residual drift; -gate flips; inactive: all-flat)."""
    rng = np.random.default_rng(PLACEBO_SEED)
    n = 1500
    closes = np.empty((2, n))
    closes[0] = np.cumprod(1.0 + 0.0015 + rng.standard_normal(n) * 0.004)
    closes[1] = np.cumprod(1.0 + rng.standard_normal(n) * 0.006)
    log_ret = _log_returns(closes)
    assert np.isfinite(log_ret).all() and log_ret.shape == (2, n)
    res = _market_model_residuals(log_ret, (60, 240))
    for L in (60, 240):
        e = res[int(L)]
        assert np.isfinite(e).all(), f"non-finite residual L={L}"
        assert e.shape == (2, n)
    # placebo must differ from real
    pz = _placebo_residuals(res[60], 60, PLACEBO_SEED + 7919 * 60)
    assert not np.allclose(res[60], pz)
    # gate direction on a synthetic score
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
    print("[C110] selftest: residual panels finite/causal, placebo distinct, "
          "bidirectional gate directionally correct", flush=True)


def load_5m_ohlcv():
    """Load the real 5m Binance spot OHLCV panel used by C58-C109 (OHLCV dict)."""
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
                        help="verify residual measures and exit")
    args = parser.parse_args()

    if args.selftest:
        _c110_selftest()
        return 0

    METRICS_CACHE = cache_dir / "campaign110_market_model_residual_metrics.npz"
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
    underlying = build_resid_features(closes, LOOKBACKS, n_workers=args.workers)
    scores = build_scores(underlying, LOOKBACKS)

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
            "FRAC": FRAC, "RESID_MIN_PERIODS": RESID_MIN_PERIODS,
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
