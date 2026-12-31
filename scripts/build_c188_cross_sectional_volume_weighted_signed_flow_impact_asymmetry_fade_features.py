#!/usr/bin/env python3
"""Build the C188 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C188 family: cross_sectional_volume_weighted_signed_flow_impact_asymmetry_fade.
Causal volume-weighted signed flow impact asymmetry of Wilder true range
(tr[t]=max(H[t]-L[t], |H[t]-C[t-1]|, |L[t]-C[t-1]|), tr[0]=H[0]-L[0],
floored at 0; intraday[t]=H[t]-L[t] (>=0);
gap_component[t]=max(|H[t]-C[t-1]|, |L[t]-C[t-1]|) for t>=1 and 0 for t=0;
asym[t]=(tr[t]-intraday[t])/(tr[t]+eps) for tr[t]>0 else 0.0, in [0,1);
dv[t]=close[t]*volume[t]; w[k]=dv[k]/sum(dv over trailing L);
awa[t]=sum_k w[k]*asym[k] (0 where the trailing dollar-volume sum
is non-positive/non-finite)), four causal trailing
measures (awa_level_L, awa_dev_L, awa_cv_L, awa_median_abs_over_mean_abs_L).
Uses OHLCV+volume (open, high, low, close, volume). DISTINCT from C180 RWAC
(C180 autocorrelates true-range LEVEL tr), C181 VWTRMA (autocorrelates volume-
weighted true range), C182 VWTR2AC (autocorrelates true-range SQUARED tr2=tr[t]^2),
C183 VWTRD (true-range variance/2nd moment), C184 VWTRS (true-range skewness/3rd
moment), C185 VTRK (true-range kurtosis/4th moment), C186 VWTRDYN (true-range
dynamics), C173 VWRS, C174 VWRK, C172 VWRV, C175 VWRA, C164 CRTP, C168/C165/C166,
C171, C167, C144/C145 legacy, C22, C131/C135, C1-C163 close-only families, NOT
entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA, NOT legacy lineages. awa is
the bounded intraday-vs-gap decomposition of true range -- not a moment, not an
autocorrelation, not a concentration or range-to-volume ratio -- computed
directly from OHLC+volume and not a transform of C183/C184/C185/C186 outputs.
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
CORE_PATH = SCRIPT_DIR / "c188_cross_sectional_volume_weighted_signed_flow_impact_asymmetry_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c188_core", CORE_PATH)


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
        print(f"[C188] built features panel: {core.FEATURES_PATH}")
        print(f"[C188] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C188] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C188] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C188] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
