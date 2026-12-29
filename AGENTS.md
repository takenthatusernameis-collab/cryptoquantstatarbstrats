## CURRENT AUTHORITATIVE HANDOFF (2026-12-29T18:05:00Z — supersedes ALL older blocks, including the stale 16:55/15:58/15:40 blocks above)

State: C1-C159 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C158 FULL sweep DONE 2026-12-29T16:48:38Z. C159 FULL literal 2592-config costed OOS sweep DONE 2026-12-29T17:56:46Z ts 20261229T175646Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.09126347180314219 but fee5 -9.637468346607378 / fee10 -19.366200165017897 / fee20 -38.82366380183894 / fee40 -77.73859107548103 -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_outside_full_std_fraction_L_dev L1920 H4 fee4bps slip0 maker_blend sharpe 0.2951017124962526 pnl_total 3.0928414341672053 4/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false; panel 10x315648 real_data_only=true fabricated_data=false total 79,359,847 bytes max shard 8,777,679; preflight ready:true blocked_reasons=[]; selftest 124/124 PASSED; py_compile OK; metrics SHA 27a10e8622b802e3a78ca9402dd5a0edf514330b9ee96221b020ef2efe4b0e7c; artifact SHA 1c41b04ae2c58889a84392463c32c83d8fd199d98f6c47885be7e0cb99c9fb9c; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c159_* block). C159 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C159. The pre-existing scripts/run_c157_rnt_shock_mr_costed_oos.py and any campaign157_rnt/_ckpt_c157_rnt_10x26208/campaign290_ohlcv artifacts are a DIFFERENT frozen legacy C157 (spot OHLCV RNT shock MR, WF 720/168/168) — do NOT reuse for the new C157/C158/C159/C160 price-only close-only lineage.

Header in research_state/state.yaml: latest_campaign_done: C159, next_campaign: C160, active_campaign: C160, oos_edge_proven: false.

NEXT MANDATORY HEAVY WORK — C160 (NEW campaign, pre-specified BELOW before any build/OOS result, fixed not tunable; placebo seed 20261783; 4 measures: close_trend_residual_max_abs_over_range, close_trend_residual_mean_abs_over_range, close_trend_residual_max_above_over_range, close_trend_residual_max_below_over_range; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C160 PANEL IS NOT YET BUILT and no C160 toolset/runner exists. MANDATORY SEQUENCE: (1) pre-spec C160 fixed above; (2) build panel data/cache/campaign160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) with a new 5-file toolset scripts/build_c160_..._features.py, scripts/c160_..._core.py, scripts/preflight_c160.py, scripts/selftest_c160.py, scripts/run_c160_..._xsec_oos.py; py_compile ALL FIVE OK; (3) preflight_c160.py ready:true blocked_reasons=[]; selftest_c160.py PASS; (4) run the FULL literal 2592-config costed OOS sweep via scripts/run_c160_..._xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261783; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep); (5) apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both); (6) record c160_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c160_* block); fix header latest_campaign_done:C160 next_campaign:C161 active_campaign:C161; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. If the C160 sweep fails or cannot complete, record c160_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker. Bottlenecks: none active; git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). Do NOT rewrite/reset git history.

## C160 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T18:05:00Z; NEXT MANDATORY CAMPAIGN after C159)

Family: price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window [t-L+1,t]; x_j = j-(t-L+1) in 0..L-1; OLS fit p_j = a + b*x_j over the window; residuals r_j; range_L = max(p over window) - min(p over window)):

  Four close-only close-price WINDOW TREND-RESIDUAL EXCURSION-Extent measures (scale-free shares of the window range; measure how far the OLS trend residuals sit from the fitted line, normalized by the window's full price range — distinct from C159's residual-standard-deviation band occupancy/streaks, C150's trend-fit statistics, C146/C156's running-peak/trough drawdown/drawup extent/duration, and C144's extreme timing):

    close_trend_residual_max_abs_over_range_L       = max_j |r_j| / (range_L + eps), in [0,1]

    close_trend_residual_mean_abs_over_range_L      = mean_j |r_j| / (range_L + eps), in [0,1]

    close_trend_residual_max_above_over_range_L     = max_j max(r_j, 0) / (range_L + eps), in [0,1]

    close_trend_residual_max_below_over_range_L     = max_j max(-r_j, 0) / (range_L + eps), in [0,1]

  eps=1e-12; degenerate constant window (range_L==0, all r_j==0) -> 0.0 for all four (no interior/gap NaN); NaN for t<L-1; finite for t>=L-1.

  Four measures: close_trend_residual_max_abs_over_range_L, close_trend_residual_mean_abs_over_range_L, close_trend_residual_max_above_over_range_L, close_trend_residual_max_below_over_range_L.

  Higher measure => larger residual excursion from the fitted trend relative to the window range => recent overextension relative to trend => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For the signed above/below split, the uniform top-tercile-short/bottom-tercile-long rule plus the ac_z flip regime supplies the symmetric bias.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261783, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute the OLS trend fit, residuals, range, and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261783.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C160 is NOT):

  NOT C159 (OLS trend-residual EXCURSION BAND: fractions outside 0.5/1/2 residual std and the longest outside-1-std run — C160 uses residual magnitude normalized by window RANGE, not residual-std bands), NOT C158 (trend-residual SIGN residency: above/below fractions, longest one-sided sign run, signed squared-residual energy share — C160 uses residual MAGNITUDE relative to range, not sign occupancy/energy), NOT C150 (trend-fit slope/tstat/r2/resid_std — C160 uses residual excursion extent relative to range, not fit statistics), NOT C126 (linear-trend detrended LEVEL residual AUTOCORRELATION — C160 uses residual magnitude/range, not autocorrelation), NOT C146 (window drawdown/drawup EXTENT from running peak/trough), NOT C156 (window drawdown/drawup DURATION from running peak/trough), NOT C144 (window EXTREME-TIMING), NOT C145 (signed third-moment PATH CONCENTRATION), NOT C143 (three-epoch drift term structure), NOT C142 (RETURN SIGN-MAGNITUDE ASYMMETRY), NOT C141 (TWO-EPOCH TREND-SHIFT), NOT C140 (VOLATILITY CLUSTERING), NOT C139 (DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (window-LEVEL DISTRIBUTION SHAPE), NOT C132 (RANGE-NORMALIZED SINGLE RETURN), NOT C131 (window-LEVEL point structure / current range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (RETURN SIGN-STREAK), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset correlation), NOT C127 (cardinal return autocorrelation), NOT C125/C124 (level rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (drift T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c157 (spot OHLCV RNT shock MR, campaign290 10x26208), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C160 statistic = OLS trend-residual EXCURSION EXTENT relative to the trailing window PRICE RANGE (max/mean absolute residual and max signed above/below residual, each divided by range_L) — a residual-extent-over-range object distinct from every window extreme-proximity/residency, trend-strength, residual-autocorrelation, sign-residency, residual-std band, running-peak duration/extent, extreme-timing, signed-third-moment, epoch-trend-shift, signed-semimoment, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C160 not genuinely distinct, STOP and re-pre-specify before running any config.

## INITIAL TASK (CURRENT — refreshed 2026-12-29T18:05:00Z; this block supersedes every older INITIAL TASK above, including the stale 16:55:00Z and 15:58:01Z blocks that incorrectly said C159 was not built). C1-C159 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C159 FULL literal 2592-config costed OOS sweep DONE 2026-12-29T17:56:46Z ts 20261229T175646Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.09126347180314219 but fee5+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_outside_full_std_fraction_L_dev L1920 H4 fee4bps slip0 maker_blend sharpe 0.2951017124962526 pnl_total 3.0928414341672053 4/8 windows; metrics SHA 27a10e8622b802e3a78ca9402dd5a0edf514330b9ee96221b020ef2efe4b0e7c; artifact SHA 1c41b04ae2c58889a84392463c32c83d8fd199d98f6c47885be7e0cb99c9fb9c; c159_* block recorded in research_state/state.yaml. C159 FROZEN do NOT re-run C159. Header: latest_campaign_done:C159 next_campaign:C160 active_campaign:C160.

C160 price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion — PRE-SPECIFICATION FIXED above (fixed 2026-12-29T18:05:00Z; placebo seed 20261783; 4 measures: close_trend_residual_max_abs_over_range, close_trend_residual_mean_abs_over_range, close_trend_residual_max_above_over_range, close_trend_residual_max_below_over_range; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C160 PANEL IS NOT YET BUILT and no C160 toolset/runner exists. The pre-specified campaign definition is FROZEN — do NOT re-pre-specify, re-tune thresholds, or change the grid/seed/measures.

NEXT MANDATORY HEAVY WORK — C160 (do not stop at smoke/single-config):
  (1) Build the C160 derived panel at data/cache/campaign160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) using a new 5-file toolset: scripts/build_c160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_features.py, scripts/c160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_core.py, scripts/preflight_c160.py, scripts/selftest_c160.py, scripts/run_c160_price_only_close_only_cross_sectional_close_price_window_trend_residual_over_range_extent_mean_reversion_xsec_oos.py. py_compile ALL FIVE OK.
  (2) Run preflight_c160.py -> ready:true blocked_reasons=[]; run selftest_c160.py -> PASS; then run the FULL literal 2592-config costed OOS sweep via scripts/run_c160_..._xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261783; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before the full sweep).
  (3) Apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both).
  (4) Record c160_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c160_* block); fix header latest_campaign_done:C160 next_campaign:C161 active_campaign:C161; refresh AGENTS.md; commit ONLY if explicitly requested.
  If the C160 sweep fails or cannot complete, record c160_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.
  HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence.

BOTTLENECKS (verified removed — none active): git push persistence RESOLVED (local HEAD == remote main, working tree clean). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

HARD DISAMBIGUATION: the pre-existing scripts/run_c157_rnt_shock_mr_costed_oos.py and campaign157_rnt/_ckpt_c157_rnt_10x26208/campaign290_ohlcv artifacts are a DIFFERENT frozen legacy C157 (spot OHLCV RNT shock MR, WF 720/168/168) and MUST NOT be reused/substituted. C160 uses the campaign70_tailrisk_5m perp_close/log_price panel only (10 assets x 315648 bars, close-only, no OHLC, no volume, no beta/residual/session). (INITIAL TASK FOR NEXT SESSION — C1-C156 COMPLETE FROZEN, all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C156 price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T15:04:40Z ts 20261229T150440Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.00241787844709235, fee5 -11.722383492473014, fee10 -23.442349106498934, fee20 -46.88228033455078, fee40 -93.76214279065447), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_max_drawdown_streak_L_dev L480 H12 fee4bps slip0 maker_blend sharpe -0.4496458124322239 pnl_total -3.182637364469223 5/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false; panel 10x315648 real_data_only=true fabricated_data=false total 64,303,055 bytes max shard 7,216,476; preflight ready:true blocked_reasons=[]; selftest 126/126 PASSED; py_compile OK; metrics SHA 8efe3326ad2611c8a3d7dbf098c24aa0efc8bd5dba693cbff9497ef1a3cfb871; artifact SHA 003466b4271cf30e305fe6b114f2f19c842ffa12f8a1510387884fd8449de979; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c156_* block). C156 FROZEN — do NOT re-run C156. NOTE: the 14:17 handoff was STALE for C156 (it said not built/run); the C156 panel/5-file toolset were present and the full literal 2592 sweep completed at 15:04:40Z. A duplicate 15:26 partial C156 sweep was stopped before completion; the 15:04:40 full 2592 sweep is authoritative. Header: latest_campaign_done:C156 next_campaign:C157 active_campaign:C157. NEXT MANDATORY HEAVY WORK — C157 price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion — PRE-SPECIFICATION FIXED below (placebo seed 20261780; 4 measures: close_window_near_high_fraction, close_window_near_low_fraction, close_window_extreme_residency_asym, close_window_extreme_residency_max_streak; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C157 PANEL IS NOT YET BUILT and no C157 toolset/runner exists (the pre-existing scripts/run_c157_rnt_shock_mr_costed_oos.py is a DIFFERENT legacy OHLCV/volume RNT campaign and must NOT be reused). Build panel data/cache/campaign157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) with a new 5-file toolset scripts/build_c157_..._features.py, scripts/c157_..._core.py, scripts/preflight_c157.py, scripts/selftest_c157.py, scripts/run_c157_..._xsec_oos.py; py_compile ALL FIVE OK; preflight_c157.py ready:true blocked_reasons=[]; selftest_c157.py PASS; then run the FULL literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; placebo seed 20261780; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep); apply the fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both); record c157_* status + ALL SHAs in research_state/state.yaml (c157_* block); fix header latest_campaign_done:C157 next_campaign:C158 active_campaign:C158; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: duplicate 15:26 C156 partial sweep stopped; git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean); NO ACTIVE BOTTLENECKS.

## C157 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T15:40:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]; Wmax=max window, Wmin=min window, Ws=std window population ddof=0):

  Four close-only close-price WINDOW EXTREME PROXIMITY / RESIDENCY measures (scale-free shares of the window; measure HOW LONG price stays within one window standard deviation of its window maximum or minimum, and how asymmetric that residency is — distinct from C156's RUNNING-peak/trough duration and C144's WHEN the extremes occurred):

    close_window_near_high_fraction_L       = mean_j 1[p[j] >= Wmax - Ws], in [0,1]

    close_window_near_low_fraction_L        = mean_j 1[p[j] <= Wmin + Ws], in [0,1]

    close_window_extreme_residency_asym_L   = near_high_fraction - near_low_fraction, in [-1,1] (signed)

    close_window_extreme_residency_max_streak_L = max(longest run of consecutive near_high bars, longest run of consecutive near_low bars) / L, in [0,1]

  Degenerate constant window (Ws==0, Wmax==Wmin==p) -> 1.0, 1.0, 0.0, 1.0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_window_near_high_fraction_L, close_window_near_low_fraction_L, close_window_extreme_residency_asym_L, close_window_extreme_residency_max_streak_L.

  Higher measure => price spends more time within one window std of its window extreme and/or the near-high/near-low residency is asymmetric => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For the signed asym measure higher positive = high-extended => SHORT; higher negative = low-extended => LONG, consistent with the uniform top-tercile-short/bottom-tercile-long rule and the ac_z flip regime.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261780, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute window max/min/std and all four residency measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261780.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C157 is NOT):

  NOT C156 (window drawdown/drawup DURATION from the RUNNING peak/trough and time-under/over-water — C157 measures proximity/residency within a fixed band around the window MAX/MIN, not running-peak duration), NOT C144 (window EXTREME-TIMING — when argmax/argmin occurred), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c157 (spot OHLCV range-normalized quote turnover / RNT shock MR, WF 720/168/168, campaign290 10x26208 — different panel/frequency/statistic/lineage), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C157 statistic = window extreme PROXIMITY / RESIDENCY (fraction of the trailing close-price window within one window std of the window max or min, their signed asymmetry, and the longest near-extreme run) — a level-proximity/residency object distinct from every running-peak duration, extreme-timing, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, oscillation/crossing, return-distribution-tail, signed-semimoment, magnitude-trend-fit, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C157 not genuinely distinct, STOP and re-pre-specify before running any config.

**Handoff refreshed:** 2026-12-29T14:17:00Z (INITIAL TASK FOR NEXT SESSION — C1-C155 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C155 price_only_close_only_cross_sectional_close_price_window_abs_return_trend_strength_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T13:40:35Z ts 20261229T134035Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative; dominant abs_ret_trend_resid_std_L_dev L60 H12 fee4bps slip0 maker_blend sharpe -0.5000004741739899 pnl_total -13.950979796424198 2/8 windows), 0/0/0 Holm+BH/both, multiple_testing binding; metrics SHA db8197149120331aafdc95e24105758a42f986bf6c0cd68888a0f37b26fefdc8; artifact SHA 2488c06618297345d2b49cf42fef1fd48cf9058b6fb8e6def5ee87200335d5ae; c155_* block recorded in research_state/state.yaml. C155 FROZEN do NOT re-run C155. Header: latest_campaign_done:C155 next_campaign:C156 active_campaign:C156. NEXT MANDATORY HEAVY WORK — C156 price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion: PRE-SPECIFICATION FIXED below (placebo seed 20261779; 4 measures: close_window_max_drawdown_streak, close_window_max_drawup_streak, close_window_time_under_water, close_window_time_over_water; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C156 PANEL NOT YET BUILT and no C156 toolset/runner exists (divergent partial drafts removed). Build panel data/cache/campaign156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) with a new 5-file toolset scripts/build_c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_features.py, scripts/c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_core.py, scripts/preflight_c156.py, scripts/selftest_c156.py, scripts/run_c156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_xsec_oos.py; py_compile ALL FIVE OK; preflight_c156.py ready:true blocked_reasons=[]; selftest_c156.py PASS; then run FULL literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; placebo seed 20261779; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep); apply fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both); record c156_* status + ALL SHAs in research_state/state.yaml (c156_* block); fix header latest_campaign_done:C156 next_campaign:C157 active_campaign:C157; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). NO ACTIVE BOTTLENECKS.


MANDATORY SEQUENCE (heavy work, no shortcuts — smoke/--max-bars/--no-write/single-config are validation only, NEVER progress, never substitutes; NO OOS inspected before any full sweep):
(1) C152 build panel + 5-file toolset — COMPLETE (data/cache/campaign152_..._5m/, 10 shards x 315648 bars, float32, real_data_only=true fabricated_data=false; py_compile OK; preflight ready:true blocked_reasons=[]; selftest 116/116 PASSED).

(2) C152 FULL literal 2592-config costed OOS sweep — COMPLETE DONE 2026-12-29T06:41:14Z ts 20261229T064114Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.4981410906321682, fee5 -9.577991780135367, fee10 -18.657842469638563, fee20 -36.81754384864496, fee40 -73.13694660665774), 0/0/0 Holm+BH/both, multiple_testing binding; dominant epoch_std_shift_L_dev L120 H12 fee4bps slip0 maker_blend sharpe -0.46262274174256035 pnl_total -14.5248264497796 4/8 windows; metrics SHA 0f52413b244fba921abf8ab7ff3fff22d793a7cf646d35b13bfbcdb03ede7ee4; artifact SHA f8b5cb6dd03545d6f9bd3abb8243919dcb2cd268dbcdef508ff9451a282775f1; 5 reports in reports/*c152*20261229T064114Z*. NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep. Fail-closed rule applied (all_cost_slices_positive=false; beats_bh_rule=false). C152 FROZEN — do NOT re-run C152.

(3) c152_* status + all SHAs recorded in research_state/state.yaml (c152_* block); header latest_campaign_done:C152 next_campaign:C153 active_campaign:C153; AGENTS.md refreshed.

C151 price_only_close_only_cross_sectional_close_price_window_acceleration_curvature_mean_reversion — PRE-SPECIFICATION FIXED (fixed 2026-12-28T23:37:00Z; placebo seed 20261774; 4 measures: window_accel_mean_abs, window_accel_mean_signed, window_accel_max_abs, window_accel_inflection; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; slices {0,5,10,20,40}bps; grid exactly 2592). C151 PANEL BUILT+VALIDATED: 10 shards x 315648 bars, total 184,811,733 bytes, max shard 19,264,904, real_data_only=true fabricated_data=false; meta SHA d714e21e186e3b82e577358789fcb17a4eab90d0e3ca749807d0e01a88e0beaf; provenance SHA 7daf7bc4d967afea2fdfc9b40fee6cd83a383b249266c8ee8792f191da670fac; manifest SHA 507619e6320916780b4ce056380bb07081754216d8e86687f4f0e1d393cf4711; py_compile OK; preflight_c151.py ready:true blocked_reasons=[]; selftest_c151.py 116/116 PASSED. C151 FULL literal 2592-config costed OOS sweep RUNNING in background (pid 9963, bgp_2bf111f320016F96YAMAEofhmw). DO NOT rebuild C151 panel, re-run preflight/selftest, or use smoke/--max-bars/--no-write/single-config. NO OOS inspected before full sweep. HEAVY WORK MANDATORY: the sweep is running; when it completes apply the fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both), record c151_* status + SHAs in research_state/state.yaml (c151_* block), fix header latest_campaign_done:C151 next_campaign:C152 active_campaign:C152, refresh AGENTS.md, commit ONLY if explicitly requested. If the C151 sweep fails or cannot complete, record c151_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker. Once C151 is recorded: pre-specify C152 (NEW price-only close-only cross-sectional family, fixed before any build/OOS result), build its panel + 5-file toolset, py_compile OK, preflight ready:true, selftest PASS, then run the full literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed per C152 pre-spec; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply the same fail-closed rule. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). NO ACTIVE BOTTLENECKS.

Python deps installed (requirements.txt incl. numpy/pandas/scipy/sklearn/statsmodels/pyarrow/ripser/pyyaml/pytest).


## BOTTLENECK REMOVAL (resolved this session)

- Git push/checkpoint persistence: RESOLVED. `git push --dry-run origin main` confirmed auth OK and fast-forward; local HEAD f251a7a630a1f1b7069d79df2294c5125b9d4a83 == `git ls-remote origin main` f251a7a630a1f1b7069d79df2294c5125b9d4a83; working tree clean; branch up to date with origin/main. The prior bounded-30s push failure no longer applies; persistence may now be claimed once remote SHA matches local HEAD (it does). Do NOT rewrite/reset history.

- research_state/state.yaml header (VERIFIED 2026-12-28T06:13:45Z): `latest_campaign_done: C137`, `next_campaign: C138`, `oos_edge_proven: false`, `active_campaign: C138`; 53 c137_* keys recorded (status/verdict/binding/dominant/cost slices/SHAs/finished_at/verified_at/panel/toolset/preflight/selftest). C137 FULL literal 2592-config costed OOS sweep DONE 2026-12-28T06:11:28Z ts 20261228T061128Z -> COMPLETE_FORMAL_NEGATIVE/RETRACTED, binding=cost_slices (0bps +0.11564844320439918 positive, 5bps+ negative), 0/0/0 Holm+BH/both, multiple_testing binding; dominant fourth_recency_half_dev L960 H1 fee4bps slip0 maker_blend sharpe 0.01809341582111617 pnl 0.19570278442062738 3/8 windows; panel total 296,902,744 bytes max shard 30,370,835; preflight ready:true; selftest 96/96 PASSED; py_compile OK. C137 is FROZEN do NOT re-run. Next mandatory: C138 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes). Older notes claiming header C131/C132/C133/C134 are STALE and must be ignored.

- Legacy_c131 confusion (BLOCKER REMOVED): state.yaml contains a `legacy_c131_pre_specified` / `legacy_c131_status=COMPLETE_FORMAL_NEGATIVE/RETRACTED` block for "Cross-Sectional Intraday Drawdown-from-Peak Shock Mean Reversion" on spot OHLCV (campaign290 10x26208, WF 720/168/168, seed 20261497). That is a DIFFERENT frozen legacy campaign — NOT the new price-only close-only C131. Do NOT reuse `scripts/run_c131_drawdown_peak_shock_mr_costed_oos.py` or the legacy panel. The new C131 (below) is price_only_close_only from campaign70 perp_close/log_price, WF 12/3/3, 10x315648, and is genuinely distinct from legacy_c131 drawdown-from-peak (C120 trailing peak-drawdown is also excluded). C131 is now COMPLETE/FROZEN (toolset written, panel built, preflight ready:true, selftest 91/91 PASSED, full 2592 sweep DONE, recorded in the c131_* state block); do NOT re-run C131. C133 is now COMPLETE/FROZEN (see line 1); C134 is the next mandatory campaign.



## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)

Binding objective: genuine out-of-sample stat-arb edge on real Binance 5m USDT-M perp close-only data. C131 is COMPLETE/FROZEN as a NEW price-only close-only cross-sectional family, GENUINELY DISTINCT from C130 (close-price RETURN SIGN-STREAK mean reversion), C128 (close-price RETURN RANK autocorrelation shock MR), C129 (cross-asset close-price RETURN correlation-regime shock MR), C127 (cardinal return autocorrelation shock MR), C126 (linear-trend detrended LEVEL residual autocorrelation MR), C125 (close-price LEVEL rank autocorrelation MR), C124 (close-price LEVEL autocorrelation MR), C123 (close-price quantile-ratio extremity), C122 (close-log-price LEVEL iqr/cv/skew/kurt), C121 (close-log-price DRIFT T-STATISTIC), C120 (trailing peak-drawdown / drawdown-from-peak), C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy C51-C59/C90-C94, fractal/Hurst/DFA C59-C69, legacy_c131 drawdown-from-peak (spot OHLCV WF 720/168/168), and all legacy lineages (legacy_c118 candlestick wick/body OHLC, legacy_c117 return-volume divergence, legacy_c112 Volume Fisher Info, legacy CUSUM drift, legacy market-model residual, legacy_c122 RDS, legacy_c123 renewal-rate, legacy_c127 OBV divergence, legacy_c126 sign-streak, legacy_c128 kyle price impact 10x26208 OHLCV, and all C121-C450 legacy lineages). Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). Pre-specify BEFORE any OOS result; do NOT tune thresholds or inspect OOS before the full sweep. C134 must be a NEW price-only close-only cross-sectional family (full C134 distinctness list, including C132, is fixed in the C134 PRE-SPECIFICATION below), GENUINELY DISTINCT from C131 (close-price window-LEVEL structure), C130 (return SIGN-STREAK), C128 (return RANK autocorrelation), C129 (cross-asset correlation of returns), C127 (cardinal return autocorrelation), C126 (trend-detrended LEVEL residual autocorrelation), C125/C124 (close-price LEVEL rank/level autocorrelation), C123 (quantile-ratio extremity), C122 (close-log-price LEVEL moments), C121 (drift T-STATISTIC), C120 (trailing peak-drawdown), C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, entropy/fractal lineages, legacy_c131 drawdown-from-peak, and all legacy lineages. If a reviewer judges C134 not genuinely distinct, STOP and re-pre-specify before running any config. C133 is COMPLETE/FROZEN (do NOT re-run); C132/C131/C130/C129/C128/C127 are frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED (do NOT re-run).



## C156 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T14:17:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign156_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_duration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]; running_max[j]=max(p[t-L+1..j]), running_min[j]=min(p[t-L+1..j]) for j in window):

  Four close-only close-price WINDOW DRAWDOWN / DRAWUP DURATION / TIME-IN-EXTENT measures (scale-free shares of the window; measure HOW LONG price stays extended away from its running peak/trough — distinct from C146's drawdown/drawup EXTENT magnitude and C144's WHEN the extremes occurred):

    close_window_max_drawdown_streak_L = longest run of consecutive bars j in window with p[j] < running_max[j] (price below running peak, i.e. in drawdown) / L, in [0,1]

    close_window_max_drawup_streak_L   = longest run of consecutive bars j in window with p[j] > running_min[j] (price above running trough, i.e. in drawup) / L, in [0,1]

    close_window_time_under_water_L    = fraction of window bars with p[j] < running_max[j], in [0,1]

    close_window_time_over_water_L     = fraction of window bars with p[j] > running_min[j], in [0,1]

  Degenerate constant window (running_max==running_min==p) -> 0.0 for all four (p is never strictly below/above); NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_window_max_drawdown_streak_L, close_window_max_drawup_streak_L, close_window_time_under_water_L, close_window_time_over_water_L.

  Higher measure => price has spent more time extended away from its running peak/trough and/or longer streaks in drawdown/drawup => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). The uniform ac_z fade/flip rule supplies the symmetric bias; higher measure => more extreme => fade.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261779, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute running max/min and all four duration measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261779.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C156 is NOT):

  NOT C155 (close-price WINDOW MAGNITUDE TREND: OLS fit of |d| on time — slope/tstat/r2/resid_std), NOT C154 (window SIGN-TRANSITION asymmetry / entropy over signed first differences), NOT C153 (whole-window |r| MAGNITUDE INEQUALITY: Gini/q90-median/q75-q25/skew of |r|), NOT C152 (two-epoch DISTRIBUTION-SHIFT of signed d: std/skew/kurt/downside-share), NOT C151 (price ACCELERATION/CURVATURE/JERK: price SECOND differences), NOT C150 (single OLS trend fit of log-price LEVEL p on time), NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), NOT C148 (window RETURN-DISTRIBUTION TAIL: skew/excess-kurt/downside-semivariance-share/tail-ratio of signed returns), NOT C147 (window MEAN-CROSSING/OSCILLATION structure), NOT C146 (window DRAWDOWN/DRAWUP EXTENT — max/avg peak-to-trough MAGNITUDE, not duration), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING — WHEN the argmax/argmin occurred, not how long price stayed extended), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c156 (spot OHLCV average-trade-size / volume microstructure shock MR, WF 720/168/168, campaign290 10x26208 — different panel/frequency/statistic/lineage), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C156 statistic = window drawdown/drawup DURATION and time-in-extent (longest streak below running peak / above running trough, fraction of window under water / over water) — a duration-based excursion object distinct from every magnitude-extent, timing, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown-to-current, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, oscillation/crossing, return-distribution-tail, signed-semimoment, magnitude-trend-fit, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C156 not genuinely distinct, STOP and re-pre-specify before running any config.

## C131 PRE-SPECIFICATION (pre-stated BEFORE any OOS result — fixed, not tunable)

Family: price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT): data/cache/campaign131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]):

  Four close-only price-level window-structure measures:

    close_pct_pos_L    = percentile rank of current price p[t] within window prices {p[t-L+1..t]} (0 lowest .. 1 highest, average ties).

    close_rec_high_L   = count of record highs in window (bars j in [t-L+1,t] where p[j] = max(p[t-L+1..j])).

    close_time_above_mean_L = fraction of window bars where p[j] > mean(p over window).

    close_range_pos_L  = (p[t] - min(window)) / (max(window) - min(window)) (0 at window low, 1 at window high; 0.5 if degenerate max==min).

  NaN for t<L-1 (need full window); finite for t>=L-1; no interior/gap NaN; degenerate zero-range window -> range_pos 0.5; rec_high/time_above_mean/pct_pos computed normally (well-defined).

  Four measures: close_pct_pos_L, close_rec_high_L, close_time_above_mean_L, close_range_pos_L.

  Higher measure => price extended within its trailing window => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261755, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend structure; recompute all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261755.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C131 is NOT):

  NOT C130 (return sign-streak run length), NOT C128 (return rank autocorrelation), NOT C129 (cross-asset Pearson correlation of returns with peers), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125 (close-price LEVEL rank autocorrelation), NOT C124 (close-price LEVEL autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C122 (close-log-price LEVEL iqr/cv/skew/kurt), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy — different panel/frequency/statistic), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT volume/OHLC/beta/residual/session/legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C131 window-structure (percentile position / record-high count / time-above-mean / range position of the CLOSE) is a different statistic from any autocorrelation, moment, sign-streak, correlation, drawdown, acceleration, or quantile-ratio family.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).



## C131 STATUS (COMPLETE FROZEN — FULL literal 2592-config sweep DONE 2026-12-27T20:29:48Z, ts 20261227T202948Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_features.py, scripts/c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_core.py, scripts/preflight_c131.py, scripts/selftest_c131.py, scripts/run_c131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_xsec_oos.py.

  Derived panel BUILT: data/cache/campaign131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_5m/ (10 shards x 315648, float32; total 149,566,431 bytes, max shard 16,212,177; real_data_only=true fabricated_data=false).

  preflight_c131.py ready:true blocked_reasons=[]; selftest_c131.py 91/91 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config). edge_proven=false, binding=cost_slices (all 5 slices negative: 0bps -0.0129, 5bps -18.1959, 10bps -36.3788, 20bps -72.7446, 40bps -145.4763), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_time_above_mean_dev L480 H12 fee4bps slip0 maker_blend sharpe -0.2323856366986264 pnl -3.3168274060283256 2/8 windows beat B&H; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA ef32c4a3d2bbf0f4bbcdb552918cabeb3f681464f42a224ff6163106c1c9319c; artifact SHA 90978a5aa90eb5987b6378cd040157727baea7e1d49771a0552879f756ba6f41; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c131_* block; 64 keys). C131 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C131.



## C132 PRE-SPECIFICATION (pre-stated BEFORE any OOS result — fixed, not tunable; BUILT — full 2592 sweep next)

Family: price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT): data/cache/campaign132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); r_i[t]=p_i[t]-p_i[t-1] with r_i[0]=0; causal trailing window of prices [t-L+1,t]):

  Four close-only close-price range-normalized return extremity measures:

    rn_return_signed_L = r[t] / (range_L + eps)

    rn_return_abs_L    = |r[t]| / (range_L + eps)

    rn_return_up_L     = max(r[t],0) / (range_L + eps)

    rn_return_dn_L     = min(r[t],0) / (range_L + eps)

  where range_L = max(p over window) - min(p over window) (log-price range), eps=1e-12; NaN for t<L-1; finite for t>=L-1; degenerate zero-range window -> 0.0 for all four (no interior/gap NaN).

  Four measures: rn_return_signed, rn_return_abs, rn_return_up, rn_return_dn.

  Higher measure => larger move relative to the trailing close-price range => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261756, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend structure; recompute range and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261756.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C132 is NOT):

  NOT C131 (close-price window-LEVEL structure: pct pos / rec high / time above mean / range position), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125 (close-price LEVEL rank autocorrelation), NOT C124 (close-price LEVEL autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C122 (close-log-price LEVEL iqr/cv/skew/kurt), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (esp. C110 variance-ratio, C109 realized-vol dispersion, C118 OHLC rolling range-volatility, C112 trailing-mean deviation, C123 quantile-ratio extremity), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C132 statistic = close-to-close RETURN normalized by the trailing CLOSE-ONLY RANGE (max-min of log close), a cross-sectional extremity of range-normalized returns — distinct from any autocorrelation, moment, sign-streak, correlation, drawdown, level-window-structure, or quantile-ratio family.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C132 not genuinely distinct, STOP and re-pre-specify before running any config.



## C132 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-27T21:24:21Z ts 20261227T212421Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_features.py, scripts/c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_core.py, scripts/preflight_c132.py, scripts/selftest_c132.py, scripts/run_c132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_xsec_oos.py.

  Derived panel BUILT: data/cache/campaign132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_5m/ (10 shards x 315648, float32; total 254,827,567 bytes, max shard 26,933,104; real_data_only=true fabricated_data=false).

  preflight_c132.py ready:true blocked_reasons=[]; selftest_c132.py 93/93 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config). edge_proven=false, binding=cost_slices (all 5 slices negative), 0/0/0 Holm+BH/both, multiple_testing binding; dominant rn_return_abs_dev L1920 H4 fee4bps slip0 maker_blend sharpe -0.8631600476729051 pnl -40.23032547448986 3/8 windows; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA de51a13acd21d82881d8f37419988a37abed2ba7cf4ef97fa0953637cab8fef2; artifact SHA bb2ad979e02a0d5206c02203b839e85c53d0d616ecc52592196a97effa9b3be0; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c132_* block). C132 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C132.





## C133 PRE-SPECIFICATION (pre-stated BEFORE any OOS result — fixed, not tunable; C133 BUILT/RUN — frozen, do NOT re-run)

Family: price_only_close_only_cross_sectional_close_price_window_distribution_shape_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Mechanic (per asset i, bar t, c_i[t]=close_i[t] linear; causal trailing window [t-L+1,t]):

  Four close-only close-price window-LEVEL DISTRIBUTION-SHAPE measures:

    close_level_skew_L = adjusted Fisher-Pearson skewness of window closes c

    close_level_excess_kurt_L = excess kurtosis of window closes c

    close_level_bowley_skew_L = ((q75+q25)-2*median)/(q75-q25) (0.5 if q75==q25)

    close_level_tail_ratio_L = (max-min)/max(abs(median-min), abs(max-median)) (0.5 if degenerate)

  NaN for t<L-1; finite for t>=L-1; degenerate zero-range window -> 0.5 for tail_ratio and 0.0 for the others with standard degenerate handling.

  Higher measure => window distribution shape more extreme/asymmetric => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite c (seed 20261757, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend structure; recompute all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261757.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C133 is NOT):

  NOT C132 (close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C133 statistic = LINEAR close-price window-LEVEL DISTRIBUTION SHAPE (moment skewness / excess kurtosis / Bowley quartile skewness / tail ratio), distinct from C132 range-normalized RETURN extremity, C131 window-LEVEL point structure, and C122 LOG-price LEVEL moments.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C133 not genuinely distinct, STOP and re-pre-specify before running any config.



## C134 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T00:27:30Z)

Family: price_only_close_only_cross_sectional_close_price_path_recency_concentration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign134_price_only_close_only_cross_sectional_close_price_path_recency_concentration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]):

  Four close-only close-price PATH-RECENCY / VARIATION-CONCENTRATION measures (all scale-free shares of total absolute first-difference variation in the window; no range normalization, no levels, no moments, no autocorrelation):

    path_recency_quarter_L = sum_{j=t-L/4+1..t} |d_i[j]| / (sum_{j=t-L+2..t} |d_i[j]| + eps)

    path_recency_third_L   = sum_{j=t-L/3+1..t} |d_i[j]| / (sum_{j=t-L+2..t} |d_i[j]| + eps)

    path_recency_half_L    = sum_{j=t-L/2+1..t} |d_i[j]| / (sum_{j=t-L+2..t} |d_i[j]| + eps)

    path_max_quarter_L     = max_{q=1..4} sum_{j in quarter q} |d_i[j]| / (sum_{j=t-L+2..t} |d_i[j]| + eps)

  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are), quarter/third/half sub-windows are the most recent contiguous blocks of the window, eps=1e-12, and a zero-total-variation window yields 0.0 for all four (no interior/gap NaN; NaN for t<L-1 as the window needs L prices).

  Higher measure => recent absolute price variation is concentrated in a short recent sub-window relative to the asset's own trailing path => recent overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261758, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261758.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C134 is NOT):

  NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew/excess kurtosis/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL POINT structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (esp. C110 variance-ratio, C109 realized-vol dispersion, C118 OHLC rolling range-volatility, C112 trailing-mean deviation, C123 quantile-ratio extremity), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C134 statistic = SHARE of trailing absolute log-return variation concentrated in the most recent sub-window (quarter/third/half) or in the single most active quarter, a scale-free path-recency/concentration object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-level, variance-ratio, entropy, and fractal family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C134 not genuinely distinct, STOP and re-pre-specify before running any config.



## C134 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T03:19:58Z ts 20261228T031958Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: 0bps -0.3523, 5bps -10.0613, 10bps -19.7704, 20bps -39.1884, 40bps -78.0246), 0/0/0 Holm+BH/both, multiple_testing binding; dominant path_recency_quarter_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.2771126992904844 pnl -2.490832208139678 4/8 windows; panel 10x315648 real_data_only=true fabricated_data=false, total 297,466,925 bytes, max shard 30,654,574; preflight ready:true; selftest 96/96 PASSED; metrics SHA c47c19c96f98eef31f4ebfaf2115333d4fc153504adb3470566d03e28e357d0e; artifact SHA dc8e339524bfc8155a430e3fd99d561bf76365abca1b297f6cd174e1df3d4ac7; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c134_* block). C134 is FROZEN do NOT re-run. Next mandatory: C135 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## C135 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T04:15:00Z)

Family: price_only_close_only_cross_sectional_close_price_return_skewness_path_concentration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign135_price_only_close_only_cross_sectional_close_price_return_skewness_path_concentration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]):

  Four close-only close-price RETURN SKEWNESS / THIRD-MOMENT PATH-CONCENTRATION measures, all scale-free shares of total absolute-cubed first-difference variation in the window; no range normalization, no levels, no autocorrelation:

    cubed_recency_quarter_L = sum_{j=t-L/4+1..t}|d_i[j]|^3 / (sum_{j=t-L+2..t}|d_i[j]|^3 + eps)

    cubed_recency_third_L   = sum_{j=t-L/3+1..t}|d_i[j]|^3 / (sum_{j=t-L+2..t}|d_i[j]|^3 + eps)

    cubed_recency_half_L    = sum_{j=t-L/2+1..t}|d_i[j]|^3 / (sum_{j=t-L+2..t}|d_i[j]|^3 + eps)

    cubed_max_quarter_L     = max_{q=1..4} sum_{j in quarter q}|d_i[j]|^3 / (sum_{j=t-L+2..t}|d_i[j]|^3 + eps)

  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are), quarter/third/half sub-windows are the most recent contiguous blocks of the window, eps=1e-12, and a zero-total-variation window yields 0.0 for all four (no interior/gap NaN; NaN for t<L-1 as the window needs L prices).

  Higher measure => recent cubed absolute price variation is concentrated in a short recent sub-window relative to the asset's own trailing path => recent overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261759, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261759.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C135 is NOT):

  NOT C134 (share of trailing |d| first-moment absolute variation concentrated in recent sub-window — C135 uses |d|^3 cubed magnitude, a third-moment statistic that weights outliers differently), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew/excess kurtosis/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL POINT structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C135 statistic = SHARE of trailing cubed absolute log-return variation |d|^3 concentrated in the most recent sub-window (quarter/third/half) or in the single most active quarter — a third-moment path-concentration object distinct from C134's first-moment |d| path-recency and every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-level, variance-ratio, entropy, and fractal family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C135 not genuinely distinct, STOP and re-pre-specify before running any config.



## C135 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T04:42:28Z ts 20261228T044228Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative except 0bps positive 0.1261 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant cubed_recency_half_dev L960 H1 fee4bps slip0 maker_blend sharpe -0.0024218858402010194 pnl -0.026788651599077173 4/8 windows; panel 10x315648 real_data_only=true fabricated_data=false, total 304,725,714 bytes, max shard 31,295,834; preflight ready:true; selftest 96/96 PASSED; metrics SHA 25d8329fcbe1d3c580113d4694e3fce398e4d4915b9a1d5b3e3987bded5f38ff; artifact SHA d9318f2d5bcb651b5224af0ec269deec7b82750cbd788abb23e07864e389f9af; SHAs in research_state/state.yaml (c135_* block). C135 is FROZEN do NOT re-run. Next mandatory: C136 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## C136 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T05:07:00Z)

Family: price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign136_price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]):

  Four close-only close-price SECOND-MOMENT PATH-CONCENTRATION measures, all scale-free shares of total squared first-difference variation in the window; no range normalization, no levels, no autocorrelation, no |d|^1 or |d|^3 weighting:

    squared_recency_quarter_L = sum_{j=t-L/4+1..t}|d_i[j]|^2 / (sum_{j=t-L+2..t}|d_i[j]|^2 + eps)

    squared_recency_third_L   = sum_{j=t-L/3+1..t}|d_i[j]|^2 / (sum_{j=t-L+2..t}|d_i[j]|^2 + eps)

    squared_recency_half_L    = sum_{j=t-L/2+1..t}|d_i[j]|^2 / (sum_{j=t-L+2..t}|d_i[j]|^2 + eps)

    squared_max_quarter_L     = max_{q=1..4} sum_{j in quarter q}|d_i[j]|^2 / (sum_{j=t-L+2..t}|d_i[j]|^2 + eps)

  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are), quarter/third/half sub-windows are the most recent contiguous blocks of the window, eps=1e-12, and a zero-total-variation window yields 0.0 for all four (no interior/gap NaN; NaN for t<L-1 as the window needs L prices).

  Higher measure => recent squared price variation is concentrated in a short recent sub-window relative to the asset's own trailing path => recent overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261760, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261760.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C136 is NOT):

  NOT C135 (share of trailing |d|^3 third-moment absolute variation concentrated in recent sub-window — C136 uses |d|^2 squared magnitude, a distinct second-moment statistic that weights outliers less than the |d|^3 third moment), NOT C134 (share of trailing |d| first-moment absolute variation — first moment), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew/excess kurtosis/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL POINT structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (esp. C110 variance-ratio, C109 realized-vol dispersion, C118 OHLC rolling range-volatility, C112 trailing-mean deviation, C123 quantile-ratio extremity), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C136 statistic = SHARE of trailing squared log-return variation |d|^2 concentrated in the most recent sub-window (quarter/third/half) or in the single most active quarter — a scale-free second-moment path-concentration object distinct from C134's first-moment |d| path-recency and C135's third-moment |d|^3 path-concentration, and distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-level, variance-ratio, entropy, and fractal family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C136 not genuinely distinct, STOP and re-pre-specify before running any config.



## C136 STATUS (TO COMPLETE — do not re-run after freeze; pre-spec fixed 2026-12-28T05:07:00Z, NOT YET BUILT/RUN)

Five-file toolset to build: scripts/build_c136_price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion_features.py, scripts/c136_price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion_core.py, scripts/preflight_c136.py, scripts/selftest_c136.py, scripts/run_c136_price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion_xsec_oos.py.

Derived panel to build: data/cache/campaign136_price_only_close_only_cross_sectional_close_price_squared_return_path_concentration_mean_reversion_5m/ (10 shards x 315648, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mandatory sequence: pre-spec (fixed above) -> BUILD panel with own 5-file toolset -> py_compile OK -> preflight_c136.py ready:true blocked_reasons=[] -> selftest_c136.py PASS -> FULL literal 2592-config costed OOS sweep via runner (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261760; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) -> metrics npz + 5 reports + artifact -> apply fail-closed rule (edge_proven=true IFF exposure>0 AND all 5 slices OOS net>0 AND beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both) -> record dominant signal/config, binding constraint, any_exposure, all_cost_slices_positive, beats_bh_rule, n_survive_holm/bh/both, stability/mde/attribution, SHAs, finished_at_utc/verified_at_utc in research_state/state.yaml (c136_* block) -> fix header latest_campaign_done:C136 next_campaign:C137 active_campaign:C137 -> refresh AGENTS.md header + INITIAL TASK -> commit ONLY if explicitly requested. HEAVY WORK MANDATORY: C136 pre-spec (fixed above) + build + full literal 2592-config sweep are all mandatory; smoke/--max-bars/single-config are validation only, NOT progress, never substitute. A smoke or single-config result is NOT evidence. If C136 cannot complete, record c136_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.



## C136 RESULT (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T05:10:07Z ts 20261228T051007Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (0bps +0.015882653786303436 positive but 5bps+ negative -> all_cost_slices_positive=false), multiple_testing binding, 0/0/0 Holm+BH/both; dominant squared_recency_quarter_dev L960 H12 fee4bps slip0 maker_blend sharpe -0.20479274038640152 pnl -1.565069901519612 6/8 windows; panel 10x315648 real_data_only=true fabricated_data=false, total 304,397,327 bytes, max shard 31,344,883; preflight ready:true; selftest 96/96 PASSED; py_compile OK; metrics SHA fc42621f62a065894005ec9ef351146c143fdf87b65a35da0d53003bffd8a95b; artifact SHA e47906b291b6d3f65cfdf117b752254672dbad43cfaca1024f39dab3419a9e40; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c136_* block). C136 is FROZEN do NOT re-run. Next mandatory: C137 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## C137 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T05:35:00Z)

Family: price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]):

  Four close-only close-price FOURTH-MOMENT PATH-CONCENTRATION measures, all scale-free shares of total fourth-power first-difference variation in the window; no range normalization, no levels, no autocorrelation, no |d|^1/|d|^2/|d|^3 weighting:

    fourth_recency_quarter_L = sum_{j=t-L/4+1..t}|d_i[j]|^4 / (sum_{j=t-L+2..t}|d_i[j]|^4 + eps)

    fourth_recency_third_L   = sum_{j=t-L/3+1..t}|d_i[j]|^4 / (sum_{j=t-L+2..t}|d_i[j]|^4 + eps)

    fourth_recency_half_L    = sum_{j=t-L/2+1..t}|d_i[j]|^4 / (sum_{j=t-L+2..t}|d_i[j]|^4 + eps)

    fourth_max_quarter_L     = max_{q=1..4} sum_{j in quarter q}|d_i[j]|^4 / (sum_{j=t-L+2..t}|d_i[j]|^4 + eps)

  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are), quarter/third/half sub-windows are the most recent contiguous blocks of the window, eps=1e-12, and a zero-total-variation window yields 0.0 for all four (no interior/gap NaN; NaN for t<L-1 as the window needs L prices).

  Higher measure => recent fourth-power (tail-weighted) price variation is concentrated in a short recent sub-window relative to the asset's own trailing path => recent overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261761, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261761.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C137 is NOT):

  NOT C136 (share of trailing |d|^2 second-moment variation concentrated in recent sub-window — C137 uses |d|^4 fourth power, a distinct fourth-moment/tail-weighted functional that weights jumps far more heavily than the |d|^2 second moment), NOT C135 (|d|^3 third-moment absolute variation), NOT C134 (|d| first-moment absolute variation), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: moment skew/excess kurtosis/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL POINT structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c137 (spot OHLCV intraday price-acceleration second-difference shock MR, WF 720/168/168 — different panel/frequency/statistic: acceleration of returns vs fourth-power close-first-difference path concentration), NOT all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C137 statistic = SHARE of trailing fourth-power log-return variation |d|^4 concentrated in the most recent sub-window (quarter/third/half) or in the single most active quarter — a scale-free fourth-moment (tail-weighted) path-concentration object distinct from C134's first-moment |d|, C135's third-moment |d|^3, and C136's second-moment |d|^2 path-concentration, and distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-level, variance-ratio, entropy, and fractal family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C137 not genuinely distinct, STOP and re-pre-specify before running any config.



## C137 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T06:11:28Z ts 20261228T061128Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_features.py, scripts/c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_core.py, scripts/preflight_c137.py, scripts/selftest_c137.py, scripts/run_c137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_5m/ (10 shards x 315648, float32; total 296,902,744 bytes, max shard 30,370,835; real_data_only=true fabricated_data=false; meta SHA 5d0c363af7895be11bf91fdc4fa773e1c9eb936cecce00d0241fef6a51650804; provenance SHA b67fc9f6b4047b4ec51cce3c4c82d635414bde541397fdf1ad2669371536c505; manifest SHA 6a9bb24c1e8478b13e196a7d44b24fdd899d5f743bba8c336ec9bc39abcd8b19; shard SHAs in state.yaml c137_shard_sha256).

  preflight_c137.py ready:true blocked_reasons=[]; selftest_c137.py 96/96 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config). edge_proven=false, binding=cost_slices (0bps +0.11564844320439918 positive but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant fourth_recency_half_dev L960 H1 fee4bps slip0 maker_blend sharpe 0.01809341582111617 pnl 0.19570278442062738 3/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA 69f4e3d02cf35213792b1b0188b610cf4037c3b910f39adbfab5502fb4a9319b; artifact SHA 7d52d2067c7452cccf707d479f0721f40373c34b27a325ae913cda9beea24e55; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c137_* block; 53 keys). C137 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C137. Next mandatory: C139 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no substitutes).



## FROZEN REFERENCE (do NOT re-run) C137 is COMPLETE/FROZEN: panel data/cache/campaign137_price_only_close_only_cross_sectional_close_price_fourth_moment_path_concentration_mean_reversion_5m/ (total 296,902,744 bytes, max shard 30,370,835); metrics SHA 69f4e3d02cf35213792b1b0188b610cf4037c3b910f39adbfab5502fb4a9319b; artifact SHA 7d52d2067c7452cccf707d479f0721f40373c34b27a325ae913cda9beea24e55; 5 report SHAs and tool/panel SHAs in research_state/state.yaml (c137_* block). Full literal 2592-config costed OOS sweep DONE 2026-12-28T06:11:28Z; RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding; dominant fourth_recency_half_dev L960 H1 fee4bps slip0 maker_blend sharpe 0.01809341582111617 pnl 0.19570278442062738 3/8 windows. Next mandatory: C138 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## FROZEN REFERENCE (do NOT re-run)

  C128: panel data/cache/campaign128_price_only_close_only_cross_sectional_close_price_return_rank_autocorrelation_shock_mean_reversion_5m/ (total 272,500,086 bytes, max shard 27,816,860); metrics SHA dccf21f4741bb7d680d4155a08e6a87efca5de354e689a14c6760c6b1978e447; artifact SHA 9a2ca0cf75d0c484b05036b27ab8c13e04e0756e0131a7adb006872ec200d237. Do NOT use run_c128_kyle_price_impact_shock_mr_costed_oos.py (legacy 10x26208 OHLCV).

  C129: panel data/cache/campaign129_price_only_close_only_cross_sectional_close_price_cross_asset_correlation_regime_shock_mean_reversion_5m/ (total 292,828,185 bytes, max shard 29,929,750); metrics SHA c5dd9dbd76af41b3486c2699b65f9968117065fee9528a97f7ec5f38717147f1; artifact SHA 7d58ee25953468d1625d69817ac6038ec8f341214938467633f2e7e55a3d411c. Do NOT use run_c129_roll_effective_spread_shock_mr_costed_oos.py (legacy OHLCV/volume).

  C130: panel data/cache/campaign130_price_only_close_only_cross_sectional_close_price_return_sign_streak_mean_reversion_5m/. Do NOT use run_c130_amihud_illiquidity_shock_mr_costed_oos.py (legacy OHLCV).

  C131: panel data/cache/campaign131_price_only_close_only_cross_sectional_close_price_window_structure_mean_reversion_5m/ (total 149,566,431 bytes, max shard 16,212,177); metrics SHA ef32c4a3d2bbf0f4bbcdb552918cabeb3f681464f42a224ff6163106c1c9319c; artifact SHA 90978a5aa90eb5987b6378cd040157727baea7e1d49771a0552879f756ba6f41. Do NOT use run_c131_drawdown_peak_shock_mr_costed_oos.py (legacy spot OHLCV).

  C132: panel data/cache/campaign132_price_only_close_only_cross_sectional_close_price_range_normalized_return_extremity_mean_reversion_5m/ (total 254,827,567 bytes, max shard 26,933,104); metrics SHA de51a13acd21d82881d8f37419988a37abed2ba7cf4ef97fa0953637cab8fef2; artifact SHA bb2ad979e02a0d5206c02203b839e85c53d0d616ecc52592196a97effa9b3be0. Do NOT use run_c132_return_autocorr_shock_mr_costed_oos.py (non-distinct return-autocorr lineage) — C132 evidence uses the range_normalized_return_extremity xsec_oos runner.

  C133: panel data/cache/campaign133_price_only_close_only_cross_sectional_close_price_window_distribution_shape_mean_reversion_5m/ (total 271,389,684 bytes, max shard 28,989,437); metrics SHA fe48ff5b62caa1130f393e2c0329df9ac7b5be0e50813d7129a8665b5b85dea8; artifact SHA 54b4de8774eb6fbdb317cfa9cbee8f6b73f1b24d1a22afef6de5af5dd2223ba1. Do NOT re-run C133.

  C134: panel data/cache/campaign134_price_only_close_only_cross_sectional_close_price_path_recency_concentration_mean_reversion_5m/ (total 297,466,925 bytes, max shard 30,654,574); metrics SHA c47c19c96f98eef31f4ebfaf2115333d4fc153504adb3470566d03e28e357d0e; artifact SHA dc8e339524bfc8155a430e3fd99d561bf76365abca1b297f6cd174e1df3d4ac7. Do NOT re-run C134.



## LEGACY ARTIFACTS (do not reuse for C131/C132/C133/C134)

All C1-C127 frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C1-C127. Do NOT reuse: legacy_c112_*, C111 range-vol, scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_legacy_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_c108_oird_shock_mr_costed_oos.py, scripts/run_c110_market_model_residual_shock_mr_costed_oos.py, scripts/run_c98_close_within_range_*.py, data/cache/_ckpt_c98_close_within_range_*, data/cache/campaign111_rangevol_features_*.npz, the legacy run_c115_return_skewness_shock_mr_costed_oos.py, and all C113-C450 legacy runners/panels. legacy_c118 (candlestick OHLC), legacy_c117 (return-volume divergence), legacy_c112 (Volume Fisher Info), legacy CUSUM/market-model residual, legacy_c122 RDS (OHLC range-distribution-shape, campaign290_ohlcv.pkl 10x26208, WF 720/168/168), legacy_c123 renewal-rate (scripts/run_c123_renewal_shock_mr_costed_oos.py — OHLC High/Low record-rate, WF 720/168/168, campaign290 10x26208, REMOVED as incompatible with close-only spec), legacy_c127 OBV divergence (scripts/run_c127_obv_divergence_shock_mr_costed_oos.py, campaign127_obv_divergence, 10x26208 OHLCV, COMPLETE_FORMAL_NEGATIVE/RETRACTED), legacy_c126 sign-streak (scripts/run_c126_signstreak_shock_mr_costed_oos.py, campaign126_sstreak, 10x26208 OHLCV, COMPLETE_FORMAL_NEGATIVE/RETRACTED), legacy_c128 kyle price impact (scripts/run_c128_kyle_price_impact_shock_mr_costed_oos.py, _ckpt_c128_kip_10x26208, 10x26208 OHLCV — frozen, NOT the new C128), legacy_c131 drawdown-from-peak (scripts/run_c131_drawdown_peak_shock_mr_costed_oos.py, spot OHLCV WF 720/168/168 campaign290 10x26208, legacy_c131_status=COMPLETE_FORMAL_NEGATIVE/RETRACTED — frozen, NOT the new C131), and all C121-C450 legacy lineages are frozen. C131 uses the campaign70 10x315648 perp_close panel only and must be genuinely distinct from all of them (including legacy_c131 drawdown-from-peak and C120 trailing peak-drawdown); C132 likewise uses the campaign70 10x315648 perp_close panel only and must be genuinely distinct from all of them.

## C138 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T06:16:33Z)

Family: price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign138_price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion_5m/ (10 shards x 315648 bars, float32).

Mechanic: per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1], d_i[0]=0; window [t-L+1,t]. Four scale-free path-efficiency (net displacement over gross path length) measures:

  path_efficiency_L = |p[t]-p[t-L+1]| / (sum_{j=t-L+2..t}|d_i[j]| + eps)

  path_efficiency_recency_quarter_L = |p[t]-p[t-L/4+1]| / (sum_{j=t-L/4+2..t}|d_i[j]| + eps)

  path_efficiency_recency_half_L = |p[t]-p[t-L/2+1]| / (sum_{j=t-L/2+2..t}|d_i[j]| + eps)

  path_efficiency_max_quarter_L = max_{q=1..4} |sum_{j in quarter q} d_i[j]| / (sum_{j in quarter q}|d_i[j]| + eps)

eps=1e-12; zero-total-variation window -> 0.0; NaN for t<L-1.

Higher measure => straighter/more monotonic recent path => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

Per bar: cross-sectional rank_z; D=mean(top FRAC)-mean(bottom FRAC) FRAC=1/3; ac_z=causal trailing z over ZLB=2016; fade when ac_z>=1.0, flip when <=-1.0.

Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo seed 20261762.

Grid: 4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants = 2592.

WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261762.

Distinctness: NOT C134/C135/C136/C137 (path-concentration of |d|^k), NOT C133 (level distribution shape), NOT C132 (range-normalized return), NOT C131 (window-level point structure), NOT C122 (log-price level moments), NOT C130 (sign-streak), NOT C128 (rank autocorr), NOT C129 (cross-asset corr), NOT C127 (cardinal autocorr), NOT C126 (trend-detrended residual autocorr), NOT C125/C124 (level rank/level autocorr), NOT C123 (quantile-ratio), NOT C121 (drift t-stat), NOT C120 (peak-drawdown), NOT C119..C137, NOT entropy/fractal/legacy. Price-only close-only from perp_close. Statistic = net-displacement-over-gross-path (straightness) and its recency, distinct from every prior family.

Fail-closed: oos_edge_proven=true IFF exposure>0 AND all 5 slices OOS net>0 AND beats B&H on same WF 12/3/3; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).



## C138 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T07:28:50Z ts 20261228T072850Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c138_price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion_features.py, scripts/c138_price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion_core.py, scripts/preflight_c138.py, scripts/selftest_c138.py, scripts/run_c138_price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign138_price_only_close_only_cross_sectional_close_price_path_efficiency_mean_reversion_5m/ (10 shards x 315648, float32; total 286,565,184 bytes, max shard 29,554,409; real_data_only=true fabricated_data=false; meta SHA 88b8ff015bf9476f89dd7c4f7dc1130aa653b643a5c71b487ea08a3170fea4af; provenance SHA 55ea2ecf388c93eaef33518038255b9975e2fd13e3c15d00cbaca1764db4a4a1; manifest SHA 16cf7cced1ca9d058e0cdb48a15fc02c6730a1a0e640cd5f1ec786ad9e315f81; shard SHAs in state.yaml c138_shard_sha256).

  preflight_c138.py ready:true blocked_reasons=[]; selftest_c138.py 96/96 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config). edge_proven=false, binding=cost_slices (all 5 slices negative: 0bps -0.29315851911344754, 5bps -25.747365953258203, 10bps -51.20157338740296, 20bps -102.10998825569246, 40bps -203.92681799227145), 0/0/0 Holm+BH/both, multiple_testing binding; dominant path_efficiency_L_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.4403297031143745 pnl -8.488410037131713 3/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA 6585201a7a8933d9b3237fbcf605ca4fb19a6f8371282ed6b5a971e737f97bbf; artifact SHA 2c799f05f1b9ca6b2a4df882e77067947744923de0317cd4bda77676a9cd98e3; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c138_* block; 64 keys). C138 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C138.



## C139 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T07:35:00Z)

Family: price_only_close_only_cross_sectional_close_price_directional_choppiness_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign139_price_only_close_only_cross_sectional_close_price_directional_choppiness_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic: per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1], d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]. Four scale-free close-only close-price WINDOW DIRECTIONAL / TREND-PERSISTENCE measures (no range normalization, no levels-as-levels beyond log price, no autocorrelation, no |d|^k path-concentration shares):

  close_price_max_run_length_L   = length of the longest same-sign run of d_i within [t-L+2,t] / L

  close_price_directional_bias_L = (count_{j in window}(d_i[j]>0) - count(d_i[j]<0)) / max(count(d_i[j]!=0),1), in [-1,1]

  close_price_same_sign_fraction_L = fraction of adjacent pairs (j,j+1) in [t-L+2,t-1] where sign(d_i[j]) == sign(d_i[j+1])

  close_price_net_drift_L        = (p_i[t] - p_i[t-L+1]) / (L-1)

eps not required; zero/no-movement window -> max_run=(L-1)/L, directional_bias=0, same_sign_fraction=1, net_drift=0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => more persistent/directional recent path => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures (directional_bias, net_drift) higher positive => upward extended => SHORT; higher negative => downward extended => LONG, consistent with top-tercile-short/bottom-tercile-long.

Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261763, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261763.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C139 is NOT):

  NOT C138 (path efficiency net/gross straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (close-price window-LEVEL distribution shape: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length — current streak, not window-aggregate direction structure), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). The existing legacy scripts/run_c139_atr_shock_mr_costed_oos.py (OHLCV true-range/ATR, campaign 5m spot OHLCV) is INCOMPATIBLE with the close-only spec and is NOT this C139. C139 statistic = window-aggregate directional/track-persistence structure (max run, directional bias, same-sign fraction, net drift) — a distinct family from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, path-concentration-share, and path-efficiency family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C139 not genuinely distinct, STOP and re-pre-specify before running any config.



## INITIAL TASK (SUPERSEDED 2026-12-28T13:20:00Z — C144 is COMPLETE/FROZEN and C145 is PRE-SPECIFIED/NOT BUILT; the authoritative latest INITIAL TASK is the 13:20:00Z block below. Do not act on this 12:35 block.)

C139 is COMPLETE/FROZEN (panel built; preflight ready:true; selftest 99/99 PASSED; py_compile OK; real_data_only=true fabricated_data=false). C139 FULL sweep DONE 2026-12-28T08:37:11Z: edge_proven=false, binding=cost_slices (0bps +0.2302 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_price_net_drift_dev L960 H1 fee4bps slip0 maker_blend sharpe 0.3169292794208041 pnl 16.62077297968562 3/8 windows; metrics SHA 4bb12bfcc4f1d9e8d5a924a85bc3428f52a77782e113b7456269051b2c56510d; artifact SHA 5619a9b6f327c0707c5ecdb599c8953222bf6549bb856cb7dc129bfa346e289f. C139 FROZEN — do NOT re-run.

C140 is COMPLETE/FROZEN (panel 10 shards x 315648, total 301,806,293 bytes, max shard 30,904,056; preflight ready:true; selftest 98/98 PASSED; py_compile OK; real_data_only=true fabricated_data=false). C140 FULL sweep DONE 2026-12-28T09:22:00Z: edge_proven=false, binding=cost_slices (0bps -0.1986 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant large_move_concentration_L_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.377563727638327 pnl -7.35788997241179 2/8 windows; metrics SHA c668195c43463a9ec7e8c6ee0d8925b4a6f83c83af25955caea4841984d8db02; artifact SHA fdde7e403f3c21cd04b1e06a24e55b1a2e77553c409f0804937d034a656e3338. C140 FROZEN — do NOT re-run.

C141 is COMPLETE/FROZEN (FULL literal 2592-config costed OOS sweep DONE 2026-12-28T10:33:08Z ts 20261228T103308Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding; dominant trend_shift_L_dev L960 H4 fee4bps slip0 maker_blend sharpe 0.2682 pnl 8.4833 5/8 windows; panel 319,517,600 bytes max shard 32,787,725; preflight ready:true; selftest 102/102 PASSED; py_compile OK; real_data_only=true fabricated_data=false). C141 FROZEN — do NOT re-run.

C142 is COMPLETE/FROZEN (FULL literal 2592-config costed OOS sweep DONE 2026-12-28T11:09:54Z ts 20261228T110954Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant downside_upside_abs_mean_diff_L_dev L60 H12 fee4bps slip0 maker_blend sharpe -0.11322059428354184 pnl -3.634898879476892 2/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 304,720,810 bytes max shard 31,351,375; preflight ready:true; selftest 99/99 PASSED; py_compile OK; metrics SHA 1d9c88120829fda47b281855ac274794a4127597b2fef941651e5cf9359ab0f3; artifact SHA 44128d0f49746bfce0cc3b821d0de28f9df6647f5458dcf6c013aa34389854c8; c142_* block recorded in research_state/state.yaml). C142 FROZEN — do NOT re-run.

Next focus campaign: C144 (NEW — PRE-SPECIFY before build/run, then build + full literal 2592-config costed OOS sweep mandatory; see C143 PRE-SPECIFICATION format as template). Bottlenecks removed: git push persistence RESOLVED (local HEAD == remote main, working tree clean); state.yaml header now reads latest_campaign_done:C143 next_campaign:C144 active_campaign:C144 (refreshed 2026-12-28T12:35:00Z). HEAVY WORK MANDATORY: C144 pre-spec (fixed before any build/OOS result) + build + full literal 2592-config costed OOS sweep are all mandatory; smoke/--max-bars/single-config are validation only, NOT progress, never substitute. A smoke or single-config result is NOT evidence. If C144 cannot complete, record c144_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.



## C140 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T08:28:05Z)

Family: price_only_close_only_cross_sectional_close_price_return_volatility_clustering_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign140_price_only_close_only_cross_sectional_close_price_return_volatility_clustering_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic: per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1], d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t] (n=L-1 differences). Four scale-free close-only close-price RETURN MAGNITUDE / VOLATILITY-CLUSTERING measures (no directional sign, no price levels as levels, no range normalization, no |d|^k recency-concentration shares — these measure whether large moves cluster together within the window):

  abs_ret_autocorr_lag1_L   = Pearson autocorrelation of {|d_i[j]|} at lag 1 within [t-L+2,t]

  abs_ret_autocorr_lag2_L   = Pearson autocorrelation of {|d_i[j]|} at lag 2 within [t-L+2,t]

  sq_ret_autocorr_lag1_L    = Pearson autocorrelation of {|d_i[j]|^2} at lag 1 within [t-L+2,t]

  large_move_concentration_L = sum of the largest m=max(1,floor((L-1)/10)) values of |d_i[j]| / (sum_{j=t-L+2..t}|d_i[j]| + eps)

eps=1e-12; degenerate window (fewer than 2 differences, constant |d| series, or total |d|==0) -> 0.0 for all four (no interior/gap NaN); NaN for t<L-1; finite for t>=L-1.

Higher measure => recent price moves cluster in magnitude (large moves bunch together / volatility persists) => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261764, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261764.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C140 is NOT):

  NOT C139 (directional choppiness / run-length / directional bias / same-sign fraction / net drift — sign-persistence structure, not magnitude clustering), NOT C138 (path efficiency net/gross straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — recency of magnitude, not within-window magnitude clustering), NOT C133 (close-price window-LEVEL distribution shape: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C140 statistic = within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING (autocorrelation of |d| and |d|^2 at lags 1-2 plus share of total absolute variation carried by the largest ~10% of moves) — a distinct family from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation-of-returns, correlation, drawdown, quantile-ratio, path-concentration-share, path-efficiency, and directional-choppiness family above. Note C140 autocorrelates |d|/|d|^2 within the window (volatility clustering), distinct from C127/C128 which autocorrelate signed returns.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C140 not genuinely distinct, STOP and re-pre-specify before running any config.



## C140 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T09:22:00Z ts 20261228T092200Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (0bps -0.1986 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant large_move_concentration_L_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.377563727638327 pnl -7.35788997241179 2/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false; metrics SHA c668195c43463a9ec7e8c6ee0d8925b4a6f83c83af25955caea4841984d8db02; artifact SHA fdde7e403f3c21cd04b1e06a24e55b1a2e77553c409f0804937d034a656e3338; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c140_* block). C140 FROZEN — do NOT re-run. Next mandatory: C141 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## C141 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T09:59:52Z)

Family: price_only_close_only_cross_sectional_close_price_two_epoch_trend_shift_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign141_price_only_close_only_cross_sectional_close_price_two_epoch_trend_shift_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic: per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1], d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]. Split the window into an older half O = prices [t-L+1, t-L/2] (differences d over [t-L+2, t-L/2]) and a recent half R = prices [t-L/2+1, t] (differences d over [t-L/2+1, t]); each half holds L/2-1 differences (all lookbacks {60,120,240,480,960,1920} are even). Four scale-free close-only close-price TWO-EPOCH TREND-SHIFT / MOMENTUM-DIVERGENCE measures (no level-as-level, no range normalization, no |d|^k recency-concentration share, no whole-window autocorrelation — these measure how the trend and activity SHIFT between the older and recent epochs):

  older_mean_d_L      = mean of d_i over older-half differences

  recent_mean_d_L     = mean of d_i over recent-half differences

  older_mean_abs_d_L  = mean of |d_i| over older-half differences

  recent_mean_abs_d_L = mean of |d_i| over recent-half differences

  trend_shift_L            = recent_mean_d_L - older_mean_d_L

  trend_ratio_L            = recent_mean_d_L / (older_mean_d_L + eps)

  activity_shift_L         = recent_mean_abs_d_L - older_mean_abs_d_L

  recent_drift_share_L     = |recent_mean_d_L| / (|recent_mean_d_L| + |older_mean_d_L| + eps)

eps=1e-12; degenerate half (no differences or all zero) -> 0.0 for the affected measure; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => recent epoch diverges from older epoch in direction or intensity (trend shift / activity shift / recent-drift dominance) => recent overextension in the new direction => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures (trend_shift, trend_ratio) higher positive = upward-extended recent trend => SHORT; consistent with top-short/long-bottom.

Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261765, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261765.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C141 is NOT):

  NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 at lags 1-2 plus largest-~10% move concentration over the whole window — not a two-epoch trend shift), NOT C139 (aggregate directional choppiness: max run length / directional bias / same-sign fraction / net drift over the whole window — not an older-vs-recent epoch shift), NOT C138 (path efficiency net/gross straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share, not signed drift/activity epoch shift), NOT C133 (close-price window-LEVEL distribution shape: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL iqr/cv/skew/kurt), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C141 statistic = intra-window two-epoch trend-shift & activity-shift (older-half vs recent-half mean signed drift difference/ratio, activity difference, and recent drift share) — a temporal trend-evolution object distinct from every aggregate-direction, magnitude-concentration, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-efficiency, and directional-choppiness family above. Unlike C140 (whole-window |d| autocorrelation) and C139 (whole-window aggregate direction), C141 splits the window into two epochs and measures the SHIFT between them.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C141 not genuinely distinct, STOP and re-pre-specify before running any config.



## C142 FROZEN REFERENCE (do NOT re-run)

C142 price_only_close_only_cross_sectional_close_price_return_sign_magnitude_asymmetry_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-28T11:09:54Z ts 20261228T110954Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant downside_upside_abs_mean_diff_L_dev L60 H12 fee4bps slip0 maker_blend sharpe -0.11322059428354184 pnl -3.634898879476892 2/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 304,720,810 bytes max shard 31,351,375; preflight ready:true; selftest 99/99 PASSED; py_compile OK; metrics SHA 1d9c88120829fda47b281855ac274794a4127597b2fef941651e5cf9359ab0f3; artifact SHA 44128d0f49746bfce0cc3b821d0de28f9df6647f5458dcf6c013aa34389854c8; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c142_* block). C142 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C142.



## C143 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T11:15:00Z)

Family: price_only_close_only_cross_sectional_close_price_multi_epoch_momentum_divergence_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT): data/cache/campaign143_price_only_close_only_cross_sectional_close_price_multi_epoch_momentum_divergence_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]. Split the window into three equal epochs: OLD = prices [t-L+1, t-2L/3] (differences d over [t-L+2, t-2L/3]), MID = prices [t-2L/3+1, t-L/3] (differences d over [t-2L/3+2, t-L/3]), RECENT = prices [t-L/3+1, t] (differences d over [t-L/3+2, t]); each epoch holds (L/3)-1 differences (all lookbacks {60,120,240,480,960,1920} are divisible by 3). Four scale-free close-only close-price MULTI-EPOCH MOMENTUM-DIVERGENCE / DRIFT-TERM-STRUCTURE measures (no level-as-level, no range normalization, no |d|^k recency-concentration share, no whole-window autocorrelation — these measure how signed drift is STRUCTURED across the three epochs within the window):

  drift_old_L          = mean of d_i over oldest-epoch differences

  drift_mid_L          = mean of d_i over middle-epoch differences

  drift_recent_L       = mean of d_i over recent-epoch differences

  drift_acceleration_L      = drift_recent_L - 2*drift_mid_L + drift_old_L   (second difference of epoch drifts; trend acceleration/deceleration)

  epoch_drift_spread_L      = max(drift_old_L, drift_mid_L, drift_recent_L) - min(drift_old_L, drift_mid_L, drift_recent_L)   (dispersion/instability of drift direction across epochs)

  recent_drift_dominance_L  = |drift_recent_L| / (|drift_old_L| + |drift_mid_L| + |drift_recent_L| + eps)   (share of total |epoch drift| carried by the recent epoch)

  mid_vs_ends_drift_L       = drift_mid_L - (drift_old_L + drift_recent_L)/2   (middle epoch deviates from the straight line between endpoint epochs)

eps=1e-12; degenerate epoch (no differences or all zero) -> 0.0 for the affected measure; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

Higher measure => recent momentum diverges from the multi-epoch drift term structure within the window => recent overextension in the new direction => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures (drift_acceleration, mid_vs_ends_drift) higher positive => upward-extended recent momentum => SHORT; consistent with top-tercile-short/bottom-tercile-long. recent_drift_dominance and epoch_drift_spread are unsigned magnitude measures; higher => stronger recent divergence => fade.

Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261766, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences, the three-epoch split, and all four measures from the permuted price path.

Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261766.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C143 is NOT):

  NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: downside vs upside absolute mean return difference over the whole window — not a three-epoch drift term structure), NOT C141 (close-price TWO-EPOCH TREND-SHIFT: older-half vs recent-half mean drift/activity only — C143 uses THREE epochs plus drift acceleration (second difference), epoch drift spread, recent drift dominance, and mid-vs-ends drift), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift over the whole window), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share, not signed multi-epoch drift structure), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the linear level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak, WF 720/168/168, campaign290 10x26208, frozen legacy), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C143 statistic = the three-epoch drift term structure (acceleration, spread, recent dominance, mid-vs-ends deviation) — a signed multi-epoch momentum-divergence object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, two-epoch-trend-shift, and return sign-magnitude-asymmetry family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C143 not genuinely distinct, STOP and re-pre-specify before running any config.



## C143 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T12:21:14Z ts 20261228T122114Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (0bps -0.4126251861800293 negative, 5bps+ more negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant drift_acceleration_L_dev L1920 H4 fee4bps slip0 maker_blend sharpe 0.017317647296535937 pnl 0.39910087809019146 5/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 306,536,736 bytes max shard 31,476,370; preflight ready:true; selftest 101/101 PASSED; py_compile OK; metrics SHA 53c1b0a39ce13028560049d879a3ccd84db15015a8faefbeeae0e111fcb6a98b; artifact SHA 3308f2a501b3dfe748704504338c147b5494dc3de5979fba742c3b69694648c2; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c143_* block). C143 FROZEN — do NOT re-run C143.)



## C144 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T12:45:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_extreme_timing_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign144_price_only_close_only_cross_sectional_close_price_window_extreme_timing_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]):

  Four close-only close-price WINDOW EXTREME-TIMING / EXTREMA-LOCATION measures (no range normalization, no levels-as-levels beyond log price, no autocorrelation, no |d|^k path-concentration shares — these measure WHEN within the window the maximum and minimum occurred):

    max_position_L      = (argmax_{j in [t-L+1,t]} p_i[j] - (t-L+1)) / (L-1), in [0,1] (0 = oldest bar, 1 = newest bar t)

    min_position_L      = (argmin_{j in [t-L+1,t]} p_i[j] - (t-L+1)) / (L-1), in [0,1]

    max_min_position_spread_L = |max_position_L - min_position_L|, in [0,1]

    last_extreme_position_L   = max(max_position_L, min_position_L), in [0,1] (position of the most recently occurring window extreme)

  NaN for t<L-1 (need full window); finite for t>=L-1; degenerate zero-range/constant window -> 0.5 for all four (no interior/gap NaN).

  Four measures: max_position_L, min_position_L, max_min_position_spread_L, last_extreme_position_L.

  Higher measure => a window extreme (high or low) occurred more recently => price extended => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For downward-biased min_position_L (high = recent low = extended down), the ac_z flip regime supplies the symmetric long bias; fade-vs-flip direction is set uniformly by ac_z.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261767, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute argmax/argmin and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261767.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C144 is NOT):

  NOT C143 (three-epoch drift term structure: drift acceleration, epoch drift spread, recent drift dominance, mid-vs-ends drift), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: downside vs upside absolute mean return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: current price percentile position / record-high count / time-above-mean / range position — C144 measures WHEN the window max/min occurred, not where the current price sits), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C144 statistic = the normalized within-window timing/location of the maximum, minimum, their spread, and the most recent extreme — a distinct extrema-timing object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, two-epoch-trend-shift, three-epoch-momentum-divergence, and return sign-magnitude-asymmetry family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C144 not genuinely distinct, STOP and re-pre-specify before running any config.



## C144 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T12:52:02Z ts 20261228T125202Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (0bps -0.0009706778159272178 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant min_position_L_dev L1920 H4 fee4bps slip0 maker_blend sharpe -0.1947525121808293 pnl -3.7865505904977694 5/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 50,998,874 bytes max shard 5,878,590; preflight ready:true blocked_reasons=[]; selftest 114/114 PASSED; py_compile OK; metrics SHA 1604d838d8e7fa030bee23af2d266639a93738c22b1fcf3ada3fc8c161c23803; artifact SHA 198314ea16d0a7fed7949f0bf89106e2516bf158702667c92ba55d424f67e042; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c144_* block). C144 FROZEN — do NOT re-run C144. Next mandatory: C145 NEW campaign (pre-spec fixed 2026-12-28T13:20:00Z above — signed third-moment path concentration; placebo seed 20261768) — build + full literal 2592-config costed OOS sweep mandatory, no substitutes. Legacy block legacy_c144_pre_specified/legacy_c144_status (close-to-open signed range, campaign290 OHLCV WF 720/168/168) is a DIFFERENT frozen legacy campaign and is NOT this close-only C144.)



## C145 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T13:20:00Z)

Family: price_only_close_only_cross_sectional_close_price_signed_third_moment_path_concentration_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign145_price_only_close_only_cross_sectional_close_price_signed_third_moment_path_concentration_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]):

  Four close-only close-price SIGNED THIRD-MOMENT PATH-CONCENTRATION measures, all scale-free signed shares of total |d|^3 first-difference variation in the window; the numerator uses the SIGNED quantity d*|d|^2 (so it carries direction) while the denominator is the unsigned |d|^3 total; no range normalization, no levels, no autocorrelation, no |d|^1/|d|^2/|d|^4 unsigned path-concentration share:

    signed3_recency_quarter_L = sum_{j=t-L/4+1..t} d_i[j]*|d_i[j]|^2 / (sum_{j=t-L+2..t} |d_i[j]|^3 + eps)

    signed3_recency_third_L   = sum_{j=t-L/3+1..t} d_i[j]*|d_i[j]|^2 / (sum_{j=t-L+2..t} |d_i[j]|^3 + eps)

    signed3_recency_half_L    = sum_{j=t-L/2+1..t} d_i[j]*|d_i[j]|^2 / (sum_{j=t-L+2..t} |d_i[j]|^3 + eps)

    signed3_max_quarter_L     = max_{q=1..4} sum_{j in quarter q} d_i[j]*|d_i[j]|^2 / (sum_{j=t-L+2..t} |d_i[j]|^3 + eps)

  where L is divisible by 12 (all lookbacks {60,120,240,480,960,1920} are), quarter/third/half sub-windows are the most recent contiguous blocks of the window, eps=1e-12, and a zero-total-|d|^3 window yields 0.0 for all four (no interior/gap NaN; NaN for t<L-1 as the window needs L prices). Each signed3 measure lies in [-1,1] because |sum d*|d|^2| <= sum |d|^3.

  Higher measure => recent signed third-moment price variation is positive and concentrated in a short recent sub-window relative to the asset's own trailing path => recent positive overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). Lower/negative measure => recent negative third-moment variation => the uniform top-short/bottom-long rule supplies the LONG bias in that regime.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261768, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261768.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C145 is NOT):

  NOT C134 (|d| first-moment path-recency concentration — unsigned first moment), NOT C135 (|d|^3 UNSIGNED third-moment path-concentration — C145 uses the SIGNED quantity d*|d|^2, not |d|^3), NOT C136 (|d|^2 second-moment path-concentration), NOT C137 (|d|^4 fourth-moment path-concentration), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute mean return difference — C145 is a signed third-moment path-concentration share, not a mean difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C143 (THREE-EPOCH drift term structure: acceleration/spread/recent dominance/mid-vs-ends), NOT C144 (window EXTREME-TIMING / extrema location: when the max/min occurred — C145 measures signed third-moment path concentration, not extrema timing), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C145 statistic = SIGNED third-moment path-concentration share (d*|d|^2 numerator over unsigned |d|^3 denominator) in the most recent sub-window or the single most active quarter — a direction-carrying third-moment path object distinct from the unsigned |d|^k path-concentration families C134-C137, the whole-window sign-magnitude asymmetry C142, the epoch/multi-epoch drift families C141/C143, the extrema-timing C144, and every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-efficiency, and directional-choppiness family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C145 not genuinely distinct, STOP and re-pre-specify before running any config.



Note: the `legacy_c145_pre_specified` / `legacy_c145_status` block in research_state/state.yaml (Cross-Sectional Intraday Open Gap, campaign290 OHLCV WF 720/168/168) is a DIFFERENT frozen legacy campaign and is NOT this close-only C145. Do NOT reuse `scripts/run_c145_open_gap_shock_mr_costed_oos.py` or the legacy open-gap panel. C145 uses the campaign70 10x315648 perp_close/log_price panel only and must be genuinely distinct from all legacy lineages, including legacy_c145 open gap.



## C146 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T14:35:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_extent_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT — see C146 STATUS): data/cache/campaign146_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_extent_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]):

  Four close-only close-price WINDOW DRAWDOWN / DRAWUP EXTENT measures (scale-free shares of the trailing window range; no range normalization beyond the window range itself, no levels-as-levels beyond log price, no autocorrelation, no |d|^k path-concentration shares — these measure the INTERNAL peak-to-trough and trough-to-peak excursion extent within the window):

    running_max[j] = max(p[t-L+1..j]); running_min[j] = min(p[t-L+1..j]) for j in [t-L+1,t]

    drawdown[j]   = running_max[j] - p_i[j]   (peak-to-current decline)

    drawup[j]     = p_i[j] - running_min[j]   (trough-to-current rally)

    range_L = max(p over window) - min(p over window)

    close_window_max_drawdown_L   = max_{j in window} drawdown[j] / (range_L + eps)

    close_window_max_drawup_L     = max_{j in window} drawup[j] / (range_L + eps)

    close_window_avg_drawdown_L   = mean_{j in window} drawdown[j] / (range_L + eps)

    close_window_avg_drawup_L     = mean_{j in window} drawup[j] / (range_L + eps)

  eps=1e-12; degenerate zero-range/constant window -> 0.0 for all four (no interior/gap NaN); NaN for t<L-1; finite for t>=L-1.

  Four measures: close_window_max_drawdown_L, close_window_max_drawup_L, close_window_avg_drawdown_L, close_window_avg_drawup_L.

  Higher measure => larger internal drawdown/drawup excursion within the trailing window => recent overextension in one direction => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261769, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute running max/min, drawdown/drawup and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261769.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C146 is NOT):

  NOT C145 (signed third-moment path concentration d*|d|^2 share — C146 measures drawdown/drawup EXTENT, not signed third-moment concentration), NOT C144 (window EXTREME-TIMING: when the max/min occurred — C146 measures how far price fell/rallied internally, not when extremes occurred), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute mean return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak — C120 measures drawdown from running peak to CURRENT close; C146 measures the MAX/AVG internal drawdown/drawup anywhere within the window, not tied to the current bar), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C146 statistic = the max/avg internal drawdown and drawup extent within the trailing close-price window, normalized by window range — a distinct internal-excursion-extent object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown-to-current, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, and extrema-timing family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C146 not genuinely distinct, STOP and re-pre-specify before running any config.



## C146 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T15:55:18Z ts 20261228T155518Z; background pid 22370, workers 8)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c146_price_only_close_only_cross_sectional_close_price_window_drawup_drawdown_extent_mean_reversion_features.py, scripts/c146_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_extent_mean_reversion_core.py, scripts/preflight_c146.py, scripts/selftest_c146.py, scripts/run_c146_price_only_close_only_cross_sectional_close_price_window_drawup_drawdown_extent_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign146_price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_extent_mean_reversion_5m/ (10 shards x 315648, float32; total 188,146,236 bytes, max shard 19,597,439; real_data_only=true fabricated_data=false; meta SHA 9411fafda89b05a7a35f857942fdb2d85755f3500ef99ea9b625e1f4bd797ef3; provenance SHA 7e1b60e168d1a6678c2febdb1d04a9b922621581a9397a0ee1d80e4b8a7552a1; manifest SHA 8a2c3bce9446f96478a689a8a77eb655474a9ce9d204b7086433e27593df54a5).

  preflight_c146.py ready:true blocked_reasons=[]; selftest_c146.py 110/110 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config; no OOS inspected before full sweep). edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.048669237033300804, fee5 -5.186800596033768, fee10 -10.324931955034234, fee20 -20.60119467303517, fee40 -41.15372010903704), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_max_drawdown_dev L960 H4 fee4bps slip0 maker_blend sharpe -0.01622850902737248 pnl_total -0.24688196402575446 n_windows_beating_bh 5/8; metrics SHA 93b5f5ce029846211b7587ccb0073dac11a8bb1b5f7dfb3cdc368ebf75ac7a89; artifact SHA 2a097090d22c6bc8d520caf9db1fcd3251ea4f44193fd12d52461637fecea93; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c146_* block). C146 is FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C146. Next mandatory: C147 NEW campaign (pre-specified; panel BUILT, preflight ready:true, selftest 111/111 PASSED; FULL literal 2592-config costed OOS sweep RUNNING in background pid 28570 (bgp_2bd6adba5001xqQl92qZcvbifG) workers 8).



## C147 STATUS (BUILT / SWEEP RUNNING — panel built 2026-12-28T16:01Z; preflight ready:true blocked_reasons=[]; selftest 111/111 PASSED; FULL literal 2592-config costed OOS sweep RUNNING in background pid 28570 (bgp_2bd6adba5001xqQl92qZcvbifG), workers 8, NO smoke/--max-bars/--no-write/single-config; no OOS inspected before full sweep)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_features.py, scripts/c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_core.py, scripts/preflight_c147.py, scripts/selftest_c147.py, scripts/run_c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_5m/ (10 shards x 315648, float32; total 187,787,423 bytes, max shard 19,639,374; real_data_only=true fabricated_data=false; meta SHA 2acba38670daa1b26d4b8eb89cfa698e9dc3e54d3472b74d4b42ebc1c53c9324; provenance SHA 17c61b2dfb91b873e0ae9f320c3fe12954350162d2c8cdd839d87e582230c190; manifest SHA d16adfed8f23453f9ce7e3519c45baec0d2bc7f1576dba2561bb6489b35cb0ad).

  preflight_c147.py ready:true blocked_reasons=[]; selftest_c147.py 111/111 PASSED; FULL literal 2592-config costed OOS sweep RUNNING (background pid 28570 (bgp_2bd6adba5001xqQl92qZcvbifG), workers 8). When sweep finishes: record c147_status + SHAs in research_state/state.yaml (c147_* block), fix header latest_campaign_done:C147 next_campaign:C148 active_campaign:C148, refresh AGENTS.md. C147 is NOT frozen until the full sweep completes and the fail-closed rule is applied.



## C147 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T15:31:23Z)

Family: price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT — see C147 STATUS): data/cache/campaign147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]; let m_L[t] = mean(p_i[t-L+1..t]) and s_L[t] = std(p_i[t-L+1..t])):

  Four close-only close-price WINDOW OSCILLATION / MEAN-CROSSING / CENTRAL-TENDENCY DEVIATION measures (no range normalization beyond internal std, no levels-as-levels beyond log price, no autocorrelation, no |d|^k path-concentration shares — these measure HOW OFTEN price oscillates around its window mean and how far current price sits from that mean in standardized units):

    close_mean_cross_rate_L        = count_{j in [t-L+1,t-1]}[sign(p_i[j]-m_L[t]) != sign(p_i[j+1]-m_L[t])] / max(L-2,1), in [0,1] (fraction of adjacent bars straddling the window mean)

    close_bars_since_mean_cross_L  = (t - max{j in [t-L+1,t] : sign(p_i[j]-m_L[t]) != sign(p_i[j+1]-m_L[t])}) / L, in [0,1] if a cross exists else 1.0 (bars since last mean-cross as share of window; 1.0 = never crossed)

    close_z_from_window_mean_L     = (p_i[t] - m_L[t]) / (s_L[t] + eps) — standardized signed deviation of current price from window mean, unbounded

    close_oscillation_intensity_L  = sum_{j in [t-L+2,t]} |d_i[j]| * 1[sign(p_i[j-1]-m_L[t]) != sign(p_i[j]-m_L[t])] / (sum_{j=t-L+2..t}|d_i[j]| + eps) — share of total first-difference variation occurring at bars where price crosses the window mean, in [0,1]

  eps=1e-12; degenerate zero-variance window (s_L[t]==0) -> cross_rate=0, bars_since=1.0, z_from_mean=0, oscillation_intensity=0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_mean_cross_rate_L, close_bars_since_mean_cross_L, close_z_from_window_mean_L, close_oscillation_intensity_L.

  Higher measure => price oscillates around / deviates from its window mean in an extended way => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For close_z_from_window_mean_L (signed) higher positive => above mean => SHORT; higher negative => below mean => LONG; consistent with top-tercile-short/bottom-tercile-long. close_bars_since_mean_cross_L higher => longer since last cross => more extended => fade.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261770, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute window mean/std, crosses, and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261770.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C147 is NOT):

  NOT C146 (window drawdown/drawup EXTENT: max/avg peak-to-trough and trough-to-peak excursion within window — C147 measures mean-crossing OSCILLATION frequency/recency and standardized deviation from window mean, not drawdown/drawup extent), NOT C145 (signed third-moment path concentration d*|d|^2 share), NOT C144 (window EXTREME-TIMING: when the max/min occurred — C147 measures how often price crosses its window mean and standardized deviation, not when extremes occurred), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute mean return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift — aggregate direction, not mean-crossing oscillation), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position — C131's close_time_above_mean_L is fraction above mean, not crossing frequency/recency; C131's close_pct_pos_L is percentile rank, not standardized z-deviation), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C147 statistic = window oscillation/crossing structure (mean-cross rate, bars since last cross, z-from-window-mean, crossing-weighted intensity) — a distinct oscillation/central-tendency-deviation object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, and drawdown/drawup-extent family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C147 not genuinely distinct, STOP and re-pre-specify before running any config.



## INITIAL TASK (CURRENT — refreshed 2026-12-28T16:19:28Z; this block supersedes the 16:13:27Z block above; C1-C146 COMPLETE FROZEN, all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C146 price_only_close_only_cross_sectional_close_price_window_drawdown_drawup_extent_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-28T15:55:18Z ts 20261228T155518Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.0487, fee5 -5.1868, fee10 -10.3249, fee20 -20.6012, fee40 -41.1537), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_max_drawdown_dev L960 H4 fee4bps slip0 maker_blend sharpe -0.01622850902737248 pnl -0.24688196402575446 5/8 windows; metrics SHA 93b5f5ce029846211b7587ccb0073dac11a8bb1b5f7dfb3cdc368ebf75ac7a89; artifact SHA 2a097090d22c6bc8d520caf9db1fcd3251ea4f44193fd12d52461637fecea93; c146_* block recorded in research_state/state.yaml. C146 FROZEN do NOT re-run. C147 price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion — PRE-SPECIFICATION FIXED above (placebo seed 20261770; 4 measures: close_mean_cross_rate, close_bars_since_mean_cross, close_z_from_window_mean, close_oscillation_intensity; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; slices {0,5,10,20,40}bps; grid exactly 2592). C147 PANEL BUILT (10 shards x 315648, total 187,787,423 bytes, max shard 19,639,374, real_data_only=true fabricated_data=false; meta SHA 2acba38670daa1b26d4b8eb89cfa698e9dc3e54d3472b74d4b42ebc1c53c9324; provenance SHA 17c61b2dfb91b873e0ae9f320c3fe12954350162d2c8cdd839d87e582230c190; manifest SHA d16adfed8f23453f9ce7e3519c45baec0d2bc7f1576dba2561bb6489b35cb0ad); preflight_c147.py ready:true blocked_reasons=[]; selftest_c147.py 111/111 PASSED. DO NOT rebuild C147 panel or re-run preflight/selftest. DO NOT re-run C146. DO NOT use the legacy incompatible runner scripts/run_c147_volatility_of_volatility_shock_mr_costed_oos.py or panel _ckpt_c147_volatility_of_volatility_shock_mr_10x26208 (OHLCV, different spec).

BOTTLENECK REMOVED — C147 FULL literal 2592-config costed OOS sweep STARTED (bgp_2bd74955d001WMJY5AOTyD9rEQ, pid 32403, no flags: python scripts/run_c147_price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion_xsec_oos.py). IMMEDIATE NEXT ACTION: monitor bgp status/logs until the sweep completes (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). When complete: apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both), record c147_status + all SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c147_* block), fix header latest_campaign_done:C147 next_campaign:C148 active_campaign:C148, refresh AGENTS.md, and commit ONLY if explicitly requested. If the C147 sweep fails or cannot complete, record c147_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.

Once C147 is recorded: pre-specify C148 (NEW price-only close-only cross-sectional family, fixed before any build/OOS result), build its panel + 5-file toolset, py_compile OK, preflight ready:true, selftest PASS, then run the full literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed per C148 pre-spec; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply the same fail-closed rule. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean, branch up to date with origin/main). NO ACTIVE BOTTLENECKS.



## INITIAL TASK (CURRENT — refreshed 2026-12-28T17:06:00Z; this block supersedes the 16:19:28Z block above). C1-C146 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C147 price_only_close_only_cross_sectional_close_price_window_oscillation_crossing_mean_reversion — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T17:05:01Z ts 20261228T170501Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (fee0 +0.06808931059035421 but fee5 -13.884814589181854 / fee10 -27.83771848895406 / fee20 -55.74352628849848 / fee40 -111.5551418875873 -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_z_from_window_mean_dev L1920 H4 fee4bps slip0 maker_blend sharpe -0.056788307154021264 pnl_total -1.7169016525818614 2/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false. metrics SHA fdc78d27acd1719933aa201d8d8395c73fb5e718b6ddc70eaa07d2a4b8496dbe; artifact SHA 8bcd7dd1fa05250617335f740a4723f605e56784f451078e21759408e7e74810; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c147_* block). C147 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C147. The prior 16:13 orphan outputs are superseded by the clean 17:05:01 full sweep (identical dominant config and metrics SHA fdc78d27...).



## C148 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T17:06:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT): data/cache/campaign148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_5m/ (10 shards x 315648 bars, float32; total 266,244,231 bytes, max shard 27,466,061; real_data_only=true fabricated_data=false; meta SHA 5a7aa69e8b81e492ee8ffdf4504f7ebfde6a992ee5a3ba1607e9773d511cbdbb; provenance SHA ab4871c312c02340e57bb95af270141b8388fd3f30d37d7aa69e1cb95063c2d4; manifest SHA b85067707f9ad5a9917e97f44e4c636afb9f6909782e039fe536aedc18d7584c).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); r_i[j]=p_i[j]-p_i[j-1] with r_i[0]=0; causal trailing window of RETURNS r_i[t-L+1..t], so L returns and t>=L; all statistics are of the window return distribution, not of price levels):

  Four close-only close-price WINDOW RETURN-DISTRIBUTION TAIL / SEMIVARIANCE measures (scale-free distribution statistics of the trailing L returns; no price-level normalization, no range normalization, no autocorrelation, no |d|^k path-concentration shares, no median/MAD):

    close_return_skew_L                = adjusted Fisher-Pearson skewness of the window returns r_i[t-L+1..t] (third standardized moment; 0.0 if window std==0 or n<3)

    close_return_excess_kurt_L         = excess kurtosis (Fisher, normal=0) of the window returns (fourth standardized moment; 0.0 if window std==0 or n<4)

    close_return_downside_semivare_L   = sum_{j: r_i[j]<0} r_i[j]^2 / (sum_{j} r_i[j]^2 + eps) — share of squared return variation from negative returns, in [0,1]

    close_return_tail_ratio_L          = (q95(window r) - q05(window r)) / (q90(window r) - q10(window r) + eps) — interquantile tail ratio, >=1 typically; 1.0 if degenerate

  eps=1e-12; degenerate constant/zero window -> 0.0 for skew/kurt/downside_semivare and 1.0 for tail_ratio; NaN for t<L (need L returns); finite for t>=L; no interior/gap NaN.

  Four measures: close_return_skew_L, close_return_excess_kurt_L, close_return_downside_semivare_L, close_return_tail_ratio_L.

  Higher measure => return distribution more negatively skewed / heavier-tailed / downside-dominated => recent downside overextension/tail risk => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed skew higher positive = upward skew => the uniform top-short/bottom-long rule plus the ac_z flip regime supplies the symmetric bias; the pre-stated rule is uniform fade/flip by ac_z, not sign-dependent per measure.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261771, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/return-distribution structure; recompute all first differences, the window return distribution, and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261771.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C148 is NOT):

  NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share — C148 uses standardized distribution moments/semivariance shares, not a signed path-concentration share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference — C148 uses second-moment semivariance shares and distribution moments, not mean differences), NOT C141 (TWO-EPOCH TREND-SHIFT), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the LEVEL — C148 is the same moment family applied to RETURNS, not levels), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity — C148's tail_ratio is a return interquantile ratio, not a price quantile ratio), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (esp. C98 median/MAD of RETURNS, C110 variance-ratio, C109 realized-vol dispersion, C118 OHLC range-volatility, C112 trailing-mean deviation), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C148 statistic = trailing return-distribution shape/tail (skewness, excess kurtosis, downside semivariance share, interquantile tail ratio) — a return-distribution tail object distinct from every level-moment, level point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, and drawdown/drawup-extent family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C148 not genuinely distinct, STOP and re-pre-specify before running any config.



## C148 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T17:26:26Z ts 20261228T172626Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_features.py, scripts/c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_core.py, scripts/preflight_c148.py, scripts/selftest_c148.py, scripts/run_c148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign148_price_only_close_only_cross_sectional_close_price_window_return_distribution_tail_mean_reversion_5m/ (10 shards x 315648, float32; total 266,244,231 bytes, max shard 27,466,061; real_data_only=true fabricated_data=false; meta SHA 5a7aa69e8b81e492ee8ffdf4504f7ebfde6a992ee5a3ba1607e9773d511cbdbb; provenance SHA ab4871c312c02340e57bb95af270141b8388fd3f30d37d7aa69e1cb95063c2d4; manifest SHA b85067707f9ad5a9917e97f44e4c636afb9f6909782e039fe536aedc18d7584c; shard SHAs in state.yaml c148_shard_sha256).

  preflight_c148.py ready:true blocked_reasons=[]; selftest_c148.py 113/113 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.2653277610246749, fee5 -7.971230500768735, fee10 -15.677133240512797, fee20 -31.088938720000918, fee40 -61.912549678977165 -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_return_excess_kurt_dev L480 H12 fee4bps slip0 maker_blend sharpe 0.12295660399403599 pnl_total 2.052330513568859 4/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA 982e0397dd7735fef27de8178a1b41184c18488909d1d8f83a154b451d2540a9; artifact SHA 06aa007b8d41c47a405afd3ac045f8a7baa0334342f41200b58b8ffefc425d51; 5 report SHAs, tool SHAs, panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c148_* block). C148 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C148.



## C149 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T18:02:00Z)

Family: price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign149_price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); r_i[j]=p_i[j]-p_i[j-1] with r_i[0]=0; causal trailing window of RETURNS r_i[t-L+1..t], so L returns and t>=L; all statistics are of the window return distribution, not of price levels):

  Four close-only close-price SIGNED SEMMOMENT / POSITIVE-NEGATIVE CONDITIONAL-MOMENT measures (scale-free conditional moments of the positive and negative return parts within the window; no price-level normalization, no range normalization, no autocorrelation, no |d|^k path-concentration shares, no full-window standardized moments):

    upside_1st_L       = mean(max(r,0)) over window returns           (first-order upside magnitude)

    upside_2nd_L       = mean(max(r,0)^2) over window returns         (second-order upside magnitude, outlier-weighted)

    downside_1st_L     = -mean(max(-r,0)) over window returns         (negated first-order downside magnitude)

    downside_2nd_L     = -mean(max(-r,0)^2) over window returns       (negated second-order downside magnitude)

  The two downside measures are stored negated so every measure increases with upside extension (higher => SHORT top tercile / LONG bottom tercile; downside extension => lower value => bottom tercile => LONG). eps not required for these raw measures; degenerate/all-zero window -> 0.0 for all four; NaN for t<L; finite for t>=L; no interior/gap NaN.

  Four measures: upside_1st_L, upside_2nd_L, downside_1st_L, downside_2nd_L.

  Higher measure => recent returns skewed toward larger upside moves => upward overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261772, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/return-distribution structure; recompute all first differences and all four semimoment measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261772.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C149 is NOT):

  NOT C148 (window return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio of ALL window returns — C149 splits returns into positive and negative parts and uses their conditional FIRST and SECOND semimoments separately), NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference — C149 uses the four signed semimoments (pos/neg x order-1/order-2) rather than a single first-order mean difference), NOT C141 (TWO-EPOCH TREND-SHIFT), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the LEVEL), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (return SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C149 statistic = signed semimoment asymmetry (positive vs negative conditional first and second moments of window returns) — a sign-conditioned moment object distinct from every full-window standardized-moment, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, and return-distribution-tail family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C149 not genuinely distinct, STOP and re-pre-specify before running any config.



## C149 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-28T18:31:05Z ts 20261228T183105Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c149_price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion_features.py, scripts/c149_price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion_core.py, scripts/preflight_c149.py, scripts/selftest_c149.py, scripts/run_c149_price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign149_price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion_5m/ (10 shards x 315648, float32; total 237,176,135 bytes, max shard 24,785,611; real_data_only=true fabricated_data=false; meta SHA a2f7f715373d2e2a395f225478b4ad5f65e91b6a84f0e211c87618e9a01ead27; provenance SHA 6980ac72282ecb62644eed41e842fbbae1853744d79cc3f493c1179c3cb27237; manifest SHA e2047a268816e3f30833e8c7591815e245d26cce8242885ef8c7554eee5d23c1; shard SHAs in state.yaml c149_shard_sha256).

  preflight_c149.py ready:true blocked_reasons=[]; selftest_c149.py 114/114 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). edge_proven=false, binding=cost_slices (0bps +0.2862866103543632 but 5bps+ negative -> all_cost_slices_positive=false), 0/0/0 Holm+BH/both, multiple_testing binding; dominant downside_2nd_dev L1920 H1 fee4bps slip0 maker_blend sharpe 0.6168799268132701 pnl_total 61.946101993963374 8/8 windows; any_exposure=true; beats_bh_rule=true; stability/mde/attribution false.

  metrics SHA 25e4fbccfde8e6a84cde876ab9a7cbf11121a31b0bde26787926dd20c8ae2d76; artifact SHA 22c3fc7dda4c23c1e72ca8b4c2b06b73a7b070feec6758ac4b7b1f1a35747632; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c149_* block). C149 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C149. Next mandatory: C150 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no smoke/--max-bars/--no-write/single-config substitutes).



## C150 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T18:40:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_trend_strength_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign150_price_only_close_only_cross_sectional_close_price_window_trend_strength_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]; let x_j = j-(t-L+1) for j in [t-L+1,t], time index 0..L-1; OLS regress p_i[j] on x_j within window):

  Four close-only close-price WINDOW TREND-STRENGTH measures (no |d|^k path-concentration shares, no epoch splits, no range normalization, no levels-as-levels beyond log price, no autocorrelation of residuals — these measure the strength and quality of a single linear trend fit over the whole window):

    window_trend_slope_L      = cov(x, p) / var(x)           (per-bar trend slope of log-price on time)

    window_trend_tstat_L      = slope / se(slope)            (t-statistic of the slope; 0.0 if var(x)==0 or residual std==0)

    window_trend_r2_L         = R-squared of regression      (in [0,1]; 0.0 if degenerate)

    window_trend_resid_std_L  = std of residuals             (detrended price volatility; 0.0 if degenerate)

  eps=1e-12; degenerate constant window -> 0.0 for all four; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: window_trend_slope_L, window_trend_tstat_L, window_trend_r2_L, window_trend_resid_std_L.

  Higher measure => stronger linear trend within the trailing window => recent overextension in trend direction => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures (slope, tstat) higher positive => upward-extended trend => SHORT; higher negative => downward-extended => LONG; consistent with top-tercile-short/bottom-tercile-long. r2 and resid_std are unsigned; higher => more trend-like / more residual noise => fade.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261773, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute the OLS trend fit and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261773.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C150 is NOT):

  NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), NOT C148 (window return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio), NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity — C150 fits a single line over the whole window, not epoch comparisons), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C126 (linear-trend detrended LEVEL residual autocorrelation — C126 autocorrelates the detrended residuals; C150 uses the slope/tstat/r2/resid_std fit statistics themselves), NOT C121 (close-log-price DRIFT T-STATISTIC — C121 is the t-stat of mean return; C150 is the t-stat of the price-on-time slope), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C150 statistic = OLS trend strength (slope, t-stat, R-squared, residual std) of log-price on time within the trailing window — a single-line trend-fit object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, return-distribution-tail, and signed-semimoment family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C150 not genuinely distinct, STOP and re-pre-specify before running any config.



## INITIAL TASK (CURRENT — refreshed 2026-12-28T19:05:00Z; this block supersedes the 18:40:00Z block above). C1-C149 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C149 price_only_close_only_cross_sectional_close_price_signed_semimoment_asymmetry_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-28T18:31:05Z ts 20261228T183105Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding; dominant downside_2nd_dev L1920 H1 fee4bps slip0 maker_blend sharpe 0.6168799268132701 pnl_total 61.946101993963374 8/8 windows; metrics SHA 25e4fbccfde8e6a84cde876ab9a7cbf11121a31b0bde26787926dd20c8ae2d76; artifact SHA 22c3fc7dda4c23c1e72ca8b4c2b06b73a7b070feec6758ac4b7b1f1a35747632; c149_* block recorded. C149 FROZEN do NOT re-run C149. C150 price_only_close_only_cross_sectional_close_price_window_trend_strength_mean_reversion — PRE-SPECIFIED (fixed 2026-12-28T18:40:00Z; placebo seed 20261773; 4 measures: window_trend_slope, window_trend_tstat, window_trend_r2, window_trend_resid_std; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; slices {0,5,10,20,40}bps; grid exactly 2592). C150 PANEL BUILT+VALIDATED: 10 shards x 315648 bars, total 313,838,351 bytes, max shard 32,207,799, real_data_only=true fabricated_data=false; meta SHA 1a9a72f3..., provenance SHA ccbd3f39..., manifest SHA 283f831a...; py_compile OK; preflight_c150.py ready:true blocked_reasons=[]; selftest_c150.py 112/112 PASSED. Heavy mandatory next: run FULL literal 2592-config costed OOS sweep via scripts/run_c150_price_only_close_only_cross_sectional_close_price_window_trend_strength_mean_reversion_xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; placebo seed 20261773; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply the fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both); record c150_* status + SHAs in research_state/state.yaml (c150_* block); fix header latest_campaign_done:C150 next_campaign:C151 active_campaign:C151; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). NO ACTIVE BOTTLENECKS.


## C151 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-28T23:37:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_acceleration_curvature_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD): data/cache/campaign151_price_only_close_only_cross_sectional_close_price_window_acceleration_curvature_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t] and the window's second differences / price accelerations are a_i[j]=d_i[j]-d_i[j-1]=p_i[j]-2*p_i[j-1]+p_i[j-2] for j in [t-L+3,t], i.e. L-2 accelerations; all statistics are of the trailing window acceleration/curvature, not of price levels or first differences):

  Four close-only close-price WINDOW ACCELERATION / CURVATURE measures (no |d|^k path-concentration shares, no epoch splits, no range normalization, no levels-as-levels beyond log price, no first-difference autocorrelation — these measure curvature and jerk of price within the window; a perfectly linear trend has zero acceleration):

    window_accel_mean_abs_L      = mean_{j in [t-L+3,t]} |a_i[j]|            (mean absolute acceleration / curvature magnitude)

    window_accel_mean_signed_L   = mean_{j in [t-L+3,t]} a_i[j]              (signed acceleration / convexity; positive = bending upward)

    window_accel_max_abs_L       = max_{j in [t-L+3,t]} |a_i[j]|             (peak curvature)

    window_accel_inflection_L    = count_{j in [t-L+4,t]}[sign(a_i[j]) != sign(a_i[j-1]) and a_i[j]!=0 and a_i[j-1]!=0] / max(count_{j in [t-L+3,t]}(a_i[j]!=0)-1, 1)  (inflection/jerk rate, fraction of adjacent acceleration sign changes)

  Degenerate window (fewer than 2 accelerations, or all accelerations zero) -> 0.0 for all four; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: window_accel_mean_abs_L, window_accel_mean_signed_L, window_accel_max_abs_L, window_accel_inflection_L.

  Higher measure => stronger curvature/acceleration/jerk within the trailing window => recent overextension in the curvature direction => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures (accel_mean_signed) higher positive => upward-bending/parabolic => SHORT; higher negative => downward-bending => LONG; consistent with top-tercile-short/bottom-tercile-long. Unsigned measures (mean_abs, max_abs, inflection) higher => more curvature/extreme => fade.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261774, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first and second differences and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261774.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C151 is NOT):

  NOT C150 (close-price WINDOW TREND-STRENGTH: single OLS line fit slope/tstat/r2/resid_std over the whole window — C151 measures second-difference acceleration/curvature/jerk; a perfectly linear trend has high C150 slope fit but zero C151 acceleration), NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), NOT C148 (window return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio), NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration — C140 autocorrelates first-difference magnitudes; C151 uses price second differences / acceleration), NOT C139 (aggregate DIRECTIONAL CHOPPINESS: max run length / directional bias / same-sign fraction / net drift — sign of first differences, not second differences), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k — unsigned first-difference magnitude shares, not price acceleration), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c137 (spot OHLCV intraday price-acceleration second-difference shock MR, WF 720/168/168 — different panel/frequency and legacy OHLCV; C151 is close-only perp log-price acceleration), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C151 statistic = trailing close-price window acceleration/curvature/jerk (mean abs acceleration, signed acceleration, peak curvature, inflection rate) — a second-difference curvature object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, first-difference autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, return-distribution-tail, signed-semimoment, and trend-strength family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C151 not genuinely distinct, STOP and re-pre-specify before running any config.


## INITIAL TASK (CURRENT — refreshed 2026-12-28T23:54:19Z; this block supersedes the 23:37:00Z block above). C1-C151 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C151 price_only_close_only_cross_sectional_close_price_window_acceleration_curvature_mean_reversion FULL literal 2592-config costed OOS sweep DONE (metrics.npz present, verdict=RETRACTED, oos_edge_proven=false, binding=cost_slices, all_cost_slices_positive=false, beats_bh_rule=false, dominant=window_accel_max_abs_dev, dominant_share=-0.7873663434444736, stability/mde/attribution false). C151 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED — do NOT re-run C151. Next mandatory heavy work: (1) record c151_* status+SHAs in research_state/state.yaml and fix header latest_campaign_done:C151 next_campaign:C152 active_campaign:C152; (2) generate the 5 reports + artifact if missing; (3) refresh AGENTS.md; (4) pre-specify C152 (NEW price-only close-only cross-sectional family, fixed before any build/OOS result), build panel + 5-file toolset, py_compile OK, preflight ready:true, selftest PASS, then run FULL literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed per C152 pre-spec; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply fail-closed rule. HEAVY WORK MANDATORY. Bottlenecks removed: git push persistence VERIFIED RESOLVED. NO ACTIVE BOTTLENECKS.

## INITIAL TASK (CURRENT — refreshed 2026-12-29T05:40:00Z; this block supersedes the 05:35:00Z block above). C1-C151 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C151 price_only_close_only_cross_sectional_close_price_window_acceleration_curvature_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T05:34:00Z ts 20261229T053400Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative; dominant window_accel_max_abs_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.06399348938125328 pnl -0.8969497139008106 3/8 windows), 0/0/0 Holm+BH/both, multiple_testing binding; metrics SHA 7d1ff94cc4d0b35e2b96c486e09f791c5e05fb286485ca17e806ef966e844abf; artifact SHA af0ab00539245192d5ad03626dd45803dfe1384bf1ea4564618d2bfd77aca3f5; 5 reports in reports/*c151*20261229T053400Z*. C151 FROZEN do NOT re-run C151. c151_* block recorded in research_state/state.yaml. Header: latest_campaign_done:C151 next_campaign:C152 active_campaign:C152.

BOTTLENECKS (verified removed — none active): git push persistence RESOLVED (local HEAD f251a7a630a1f1b7069d79df2294c5125b9d4a83 == remote main f251a7a630a1f1b7069d79df2294c5125b9d4a83; working tree clean; branch up to date with origin/main; `git push --dry-run origin main` auth OK fast-forward). Persistence may be claimed once remote SHA matches local HEAD (it does). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

NEXT MANDATORY HEAVY WORK — C152 COMPLETE/FROZEN (full literal 2592-config costed OOS sweep DONE 2026-12-29T06:41:14Z; c152_* block recorded in research_state/state.yaml). Next: C153 NEW campaign (pre-specify BEFORE any build/OOS result, fixed not tunable) — build panel data/cache/campaign153_price_only_close_only_cross_sectional_close_price_*/ + 5-file toolset scripts/build_c153_...py, scripts/c153_..._core.py, scripts/preflight_c153.py, scripts/selftest_c153.py, scripts/run_c153_...xsec_oos.py; py_compile OK; preflight_c153.py ready:true blocked_reasons=[]; selftest_c153.py PASS; then run FULL literal 2592-config costed OOS sweep via scripts/run_c153_...xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed per C153 pre-spec; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both). Record c153_* status + all SHAs in research_state/state.yaml (c153_* block); fix header latest_campaign_done:C153 next_campaign:C154 active_campaign:C154; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. NO ACTIVE BOTTLENECKS.

## C152 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T05:40:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT): data/cache/campaign152_price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); d_i[j]=p_i[j]-p_i[j-1] with d_i[0]=0; causal trailing window of prices [t-L+1,t], so the window's first differences are d_i[j] for j in [t-L+2,t]. Split the window into two equal epochs: OLD = prices [t-L+1, t-L/2] (differences d over [t-L+2, t-L/2]) and RECENT = prices [t-L/2+1, t] (differences d over [t-L/2+1, t]); each epoch holds (L/2)-1 differences (all lookbacks {60,120,240,480,960,1920} are even). Four scale-free close-only close-price WINDOW EPOCH DISTRIBUTION-SHIFT measures (no level-as-level beyond log price, no |d|^k path-concentration shares, no single-window distribution snapshot — these measure how the RETURN DISTRIBUTION SHAPE SHIFTS between the older and recent epochs within the window):

  epoch_std_shift_L        = std(d over recent epoch) - std(d over older epoch)            (volatility regime shift; signed)

  epoch_skew_shift_L       = skew(d over recent epoch) - skew(d over older epoch)           (skewness regime shift; signed)

  epoch_kurt_shift_L       = excess_kurt(d over recent epoch) - excess_kurt(d over older epoch)  (kurtosis regime shift; signed)

  epoch_downside_shift_L   = downside_share(d over recent epoch) - downside_share(d over older epoch)  (downside-concentration shift; signed)

  where downside_share = sum_{j: d[j]<0} d[j]^2 / (sum_j d[j]^2 + eps) in [0,1]; skew/excess-kurt use adjusted Fisher-Pearson / Fisher normal=0; eps=1e-12; degenerate epoch (fewer than 2 differences, std==0, or n<3/4 for skew/kurt) -> 0.0 for the affected measure; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: epoch_std_shift_L, epoch_skew_shift_L, epoch_kurt_shift_L, epoch_downside_shift_L.

  Higher measure => recent epoch distribution is more shifted (higher vol / more skew / heavier tails / more downside-concentrated) than the older epoch => recent overextension in the new regime => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For signed measures higher positive => recent regime extended upward/more volatile => SHORT; higher negative => LONG; consistent with top-tercile-short/bottom-tercile-long.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261775, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute all first differences, the two-epoch split, and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261775.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C152 is NOT):

  NOT C151 (close-price WINDOW ACCELERATION/CURVATURE/JERK: mean abs/signed/max abs acceleration, inflection rate — price SECOND differences; C152 uses first differences aggregated into epoch distribution-shape shift), NOT C150 (close-price WINDOW TREND-STRENGTH: single OLS slope/tstat/r2/resid_std over whole window — not epoch comparison), NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), NOT C148 (window return-distribution tail over whole window: skew/excess-kurt/downside-semivariance-share/tail-ratio — single-window snapshot, not older-vs-recent epoch shift), NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half mean signed drift difference/ratio, activity difference, recent drift share — C152 compares DISTRIBUTION SHAPE (std/skew/kurt/downside-share) shift between epochs, not signed drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE of the LEVEL), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown/drawdown-from-peak), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C152 statistic = the two-epoch distribution-shape shift (std/skew/kurt/downside-share difference between older and recent halves of the trailing window) — a temporal distribution-regime-shift object distinct from every level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, return-distribution-tail, signed-semimoment, trend-strength, and acceleration/curvature family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C152 not genuinely distinct, STOP and re-pre-specify before running any config.



## C152 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-29T06:41:14Z ts 20261229T064114Z: COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.4981410906321682, fee5 -9.577991780135367, fee10 -18.657842469638563, fee20 -36.81754384864496, fee40 -73.13694660665774), 0/0/0 Holm+BH/both, multiple_testing binding; dominant epoch_std_shift_L_dev L120 H12 fee4bps slip0 maker_blend sharpe -0.46262274174256035 pnl_total -14.5248264497796 4/8 windows; panel 10x315648 real_data_only=true fabricated_data=false, total 321048642 bytes max shard 32899908; preflight ready:true; selftest 116/116 PASSED; py_compile OK; metrics SHA 0f52413b244fba921abf8ab7ff3fff22d793a7cf646d35b13bfbcdb03ede7ee4; artifact SHA f8b5cb6dd03545d6f9bd3abb8243919dcb2cd268dbcdef508ff9451a282775f1; SHAs in research_state/state.yaml (c152_* block). C152 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C152.)

## LEGACY DISAMBIGUATION (do not reuse for C152)

scripts/run_c152_ofi_shock_mr_costed_oos.py is a DIFFERENT legacy lineage — "Cross-Sectional Intraday Order-Flow Imbalance (Signed Volume Imbalance) Shock Mean Reversion" on OHLCV (signed volume imbalance = sign(close-to-close log-return) x volume), NOT the new price-only close-only C152. Do NOT reuse scripts/run_c152_ofi_shock_mr_costed_oos.py or any OHLCV/volume panel for C152. C152 uses the campaign70_tailrisk_5m perp_close/log_price panel only (10 assets x 315648 bars, close-only, no OHLC, no volume, no beta/residual/session) and must be genuinely distinct from all legacy lineages including the legacy c152 OFI shock.


## C153 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T06:51:19Z)

Family: price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign153_price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion_5m/ (10 shards x 315648 bars, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); r_i[j]=p_i[j]-p_i[j-1] with r_i[0]=0; causal trailing window of RETURNS r_i[t-L+1..t], so L returns and t>=L; all statistics are distribution-inequality objects of the absolute-return magnitude |r| within the window — no price-level normalization, no range normalization, no autocorrelation, no |d|^k path-concentration sub-window shares, no signed-return moments, no median/MAD, no price levels as levels):

  Four close-only close-price WINDOW RETURN-MAGNITUDE INEQUALITY measures of |r| (all scale-free; the magnitude distribution's inequality/spread/skew, not its signed shape and not a path/sub-window concentration):

    abs_ret_gini_L           = Gini coefficient of {|r[t-L+1..t]|}: sum_{j,k}|x_j - x_k| / (2 * n * sum_j x_j) with x=|r|, 0.0 if sum_j x_j==0 or n<2; in [0,1]

    abs_ret_q90_over_med_L   = q90(|r|) / (median(|r|) + eps)          (tail-to-median magnitude ratio, >=1 typically)

    abs_ret_q75_over_q25_L   = (q75(|r|) - q25(|r|)) / (median(|r|) + eps)   (IQR of magnitude normalized by median, >=0)

    abs_ret_skew_L           = adjusted Fisher-Pearson skewness of |r| within the window (0.0 if window std==0 or n<3)

  eps=1e-12; degenerate constant/zero window -> 0.0 for all four; NaN for t<L; finite for t>=L; no interior/gap NaN.

  Four measures: abs_ret_gini_L, abs_ret_q90_over_med_L, abs_ret_q75_over_q25_L, abs_ret_skew_L.

  Higher measure => the absolute-return magnitude distribution is more unequal / concentrated / heavy-tailed => recent overextension/intensification => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261776, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/return-distribution structure; recompute all first differences and all four |r| inequality measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261776.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C153 is NOT):

  NOT C152 (close-price WINDOW EPOCH DISTRIBUTION-SHIFT of signed first differences: std/skew/excess-kurt/downside-share shift between older and recent halves — C153 uses whole-window absolute-return MAGNITUDE INEQUALITY (Gini, q90/median, q75/q25, skew of |r|), not signed-difference epoch shifts), NOT C151 (close-price WINDOW ACCELERATION/CURVATURE/JERK: price second differences), NOT C150 (close-price WINDOW TREND-STRENGTH: single OLS slope/tstat/r2/resid_std), NOT C149 (signed semimoment asymmetry: pos/neg conditional first/second moments of window returns), NOT C148 (window return-distribution tail: skew/excess-kurt/downside-semivariance-share/tail-ratio of SIGNED returns — C153 applies skew/inequality to |r| magnitudes, not signed returns), NOT C147 (window mean-crossing/oscillation structure), NOT C146 (window drawdown/drawup EXTENT), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C144 (window EXTREME-TIMING), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference — C153 is a magnitude-distribution inequality statistic, not a signed mean difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING: autocorrelation of |d| and |d|^2 plus largest-~10% move concentration — C153 uses Gini/quantile ratios/skew of |r| with NO autocorrelation and NO top-k share), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows — magnitude share by sub-window, not whole-window magnitude inequality), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the LEVEL — C153 is the inequality of |r|, not the level), NOT C132 (single close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price WINDOW-LEVEL point structure), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity — C153's q90/median and q75/q25 are |r| magnitude ratios, not price quantile ratios), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137 (C98 is median/MAD of RETURNS; C110 is variance-ratio; C153 uses Gini/quantile ratios/skew of |r| — no median/MAD and no variance ratio), NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C153 statistic = whole-window absolute-return magnitude DISTRIBUTION INEQUALITY (Gini, q90/median, q75/q25, skew of |r|) — a magnitude-inequality object distinct from every signed-moment, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, extrema-timing, drawdown/drawup-extent, oscillation/crossing, return-distribution-tail, signed-semimoment, trend-strength, and acceleration/curvature family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C153 not genuinely distinct, STOP and re-pre-specify before running any config.


## C153 LEGACY DISAMBIGUATION (do not reuse)

scripts/run_c153_volume_autocorr_shock_mr_costed_oos.py, data/cache/campaign153_volume_autocorr_features.npz, data/cache/campaign153_volume_autocorr_metrics.npz, data/cache/_ckpt_c153_volume_autocorr_10x26208/, and data/cache/campaign290_ohlcv.pkl are a DIFFERENT frozen legacy C153 — "Cross-Sectional Intraday Volume Serial-Correlation / Volatility-of-Volatility Shock Mean Reversion" on spot OHLCV (10x26208, WF 720/168/168, campaign290, dominant vol_ac1_sq_dev, COMPLETE_FORMAL_NEGATIVE/RETRACTED). They are NOT the new price-only close-only C153 above. Do NOT reuse the legacy runner, features/metrics npz, checkpoint dir, or OHLCV panel for C153. C153 uses the campaign70_tailrisk_5m perp_close/log_price panel only (10 assets x 315648 bars, close-only, no OHLC, no volume, no beta/residual/session) and must be genuinely distinct from all legacy lineages including the legacy c153 volume-autocorr shock.


## INITIAL TASK (CURRENT — refreshed 2026-12-29T06:51:19Z; this block supersedes the 2026-12-29T05:40:00Z block above). C1-C152 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C152 price_only_close_only_cross_sectional_close_price_window_epoch_distribution_shift_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T06:41:14Z ts 20261229T064114Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.4981410906321682, fee5 -9.577991780135367, fee10 -18.657842469638563, fee20 -36.81754384864496, fee40 -73.13694660665774), 0/0/0 Holm+BH/both, multiple_testing binding; dominant epoch_std_shift_L_dev L120 H12 fee4bps slip0 maker_blend sharpe -0.46262274174256035 pnl_total -14.5248264497796 4/8 windows; metrics SHA 0f52413b244fba921abf8ab7ff3fff22d793a7cf646d35b13bfbcdb03ede7ee4; artifact SHA f8b5cb6dd03545d6f9bd3abb8243919dcb2cd268dbcdef508ff9451a282775f1; c152_* block recorded in research_state/state.yaml. C152 FROZEN do NOT re-run C152.

C153 price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion — PRE-SPECIFIED AND FROZEN above (fixed 2026-12-29T06:51:19Z; placebo seed 20261776; 4 measures: abs_ret_gini, abs_ret_q90_over_med, abs_ret_q75_over_q25, abs_ret_skew; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C153 PANEL IS NOT YET BUILT and no C153 toolset/runner exists. The pre-specified campaign definition is FROZEN — do NOT re-pre-specify, re-tune thresholds, or change the grid/seed/measures.

NEXT MANDATORY HEAVY WORK — C153 (do not stop at smoke/single-config):
  (1) Build the C153 derived panel at data/cache/campaign153_price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) using a new 5-file toolset: scripts/build_c153_price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion_features.py, scripts/c153_price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion_core.py, scripts/preflight_c153.py, scripts/selftest_c153.py, scripts/run_c153_price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion_xsec_oos.py. py_compile ALL FIVE OK.
  (2) Run preflight_c153.py -> ready:true blocked_reasons=[]; run selftest_c153.py -> PASS; then run the FULL literal 2592-config costed OOS sweep via scripts/run_c153_..._xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261776; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before the full sweep).
  (3) Apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both).
  (4) Record c153_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c153_* block); fix header latest_campaign_done:C153 next_campaign:C154 active_campaign:C154; refresh AGENTS.md; commit ONLY if explicitly requested.
  If the C153 sweep fails or cannot complete, record c153_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.
  HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence.

BOTTLENECKS (verified removed — none active): git push persistence RESOLVED (local HEAD f8dda504f9aeefe89038ba25871ae55c1a82994f == remote main f8dda504f9aeefe89038ba25871ae55c1a82994f; working tree clean; branch up to date with origin/main; `git push --dry-run origin main` auth OK fast-forward). Do NOT rewrite/reset history. NO ACTIVE BOTTLENECKS.

HARD DISAMBIGUATION: the pre-existing scripts/run_c153_volume_autocorr_shock_mr_costed_oos.py and the campaign153_volume_autocorr_* / _ckpt_c153_volume_autocorr_10x26208 / campaign290_ohlcv artifacts are a DIFFERENT frozen legacy C153 (volume serial-correlation on spot OHLCV, 10x26208, WF 720/168/168) and MUST NOT be reused, substituted, or treated as the new C153. The new C153 is price-only close-only from campaign70_tailrisk_5m perp_close/log_price (10x315648).



## INITIAL TASK (CURRENT — refreshed 2026-12-29T08:25:00Z; this block supersedes the 2026-12-29T06:51:19Z block above). C1-C153 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C153 price_only_close_only_cross_sectional_close_price_window_return_magnitude_inequality_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T08:18:23Z ts 20261229T081823Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.2804695556769258, fee5 -6.49480073882269, fee10 -12.70913192196845, fee20 -25.137794288259975, fee40 -49.99511902084303), 0/0/0 Holm+BH/both, multiple_testing binding; dominant abs_ret_skew_L_dev L480 H12 fee4bps slip0 maker_blend sharpe 0.20668086622710863 pnl_total 2.6243743565914626 5/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 243751046 bytes max shard 25450881; preflight ready:true; selftest 118/118 PASSED; py_compile OK; metrics SHA 7b07a31032c4971cb91b08b21c5665c37d79e8dbb7a1786efc286c1366ce77a8; artifact SHA d828fa1ba38c5107dd291cde80dbe260e56a764c75ae9d6434463ef7087c763b; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c153_* block). C153 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C153. Header: latest_campaign_done:C153 next_campaign:C154 active_campaign:C154.

C154 price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion — PRE-SPECIFIED AND FROZEN above (fixed 2026-12-29T08:30:00Z; placebo seed 20261777; 4 measures: sign_up_after_down, sign_down_after_up, sign_transition_asymmetry, sign_transition_entropy; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C154 PANEL IS NOT YET BUILT and no C154 toolset/runner exists. The pre-specified campaign definition is FROZEN — do NOT re-pre-specify, re-tune thresholds, or change the grid/seed/measures.

NEXT MANDATORY HEAVY WORK — C154 (do not stop at smoke/single-config):
  (1) Build the C154 derived panel at data/cache/campaign154_price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion_5m/ (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) using a new 5-file toolset: scripts/build_c154_price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion_features.py, scripts/c154_price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion_core.py, scripts/preflight_c154.py, scripts/selftest_c154.py, scripts/run_c154_price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion_xsec_oos.py. py_compile ALL FIVE OK.
  (2) Run preflight_c154.py -> ready:true blocked_reasons=[]; run selftest_c154.py -> PASS; then run the FULL literal 2592-config costed OOS sweep via scripts/run_c154_..._xsec_oos.py (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261777; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before the full sweep).
  (3) Apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both).
  (4) Record c154_* status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c154_* block); fix header latest_campaign_done:C154 next_campaign:C155 active_campaign:C155; refresh AGENTS.md; commit ONLY if explicitly requested.
  If the C154 sweep fails or cannot complete, record c154_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.
  HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence.


## INITIAL TASK (CURRENT — refreshed 2026-12-29T09:35:41Z; this block supersedes the 2026-12-29T08:25:00Z block above). C1-C154 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C154 price_only_close_only_cross_sectional_close_price_window_sign_transition_asymmetry_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T09:35:41Z ts 20261229T093541Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative), 0/0/0 Holm+BH/both, multiple_testing binding; dominant sign_transition_entropy_L_dev L480 H12 fee4bps slip0 maker_blend sharpe -0.2526485225357264 pnl_total -2.1516070840225727 7/8 windows; metrics SHA 8514fcf34ebb215dc558353b7cd59050c0b1f6077a48c32c7c07f145840b2483; artifact SHA 5d74f7d6a48d873989c307eacea5f9b786f3bab82f0c35ccda6ac62b8859c723; c154_* block to be recorded in research_state/state.yaml. C154 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C154.

NEXT MANDATORY HEAVY WORK — C155 (NEW campaign, must be pre-specified BEFORE any build/OOS result, fixed not tunable): pre-specify a genuinely distinct price-only close-only cross-sectional close-price family (NOT any prior C1-C154 family, NOT any legacy OHLCV/volume lineage) with placebo seed, 4 measures, WF 12/3/3, FRAC=1/3, ZLB=2016, ENTRY_Z=1.0, eps 1e-12, slices {0,5,10,20,40}bps, grid exactly 2592; then BUILD its derived panel (10 shards x 315648, float32, real_data_only=true fabricated_data=false, shard/meta/prov/manifest SHAs) with a new 5-file toolset; py_compile ALL FIVE OK; preflight ready:true blocked_reasons=[]; selftest PASS; then run the FULL literal 2592-config costed OOS sweep (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep); apply fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both); record c155_* status + ALL SHAs in research_state/state.yaml; fix header latest_campaign_done:C155 next_campaign:C156 active_campaign:C156; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. NO ACTIVE BOTTLENECKS.


## C157 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T15:40:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT 2026-12-29T15:47Z, verified): data/cache/campaign157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_5m/ (10 shards x 315648, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false; total 79,520,583 bytes max shard 8,862,854).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]; Wmax=max window, Wmin=min window, Ws=population std ddof=0):

  Four close-only close-price WINDOW EXTREME PROXIMITY / RESIDENCY measures (scale-free shares of the window; measure HOW LONG price stays within one window standard deviation of its window maximum or minimum, and how asymmetric that residency is — distinct from C156's running-peak/trough DURATION and C144's WHEN the extremes occurred):

    close_window_near_high_fraction_L       = mean_j 1[p[j] >= Wmax - Ws], in [0,1]

    close_window_near_low_fraction_L        = mean_j 1[p[j] <= Wmin + Ws], in [0,1]

    close_window_extreme_residency_asym_L   = near_high_fraction - near_low_fraction, in [-1,1] (signed)

    close_window_extreme_residency_max_streak_L = max(longest run of consecutive near_high bars, longest run of consecutive near_low bars) / L, in [0,1]

  Degenerate constant window (Ws==0, Wmax==Wmin==p) -> 1.0, 1.0, 0.0, 1.0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_window_near_high_fraction_L, close_window_near_low_fraction_L, close_window_extreme_residency_asym_L, close_window_extreme_residency_max_streak_L.

  Higher measure => price spends more time within one window std of its window extreme and/or the near-high/near-low residency is asymmetric => recent overextension => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For the signed asym measure higher positive = high-extended => SHORT; higher negative = low-extended => LONG, consistent with the uniform top-tercile-short/bottom-tercile-long rule and the ac_z flip regime.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261780, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute window max/min/std and all four residency measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261780.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C157 is NOT):

  NOT C156 (window drawdown/drawup DURATION from the RUNNING peak/trough and time-under/over-water — C157 measures proximity/residency within a fixed band around the window MAX/MIN, not running-peak duration), NOT C146 (window drawdown/drawup EXTENT magnitude), NOT C144 (window EXTREME-TIMING — when argmax/argmin occurred), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C126 (linear-trend detrended LEVEL residual autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c157 (spot OHLCV range-normalized quote turnover / RNT shock MR, WF 720/168/168, campaign290 10x26208 — different panel/frequency/statistic/lineage), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C157 statistic = window extreme PROXIMITY / RESIDENCY (fraction of the trailing close-price window within one window std of the window max or min, their signed asymmetry, and the longest near-extreme run) — a level-proximity/residency object distinct from every running-peak duration, extreme-timing, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, epoch-trend-shift, signed-third-moment, oscillation/crossing, return-distribution-tail, signed-semimoment, magnitude-trend-fit, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C157 not genuinely distinct, STOP and re-pre-specify before running any config.

## C157 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-29T15:56:47Z, ts 20261229T155647Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_features.py, scripts/c157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_core.py, scripts/preflight_c157.py, scripts/selftest_c157.py, scripts/run_c157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign157_price_only_close_only_cross_sectional_close_price_window_extreme_residency_mean_reversion_5m/ (10 shards x 315648, float32; total 79,520,583 bytes, max shard 8,862,854; real_data_only=true fabricated_data=false; meta SHA a55a2a22858fd83369348eb814ecee540b608fb17b8b58043b636970fbb310fa; provenance SHA ba88bf4c34711e5d3e8cd63f35e89d7808238a44e05ca9f1d017b5b248d933c4; manifest SHA 5c3608524ba61e0f1181c0a6d61a4e3661597d5ca882c9034cd034a5033ae68a; 10 shard SHAs in state.yaml c157_shard_sha256).

  preflight_c157.py ready:true blocked_reasons=[]; selftest_c157.py 137/137 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.036005590410329566, fee5 -5.1115307728109185, fee10 -10.187055955211509, fee20 -20.338106320012685, fee40 -40.64020704961504), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_window_near_low_fraction_L_dev L1920 H12 fee4bps slip0 maker_blend sharpe 0.11774346023705613 pnl_total 1.1712960541939075 6/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA 22721719d16fd7eedc07137b1eaec7e0c7a63108161429bbadc579b10674ef33; artifact SHA e9fffa6c0ef023205de475c9967358fcbfabaa7bff67979e958d570a9033a8b4; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c157_* block; 64 keys). C157 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C157. Next mandatory: C158 NEW campaign (pre-specify before build/run; then build + full literal 2592-config costed OOS sweep mandatory, no substitutes).

## LEGACY DISAMBIGUATION (do not reuse for C157)

The pre-existing scripts/run_c157_rnt_shock_mr_costed_oos.py and any campaign157_rnt / _ckpt_c157_rnt_10x26208 / campaign290_ohlcv artifacts are a DIFFERENT frozen legacy C157 — "Cross-Sectional Intraday Range-Normalized Turnover (RNT) Shock Mean Reversion" on spot OHLCV (WF 720/168/168, campaign290, different panel/frequency/statistic). They are NOT the new price-only close-only C157 above. Do NOT reuse the legacy runner, features/metrics npz, checkpoint dir, or OHLCV panel for C157. C157 uses the campaign70_tailrisk_5m perp_close/log_price panel only (10 assets x 315648 bars, close-only, no OHLC, no volume, no beta/residual/session) and must be genuinely distinct from all legacy lineages including the legacy c157 RNT shock.

## C158 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T16:40:00Z)

Family: price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (BUILT 2026-12-29T16:38Z, verified): data/cache/campaign158_price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion_5m/ (10 shards x 315648, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window of prices [t-L+1,t]; x_j = j-(t-L+1) in 0..L-1; OLS fit p_j = a + b*x_j over the window; residuals r_j):

  Four close-only close-price WINDOW TREND-RESIDUAL SIGN RESIDENCY measures (scale-free; measure how the residual mass around the fitted linear trend sits on either side of the line and how long one-sided runs last — distinct from C157's window extreme-proximity/residency within one std of the window max/min and from C150's trend-fit statistics slope/tstat/r2/resid_std):

    close_trend_residual_above_fraction_L       = mean_j 1[r_j > 0], in [0,1]

    close_trend_residual_below_fraction_L       = mean_j 1[r_j < 0], in [0,1]

    close_trend_residual_max_abs_streak_L       = max(longest consecutive r_j>0 run, longest consecutive r_j<0 run) / L, in [0,1]

    close_trend_residual_pos_energy_share_L     = (sum_{r_j>0} r_j^2 - sum_{r_j<0} r_j^2) / (sum_j r_j^2 + eps), in [-1,1] (signed)

  Degenerate constant window (all residuals zero) -> 0.0, 0.0, 0.0, 0.0; NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_trend_residual_above_fraction_L, close_trend_residual_below_fraction_L, close_trend_residual_max_abs_streak_L, close_trend_residual_pos_energy_share_L.

  Higher measure => residual mass is one-sided / extended around the fitted trend => recent overextension relative to trend => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral). For the signed energy-share measure higher positive = above-trend residual mass => SHORT; higher negative = below-trend => LONG; consistent with the uniform top-tercile-short/bottom-tercile-long rule and the ac_z flip regime.

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261781, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute the OLS trend fit and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261781.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C158 is NOT):

  NOT C157 (window extreme PROXIMITY / RESIDENCY within one window std of the window max/min, their signed asymmetry, and the longest near-extreme run — C158 uses OLS trend-residual sign occupancy/streaks/energy asymmetry, not proximity to window extremes), NOT C150 (close-price WINDOW TREND-STRENGTH: single OLS slope/tstat/r2/resid_std fit statistics — C158 uses the residual SIGN residency, not the fit statistics), NOT C126 (linear-trend detrended LEVEL residual AUTOCORRELATION — C158 uses residual sign occupancy/streaks/energy, not autocorrelation), NOT C156 (window drawdown/drawup DURATION from the RUNNING peak/trough and time-under/over-water), NOT C146 (window drawdown/drawup EXTENT magnitude), NOT C144 (window EXTREME-TIMING — when argmax/argmin occurred), NOT C145 (signed third-moment PATH CONCENTRATION d*|d|^2 share), NOT C143 (three-epoch drift term structure), NOT C142 (close-price RETURN SIGN-MAGNITUDE ASYMMETRY: whole-window downside vs upside absolute MEAN return difference), NOT C141 (TWO-EPOCH TREND-SHIFT: older-half vs recent-half drift/activity), NOT C140 (within-window RETURN MAGNITUDE / VOLATILITY CLUSTERING), NOT C139 (aggregate DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY net-displacement-over-gross-path straightness), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k in recent sub-windows), NOT C133 (close-price window-LEVEL DISTRIBUTION SHAPE: skew/kurt/Bowley/tail ratio of the level), NOT C132 (close-to-close RETURN normalized by trailing close-price RANGE), NOT C131 (close-price window-LEVEL point structure: pct pos / rec high / time above mean / range position), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (close-price RETURN SIGN-STREAK run length), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset Pearson correlation of returns), NOT C127 (cardinal return autocorrelation), NOT C125/C124 (close-price LEVEL rank/level autocorrelation), NOT C123 (close-price quantile-ratio extremity), NOT C121 (close-log-price DRIFT T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c157 (spot OHLCV range-normalized quote turnover / RNT shock MR, WF 720/168/168, campaign290 10x26208 — different panel/frequency/statistic/lineage), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C158 statistic = OLS trend-residual SIGN RESIDENCY (fraction of window residuals above/below the fitted line, longest one-sided residual run, and signed squared-residual energy share) — a trend-residual occupancy object distinct from every window extreme-proximity/residency, trend-strength, residual-autocorrelation, running-peak duration/extent, extreme-timing, signed-third-moment, epoch-trend-shift, signed-semimoment, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C158 not genuinely distinct, STOP and re-pre-specify before running any config.

## C158 STATUS (COMPLETE FROZEN — FULL literal 2592-config costed OOS sweep DONE 2026-12-29T16:48:38Z, ts 20261229T164838Z)

  Five-file toolset WRITTEN and py_compile OK: scripts/build_c158_price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion_features.py, scripts/c158_price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion_core.py, scripts/preflight_c158.py, scripts/selftest_c158.py, scripts/run_c158_price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion_xsec_oos.py.

  Derived panel BUILT/VERIFIED: data/cache/campaign158_price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion_5m/ (10 shards x 315648, float32; total 139,564,251 bytes, max shard 14,789,616; real_data_only=true fabricated_data=false; meta SHA 51d8ff6d3de01e2374c7ed478b5d8d05a25def60ffa070e42b3ff897a40a6c7f; provenance SHA 8fc0972e796eea66eeecbd8bda6d0e8ae0b78b608571c518c15d1c66556fabf0; manifest SHA d9a63e4ed0b67b33a9ffc112e863deaf2b46d79bcd23e5b006fa2bdd227d6944; 10 shard SHAs in state.yaml c158_shard_sha256).

  preflight_c158.py ready:true blocked_reasons=[]; selftest_c158.py 124/124 PASSED; FULL literal 2592-config costed OOS sweep DONE (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.029769073769531085, fee5 -6.973501738437358, fee10 -13.917234403105184, fee20 -27.804699732440838, fee40 -55.57963039111214), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_pos_energy_share_L_dev L1920 H1 fee4bps slip0 maker_blend sharpe -0.2604068325589372 pnl_total -2.3513627469944978 5/8 windows; any_exposure=true; beats_bh_rule=false; stability/mde/attribution false.

  metrics SHA 06cb4d157ddaf33e7511931d1b3a732344286644ce3c5972602709225240f13b; artifact SHA e75d20a5197a8b0733c3dddbb8dcc4f75dedfcdb4ce0d5ec40b4f9b895699f43; 5 report SHAs, tool SHAs, and panel shard/meta/prov/manifest SHAs in research_state/state.yaml (c158_* block; 18 keys). C158 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C158. Next mandatory: C159 NEW campaign (pre-specified above; panel not yet built; build + full literal 2592-config costed OOS sweep mandatory, no substitutes).

## C159 PRE-SPECIFICATION (pre-stated BEFORE any build/OOS result — fixed, not tunable; fixed 2026-12-29T16:50:00Z; NEXT MANDATORY CAMPAIGN after C158)

Family: price_only_close_only_cross_sectional_close_price_window_trend_residual_excursion_band_mean_reversion

Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.

Derived panel (TO BUILD, NOT YET BUILT): data/cache/campaign159_price_only_close_only_cross_sectional_close_price_window_trend_residual_excursion_band_mean_reversion_5m/ (10 shards x 315648, float32, shard/meta/prov/manifest SHAs; real_data_only=true fabricated_data=false).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]); causal trailing window [t-L+1,t]; x_j = j-(t-L+1) in 0..L-1; OLS fit p_j = a + b*x_j; residuals r_j; sd_j = population std (ddof=0) of r_j in the window):

  Four close-only close-price WINDOW TREND-RESIDUAL EXCURSION-BAND measures (scale-free shares of the window measured in residual standard deviations around the fitted linear trend — distinct from C157's one-sided price-extreme bands (p within Ws of Wmax/Wmin), C150's trend-fit statistics, C126's residual autocorrelation, and C158's residual sign residency):

    close_trend_residual_outside_half_std_fraction_L    = mean_j 1[|r_j| > 0.5 * sd_j], in [0,1]

    close_trend_residual_outside_full_std_fraction_L    = mean_j 1[|r_j| > 1.0 * sd_j], in [0,1]

    close_trend_residual_outside_double_std_fraction_L  = mean_j 1[|r_j| > 2.0 * sd_j], in [0,1]

    close_trend_residual_max_abs_outside_band_streak_L  = longest run of consecutive j with |r_j| > 1.0 * sd_j, / L, in [0,1]

  Degenerate constant window (sd_j==0, r_j==0) -> 0.0 for all four (nothing outside the band); NaN for t<L-1; finite for t>=L-1; no interior/gap NaN.

  Four measures: close_trend_residual_outside_half_std_fraction_L, close_trend_residual_outside_full_std_fraction_L, close_trend_residual_outside_double_std_fraction_L, close_trend_residual_max_abs_outside_band_streak_L.

  Higher measure => larger residual excursion from the fitted trend / longer outside-band runs => recent overextension relative to trend => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).

  Per bar: cross-sectional rank_z of each measure across 10 assets; D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3; ac_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.

  Fade when ac_z>=ENTRY_Z=1.0, flip when ac_z<=-ENTRY_Z, else flat.

  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|ac_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.

  Eight DEV signals = 4 measures x {dev, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261782, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level/trend/path structure; recompute the OLS trend fit and all four measures from the permuted price path.

  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):

  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.

  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps=1e-12; placebo seed 20261782.

  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C159 is NOT):

  NOT C158 (OLS trend-residual SIGN residency: above/below fractions, longest one-sided sign run, signed squared-residual energy share — C159 uses RESIDUAL-STANDARD-DEVIATION excursion bands and the longest outside-band run, not sign occupancy/energy), NOT C157 (window price-extreme bands within one window std of Wmax/Wmin and the longest near-extreme run — C159 bands around the OLS trend in residual-std units, two-sided), NOT C150 (trend-fit slope/tstat/r2/resid_std — C159 uses residual excursion fractions/streaks, not fit statistics), NOT C126 (linear-trend detrended LEVEL residual AUTOCORRELATION — C159 uses residual band occupancy/streaks, not autocorrelation), NOT C146/C156 (drawdown/drawup extent/duration from running peak/trough), NOT C144 (window EXTREME-TIMING), NOT C145 (signed third-moment PATH CONCENTRATION), NOT C143 (three-epoch drift term structure), NOT C142 (RETURN SIGN-MAGNITUDE ASYMMETRY), NOT C141 (TWO-EPOCH TREND-SHIFT), NOT C140 (VOLATILITY CLUSTERING), NOT C139 (DIRECTIONAL CHOPPINESS), NOT C138 (PATH-EFFICIENCY), NOT C134/C135/C136/C137 (path-concentration shares of |d|^k), NOT C133 (window-LEVEL DISTRIBUTION SHAPE), NOT C132 (RANGE-NORMALIZED RETURN), NOT C131 (window-LEVEL point structure), NOT C122 (close-LOG-price LEVEL moments), NOT C130 (RETURN SIGN-STREAK), NOT C128 (return RANK autocorrelation), NOT C129 (cross-asset correlation), NOT C127 (cardinal return autocorrelation), NOT C125/C124 (level rank/level autocorrelation), NOT C123 (quantile-ratio extremity), NOT C121 (drift T-STATISTIC), NOT C120 (trailing peak-drawdown), NOT C119/C118/C117/C116/C115/C114/C113/C112/C111/C110/C109/C108/C107/C106/C98/C93-C97/C137, NOT entropy C51-C59/C90-C94, NOT fractal/Hurst/DFA C59-C69, NOT legacy_c131 (spot OHLCV drawdown-from-peak), NOT legacy_c157 (spot OHLCV RNT shock MR, campaign290 10x26208), and all legacy lineages. Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). C159 statistic = OLS trend-residual EXCURSION BAND (fractions of the window beyond 0.5/1/2 residual std of the fitted line and the longest outside-1-std run) — a residual-deviation band object distinct from every window extreme-proximity/residency, trend-strength, residual-autocorrelation, sign-residency, running-peak duration/extent, extreme-timing, signed-third-moment, epoch-trend-shift, signed-semimoment, volatility-clustering, path-concentration-share, path-efficiency, directional-choppiness, level-moment, point-structure, range-normalized-return, sign-streak, autocorrelation, correlation, drawdown, quantile-ratio, and price-level-trend family above.

Fail-closed edge rule (pre-stated, not tunable):

  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

If a reviewer judges C159 not genuinely distinct, STOP and re-pre-specify before running any config.

## INITIAL TASK (CURRENT — refreshed 2026-12-29T16:55:00Z; this block supersedes the 2026-12-29T15:58:01Z block above). C1-C157 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C158 price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion — PRE-SPECIFICATION FIXED above (placebo seed 20261781; 4 measures: close_trend_residual_above_fraction, close_trend_residual_below_fraction, close_trend_residual_max_abs_streak, close_trend_residual_pos_energy_share; WF 12/3/3; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; slices {0,5,10,20,40}bps; grid exactly 2592). C158 PANEL BUILT+VERIFIED: 10 shards x 315648, total 139,564,251 bytes, max shard 14,789,616, real_data_only=true fabricated_data=false; meta SHA 51d8ff6d3de01e2374c7ed478b5d8d05a25def60ffa070e42b3ff897a40a6c7f; provenance SHA 8fc0972e796eea66eeecbd8bda6d0e8ae0b78b608571c518c15d1c66556fabf0; manifest SHA d9a63e4ed0b67b33a9ffc112e863deaf2b46d79bcd23e5b006fa2bdd227d6944. Five-file toolset WRITTEN and py_compile OK (build/c158 core/preflight/selftest/run). preflight_c158.py ready:true blocked_reasons=[]; selftest_c158.py 124/124 PASSED. DO NOT rebuild C158 panel or re-run preflight/selftest. BOTTLENECK: FULL literal 2592-config costed OOS sweep RUNNING in background (bgp_2c2aeb90b00115YZ6DjBbF5cRI, pid 47171, --workers 8, no smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep). IMMEDIATE NEXT ACTION: monitor bgp_2c2aeb90b00115YZ6DjBbF5cRI until the sweep completes; when complete: apply the pre-stated fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both), record c158_status + ALL SHAs (metrics, artifact, 5 reports, tool SHAs, panel meta/prov/manifest and 10 shard SHAs) in research_state/state.yaml (c158_* block), fix header latest_campaign_done:C158 next_campaign:C159 active_campaign:C159, refresh AGENTS.md, commit ONLY if explicitly requested. If the C158 sweep fails or cannot complete, record c158_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. C159 PRE-SPECIFIED above (fixed 2026-12-29T16:50:00Z; placebo seed 20261782; 4 measures: close_trend_residual_outside_half_std_fraction, close_trend_residual_outside_full_std_fraction, close_trend_residual_outside_double_std_fraction, close_trend_residual_max_abs_outside_band_streak) is the NEXT MANDATORY campaign after C158 is recorded: its pre-spec is fixed, so build its panel + 5-file toolset, py_compile OK, preflight ready:true, selftest PASS, then run the FULL literal 2592-config costed OOS sweep (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply the same fail-closed rule. Bottlenecks removed: none active; git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). NO ACTIVE BOTTLENECKS.

## INITIAL TASK (CURRENT — refreshed 2026-12-29T16:55:00Z FINAL; this block supersedes the 16:55 RUNNING block above and the 15:58:01Z block above). C1-C159 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C158 price_only_close_only_cross_sectional_close_price_window_trend_residual_sign_residency_mean_reversion FULL literal 2592-config costed OOS sweep DONE 2026-12-29T16:48:38Z ts 20261229T164838Z — COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices (all 5 slices negative: fee0 -0.029769073769531085, fee5 -6.973501738437358, fee10 -13.917234403105184, fee20 -27.804699732440838, fee40 -55.57963039111214), 0/0/0 Holm+BH/both, multiple_testing binding; dominant close_trend_residual_pos_energy_share_L_dev L1920 H1 fee4bps slip0 maker_blend sharpe -0.2604068325589372 pnl_total -2.3513627469944978 5/8 windows; panel 10x315648 real_data_only=true fabricated_data=false total 139,564,251 bytes max shard 14,789,616; preflight ready:true blocked_reasons=[]; selftest 124/124 PASSED; py_compile OK; metrics SHA 06cb4d157ddaf33e7511931d1b3a732344286644ce3c5972602709225240f13b; artifact SHA e75d20a5197a8b0733c3dddbb8dcc4f75dedfcdb4ce0d5ec40b4f9b895699f43; 5 report SHAs, tool SHAs, panel meta/prov/manifest and 10 shard SHAs in research_state/state.yaml (c158_* block). C158 FROZEN COMPLETE_FORMAL_NEGATIVE/RETRACTED; do NOT re-run C158. Header: latest_campaign_done:C159 next_campaign:C160 active_campaign:C160. C159 PRE-SPECIFIED above (fixed 2026-12-29T16:50:00Z; placebo seed 20261782; 4 measures: close_trend_residual_outside_half_std_fraction, close_trend_residual_outside_full_std_fraction, close_trend_residual_outside_double_std_fraction, close_trend_residual_max_abs_outside_band_streak) is the NEXT MANDATORY campaign after C158 is recorded: its pre-spec is fixed, so build its panel + 5-file toolset, py_compile OK, preflight ready:true, selftest PASS, then run the FULL literal 2592-config costed OOS sweep (NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply the same fail-closed rule, then record c159_* status + ALL SHAs in research_state/state.yaml (c159_* block), fix header latest_campaign_done:C159 next_campaign:C160 active_campaign:C160, refresh AGENTS.md, commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. Bottlenecks removed: none active; git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean). NO ACTIVE BOTTLENECKS.

## INITIAL TASK (CURRENT — refreshed 2026-12-29T15:58:01Z; this block supersedes the 2026-12-29T09:35:41Z block above). C1-C157 COMPLETE FROZEN (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, edge_proven=false, binding=cost_slices, 0/0/0 Holm+BH/both, multiple_testing binding). C157 ... FROZEN ... do NOT re-run C157. Next mandatory heavy work: C158 NEW campaign (pre-specify BEFORE any build/OOS result, fixed not tunable) — build panel data/cache/campaign158_price_only_close_only_cross_sectional_close_price_*/ + 5-file toolset scripts/build_c158_...py, scripts/c158_..._core.py, scripts/preflight_c158.py, scripts/selftest_c158.py, scripts/run_c158_...xsec_oos.py; py_compile OK; preflight_c158.py ready:true blocked_reasons=[]; selftest_c158.py PASS; then run FULL literal 2592-config costed OOS sweep (WF 12/3/3; slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed per C158 pre-spec; NO smoke/--max-bars/--no-write/single-config; NO OOS inspected before full sweep) and apply fail-closed rule (oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both). Record c158_* status + ALL SHAs in research_state/state.yaml (c158_* block); fix header latest_campaign_done:C158 next_campaign:C159 active_campaign:C159; refresh AGENTS.md; commit ONLY if explicitly requested. HEAVY WORK MANDATORY: smoke/--max-bars/single-config are validation only, NEVER progress, never substitutes. A smoke or single-config result is NOT evidence. NO ACTIVE BOTTLENECKS. Git push persistence VERIFIED RESOLVED (local HEAD == remote main, working tree clean).
