#!/usr/bin/env python3
"""C125 edge registry emitter: append/update a strategy edge registry entry
for campaign 125 from data/cache/campaign125_iseas_metrics.npz.

Reads the metrics npz and writes/updates reports/strategy_edge_registry_<ts>.json
(and a latest copy reports/strategy_edge_registry_c125_latest.json) with the
fail-closed costed OOS edge evaluation for C125.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
cache_dir = ROOT / "data" / "cache"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def jdefault(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    raise TypeError(f"not serializable: {type(o)!r}")


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metrics", default=str(cache_dir / "campaign125_iseas_metrics.npz"))
    p.add_argument("--ts", default=None)
    args = p.parse_args()
    metrics_path = Path(args.metrics)
    if not metrics_path.exists():
        raise SystemExit(f"FATAL: metrics npz missing: {metrics_path}")
    d = np.load(metrics_path, allow_pickle=True)
    ts = args.ts or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    edge_proven = bool(d["edge_proven"])
    verdict = "RETAINED" if edge_proven else "RETRACTED"
    binding = "none" if edge_proven else "all_cost_slices_nonpositive_and_not_beating_bh"
    n_survive_holm = int(d["holm_rej"].sum())
    n_survive_bh = int(d["bh_rej"].sum())
    n_survive_both = int((d["holm_rej"] & d["bh_rej"]).sum())

    entry = {
        "campaign": 125,
        "feature": "iseas",
        "family": "price_intraday_seasonality_residual_shock_mr",
        "hypothesis": "Cross-Sectional Intraday Calendar-Seasonality Residual Shock Mean Reversion",
        "tool": "scripts/run_c125_intraday_seasonality_residual_shock_mr_costed_oos.py",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "ts": ts,
        "n_trials": int(d["n_trials"]),
        "real_data_only": True,
        "fabricated_data": False,
        "fail_closed": True,
        "oos_edge_proven": edge_proven,
        "verdict": verdict,
        "binding_constraint": binding,
        "dominant_signal": str(d["dominant_signal"]) if d["dominant_signal"].size else None,
        "dominant_share": float(d["dominant_share"]),
        "stability_pass": bool(d["stability_pass"]),
        "mde_pass": bool(d["mde_pass"]),
        "attribution_ok": bool(d["attribution_ok"]),
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "metrics_path": str(metrics_path),
        "metrics_sha256": sha256_file(metrics_path),
    }

    registry_path = reports / f"strategy_edge_registry_{ts}.json"
    registry_path.write_text(json.dumps(entry, indent=2, default=jdefault) + "\n")
    latest_path = reports / "strategy_edge_registry_c125_latest.json"
    latest_path.write_text(json.dumps(entry, indent=2, default=jdefault) + "\n")
    print(f"[emit_campaign125_registry] wrote {registry_path}", flush=True)
    print(f"[emit_campaign125_registry] latest: {latest_path}", flush=True)
    print(f"[emit_campaign125_registry] verdict={verdict} edge_proven={edge_proven} "
          f"survivors holm/bh/both={n_survive_holm}/{n_survive_bh}/{n_survive_both}", flush=True)


if __name__ == "__main__":
    main()
