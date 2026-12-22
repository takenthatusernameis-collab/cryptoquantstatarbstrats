#!/usr/bin/env python3
"""Emit C117 registry entry superseding C116. Real data only, fail-closed.
Run AFTER scripts/generate_campaign117_artifacts.py (which needs the C117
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

# 1) Locate the C117 consolidated OOS artifact (fail-closed: must exist)
c117_artifacts = sorted(glob.glob(str(reports / "real_price_return_volume_divergence_shock_mr_costed_oos_*.json")))
if not c117_artifacts:
    print("FAIL: no C117 consolidated OOS artifact real_price_return_volume_divergence_shock_mr_costed_oos_*.json"); sys.exit(1)
c117_path = Path(c117_artifacts[-1])
c117_sha = sha256_file(c117_path)
c117_data = json.loads(c117_path.read_text())

# 2) Prior registry to supersede (C116 registry, or latest non-C117 registry)
prior_reg = None
for _f in sorted(glob.glob(str(reports / "strategy_edge_registry_*.json")), key=os.path.getmtime, reverse=True):
    try:
        _d = json.loads(Path(_f).read_text())
    except Exception:
        continue
    if _d.get("campaign") != 117:
        prior_reg = Path(_f)
        break
if prior_reg is None:
    prior_reg = reports / "strategy_edge_registry_20261222T081755Z.json"
prior_reg_sha = sha256_file(prior_reg)
try:
    prior = json.loads(prior_reg.read_text())
except Exception:
    prior = {}

# 3) C117 registry entry
c117_entry = {
    "campaign": 117,
    "candidate": "RETURN_VOLUME_DIVERGENCE_RANK_SHOCK_MR",
    "artifact": c117_path.name,
    "sha256": c117_sha,
    "script": "scripts/run_c117_return_volume_divergence_shock_mr_costed_oos.py",
    "script_sha256": sha256_file(root / "scripts/run_c117_return_volume_divergence_shock_mr_costed_oos.py"),
    "oos_edge_proven": bool(c117_data.get("oos_edge_proven")),
    "edge_claim": "NONE",
    "n_trials": int(c117_data.get("config", {}).get("N_TRIALS", 0)),
    "grid_arithmetic": "4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps.",
    "verdict": c117_data.get("verdict"),
    "binding_constraint": c117_data.get("binding_constraint"),
    "n_survive_holm": int(c117_data.get("multiple_testing", {}).get("n_survive_holm", 0)) if c117_data.get("multiple_testing") else int(c117_data.get("n_survive_holm", 0)),
    "n_survive_bh": int(c117_data.get("multiple_testing", {}).get("n_survive_bh", 0)) if c117_data.get("multiple_testing") else int(c117_data.get("n_survive_bh", 0)),
    "n_survive_both": int(c117_data.get("multiple_testing", {}).get("n_survive_both", 0)) if c117_data.get("multiple_testing") else int(c117_data.get("n_survive_both", 0)),
    "dominant_signal": c117_data.get("dominant_signal"),
    "dominant_share": c117_data.get("dominant_share"),
    "stability_pass": bool(c117_data.get("stability_pass")),
    "mde_pass": bool(c117_data.get("mde_pass")),
    "attribution_ok": bool(c117_data.get("attribution_ok")),
    "notes": "Cross-Sectional Intraday Return-Volume Divergence Shock Mean Reversion (GENUINELY NEW FAMILY distinct from C51-C116). Per bar t/asset i, causal rolling mean over trailing measure-window L of a per-bar return-volume divergence (4 variants rvd_volscale r_cc/volume, rvd_volsurprise r_cc x (volume/rollmean_L(volume)-1), rvd_rangevol log(H/L)/volume, rvd_absvol |r_cc|/volume); cross-sectionally rank assets; D(t)=mean divergence of top tercile minus mean divergence of bottom tercile; rvd_z(t)=causal trailing z-score of D(t) over ZLB=168h=2016 bars; when rvd_z(t)>=ENTRY_Z(1.0) SHORT top FRAC=1/3 assets (highest return-volume divergence) and LONG bottom FRAC=1/3 assets (lowest divergence); when rvd_z(t)<=-ENTRY_Z flip direction; else flat. Per-asset score s_i(t)=(rvd_z(t)-ENTRY_Z)*sign*rank_z_i(t) when active else 0 (sign flips on the -gate so the book flips). Exec t->t+1, rebalance every H bars; iid-permuted placebo seed 20261487 per signal; WF rolling 720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same OOS windows. Full literal 2592-config grid. Real data only (data/cache/campaign290_ohlcv.pkl, real Binance 5m spot OHLCV, 10 assets, 26208 bars, 2026-08-01..2026-10-30), fail-closed, no fabricated data/proxies, no in-sample tuning, no threshold weakening. Differs from C113 volume-return correlation (linear correlation of levels over a window): C117 is a per-bar volume-scaled divergence ratio ranked cross-sectionally and gated by D(t), not a correlation.",
}
entries = list(prior.get("entries", prior.get("campaigns", [])))
if not any(e.get("campaign") == 117 for e in entries):
    entries.append(c117_entry)

registry = {
    "tool": "strategy_edge_registry",
    "generated_at_utc": ts,
    "campaign": 117,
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
    "c117_oos": {"path": c117_path.name, "sha256": c117_sha},
    "oos_edge_proven": bool(c117_data.get("oos_edge_proven")),
    "edge_claim": "NONE"
}, indent=2))
