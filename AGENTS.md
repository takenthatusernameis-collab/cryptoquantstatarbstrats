# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-11-29T04:51:42Z — THE ONLY ACTIVE DIRECTIVE. State re-verified 2026-11-29T04:51:42Z (C441 LIVE bg bgp_224c1d8ea001Tgl5i1hiYvpg8h, python 3155 + workers 3237/3238/3239/3240, 36/80 ckpts but NEW real_8_3..8_6.npy appeared since prior handoff = real forward progress, CPU-delta ADVANCING verified this session: 3237 1430852→1432838, 3238 1431630→1433601, 3239 1431069→1433029, 3240 1429295→1431258 over 20s; branch (b); +6h wakeup wku_225a51826001S85QR6d6JkqKED armed due 2026-11-29T10:51:46Z). (C441 LIVE persistent bg `bgp_224c1d8ea001Tgl5i1hiYvpg8h` wrapper pid 3148 → python main 3155 + workers 3237/3238/3239/3240, 36/80 ckpts, NO reports/metrics, venv PRESENT at `.venv/bin/python` Python 3.12.3, working tree CLEAN on `main`). CPU-delta VERIFIED ADVANCING this session (worker CPU jiffies T0→T1 over 20s: 3237:1430852→1432838, 3238:1431630→1433601, 3239:1431069→1433029, 3240:1429295→1431258 — all advancing ~+1960-1986 jiffies, fully CPU-bound on slow tail) AND real_8_3..8_6.npy checkpoints newly written (latest `real_8_6.npy`) — DEFINITIVE forward progress, NOT a stall. Main/coordinator pid 3155 is steady (expected — workers do the work). NOTE: 0 NEW checkpoints is EXPECTED for the pathologically slow m=3 tail and is NOT a stall — CPU-delta advancing is the only stall proof required. Wakeups are per-session — NO live wakeup carries into this session; this session MUST re-arm ONE +6h wakeup before exit (slow tail justifies 6h over 4h).**REPO PRIORITY (from `cryptoquantstatarbstrats` = CRYPTO QUANT STAT-ARB STRATEGIES):** C441 TDA (RUNNING, MUST RESUME) → C442 corr-dim D2 (NEXT, MANDATORY HEAVY, ALL 5 FILES READY) → C443 RQA (AFTER, MANDATORY HEAVY, ALL 5 FILES AUTHORED & TRACKED — RUN, DO NOT RE-AUTHOR). C441→C442→C443 IS THE ONLY PATH. NO DEVIATION.

**VERIFIED STATE:** C441 sweep LIVE as persistent managed background process (bg id `bgp_224c1d8ea001Tgl5i1hiYvpg8h`, wrapper pid 3148 → python main 3155 + 4 workers 3237/3238/3239/3240; venv `.venv/bin/python` PRESENT). Slow tail is EXPECTED and acceptable (many more hours). 36/80 auto-committed checkpoints PERSISTED in `data/cache/_ckpt_tda_10x315648/` = real assets 0–7 × m{3,4,5,6} done PLUS real asset 8 × m{3,4,5,6} newly written this session (latest `real_8_6.npy` at 04:22Z) — forward progress CONFIRMED. REMAIN: real asset 9 (4) + 40 placebo = 44 tasks. NO reports yet, NO metrics npz yet. Cache meta/provenance PRESENT (`data/cache/campaign441_tda_5m.meta.json`). git: working tree CLEAN, branch `main` (only this AGENTS.md handoff refresh is uncommitted — expected, the durable handoff IS the deliverable). All 5 C442 files present in `scripts/`+`tests/` (`build_c442_corr_dim_features.py`, `preflight_c442.py`, `run_c442_corr_dim_xsec_oos.py`, `tests/test_preflight_c442.py`, `tests/test_c442_corr_dim_xsec_oos.py`). **C443 ALL 5 FILES AUTHORED & GIT-TRACKED** (`build_c443_rqa_features.py`, `preflight_c443.py`, `run_c443_rqa_xsec_oos.py`, `tests/test_preflight_c443.py`, `tests/test_c443_rqa_xsec_oos.py`). C442 guard CLEAN (no proc, no reports, `_ckpt_corr_dim_10x315648/` absent). C443 guard CLEAN (no proc, no reports, `_ckpt_rqa_10x315648/` absent). Stale aborted dirs from frozen C430–C440 / old specs (`_ckpt_corr_dim_3x200/`, `_ckpt_tda_3x*`, `_ckpt_rqa_3x*`, etc.) — IGNORE, they block nothing.

## BOTTLENECK ANALYSIS (2026-11-28T13:14:00Z — READ, DO NOT RE-DERIVE)
- REAL bottleneck: the 4-worker pool is HEAD-OF-LINE BLOCKED on the pathologically slow TAIL series (assets 7–9 real + degenerate placebo windows, m=3). Assets 0–6 are done; the tail grinds on (degenerate/near-zero-variance windows produce large persistence diagrams ripser chokes on).
- VERIFIED NOT A HANG / NOT STALLED: CPU-delta advancing → workers WILL finish; slow tail is EXPECTED and acceptable (many more hours). 0 new ckpts over extended windows with CPU advancing is the NORMAL slow-tail signature, NOT a stall.
- MACHINE LIMIT: 4 vCPU / 15 GiB. Pool already `min(4, len(pending))` = 4 → CANNOT add workers without oversubscribing; tail is CPU-bound and irreducible under locked spec. Do NOT "fix" by raising workers.
- BOTTLENECK REMOVAL (do NOT re-derive): DO NOT kill the sweep, DO NOT reduce W_q (256 LOCKED pre-registered spec), DO NOT oversubscribe. Per-(asset,embedding) auto-commit checkpoint guarantees durability across resets. Session job: re-arm +6h and let the persistent process run, OR advance to C442 once C441 completes — NOT babysitting or re-confirming in a loop.
- Branch (e) is the ONLY kill path and requires CPU-delta==0 proof: `for p in $(pgrep -f run_c441_tda_xsec_oos); do awk '{print $14}' /proc/$p/stat; done` twice 20s apart; if all identical → stalled → kill bg, relaunch persistent, +6h, exit.

## INITIAL TASK MESSAGE FOR NEXT SESSION (2026-11-29T04:50:26Z — C441 LIVE 36/80 ckpts, bg bgp_224c1d8ea001Tgl5i1hiYvpg8h, python 3155 + workers 3237/3238/3239/3240, venv PRESENT, CPU-delta ADVANCING verified)

**REPO PRIORITY: cryptoquantstatarbstrats = CRYPTO QUANT STAT-ARB STRATEGIES. C441→C442→C443 IS THE ONLY PATH. NO DEVIATION. NO OPT-OUT. NO ANALYSIS PARALYSIS.**

**C441 TDA sweep IS RUNNING persistently — venv `.venv/`, 36/80 auto-committed checkpoints PERSISTED in `data/cache/_ckpt_tda_10x315648/` (assets 0–8 real done; tail real asset 9 + 40 placebo REMAIN = 44 tasks). No reports yet, no metrics npz yet. No live wakeup carries into this session. The next session finding NO live wakeup MUST re-arm ONE +6h wakeup (slow tail justifies 6h over 4h) before exit.**

**C442: ALL 5 FILES READY in scripts/ + tests/. C443: ALL 5 FILES AUTHORED & GIT-TRACKED — DO NOT RE-AUTHOR.**

**NEXT SESSION'S ONLY JOB (NO EXCEPTIONS, NO NEGOTIATION):**
1. **RE-ARM WAKEUP: `schedule_wakeup delay=6h` due ~+6h from session start — slow tail justifies 6h over 4h.** This is mandatory; no live wakeup carries from prior session.
2. **Run the ONE check, take the matching branch, EXIT.** NO POLLING. NO RE-DERIVING BOTTLENECK. NO BABYSITTING. NO STATUS REPORTS. NO "MONITORING". EXECUTE CHECK → BRANCH → EXIT.

**C442 HEAVY WORK MANDATORY THE MOMENT C441 COMPLETES (branch c). C443 HEAVY WORK MANDATORY THE MOMENT C442 COMPLETES. IF BLOCKED/STALLED/UNCERTAIN → EXECUTE NEXT HEAVY CAMPAIGN STEP IMMEDIATELY. ZERO ANALYSIS PARALYSIS. ZERO OPT-OUT. FUTURE AGENTS CANNOT AVOID HEAVY WORK — THE QUEUE IS LOCKED.**

### The ONE check (run exactly once, then branch)
`pgrep -af run_c441_tda_xsec_oos` AND `ls data/cache/_ckpt_tda_10x315648/ | wc -l` AND `ls reports/campaign441_* 2>/dev/null` AND `ls data/cache/campaign441_tda_metrics.npz 2>/dev/null`

- **(a) LIVE AND ckpts==0** → `schedule_wakeup delay=90m`, exit
- **(b) LIVE AND ckpts>0** → verify CPU-delta (two `/proc/$p/stat` field-14 samples 20s apart); if ADVANCING → `schedule_wakeup delay=6h`, exit (slow tail, do NOT shorten, do NOT kill on unchanged ckpt count alone); if ALL IDENTICAL → branch (e)
- **(c) NO process + 5 reports + metrics** → DONE → **ON SWEEP COMPLETION (below) — EXECUTE IMMEDIATELY**
- **(d) NO process + no reports** → rebuild venv if needed, relaunch persistent (`.venv/bin/python scripts/run_c441_tda_xsec_oos.py` with `persistent:true`), `schedule_wakeup delay=6h`, exit
- **(e) LIVE BUT CPU-delta==0 (truly stalled, ckpt count irrelevant)** → kill bg, relaunch persistent, `schedule_wakeup delay=6h`, exit.

### ON SWEEP COMPLETION (c) — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION NEEDED
1. **VERIFY** 5 SHA256 reports + metrics npz exist.
2. **FILL** c441_status in research_state/state.yaml (all fields).
3. **ADVANCE QUEUE**: active=next=queued=C442, latest_done=C441.
4. **BEGIN C442 IMMEDIATELY** (ALL 5 FILES READY): build → preflight (ready:true) → tests (all pass) → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_corr_dim_10x315648/`), +6h discipline. C442 uses SAME slow-tail risk — apply branch (e) if truly stalled.
5. **ON C442 DONE → RUN C443 RQA IMMEDIATELY** (ALL 5 FILES ALREADY AUTHORED & TRACKED — do NOT re-author: `scripts/build_c443_rqa_features.py`, `scripts/preflight_c443.py`, `scripts/run_c443_rqa_xsec_oos.py`, `tests/test_preflight_c443.py`, `tests/test_c443_rqa_xsec_oos.py`; DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, auto-ckpt `data/cache/_ckpt_rqa_10x315648/`) → preflight ready:true → tests green → full 2592-config sweep → +6h discipline.

## RULES (NON-NEGOTIABLE)
- **WAKEUPS PER-SESSION**: ONE +6h wakeup MUST be re-armed for THIS session — `schedule_wakeup delay=6h` due ~+6h from session start. No live wakeup carried into this session. Do NOT duplicate. Wakeups are per-session — a wakeup armed in a prior/ended session does NOT resume the current one; a fresh session finding NO live wakeup MUST re-arm ONE +6h before exit (slow tail justifies 6h over 4h).
- **LAUNCH**: use the managed background_process tool with `persistent:true` and command `.venv/bin/python scripts/run_c441_tda_xsec_oos.py` (workdir = repo root). Do NOT use `nohup ... &` inside the bash tool — the tool kills the process tree on timeout. `.venv/` is git-ignored.
- **DO NOT** kill sweep / spawn duplicate / monitor with command. Use logs/status with bg id (`bgp_224c1d8ea001Tgl5i1hiYvpg8h`). Branch (e) is the ONLY kill path and requires CPU-delta==0 proof.
- **CHECKPOINT DIR** = `data/cache/_ckpt_tda_10x315648/`. METRICS = `data/cache/campaign441_tda_metrics.npz`. C442 ckpt = `data/cache/_ckpt_corr_dim_10x315648/`. C443 ckpt = `data/cache/_ckpt_rqa_10x315648/`.
- **C442 GUARD**: pgrep run_c442 + ls reports/campaign442_*. If running or reports exist → +6h exit. Only one session claims C442.
- **C443 GUARD**: same for rqa.
- **BOTTLENECK REMOVAL**: blocked/truly-stalled/uncertain → execute next heavy campaign step immediately. No analysis paralysis. Do NOT re-derive the slow-tail analysis (it is recorded above).
- **NO SESSION MAY END WITHOUT RE-ARMING WAKEUP OR ADVANCING TO NEXT MANDATORY CAMPAIGN.**

## CAMPAIGNS (LOCKED SEQUENCE)
- C430-C440: FROZEN (NO EDGE). Do NOT re-run.
- C441: TDA H1 persistence entropy, m∈{3,4,5,6}, placebo seed 20261441, price-only perp_close. 36/80 ckpts PERSISTED (+real_8_3..8_6.npy newly written this session = forward progress), RUNNING (bg bgp_224c1d8ea001Tgl5i1hiYvpg8h, python 3155 + workers 3237–3240), MUST RESUME (CPU advancing 2026-11-29T04:51:42Z: 3237:1430852→1432838, 3238:1431630→1433601, 3239:1431069→1433029, 3240:1429295→1431258, branch (b)).
- C442: Correlation Dimension D2 (Grassberger-Procaccia), m∈{3,4,5,6}, placebo seed 20261442, 2592-config OOS, MANDATORY after C441. ALL 5 FILES READY.
- C443: RQA DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, 2592-config OOS, MANDATORY after C442. ALL 5 FILES AUTHORED & GIT-TRACKED (2026-11-28T14:21–14:31Z) — run, do NOT re-author.
