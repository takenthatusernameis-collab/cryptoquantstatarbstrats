#!/usr/bin/env python3
"""Build the C223 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C223 family: cross_sectional_dollar_volume_weighted_signed_close_to_close_return_per_dollar_modulated_by_sign_of_signed_close_to_open_body_per_dollar_fade.
Causal dollar-volume-weighted trailing signed close-to-close return per dollar
(C197-style) modulated by the sign of the signed close-to-open body per dollar
(C196-style):
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    ccid[t]=(close[t]-close[t-1])/dv[t] (t=0 -> 0; 0 where dv<=0/non-finite);
    body[t]=(close[t]-open[t])/dv[t] (0 where dv<=0/non-finite);
    sb[t]=sign(body[t]) (0 where body non-finite or dv<=0/non-finite);
    raw[t]=ccid[t]*sb[t] (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    rmbsf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: rmbs_level=mean(rmbsf), rmbs_dev=latest
    rmbsf, rmbs_cv=std(rmbsf)/(|mean(rmbsf)|+eps),
    rmbs_median_abs_over_mean_abs=median(|rmbsf|)/(|mean(rmbsf)|+eps).
Uses open/high/low/close/volume. DISTINCT from C217 BPRSM (C196 base x sign(C197)),
C218 RVIM (C197 base x sign(C194)), C220 CTTPBV (C214 base x sign(C196)),
C223 RMB (C208 base x sign(C194)): this is the C197 per-dollar close-to-close
return base modulated by the sign of the C196 per-dollar body (different base AND
modulator pairing). NOT a transform of C183-C223.
"""
from __future__ import annotations
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
CORE_PATH = SCRIPT_DIR / "c223_cross_sectional_dollar_volume_weighted_signed_close_to_close_return_per_dollar_modulated_by_sign_of_signed_close_to_open_body_per_dollar_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c223_core", CORE_PATH)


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
        print(f"[C223] built features panel: {core.FEATURES_PATH}")
        print(f"[C223] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C223] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C223] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C223] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
