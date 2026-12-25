**Handoff refreshed:** 2026-12-25T19:40:31Z. C92 scripts are prebuilt (py_compile OK; selftest 94/94 PASSED); C92 feature panel, full 2592 sweep, metrics/artifact and report SHAs are NOT started; c92_status remains NOT_STARTED until the full literal sweep completes. Bottlenecks removed: the C92 script rebuild is no longer a bottleneck; the remaining mandatory heavy work is panel build + preflight + full literal sweep. **State verified** 2026-12-25T19:40:31Z against research_state/state.yaml (source of truth; PyYAML last duplicate top-level key wins). C1-C91 ALL COMPLETE — C91 is COMPLETE_FORMAL_NEGATIVE / RETRACTED (n_trials=2592, full_literal_sweep=true, 0/0/0 Holm+BH/both, binding cost_slices, dominant rv_bar_dev share -3.637935740486368, metrics SHA f30924194ee498d9e4a60b9f4ccedeb99818e2dce37b7e9379c28f7f5931c4af, artifact SHA 361ba4811532898153150e2e6f78404f1ad329a31ea4aaf1be66641d25612219, all C91 SHAs in state.yaml). C90 is also COMPLETE_FORMAL_NEGATIVE / RETRACTED (n_trials=2592; all C90 SHAs in state.yaml). C1-C89 ALL COMPLETE (RETRACTED / COMPLETE_FORMAL_NEGATIVE, n_trials=2592 each, 0 Holm/BH/both survivors, binding multiple_testing/cost_slices, oos_edge_proven=false). C88 COMPLETE (RETRACTED, edge_proven=false, n_trials=2592, full_literal_sweep=true, metrics SHA 013b93831d2530281229dbf2cb11f693ac951bcd2490c8d4e91bbc6136f87927, artifact SHA 9749740a0bffad5dd4b2336183d9e80ae600e3456deb058c84c3cf63805cd582, runner SHA f3957d713d1e97a12f401e75af8256162e898f58fba0eac61077e4727e82e916, selftest SHA be28462d571b72e8ab124eda0a50e372697ef587fb95867f64301103177efe5d, preflight SHA a7bc118020c9954b4e72db6181a213344370831dcc91a31966025e287fadaad7, build SHA a62eae09bbbcace28f7c3ffbc94fbc66beb51e2bbb36ac32970a6533beadcc7d, core SHA 4edd9075c5f32229ce7dfe16033920621816539702fed71cf2c678648296c08c, finished 2026-12-25T16:12:03Z; all 5 c88_reports_sha256 in state.yaml; preflight READY true; selftest 76/76 PASSED). C89 COMPLETE (RETRACTED / COMPLETE_FORMAL_NEGATIVE, edge_proven=false, n_trials=2592, full_literal_sweep=true, family price_only_cross_sectional_correlation_regime_mean_reversion, metrics SHA ec8ff02c1a7525d3069f2f0b6e8ade56d4865ab60a8b408b037ad3f5f839475d, artifact SHA de44f7dc1cd428e56a3d28d2b4ddf0068ec8932f2f1b5bba1815746dd933be66, runner SHA 120dd55728bde7c979b53a57e40f25069138a52a612e3fa207966753f2b3a23c, selftest SHA 4750211fb27ce226c3945a4330897f5ece32aaa2451bf83b7ad3a99cf75041e3, preflight SHA 161b9457e8ee2259e6ab81b14a7441026677ed1560d5f33c15b02ab1f61efbda, build SHA 0b4e25a58ee086fa0c93e1683992465e0949591ba2f06afed9508907bda1ac80, core SHA fe8f031c927896431302a63cbdca59de9a6c1a9d3415fa803c9fca768b89eb4d, finished 2026-12-25T16:45:46Z; all 5 c89_reports_sha256 in state.yaml; preflight READY true; selftest OK; dominant corr_avg_dev share -3.9204904927033914; 0/0/0 Holm+BH/both survivors). state.yaml top keys synced to latest_campaign_done:C91, next_campaign:C92, active_campaign:C92, oos_edge_proven=false; C90 COMPLETE_FORMAL_NEGATIVE / RETRACTED (n_trials=2592, all C90 SHAs recorded); C91 COMPLETE_FORMAL_NEGATIVE / RETRACTED (sweep DONE 2026-12-25T18:46:57Z; all C91 SHAs in state.yaml). C80-C84 sign audit CLOSED (fade-correct helper short top/long bottom; C80-C84 NOT to be re-run per explicit direction; only C85 re-run sign-fixed at 121309Z). No open bottlenecks; no multiple active sessions; shared board clear.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)

Repo: **cryptoquantstatarbstrats** (crypto quant stat-arb strategies). Priority: crypto-market statistical arbitrage research on **real Binance data**; do NOT substitute generic ML, proxy data, or non-crypto work. Fail-closed, real-data-only, costed OOS edge validation. `oos_edge_proven=false` in every completed campaign so far. Real 5m perp panel: data/cache/campaign70_tailrisk_5m/ (10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..2025-12-31; n_grid_bars=315648; real_data_only=true, fabricated_data=false; price-only perp_close, volume-free). Deps: numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist (system python3; no .venv). If a fresh container resets them: `python3 -m pip install --break-system-packages numpy pandas scipy pytest pytest-xdist`.

## INITIAL TASK MESSAGE (next agentic session — C92, 2026-12-25T19:40:31Z; authoritative, supersedes the C90-titled block above)

**C1-C91 ALL COMPLETE — do NOT re-run any completed campaign.** C91 is COMPLETE_FORMAL_NEGATIVE / RETRACTED (full literal 2592-config costed OOS sweep DONE 2026-12-25T18:46:57Z; oos_edge_proven=false; binding cost_slices; 0/0/0 Holm+BH/both; dominant rv_bar_dev share -3.637935740486368; all C91 SHAs in research_state/state.yaml). C90 and C1-C89 are also COMPLETE_FORMAL_NEGATIVE / RETRACTED. **Next focus is C92**, the next mandatory heavy campaign, fully pre-specified in the C92 PRE-SPECIFICATION section below. **The C92 builder/core/runner/selftest/preflight are ALREADY PRESENT and match the pre-spec** (py_compile OK; selftest 94/94 PASSED); do NOT rebuild them. Verify their SHAs, build the C92 feature panel from data/cache/campaign70_tailrisk_5m/ (10 symbols; 315648 bars; 2023-01-01..2025-12-31; price-only perp_close, volume-free), run `python3 scripts/preflight_c92.py`, then run the **full literal 2592-config costed OOS sweep** with `python3 scripts/run_c92_residual_tail_jump_convexity_xsec_oos.py --workers 4` (NO `--max-bars`, NO smoke configs, NO `--no-write`, NO single-config substitution). A smoke/single-config/--max-bars result is NOT progress and never substitutes for the full literal sweep. If C92 cannot be completed, record c92_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker. Do NOT re-run C88/C89/C90/C91 or any C1-C91 campaign. Do NOT use the stale campaign290 spot panel or `legacy_c89_*`/`legacy_c90_*`/`legacy_c92_*`; `scripts/run_c92_approximate_entropy_shock_mr_costed_oos.py` is legacy non-evidence.

**C92 prebuild status (2026-12-25T19:40:31Z, not evidence):** C92 scripts exist and py_compile OK; selftest 94/94 PASSED. Script SHAs: build a1df5dddae4e1d130515e05ce0ce94e510632b4eb91acfba4c8ad4c86006009b, core 691193e9e790c5fc94e8d9eeb400006b67d743a88f8d3f9125730cbc8cee796e, runner 04d0c6433ebeb6c18ae7deff57d08cb0801dc81db319b633b471d65f24ace082, selftest a514e0cdff6c879a552d79e2ce22de0407ecea0df99ed977105273e4c817b655, preflight 33b9f02326dd99d7f8efa2fa7c1567af528b119a860dcb4fc1e84a0b42f1262b. C92 feature panel, preflight READY, full sweep, metrics/artifact and all report SHAs are NOT yet produced; c92_status remains NOT_STARTED until the full literal sweep completes. The next session must NOT rebuild the scripts; it should verify these SHAs, then build the panel, run preflight/selftest, and execute the full literal 2592 sweep. Record c92_status/SHAs (metrics, artifact, runner/build/selftest/preflight, all report SHAs, panel meta/prov/manifest, shard bytes) in research_state/state.yaml; set c92_status=COMPLETE_FORMAL_NEGATIVE and c92_verdict=RETRACTED if the fail-closed rule fails (expected), or RETAINED only if the full edge rule passes. commit ONLY if explicitly requested -> EXIT SESSION. If C92 cannot be completed, record c92_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker.

**Fail-closed rule (pre-stated):** `oos_edge_proven=true` IFF executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED. Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND attribution; otherwise formal negative. **Fade-correct xsec_positions:** short top / long bottom on positive=above-central-tendency scores; C92's high residual tail/jump-convexity scores must map to SHORT top / LONG bottom.

**Heavy work mandatory:** verify the prebuilt C92 scripts, build the C92 panel/features, run py_compile/selftest/preflight, then run the full literal 2592-config costed OOS sweep on the full 10x315648 5m panel (data/cache/campaign70_tailrisk_5m/, 10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..2025-12-31; price-only perp_close, volume-free) or a derived C92 feature cache built from it. Record c92_status/SHAs in research_state/state.yaml. commit ONLY if explicitly requested -> EXIT SESSION. If C92 cannot be completed, record c92_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker. Do NOT re-run C88/C89/C90 or any C1-C91 campaign. Do NOT use the stale legacy campaign290 spot panel — current C92 must use data/cache/campaign70_tailrisk_5m/ (perp_close, price-only).

## C90 PRE-SPECIFICATION (fixed before coding; not a re-skin)

**Family:** `price_only_beta_neutral_residual_drawdown_depth_duration_shock_mean_reversion` — Cross-Sectional Beta-Neutral Residual Drawdown Depth/Duration Shock Mean Reversion (RDD).

**Hypothesis:** After removing each asset's rolling market-beta exposure, residual drawdown depth/duration/trough/asymmetry shocks are followed by short-term cross-sectional reversion; fading assets with the deepest/longest residual drawdown shocks (short top / long bottom) yields positive net OOS after costs. This is a price-only, causal, volume-free family.

**Causal price-only features:**
- `r_i[t] = log(close_i[t]/close_i[t-1])` from real perp_close; `r_i[0]=0`.
- `m[t] = mean_i(r_i[t])` equal-weight market return.
- `beta_i[t]`: causal trailing OLS beta of `r_i` on `m` over WINDOW=240 bars (20h), expanding min_window=32 before a full window; require finite pairs and `var(m)>0`.
- `e_i[t] = r_i[t] - beta_i[t]*m[t]` (beta-neutral residual return).
- `S_i[t] = sum_{s<=t} e_i[s]` (causal residual log-price level; `S[0]=0`).
- For each lookback `L` in {60,120,240,480,960,1920}, trailing window `[t-L+1,t]`:
  - `scale_i[t,L] = sqrt(mean(e_i[s]^2, s in window))` (RMS; require >0/finite).
  - `peak_S`, `trough_S` = max/min of `S` in the window; `peak_idx` = argmax `S`.
  - `rdd_depth = (peak_S - S_t)/scale` (current drawdown from running peak; higher = deeper).
  - `rdd_dur = (t - peak_idx)/L` (bars underwater / L; higher = longer).
  - `rdd_trough = (peak_S - trough_S)/scale` (worst excursion; higher = deeper).
  - `rdd_asym = ((peak_S - trough_S) - (S_t - trough_S))/scale` (drawdown-heavy vs run-up; higher = more drawdown-heavy).
  - All four are NaN for `t<L-1`; no interior/gap NaN on the gap-free panel.
- Four measures: `rdd_depth`, `rdd_dur`, `rdd_trough`, `rdd_asym`. Higher = stronger residual drawdown shock => SHORT top / LONG bottom.
- Per bar, cross-sectional z across the 10 assets for each measure; then causal trailing z over ZLB=2016 bars (168h at 5m) to form the signal. NaN-score bars are flat.
- **Placebo:** per-asset iid permutation of the finite `e_i` values (deterministic seed 20261711 with per-asset seed offsets), preserving each asset's marginal and warm-up NaN pattern; recompute `S` and all four measures; same cross-sectional/trailing z. Beta/m unchanged (placebo destroys residual serial/vol structure, not market beta).
- **8 DEV signals** = 4 measures x {real, iid-permuted-placebo}. Matched placebo per real signal for attribution.

**Config grid (exactly 2592):** 8 signals x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta window fixed 240; ZLB=2016; FRAC=1/3; WF 12/3/3 by calendar month; cost slices {0,5,10,20,40}bps (fee=slip, taker); B&H on the same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.

**Distinctness (must be stated in the runner/build docstrings):** C80 = raw close-to-running-peak drawdown depth; C136 = raw drawdown duration on spot; C76 = market-model residual RETURN; C68 = cointegration/pairs residual; C75 = linear-detrend residual; C79 = TWAP deviation; C88 = raw serial-correlation/vol-clustering shock; C89 = cross-sectional return-correlation regime; C151 = non-beta idio vol on older spot data; C409 = beta-adjusted residual vol/skew (stale pre-current 1296-config lineage); C284 = Kalman dynamic-hedge-ratio pairs (outside C1-C89, old spot pairs). C90 is beta-neutral residual drawdown depth/duration/trough/asymmetry on the current 10x315648 perp_close panel, 2592 configs, no seasonal dislocation. None is a causal beta-neutral residual drawdown shock.

**Required scripts:** `scripts/build_c90_residual_drawdown_features.py`, `scripts/c90_residual_drawdown_core.py`, `scripts/run_c90_residual_drawdown_xsec_oos.py`, `scripts/selftest_c90.py`, `scripts/preflight_c90.py`. Build a derived C90 feature cache from campaign70 (per-asset shards; real residual returns/placebo residual returns and/or real measure panels; stay under the 400 MB cache budget and 100 MB per-shard GitHub push limit). Verify py_compile/selftest/preflight. Then run the full literal 2592-config sweep with the runner's default full panel (NO `--max-bars`, NO smoke configs, NO `--no-write`, NO single-config substitution). C90 followed this exactly and is COMPLETE_FORMAL_NEGATIVE / RETRACTED with all C90 SHAs recorded (see appended C90 RESULT). C91 next: record c91_status/SHAs the same way; set c91_status=COMPLETE_FORMAL_NEGATIVE and c91_verdict=RETRACTED if the fail-closed rule fails (expected), or RETAINED only if the full edge rule passes. commit ONLY if explicitly requested -> EXIT SESSION.

## CAMPAIGNS STATUS (concise; full SHAs in research_state/state.yaml)

c64-c71_status=COMPLETE_FORMAL_NEGATIVE; c72-c86_status=COMPLETE_FORMAL_NEGATIVE (all RETRACTED, edge_proven=false, n_trials=2592, full_literal_sweep=true, oos_edge_proven=false, binding multiple_testing). c87_status=COMPLETE_FORMAL_NEGATIVE; c87_verdict=RETRACTED / COMPLETE_FORMAL_NEGATIVE; c87_edge_proven=false; c87_n_trials=2592; c87_full_literal_sweep=true; c87_preflight_ok=true; c87_selftest_ok=true; c87_oos_edge_proven=false; c87_binding_constraint=cost_slices; c87_multiple_testing_binding=multiple_testing; c87_all_cost_slices_positive=false; c87_beats_bh=false; c87_any_exposure=true; c87_dominant_signal=ret_range_dev; c87_dominant_share=-1.9471322418670247; c87_n_survive_holm=0; c87_n_survive_bh=0; c87_n_survive_both=0; c87_stability_pass=false; c87_mde_pass=false; c87_attribution_ok=false; c87_metrics_sha256=8a88d52864af7a6a78fa03ccc0d8d2108ae726b6aecca6eb84e21578a2d31090; c87_artifact_sha256=73c7842bf7c6dc7ba0312c5de442636db2fa43e74f4d628361ff4863ff4e7a7e; c87_sweep_script_sha256=1be837b25c2cb002f70deed97495425e934929e05be5c83ceb25adad9ddddb56; c87_sweep_finished_at_utc='2026-12-25T14:51:09Z'; all 5 c87_reports_sha256 in state.yaml; verdict RETRACTED / COMPLETE_FORMAL_NEGATIVE. c88_status=COMPLETE_FORMAL_NEGATIVE; c88_verdict=RETRACTED / COMPLETE_FORMAL_NEGATIVE; c88_edge_proven=false; c88_n_trials=2592; c88_full_literal_sweep=true; c88_preflight_ok=true; c88_selftest_ok=true; c88_oos_edge_proven=false; c88_binding_constraint=cost_slices; c88_multiple_testing_binding=multiple_testing; c88_all_cost_slices_positive=false; c88_beats_bh=false; c88_any_exposure=true; c88_dominant_signal=rsq_ac1_dev; c88_dominant_share=-4.077862640433196; c88_n_survive_holm=0; c88_n_survive_bh=0; c88_n_survive_both=0; c88_stability_pass=false; c88_mde_pass=false; c88_attribution_ok=false; c88_metrics_sha256=013b93831d2530281229dbf2cb11f693ac951bcd2490c8d4e91bbc6136f87927; c88_artifact_sha256=9749740a0bffad5dd4b2336183d9e80ae600e3456deb058c84c3cf63805cd582; c88_sweep_script_sha256=f3957d713d1e97a12f401e75af8256162e898f58fba0eac61077e4727e82e916; c88_sweep_finished_at_utc='2026-12-25T16:12:03Z'; c88_verified_at_utc='2026-12-25T16:12:03Z'; all 5 c88_reports_sha256 in state.yaml; verdict RETRACTED / COMPLETE_FORMAL_NEGATIVE. c89_status=COMPLETE_FORMAL_NEGATIVE; c89_verdict=RETRACTED / COMPLETE_FORMAL_NEGATIVE; c89_edge_proven=false; c89_n_trials=2592; c89_full_literal_sweep=true; c89_preflight_ok=true; c89_selftest_ok=true; c89_oos_edge_proven=false; c89_binding_constraint=cost_slices; c89_multiple_testing_binding=multiple_testing; c89_all_cost_slices_positive=false; c89_beats_bh=false; c89_any_exposure=true; c89_dominant_signal=corr_avg_dev; c89_dominant_share=-3.9204904927033914; c89_n_survive_holm=0; c89_n_survive_bh=0; c89_n_survive_both=0; c89_stability_pass=false; c89_mde_pass=false; c89_attribution_ok=false; c89_metrics_sha256=ec8ff02c1a7525d3069f2f0b6e8ade56d4865ab60a8b408b037ad3f5f839475d; c89_artifact_sha256=de44f7dc1cd428e56a3d28d2b4ddf0068ec8932f2f1b5bba1815746dd933be66; c89_sweep_script_sha256=120dd55728bde7c979b53a57e40f25069138a52a612e3fa207966753f2b3a23c; c89_sweep_finished_at_utc='2026-12-25T16:45:46Z'; c89_verified_at_utc='2026-12-25T16:45:46Z'; all 5 c89_reports_sha256 in state.yaml; verdict RETRACTED / COMPLETE_FORMAL_NEGATIVE. c90: NOT_STARTED (pre-specified in this handoff; no current c90 result keys; legacy_c90_* is NOT evidence). C90 status/SHAs must be recorded only after the full literal 2592-config sweep.

## BOTTLENECK / PARALLEL-SESSION CHECK

Resolved: C89 full 2592-config costed OOS sweep DONE 2026-12-25T16:45:46Z (RETRACTED, edge_proven=false, n_trials=2592) and C90 full 2592-config costed OOS sweep DONE 2026-12-25T17:44:59Z (RETRACTED, edge_proven=false, n_trials=2592, binding cost_slices, 0/0/0); C88/C89/C90 builder/core/runner/selftest/preflight built and verified (preflight READY true, selftest OK, py_compile OK); all C88/C89/C90 SHAs recorded in state.yaml; state.yaml top keys synced to latest_campaign_done:C91 / next_campaign:C92 / active_campaign:C92. C91 full 2592-config sweep DONE 2026-12-25T18:46:57Z (RETRACTED, edge_proven=false, n_trials=2592, binding cost_slices, 0/0/0) with all C91 SHAs recorded; C92 is pre-specified in the appended section and is the next mandatory heavy campaign. No open bottlenecks; no multiple active sessions; shared board clear. Dependencies installed and verified; real panel available. Do not start a C88/C89/C90 re-skin or a smoke test; the pre-registered C92 spec is mandatory. C92 scripts are prebuilt and selftested 94/94, so the next session must not rebuild them—only build the C92 panel, run preflight, and execute the full literal 2592 sweep.

## SESSION EXIT PROTOCOL

C88/C89/C90 status/SHAs recorded in research_state/state.yaml (c88/c89/c90_*, n_trials=2592, full_literal_sweep=true, all reports_sha256). C90 is COMPLETE_FORMAL_NEGATIVE / RETRACTED; C91 is COMPLETE_FORMAL_NEGATIVE / RETRACTED (sweep DONE 2026-12-25T18:46:57Z) with all C91 SHAs recorded. After C91, C92 is next and is pre-specified (scripts prebuilt/selftested 94/94; verify SHAs, do not rebuild); build the C92 panel, run preflight, then execute the full literal 2592 sweep and record c92_status/SHAs; set latest_campaign_done:C92, next_campaign:C93, active_campaign:C93 fresh UTC (or c91_status=COMPLETE_FORMAL_NEGATIVE with the blocker if C91 cannot be completed). yaml verified parsing (PyYAML last duplicate top-level key wins), no c87_/c88_/c89_/c90_/c91_ key duplicated by stale blocks in a way that overrides the current block. commit ONLY if explicitly requested -> EXIT SESSION. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.

## STALE-ARTIFACT WARNING

`data/cache/campaign330_*`–`campaign349_*`, `scripts/run_c330_*`–`run_c349_*`, `data/cache/campaign420_*`–`campaign450_*`, and `scripts/run_c420_*`–`run_c450_*` are pre-current lineage leftovers, NOT in research_state/state.yaml, NOT evidence. Stale legacy c70/c71/c72 quote-volume blocks (renamed `legacy_*`; non-evidence) and stale 2026-12-19 quote-volume c75_*/c76_*/c77_* blocks must not be cited as current results. The `legacy_c82_*` realized-kernel block ... is pre-current lineage, NOT in the current c82_* block, NOT evidence; the current C82 is close-to-low ratio deviation MR and must not be conflated with it. The stale legacy `c84_*` realized skew/kurt block ... is pre-current lineage, NOT evidence; the current C84 is close-to-trailing-midrange ratio deviation MR and must not be conflated with it. Stale 20261220-dated c84/c85 report files in reports/ are pre-current lineage, NOT evidence; current C84 reports are the 20261225T105053Z/T103250Z set. The C85 reports dated 20261225T115944Z were produced by the pre-fix inverted helper (long top/short bottom) and are SUPERSEDED by the 20261225T121309Z sign-fixed set, which is the current C85 evidence; do not cite the 115944Z set. The 20261220 c85_es and c86_dr blocks in research_state/state.yaml are renamed legacy_c85_es_* / legacy_c86_dr_* and are NOT evidence. C80-C84 SIGN AUDIT: the shared xsec_positions helper sets long top/short bottom while C80-C85 specs require fade (short top/long bottom) on positive=above-central-tendency scores (helper locations: scripts/run_c80_mdd_xsec_oos.py:214-238, scripts/run_c81_h2c_xsec_oos.py:219-241, scripts/run_c82_l2c_xsec_oos.py:220-241, scripts/run_c83_ctm_xsec_oos.py:219-238, scripts/run_c84_midrange_xsec_oos.py:222-241, scripts/run_c85_q25_xsec_oos.py:225-241; C85 corrected at 121309Z); C84 metrics are all-negative (mean sharpe -85.041, max -2.625, dominant mr_z_real share -16.884), consistent with momentum rather than the documented MR fade. C80-C84 were NOT re-run per the explicit no-rerun direction; audit/re-run with the corrected fade is an open decision for the next session/human. Stale old-panel blocks run_c87_ret_dispersion_shock_mr_costed_oos.py (legacy_c87_*), run_c88_ret_autocorr_shock_mr_costed_oos.py (legacy_c88_*), run_c89_sign_autocorr_shock_mr_costed_oos.py (legacy_c89_*) use data/cache/campaign290_ohlcv.pkl spot panel (26208 bars) and are NOT evidence; current C87/C88/C89/C90 must use data/cache/campaign70_tailrisk_5m/ (perp_close, price-only, 315648 bars). The current C88 campaign88_autocorr_5m cache is a derived feature cache (312049497 bytes total, max shard 31969273, 400 MB budget) built from campaign70_tailrisk_5m; it is evidence only for C88 and must not be reused as a substitute for a new C89/C90 family. The 2026-12-20 `legacy_c90_*` block (price dispersion entropy shock MR on data/cache/campaign290_ohlcv.pkl, 1296/2592? stale runner scripts/run_c90_price_dispersion_entropy_shock_mr_costed_oos.py, report 20261220T045009Z) is pre-current lineage, NOT evidence, and must not be re-run or conflated with C90. Prior C151 (non-beta idio vol, spot 26208-bar panel) and C409 (beta-adjusted residual vol/skew, stale pre-current 1296-config lineage) and C284 (Kalman dynamic-hedge-ratio pairs, old spot panel) are prior/stale lineage, not C90 evidence; C90 must be distinct from them. The current C89 campaign89_correlation_5m cache is evidence only for C89 and must not be reused as a substitute for a new C90 family.

## C90 RESULT + C91 PRE-SPECIFICATION (2026-12-25T18:50:00Z)

### C90 RESULT — COMPLETE_FORMAL_NEGATIVE / RETRACTED (DONE, no re-run)
Full literal 2592-config costed OOS sweep DONE 2026-12-25T17:44:59Z with
`python3 scripts/run_c90_residual_drawdown_xsec_oos.py --workers 4` (default full
panel; NO --max-bars, NO smoke configs, NO --no-write, NO single-config
substitution). Verdict RETRACTED / COMPLETE_FORMAL_NEGATIVE; oos_edge_proven=
false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing;
any_exposure=true; all_cost_slices_positive=false; beats_bh=false (4/8 WF test
windows); 0/0/0 Holm+BH/both survivors; stability_pass=false; mde_pass=false;
attribution_ok=false; dominant_signal=rdd_dur_dev; dominant_share=
-2.5389118721534767; dominant config rdd_dur_dev/L1920/H4/fee0.0004/slip0/
maker_blend (sharpe 0.0840490808307639, pnl_total 0.14849466828902755,
4/8 windows beating B&H). n_trials=2592; grid shape (8,6,3,3,3,2); 8 WF splits;
10 assets x 315648 bars; 2023-01-01..2025-12-31.
C90 panel: data/cache/campaign90_residual_drawdown_5m/ (10 shards, 272,865,797
bytes total, max 28,114,426; fields index_ms/perp_close/log_price/log_return/
beta/resid_e/resid_e_placebo + 24 rdd_{measure}_L{L} keys; derived from real
campaign70_tailrisk_5m perp_close; real_data_only=true, fabricated_data=false;
under 400MB budget and 100MB/shard push limit). C90 script SHAs:
build 66cda96810a8056170c2ff1891ecfa89b3901a776db8e9c423413291f368a3f8,
core b4a3467944737df16c4e9d32f29b226bd081d63d7f3de7fb185ac448e3e4e2c6,
runner ada09af0df9ec78892a3540539391482f37d27fe213b3f3047cdd2cc318ea8ad,
selftest e4d98a581afc2938a9b5a6678a73e75666c971f4007491b22400f2686df57fba,
preflight 053bae79572d4d03726ed170f58d3a3075b3a8bbd06287146b0c59a63313830c.
C90 metrics SHA bb7224e84aebf3343582f034ab56e0df0f97748ed2b26ed60019c763cb2a389c;
artifact SHA ca47e0b81595adc16eb4a0ac9014881893f26452d1eee483a08f082c58fa496d;
5 report SHAs in state.yaml (oos_sweep 920851dfc70a746fd07daff4c39d84f605ad1c4546122c64dc08e3e41b5e0119,
tradable_edge_registry b4c501b12fedb60e6a608960757a52c3ccb6ba1000ee35e7c48e281f7c33f092,
summary b9429e5595f7da303e2dd09ecc9eb7bc2eef3098811e0d5f0b741cece5f4687e,
verdict 6081d99f4d296862327b692a4271dd501b0640f5af9cbd1551c4c2b2eea7e71c,
binding_constraint 25c351aa88f6e5541ada96fbb6019f0550c99b6c2f34d7363b62a5c771df1108).
preflight READY true (recompute beta/e/placebo max diffs 2.60e-07/1.76e-08/1.76e-08;
measure recompute max abs diff 1.33e-05; NaN patterns exact); selftest 94/94 PASSED;
py_compile OK. C90 disclosed: the pre-registered rdd_asym formula algebraically
equals rdd_depth ((peak-trough)-(S_t-trough))/scale = (peak-S_t)/scale; the four
measure keys were implemented literally, so rdd_asym is a documented exact
duplicate of rdd_depth. This is an identity of the pre-registered formula, not a
substitute family and not a reason to re-run C90.
Do NOT re-run C90 or any C1-C89 campaign. The 2026-12-20 legacy_c90_*
price-dispersion-entropy block (campaign290 spot panel) is pre-current lineage,
NOT evidence, and must not be conflated with current C90.

### C91 PRE-SPECIFICATION (NOT_STARTED; next mandatory heavy campaign)
**Family:** `price_only_beta_neutral_residual_vol_risk_reversal_mean_reversion` —
Cross-Sectional Beta-Neutral Residual Vol Risk-Reversal Mean Reversion.

**Hypothesis:** After removing each asset's rolling market-beta exposure, the
asymmetry between upside and downside residual volatility (vol risk reversal) is
followed by short-term cross-sectional reversion; fading assets with the strongest
positive residual vol risk-reversal (short top / long bottom) yields positive net
OOS after costs. Price-only, causal, volume-free.

**Causal price-only features:**
- r_i[t]=log(close_i[t]/close_i[t-1]); r_i[0]=0.
- m[t]=mean_i(r_i[t]) equal-weight market.
- beta_i[t]: causal trailing OLS beta of r_i on m over WINDOW=240 (20h),
  expanding min_window=32; undefined beta -> 0 (no hedge, e_i=r_i).
- e_i[t]=r_i[t]-beta_i[t]*m[t] (beta-neutral residual return).
- For each L in {60,120,240,480,960,1920}, trailing window [t-L+1,t]:
  up_vol=sqrt(mean(e^2*1{e>0})); dn_vol=sqrt(mean(e^2*1{e<0})); require
  finite and up_vol+dn_vol>0; empty side -> 0.
  rv_asym=(up_vol-dn_vol)/(up_vol+dn_vol) in [-1,1]
  rv_ratio=log((up_vol+eps)/(dn_vol+eps))
  rv_up_share=up_vol^2/(up_vol^2+dn_vol^2) in (0,1)
  rv_bar=(up_vol-dn_vol)/sqrt(up_vol^2+dn_vol^2) in [-1,1]
  Four measures: rv_asym, rv_ratio, rv_up_share, rv_bar. Higher = stronger
  upside residual-vol dominance / risk-reversal shock => SHORT top / LONG bottom.
  NaN for t<L-1; no interior/gap NaN on the gap-free panel.
- Per-bar cross-sectional z, then causal trailing z over ZLB=2016 bars; NaN-score
  bars flat.
- Placebo: per-asset iid permutation of finite e_i (deterministic seed 20261712
  with per-asset offsets), preserving marginal/NaN pattern; recompute up/dn vols
  and all four measures; beta/m unchanged. 8 DEV signals = 4 measures
  x {real, placebo}; matched placebo per real signal for attribution.

**Config grid (exactly 2592):** 8 signals x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta window 240;
ZLB=2016; FRAC=1/3; WF 12/3/3 by calendar month; cost slices {0,5,10,20,40}bps
(fee=slip, taker); B&H on the same WF windows. Single-leg dollar-neutral perp
PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.

**Distinctness (must be stated in the C91 runner/build docstrings):** C80 = raw
close-to-running-peak drawdown depth; C136 = raw drawdown duration on spot;
C76 = market-model residual RETURN; C68 = cointegration/pairs residual;
C75 = linear-detrend residual; C79 = TWAP deviation; C88 = raw
serial-correlation/vol-clustering shock; C89 = cross-sectional return-
correlation regime; C90 = beta-neutral residual DRAWDOWN depth/duration/trough/
asym (level S, not vol); C151 = non-beta idio vol on older spot data; C409 =
beta-adjusted residual vol/skew (stale pre-current 1296-config lineage); C284 =
Kalman dynamic-hedge-ratio pairs (outside C1-C89, old spot pairs). C91 is a
causal BETA-NEUTRAL residual conditional-vol risk-reversal (up vs down residual
vol) on the current 10x315648 perp_close panel, 2592 configs, no seasonal
dislocation. None is a causal beta-neutral residual vol risk-reversal shock.

**Required scripts:** `scripts/build_c91_residual_vol_risk_reversal_features.py`,
`scripts/c91_residual_vol_risk_reversal_core.py`,
`scripts/run_c91_residual_vol_risk_reversal_xsec_oos.py`,
`scripts/selftest_c91.py`, `scripts/preflight_c91.py`. Build a derived C91
feature cache from campaign70 (per-asset shards; real e/placebo e and/or real
measure panels; stay under the 400 MB cache budget and 100 MB per-shard GitHub
push limit). Verify py_compile/selftest/preflight. Then run the full literal
2592-config sweep with the runner's default full panel (NO --max-bars, NO smoke
configs, NO --no-write, NO single-config substitution). Record c91_status/SHAs
(metrics, artifact, runner/build/selftest/preflight, all report SHAs) in
research_state/state.yaml; set c91_status=COMPLETE_FORMAL_NEGATIVE and
c91_verdict=RETRACTED if the fail-closed rule fails (expected), or RETAINED only
if the full edge rule passes. commit ONLY if explicitly requested -> EXIT SESSION.

**C91 status:** COMPLETE_FORMAL_NEGATIVE / RETRACTED (sweep DONE 2026-12-25T18:46:57Z; oos_edge_proven=false; binding cost_slices; 0/0/0; all C91 SHAs in state.yaml).
**C92 status:** SCRIPTS_PRESENT / PANEL_AND_SWEEP_NOT_STARTED (pre-specified in the appended C92 PRE-SPECIFICATION; no current c92 result keys, panel, or sweep evidence; legacy_c92_* is NOT evidence). Do not re-run C88/C89/C90/C91 or any C1-C91 campaign. Do NOT use the stale campaign290 spot panel or legacy_c89_*/legacy_c90_*/legacy_c92_*; the approximate-entropy c92 runner is legacy non-evidence.

## C91 RESULT + C92 PRE-SPECIFICATION (2026-12-25T18:50:00Z; authoritative — supersedes the 17:46 refresh header and the C91 NOT_STARTED line above)

### CURRENT STATUS (supersedes sections above)
C1-C91 ALL COMPLETE. C91 is COMPLETE_FORMAL_NEGATIVE / RETRACTED
(n_trials=2592, full_literal_sweep=true, 0/0/0 Holm+BH/both, binding
cost_slices, dominant rv_bar_dev share -3.637935740486368, oos_edge_proven=
false, any_exposure=true, all_cost_slices_positive=false, beats_bh=false,
stability/mde/attribution false). C92 is the next mandatory heavy campaign and
is fully pre-specified below; its scripts are prebuilt and selftested 94/94, but
the C92 feature panel and full 2592 sweep are NOT started and must be built/run
in full. Bottlenecks removed: the C92 script rebuild is no longer a bottleneck.
Board shows only the main session (busy) with no peer messages; no multiple
active sessions; shared board clear.
All C91 SHAs are recorded in research_state/state.yaml (appended C91 result
block, 2026-12-25T18:50:00Z).

### C91 RESULT — COMPLETE_FORMAL_NEGATIVE / RETRACTED (DONE, no re-run)
Full literal 2592-config costed OOS sweep DONE 2026-12-25T18:46:57Z with
`python3 scripts/run_c91_residual_vol_risk_reversal_xsec_oos.py --workers 4`
(default full panel; NO --max-bars, NO smoke configs, NO --no-write, NO
single-config substitution). Verdict RETRACTED / COMPLETE_FORMAL_NEGATIVE;
oos_edge_proven=false; binding_constraint=cost_slices;
multiple_testing_binding=multiple_testing; any_exposure=true;
all_cost_slices_positive=false; beats_bh=false (5/8 WF test windows for the
dominant config); 0/0/0 Holm+BH/both survivors; stability_pass=false;
mde_pass=false; attribution_ok=false; dominant_signal=rv_bar_dev;
dominant_share=-3.637935740486368; dominant config
rv_bar_dev/L1920/H12/fee0.0004/slip0/maker_blend (sharpe
-0.22686244506628953, pnl_total -0.664159085075572, 5/8 windows beating
B&H). n_trials=2592; grid shape (8,6,3,3,3,2); 8 WF splits; 10 assets x
315648 bars; 2023-01-01..2025-12-31.
C91 panel: data/cache/campaign91_residual_vol_risk_reversal_5m/ (10 shards,
346,893,354 bytes total, max 35,546,744; fields index_ms/perp_close/log_price/
log_return/beta/resid_e/resid_e_placebo + 24 rv_{measure}_L{L} keys; derived
from real campaign70_tailrisk_5m perp_close; real_data_only=true,
fabricated_data=false; under 400MB budget and 100MB/shard push limit). C91
script SHAs: build 80627f08e40676560d9a5d5b6a4fa678baf7954bd0d1fd127f93dda3ef446745,
core ff2c993968feb6dcc2234715ff13edf73e7363997bf5a93b94fc962683ce2400,
runner e67e99ec0a13c2d37bef5a643d648b1c0a208c0ab2836dd9d05a5105bee704ac,
selftest 4e47e449b2a419742acf05b187245887649c2b3894a7880f56a68de7e46cfe68,
preflight 23859c19fe6ac041706354c2bf79e245bc06cdbedc9467a9f3d322e5203e8fe4.
C91 metrics SHA f30924194ee498d9e4a60b9f4ccedeb99818e2dce37b7e9379c28f7f5931c4af;
artifact SHA 361ba4811532898153150e2e6f78404f1ad329a31ea4aaf1be66641d25612219;
5 report SHAs in state.yaml (oos_sweep 537b7012f669d34e9aae4eb60c745ce3f43d5ec78eaf6a520e835249a985cfbe,
tradable_edge_registry d5f31f5394fc9e88d2272acfba973a4bb94a81e5a71d243cd27452f727eb51a3,
summary befc01490c6bf842ccae960a49155a9c6995e7e0b347be6e9b82e8ec95258cf5,
verdict 7f057fff81b9d376abbecc14a4317b13d6c80e0e84ec492bfb9569c295ad6917,
binding_constraint 9a0ece10bd79f5420710e7e39455881c811e463c49986fac3c170a6f2528e922).
preflight READY true (recompute beta/e/placebo max diffs 2.60e-07/1.76e-08/
1.76e-08; measure recompute max abs diff 2.97e-07; NaN patterns exact);
selftest 97/97 PASSED; py_compile OK. C91 has no algebraic measure identity:
rv_asym/rv_ratio/rv_up_share/rv_bar are four distinct transforms of the same
conditional up/down residual-vol split (selftest asserts non-duplication and
the empty-side/all-zero NaN rules).

### C92 PRE-SPECIFICATION (SCRIPTS PREBUILT / PANEL_AND_SWEEP NOT_STARTED; next mandatory heavy campaign)
**Family:** `price_only_beta_neutral_residual_tail_jump_convexity_mean_reversion` —
Cross-Sectional Beta-Neutral Residual Tail/Jump Convexity Mean Reversion.

**Hypothesis:** After removing each asset's rolling market-beta exposure, the
asymmetry between upside and downside residual TAIL/JUMP magnitude (thresholded
extreme-return concentration, 2.5-sigma) is followed by short-term
cross-sectional reversion; fading assets with the strongest positive residual
tail/jump convexity (short top / long bottom) yields positive net OOS after
costs. Price-only, causal, volume-free. Distinct from C91: C91 uses the full
up/down residual-vol split; C92 uses only the 2.5-sigma tail/jump mass, i.e.
tail convexity rather than total conditional vol.

**Causal price-only features:**
- r_i[t]=log(close_i[t]/close_i[t-1]); r_i[0]=0.
- m[t]=mean_i(r_i[t]) equal-weight market.
- beta_i[t]: causal trailing OLS beta of r_i on m over WINDOW=240 (20h),
  expanding min_window=32; undefined beta -> 0 (no hedge, e_i=r_i).
- e_i[t]=r_i[t]-beta_i[t]*m[t] (beta-neutral residual return).
- For each L in {60,120,240,480,960,1920}, trailing window [t-L+1,t]:
  - sigma_i[t,L] = sqrt(mean(e^2)) over the window (RMS; require >0/finite).
  - tail_up = sqrt(mean(e^2 * 1{e > 2.5*sigma})); tail_down = sqrt(mean(e^2 *
    1{e < -2.5*sigma})); empty side -> 0; require finite and
    tail_up+tail_down>0.
  - DEGENERATE FALLBACK (documented, guarantees no interior NaN on the real
    panel): if both tail sums are zero, set tail_up/tail_down to the full
    up/dn residual vols (sqrt(mean(e^2*1{e>0}))/sqrt(mean(e^2*1{e<0}))); if
    sigma<=0 or all e are zero in the window -> NaN. On the real 10x315648
    panel the fallback is expected to be rare/never; the runner/preflight must
    report the fallback count per asset/lookback.
  - rj_asym=(tail_up-tail_down)/(tail_up+tail_down) in [-1,1]
  - rj_ratio=log((tail_up+eps)/(tail_down+eps))
  - rj_share=tail_up^2/(tail_up^2+tail_down^2) in (0,1)
  - rj_bar=(tail_up-tail_down)/sqrt(tail_up^2+tail_down^2) in [-1,1]
  Four measures: rj_asym, rj_ratio, rj_share, rj_bar. Higher = stronger
  positive residual tail/jump convexity / risk-reversal shock => SHORT top /
  LONG bottom. NaN for t<L-1; no interior/gap NaN on the gap-free panel
  (fallback ensures this).
- Per-bar cross-sectional z across the 10 assets for each measure; then causal
  trailing z over ZLB=2016 bars (168h at 5m) to form the signal. NaN-score
  bars are flat.
- **Placebo:** per-asset iid permutation of the finite e_i (deterministic seed
  20261713 with per-asset seed offsets), preserving each asset's marginal and
  warm-up NaN pattern; recompute sigma/tails/fallback and all four measures;
  beta/m unchanged. 8 DEV signals = 4 measures x {real, iid-permuted-placebo}.
  Matched placebo per real signal for attribution.

**Config grid (exactly 2592):** 8 signals x 6 lookbacks {60,120,240,480,960,1920}
x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips
{0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta window
240; ZLB=2016; FRAC=1/3; WF 12/3/3 by calendar month; cost slices
{0,5,10,20,40}bps (fee=slip, taker); B&H on the same WF windows. Single-leg
dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1,
rebalanced every H bars.

**Distinctness (must be stated in the C92 runner/build docstrings):** C80 =
raw close-to-running-peak drawdown depth; C136 = raw drawdown duration on spot;
C76 = market-model residual RETURN; C68 = cointegration/pairs residual; C75 =
linear-detrend residual; C79 = TWAP deviation; C88 = raw
serial-correlation/vol-clustering shock; C89 = cross-sectional return-
correlation regime; C90 = beta-neutral residual DRAWDOWN depth/duration/trough/
asym (level S, not vol); C91 = beta-neutral residual FULL up/down vol risk
reversal; C151 = non-beta idio vol on older spot data; C409 = beta-adjusted
residual vol/skew (stale pre-current 1296-config lineage); C284 = Kalman
dynamic-hedge-ratio pairs (outside C1-C89, old spot pairs). C92 is a causal
BETA-NEUTRAL residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity (up vs down
extreme-return mass) on the current 10x315648 perp_close panel, 2592 configs,
no seasonal dislocation. None is a causal beta-neutral residual tail/jump
convexity shock.

**Required scripts:** `scripts/build_c92_residual_tail_jump_convexity_features.py`,
`scripts/c92_residual_tail_jump_convexity_core.py`,
`scripts/run_c92_residual_tail_jump_convexity_xsec_oos.py`,
`scripts/selftest_c92.py`, `scripts/preflight_c92.py`. Build a derived C92
feature cache from campaign70 (per-asset shards; real e/placebo e and/or real
measure panels; stay under the 400 MB cache budget and 100 MB per-shard GitHub
push limit). Verify py_compile/selftest/preflight. Then run the full literal
2592-config sweep with the runner's default full panel (NO --max-bars, NO smoke
configs, NO --no-write, NO single-config substitution). Record c92_status/SHAs
(metrics, artifact, runner/build/selftest/preflight, all report SHAs, panel
meta/prov/manifest, shard bytes) in research_state/state.yaml; set
c92_status=COMPLETE_FORMAL_NEGATIVE and c92_verdict=RETRACTED if the
fail-closed rule fails (expected), or RETAINED only if the full edge rule
passes. commit ONLY if explicitly requested -> EXIT SESSION.

**C92 status:** SCRIPTS_PRESENT / PANEL_AND_SWEEP_NOT_STARTED (pre-specified;
no current c92 result keys, panel, or sweep evidence; legacy_c92_* is NOT
evidence). Do not re-run C1-C91 or any completed campaign. Do NOT use the stale
campaign290 spot panel or legacy_c89_*/legacy_c90_*; the approximate-entropy
c92 runner is legacy non-evidence.

### INITIAL TASK MESSAGE (next agentic session — C92, 2026-12-25T19:40:31Z; authoritative top block above)

**C1-C91 ALL COMPLETE — do NOT re-run any completed campaign.** C91 is
COMPLETE_FORMAL_NEGATIVE / RETRACTED (full literal 2592-config costed OOS sweep
DONE 2026-12-25T18:46:57Z; oos_edge_proven=false; binding cost_slices;
0/0/0 Holm+BH/both; dominant rv_bar_dev share -3.637935740486368; all C91
SHAs in research_state/state.yaml). C90/C1-C89 are also COMPLETE_FORMAL_NEGATIVE
/ RETRACTED. **Next focus is C92**, a genuinely new price-only stat-arb family
distinct from C1-C91, fully pre-specified in the C92 PRE-SPECIFICATION section
above. The C92 builder/core/runner/selftest/preflight are ALREADY PRESENT and
match the pre-spec (py_compile OK; selftest 94/94 PASSED); do NOT rebuild them.
Verify their SHAs, build the C92 feature panel from data/cache/campaign70_tailrisk_5m/,
run `python3 scripts/preflight_c92.py`, then run the **full literal 2592-config
costed OOS sweep** with
`python3 scripts/run_c92_residual_tail_jump_convexity_xsec_oos.py --workers 4`
(NO `--max-bars`, NO smoke configs, NO `--no-write`, NO single-config substitution).
A smoke/single-config/--max-bars result is NOT progress and never substitutes for
the full literal sweep. If C92 cannot be completed, record
c92_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the
blocker. Do NOT re-run C88/C89/C90/C91 or any C1-C91 campaign. Do NOT use the
stale campaign290 spot panel or `legacy_c89_*`/`legacy_c90_*`/`legacy_c92_*`;
`scripts/run_c92_approximate_entropy_shock_mr_costed_oos.py` is legacy non-evidence.

**Fail-closed rule (pre-stated):** `oos_edge_proven=true` IFF executed
exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the
same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED.
Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND
attribution; otherwise formal negative. **Fade-correct xsec_positions:** short
top / long bottom on positive=above-central-tendency scores; C92's high residual
tail/jump-convexity scores must map to SHORT top / LONG bottom.

**Heavy work mandatory:** verify the prebuilt C92 builder/panel/features/runner/
selftest/preflight (SHAs in the top block), build the C92 panel/features, run
py_compile/selftest/preflight, then run the full literal 2592-config costed OOS
sweep. Use the real 10x315648 5m panel
(data/cache/campaign70_tailrisk_5m/, 10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/
BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..
2025-12-31; price-only perp_close, volume-free) or a derived C92 feature cache
built from it. Record c92_status/SHAs (metrics, artifact, runner/build/
selftest/preflight, all report SHAs, panel meta/prov/manifest, shard bytes) in
research_state/state.yaml; set c92_status=COMPLETE_FORMAL_NEGATIVE and
c92_verdict=RETRACTED if the fail-closed rule fails (expected), or RETAINED
only if the full edge rule passes. commit ONLY if explicitly requested -> EXIT
SESSION. If C92 cannot be completed, record c92_status=COMPLETE_FORMAL_NEGATIVE,
do not claim completion, and exit with the blocker. Do NOT re-run C88/C89/C90 or
any C1-C91 campaign. Do NOT use the stale legacy campaign290 spot panel —
current C92 must use data/cache/campaign70_tailrisk_5m/ (perp_close, price-only).
