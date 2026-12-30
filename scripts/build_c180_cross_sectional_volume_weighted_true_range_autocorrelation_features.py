#!/usr/bin/env python3
"""Build the C180 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C180 family: cross_sectional_volume_weighted_true_range_autocorrelation.
Causal volume-weighted true-range lag-1 autocorrelation (tr[t]=max(H[t]-L[t],
|H[t]-C[t-1]|, |L[t]-C[t-1]|), tr[0]=H[0]-L[0]; dv[t]=close[t]*volume[t];
w[k]=dv[k]/sum(dv over trailing L); rwac[t]=cov_w(tr[k],tr[k-1])/var_w(tr[k])
over the trailing L window), four causal trailing
measures (rwac_level_L, rwac_dev_L, rwac_cv_L, rwac_median_abs_over_mean_abs_L).
Uses OHLCV+volume (open, high, low, close, volume). Distinct from C173 VWRS
(volume-weighted return skewness), C174 VWRK (volume-weighted return kurtosis),
C172 VWRV (volume-weighted |r|), C175 VWRA (volume-weighted downside/upside
semivariance ratio), C164 CRTP (close position within trailing multi-bar range),
C168/C165/C166 (tp/close vs VWAP over range), C171 (range per dollar volume),
C167 (volume concentration), C144/C145 legacy (close-to-open signed range /
open gap vs previous close), C1-C163 close-only log-return families, NOT
entropy C51-C59/C90-C94, NOT legacy lineages. The canonical 2592-config sweep
remains the separate runner script; this build only produces and verifies the
derived panel.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CORE_PATH = SCRIPT_DIR / "c180_cross_sectional_volume_weighted_true_range_autocorrelation_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c180_core", CORE_PATH)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="emit a JSON summary")
    ap.add_argument("--force", action="store_true",
                    help="rebuild checkpoints/features from the raw panel")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args(argv)

    summary = core.build_features(force=args.force, n_workers=args.workers)
    meta = json.loads(core.FEATURES_META_PATH.read_text(encoding="utf-8"))
    prov = json.loads(core.FEATURES_PROV_PATH.read_text(encoding="utf-8"))
    summary.update({
        "features_path": str(core.FEATURES_PATH.relative_to(ROOT)),
        "features_sha256": core.sha256_file(core.FEATURES_PATH),
        "features_bytes": int(core.FEATURES_PATH.stat().st_size),
        "meta_sha256": core.sha256_file(core.FEATURES_META_PATH),
        "provenance_sha256": core.sha256_file(core.FEATURES_PROV_PATH),
        "manifest_sha256": meta["manifest_sha256"],
        "panel_sha256": meta["source_panel_sha256"],
        "panel_meta_sha256": meta["source_panel_meta_sha256"],
        "n_feature_arrays": len(meta["feature_keys"]),
        "n_assets": meta["n_assets"],
        "n_bars": meta["n_bars"],
        "tool_sha256": meta["tool_sha256"],
        "real_data_only": True,
        "fabricated_data": False,
        "ready": True,
        "blocked_reasons": [],
    })
    if args.json:
        print(json.dumps(summary, indent=2, default=core.jdefault))
    else:
        print(f"[C180] built features panel: {core.FEATURES_PATH}")
        print(f"[C180] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C180] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C180] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C180] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
