**Handoff refreshed:** 2026-12-27T00:26:00Z. C1-C117 ALL COMPLETE (frozen, COMPLETE_FORMAL_NEGATIVE/RETRACTED, oos_edge_proven=false). C117 FULL LITERAL 2592-CONFIG COSTED OOS SWEEP DONE 2026-12-27T00:07:44Z on real 10x315648 campaign70 panel: RETRACTED, binding cost_slices, 0/0/0 Holm+BH/both, dominant pos_level_dev L1920 H12 fee4bps slip0 maker_blend sharpe -0.33892497983267794 pnl -0.7684491677491092, 4/8 windows beat B&H. C117 panel/tools on disk (uncommitted): scripts/build_c117_rolling_range_position_features.py, c117_rolling_range_position_core.py, preflight_c117.py, selftest_c117.py, run_c117_rolling_range_position_xsec_oos.py; panel data/cache/campaign117_price_only_close_only_cross_sectional_close_price_rolling_range_position_rank_shock_mean_reversion_5m/ (10 shards x 315648, real_data_only=true, fabricated_data=false, meta/provenance/manifest); metrics npz, 5 reports, artifact. numpy/pandas/scipy/PyYAML/scikit-learn/statsmodels/pyarrow/pytest provisioned. Do NOT re-run C1-C117. state.yaml top-level pointers: latest_campaign_done:C117, next_campaign:C118, active_campaign:C118, oos_edge_proven:false. C118 PRE-SPECIFIED (price_only close-only ROLLING RANGE-VOLATILITY rank shock MR: rv=rng/sigma, measures rv_raw/rv_dev/rv_log/rv_z, 4x2x6x3x3x3x2=2592, WF 12/3/3, ZLB=2016, placebo seed 20261741) — NOT_STARTED_PRE_SPECIFIED. Next focus: C118 build.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)
Binding objective: genuine out-of-sample stat-arb edge on real Binance 5m USDT-M perp data. C118 must be a NEW price-only close-only cross-sectional family, GENUINELY DISTINCT from C117 (rolling range-position), C116 (expanding-median trend deviation), C115 (drawdown depth), C114 (trailing OLS linear-trend deviation), C113 (trailing-mean spread), C112 (trailing-mean level reversion), C111 (first-moment gain/loss asymmetry), C109 (vol dispersion), C110 (variance ratio), C108 (overnight/intraday divergence), C107 (magnitude-conditioned sign reversal), C106 (sign-transition share), C98 (median/MAD deviation), C93-C97 (return moments), and all legacy lineages (including legacy_c118 candlestick wick/body OHLC and legacy_c117 return-volume divergence).

## INITIAL TASK (refreshed 2026-12-27T00:26:00Z; C117 COMPLETE_FORMAL_NEGATIVE/RETRACTED -> C118 BUILD -> RUN FULL 2592 SWEEP)
C117 RESULT (research_state/state.yaml): c117_status=COMPLETE_FORMAL_NEGATIVE, c117_verdict=RETRACTED, c117_edge_proven=false, full_literal_sweep=true, smoke_only=false, n_trials=2592, binding cost_slices, multiple_testing_binding multiple_testing, 0/0/0 Holm+BH/both, stability/mde/attribution false, dominant pos_level_dev L1920 H12 fee0.0004 slip0 maker_blend sharpe -0.33892497983267794 pnl -0.7684491677491092, 4/8 windows beat B&H. finished_at_utc 2026-12-27T00:07:44Z, verified_at_utc 2026-12-27T00:25:16Z. All C117 SHAs recorded; C117 panel/tools uncommitted (no explicit commit request). C117 is frozen; do NOT re-run C1-C117.

C118 PRE-SPECIFICATION RECORDED (research_state/state.yaml): c118_pre_specified=true at 2026-12-27T00:25:16Z, family
price_only_close_only_cross_sectional_close_price_rolling_range_volatility_rank_shock_mean_reversion,
mechanic = causal price-only close-only close-price rolling range-volatility: p_i[t]=log(close_i[t])
from perp_close only (NO OHLC/volume); r_i[t]=p_i[t]-p_i[t-1] (r[0]=0); NO beta/NO market hedge/NO residual.
Over causal trailing lookback L in {60,120,240,480,960,1920}, window [t-L+1,t]: hi=max(p), lo=min(p),
rng=hi-lo+eps; sigma=trailing std of r over [t-L+1,t] (min_periods=L, NaN t<L-1); rv=rng/(sigma+eps)
(range per unit volatility, scale-free). Four measures: rv_raw_L=rv[t];
rv_dev_L=rv[t]-causal trailing mean of rv over L; rv_log_L=log(rv[t]+eps);
rv_z_L=(rv[t]-trailing mean of rv over L)/(trailing std of rv over L+eps).
NaN t<L-1, finite for t>=L-1, no interior/gap NaN. Higher measure => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral). Per bar: cross-sectional z across 10 assets,
then causal trailing z over ZLB=2016 bars; NaN-score bars flat. Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p_i (seed 20261741,
per-asset offsets), recomputing r and rv from the permuted path, preserving marginal/NaN pattern and
destroying serial/range-vol structure. Grid: 4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x
3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 cost slices {0,5,10,20,40}bps; WF 12/3/3 by calendar month;
FRAC=1/3; no inner W; placebo seed 20261741; eps 1e-12; raw log-price close only (no beta/residual).
Fade short-top/long-bottom when oir_z>=ENTRY_Z=1.0, flip when <=-ENTRY_Z, else flat;
score=gate_strength*sign*rank_z, gate_strength=max(|oir_z|-ENTRY_Z,0), sign=-1 on +gate;
single-leg dollar-neutral perp PnL; costs on turnover; positions shifted t->t+1. Distinctness recorded vs
C117 (rolling range-position location within range) and C116/C115/C114/C113/C112/C111/C109/C110/C108/C107/C106/C98/C93-C97
plus legacy_c118 (candlestick wick/body OHLC) and legacy_c117 (return-volume divergence) and all legacy lineages.
No OOS result produced before this pre-specification.

STEP 1 (PRE-SPECIFY): DONE — c118_pre_specified=true recorded in research_state/state.yaml BEFORE any C118 OOS result.

STEP 2 (BUILD five-file toolset + derived panel): PENDING — scripts/build_c118_rolling_range_volatility_features.py,
c118_rolling_range_volatility_core.py, preflight_c118.py, selftest_c118.py,
run_c118_rolling_range_volatility_xsec_oos.py all written; py_compile OK; derived panel built
(10 shards x 315648 bars, real_data_only=true, fabricated_data=false, meta/provenance/manifest)
from campaign70_tailrisk_5m perp_close only; preflight_c118.py ready:true (blocked_reasons=[]);
selftest_c118.py PASS. C118 panel/tools on disk (uncommitted — no explicit commit request).

STEP 3 (RUN full literal 2592-config costed OOS sweep): PENDING —
python3 scripts/run_c118_rolling_range_volatility_xsec_oos.py (WF 12/3/3; cost slices {0,5,10,20,40}bps;
FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12). NO smoke/--max-bars/--no-write/single-config — a smoke or single-config result is
NOT progress and never substitutes for the full literal sweep.

4. APPLY fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND all cost slices OOS net>0
   AND beats B&H; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

5. Record SHAs (metrics, artifact, runner, build, core, selftest, preflight, 5 reports, shards,
   meta/prov/manifest) + finished_at_utc/verified_at_utc in research_state/state.yaml; set
   latest_campaign_done:C118, next_campaign:C119, oos_edge_proven per rule, active_campaign:C119.

6. Refresh AGENTS.md header + INITIAL TASK with fresh UTC; verify state.yaml parses (PyYAML
   last-duplicate-wins; quote scalars with colon-space); commit ONLY if explicitly requested ->
   EXIT SESSION. If C118 cannot complete, record c118_status=COMPLETE_FORMAL_NEGATIVE and exit
   with blocker.

## LEGACY ARTIFACTS (do not reuse for C118)
All C1-C117 frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED. Do NOT reuse: legacy_c112_*, C111 range-vol (campaign290_ohlcv.pkl 10x26208, WF 720/168/168), scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_legacy_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_c108_oird_shock_mr_costed_oos.py, scripts/run_c110_market_model_residual_shock_mr_costed_oos.py, scripts/run_c98_close_within_range_*.py, data/cache/_ckpt_c98_close_within_range_*, data/cache/campaign111_rangevol_features_*.npz, the legacy run_c115_return_skewness_shock_mr_costed_oos.py, and all C113-C450 legacy runners/panels. C114 panel: data/cache/campaign114_..._5m/ (10x315648, WF 12/3/3, ZLB=2016). C115 panel: data/cache/campaign115_..._drawdown_depth_rank_shock_mean_reversion_5m/ (10x315648, WF 12/3/3, ZLB=2016). C116 panel: data/cache/campaign116_price_only_close_only_cross_sectional_close_price_expanding_median_trend_deviation_rank_shock_mean_reversion_5m/ (10x315648, WF 12/3/3, ZLB=2016). C117 panel: data/cache/campaign117_price_only_close_only_cross_sectional_close_price_rolling_range_position_rank_shock_mean_reversion_5m/ (10x315648, WF 12/3/3, ZLB=2016). Do NOT reuse the C116/C117 runner/panel for C118 (different family). legacy_c118 (candlestick wick/body OHLC) and legacy_c117 (return-volume divergence) are frozen legacy lineages; C118 must be distinct from them.