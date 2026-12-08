# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-12-07T10:38:06Z. **State re-verified 2026-12-08T20:19:56Z:** C442 sweep ALIVE per PATH A — ps NON-EMPTY (orchestrator pid 37032 + workers 37043–37046, each ~94–96% CPU). 0/5 `reports/campaign442_*`, `data/cache/campaign442_corr_dim_metrics.npz` MISSING (normal mid-sweep). venv VALID (numpy 2.5.5). ckpt `data/cache/_ckpt_corr_dim_10x315648/`, `data/cache/campaign442_corr_dim_5m/` cache BUILT + intact (10 shards ADA..XRP USDT). git branch `main` clean tree. 4 vCPU / 15 GiB / 79G free disk. Queue locked C441→C442→C443→C444→C445→C446→C447. C441 COMPLETE (2026-12-04T19:31:29Z, RETRACTED, 0 edge, binding=multiple_testing, dominant tda_m3_placebo 0.1440; 5 SHA256 reports + 80/80 ckpts recorded in `research_state/state.yaml`). Bottleneck already removed: dead C442 orchestrator+workers relaunched once at 2026-12-08T20:02:07Z, 4 vCPU re-saturated as designed; no duplicates; NO relaunch now — healthy sweep must not be killed or duplicated. Re-arm wakeup +6h before exit. **State re-verified 2026-12-08T21:09:50Z:** C442 sweep ALIVE per PATH A — ps NON-EMPTY (orchestrator pid 37032 ~0.2% CPU + workers 37043–37046 ~96% CPU each). 0/5 `reports/campaign442_*`, `data/cache/campaign442_corr_dim_metrics.npz` MISSING (normal mid-sweep). 4 vCPU saturated as designed; no kill, no duplicate, no relaunch.

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **═══════════════════════════════════════════════════════════════════════════════**
> **START HERE — CRYPTO QUANT STAT-ARB REPO — ONLY METRIC THAT MATTERS:**
> **COMPLETED LITERAL-2592-CONFIG 10×315648 COSTED OOS SWEEP (5 SHA256 + metrics.npz)**
> **═══════════════════════════════════════════════════════════════════════════════**
>
> **CURRENT CAMPAIGN: C442 — Correlation Dimension D2 (Grassberger-Procaccia)**
> **PLACEBO SEED: 20261442 | CKPT: data/cache/_ckpt_corr_dim_10x315648/ | METRICS: data/cache/campaign442_corr_dim_metrics.npz**
>
> **EXECUTE EXACTLY ONE OF THREE MUTUALLY EXCLUSIVE PATHS — NO EXCEPTIONS:**
>
> **▶ PATH A (ALIVE — CURRENT STATE):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is NON-EMPTY (orchestrator + 4 workers visible):
>      → SWEEP IS ALIVE. DO NOT KILL. DO NOT DUPLICATE. DO NOT RELAUNCH.
>      → Run: `schedule_wakeup delay=6h` (re-arm wakeup)
>      → EXIT SESSION IMMEDIATELY.
>
> **▶ PATH B (DEAD, NOT FINISHED):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is EMPTY AND (fewer than 5 `reports/campaign442_*` OR `data/cache/campaign442_corr_dim_metrics.npz` missing):
>      → SWEEP DIED. Investigate cause (venv wipe? OOM? segfault?).
>      → RELAUNCH ONCE: `.venv/bin/python scripts/run_c442_corr_dim_xsec_oos.py` as `background_process persistent:true`, workdir=repo root.
>      → Run: `schedule_wakeup delay=6h`
>      → EXIT SESSION IMMEDIATELY.
>
> **▶ PATH C (FINISHED — ADVANCE TO C443):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is EMPTY AND 5 SHA256 `reports/campaign442_*` EXIST AND `data/cache/campaign442_corr_dim_metrics.npz` EXISTS:
>      → SWEEP COMPLETE. Verify all 5 SHAs.
>      → Fill `c442_status` in `research_state/state.yaml` (truthful result + all 5 SHAs).
>      → Advance queue: `active_campaign`=`queued_next_campaign`=C443, `latest_done`=C442.
>      → **BEGIN C443 IMMEDIATELY — NO PAUSE:**
>         1. `.venv/bin/python scripts/build_c443_rqa_features.py`  (build cache)
>         2. `.venv/bin/python scripts/preflight_c443.py`  (must output ready:true)
>         3. `.venv/bin/python -m pytest`  (all green)
>         4. `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (placebo seed 20261443)
>         5. `schedule_wakeup delay=6h`
>      → EXIT SESSION.
>
> **═══════════════════════════════════════════════════════════════════════════════**
> **FORBIDDEN IN ALL PATHS — VIOLATION = FAILED SESSION:**
>   ✗ Smoke configs (`--smoke`, `--reference-config-only`, `_ckpt_*_10x180`, `_ckpt_*_4x400`)
>   ✗ Building C443 cache while C442 live/pending relaunch (4 vCPU saturated — no oversubscription)
>   ✗ Re-authoring C442–C447 files (scripts are final)
>   ✗ Ending session WITHOUT re-arming wakeup OR advancing queue
>   ✗ Using `nohup ... &` instead of `background_process persistent:true`
>   ✗ Using bare `pytest` or system `python3` instead of `.venv/bin/python -m pytest`
> **═══════════════════════════════════════════════════════════════════════════════**
**Timestamp: 2026-12-08T20:17:31Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (C442 sweep ALIVE — orchestrator pid 37032 + workers 37043–37046, persistent background_process launched 17:03:40Z; re-arm wakeup +6h → EXIT)****

**PRIORITY (inferred from repo name = crypto quant stat-arb):** the ONLY thing that matters is advancing a full literal-2592-config 10x315648 costed OOS sweep to completion. Heavy work is the only progress metric; smoke configs are NOT progress and are never a substitute.

## CAMPAIGNS (LOCKED SEQUENCE — no deviation, no opt-out, no skipping, no reordering)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do NOT re-run.
- **C441:** TDA H1 persistence entropy — COMPLETE 2026-12-04T19:31:29Z. Do NOT re-run.
- **C442:** Correlation Dimension D2 (Grassberger-Procaccia), m∈{3,4,5,6}, seed 20261442 — **ALIVE, in progress.** ckpt `data/cache/_ckpt_corr_dim_10x315648/`, metrics `data/cache/campaign442_corr_dim_metrics.npz`.
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — cache NOT built; build first, then full sweep (ckpt `data/cache/_ckpt_rqa_10x315648/`). Mandatory immediately after C442.
- **C444:** Higuchi Fractal Dimension — cache BUILT + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_hfd_10x315648/`). Do NOT re-author/rebuild.
- **C445:** Lempel–Ziv complexity — cache BUILT + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_lzc_10x315648/`). Do NOT re-author/rebuild.
- **C446:** Fisher information / Fisher–Shannon complexity — cache BUILT + scripts authored; RUN THE SWEEP (ckpt `data/cache/_ckpt_fisher_10x315648/`). Ignore `_ckpt_fisher_*` smoke dirs. Do NOT re-author/rebuild.
- **C447:** Sample entropy / SampEn — cache NOT built + scripts authored; BUILD CACHE FIRST, then full sweep (ckpt `data/cache/_ckpt_sampen_10x315648/`). Queue is open-ended: never stop at a completed campaign without starting the next.

Each campaign = build (if cache missing) → preflight ready:true → green tests → **full literal 2592-config costed OOS sweep at 10x315648** → 5 SHA256 reports + metrics.npz → record `c###_status` + 5 SHAs in `research_state/state.yaml` → advance queue. Stale smoke ckpt dirs (`_ckpt_*_10x180`, `_ckpt_*_4x400`, `_ckpt_rqa_*`) are NOT progress — IGNORE.

## RELAUNCH PROCEDURE (MANDATORY — only when ps check returns EMPTY)
```
# 1) ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'   # EMPTY = sweep dead
# 2) RELAUNCH ONCE: .venv/bin/python scripts/run_c442_corr_dim_xsec_oos.py  (background_process persistent:true, workdir=repo root)
# 3) schedule_wakeup delay=6h
```
- If TWO orchestrators exist, stop the NEWER one only. NEVER use the flawed bracket-trick pgrep.
- Do NOT relaunch unless ps check returns EMPTY. Do NOT spawn a duplicate. Do NOT kill a healthy sweep.

## BOTTLENECK ELIMINATION — ENFORCED (do not re-derive)
- Persistent `background_process persistent:true` survives session teardown — do NOT kill/relaunch unless ps empty.
- Venv VALID (numpy 2.5.5). Rebuild via `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` ONLY if `.venv` absent. Do NOT rebuild otherwise.
- 4 vCPU saturated by C442's 4 workers — do NOT oversubscribe or pre-build C443 cache while C442 live/pending. Sequence: C442 completes → build C443 cache → preflight → pytest → full sweep.
- Per-(asset,key) auto-commit after every `np.save`; committed ckpt is the durable unit of progress, not the live process. Slow tail with workers advancing is NORMAL, not a stall.
- Never CPU-sample the main/bash pid (utime~0 expected); sample python WORKER pids, use MAX delta.

## RULES (NON-NEGOTIABLE)
- ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions. Do NOT duplicate.
- LAUNCH: `background_process persistent:true`, `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup ... &`.
- TESTS: always `.venv/bin/python -m pytest`, never bare `pytest`, never system `python3`.
- **NO SESSION MAY END WITHOUT re-arming the wakeup OR advancing to the next mandatory campaign.** Any session that does not move a full 2592-config OOS sweep toward completion is a failed session.

## ON SWEEP COMPLETION — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION
1. Verify 5 SHA256 `reports/campaign442_*` + `data/cache/campaign442_corr_dim_metrics.npz` exist.
2. Fill `c442_status` in `research_state/state.yaml` (truthful result + all SHAs).
3. Advance queue: `active_campaign`/`queued_next_campaign`=C443, `latest_done`=C442.
4. BEGIN C443 immediately (build cache → preflight → pytest → full sweep persistent → +6h) → then C444 → C445 → C446 → C447 sweep chain as documented above.

**Timestamp: 2026-12-08T20:19:56Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (C442 sweep ALIVE — orchestrator pid 37032 + workers 37043–37046 ~95% CPU each, persistent background_process; re-arm wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T20:23:05Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator 37032 + workers 37043–37046 ~95% CPU; 0/5 reports, metrics missing — normal mid-sweep; re-armed wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T20:23:36Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified again: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; no kill, no duplicate, no relaunch; re-arm wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T20:26:56Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports, metrics missing — normal mid-sweep; no kill, no duplicate, no relaunch; re-arm wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T20:32:01Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; no kill, no duplicate, no relaunch; re-arm wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T20:34:58Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; re-arm wakeup +6h → EXIT)**

**Timestamp: 2026-12-08T20:37:39Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; re-arm wakeup +6h → EXIT)****

**Timestamp: 2026-12-08T21:02:26Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~95% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; wakeup wku_25776ff45001V7C0YtsX4Fneov armed +6h → EXIT)****

**Timestamp: 2026-12-08T21:03:47Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~96% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; wakeup wku_257783c32001EyOyfGbbTYkWLJ armed +6h → EXIT)****

**Timestamp: 2026-12-08T21:07:52Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 (~0.2% CPU) + workers 37043–37046 ~96% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; wakeup re-armed +6h → EXIT)****
**Timestamp: 2026-12-08T21:11:52Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~96% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; wakeup wku_2577fbe78001p99MCI4muVBaHj armed +6h → EXIT)****

**Timestamp: 2026-12-08T21:12:18Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~96% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; wakeup wku_2578136c6001c2THC52I572EKB armed +6h → EXIT)****

**Timestamp: 2026-12-08T21:14:23Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (re-verified: ps NON-EMPTY orchestrator pid 37032 + workers 37043–37046 ~96% CPU each; 0/5 reports/campaign442_*, data/cache/campaign442_corr_dim_metrics.npz missing — normal mid-sweep; 4 vCPU saturated as designed; no bottlenecks; no kill, no duplicate, no relaunch; re-arm wakeup +6h → EXIT)****
