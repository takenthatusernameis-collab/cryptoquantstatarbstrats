# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-12-07T10:17:11Z. **State re-verified 2026-12-07T10:17:11Z:** C442 sweep ALIVE — `ps` NON-EMPTY: orchestrator pid 39451 STAT Sl (idle) + workers 39599-39602 STAT R ~96% CPU each; exactly 1 orchestrator, NO duplicate; 0 SHA256 reports + 0 `data/cache/campaign442_corr_dim_metrics.npz` → NOT finished. venv VALID (`.venv/bin/python`, numpy 2.5.5). Cache BUILT + intact (`data/cache/campaign442_corr_dim_5m/`, 10 shards ADA..XRP USDT). git branch `main`, clean tree. 4 vCPU / 15 GiB / 79G free disk. Queue locked C441→C442→C443→C444→C445→C446→C447. C441 COMPLETE (2026-12-04T19:31:29Z, RETRACTED, 0 edge, binding=multiple_testing, dominant tda_m3_placebo 0.1440; 5 SHA256 reports + 80/80 ckpts recorded in `research_state/state.yaml`). NO bottlenecks — 4 workers saturate 4 vCPU as designed; slow tail is normal, not a stall.

## INITIAL TASK MESSAGE (next session — read once, then EXECUTE; do not re-derive)

> **START HERE:** Repo `cryptoquantstatarbstrats` = crypto quant stat-arb. **ONLY progress metric = completed literal-2592-config 10x315648 costed OOS sweep (5 SHA256 reports + metrics.npz).** Placebo seed C442 = 20261442. **EXECUTE EXACTLY — THREE MUTUALLY EXCLUSIVE PATHS:**
>
> **PATH A (ALIVE):** `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'` returns NON-EMPTY → sweep alive → do NOT kill/duplicate → `schedule_wakeup delay=6h` → EXIT.
>
> **PATH B (DEAD, NOT FINISHED):** ps returns EMPTY AND (`reports/campaign442_*` < 5 OR `data/cache/campaign442_corr_dim_metrics.npz` missing) → sweep died again → investigate cause (venv wipe? OOM? segfault?) → relaunch ONCE: `.venv/bin/python scripts/run_c442_corr_dim_xsec_oos.py` as `background_process persistent:true`, workdir=repo root → `schedule_wakeup delay=6h` → EXIT.
>
> **PATH C (FINISHED):** ps returns EMPTY AND 5 SHA256 `reports/campaign442_*` + `data/cache/campaign442_corr_dim_metrics.npz` EXIST → sweep completed → verify all 5 SHAs → fill `c442_status` in `research_state/state.yaml` (COMPLETE_FORMAL_NEGATIVE or edge as warranted) → ADVANCE QUEUE: `active_campaign`=`queued_next_campaign`=C443 `latest_done`=C442 → **BEGIN C443 IMMEDIATELY**: `.venv/bin/python scripts/build_c443_rqa_features.py` → `.venv/bin/python scripts/preflight_c443.py` (ready:true) → `.venv/bin/python -m pytest` (all green) → full sweep `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` (persistent:true, placebo seed 20261443) → `schedule_wakeup delay=6h`.
>
> **FORBIDDEN (any path):** smoke configs (`--smoke`, `--reference-config-only`, `_ckpt_*_10x180`, `_ckpt_*_4x400`), building C443 cache while C442 live/pending relaunch, re-authoring C442–C447 files, ending session without wakeup re-armed OR queue advanced.

**Timestamp: 2026-12-07T10:17:11Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (C442 sweep ALIVE — do NOT kill/duplicate)**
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
