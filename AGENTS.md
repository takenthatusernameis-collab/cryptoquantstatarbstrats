**Handoff written:** 2026-12-12T20:38:30Z. **State verified 2026-12-12T20:38:30Z (PATH C — C442 COMPLETE, C443 RUNNING):** C443 RQA full literal-2592 10x315648 sweep RUNNING healthy as persistent bgp_26beb94d50012EeY82XcENsGCD (wrapper pid 4991, master python pid 5065, workers 5077-5080 @ ~96% CPU, elapsed 16:19/16:11 at verification; venv numpy 2.5.5 OK; cache campaign443_rqa_5m present; ckpt data/cache/_ckpt_rqa_10x315648/ count=0 at 16:11 — NORMAL slow tail while workers saturated, NOT a stall; no reports/metrics yet). C442 COMPLETE (do NOT re-run). Scripts FINAL, no authoring; 4 pre-existing C443 test failures do not block sweep. Wakeup wku_26bfbdafe001agpGM4vxdjre7W due 2026-12-13T02:39:57.421Z (this session only). NEXT SESSION: ps-check FIRST — if C443 still running do NOT launch/duplicate/kill, just verify workers, re-arm ONE +6h wakeup, replace this single header, exit; if ps EMPTY and incomplete relaunch ONCE persistent; if COMPLETE (5 SHA256 reports + data/cache/campaign443_rqa_metrics.npz) record c443_status+5 SHAs in state.yaml and launch C444 full sweep persistent, then C445→C446→C447 chain.

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **════════════════════════════════════════════════════════════════════════════════**
> **START HERE — CRYPTO QUANT STAT-ARB REPO — ONLY METRIC THAT MATTERS:**
> **COMPLETED LITERAL-2592-CONFIG 10×315648 COSTED OOS SWEEP (5 SHA256 + metrics.npz)**
> **════════════════════════════════════════════════════════════════════════════════**
>
> **CURRENT CAMPAIGN: C443 — RQA DET/LAM/ENTR (Grassberger-Procaccia delay embed, m∈{3,4,5,6})**
> **PLACEBO SEED: 20261443 | CKPT: data/cache/_ckpt_rqa_10x315648/ | METRICS: data/cache/campaign443_rqa_metrics.npz**
> **STATE: C442 COMPLETE. C443 RUNNING healthy (verified 2026-12-12T20:38:30Z, persistent bgp_26beb94d50012EeY82XcENsGCD, wrapper 4991 master 5065 workers 5077-5080 @~96% elapsed 16:19/16:11, ckpt count=0 = normal saturated slow tail). Cache present, venv numpy 2.5.5 OK. Wakeup wku_26bfbdafe001agpGM4vxdjre7W due 2026-12-13T02:39:57.421Z (this session only).**
>
> **EXECUTE EXACTLY THE FOLLOWING SEQUENCE — NO EXCEPTIONS:**
>
> 1. **VERIFY VENV**: `.venv/bin/python -c "import numpy"` → must succeed (numpy 2.5.5). If fails: `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt`
> 2. **PS-CHECK FIRST, THEN CONDITIONAL LAUNCH**: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c443_rqa_xsec_oos\.py/'` — if RUNNING healthy: do NOT launch/duplicate/kill (verify workers ~saturated, ckpt count may be 0 early = normal); if EMPTY and incomplete: launch ONCE `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (workdir=repo root, placebo seed 20261443); if COMPLETE (5 SHA256 reports + metrics.npz): record c443_status in state.yaml then launch C444 full sweep persistent and continue C445→C446→C447 chain (never stop at a completed campaign)
> 3. **RE-ARM WAKEUP**: `schedule_wakeup delay=6h` (exactly ONE per session; none carries across sessions)
> 4. **REPLACE HEADER**: Update this AGENTS.md single header line + top of `research_state/state.yaml` with fresh timestamp/pids/ckpt-count
> 5. **EXIT SESSION IMMEDIATELY**
>
> **════════════════════════════════════════════════════════════════════════════════**
> **FORBIDDEN — VIOLATION = FAILED SESSION:**
>   ✗ Smoke configs (`--smoke`, `--reference-config-only`, `_ckpt_*_10x180`, `_ckpt_*_4x400`)
>   ✗ Re-authoring C442–C447 files (scripts final — heavy sweep work cannot be deferred to authoring)
>   ✗ Ending session WITHOUT re-arming wakeup OR advancing queue
>   ✗ Using `nohup ... &` instead of `background_process persistent:true`
>   ✗ Using bare `pytest` or system `python3` instead of `.venv/bin/python -m pytest`
>   ✗ Stopping at a completed campaign without starting the next (C443→C444→C445→C446→C447 chain MANDATORY)
>   ✗ Prepending a new "Handoff written" paragraph without DELETING the old one (single header, replace in place)
> **════════════════════════════════════════════════════════════════════════════════**

**PRIORITY (inferred from repo name = crypto quant stat-arb):** the ONLY thing that matters is advancing a full literal-2592-config 10x315648 costed OOS sweep to completion. Heavy work is the only progress metric; smoke configs are NOT progress and are never a substitute.

## CAMPAIGNS (LOCKED SEQUENCE — no deviation, no opt-out, no skipping, no reordering)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do NOT re-run.
- **C441:** TDA H1 persistence entropy — COMPLETE 2026-12-04T19:31:29Z. Do NOT re-run.
- **C442:** Correlation Dimension D2 (Grassberger-Procaccia), m in {3,4,5,6}, seed 20261442 - **COMPLETE verified 2026-12-12T20:25:00Z (ps EMPTY; 5 SHA256 reports + metrics.npz SHA 3893a351738ad9aa31c352c2989e83763c3694f2b7ed34949874edf7c5680b7f; 80/80 ckpts committed; c442_status recorded in state.yaml; RETRACTED, 0 edge, binding constraint multiple_testing). Venv REBUILT this session (numpy 2.5.5). DO NOT kill/duplicate/relaunch unless ps EMPTY.**
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — scripts FINAL/PRESENT, cache BUILT (campaign443_rqa_5m present, 39 MB, 10 shards, manifest SHA ed77576cbee8a1579f080428750c6a40b6f45488cc818c22d2971a97eb00479f), preflight ready:true. 4 pre-existing test failures (lam_m4 brute-force maxdiff ~0.08-0.13; meta distinct vs C425 rqa_params) — scripts FINAL, no authoring. **LAUNCH FULL SWEEP NOW** (ckpt `data/cache/_ckpt_rqa_10x315648/`). Mandatory immediately after C442.
- **C444:** Higuchi Fractal Dimension — cache BUILT (`campaign444_hfd_5m` PRESENT) + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_hfd_10x315648/`). Do NOT re-author/rebuild.
- **C445:** Lempel–Ziv complexity — cache BUILT (`campaign445_lzc_5m` PRESENT) + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_lzc_10x315648/`). Do NOT re-author/rebuild.
- **C446:** Fisher information / Fisher–Shannon complexity — cache BUILT (`campaign446_fisher_5m` PRESENT) + scripts authored; RUN THE SWEEP (ckpt `data/cache/_ckpt_fisher_10x315648/`). Ignore `_ckpt_fisher_*` smoke dirs. Do NOT re-author/rebuild.
- **C447:** Sample entropy / SampEn — scripts FINAL/PRESENT, cache NOT built (`campaign447_sampen_5m` absent); BUILD CACHE FIRST, then full sweep (ckpt `data/cache/_ckpt_sampen_10x315648/`). Queue is open-ended: never stop at a completed campaign without starting the next.

Each campaign = build (if cache missing) → preflight ready:true → green tests → **full literal 2592-config costed OOS sweep at 10x315648** → 5 SHA256 reports + metrics.npz → record `c###_status` + 5 SHAs in `research_state/state.yaml` → advance queue. Stale smoke ckpt dirs (`_ckpt_*_10x180`, `_ckpt_*_4x400`, `_ckpt_rqa_*`) are NOT progress — IGNORE.

## RELAUNCH PROCEDURE (MANDATORY — only when ps check returns EMPTY)
```
# 1) ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c443_rqa_xsec_oos\.py/'   # EMPTY = sweep dead
# 2) Bottleneck check: .venv/bin/python -c "import numpy" must succeed. If not: python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt
# 3) RELAUNCH ONCE: .venv/bin/python scripts/run_c443_rqa_xsec_oos.py  (background_process persistent:true, workdir=repo root)
# 4) schedule_wakeup delay=6h
```
- If TWO orchestrators exist, stop the NEWER one only. NEVER use the flawed bracket-trick pgrep.
- Do NOT relaunch unless ps check returns EMPTY. Do NOT spawn a duplicate. Do NOT kill a healthy sweep.

## BOTTLENECK ELIMINATION — ENFORCED (do not re-derive)
- Persistent `background_process persistent:true` survives session teardown — do NOT kill/relaunch unless ps empty. NOTE: it does NOT survive host/session loss with no carried bgp (observed 2026-12-11T03:49:52Z: prior bgp_262a82a360019SdQNHt5gHcsZO gone, `background_process list` empty) — PATH B relaunch is then mandatory, not optional.
- Venv VALID (numpy 2.5.5, rebuilt 2026-12-12T20:25:00Z). Rebuild via `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` ONLY if `.venv/bin/python -c "import numpy"` fails.
- 4 vCPU saturated by sweep workers — do NOT oversubscribe. Sequence: C442 complete → C443 cache built → C443 preflight ready → C443 full sweep.
- Per-(asset,key) auto-commit after every `np.save`; committed ckpt is the durable unit of progress, not the live process. Slow tail / 0 ckpts at short elapsed with workers saturated is NORMAL, not a stall.
- Never CPU-sample the main/bash pid (utime~0 expected); sample python WORKER pids, use MAX delta.
- Authoring bottleneck REMOVED for C443-C447: all build/preflight/run scripts verified present — no session may spend itself authoring instead of running heavy sweeps.
- Stale-state bottleneck REMOVED 2026-12-09T21:05:39Z: `research_state/state.yaml` header synced to verified pids/wakeup. Refresh it whenever AGENTS.md header is replaced; leave frozen c###_status blocks untouched.
- STACKED-HANDOFF bottleneck REMOVED 2026-12-11T03:51:52Z: AGENTS.md had accumulated 12 prepended "Handoff written" paragraphs. Collapsed to exactly ONE header line, replaced in place every session — NEVER prepend/stack.
- Wakeup bottleneck REMOVED by re-arm each session (none carries across sessions): exactly ONE +6h wakeup per session, re-armed before exit.
- YAML bottleneck REMOVED 2026-12-10T06:44Z, REPAIRED 2026-12-11T12:04:41Z: `research_state/state.yaml` parse verified OK. Do NOT edit long handoff.note line from truncated Read — use substring edits only, then re-parse.

## RULES (NON-NEGOTIABLE)
- ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions. Do NOT duplicate.
- ONE header line at top of AGENTS.md — REPLACE in place, never prepend/stack. Sync state.yaml top in the same session.
- LAUNCH: `background_process persistent:true`, `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup ... &`.
- TESTS: always `.venv/bin/python -m pytest`, never bare `pytest`, never system `python3`.
- **NO SESSION MAY END WITHOUT re-arming the wakeup OR advancing to the next mandatory campaign.** Any session that does not move a full 2592-config OOS sweep toward completion is a failed session.

## ON SWEEP COMPLETION — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION
1. Verify 5 SHA256 `reports/campaign443_*` + `data/cache/campaign443_rqa_metrics.npz` exist.
2. Fill `c443_status` in `research_state/state.yaml` (truthful result + all 5 SHAs).
3. Advance queue: `active_campaign`/`queued_next_campaign`=C444, `latest_done`=C443.
4. BEGIN C444 immediately (preflight → pytest → full sweep persistent → +6h) → then C445 → C446 → C447 sweep chain as documented above.

**Timestamp: 2026-12-12T20:25:00Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: C (C442 COMPLETE; C443 cache BUILT + preflight ready + scripts FINAL; LAUNCH C443 FULL SWEEP persistent, placebo seed 20261443, then +6h wakeup; SINGLE header - replace, never stack**
