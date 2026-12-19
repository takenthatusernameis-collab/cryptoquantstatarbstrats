#!/usr/bin/env python3
"""Generate Campaign 80 artifacts (fail-closed, real data only).

Campaign 80 — Price Rolling Range Volatility (Parkinson / Garman-Klass /
Rogers-Satchell / Epstein-Schmidt) Shock Mean Reversion on validated real
price-only 5m OHLC, NOT a rerun of C23/C40–C79.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"Price Rolling Range Volatility Shock Mean Reversion"

Mechanic (pre-stated):
- For each asset, compute causal trailing range-based volatility (Parkinson,
  Garman-Klass, Rogers-Satchell, Epstein-Schmidt over OHLC) smoothed over a
  lookback window W=L, then z-scored over a causal ZLB window (ZLB=168h) ->
  d_z.
- Mean-revert range-vol shock deviations (fade deviations):
  cross-sectional ranks: top FRAC (abnormally high range-vol) -> SHORT;
  bottom FRAC (abnormally low range-vol) -> LONG; |d_z| < EXIT_Z -> no new
  entry (rank-based gating).
- Exit when signal decays, hold >= MAX_HOLD (12h), or signal flips.
- Execution shift t -> t+1 (causal). WF rolling 720/168/168. Cost grid
  fee=slip 0/5/10/20/40bps. B&H benchmark on the same OOS WF windows.

FULL SWEEP SHAPE (this is the complete run; no smoke configs ever):
  10 real assets (BTC/ETH/SOL/XRP/BNB/DOGE/ADA/LINK/AVAX/LTC) on
  data/cache/campaign290_ohlcv.pkl (real Binance 5m OHLC panel, 26208 common
  bars, 2026-08-01..2026-10-30) x full literal 2592-config grid
  (8 signals {parkinson/garman_klass/rogers_satchell/epstein_schmidt dev +
  iid-permuted placebo seed 20261469} x 6 lookbacks {60,120,240,480,960,1920}
  x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010}
  x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker, maker_blend} = 2592)
  executed cross-sectionally over the full available real price-only 5m panel.
  No smoke/partial configs, no fabricated data/proxies, no in-sample tuning,
  no threshold weakening.

Distinctness (pre-stated; differs from C23/C40-C79):
- C80 is the first campaign in the C59-C80 stat-arb chain to trade a causal
  trailing OHLC range-based volatility deviation (Parkinson/GK/RS/ES) on the
  price-only 5m panel. Not a bipower-variation/jump-robust-RV adjacent-return
  transform (C79), not a quantile dispersion/asymmetry (C66-73), not an
  entropy (C51-57, C60, C63, C69), not a fractal/Hurst/DFA/DMA/HFD
  (C59, C62, C64-66), not a variance ratio/BDS/correlation dimension
  (C67-68), not a volume statistic (C70-78).
- Not tested in C23/C40-C79: no prior range-vol shock mean-reversion transform
  on the price-only 5m panel.

Edge rule (pre-stated, fail-closed): oos_edge_proven=true IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same
WF windows. Else false. No in-sample tuning, no threshold weakening, no
fabricated data/proxies.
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
RUNNER = ROOT / "scripts" / "run_c80_parkinson_vol_shock_mr_costed_oos.py"
PATTERN = "real_price_parkinson_range_vol_shock_mr_costed_oos_*.json"
ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT",
          "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT"]
COST_GRID = [(0, 0), (5, 5), (10, 10), (20, 20), (40, 40)]
EXPECTED_BARS = 26208
EXPECTED_ASSETS = 10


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
        print(json.dumps({"ok": False, "reason": "no new C80 artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 80:
        problems.append(f"campaign={d.get('campaign')} != 80")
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
    for key in ("oos_edge_proven", "any_exposure", "all_costs_positive",
                "beats_bh_rule", "binding_constraint"):
        if key not in d:
            problems.append(f"missing top-level field {key}")

    if problems:
        print(json.dumps({"ok": False, "artifact": str(path), "problems": problems},
                         indent=2))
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
        "n_assets": len(assets) if assets else None,
        "common_bars": bars,
        "config_shape": ("10 assets x 2592-config range-vol grid on the full real "
                         "10x26208 price-only 5m panel; no smoke configs; "
                         "2592 = 8 signals x 6 lookbacks x 3 rebalances x 3 fees "
                         "x 3 slips x 2 cost variants"),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
