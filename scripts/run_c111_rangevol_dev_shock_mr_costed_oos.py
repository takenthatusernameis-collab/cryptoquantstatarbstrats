#!/usr/bin/env python3
"""LEGACY C111 RUNNER - DO NOT USE FOR C111.

This shim replaces the old scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py,
which ran the OHLC Parkinson/Garman-Klass range-volatility family on the legacy
data/cache/campaign290_ohlcv.pkl panel (10 x 26208 bars, WF 720/168/168) and was
retracted (legacy_c111_*, 2026-12-22).  It fails closed so it can never be
mistaken for the current C111 toolset.

The real C111 must be a genuinely NEW close-only family written fresh on the real
10 x 315648 campaign70_tailrisk_5m panel (WF 12/3/3, ZLB=2016, full literal
2592-config costed OOS sweep).  See scripts/C111_START_HERE.md.
"""
import sys

print(
    "LEGACY C111 RUNNER - DO NOT USE FOR C111. "
    "The old OHLC/campaign290/WF-720-168-168 artifact is retracted. "
    "Write the new close-only C111 toolset per scripts/C111_START_HERE.md "
    "and run the full literal 2592-config sweep on data/cache/campaign70_tailrisk_5m.",
    file=sys.stderr,
)
sys.exit(2)