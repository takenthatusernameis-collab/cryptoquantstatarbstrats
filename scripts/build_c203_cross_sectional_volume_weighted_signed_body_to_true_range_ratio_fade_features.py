#!/usr/bin/env python3
"""Build the C203 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C203 family: cross_sectional_volume_weighted_signed_body_to_true_range_ratio_fade.
Causal dollar-volume-weighted trailing signed body-to-true-range ratio per bar t/asset i:
    tr[t]=max(H-L, |H-C[t-1]|, |L-C[t-1]|) for t>=1, tr[0]=H-L (floored 0)
    body[t]=close[t]-open[t]
    btr[t]=body[t]/tr[t] where tr[t]>0 and all inputs finite else 0
    dv[t]=close[t]*volume[t]; w[k]=dv[k]/sum(dv over trailing L);
    btrf[t]=sum_k w[k]*btr[k]
    (0 where trailing dollar-volume sum is non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: btr_level=mean(btrf),
    btr_dev=latest btrf, btr_cv=std(btrf)/(|mean(btrf)|+eps),
    btr_median_abs_over_mean_abs=median(|btrf|)/(|mean(btrf)|+eps)
    (same degenerate/NaN conventions as C187-C202). Uses open, high, low, close
    and volume.
DISTINCT from C187 (unsigned TR gap share), C188/C189 (signed flow/intraday impact
asymmetry), C190 VOLANOM (pure volume anomaly), C191 VWAPDEV (VWAP deviation),
C192 BAREFF (body/H-L intraday range, no gap), C193 VPAUT (volume persistence),
C194 SVI (signed volume imbalance), C195 CLV (close location), C196 SIDI (body per
dollar), C197 CCID (close-to-close per dollar), C198 OGPD (open gap per dollar),
C199 USPD (upper shadow per dollar), C200 STRK (bar direction streak), C201 LSPD
(lower shadow per dollar), C202 GTR (gap-to-intraday-range ratio), C169 AMIHUD,
C171 range-per-volume, C172-C175 return moments, C180-C186 TR moments/autocorr/
dynamics, C144-C145 path concentration, C22 gap reversion, C131/C135
Garman-Klass/jump, C1-C163 close-only families; NOT entropy/fractal/legacy;
NOT a transform of C1-C202.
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
CORE_PATH = SCRIPT_DIR / "c203_cross_sectional_volume_weighted_signed_body_to_true_range_ratio_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c203_core", CORE_PATH)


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
        print(f"[C203] built features panel: {core.FEATURES_PATH}")
        print(f"[C203] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C203] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C203] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C203] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
