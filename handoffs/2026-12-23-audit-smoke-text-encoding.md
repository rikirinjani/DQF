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

---

## Session 2 (2026-12-23 afternoon) — CYP2C19 pattern 2, Phase 3 UI, P2-5 A1c

**Not committed.** Working tree at `8607976` + the changes below; the user has not
been asked for a commit yet.

### 1. CYP2C19 pattern 2 (the last KNOWN GAP) — fixed
`_extract_cyp2c19` pattern 2 was `CYP2C19[^.]*?(\d+)\s*%`: any percentage in a
CYP2C19 sentence became the metabolism fraction. Now sentence-scoped with two
independent guards (the sentence must be about metabolism and not about AUC /
exposure / renal / a share of patients; the value must be a single percentage
<= 100). Three further defects found while testing it, all fixed:
- `(\d+)` truncated decimals: "62.5%" read as 5.
- the ambiguity test looked at plausible values only, so "150% and 60%" gave 60.
- `_fetch_cyp2c19_fulltext` has NO second copy of the regex (it calls
  `_extract_cyp2c19`), so the fix covers that path too.
`smoke_audit_fixes.py` is now **49 checks** (was 47); no KNOWN GAP prints remain.
All five PPI values still come from `PPI_CYP2C19_DEFAULTS`, unchanged.

### 2. N6b Phase 3 — the objective-scoped path is now reachable from the UI
Design + decisions D-P3-1..6: `rag-queries/curation/phase3-ui-design.md`.
- new `GET /api/conditions`, read from `eligibility.REGISTRY` (no second source).
- `api/query-tool.html`: "Treatment goal" selector (defaults to **no goal** = the
  legacy path, so nothing changes for existing users), both response shapes via
  `data.eligible_ranked ?? data.results`, status-driven banner, and collapsed
  "Not eligible" / "Eligible, not ranked" lists showing rule ids verbatim.
- server summaries now name the objective by its display name and no longer quote
  response-key names at the reader (first time a person sees that text).
- `test_indication_gate.py` 36 -> **40**: conditions shape, registry parity,
  render contract on both paths, and a scoped-vs-legacy row key-parity test
  (no live data reaches status `ok`, so the ranked table would otherwise ship
  unrendered).
- Checked live in a browser against the local server: goal hint, banner, counts,
  gated lists, and the legacy path unchanged (95 drugs, "scores only").
- **The 704-query grid hash does not cover the scoped path** — it is unchanged
  here because no scoring code moved. Do not cite it as Phase 3 evidence.

### 3. P2-5 Diabetes A1c — harvested, classified, PROPOSED (awaiting approval)
- `rag-queries/curation/fetch_a1c_labels.py` ran on the Mac mini (detached,
  ~12 min, 24/26 drugs with labels). Raw: `rag-queries/curation/raw/a1c_raw.json`.
- First harvest was audited and **rejected**: both glyburide labels were
  GLYBURIDE-METFORMIN combination products. The filter now rejects by
  INGREDIENT (a title naming another antidiabetic), not by connective — that
  also stops a label being rejected over an "... AND COMPANY" manufacturer.
  Second run rejected 39 combination labels. Repackagers are flagged, and the
  manufacturer's own label is preferred.
- `rag-queries/curation/classify_a1c.py` reads only the "Difference from placebo"
  row inside the **A1c parameter block** (an FPG row had come through as A1c:
  pioglitazone 2.2), takes only the **leading** number in a cell (CI bounds and
  p-values were being read as values), and asserts each proposed value is
  readable in its own quote and is a possible A1c fall.
- Result: **2 proposed, 10 need the user's call, 16 have no contract value**.
  `a1c-proposal.json` + the readable `a1c-review.md`.
- Open decision **D5**: D2 says nothing about dose. The highest approved dose arm
  was used provisionally — that alone moves pioglitazone 0.9 -> 1.6.
- Most "need your call" cases are tables covering two durations at once
  (e.g. "18- and 24-Week Studies"); flattening the SPL loses which column is
  which, and guessing was refused by design.
- The 16 gaps (insulins, metformin, sulfonylureas, repaglinide, acarbose,
  rosiglitazone) are real: those labels do not state a placebo-adjusted
  monotherapy A1c fall. **A1c as the second objective would today rank 2 of 28.**

### Verification
Mac mini (`~/agent-work/dqf`, Darwin arm64, py 3.12.13): 7 suites PASS —
indication gate 40/40, scorer hardening, anticoagulant, merge lock 8/8, typed
evidence 10/10, audit smoke 49/49, api grid 352/0; grid hash
`ff2b679e0b35d94ff698bef9d1939d397f019a838fe629bb0a362905bee02716` (unchanged
across all three changes). **Kaggle clean-clone run still to do, with the commit.**
No processes left running on the Mac; local uvicorn stopped.

### Session 2 verification closed (2026-12-23)
Pushed `7879862`. Kaggle CPU kernel `rikirinjani/dqf-gate-verify-cpu` **v21**,
clean clone @ 7879862: **PASS** — 7 suites, gate 40/40, audit smoke 49/49, api
grid 352/0, grid before == after == `ff2b679e…`, negative control @ `10996c1`
rc 1. Two environments agree (Mac mini + Kaggle). Artifact:
`rag-queries/curation/gate-verification-7879862.json`.
Records: QMS `VER-2026-12-23-DQF-CYP2C19-PHASE3-A1C-004.json`, trace
`dqf-cyp2c19-phase3-a1c.pm1`, MemPalace `dqf-cyp2c19-phase3-a1c.txt`,
crashlog --complete, retrace (trace-clean).

**Noticed, not fixed:** `rag-queries/kaggle_gate_verify.py` in the repo is older
than the kernel actually used — it lacks the grid before/after comparison, the
parallel suite runner and the `10996c1` negative control. The working version
lives only in the scratch kernel dir, which a cleanup can delete. Worth syncing.
