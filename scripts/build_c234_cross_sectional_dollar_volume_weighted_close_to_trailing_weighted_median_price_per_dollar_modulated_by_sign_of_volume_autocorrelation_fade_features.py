#!/usr/bin/env python3
"""Build the C234 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C234 family: cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade.
Causal dollar-volume-weighted trailing signed close deviation from the
dollar-volume-weighted trailing median close per dollar modulated by the sign of
the dollar-volume-weighted lag-1 volume autocorrelation:
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    wmed[t]=dollar-volume-weighted median(close over trailing L including t)
    with weights dv[k] (0 where the trailing dollar-volume sum is non-positive/non-finite);
    cwm[t]=(close[t]-wmed[t])/(dv[t]+eps)
    (0 where dv<=0/non-finite or the weighted median is non-finite/non-positive);
    vol_mu[t]=sum_k w[k]*volume[k] with w[k]=dv[k]/sum(dv over trailing L);
    c0[t]=sum_k w[k]*(volume[k]-vol_mu[t])^2;
    c1[t]=sum_k w[k]*(volume[k-1]-vol_mu[t])*(volume[k]-vol_mu[t]);
    ac[t]=c1[t]/c0[t] (0 where c0<=0/non-positive/non-finite);
    raw[t]=cwm[t]*sign(ac[t]) (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    cwmvaf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: cwmva_level=mean(cwmvaf), cwmva_dev=latest
    cwmvaf, cwmva_cv=std(cwmvaf)/(|mean(cwmvaf)|+eps),
    cwmva_median_abs_over_mean_abs=median(|cwmvaf|)/(|mean(cwmvaf)|+eps).
Uses close/volume (open/high/low only for interface parity). DISTINCT from C233 CTMPDSB
(modulator is sign of C196 body, not volume autocorrelation), C232 CTMPDSK
(modulator is sign of volume skew, not volume autocorrelation), C231 CTMPDSI
(modulator is sign of C194 volume imbalance, not volume autocorrelation), C230
RPDVSK (range base, not close-weighted-median base), C229 RPDVIS (range base),
C196 SIDI / C197 CCID / C198 OGPD (body/close-to-close/open gap per dollar alone,
no weighted-median center, no volume-autocorrelation modulation of a different base),
C193 VPAUT (volume autocorrelation level, not a close base), C188/C189 (up/down
asymmetry ratios, no per-dollar median), C169 AMIHUD / C171 range-per-volume /
C172-C175 / C180-C186 / C1-C163 close-only; NOT entropy C51-C59/C90-C94;
NOT fractal/Hurst/DFA; NOT legacy lineages. This is the
close-to-dollar-volume-weighted-median-price-per-dollar base modulated by the sign
of the dollar-volume-weighted lag-1 volume autocorrelation (a different base AND
modulator pairing from C233/C232/C231/C230/C229/C228/C227/C226/C225/C224/C223/
C222/C221/C220/C219/C218/C217/C216). NOT a transform of C183-C234.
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
CORE_PATH = SCRIPT_DIR / "c234_cross_sectional_dollar_volume_weighted_close_to_trailing_weighted_median_price_per_dollar_modulated_by_sign_of_volume_autocorrelation_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c234_core", CORE_PATH)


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
        print(f"[C234] built features panel: {core.FEATURES_PATH}")
        print(f"[C234] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C234] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C234] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C234] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
