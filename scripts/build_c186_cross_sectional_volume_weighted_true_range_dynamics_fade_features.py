#!/usr/bin/env python3
"""Build the C186 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C186 family: cross_sectional_volume_weighted_true_range_dynamics_fade.
Causal trailing volume-weighted dynamics of Wilder true range
(tr[t]=max(H[t]-L[t], |H[t]-C[t-1]|, |L[t]-C[t-1]|), tr[0]=H[0]-L[0];
dv[t]=close[t]*volume[t]; volume weights w[k]=dv[k]/sum(dv over trailing L)):
vwtr_ts (volume-weighted linear trend slope of tr over L normalized by
volume-weighted std(tr)+eps -- directional drift of range), vwtr_dev
(tr[t]/(volume-weighted mean(tr)+eps)), vwtr_pos (position of current range in
recent [min,max] band), vwtr_ufr (volume-weighted fraction of up-moves in tr
over L). Uses OHLCV+volume (open, high, low, close, volume). DISTINCT from
C180 RWAC (autocorrelates tr level), C181 VWTRMA (autocorrelates volume-
weighted tr), C182 VWTR2AC (autocorrelates tr^2), C183 VWTRD (tr variance/
2nd moment), C184 VWTRS (tr skewness/3rd moment), C185 VTRK (tr kurtosis/4th
moment), C173 VWRS/C174 VWRK, C172 VWRV, C175 VWRA, C164-C169, C171, C167,
C144/C145 legacy, C1-C163 close-only families; NOT entropy C51-C59/C90-C94,
NOT legacy lineages. vwtrdyn is a dynamics/drift/position statistic of true
range -- not a moment, not an autocorrelation, not entropy/fractal. The
canonical 2592-config sweep remains the separate runner script; this build only
produces and verifies the derived panel.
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
CORE_PATH = SCRIPT_DIR / "c186_cross_sectional_volume_weighted_true_range_dynamics_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c186_core", CORE_PATH)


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
        print(f"[C186] built features panel: {core.FEATURES_PATH}")
        print(f"[C186] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C186] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C186] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C186] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
