## CURRENT AUTHORITATIVE HANDOFF (2026-12-29T18:40:54Z — supersedes ALL older blocks)

State: C1-C160 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C160 FULL literal 2592-config costed OOS sweep DONE 2026-12-29T18:35:30Z ts 20261229T183530Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_mean_abs_over_range_L_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.09264457142884461 pnl_total -0.4788870592308987 4/8 windows; metrics SHA 7102366383438df833eb524931b924892212fcd899596876e21711a68504371d (verified on disk); artifact SHA 156efe545ad995274dec7a2084c2242be79de25b705cf36714887f8a24514049 (verified on disk); c160_* block recorded in research_state/state.yaml. C160 FROZEN — do NOT re-run C160.

Header in research_state/state.yaml: latest_campaign_done: C160, next_campaign: C161, active_campaign: C161, oos_edge_proven: false.

## C160 — DONE/FROZEN (pre-specification FIXED 2026-12-29T18:05:00Z; NOT tunable)

Family: price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel: data/cache/campaign160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_5m/ — BUILT (10 shards x 315648, float32; total 303,849,061 bytes, max shard 31,186,794; real_data_only=true fabricated_data=false).
  meta SHA: e811e114b8b818ab95660b22c1aa8c682a521ab46df5621960aa06793347dc88
  prov SHA: dc550b6f2052b1a07ca969b5679691c61df4e9287715421d3f230bbee21e24df
  manifest SHA: 65846311e8a8616102f0302b22efa3072f3bee04b7184f33535081e3be9f416a (file not present on disk)
  shard SHAs: ADAUSDT e1bfbb8e34e31a38cb3db7c49b0cfcda83eb29731d5d4d3381e61be7410c41c5; AVAXUSDT 382307d81196833ab3ed81a924ffe7293f16b987196e283449f81126a28bd9cd; BNBUSDT 1529e0cc107538a168fe91c834798419a0d43f42abbb6530a0792440a902d6bf; BTCUSDT 3aa26d3e7898a437f7cd6419b568d8bf43e23e936913a269e81cc7ecea4ae82a; DOGEUSDT 692adce3bc3e3200d8b40e9a8c00f889d0ce4d112cda30bbf96c5018ad3c5e1f; DOTUSDT 4bf38f4c1e07f26528306a50b71ca4327f829b2b779b813f29b7d6e5d29a62de; ETHUSDT cbe9d65fc2375f2dd8e86d76701350f52ec2a7c8371b509daef6abf23741c489; LINKUSDT c620aea86360bbb2328e0952bbe1c76d501b0f4a171db1d97c9862b58901da75; SOLUSDT e8d2f9c5057a63f69e871a63c447245ca6d4291c37a64fbcf5d3ff44478ec4e8; XRPUSDT cb38d0f11a910ef968159526c11ad218049ae771a3230536cd560f4126cfaf1d
Tool SHAs: build 6fcf2ed3ea26d5bc96c69369116c6439d308304e6c10023ab2f17eacf9ac0006; core 8ed931af9f4782c69c4d4c601edb55a424bd6cb2a2683f2fd22bb27d5f9e3d44; preflight e7a214d1ad2a4faf723bcc421887e2d84d21aefeb924b68a14ce8f4feac746ef; selftest 56a504230d7c8ffc611c25842f7853e31aa5dc54b5250744b64b8002604c79d2; runner 9ab2fb419772bbb463ce375ed8dd8567df2cf05649e3a62f23142b40348143ae.
5 report SHAs (ts 20261229T183530Z): oos_sweep dd59c5d221120d2c673ca9fbccf427d8a718e0ee6f73be73ce3710a4ac5d641e; tradable_edge_registry 63862c8d6285fa13b0fc42b5147a0069af7a9f945c3446476d1b9e255d8780db; summary e183f746bf27b22bf349a3eb862744180816c3f556d19bfa30833c33974f5fd8; verdict c77b6db4dc8255f3455225a68b3899a17efe698e10a58ad0f6dba0c5313b5243; binding_constraint ace026f68df39cc17ef8691baa0ef13291da7b40267534fa3b7d5bb6816f31c2.
Result: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.00808327505878586 but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding.

## C161 — ACTIVE CAMPAIGN (pre-specification FIXED; NOT tunable)

Family: price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C160)
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel (TO BUILD): data/cache/campaign161_price_only_close_only_cross_sectional_close_price_window_squared_return_concentration_mean_reversion_5m/ (10 shards x 315648, float32; shard/meta/prov/manifest SHAs TBD).

Mechanic: per asset i, bar t>=L-1, p_i[t]=log(close_i[t]), r_i[j]=p_i[j]-p_i[j-1] (r_i[0]=0), q_j=r_i[j]^2; causal trailing window of squared returns q[t-L+1..t]; s=sum(q). Degenerate s==0 -> 0.0 all four; NaN t<L-1; finite t>=L-1; no interior/gap NaN. Four scale-free squared-return concentration measures:
  close_window_sq_ret_herfindahl_L = sum_j (w_j^2), w_j=q_j/s, in [0,1] (1 = all squared-return mass in one bar)
  close_window_sq_ret_max_share_L = max_j q_j / s, in [0,1]
  close_window_sq_ret_top_half_share_L = sum of top-half q_j / s, in [0,1]
  close_window_sq_ret_gini_L = Gini coefficient of q[t-L+1..t], in [0,1]
Higher measure => squared-return (volatility) mass more concentrated in few bars => recent vol clustering/spike => mean-reversion fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).
Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016; NaN-score bars flat. Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat. Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate, +1 on -gate, 0 otherwise.
Eight DEV signals=4 measures x {dev, iid-permuted-placebo}, placebo seed 20261784 (per-asset iid permutation of finite squared-return series q_i, preserving marginal/NaN pattern, destroying serial structure).
Rebalanced every H bars, positions shifted t->t+1, dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip). Grid: 4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. WF 12/3/3; 5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

## INITIAL TASK (CURRENT — 2026-12-29T18:40:54Z)

C161 NEXT MANDATORY HEAVY WORK (do not stop at smoke/single-config):
  (1) Build the C161 derived panel (build_c161_..._features.py), py_compile OK.
  (2) preflight_c161.py ready:true blocked_reasons=[]; selftest_c161.py PASS.
  (3) Run the FULL literal 2592-config costed OOS sweep via scripts/run_c161_..._xsec_oos.py --workers 8 (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261784; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep).
  (4) Apply the pre-stated fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both.
  (5) Record c161_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c161_* block); fix header latest_campaign_done:C161 next_campaign:C162 active_campaign:C162; refresh AGENTS.md; commit ONLY if explicitly requested.
  If the C161 sweep fails or cannot complete, record c161_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.
  HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence.

BOTTLENECKS: none active; git push persistence RESOLVED (local HEAD == remote main, working tree clean). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

HARD DISAMBIGUATION: scripts/run_c161_volatility_term_structure_shock_mr_costed_oos.py is a DIFFERENT frozen legacy C161 (spot OHLCV volatility-term-structure shock MR on campaign290_ohlcv.pkl, 10x26208, WF 720/168/168) — do NOT reuse for C161. C161 uses campaign70_tailrisk_5m perp_close/log_price only (10x315648, close-only, no OHLC, no volume, no beta/residual/session).

Python deps installed (requirements.txt incl. numpy/pandas/scipy/sklearn/statsmodels/pyarrow/ripser/pyyaml/pytest).
