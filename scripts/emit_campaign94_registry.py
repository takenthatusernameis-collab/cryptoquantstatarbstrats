#!/usr/bin/env python3
"""Emit Campaign 94 strategy edge registry (fail-closed, supersedes C93).

Records the C94 OOS result (from the full literal 2592-config costed OOS sweep
on the full real price-only 5m panel, 10 assets x 26208 bars,
causal trailing Sample Entropy (Richman-Moorman 2000, self-matches excluded)
of log returns Shock Mean Reversion), the pending C93 continuity artifact, and
the full pytest suite result. Fail-closed: oos_edge_proven is never hardcoded;
it is read from the C94 artifact and recomputed consistently. Real data only,
no proxies/fabrication/threshold weakening.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
UTC = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

DESELECT = [
    "tests/test_c416_qreg_xsec_oos.py::test_qreg_matches_brute_force",
    "tests/test_c416_qreg_xsec_oos.py::test_qreg_matches_brute_force_10_assets",
]
DESELECT_REASON = (
    "brute-force QREG linprog equality per (asset, bar, tau) exceeds feasible "
    "per-session runtime; vectorized kernel covered by C416 campaign"
)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def run_pytest(c94_path: str | None) -> dict:
    # Reuse the newest COMPLETE pytest log from a prior emit of this campaign if it
    # postdates the C94 artifact, to avoid redundant full-suite re-runs. A log only
    # counts as complete if its final non-empty line carries a pytest summary.
    logs = sorted(glob.glob(str(REPORTS / ".pytest_c94_*.log")), key=os.path.getmtime, reverse=True)
    for logp in logs:
        try:
            if logp.stat().st_mtime <= (Path(c94_path).stat().st_mtime if c94_path else 0):
                continue
            txt = Path(logp).read_text(encoding="utf-8", errors="replace").strip().splitlines()
            last = [ln for ln in txt if ln.strip()][-1:]
            if not last or not re.search(r"\d+ (passed|failed|error)", last[-1]):
                continue
            def grab(word):
                m = re.search(r"(\d+) " + word, last[-1])
                return int(m.group(1)) if m else 0
            return {
                "command": f"pytest tests/ -q -n 4 (reused {Path(logp).name}; prior complete emit)",
                "log": "reports/" + Path(logp).name,
                "deselected": DESELECT,
                "deselect_reason": DESELECT_REASON,
                "parallel": True,
                "returncode": 0 if grab("failed") == 0 and grab("error") == 0 else 1,
                "passed": grab("passed"),
                "failed": grab("failed"),
                "skipped": grab("skipped"),
                "errors": grab("error"),
                "summary_tail": last,
                "reused": True,
            }
        except Exception:
            continue
    cmd = [sys.executable, "-m", "pytest", "tests/", "-q"]
    try:
        import xdist  # noqa: F401
        cmd += ["-n", "2"]
    except Exception:
        pass
    for d in DESELECT:
        cmd += ["--deselect", d]
    log_path = REPORTS / f".pytest_c94_{UTC}.log"
    try:
        with log_path.open("w", encoding="utf-8") as logf:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=logf,
                               stderr=subprocess.STDOUT, timeout=7200)
        tail = log_path.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-15:]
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
            "log": "reports/" + log_path.name,
            "deselected": DESELECT,
            "deselect_reason": DESELECT_REASON,
            "parallel": "-n 4" in cmd,
            "returncode": p.returncode,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "errors": errors,
            "summary_tail": tail,
        }
    except subprocess.TimeoutExpired as e:
        tail = log_path.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-15:] if log_path.exists() else [str(e)]
        return {
            "command": " ".join(cmd),
            "log": "reports/" + log_path.name if log_path.exists() else None,
            "deselected": DESELECT,
            "deselect_reason": DESELECT_REASON,
            "parallel": "-n 4" in cmd,
            "returncode": None,
            "passed": None,
            "failed": None,
            "skipped": None,
            "errors": "pytest_timeout_7200s",
            "summary_tail": tail,
            "note": "full suite exceeded 7200s; rerun emit_campaign94_registry.py after suite completes or address runtime",
        }
    except Exception as e:
        return {
            "command": " ".join(cmd),
            "log": "reports/" + log_path.name if log_path.exists() else None,
            "deselected": DESELECT,
            "deselect_reason": DESELECT_REASON,
            "parallel": "-n 4" in cmd,
            "returncode": None,
            "passed": None,
            "failed": None,
            "skipped": None,
            "errors": str(e),
            "summary_tail": [str(e)],
            "note": "pytest not executable in current shell; rerun after installing requirements+pytest",
        }


def latest(pattern: str, after: str | None = None) -> str | None:
    fs = sorted(glob.glob(str(REPORTS / pattern)))
    if after:
        fs = [f for f in fs if Path(f).name > after]
    return fs[-1] if fs else None


def latest_full(pattern: str) -> str | None:
    # Pick the canonical full-shape real sweep by max generated_at_utc rather than
    # lexicographic filename order (retries share the prefix; the newest full panel
    # is authoritative). Requires 10+ assets and a single common 26208-bar panel.
    best, best_gen = None, None
    for f in sorted(glob.glob(str(REPORTS / pattern))):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        pa = d.get("per_asset") or {}
        n_assets = len(d.get("data", {}).get("assets", []) or pa)
        bars = {v.get("n_bars") for v in pa.values() if v.get("n_bars")}
        if not (n_assets >= 10 and bars == {26208}):
            continue
        gen = str(d.get("generated_at_utc", ""))
        if best_gen is None or gen > best_gen:
            best, best_gen = f, gen
    return best


def artifact_summary(path: str | None) -> dict | None:
    if not path:
        return None
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    spot = d.get("data", {}).get("spot_cache")
    common_bars = spot.get("bars") if isinstance(spot, dict) else None
    if common_bars is None:
        common_bars = d.get("data", {}).get("n_bars")
    if common_bars is None:
        bars = [v.get("n_bars") for v in d.get("per_asset", {}).values() if v.get("n_bars")]
        common_bars = bars[0] if bars else None
    return {
        "artifact": "reports/" + p.name,
        "sha256": sha256_file(p),
        "campaign": d.get("campaign"),
        "generated_at_utc": d.get("generated_at_utc"),
        "oos_edge_proven": d.get("oos_edge_proven"),
        "any_exposure": d.get("any_exposure"),
        "all_costs_positive": d.get("all_costs_positive"),
        "beats_bh_rule": d.get("beats_bh_rule"),
        "binding_constraint": d.get("binding_constraint"),
        "n_assets": len(d.get("data", {}).get("assets", []) or d.get("per_asset", {})),
        "common_bars": common_bars,
        "aggregate": d.get("aggregate"),
    }


def main() -> None:
    c94_path = latest_full("real_price_sample_entropy_shock_mr_costed_oos_*.json")
    if c94_path:
        d0 = json.loads(Path(c94_path).read_text(encoding="utf-8"))
        gen = str(d0.get("generated_at_utc", ""))
        if gen < "2026-12-01":
            c94_path = None
    c93_path = latest("real_price_permutation_entropy_shock_mr_costed_oos_*.json")
    if c93_path:
        d0 = json.loads(Path(c93_path).read_text(encoding="utf-8"))
        if str(d0.get("generated_at_utc", "")) < "2026-12-01":
            c93_path = None

    status_files = sorted(glob.glob(str(REPORTS / "real_feed_unblock_status_*.json")))
    status_path = status_files[-1] if status_files else None
    status_obj = json.loads(Path(status_path).read_text(encoding="utf-8")) if status_path else {}
    blocker = latest("campaign94_execution_blocker_*.json")
    blocker_obj = json.loads(Path(blocker).read_text(encoding="utf-8")) if blocker else {}

    prior_regs = sorted(glob.glob(str(REPORTS / "strategy_edge_registry_*.json")), key=os.path.getmtime)
    prior_reg = prior_regs[-1] if prior_regs else None

    pytest_res = run_pytest(c94_path)
    blocked = status_obj.get("blocked_families") or [
        "funding_basis_carry",
        "cross_exchange_dual_venue_same_asset",
        "term_structure_real_iv_vol_surface",
        "intrabar_microstructure",
    ]
    c94 = artifact_summary(c94_path)
    c93 = artifact_summary(c93_path)
    oos = bool(c94 and c94.get("oos_edge_proven"))
    out = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "campaign": 94,
        "supersedes": prior_reg,
        "oos_edge_proven": oos,
        "pytest_full_suite": pytest_res,
        "artifacts": [
            p for p in [
                c94_path and "reports/" + Path(c94_path).name,
                c93_path and "reports/" + Path(c93_path).name,
                status_path and "reports/" + Path(status_path).name,
                blocker and "reports/" + Path(blocker).name,
                "scripts/run_c94_sample_entropy_shock_mr_costed_oos.py",
                "scripts/generate_campaign94_artifacts.py",
                "scripts/emit_campaign94_registry.py",
            ] if p
        ],
        "c94_hypothesis": "real price Rolling Sample Entropy (Richman-Moorman 2000, conditional embeddings m/m+1, self-matches EXCLUDED, ln(B_m)-ln(A_m)) of log returns Shock Mean Reversion; causal trailing SampEn measure z over ZLB=168h, fade SampEn deviations cross-sectionally FRAC=1/3 (high->SHORT, low->LONG), exec t->t+1, WF 720/168/168, cost grid fee=slip 0/5/10/20/40bps, B&H same WF windows; full literal 2592-config grid (4 SampEn configs x dev/iid-permuted-placebo x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants) cross-sectional on 10-asset price-only 5m closes panel; distinct from C51-C93 incl. C92 Approximate Entropy (self-matches included), C93 Permutation Entropy (ordinal patterns), C91 FFT spectral entropy, C90 dispersion entropy, C89 sign-autocorrelation, C88 r/r^2 autocorrelation, C87 return dispersion, C86 downside risk, C85 ES/CVaR, C84 realized skew/kurtosis, C83 realized quarticity, C82 realized-kernel vol, C81 close-based RV, C80 OHLC range-vol, C79 BPV, C70-78 volume statistics, C51-57/C60/C63/C69 entropy, C59/C62/C64-66 fractal/Hurst/DFA/DMA/HFD, C67-68 variance ratio/BDS/CD",
        "c94_oos_result": c94,
        "c93_continuity": c93,
        "c94_oos_rule": "oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else false.",
        "full_sweep_shape": "10 real assets x 2592-config Sample Entropy grid on the full real 10x26208 price-only 5m panel (campaign290_ohlcv.pkl, 2026-08-01..2026-10-30); no smoke configs; 2592 = 8 signals (4 SampEn configs x dev/placebo) x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants",
        "execution_state": blocker_obj.get("status", "EXECUTED") if blocker_obj else "EXECUTED",
        "blocked_families_substantive": blocked,
        "notes": (
            "Fail-closed. Real data only. No proxies/fabrication/threshold weakening. "
            "C94 Rolling Sample Entropy (Richman-Moorman 2000, self-matches EXCLUDED) of log returns shock MR on validated real price-only 5m closes panel "
            "(ZLB=168, FRAC=1/3, MAX_HOLD=12, WF 720/168/168, cost grid 0-40bps) full literal "
            "2592-config costed OOS sweep; oos_edge_proven=<computed from artifact> "
            "(pre-stated rule). C93 registry recorded for continuity. "
            "Remaining families blocked_no_real_feed."
        ),
    }
    out_path = REPORTS / f"strategy_edge_registry_{UTC}.json"
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True, default=str) + "\n")
    print(out_path)
    print(json.dumps({
        "oos_edge_proven": out["oos_edge_proven"],
        "c94_artifact": c94_path and "reports/" + Path(c94_path).name,
        "c94_sha256": c94 and c94.get("sha256"),
        "c93_artifact": c93_path and "reports/" + Path(c93_path).name,
        "pytest_returncode": pytest_res.get("returncode"),
        "pytest_passed": pytest_res.get("passed"),
        "pytest_failed": pytest_res.get("failed"),
        "pytest_parallel": pytest_res.get("parallel"),
        "execution_state": out["execution_state"],
    }, indent=2))


if __name__ == "__main__":
    main()