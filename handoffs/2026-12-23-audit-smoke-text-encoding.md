# DQF Session Handoff — audit checks rebuilt, text-encoding fix

**Date:** 2026-12-23
**Repo:** `C:\Users\think\Project_v2\drug-quantification-framework` (branch `master`, GitHub `rikirinjani/DQF`)
**Latest push:** `0796e76`, plus the verification commit with this handoff
**Previous handoff:** `handoffs/2026-12-12-p2-2-p2-3-ppi-label-evidence.md` (its §0 standing rules and §3 next work still apply)

## 1. What was done

| Commit | What |
|---|---|
| `0796e76~1` | `rag-queries/smoke_audit_fixes.py` rebuilt from the `fde0203` diff and added to `kaggle_gate_verify.py`. 26 checks on synthetic records; 24 fail on pre-fix `10996c1`. It is a reconstruction, so its count is not comparable with the old "18/18". Also the text-encoding proposal, script and dry-run diff. |
| `0796e76` | Text-encoding apply (user: "Apply and push"): 75 double-encoded display strings in 32 drugs in `api/drugs.json`. No values changed. Backup: `rag-queries/l3_output/_backups/drugs_20261223_101202_text_encoding.json`. |

## 2. Current state (Kaggle @ 0796e76, kernel v16): PASS

- `test_indication_gate` 36/36, `test_typed_evidence` 10/10, `test_merge_lock` 8/8, `smoke_audit_fixes` 26/26, scorer hardening and anticoagulant ALL PASSED, `smoke_api_grid` 352/0.
- 704 legacy API responses hash the same before and after the text fix.
- Scoped `erosive_esophagitis_healing` unchanged: `no_rankable`, 5 unranked, 90 excluded.

## 3. Open

**Needs a user decision**
- **CYP2C19 pattern 2 (still open):** `_extract_cyp2c19` reads any percentage in a CYP2C19 sentence as the metabolism fraction ("300% higher AUC" -> 300, "90% renal" -> 90). No effect on current data (all 5 PPI values come from `PPI_CYP2C19_DEFAULTS`), but `cyp2c19_metabolism_pct` is NOT in `merge_l3.DEFAULT_LOCKED_FIELDS`, so a pipeline re-run could overwrite it, and the value crosses the PK thresholds at 50 and 80. `smoke_audit_fixes.py` prints both cases as KNOWN GAP. Needs a decision on what a percentage near "CYP2C19" may mean.
  - Pattern 1 was fixed at `d52dc17` (verb AND preposition; Kaggle v18 PASS, no data change) — see `VER-2026-12-23-DQF-CYP2C19-EXTRACTOR-002`.
- Second objective: Diabetes A1c (P2-5; contract D2 already set), H2RA or statins. Efficacy tiers (P2-4) follow it.
- Phase 3 UI design (`objective` selector, `/api/conditions`, showing excluded/unranked).

**Needs the user to act**
- Kaggle secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` before any PubMed RAG batch.
- Revoke the hard-coded Hugging Face token in `LocalNotebook\rag-service\check_space_info.py`.
- V3 inter-rater study (real pharmacists).

**Other:** regenerate profile docs; N7 antiplatelets; N6 cleanup; kbench fix; invented scoring constants. `rag-queries/judge_input.json` also has garbled text (a past LLM input, left as is).

## 3a. Second gate environment: Mac mini (2026-12-23)

Per `C:\Users\think\Project_v2\docs\MAC_MINI_GUIDE.md`, way B (user-approved, including the package install).

- Folder `~/agent-work/dqf/` on `pts-mac-mini` (Tailscale 100.83.28.83): the api/ and rag-queries/ files the suites need at `6f84cd4`, plus `.venv` (33 MB, python3.12: fastapi, uvicorn, pydantic, requests) and `mac_gate_results.json`. No git repo, no secrets, nothing else of the Mac's touched.
- Re-run: `cd ~/agent-work/dqf && ./.venv/bin/python run_gate.py` (recreate `run_gate.py`: 7 suites in a 4-thread pool, then the 704-query grid hash).
- Latest result at `85661f7`: PASS, 38/38 audit checks, grid hash identical to Kaggle v20.
- First result at `6f84cd4`: PASS, Darwin arm64 / Python 3.12.13, every suite identical to Kaggle v18, and **the 704-query grid hash matches Kaggle byte for byte** (`ff2b679e...`). The scoring engine is platform-independent.
- **Finding, now FIXED at `85661f7`:** `eligibility._load` returned `{}` for a missing file, so a missing `api/condition_map.json` silently emptied `CONDITION_MAP` and the gate degraded to 24/36 instead of failing loudly. It now raises `MissingGateData` for an absent file or an absent top-level section, and `server.py` does the same for `regimens.json`. See `VER-2026-12-23-DQF-FAIL-CLOSED-003`.
- Files the suites need beyond api/*.py + the 4 data files: `api/condition_map.json`, `rag-queries/l3_query_templates.json`, `rag-queries/curation/migrate_typed_evidence.py`.

## 4. Tooling notes

- With `core.autocrlf` on, `git archive` writes CRLF. Build data diffs from `git show HEAD:<file>` or the patch rewrites the whole file.
- The kernel used here added a before/after grid hash, parallel suites and a negative control on old code. Those are not in the repo template.
