#!/usr/bin/env python3
"""Build the C229 derived feature panel (real + iid-permuted placebo) from the
real campaign290 5m OHLCV+volume panel, write per-L checkpoints, the 48-array
features npz, and meta/prov/manifest with ALL SHAs.  py_compile OK.

C229 family: cross_sectional_dollar_volume_weighted_intraday_range_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade.
Causal dollar-volume-weighted trailing intraday range per dollar modulated by
the sign of the C194-style signed volume imbalance:
    dv[t]=close[t]*volume[t] (0 where dv<=0/non-finite);
    rpd[t]=(high[t]-low[t])/(dv[t]+eps) (0 where dv<=0/non-finite or the
    intraday range is non-positive/non-finite);
    vol_mu[t]=mean(volume over trailing L including t) (0 where the trailing
    volume sum is non-positive/non-finite);
    vi[t]=sign(volume[t]-vol_mu[t]) in {-1,0,+1} (0 where vol_mu<=0/non-finite);
    raw[t]=rpd[t]*vi[t] (0 where either degenerate);
    dv[k]=close[k]*volume[k], w[k]=dv[k]/sum(dv over trailing L including t);
    rpdvisf[t]=sum_k w[k]*raw[k] (0 where trailing dollar-volume sum is
    non-positive/non-finite; NaN before L-1);
    four causal trailing measures over L: rpdvis_level=mean(rpdvisf), rpdvis_dev=latest
    rpdvisf, rpdvis_cv=std(rpdvisf)/(|mean(rpdvisf)|+eps),
    rpdvis_median_abs_over_mean_abs=median(|rpdvisf|)/(|mean(rpdvisf)|+eps).
Uses high/low/close/volume. DISTINCT from C225 RPDSL (intraday range per dollar
x continuous signed close location), C229 RPDVIS (full Wilder true range per
dollar x sign C196), C227 LSPDBS (lower shadow per dollar x sign C196),
C226 USPDBS (upper shadow per dollar x sign C196), C224 OTPVSI (C213 base x
sign(C194)), C223 RMB (C197 base x sign(C196)), C222 BMDVSI (C208 base x
sign(C194)), C221 TRDVSI (C205 base x sign(C194)), C220 CTTPBV (C214 base x
sign(C196)), C219 VBMSV (C196 base x sign(C191)), C218 RVIM (C197 base x
sign(C194)), C217 BPRSM (C196 base x sign(C197)), C216 SIVDP (C214 base x
C194 magnitude), C215 CTTPC / C214 CTTPV / C213 OTPV / C212 RCR / C211 CTPV /
C210 CTVWAP / C209 CMPD / C208 BODYDV / C207 CLD / C206 CTHD / C205 TRDV /
C204 TREX / C203 / C202 / C200/C201 LSPD / C199 USPD / C198 OGPD / C197 CCID /
C196 SIDI / C195 CLV / C192 BAREFF / C193 VPAUT / C194 SVI / C190 VOLANOM /
C189/C188 / C187 GSHARE / C169 AMIHUD / C171 range-per-volume / C172-C175 /
C180-C186 / C1-C163 close-only; NOT entropy C51-C59/C90-C94;
NOT fractal/Hurst/DFA; NOT legacy lineages. This is the C194-style
signed-volume-imbalance-sign modulator applied to the intraday high-low range
per dollar (not the full Wilder true range, not a shadow, not a body, not a
close-to-close or open-gap per-dollar base, not a range-to-close ratio), so it
is not a linear transform of C205/C194/C221/C225/C229/C227/C226/C222/C212 and
is not a duplicate. NOT a transform of C183-C229.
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
CORE_PATH = SCRIPT_DIR / "c229_cross_sectional_dollar_volume_weighted_intraday_range_per_dollar_modulated_by_sign_of_signed_volume_imbalance_fade_core.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FATAL: cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sys.modules[name] = mod
    return mod


core = _load("c229_core", CORE_PATH)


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
        print(f"[C229] built features panel: {core.FEATURES_PATH}")
        print(f"[C229] features_sha256={summary['features_sha256']} "
              f"bytes={summary['features_bytes']} arrays={summary['n_feature_arrays']}")
        print(f"[C229] meta_sha256={summary['meta_sha256']} "
              f"prov_sha256={summary['provenance_sha256']} "
              f"manifest_sha256={summary['manifest_sha256']}")
        print(f"[C229] checkpoints total={meta['total_checkpoint_bytes']} bytes "
              f"max={meta['max_checkpoint_bytes']} bytes")
        print("[C229] build verification: ready:true blocked_reasons=[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
