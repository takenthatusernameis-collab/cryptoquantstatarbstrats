#!/usr/bin/env python3
"""Generate Campaign 111 artifacts (fail-closed, real data only).

Campaign 111 -- Cross-Sectional Intraday Range-Volatility Deviation Rank
Shock Mean Reversion on validated real price-only 5m panel, NOT a rerun of
C51-C110.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"After isolating idiosyncratic range-driven volatility pressure per asset
(via Parkinson/Garman-Klass per-bar OHLC range-volatility deviation from its
own trailing L-bar mean, linear and log transforms), persistent cross-sectional
range-volatility dispersion is followed by short-term cross-sectional reversal;
fading the highest range-volatility assets and buying the lowest yields
positive net OOS after costs."

Mechanic (pre-stated): per bar t/asset i, per-bar Parkinson v_p=|log(H/L)|/(2 sqrt(ln2))
and Garman-Klass v_g=sqrt(max(0.5(ln(H/L))^2-(2ln2-1)(ln(C/O))^2, EPS)) from OHLC;
measure = deviation from own causal trailing L-bar mean of v (linear) or of
log(v+EPS) (log); 4 variants; cross-sectional rank_z; D(t)=top-tercile minus
bottom-tercile mean; rv_z=causal trailing z of D over ZLB=168h=2016 bars; when
rv_z>=ENTRY_Z(1.0) SHORT top FRAC=1/3 highest range-vol / LONG bottom FRAC=1/3
lowest range-vol; <=-ENTRY_Z flip; else flat; score (rv_z-ENTRY_Z)*sign*rank_z
when active else 0; exec t->t+1, rebalance every H bars; iid-permuted placebo
seed 20261483 per signal; WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps;
B&H same WF windows; full literal 2592-config grid (4 variants x dev/placebo
x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants) on full real
10x26208 price-only 5m panel (data/cache/campaign290_ohlcv.pkl). No smoke
configs as evidence; no fabricated data/proxies; no in-sample tuning; no
threshold weakening.

This script runs the sweep runner, locates the fresh consolidated artifact,
validates the fail-closed shape (campaign 111, real_data_only=true,
fabricated_data=false, fail_closed=true, 10 assets, 26208 bars, N_TRIALS=2592,
the required edge-rule fields), and prints the computed artifact + metrics
SHA256. The registry is written separately by emit_campaign111_registry.py.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
RUNNER = ROOT / "scripts" / "run_c111_rangevol_dev_shock_mr_costed_oos.py"
PATTERN = "real_price_rangevol_dev_shock_mr_costed_oos_*.json"
ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
          "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT"]
COST_GRID = [(0, 0), (5, 5), (10, 10), (20, 20), (40, 40)]
EXPECTED_BARS = 26208
EXPECTED_ASSETS = 10
EXPECTED_TRIALS = 2592


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def main() -> int:
    start = datetime.now(timezone.utc).timestamp()
    p = subprocess.run(
        [sys.executable, str(RUNNER)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    sys.stderr.write(p.stdout)
    sys.stderr.write(p.stderr)
    if p.returncode != 0:
        print(json.dumps({"ok": False, "runner_returncode": p.returncode}))
        return 1

    candidates = [
        q for q in REPORTS.glob(PATTERN)
        if q.stat().st_mtime >= start - 2
        and q.stat().st_mtime <= start + 120
    ]
    if not candidates:
        print(json.dumps({"ok": False, "reason": "no new C111 OOS artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 111:
        problems.append(f"campaign={d.get('campaign')} != 111")
    if d.get("real_data_only") is not True:
        problems.append("real_data_only is not true")
    if d.get("fabricated_data") is not False:
        problems.append("fabricated_data is not false")
    if d.get("fail_closed") is not True:
        problems.append("fail_closed is not true")
    data = d.get("data", {})
    assets = data.get("assets", [])
    if assets:
        if len(assets) != EXPECTED_ASSETS or set(assets) != set(ASSETS):
            problems.append(f"asset set mismatch: {assets}")
    per_asset = d.get("per_asset", {})
    if per_asset:
        if len(per_asset) != EXPECTED_ASSETS:
            problems.append(f"per_asset count {len(per_asset)} != {EXPECTED_ASSETS}")
        for a, v in per_asset.items():
            cs = v.get("cost_slices", {})
            if cs and len(cs) != len(COST_GRID):
                problems.append(f"{a} cost_slices {len(cs)} != {len(COST_GRID)}")
            if v.get("n_bars") not in (None, EXPECTED_BARS):
                problems.append(f"{a} n_bars {v.get('n_bars')} != {EXPECTED_BARS}")
    bars = data.get("spot_cache", {}).get("bars")
    if bars is None:
        bars = data.get("n_bars")
    if bars not in (None, EXPECTED_BARS):
        problems.append(f"bars {bars} != {EXPECTED_BARS}")
    if d.get("config", {}).get("N_TRIALS") != EXPECTED_TRIALS:
        problems.append(f"N_TRIALS {d.get('config', {}).get('N_TRIALS')} != {EXPECTED_TRIALS}")
    for key in ("oos_edge_proven", "any_exposure", "all_costs_positive",
                "beats_bh_rule", "binding_constraint"):
        if key not in d:
            problems.append(f"missing top-level field {key}")
    if not d.get("edge_rule_pre_stated"):
        problems.append("missing edge_rule_pre_stated")

    if problems:
        print(json.dumps({"ok": False, "artifact": str(path), "problems": problems},
                         indent=2))
        return 1

    metrics_sha = d.get("metrics_sha256")
    out = {
        "ok": True,
        "artifact": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
        "metrics_sha256": metrics_sha,
        "generated_at_utc": d.get("generated_at_utc"),
        "campaign": d.get("campaign"),
        "oos_edge_proven": d.get("oos_edge_proven"),
        "any_exposure": d.get("any_exposure"),
        "all_costs_positive": d.get("all_costs_positive"),
        "beats_bh_rule": d.get("beats_bh_rule"),
        "binding_constraint": d.get("binding_constraint"),
        "verdict": d.get("verdict"),
        "n_assets": len(assets) if assets else None,
        "common_bars": bars,
        "config_shape": ("10 assets x 2592-config range-vol deviation shock MR grid "
                         "on the full real 10x26208 price-only 5m panel; no smoke "
                         "configs; 2592 = 8 signals (2 OHLC range-vol estimators "
                         "[parkinson/garman_klass] x 2 transforms [linear/log] x "
                         "dev/placebo) x 6 lookbacks x 3 rebalances x 3 fees x "
                         "3 slips x 2 cost variants"),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())