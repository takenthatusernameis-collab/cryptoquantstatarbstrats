#!/usr/bin/env python3
"""Generate Campaign 103 artifacts (fail-closed, real data only).

Campaign 103 — Cross-Sectional Lead-Lag Shock Mean Reversion on validated real
price-only 5m log-return panel, NOT a rerun of C51-C102.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"Cross-Sectional Lead-Lag Shock Mean Reversion"

Mechanic (pre-stated):
- For each bar t and asset pair (i,j): standardized log returns z_i(t) = causal
  trailing z of log return over measure-window L; lead-lag cross-correlation
  rho_ij(ell) = corr(z_i(t-ell), z_j(t)) for ell in 0..LEAD_MAX_LAG (causal);
  lead_ij = max_ell rho_ij, follow_ij = max_ell rho_ji. Four per-asset measures
  (net_lead_corr, lead_strength, market_lead_lag, lead_abs_minus_follow), each
  z-scored over causal trailing ZLB=168h=2016 bars.
- Direction from lead-lag sign: leader (high net lead-lag) ranks high -> SHORT
  fade (top FRAC=1/3 SHORT); laggard -> LONG fade (bottom FRAC=1/3 LONG).
  exec t->t+1, rebalance every H bars. iid-permuted placebo (seed 20261483)
  per signal. WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps.
  B&H benchmark on same OOS WF windows.

FULL SWEEP SHAPE (this is the complete run; no smoke configs ever):
  10 real assets (BTC/ETH/SOL/XRP/BNB/DOGE/ADA/LINK/AVAX/LTC) on
  data/cache/campaign290_ohlcv.pkl (real Binance 5m OHLC panel, 26208 common
  bars, 2026-08-01..2026-10-30) x full literal 2592-config grid
  (8 signals {4 lead-lag measures x dev/iid-permuted-placebo} x 6 lookbacks
  {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
  {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
  {taker, maker_blend} = 2592)
  executed cross-sectionally over the full available real price-only 5m panel.
  No smoke/partial configs, no fabricated data/proxies, no in-sample tuning,
  no threshold weakening.

Distinctness (pre-stated; differs from C51-C102):
- C103 = causal cross-pair lead-lag co-movement (lead vs follow
  cross-correlation at multiple lags) aggregated to a per-asset leader/laggard
  score, z-scored over ZLB, fade extremes cross-sectionally. C102 = causal
  OHLC intraday range volatility (Parkinson/GK/Rogers-Satchell/Yang-Zhang).
  C101 = return moment/extreme statistics. C100 = turning-point-rate topology;
  C99 = bar-to-bar gap; C98 = candlestick range-position; C97 = realized
  semivariance asymmetry; C96 = copula tail-dep; C95 = Spearman rank
  autocorr; C80 = Parkinson/GK/RS/ES smoothed range-vol (no YZ); C79-84 =
  close-to-close variance/vol; C70-78 = volume statistics;
  C51-C69/C90-C94 = entropy/fractal/Hurst/DFA/DMA/HFD/corr-dim/autocorr.
  Lead-lag cross-correlation (not autocorrelation, not variance, not range) is
  absent from every prior campaign.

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
RUNNER = ROOT / "scripts" / "run_c103_leadlag_shock_mr_costed_oos.py"
PATTERN = "real_price_leadlag_shock_mr_costed_oos_*.json"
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
        print(json.dumps({"ok": False, "reason": "no new C103 lead-lag artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 103:
        problems.append(f"campaign={d.get('campaign')} != 103")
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
        "config_shape": ("10 assets x 2592-config lead-lag shock MR grid on the full "
                         "real 10x26208 price-only 5m log-return panel; no smoke configs; "
                         "2592 = 8 signals (4 lead-lag measures x dev/placebo) x 6 "
                         "lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants"),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())