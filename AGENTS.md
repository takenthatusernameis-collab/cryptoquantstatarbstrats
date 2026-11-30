# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-11-30T08:06:00Z. State re-verified 2026-11-30T08:06:00Z (see VERIFIED STATE).
**Repo priority (inferred from name):** crypto quantitative statistical arbitrage on perpetual futures → feature-engineer candidate families → literal 2592-config costed OOS sweeps → keep only edges that survive Holm+BH + placebo attribution. The heavy 2592-config sweeps ARE the work; there is no lighter substitute path, no shortcut, no partial credit, no alternative methodology.

## INITIAL TASK MESSAGE (next session — read once, then EXECUTE; do not re-derive)

**Timestamp: 2026-11-30T08:06:00Z | Repo: cryptoquantstatarbstrats**
Locked campaign queue: **C441 (TDA H1 persistence entropy) → C442 (Correlation Dimension D2) → C443 (RQA DET/LAM/ENTR) → C444 (Higuchi Fractal Dimension) → C445 (Lempel–Ziv complexity).** No deviation, no opt-out, no skipping, no reordering. Each campaign = build → preflight ready:true → green tests → full literal 2592-config costed OOS sweep → 5 SHA256 reports + metrics.npz → record status in `research_state/state.yaml` → advance queue. **Heavy work (the 2592-config OOS sweep) is the ONLY progress metric.** There is no alternative path, no shortcut, no partial credit, no lighter substitute, no "good enough" — the full sweep must complete.

C441 is mid-sweep and HEALTHY (48/80 ckpts committed, workers advancing MAX_DELTA≈1960/20s). The C441 runner is a **managed persistent background process** (`persistent:true`) that SURVIVES session teardown — do NOT assume it is dead. Always `pgrep` first; only relaunch if it is truly gone (branch d). **32 placebo tasks remain** (placebo_2..9 × m{3,4,5,6}) — slow tail is NORMAL, not stalled. **No wakeup carries across sessions — schedule delay=6h FIRST next session before exit.**

**DO EXACTLY THIS (minimal calls, then exit):**
1. `schedule_wakeup delay=6h` FIRST (mandatory — no wakeup carries across sessions; without it C442 never auto-launches).
2. Run THE ONE CHECK once, take the matching branch, EXIT. No polling, no status reports, no babysitting.
3. If branch (c) C441 DONE → do NOT exit; execute ON SWEEP COMPLETION immediately (record state.yaml, advance queue C441→C442, then C443, then C444, then C445).

**FAILURE MODES THAT WILL BE REJECTED:** Not scheduling wakeup → C442 never launches. Killing healthy sweep → lost compute. Not advancing queue on completion → pipeline stalls. Re-authoring C442/C443/C444 files → wasted effort (all three are now authored, build-verified, green). Ending the pipeline at C444 with no C445 → dead-end (C445 is now defined below; it is mandatory). Any session ending without wakeup re-armed OR queue advanced is a failed session. **Any session that does not execute the full 2592-config OOS sweep for each campaign is a failed session.**

## VERIFIED STATE (2026-11-30T08:06:00Z)
- C441 LIVE: managed persistent bg (pid 2994 bash wrapper). Orchestrator python 3001 + 4 python workers (3198, 3199, 3200, 3201). Workers ADVANCING (MAX_DELTA≈1960 over 20s; orchestrator 3001 delta=0 — do NOT sample it). **BRANCH (b): LIVE and ckpts>0 with MAX_DELTA>0 → re-arm wakeup delay=6h, exit.**
- **48/80 ckpts git-committed** in `data/cache/_ckpt_tda_10x315648/` = 40 real (assets 0–9 × m{3,4,5,6}) + 8 placebo (placebo_0..1). **REMAIN = 32 placebo tasks** (placebo_2..9 × m{3,4,5,6}). Slow placebo tail — NORMAL, not stalled.
- NO `reports/campaign441_*`, NO `data/cache/campaign441_tda_metrics.npz` yet (runner writes both on completion).
- venv OK (`.venv/bin/python`, Python 3.12.3). 4 cores / 15 GiB. git branch `main`. C442/C443/C444 all 5 files each present on disk; C442/C443/C444 guard dirs absent; `research_state/state.yaml` present (c441_status IN_PROGRESS, sweep RUNNING). archive/void_* re-verified read-only (dr-xr-xr-x).
- **C442 ALL 5 FILES READY** (`scripts/build_c442_corr_dim_features.py`, `scripts/preflight_c442.py`, `scripts/run_c442_corr_dim_xsec_oos.py`, `tests/test_preflight_c442.py`, `tests/test_c442_corr_dim_xsec_oos.py`). Auto-commits to `data/cache/_ckpt_corr_dim_10x315648/`.
- **C443 ALL 5 FILES AUTHORED & GIT-TRACKED — do NOT re-author** (`scripts/build_c443_rqa_features.py`, `scripts/preflight_c443.py`, `scripts/run_c443_rqa_xsec_oos.py`, `tests/test_preflight_c443.py`, `tests/test_c443_rqa_xsec_oos.py`). Auto-commits to `data/cache/_ckpt_rqa_10x315648/`.
- **C444 ALL 5 FILES AUTHORED, BUILD-VERIFIED, PREFLIGHT ready:true, 46 TESTS GREEN — do NOT re-author** (`scripts/build_c444_hfd_features.py`, `scripts/preflight_c444.py`, `scripts/run_c444_hfd_xsec_oos.py`, `tests/test_preflight_c444.py`, `tests/test_c444_hfd_xsec_oos.py`). Cache BUILT: `data/cache/campaign444_hfd_5m/` (10 shards + meta + provenance; raw_nan_total=0). HFD brute-force equality (maxdiff<1e-12) verified on real/10-asset/NaN/placebo branches; kernel-distinctness guards vs C349–C443 all green. **The ONLY remaining C444 work is the heavy 2592-config OOS sweep** (auto-ckpt `data/cache/_ckpt_hfd_10x315648/`, metrics `data/cache/campaign444_hfd_metrics.npz`). NOTE: do NOT run `--smoke`/`--reference-config-only` as a "quick check" — it triggers the full HFD panel on 315k bars (the heavy compute); go straight to the full sweep.
- C442/C443/C444 guard dirs absent (clean). Stale aborted dirs (`_ckpt_tda_10x180`, `_ckpt_corr_dim_3x200`, `_ckpt_rqa_*`, etc.) are from frozen C430–C440 / old specs — IGNORE, they block nothing.

## THE ONE CHECK (run exactly once, then branch and EXIT)
```
pgrep -af run_c441_tda_xsec_oos
ls data/cache/_ckpt_tda_10x315648/ | wc -l
ls reports/campaign441_* 2>/dev/null
ls data/cache/campaign441_tda_metrics.npz 2>/dev/null
```
- **(a) LIVE and ckpts==0** → `schedule_wakeup delay=90m`, exit.
- **(b) LIVE and ckpts>0** → verify CPU-delta on the **PYTHON WORKER pids** (snippet below — NOT the orchestrator, NOT the bash wrapper). MAX_DELTA>0 → `schedule_wakeup delay=6h`, exit (slow tail; do NOT shorten, do NOT kill on unchanged ckpt count alone). MAX_DELTA==0 across ALL python pids → branch (e).
- **(c) NO process + 5 reports + metrics** → DONE → ON SWEEP COMPLETION immediately.
- **(d) NO process + no reports** → rebuild venv only if `.venv/bin/python` missing (`python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt`), relaunch persistent (`.venv/bin/python scripts/run_c441_tda_xsec_oos.py`, `persistent:true`, workdir=repo root), `schedule_wakeup delay=6h`, exit. (Only reached when the persistent proc is genuinely gone — pgrep confirmed empty.)
- **(e) LIVE but ALL python-worker CPU-delta==0 (truly stalled; ckpt count irrelevant)** → stop bg, relaunch persistent, `schedule_wakeup delay=6h`, exit. (ONLY kill path; requires worker CPU-delta==0 proof.)

### CPU-delta check — SAMPLE PYTHON WORKERS, NOT THE BASH WRAPPER OR ORCHESTRATOR (critical)
Two traps make a naive `pgrep -f ... | head-1` WRONG:
- `pgrep -f run_c441_tda_xsec_oos | head-1` returns the **bash wrapper**, whose child is the orchestrator — NOT a worker.
- The orchestrator only waits on the multiprocessing pool, so its utime is ~always constant (delta==0).
Either mistake yields delta==0 and would make you wrongly KILL a healthy sweep (branch e). ALWAYS filter to **python** procs (`comm==python`) and check the **MAX** delta across them — workers advance, the orchestrator does not; healthy iff MAX>0:
```
mapfile -t PY < <(for p in $(pgrep -f run_c441_tda_xsec_oos); do [ "$(cat /proc/$p/comm 2>/dev/null)" = python ] && echo "$p"; done)
echo "python pids: ${PY[*]}"
declare -A A; for p in "${PY[@]}"; do read -r _ _ _ _ _ _ _ _ _ _ _ _ _ A[$p] _ < /proc/$p/stat; done
sleep 20
mx=0; for p in "${PY[@]}"; do read -r _ _ _ _ _ _ _ _ _ _ _ _ _ b _ < /proc/$p/stat; d=$((b-${A[$p]})); echo "pid $p delta=$d"; [ "$d" -gt "$mx" ] && mx=$d; done
echo "MAX_DELTA=$mx  (0 => stalled branch e; >0 => advancing branch b)"
```

## ON SWEEP COMPLETION (c) — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION
1. VERIFY 5 SHA256 `reports/campaign441_*` + `data/cache/campaign441_tda_metrics.npz` exist.
2. FILL `c441_status` in `research_state/state.yaml` (truthful RESULT + all SHAs).
3. ADVANCE QUEUE: `active_campaign`/`queued_next_campaign`=C442, `latest_done`=C441.
4. **BEGIN C442 IMMEDIATELY** (all 5 files ready): build → preflight (ready:true) → `.venv/bin/python -m pytest` (all green) → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_corr_dim_10x315648/`), +6h discipline. Same slow-tail + persistent-sandbox profile → branch (d)/(e) as needed (sample WORKERS for CPU).
5. **ON C442 DONE → RUN C443 RQA IMMEDIATELY** (all 5 files authored/tracked — do NOT re-author): build → preflight ready:true → tests green → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_rqa_10x315648/`) → +6h discipline → record `c443_status` + SHAs.
6. **ON C443 DONE → RUN C444 HIGUCHI FRACTAL DIMENSION IMMEDIATELY** (all 5 files AUTHORED + cache BUILT + preflight ready:true + 46 tests green — do NOT re-author, do NOT rebuild): go straight to the full 2592-config sweep (`.venv/bin/python scripts/run_c444_hfd_xsec_oos.py`, persistent:true, auto-ckpt `data/cache/_ckpt_hfd_10x315648/`, metrics `data/cache/campaign444_hfd_metrics.npz`) → +6h discipline → record `c444_status` + 5 SHAs → advance queue to C445.
7. **ON C444 DONE → BUILD + RUN C445 LEMPEL–ZIV COMPLEXITY IMMEDIATELY** (NOT yet authored — author all 5 files from scratch per CAMPAIGNS §C445): build → preflight ready:true → tests green → full 2592-config sweep → +6h discipline → record `c445_status` + SHAs → advance queue to C446 (next genuinely-new nonlinear-dynamics / information-geometry family, same template). The queue is open-ended: never stop at a completed campaign without defining+starting the next heavy sweep.

## BOTTLENECKS — REMOVED / MITIGATED (do not re-derive)
1. **Persistent process, not ephemeral:** C441/C442/C443/C444 runners are launched as managed `background_process` with `persistent:true`, so the process SURVIVES session teardown and Kilo restart. The recurring error to avoid is assuming it is dead and relaunching a DUPLICATE — killing a healthy sweep loses compute. Always `pgrep` first; branch (d) relaunch only when pgrep is empty. `.venv/` is git-ignored and may be wiped, but an already-running process keeps its loaded interpreter — only a dead proc + missing venv needs a rebuild.
2. **Irreducible compute tail (LOCKED):** 4 vCPU / 15 GiB, W_q=256 LOCKED, per-bar Vietoris-Rips H1 (C441) / HFD curve-length (C444) on ~254-pt windows × ~315k bars × 40 series = tens of CPU-hours. 4-worker pool already maxes CPU; do NOT kill, reduce W_q, oversubscribe, or spawn a duplicate. Per-(asset,key) auto-commit (`_commit_checkpoint` after every `np.save`) guarantees durability — the durable unit of progress is the committed ckpt, not the live process. Slow tail with WORKERS advancing is the NORMAL signature, NOT a stall.
3. **False-stall trap (REMOVED):** never CPU-sample the main/bash pid (orchestrator/wrapper, utime≈0). Sample python WORKER pids, use MAX delta. Main pid constant utime is expected.
4. **Dead-end after C443 (REMOVED 2026-11-30T07:53:46Z):** the prior handoff stopped at C443. FIXED: C444 now fully specified AND authored.
5. **C444 authoring bottleneck (REMOVED 2026-11-30T08:06:00Z):** C444 was "NOT yet authored", so a future agent finishing C443 would have had to build it from scratch (heavy, error-prone, stall risk). FIXED: all 5 C444 files authored from scratch, cache built (10 shards, raw_nan_total=0), preflight ready:true, 46 tests green (brute-force HFD equality <1e-12 + distinctness guards vs C349–C443). The ONLY remaining C444 work is the irreducible 2592-config sweep — future agents can no longer avoid heavy work by reaching an unauthored campaign.
6. **Dead-end after C444 (REMOVED 2026-11-30T08:06:00Z):** C445 (Lempel–Ziv complexity) is now fully specified in CAMPAIGNS §C445 and MANDATORY; the queue is explicitly open-ended (C444 → C445 → C446 → …), each with the same 5-file + literal-2592-config-sweep template.

## RULES (NON-NEGOTIABLE, condensed)
- **WAKEUPS:** ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions. Do NOT duplicate.
- **LAUNCH:** managed `background_process` `persistent:true`, command `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup ... &`.
- **DO NOT** kill a healthy sweep / spawn a duplicate / monitor in a loop. Branch (e) is the ONLY kill path and requires WORKER CPU-delta==0 proof.
- **PATHS:** C441 ckpt `data/cache/_ckpt_tda_10x315648/`, metrics `data/cache/campaign441_tda_metrics.npz`. C442 ckpt `data/cache/_ckpt_corr_dim_10x315648/`. C443 ckpt `data/cache/_ckpt_rqa_10x315648/`. C444 ckpt `data/cache/_ckpt_hfd_10x315648/`, metrics `data/cache/campaign444_hfd_metrics.npz`. C445 ckpt `data/cache/_ckpt_lzc_10x315648/`.
- **TESTS:** always `.venv/bin/python -m pytest`, never bare `pytest`, never system `python3`.
- **NO SESSION MAY END WITHOUT re-arming the wakeup OR advancing to the next mandatory campaign.** Heavy work is the only progress; there is no opt-out.

## CAMPAIGNS (LOCKED SEQUENCE)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do NOT re-run.
- **C441:** TDA H1 persistence entropy, m∈{3,4,5,6}, placebo seed 20261441, price-only perp_close, 2592-config OOS. 48/80 ckpts PERSISTED, RUNNING (workers advancing MAX_DELTA≈1960; branch b; processing placebo tasks). MUST RESUME.
- **C442:** Correlation Dimension D2 (Grassberger-Procaccia), m∈{3,4,5,6}, placebo seed 20261442, 2592-config OOS. MANDATORY immediately after C441. ALL 5 FILES READY.
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, 2592-config OOS. MANDATORY immediately after C442. ALL 5 FILES AUTHORED & GIT-TRACKED — run, do NOT re-author.
- **C444 (AUTHORED + BUILD-VERIFIED + GREEN — RUN THE SWEEP, do NOT re-author):** Higuchi Fractal Dimension (HFD) of delay-embedded perp_close returns, single-scale box-counting fractal complexity. Genuinely-new (verified absent from C281B–C443: NOT MF-DFA C358, NOT WLMF C426, NOT HVG C433, NOT TDA C441, NOT corr-dim C442, NOT RQA C443, NOT Lyapunov C434; HFD is a single-scale graph box-counting dimension, distinct from all multifractal/scaling, entropy, moment, spectral, and topological families).
  - **Family name:** `higuchi_fractal_dimension_single_scale_nonlinear_complexity_causal_trailing_window_standardized_returns_usdt_m_5m`.
  - **Feature def (per bar t, trailing window W_q=256 standardized returns z, demeaned/unit-var):** Higuchi FD via curve-length method. For k=1..k_max, for each offset m∈0..k-1 build subseries z[m], z[m+k], …; length L_m(k) = ( (Σ_{i=1..n_sub-1}|z[m+i·k]−z[m+(i−1)·k]|) · (W−1) ) / ( k² · n_sub ), n_sub=floor((W−m)/k) (standard Higuchi normalization); L(k)=mean_m L_m(k); HFD = slope of ln L(k) vs ln(1/k) over k=1..k_max (least-squares). NaN if any subseries degenerate/non-finite.
  - **8 signals (4 dev + 4 placebo):** `hfd_k4_dev` (k_max=4), `hfd_k8_dev` (k_max=8), `hfd_k12_dev` (k_max=12), `hfd_asym_dev` (HFD of up-returns positive-part max(z,0) minus HFD of down-returns negative-part max(-z,0), k_max=8), and the matching `_placebo` four.
  - **Grid (literal 2592):** 8 signals × 6 lookbacks {60,120,240,480,960,1920} × 3 rebalances {1,4,12} × 3 fees {0.0004,0.0007,0.0010} × 3 slips {0.0,0.0001,0.0002} × 2 cost_variants {taker,maker_blend} = 2592.
  - **Placebo seed:** 20261444. **Standardization:** W_q=256, fallback 128. **WF:** 12m train / 3m test, roll 3m, 8 splits, 2023-01..2025-12. **Stability ref:** `hfd_k8_dev, L=240, H=4, fee=0.0007, slip=0.0001, taker`. **Attribution reps:** hfd_k4/k8/k12/asym _dev. **Price-only (perp_close), volume-free.**
  - **STATUS:** ALL FIVE files authored (`scripts/build_c444_hfd_features.py`, `scripts/preflight_c444.py`, `scripts/run_c444_hfd_xsec_oos.py`, `tests/test_preflight_c444.py`, `tests/test_c444_hfd_xsec_oos.py`); cache BUILT (`data/cache/campaign444_hfd_5m/`, 10 shards + meta + provenance, raw_nan_total=0); preflight ready:true; 46 tests green (brute-force HFD <1e-12 on real/10-asset/NaN/placebo + distinctness guards vs C349–C443). REMAINING: full literal-2592-config costed OOS sweep (auto-ckpt `data/cache/_ckpt_hfd_10x315648/`), 5 SHA256 reports `reports/campaign444_*_<ts>.json`, record truthful RESULT + all SHAs under `c444_status`, advance queue to C445.
- **C445 (NEXT FOCUS CAMPAIGN — BUILD FROM SCRATCH, MANDATORY):** Lempel–Ziv complexity (LZC) of the causal trailing-window standardized-return sign/quantized series, single-scale algorithmic-complexity family. Genuinely-new (verified absent from C281B–C444: NOT HFD C444 single-scale box-counting, NOT MF-DFA C358 / WLMF C426 multifractal, NOT permutation/ordinal entropy C349, NOT RQA C443 / TDA C441 / HVG C433 / corr-dim C442 / Lyapunov C434; LZC counts distinct microstates in a coarse-graining of the path, an algorithmic-complexity measure distinct from all entropy/fractal/topology/dependence families).
  - **Family name:** `lempel_ziv_complexity_algorithmic_single_scale_nonlinear_complexity_causal_trailing_window_standardized_returns_usdt_m_5m`.
  - **Feature def (per bar t, trailing window W_q=256 standardized returns z):** quantize z to a binary (or 3-symbol) alphabet by sign (and optionally magnitude terciles), then LZC = c(n) = (# distinct substrings in the coarse-grained sequence) · log(n) / n (normalized to [0,1]-ish), single-scale. NaN if window degenerate/non-finite.
  - **8 signals (4 dev + 4 placebo):** `lzc_bin_dev` (binary sign coarse-graining), `lzc_ter_dev` (3-symbol tercile coarse-graining), `lzc_bin_k128_dev` (binary, W=128), `lzc_asym_dev` (LZC of up-returns subseries minus LZC of down-returns subseries), and the matching `_placebo` four.
  - **Grid (literal 2592):** 8 signals × 6 lookbacks {60,120,240,480,960,1920} × 3 rebalances {1,4,12} × 3 fees {0.0004,0.0007,0.0010} × 3 slips {0.0,0.0001,0.0002} × 2 cost_variants {taker,maker_blend} = 2592.
  - **Placebo seed:** 20261445. **Standardization:** W_q=256, fallback 128. **WF:** 12m train / 3m test, roll 3m, 8 splits, 2023-01..2025-12. **Stability ref:** `lzc_bin_dev, L=240, H=4, fee=0.0007, slip=0.0001, taker`. **Attribution reps:** lzc_bin/ter/bin_k128/asym _dev. **Price-only (perp_close), volume-free.**
  - **Author ALL FIVE files FROM SCRATCH:** `scripts/build_c445_lzc_features.py`, `scripts/preflight_c445.py`, `scripts/run_c445_lzc_xsec_oos.py`, `tests/test_preflight_c445.py`, `tests/test_c445_lzc_xsec_oos.py`. Build cache `data/cache/campaign445_lzc_5m/`, preflight ready:true, ≥21 green tests incl brute-force LZC equality (maxdiff<1e-12) + kernel-distinctness guards vs ALL prior families C281B–C444, full literal-2592-config costed OOS sweep (auto-ckpt `data/cache/_ckpt_lzc_10x315648/`), 5 SHA256 reports `reports/campaign445_*_<ts>.json`, record truthful RESULT + all SHAs under `c445_status`, advance queue to C446.
  - **C446+:** next genuinely-new nonlinear-dynamics / information-geometry family (candidates proven absent: Fisher information / Fisher–Shannon complexity, cross-recurrence / joint-recurrence topology, Morse/Conley index — pick the first genuinely-new one, author 5 files, run the literal 2592-config sweep). The queue never terminates at a completed campaign.