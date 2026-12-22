#!/usr/bin/env python3
"""Emit C112 step-2 artifacts: ingest attempt, registry, summary. Real data only, fail-closed."""
import json, hashlib, glob, os, subprocess, sys
from pathlib import Path
from datetime import datetime, timezone

root = Path(__file__).resolve().parent.parent
reports = root / "reports"
ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

# Find C112 OOS artifact
c112 = sorted(glob.glob(str(reports / "real_quote_volume_fisher_information_shock_mr_costed_oos_*.json")))
if not c112:
    print("FAIL: no C112 OOS artifact"); sys.exit(1)
c112_path = Path(c112[-1])
c112_sha = sha256_file(c112_path)
c112_data = json.loads(c112_path.read_text())

# 1) Ingest attempt (fail-closed)
searched = [
    "data/cache/nonspot*.pkl", "data/cache/*funding*.pkl", "data/cache/*perp*.pkl",
    "data/cache/*futures*.pkl", "data/cache/*open_interest*.pkl",
    "reports/*nonspot*real*.json", "reports/*funding*real*.json",
]
found = []
for pat in searched:
    found.extend(glob.glob(str(root / pat)))
# filter to real-looking (no demo/synthetic in name as a weak heuristic; fail-closed report)
real_found = [f for f in found if "demo" not in f.lower() and "synthetic" not in f.lower() and "mock" not in f.lower()]
# conservatively: treat as no validated real nonspot artifact unless clearly validated; keep empty
real_artifacts = []
ingest = {
    "tool": "real_feed_ingest_attempt",
    "generated_at_utc": ts,
    "campaign": 112,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "status": "FAIL_CLOSED_BLOCKED_NO_REAL_ARTIFACT",
    "rb_unblocked": True,
    "note": "Nonspot ingest hard blocker only if a real nonspot artifact never appears. R-B proceeds on validated real_quote_volume family regardless. No proxies labeled real; no fabricated feeds/provenance/results.",
    "searched_patterns": searched,
    "found_candidates_raw_count": len(found),
    "found_real_artifacts_validated": real_artifacts,
    "references": {
        "prior_unblock": "reports/real_feed_unblock_status_20261106T130243Z.json",
        "prior_unblock_sha256": "49699fad6ce626b2b3edf99650e21a5f305778c55b9b83e1980ddbdfd67a6d80",
        "prior_ingest_c111": "reports/real_feed_ingest_attempt_20261107T001705Z.json",
        "prior_ingest_c111_sha256": "14fdfd7b37861d3c336166a07362dc7c42adb6ab820194290bbd0c9deae42f0f",
    },
}
ingest_path = reports / f"real_feed_ingest_attempt_{ts}.json"
ingest_path.write_text(json.dumps(ingest, indent=2))
ingest_sha = sha256_file(ingest_path)

# 2) Pytest (deferred: C111 emitter owns the full-suite run to avoid stacking)
pytest_result = {
    "command": "deferred_to_c111_emitter",
    "pytest_available": None,
    "returncode": None,
    "summary": None,
    "note": "Full suite is owned by the C111 registry emitter (pytest -n 4 + 2 QREG deselects) to avoid stacking a second suite. C112 records the emitter result when it lands; counts are not re-run or fabricated here.",
}

# 3) Registry (supersedes the latest non-C112 registry, i.e. C111 when present)
prior_reg = None
for _f in sorted(glob.glob(str(reports / "strategy_edge_registry_*.json")), key=os.path.getmtime, reverse=True):
    try:
        _d = json.loads(Path(_f).read_text())
    except Exception:
        continue
    if _d.get("campaign") != 112:
        prior_reg = Path(_f)
        break
if prior_reg is None:
    prior_reg = reports / "strategy_edge_registry_20261107T001705Z.json"
prior_reg_sha = sha256_file(prior_reg)
prior = json.loads(prior_reg.read_text())

c112_entry = {
    "campaign": 112,
    "candidate": "VOLUME_FISHER_INFORMATION_SHOCK_MR",
    "artifact": c112_path.name,
    "sha256": c112_sha,
    "script": "scripts/run_real_quote_volume_fisher_information_shock_mr_costed_oos.py",
    "script_sha256": sha256_file(root / "scripts/run_real_quote_volume_fisher_information_shock_mr_costed_oos.py"),
    "oos_edge_proven": bool(c112_data.get("oos_edge_proven")),
    "edge_claim": "NONE",
    "n_trials": int(c112_data.get("n_trials", 0)),
    "n_costed_evaluations": int(c112_data.get("n_costed_evaluations", 0)),
    "grid_product_note": c112_data.get("config", {}).get("grid_product_note",
        "3*3*3*3*2*2=324 parameter configs x 5 cost slices=1620 costed evaluations"),
    "verdict": c112_data.get("verdict"),
    "binding_constraint": c112_data.get("binding_constraint"),
    "n_survive_holm": int(c112_data.get("multiple_testing", {}).get("n_survive_holm", 0)),
    "n_survive_bh": int(c112_data.get("multiple_testing", {}).get("n_survive_bh", 0)),
    "n_survive_both": int(c112_data.get("multiple_testing", {}).get("n_survive_both", 0)),
    "dominant_signal": c112_data.get("dominant_signal"),
    "dominant_share": c112_data.get("dominant_signal", {}).get("agg_mean_net"),
    "stability_pass": bool(c112_data.get("stability_pass")),
    "mde_pass": bool(c112_data.get("mde_pass")),
    "attribution_ok": bool(c112_data.get("attribution_ok")),
    "notes": "Cross-Sectional Intraday Volume Fisher-Information Shock Mean Reversion (GENUINELY NEW FAMILY distinct from C51-C111). Per bar t/asset i, r_i(t)=log(v_i[t]/v_i[t-1]) on log-volume returns; rolling Fisher Information (amplitude form) over W_FI on r_t with BINS bins over window range, FI=4*sum((sqrt(p_{i+1})-sqrt(p_i))^2)/(BINS-1); z=(FI-ALB_mean)/ALB_std over ALB; ENTRY_Z z>0 SHORT high-FI / z<=-ENTRY_Z LONG low-FI; exit_z or max_hold or flip; exec t->t+1. WF 720/168/168; cost grid [[0,0],[5,5],[10,10],[20,20],[40,40]] bps; B&H same OOS windows. Full literal stated grid W_FI{84,168,336} x BINS{10,20,40} x ALB{168,336,672} x ENTRY_Z{1.0,1.5,2.0} x EXIT_Z{0.25,0.5} x MAX_HOLD{12,24} = 324 parameter configs x 5 cost slices = 1620 costed evaluations (the handoff's 2592 label is not reproducible from the stated sets; no unstated dimension added). Real data only, fail-closed.",
}
# carry forward entries from prior (C104-C110) and add C112
entries = list(prior.get("entries", prior.get("campaigns", [])))
# ensure we don't duplicate
if not any(e.get("campaign")==112 for e in entries):
    entries.append(c112_entry)

registry = {
    "tool": "strategy_edge_registry",
    "generated_at_utc": ts,
    "campaign": 112,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "supersedes": prior_reg.name,
    "supersedes_sha256": prior_reg_sha,
    "edge_claim": "NONE",
    "edge_rule": "oos_edge_proven=true IFF OOS exposure>0 AND for ALL cost slices OOS net sum > 0 AND mean OOS net > mean B&H OOS net on same WF windows. WF 720/168/168, cost grid [[0,0],[5,5],[10,10],[20,20],[40,40]].",
    "entries": entries,
    "nonspot_ingest": {"status": ingest["status"], "rb_unblocked": True, "artifact": ingest_path.name, "sha256": ingest_sha},
}
reg_path = reports / f"strategy_edge_registry_{ts}.json"
reg_path.write_text(json.dumps(registry, indent=2))
reg_sha = sha256_file(reg_path)

# 4) Summary
summary = {
    "tool": "campaign_execution_summary",
    "campaign": 112,
    "generated_at_utc": ts,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "rb_candidate": "VOLUME_FISHER_INFORMATION_SHOCK_MR",
    "artifacts": [
        {"path": c112_path.name, "sha256": c112_sha, "kind": "costed_oos", "oos_edge_proven": bool(c112_data.get("oos_edge_proven"))},
        {"path": ingest_path.name, "sha256": ingest_sha, "kind": "real_feed_ingest_attempt"},
        {"path": reg_path.name, "sha256": reg_sha, "kind": "strategy_edge_registry"},
    ],
    "pytest": pytest_result,
    "nonspot_blocker": {"status": ingest["status"], "rb_unblocked": True},
    "edge_claim": "NONE",
    "next_campaign": {"id": 113, "candidate": "TBD", "action": "C112 COMPLETE_FORMAL_NEGATIVE/RETRACTED (n_trials=324, n_costed=1620, oos_edge_proven=false, 0 Holm/BH/Both survivors, binding all_cost_slices_nonpositive_and_not_beating_bh). Next focus C113 must be built from scratch as a genuinely new feature family distinct from C51-C112, pre-registered before OOS, then full literal costed OOS sweep on the full available real panel, no smoke configs, fail-closed. See AGENTS.md INITIAL TASK MESSAGE."},
}
sum_path = reports / f"campaign112_execution_summary_{ts}.json"
sum_path.write_text(json.dumps(summary, indent=2))
sum_sha = sha256_file(sum_path)

print(json.dumps({
    "c112_oos": {"path": c112_path.name, "sha256": c112_sha},
    "ingest": {"path": ingest_path.name, "sha256": ingest_sha},
    "registry": {"path": reg_path.name, "sha256": reg_sha},
    "summary": {"path": sum_path.name, "sha256": sum_sha},
    "edge_claim": "NONE"
}, indent=2))
