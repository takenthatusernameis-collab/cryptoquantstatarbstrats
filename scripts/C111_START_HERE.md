# C111 START HERE - read before writing or running anything C111

## Status
C111 is **NOT_STARTED**. C1-C110 are frozen COMPLETE_FORMAL_NEGATIVE/RETRACTED
(oos_edge_proven=false) with full literal 2592-config sweeps; do NOT re-run them.
C111 must pre-specify a genuinely new family BEFORE any OOS result, then build the
toolset, build the derived panel, pass preflight/selftest, and run the FULL literal
2592-config costed OOS sweep.

## Critical: campaign70 has NO OHLC
`data/cache/campaign70_tailrisk_5m/` contains only
`index_ms, perp_close, log_return, log_price, abs_ret, funding_rate, sign`
per asset (10 x 315648 bars, 2023-01-01..2025-12-31, WF 12/3/3, ZLB=2016).
There is **no open/high/low/close** and no volume on that 315648 grid. Therefore
the C111 family MUST be price-only / close-only (uses `perp_close` or
`log_return` only). Do not write an OHLC-based family for C111.

## LEGACY C111 ARTIFACTS - FORBIDDEN (do not reuse)
All of the following are prior-lineage C111 artifacts on `campaign290_ohlcv.pkl`
(10 x 26208 bars, WF 720/168/168) or another numbering, and are retracted/legacy:
- `scripts/run_c111_rangevol_dev_shock_mr_costed_oos.py` - now a fail-closed shim.
  The real legacy runner is
  `scripts/run_legacy_c111_rangevol_dev_shock_mr_costed_oos.py`.
- `scripts/generate_campaign111_artifacts.py`
- `scripts/emit_campaign111_registry.py`
- `scripts/_make_c111_step2_artifacts.py` (quote-volume SVD entropy C111)
- `data/cache/campaign111_rangevol_features_0275e90814ce553c.npz` (26208 bars)
- `data/cache/campaign290_ohlcv.pkl` (26208 bars, WF 720/168/168)
- `reports/real_quote_volume_svd_entropy_shock_mr_costed_oos_*.json`
  and any C111 report/registry from the old lineage.

Also treat the C111-C450 runner scripts/panels in `scripts/` and `data/cache/`
as legacy inventory (e.g. drawdown C330/C347/C80/C90/C131/C136, Hurst C59/C64,
entropy C51-C69, moments C93-C97, variance ratio C110/C160/C328/C353, etc.).
C111 must be verified distinct against this FULL inventory, not just C1-C110.

## Required C111 contract (pre-specified; family/mechanic still to be locked)
- Panel: real 10 x 315648 `data/cache/campaign70_tailrisk_5m/` (perp_close only).
- Derived panel: 10 shards x 315648 bars, `real_data_only=true`,
  `fabricated_data=false`, with `.meta.json`, `.provenance.json`, and a manifest
  whose shard SHA-256/bytes match the actual shards (path-mismatch / interior-NaN
  remedies in force).
- Grid: 4 measures x {dev, placebo} x 6 lookbacks {60,120,240,480,960,1920} x
  3 rebalances {1,4,12} x 3 fees {0.0004,0.0007,0.0010} x
  3 slips {0.0,0.0001,0.0002} x 2 cost variants {taker,maker_blend}
  = 2592 trials. WF 12/3/3, cost slices {0,5,10,20,40}bps, FRAC=1/3,
  ZLB=2016, ENTRY_Z=1.0, eps=1e-12, single-leg dollar-neutral perp PnL,
  costs on turnover, positions shifted t->t+1.
- Five-file toolset: `build_c111_*.py`, `c111_*_core.py`,
  `preflight_c111.py`, `selftest_c111.py`, `run_c111_*_xsec_oos.py`.
  `py_compile` must pass; preflight must print `ready:true` with
  `blocked_reasons=[]`; selftest must PASS.
- Fail-closed edge rule: `oos_edge_proven=true` IFF exposure>0 AND ALL cost-grid
  slices OOS net>0 AND OOS net beats B&H on the same WF 12/3/3 test windows;
  otherwise COMPLETE_FORMAL_NEGATIVE/RETRACTED with 0/0/0 Holm+BH/both.
- A smoke run, single-config run, `--max-bars` run, or `--no-write` run is NOT
  progress and never substitutes for the full literal 2592-config sweep.

## Next action
1. Lock a genuinely new close-only family/mechanic after a full C1-C450
   distinctness audit; record it in `research_state/state.yaml` as
   `c111_family`, `c111_mechanic`, `c111_pre_specified=true`,
   `c111_pre_specified_at_utc` BEFORE any OOS result.
2. Write the five-file toolset; `py_compile` OK.
3. Build the derived 10x315648 real-data-only panel (meta/provenance/manifest,
   matching shard SHAs/sizes).
4. Run `preflight_c111.py` (ready:true, blocked_reasons=[]) and
   `selftest_c111.py` (PASS).
5. Run the FULL literal 2592-config costed OOS sweep. Monitor to completion;
   do not mark done until it exits and OOS results are on disk.
6. Apply the fail-closed edge rule; record all SHAs (metrics, artifact, runner,
   build, core, selftest, preflight, 5 reports, shards, meta/prov/manifest) plus
   `finished_at_utc`/`verified_at_utc` in `research_state/state.yaml`; set
   `latest_campaign_done:C111`, `next_campaign:C112`, `active_campaign:C112`,
   `oos_edge_proven` per the rule.
7. Refresh AGENTS.md header + INITIAL TASK with a fresh UTC; verify `state.yaml`
   parses (PyYAML last-duplicate-wins); commit ONLY if explicitly requested,
   then exit. If C111 cannot be completed, record
   `c111_status=COMPLETE_FORMAL_NEGATIVE`, do not claim completion, and exit
   with the blocker.

## Persistence
`state.yaml`/`AGENTS.md` are updated locally but are NOT committed/pushed unless
explicitly requested. Do not claim persistence until a commit/push with a 600s
push timeout is made and `git ls-remote origin main` == local HEAD.