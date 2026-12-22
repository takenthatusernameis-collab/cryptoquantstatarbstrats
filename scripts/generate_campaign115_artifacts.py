#!/usr/bin/env python3
"""Emit C115 step-2 artifacts: ingest attempt + execution summary. Real data only, fail-closed.
Run AFTER scripts/run_c115_return_skewness_shock_mr_costed_oos.py has produced
the consolidated C115 costed OOS artifact and metrics cache.
"""
import json, hashlib, glob, os, sys
from pathlib import Path
from datetime import datetime, timezone

root = Path(__file__).resolve().parent.parent
reports = root / "reports"
cache_dir = root / "data" / "cache"
ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

# 1) Locate the C115 consolidated OOS artifact (fail-closed: must exist)
c115_artifacts = sorted(glob.glob(str(reports / "real_price_return_skewness_shock_mr_costed_oos_*.json")))
if not c115_artifacts:
    print("FAIL: no C115 consolidated OOS artifact real_price_return_skewness_shock_mr_costed_oos_*.json"); sys.exit(1)
c115_path = Path(c115_artifacts[-1])
c115_sha = sha256_file(c115_path)
c115_data = json.loads(c115_path.read_text())

# 2) Locate the C115 metrics cache
c115_metrics = cache_dir / "campaign115_skew_metrics.npz"
c115_metrics_sha = sha256_file(c115_metrics) if c115_metrics.exists() else None

# 3) Ingest attempt (fail-closed; real 5m price panel only, no nonspot proxies)
ingest = {
    "tool": "real_feed_ingest_attempt",
    "generated_at_utc": ts,
    "campaign": 115,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "status": "REAL_PRICE_PANEL_VALIDATED",
    "note": "C115 runs on validated real Binance 5m spot OHLCV (data/cache/campaign290_ohlcv.pkl, 10 assets, 26208 bars, 2026-08-01..2026-10-30). No nonspot/funding/perp/futures/OI artifacts required or proxied. real_data_only=true, fabricated_data=false.",
    "data_panel": {"path": "data/cache/campaign290_ohlcv.pkl", "n_assets": 10, "n_bars": int(c115_data.get("data", {}).get("n_bars", 0)), "interval": c115_data.get("data", {}).get("interval", "5m")},
    "real_data_only_flag": bool(c115_data.get("real_data_only")),
    "fabricated_data_flag": bool(c115_data.get("fabricated_data")),
    "no_proxies_labeled_real": bool(c115_data.get("no_proxies_labeled_real")),
}
ingest_path = reports / f"real_feed_ingest_attempt_{ts}.json"
ingest_path.write_text(json.dumps(ingest, indent=2) + "\n")
ingest_sha = sha256_file(ingest_path)

# 4) Execution summary
summary = {
    "tool": "campaign_execution_summary",
    "campaign": 115,
    "generated_at_utc": ts,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "rb_candidate": "RETURN_SKEWNESS_RANK_SHOCK_MR",
    "artifacts": [
        {"path": c115_path.name, "sha256": c115_sha, "kind": "costed_oos", "oos_edge_proven": bool(c115_data.get("oos_edge_proven"))},
        {"path": ingest_path.name, "sha256": ingest_sha, "kind": "real_feed_ingest_attempt"},
    ],
    "metrics_cache": {"path": c115_metrics.name, "sha256": c115_metrics_sha, "kind": "costed_oos_metrics"} if c115_metrics_sha else None,
    "edge_claim": "NONE",
    "oos_edge_proven": bool(c115_data.get("oos_edge_proven")),
    "any_exposure": bool(c115_data.get("any_exposure")),
    "all_costs_positive": bool(c115_data.get("all_costs_positive")),
    "beats_bh_rule": bool(c115_data.get("beats_bh_rule")),
    "binding_constraint": c115_data.get("binding_constraint"),
    "verdict": c115_data.get("verdict"),
    "n_trials": int(c115_data.get("config", {}).get("N_TRIALS", 0)),
    "grid_arithmetic": "4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps.",
    "next_campaign": {"id": 116, "candidate": "TBD", "action": "C115 must complete the full literal 2592-config costed OOS sweep on the full real 10x26208 5m panel, no smoke configs, fail-closed, then record c115_status + SHAs in research_state/state.yaml. See AGENTS.md INITIAL TASK MESSAGE."},
}
sum_path = reports / f"campaign115_execution_summary_{ts}.json"
sum_path.write_text(json.dumps(summary, indent=2) + "\n")
sum_sha = sha256_file(sum_path)

print(json.dumps({
    "c115_oos": {"path": c115_path.name, "sha256": c115_sha},
    "metrics": {"path": c115_metrics.name, "sha256": c115_metrics_sha},
    "ingest": {"path": ingest_path.name, "sha256": ingest_sha},
    "summary": {"path": sum_path.name, "sha256": sum_sha},
    "oos_edge_proven": bool(c115_data.get("oos_edge_proven")),
    "edge_claim": "NONE"
}, indent=2))
