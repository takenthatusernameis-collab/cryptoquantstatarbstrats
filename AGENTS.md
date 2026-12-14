**Handoff written:** 2026-12-14T17:16:13Z. **State verified 2026-12-14T17:16:13Z (repo cryptoquantstatarbstrats; prioritize by repo name: crypto-quant stat-arb, fail-closed real-data-only costed OOS, oos_edge_proven=false; ONLY metric that matters = advancing locked chain to full literal-2592-config 10x315648 costed OOS sweeps, smoke configs are NOT progress): C443 RQA DET/LAM/ENTR final-batch RUNNING healthy - do NOT duplicate/kill/relaunch; venv OK numpy 2.5.5 (verified 2026-12-14T17:16:13Z); ps awk $6==python: 3423    3413 Sl    0.1    03:03:32 python          .venv/bin/python scripts/run_c443_rqa_xsec_oos.py; 3434    3423 R    95.7    03:03:17 python          .venv/bin/python scripts/run_c443_rqa_xsec_oos.py; 3435    3423 R    95.6    03:03:17 python          .venv/bin/python scripts/run_c443_rqa_xsec_oos.py; 3436    3423 R    95.5    03:03:17 python          .venv/bin/python scripts/run_c443_rqa_xsec_oos.py; 3437    3423 R    95.7    03:03:17 python          .venv/bin/python scripts/run_c443_rqa_xsec_oos.py; single persistent orchestrator bgp_274e0835f001kmEPhzEc6sd7HB pid 3345; FRESH lists this session: bg present, wakeup/cron EMPTY at start (ids/due NEVER carry across sessions, re-proven every session); ckpt 76/80 = real 40/40 + placebo_0..placebo_8 complete (36/40), placebo_9 (m3-6) final batch in flight = mid-batch normal while saturated (~52min per 4-series batch), then reports generated; reports 0/5, no campaign443_rqa_metrics.npz = mid-sweep; C444-C446 caches built + all runners incl build_c447/preflight_c447 ls-verified 2026-12-14T17:16:13Z, C447 scripts present cache NOT built by design (verify_cache run_c447_sampen_xsec_oos.py:586 fatals if meta missing, no auto-build); no C444-C447 reports/metrics yet = correctly not started, queued after C443; explicit locked directions PRESENT so no new campaign authored while CPUs saturated - C448 only after C447 completes, never avoid heavy sweep. NEXT SESSION: read INITIAL TASK MESSAGE below ONCE then execute immediately, do not re-derive; venv -> ps awk $6 + fresh bg/wakeup/cron lists -> branch RUNNING/EMPTY/COMPLETE; on C443 COMPLETE record c443_status+5 SHAs then launch C444 and continue C444->C445->C446->C447 same session (C447: build+preflight FIRST); light checks only while saturated; smoke forbidden; exactly one fresh +6h wakeup re-armed this session wku_2758bb7d90014XMO8FmD52GTQr due 2026-12-14T23:13:40.530Z (check list fresh, never stack, ids never carry).**

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **START HERE — CRYPTO QUANT STAT-ARB REPO (cryptoquantstatarbstrats) — ONLY METRIC THAT MATTERS:** the ONLY progress metric is advancing the locked campaign chain to full literal-2592-config 10×315648 costed OOS sweeps; smoke configs are NOT progress and are never a substitute.

> **CURRENT CAMPAIGN: C443 — RQA DET/LAM/ENTR (Grassberger-Procaccia delay embed, m∈{3,4,5,6}), seed 20261443; CKPT: data/cache/_ckpt_rqa_10x315648/ (80 files total = 40 real + 40 placebo, `real_<asset 0-9>_<m 3-6>.npy` then `placebo_*.npy`); METRICS: data/cache/campaign443_rqa_metrics.npz; STATE: C443 RUNNING (do NOT relaunch unless ps check EMPTY and incomplete).**

> **EXECUTE EXACTLY THE FOLLOWING SEQUENCE — NO EXCEPTIONS:**
>
> 1. **VERIFY VENV**: `.venv/bin/python -c "import numpy"` → must succeed (numpy 2.5.5). If fails: `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` (fresh-host warning, verified 2026-12-13T08:31Z: a new runner/host loses `.venv` AND prior bg processes - recreating the venv and the EMPTY+incomplete relaunch below are NORMAL, not failures; per-ckpt git commits are the durable progress)
> 2. **PS-CHECK FIRST, THEN CONDITIONAL LAUNCH**: `ps -eo pid,ppid,stat,pcpu,etime,comm,args | awk '$6=="python" && /run_c443_rqa_xsec_oos\.py/'` (comm is field **6** — `$5` is etime and never matches; cross-check `background_process list` + `cancel_wakeup list` + `cron_list` FRESH this session — bg ids, wakeup ids and due times NEVER carry across sessions and any quoted in a header is void; re-proven every session start EMPTY) — if RUNNING healthy (master + ~4 workers @ ~96% CPU): do NOT launch/duplicate/kill, do NOT run preflight/pytest/cache-builds (lightweight ps/ls/git-log checks only; 4 vCPUs saturated); if EMPTY and incomplete (<80 ckpts, no reports/metrics): launch ONCE `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (workdir=repo root; restart auto-skips existing ckpts) then continue to step 3; if COMPLETE (80/80 ckpts + 5 SHA256 `reports/campaign443_*` + `data/cache/campaign443_rqa_metrics.npz`): record c443_status + 5 SHAs in state.yaml then launch `.venv/bin/python scripts/run_c444_hfd_xsec_oos.py` as `background_process persistent:true` and continue C444→C445→C446→C447 in the SAME session (never stop at a completed campaign; C447 turn: build+preflight FIRST). Slow tail normal: ~52min per 4-series batch; placebo panel starts only after all 40 real series; so the fresh +6h wakeup re-armed in step 3 fires after ETA — still-running OR complete both normal, do NOT kill/relaunch.
> 3. **RE-ARM WAKEUP**: `schedule_wakeup delay=6h` (exactly ONE per session; none carries across sessions — check `cancel_wakeup list` first so you never stack two).
> 4. **REPLACE HEADER**: update this AGENTS.md single header line + top of `research_state/state.yaml` with fresh timestamp/pids/ckpt-count (80-total scale), then verify state.yaml still parses (`.venv/bin/python -c "import yaml; yaml.safe_load(open('research_state/state.yaml'))"`).
> 5. **EXIT SESSION IMMEDIATELY**.

> **FORBIDDEN — VIOLATION = FAILED SESSION:**
> - Smoke configs (`--smoke`, `--reference-config-only`, `_ckpt_*_10x180`, `_ckpt_*_4x400`)
> - Re-authoring C442–C447 files (scripts FINAL; heavy sweep work cannot be deferred to authoring)
> - Ending session without re-arming the wakeup OR advancing to the next mandatory campaign
> - `nohup ... &` (always `background_process persistent:true`)
> - Bare `pytest` or system `python3` (always `.venv/bin/python -m pytest`)
> - Prepending a new handoff-header paragraph (single header, replace in place)

## CAMPAIGNS (LOCKED SEQUENCE — no deviation, no opt-out, no skipping, no reordering)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do not re-run.
- **C441:** TDA H1 persistence entropy — COMPLETE 2026-12-04T19:31:29Z. Do not re-run.
- **C442:** Correlation Dimension D2, m∈{3,4,5,6}, seed 20261442 — COMPLETE verified 2026-12-12T20:25:00Z. Do not re-run.
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — scripts FINAL, cache BUILT, preflight ready:true; RUNNING (76/80 ckpts verified 2026-12-14T16:27:21Z: real_0..real_9 complete (40) + placebo_0..placebo_8 complete (36), placebo_9 final batch in flight; master pid 3423, workers 3434-3437 @95.6-95.7% CPU; do not relaunch unless ps EMPTY and incomplete; restart resumes from ckpts).
- **C444:** Higuchi Fractal Dimension — cache BUILT (`campaign444_hfd_5m`), preflight ready:true; RUN THE SWEEP (ckpt `data/cache/_ckpt_hfd_10x315648/`, metrics `campaign444_hfd_metrics.npz`).
- **C445:** Lempel–Ziv complexity — cache BUILT (`campaign445_lzc_5m`), preflight ready:true; RUN THE SWEEP (ckpt `data/cache/_ckpt_lzc_10x315648/`, metrics `campaign445_lzc_metrics.npz`).
- **C446:** Fisher information / Fisher–Shannon complexity — cache BUILT (`campaign446_fisher_5m`; ignore `_ckpt_fisher_*` smoke dirs); RUN THE SWEEP (ckpt `data/cache/_ckpt_fisher_10x315648/`, metrics `campaign446_fisher_metrics.npz`).
- **C447:** Sample entropy / SampEn — scripts FINAL; cache NOT built (`campaign447_sampen_5m` absent) and runner does NOT auto-build (`verify_cache()` fatals at run_c447_sampen_xsec_oos.py:586 if meta missing; prior auto-build claim was FALSE, corrected 2026-12-13T00:32Z); at C447 turn run `.venv/bin/python scripts/build_c447_sampen_features.py && .venv/bin/python scripts/preflight_c447.py` FIRST (require ready:true), then RUN THE SWEEP (ckpt `data/cache/_ckpt_sampen_10x315648/`, metrics `campaign447_sampen_metrics.npz`). Do NOT build this cache while an earlier sweep saturates the CPUs.

Each campaign = build (if cache missing) → preflight ready:true → green tests → **full literal 2592-config 10x315648 costed OOS sweep** → 5 SHA256 reports + metrics.npz → record `c###_status` + 5 SHAs in `research_state/state.yaml` → advance queue. Stale smoke ckpt dirs (`_ckpt_*_10x180`, `_ckpt_*_4x400`, `_ckpt_rqa_*` partial-asset variants) are NOT progress — IGNORE. After C447 completes, author the next genuinely-new family campaign (C448) in the same pattern (build/preflight/run scripts + tests, then full sweep) — the chain is open-ended and never terminates at a completed campaign.

## RULES (NON-NEGOTIABLE)
- ONE +6h wakeup per session, re-armed before exit (check list first; never stack). No live wakeup carries across sessions.
- ONE header line at top of AGENTS.md — REPLACE in place, never prepend/stack. Sync state.yaml top in the same session.
- LAUNCH: `background_process persistent:true`, `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup`.
- TESTS: always `.venv/bin/python -m pytest`.
- Do not kill or relaunch a healthy sweep. If two orchestrators exist, stop the NEWER one only.
- Per-(asset,key) auto-commit after every `np.save`; committed ckpt is the durable unit of progress. Slow tail / 0 ckpts at short elapsed with workers saturated is NORMAL, not a stall.
- Never CPU-sample the main/bash pid; sample python WORKER pids, use MAX delta.
- While a sweep saturates all vCPUs, lightweight checks only (ps/ls/git log/background logs) — no preflight/pytest/build competing for CPU.

## ON SWEEP COMPLETION (apply per campaign N)
1. Verify 5 SHA256 `reports/campaignN_*` + `data/cache/campaignN_metrics.npz` exist.
2. Fill `cN_status` in `research_state/state.yaml` (truthful result + all 5 SHAs).
3. Advance queue: `active_campaign`/`queued_next_campaign` = next, `latest_done` = N.
4. BEGIN the next campaign immediately (preflight → pytest → full sweep persistent → +6h).
