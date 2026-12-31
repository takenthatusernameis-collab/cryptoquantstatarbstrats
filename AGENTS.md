## CURRENT AUTHORITATIVE HANDOFF (2026-12-31T01:49:42Z — supersedes ALL older blocks)

### INITIAL TASK FOR NEXT AGENTIC SESSION (timestamped 2026-12-31T01:49:42Z)

C1-C183 FROZEN — do NOT re-run. C183 (cross_sectional_volume_weighted_true_range_dispersion_shock_mean_reversion, VWTRD — volume-weighted VARIANCE/2nd central moment of Wilder true range) COMPLETE_FORMAL_NEGATIVE/RETRACTED 2026-12-31T01:01:17Z via run_c183_... --workers 8 (NO substitutes). C184 is the active + next campaign. Family: cross_sectional_volume_weighted_true_range_skewness_shock_mean_reversion (VWTRS) — volume-weighted THIRD central moment (skewness) of Wilder true range — genuinely new, distinct from C1-C183 (C180 RWAC TR-level autocorrelation; C181 VWTRMA TR-momentum autocorrelation; C182 VWTR2AC TR-squared autocorrelation; C183 VWTRD TR-variance/2nd moment); NOT entropy/fractal/legacy.

BOTTLENOCKS REMOVED: all C184 scripts (build, core, preflight, selftest, runner) were hardcoded to campaign 183 (meta/prov/artifacts/metrics-cache/report filenames/selftest campaign check) — fixed to 184 across scripts/c184_core.py, scripts/preflight_c184.py, scripts/run_c184_...costed_oos.py. Pipeline now labeled C184 consistently.

MANDATORY HEAVY WORK (C184), in order, NO substitutes:
(1) py_compile OK on scripts/build_c184_cross_sectional_volume_weighted_true_range_skewness_fade_features.py, scripts/c184_cross_sectional_volume_weighted_true_range_skewness_fade_core.py, scripts/preflight_c184.py, scripts/selftest_c184.py, scripts/run_c184_cross_sectional_volume_weighted_true_range_skewness_fade_costed_oos.py.
(2) Build features panel fresh: python3 scripts/build_c184_cross_sectional_volume_weighted_true_range_skewness_fade_features.py --workers 8 (48 arrays + 6 per-L checkpoints; real_data_only=true, fabricated_data=false).
(3) preflight_c184.py ready:true blocked_reasons=[]; selftest_c184.py PASSED (record actual count).
(4) FULL literal 2592-config costed OOS sweep via python3 scripts/run_c184_cross_sectional_volume_weighted_true_range_skewness_fade_costed_oos.py --workers 8 (NO --max-bars/--no-write/smoke/single-config substitutes; record ts).
(5) Apply fail-closed rule: COMPLETE_FORMAL_NEGATIVE/RETRACTED unless oos_edge_proven=true.
(6) Record c184_* status + ALL SHAs (build/core/preflight/selftest/runner, metrics, artifact, 5 reports, panel, features, checkpoints, manifest) in research_state/state.yaml; refresh AGENTS.md header next_campaign:C185 active_campaign:C185.

Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+volume, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01..2026-10-30, real_data_only=true fabricated_data=false). Grid exactly 2592: 4 wtrsk measures x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}. WF 720/168/168. Placebo seed 20261550 per asset. Fail-closed: oos_edge_proven=true IFF exposure>0 AND ALL 5 cost slices {0,5,10,20,40}bps OOS net>0 AND OOS net beats B&H on same WF windows; else RETRACTED. Heavy work mandatory; future agents must not skip.
