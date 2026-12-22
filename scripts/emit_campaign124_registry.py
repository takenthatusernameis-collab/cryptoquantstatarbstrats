#!/usr/bin/env python3
"""C124 registry emitter: write the strategy edge registry JSON from the latest
C124 consolidated artifact + metrics cache.

Usage:
    python3 scripts/emit_campaign124_registry.py [--artifact <path>]

Writes reports/strategy_edge_registry_<utc>.json (superseding any prior C124
registry) with campaign, ts, n_trials, edge-rule fields, binding constraint,
per-asset aggregate, and SHA256 of the metrics cache + artifact.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REPORTS = ROOT / "reports"
CACHE_DIR = ROOT / "data" / "cache"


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

    metrics_path = CACHE_DIR / "campaign124_gap_metrics.npz"
    metrics_sha = hashlib.sha256(metrics_path.read_bytes()).hexdigest() if metrics_path.exists() else None
    artifact_sha = hashlib.sha256(art_path.read_bytes()).hexdigest()

    registry = {
        "campaign": 124,
        "ts": ts,
        "emitted_at_utc": datetime.now(timezone.utc).isoformat(),
        "family": "price_open_gap_shock_mr",
        "tool": "scripts/emit_campaign124_registry.py",
        "source_runner": "scripts/run_c124_gap_shock_mr_costed_oos.py",
        "artifact": str(art_path),
        "artifact_sha256": artifact_sha,
        "metrics_cache": str(metrics_path),
        "metrics_cache_sha256": metrics_sha,
        "n_trials": 2592,
        "verdict": art.get("verdict", "RETRACTED"),
        "oos_edge_proven": bool(art.get("oos_edge_proven", False)),
        "any_exposure": bool(art.get("any_exposure", False)),
        "all_costs_positive": bool(art.get("all_costs_positive", False)),
        "beats_bh_rule": bool(art.get("beats_bh_rule", False)),
        "binding_constraint": art.get("binding_constraint", "all_cost_slices_nonpositive_and_not_beating_bh"),
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "real_data_only": True,
        "fabricated_data": False,
        "aggregate": art.get("aggregate", {}),
    }
    out = REPORTS / f"strategy_edge_registry_{ts}.json"
    out.write_text(json.dumps(registry, indent=2) + "\n")
    print(f"[emit_c124] wrote {out}", flush=True)
    print(json.dumps({
        "campaign": 124, "ts": ts, "verdict": registry["verdict"],
        "oos_edge_proven": registry["oos_edge_proven"],
        "binding_constraint": registry["binding_constraint"],
        "artifact_sha256": artifact_sha,
        "metrics_sha256": metrics_sha,
    }, indent=2))


if __name__ == "__main__":
    main()
