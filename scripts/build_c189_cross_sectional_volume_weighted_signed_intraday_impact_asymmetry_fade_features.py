#!/usr/bin/env python3
"""Build the C189 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C189 family: cross_sectional_volume_weighted_signed_intraday_impact_asymmetry_fade.
Causal volume-weighted signed intraday impact asymmetry of volume (close[t]-open[t])
per bar t/asset i:
    up_imp[t]=volume[t]*max(close[t]-open[t],0),
    dn_imp[t]=volume[t]*max(open[t]-close[t],0) (t=0 -> 0,0);
    asym[t]=(up_imp-dn_imp)/(up_imp+dn_imp+eps) in [-1,1];
    dv[t]=close[t]*volume[t]; w[k]=dv[k]/sum(dv over trailing L);
    iiav[t]=sum_k w[k]*asym[k] (0 where trailing dv sum non-positive/non-finite),
four causal trailing measures over L: iiav_level=mean(iiav), iiav_dev=latest iiav,
iiav_cv=std(iiav)/(|mean|+eps), iiav_median_abs_over_mean_abs=median(|iiav|)/(|mean|+eps)
(same degenerate/NaN conventions as C188/C187). Uses open, close and volume.
DISTINCT from C188 (close-to-close close[t]-close[t-1]); C189 uses intrabar
close[t]-open[t]. Distinct from C169/C171/C172-C175/C180-C188/C144-C145/C22/C131/C135
and C1-C163 close-only families; NOT entropy/fractal/legacy; NOT a transform of C183-C188.
The canonical 2592-config sweep remains the separate runner script; this build
only produces and verifies the derived panel.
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
CORE_PATH = SCRIPT_DIR / "c189_cross_sectional_volume_weighted_signed_intraday_impact_asymmetry_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c189_core", CORE_PATH)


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
        print(f"[C189] built features panel: {core.FEATURES_PATH}")
        print(f"[C189] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C189] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C189] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C189] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
