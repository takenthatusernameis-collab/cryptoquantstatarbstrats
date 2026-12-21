#!/usr/bin/env python3
"""Generate Campaign 107 artifacts (fail-closed, real data only).

Campaign 107 — Cross-Sectional Intraday Price Efficiency Ratio (Kaufman ER)
Rank Shock Mean Reversion on validated real price-only 5m panel, NOT a rerun
of C51-C106.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"Cross-Sectional Intraday Price Efficiency Ratio (Kaufman ER) Rank Shock
Mean Reversion"

Mechanic (pre-stated):
- Per bar t, for each asset i compute over trailing measure-window L the price
  efficiency ratio er_i(t) = absolute close change over L divided by sum of
  absolute close-to-close changes over the L-bar window (Kaufman ER: path
  directness, 0 equals choppy random, 1 equals perfectly trending), with 4
  measure variants {er_cc close-to-close, er_hl net change over intraday
  ranges, er_log log-return ER, er_range current range vs mean range}.
- Cross-sectionally rank assets by er; rank_z_i(t) = cross-sectional z of
  asset i's rank. D(t) = mean er of top tercile minus mean er of bottom
  tercile (the cross-sectional efficiency spread). er_z(t) = causal trailing
  z-score of D(t) over ZLB=168h=2016 bars.
- when er_z(t) >= ENTRY_Z SHORT top FRAC=1/3 assets (most efficient/trending,
  fade trend exhaustion) and LONG bottom FRAC=1/3 assets (least efficient/
  choppy, expect trend emergence); when er_z(t) <= -ENTRY_Z flip direction;
  else flat. score_i(t) = sign * |er_z - ENTRY_Z| * rank_z_i when active else
  0 (sign flips on the -gate). exec t->t+1, rebalance every H bars;
  iid-permuted placebo (seed 20261483) per signal. WF rolling 720/168/168.
  Cost grid fee=slip 0/5/10/20/40bps. B&H benchmark on same OOS WF windows.

FULL SWEEP SHAPE (this is the complete run; no smoke configs ever):
  10 real assets (BTC/ETH/SOL/XRP/BNB/DOGE/ADA/LINK/AVAX/LTC) on
  data/cache/campaign290_ohlcv.pkl (real Binance 5m OHLC panel, 26208 common
  bars, 2026-08-01..2026-10-30) x full literal 2592-config grid
  (8 signals {4 ER measures x dev/iid-permuted-placebo} x 6 lookbacks
  {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,
  0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,
  maker_blend} = 2592)
  executed cross-sectionally over the full available real price-only 5m panel.
  No smoke/partial configs, no fabricated data/proxies, no in-sample tuning,
  no threshold weakening.

Distinctness (pre-stated; differs from C51-C106):
- C107 = CROSS-SECTIONAL INTRADAY PRICE EFFICIENCY RATIO (KAUFMAN ER) RANK
  SHOCK MEAN REVERSION (path directness = |net change| / sum of absolute step
  changes over trailing L, cross-sectionally ranked, gated by a causal z of
  the cross-sectional efficiency spread). Not entropy (C51-C59/C90-C94),
  not fractal/Hurst/DFA/DMA/HFD/corr-dim (C59-C69), not volume statistics
  (C70-C78), not close-to-close variance/vol/realized kernels/quarticity/
  skew-kurt (C79-C84), not risk/dispersion/autocorr/sign (C85-C89), not
  candlestick range-position (C98), not turning-point-rate/bar-gap (C99-C100),
  not return moments/extremes (C101), not range-based realized vol estimators
  single-asset (C102), not cross-pair lead-lag (C103), not cross-sectional
  realized-vol dispersion IQR (C104), not cross-sectional rank-based
  relative-strength momentum shock MR (C105 = trailing-return momentum), not
  cross-sectional intraday VWAP-deviation rank shock MR (C106 = z-scored
  signed close-VWAP deviation requiring closes AND volumes). Kaufman ER rank
  shock MR is price-only and absent from every prior campaign.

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
RUNNER = ROOT / "scripts" / "run_c107_price_efficiency_shock_mr_costed_oos.py"
PATTERN = "real_price_price_efficiency_shock_mr_costed_oos_*.json"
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
        print(json.dumps({"ok": False, "reason": "no new C107 price-efficiency artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 107:
        problems.append(f"campaign={d.get('campaign')} != 107")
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
        "config_shape": ("10 assets x 2592-config price-efficiency-shock MR grid on the full "
                         "real 10x26208 price-only 5m panel; no smoke configs; "
                         "2592 = 8 signals (4 ER measures x dev/placebo) x 6 "
                         "lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants"),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
