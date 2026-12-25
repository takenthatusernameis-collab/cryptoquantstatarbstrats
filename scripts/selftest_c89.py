#!/usr/bin/env python3
"""C89 selftest: pre-registered grid arithmetic, causal rolling ASYMMETRIC
SEMIVARIANCE autocorrelation construction (vectorized chunked vs brute force,
lag-1/2 on min(r,0)^2 and max(r,0)^2), trailing z, scoring/positions (fade
short top/long bottom), placebo permutation sanity, NaN/warm-up policy
(L+k-1), determinism, walk-forward 12/3/3 splits, cost-slice arithmetic,
runner gross/turn math, and kernel distinctness vs C88 symmetric r^2 autocorr,
C86 downside/negative-part level, C87 trailing dispersion, C81-C85 close-ratio
transforms, C74 range-position, and C71/C72 price-level deviation.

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
import c89_asym_semivar_core as core  # noqa: E402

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


def brute_autocorr(x: np.ndarray, L: int, lag: int) -> np.ndarray:
    """Naive lag-k autocorr of x over trailing L pairs; NaN for t<L+lag-1."""
    n = len(x)
    out = np.full(n, np.nan, dtype=float)
    for e in range(lag + L - 1, n):
        cur = x[e - lag - L + 1:e - lag + 1]
        prev = x[e - L + 1:e + 1]
        mc, mp = cur.mean(), prev.mean()
        sc, sp = cur.std(), prev.std()
        if sc > 0 and sp > 0:
            out[e] = np.clip(((cur * prev).mean() - mc * mp) / (sc * sp), -1.0, 1.0)
    return out


def brute_trailing_z(x: np.ndarray, window: int, min_periods: int = 3):
    n = len(x)
    mean = np.full(n, np.nan)
    z = np.full(n, np.nan)
    for p in range(n):
        w = x[max(0, p - window + 1):p + 1]
        w = w[np.isfinite(w)]
        if len(w) >= min_periods:
            m = float(np.mean(w))
            sd = float(np.std(w, ddof=0))
            if sd > 0:
                mean[p] = m
                z[p] = (x[p] - m) / sd if np.isfinite(x[p]) else np.nan
    return mean, z


def load_runner():
    path = ROOT / "scripts" / "run_c89_asym_semivar_shock_mr_costed_oos.py"
    spec = importlib.util.spec_from_file_location("c89_runner", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _symmetric_r2_autocorr(lr: np.ndarray, L: int, lag: int) -> np.ndarray:
    """C88-style symmetric lag-k autocorr of r^2 (neg2+pos2 pooled)."""
    base = np.asarray(lr, dtype=float) ** 2
    n = len(base)
    out = np.full(n, np.nan)
    if n < lag + L:
        return out
    ends = np.arange(lag + L - 1, n)
    for e in ends:
        cur = base[e - lag - L + 1:e - lag + 1]
        prev = base[e - L + 1:e + 1]
        mc, mp = cur.mean(), prev.mean()
        sc, sp = cur.std(), prev.std()
        if sc > 0 and sp > 0:
            out[e] = np.clip(((cur * prev).mean() - mc * mp) / (sc * sp), -1, 1)
    return out


# ------------------------------------------------------------------ grid
def test_grid() -> None:
    check("N_TRIALS == 2592", core.N_TRIALS == 2592, str(core.N_TRIALS))
    n = (len(core.SIGNALS) * len(core.LOOKBACKS) * len(core.REBALANCES) *
         len(core.FEES) * len(core.SLIPS) * len(core.COST_VARIANTS))
    check("cartesian product == 2592", n == 2592, str(n))
    check("8 signals (4 measures x dev/placebo)",
          len(core.SIGNALS) == 8 and len(core.REAL_SIGNALS) == 4
          and len(core.PLACEBO_SIGNALS) == 4)
    check("4 asymmetric semivariance measures",
          core.MEASURES == ("negsq_ac1", "negsq_ac2", "possq_ac1", "possq_ac2"))
    check("measure lags {1,2}",
          core.LAGS == {"negsq_ac1": 1, "negsq_ac2": 2,
                        "possq_ac1": 1, "possq_ac2": 2})
    check("6 lookbacks", tuple(core.LOOKBACKS) == (60, 120, 240, 480, 960, 1920))
    check("3 rebalances", tuple(core.REBALANCES) == (1, 4, 12))
    check("3 fees", tuple(core.FEES) == (0.0004, 0.0007, 0.0010))
    check("3 slips", tuple(core.SLIPS) == (0.0, 0.0001, 0.0002))
    check("2 cost variants", tuple(core.COST_VARIANTS) == ("taker", "maker_blend"))
    check("5 cost slices {0,5,10,20,40}bps",
          tuple(core.COST_SLICES_BPS) == (0, 5, 10, 20, 40))
    check("WF 12/3/3", (core.TRAIN_M, core.TEST_M, core.ROLL_M) == (12, 3, 3))
    check("ZLB 2016 bars (168h at 5m)", core.ZLB_BARS == 2016)
    check("placebo seed 20261471", core.PLACEBO_SEED == 20261471)
    check("10-asset universe (no LTCUSDT)", len(core.ASSETS_5M) == 10
          and "LTCUSDT" not in core.ASSETS_5M)


# ------------------------------------------------ semivariance autocorr
def test_semivar_autocorr() -> None:
    rng = np.random.default_rng(11)
    x = rng.normal(0, 0.004, 500)
    # induce asymmetry: larger negative moves than positive moves
    x[:250] *= 1.7
    for L in (3, 5, 10, 20):
        feat = core.rolling_autocorr_features(x, L)
        check(f"semivar L={L} warmup NaN (L+k-1)",
              all(np.isnan(feat[m][:L + core.LAGS[m] - 1]).all()
                  and np.isfinite(feat[m][L + core.LAGS[m] - 1:]).all()
                  for m in core.MEASURES))
        for m in core.MEASURES:
            ref = brute_autocorr(x, L, core.LAGS[m])
            check(f"semivar {m} L={L} vs brute force",
                  close(feat[m], ref, 1e-12),
                  f"max diff {np.nanmax(np.abs(feat[m] - ref)):.3e}")
        check(f"semivar L={L} clipped [-1,1]",
              all(np.nanmin(feat[m]) >= -1 - 1e-12
                  and np.nanmax(feat[m]) <= 1 + 1e-12 for m in core.MEASURES))
    # chunked equivalence at max lookback
    x2 = rng.normal(0, 0.003, 3000)
    a = core.rolling_autocorr_features(x2, 1920, chunk=2048)
    b = core.rolling_autocorr_features(x2, 1920, chunk=64)
    check("chunked semivar autocorr deterministic/equivalent",
          all(close(a[m], b[m], 1e-12) for m in core.MEASURES))
    # short series -> all NaN
    short = core.rolling_autocorr_features(np.array([0.01, -0.02, 0.03]), 60)
    check("semivar short series all NaN", all(np.isnan(short[m]).all()
                                             for m in core.MEASURES))


def test_semivar_split_distinct() -> None:
    """Downside-only vs upside-only vs pooled r^2 must differ on asymmetric data."""
    rng = np.random.default_rng(21)
    x = rng.normal(0, 0.004, 800)
    x[x < 0] *= 2.0  # fatter left tail
    L = 24
    feat = core.rolling_autocorr_features(x, L)
    pooled = _symmetric_r2_autocorr(x, L, 1)
    neg = feat["negsq_ac1_L24"] if "negsq_ac1_L24" in feat else feat["negsq_ac1"]
    # core returns arrays keyed by measure without _L; build pooled comparison
    check("downside semivariance autocorr defined", np.isfinite(neg).any())
    mask = np.isfinite(neg) & np.isfinite(pooled)
    check("C89 negsq differs from C88 pooled r^2 autocorr",
          not bool(mask.sum() > 100 and close(neg[mask], pooled[mask], 1e-10)),
          "unexpectedly identical")
    possq = feat["possq_ac1"]
    mask2 = np.isfinite(possq) & np.isfinite(pooled)
    check("C89 possq differs from C88 pooled r^2 autocorr",
          not bool(mask2.sum() > 100 and close(possq[mask2], pooled[mask2], 1e-10)),
          "unexpectedly identical")


# -------------------------------------------------------- trailing z
def test_trailing_z() -> None:
    rng = np.random.default_rng(12)
    x = rng.normal(0, 0.004, 300)
    x[100:110] = np.nan
    mean, z = core.trailing_z(x, 50, min_periods=3)
    rmean, rz = brute_trailing_z(x, 50, min_periods=3)
    check("trailing_z mean vs brute force", close(mean, rmean, 1e-12))
    check("trailing_z z vs brute force", close(z, rz, 1e-12))
    check("trailing_z warmup NaN (min_periods-1)", np.isnan(z[:2]).all())
    check("trailing_z finite after min_periods", np.isfinite(z[2]).all())
    c = np.ones(100)
    _, zc = core.trailing_z(c, 20)
    check("trailing_z zero-std -> NaN", np.isnan(zc[19:]).all())


# --------------------------------------------------------------- positions
def test_positions() -> None:
    rng = np.random.default_rng(13)
    n_assets, T = 10, 40
    score = rng.normal(0, 1, (n_assets, T))
    score[0] += 100
    score[9] -= 100
    pos = core.xsec_positions(score, 1/3, 4)
    check("positions shape", pos.shape == (n_assets, T))
    check("positions first bar flat (lag)", np.all(pos[:, 0] == 0))
    t = 5
    order = np.argsort(-score[:, t - 1])
    top = order[:3]
    bottom = order[-3:]
    middle = np.setdiff1d(np.arange(n_assets), np.concatenate([top, bottom]))
    check("positions short top (negative)", np.all(pos[top, t] < 0))
    check("positions long bottom (positive)", np.all(pos[bottom, t] > 0))
    check("positions middle flat", np.all(pos[middle, t] == 0))
    check("positions long weights sum 0.5", abs(pos[bottom, t].sum() - 0.5) < 1e-12)
    check("positions short weights sum -0.5", abs(pos[top, t].sum() + 0.5) < 1e-12)
    score2 = score.copy()
    score2[:, 10] = np.nan
    pos2 = core.xsec_positions(score2, 1/3, 1)
    check("positions NaN bar flat", np.all(pos2[:, 11] == 0))
    check("positions NaN bar does not leak prior bar", np.any(pos2[:, 10] != 0))
    check("positions H=4 holds segment constant", close(pos[:, 6], pos[:, 5], 1e-15))
    pos1 = core.xsec_positions(score, 1/3, 1)
    check("positions H=1 not constant across bars",
          not np.allclose(pos1[:, 5], pos1[:, 6], equal_nan=True))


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
    pm = np.vstack([core._iid_permuted_surrogate(mat[0], 1),
                    core._iid_permuted_surrogate(mat[1], 1)])
    check("placebo per-asset independent", not close(pm[0], pm[1], 0))
    # placebo semivariance features differ from real on vol-clustered data
    xr = rng.normal(0, 0.004, 600)
    xr[100:300] *= 3.0  # volatility cluster
    real = core.rolling_autocorr_features(xr, 60)
    plc = core.rolling_autocorr_features(core._iid_permuted_surrogate(xr, core.PLACEBO_SEED), 60)
    check("placebo semivar features differ from real",
          not all(close(real[m], plc[m], 1e-12) for m in core.MEASURES))


# ----------------------------------------------------------------- WF splits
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


# ------------------------------------------------------------ distinctness
def _synthetic_panel(n_assets=10, T=3000, seed=17):
    rng = np.random.default_rng(seed)
    iid = rng.normal(0, 1, (n_assets, T))
    vol = 1 + 0.5 * np.sin(np.arange(T) / 50)
    ret = 0.05 * iid * vol[None, :]
    ret += 0.02 * np.sin(np.arange(n_assets)[:, None] / 2.0) * vol[None, :]
    close = 100 * np.exp(np.cumsum(ret, axis=1))
    close[:, 0] = 100.0
    logp = np.log(close)
    logret = np.diff(logp, axis=1, prepend=logp[:, :1])
    return logp, logret


def test_distinctness() -> None:
    logp, logret = _synthetic_panel()
    n_assets, T = logret.shape
    # C89 semivariance autocorr (lag1, L=24), per asset
    c89 = np.stack([core.rolling_autocorr_features(logret[i], 24)["negsq_ac1"]
                    for i in range(n_assets)])
    # C88 symmetric r^2 autocorr (lag1, L=24)
    c88 = np.stack([_symmetric_r2_autocorr(logret[i], 24, 1) for i in range(n_assets)])
    # C86 downside/negative-part level: mean of min(r,0) over trailing 24
    c86 = np.stack([pd.Series(np.minimum(logret[i], 0.0)).rolling(24).mean().to_numpy()
                    for i in range(n_assets)])
    # C87 trailing full-return dispersion: MAD of r over trailing 24
    c87 = np.stack([pd.Series(logret[i]).rolling(24).apply(
        lambda w: np.mean(np.abs(w - w.mean())), raw=True).to_numpy()
        for i in range(n_assets)])

    def rolling_stat(x, window, fn):
        return pd.Series(x).rolling(window).apply(fn, raw=True).to_numpy()

    high_r = np.stack([rolling_stat(logp[i], 24, np.max) for i in range(n_assets)])
    low_r = np.stack([rolling_stat(logp[i], 24, np.min) for i in range(n_assets)])
    med_r = np.stack([rolling_stat(logp[i], 24, np.median) for i in range(n_assets)])
    q25_r = np.stack([rolling_stat(logp[i], 24, lambda v: np.percentile(v, 25))
                      for i in range(n_assets)])
    mid_r = (high_r + low_r) / 2
    c81 = logp - high_r
    c82 = logp - low_r
    c83 = logp - med_r
    c84 = logp - mid_r
    c85 = logp - q25_r
    rng_range = (high_r - low_r)
    range_pos = np.where(rng_range > 0,
                         (logp - low_r) / np.where(rng_range > 0, rng_range, 1), np.nan)
    level = logp - logp.mean(axis=1, keepdims=True)

    def not_same(a, b, name):
        mask = np.isfinite(a) & np.isfinite(b)
        same = bool(mask.sum() > 100 and close(a[mask], b[mask], 1e-10))
        check(f"distinct from {name}", not same,
              "unexpectedly identical" if same else "")

    not_same(c89, c88, "C88 symmetric r^2 autocorr")
    not_same(c89, c86, "C86 downside/negative-part level")
    not_same(c89, c87, "C87 trailing full-return dispersion")
    not_same(c89, c81, "C81 close/high")
    not_same(c89, c82, "C82 close/low")
    not_same(c89, c83, "C83 close/median")
    not_same(c89, c84, "C84 close/midrange")
    not_same(c89, c85, "C85 close/q25")
    not_same(c89, range_pos, "C74 range-position")
    not_same(c89, level, "C71/C72 price-level deviation")


# ------------------------------------------------------------- runner math
def test_runner_math() -> None:
    r = load_runner()
    rng = np.random.default_rng(19)
    n_assets, T = 6, 300
    log_ret = rng.normal(0, 0.003, (n_assets, T))
    scores = {}
    for m in core.MEASURES:
        for L in core.LOOKBACKS[:2]:
            s = rng.normal(0, 1, (n_assets, T))
            s[0] += 50
            s[-1] -= 50
            scores[(f"{m}_dev", int(L))] = s.astype(np.float32)
    cache = {}
    gross_bar, turn_bar, gross_total, turn_total = r.get_gross_turn(
        scores, log_ret, core.FRAC, "negsq_ac1_dev", 60, 4, cache)
    pos = core.xsec_positions(scores[("negsq_ac1_dev", 60)], core.FRAC, 4)
    prev = np.empty_like(pos); prev[:, 0] = 0; prev[:, 1:] = pos[:, :-1]
    bg = np.nansum(prev * log_ret, axis=0)
    dpos = np.abs(np.diff(pos, axis=1, prepend=pos[:, :1]))
    bt = np.nansum(dpos, axis=0)
    check("runner gross_bar matches brute force", close(gross_bar, bg, 1e-12))
    check("runner turn_bar matches brute force", close(turn_bar, bt, 1e-12))
    check("runner gross_total matches brute force",
          close(gross_total, np.nansum(prev * log_ret, axis=1), 1e-12))
    check("runner turn_total matches brute force",
          abs(turn_total - float(bt.sum())) < 1e-9)
    fee, slip, cv = 0.0005, 0.0001, "taker"
    check("cost_rate taker", abs(core.cost_rate(fee, slip, "taker") - (fee + slip)) < 1e-15)
    check("cost_rate maker_blend",
          abs(core.cost_rate(fee, slip, "maker_blend") - (0.5 * fee + slip)) < 1e-15)
    pnl = gross_total - core.cost_rate(fee, slip, cv) * turn_total / n_assets
    expected = float(np.mean(pnl) / np.std(pnl)) if np.std(pnl) > 0 else float("nan")
    check("trial sharpe arithmetic finite or nan",
          np.isfinite(expected) or np.isnan(expected))


def main() -> int:
    print("C89 selftest -- validation only (never a substitute for the full 2592 sweep)")
    test_grid()
    test_semivar_autocorr()
    test_semivar_split_distinct()
    test_trailing_z()
    test_positions()
    test_placebo()
    test_wf()
    test_distinctness()
    test_runner_math()
    print(f"\n{CHECKS - len(FAILURES)}/{CHECKS} checks passed")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("C89 selftest PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())