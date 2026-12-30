#!/usr/bin/env python3
"""C168 preflight: fail-closed verification of the real tpvp derived feature
panel (real + placebo) and all checkpoints/meta/prov/manifest before the C168
runner sweeps the pre-registered 2592-config costed OOS grid.

Exit 0 iff ready:true with blocked_reasons==[].
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CORE_PATH = SCRIPT_DIR / "c168_cross_sectional_trailing_typical_price_vwap_deviation_shock_mean_reversion_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("c168_core", CORE_PATH)


def main() -> int:
    ready, blockers, info = core.verify_outputs(deep=True)
    out = {
        "campaign": 168,
        "ready": bool(ready),
        "blocked_reasons": blockers,
        "info": info,
    }
    print(json.dumps(out, indent=2, default=core.jdefault))
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
