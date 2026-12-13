**Handoff written:** 2026-12-13T08:37:03Z. **State verified 2026-12-13T08:37:03Z (PATH C - C443 RESUMED healthy after fresh-host loss, 24/80 ckpts):** C443 RQA full literal-2592 10x315648 sweep RELAUNCHED healthy this session (background_process `bgp_26e8ad960001Isx1dSzLd6cXFb` persistent, wrapper pid 3137, master python pid 3216, workers 3230-3233 @ ~98% CPU; venv RECREATED numpy 2.5.5/pandas 3.1.2/scipy 1.18.1 OK; ckpt count=24/80 = real panel 24/40 done (`real_0_*`..`real_5_*`, last committed `real_5_6.npy`), placebo 0/40 not yet started - expected order: finish `real_6_*`..`real_9_*`, then `placebo_*`, panel done at 80/80, then OOS scoring; ~52min per 4-series batch, remaining 56 series ~5h+scoring, so the +6h wakeup may fire before completion - NORMAL, not a stall; no reports/metrics yet = incomplete). C442 COMPLETE (do NOT re-run). BOTTLENECK FOUND+FIXED THIS SESSION (2026-12-13T08:31Z fresh host, uptime 11min): BOTH `.venv` (absent) AND the prior persistent bg process (`bgp_26beb94d50012EeY82XcENsGCD`, `background_process list` EMPTY, ps EMPTY) were lost despite `persistent:true` - only the per-ckpt git commits (24/80) survived. NEVER assume `.venv` or a background process survives a new session/host: step 1 recreates venv if import fails, step 2 ps-checks `$6` and relaunches ONCE if EMPTY+incomplete (restart resumes, skips finished series). Retained fixes: ps-check awk `$6` comm field (not `$5` etime); C443 total scale 80 ckpts (40 real + 40 placebo, placebo only after real_9); C447 cache NOT auto-built (runner fatals at run_c447_sampen_xsec_oos.py:586 if meta missing - at C447 turn run build+preflight FIRST, never while C443 saturates 4 vCPUs); lightweight-only checks (no preflight/pytest/cache-builds) while sweep saturates CPUs. Scripts FINAL C443-C447 present (run_c444_hfd/c445_lzc/c446_fisher/c447_sampen + build/preflight_c447; C444-C446 caches BUILT `campaign444_hfd_5m`/`campaign445_lzc_5m`/`campaign446_fisher_5m`; C447 cache absent); no smoke substitutes, single-header handoff. Wakeup re-armed +6h due 2026-12-13T14:36:46Z (`wku_26e8c1f51001PKelJDIoGLKJiW`, this session only). NEXT SESSION: venv check FIRST (recreate if missing) then ps-check $6 - if C443 still running do NOT launch/duplicate/kill, lightweight checks only; if EMPTY+incomplete relaunch ONCE persistent (ckpt resume skips finished series); if COMPLETE (80/80 ckpts + 5 SHA256 reports + metrics.npz) record c443_status + 5 SHAs in state.yaml then launch C444 and continue chain C444->C445->C446->C447 in same session.

## INITIAL TASK MESSAGE (next session — READ ONCE, THEN EXECUTE IMMEDIATELY; DO NOT RE-DERIVE, DO NOT DEVIATE)

> **START HERE — CRYPTO QUANT STAT-ARB REPO (cryptoquantstatarbstrats) — ONLY METRIC THAT MATTERS:** the ONLY progress metric is advancing the locked campaign chain to full literal-2592-config 10×315648 costed OOS sweeps; smoke configs are NOT progress and are never a substitute.

> **CURRENT CAMPAIGN: C443 — RQA DET/LAM/ENTR (Grassberger-Procaccia delay embed, m∈{3,4,5,6}), seed 20261443; CKPT: data/cache/_ckpt_rqa_10x315648/ (80 files total = 40 real + 40 placebo, `real_<asset 0-9>_<m 3-6>.npy` then `placebo_*.npy`); METRICS: data/cache/campaign443_rqa_metrics.npz; STATE: C443 RUNNING (do NOT relaunch unless ps check EMPTY and incomplete).**

> **EXECUTE EXACTLY THE FOLLOWING SEQUENCE — NO EXCEPTIONS:**
>
> 1. **VERIFY VENV**: `.venv/bin/python -c "import numpy"` → must succeed (numpy 2.5.5). If fails: `python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt` (fresh-host warning, verified 2026-12-13T08:31Z: a new runner/host loses `.venv` AND prior bg processes - recreating the venv and the EMPTY+incomplete relaunch below are NORMAL, not failures; per-ckpt git commits are the durable progress)
> 2. **PS-CHECK FIRST, THEN CONDITIONAL LAUNCH**: `ps -eo pid,ppid,stat,pcpu,etime,comm,args | awk '$6=="python" && /run_c443_rqa_xsec_oos\.py/'` (comm is field **6** — `$5` is etime and never matches; cross-check with `background_process list` for `bgp_26e8ad960001Isx1dSzLd6cXFb (or whatever `background_process list` shows this session - a prior session id does NOT prove a process is alive on a fresh host)`) — if RUNNING healthy (master + ~4 workers @ ~96% CPU): do NOT launch/duplicate/kill, do NOT run preflight/pytest/cache-builds (lightweight ps/ls/git-log checks only; 4 vCPUs are saturated), ckpt count may be 0 early = normal; if EMPTY and incomplete (<80 ckpts, no reports/metrics): launch ONCE `.venv/bin/python scripts/run_c443_rqa_xsec_oos.py` as `background_process persistent:true` (workdir=repo root; restart auto-skips existing ckpt series) then continue to step 3; if COMPLETE (80/80 ckpts + 5 SHA256 `reports/campaign443_*` + `data/cache/campaign443_rqa_metrics.npz`): record c443_status + 5 SHAs in state.yaml then launch C444 full sweep persistent and continue the C444→C445→C446→C447 chain in the SAME session (never stop at a completed campaign). Slow tail is normal: ~52min per 4-series batch; placebo panel only starts after all 40 real series.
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
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, seed 20261443 — scripts FINAL, cache BUILT, preflight ready:true; RUNNING resumed 2026-12-13T08:37:03Z (24/80 ckpts; do not relaunch unless ps EMPTY and incomplete; restart resumes from ckpts).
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
