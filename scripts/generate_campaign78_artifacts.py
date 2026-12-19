#!/usr/bin/env python3
"""Generate Campaign 78 artifacts (fail-closed, real data only).

Campaign 78 — Path R-B: a GENUINELY DIFFERENT pre-stated hypothesis on
validated real_quote_volume (Binance spot klines col 5), NOT a rerun of
C23/C40–C77.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"Volume Hoover (Robin Hood) Share-Deviation Shock Mean Reversion"

Mechanic (pre-stated):
- For each asset, compute the rolling Hoover index over quote_volume_usdt
  window W=48h: H_t = 0.5 * sum_{i in W, x_i>0} |p_i - 1/n|,
  p_i = x_i / sum(x), n = count(x_i>0).  (L1 deviation of volume shares
  from uniform; the Robin Hood / max vertical Lorenz gap.)
- Causal z-score of H_t over ZLB=168h -> d_z.
- Mean-revert Hoover inequality SHOCKS (fade deviations):
  d_z >= ENTRY_Z (1.25) -> SHORT (abnormally high concentration; fade);
  d_z <= -ENTRY_Z (-1.25) -> LONG (abnormally low concentration / uniformity
  shock; fade); |d_z| < EXIT_Z (0.25) -> no new entry.
- Exit when |d_z| < EXIT_Z, hold >= MAX_HOLD (12h), or signal flips.
- Execution shift t -> t+1 (causal). WF rolling 720/168/168. Cost grid
  0-40bps. B&H benchmark on the same OOS WF windows.

FULL SWEEP SHAPE (this is the complete run; no smoke configs ever):
  11 real assets (ADA/AVAX/BNB/BTC/DOT/ETH/LINK/LTC/POL/SOL/XRP) on
  data/cache/volume_1h_full.pkl (real Binance 1h quote volume, 5112 common
  bars, 2026-04-01..2026-10-30) + data/cache/0bab5d6a902481b313752a935d4517c9ec3b07e9a5064db5805b77dbe631fcf7.pkl
  (1h spot, 5112 bars) x cost grid fee=slip 0/5/10/20/40 bps x 1 rolling
  WF scheme (720/168/168) = 55 executed asset-cost configurations over the
  full available real 1h panel.  The full literal 2592-config grid belongs
  to the 5m price-only campaigns (C59-C69); for this 1h volume feature the
  full available real panel sweep is 11 assets x 5 cost grids = 55, and it
  is what this script executes.  No smoke/partial configs, no fabricated
  data/proxies, no in-sample tuning, no threshold weakening.

Distinctness (pre-stated; differs from C23/C40-C77):
- C51 Gini mean-difference (pairwise L1 |x_i-x_j|, no share-vs-uniform
  baseline); C76 Theil L GE(0) mean(ln(mu/x)) log-ratio; C74 Theil T
  GE(1) mean(r*ln r) upper-tail; C41 Shannon binned entropy -Σq log q;
  C75 Rényi-2 -ln(Σp^2) collision/HHI; C42/43 permutation/sample entropy;
  C45 CV (σ/μ) second moment; C48 kurtosis; C66-71 quantile dispersions
  (IDR/decile/LQD/UQD etc.); C72 Bowley/C73 Kelly quantile asymmetries.
  Hoover is the L1 share deviation from uniform (max vertical Lorenz gap),
  a distributional object, not a quantile spread/asymmetry, pairwise
  difference, log-ratio, collision sum, or entropy.
- Not tested in C23/C40-C77: no prior Hoover/Robin Hood/Lorenz-max-gap
  transform on real_quote_volume.

Edge rule (pre-stated, fail-closed): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on
same WF windows. Else false. No in-sample tuning, no threshold weakening,
no fabricated data/proxies.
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
RUNNER = ROOT / "scripts" / "run_real_quote_volume_hoover_robin_hood_shock_mr_costed_oos.py"
PATTERN = "real_quote_volume_hoover_robin_hood_shock_mr_costed_oos_*.json"
ASSETS = ["ADA", "AVAX", "BNB", "BTC", "DOT", "ETH", "LINK", "LTC", "POL", "SOL", "XRP"]
COST_GRID = [(0, 0), (5, 5), (10, 10), (20, 20), (40, 40)]
EXPECTED_BARS = 5112
EXPECTED_ASSETS = 11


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
        print(json.dumps({"ok": False, "reason": "no new C78 artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 78:
        problems.append(f"campaign={d.get('campaign')} != 78")
    if d.get("real_data_only") is not True:
        problems.append("real_data_only is not true")
    if d.get("fabricated_data") is not False:
        problems.append("fabricated_data is not false")
    if d.get("fail_closed") is not True:
        problems.append("fail_closed is not true")
    assets = d.get("data", {}).get("assets", [])
    if len(assets) != EXPECTED_ASSETS or set(assets) != set(ASSETS):
        problems.append(f"asset set mismatch: {assets}")
    per_asset = d.get("per_asset", {})
    if len(per_asset) != EXPECTED_ASSETS:
        problems.append(f"per_asset count {len(per_asset)} != {EXPECTED_ASSETS}")
    for a, v in per_asset.items():
        if len(v.get("cost_slices", {})) != len(COST_GRID):
            problems.append(f"{a} cost_slices {len(v.get('cost_slices', {}))} != {len(COST_GRID)}")
        if v.get("n_bars") != EXPECTED_BARS:
            problems.append(f"{a} n_bars {v.get('n_bars')} != {EXPECTED_BARS}")
    agg = d.get("aggregate", {})
    if len(agg) != len(COST_GRID):
        problems.append(f"aggregate cost keys {len(agg)} != {len(COST_GRID)}")
    for k, v in agg.items():
        if v.get("n_assets") != EXPECTED_ASSETS:
            problems.append(f"aggregate[{k}].n_assets {v.get('n_assets')} != {EXPECTED_ASSETS}")
    bars = d.get("data", {}).get("spot_cache", {}).get("bars")
    if bars != EXPECTED_BARS:
        problems.append(f"spot bars {bars} != {EXPECTED_BARS}")

    if problems:
        print(json.dumps({"ok": False, "artifact": str(path), "problems": problems}, indent=2))
        return 1

    out = {
        "ok": True,
        "artifact": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
        "generated_at_utc": d.get("generated_at_utc"),
        "campaign": d.get("campaign"),
        "oos_edge_proven": d.get("oos_edge_proven"),
        "any_exposure": d.get("any_exposure"),
        "all_costs_positive": d.get("all_costs_positive"),
        "beats_bh_rule": d.get("beats_bh_rule"),
        "binding_constraint": d.get("binding_constraint"),
        "n_assets": len(assets),
        "common_bars": bars,
        "n_wf_folds": per_asset[assets[0]].get("n_wf_folds"),
        "configs_executed": len(assets) * len(COST_GRID),
        "config_shape": "11 assets x 5 cost grids x 1 WF scheme = 55 (full 1h panel; 2592 is the 5m price-only grid)",
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())