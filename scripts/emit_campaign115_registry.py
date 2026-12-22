#!/usr/bin/env python3
"""Emit C115 registry entry superseding C114. Real data only, fail-closed.
Run AFTER scripts/generate_campaign115_artifacts.py (which needs the C115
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

# 1) Locate the C115 consolidated OOS artifact (fail-closed: must exist)
c115_artifacts = sorted(glob.glob(str(reports / "real_price_return_skewness_shock_mr_costed_oos_*.json")))
if not c115_artifacts:
    print("FAIL: no C115 consolidated OOS artifact real_price_return_skewness_shock_mr_costed_oos_*.json"); sys.exit(1)
c115_path = Path(c115_artifacts[-1])
c115_sha = sha256_file(c115_path)
c115_data = json.loads(c115_path.read_text())

# 2) Prior registry to supersede (C114 registry, or latest non-C115 registry)
prior_reg = None
for _f in sorted(glob.glob(str(reports / "strategy_edge_registry_*.json")), key=os.path.getmtime, reverse=True):
    try:
        _d = json.loads(Path(_f).read_text())
    except Exception:
        continue
    if _d.get("campaign") != 115:
        prior_reg = Path(_f)
        break
if prior_reg is None:
    prior_reg = reports / "strategy_edge_registry_20261222T074936Z.json"
prior_reg_sha = sha256_file(prior_reg)
try:
    prior = json.loads(prior_reg.read_text())
except Exception:
    prior = {}

# 3) C115 registry entry
c115_entry = {
    "campaign": 115,
    "candidate": "RETURN_SKEWNESS_RANK_SHOCK_MR",
    "artifact": c115_path.name,
    "sha256": c115_sha,
    "script": "scripts/run_c115_return_skewness_shock_mr_costed_oos.py",
    "script_sha256": sha256_file(root / "scripts/run_c115_return_skewness_shock_mr_costed_oos.py"),
    "oos_edge_proven": bool(c115_data.get("oos_edge_proven")),
    "edge_claim": "NONE",
    "n_trials": int(c115_data.get("config", {}).get("N_TRIALS", 0)),
    "grid_arithmetic": "4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps.",
    "verdict": c115_data.get("verdict"),
    "binding_constraint": c115_data.get("binding_constraint"),
    "n_survive_holm": int(c115_data.get("multiple_testing", {}).get("n_survive_holm", 0)) if c115_data.get("multiple_testing") else int(c115_data.get("n_survive_holm", 0)),
    "n_survive_bh": int(c115_data.get("multiple_testing", {}).get("n_survive_bh", 0)) if c115_data.get("multiple_testing") else int(c115_data.get("n_survive_bh", 0)),
    "n_survive_both": int(c115_data.get("multiple_testing", {}).get("n_survive_both", 0)) if c115_data.get("multiple_testing") else int(c115_data.get("n_survive_both", 0)),
    "dominant_signal": c115_data.get("dominant_signal"),
    "dominant_share": c115_data.get("dominant_share"),
    "stability_pass": bool(c115_data.get("stability_pass")),
    "mde_pass": bool(c115_data.get("mde_pass")),
    "attribution_ok": bool(c115_data.get("attribution_ok")),
    "notes": "Cross-Sectional Intraday Return-Skewness Shock Mean Reversion (GENUINELY NEW FAMILY distinct from C51-C114). Per bar t/asset i, causal rolling sample skewness of returns over trailing measure-window L (4 variants skew_cc close-to-close log-return skewness, skew_hl high-low range skewness, skew_tp typical-price return skewness, skew_abs absolute-return skewness); cross-sectionally rank assets; D(t)=mean skewness of top tercile minus mean skewness of bottom tercile; skew_z(t)=causal trailing z-score of D(t) over ZLB=168h=2016 bars; when skew_z(t)>=ENTRY_Z(1.0) SHORT top FRAC=1/3 assets (highest positive skew / crash-risk exposure) and LONG bottom FRAC=1/3 assets (most negative skew); when skew_z(t)<=-ENTRY_Z flip direction; else flat. Per-asset score s_i(t)=(skew_z(t)-ENTRY_Z)*sign*rank_z_i(t) when active else 0 (sign flips on the -gate so the book flips). Exec t->t+1, rebalance every H bars; iid-permuted placebo seed 20261486 per signal; WF rolling 720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same OOS windows. Full literal 2592-config grid. Real data only (data/cache/campaign290_ohlcv.pkl, real Binance 5m spot OHLCV, 10 assets, 26208 bars, 2026-08-01..2026-10-30), fail-closed, no fabricated data/proxies, no in-sample tuning, no threshold weakening.",
}
entries = list(prior.get("entries", prior.get("campaigns", [])))
if not any(e.get("campaign") == 115 for e in entries):
    entries.append(c115_entry)

registry = {
    "tool": "strategy_edge_registry",
    "generated_at_utc": ts,
    "campaign": 115,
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
    "c115_oos": {"path": c115_path.name, "sha256": c115_sha},
    "oos_edge_proven": bool(c115_data.get("oos_edge_proven")),
    "edge_claim": "NONE"
}, indent=2))
