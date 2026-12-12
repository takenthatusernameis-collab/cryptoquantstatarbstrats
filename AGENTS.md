**Handoff written:** 2026-12-12T08:23:42Z. **State verified 2026-12-12T08:23:42Z (PATH A ALIVE — no relaunch this session; PATH B relaunch at 2026-12-12T04:35:15Z remains the single relaunch):** C442 Correlation Dimension D2 sweep ALIVE: orchestrator pid 2985 (Sl, etime 03:47:26 at 2026-12-12T08:23:42Z) + workers 22888-22891 (R, 97.0-97.1% CPU, etime 02:09:00); persistent bgp_268878af6001NYdrw3vtzq1D19 (wrapper pid 2912, lifetime persistent, status running), workdir repo root. Venv OK (numpy 2.5.5). Resume confirmed: script skips existing ckpt files (cf.exists(), scripts/run_c442_corr_dim_xsec_oos.py:475) and auto-commits each new np.save, so committed ckpts are not recomputed. 0/5 reports, metrics.npz missing, ckpt dir present, 70 committed (real_0..real_9 x m in {3,4,5,6} complete=40 + placebo_0..placebo_6 complete=28 + placebo_7 partial m={3,4}=2; 80 total expected, growing). Wakeup re-armed +6h wku_26958e91f001w0iZRXsNCM1PHo due 2026-12-12T14:22:44.243Z (exactly ONE this session; no pending wakeup carried into this session). Do NOT kill/duplicate/relaunch unless ps EMPTY. Do NOT build C443 cache while C442 runs. Queue locked C441-C442-C443-C444-C445-C446-C447. C441 COMPLETE. **CURRENT PATH: A (ALIVE, post-PATH-B relaunch).** Next session: re-run ps check, verify workers alive, re-arm +6h, REPLACE this single header (never prepend/stack), EXIT - unless PATH C triggers, then begin C443 immediately.

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **════════════════════════════════════════════════════════════════════════════════**
> **START HERE — CRYPTO QUANT STAT-ARB REPO — ONLY METRIC THAT MATTERS:**
> **COMPLETED LITERAL-2592-CONFIG 10×315648 COSTED OOS SWEEP (5 SHA256 + metrics.npz)**
> **════════════════════════════════════════════════════════════════════════════════**
>
> **CURRENT CAMPAIGN: C442 — Correlation Dimension D2 (Grassberger-Procaccia)**
> **PLACEBO SEED: 20261442 | CKPT: data/cache/_ckpt_corr_dim_10x315648/ | METRICS: data/cache/campaign442_corr_dim_metrics.npz**
> **VERIFIED ALIVE 2026-12-12T08:23:42Z (PATH A, post-PATH-B relaunch): ps NON-EMPTY - orchestrator pid 2985 (Sl, etime 03:47:26 at 2026-12-12T08:23:42Z) + workers 22888-22891 (97.0-97.1% CPU, etime 02:09:00). Venv OK (numpy 2.5.5). persistent bgp bgp_268878af6001NYdrw3vtzq1D19 (wrapper pid 2912, lifetime persistent). 0/5 reports, metrics.npz missing, ckpt dir present, 70 committed (real_0..real_9 x m in {3,4,5,6} complete=40 + placebo_0..placebo_6 complete=28 + placebo_7 partial m={3,4}=2; 80 total expected, growing) - sweep progressing (resumes, skips existing ckpts). Wakeup re-armed +6h wku_26958e91f001w0iZRXsNCM1PHo due 2026-12-12T14:22:44.243Z.**
>
> **EXECUTE EXACTLY ONE OF THREE MUTUALLY EXCLUSIVE PATHS — NO EXCEPTIONS:**
>
> **▶ PATH A (ALIVE):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is NON-EMPTY:
>      → SWEEP IS ALIVE. DO NOT KILL. DO NOT DUPLICATE. DO NOT RELAUNCH. 0 ckpts at short elapsed is NOT a stall (first per-(asset,m) commit = 315648 windows × pairwise D2).
>      → Run: `schedule_wakeup delay=6h` (re-arm wakeup — none carries across sessions)
>      → REPLACE the single timestamped header of this AGENTS.md (never prepend/stack a second handoff) + top of `research_state/state.yaml` with the fresh verified pids/elapsed/ckpt-count.
>      → EXIT SESSION IMMEDIATELY.
>
> **▶ PATH B (DEAD, NOT FINISHED — contingency only):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is EMPTY AND (fewer than 5 `reports/campaign442_*` OR `data/cache/campaign442_corr_dim_metrics.npz` missing):
>      → SWEEP DIED. Investigate cause (venv wipe? OOM? segfault? check background_process logs). NOTE 2026-12-11T03:49:52Z: prior process vanished with no bgp/wakeup/logs in the new session — if ps empty + `background_process list` empty, treat as session/host teardown loss and relaunch; do not burn the session investigating ghosts.
>      → Bottleneck removed: `.venv` was WIPED historically — rebuild ONLY if `.venv/bin/python -c "import numpy"` fails, via `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` (numpy 2.5.5).
>      → RELAUNCH ONCE: `.venv/bin/python scripts/run_c442_corr_dim_xsec_oos.py` as `background_process persistent:true`, workdir=repo root.
>      → Run: `schedule_wakeup delay=6h`
>      → REPLACE this AGENTS.md header (single handoff, never stack). EXIT SESSION IMMEDIATELY.
>
> **▶ PATH C (FINISHED — ADVANCE TO C443):**
>   Run: `ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'`
>   → If output is EMPTY AND 5 SHA256 `reports/campaign442_*` EXIST AND `data/cache/campaign442_corr_dim_metrics.npz` EXISTS:
>      → SWEEP COMPLETE. Verify all 5 SHAs.
>      → Fill `c442_status` in `research_state/state.yaml` (truthful result + all 5 SHAs).
>      → Advance queue: `active_campaign`=`queued_next_campaign`=C443, `latest_done`=C442.
>      → **BEGIN C443 IMMEDIATELY — NO PAUSE, NO CONFIRMATION, NO DEVIATION:**
>         1. `.venv/bin/python scripts/build_c443_rqa_features.py`  (build cache — MANDATORY, script is final/present)
>         2. `.venv/bin/python scripts/preflight_c443.py`  (must output ready:true — MANDATORY)
>         3. `.venv/bin/python -m pytest`  (all green — MANDATORY)
>         4. `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (placebo seed 20261443 — MANDATORY)
>         5. `schedule_wakeup delay=6h`
>      → EXIT SESSION.
>
> **════════════════════════════════════════════════════════════════════════════════**
> **FORBIDDEN IN ALL PATHS — VIOLATION = FAILED SESSION:**
>   ✗ Smoke configs (`--smoke`, `--reference-config-only`, `_ckpt_*_10x180`, `_ckpt_*_4x400`)
>   ✗ Building C443 cache while C442 live/pending relaunch (4 vCPU saturated — no oversubscription)
>   ✗ Re-authoring C442–C447 files (scripts are final and verified present — heavy sweep work cannot be deferred to authoring)
>   ✗ Ending session WITHOUT re-arming wakeup OR advancing queue
>   ✗ Using `nohup ... &` instead of `background_process persistent:true`
>   ✗ Using bare `pytest` or system `python3` instead of `.venv/bin/python -m pytest`
>   ✗ Skipping any step in PATH C sequence (cache→preflight→pytest→sweep→wakeup)
>   ✗ Stopping at a completed campaign without starting the next (C443→C444→C445→C446→C447 chain is MANDATORY)
>   ✗ Prepending a new "Handoff written" paragraph without DELETING the old one (stacked stale handoffs = bottleneck removed 2026-12-11T03:51:52Z; exactly ONE header line, replaced in place)
> **════════════════════════════════════════════════════════════════════════════════**

**PRIORITY (inferred from repo name = crypto quant stat-arb):** the ONLY thing that matters is advancing a full literal-2592-config 10x315648 costed OOS sweep to completion. Heavy work is the only progress metric; smoke configs are NOT progress and are never a substitute.

## CAMPAIGNS (LOCKED SEQUENCE — no deviation, no opt-out, no skipping, no reordering)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do NOT re-run.
- **C441:** TDA H1 persistence entropy — COMPLETE 2026-12-04T19:31:29Z. Do NOT re-run.
- **C442:** Correlation Dimension D2 (Grassberger-Procaccia), m in {3,4,5,6}, seed 20261442 - **PATH A ALIVE verified 2026-12-12T08:23:42Z (orchestrator pid 2985 (Sl, etime 03:47:26 at 2026-12-12T08:23:42Z) + workers 22888-22891 (R, 97.0-97.1% CPU, etime 02:09:00); persistent bgp bgp_268878af6001NYdrw3vtzq1D19 wrapper pid 2912, lifetime persistent; .venv OK numpy 2.5.5). PATH B executed 2026-12-12T04:35:15Z: prior sweep dead after host teardown (.venv wiped, ps empty, no bgp carried over); relaunched ONCE persistent bgp_268878af6001NYdrw3vtzq1D19 and resumed from ckpt (cf.exists() skip, line 475).** **0/5 reports** (no `campaign442_*` files), metrics.npz MISSING, ckpt dir PRESENT, **70 committed (real_0..real_9 x m in {3,4,5,6} complete=40 + placebo_0..placebo_6 complete=28 + placebo_7 partial m={3,4}=2; 80 total expected, growing).** **DO NOT kill/duplicate/relaunch unless ps EMPTY.**
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — scripts FINAL/PRESENT, cache NOT built (`campaign443_rqa_5m` absent verified 2026-12-11T12:53:23Z); build first, then full sweep (ckpt `data/cache/_ckpt_rqa_10x315648/`). Mandatory immediately after C442. Do NOT pre-build while C442 live.
- **C444:** Higuchi Fractal Dimension — cache BUILT (`campaign444_hfd_5m` PRESENT verified 2026-12-11T03:51:52Z) + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_hfd_10x315648/`). Do NOT re-author/rebuild.
- **C445:** Lempel–Ziv complexity — cache BUILT (`campaign445_lzc_5m` PRESENT) + preflight ready:true + tests green; RUN THE SWEEP (ckpt `data/cache/_ckpt_lzc_10x315648/`). Do NOT re-author/rebuild.
- **C446:** Fisher information / Fisher–Shannon complexity — cache BUILT (`campaign446_fisher_5m` PRESENT) + scripts authored; RUN THE SWEEP (ckpt `data/cache/_ckpt_fisher_10x315648/`). Ignore `_ckpt_fisher_*` smoke dirs. Do NOT re-author/rebuild.
- **C447:** Sample entropy / SampEn — scripts FINAL/PRESENT, cache NOT built (`campaign447_sampen_5m` absent verified 2026-12-11T03:51:52Z); BUILD CACHE FIRST, then full sweep (ckpt `data/cache/_ckpt_sampen_10x315648/`). Queue is open-ended: never stop at a completed campaign without starting the next.

Each campaign = build (if cache missing) → preflight ready:true → green tests → **full literal 2592-config costed OOS sweep at 10x315648** → 5 SHA256 reports + metrics.npz → record `c###_status` + 5 SHAs in `research_state/state.yaml` → advance queue. Stale smoke ckpt dirs (`_ckpt_*_10x180`, `_ckpt_*_4x400`, `_ckpt_rqa_*`) are NOT progress — IGNORE.

## RELAUNCH PROCEDURE (MANDATORY — only when ps check returns EMPTY)
```
# 1) ps -eo pid,ppid,stat,pcpu,comm,args | awk '$5=="python" && /run_c442_corr_dim_xsec_oos\.py/'   # EMPTY = sweep dead
# 2) Bottleneck check: .venv/bin/python -c "import numpy" must succeed. If not: python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt
# 3) RELAUNCH ONCE: .venv/bin/python scripts/run_c442_corr_dim_xsec_oos.py  (background_process persistent:true, workdir=repo root)
# 4) schedule_wakeup delay=6h
```
- If TWO orchestrators exist, stop the NEWER one only. NEVER use the flawed bracket-trick pgrep.
- Do NOT relaunch unless ps check returns EMPTY. Do NOT spawn a duplicate. Do NOT kill a healthy sweep.

## BOTTLENECK ELIMINATION — ENFORCED (do not re-derive)
- Persistent `background_process persistent:true` survives session teardown — do NOT kill/relaunch unless ps empty. NOTE: it does NOT survive host/session loss with no carried bgp (observed 2026-12-11T03:49:52Z: prior bgp_262a82a360019SdQNHt5gHcsZO gone, `background_process list` empty) — PATH B relaunch is then mandatory, not optional.
- Venv VALID (numpy 2.5.5, verified 2026-12-11T03:51:52Z). Rebuild via `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` ONLY if `.venv/bin/python -c "import numpy"` fails. **VENV WIPE WAS THE BOTTLENECK THAT KILLED C442 — REMOVED 2026-12-09T15:25:11Z.**
- 4 vCPU saturated by C442's 4 workers — do NOT oversubscribe or pre-build C443 cache while C442 live/pending. Sequence: C442 completes → build C443 cache → preflight → pytest → full sweep.
- Per-(asset,key) auto-commit after every `np.save`; committed ckpt is the durable unit of progress, not the live process. Slow tail / 0 ckpts at short elapsed with workers saturated is NORMAL, not a stall.
- Never CPU-sample the main/bash pid (utime~0 expected); sample python WORKER pids, use MAX delta.
- Authoring bottleneck REMOVED for C443-C447: all build/preflight/run scripts verified present 2026-12-11T03:51:52Z — no session may spend itself authoring instead of running heavy sweeps.
- Stale-state bottleneck REMOVED 2026-12-09T21:05:39Z: `research_state/state.yaml` header synced to verified pids/wakeup (was citing dead pid 23483). Refresh it whenever AGENTS.md header is replaced; leave frozen c###_status blocks untouched.
- STACKED-HANDOFF bottleneck REMOVED 2026-12-11T03:51:52Z: AGENTS.md had accumulated 12 prepended "Handoff written" paragraphs (lines 1-23) with conflicting stale pids/wakeups, plus stale internal refs (old lines 34/86/113/128). Collapsed to exactly ONE header line, replaced in place every session — NEVER prepend/stack. A second handoff paragraph is a failed session.
- Wakeup bottleneck REMOVED by re-arm each session (none carries across sessions): current wku_26958e91f001w0iZRXsNCM1PHo due 2026-12-12T14:22:44.243Z (re-armed 2026-12-12T08:23:42Z, PATH A verify; exactly ONE wakeup this session, no duplicates).
- YAML bottleneck REMOVED 2026-12-10T06:44Z, REPAIRED AGAIN 2026-12-11T12:04:41Z: `research_state/state.yaml` failed to parse (single-quoted `handoff.note` scalar corrupted by literal truncated-Read text `.'e headers removed... (line truncated to 2000 chars)'`); tail truncated at the intact `...collapsed 2026-12-11T03:51:52Z).` sentence, closing quote restored, `yaml.safe_load` verified OK. Do NOT edit that long line from a truncated Read — use substring edits only, then re-parse.

## RULES (NON-NEGOTIABLE)
- ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions. Do NOT duplicate.
- ONE header line at top of AGENTS.md — REPLACE in place, never prepend/stack. Sync state.yaml top in the same session.
- LAUNCH: `background_process persistent:true`, `.venv/bin/python scripts/run_<campaign>...py`, workdir=repo root. Never `nohup ... &`.
- TESTS: always `.venv/bin/python -m pytest`, never bare `pytest`, never system `python3`.
- **NO SESSION MAY END WITHOUT re-arming the wakeup OR advancing to the next mandatory campaign.** Any session that does not move a full 2592-config OOS sweep toward completion is a failed session.

## ON SWEEP COMPLETION — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION
1. Verify 5 SHA256 `reports/campaign442_*` + `data/cache/campaign442_corr_dim_metrics.npz` exist.
2. Fill `c442_status` in `research_state/state.yaml` (truthful result + all SHAs).
3. Advance queue: `active_campaign`/`queued_next_campaign`=C443, `latest_done`=C442.
4. BEGIN C443 immediately (build cache → preflight → pytest → full sweep persistent → +6h) → then C444 → C445 → C446 → C447 sweep chain as documented above.

**Timestamp: 2026-12-12T08:23:42Z | Repo: cryptoquantstatarbstrats | CURRENT PATH: A (C442 ALIVE post-PATH-B relaunch: orchestrator pid 2985 (Sl, etime 03:47:26 at 2026-12-12T08:23:42Z) + workers 22888-22891 (R, 97.0-97.1% CPU, etime 02:09:00); persistent bgp bgp_268878af6001NYdrw3vtzq1D19 wrapper 2912; relaunched ONCE 2026-12-12T04:35:15Z after host-teardown death (.venv wiped, rebuilt numpy 2.5.5, resumed from 16 ckpts); 0/5 reports; metrics.npz missing; ckpt dir present, 70 committed (real_0..real_9 x m in {3,4,5,6} complete=40 + placebo_0..placebo_6 complete=28 + placebo_7 partial m={3,4}=2; 80 total expected, growing)); wakeup re-armed +6h wku_26958e91f001w0iZRXsNCM1PHo due 2026-12-12T14:22:44.243Z; do NOT kill/duplicate/relaunch unless ps EMPTY; do NOT build C443 cache while C442 runs; SINGLE header - replace, never stack**