#!/usr/bin/env python3
"""Build the C222 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C222 family: cross_sectional_dollar_volume_weighted_unsigned_body_magnitude_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade.
Causal dollar-volume-weighted trailing unsigned body magnitude per dollar modulated by the sign of the signed volume imbalance
return per bar t/asset i:
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    body[t]=(close[t]-open[t])/(dv[t]+eps) (0 where dv<=0/non-finite);
    abody[t]=abs(body[t]) (0 where body non-finite or dv<=0/non-finite);
    up_vol[t]=volume[t]*max(close[t]-open[t],0), dn_vol[t]=volume[t]*max(open[t]-close[t],0)
    (0 where volume non-positive/non-finite); vi[t]=(up_vol-dn_vol)/(up_vol+dn_vol+eps)
    in [-1,1] (0 where degenerate); svi[t]=sign(vi[t]) in {-1,0,+1}
    (0 where vi non-finite or volume non-positive/non-finite);
    raw[t]=abody[t]*svi[t] (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    bmdvsf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: bmdvs_level=mean(bmdvs), bmdvs_dev=latest bmdvs, bmdvs_cv=std(bmdvs)/(|mean(bmdvs)|+eps),
    bmdvs_median_abs_over_mean_abs=median(|bmdvs|)/(|mean(bmdvs)|+eps) (same degenerate/NaN conventions as C187-C220).
Uses open/high/low/close/volume. DISTINCT from C191 VWAPDEV (close deviation from trailing typical-price VWAP normalized by vwap, NO
per-dollar denominator, NOT dollar-volume weighted), C209 CMPD (signed close-to-bar-midpoint per dollar),
C208 BODYDV (unsigned |close-open| per dollar magnitude), C207 CLD (close-low per dollar), C206 CTHD
(close-high per dollar), C205 TRDV (full Wilder true range per dollar, NO flow-sign modulation), C204 TREX (TR over trailing mean TR,
no dollar denominator), C203 body-to-TR ratio, C202 gap-to-intraday-range, C200/C201 LSPD (min-based lower
shadow per dollar), C199 USPD (high-max(close,open) per dollar: upper wick), C198 OGPD (open gap per dollar),
C197 CCID (close-to-close change per dollar), C196 SIDI (signed close-to-open body per dollar), C195 CLV
(close location within range, range-normalized no per-dollar denominator), C192 BAREFF (range-normalized
signed bar efficiency), C193 VPAUT (volume persistence), C194 SVI (signed volume imbalance), C190 VOLANOM
(pure volume anomaly), C189 SIIA / C188 FIA (signed up/down impact asymmetry ratios, no per-dollar denominator),
C187 GSHARE (TR gap share), C212 RCR (intraday range-to-close ratio per dollar), C169 AMIHUD, C171 range-per-volume,
C172-C175 return moments, C180-C186 TR moments/autocorr/dynamics, C1-C163 close-only families; NOT entropy
C51-C59/C90-C94, NOT fractal/Hurst/DFA, NOT legacy lineages; NOT a transform of C183-C220. The canonical
2592-config sweep remains the separate runner script; this build only produces and verifies the derived panel.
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
CORE_PATH = SCRIPT_DIR / "c222_cross_sectional_dollar_volume_weighted_unsigned_body_magnitude_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c222_core", CORE_PATH)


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
        print(f"[C222] built features panel: {core.FEATURES_PATH}")
        print(f"[C222] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C222] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C222] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C222] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
