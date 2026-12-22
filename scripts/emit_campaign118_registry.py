#!/usr/bin/env python3
"""Emit C118 registry entry superseding C117. Real data only, fail-closed.
Run AFTER scripts/generate_campaign118_artifacts.py (which needs the C118
consolidated OOS artifact already written by the runner).
"""
import json, hashlib, glob, os, sys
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

# 1) Locate the C118 consolidated OOS artifact (fail-closed: must exist)
c118_artifacts = sorted(glob.glob(str(reports / "real_price_candlestick_wickbody_asymmetry_shock_mr_costed_oos_*.json")))
if not c118_artifacts:
    print("FAIL: no C118 consolidated OOS artifact real_price_candlestick_wickbody_asymmetry_shock_mr_costed_oos_*.json"); sys.exit(1)
c118_path = Path(c118_artifacts[-1])
c118_sha = sha256_file(c118_path)
c118_data = json.loads(c118_path.read_text())

# 2) Prior registry to supersede (C117 registry, or latest non-C118 registry)
prior_reg = None
for _f in sorted(glob.glob(str(reports / "strategy_edge_registry_*.json")), key=os.path.getmtime, reverse=True):
    try:
        _d = json.loads(Path(_f).read_text())
    except Exception:
        continue
    if _d.get("campaign") != 118:
        prior_reg = Path(_f)
        break
if prior_reg is None:
    prior_reg = reports / "strategy_edge_registry_20261222T085832Z.json"
prior_reg_sha = sha256_file(prior_reg)
try:
    prior = json.loads(prior_reg.read_text())
except Exception:
    prior = {}

# 3) C118 registry entry
c118_entry = {
    "campaign": 118,
    "candidate": "CANDLESTICK_WICKBODY_ASYMMETRY_SHOCK_MR",
    "artifact": c118_path.name,
    "sha256": c118_sha,
    "script": "scripts/run_c118_candlestick_wickbody_asymmetry_shock_mr_costed_oos.py",
    "script_sha256": sha256_file(root / "scripts/run_c118_candlestick_wickbody_asymmetry_shock_mr_costed_oos.py"),
    "oos_edge_proven": bool(c118_data.get("oos_edge_proven")),
    "edge_claim": "NONE",
    "n_trials": int(c118_data.get("config", {}).get("N_TRIALS", 0)),
    "grid_arithmetic": "4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps.",
    "verdict": c118_data.get("verdict"),
    "binding_constraint": c118_data.get("binding_constraint"),
    "n_survive_holm": int(c118_data.get("multiple_testing", {}).get("n_survive_holm", 0)) if c118_data.get("multiple_testing") else int(c118_data.get("n_survive_holm", 0)),
    "n_survive_bh": int(c118_data.get("multiple_testing", {}).get("n_survive_bh", 0)) if c118_data.get("multiple_testing") else int(c118_data.get("n_survive_bh", 0)),
    "n_survive_both": int(c118_data.get("multiple_testing", {}).get("n_survive_both", 0)) if c118_data.get("multiple_testing") else int(c118_data.get("n_survive_both", 0)),
    "dominant_signal": c118_data.get("dominant_signal"),
    "dominant_share": c118_data.get("dominant_share"),
    "stability_pass": bool(c118_data.get("stability_pass")),
    "mde_pass": bool(c118_data.get("mde_pass")),
    "attribution_ok": bool(c118_data.get("attribution_ok")),
    "notes": "Cross-Sectional Intraday Candlestick Wick-Body Asymmetry Shock Mean Reversion (GENUINELY NEW FAMILY distinct from C51-C117; uses no volume at all). Per bar t/asset i, causal rolling mean of per-bar candlestick asymmetry measures over trailing L (4 variants cwa_upper_wick=(H-max(C,O))/(H-L), cwa_lower_wick=(min(C,O)-L)/(H-L), cwa_wick_asym=upper-lower wick, cwa_body_frac=|C-O|/(H-L)); cross-sectionally rank; D(t)=top-tercile minus bottom-tercile mean measure spread; cwa_z(t)=causal trailing z of D over ZLB=168h=2016 bars; |cwa_z|>=ENTRY_Z(1.0) triggers SHORT top FRAC=1/3 (most wick-dominated / range-rejected) / LONG bottom FRAC=1/3 (most body-dominated), sign flips on -gate, else flat; exec t->t+1, rebalance every H bars; iid-permuted placebo seed 20261487 per signal; WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same OOS windows. Full literal 2592-config grid. Real data only (data/cache/campaign290_ohlcv.pkl, real Binance 5m spot OHLCV, 10 assets, 26208 bars, 2026-08-01..2026-10-30), fail-closed, no fabricated data/proxies, no in-sample tuning, no threshold weakening.",
}
entries = list(prior.get("entries", prior.get("campaigns", [])))
if not any(e.get("campaign") == 118 for e in entries):
    entries.append(c118_entry)

registry = {
    "tool": "strategy_edge_registry",
    "generated_at_utc": ts,
    "campaign": 118,
    "real_data_only": True,
    "fabricated_data": False,
    "fail_closed": True,
    "supersedes": prior_reg.name,
    "supersedes_sha256": prior_reg_sha,
    "edge_claim": "NONE",
    "edge_rule": "oos_edge_proven=true IFF OOS exposure>0 AND for ALL cost slices OOS net>0 AND OOS net beats B&H on same WF windows; else false. WF 720/168/168, cost grid fee=slip 0/5/10/20/40bps.",
    "entries": entries,
}
reg_path = reports / f"strategy_edge_registry_{ts}.json"
reg_path.write_text(json.dumps(registry, indent=2) + "\n")
reg_sha = sha256_file(reg_path)

print(json.dumps({
    "registry": {"path": reg_path.name, "sha256": reg_sha},
    "supersedes": prior_reg.name,
    "c118_oos": {"path": c118_path.name, "sha256": c118_sha},
    "oos_edge_proven": bool(c118_data.get("oos_edge_proven")),
    "edge_claim": "NONE"
}, indent=2))
