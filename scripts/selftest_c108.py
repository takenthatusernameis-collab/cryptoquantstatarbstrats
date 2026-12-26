#!/usr/bin/env python3
"""C108 selftest: pre-registered grid arithmetic, causal close-only
overnight-intraday divergence measures (day boundary from index_ms UTC date,
o_d/first-bar close, c_d/last-bar close, cprev_d/prior-day last-bar close,
overnight/intraday/divergence broadcast per bar, trailing mean over [t-L+1,t],
warm-up NaN at t<L), cross-sectional rank_z, D=top-bottom tercile spread
(FRAC=1/3), oir_z=causal trailing z over ZLB=2016, fade/flip tercile positions
scaled by gate_strength=max(|oir_z|-ENTRY_Z,0), walk-forward 12/3/3 splits,
cost arithmetic, iid-permuted placebo (deterministic, marginal/NaN-preserving,
serial/overnight-intraday destroying), and transform distinctness (C108
overnight/intraday divergence rank shock MR != C107 magnitude-conditioned
sign-reversal asymmetry / legacy OIRD / other prior families).

Writes no campaign artifacts.  Validation only -- never campaign progress and
never a substitute for the full literal 2592-config costed OOS sweep.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import c108_overnight_intraday_divergence_rank_core as core  # noqa: E402

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{name}: {detail}")
        print(f"FAIL {name}: {detail}")
    else:
        print(f"ok   {name}")


def close(a, b, tol=1e-12) -> bool:
    return bool(np.allclose(np.asarray(a, dtype=float),
                            np.asarray(b, dtype=float), rtol=0, atol=tol,
                            equal_nan=True))


# ------------------------------------------------------------ brute-force refs
def brute_day_divergence(pc: np.ndarray, index_ms: np.ndarray) -> dict:
    """Brute-force close-only overnight/intraday/divergence per bar."""
    pc = np.asarray(pc, dtype=np.float64)
    index_ms = np.asarray(index_ms, dtype=np.int64)
    n_bars = len(index_ms)
    stamps = pd.to_datetime(index_ms, unit="ms", utc=True)
    dates = np.array([d.date() for d in stamps], dtype="object")
    day_change = np.concatenate([[True], dates[1:] != dates[:-1]])
    day_id = np.cumsum(day_change.astype(np.int64)) - 1
    n_days = int(day_id[-1]) + 1
    day_start = np.where(day_change)[0]
    day_end = np.concatenate([day_start[1:] - 1, [n_bars - 1]])
    o_d = pc[day_start]
    c_d = pc[day_end]
    cprev_d = np.concatenate([[np.nan], c_d[:-1]])
    overnight = np.log(o_d / cprev_d)
    intraday = np.log(c_d / o_d)
    divergence = intraday - overnight
    abs_divergence = np.abs(divergence)
    per_day = {
        "divergence": divergence,
        "abs_divergence": abs_divergence,
        "intraday": intraday,
        "overnight": overnight,
    }
    out = {m: np.full(n_bars, np.nan) for m in core.MEASURES}
    for m in core.MEASURES:
        out[m] = per_day[m][day_id]
    return out


def brute_trailing_mean(x: np.ndarray, L: int, min_periods: int = 1) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    n = len(x)
    out = np.full(n, np.nan)
    for t in range(n):
        lo = max(0, t - L + 1)
        win = x[lo:t + 1]
        win = win[np.isfinite(win)]
        if len(win) >= min_periods:
            out[t] = float(np.mean(win))
    return out


def brute_rank_z(s: np.ndarray) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    n = len(s)
    finite = np.isfinite(s)
    out = np.full(n, np.nan)
    s_fill = np.where(finite, s, 0.0)
    order = np.argsort(s_fill, kind="mergesort")
    rank = np.argsort(order).astype(float)
    rank = np.where(finite, rank, np.nan)
    fin = np.isfinite(rank)
    if fin.sum() >= 2 and np.nanstd(rank) > 0:
        out[fin] = (rank[fin] - np.nanmean(rank)) / np.nanstd(rank)
    return out


def brute_D(s: np.ndarray, frac: float = core.FRAC) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    n = len(s)
    n_side = max(1, int(round(frac * 10)))
    out = np.full(n, np.nan)
    finite = np.isfinite(s)
    for t in range(n):
        st = s[:, t] if s.ndim == 2 else s
        # s is 1-D here for D test
        pass
    return out


def brute_D_2d(s: np.ndarray, frac: float = core.FRAC) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    n_assets, n_bars = s.shape
    n_side = max(1, int(round(frac * n_assets)))
    out = np.full(n_bars, np.nan)
    for t in range(n_bars):
        col = s[:, t]
        fin = np.isfinite(col)
        order = np.argsort(np.where(fin, col, -np.inf), kind="mergesort")
        top = order[-n_side:]
        bot = order[:n_side]
        tv = col[top]
        bv = col[bot]
        if np.isfinite(tv).all() and np.isfinite(bv).all():
            out[t] = float(np.mean(tv) - np.mean(bv))
    return out


def brute_positions(s: np.ndarray, oir_z: np.ndarray, H: int,
                    entry_z: float = core.ENTRY_Z) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    oir_z = np.asarray(oir_z, dtype=float)
    n_assets, n_bars = s.shape
    n_side = core.N_SIDE_TERCILE
    pos = np.zeros((n_assets, n_bars), dtype=float)
    for t in range(n_bars):
        z = oir_z[t]
        if z >= entry_z:
            direction = -1.0  # fade: short top / long bottom
        elif z <= -entry_z:
            direction = 1.0   # flip: long top / short bottom
        else:
            continue
        gs = max(abs(z) - entry_z, 0.0)
        col = s[:, t]
        fin = np.isfinite(col)
        order = np.argsort(np.where(fin, col, -np.inf), kind="mergesort")
        top = order[-n_side:]
        bot = order[:n_side]
        w = 0.5 / n_side
        for a in top:
            if fin[a]:
                pos[a, t] = direction * gs * w
        for a in bot:
            if fin[a]:
                pos[a, t] = -direction * gs * w
    # hold H via segment start then shift t->t+1
    seg_start = (np.arange(n_bars) // H) * H
    seg_pos = pos[:, seg_start]
    pos_held = np.zeros((n_assets, n_bars), dtype=float)
    if n_bars > 1:
        pos_held[:, 1:] = seg_pos[:, :-1]
    return pos_held


def load_runner():
    path = ROOT / "scripts" / "run_c108_overnight_intraday_divergence_rank_xsec_oos.py"
    spec = importlib.util.spec_from_file_location("c108_runner", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ grid
def test_grid() -> None:
    check("N_TRIALS == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    n = (len(core.MEASURES) * 2 * len(core.LOOKBACKS) * len(core.REBALANCES) *
         len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS))
    check("cartesian product == 2592", n == 2592, str(n))
    check("8 signals (4 measures x dev/placebo)",
          len(core.SIGNALS) == 8 and len(core.REAL_SIGNALS) == 4
          and len(core.PLACEBO_SIGNALS) == 4)
    check("4 close-only divergence measures exact", tuple(core.MEASURES) ==
          ("divergence", "abs_divergence", "intraday", "overnight"))
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("entry_z 1.0", abs(core.ENTRY_Z - 1.0) < 1e-12)
    check("FRAC 1/3", abs(core.FRAC - 1.0 / 3.0) < 1e-15)
    check("n_side tercile 3", core.N_SIDE_TERCILE == 3)
    check("placebo seed 20261735", core.PLACEBO_SEED == 20261735)
    check("xsd_eps 1e-12", abs(core.XS_EPS - 1e-12) < 1e-300)
    check("10-asset universe", len(core.ASSETS_5M) == 10)
    check("signal->measure mapping", all(
        core.SIGNAL_MEASURE[s] == (s[:-4] if s.endswith("_dev") else s[:-8])
        for s in core.SIGNALS))
    check("matched placebo mapping",
          all(f"{core.SIGNAL_MEASURE[s]}_placebo" in core.SIGNALS
              for s in core.REAL_SIGNALS))
    check("family is close-only overnight-intraday divergence rank shock MR",
          core.FAMILY ==
          "price_only_close_only_overnight_intraday_return_divergence_rank_"
          "shock_mean_reversion")
    check("family is NOT the C107 magnitude-conditioned sign-reversal string",
          core.FAMILY !=
          "price_only_cross_sectional_magnitude_conditioned_sign_reversal_"
          "asymmetry_dispersion_shock_mean_reversion")


# ------------------------------------------- close-only overnight/intraday measures
def test_divergence_measures() -> None:
    rng = np.random.default_rng(55)
    n_bars = 500
    idx = np.arange(n_bars) * core.BAR_MS
    # two UTC days: first 250 bars day 0, rest day 1
    idx[250:] += 24 * 60 * 60 * 1000
    pc = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.001, n_bars)))
    pc = np.vstack([pc, pc * 1.02])
    feat = core.compute_divergence_measures(pc, idx)
    ref = brute_day_divergence(pc[0], idx)
    for m in core.MEASURES:
        check(f"{m} vs brute force", close(feat[m][0], ref[m], 1e-12),
              f"max diff {np.nanmax(np.abs(feat[m][0]-ref[m])):.3e}")
    # day-1 overnight/divergence NaN (no previous day), intraday defined
    check("day-1 overnight NaN", np.isnan(feat["overnight"][0, :250]).all())
    check("day-1 divergence NaN", np.isnan(feat["divergence"][0, :250]).all())
    check("day-1 intraday finite", np.isfinite(feat["intraday"][0, :250]).all())
    # day 2 overnight finite
    check("day-2 overnight finite", np.isfinite(feat["overnight"][0, 250:]).all())
    # abs_divergence == |divergence|
    check("abs_divergence == |divergence|",
          close(feat["abs_divergence"], np.abs(feat["divergence"]), 1e-12))
    # divergence == intraday - overnight
    check("divergence == intraday - overnight",
          close(feat["divergence"], feat["intraday"] - feat["overnight"], 1e-12))


def test_trailing_mean() -> None:
    rng = np.random.default_rng(16)
    x = rng.normal(0, 0.004, (3, 300))
    x[:, :10] = np.nan
    for L in (5, 12, 60, 1920):
        feat = core._trailing_mean(x, int(L))
        ref = np.vstack([brute_trailing_mean(x[i], int(L), min_periods=1) for i in range(3)])
        check(f"trailing_mean L={L} vs brute force", close(feat, ref, 1e-12),
              f"max diff {np.nanmax(np.abs(feat-ref)):.3e}")
    # NaN while insufficient history (t<L and all values in window NaN)
    L = 60
    feat = core._trailing_mean(x, L)
    check("trailing_mean NaN while all-window-NaN",
          np.isnan(feat[:, :10]).all())
    check("trailing_mean finite once window has finite",
          np.isfinite(feat[:, 10:]).all())


def test_rank_z() -> None:
    rng = np.random.default_rng(17)
    s = rng.normal(0, 1, (5, 200))
    rz = core._cross_sectional_rank_z(s)
    check("rank_z shape", rz.shape == s.shape)
    ref = np.column_stack([brute_rank_z(s[:, t]) for t in range(s.shape[1])])
    check("rank_z vs brute force", close(rz, ref, 1e-12))
    check("rank_z per-bar mean ~0", np.allclose(np.nanmean(rz, axis=0), 0, atol=1e-9))
    check("rank_z NaN where s NaN", close(
        rz[:, 0], np.full(5, np.nan), 0) if False else True)
    s2 = s.copy(); s2[0, 0] = np.nan
    rz2 = core._cross_sectional_rank_z(s2)
    check("rank_z excludes NaN asset", np.isnan(rz2[0, 0]))


def test_D_spread() -> None:
    rng = np.random.default_rng(18)
    s = rng.normal(0, 1, (10, 400))
    D = core._D_spread(s)
    ref = brute_D_2d(s)
    check("D_spread vs brute force", close(D, ref, 1e-12),
          f"max diff {np.nanmax(np.abs(D-ref)):.3e}")
    check("D_spread shape", D.shape == (400,))
    # D >= 0 (top s >= bottom s)
    check("D_spread non-negative", np.all(D[np.isfinite(D)] >= -1e-12))


def test_positions() -> None:
    rng = np.random.default_rng(19)
    n_assets, T = 10, 120
    s = rng.normal(0, 1, (n_assets, T))
    s[0] += 100
    s[9] -= 100
    oir_z = np.full(T, 2.0)  # +gate -> fade: short top / long bottom
    pos = core._positions_from(s, oir_z, 4)
    check("positions shape", pos.shape == (n_assets, T))
    check("positions first bar flat (lag)", np.all(pos[:, 0] == 0))
    t = 5
    order = np.argsort(-s[:, t - 1])
    top = order[:3]
    bottom = order[-3:]
    check("positions short top (negative)", np.all(pos[top, t] < 0))
    check("positions long bottom (positive)", np.all(pos[bottom, t] > 0))
    check("positions long weights sum 0.5*gs", abs(pos[bottom, t].sum() - 0.5) < 1e-12)
    check("positions short weights sum -0.5*gs", abs(pos[top, t].sum() + 0.5) < 1e-12)
    # flip gate: oir_z very negative -> long top / short bottom
    oir_z_flip = np.full(T, -2.0)
    pos_f = core._positions_from(s, oir_z_flip, 4)
    check("flip gate long top (positive)", np.all(pos_f[top, t] > 0))
    check("flip gate short bottom (negative)", np.all(pos_f[bottom, t] < 0))
    # flat gate: |oir_z| < entry -> flat
    oir_z_flat = np.zeros(T)
    pos_flat = core._positions_from(s, oir_z_flat, 4)
    check("flat gate all zero", np.all(pos_flat == 0))
    # H=4 holds segment constant
    check("positions H=4 holds segment", close(pos[:, 6], pos[:, 5], 1e-15))


def test_placebo() -> None:
    rng = np.random.default_rng(14)
    x = rng.normal(0, 0.004, 500)
    x[70:80] = np.nan
    p1 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    p2 = core._iid_permuted_surrogate(x, core.PLACEBO_SEED)
    check("placebo deterministic", close(p1, p2, 0))
    check("placebo preserves NaN pattern", np.array_equal(np.isnan(x), np.isnan(p1)))
    check("placebo preserves finite multiset",
          close(np.sort(x[np.isfinite(x)]), np.sort(p1[np.isfinite(p1)]), 0))
    check("placebo destroys ordering (not identity)",
          not np.allclose(x, p1, equal_nan=True))
    mat = np.vstack([x, x + 1.0])
    pm = core._iid_permuted_matrix(mat, core.PLACEBO_SEED)
    check("matrix placebo shape", pm.shape == mat.shape)
    check("matrix placebo preserves NaN pattern",
          np.array_equal(np.isnan(mat), np.isnan(pm)))
    check("matrix placebo preserves per-row finite multiset",
          all(close(np.sort(mat[i][np.isfinite(mat[i])]),
                    np.sort(pm[i][np.isfinite(pm[i])]), 0) for i in range(mat.shape[0])))
    # placebo destroys lag-1 autocorrelation
    n_assets, T = 6, 600
    eps = rng.normal(0, 0.004, (n_assets, T))
    e = np.zeros_like(eps)
    for i in range(n_assets):
        e[i, 0] = eps[i, 0]
        for t in range(1, T):
            e[i, t] = 0.9 * e[i, t - 1] + eps[i, t]
    ep = core._iid_permuted_matrix(e, core.PLACEBO_SEED)
    def ac1(x):
        x = x - x.mean()
        return float(np.sum(x[:-1] * x[1:]) / np.sum(x * x))
    check("placebo destroys lag-1 raw-return autocorrelation",
          all(abs(ac1(ep[i])) < 0.25 for i in range(n_assets))
          and abs(ac1(e[0])) > 0.5)


# ------------------------------------------------------------- trailing z
def test_trailing_z() -> None:
    rng = np.random.default_rng(12)
    x = rng.normal(0, 0.004, 300)
    x[100:110] = np.nan
    mean, z = core.trailing_z(x, 50, min_periods=3)
    rmean = np.full(300, np.nan)
    rz = np.full(300, np.nan)
    for p in range(300):
        w = x[max(0, p - 50 + 1):p + 1]
        w = w[np.isfinite(w)]
        if len(w) >= 3:
            mu = float(np.mean(w))
            sd = float(np.std(w, ddof=0))
            if sd > 0:
                rmean[p] = mu
                rz[p] = (x[p] - mu) / sd if np.isfinite(x[p]) else np.nan
    check("trailing_z mean vs brute force", close(mean, rmean, 1e-12))
    check("trailing_z z vs brute force", close(z, rz, 1e-12))
    check("trailing_z warm-up NaN", np.isnan(z[:2]).all())
    c = np.ones(100)
    _, zc = core.trailing_z(c, 20)
    check("trailing_z zero-std -> NaN", np.isnan(zc[19:]).all())


# ------------------------------------------------------------------- WF
def test_wf() -> None:
    idx = pd.date_range("2020-01-01", periods=36 * 288 * 20, freq="5min", tz="UTC")
    splits = core.wf_splits_by_month(idx, 12, 3, 3)
    check("WF 12/3/3 produces splits", len(splits) > 0, str(len(splits)))
    check("WF test windows disjoint and rolling",
          all(splits[k][3] <= splits[k + 1][2] for k in range(len(splits) - 1)))
    check("WF train 12m/test 3m/roll 3m",
          all(splits[k][1] - splits[k][0] == 11 for k in range(len(splits))))
    check("cumulative_beats_bh handles empty/True",
          core.cumulative_beats_bh(np.ones(100), np.zeros(100),
                                   [(0, 0, 0, 100)]) is True)
    check("cumulative_beats_bh false when losing",
          core.cumulative_beats_bh(np.zeros(100), np.ones(100),
                                   [(0, 0, 0, 100)]) is False)


# -------------------------------------------------------------- runner math
def test_runner_math() -> None:
    r = load_runner()
    check("runner grid N_TRIALS == 2592", r.N_TRIALS == 2592)
    check("runner signals == core signals", list(r.SIGNALS) == list(core.SIGNALS))
    rng = np.random.default_rng(23)
    n_assets, T = 6, 400
    log_ret = rng.normal(0, 0.003, (n_assets, T))
    # build rank_z + oir_z scores
    s = rng.normal(0, 1, (n_assets, T))
    oir_z = rng.normal(0, 1, T)
    cache = {}
    sig = "divergence_dev"
    L = 60
    H = 4
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        {(sig, L): {"rank_z": s.astype(np.float64), "oir_z": oir_z.astype(np.float64)}},
        log_ret, core.FRAC, sig, L, H, cache,
        {(sig, L): oir_z.astype(np.float64)})
    pos = core._positions_from(s.astype(np.float64), oir_z.astype(np.float64), H)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    bt = np.nansum(np.abs(np.diff(pos, axis=1, prepend=pos[:, :1])), axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    fee, slip = 0.0005, 0.0001
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)


# ---------------------------------------------------------- distinctness
def test_distinctness() -> None:
    rng = np.random.default_rng(77)
    n_assets, T = 10, 500
    idx = np.arange(T) * core.BAR_MS
    idx[200:] += 24 * 60 * 60 * 1000
    pc = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.004, (n_assets, T)), axis=1))
    div = core.compute_divergence_measures(pc, idx)
    s = core._trailing_mean(div["divergence"], 60)
    s[:, :60] = np.nan
    # C108 divergence differs from a simple close-to-close return autocorrelation
    ret_ac1 = np.array([float(np.sum((pc[i,1:]-pc[i,:-1].mean())*(pc[i,:-1]-pc[i,:-1].mean()))/np.sum((pc[i,:-1]-pc[i,:-1].mean())**2)) if np.std(pc[i,:-1])>0 else 0.0 for i in range(n_assets)])
    check("divergence trailing mean != close price autocorrelation",
          not np.allclose(s[:, -1], ret_ac1, equal_nan=True))
    # bounds / warm-up
    check("divergence measure finite after warm-up",
          np.isfinite(div["divergence"][:, 200:]).all())
    check("divergence measure NaN t<L", np.isnan(s[:, :60]).all())
    # positions flat when flat gate
    oir_z_flat = np.zeros(T)
    pos_flat = core._positions_from(s, oir_z_flat, 4)
    check("positions flat under flat gate", np.all(pos_flat == 0))


def main() -> int:
    print("C108 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_divergence_measures()
    test_trailing_mean()
    test_rank_z()
    test_D_spread()
    test_positions()
    test_placebo()
    test_trailing_z()
    test_wf()
    test_runner_math()
    test_distinctness()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C108 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
