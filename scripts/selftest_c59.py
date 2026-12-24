#!/usr/bin/env python3
"""C59 selftest: pre-registered grid arithmetic and core feature/scoring math
on a synthetic panel. Writes no campaign artifacts. Validation only -- never
campaign progress and never a substitute for the full literal sweep."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "run_c59_hurst_xsec_oos.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("c59_runner", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    m = _load_runner()

    expected = (len(m.SIGNALS) * len(m.LOOKBACKS) * len(m.REBALANCES)
                * len(m.FEES) * len(m.SLIPS) * len(m.COST_VARIANTS))
    assert expected == 2592 == m.N_TRIALS, (expected, m.N_TRIALS)

    combos = {(s, L, H, f, sl, cv)
              for s in m.SIGNALS
              for L in m.LOOKBACKS
              for H in m.REBALANCES
              for f in m.FEES
              for sl in m.SLIPS
              for cv in m.COST_VARIANTS}
    assert len(combos) == 2592

    rng = np.random.default_rng(20261459)
    n_assets, T = 4, 4000
    r = rng.normal(0.0, 0.0025, size=(n_assets, T))
    r[:, 1:] += 0.15 * r[:, :-1]
    bucket = (np.arange(T) // 300) % (7 * 288)

    underlying = {
        "real": {k: r.copy() for k in m.MEASURE_KEYS},
        "placebo": {k: np.roll(r, 1, axis=1) for k in m.MEASURE_KEYS},
    }
    scores = m.build_scores(underlying, bucket)
    assert len(scores) == len(m.SIGNALS) * len(m.LOOKBACKS)
    for key, v in scores.items():
        assert v.shape == (n_assets, T), (key, v.shape)
        assert np.isfinite(v).any(), key

    pos = m.xsec_positions(scores[("hurst_bs4_dev", 60)], m.FRAC, 4)
    assert pos.shape == (n_assets, T)
    assert np.isfinite(pos).all()

    scores2 = m.build_scores(underlying, bucket)
    for key in scores:
        assert np.array_equal(scores[key], scores2[key], equal_nan=True), key

    print("C59 SELFTEST OK: 2592-config grid, 48 score panels, positions, determinism")
    return 0


if __name__ == "__main__":
    sys.exit(main())