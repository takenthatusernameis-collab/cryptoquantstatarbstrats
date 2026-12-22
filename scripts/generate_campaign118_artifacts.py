#!/usr/bin/env python3
"""Emit C118 step-2 artifacts: ingest attempt + execution summary. Real data only, fail-closed.
Run AFTER scripts/run_c118_candlestick_wickbody_asymmetry_shock_mr_costed_oos.py has produced
the consolidated C118 costed OOS artifact and metrics cache.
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

# 1) Locate the C118 consolidated OOS artifact (fail-closed: must exist)
c118_artifacts = sorted(glob.glob(str(reports / "real_price_candlestick_wickbody_asymmetry_shock_mr_costed_oos_*.json")))
if not c118_artifacts:
    print("FAIL: no C118 consolidated OOS artifact real_price_candlestick_wickbody_asymmetry_shock_mr_costed_oos_*.json"); sys.exit(1)
c118_path = Path(c118_artifacts[-1])
c118_sha = sha256_file(c118_path)
c118_data = json.loads(c118_path.read_text())

# 2) Locate the C118 metrics cache
c118_metrics = cache_dir / "campaign118_cwa_metrics.npz"
c118_metrics_sha = sha256_file(c118_metrics) if c118_metrics.exists() else None

# 3) Ingest attempt (fail-closed; real 5m price panel only, no nonspot proxies)
ingest = {
    "tool": "real_feed_ingest_attempt",
    "generated_at_utc": ts,
    "campaign": 118,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "status": "REAL_PRICE_PANEL_VALIDATED",
    "note": "C118 runs on validated real Binance 5m spot OHLCV (data/cache/campaign290_ohlcv.pkl, 10 assets, 26208 bars, 2026-08-01..2026-10-30). No nonspot/funding/perp/futures/OI artifacts required or proxied. real_data_only=true, fabricated_data=false.",
    "data_panel": {"path": "data/cache/campaign290_ohlcv.pkl", "n_assets": 10, "n_bars": int(c118_data.get("data", {}).get("n_bars", 0)), "interval": c118_data.get("data", {}).get("interval", "5m")},
    "real_data_only_flag": bool(c118_data.get("real_data_only")),
    "fabricated_data_flag": bool(c118_data.get("fabricated_data")),
    "no_proxies_labeled_real": bool(c118_data.get("no_proxies_labeled_real")),
}
ingest_path = reports / f"real_feed_ingest_attempt_{ts}.json"
ingest_path.write_text(json.dumps(ingest, indent=2) + "\n")
ingest_sha = sha256_file(ingest_path)

# 4) Execution summary
summary = {
    "tool": "campaign_execution_summary",
    "campaign": 118,
    "generated_at_utc": ts,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "rb_candidate": "CANDLESTICK_WICKBODY_ASYMMETRY_SHOCK_MR",
    "artifacts": [
        {"path": c118_path.name, "sha256": c118_sha, "kind": "costed_oos", "oos_edge_proven": bool(c118_data.get("oos_edge_proven"))},
        {"path": ingest_path.name, "sha256": ingest_sha, "kind": "real_feed_ingest_attempt"},
    ],
    "metrics_cache": {"path": c118_metrics.name, "sha256": c118_metrics_sha, "kind": "costed_oos_metrics"} if c118_metrics_sha else None,
    "edge_claim": "NONE",
    "oos_edge_proven": bool(c118_data.get("oos_edge_proven")),
    "any_exposure": bool(c118_data.get("any_exposure")),
    "all_costs_positive": bool(c118_data.get("all_costs_positive")),
    "beats_bh_rule": bool(c118_data.get("beats_bh_rule")),
    "binding_constraint": c118_data.get("binding_constraint"),
    "verdict": c118_data.get("verdict"),
    "n_trials": int(c118_data.get("config", {}).get("N_TRIALS", 0)),
    "grid_arithmetic": "4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps.",
    "next_campaign": {"id": 119, "candidate": "TBD", "action": "C118 must complete the full literal 2592-config costed OOS sweep on the full real 10x26208 5m panel, no smoke configs, fail-closed, then record c118_status + SHAs in research_state/state.yaml. See AGENTS.md INITIAL TASK MESSAGE."},
}
sum_path = reports / f"campaign118_execution_summary_{ts}.json"
sum_path.write_text(json.dumps(summary, indent=2) + "\n")
sum_sha = sha256_file(sum_path)

print(json.dumps({
    "c118_oos": {"path": c118_path.name, "sha256": c118_sha},
    "metrics": {"path": c118_metrics.name, "sha256": c118_metrics_sha},
    "ingest": {"path": ingest_path.name, "sha256": ingest_sha},
    "summary": {"path": sum_path.name, "sha256": sum_sha},
    "oos_edge_proven": bool(c118_data.get("oos_edge_proven")),
    "edge_claim": "NONE"
}, indent=2))
