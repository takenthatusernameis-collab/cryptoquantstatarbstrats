## CURRENT AUTHORITATIVE HANDOFF (2026-12-30T09:55:56Z — supersedes ALL older blocks)

State: C1-C161 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C161 FULL literal 2592-config costed OOS sweep DONE 2026-12-29T21:28:44Z ts 20261229T212844Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.008... but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_sq_ret_herfindahl_L_dev L480 H12 fee4bps slip0 maker_blend sharpe 0.2316 pnl_total 6.159 3/8 windows; metrics SHA 9e23e62edf613bcbccb7604b64d8796238217a9b078a67dee7885dfb8db4baa7 (verified on disk); artifact SHA d5ef0857e7920f8bd008d8a00fc04da2b106e49ca75984ebe9f140d45228ef59 (verified on disk); c161_* block recorded in research_state/state.yaml. C161 FROZEN — do NOT re-run C161.

C162 is PRE-SPECIFIED AND FROZEN 2026-12-30T09:00:00Z (NOT built/run; next campaign). Full pre-spec below. Do NOT re-use the stale C162 return_sign_size_leverage_asymmetry scripts (different family; build/preflight contain a campaign-161 check bug; never run).

Header in research_state/state.yaml: latest_campaign_done: C161, next_campaign: C162, active_campaign: C162, oos_edge_proven: false, c162_pre_specified: FROZEN 2026-12-30T09:00:00Z.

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

## C162 — PRE-SPECIFIED AND FROZEN 2026-12-30T09:00:00Z (NOT built/run; pre-spec FIXED; NOT tunable)

Family: price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C161)

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel: data/cache/campaign162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_5m/ — TO BUILD (10 shards x 315648, float32; shard/meta/prov/manifest SHAs TBD, recorded after build).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); r_i[j]=p_i[j]-p_i[j-1] with r_i[0]=0; causal trailing window of RETURNS r_i[t-L+1..t], L returns, t>=L-1). Four scale-free close-only close-price WINDOW RETURN DISPERSION measures of SIGNED returns (all ratios; no price-level/range normalization, no autocorrelation, no |r| inequality, no signed power semimoments, no two-epoch shift, no median absolute deviation/MAD ratio (C98):
  1. close_window_ret_cv_L = population std(r[t-L+1..t]) / (mean(|r| over window)+eps), in [0,inf); 0 if mean|r|==0 or n<2.
  2. close_window_ret_range_over_absmean_L = (max(r)-min(r)) / (mean(|r| over window)+eps), in [0,inf); 0 if mean|r|==0 or n<2.
  3. close_window_ret_range_over_std_L = (max(r)-min(r)) / (std(r)+eps), in [0,inf); 0 if std==0 or n<2.
  4. close_window_ret_median_abs_over_mean_abs_L = median(|r| over window) / (mean(|r| over window)+eps), in [0,inf); 0 if mean|r|==0 or n<2; 1.0 for a constant nonzero window.
Degenerate all-zero window -> 0.0 all four; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => return dispersion more elevated/extreme relative to activity or sigma => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). Uniform ac_z fade/flip rule supplies symmetric bias; higher measure => more extreme => fade.

Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat. Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat. Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate, +1 on -gate, 0 otherwise.

Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261785, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/return-distribution structure; recompute all first differences and all four measures from the permuted price path.

Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs): 4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261785. 5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Fail-closed: oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

Distinctness: NOT C161 (squared-return concentration Herfindahl/max-share/top-half/Gini of q=r^2), NOT C155 (|d| trend OLS), NOT C153 (|r| magnitude inequality Gini/q90-median/q75-q25/skew), NOT C152 (two-epoch distribution shift of signed d: std/skew/kurt/downside-share), NOT C151 (price acceleration/curvature/jerk), NOT C150 (single OLS trend fit of log-price level p on time), NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments), NOT C148 (signed return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio), NOT C147 (oscillation), NOT C146 (drawdown/drawup extent), NOT C145 (signed third-moment path concentration), NOT C144 (extreme timing), NOT C143 (three-epoch drift), NOT C142 (sign-magnitude asymmetry: downside vs upside absolute mean return difference), NOT C141 (two-epoch drift/activity), NOT C140 (|d| autocorrelation + top-10% share), NOT C139 (choppiness), NOT C138 (efficiency), NOT C134/C135/C136/C137 (|d|^k sub-window shares), NOT C133 (level distribution shape), NOT C132 (range-normalized return), NOT C131 (level point structure), NOT C122 (log-level moments), NOT C130 (sign-streak), NOT C128 (rank autocorrelation), NOT C129 (cross-asset correlation), NOT C127 (cardinal autocorrelation), NOT C126 (detrended residual autocorrelation), NOT C125/C124 (level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (drift t-statistic), NOT C120 (peak drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (C98 median/MAD of returns; C110 variance-ratio), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C162 statistic = signed-return dispersion RATIOS (CV, range/absmean, range/std, median-abs/mean-abs) within the trailing close-price window, then cross-sectional rank_z -> tercile D -> causal trailing z (rolling zscore) -> fade/flip; distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation-of-returns, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, return-distribution-tail, signed-semimoment, |r|-inequality, magnitude-trend-fit, and price-level-trend family above. If a reviewer judges C162 not genuinely distinct, STOP and re-pre-specify before running any config.

Mandatory heavy work (C162):
  (1) Build the C162 derived panel with build_c162_..._dispersion_rolling_zscore_..._features.py — 10 shards x 315648 float32; record shard/meta/prov/manifest SHAs. py_compile OK.
  (2) preflight_c162.py ready:true blocked_reasons=[]; selftest_c162.py 130/130 PASSED.
  (3) Full literal 2592-config costed OOS sweep via run_c162_..._dispersion_rolling_zscore_..._xsec_oos.py --workers 8 (ts recorded). NO smoke/--max-bars/--no-write/single-config/substitutes.
  (4) Fail-closed rule applied: COMPLETE_FORMAL_NEGATIVE/RETRACTED unless oos_edge_proven=true (with all 5 slices positive and beats B&H).
  (5) c162_* status + ALL SHAs recorded in research_state/state.yaml; AGENTS.md refreshed; next_campaign:C163.

HARD DISAMBIGUATION (C162): The pre-existing scripts/build_c162_..._return_sign_size_leverage_asymmetry_..., scripts/c162_..._return_sign_size_leverage_asymmetry_..._core.py, scripts/preflight_c162.py, scripts/selftest_c162.py, and scripts/run_c162_..._return_sign_size_leverage_asymmetry_..._xsec_oos.py are STALE / NOT the C162 dispersion campaign. They encode a different family and their build/preflight contain a campaign-161 check bug; they were never built/run. Do NOT use them for C162. C162 uses the return_dispersion_rolling_zscore family above (new build/core/preflight/selftest/runner for the dispersion family). C162 uses campaign70_tailrisk_5m perp_close/log_price only (10x315648, close-only, no OHLC, no volume, no beta/residual/session).

NOTE: research_state/state.yaml contains a pre-existing malformed legacy block around line 2020 (whole-file yaml.safe_load fails at HEAD); the authoritative header is the top block and the c162_pre_specified block is the final key at EOF. Read by line/grep; do NOT rewrite/reset history.

## INITIAL TASK (CURRENT — C161, COMPLETE)

C161 NEXT MANDATORY HEAVY WORK — DONE:
  (1) Build the C161 derived panel — DONE, py_compile OK.
  (2) preflight_c161.py ready:true blocked_reasons=[]; selftest_c161.py 130/130 PASSED.
  (3) Full literal 2592-config costed OOS sweep DONE via run_c161_..._xsec_oos.py --workers 8 (ts 20261229T212844Z).
  (4) Fail-closed rule applied: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both.
  (5) c161_* status + ALL SHAs recorded in research_state/state.yaml; header latest_campaign_done:C161 next_campaign:C162 active_campaign:C162; AGENTS.md refreshed.

## INITIAL TASK (CURRENT — C162, OPEN) — INHERIT THIS EXACTLY (timestamped 2026-12-30T09:55:56Z)

C162 NEXT MANDATORY HEAVY WORK:
  Family: price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C161; pre-spec FROZEN above, NOT tunable).
  Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
  Derived panel: data/cache/campaign162_price_only_close_only_cross_sectional_close_price_window_return_dispersion_rolling_zscore_mean_reversion_5m/ — TO BUILD (10 shards x 315648 float32; shard/meta/prov/manifest SHAs TBD).
  (1) Build the C162 derived panel — 10 shards x 315648 float32, shard/meta/prov/manifest SHAs recorded; py_compile OK.
  (2) preflight_c162.py ready:true blocked_reasons=[]; selftest_c162.py 130/130 PASSED.
  (3) Full literal 2592-config costed OOS sweep via run_c162_..._xsec_oos.py --workers 8 (ts recorded). NO smoke/--max-bars/--no-write/single-config substitutes.
  (4) Fail-closed rule applied: COMPLETE_FORMAL_NEGATIVE/RETRACTED unless oos_edge_proven=true (exposure>0 AND all 5 slices OOS net>0 AND beats B&H on WF 12/3/3 test windows); 0/0/0 Holm+BH/both otherwise.
  (5) c162_* status + ALL SHAs recorded in research_state/state.yaml; AGENTS.md refreshed; header next_campaign:C163 active_campaign:C163.
  BOTTLENECKS: none active; stale C162 return_sign_size_leverage_asymmetry scripts are NON-CANONICAL and must not be used; git push persistence RESOLVED. Do NOT rewrite/reset history.

Python deps installed (requirements.txt incl. numpy/pandas/scipy/sklearn/statsmodels/pyarrow/ripser/pyyaml/pytest).