**Handoff refreshed:** 2026-12-23T19:23:15Z. **State verified** 2026-12-23T19:23:15Z against research_state/state.yaml (source of truth).

## INITIAL TASK MESSAGE (next agentic session — crypto quant stat-arb)

Repository: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Prioritize crypto-market stat-arb research on real Binance data; do not substitute generic ML, proxy data, or non-crypto work.

**C24 DONE (RETRACTED, COMPLETE_FORMAL_NEGATIVE).** C24 = Cross-Sectional Intraday Cointegration / Error-Correction Pairs Mean Reversion. Full literal 2592-config costed OOS sweep complete 2026-12-23T17:52:29Z on real 10x26208 5m panel; n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, dominant cepr_rel_dev share -4.8854, binding all_cost_slices_nonpositive_and_not_beating_bh, n_survive holm/bh/both=0/0/0. Artifact SHA ddd784781a3a768c1b99d085a40207031562e1438dfddaa0f554acea27ebd974; metrics SHA 02584752ee1510166b733c08b011e38aea884d764e7150219111afe7b8378e61; runner SHA 63381604d725e29d6ae5f5a658a6884e147351b34534bd793fd04f079de2d877. C24 runner py_compile + selftest OK.

**C25 DONE (RETRACTED, COMPLETE_FORMAL_NEGATIVE).** C25 = Cross-Sectional Intraday Dynamic-Factor (PCA) Residual Mean Reversion (pca_resid_z/pca_resid_abs_z/pca_resid_dev/pca_resid_volnorm). Full literal 2592-config costed OOS sweep complete 2026-12-23T18:49:24Z on real 10x26208 5m panel; n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, dominant pca_resid_abs_z_dev share -11.778506989426985, binding all_cost_slices_nonpositive_and_not_beating_bh, n_survive holm/bh/both=0/0/0. Artifact `reports/real_price_dynamic_factor_pca_residual_shock_mr_costed_oos_20261223T184924Z.json` SHA 66e25df660eb966b9d436495e3458f2be736cac36dba17c0ba64ca09de29ebfb; metrics `data/cache/campaign25_dynamic_factor_pca_residual_shock_mr_metrics.npz` SHA 302f22bd861c255da34c1f3c7c64fd98c182efc89f8cdfb1e6a9b854a1a0a7f0; runner `scripts/run_c25_dynamic_factor_pca_residual_shock_mr_costed_oos.py` SHA 90ba9dd094b36673c31cbe8d146666bd5740410b9e10ee2c283aa1aa1528b988; 5 report SHAs in state.yaml c25_reports_sha256. C25 runner passes py_compile + selftest.

**C26 DONE (RETRACTED, COMPLETE_FORMAL_NEGATIVE).** C26 = Cross-Sectional Intraday Robust Median-Adjusted Residual Mean Reversion (rob_z/rob_abs_z/rob_dev/rob_volnorm). Full literal 2592-config costed OOS sweep complete 2026-12-23T19:16:57Z on real 10x26208 5m panel; n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, dominant rob_abs_z_dev share -9.24792669811111, binding all_cost_slices_nonpositive_and_not_beating_bh, n_survive holm/bh/both=0/0/0. Artifact `reports/real_price_robust_median_residual_shock_mr_costed_oos_20261223T191657Z.json` SHA 65a625363ff8b0df7c27ee2db4eb3e62ab12fb69ca9e967761d62d6b28e31672; metrics `data/cache/campaign26_robust_median_residual_shock_mr_metrics.npz` SHA f3abc470e4a3a49f73f9c64899716c2262b4192d24dcc2f43938f3addcda572c; runner `scripts/run_c26_robust_median_residual_shock_mr_costed_oos.py` SHA e2faef8ac7d573a302af639551a96aed2ed0b29324adf9974198c36e9ba34576. C26 runner py_compile + selftest OK (fixed selftest shared-array alias mutation of measures["rob_z"] before the causality check). 5 report SHAs in state.yaml c26_reports_sha256.

state.yaml: latest_campaign_done:C26, active_campaign:C26, next_campaign:C27, oos_edge_proven=false. **Do NOT re-run or alter C17-C26.** C26 is DONE (COMPLETE_FORMAL_NEGATIVE/RETRACTED, n_trials=2592, all C26 SHAs recorded in state.yaml). **C27 is the next focus campaign: it must be a NEW pre-specified feature family with a FULL literal 2592-config costed OOS sweep on the real 10x26208 5m panel — see C27 NEXT CAMPAIGN (heavy work mandatory) below. A smoke/single-config/--max-bars result is NOT progress.**

### C26 HARD REQUIREMENTS (binding; override any shortcut reading)
- The runner `scripts/run_c26_robust_median_residual_shock_mr_costed_oos.py` must exist and pass `py_compile` + its selftest before the sweep. A smoke run is validation only and must NOT be reported as campaign progress.
- The sweep must execute all 2592 literal configs: 4 rob measures {rob_z, rob_abs_z, rob_dev, rob_volnorm} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials. Any artifact with n_trials != 2592 is invalid and must be discarded/re-run.
- Panel: `data/cache/campaign290_ohlcv.pkl` (real Binance 5m spot OHLCV+quote_volume, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z, real_data_only=true, fabricated_data=false). NO --max-bars. NO fabricated/proxy data. NO in-sample tuning. NO threshold weakening.
- Fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Verdict RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative.
- After the sweep: confirm n_trials=2592 and oos_edge_proven; compute SHA256 of metrics.npz + artifact + every report; record c26_status + all SHAs in state.yaml (active_campaign:C26 next_campaign:C27 latest_campaign_done:C26 fresh UTC); verify yaml parses; refresh this handoff with fresh UTC; commit ONLY if explicitly requested -> EXIT SESSION.

### C26 FULL PRE-SPECIFIED

```text
C26 -- Cross-Sectional Intraday Robust Median-Adjusted Residual Mean Reversion
(rob_z/rob_abs_z/rob_dev/rob_volnorm), a GENUINELY NEW FEATURE FAMILY distinct from
every C1-C25 and C51-C167 campaign. NOT C25 rolling multivariate PCA residual
(C25 uses mean demeaning + top-K SVD factor extraction; C26 uses median/MAD robust
cross-sectional demeaning, NO factor extraction); NOT C24 pairwise Engle-Granger
cointegration/error-correction pairs; NOT C110 single-market-model residual; NOT
C103 cross-pair lead-lag/co-movement z; NOT C133 OU half-life of log-price LEVEL;
NOT C132 return serial-correlation; NOT C160 variance-ratio; NOT C161 volatility
term-structure; NOT C22 close-to-open signed gap; NOT C23 high-to-VWAP deviation;
NOT C21 hlr autocorrelation; NOT C20 hlr range return; NOT C18 signed-volume-weighted
return; NOT C19 volume-scaled return; NOT C17 rolling Sharpe; NOT entropy C51-C59/
C90-C94; NOT fractal/Hurst/DFA/DMA/HFD/corr-dim C59-C69; NOT volume statistics
C70-C78; NOT realized variance/kernels/quarticity/skew-kurt C79-C84; NOT
risk/dispersion/autocorr/sign C85-C89; NOT candlestick range-position C98; NOT
turning-point/bar-gap C99-C100; NOT return moments/extremes C101; NOT range-based
realized vol C102; NOT vol-dispersion IQR C104 (IQR is a dispersion scale only, not
median-demeaned residual z-scoring); NOT RS momentum C105; NOT VWAP-dev C106; NOT
Kaufman ER C107; NOT overnight-intraday divergence C108; NOT CUSUM drift C109;
NOT range-vol deviation C111; NOT volume Fisher info C112; NOT volume-return
correlation C113; NOT return-vol correlation C114; NOT return-skewness C115; NOT
return-kurtosis C116; NOT return-volume divergence C117; NOT candlestick wick-body
asymmetry C118; NOT range-expansion C119; NOT trend-exhaustion ADX C120; NOT
bar-range containment C121; NOT RDS C122; NOT renewal rate C123; NOT swing-structure
C124; NOT intraday calendar-seasonality residual C125; NOT sign streak C126; NOT
OBV divergence C127; NOT Kyle price-impact C128; NOT Roll lag-1 autocovariance
spread C129; NOT Amihud price-impact/illiquidity C130; NOT drawdown-from-peak C131;
NOT OU half-life of log-price LEVEL C133; NOT VPIN C134; NOT realized jump variation
C135; NOT drawdown duration C136; NOT price acceleration C137; NOT volatility
clustering C138; NOT ATR C139; NOT price efficiency C140; NOT sign-run length C141;
NOT range-based realized-vol autocorrelation C142; NOT signed range impulse
close-to-close C143; NOT close-to-open signed range C144; NOT open gap prev-close-
to-open C145; NOT volume acceleration shock C146; NOT volatility-of-volatility C147;
NOT realized skewness C148; NOT ease of movement C149; NOT asymmetric vol C150;
NOT idiosyncratic vol C151; NOT OFI C152/C154; NOT volume serial-correlation C153;
NOT PVT shock C155; NOT ATS C156; NOT RNT C157; NOT TWAP deviation C158; NOT
within-bar directional efficiency C159; NOT variance-ratio/MR-ratio C160; NOT
volatility term-structure C161; NOT open-to-close gap reversion C162; NOT signed
quote-volume-per-range C163; NOT close-in-trailing-range percentile C164; NOT
close-to-VWAP deviation percentile C165; NOT EWMA-VWAP deviation percentile C166.

PRE-STATED HYPOTHESIS fixed before seeing any OOS results: after robust
cross-sectional demeaning of log returns (median location, MAD scale, jump-robust),
persistent residual drift on an asset is followed by short-term cross-sectional
reversal; fading the strongest robust residual drift yields positive net OOS after
costs.

Mechanic: per bar t and lookback L, using only bars <=t: form the trailing L x N
matrix R of log returns r_i[s]=log(close_i[s]/close_i[s-1]) for bars s in [t-L+1,t]
(r[0]=0); robust cross-sectional demean per bar m_i[s]=R[s,i]-median_j R[s,j];
robust scale M[s]=median_j |R[s,j]-median_j R[s,j]|+eps; robust residual
z_i[s]=m_i[s]/M[s]. Four causal trailing measures over L: rob_z=z_i/trailing std(z_i
over L)+eps; rob_abs_z=|z_i|/trailing std(|z_i| over L)+eps; rob_dev=z_i - trailing
mean of z_i over L; rob_volnorm=z_i/trailing std(z_i over L)+eps. Cross-sectional
rank_z across the N=10 assets per bar; D(t)=top-tercile minus bottom-tercile mean
measure; rob_z(t)=causal trailing z of D over ZLB=168h=2016 bars. When
rob_z>=ENTRY_Z(1.0) activate top FRAC=1/3 assets: SHORT the richest robust-residual-
drift asset / LONG the cheapest robust-residual-drift asset, dollar-neutral; when
rob_z<=-ENTRY_Z flip the direction; else flat. Per-asset score
(|rob_z|-ENTRY_Z)*sign*rank_z when active else 0 (sign=-1 on +gate so high robust
residual drift -> SHORT). Aggregate into a dollar-neutral portfolio, cap
gross/net exposure, exec t->t+1, rebalance every H bars. iid-permuted placebo seed
20261544 per signal (iid-permute each asset's robust residual z_i within the sample,
preserving the z_i marginal while destroying serial structure; keep trailing
medians/MADs fixed; recompute z and all four measures and downstream z-scores). WF
720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows. FULL literal
2592-config grid: 4 rob measures {rob_z, rob_abs_z, rob_dev, rob_volnorm} x {dev,
iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12}
x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants
{taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps; 5
standard reports (oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint)
+ metrics.npz + consolidated artifact. Panel: data/cache/campaign290_ohlcv.pkl
(real Binance 5m spot OHLCV+quote_volume, real_data_only=true, fabricated_data=false),
10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/
AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z. NO smoke configs
ever as evidence; NO --max-bars ever; no fabricated data/proxies; no in-sample tuning;
no threshold weakening. Runner scripts/run_c26_robust_median_residual_shock_mr_
costed_oos.py to be written (py_compile OK + selftest OK -- smoke is validation, NOT
progress), then FULL literal 2592-config costed OOS sweep required (NO --max-bars).
Then: confirm reports/real_price_robust_median_residual_shock_mr_costed_oos_<ts>.json
with n_trials=2592 and oos_edge_proven per the pre-stated fail-closed rule; compute
SHA256 of metrics.npz + artifact + every report; record c26_status + all SHAs in
research_state/state.yaml (active_campaign:C26 next_campaign:C27 latest_campaign_done:
C26 fresh UTC); verify yaml parses; refresh AGENTS.md header + INITIAL TASK MESSAGE +
campaigns list with fresh UTC; commit ONLY if explicitly requested -> EXIT SESSION.
Edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND
OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Verdict RETAINED
only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND
attribution); otherwise RETRACTED formal negative. Heavy work mandatory: a smoke or
single-config result is NOT progress and never substitutes for the full literal sweep.
NEXT C27 only after C26 status/SHAs recorded in state.yaml.
```

### C27 NEXT CAMPAIGN (heavy work mandatory; pre-specified before any OOS results)
C27 -- Cross-Sectional Intraday Breadth Reversal (breadth_up/breadth_dev/breadth_volnorm/breadth_rel), a GENUINELY NEW FEATURE FAMILY distinct from every C1-C26 and C51-C167 campaign. NOT C126 sign streak (per-asset sign-run length); NOT C103 cross-pair lead-lag/co-movement z; NOT C24 pairwise cointegration; NOT C25/C26 residual mean reversion; NOT C113 volume-return correlation; NOT C127 OBV divergence; NOT C85-C89 risk/dispersion/autocorr/sign; NOT C51-C94 entropy/fractal/volume statistics. Breadth is the cross-sectional fraction of the N=10 assets whose causal trailing-L return is positive, then its deviation/scale normalization — a market-wide participation signal distinct from per-asset persistence.

Mechanic: per bar t and lookback L, using only bars <=t, compute causal per-asset log returns r_i[s]=log(close_i[s]/close_i[s-1]) (r[0]=0); breadth_up_i[s]=1{r_i[s]>0}; trailing-L breadth B[s]=mean_i breadth_up_i[s] (cross-sectional mean fraction up, causal); breadth_dev=B[s]-trailing mean(B over L); breadth_volnorm=B[s]/trailing std(B over L)+eps; breadth_rel=B[s]/trailing mean(B over L)+eps. Cross-sectional rank_z is NOT used for breadth (it is a single market-wide series); instead the breadth series itself is z-scored over ZLB=168h=2016 bars to form breadth_z(t); when breadth_z>=ENTRY_Z(1.0) SHORT the top FRAC=1/3 assets by trailing-L mean return (weakest performers / strongest downtrend) / LONG the bottom FRAC=1/3 (strongest performers), dollar-neutral; when breadth_z<=-ENTRY_Z flip; else flat. Per-asset score (|breadth_z|-ENTRY_Z)*sign*(cross-sectional rank of trailing-L mean return) when active else 0 (sign=-1 on +gate so breadth expansion -> SHORT weak/long strong). Exec t->t+1, rebalance every H bars. iid-permuted placebo seed 20261547 per signal (permute each asset's return series within the sample preserving marginals, recompute breadth and downstream z). WF 720/168/168; cost grid fee=slip 0/5/10/20/40bps; B&H same WF windows. FULL literal 2592-config grid: 4 breadth measures {breadth_up, breadth_dev, breadth_volnorm, breadth_rel} x {dev, iid-permuted-placebo} x 6 lookbacks {60,120,240,480,960,1920} x 3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x 3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend} = 2592 trials; 5 standard cost slices {0,5,10,20,40}bps; 5 standard reports (oos_sweep/tradable_edge_registry/summary/verdict/binding_constraint) + metrics.npz + consolidated artifact. Panel: data/cache/campaign290_ohlcv.pkl (real Binance 5m spot OHLCV+quote_volume, 10 assets BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT, 26208 bars, 2026-08-01T00:00Z..2026-10-30T23:55Z, real_data_only=true, fabricated_data=false). NO smoke configs as evidence; NO --max-bars ever; no fabricated/proxy data; no in-sample tuning; no threshold weakening. Runner scripts/run_c27_intraday_breadth_reversal_costed_oos.py to be written (py_compile OK + selftest OK -- smoke is validation, NOT progress), then FULL literal 2592-config costed OOS sweep required (NO --max-bars). Then: confirm n_trials=2592 and oos_edge_proven per the pre-stated fail-closed rule; compute SHA256 of metrics.npz + artifact + every report; record c27_status + all SHAs in research_state/state.yaml (active_campaign:C27 next_campaign:C28 latest_campaign_done:C27 fresh UTC); verify yaml parses; refresh AGENTS.md header + INITIAL TASK MESSAGE + campaigns list with fresh UTC; commit ONLY if explicitly requested -> EXIT SESSION. Edge rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Verdict RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. Heavy work mandatory: a smoke or single-config result is NOT progress and never substitutes for the full literal sweep. Verify C27 breadth family is not a duplicate of any C1-C26/C51-C167 campaign before running.

C23 evidence verified: artifact `reports/real_price_hwv_dev_shock_mr_costed_oos_20261223T154937Z.json` SHA 4d6a1c4651eb6048ce948d5dfbdb8c68e3c099eadcb9a2f86bbb57cc04170838; metrics `data/cache/campaign23_hwv_dev_shock_mr_metrics.npz` SHA 54d87cf2a08e8367f3ff07c75d057d5c6725891274253708fecee28ad026e5e6; runner `scripts/run_c23_hwv_dev_shock_mr_costed_oos.py` SHA b17cc56dc9600bea7c5d1d88bc4fd0e5532f843debf0a5db6249674b9912aa02. C23 report n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, binding all_cost_slices_nonpositive_and_not_beating_bh. All C23 SHAs match research_state/state.yaml.

### Bottleneck removals in this handoff
- state.yaml header refreshed to fresh UTC; c25_status=COMPLETE_FORMAL_NEGATIVE and all C25 SHAs are recorded; c26_pre_specified + c26_gate added; C26 DONE (COMPLETE_FORMAL_NEGATIVE/RETRACTED, n_trials=2592, oos_edge_proven=false, all C26 SHAs recorded in research_state/state.yaml); active_campaign:C26 next_campaign:C27 latest_campaign_done:C26. C26 AUTHORIZED-then-DONE — the "C26 not authorized until C25 recorded" gate is cleared and C26 status/SHAs are now recorded (no longer pending).
- No C25 runner, metrics.npz, report, or artifact needs to be created — all exist; full sweep complete with n_trials=2592, oos_edge_proven=False. No sweep/background processes are running (verified empty).
- Obsolete C23 TWAP draft runner renamed to `scripts/OBSOLETE_run_c23_twap_dev_shock_mr_costed_oos.py`; it is not authoritative and has no C23 artifact. C23 is hwv_dev.
- Legacy c166_next_action is a superseded leftover (C166 is COMPLETE; c166_swept_full_2592=DONE_20261223T103625Z). Legacy c167_pre_specified is a duplicate key for C17; C17 is COMPLETE_FORMAL_NEGATIVE. Use c17_* keys.
- C305 closure (2026-11-15) covers C281B-C309 and is not a blocker for the current 10x26208 5m chain C113-C167 or C26; latest_campaign_done:C26 / active_campaign:C26 / next_campaign:C27 is authoritative for the current session.
- No HANDOFF.md exists and none may be created; AGENTS.md is the single durable handoff.

## INFERRED NEXT TASK (repo name: cryptoquantstatarbstrats -> crypto quant stat-arb)

Single durable handoff = AGENTS.md (HANDOFF.md forbidden). C17-C26 DONE (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, full literal 2592-config costed OOS sweeps on the real 10x26208 5m panel unless noted). C26 = Cross-Sectional Intraday Robust Median-Adjusted Residual Mean Reversion (rob_z/rob_abs_z/rob_dev/rob_volnorm), full literal 2592 sweep complete 2026-12-23T19:16:57Z; n_trials=2592, oos_edge_proven=False, verdict=RETRACTED, dominant rob_abs_z_dev share -9.24792669811111, binding all_cost_slices_nonpositive_and_not_beating_bh, n_survive holm/bh/both=0/0/0; SHAs recorded in state.yaml c26 block; runner py_compile + selftest OK. Do not re-run or alter C17-C26. **C27 is the next focus campaign: it must be a NEW pre-specified feature family with a FULL literal 2592-config costed OOS sweep on the real 10x26208 5m panel — see C27 NEXT CAMPAIGN (heavy work mandatory) below. A smoke/single-config/--max-bars result is NOT progress.**

## AUTHORITATIVE STATUS

Repo: cryptoquantstatarbstrats (crypto quant stat-arb strategies). Focus: fail-closed, real-data-only costed OOS edge validation. oos_edge_proven=false.
C112 CLOSED. C59-C23 DONE (all COMPLETE_FORMAL_NEGATIVE/RETRACTED, full literal 2592-config costed OOS sweeps on the real 10x26208 5m panel unless noted). C17 rolling-Sharpe RETRACTED 2026-12-23T11:24:12Z; C18 signed-volume-weighted-return RETRACTED 2026-12-23T12:20:26Z; C19 volume-scaled-return RETRACTED 2026-12-23T13:12:33Z; C20 high-low range shock MR RETRACTED 2026-12-23T13:39:26Z (dominant hlr_level_dev share, oos_edge_proven=false); C21 high-low range autocorrelation shock MR RETRACTED 2026-12-23T14:23:00Z (dominant hlr_ac_rel_dev share -1.8916); C22 close-to-open signed gap shock MR RETRACTED 2026-12-23T14:56:06Z (dominant gap_volnorm_dev share -0.2911); C23 high-to-VWAP deviation shock MR DONE 2026-12-23T15:49:37Z (RETRACTED, dominant hwv_dev_dev share -4.9743, n_trials=2592, oos_edge_proven=false); C24 cointegration/error-correction pairs MR DONE 2026-12-23T17:52:29Z (RETRACTED, dominant cepr_rel_dev share -4.8854, n_trials=2592, oos_edge_proven=false, binding all_cost_slices_nonpositive_and_not_beating_bh, artifact SHA ddd784781a3a768c1b99d085a40207031562e1438dfddaa0f554acea27ebd974, metrics SHA 02584752ee1510166b733c08b011e38aea884d764e7150219111afe7b8378e61, runner SHA 63381604d725e29d6ae5f5a658a6884e147351b34534bd793fd04f079de2d877). C166-C135 all COMPLETE_FORMAL_NEGATIVE/RETRACTED per state.yaml. C25 DONE 2026-12-23T18:49:24Z (RETRACTED, Dynamic-Factor (PCA) Residual Mean Reversion, dominant pca_resid_abs_z_dev share -11.7785, n_trials=2592, oos_edge_proven=false, binding all_cost_slices_nonpositive_and_not_beating_bh, artifact SHA 66e25df660eb966b9d436495e3458f2be736cac36dba17c0ba64ca09de29ebfb, metrics SHA 302f22bd861c255da34c1f3c7c64fd98c182efc89f8cdfb1e6a9b854a1a0a7f0, runner SHA 90ba9dd094b36673c31cbe8d146666bd5740410b9e10ee2c283aa1aa1528b988). C26 DONE 2026-12-23T19:16:57Z (RETRACTED, Robust Median-Adjusted Residual Mean Reversion, dominant rob_abs_z_dev share -9.24792669811111, n_trials=2592, oos_edge_proven=false, binding all_cost_slices_nonpositive_and_not_beating_bh, artifact SHA 65a625363ff8b0df7c27ee2db4eb3e62ab12fb69ca9e967761d62d6b28e31672, metrics SHA f3abc470e4a3a49f73f9c64899716c2262b4192d24dcc2f43938f3addcda572c, runner SHA e2faef8ac7d573a302af639551a96aed2ed0b29324adf9974198c36e9ba34576; 5 report SHAs in state.yaml c26_reports_sha256; runner py_compile + selftest OK). Per-campaign SHAs, metrics SHAs, report SHAs, grid arithmetic, dominant signals, and status details: research_state/state.yaml (source of truth). AGENTS.md is the single durable handoff; HANDOFF.md is forbidden.

## DATA / ENV NOTES

- Real 5m price panel: data/cache/campaign290_ohlcv.pkl (dict with opens/highs/lows/closes/volumes/quote_volumes; 26208 bars x 26 symbols; 10-asset subset BTCUSDT/ETHUSDT/SOLUSDT/XRPUSDT/BNBUSDT/DOGEUSDT/ADAUSDT/LINKUSDT/AVAXUSDT/LTCUSDT; 2026-08-01T00:00Z..2026-10-30T23:55Z; Binance data-api; real_data_only=true, fabricated_data=false). C62-C18/C19/C20 use the 10-asset subset. 10x315648 is not present locally; the full available real panels are 10x26208 (5m) and 10x5112 (1h). Always run the full literal sweep on the largest real panel appropriate to the feature; document the actual shape. C24 and C25 use the real 10x26208 5m panel; C24 uses the 45 unordered pairs among the 10 assets, while C25/C26 use the 10-asset cross-section (N=10) with no pair enumeration; no other panel is available locally.
- numpy 2.5.5 + pandas 3.1.2 + scipy 1.18.1 + pytest 9.2.0 + pytest-xdist expected (system python3; no .venv) — if missing, `pip install numpy pandas scipy pytest pytest-xdist`.
- Do not fabricate/proxy data. Do not weaken thresholds or add in-sample tuning. Verdict is RETAINED only if edge_proven=true (Holm+BH both survivors > 0 AND stability AND MDE AND attribution); otherwise RETRACTED formal negative. Fail-closed rule: oos_edge_proven=true IFF exposure>0 AND ALL cost-grid slices OOS net>0 AND OOS net beats B&H on same WF windows; else COMPLETE_FORMAL_NEGATIVE. Heavy work mandatory: a smoke or single-config result is NOT progress and never substitutes for the full literal sweep. HANDOFF.md is forbidden; AGENTS.md is the single authoritative handoff file.

## CAMPAIGNS STATUS LIST

c59-c167 all COMPLETE_FORMAL_NEGATIVE/RETRACTED per state.yaml; c112_status=CLOSED; c17_status=COMPLETE_FORMAL_NEGATIVE c18_status=COMPLETE_FORMAL_NEGATIVE c19_status=COMPLETE_FORMAL_NEGATIVE c20_status=COMPLETE_FORMAL_NEGATIVE c21_status=COMPLETE_FORMAL_NEGATIVE c22_status=COMPLETE_FORMAL_NEGATIVE c23_status=COMPLETE_FORMAL_NEGATIVE c24_status=COMPLETE_FORMAL_NEGATIVE c25_status=COMPLETE_FORMAL_NEGATIVE c26_status=COMPLETE_FORMAL_NEGATIVE active_campaign:C26 latest_campaign_done:C26, next_campaign:C27 fresh UTC 2026-12-23T19:23:15Z
