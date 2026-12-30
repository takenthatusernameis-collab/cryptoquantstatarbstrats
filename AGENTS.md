## CURRENT AUTHORITATIVE HANDOFF (2026-12-29T21:39:58Z — supersedes ALL older blocks)

State: C1-C161 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C161 FULL literal 2592-config costed OOS sweep DONE 2026-12-29T21:28:44Z ts 20261229T212844Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.008... but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_sq_ret_herfindahl_L_dev L480 H12 fee4bps slip0 maker_blend sharpe 0.2316 pnl_total 6.159 3/8 windows; metrics SHA 9e23e62edf613bcbccb7604b64d8796238217a9b078a67dee7885dfb8db4baa7 (verified on disk); artifact SHA d5ef0857e7920f8bd008d8a00fc04da2b106e49ca75984ebe9f140d45228ef59 (verified on disk); c161_* block recorded in research_state/state.yaml. C161 FROZEN — do NOT re-run C161.

Header in research_state/state.yaml: latest_campaign_done: C161, next_campaign: C162, active_campaign: C162, oos_edge_proven: false.

## C161 — DONE/FROZEN (pre-specification FIXED; NOT tunable)

Family: price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C160)
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel: data/cache/campaign161_price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion_5m/ — BUILT (10 shards x 315648, float32; total 286,244,975 bytes, max shard 29,490,347; real_data_only=true fabricated_data=false).
  meta SHA: d561ebe67023981dc0cb43545bd812a95bf3710c3bed423205fc3242269f450a
  prov SHA: 1f9502a32f6217d658c70695e2399a7f56acd6d149a409ff83bb872bf460e44a
  manifest SHA: 596d78dbe9a08be14c050e0ddc193ce3f98d6de6b051a8ae8857a560b1079989
  shard SHAs: ADAUSDT 885a2f3b5b03bc9bbf06fdf61ceadabd6cb4f495cd4c9b8471f699f5f4c3b15c; AVAXUSDT 4086e90e21f303ba6bf8356c078d44339194102ca5358b09830606fbc78abf95; BNBUSDT 5c3f731e5167606b4033221e85dde63803973667bf4ecc541c6bac5161b4e6a4; BTCUSDT df1bfc0fca7368bcd410a993ee9f90fd74c8203ee5e23be004bc17f835fe8a97; DOGEUSDT bbc7478af2f71e0c5a65a4731f98028f44793f786f25696e044da32be18199e6; DOTUSDT f18a14be50ff89f8063ea5a2300b18cd63ad485c23500fb8ca3e88eb43d88ed1; ETHUSDT aa19a932bdfb7ce73f40d984d5ffa075f1eff4b1f1005ac52bad56a56ee2c3b0; LINKUSDT 769221c5ec79453b5c726875437af8b30c47ee884c6ebe93f21983ea121e1503; SOLUSDT 86b6ad1999b976e8f09e7de071a48dcfda400b28c51ec8ceed22c186d4a7ae9b; XRPUSDT 55181133aa7a3c613a2c9710bf90d057883a4c7b2aa06130d7360bca29056197
Tool SHAs: build 20308d4e62a4ac3b45a2427ff9511b2363a597c5dfc41333238732b4b783e879; core a1634228d5a5802c3c7a55cdc40cfa608deecf255b456b23c18a358fb68c6410; preflight 5408fdd4983b0e7395b4df2a0cce33ec1406332b61d8d6e13c4239127ff0e897; selftest f091e3ef2e655f24957008763289a70afc45ae260386fcc83fa9a2ce57d0b4f0; runner a99161a2ae8e68c1e1a68f2730ddcc2d06094371b726a31bb3c69b0bb17d92a5.
5 report SHAs (ts 20261229T212844Z): oos_sweep fe05d837e155ba63d1510c071377952204088f314bc2ad71f970058718c0201d; tradable_edge_registry 1ccfd830d1369fd714289d250340f4350a96a323b62f4f6f5ab82b836e010cbe; summary 051a701c305ef3b7010e2066f29cab4c542fe52a0f3515fc4d890c924495e9cd; verdict 5a1ff2fa8ce56e17c074acc37593b1219dfb639485af059ed10b12160fdd9e42; binding_constraint a5774dd1149829cf33eb1336c65b6242660c711539e3321c840c3ab80d0933f8.
Result: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.008... but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding.

## C162 — NEXT CAMPAIGN (pre-specification NOT yet set — TBD)

Family: TBD (must be GENUINELY NEW, DISTINCT FROM C1-C161)
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel: TBD — TO BUILD (10 shards x 315648, float32; shard/meta/prov/manifest SHAs TBD).
Grid: 2592 configs (4 measures x {dev,placebo} x 6 lookbacks x 3 rebalances x 3 fees x 3 slips x 2 cost variants), WF 12/3/3, 5 cost slices {0,5,10,20,40}bps.
Fail-closed: oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both.

## INITIAL TASK (CURRENT — COMPLETE, C161)

C161 NEXT MANDATORY HEAVY WORK — DONE:
  (1) Build the C161 derived panel — DONE, py_compile OK.
  (2) preflight_c161.py ready:true blocked_reasons=[]; selftest_c161.py 130/130 PASSED.
  (3) Full literal 2592-config costed OOS sweep DONE via run_c161_..._xsec_oos.py --workers 8 (ts 20261229T212844Z).
  (4) Fail-closed rule applied: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both.
  (5) c161_* status + ALL SHAs recorded in research_state/state.yaml; header latest_campaign_done:C161 next_campaign:C162 active_campaign:C162; AGENTS.md refreshed.

BOTTLENECKS: none active; git push persistence RESOLVED (local HEAD == remote main, working tree clean). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

HARD DISAMBIGUATION: scripts/run_c161_volatility_term_structure_shock_mr_costed_oos.py is a DIFFERENT frozen legacy C161 (spot OHLCV volatility-term-structure shock MR on campaign290_ohlcv.pkl, 10x26208, WF 720/168/168) — do NOT reuse for C161. C161 uses campaign70_tailrisk_5m perp_close/log_price only (10x315648, close-only, no OHLC, no volume, no beta/residual/session).

Python deps installed (requirements.txt incl. numpy/pandas/scipy/sklearn/statsmodels/pyarrow/ripser/pyyaml/pytest).

## INITIAL TASK (CURRENT — C162, OPEN)

C162 NEXT MANDATORY HEAVY WORK (timestamped 2026-12-30T08:55:31Z):
  Family: price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C161)
  Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
  (1) Build the C162 derived panel — 10 shards x 315648 float32, shard/meta/prov/manifest SHAs recorded.
  (2) preflight_c162.py ready:true blocked_reasons=[]; selftest_c162.py 130/130 PASSED.
  (3) Full literal 2592-config costed OOS sweep via run_c162_..._xsec_oos.py --workers 8.
  (4) Fail-closed rule applied: COMPLETE_FORMAL_NEGATIVE/RETRACTED unless oos_edge_proven=true.
  (5) c162_* status + ALL SHAs recorded in research_state/state.yaml; AGENTS.md refreshed.
  BOTTLENECKS: none active; git push persistence RESOLVED. Do NOT rewrite/reset history.
