**Handoff refreshed:** 2026-12-26T01:19:18Z. C1-C97 ALL COMPLETE (C97 COMPLETE_FORMAL_NEGATIVE/RETRACTED, oos_edge_proven=false, binding cost_slices, 0/0/0 Holm+BH/both, fractional moment p=0.5). C98 is NEXT and must be pre-specified (genuinely new distinct family, not C97/legacy) before build+sweep. SAME-RUN RECOVERY resolved: local HEAD da0a500b pushed to origin/main (remote now matches). Preserve all local commits; do not reset. Next agent MUST execute C98 end-to-end (build panel+core+preflight+selftest+runner, full literal 2592 sweep, record SHAs) and must NOT re-run C1-C97. No multiple active sessions; shared board clear.

**Handoff refreshed:** 2026-12-26T00:55:52Z. C1-C96 ALL COMPLETE (RETRACTED / COMPLETE_FORMAL_NEGATIVE). C95/C96 COMPLETE_FORMAL_NEGATIVE (full literal 2592-config costed OOS sweeps DONE; oos_edge_proven=false; binding cost_slices; 0/0/0 Holm+BH/both; dominant k4_ratio_dev -4.563820750872435, fm_ratio_dev -7.005784395065899; panels preflight ready:true; selftest 87/87 PASSED; all SHAs in research_state/state.yaml). **C97 is NEXT and is now PRE-SPECIFIED below (genuinely new distinct family: signed fractional-moment asymmetry at order p=0.5, sub-linear, distinct from C93 2nd / C94 3rd / C95 4th / C96 p=1.5). The next agent MUST execute C97 end-to-end (build panel+core+preflight+selftest+runner, full literal 2592 sweep, record SHAs) and must NOT re-run C1-C96 or reuse any prior family/lineage. No multiple active sessions; shared board clear.** SAME-RUN RECOVERY NOTE (resolved): session 13 persistence cleared; local HEAD == remote origin/main; do not claim persistence until remote SHA matches.**

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)

Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Priority: crypto-market statistical arbitrage research on **real Binance data**; do NOT substitute generic ML, proxy data, or non-crypto work. Fail-closed, real-data-only, costed OOS edge validation. Real 5m perp panel: data/cache/campaign70_tailrisk_5m/ (10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..2025-12-31; n_grid_bars=315648; real_data_only=true, fabricated_data=false; price-only perp_close, volume-free). Deps: numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist (system python3; no .venv). If a fresh container resets them: `python3 -m pip install --break-system-packages numpy pandas scipy pytest pytest-xdist`.

## C94 COMPLETION RECORD (do NOT re-run C94)

- Family: `price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mean_reversion` — Cross-Sectional Raw-Return Signed Third-Moment Asymmetry Mean Reversion (3rd moment: mean of r^3 / |r|^3 by sign; distinct from C93's 2nd-moment semivariance and C90/C91/C92 beta-neutral residual families). 8 signals x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker); B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars. Fade-correct: high positive signed-third-moment-asymmetry scores map to SHORT top / LONG bottom.
- Result: RETRACTED / COMPLETE_FORMAL_NEGATIVE. oos_edge_proven=false; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing; n_survive_holm/bh/both=0/0/0; stability/mde/attribution false. Dominant tm_share_dev share -5.323605594728479; dominant config tm_share_dev L1920 H4 fee0.0004 slip0.0 maker_blend sharpe -0.3630509449473367 pnl_total -0.464230585526109 n_windows_beating_bh 5/8.
- Panel: data/cache/campaign94_cross_sectional_signed_third_moment_asymmetry_5m/ (10 shards, 315648 bars each, 2023-01-01..2025-12-31; 307186204 total bytes, max 31452685; under 400 MB total / 100 MB per shard). Meta SHA 0ca4a9680c741df1ab6b202f15d60214b3573cffc75caa8a97d71f3615eece73; provenance SHA ae7a52912c5d3b043a6de863eb73bd10b392921b0e0c82218f561c7287991018; manifest SHA e7d4d288c3805e98e45a9b40b4ad5ae5681cd85a1073003d09d6afdd3a27f3d1. Per-shard bytes/SHAs are in research_state/state.yaml (c94_shard_bytes / c94_shard_sha256).
- Preflight: `PYTHONPATH=/tmp python3 scripts/preflight_c94.py --json` -> ready:true. Selftest: 87/87 PASSED.
- Sweep: `PYTHONPATH=/tmp python3 scripts/run_c94_signed_third_moment_asymmetry_xsec_oos.py --workers 4` -> full literal 2592, finished 2026-12-25T23:06:06Z, artifact reports/real_price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mr_costed_oos_20261225T230606Z.json (SHA 2cb28f5cbc0246486680534a9e923f01b7aa9ce5c17854604d43b990159b229d), metrics SHA 8dfe474aae45c96cdd319159b0296e53ac4618c7d968018f13681548dbaec787. All report SHAs in research_state/state.yaml (c94_reports_sha256).
- Scripts (all present, SHA-recorded): build_c94_signed_third_moment_asymmetry_features.py (12806d9f635c00efd736e6e860654f71cb3a96837a947621b944d76d8defd15c), c94_signed_third_moment_asymmetry_core.py (ff32f6c2d95be227c9235de44f7bff17e584fbdf74feab28f1f67c8ec94e8747), selftest_c94.py (841e4a97300eb703a62a6547df3c5c0a8c1aa4952696a485264efba26bf4b1c2), preflight_c94.py (cf9f025fca8b1c35173d909357cd371c07facf17a734d0db2364bc89aef25aee), run_c94_signed_third_moment_asymmetry_xsec_oos.py (eb5ac93ba85a26d4d5406bdef225c424b76ace1aa0c794f07735129dd5a282e2).

## C95 COMPLETION RECORD (do NOT re-run C95)

- Family: `price_only_cross_sectional_raw_return_signed_fourth_moment_kurtosis_asymmetry_mean_reversion` — Cross-Sectional Raw-Return Signed Fourth-Moment (Kurtosis) Asymmetry Mean Reversion. Mechanic: for each lookback L in {60,120,240,480,960,1920} and trailing window [t-L+1,t], r_i[t]=log(close_i[t])-log(close_i[t-1]) (r[0]=0, real, price-only, volume-free); up_k4=mean(r^4*1{r>0}); dn_k4=mean(|r|^4*1{r<0}); if up_k4+dn_k4==0 -> NaN else finite; k4_asym=(up_k4-dn_k4)/(up_k4+dn_k4), k4_ratio=log((up_k4+eps)/(dn_k4+eps)), k4_share=up_k4^2/(up_k4^2+dn_k4^2), k4_bar=(up_k4-dn_k4)/sqrt(up_k4^2+dn_k4^2). All four NaN for t<L-1, finite for t>=L-1 when up_k4+dn_k4>0; no interior/gap NaN. Higher positive k4_asym = stronger upside fourth-moment (kurtosis tail) dominance => SHORT top / LONG bottom (fade-correct xsec_positions). Per bar: cross-sectional z across 10 assets, then causal trailing z over ZLB=2016 bars (168h at 5m); NaN-score bars flat. Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed 20261723, per-asset deterministic offsets), preserving each asset's marginal, destroying serial structure. NO beta, NO market hedge, NO residual, NO threshold. FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker); B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Result: RETRACTED / COMPLETE_FORMAL_NEGATIVE. oos_edge_proven=false; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing; n_survive_holm/bh/both=0/0/0; stability/mde/attribution false. Dominant k4_ratio_dev share -4.563820750872435; dominant config k4_ratio_dev L1920 H4 fee0.0004 slip0.0 maker_blend sharpe -0.10011612311188609 pnl_total -0.13716575066054126 n_windows_beating_bh 5/8.
- Panel: data/cache/campaign95_cross_sectional_signed_fourth_moment_kurtosis_asymmetry_5m/ (10 shards, 315648 bars each, 2023-01-01..2025-12-31; 287936424 total bytes, max 29451993; under 400 MB total / 100 MB per shard). Meta SHA 9d03cbfd436b06cacf270af5ea296e6268692d237c4a2fb3fa29af3694833b72; provenance SHA e109afefd4c520b66d4de100ca952b6e634f9f2cbd2dd5fbdde1b9989ea3b16f; manifest SHA d867e5376f0b7c7ff5e766dea09b636b0108b38de86edd2ea159c9bbd1eece66. Per-shard bytes/SHAs in research_state/state.yaml (c95_shard_bytes / c95_shard_sha256).
- Preflight: `python3 scripts/preflight_c95.py --json` -> ready:true, blocked_reasons=[]. Selftest: 87/87 PASSED.
- Sweep: `PYTHONPATH=/tmp python3 scripts/run_c95_signed_fourth_moment_kurtosis_asymmetry_xsec_oos.py --workers 4` -> full literal 2592, finished 2026-12-25T23:44:51Z, artifact reports/real_price_only_cross_sectional_raw_return_signed_fourth_moment_kurtosis_asymmetry_mr_costed_oos_20261225T234451Z.json (SHA 4ea10f1d222627b2f3584063cb119bc14125e4782adc512803070d1aba0385e4), metrics SHA 32fb625e62acd4151bd1afaed41ef54a5d8128a75050c7838a3a7f176449fd97. All report SHAs in research_state/state.yaml (c95_reports_sha256).
- Scripts (all present, SHA-recorded): build_c95_signed_fourth_moment_kurtosis_asymmetry_features.py (b85c136e91e1e64b6b58f20cb7141ffc8d372d6d4ad8e92a9568fd5058b2e00b), c95_signed_fourth_moment_kurtosis_asymmetry_core.py (da7a71e902071d95f0356c8d8e26a6d219a138644f16e19e6a457eb7984824ef), selftest_c95.py (d32a542bf8ef61097e6a99c7634ad91e9194cf574333b75079e25048fce5e856), preflight_c95.py (60e169d6d3e3f9ced47c218a64ed205cc82f23ab3d741ddd881bc55a75221c3a), run_c95_signed_fourth_moment_kurtosis_asymmetry_xsec_oos.py (9a42efb3b3290eaacc4cd637f825660cdc7c617bf273d30d55a8123ee121a693).

## C96 COMPLETION RECORD (do NOT re-run C96)

- Family: `price_only_cross_sectional_raw_return_signed_fractional_moment_asymmetry_mean_reversion` — Cross-Sectional Raw-Return Signed Fractional-Moment Asymmetry Mean Reversion (fractional order p=1.5, between C93's 2nd moment and C94/C95's 3rd/4th integer moments; genuinely new, distinct from C1-C95). Mechanic: r_i[t]=log(close_i[t])-log(close_i[t-1]); r[0]=0; up_fm=mean(|r|^1.5*1{r>0}); dn_fm=mean(|r|^1.5*1{r<0}); fm_asym=(up_fm-dn_fm)/(up_fm+dn_fm); fm_ratio=log((up_fm+eps)/(dn_fm+eps)); fm_share=up_fm^2/(up_fm^2+dn_fm^2); fm_bar=(up_fm-dn_fm)/sqrt(up_fm^2+dn_fm^2). NaN for t<L-1, finite for t>=L-1; no interior/gap NaN. Higher positive fm_asym => SHORT top / LONG bottom (fade-correct xsec_positions). Cross-sectional z, then causal trailing z over ZLB=2016 bars; NaN-score bars flat. Eight DEV signals = 4 measures x {real, iid-permuted-placebo} (seed 20261724). NO beta, NO market hedge, NO residual, NO threshold. FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps; B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Result: RETRACTED / COMPLETE_FORMAL_NEGATIVE. oos_edge_proven=false; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing; n_survive_holm/bh/both=0/0/0; stability/mde/attribution false. Dominant fm_ratio_dev share -7.005784395065899; dominant config fm_ratio_dev L960 H12 fee0.0004 slip0.0 maker_blend sharpe -1.0278883297211305 pnl_total -1.551572003111409 n_windows_beating_bh 4/8.
- Panel: data/cache/campaign96_cross_sectional_signed_fractional_moment_asymmetry_5m/ (10 shards, 315648 bars each, 2023-01-01..2025-12-31; 314661856 total bytes, max 32313857; under 400 MB total / 100 MB per shard). Meta SHA 57f5bace3f3ab603a763972ed7956ca84fe5dd2bc64665f1393439c2c16ab442; provenance SHA 84de4edbd8f150ffb224197f0fea8256f79c821777ed9b43906bd96197db32bf; manifest SHA f47cc3d1385f93bdb53728b6548f62000ca36acd49d92f46a4a277359b71b250. Per-shard bytes/SHAs in research_state/state.yaml (c96_shard_bytes / c96_shard_sha256).
- Preflight: `python3 scripts/preflight_c96.py --json` -> ready:true. Selftest: 87/87 PASSED.
- Sweep: `PYTHONPATH=/tmp python3 scripts/run_c96_signed_fractional_moment_asymmetry_xsec_oos.py --workers 4` -> full literal 2592, finished 2026-12-25T23:54:40Z, artifact reports/campaign96_signed_fractional_moment_asymmetry_oos_sweep_20261225T235440Z.json (SHA 709e21053a6ad1abcce7cfe6229e033bfc693bf2a65ee37038cea2b9011909b9), metrics SHA 9e777383cec0b8db4543d4d5b5c6bbcdb22631b93916701fe7828c00796ae975. All report SHAs in research_state/state.yaml (c96_reports_sha256).
- Scripts (all present, SHA-recorded): build_c96_signed_fractional_moment_asymmetry_features.py (3ff3fb006f033e7a449639ff80f2d418802355a6bed05eb6faf4555e3af4c6c0), c96_signed_fractional_moment_asymmetry_core.py (9f77bb2fce25b27fe22a68f2dc063588a90c0938d225e4c72643bbdc3e7c08bc), selftest_c96.py (b59af25519ae32320e783fcdffbe20bf31e93d5715548317fcb8a6e79264743d), preflight_c96.py (95738c08272a9eab352786b531e86ddfa3bda59066a557797ace7bdf5193c301), run_c96_signed_fractional_moment_asymmetry_xsec_oos.py (899f26204053b8afa1faf41e8436bd73141127e0fcd2d74d4420e6b291112eeb).

## INITIAL TASK MESSAGE (next agentic session — C97, 2026-12-26T00:55:52Z; authoritative)

**C1-C96 ALL COMPLETE — do NOT re-run any completed campaign, including C93, C94, C95, and C96.** C96 is COMPLETE_FORMAL_NEGATIVE / RETRACTED with n_trials=2592, full_literal_sweep=true, smoke_only=false, oos_edge_proven=false, binding cost_slices, 0/0/0 Holm+BH/both, dominant fm_ratio_dev share -7.005784395065899, all_cost_slices_positive=false, beats_bh_rule=false; panel preflight ready:true; selftest 87/87 PASSED; all C96 SHAs in research_state/state.yaml. **C96 EXECUTED — see C96 COMPLETION RECORD above.** C97 is next_campaign/active_campaign and is PRE-SPECIFIED below. The next agent MUST execute C97 end-to-end and must NOT re-run C1-C96 or reuse any prior family/lineage. No multiple active sessions; shared board clear.

**C97 FAMILY PRE-SPEC — price_only_cross_sectional_raw_return_signed_fractional_moment_asymmetry_mean_reversion_p0_5 (GENUINELY NEW, DISTINCT FROM C1-C96):**

Mechanic (causal, price-only, volume-free, perp_close only, from data/cache/campaign70_tailrisk_5m/):
- r_i[t] = log(close_i[t]) - log(close_i[t-1]); r[0]=0; real, price-only, volume-free. NO beta, NO market hedge, NO residual, NO threshold.
- Fractional order p = 0.5 (sub-linear, between 0 and the 1st moment; distinct from C93 2nd / C94 3rd / C95 4th / C96 p=1.5 by functional power).
- For each lookback L in {60,120,240,480,960,1920}, trailing window [t-L+1, t]:
  - up_fm = mean(|r|^0.5 * 1{r > 0}) (upside fractional moment)
  - dn_fm = mean(|r|^0.5 * 1{r < 0}) (downside fractional-moment magnitude)
  - if up_fm + dn_fm == 0 (all returns zero in window) -> NaN; else finite
  - fm_asym = (up_fm - dn_fm) / (up_fm + dn_fm) in [-1,1]
  - fm_ratio = log((up_fm + eps) / (dn_fm + eps))
  - fm_share = up_fm^2 / (up_fm^2 + dn_fm^2) in (0,1)
  - fm_bar = (up_fm - dn_fm) / sqrt(up_fm^2 + dn_fm^2) in [-1,1]
- All four NaN for t<L-1, finite for t>=L-1 (when up_fm+dn_fm>0); no interior/gap NaN.
- Higher positive fm_asym = stronger upside fractional-moment (small-magnitude) dominance => SHORT top / LONG bottom (fade-correct xsec_positions).
- Per bar: cross-sectional z-score across 10 assets, then causal trailing z over ZLB=2016 bars (168h at 5m). NaN-score bars flat.
- Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed 20261725, per-asset deterministic offsets), preserving each asset's marginal, destroying serial structure.

Grid (exactly 2592 configs, full literal, NO smoke/--max-bars/single-config):
- 4 measures {fm_asym, fm_ratio, fm_share, fm_bar} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials.
- Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker). B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Placebo seed 20261725. eps 1e-12. p=0.5.

Builder/core/runner/selftest/preflight (named scripts/build_c97_signed_fractional_moment_asymmetry_p0_5_features.py, scripts/c97_signed_fractional_moment_asymmetry_p0_5_core.py, scripts/run_c97_signed_fractional_moment_asymmetry_p0_5_xsec_oos.py, scripts/selftest_c97.py, scripts/preflight_c97.py):
- Panel: data/cache/campaign97_cross_sectional_signed_fractional_moment_asymmetry_p0_5_5m/ derived from campaign70_tailrisk_5m perp_close; 10 shards, 315648 bars each, under 400 MB total / <100 MB per shard; fields index_ms, perp_close, log_price, log_return, fm_asym_L{60,120,240,480,960,1920}, fm_ratio_L*, fm_share_L*, fm_bar_L* (24 measure panels, float32, NaN for t<L-1).
- Preflight `python3 scripts/preflight_c97.py --json` -> ready:true; verifies shard SHAs/sizes, meta flags, warmup NaN (L-1), no interior NaN, fresh recompute match, no legacy markers, scripts present. MUST write it.
- Selftest `python3 scripts/selftest_c97.py` -> PASS; validation only, never campaign progress. MUST write it.
- Runner `PYTHONPATH=/tmp python3 scripts/run_c97_signed_fractional_moment_asymmetry_p0_5_xsec_oos.py --workers 4` -> full literal 2592-config costed OOS sweep; NO --max-bars, NO smoke, NO --no-write, NO single-config. MUST write it.

Fail-closed rule (pre-stated for C97): `oos_edge_proven=true` IFF executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED. Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND attribution; otherwise formal negative.

Distinctness vs all prior families (must be documented in the runner __doc__ and distinctness section):
- C96: RAW returns signed FRACTIONAL-MOMENT asymmetry (p=1.5) — C97 uses p=0.5 (sub-linear), distinct by power.
- C95: RAW returns signed FOURTH-MOMENT asymmetry (k4) — C97 uses fractional p=0.5, no 4th moment.
- C94: RAW returns signed THIRD-MOMENT asymmetry (3rd moment) — C97 uses fractional p=0.5, no 3rd moment.
- C93: RAW returns realized-semivariance ASYMMETRY (2nd moment) — C97 uses fractional p=0.5, no 2nd moment, no square root.
- C92: beta-neutral residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity — C97 uses RAW returns fractional moment, no beta, no threshold.
- C91: beta-neutral residual FULL up/down vol risk reversal — C97 uses RAW returns fractional moment, no beta, no square root.
- C90: beta-neutral residual DRAWDOWN — C97 uses RAW returns fractional moment, no beta, no drawdown.
- C80/C136 drawdown, C76 residual RETURN, C68 cointegration, C75 detrend, C79 TWAP, C88 serial-correlation/vol-clustering, C89 return-correlation regime, C151 idio vol, C409 beta-adjusted vol/skew, C284 Kalman pairs — none is a raw-return signed fractional-moment-asymmetry xsec mean-reversion family.
- Legacy C93 Permutation Entropy, C94 SampEn, C95 rank-autocorr, C96 tail-dependence, campaign290 spot panel, legacy_c89_*/legacy_c90_*/legacy_c92_*/legacy_c93_*/legacy_c94_*/legacy_c95_*/legacy_c96_tail_dependence — NOT C97, do not reuse.

Steps (in order, no skipping):
1. Write scripts/build_c97_signed_fractional_moment_asymmetry_p0_5_features.py; build the C97 panel from campaign70_tailrisk_5m perp_close; verify panel fields/shards/sizes.
2. Write scripts/c97_signed_fractional_moment_asymmetry_p0_5_core.py.
3. Write scripts/preflight_c97.py; run --json -> ready:true.
4. Run scripts/selftest_c97.py -> PASS.
5. Write scripts/run_c97_signed_fractional_moment_asymmetry_p0_5_xsec_oos.py; run --workers 4 (full literal 2592, NO test flags).
6. Record c97_status/SHAs (metrics, artifact, runner/build/selftest/preflight, panel meta/prov/manifest, shard bytes) in research_state/state.yaml; set c97_status=COMPLETE_FORMAL_NEGATIVE and c97_verdict=RETRACTED if fail-closed fails (expected), or RETAINED only if edge rule passes. Update latest_campaign_done:C97, next_campaign:C98, active_campaign:C98 fresh UTC.
7. If C97 cannot be completed, record c97_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, exit with blocker.
commit ONLY if explicitly requested -> EXIT SESSION.

**Do NOT:** re-run C1-C96 or any completed campaign; use the stale campaign290 spot panel or legacy_*; run legacy sample-entropy / permutation-entropy shock runners; use `--max-bars`, smoke configs, `--no-write`, or single-config substitution.

## SESSION EXIT PROTOCOL

AGENTS.md is the single authoritative handoff file; HANDOFF.md is forbidden. commit ONLY if explicitly requested -> EXIT SESSION. If C97 cannot be completed, record c97_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker.

**C1-C96 ALL COMPLETE — do NOT re-run any completed campaign, including C93, C94, C95, and C96.** C96 is COMPLETE_FORMAL_NEGATIVE / RETRACTED with n_trials=2592, full_literal_sweep=true, smoke_only=false, oos_edge_proven=false, binding cost_slices, 0/0/0 Holm+BH/both, dominant fm_ratio_dev share -7.005784395065899, all_cost_slices_positive=false, beats_bh_rule=false; panel preflight ready:true; selftest 87/87 PASSED; all C96 SHAs in research_state/state.yaml. **C96 EXECUTED — see C96 COMPLETION RECORD above.** C97 is next_campaign/active_campaign but has NO pre-specification yet; the next agent must pre-specify C97 (a genuinely new distinct family, not C96/legacy) before building/sweeping. Do not reuse C96 or any C1-C95/legacy lineage.

**C96 FAMILY PRE-SPEC — price_only_cross_sectional_raw_return_signed_fractional_moment_asymmetry_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C95):**

Mechanic (causal, price-only, volume-free, perp_close only, from data/cache/campaign70_tailrisk_5m/):
- r_i[t] = log(close_i[t]) - log(close_i[t-1]); r[0]=0; real, price-only, volume-free. NO beta, NO market hedge, NO residual, NO threshold.
- Fractional order p = 1.5 (non-integer, between C93's 2nd moment and C94/C95's 3rd/4th integer moments; distinct functional).
- For each lookback L in {60,120,240,480,960,1920}, trailing window [t-L+1, t]:
  - up_fm = mean(|r|^p * 1{r > 0}) (upside fractional moment)
  - dn_fm = mean(|r|^p * 1{r < 0}) (downside fractional-moment magnitude)
  - if up_fm + dn_fm == 0 (all returns zero in window) -> NaN; else finite
  - fm_asym = (up_fm - dn_fm) / (up_fm + dn_fm) in [-1,1]
  - fm_ratio = log((up_fm + eps) / (dn_fm + eps))
  - fm_share = up_fm^2 / (up_fm^2 + dn_fm^2) in (0,1)
  - fm_bar = (up_fm - dn_fm) / sqrt(up_fm^2 + dn_fm^2) in [-1,1]
- All four NaN for t<L-1, finite for t>=L-1 (when up_fm+dn_fm>0); no interior/gap NaN.
- Higher positive fm_asym = stronger upside fractional-moment (tail/asymmetric magnitude) dominance => SHORT top / LONG bottom (fade-correct xsec_positions).
- Per bar: cross-sectional z-score across 10 assets, then causal trailing z over ZLB=2016 bars (168h at 5m). NaN-score bars flat.
- Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed 20261724, per-asset deterministic offsets), preserving each asset's marginal, destroying serial structure.

Grid (exactly 2592 configs, full literal, NO smoke/--max-bars/single-config):
- 4 measures {fm_asym, fm_ratio, fm_share, fm_bar} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials.
- Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker). B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Placebo seed 20261724. eps 1e-12. p=1.5.

Builder/core/runner/selftest/preflight (named scripts/build_c96_signed_fractional_moment_asymmetry_features.py, scripts/c96_signed_fractional_moment_asymmetry_core.py, scripts/run_c96_signed_fractional_moment_asymmetry_xsec_oos.py, scripts/selftest_c96.py, scripts/preflight_c96.py):
- Panel: data/cache/campaign96_cross_sectional_signed_fractional_moment_asymmetry_5m/ derived from campaign70_tailrisk_5m perp_close; 10 shards, 315648 bars each, under 400 MB total / <100 MB per shard; fields index_ms, perp_close, log_price, log_return, fm_asym_L{60,120,240,480,960,1920}, fm_ratio_L*, fm_share_L*, fm_bar_L* (24 measure panels, float32, NaN for t<L-1).
- Preflight `python3 scripts/preflight_c96.py --json` -> ready:true; verifies shard SHAs/sizes, meta flags, warmup NaN (L-1), no interior NaN, fresh recompute match, no legacy markers, scripts present. **MISSING — write it.**
- Selftest `python3 scripts/selftest_c96.py` -> PASS; validation only, never campaign progress. **MISSING — write it.**
- Runner `PYTHONPATH=/tmp python3 scripts/run_c96_signed_fractional_moment_asymmetry_xsec_oos.py --workers 4` -> full literal 2592-config costed OOS sweep; NO --max-bars, NO smoke, NO --no-write, NO single-config. **MISSING — write it.**

Fail-closed rule (pre-stated for C96): `oos_edge_proven=true` IFF executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED. Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND attribution; otherwise formal negative.

Distinctness vs all prior families (must be documented in the runner __doc__ and distinctness section):
- C95: RAW returns signed FOURTH-MOMENT asymmetry (k4; mean of r^4 / |r|^4 by sign, 4th moment / kurtosis tail mass) — C96 uses RAW returns signed FRACTIONAL-MOMENT asymmetry (p=1.5, non-integer power, between 1st and 2nd moment), distinct from C95 by functional (fractional vs integer 4th moment).
- C94: RAW returns signed THIRD-MOMENT asymmetry (3rd moment) — C96 uses fractional p=1.5, no 3rd moment.
- C93: RAW returns realized-semivariance ASYMMETRY (2nd moment) — C96 uses fractional p=1.5, no 2nd moment, no square root.
- C92: beta-neutral residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity — C96 uses RAW returns fractional moment, no beta, no 2.5-sigma threshold.
- C91: beta-neutral residual FULL up/down vol risk reversal (sqrt of mean squared residual by sign) — C96 uses RAW returns fractional moment, no beta, no square root.
- C90: beta-neutral residual DRAWDOWN depth/duration/trough/asym — C96 uses RAW returns fractional moment, no beta, no drawdown.
- C80/C136 drawdown, C76 residual RETURN, C68 cointegration, C75 detrend, C79 TWAP, C88 serial-correlation/vol-clustering, C89 return-correlation regime, C151 idio vol, C409 beta-adjusted vol/skew, C284 Kalman pairs — none is a raw-return signed fractional-moment-asymmetry xsec mean-reversion family.
- Legacy C93 Permutation Entropy, C94 SampEn, C95 rank-autocorr (legacy spearman on old 26208-bar panel), C96 tail-dependence, campaign290 spot panel, legacy_c89_*/legacy_c90_*/legacy_c92_*/legacy_c93_*/legacy_c94_*/legacy_c95_* — NOT C96, do not reuse. (The legacy C96 tail-dependence is a different frozen family; do not reuse it.)

Steps (in order, no skipping):
1. Write scripts/build_c96_signed_fractional_moment_asymmetry_features.py; build the C96 panel from campaign70_tailrisk_5m perp_close; verify panel fields/shards/sizes.
2. Write scripts/c96_signed_fractional_moment_asymmetry_core.py.
3. Write scripts/preflight_c96.py; run --json -> ready:true.
4. Run scripts/selftest_c96.py -> PASS.
5. Write scripts/run_c96_signed_fractional_moment_asymmetry_xsec_oos.py; run --workers 4 (full literal 2592, NO test flags).
6. Record c96_status/SHAs (metrics, artifact, runner/build/selftest/preflight, panel meta/prov/manifest, shard bytes) in research_state/state.yaml; set c96_status=COMPLETE_FORMAL_NEGATIVE and c96_verdict=RETRACTED if fail-closed fails (expected), or RETAINED only if edge rule passes. Update latest_campaign_done:C96, next_campaign:C97, active_campaign:C97 fresh UTC.
7. If C96 cannot be completed, record c96_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, exit with blocker.
commit ONLY if explicitly requested -> EXIT SESSION.

**Do NOT:** re-run C1-C95 or any completed campaign; use the stale campaign290 spot panel or `legacy_c89_*`/`legacy_c90_*`/`legacy_c92_*`/`legacy_c93_*`/`legacy_c94_*`/`legacy_c95_*`/`legacy_c96_tail_dependence`; run legacy sample-entropy / permutation-entropy shock runners; use `--max-bars`, smoke configs, `--no-write`, or single-config substitution.

## SESSION EXIT PROTOCOL

AGENTS.md is the single authoritative handoff file; HANDOFF.md is forbidden. commit ONLY if explicitly requested -> EXIT SESSION. If C96 cannot be completed, record c96_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker.
