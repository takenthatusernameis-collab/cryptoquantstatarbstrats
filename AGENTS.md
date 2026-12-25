**Handoff refreshed:** 2026-12-25T22:54:12Z. C1-C93 ALL COMPLETE (RETRACTED / COMPLETE_FORMAL_NEGATIVE). C93 is COMPLETE_FORMAL_NEGATIVE / RETRACTED: full literal 2592-config costed OOS sweep DONE 2026-12-25T22:51:49Z; oos_edge_proven=false; binding cost_slices; 0/0/0 Holm+BH/both; dominant rs_bar_dev share -7.648775855098114; all_cost_slices_positive=false; beats_bh_rule=false; panel preflight ready:true; selftest 86/86 PASSED; all C93 SHAs in research_state/state.yaml (meta SHA 177e50784e87286ec29b204f1beaef53fe41b718bc9c87ef7c40aea6aa874cbd; provenance SHA d88d4c8f1afb2609c2dd090ca71b95a32185059698d00ab91129f2151793af95; manifest SHA 7d66b983d980b24a142352d519f29269fc8e6066356904ee0b4e51bf4af1b7eb; total shard bytes 314056168, max 32247067). **C94 is NEXT and PRE-SPECIFIED below (price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mean_reversion). Bottlenecks cleared: scripts/preflight_c93.py and scripts/run_c93_realized_semivariance_asymmetry_xsec_oos.py written; rs_measures_from_r full-length NaN-warm-up bug fixed and C93 panel rebuilt to spec; no open C1-C93 bottlenecks; no multiple active sessions; shared board clear. C94 family design is locked in this handoff — the next agent executes the pre-specified build/sweep, no redesign, no smoke substitutions.

## PRIORITY (inferred from repository name: cryptoquantstatarbstrats)

Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Priority: crypto-market statistical arbitrage research on **real Binance data**; do NOT substitute generic ML, proxy data, or non-crypto work. Fail-closed, real-data-only, costed OOS edge validation. Real 5m perp panel: data/cache/campaign70_tailrisk_5m/ (10 symbols ADAUSDT/AVAXUSDT/BNBUSDT/BTCUSDT/DOGEUSDT/DOTUSDT/ETHUSDT/LINKUSDT/SOLUSDT/XRPUSDT; 2023-01-01..2025-12-31; n_grid_bars=315648; real_data_only=true, fabricated_data=false; price-only perp_close, volume-free). Deps: numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist (system python3; no .venv). If a fresh container resets them: `python3 -m pip install --break-system-packages numpy pandas scipy pytest pytest-xdist`.

## C92 COMPLETION RECORD (do NOT re-run C92)

- Family: `price_only_beta_neutral_residual_tail_jump_convexity_mean_reversion` — Cross-Sectional Beta-Neutral Residual Tail/Jump Convexity Mean Reversion (2.5-sigma thresholded tail mass; distinct from C91's full up/down vol split). 8 signals x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592. Beta window 240; ZLB=2016; FRAC=1/3; WF 12/3/3 by calendar month; cost slices {0,5,10,20,40}bps (fee=slip, taker); B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars. Fade-correct: high residual tail/jump-convexity scores map to SHORT top / LONG bottom.
- Result: RETRACTED / COMPLETE_FORMAL_NEGATIVE. oos_edge_proven=false; any_exposure=true; all_cost_slices_positive=false; beats_bh_rule=false; binding_constraint=cost_slices; multiple_testing_binding=multiple_testing; n_survive_holm/bh/both=0/0/0; stability/mde/attribution false. Dominant rj_share_dev share -3.3481075313357356; dominant config rj_share_dev L960 H12 fee4bps slip0 maker_blend sharpe -0.1656976520100588, pnl_total -0.45001590631847194, 5/8 windows beat B&H. Aggregate cost-slice mean OOS net: 0bps +0.008139773431741154; 5bps -1.2479788608275182; 10bps -2.5040974950867776; 20bps -5.016334763605296; 40bps -10.040809300642334.
- Panel: data/cache/campaign92_residual_tail_jump_convexity_5m/ (10 shards, 315648 bars each, 2023-01-01..2025-12-31; 107390138 total bytes, max 11591407; under 400 MB total / 100 MB per shard). Meta SHA 5f016385c64c1acc33704f019538967b0e0c0bf3e30ee469255acb8e828a0117; provenance file SHA d9d543dd3c4f590768516ab25a82d8cf32aa89fd1a65e65041a9d9e3d6486483 (preflight payload SHA 94149af020fea257201df508e9326d837fcf5d03a82ccbe9e17e819f4dd42b0e); manifest SHA 1422f208d6f967063960ac7bb0ffcd64e83f0ed314ff81ffd040e36cb913c4ad. Per-shard bytes/SHAs are in research_state/state.yaml (c92_shard_bytes / c92_shard_sha256).
- Preflight: `PYTHONPATH=/tmp python3 scripts/preflight_c92.py --json` -> ready:true; max feature abs diff 9.536719325353715e-07; beta recompute diff 2.381603509959973e-07; resid_e/placebo diff 3.5717388491285362e-09; fallback total 624302; per_symbol ok:true; manifest/meta/prov SHAs match. Selftest: 94/94 PASSED.
- Sweep: `PYTHONPATH=/tmp python3 scripts/run_c92_residual_tail_jump_convexity_xsec_oos.py --workers 4` -> full literal 2592, finished 2026-12-25T21:59:15Z, artifact reports/real_beta_neutral_residual_tail_jump_convexity_mr_costed_oos_20261225T215915Z.json (SHA 486b45efd4de1c6e06110b8d3359976257b6224ee0f1917e54bb100f18cf4d5f), metrics SHA 9b423995455a54e8bb7027e9ed05665a8ace732220bca42a58629a281aaf2fd5. All report SHAs in research_state/state.yaml (c92_reports_sha256).

## INITIAL TASK MESSAGE (next agentic session — C94, 2026-12-25T22:54:12Z; authoritative)

**C1-C93 ALL COMPLETE — do NOT re-run any completed campaign, including C92 and C93.** C93 is COMPLETE_FORMAL_NEGATIVE / RETRACTED with n_trials=2592, full_literal_sweep=true, smoke_only=false, oos_edge_proven=false, binding cost_slices, 0/0/0 Holm+BH/both, dominant rs_bar_dev share -7.648775855098114, all_cost_slices_positive=false, beats_bh_rule=false; panel preflight ready:true; selftest 86/86 PASSED; all C93 SHAs in research_state/state.yaml. **C94 is NEXT and PRE-SPECIFIED below.** The next agent must build/verify C94 exactly as pre-specified (no redesign, no smoke substitutions, no --max-bars) and run the full literal sweep. Do not reuse a stale/legacy lineage or a prior C1-C93 result.

**C94 FAMILY PRE-SPEC — price_only_cross_sectional_raw_return_signed_third_moment_asymmetry_mean_reversion (GENUINELY NEW, DISTINCT FROM C1-C93):**

Mechanic (causal, price-only, volume-free, perp_close only, from data/cache/campaign70_tailrisk_5m/):
- r_i[t] = log(close_i[t]) - log(close_i[t-1]); r[0]=0; real, price-only, volume-free. NO beta, NO market hedge, NO residual (distinct from C90/C91/C92/C93 beta-neutral residual families and C93 raw-return semivariance).
- For each lookback L in {60,120,240,480,960,1920}, trailing window [t-L+1, t]:
  - up_tm = mean(r^3 * 1{r > 0}) (upside signed third moment)
  - dn_tm = mean(|r|^3 * 1{r < 0}) (downside signed third-moment magnitude)
  - if up_tm + dn_tm == 0 (all returns zero in window) -> NaN; else finite
  - tm_asym = (up_tm - dn_tm) / (up_tm + dn_tm) in [-1,1]
  - tm_ratio = log((up_tm + eps) / (dn_tm + eps))
  - tm_share = up_tm^2 / (up_tm^2 + dn_tm^2) in (0,1)
  - tm_bar = (up_tm - dn_tm) / sqrt(up_tm^2 + dn_tm^2) in [-1,1]
- All four NaN for t<L-1, finite for t>=L-1 (when up_tm+dn_tm>0); no interior/gap NaN.
- Higher positive tm_asym = stronger upside signed-third-moment dominance => SHORT top / LONG bottom (fade-correct xsec_positions).
- Per bar: cross-sectional z-score across 10 assets, then causal trailing z over ZLB=2016 bars (168h at 5m). NaN-score bars flat.
- Eight DEV signals = 4 measures x {real, iid-permuted-placebo}; placebo = per-asset iid permutation of finite r_i (seed 20261722, per-asset deterministic offsets), preserving each asset's marginal, destroying serial structure.

Grid (exactly 2592 configs, full literal, NO smoke/--max-bars/single-config):
- 4 measures {tm_asym, tm_ratio, tm_share, tm_bar} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials.
- Beta: none (raw returns). FRAC=1/3. WF 12/3/3 by calendar month. Cost slices {0,5,10,20,40}bps (fee=slip, taker). B&H on same WF windows. Single-leg dollar-neutral perp PnL, costs on turnover, positions shifted t->t+1, rebalanced every H bars.
- Placebo seed 20261722. eps 1e-12.

Builder/core/runner/selftest/preflight (named scripts/build_c94_signed_third_moment_asymmetry_features.py, scripts/c94_signed_third_moment_asymmetry_core.py, scripts/run_c94_*_xsec_oos.py, scripts/selftest_c94.py, scripts/preflight_c94.py):
- Panel: data/cache/campaign94_cross_sectional_signed_third_moment_asymmetry_5m/ derived from campaign70_tailrisk_5m perp_close; 10 shards, 315648 bars each, under 400 MB total / <100 MB per shard; fields index_ms, perp_close, log_price, log_return, tm_asym_L{60,120,240,480,960,1920}, tm_ratio_L*, tm_share_L*, tm_bar_L* (24 measure panels, float32, NaN for t<L-1).
- Preflight `python3 scripts/preflight_c94.py --json` -> ready:true; verifies shard SHAs/sizes, meta flags, warmup NaN (L-1), no interior NaN, fresh recompute match, no legacy markers, scripts present. **MISSING — write it.**
- Selftest `python3 scripts/selftest_c94.py` -> PASS; validation only, never campaign progress. **MISSING — write it.**
- Runner `PYTHONPATH=/tmp python3 scripts/run_c94_*_xsec_oos.py --workers 4` -> full literal 2592-config costed OOS sweep; NO --max-bars, NO smoke, NO --no-write, NO single-config. **MISSING — write it (named run_c94_signed_third_moment_asymmetry_xsec_oos.py).**

Fail-closed rule (pre-stated for C94): `oos_edge_proven=true` IFF executed exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows. Else COMPLETE_FORMAL_NEGATIVE / RETRACTED. Verdict RETAINED only if Holm+BH both survivors>0 AND stability AND MDE AND attribution; otherwise formal negative.

Distinctness vs all prior families (must be documented in the runner __doc__ and distinctness section):
- C93: RAW returns realized-semivariance ASYMMETRY (2nd moment: mean of r^2 by sign) — C94 uses RAW returns signed THIRD-MOMENT asymmetry (mean of r^3 / |r|^3 by sign), different functional (3rd vs 2nd moment), distinct from C93.
- C90: beta-neutral residual DRAWDOWN depth/duration/trough/asym — C94 uses RAW returns signed third-moment, no beta, no drawdown.
- C91: beta-neutral residual FULL up/down vol risk reversal (sqrt of mean squared residual by sign) — C94 uses RAW returns signed third-moment, no beta, no square root.
- C92: beta-neutral residual THRESHOLDED (2.5-sigma) TAIL/JUMP convexity — C94 uses RAW returns signed third-moment, no beta, no 2.5-sigma threshold.
- C80/C136 drawdown, C76 residual RETURN, C68 cointegration, C75 detrend, C79 TWAP, C88 serial-correlation/vol-clustering, C89 return-correlation regime, C151 idio vol, C409 beta-adjusted vol/skew, C284 Kalman pairs — none is a raw-return signed-third-moment-asymmetry xsec mean-reversion family.
- Legacy C93 Permutation Entropy, C94 SampEn, C95 rank-autocorr, C96 tail-dependence, campaign290 spot panel, legacy_c89_*/legacy_c90_*/legacy_c92_*/legacy_c93_* — NOT C94, do not reuse.

Steps (in order, no skipping):
1. Write scripts/preflight_c94.py; run --json -> ready:true.
2. Run scripts/selftest_c94.py -> PASS.
3. Write scripts/run_c94_signed_third_moment_asymmetry_xsec_oos.py; run --workers 4 (full literal 2592, NO test flags).
4. Record c94_status/SHAs (metrics, artifact, runner/build/selftest/preflight, panel meta/prov/manifest, shard bytes) in research_state/state.yaml; set c94_status=COMPLETE_FORMAL_NEGATIVE and c94_verdict=RETRACTED if fail-closed fails (expected), or RETAINED only if edge rule passes. Update latest_campaign_done:C94, next_campaign:C95, active_campaign:C95 fresh UTC.
5. If C94 cannot be completed, record c94_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, exit with blocker.
commit ONLY if explicitly requested -> EXIT SESSION.

**Do NOT:** re-run C1-C93 or any completed campaign; use the stale campaign290 spot panel or `legacy_c89_*`/`legacy_c90_*`/`legacy_c92_*`/`legacy_c93_*`; run `scripts/run_c92_approximate_entropy_shock_mr_costed_oos.py` (legacy non-evidence) or `scripts/run_c93_permutation_entropy_shock_mr_costed_oos.py` (legacy C93 PE lineage); use `--max-bars`, smoke configs, `--no-write`, or single-config substitution.

## SESSION EXIT PROTOCOL

AGENTS.md is the single authoritative handoff file; HANDOFF.md is forbidden. commit ONLY if explicitly requested -> EXIT SESSION. If C93 cannot be completed, record c93_status=COMPLETE_FORMAL_NEGATIVE, do not claim completion, and exit with the blocker.
