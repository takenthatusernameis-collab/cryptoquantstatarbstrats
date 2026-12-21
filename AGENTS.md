**Handoff written:** 2026-12-21T04:15:43Z. **State verified** 2026-12-21T04:15:43Z (repo cryptoquantstatarbstrats; prioritize by repo name: crypto-quant stat-arb, fail-closed real-data-only costed OOS, oos_edge_proven=false; ONLY metric that matters = advancing the locked campaign chain to full literal-2592-config costed OOS sweeps on the full available real panel; smoke configs are NOT progress and are never a substitute): numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist installed (system python3; no .venv).

## CURRENT STATUS (2026-12-21T04:15:43Z)
- C59-C96 ALL COMPLETE RETRACTED FORMAL NEGATIVE. C96 Rolling Tail Dependence (copula lambda_u/lambda_l of consecutive standardized log returns) Shock MR -- FULL SWEEP COMPLETE at 2026-12-21T03:16:51Z on full real 10x26208 price-only 5m panel; artifact SHA e479aa1d6cbb302de1a82760caa66f8c0c044c5bc7a3d7227e85950db258876b; metrics SHA 8c861d1ae234215d29b524396e34f32727f3f201c420adedcc11f0738b6067c4; registry reports/strategy_edge_registry_20261221T031714Z.json SHA 8f3d1b2b2bab8171f85b42d23728bcc0a40218827133757f9942e3661a746fa5 emitted at 2026-12-21T03:50:46Z (pytest 5611 passed, supersedes C95 registry). c96_status COMPLETE_FORMAL_NEGATIVE, c96_registry_sha256 recorded, c96_pre_specified_updated-final set. C96 DONE -- do NOT re-run.
- Bottlenecks removed: no orphan sweep/emit/pytest processes; C95 + C96 registry emits finished; numpy/pandas/scipy + pytest/pytest-xdist installed; C96 checkpoints (480/480) persist in data/cache/_ckpt_c96_tail_dependence_10x26208/.
- active_campaign:C96 next_campaign:C97. c96_status recorded COMPLETE_FORMAL_NEGATIVE. C97 has NO scripts yet -- it is the next focus campaign and must be BUILT (see below).

## NEXT FOCUS CAMPAIGN: C97 -- NOT YET BUILT. C96 is COMPLETE_FORMAL_NEGATIVE (RETRACTED); C97 is the
next focus campaign and MUST be built from scratch -- no scripts exist yet. Explicit directions for C97 are
absent, so the next agent CANNOT avoid the heavy work: (1) design a genuinely new feature family distinct from
all C51-C96 (not entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-Fisher/RQA-LZC-path-sig/HFD/corr-dim/
OPTE/volume stats/fractal-Hurst-DFA-DMA/copula-tail-dep), pre-register it before seeing OOS results; (2) write
scripts/run_c97_<feature>_shock_mr_costed_oos.py + scripts/generate_campaign97_artifacts.py +
scripts/emit_campaign97_registry.py; py_compile OK; smoke-validate on a real 300-bar slice (RETRACTED as
expected on slice, edge-rule fields present); (3) RUN THE FULL LITERAL 2592-CONFIG COSTED OOS SWEEP on the full
available real 10x26208 price-only 5m panel (NO smoke configs ever -- smoke is NOT progress); confirm
reports/real_price_<feature>_shock_mr_costed_oos_<ts>.json exists with oos_edge_proven per the pre-stated fail-closed
rule; (4) python3 scripts/emit_campaign97_registry.py (pytest + 2 brute-force QREG deselects) writes
reports/strategy_edge_registry_<UTC>.json superseding C96; (5) compute SHA256 of C97 artifact + registry,
add c97_status (COMPLETE_FORMAL_NEGATIVE or COMPLETE_EDGE_PROVEN) + c97_artifact_sha256/c97_metrics_sha256/
c97_registry_sha256 -> fresh UTC, active_campaign:C97 next_campaign:C98, verify state.yaml parses; (6)
re-arm exactly ONE wakeup delay=2h (check cancel_wakeup list first so you never stack two); (7) replace AGENTS.md
header + INITIAL TASK MESSAGE + campaigns list and top of research_state/state.yaml with fresh timestamp +
c59_status/.../c96_status + SHAs, verify state.yaml parses; (8) ONE handoff commit per session; (9) EXIT SESSION
IMMEDIATELY. Edge rule (fail-closed): oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND
OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Real data only; no fabricated data/proxies;
no in-sample tuning; no threshold weakening. HANDOFF.md is forbidden; AGENTS.md is the single authoritative
handoff file.

## EXECUTE EXACTLY THE FOLLOWING SEQUENCE -- NO EXCEPTIONS:
> > 1. **BUILD C97 SCRIPTS**: create scripts/run_c97_<feature>_shock_mr_costed_oos.py +
> >    scripts/generate_campaign97_artifacts.py + scripts/emit_campaign97_registry.py (genuinely new feature,
> >    distinct from C51-C96; pre-registered; no smoke configs ever).
> > 2. **RUN C97 FULL SWEEP**: python3 scripts/generate_campaign97_artifacts.py (full literal 2592-config costed
> >    OOS sweep on full real 10x26208 price-only 5m panel, NO smoke configs) -> confirm
> >    reports/real_price_<feature>_shock_mr_costed_oos_<ts>.json exists with oos_edge_proven per pre-stated rule.
> > 3. **EMIT C97 REGISTRY**: python3 scripts/emit_campaign97_registry.py (pytest with 2 brute-force QREG deselects
> >    + writes reports/strategy_edge_registry_<UTC>.json superseding C96 registry). Confirm registry written.
> > 4. **RECORD C97**: compute SHA256 of C97 OOS artifact + registry, add c97_status + c97_artifact_sha256/
> >    c97_metrics_sha256/c97_registry_sha256 -> fresh UTC, active_campaign:C97 next_campaign:C98. Verify yaml parses.
> > 5. **RE-ARM WAKEUP**: schedule_wakeup delay=2h (exactly ONE per session; check cancel_wakeup list first so you
> >    never stack two).
> > 6. **REPLACE HEADER**: update AGENTS.md header line + INITIAL TASK MESSAGE + campaigns list and top of
> >    research_state/state.yaml with fresh timestamp + c59_status/.../c96_status + SHAs, then verify state.yaml
> >    parses. ONE handoff commit per session.
> > 7. **EXIT SESSION IMMEDIATELY**.

## DATA / ENV NOTES
- Real 5m panel: data/cache/campaign290_ohlcv.pkl (dict with opens/highs/lows/closes/volumes/quote_volumes; 26208 bars x 26 symbols; 2026-08-01T00:00Z..2026-10-30T23:55Z; Binance data-api; real_data_only=true, fabricated_data=false; sha256 6f06e6902e60eebabb161839e3cce4d04ea23b0dca63585a4c075f422f066f0e). C62-C95 used the 10-asset subset BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT.
- 10x315648 is not present locally; the full available real panels are 10x26208 (5m) and 10x5112 (1h). Always run the full literal 2592-config sweep on the largest real panel appropriate to the feature; document the actual shape.
- Do not fabricate/proxy data. Do not weaken thresholds or add in-sample tuning. Verdict is RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.
