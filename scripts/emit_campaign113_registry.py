#!/usr/bin/env python3
"""Emit C113 strategy-edge registry (supersedes the latest non-C113 registry).
Real data only, fail-closed. Consumes the latest C113 OOS artifact."""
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


c113 = sorted(glob.glob(str(reports / "real_price_signed_volume_imbalance_shock_mr_costed_oos_*.json")))
if not c113:
    print("FAIL: no C113 OOS artifact; run the runner first"); sys.exit(1)
c113_path = Path(c113[-1])
c113_sha = sha256_file(c113_path)
c113_data = json.loads(c113_path.read_text())

# Locate latest prior (non-C113) registry to supersede
prior_reg = None
for _f in sorted(glob.glob(str(reports / "strategy_edge_registry_*.json")),
                 key=os.path.getmtime, reverse=True):
    try:
        _d = json.loads(Path(_f).read_text())
    except Exception:
        continue
    if _d.get("campaign") != 113:
        prior_reg = Path(_f)
        break
if prior_reg is None:
    prior_reg = reports / "strategy_edge_registry_20261107T001705Z.json"
prior_reg_sha = sha256_file(prior_reg)
prior = json.loads(prior_reg.read_text())

c113_entry = {
    "campaign": 113,
    "candidate": "SIGNED_VOLUME_IMBALANCE_SHOCK_MR",
    "artifact": c113_path.name,
    "sha256": c113_sha,
    "script": "scripts/run_c113_signed_volume_imbalance_shock_mr_costed_oos.py",
    "script_sha256": sha256_file(root / "scripts/run_c113_signed_volume_imbalance_shock_mr_costed_oos.py"),
    "oos_edge_proven": bool(c113_data.get("oos_edge_proven")),
    "edge_claim": "NONE",
    "n_trials": int(c113_data.get("n_trials", 0)),
    "n_costed_evaluations": int(c113_data.get("n_costed_evaluations", 0)),
    "grid_product_note": c113_data.get("config", {}).get("grid_product_note",
        "2*5*3*3*2*2=360 parameter configs x 5 cost slices=1800 costed evaluations"),
    "verdict": c113_data.get("verdict"),
    "binding_constraint": c113_data.get("binding_constraint"),
    "n_survive_holm": int(c113_data.get("multiple_testing", {}).get("n_survive_holm", 0)),
    "n_survive_bh": int(c113_data.get("multiple_testing", {}).get("n_survive_bh", 0)),
    "n_survive_both": int(c113_data.get("multiple_testing", {}).get("n_survive_both", 0)),
    "dominant_signal": c113_data.get("dominant_signal"),
    "dominant_share": c113_data.get("dominant_signal", {}).get("sharpe"),
    "stability_pass": bool(c113_data.get("stability_pass")),
    "mde_pass": bool(c113_data.get("mde_pass")),
    "attribution_ok": bool(c113_data.get("attribution_ok")),
    "notes": "Cross-Sectional Signed-Volume Imbalance Shock Mean Reversion (GENUINELY NEW FAMILY distinct from C51-C112). "
             "Per bar t/asset i: r_i(t)=log(c_i[t]/c_i[t-1]); signed flow sv_i[t]=quote_volume_i[t]*sign(r_i[t]); "
             "trailing signed-volume imbalance svi_i[t] over lookback W; causal z=(svi-trailing_mean_ALB(svi))/trailing_std_ALB(svi). "
             "Cross-sectional rank of z per bar: top FRAC (aggressive buying) faded SHORT (-1), bottom FRAC faded LONG (+1); "
             "entry |z|>=ENTRY_Z, exit |z|<EXIT_Z or max_hold or flip; exec t->t+1. WF 720/168/168; cost grid fee=slip {0,5,10,20,40}bps; "
             "B&H on same OOS windows. Full literal grid signal{dev,placebo} x W{48,96,192,336,672} x ALB{168,336,672} "
             "x ENTRY_Z{1.0,1.5,2.0} x EXIT_Z{0.25,0.5} x MAX_HOLD{12,24} = 360 parameter configs x 5 cost slices = 1800 costed evaluations. "
             "Real data only (Binance 5m spot+quote volume), fail-closed.",
}
entries = list(prior.get("entries", prior.get("campaigns", [])))
if not any(e.get("campaign") == 113 for e in entries):
    entries.append(c113_entry)

registry = {
    "tool": "strategy_edge_registry",
    "generated_at_utc": ts,
    "campaign": 113,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "supersedes": prior_reg.name,
    "supersedes_sha256": prior_reg_sha,
    "edge_claim": "NONE",
    "edge_rule": "oos_edge_proven=true IFF OOS exposure>0 AND for ALL cost slices OOS net>0 AND OOS net beats B&H on same WF windows. "
                 "WF 720/168/168, cost grid fee=slip {0,5,10,20,40} bps.",
    "entries": entries,
}
reg_path = reports / f"strategy_edge_registry_{ts}.json"
reg_path.write_text(json.dumps(registry, indent=2))
reg_sha = sha256_file(reg_path)

print(json.dumps({
    "c113_oos": {"path": c113_path.name, "sha256": c113_sha},
    "registry": {"path": reg_path.name, "sha256": reg_sha},
    "supersedes": prior_reg.name,
    "edge_claim": "NONE",
    "oos_edge_proven": bool(c113_data.get("oos_edge_proven")),
}, indent=2))
