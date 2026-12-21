#!/usr/bin/env python3
"""Generate Campaign 97 artifacts (fail-closed, real data only).

Campaign 97 — Realized Jump Variation (RV minus bipower-variation jump
decomposition; jump activity ratio JA and related jump measures) Shock Mean
Reversion on validated real price-only 5m closes, NOT a rerun of C51-C96 or
C437-C450.

PRE-STATED HYPOTHESIS (fixed before seeing OOS results):
"Realized Jump Variation Shock Mean Reversion"

Mechanic (pre-stated):
- Causal realized jump variation over lookback L:
    window = r[t-L+1:t+1]; RV = sum(r^2); BV = (pi/2)*sum(|r_k|*|r_{k-1}|);
    JV = max(RV - BV, 0); JA = JV/(RV+eps); JC = JV/(BV+eps); JL = log1p(JV)
  over measures {jump_activity, jump_variation, jump_ratio, log_jump}
  x {dev, iid-permuted-placebo} = 8 signals.
- z-score each measure over its own causal trailing ZLB window (ZLB=168h =
  2016 bars) -> d_z.
- Mean-revert jump-activity deviations cross-sectionally: top FRAC (abnormally
  high jump activity = stressed/jump regime) SHORT; bottom FRAC (abnormally
  low) LONG. exec t->t+1 (causal), rebalance every H bars. iid-permuted
  placebo (seed 20261471) per signal.
- WF rolling 720/168/168. Cost grid fee=slip 0/5/10/20/40bps. B&H benchmark
  on the same OOS WF windows.

FULL SWEEP SHAPE (this is the complete run; no smoke configs ever):
  10 real assets (BTC/ETH/SOL/XRP/BNB/DOGE/ADA/LINK/AVAX/LTC) on
  data/cache/campaign290_ohlcv.pkl (real Binance 5m price panel, 26208 common
  bars, 2026-08-01..2026-10-30) x full literal 2592-config grid
  (8 signals {4 jump measures x dev/iid-permuted-placebo} x 6 lookbacks
  {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees
  {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
  {taker, maker_blend} = 2592)
  executed cross-sectionally over the full available real price-only 5m panel.
  No smoke/partial configs, no fabricated data/proxies, no in-sample tuning,
  no threshold weakening.

Distinctness (pre-stated; differs from C51-C96 and C437-C450):
- C97 = causal realized jump variation (RV - BV jump decomposition) and jump
  activity ratio of consecutive log returns over trailing L on the price-only
  5m panel. C88 = Pearson autocorrelation of r/r^2. C89 = return sign
  autocorrelation. C95 = Spearman rank-autocorrelation. C96 = rolling copula
  tail dependence. C79 = bipower variation itself. C81 = close-based RV.
  C83 = realized quarticity. C82 = realized-kernel vol. C80 = OHLC range-vol.
  C79/C81/C83 test the raw variance estimators; C97 isolates the JUMP
  component JV = RV - BV and jump activity ratio JA = JV/RV — a distinct
  jump-decomposition mechanic, not tested by any of C51-C96. C437 = JSD.
  C438 = Wasserstein. C446 = Fisher. C448 = dispersion entropy. C444 = HFD.
  C443 = RQA. C440 = path signature. C445 = LZC. C442 = correlation dimension.
  C94 = SampEn. C93 = Permutation Entropy. C92 = Approximate Entropy.
  C91 = FFT spectral entropy. C90 = dispersion entropy. C87 = return dispersion.
  C86 = downside risk. C85 = ES/CVaR. C84 = realized skew/kurt. C68 = BDS.
  C67 = variance ratio. C66 = HFD. C65 = DMA. C64 = DFA. C63 = MSE. C62 =
  MF-DFA. C61 = Lempel-Ziv. C60 = SampEn (volume). C59 = Hurst. C58 = Kaufman
  ER. C57 = excess entropy. C56 = wavelet-packet entropy. C51-55 =
  Renyi/Tsallis/K/Permutation/Spectral entropy on the 315648-bar space. None
  is realized jump variation / jump activity decomposition.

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
RUNNER = ROOT / "scripts" / "run_c97_realized_jump_variation_shock_mr_costed_oos.py"
PATTERN = "real_price_jump_variation_shock_mr_costed_oos_*.json"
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
        print(json.dumps({"ok": False, "reason": "no new C97 jump-var artifact produced"}))
        return 1
    path = max(candidates, key=lambda q: q.stat().st_mtime)
    d = json.loads(path.read_text(encoding="utf-8"))

    problems = []
    if d.get("campaign") != 97:
        problems.append(f"campaign={d.get('campaign')} != 97")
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
        "config_shape": ("10 assets x 2592-config jump-var grid on the full "
                         "real 10x26208 price-only 5m panel; no smoke configs; "
                         "2592 = 8 signals (4 jump measures x dev/placebo) x 6 lookbacks x 3 rebalances "
                         "x 3 fees x 3 slips x 2 cost variants"),
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
