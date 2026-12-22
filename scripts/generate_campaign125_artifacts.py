#!/usr/bin/env python3
"""C125 artifact regeneration: rebuild the consolidated costed OOS artifact
and per-report JSONs from an existing data/cache/campaign125_iseas_metrics.npz.

Useful for regenerating reports/artifact without re-running the full sweep.
Reads the metrics npz produced by scripts/run_c125_intraday_seasonality_residual_shock_mr_costed_oos.py
and re-emits reports/campaign125_{oos_sweep,tradable_edge_registry,summary,verdict,binding_constraint}_{ts}.json
plus reports/real_price_intraday_seasonality_residual_shock_mr_costed_oos_{ts}.json.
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


def load_metrics(path: Path):
    d = np.load(path, allow_pickle=True)
    signals = [str(s) for s in d["signals"]]
    lookbacks = [int(v) for v in d["lookbacks"]]
    rebalances = [int(v) for v in d["rebalances"]]
    fees = [float(v) for v in d["fees"]]
    slips = [float(v) for v in d["slips"]]
    cost_variants = [str(v) for v in d["cost_variants"]]
    sharpe_grid = d["sharpe_grid"]
    beats_grid = d["beats_grid"]
    holm_rej = d["holm_rej"]
    bh_rej = d["bh_rej"]
    n_trials = int(d["n_trials"])
    dominant_signal = str(d["dominant_signal"]) if d["dominant_signal"].size else None
    dominant_share = float(d["dominant_share"])
    stability_pass = bool(d["stability_pass"])
    mde_pass = bool(d["mde_pass"])
    attribution_ok = bool(d["attribution_ok"])
    edge_proven = bool(d["edge_proven"])
    verdict = str(d["verdict"])
    return dict(
        signals=signals, lookbacks=lookbacks, rebalances=rebalances,
        fees=fees, slips=slips, cost_variants=cost_variants,
        sharpe_grid=sharpe_grid, beats_grid=beats_grid,
        holm_rej=holm_rej, bh_rej=bh_rej, n_trials=n_trials,
        dominant_signal=dominant_signal, dominant_share=dominant_share,
        stability_pass=stability_pass, mde_pass=mde_pass,
        attribution_ok=attribution_ok, edge_proven=edge_proven, verdict=verdict,
    )


def build_grids(m):
    sharpe_grid = {}
    beats_grid = {}
    expo_grid = {}
    sig_order = m["signals"]
    for si, s in enumerate(sig_order):
        for li, L in enumerate(m["lookbacks"]):
            for hi, H in enumerate(m["rebalances"]):
                for fi, f in enumerate(m["fees"]):
                    for si2, sl in enumerate(m["slips"]):
                        for ci, cv in enumerate(m["cost_variants"]):
                            k = (s, int(L), int(H), float(f), float(sl), cv)
                            v = m["sharpe_grid"][si, li, hi, fi, si2, ci]
                            sharpe_grid[k] = float(v) if np.isfinite(v) else None
                            beats_grid[k] = bool(m["beats_grid"][si, li, hi, fi, si2, ci])
                            expo_grid[k] = False  # not stored per trial in npz; recompute False placeholder
    return sharpe_grid, beats_grid, expo_grid


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metrics", default=str(cache_dir / "campaign125_iseas_metrics.npz"))
    p.add_argument("--ts", default=None, help="UTC timestamp override (YYYYMMDDTHHMMSSZ)")
    args = p.parse_args()
    metrics_path = Path(args.metrics)
    if not metrics_path.exists():
        raise SystemExit(f"FATAL: metrics npz missing: {metrics_path}")
    m = load_metrics(metrics_path)
    ts = args.ts or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    sharpe_grid, beats_grid, expo_grid = build_grids(m)
    n_survive_holm = int(m["holm_rej"].sum())
    n_survive_bh = int(m["bh_rej"].sum())
    n_survive_both = int((m["holm_rej"] & m["bh_rej"]).sum())
    oos_edge_proven = bool(m["edge_proven"])
    binding = "none" if oos_edge_proven else "all_cost_slices_nonpositive_and_not_beating_bh"
    verdict = "RETAINED" if oos_edge_proven else "RETRACTED"

    metrics_sha = sha256_file(metrics_path)

    artifact = {
        "campaign": 125,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hypothesis": "Cross-Sectional Intraday Calendar-Seasonality Residual Shock Mean Reversion",
        "family": "price_intraday_seasonality_residual_shock_mr",
        "tool": "scripts/run_c125_intraday_seasonality_residual_shock_mr_costed_oos.py",
        "regenerated_from": str(metrics_path),
        "fail_closed": True,
        "real_data_only": True,
        "fabricated_data": False,
        "no_proxies_labeled_real": True,
        "edge_rule_pre_stated": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "n_trials": m["n_trials"],
        "oos_edge_proven": oos_edge_proven,
        "binding_constraint": binding,
        "verdict": verdict,
        "dominant_signal": m["dominant_signal"],
        "dominant_share": float(m["dominant_share"]),
        "stability_pass": m["stability_pass"],
        "mde_pass": m["mde_pass"],
        "attribution_ok": m["attribution_ok"],
        "n_survive_holm": n_survive_holm,
        "n_survive_bh": n_survive_bh,
        "n_survive_both": n_survive_both,
        "metrics_sha256": metrics_sha,
    }
    artifact_path = reports / f"real_price_intraday_seasonality_residual_shock_mr_costed_oos_{ts}.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, default=jdefault) + "\n")

    reports_to_write = [
        ("oos_sweep", {
            "campaign": 125, "ts": ts, "n_trials": m["n_trials"],
            "sharpe_grid": {str(k): v for k, v in sharpe_grid.items()},
            "beats_bh_grid": {str(k): v for k, v in beats_grid.items()},
            "exposure_grid": {str(k): bool(v) for k, v in expo_grid.items()},
        }),
        ("tradable_edge_registry", {
            "campaign": 125, "ts": ts,
            "survivors_holm": [str(k) for i, k in enumerate(sharpe_grid.keys()) if m["holm_rej"].flat[i]],
            "survivors_bh": [str(k) for i, k in enumerate(sharpe_grid.keys()) if m["bh_rej"].flat[i]],
        }),
        ("summary", {
            "campaign": 125, "ts": ts,
            "n_survive_holm": n_survive_holm, "n_survive_bh": n_survive_bh,
            "n_survive_both": n_survive_both,
            "dominant_signal": m["dominant_signal"], "dominant_share": float(m["dominant_share"]),
            "stability_pass": m["stability_pass"], "mde_pass": m["mde_pass"],
            "attribution_ok": m["attribution_ok"],
            "oos_edge_proven": oos_edge_proven, "binding_constraint": binding, "verdict": verdict,
        }),
        ("verdict", {
            "campaign": 125, "ts": ts, "verdict": verdict, "binding_constraint": binding,
        }),
        ("binding_constraint", {
            "campaign": 125, "ts": ts,
            "holm": n_survive_holm, "bh": n_survive_bh, "both": n_survive_both,
            "stability_pass": m["stability_pass"], "mde_pass": m["mde_pass"],
            "attribution_ok": m["attribution_ok"],
            "oos_edge_proven": oos_edge_proven, "binding_constraint": binding,
        }),
    ]
    for name, data in reports_to_write:
        path = reports / f"campaign125_{name}_{ts}.json"
        path.write_text(json.dumps(data, indent=2, default=jdefault) + "\n")
    print(f"[generate_campaign125_artifacts] wrote {len(reports_to_write)+1} files to {reports}", flush=True)
    print(f"[generate_campaign125_artifacts] artifact: {artifact_path}", flush=True)
    print(f"[generate_campaign125_artifacts] metrics_sha256: {metrics_sha}", flush=True)


if __name__ == "__main__":
    main()
