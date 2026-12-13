**Handoff written:** 2026-12-13T00:32:05Z. **State verified 2026-12-13T00:29:23Z (PATH C — C442 COMPLETE, C443 RUNNING):** C443 RQA full literal-2592 10x315648 sweep RUNNING healthy (master python pid 5065, workers 5077-5080 @ ~96% CPU, elapsed ~4h07m; venv numpy 2.5.5 OK; ckpt count=16, last 2026-12-12T23:53:20Z, ~52min/asset cadence = normal; no reports/metrics yet). C442 COMPLETE (do NOT re-run). Scripts FINAL C443–C447 verified present 2026-12-13T00:30Z (run_c444_hfd/c445_lzc/c446_fisher/c447_sampen + build/preflight_c447 all exist; C444-C446 caches BUILT; C447 cache absent and runner does NOT auto-build — `verify_cache()` fatals at run_c447_sampen_xsec_oos.py:586 if meta missing, so at C447 turn run `.venv/bin/python scripts/build_c447_sampen_features.py && .venv/bin/python scripts/preflight_c447.py` FIRST, then sweep; prior auto-build claim CORRECTED 2026-12-13T00:32Z); no smoke substitutes, single-header handoff. Wakeup re-armed +6h due 2026-12-13T06:32:05Z. NEXT SESSION: ps-check FIRST — if C443 still running do NOT launch/duplicate/kill; if EMPTY+incomplete relaunch ONCE persistent; if COMPLETE record c443_status + 5 SHAs then launch C444 and continue chain to C447.

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **START HERE — CRYPTO QUANT STAT-ARB REPO — ONLY METRIC THAT MATTERS:** the ONLY progress metric is advancing the locked campaign chain to full literal-2592-config 10×315648 costed OOS sweeps; smoke configs are NOT progress and are never a substitute.

> **CURRENT CAMPAIGN: C443 — RQA DET/LAM/ENTR (Grassberger-Procaccia delay embed, m∈{3,4,5,6}), seed 20261443; CKPT: data/cache/_ckpt_rqa_10x315648/; METRICS: data/cache/campaign443_rqa_metrics.npz; STATE: C443 RUNNING (do NOT relaunch unless ps check EMPTY and incomplete).**

> **EXECUTE EXACTLY THE FOLLOWING SEQUENCE — NO EXCEPTIONS:**
>
> 1. **VERIFY VENV**: `.venv/bin/python -c "import numpy"` → must succeed (numpy 2.5.5). If fails: `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt`
> 2. **PS-CHECK FIRST, THEN CONDITIONAL LAUNCH**: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c443_rqa_xsec_oos\.py/'` — if RUNNING healthy: do NOT launch/duplicate/kill (verify workers ~saturated, ckpt count may be 0 early = normal); if EMPTY and incomplete: launch ONCE `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (workdir=repo root, placebo seed 20261443); if COMPLETE (5 SHA256 reports + metrics.npz): record c443_status in state.yaml then launch C444 full sweep persistent and continue the C444→C445→C446→C447 chain (never stop at a completed campaign).
> 3. **RE-ARM WAKEUP**: `schedule_wakeup delay=6h` (exactly ONE per session; none carries across sessions).
> 4. **REPLACE HEADER**: update this AGENTS.md single header line + top of `research_state/state.yaml` with fresh timestamp/pids/ckpt-count.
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
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — scripts FINAL, cache BUILT, preflight ready:true; RUNNING (do not relaunch unless ps EMPTY and incomplete).
- **C444:** Higuchi Fractal Dimension — cache BUILT, preflight ready:true; RUN THE SWEEP (ckpt `data/cache/_ckpt_hfd_10x315648/`).
- **C445:** Lempel–Ziv complexity — cache BUILT, preflight ready:true; RUN THE SWEEP (ckpt `data/cache/_ckpt_lzc_10x315648/`).
- **C446:** Fisher information / Fisher–Shannon complexity — cache BUILT (ignore `_ckpt_fisher_*` smoke dirs); RUN THE SWEEP (ckpt `data/cache/_ckpt_fisher_10x315648/`).
- **C447:** Sample entropy / SampEn — scripts FINAL; cache NOT built (`campaign447_sampen_5m` absent) and runner does NOT auto-build (`verify_cache()` fatals at run_c447_sampen_xsec_oos.py:586 if meta missing; prior auto-build claim was FALSE, corrected 2026-12-13T00:32Z); at C447 turn run `.venv/bin/python scripts/build_c447_sampen_features.py && .venv/bin/python scripts/preflight_c447.py` FIRST (require ready:true), then RUN THE SWEEP (ckpt `data/cache/_ckpt_sampen_10x315648/`).

Each campaign = build (if cache missing) → preflight ready:true → green tests → **full literal 2592-config 10x315648 costed OOS sweep** → 5 SHA256 reports + metrics.npz → record `c###_status` + 5 SHAs in `research_state/state.yaml` → advance queue. Stale smoke ckpt dirs (`_ckpt_*_10x180`, `_ckpt_*_4x400`, `_ckpt_rqa_*`) are NOT progress — IGNORE.

## RULES (NON-NEGOTIABLE)
- ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions.
- ONE header line at top of AGENTS.md — REPLACE in place, never prepend/stack. Sync state.yaml top in the same session.
- LAUNCH: `background_process persistent:true`, `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup`.
- TESTS: always `.venv/bin/python -m pytest`.
- Do not kill or relaunch a healthy sweep. If two orchestrators exist, stop the NEWER one only.
- Per-(asset,key) auto-commit after every `np.save`; committed ckpt is the durable unit of progress. Slow tail / 0 ckpts at short elapsed with workers saturated is NORMAL, not a stall.
- Never CPU-sample the main/bash pid; sample python WORKER pids, use MAX delta.

## ON SWEEP COMPLETION (apply per campaign N)
1. Verify 5 SHA256 `reports/campaignN_*` + `data/cache/campaignN_metrics.npz` exist.
2. Fill `cN_status` in `research_state/state.yaml` (truthful result + all 5 SHAs).
3. Advance queue: `active_campaign`/`queued_next_campaign` = next, `latest_done` = N.
4. BEGIN the next campaign immediately (preflight → pytest → full sweep persistent → +6h).
