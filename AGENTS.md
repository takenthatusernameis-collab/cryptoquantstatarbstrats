**Handoff refreshed:** 2026-12-27T00:22:09Z. C1-C116 ALL COMPLETE (frozen, COMPLETE_FORMAL_NEGATIVE/RETRACTED, oos_edge_proven=false). C116 FULL LITERAL 2592-CONFIG COSTED OOS SWEEP DONE 2026-12-26T23:05:20Z on real 10x315648 campaign70 panel: RETRACTED, binding cost_slices, 0/0/0 Holm+BH/both, dominant expmed_dev_raw_dev L240 H4 fee4bps slip0 maker_blend sharpe 0.10190617760301997 pnl 0.489928406526673, 4/8 windows beat B&H. C116 panel/tools on disk (uncommitted): scripts/build_c116_expanding_median_trend_deviation_features.py, c116_expanding_median_trend_deviation_core.py, preflight_c116.py, selftest_c116.py, run_c116_expanding_median_trend_deviation_xsec_oos.py; panel data/cache/campaign116_price_only_close_only_cross_sectional_close_price_expanding_median_trend_deviation_rank_shock_mean_reversion_5m/ (10 shards x 315648, real_data_only=true, fabricated_data=false, meta/provenance/manifest); metrics npz, 5 reports, artifact. numpy/pandas/scipy/PyYAML/scikit-learn/statsmodels/pyarrow/pytest provisioned. Do NOT re-run C1-C116. state.yaml top-level pointers: latest_campaign_done:C116, next_campaign:C117, active_campaign:C117, oos_edge_proven:false. Next focus: C117.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)
Binding objective: genuine out-of-sample stat-arb edge on real Binance 5m USDT-M perp data. C117 must be a NEW price-only close-only cross-sectional family, GENUINELY DISTINCT from C116 (expanding-median trend deviation), C115 (drawdown depth), C114 (trailing OLS linear-trend deviation), C113 (trailing-mean spread), C112 (trailing-mean level reversion), C111 (first-moment gain/loss asymmetry), C109 (vol dispersion), C110 (variance ratio), C108 (overnight/intraday divergence), C107 (magnitude-conditioned sign reversal), C106 (sign-transition share), C98 (median/MAD deviation), C93-C97 (return moments), and all legacy lineages.

## INITIAL TASK (refreshed 2026-12-26T23:55:00Z; C116 COMPLETE_FORMAL_NEGATIVE -> C117 BUILD DONE -> RUN FULL 2592 SWEEP)
C117 PRE-SPECIFICATION RECORDED (research_state/state.yaml): c117_pre_specified=true, family
price_only_close_only_cross_sectional_close_price_rolling_range_position_shock_mean_reversion,
mechanic = causal price-only close-only close-price rolling range-position: p_i[t]=log(close_i[t])
from perp_close only (NO OHLC/volume); over causal trailing lookback L in {60,120,240,480,960,1920},
window [t-L+1,t]: hi=max(p), lo=min(p), rng=hi-lo+eps, pos=(p-lo)/rng in [0,1] (0=at rolling low,
1=at rolling high; NaN t<L-1, finite t>=L-1, no interior/gap NaN). Four measures: pos_level=pos;
pos_dev=pos - trailing mean of pos over L; pos_hi=1-pos; pos_lo=pos. Higher measure => fade extremity
(SHORT top tercile / LONG bottom tercile, dollar-neutral). Per bar: cross-sectional z across 10 assets,
then causal trailing z over ZLB=2016 bars; NaN-score bars flat. Eight DEV signals = 4 measures x
{real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite p_i (seed 20261741,
per-asset offsets), preserving marginal/NaN pattern and destroying serial/range-position structure.
Grid: 4 measures x {dev,placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x
3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}
= 2592 trials; 5 cost slices {0,5,10,20,40}bps; WF 12/3/3 by calendar month; FRAC=1/3; no inner W;
placebo seed 20261741; eps 1e-12; raw log-price close only (no beta/residual). Fade short-top/long-bottom
when oir_z>=ENTRY_Z=1.0, flip when <=-ENTRY_Z, else flat; score=gate_strength*sign*rank_z,
gate_strength=max(|oir_z|-ENTRY_Z,0), sign=-1 on +gate; single-leg dollar-neutral perp PnL; costs on
turnover; positions shifted t->t+1. Distinctness recorded vs C116/C115/C114/C113/C112/C111/C109/C110/C108/C107/C106/C98/C93-C97
and all legacy lineages. No OOS result produced before this pre-specification.

STEP 1 (PRE-SPECIFY): DONE — c117_pre_specified=true recorded in research_state/state.yaml BEFORE any OOS result.

STEP 2 (BUILD five-file toolset): DONE — scripts/build_c117_rolling_range_position_features.py,
c117_rolling_range_position_core.py, preflight_c117.py, selftest_c117.py,
run_c117_rolling_range_position_xsec_oos.py all written; py_compile OK; derived panel built
(10 shards x 315648 bars, real_data_only=true, fabricated_data=false, meta/provenance/manifest)
from campaign70_tailrisk_5m perp_close only; preflight_c117.py ready:true (blocked_reasons=[]);
selftest_c117.py 87/87 PASSED. C117 panel/tools on disk (uncommitted — no explicit commit request).

STEP 3 (RUN full literal 2592-config costed OOS sweep): IN PROGRESS —
python3 scripts/run_c117_rolling_range_position_xsec_oos.py (WF 12/3/3; cost slices {0,5,10,20,40}bps;
FRAC=1/3; ZLB=2016; ENTRY_Z=1.0; eps 1e-12). Sweep launched in background; monitor to completion;
results on disk. NO smoke/--max-bars/--no-write/single-config — a smoke or single-config result is
NOT progress and never substitutes for the full literal sweep.

4. APPLY fail-closed edge rule: oos_edge_proven=true IFF exposure>0 AND all cost slices OOS net>0
   AND beats B&H; else COMPLETE_FORMAL_NEGATIVE/RETRACTED (0/0/0 Holm+BH/both).

5. Record SHAs (metrics, artifact, runner, build, core, selftest, preflight, 5 reports, shards,
   meta/prov/manifest) + finished_at_utc/verified_at_utc in research_state/state.yaml; set
   latest_campaign_done:C117, next_campaign:C118, oos_edge_proven per rule, active_campaign:C118.

6. Refresh AGENTS.md header + INITIAL TASK with fresh UTC; verify state.yaml parses (PyYAML
   last-duplicate-wins; quote scalars with colon-space); commit ONLY if explicitly requested ->
   EXIT SESSION. If C117 cannot complete, record c117_status=COMPLETE_FORMAL_NEGATIVE and exit
   with blocker.

## LEGACY ARTIFACTS (do not reuse for C117)
All C1-C116 frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED. Do NOT reuse: legacy_c112_*, C111 range-vol (campaign290_ohlcv.pkl 10x26208, WF 720/168/168), scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_legacy_c111_rangevol_dev_shock_mr_costed_oos.py, scripts/run_c108_oird_shock_mr_costed_oos.py, scripts/run_c110_market_model_residual_shock_mr_costed_oos.py, scripts/run_c98_close_within_range_*.py, data/cache/_ckpt_c98_close_within_range_*, data/cache/campaign111_rangevol_features_*.npz, the legacy run_c115_return_skewness_shock_mr_costed_oos.py, and all C113-C450 legacy runners/panels. C114 panel: data/cache/campaign114_..._5m/ (10x315648, WF 12/3/3, ZLB=2016). C115 panel: data/cache/campaign115_..._drawdown_depth_rank_shock_mean_reversion_5m/ (10x315648, WF 12/3/3, ZLB=2016). C116 panel: data/cache/campaign116_price_only_close_only_cross_sectional_close_price_expanding_median_trend_deviation_rank_shock_mean_reversion_5m/ (10x315648, WF 12/3/3, ZLB=2016). Do NOT reuse the C116 runner/panel for C117 (different family).
