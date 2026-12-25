**Handoff refreshed:** 2026-12-25T23:36:11Z. C1-C94 ALL COMPLETE (RETRACTED / COMPLETE_FORMAL_NEGATIVE). C93 is COMPLETE_FORMAL_NEGATIVE / RETRACTED (full literal 2592-config costed OOS sweep DONE 2026-12-25T22:51:49Z; oos_edge_proven=false; binding cost_slices; 0/0/0 Holm+BH/both; dominant rs_bar_dev share -7.648775855098114; panel preflight ready:true; selftest 86/86 PASSED; all C93 SHAs in research_state/state.yaml). C94 is COMPLETE_FORMAL_NEGATIVE / RETRACTED (full literal 2592-config costed OOS sweep DONE 2026-12-25T23:06:06Z; oos_edge_proven=false; binding cost_slices; 0/0/0 Holm+BH/both; dominant tm_share_dev share -5.323605594728479; panel preflight ready:true; selftest 87/87 PASSED; all C94 SHAs in research_state/state.yaml). **C95 is NEXT and PRE-SPECIFIED below (price_only_cross_sectional_raw_return_signed_fourth_moment_kurtosis_asymmetry_mean_reversion). Bottlenecks cleared: no open C1-C94 bottlenecks; C94 build/selftest/preflight/runner scripts all written and SHA-recorded; C94 panel built (campaign94_cross_sectional_signed_third_moment_asymmetry_5m, 10 shards, 315648 bars, 307186204 total bytes); C94 full literal sweep executed; C94 status/SHAs recorded in research_state/state.yaml. No multiple active sessions; shared board clear. C95 family design is locked in this handoff — the next agent executes the pre-specified build/sweep, no redesign, no smoke substitutions.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)

Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Priority: crypto-market statistical arbitrage research on **real Binance data**; do NOT substitute generic ML, proxy data, or non-crypto work. Fail-closed, real-data-only, costed OOS edge validation. Real 5m perp panel: data/cache/campaign70_tailrisk_5m/ (10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..2025-12-31; n_grid_bars=315648; real_data_only=true, fabricated_data=false; price-only perp_close, volume-free). Deps: numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist (system python3; no .venv). If a fresh container resets them: `python3 -m pip install --break-system-packages numpy pandas scipy pytest pytest-xdist`.

## C94 COMPLETION RECORD (do NOT re-run C94)

- Family: `price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mean_reversion` — Cross-Sectional Raw-Return Signed Third-Moment Asymmetry Mean Reversion (3rd moment: mean of r^3 / |r|^3 by sign; distinct from C93's 2nd-moment semivariance and C90/C91/C92 beta-neutral residual families). 8 signals x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker); B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars. Fade-correct: high positive signed-third-moment-asymmetry scores map to SHORT top / LONG bottom.
- Result: RETRACTED / COMPLETE_FORMAL_NEGATIVE. oos_edge_proven=false; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing; n_survive_holm/bh/both=0/0/0; stability/mde/attribution false. Dominant tm_share_dev share -5.323605594728479; dominant config tm_share_dev L1920 H4 fee0.0004 slip0.0 maker_blend sharpe -0.3630509449473367 pnl_total -0.464230585526109 n_windows_beating_bh 5/8.
- Panel: data/cache/campaign94_cross_sectional_signed_third_moment_asymmetry_5m/ (10 shards, 315648 bars each, 2023-01-01..2025-12-31; 307186204 total bytes, max 31452685; under 400 MB total / 100 MB per shard). Meta SHA 0ca4a9680c741df1ab6b202f15d60214b3573cffc75caa8a97d71f3615eece73; provenance SHA ae7a52912c5d3b043a6de863eb73bd10b392921b0e0c82218f561c7287991018; manifest SHA e7d4d288c3805e98e45a9b40b4ad5ae5681cd85a1073003d09d6afdd3a27f3d1. Per-shard bytes/SHAs are in research_state/state.yaml (c94_shard_bytes / c94_shard_sha256).
- Preflight: `PYTHONPATH=/tmp python3 scripts/preflight_c94.py --json` -> ready:true. Selftest: 87/87 PASSED.
- Sweep: `PYTHONPATH=/tmp python3 scripts/run_c94_signed_third_moment_asymmetry_xsec_oos.py --workers 4` -> full literal 2592, finished 2026-12-25T23:06:06Z, artifact reports/real_price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mr_costed_oos_20261225T230606Z.json (SHA 2cb28f5cbc0246486680534a9e923f01b7aa9ce5c17854604d43b990159b229d), metrics SHA 8dfe474aae45c96cdd319159b0296e53ac4618c7d968018f13681548dbaec787. All report SHAs in research_state/state.yaml (c94_reports_sha256).
- Scripts (all present, SHA-recorded): build_c94_signed_third_moment_asymmetry_features.py (12806d9f635c00efd736e6e860654f71cb3a96837a947621b944d76d8defd15c), c94_signed_third_moment_asymmetry_core.py (ff32f6c2d95be227c9235de44f7bff17e584fbdf74feab28f1f67c8ec94e8747), selftest_c94.py (841e4a97300eb703a62a6547df3c5c0a8c1aa4952696a485264efba26bf4b1c2), preflight_c94.py (cf9f025fca8b1c35173d909357cd371c07facf17a734d0db2364bc89aef25aee), run_c94_signed_third_moment_asymmetry_xsec_oos.py (eb5ac93ba85a26d4d5406bdef225c424b76ace1aa0c794f07735129dd5a282e2).

## INITIAL TASK MESSAGE (next agentic session — C95, 2026-12-25T23:36:11Z; authoritative)

**C1-C94 ALL COMPLETE — do NOT re-run any completed campaign, including C92, C93, and C94.** C94 is COMPLETE_FORMAL_NEGATIVE / RETRACTED with n_trials=2592, full_literal_sweep=true, smoke_only=false, oos_edge_proven=false, binding cost_slices, 0/0/0 Holm+BH/both, dominant tm_share_dev share -5.323605594728479, all_cost_slices_positive=false, beats_bh_rule=false; panel preflight ready:true; selftest 87/87 PASSED; all C94 SHAs in research_state/state.yaml. **C95 is NEXT and PRE-SPECIFIED below.** The next agent must build/verify C95 exactly as pre-specified (no redesign, no smoke substitutions, no --max-bars) and run the full literal sweep. Do not reuse a stale/legacy lineage or a prior C1-C94 result.

**C95 FAMILY PRE-SPEC — price_only_cross_sectional_raw_return_signed_fourth_moment_kurtosis_asymmetry_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C94):**

Mechanic (causal, price-only, volume-free, perp_close only, from data/cache/campaign70_tailrisk_5m/):
- r_i[t] = log(close_i[t]) - log(close_i[t-1]); r[0]=0; real, price-only, volume-free. NO beta, NO market hedge, NO residual (distinct from C90/C91/C92/C93 beta-neutral residual / realized-semivariance families and C94 raw-return signed third-moment).
- For each lookback L in {60,120,240,480,960,1920}, trailing window [t-L+1, t]:
  - up_k4 = mean(r^4 * 1{r > 0}) (upside signed fourth moment / kurtosis tail mass)
  - dn_k4 = mean(|r|^4 * 1{r < 0}) (downside fourth-moment magnitude)
  - if up_k4 + dn_k4 == 0 (all returns zero in window) -> NaN; else finite
  - k4_asym = (up_k4 - dn_k4) / (up_k4 + dn_k4) in [-1,1]
  - k4_ratio = log((up_k4 + eps) / (dn_k4 + eps))
  - k4_share = up_k4^2 / (up_k4^2 + dn_k4^2) in (0,1)
  - k4_bar = (up_k4 - dn_k4) / sqrt(up_k4^2 + dn_k4^2) in [-1,1]
- All four NaN for t<L-1, finite for t>=L-1 (when up_k4+dn_k4>0); no interior/gap NaN.
- Higher positive k4_asym = stronger upside fourth-moment (kurtosis/tail-heaviness) dominance => SHORT top / LONG bottom (fade-correct xsec_positions).
- Per bar: cross-sectional z-score across 10 assets, then causal trailing z over ZLB=2016 bars (168h at 5m). NaN-score bars flat.
- Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed 20261723, per-asset deterministic offsets), preserving each asset's marginal, destroying serial structure.

Grid (exactly 2592 configs, full literal, NO smoke/--max-bars/single-config):
- 4 measures {k4_asym, k4_ratio, k4_share, k4_bar} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials.
- Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker). B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Placebo seed 20261723. eps 1e-12.

Builder/core/runner/selftest/preflight (named scripts/build_c95_signed_fourth_moment_kurtosis_asymmetry_features.py, scripts/c95_signed_fourth_moment_kurtosis_asymmetry_core.py, scripts/run_c95_signed_fourth_moment_kurtosis_asymmetry_xsec_oos.py, scripts/selftest_c95.py, scripts/preflight_c95.py):
- Panel: data/cache/campaign95_cross_sectional_signed_fourth_moment_kurtosis_asymmetry_5m/ derived from campaign70_tailrisk_5m perp_close; 10 shards, 315648 bars each, under 400 MB total / <100 MB per shard; fields index_ms, perp_close, log_price, log_return, k4_asym_L{60,120,240,480,960,1920}, k4_ratio_L*, k4_share_L*, k4_bar_L* (24 measure panels, float32, NaN for t<L-1).
- Preflight `python3 scripts/preflight_c95.py --json` -> ready:true; verifies shard SHAs/sizes, meta flags, warmup NaN (L-1), no interior NaN, fresh recompute match, no legacy markers, scripts present. **MISSING — write it.**
- Selftest `python3 scripts/selftest_c95.py` -> PASS; validation only, never campaign progress. **MISSING — write it.**
- Runner `PYTHONPATH=/tmp python3 scripts/run_c95_signed_fourth_moment_kurtosis_asymmetry_xsec_oos.py --workers 4` -> full literal 2592-config costed OOS sweep; NO --max-bars, NO smoke, NO --no-write, NO single-config. **MISSING — write it.**

Fail-closed rule (pre-stated for C95): `oos_edge_proven=true` IFF executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED. Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND attribution; otherwise formal negative.

Distinctness vs all prior families (must be documented in the runner __doc__ and distinctness section):
- C94: RAW returns signed THIRD-MOMENT asymmetry (mean of r^3 / |r|^3 by sign, 3rd moment) — C95 uses RAW returns signed FOURTH-MOMENT asymmetry (mean of r^4 / |r|^4 by sign, 4th moment / kurtosis tail mass), different functional (4th vs 3rd moment), distinct from C94.
- C93: RAW returns realized-semivariance ASYMMETRY (2nd moment: mean of r^2 by sign) — C95 uses RAW returns signed fourth-moment, no beta, no square root, 4th moment.
- C92: beta-neutral residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity — C95 uses RAW returns signed fourth-moment, no beta, no 2.5-sigma threshold.
- C91: beta-neutral residual FULL up/down vol risk reversal (sqrt of mean squared residual by sign) — C95 uses RAW returns signed fourth-moment, no beta, no square root.
- C90: beta-neutral residual DRAWDOWN depth/duration/trough/asym — C95 uses RAW returns signed fourth-moment, no beta, no drawdown.
- C80/C136 drawdown, C76 residual RETURN, C68 cointegration, C75 detrend, C79 TWAP, C88 serial-correlation/vol-clustering, C89 return-correlation regime, C151 idio vol, C409 beta-adjusted vol/skew, C284 Kalman pairs — none is a raw-return signed-fourth-moment-kurtosis-asymmetry xsec mean-reversion family.
- Legacy C93 Permutation Entropy, C94 SampEn, C95 rank-autocorr (legacy spearman on old 26208-bar panel — NOT this C95), C96 tail-dependence, campaign290 spot panel, legacy_c89_*/legacy_c90_*/legacy_c92_*/legacy_c93_*/legacy_c94_*/legacy_c95_* — NOT C95, do not reuse.

Steps (in order, no skipping):
1. Write scripts/build_c95_signed_fourth_moment_kurtosis_asymmetry_features.py; build the C95 panel from campaign70_tailrisk_5m perp_close; verify panel fields/shards/sizes.
2. Write scripts/c95_signed_fourth_moment_kurtosis_asymmetry_core.py.
3. Write scripts/preflight_c95.py; run --json -> ready:true.
4. Run scripts/selftest_c95.py -> PASS.
5. Write scripts/run_c95_signed_fourth_moment_kurtosis_asymmetry_xsec_oos.py; run --workers 4 (full literal 2592, NO test flags).
6. Record c95_status/SHAs (metrics, artifact, runner/build/selftest/preflight, panel meta/prov/manifest, shard bytes) in research_state/state.yaml; set c95_status=COMPLETE_FORMAL_NEGATIVE and c95_verdict=RETRACTED if fail-closed fails (expected), or RETAINED only if edge rule passes. Update latest_campaign_done:C95, next_campaign:C96, active_campaign:C96 fresh UTC.
7. If C95 cannot be completed, record c95_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, exit with blocker.
commit ONLY if explicitly requested -> EXIT SESSION.

**Do NOT:** re-run C1-C94 or any completed campaign; use the stale campaign290 spot panel or `legacy_c89_*`/`legacy_c90_*`/`legacy_c92_*`/`legacy_c93_*`/`legacy_c94_*`/`legacy_c95_*`; run legacy sample-entropy / permutation-entropy shock runners; use `--max-bars`, smoke configs, `--no-write`, or single-config substitution.

## SESSION EXIT PROTOCOL

AGENTS.md is the single authoritative handoff file; HANDOFF.md is forbidden. commit ONLY if explicitly requested -> EXIT SESSION. If C95 cannot be completed, record c95_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker.
