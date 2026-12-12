# DQF Session Handoff — P2-2 contract check, P2-3 PPI label evidence (option B)

**Dates:** 2026-10-17 → 2026-12-12
**Repo:** `C:\Users\think\Project_v2\drug-quantification-framework` (branch `master`, GitHub `rikirinjani/DQF`)
**Latest push:** `91cd9b8`, plus the verification commit and this handoff
**Previous handoff:** `handoffs/2026-10-17-hepatic-legacy-p2-typed-evidence.md` (its §0 standing rules still apply)

---

## 0. Standing user rules (unchanged; also in Claude memory)

1. **Kaggle, not local.** Tests and the grid run in kernel `rikirinjani/dqf-gate-verify-cpu` via `rag-queries/kaggle_gate_verify.py`; use `PATCH_B64` for uncommitted work.
2. **Watch token usage;** hand off via `handoffs/` rather than compacting.
3. **Evidence first:** PROPOSED → explicit user approval → apply. Never change data values without approval.
4. **Commit/push only when the user asks.**
5. **Records after every apply/verification:**
   - QMS JSON in `C:\Users\think\Agentic Layer\qms\records\verifications\`
   - `pm1-trace` (run from `C:\Users\think`)
   - MemPalace note in `C:\Users\think\AppData\Local\Temp\opencode\mempalace-inbox\` (Temp gets cleaned: the folder was missing on 2026-12-12 and was recreated)
   - `crashlog.py --complete`
   - `retrace.py`
6. **New (2026-12-12): PubMed RAG batch runs go on Kaggle with secrets.**
   - Secret names: `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Only the user adds them (Kaggle Add-ons → Secrets) and attaches them to the kernel.
   - Never use or read the local `.env`.
   - One-off checks (fewer than 15) may use the public `/api/ask` (`personas: ["plain"]`) or `/api/paper`.
   - Guide: `C:\Users\think\Project_v2\LocalNotebook\rag-service\RAG-SOURCING-HANDOFF.md`.

---

## 1. What was done

| Commit | What |
|---|---|
| `2a18f83` | **P2-2.** `api/conditions.json` 1.1.0 normalises the EE contract (shape user-approved): `unit` "percent", `comparators` [placebo, active], `horizon_weeks` 8, `populations` [erosive esophagitis]; the old free text is kept in `evidence.labels`. `eligibility.contract_ok` checks field by field and returns `contract_mismatch:<field>`; a field missing from the contract fails closed (`contract_incomplete:<field>`); `horizon_weeks` may be an int or `{min,max}`. Kaggle v9 (patch) and v10 (post-commit): PASS. |
| `69d24f9` | **P2-3 evidence (PROPOSED).** Kernel `rikirinjani/dqf-ppi-ee-sourcing-cpu` v1 pulled DailyMed §14 for the 5 PPI brand labels. `classify_ppi_ee.py` keeps the deciding quote for each value. RAG check per the user's "Labels + RAG check": 5 `/api/ask` calls plus `/api/paper` per PMID. |
| `91cd9b8` | **P2-3 apply, user option B ("B: apply, unranked").** `api/evidence.json` 1.2.0: the 5 PPI records now carry label values with setid, a DQF Wilson range and fingerprint-matched PMIDs, under status `label_sourced_noncomparable`. `contract_ok` has an `UNRANKABLE_STATUS` map that sends this status to `noncomparable_evidence`. The server's `no_rankable` summary now says why. Kaggle v11 (pre-apply patch): PASS. Backup: `rag-queries/l3_output/_backups/evidence_20261212_094123_p2_3.json`. |

**P2-3 values** (label, week 8, standard dose):

| Drug | Value | Basis |
|---|---|---|
| omeprazole 20 mg | 74.0 | vs placebo, n=83 |
| esomeprazole 40 mg | 93.5 | DQF n-weighted pool of 3 studies vs omeprazole, n=2446 |
| pantoprazole 40 mg | 92.6 | vs placebo, n=162 |
| lansoprazole 30 mg | 95.4 | vs placebo, n=65 |
| rabeprazole 20 mg | 84.0 | vs placebo, n=25 |

**RAG check findings:**
- The label trial was reproduced only for pantoprazole (PMID 11095320; the abstract gives 88% on all randomised patients, the label 92.6% per protocol) and esomeprazole Study 3 (PMID 16642422).
- For omeprazole, lansoprazole and rabeprazole the RAG found only related trials, and they point the other way: omeprazole ~90, lansoprazole 90.0, rabeprazole 92–94.
- Details are in `rag-queries/curation/p2-3-ppi-ee-proposal.json` (`rag_check`, `caveats`, `ranking_decision`).

---

## 2. Current state (Kaggle @ 91cd9b8, kernel v12)

- `test_indication_gate` 36/36 · `test_typed_evidence` 10/10 · scorer hardening and anticoagulant ALL PASSED · `test_merge_lock` 8/8 · `smoke_api_grid` 352/0.
- **Scoped `erosive_esophagitis_healing`:** `no_rankable`, 0 ranked, 5 unranked (`noncomparable_evidence`), 90 excluded. It recommends no PPI. This is intended until tiers arrive.
- **Legacy path:** unchanged. It doesn't read `evidence.json`.
- **UI:** `api/query-tool.html` doesn't send `objective`, so the scoped path isn't visible in the UI yet (Phase 3).

---

## 3. Next work

- **P2-4 efficacy tiers** (D3: ship after a second objective). Tiers are what make the PPIs rankable again, with values flagged noncomparable treated as a tier, not a score. Needs a design proposal first.
- **P2-5 Diabetes A1c label sourcing under the D2 contract.** Contract `horizon_weeks` `{min: 24, max: 26}` is already supported; vildagliptin and gliclazide come from EMA SmPC. If PubMed batches are needed: Kaggle secrets (§0.6), so ask the user to confirm the secrets exist first.
- **Open from earlier handoffs:**
  - Phase 3: UI `objective`, `/api/conditions`, rendering `excluded`/`unranked`
  - invented scoring constants
  - `smoke_audit_fixes.py` lost
  - N7 antiplatelets
  - data hygiene
- **Found in passing (not DQF):** `LocalNotebook\rag-service\check_space_info.py` has a hard-coded Hugging Face token. The user was told to revoke it.

---

## 4. Tooling notes

- **Pre-apply pattern used for P2-3:**
  1. `apply_*.py --dry-run <scratch>` writes into a `git archive HEAD` copy, giving an LF diff.
  2. Kaggle patch = `git diff` (code/tests, with new files via `git add -N`) + the dry-run diff.
  3. After approval: apply, then `cmp` the working diff against the patch and the dry run before committing.
- **`python -I`** ignores `PYTHONIOENCODING`, so call `sys.stdout.reconfigure(encoding="utf-8")`. Windows Python needs `cygpath -w` paths.
- **Peer-session messages** relay user decisions. Quote the user's exact words in proposals and commits, and still ask the user directly before committing.

## 5. Resume

```bash
git -C "C:/Users/think/Project_v2/drug-quantification-framework" log --oneline -8
```
Read this handoff, `rag-queries/curation/n6b-phase2-typed-evidence-plan.md`, `rag-queries/curation/p2-3-ppi-ee-proposal.json`, and `api/eligibility.py` (`contract_ok`, `UNRANKABLE_STATUS`).
