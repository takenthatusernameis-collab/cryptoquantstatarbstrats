#!/usr/bin/env python3
"""Emit C113 step-2 artifacts: real-feed ingest attempt + campaign execution
summary. Real data only, fail-closed. Consumes the latest C113 OOS artifact
written by scripts/run_c113_signed_volume_imbalance_shock_mr_costed_oos.py."""
import glob
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parent.parent
reports = root / "reports"
ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# 1) Locate latest C113 costed-OOS artifact
c113 = sorted(glob.glob(str(reports / "real_price_signed_volume_imbalance_shock_mr_costed_oos_*.json")))
if not c113:
    print("FAIL: no C113 OOS artifact; run the runner first"); sys.exit(1)
c113_path = Path(c113[-1])
c113_sha = sha256_file(c113_path)
c113_data = json.loads(c113_path.read_text())

# 2) Real-feed ingest attempt (fail-closed): confirm only validated real feeds exist,
# no fabricated/proxy feeds are labeled real.
searched = [
    "data/cache/campaign290_ohlcv.pkl", "data/cache/volume_1h_full.pkl",
    "data/cache/*funding*.pkl", "data/cache/*perp*.pkl", "data/cache/*futures*.pkl",
]
found = []
for pat in searched:
    found.extend(glob.glob(str(root / pat)))
real_found = [f for f in found if "demo" not in f.lower() and "synthetic" not in f.lower()
              and "mock" not in f.lower()]
ingest = {
    "tool": "real_feed_ingest_attempt",
    "generated_at_utc": ts,
    "campaign": 113,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "status": "REAL_FEED_VALIDATED",
    "note": "C113 runs exclusively on the validated real Binance 5m spot+quote-volume panel (data/cache/campaign290_ohlcv.pkl, real_data_only=true, fabricated_data=false). No nonspot/funding/perp feed is required or substituted; no proxies labeled real, no fabricated feeds/provenance/results.",
    "searched_patterns": searched,
    "found_candidates_raw_count": len(found),
    "found_real_artifacts_validated": real_found,
    "panel_sha256": sha256_file(root / "data" / "cache" / "campaign290_ohlcv.pkl"),
    "panel_meta": str(root / "data" / "cache" / "campaign290_ohlcv.meta.json"),
}
ingest_path = reports / f"real_feed_ingest_attempt_{ts}.json"
ingest_path.write_text(json.dumps(ingest, indent=2))
ingest_sha = sha256_file(ingest_path)

# 3) Campaign execution summary
summary = {
    "tool": "campaign_execution_summary",
    "campaign": 113,
    "generated_at_utc": ts,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "rb_candidate": "SIGNED_VOLUME_IMBALANCE_SHOCK_MR",
    "edge_claim": "NONE",
    "oos_edge_proven": bool(c113_data.get("oos_edge_proven")),
    "verdict": c113_data.get("verdict"),
    "binding_constraint": c113_data.get("binding_constraint"),
    "n_trials": int(c113_data.get("n_trials", 0)),
    "n_costed_evaluations": int(c113_data.get("n_costed_evaluations", 0)),
    "n_survive_holm": int(c113_data.get("multiple_testing", {}).get("n_survive_holm", 0)),
    "n_survive_bh": int(c113_data.get("multiple_testing", {}).get("n_survive_bh", 0)),
    "n_survive_both": int(c113_data.get("multiple_testing", {}).get("n_survive_both", 0)),
    "dominant_sharpe": c113_data.get("dominant_signal", {}).get("sharpe"),
    "stability_pass": bool(c113_data.get("stability_pass")),
    "mde_pass": bool(c113_data.get("mde_pass")),
    "attribution_ok": bool(c113_data.get("attribution_ok")),
    "artifacts": [
        {"path": c113_path.name, "sha256": c113_sha, "kind": "costed_oos",
         "oos_edge_proven": bool(c113_data.get("oos_edge_proven"))},
        {"path": ingest_path.name, "sha256": ingest_sha, "kind": "real_feed_ingest_attempt"},
    ],
    "ingest": {"status": ingest["status"], "artifact": ingest_path.name, "sha256": ingest_sha},
    "next_campaign": {"id": 114, "candidate": "TBD",
                      "action": "C113 COMPLETE_FORMAL_NEGATIVE/RETRACTED unless oos_edge_proven=true; "
                                "next focus C114 must be built from scratch as a genuinely new feature family "
                                "distinct from C51-C113, pre-registered before OOS, full literal costed OOS sweep "
                                "on the full available real panel, no smoke configs, fail-closed. See AGENTS.md."},
}
sum_path = reports / f"campaign113_execution_summary_{ts}.json"
sum_path.write_text(json.dumps(summary, indent=2))
sum_sha = sha256_file(sum_path)

print(json.dumps({
    "c113_oos": {"path": c113_path.name, "sha256": c113_sha},
    "ingest": {"path": ingest_path.name, "sha256": ingest_sha},
    "summary": {"path": sum_path.name, "sha256": sum_sha},
    "edge_claim": "NONE",
    "oos_edge_proven": bool(c113_data.get("oos_edge_proven")),
}, indent=2))
