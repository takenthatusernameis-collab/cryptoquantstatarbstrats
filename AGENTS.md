**Handoff refreshed:** 2026-12-27T09:10:16Z (session continuation). C1-C122 ALL COMPLETE (frozen, COMPLETE_FORMAL_NEGATIVE/RETRACTED, oos_edge_proven=false). C122 FULL LITERAL 2592-CONFIG COSTED OOS SWEEP DONE 2026-12-27T08:50:05Z: verdict=RETRACTED, edge_proven=false, binding cost_slices, multiple_testing_binding multiple_testing, 0/0/0 Holm+BH/both, stability/mde/attribution false, dominant iqr_raw_dev L960 H12 fee4bps slip0 maker_blend sharpe -0.024609780676075263 pnl -0.03838260213237296, 4/8 windows beat B&H. metrics sha 0fa3031c5a211af6b60ffe582d648859306729b08b9191cb514799165a0b5439, artifact sha 55498ca92d01687fcfaaacedb78de82bdf0c3bf5ef7ca42c61adfc7bd4da9e5a. state.yaml top-level pointers: latest_campaign_done:C122, next_campaign:C123, active_campaign:C123, oos_edge_proven:false. C1-C122 frozen; do NOT re-run C1-C122. C123 is NEXT FOCUS CAMPAIGN and must be PRE-SPECIFIED + BUILT (new genuinely distinct price-only close-only cross-sectional family, 10x315648 campaign70 perp_close, WF 12/3/3, ZLB=2016, 2592 configs) before any OOS run; heavy full 2592-config sweep mandatory.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)
Binding objective: genuine out-of-sample stat-arb edge on real Binance 5m USDT-M perp data. C123 must be a NEW price-only close-only cross-sectional family, GENUINELY DISTINCT from C122 close-log-price LEVEL interquartile-range/distributional-shape (iqr_raw/iqr_cv/iqr_skew/iqr_kurt over trailing L), C121 close-log-price DRIFT T-STATISTIC, C120 trailing peak-drawdown, C119 trailing median/MAD level, C118 rolling range-volatility, C117 rolling range-position, C116 expanding-median trend deviation, C115 drawdown depth, C114 trailing-linear-trend deviation, C113 trailing-mean spread, C112 close-log-price deviation-from-trailing-MEAN level reversion, C111 return gain-loss asymmetry, C110 variance ratio, C109 realized-volatility dispersion, C108 overnight/intraday divergence, C107 magnitude-conditioned sign reversal, C106 sign-transition share, C98 median/MAD deviation of RETURNS, C93-C97 return moments, C137 price acceleration, and all legacy lineages (including legacy_c118 candlestick wick/body OHLC, legacy_c117 return-volume divergence, legacy_c112 Volume Fisher Info, legacy CUSUM drift, legacy market-model residual, legacy_c122 RDS). Price-only close-only from perp_close (no OHLC, no volume, no beta/residual/session). Pre-specify BEFORE any OOS result; do NOT tune thresholds or inspect OOS before the full sweep.

## C123 PRE-SPECIFICATION (pre-stated BEFORE any OOS result — fixed, not tunable)

Family: price_only_close_only_cross_sectional_close_price_quantile_ratio_extremity_mean_reversion
Panel: data/cache/campaign70_tailrisk_5m/ perp_close/log_price, 10 assets x 315648 bars, 2023-01-01..2025-12-31, 5m, real_data_only=true fabricated_data=false.
Derived panel: data/cache/campaign123_price_only_close_only_cross_sectional_close_price_quantile_ratio_extremity_mean_reversion_5m/ (10 shards, 315648 bars each, float32, shard/meta/prov/manifest SHAs).

Mechanic (per asset i, bar t, p_i[t]=log(close_i[t]), causal trailing window [t-L+1,t], t>=L-1):
  q90 = 90th pct of p over window; q10 = 10th pct; q95 = 95th pct; q05 = 5th pct.
  qr90_10 = q90 / q10; qr95_05 = q95 / q05; qr_log_90_10 = log(q90/q10); qr_log_95_05 = log(q95/q05).
  NaN for t<L-1, finite (possibly 0.0) for t>=L-1; no interior/gap NaN on the gap-free panel; degenerate equal-price window -> 1.0 ratio / 0.0 log-ratio.
  Four measures: qr90_10, qr95_05, qr_log_90_10, qr_log_95_05.
  Higher quantile-ratio extremity => fade extremity (SHORT top tercile / LONG bottom tercile, dollar-neutral).
  Per bar: cross-sectional z across 10 assets, D=mean(top FRAC tercile)-mean(bottom FRAC tercile) FRAC=1/3, oir_z=causal trailing z of D over ZLB=2016 bars; NaN-score bars flat.
  Fade when oir_z>=ENTRY_Z=1.0, flip when oir_z<=-ENTRY_Z, else flat.
  Per-asset score s_i(t)=gate_strength*sign*rank_z_i[t] when active else 0; gate_strength=max(|oir_z|-ENTRY_Z,0); sign=-1 on +gate (fade), +1 on -gate (flip), 0 otherwise.
  Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p (seed 20261746, per-asset offsets), preserving price marginal/NaN pattern and destroying serial/level structure; recompute all four measures from the permuted price path.
  Rebalanced every H bars, positions shifted t->t+1 (causal), single-leg dollar-neutral perp PnL, costs on turnover (taker=fee+slip; maker_blend=0.5*fee+slip).

Pre-registered grid (exactly 2592 configs):
  4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592.
  WF 12/3/3 by calendar month; FRAC=1/3; ZLB=2016 bars; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261746.
  5 cost slices {0,5,10,20,40}bps (fee=slip, taker).

Distinctness (C123 is NOT):
  NOT C122 (IQR=Q75-Q25, CV=std/mean, skew, kurt — central dispersion/shape moments of close-log-price LEVEL; C123 uses extreme-tail quantile RATIOS Q90/Q10, Q95/Q05 and their logs — ratio of extremes not spread of center, tail percentiles not quartiles, ratio functional form not difference).
  NOT C121 (drift t-statistic of mean log-returns over L; C123 uses price LEVEL quantiles, not return moments).
  NOT C120 trailing peak-drawdown (global running peak dd=p-max(p[0..t]); C123 uses trailing quantile ratios).
  NOT C119 trailing median/MAD level deviation (dev=(p-med)/(mad+eps); C123 uses quantile ratios).
  NOT C118 rolling range-volatility (rng/(sigma+eps); C123 uses quantile ratios).
  NOT C117 rolling range-position (pos=(p-lo)/rng; C123 uses quantile ratios).
  NOT C116 expanding-median trend deviation (dev=p-expanding-median(p); C123 uses quantile ratios).
  NOT C115 drawdown depth (dd=p-max(p[0..t]); C123 uses quantile ratios).
  NOT C114 trailing-linear-trend level deviation (p-trend_at_t; C123 uses quantile ratios).
  NOT C113 trailing-mean spread (ma_f(L)-ma_s(2L); C123 uses quantile ratios).
  NOT C112 close-log-price deviation-from-trailing-MEAN (p-ma(L); C123 uses quantile ratios).
  NOT C111 return gain-loss asymmetry (first moment of returns; C123 uses price levels).
  NOT C110 variance ratio (cumulative-return variance ratios; C123 uses price levels).
  NOT C109 realized-volatility dispersion (per-bar |r|/r^2; C123 uses price levels).
  NOT C108 overnight/intraday divergence (session-boundary; C123 price-only close-only, no session).
  NOT C107 magnitude-conditioned sign reversal (prior-bar |r| regime flip; C123 uses price levels).
  NOT C93-C97 own-return moments; NOT C98 median/MAD deviation of RETURNS; NOT C137 price acceleration (second difference); NOT legacy CUSUM/market-model residual/beta-neutral; NOT legacy_c112 Volume Fisher Info; NOT legacy_c118 OHLC wick/body; NOT legacy_c117 return-volume divergence; NOT any C121-C450 close-only legacy lineage. real_data_only=true; fabricated_data=false.

Fail-closed edge rule (pre-stated, not tunable):
  oos_edge_proven=true IFF exposure>0 AND ALL 5 cost-grid slices OOS net>0 AND OOS net beats B&H on same WF 12/3/3 test windows; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

## INITIAL TASK (refreshed 2026-12-27T09:10:16Z; C1-C122 COMPLETE FROZEN; C122 RETRACTED edge_proven=false; C123 PRE-SPECIFIED ABOVE -> BUILD + FULL 2592-CONFIG SWEEP MANDATORY HEAVY WORK)

C122 RESULT (research_state/state.yaml): c122_status=COMPLETE_FORMAL_NEGATIVE, c122_verdict=RETRACTED, c122_edge_proven=false, c122_full_literal_sweep=true, c122_smoke_only=false, n_trials=2592, binding cost_slices, multiple_testing_binding multiple_testing, 0/0/0 Holm+BH/both, stability/mde/attribution false, dominant iqr_raw_dev L960 H12 fee4bps slip0 maker_blend sharpe -0.024609780676075263 pnl -0.03838260213237296, 4/8 windows beat B&H. exposure=true, all_cost_slices_positive=false, beats_bh_rule=false. metrics sha 0fa3031c..., artifact sha 55498ca9..., 5 report SHAs + shard/meta/prov/manifest SHAs recorded; finished_at_utc 2026-12-27T08:50:05Z, verified_at_utc 2026-12-27T08:53:04Z. state.yaml top-level pointers: latest_campaign_done:C122, next_campaign:C123, active_campaign:C123, oos_edge_proven:false. C122 is frozen; do NOT re-run C1-C122.

C123: PRE-SPECIFIED (above), NOT built, no panel/toolset/sweep. The current agentic session MUST, in order, with NO skipping:

1. BUILD the five-file toolset (build_c123_quantile_ratio_extremity_features.py, c123_quantile_ratio_extremity_core.py, preflight_c123.py, selftest_c123.py, run_c123_quantile_ratio_extremity_xsec_oos.py); py_compile OK for all five. Follow the C121/C98 file-layout conventions exactly (ROOT, SRC_DIR campaign70_tailrisk_5m, DST_DIR campaign123_..., per-asset float32 .npz shards, meta/provenance/manifest, shard SHAs, total/max bytes under budget).

2. BUILD derived 10x315648 real_data_only=true fabricated_data=false panel from campaign70_tailrisk_5m perp_close/log_price with meta/provenance/manifest + shard SHAs. 24 measure panels per asset (4 measures x 6 lookbacks). NaN only for t<L-1, finite for t>=L-1; no interior/gap NaN. Verify log_return==diff(log(perp_close)), log_price==log(perp_close), features match fresh recompute from core, warm-up NaN count == L-1 per key.

3. RUN preflight_c123.py (ready:true blocked_reasons=[]) and selftest_c123.py (PASS). Selftest: grid arithmetic ==2592, measure correctness vs brute-force, shift-invariance of p, rank_z/D/positions vs brute-force, placebo determinism+NaN-preservation+serial-destroying, WF splits, distinctness assertions (C123 family string != each frozen family C93-C122 + all legacy lineages).

4. RUN the FULL literal 2592-config costed OOS sweep via scripts/run_c123_quantile_ratio_extremity_xsec_oos.py (persistent, NO --max-bars/--no-write/single-config; WF 12/3/3; cost slices {0,5,10,20,40}bps; FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12; placebo seed 20261746). It writes metrics npz + 5 reports on completion. NO OOS result may be inspected or tuned before the sweep; C123 is pre-specified BEFORE any OOS result.

5. APPLY fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND all cost slices OOS net>0 AND beats B&H; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

6. Record SHAs (metrics, artifact, runner, build, core, selftest, preflight, 5 reports, shards, meta/prov/manifest) + finished_at_utc/verified_at_utc in research_state/state.yaml; set latest_campaign_done:C123, next_campaign:C124, oos_edge_proven per rule, active_campaign:C124. Refresh AGENTS.md header + INITIAL TASK with fresh UTC; verify state.yaml parses (PyYAML last-duplicate-wins; quote scalars with colon-space); commit ONLY if explicitly requested -> EXIT SESSION. If C123 cannot complete, record c123_status=COMPLETE_FORMAL_NEGATIVE and exit with blocker.

HEAVY WORK MANDATORY for C123: build + full literal 2592-config costed OOS sweep are both mandatory; smoke/--max-bars/single-config runs are validation only, NOT progress, and never substitute for the full sweep. NO smoke configs ever as evidence. Do NOT re-run C1-C122.

## LEGACY ARTIFACTS (do not reuse for C123)
All C1-C122 frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED (C122 FULL 2592 SWEEP DONE 2026-12-27T08:50:05Z, RETRACTED, edge_proven=false; do NOT re-run C1-C122). Do NOT reuse: legacy_c112_*, C111 range-vol, scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_legacy_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_c108_oird_shock_mr_costed_oos.py, scripts/run_c110_market_model_residual_shock_mr_costed_oos.py, scripts/run_c98_close_within_range_*.py, data/cache/_ckpt_c98_close_within_range_*, data/cache/campaign111_rangevol_features_*.npz, the legacy run_c115_return_skewness_shock_mr_costed_oos.py, and all C113-C450 legacy runners/panels. legacy_c118 (candlestick OHLC), legacy_c117 (return-volume divergence), legacy_c112 (Volume Fisher Info), legacy CUSUM/market-model residual, legacy_c122 RDS (OHLC range-distribution-shape, campaign290_ohlcv.pkl 10x26208, WF 720/168/168), legacy_c123 renewal-rate (scripts/run_c123_renewal_shock_mr_costed_oos.py — OHLC High/Low record-rate, WF 720/168/168, campaign290 10x26208, REMOVED as incompatible with close-only C123 spec), and all C121-C450 legacy lineages are frozen; C123 uses the campaign70 10x315648 perp_close panel only and must be genuinely distinct from all of them.