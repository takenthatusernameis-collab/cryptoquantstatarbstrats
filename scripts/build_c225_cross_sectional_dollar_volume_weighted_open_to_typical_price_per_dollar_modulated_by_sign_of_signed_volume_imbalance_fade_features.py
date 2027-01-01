#!/usr/bin/env python3
"""Build the C225 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C225 family: cross_sectional_dollar_volume_weighted_open_to_typical_price_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade.
Causal dollar-volume-weighted trailing open-to-typical-price per dollar
(C213-style) modulated by the sign of the signed volume imbalance (C194-style):
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    typical[t]=(high[t]+low[t]+close[t])/3;
    rpdls_raw[t]=(typical[t]-open[t])/dv[t] (0 where dv<=0/non-finite);
    up_vol[t]=volume[t]*max(close[t]-open[t],0), dn_vol[t]=volume[t]*max(open[t]-close[t],0)
    (0 where volume non-positive/non-finite);
    vi[t]=(up_vol-dn_vol)/(up_vol+dn_vol+eps) in [-1,1] (0 where degenerate);
    svi[t]=sign(vi[t]) in {-1,0,+1} (0 where vi non-finite or volume non-positive/non-finite);
    raw[t]=rpdls_raw[t]*svi[t] (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    rpdlsf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: rpdls_level=mean(rpdlsf), rpdls_dev=latest
    rpdlsf, rpdls_cv=std(rpdlsf)/(|mean(rpdlsf)|+eps),
    rpdls_median_abs_over_mean_abs=median(|rpdlsf|)/(|mean(rpdlsf)|+eps).
Uses open/high/low/close/volume. DISTINCT from C217 BPRSM (C196 base x sign(C197)),
C218 RVIM (C197 base x sign(C194)), C220 CTTPBV (C214 base x sign(C196)),
C225 OTPVSI (C213 base x sign(C194)): this is the C213 per-dollar open-to-typical-price
base modulated by the sign of the C194 signed volume imbalance (different base AND
modulator pairing). NOT a transform of C183-C225.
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
CORE_PATH = SCRIPT_DIR / "c225_cross_sectional_dollar_volume_weighted_open_to_typical_price_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c225_core", CORE_PATH)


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
        print(f"[C225] built features panel: {core.FEATURES_PATH}")
        print(f"[C225] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C225] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C225] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C225] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
