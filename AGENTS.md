## CURRENT AUTHORITATIVE HANDOFF (2026-12-29T18:31:00Z — supersedes ALL older blocks)

State: C1-C159 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C159 FULL sweep DONE 2026-12-29T17:56:46Z ts 20261229T175646Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.09126347180314219 but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_outside_full_std_fraction_L_dev L1920 H4 fee4bps slip0 maker_blend sharpe 0.2951017124962526 pnl_total 3.0928414341672053 4/8 windows; metrics SHA 27a10e8622b802e3a78ca9402dd5a0edf514330b9ee96221b020ef2efe4b0e7c; artifact SHA 1c41b04ae2c58889a84392463c32c83d8fd199d98f6c47885be7e0cb99c9fb9c; c159_* block recorded in research_state/state.yaml. C159 FROZEN — do NOT re-run C159.

Header in research_state/state.yaml: latest_campaign_done: C159, next_campaign: C160, active_campaign: C160, oos_edge_proven: false.

## C160 — ACTIVE CAMPAIGN (pre-specification FIXED 2026-12-29T18:05:00Z; NOT tunable)

Family: price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel: data/cache/campaign160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_5m/ — BUILT (10 shards x 315648, float32; total 303,849,061 bytes, max shard 31,186,794; real_data_only=true fabricated_data=false).
  meta SHA: e811e114b8b818ab95660b22c1aa8c682a521ab46df5621960aa06793347dc88
  prov SHA: dc550b6f2052b1a07ca969b5679691c61df4e9287715421d3f230bbee21e24df
  manifest SHA: 65846311e8a8616102f0302b22efa3072f3bee04b7184f33535081e3be9f416a
  shard SHAs: ADAUSDT e1bfbb8e34e31a38cb3db7c49b0cfcda83eb29731d5d4d3381e61be7410c41c5; AVAXUSDT 382307d81196833ab3ed81a924ffe7293f16b987196e283449f81126a28bd9cd; BNBUSDT 1529e0cc107538a168fe91c834798419a0d43f42abbb6530a0792440a902d6bf; BTCUSDT 3aa26d3e7898a437f7cd6419b568d8bf43e23e936913a269e81cc7ecea4ae82a; DOGEUSDT 692adce3bc3e3200d8b40e9a8c00f889d0ce4d112cda30bbf96c5018ad3c5e1f; DOTUSDT 4bf38f4c1e07f26528306a50b71ca4327f829b2b779b813f29b7d6e5d29a62de; ETHUSDT cbe9d65fc2375f2dd8e86d76701350f52ec2a7c8371b509daef6abf23741c489; LINKUSDT c620aea86360bbb2328e0952bbe1c76d501b0f4a171db1d97c9862b58901da75; SOLUSDT e8d2f9c5057a63f69e871a63c447245ca6d4291c37a64fbcf5d3ff44478ec4e8; XRPUSDT cb38d0f11a910ef968159526c11ad218049ae771a3230536cd560f4126cfaf1d

Mechanic: per asset i, bar t>=L-1, p_i[t]=log(close_i[t]); causal trailing window [t-L+1,t]; OLS fit p_j=a+b*x_j (x_j=0..L-1); residuals r_j; range_L=max(p)-min(p). Four measures: close_trend_residual_max_abs_over_range_L (=max|r|/(range+eps)), close_trend_residual_mean_abs_over_range_L (=mean|r|/(range+eps)), close_trend_residual_max_above_over_range_L (=max(max(r,0))/(range+eps)), close_trend_residual_max_below_over_range_L (=max(max(-r,0))/(range+eps)); eps=1e-12; degenerate->0.0; NaN t<L-1. Cross-sectional rank_z; D=mean(top tercile)-mean(bottom tercile) FRAC=1/3; ac_z=causal trailing z over ZLB=2016; fade ac_z>=1.0, flip ac_z<=-1.0. Score=gate_strength*sign*z_i, gate=max(|ac_z|-1.0,0). Eight DEV signals=4 measures x {dev, iid-permuted-placebo}, placebo seed 20261783. Rebalanced every H bars, positions shifted t->t+1, dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). Grid: 4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. WF 12/3/3; 5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

BOTTLENECK FIXED (this session): meta.json placebo_seed was 20261782 (C159's seed); corrected to 20261783 per pre-spec; meta/prov hashes recomputed; preflight now passes.

## C160 PROGRESS (current session)
- 5-file toolset EXISTS and py_compile OK:
  build: 6fcf2ed3ea26d5bc96c69369116c6439d308304e6c10023ab2f17eacf9ac0006
  core: 8ed931af9f4782c69c4d4c601edb55a424bd6cb2a2683f2fd22bb27d5f9e3d44
  preflight: e7a214d1ad2a4faf723bcc421887e2d84d21aefeb924b68a14ce8f4feac746ef
  selftest: 56a504230d7c8ffc611c25842f7853e31aa5dc54b5250744b64b8002604c79d2
  runner: 9ab2fb419772bbb463ce375ed8dd8567df2cf05649e3a62f23142b40348143ae
- preflight_c160.py: ready:true blocked_reasons=[] (PASSED — panel SHA/size/content verified, measures recomputed, forbidden-marker check clean)
- selftest_c160.py: 124/124 PASSED
- FULL literal 2592-config costed OOS sweep: RUNNING in background
  id: bgp_2c317a656001HgUa1GE59OhHhZ, pid: 68961, workers: 8
  command: python scripts/run_c160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_xsec_oos.py --workers 8
  NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep.

## INITIAL TASK (CURRENT — 2026-12-29T18:31:00Z)

C160 NEXT MANDATORY HEAVY WORK (do not stop at smoke/single-config):
  (1) [DONE] Panel built + 5-file toolset, py_compile OK.
  (2) [DONE] preflight_c160.py ready:true blocked_reasons=[]; selftest_c160.py 124/124 PASSED.
  (3) [IN PROGRESS] Run the FULL literal 2592-config costed OOS sweep via scripts/run_c160_..._xsec_oos.py --workers 8 (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261783; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). Monitor bgp_2c317a656001HgUa1GE59OhHhZ until it completes.
  (4) Apply the pre-stated fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both.
  (5) Record c160_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c160_* block); fix header latest_campaign_done:C160 next_campaign:C161 active_campaign:C161; refresh AGENTS.md; commit ONLY if explicitly requested.
  If the C160 sweep fails or cannot complete, record c160_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.
  HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence.

BOTTLENECKS: none active; git push persistence RESOLVED (local HEAD == remote main, working tree clean). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

HARD DISAMBIGUATION: scripts/run_c157_rnt_shock_mr_costed_oos.py and campaign157_rnt/_ckpt_c157_rnt_10x26208/campaign290_ohlcv are a DIFFERENT frozen legacy C157 (spot OHLCV RNT shock MR, WF 720/168/168) — do NOT reuse for C160. C160 uses campaign70_tailrisk_5m perp_close/log_price only (10x315648, close-only, no OHLC, no volume, no beta/residual/session).

Python deps installed (requirements.txt incl. numpy/pandas/scipy/sklearn/statsmodels/pyarrow/ripser/pyyaml/pytest).
