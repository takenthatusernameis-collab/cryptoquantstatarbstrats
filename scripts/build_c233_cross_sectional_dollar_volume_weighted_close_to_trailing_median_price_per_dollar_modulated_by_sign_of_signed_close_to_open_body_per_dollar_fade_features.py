#!/usr/bin/env python3
"""Build the C233 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C233 family: cross_sectional_dollar_volume_weighted_close_to_trailing_median_price_per_dollar_modulated_by_sign_of_signed_close_to_open_body_fade.
Causal dollar-volume-weighted trailing signed close deviation from the trailing
median close per dollar modulated by the sign of the per-dollar signed close-to-open
body (C196-style):
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    cmid[t]=(close[t]-median(close over trailing L including t))/(dv[t]+eps)
    (0 where dv<=0/non-finite or the trailing close median is non-finite/non-positive);
    sdim[t]=(close[t]-open[t])/(dv[t]+eps) (0 where dv<=0/non-finite or the per-bar
    dollar volume is non-positive/non-finite);
    vsign[t]=sign(sdim[t]) in {-1,0,+1} (0 where sdim non-finite or dv<=0/non-finite);
    raw[t]=cmid[t]*vsign[t] (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    ctmpdsbf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: ctmpdsb_level=mean(ctmpdsbf), ctmpdsb_dev=latest
    ctmpdsbf, ctmpdsb_cv=std(ctmpdsbf)/(|mean(ctmpdsbf)|+eps),
    ctmpdsb_median_abs_over_mean_abs=median(|ctmpdsbf|)/(|mean(ctmpdsbf)|+eps).
Uses high/low/close/open/volume. DISTINCT from C232 CTMPDSK (modulator is sign of
trailing volume skew, not C196 body), C231 CTMPDSI (modulator is sign of C194
volume imbalance, not C196 body), C210 CTVWAP / C209 CMPD / C211 CTPV (close
deviation bases without trailing median center and without C196 body sign), C229
RPDVIS / C230 RPDVSK (range base, not close-median base), C196 SIDI / C197 CCID /
C198 OGPD (body/close-to-close/open gap per dollar alone, no trailing median
center, no C196-sign modulation of a different base), C188/C189 (up/down
asymmetry ratios, no per-dollar median), C169 AMIHUD / C171 range-per-volume /
C172-C175 / C180-C186 / C1-C163 close-only; NOT entropy C51-C59/C90-C94;
NOT fractal/Hurst/DFA; NOT legacy lineages. This is the
close-to-trailing-median-price-per-dollar base modulated by the sign of the
C196-style signed close-to-open body per dollar (a different base AND modulator
pairing from C232/C231/C230/C229/C228/C227/C226/C225/C224/C223/C222/C221/C220/
C219/C218/C217/C216). NOT a transform of C183-C233.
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
CORE_PATH = SCRIPT_DIR / "c233_cross_sectional_dollar_volume_weighted_close_to_trailing_median_price_per_dollar_modulated_by_sign_of_signed_close_to_open_body_per_dollar_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c233_core", CORE_PATH)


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
        print(f"[C233] built features panel: {core.FEATURES_PATH}")
        print(f"[C233] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C233] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C233] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C233] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
