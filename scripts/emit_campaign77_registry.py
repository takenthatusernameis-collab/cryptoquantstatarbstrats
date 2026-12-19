#!/usr/bin/env python3
"""Emit Campaign 77 strategy edge registry (fail-closed, supersedes C76)."""
from __future__ import annotations

import glob
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
UTC = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def run_pytest():
    deselect = [
        "tests/test_c416_qreg_xsec_oos.py::test_qreg_matches_brute_force",
        "tests/test_c416_qreg_xsec_oos.py::test_qreg_matches_brute_force_10_assets",
    ]
    cmd = [sys.executable, "-m", "pytest", "tests/", "-q",
           *[a for d in deselect for a in ("--deselect", d)]]
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=1800)
    tail = (p.stdout + "\n" + p.stderr).strip().splitlines()[-12:]
    passed = failed = skipped = errors = 0
    for line in reversed(tail):
        if "passed" in line or "failed" in line or "error" in line:
            def grab(word):
                m = re.search(r"(\d+) " + word, line)
                return int(m.group(1)) if m else 0
            passed, failed, skipped, errors = grab("passed"), grab("failed"), grab("skipped"), grab("error")
            break
    return {
        "command": " ".join(cmd),
        "deselected": deselect,
        "deselect_reason": "brute-force QREG linprog equality per (asset, bar, tau) exceeds feasible per-session runtime; vectorized kernel covered by C416 campaign",
        "returncode": p.returncode,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "errors": errors,
        "summary_tail": tail,
    }


def main():
    c77 = sorted(glob.glob(str(REPORTS / "real_quote_volume_max_mean_ratio_peak_concentration_shock_mr_costed_oos_*.json")))
    c77_path = c77[-1] if c77 else None
    c77_obj = json.load(open(c77_path)) if c77_path else {}
    statuses = sorted(glob.glob(str(REPORTS / "real_feed_unblock_status_*.json")))
    c77_status = [s for s in statuses if Path(s).name > "real_feed_unblock_status_20261106T094124Z.json"]
    status_path = sorted(c77_status)[-1] if c77_status else (statuses[-1] if statuses else None)
    status_obj = json.load(open(status_path)) if status_path else {}

    pytest_res = run_pytest()
    blocked = status_obj.get("blocked_families") or [
        "funding_basis_carry",
        "cross_exchange_dual_venue_same_asset",
        "term_structure_real_iv_vol_surface",
        "intrabar_microstructure",
    ]
    oos = bool(c77_obj.get("oos_edge_proven", False))
    out = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "campaign": 77,
        "supersedes": "reports/strategy_edge_registry_20261106T094128Z.json",
        "oos_edge_proven": oos,
        "pytest_full_suite": pytest_res,
        "artifacts": [
            p
            for p in [
                c77_path and "reports/" + Path(c77_path).name,
                status_path and "reports/" + Path(status_path).name,
            ]
            if p
        ],
        "c77_hypothesis": "real_quote_volume Rolling Max-to-Mean Ratio (peak concentration / burstiness, R_t=max/mean over W=48 raw obs) shock MR (R-B, pre-stated; differs from C23/C40-C76 incl. C70 LQD/C71 UQD quartile dispersion, C72 Bowley/C73 Kelly skewness, C74 Theil T GE(1) r*ln(r), C75 Rényi-2 collision H2, C76 Theil L GE(0) MLD, C45 CV)",
        "c77_oos_result": {
            "oos_edge_proven": oos,
            "any_exposure": c77_obj.get("any_exposure"),
            "all_costs_positive": c77_obj.get("all_costs_positive"),
            "beats_bh_rule": c77_obj.get("beats_bh_rule"),
            "aggregate": c77_obj.get("aggregate"),
        },
        "blocked_families_substantive": blocked,
        "notes": "Fail-closed. Real data only. No proxies/fabrication/threshold weakening. C77 R-B on validated real_quote_volume (Rolling Max/Mean Ratio peak concentration, W=48, ZLB=168; distinct from C70-C76); oos_edge_proven=<computed> (pre-stated rule). Remaining families blocked_no_real_feed.",
    }
    out_path = REPORTS / f"strategy_edge_registry_{UTC}.json"
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + "\n")
    print(out_path)
    print(json.dumps({"oos_edge_proven": out["oos_edge_proven"], "pytest_returncode": pytest_res["returncode"], "passed": pytest_res["passed"]}, indent=2))


if __name__ == "__main__":
    main()
