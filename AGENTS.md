**Handoff refreshed:** 2026-12-23T18:22:02Z. **State verified** 2026-12-23T18:22:02Z against research_state/state.yaml (source of truth).

## INITIAL TASK MESSAGE (next agentic session — crypto quant stat-arb)

Repository: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Prioritize crypto-market stat-arb research on real Binance data; do not substitute generic ML, proxy data, or non-crypto work.

**C24 DONE (RETRACTED, COMPLETE_FORMAL_NEGATIVE).** C24 = Cross-Sectional Intraday Cointegration / Error-Correction Pairs Mean Reversion (cepr_level/cepr_dev/cepr_volnorm/cepr_rel). Full literal 2592-config costed OOS sweep completed 2026-12-23T17:52:29Z on the real 10x26208 5m panel (data/cache/campaign290_ohlcv.pkl, 10 assets, 26208 bars, 45 unordered pairs); runner `scripts/run_c24_cointegration_error_correction_pairs_shock_mr_costed_oos.py` passes py_compile + selftest (selftest output: causal Engle-Granger OLS, z/theta identities, four cepr measures, placebo==iid-permuted e recomputation, placebo differs, +gate short rich/long cheap, -gate flip, gross<=1/net=0, real causality, n_trials=2592). n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, COMPLETE_FORMAL_NEGATIVE, dominant cepr_rel_dev share -4.8853922496279605, binding all_cost_slices_nonpositive_and_not_beating_bh, any_exposure=True, all_costs_positive=False, beats_bh_rule=False, n_survive holm/bh/both=0/0/0. Artifact `reports/real_price_cointegration_error_correction_pairs_shock_mr_costed_oos_20261223T175229Z.json` SHA ddd784781a3a768c1b99d085a40207031562e1438dfddaa0f554acea27ebd974; metrics `data/cache/campaign24_cointegration_error_correction_pairs_shock_mr_metrics.npz` SHA 02584752ee1510166b733c08b011e38aea884d764e7150219111afe7b8378e61; runner SHA 63381604d725e29d6ae5f5a658a6884e147351b34534bd793fd04f079de2d877; 5 report SHAs in state.yaml c24_reports_sha256 (oos_sweep dabc373df0f35a1451bca3282451bfe90722a64d2b4ebfc8bf080194ada4229e; tradable_edge_registry 40422ad2f25cce0c60e8c662f2631c1708808764a5d86c6cfc8ff635c1ba2e53; summary 136fa39abc44632323a69e476d043fdd423f55c62ec07114ce8d649a7a444d5c; verdict ef1b89b783e9df030b72fbe64ffd7ab725507aeb35d7b8695a0b65cc7425388d; binding_constraint 4794aa0b4488180609cbc8a4164e0d5cd77db2db0684cf362b9acc27198be9a6). C23/C21/C20/C19/C18/C17 DONE (RETRACTED). state.yaml: latest_campaign_done:C24, active_campaign:C24, next_campaign:C25, oos_edge_proven=false. **Do NOT re-run or alter C17-C24.** The obsolete C23 TWAP draft is `scripts/OBSOLETE_run_c23_twap_dev_shock_mr_costed_oos.py` (superseded, no C23 artifact); C23 is hwv_dev via `scripts/run_c23_hwv_dev_shock_mr_costed_oos.py`.

**C25 NEXT — MANDATORY, NOT STARTED.** C25 = Cross-Sectional Intraday Dynamic-Factor (PCA) Residual Mean Reversion (pca_resid_z/pca_resid_abs_z/pca_resid_dev/pca_resid_volnorm), a genuinely new feature family distinct from every C1-C24 and C51-C167 campaign. The full pre-specified text is in `research_state/state.yaml` under `c25_pre_specified` and is reproduced verbatim below. Required: write `scripts/run_c25_dynamic_factor_pca_residual_shock_mr_costed_oos.py` (py_compile OK + selftest OK; smoke is validation, NOT progress), then run the **FULL literal 2592-config costed OOS sweep** on the real 10x26208 5m panel (**NO smoke configs, NO --max-bars, NO single-config, NO reduced grid**). Grid: 4 pca measures x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials. Confirm `reports/real_price_dynamic_factor_pca_residual_shock_mr_costed_oos_<ts>.json` with n_trials=2592 and oos_edge_proven per the pre-stated fail-closed rule; compute SHA256 of metrics.npz + artifact + every report; record c25_status + all SHAs in research_state/state.yaml (active_campaign:C25 next_campaign:C26 latest_campaign_done:C25 fresh UTC); verify yaml parses; refresh this AGENTS.md header + INITIAL TASK MESSAGE + campaigns list with fresh UTC; commit ONLY if explicitly requested -> EXIT SESSION. Heavy work mandatory: a smoke or single-config result is NOT progress and never substitutes for the full literal sweep. **C26 is NOT authorized until C25 status/SHAs are recorded in state.yaml.**

### C25 HARD REQUIREMENTS (binding; override any shortcut reading)
- The runner must exist and pass `py_compile` + its selftest before the sweep. A smoke run is validation only and must NOT be reported as campaign progress.
- The sweep must execute all 2592 literal configs: 4 pca measures x 2 (dev/iid-permuted-placebo) x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}. Any artifact with n_trials != 2592 is invalid and must be discarded/re-run.
- Panel: `data/cache/campaign290_ohlcv.pkl` (real Binance 5m spot OHLCV+quote_volume, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z, real_data_only=true, fabricated_data=false). NO --max-bars. NO fabricated/proxy data. NO in-sample tuning. NO threshold weakening.
- Fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Verdict RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative.
- After the sweep: confirm n_trials=2592 and oos_edge_proven; compute SHA256 of metrics.npz + artifact + every report; record c25_status + all SHAs in state.yaml (active_campaign:C25 next_campaign:C26 latest_campaign_done:C25 fresh UTC); verify yaml parses; refresh this handoff with fresh UTC; commit ONLY if explicitly requested -> EXIT SESSION.

### C25 FULL PRE-SPECIFIED (verbatim from research_state/state.yaml `c25_pre_specified`)

```text
C25 -- Cross-Sectional Intraday Dynamic-Factor (PCA) Residual Mean Reversion
(pca_resid_z/pca_resid_abs_z/pca_resid_dev/pca_resid_volnorm), a GENUINELY NEW FEATURE FAMILY
distinct from every C1-C24 and C51-C167 campaign. NOT C24 pairwise Engle-Granger cointegration /
error-correction pairs (C24 is per-pair log-price residuals from a two-step EG regression); NOT
C110 single-market-model residual (one equal-weight market factor, not rolling multivariate PCA);
NOT C103 cross-pair lead-lag/co-movement z; NOT C133 OU half-life of log-price LEVEL; NOT C132
return serial-correlation; NOT C160 variance-ratio; NOT C161 volatility term-structure; NOT C22
close-to-open signed gap; NOT C23 high-to-VWAP deviation; NOT C21 hlr autocorrelation;
NOT C20 hlr range return; NOT C18 signed-volume-weighted return; NOT C19 volume-scaled
return; NOT C17 rolling Sharpe; NOT entropy C51-C59/C90-C94; NOT fractal/Hurst/DFA/DMA/HFD/
corr-dim C59-C69; NOT volume statistics C70-C78; NOT realized variance/kernels/quarticity/
skew-kurt C79-C84; NOT risk/dispersion/autocorr/sign C85-C89; NOT candlestick range-position
C98; NOT turning-point/bar-gap C99-C100; NOT return moments/extremes C101; NOT range-based
realized vol C102; NOT vol-dispersion IQR C104; NOT RS momentum C105; NOT VWAP-dev C106;
NOT Kaufman ER C107; NOT overnight-intraday divergence C108; NOT CUSUM drift C109;
NOT range-vol deviation C111; NOT volume Fisher info C112; NOT volume-return correlation
C113; NOT return-vol correlation C114; NOT return-skewness C115; NOT return-kurtosis C116;
NOT return-volume divergence C117; NOT candlestick wick-body asymmetry C118; NOT range-expansion
C119; NOT trend-exhaustion ADX C120; NOT bar-range containment C121; NOT RDS C122;
NOT renewal rate C123; NOT swing-structure C124; NOT intraday calendar-seasonality residual
C125; NOT sign streak C126; NOT OBV divergence C127; NOT Kyle price-impact C128; NOT Roll lag-1
autocovariance spread C129; NOT Amihud price-impact/illiquidity C130; NOT drawdown-from-peak
C131; NOT OU half-life of log-price LEVEL C133; NOT VPIN C134; NOT realized jump variation
C135; NOT drawdown duration C136; NOT price acceleration C137; NOT volatility clustering C138;
NOT ATR C139; NOT price efficiency C140; NOT sign-run length C141; NOT range-based realized-vol
autocorrelation C142; NOT signed range impulse close-to-close C143; NOT close-to-open signed
range C144; NOT open gap prev-close-to-open C145; NOT volume acceleration shock C146;
NOT volatility-of-volatility C147; NOT realized skewness C148; NOT ease of movement C149;
NOT asymmetric vol C150; NOT idiosyncratic vol C151; NOT OFI C152/C154;
NOT volume serial-correlation C153; NOT PVT shock C155; NOT ATS C156;
NOT RNT C157; NOT TWAP deviation C158; NOT within-bar directional efficiency C159;
NOT variance-ratio/MR-ratio C160; NOT volatility term-structure C161;
NOT open-to-close gap reversion C162; NOT signed quote-volume-per-range C163;
NOT close-in-trailing-range percentile C164; NOT close-to-VWAP deviation percentile C165;
NOT EWMA-VWAP deviation percentile C166.

PRE-STATED HYPOTHESIS fixed before seeing any OOS results: after removing a rolling
dynamic cross-sectional factor (top-K principal components of cross-sectionally demeaned
log returns), persistent residual drift on an asset is followed by short-term
cross-sectional reversal; fading the strongest residual drift yields positive net OOS
after costs.

Mechanic: per bar t and lookback L, using only bars <=t: form the trailing L x N matrix
R of log returns r_i[s]=log(close_i[s]/close_i[s-1]) for bars s in [t-L+1,t] (r[0]=0),
cross-sectionally demeaned per bar (R_dem[s,i]=R[s,i]-mean_j R[s,j]); compute the causal
truncated eigendecomposition/SVD of the trailing N x N covariance (or of R_dem), retain the
top K=2 dynamic factors (K fixed pre-stated; K<=min(N-1,L/2)); loadings V (N x K); factor
scores at t f(t)=V^T R_dem[t,:] (K-dim); residual e_i(t)=R_dem[t,i]-(V f(t))_i, then
cross-sectionally demean e_i(t) over i for z-scoring (e_i(t)-mean_j e_j(t)). Four causal
trailing measures over L: pca_resid_z=e_i/trailing std(e_i over L)+eps;
pca_resid_abs_z=|e_i|/trailing std(|e_i| over L)+eps; pca_resid_dev=pca_resid_z - trailing
mean of pca_resid_z over L; pca_resid_volnorm=pca_resid_z / trailing std(pca_resid_z over L)+eps.
Cross-sectional rank_z across the N=10 assets per bar; D(t)=top-tercile minus bottom-tercile
mean measure; pca_z(t)=causal trailing z of D over ZLB=168h=2016 bars. When pca_z>=ENTRY_Z(1.0)
activate the top FRAC=1/3 assets: SHORT the richest residual-drift asset / LONG the cheapest
residual-drift asset, dollar-neutral; when pca_z<=-ENTRY_Z flip the direction; else flat.
Per-asset score (|pca_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so high
residual drift -> SHORT). Aggregate into a dollar-neutral portfolio, cap gross/net exposure,
exec t->t+1, rebalance every H bars. iid-permuted placebo seed 20261544 per signal
(iid-permute each asset's residual e_i within the sample, preserving the e_i marginal while
destroying serial/factor structure; keep the trailing loadings/factors fixed; recompute z and
all four measures and downstream z-scores). WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps;
B&H same WF windows. FULL literal 2592-config grid:
4 pca measures {pca_resid_z, pca_resid_abs_z, pca_resid_dev, pca_resid_volnorm} x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12}
x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps; 5 standard
reports (oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) + metrics.npz
+ consolidated artifact. Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot
OHLCV+quote_volume, real_data_only=true, fabricated_data=false), 10 assets BTCUSDT/ETHUSDT/
SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars,
2026-08-01T00:00Z..2026-10-30T23:55Z. NO smoke configs ever as evidence; NO --max-bars ever;
no fabricated data/proxies; no in-sample tuning; no threshold weakening. Runner
scripts/run_c25_dynamic_factor_pca_residual_shock_mr_costed_oos.py to be written
(py_compile OK + selftest OK -- smoke is validation, NOT progress), then FULL literal
2592-config costed OOS sweep required (NO --max-bars). Then: confirm
reports/real_price_dynamic_factor_pca_residual_shock_mr_costed_oos_<ts>.json with n_trials=2592
and oos_edge_proven per the pre-stated fail-closed rule; compute SHA256 of metrics.npz +
artifact + every report; record c25_status + all SHAs in research_state/state.yaml
(active_campaign:C25 next_campaign:C26 latest_campaign_done:C25 fresh UTC); verify yaml parses;
refresh AGENTS.md header + INITIAL TASK MESSAGE + campaigns list with fresh UTC; commit ONLY if
explicitly requested -> EXIT SESSION. Edge rule: oos_edge_proven=true IFF exposure>0 AND ALL
cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else
COMPLETE_FORMAL_NEGATIVE. Heavy work mandatory: a smoke or single-config result is NOT progress
and never substitutes for the full literal sweep. NEXT C26 only after C25 status/SHAs recorded
in state.yaml.

```

C24 evidence verified: artifact SHA ddd784781a3a768c1b99d085a40207031562e1438dfddaa0f554acea27ebd974; metrics SHA 02584752ee1510166b733c08b011e38aea884d764e7150219111afe7b8378e61; runner SHA 63381604d725e29d6ae5f5a658a6884e147351b34534bd793fd04f079de2d877; report SHAs as listed above; n_trials=2592; oos_edge_proven=False; verdict=RETRACTED; binding all_cost_slices_nonpositive_and_not_beating_bh. All C24 SHAs match research_state/state.yaml. C24 runner `--selftest` passes.

C23 evidence verified: artifact reports/real_price_hwv_dev_shock_mr_costed_oos_20261223T154937Z.json SHA 4d6a1c4651eb6048ce948d5dfbdb8c68e3c099eadcb9a2f86bbb57cc04170838; metrics data/cache/campaign23_hwv_dev_shock_mr_metrics.npz SHA 54d87cf2a08e8367f3ff07c75d057d5c6725891274253708fecee28ad026e5e6; features SHA e4893226f1b74bb655ce9ee3a7905120b81d9a987a2cb130292fe85e8a416b3b; runner scripts/run_c23_hwv_dev_shock_mr_costed_oos.py SHA b17cc56dc9600bea7c5d1d88bc4fd0e5532f843debf0a5db6249674b9912aa02. C23 report n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, binding all_cost_slices_nonpositive_and_not_beating_bh. All C23 SHAs match research_state/state.yaml.

### Bottleneck removals in this handoff
- state.yaml header refreshed to fresh UTC; c24_status=COMPLETE_FORMAL_NEGATIVE and all C24 SHAs are recorded; the handoff's stale "C24 NOT STARTED / no C24 runner" claims are corrected. C24 runner exists, passes py_compile + selftest, and its artifact/metrics/report SHAs match state.yaml.
- C25 is now pre-specified in state.yaml c25_pre_specified with the full literal 2592 grid, runner path, panel, fail-closed rule, and next_action; c25_status=PENDING_FULL_SWEEP, c25_n_trials=0. This removes the "C25 undefined" bottleneck; C25 cannot be skipped to a smoke or misread.
- No C25 runner, metrics.npz, report, or artifact exists yet — that is the required next work, not a blocker; do not fabricate one. No sweep/background processes are running (verified empty); the next agent must run the full C25 sweep.
- Obsolete C23 TWAP draft runner renamed to `scripts/OBSOLETE_run_c23_twap_dev_shock_mr_costed_oos.py`; it is not authoritative and has no C23 artifact. C23 is hwv_dev.
- Legacy c166_next_action is a superseded leftover (C166 is COMPLETE; c166_swept_full_2592=DONE_20261223T103625Z). Legacy c167_pre_specified is a duplicate key for C17; C17 is COMPLETE_FORMAL_NEGATIVE. Use c17_* keys.
- C305 closure (2026-11-15) covers C281B-C309 and is not a blocker for the current 10x26208 5m chain C113-C167 or C25; the header latest_campaign_done:C24 / active_campaign:C24 / next_campaign:C25 is authoritative for the current session.
- No HANDOFF.md exists and none may be created; AGENTS.md is the single durable handoff.

## INFERRED NEXT TASK (repo name: cryptoquantstatarbstrats -> crypto quant stat-arb)

Single durable handoff = AGENTS.md (HANDOFF.md forbidden). C24 DONE (RETRACTED, Cointegration / Error-Correction Pairs Mean Reversion, full literal 2592 sweep complete 2026-12-23T17:52:29Z on real 10x26208 5m panel; n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, COMPLETE_FORMAL_NEGATIVE, dominant cepr_rel_dev share -4.8854; SHAs recorded in state.yaml c24 block; runner py_compile + selftest OK). C23/C21/C20/C19/C18/C17 DONE (RETRACTED). C25 NEXT = Dynamic-Factor (PCA) Residual Mean Reversion, pre-specified in state.yaml c25_pre_specified (full text reproduced above), status PENDING_FULL_SWEEP. The next agent must implement the C25 runner and execute the full literal 2592-config costed OOS sweep on the real 10x26208 5m panel (NO smoke configs, NO --max-bars, NO reduced grid), then record C25 status/SHAs and refresh this handoff. Do not re-run or alter C17-C24. C26 only after C25 status/SHAs are recorded.

## AUTHORITATIVE STATUS

Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Focus: fail-closed, real-data-only costed OOS edge validation. oos_edge_proven=false.
C112 CLOSED. C59-C23 DONE (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, full literal 2592-config costed OOS sweeps on the real 10x26208 5m panel unless noted). C17 rolling-Sharpe RETRACTED 2026-12-23T11:24:12Z; C18 signed-volume-weighted-return RETRACTED 2026-12-23T12:20:26Z; C19 volume-scaled-return RETRACTED 2026-12-23T13:12:33Z; C20 high-low range shock MR RETRACTED 2026-12-23T13:39:26Z (dominant hlr_level_dev share, oos_edge_proven=false); C21 high-low range autocorrelation shock MR RETRACTED 2026-12-23T14:23:00Z (dominant hlr_ac_rel_dev share -1.8916); C22 close-to-open signed gap shock MR RETRACTED 2026-12-23T14:56:06Z (dominant gap_volnorm_dev share -0.2911); C23 high-to-VWAP deviation shock MR DONE 2026-12-23T15:49:37Z (RETRACTED, dominant hwv_dev_dev share -4.9743, n_trials=2592, oos_edge_proven=false); C24 cointegration/error-correction pairs MR DONE 2026-12-23T17:52:29Z (RETRACTED, dominant cepr_rel_dev share -4.8854, n_trials=2592, oos_edge_proven=false, binding all_cost_slices_nonpositive_and_not_beating_bh, artifact SHA ddd784781a3a768c1b99d085a40207031562e1438dfddaa0f554acea27ebd974, metrics SHA 02584752ee1510166b733c08b011e38aea884d764e7150219111afe7b8378e61, runner SHA 63381604d725e29d6ae5f5a658a6884e147351b34534bd793fd04f079de2d877). C166-C135 all COMPLETE_FORMAL_NEGATIVE/RETRACTED per state.yaml. C25 is PENDING_FULL_SWEEP with c25_pre_specified and c25_next_action recorded (full text also embedded verbatim above); no C25 runner/artifact exists yet and no C25 sweep process is running. Per-campaign SHAs, metrics SHAs, report SHAs, grid arithmetic, dominant signals, and status details: research_state/state.yaml (source of truth). AGENTS.md is the single durable handoff; HANDOFF.md is forbidden.

## DATA / ENV NOTES

- Real 5m price panel: data/cache/campaign290_ohlcv.pkl (dict with opens/highs/lows/closes/volumes/quote_volumes; 26208 bars x 26 symbols; 10-asset subset BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT; 2026-08-01T00:00Z..2026-10-30T23:55Z; Binance data-api; real_data_only=true, fabricated_data=false). C62-C18/C19/C20 use the 10-asset subset. 10x315648 is not present locally; the full available real panels are 10x26208 (5m) and 10x5112 (1h). Always run the full literal sweep on the largest real panel appropriate to the feature; document the actual shape. C24 and C25 use the real 10x26208 5m panel; C24 uses the 45 unordered pairs among the 10 assets, while C25 uses the 10-asset cross-section (N=10, K=2 dynamic factors) with no pair enumeration; no other panel is available locally.
- numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist expected (system python3; no .venv) — if missing, `pip install numpy pandas scipy pytest pytest-xdist`.
- Do not fabricate/proxy data. Do not weaken thresholds or add in-sample tuning. Verdict is RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. Fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Heavy work mandatory: a smoke or single-config result is NOT progress and never substitutes for the full literal sweep. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.

## CAMPAIGNS STATUS LIST

c59-c167 all COMPLETE_FORMAL_NEGATIVE/RETRACTED per state.yaml; c112_status=CLOSED; c17_status=COMPLETE_FORMAL_NEGATIVE c18_status=COMPLETE_FORMAL_NEGATIVE c19_status=COMPLETE_FORMAL_NEGATIVE c20_status=COMPLETE_FORMAL_NEGATIVE c21_status=COMPLETE_FORMAL_NEGATIVE c22_status=COMPLETE_FORMAL_NEGATIVE c23_status=COMPLETE_FORMAL_NEGATIVE c24_status=COMPLETE_FORMAL_NEGATIVE c25_status=PENDING_FULL_SWEEP (HARD: full 2592-config costed OOS sweep only; NO smoke/single-config/NO --max-bars) active_campaign:C24 latest_campaign_done:C24, next_campaign:C25 fresh UTC 2026-12-23T18:35:33Z
