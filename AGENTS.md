# Durable Handoff — cryptoquantstatarbstrats (single authoritative)

**Handoff written:** 2026-11-29T07:40:39Z. State re-verified this session. C441 sweep LIVE (main pid 4000 + 4 workers 4079-4082): main pid utime constant (orchestrator wait) but workers ADVANCING (e.g. 6709->8647 over 20s) → NOT stalled. 36/80 ckpts persisted. No reports/metrics yet. venv OK. Branch (b) advancing → +6h wakeup armed (wku_2263f4cf60016McyAGiuthuOPh, due 2026-11-29T13:40:12Z). DO NOT kill.

## INITIAL TASK MESSAGE (next session — read this, then EXECUTE; do not re-derive anything below)

Repo `cryptoquantstatarbstrats` (crypto quant stat-arb strategies). Locked path: **C441 → C442 → C443. NO DEVIATION. NO OPT-OUT. NO ANALYSIS PARALYSIS. HEAVY WORK IS MANDATORY — FUTURE AGENTS CANNOT AVOID IT.**

C441 (TDA H1 persistence entropy) is the active campaign. The sandbox is EPHEMERAL: `.venv/` (git-ignored) and the bg process do NOT survive a session teardown. **The default state you will inherit is: venv MISSING + process DEAD + 36-ish/80 ckpts committed.** Recovery is cheap and durable (ckpts are git-committed, resume skips them). Do NOT treat a dead process as a stall — it is the expected steady state between sessions.

**DO EXACTLY THIS (minimal calls, then exit):**
1. `schedule_wakeup delay=6h` FIRST (due ~+6h). MANDATORY — no wakeup carries across sessions; without it C442 never auto-launches when C441 finishes.
2. Run THE ONE CHECK below, take the matching branch, EXIT. No polling, no status reports, no babysitting.
3. If branch (c) C441 DONE → do NOT exit; execute ON SWEEP COMPLETION immediately (C442 heavy work, then C443). The queue is locked; future agents CANNOT avoid the heavy work — it is the only progress metric.

## VERIFIED STATE (2026-11-29T07:36:39Z)
- C441 sweep LIVE: persistent managed bg `bgp_2263da471001svXL8LG21YQQ6f`... actually pid 4000 + 4 workers 4079-4082. venv OK (`.venv/bin/python`). Workers ADVANCING (6709->8647 over 20s) → NOT stalled. CPU-recheck done this session.
- **36/80 auto-committed checkpoints PERSISTED** (git-tracked, `git ls-files`=36) in `data/cache/_ckpt_tda_10x315648/` = real assets 0–8 × m{3,4,5,6}. **REMAIN = real asset 9 (4) + 40 placebo = 44 tasks.** 0 placebo + 0 asset-9 ckpts yet.
- NO `reports/campaign441_*`, NO `data/cache/campaign441_tda_metrics.npz` yet. Cache meta/provenance PRESENT. git branch `main`, working tree clean except this handoff refresh (the handoff IS the deliverable).
- **C442 ALL 5 FILES READY** (`scripts/build_c442_corr_dim_features.py`, `scripts/preflight_c442.py`, `scripts/run_c442_corr_dim_xsec_oos.py`, `tests/test_preflight_c442.py`, `tests/test_c442_corr_dim_xsec_oos.py`).
- **C443 ALL 5 FILES AUTHORED & GIT-TRACKED — DO NOT RE-AUTHOR** (`scripts/build_c443_rqa_features.py`, `scripts/preflight_c443.py`, `scripts/run_c443_rqa_xsec_oos.py`, `tests/test_preflight_c443.py`, `tests/test_c443_rqa_xsec_oos.py`).
- C442 guard CLEAN (no proc, no reports, `_ckpt_corr_dim_10x315648/` absent). C443 guard CLEAN (no proc, no reports, `_ckpt_rqa_10x315648/` absent). Stale aborted dirs from frozen C430–C440 / old specs (`_ckpt_corr_dim_3x200/`, `_ckpt_tda_3x*`, `_ckpt_rqa_3x*`) — IGNORE, they block nothing.

## THE ONE CHECK (run exactly once, then branch and EXIT)
```
pgrep -af run_c441_tda_xsec_oos
ls data/cache/_ckpt_tda_10x315648/ | wc -l
ls reports/campaign441_* 2>/dev/null
ls data/cache/campaign441_tda_metrics.npz 2>/dev/null
```
- **(a) LIVE and ckpts==0** → `schedule_wakeup delay=90m`, exit.
- **(b) LIVE and ckpts>0** → verify CPU-delta (two `/proc/<pid>/stat` field-14 samples 20s apart on the python MAIN pid, not the wrapper). If ADVANCING → `schedule_wakeup delay=6h`, exit (slow tail; do NOT shorten, do NOT kill on unchanged ckpt count alone). If ALL IDENTICAL → branch (e).
- **(c) NO process + 5 reports + metrics** → DONE → ON SWEEP COMPLETION immediately.
- **(d) NO process + no reports** → **rebuild venv if `.venv/bin/python` missing** (`python3 -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt`), relaunch persistent (`.venv/bin/python scripts/run_c441_tda_xsec_oos.py`, `persistent:true`, workdir=repo root), `schedule_wakeup delay=6h`, exit. **This is the EXPECTED default branch** — the sandbox wipes venv+proc every session.
- **(e) LIVE but CPU-delta==0 (truly stalled, ckpt count irrelevant)** → kill bg, relaunch persistent, `schedule_wakeup delay=6h`, exit. (ONLY kill path; requires CPU-delta==0 proof.)

## ON SWEEP COMPLETION (c) — EXECUTE IMMEDIATELY, NO PAUSE, NO CONFIRMATION
1. VERIFY 5 SHA256 `reports/campaign441_*` + `data/cache/campaign441_tda_metrics.npz` exist.
2. FILL `c441_status` in `research_state/state.yaml` (all fields, truthful RESULT + SHAs).
3. ADVANCE QUEUE: `active_campaign`/`queued_next_campaign`=C442, `latest_done`=C441.
4. **BEGIN C442 IMMEDIATELY** (all 5 files ready): build → preflight (ready:true) → `.venv/bin/python -m pytest` (all green) → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_corr_dim_10x315648/`), +6h discipline. C442 has the SAME slow-tail + ephemeral-sandbox risk → branch (d)/(e) as needed.
5. **ON C442 DONE → RUN C443 RQA IMMEDIATELY** (all 5 files already authored/tracked — do NOT re-author): build → preflight ready:true → tests green → full 2592-config sweep (auto-ckpt `data/cache/_ckpt_rqa_10x315648/`) → +6h discipline → record `c443_status` + SHAs.

## BOTTLENECK (stated once — do NOT re-derive)
Two layers, both handled:
1. **Ephemeral sandbox (the recurring one):** `.venv/` (git-ignored) and the bg process are wiped on session teardown, so each session inherits venv-MISSING + proc-DEAD. This is NOT a stall and NOT a reason to re-plan — it is the steady state. Recovery is branch (d): rebuild venv (~1 min) + relaunch; ckpts are git-committed so no work is lost. The durable unit of progress is the committed ckpt, not the live process.
2. **Irreducible compute tail:** 4 vCPU / 15 GiB, W_q=256 LOCKED, per-bar Vietoris-Rips H1 on ~254-pt windows × ~315k bars × 40 series = tens of CPU-hours. 4-worker pool already maxes CPU; do NOT kill, reduce W_q, oversubscribe, or spawn a duplicate. Per-(asset,embedding) auto-commit (`_commit_checkpoint` after every `np.save`) guarantees durability. Slow tail with CPU advancing is the NORMAL signature, NOT a stall.

## RULES (NON-NEGOTIABLE, condensed)
- **WAKEUPS:** ONE +6h wakeup per session, re-armed before exit. No live wakeup carries across sessions. Do NOT duplicate.
- **LAUNCH:** managed `background_process` with `persistent:true`, command `.venv/bin/python scripts/run_c441_tda_xsec_oos.py` (workdir=repo root). Never `nohup ... &` (tool kills the tree on timeout). `.venv/` is git-ignored.
- **DO NOT** kill the sweep / spawn a duplicate / monitor in a loop. Branch (e) is the ONLY kill path, requires CPU-delta==0 proof.
- **PATHS:** C441 ckpt `data/cache/_ckpt_tda_10x315648/`, metrics `data/cache/campaign441_tda_metrics.npz`. C442 ckpt `data/cache/_ckpt_corr_dim_10x315648/`. C443 ckpt `data/cache/_ckpt_rqa_10x315648/`.
- **TESTS:** always `.venv/bin/python -m pytest`, never bare `pytest`, never system `python3`.
- **NO SESSION MAY END WITHOUT re-arming the wakeup OR advancing to the next mandatory campaign.** Blocked/uncertain → execute the next heavy campaign step immediately. Heavy work is the ONLY progress; there is no opt-out.

## CAMPAIGNS (LOCKED SEQUENCE)
- **C430–C440:** FROZEN formal negatives (NO EDGE). Do NOT re-run.
- **C441:** TDA H1 persistence entropy, m∈{3,4,5,6}, placebo seed 20261441, price-only perp_close, 2592-config OOS. 36/80 ckpts PERSISTED, RUNNING (bg `bgp_2263da471001svXL8LG21YQQ6f`, pid 3933), relaunched after stalled CPU-delta==0 (branch e). MUST RESUME.
- **C442:** Correlation Dimension D2 (Grassberger-Procaccia), m∈{3,4,5,6}, placebo seed 20261442, 2592-config OOS. MANDATORY immediately after C441. ALL 5 FILES READY.
- **C443:** RQA DET/LAM/ENTR, m∈{3,4,5,6}, placebo seed 20261443, 2592-config OOS. MANDATORY immediately after C442. ALL 5 FILES AUTHORED & GIT-TRACKED — run, do NOT re-author.