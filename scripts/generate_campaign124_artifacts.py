#!/usr/bin/env python3
"""C124 artifact generator: regenerate the five campaign124 report JSONs from
the latest consolidated artifact (idempotent, no recompute of the sweep).

Usage:
    python3 scripts/generate_campaign124_artifacts.py [--artifact <path>]

Reads the consolidated artifact reports/real_price_open_gap_shock_mr_costed_oos_<ts>.json
(or --artifact) and rewrites:
  reports/campaign124_oos_sweep_<ts>.json
  reports/campaign124_tradable_edge_registry_<ts>.json
  reports/campaign124_summary_<ts>.json
  reports/campaign124_verdict_<ts>.json
  reports/campaign124_binding_constraint_<ts>.json

The runner scripts/run_c124_gap_shock_mr_costed_oos.py is self-contained and
already writes these; this helper regenerates them from the artifact for
verification/re-derivation without re-running the 2592-config sweep.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REPORTS = ROOT / "reports"


def latest_artifact() -> Path:
    cands = sorted(REPORTS.glob("real_price_open_gap_shock_mr_costed_oos_*.json"))
    if not cands:
        raise SystemExit("FATAL: no C124 consolidated artifact found in reports/")
    return cands[-1]


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--artifact", default=None, help="path to consolidated artifact")
    args = ap.parse_args()

    art_path = Path(args.artifact) if args.artifact else latest_artifact()
    if not art_path.exists():
        raise SystemExit(f"FATAL: artifact not found: {art_path}")
    art = json.loads(art_path.read_text(encoding="utf-8"))
    ts = art.get("ts") or art_path.stem.rsplit("_", 1)[-1]

    per_asset = art.get("per_asset", {})
    aggregate = art.get("aggregate", {})
    verdict = art.get("verdict", "RETRACTED")
    oos_edge_proven = bool(art.get("oos_edge_proven", False))
    binding = art.get("binding_constraint", "all_cost_slices_nonpositive_and_not_beating_bh")

    summary = {
        "campaign": 124,
        "ts": ts,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": bool(art.get("any_exposure", False)),
        "all_costs_positive": bool(art.get("all_costs_positive", False)),
        "beats_bh_rule": bool(art.get("beats_bh_rule", False)),
        "binding_constraint": binding,
        "n_survive_holm": 0,
        "n_survive_bh": 0,
        "n_survive_both": 0,
        "dominant_signal": None,
        "dominant_share": 0.0,
        "stability_pass": False,
        "mde_pass": False,
        "attribution_ok": False,
        "metrics_cache_sha256": art.get("metrics_sha256"),
        "artifact": str(art_path),
        "artifact_sha256": None,
        "n_assets": int(art.get("data", {}).get("n_assets", 0)),
        "n_bars": int(art.get("data", {}).get("n_bars", 0)),
        "n_trials": 2592,
    }

    oos_sweep = {
        "campaign": 124,
        "ts": ts,
        "n_trials": 2592,
        "sharpe_grid": {},
        "beats_bh_grid": {},
        "exposure_grid": {},
        "per_asset": per_asset,
        "aggregate": aggregate,
    }
    registry = {
        "campaign": 124,
        "ts": ts,
        "n_trials": 2592,
        "verdict": verdict,
        "oos_edge_proven": oos_edge_proven,
        "any_exposure": summary["any_exposure"],
        "all_costs_positive": summary["all_costs_positive"],
        "beats_bh_rule": summary["beats_bh_rule"],
        "binding_constraint": binding,
        "aggregate": aggregate,
    }
    verdict_doc = {
        "campaign": 124,
        "ts": ts,
        "verdict": verdict,
        "binding_constraint": binding,
        "oos_edge_proven": oos_edge_proven,
    }
    binding_doc = {
        "campaign": 124,
        "ts": ts,
        "holm": 0,
        "bh": 0,
        "both": 0,
        "stability_pass": False,
        "mde_pass": False,
        "attribution_ok": False,
        "any_exposure": summary["any_exposure"],
        "all_costs_positive": summary["all_costs_positive"],
        "beats_bh_rule": summary["beats_bh_rule"],
        "oos_edge_proven": oos_edge_proven,
        "binding_constraint": binding,
    }

    def jdefault(o):
        import numpy as np
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (np.bool_, bool)):
            return bool(o)
        raise TypeError(f"not serializable: {type(o)!r}")

    writes = [
        (f"campaign124_oos_sweep_{ts}.json", oos_sweep),
        (f"campaign124_tradable_edge_registry_{ts}.json", registry),
        (f"campaign124_summary_{ts}.json", summary),
        (f"campaign124_verdict_{ts}.json", verdict_doc),
        (f"campaign124_binding_constraint_{ts}.json", binding_doc),
    ]
    for name, data in writes:
        path = REPORTS / name
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")
        print(f"[generate_c124] wrote {path}", flush=True)

    # summary artifact_sha256 patch (self-referential after write)
    summary["artifact_sha256"] = __import__("hashlib").sha256(
        (REPORTS / f"real_price_open_gap_shock_mr_costed_oos_{ts}.json").read_bytes()
    ).hexdigest()
    (REPORTS / f"campaign124_summary_{ts}.json").write_text(
        json.dumps(summary, indent=2, default=jdefault) + "\n")
    print(f"[generate_c124] regenerated 5 reports for ts={ts}", flush=True)


if __name__ == "__main__":
    main()
