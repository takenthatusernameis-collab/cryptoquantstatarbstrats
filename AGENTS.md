**Handoff written:** 2026-12-22T15:07:28Z. **State verified** 2026-12-22T15:07:28Z

## AUTHORITATIVE STATUS
Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Focus: fail-closed, real-data-only costed OOS edge validation. oos_edge_proven=false.
C112 CLOSED. C113-C127 DONE (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, full literal 2592-config costed OOS sweeps on the real 10x26208 5m panel unless noted).
C128 DONE 20261222T142816Z — Cross-Sectional Intraday Kyle-Price-Impact (KIP) Shock Mean Reversion (kip), COMPLETE_FORMAL_NEGATIVE/RETRACTED, n_trials=2592, oos_edge_proven=false. Artifact reports/real_price_kyle_price_impact_shock_mr_costed_oos_20261222T142816Z.json; metrics data/cache/campaign128_kip_metrics.npz. SHAs recorded in research_state/state.yaml.
C129 DONE 20261222T150656Z — Cross-Sectional Intraday Roll-Implied Effective Spread (ROLL) Shock Mean Reversion (roll_eff/roll_abs/roll_volnorm/roll_rel), COMPLETE_FORMAL_NEGATIVE/RETRACTED, n_trials=2592, oos_edge_proven=false. Artifact reports/real_price_roll_effective_spread_shock_mr_costed_oos_20261222T150656Z.json; metrics data/cache/campaign129_roll_metrics.npz SHAs recorded in research_state/state.yaml.
C130 NEXT FOCUS — PRE-SPECIFY: next genuinely new feature family distinct from every C51-C129 campaign. Pre-registration FIXED BEFORE seeing OOS results. Runner scripts/run_c130_<feature>_shock_mr_costed_oos.py to be written (py_compile OK). Full literal 2592-config costed OOS sweep on the real 10x26208 5m panel is REQUIRED next (NO smoke configs as evidence, NO --max-bars).

Full per-campaign SHAs, metrics SHAs, report SHAs, grid arithmetic, dominant signals, and status details: research_state/state.yaml (source of truth). AGENTS.md is the single durable handoff; HANDOFF.md is forbidden.

## INITIAL TASK MESSAGE (single durable handoff = AGENTS.md) — C129 DONE / C130 NEXT FOCUS
[written 2026-12-22T15:07:28Z] C129 is COMPLETE (COMPLETE_FORMAL_NEGATIVE/RETRACTED) — full literal 2592-config costed OOS sweep complete 20261222T150656Z on the real 10x26208 5m panel (NO smoke configs, NO --max-bars). oos_edge_proven=false. No further C129 work needed.

C130 is NEXT FOCUS and MUST PRE-SPECIFY the next genuinely new feature family (distinct from every C51-C129 campaign). Pre-registration is FIXED BEFORE seeing OOS results. Runner scripts/run_c130_<feature>_shock_mr_costed_oos.py to be written (py_compile OK — smoke is validation, NOT progress).

THE ONLY TASK FOR THIS SESSION: RUN THE FULL literal 2592-config costed OOS sweep on the full real 10x26208 5m panel (data/cache/campaign290_ohlcv.pkl, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01..2026-10-30):
  python3 scripts/run_c130_<feature>_shock_mr_costed_oos.py
  NO smoke configs ever. NO --max-bars ever. No fabricated data/proxies. No in-sample tuning. No threshold weakening.

Then:
  -> confirm reports/real_price_<feature>_shock_mr_costed_oos_<ts>.json with n_trials=2592 and oos_edge_proven per the pre-stated fail-closed rule
  -> compute SHA256 of metrics.npz + artifact + every report
  -> record c130_status (COMPLETE_FORMAL_NEGATIVE or COMPLETE_EDGE_PROVEN) + all SHAs in research_state/state.yaml (active_campaign:C130 next_campaign:C131 latest_campaign_done:C130 fresh UTC)
  -> verify yaml parses
  -> refresh AGENTS.md header + INITIAL TASK MESSAGE + campaigns list with fresh UTC
  -> commit ONLY if explicitly requested -> EXIT SESSION

Fail-closed, real data only, full literal-2592-config costed OOS sweep, no smoke configs ever as evidence, no fabricated data/proxies, no in-sample tuning, no threshold weakening. Edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE.

Heavy work is mandatory: a smoke or single-config result is NOT progress and never substitutes for the full literal sweep. ONLY metric that matters = advancing the locked campaign chain to full literal-2592-config costed OOS sweeps on the full available real panel.

## DATA / ENV NOTES
- Real 5m price panel: data/cache/campaign290_ohlcv.pkl (dict with opens/highs/lows/closes/volumes/quote_volumes; 26208 bars x 26 symbols; 10-asset subset BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT; 2026-08-01T00:00Z..2026-10-30T23:55Z; Binance data-api; real_data_only=true, fabricated_data=false). C62-C128 used the 10-asset subset. 10x315648 is not present locally; the full available real panels are 10x26208 (5m) and 10x5112 (1h). Always run the full literal sweep on the largest real panel appropriate to the feature; document the actual shape.
- numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist expected (system python3; no .venv) — if missing, `pip install numpy pandas scipy pytest pytest-xdist`.
- Do not fabricate/proxy data. Do not weaken thresholds or add in-sample tuning. Verdict is RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.

## CAMPAIGNS STATUS LIST
c59_status=COMPLETE_FORMAL_NEGATIVE c60_status=COMPLETE_FORMAL_NEGATIVE c61_status=COMPLETE_FORMAL_NEGATIVE c62_status=COMPLETE_FORMAL_NEGATIVE c63_status=COMPLETE_FORMAL_NEGATIVE c64_status=COMPLETE_FORMAL_NEGATIVE c65_status=COMPLETE_FORMAL_NEGATIVE c66_status=COMPLETE_FORMAL_NEGATIVE c67_status=COMPLETE_FORMAL_NEGATIVE c68_status=COMPLETE_FORMAL_NEGATIVE c69_status=COMPLETE_FORMAL_NEGATIVE c70_status=COMPLETE_FORMAL_NEGATIVE c71_status=COMPLETE_FORMAL_NEGATIVE c72_status=COMPLETE_FORMAL_NEGATIVE c73_status=COMPLETE_FORMAL_NEGATIVE c74_status=COMPLETE_FORMAL_NEGATIVE c75_status=COMPLETE_FORMAL_NEGATIVE c76_status=COMPLETE_FORMAL_NEGATIVE c77_status=COMPLETE_FORMAL_NEGATIVE c78_status=COMPLETE_FORMAL_NEGATIVE c79_status=COMPLETE_FORMAL_NEGATIVE c80_status=COMPLETE_FORMAL_NEGATIVE c81_status=COMPLETE_FORMAL_NEGATIVE c82_status=COMPLETE_FORMAL_NEGATIVE c83_status=COMPLETE_FORMAL_NEGATIVE c84_status=COMPLETE_FORMAL_NEGATIVE c85_status=COMPLETE_FORMAL_NEGATIVE c86_status=COMPLETE_FORMAL_NEGATIVE c87_status=COMPLETE_FORMAL_NEGATIVE c88_status=COMPLETE_FORMAL_NEGATIVE c89_status=COMPLETE_FORMAL_NEGATIVE c90_status=COMPLETE_FORMAL_NEGATIVE c91_status=COMPLETE_FORMAL_NEGATIVE c92_status=COMPLETE_FORMAL_NEGATIVE c93_status=COMPLETE_FORMAL_NEGATIVE c94_status=COMPLETE_FORMAL_NEGATIVE c95_status=COMPLETE_FORMAL_NEGATIVE c96_status=COMPLETE_FORMAL_NEGATIVE c97_status=COMPLETE_FORMAL_NEGATIVE c98_status=COMPLETE_FORMAL_NEGATIVE c99_status=COMPLETE_FORMAL_NEGATIVE c100_status=COMPLETE_FORMAL_NEGATIVE c101_status=COMPLETE_FORMAL_NEGATIVE c102_status=COMPLETE_FORMAL_NEGATIVE c103_status=COMPLETE_FORMAL_NEGATIVE c104_status=COMPLETE_FORMAL_NEGATIVE c105_status=COMPLETE_FORMAL_NEGATIVE c106_status=COMPLETE_FORMAL_NEGATIVE c107_status=COMPLETE_FORMAL_NEGATIVE c108_status=COMPLETE_FORMAL_NEGATIVE c109_status=COMPLETE_FORMAL_NEGATIVE c110_status=COMPLETE_FORMAL_NEGATIVE c111_status=COMPLETE_FORMAL_NEGATIVE c112_status=CLOSED c113_status=COMPLETE_FORMAL_NEGATIVE c114_status=COMPLETE_FORMAL_NEGATIVE c115_status=COMPLETE_FORMAL_NEGATIVE c116_status=COMPLETE_FORMAL_NEGATIVE c117_status=COMPLETE_FORMAL_NEGATIVE c118_status=COMPLETE_FORMAL_NEGATIVE c119_status=COMPLETE_FORMAL_NEGATIVE c120_status=COMPLETE_FORMAL_NEGATIVE c121_status=COMPLETE_FORMAL_NEGATIVE c122_status=COMPLETE_FORMAL_NEGATIVE c123_status=COMPLETE_FORMAL_NEGATIVE c124_status=COMPLETE_FORMAL_NEGATIVE c125_status=COMPLETE_FORMAL_NEGATIVE c126_status=COMPLETE_FORMAL_NEGATIVE c127_status=COMPLETE_FORMAL_NEGATIVE c128_status=COMPLETE_FORMAL_NEGATIVE c129_status=COMPLETE_FORMAL_NEGATIVE
