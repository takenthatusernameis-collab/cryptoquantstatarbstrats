# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-11-28T20:03:59Z — THE ONLY ACTIVE DIRECTIVE. State re-verified 2026-11-28T20:03:59Z (C441 LIVE persistent, 28/80 ckpts, CPU-delta ADVANCING across workers 5363-5366: +1953/+1958/+1942/+1934 over 20s, venv built, working tree CLEAN, no reports/metrics — BRANCH (b) advancing; this session ARMED wakeup `wku_223c0f474001apo6275SsBbjtW` due 2026-11-29T02:02:57Z — a fresh session that finds NO wakeup pending MUST re-arm ONE +6h before exit; do NOT rely on a prior session's wakeup).
**REPO PRIORITY (from `cryptoquantstatarbstrats` = CRYPTO QUANT STAT-ARB STRATEGIES):** C441 TDA (RUNNING, MUST RESUME) → C442 corr-dim D2 (NEXT, MANDATORY HEAVY, ALL 5 FILES READY) → C443 RQA (AFTER, MANDATORY HEAVY, ALL 5 FILES AUTHORED & TRACKED — RUN, DO NOT RE-AUTHOR).

**VERIFIED STATE 2026-11-28T20:03:59Z:** C441 sweep IS RUNNING as a persistent managed background process — id `bgp_22384fe56001OKH37QaYP7fbVi` (parent pid 5348 + 4 worker procs 5363–5366). CPU-delta ADVANCING confirmed this session: field-14 for 5363/5364/5365/5366 = 364849→366802 / 366868→368826 / 366248→368190 / 365592→367526 (+1953/+1958/+1942/+1934 over 20s) → NOT stalled. venv BUILT at `.venv/` (`.venv/bin/python` present). 28/80 auto-committed checkpoints PERSISTED in `data/cache/_ckpt_tda_10x315648/` = real assets 0–6 × m{3,4,5,6} (real_0..6_{3,4,5,6}.npy). REMAIN: real assets 7–9 (12) + 40 placebo = 52 tasks. NO reports yet, NO metrics npz yet. Cache meta/provenance PRESENT (`data/cache/campaign441_tda_5m.meta.json`). git: working tree CLEAN except `AGENTS.md` (this handoff refresh — the only modified file, no code changes). All 5 C442 files present in `scripts/`+`tests/`. **C443 ALL 5 FILES AUTHORED & GIT-TRACKED** (build_c443_rqa_features.py, preflight_c443.py, run_c443_rqa_xsec_oos.py, test_preflight_c443.py, test_c443_rqa_xsec_oos.py). C442 guard CLEAN (no proc, no reports, `_ckpt_corr_dim_10x315648/` empty). C443 guard CLEAN (no proc, no reports, `_ckpt_rqa_10x315648/` empty). NOTE: stale aborted dir `data/cache/_ckpt_corr_dim_3x200/` (old 3x200 spec) is in git history — IGNORE it; current C442 spec dir is `_ckpt_corr_dim_10x315648/`. **wakeup ARMED this session `wku_223c0f474001apo6275SsBbjtW` (due 2026-11-29T02:02:57Z); a fresh session finding none pending re-arms ONE +6h before exit (branch b). BRANCH (b): LIVE + ckpts>0 + CPU advancing → +6h, exit.**

## BOTTLENECK ANALYSIS (2026-11-28T13:14:00Z — READ, DO NOT RE-DERIVE)
- REAL bottleneck: the 4-worker pool is HEAD-OF-LINE BLOCKED on the pathologically slow TAIL series (assets 7–9 real + degenerate placebo windows, m=3). Assets 0–6 are done; the tail grinds on (degenerate/near-zero-variance windows produce large persistence diagrams ripser chokes on).
- VERIFIED NOT A HANG / NOT STALLED: CPU-delta is advancing (workers 5363–5366 field-14 ticks climbing). They WILL finish; it is just slow (many more hours — EXPECTED and acceptable).
- MACHINE LIMIT: 4 vCPU / 15 GiB. Pool is already `min(4, len(pending))` = 4 → CANNOT add workers without oversubscribing; the tail is CPU-bound and irreducible under the locked spec. Do NOT try to "fix" by raising workers.
- BOTTLENECK REMOVAL (do NOT re-derive): DO NOT kill the sweep, DO NOT reduce W_q (256 LOCKED pre-registered spec), DO NOT oversubscribe. The per-(asset,embedding) auto-commit checkpoint guarantees durability across resets. The session's job is to re-arm +6h and let the persistent process run, OR advance to C442 once C441 completes — NOT to babysit or re-confirm in a loop.
- Branch (e) is the ONLY kill path and requires CPU-delta==0 proof: `for p in $(pgrep -f run_c441_tda_xsec_oos); do awk '{print $14}' /proc/$p/stat; done` twice 20s apart; if all identical → stalled → kill bg, relaunch persistent, +6h, exit.

## INITIAL TASK MESSAGE FOR NEXT SESSION (2026-11-28T20:03:59Z — C441 LIVE 28/80 ckpts, BRANCH (b) CPU-ADVANCING; wakeup ARMED `wku_223c0f474001apo6275SsBbjtW` due 2026-11-29T02:02:57Z; a fresh session finding none pending re-arms ONE +6h)

**REPO PRIORITY: cryptoquantstatarbstrats = CRYPTO QUANT STAT-ARB STRATEGIES. C441→C442→C443 IS THE ONLY PATH. NO DEVIATION.**

**C441 TDA sweep IS RUNNING persistently — managed bg id `bgp_22384fe56001OKH37QaYP7fbVi`, venv `.venv/`, 28/80 auto-committed checkpoints PERSISTED in `data/cache/_ckpt_tda_10x315648/` (assets 0–6 real done; tail assets 7–9 + 40 placebo REMAIN = 52 tasks). No reports yet, no metrics npz yet. Wakeup ARMED this session `wku_223c0f474001apo6275SsBbjtW` (due 2026-11-29T02:02:57Z); a fresh session finding none pending re-arms ONE +6h before exit.**

**C442: ALL 5 FILES READY in scripts/ + tests/. C443: ALL 5 FILES AUTHORED & GIT-TRACKED — DO NOT RE-AUTHOR.**

**THIS SESSION'S ONLY JOB (NO EXCEPTIONS):**
1. Re-arm ONE +6h wakeup IF none pending (slow tail justifies 6h over 4h). Do NOT duplicate once one is live.
2. Run the ONE check, take the matching branch, EXIT. NO POLLING. NO RE-DERIVING BOTTLENECK. NO BABYSITTING.

**C442 HEAVY WORK MANDATORY THE MOMENT C441 COMPLETES (branch c). C443 HEAVY WORK MANDATORY THE MOMENT C442 COMPLETES. IF BLOCKED/STALLED/UNCERTAIN → EXECUTE NEXT HEAVY CAMPAIGN STEP IMMEDIATELY. ZERO ANALYSIS PARALYSIS. ZERO OPT-OUT.**

### The ONE check
`pgrep -af run_c441_tda_xsec_oos` AND `ls data/cache/_ckpt_tda_10x315648/ | wc -l` AND `ls reports/campaign441_* 2>/dev/null` AND `ls data/cache/campaign441_tda_metrics.npz 2>/dev/null`

- (a) LIVE AND ckpts==0 → +90min, exit
- (b) LIVE AND ckpts>0 → verify CPU-delta (two `/proc/$p/stat` field-14 samples 20s apart); if ADVANCING → +6h, exit (slow tail, do NOT shorten, do NOT kill on unchanged ckpt count alone); if ALL IDENTICAL → branch (e) **(CURRENT STATE 2026-11-28T20:03:59Z — re-arm ONE +6h before exit)**
- (c) NO process + 5 reports + metrics → DONE → ON SWEEP COMPLETION (below)
- (d) NO process + no reports → rebuild venv if needed, relaunch persistent, +6h, exit
- (e) LIVE BUT CPU-delta==0 (truly stalled, ckpt count irrelevant) → kill bg, relaunch persistent, +6h, exit.

### ON SWEEP COMPLETION (c) — EXECUTE IMMEDIATELY, NO PAUSE
1. VERIFY 5 SHA256 reports + metrics npz.
2. FILL c441_status in research_state/state.yaml (all fields).
3. ADVANCE QUEUE: active=next=queued=C442, latest_done=C441.
4. BEGIN C442 (ALL 5 FILES READY): build → preflight (ready:true) → tests (all pass) → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_corr_dim_10x315648/`), +6h discipline. C442 uses SAME slow-tail risk — apply branch (e) if truly stalled.
5. ON C442 DONE → RUN C443 RQA (ALL 5 FILES ALREADY AUTHORED & TRACKED — do NOT re-author: `scripts/build_c443_rqa_features.py`, `scripts/preflight_c443.py`, `scripts/run_c443_rqa_xsec_oos.py`, `tests/test_preflight_c443.py`, `tests/test_c443_rqa_xsec_oos.py`; DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, auto-ckpt `data/cache/_ckpt_rqa_10x315648/`) → preflight ready:true → tests green → full 2592-config sweep → +6h discipline.

## RULES
- WAKEUPS PER-SESSION: NO +6h wakeup is pending for THIS session (prior session's wakeup does not carry over). Re-arm ONE +6h wakeup before exit (slow tail justifies 6h over 4h). Do NOT duplicate once one is live. Wakeups are per-session — a wakeup armed in a prior/ended session does NOT resume the current one; always confirm `cancel_wakeup list` shows a live one for THIS session before exiting.
- LAUNCH: use the managed background_process tool with `persistent:true` and command `.venv/bin/python scripts/run_c441_tda_xsec_oos.py` (workdir = repo root). Do NOT use `nohup ... &` inside the bash tool — the tool kills the process tree on timeout. `.venv/` is git-ignored.
- DO NOT kill sweep / spawn duplicate / monitor with command. Use logs/status with bg id. Branch (e) is the ONLY kill path and requires CPU-delta==0 proof.
- CHECKPOINT DIR = `data/cache/_ckpt_tda_10x315648/`. METRICS = `data/cache/campaign441_tda_metrics.npz`. C442 ckpt = `data/cache/_ckpt_corr_dim_10x315648/`. C443 ckpt = `data/cache/_ckpt_rqa_10x315648/`.
- C442 GUARD: pgrep run_c442 + ls reports/campaign442_*. If running or reports exist → +6h exit. Only one session claims C442.
- C443 GUARD: same for rqa.
- BOTTLENECK REMOVAL: blocked/truly-stalled/uncertain → execute next heavy campaign step immediately. No analysis paralysis. Do NOT re-derive the slow-tail analysis (it is recorded above).
- **NO SESSION MAY END WITHOUT RE-ARMING WAKEUP OR ADVANCING TO NEXT MANDATORY CAMPAIGN.**

## CAMPAIGNS
- C430-C440: FROZEN (NO EDGE). Do NOT re-run.
- C441: TDA H1 persistence entropy, m∈{3,4,5,6}, placebo seed 20261441, price-only perp_close. 28/80 ckpts PERSISTED, RUNNING, MUST RESUME.
- C442: Correlation Dimension D2 (Grassberger-Procaccia), m∈{3,4,5,6}, placebo seed 20261442, 2592-config OOS, MANDATORY after C441. ALL 5 FILES READY.
- C443: RQA DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, 2592-config OOS, MANDATORY after C442. ALL 5 FILES AUTHORED & GIT-TRACKED (2026-11-28T14:21–14:31Z) — run, do NOT re-author.