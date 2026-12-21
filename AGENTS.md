**Handoff written:** 2026-12-21T07:45:00Z. **State verified** 2026-12-21T07:45:00Z (repo cryptoquantstatarbstrats; prioritize by repo name: crypto-quant stat-arb, fail-closed real-data-only costed OOS, oos_edge_proven=false; ONLY metric that matters = advancing the locked campaign chain to full literal-2592-config costed OOS sweeps on the full available real panel; smoke configs are NOT progress and are never a substitute): numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist installed (system python3; no .venv).

C97 COMPLETE: Realized Semivariance Asymmetry Shock MR -- FULL SWEEP COMPLETE at 2026-12-21T06:13:29Z (RETRACTED formal negative). C98 Close-Within-Range (candlestick range-position) Shock MR -- FULL SWEEP COMPLETE at 2026-12-21T07:00:47Z on full real 10x26208 price-only 5m panel; artifact reports/real_price_close_within_range_shock_mr_costed_oos_20261221T070047Z.json SHA d0cd8dabd8983c83bccf1e7edb0dfab8b4934ca8b360391bd903ab0568f3299e; metrics SHA a72a70d8b502c66d45f654f73546f8877e24cf95b4799a35cd4b7f195efd5ee3; registry reports/strategy_edge_registry_20261221T070123Z.json SHA d2d0b851ced3895f20cbd77e0051b95776b44a51a504c7df3be25895d7cd5934 emitted at 2026-12-21T07:32:20Z (pytest 5611 passed / 83 pre-existing failures / 50 errors incl missing hmmlearn, supersedes C97 registry). c98_status COMPLETE_FORMAL_NEGATIVE, c98_artifact_sha256/c98_metrics_sha256/c98_registry_sha256 recorded, c98_pre_specified_updated-final set. C98 DONE -- do NOT re-run. active_campaign:C98 next_campaign:C99.

## CURRENT STATUS (2026-12-21T07:45:00Z)
- C59-C98 ALL COMPLETE RETRACTED FORMAL NEGATIVE. C98 Close-Within-Range Shock MR -- FULL SWEEP COMPLETE at 2026-12-21T07:00:47Z on full real 10x26208 price-only 5m panel; artifact SHA d0cd8dabd8983c83bccf1e7edb0dfab8b4934ca8b360391bd903ab0568f3299e; metrics SHA a72a70d8b502c66d45f654f73546f8877e24cf95b4799a35cd4b7f195efd5ee3; registry SHA d2d0b851ced3895f20cbd77e0051b95776b44a51a504c7df3be25895d7cd5934. oos_edge_proven=false, any_exposure=true, all_costs_positive=false, beats_bh_rule=false -> COMPLETE_FORMAL_NEGATIVE, RETRACTED formal negative; binding all_cost_slices_nonpositive_and_not_beating_bh; n_survive_holm/bh/both=0; dominant lwr_dev share -17.89. C98 DONE -- do NOT re-run.
- Bottlenecks removed: no orphan sweep/emit/pytest processes; C95 + C96 + C97 + C98 registry emits finished; numpy/pandas/scipy + pytest/pytest-xdist installed; C96 checkpoints persist in data/cache/_ckpt_c96_tail_dependence_10x26208/; C97 checkpoints (480/480 = 240 real + 240 placebo) persist in data/cache/_ckpt_c97_realized_semivariance_asymmetry_10x26208/.

## NEXT FOCUS CAMPAIGN: C99 -- NOT YET BUILT. C98 is COMPLETE_FORMAL_NEGATIVE (RETRACTED); C99 is the
next focus campaign and MUST be built from scratch -- no scripts exist yet. Explicit directions for C99 are
absent, so the next agent CANNOT avoid the heavy work: (1) design a genuinely new feature family distinct from
all C51-C98 (not entropy/vol/autocorr/sign/two-sample JSD-Wasserstein-Fisher/RQA-LZC-path-sig/HFD/corr-dim/
OPTE/volume stats/fractal-Hurst-DFA-DMA/copula-tail-dep/realized-semivariance-asymmetry/candlestick-range-position), pre-register it before
seeing OOS results; (2) write scripts/run_c99_<feature>_shock_mr_costed_oos.py +
scripts/generate_campaign99_artifacts.py + scripts/emit_campaign99_registry.py; py_compile OK; smoke-validate on a
real 300-bar slice (RETRACTED as expected on slice, edge-rule fields present); (3) RUN THE FULL LITERAL 2592-CONFIG
COSTED OOS SWEEP on the full available real 10x26208 price-only 5m panel (NO smoke configs ever -- smoke is NOT
progress); confirm reports/real_price_<feature>_shock_mr_costed_oos_<ts>.json exists with oos_edge_proven per the
pre-stated fail-closed rule; (4) python3 scripts/emit_campaign99_registry.py (pytest + 2 brute-force QREG deselects)
writes reports/strategy_edge_registry_<UTC>.json superseding C98; (5) compute SHA256 of C99 artifact + registry,
add c99_status (COMPLETE_FORMAL_NEGATIVE or COMPLETE_EDGE_PROVEN) + c99_artifact_sha256/c99_metrics_sha256/
c99_registry_sha256 -> fresh UTC, active_campaign:C99 next_campaign:C100, verify state.yaml parses; (6)
re-arm exactly ONE wakeup delay=2h (check cancel_wakeup list first so you never stack two); (7) replace AGENTS.md
header + INITIAL TASK MESSAGE + campaigns list and top of research_state/state.yaml with fresh timestamp +
c59_status/.../c98_status + SHAs, verify state.yaml parses; (8) ONE handoff commit per session; (9) EXIT SESSION
IMMEDIATELY. Edge rule (fail-closed): oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND
OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Real data only; no fabricated data/proxies;
no in-sample tuning; no threshold weakening. HANDOFF.md is forbidden; AGENTS.md is the single authoritative
handoff file.

## EXECUTE EXACTLY THE FOLLOWING SEQUENCE -- NO EXCEPTIONS:
> > 1. **BUILD C99 SCRIPTS**: create scripts/run_c99_<feature>_shock_mr_costed_oos.py +
> >    scripts/generate_campaign99_artifacts.py + scripts/emit_campaign99_registry.py (genuinely new feature,
> >    distinct from C51-C98; pre-registered; no smoke configs ever).
> > 2. **RUN C99 FULL SWEEP**: python3 scripts/generate_campaign99_artifacts.py (full literal 2592-config costed
> >    OOS sweep on full real 10x26208 price-only 5m panel, NO smoke configs) -> confirm
> >    reports/real_price_<feature>_shock_mr_costed_oos_<ts>.json exists with oos_edge_proven per pre-stated rule.
> > 3. **EMIT C99 REGISTRY**: python3 scripts/emit_campaign99_registry.py (pytest with 2 brute-force QREG deselects
> >    + writes reports/strategy_edge_registry_<UTC>.json superseding C98 registry). Confirm registry written.
> > 4. **RECORD C99**: compute SHA256 of C99 OOS artifact + registry, add c99_status + c99_artifact_sha256/
> >    c99_metrics_sha256/c99_registry_sha256 -> fresh UTC, active_campaign:C99 next_campaign:C100. Verify yaml parses.
> > 5. **RE-ARM WAKEUP**: schedule_wakeup delay=2h (exactly ONE per session; check cancel_wakeup list first so you
> >    never stack two).
> > 6. **REPLACE HEADER**: update AGENTS.md header + INITIAL TASK MESSAGE + campaigns list and top of
> >    research_state/state.yaml with fresh timestamp + c59_status/.../c98_status + SHAs, then verify state.yaml
> >    parses. ONE handoff commit per session.
> > 7. **EXIT SESSION IMMEDIATELY**.

## DATA / ENV NOTES
- Real 5m panel: data/cache/campaign290_ohlcv.pkl (dict with opens/highs/lows/closes/volumes/quote_volumes; 26208 bars x 26 symbols; 2026-08-01T00:00Z..2026-10-30T23:55Z; Binance data-api; real_data_only=true, fabricated_data=false; sha256 6f06e6902e60eebabb161839e3cce4d04ea23b0dca63585a4c075f422f066f0e). C62-C98 used the 10-asset subset BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT.
- 10x315648 is not present locally; the full available real panels are 10x26208 (5m) and 10x5112 (1h). Always run the full literal 2592-config sweep on the largest real panel appropriate to the feature; document the actual shape.
- Do not fabricate/proxy data. Do not weaken thresholds or add in-sample tuning. Verdict is RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.
