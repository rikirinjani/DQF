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

---

## Session 3 (2026-12-23) — P2-5 applied: A1c is the second objective

Pushed `dfdc396`. **The framework now returns a recommendation.** Every objective
until now answered `no_rankable`; `glycemic_control_a1c` returns `status: ok`,
which is what efficacy tiers (P2-4, D3) were waiting for.

### User decisions, all 2026-12-23
- **D5** dose: the highest approved dose arm
- **D6** horizon: 24–26 weeks stays strict (excludes semaglutide at 30 weeks and
  tirzepatide at 40 — the two strongest drugs in the class, both now visible as
  `contract_mismatch:horizon_weeks`)
- **D8** comparability: contract-matched records are rankable
  (`label_sourced_contract_matched`)
- **D10** baseline: the trial's mean baseline A1c must fall in 7.5–8.5
- **D9 is STILL OPEN**: the anchors (best 2.0 / worst 0.3) are invented constants
  with no approval. They put the whole ranked set at 5.5–6.0 instead of across
  the scale, because D6 excluded the drugs that approach 2.0.

### Live result
empagliflozin 0.9 (6.0), sitagliptin 0.8 (5.9), exenatide 0.7 (5.7),
linagliptin 0.7 (5.7), alogliptin 0.6 (5.5). Unranked: pioglitazone (baseline),
semaglutide, tirzepatide. `api/drugs.json` untouched; `api/evidence.json` 1.3.0.

### What the sourcing found
- **sitagliptin and linagliptin both stored the 18-week value** of a table
  reporting 18- and 24-week monotherapy studies side by side.
- **empagliflozin's 0.8 matched no arm in any label** (0.7 at 10 mg, 0.9 at 25 mg).
- **pioglitazone's trials ran at 10.3% baseline A1c** against 7.8–8.0 for every
  other drug; it had been leading the ranking on trial population, not effect.
  That is what D10 fixes.
- Two drugs still unsourced (**dapagliflozin 0.7, saxagliptin 0.6**): their
  tables state no trial duration anywhere, and the section prose covers several
  trials at once. A human confirming "both monotherapy trials ran 24 weeks"
  settles them.
- 18 diabetes drugs have no contract value from a US label at all.

### Traps worth remembering
- `baseline_a1c` is in a new `OPTIONAL_CONTRACT_FIELDS`, NOT `CONTRACT_FIELDS` —
  the latter is required on every record, so a diabetes-specific field there
  would have marked every PPI record incomplete.
- An **unknown transform name returns None**, so a plausible-looking
  `points_higher_better` in config would have left every drug silently unscored.
  It is now implemented, with tests.
- `apply_a1c.py` wrote **indent=1 into files stored with indent=2**: 220 real
  insertions appeared as 7616 deletions. Caught in review before the commit.
  Always read the diffstat of a data change. Same class as the CRLF trap above.

### Verification
Kaggle `dqf-gate-verify-cpu` **v22**, clean clone @ dfdc396: **PASS** — 7 suites,
gate 43/43, audit smoke 49/49, api grid 352/0, grid before == after ==
`ff2b679e…`, negative control @ `10996c1` rc 1. Mac mini agreed on the same tree.
Artifact: `rag-queries/curation/gate-verification-dfdc396.json`.
Records: QMS `VER-2026-12-23-DQF-A1C-SECOND-OBJECTIVE-005.json`, trace
`dqf-a1c-second-objective.pm1`, MemPalace `dqf-a1c-second-objective.txt`,
crashlog --complete, retrace (trace-clean).

---

## Session 3 addendum — D9 settled, P2-5 complete (`7af9dbf`)

`glycemic_control_a1c` anchored `{best: 2.0, worst: 0.0}`; `api/conditions.json`
1.1.0 → 1.2.0. Final ranking: empagliflozin 6.3, sitagliptin 6.2, exenatide 6.0,
linagliptin 6.0, alogliptin 5.9; pioglitazone unranked on baseline.
**P2-5 is now closed — every decision D5/D6/D8/D9/D10 is settled and applied.**

### The thing to carry forward
**The anchors do not change the ranking.** Five candidate pairs run through the
real endpoint gave an identical order under every one — the transform is linear,
so anchors move only the absolute level. They decide what the number *means* and
where **P2-4's tier thresholds** fall. Model this kind of choice before
presenting it; hand-computed efficacy would have missed it.

**The clustering was the finding, not a defect.** Earlier sections of this
handoff treated the tight 5.5–6.0 band as a symptom. That was wrong. The five
sourced values span **0.6–0.9 — a 0.3-point range, the same margin used to
declare two drugs equivalent**. These five drugs are *not clinically
distinguishable* on A1c. The order is stable; the gaps are inside the noise.
Anything that widens the apparent spread manufactures a distinction the evidence
does not support. **This belongs in whatever a prescriber eventually sees.**

**Anchors must never come from the set being ranked.** A floor at the current
minimum (0.6) would score the last drug 0.0 for being last and would move as soon
as a lower value was sourced — a rank dressed as a measurement. A ceiling of 1.7
is tirzepatide at 40 weeks, which the contract rejects. 0.0 is the only
non-invented floor: no placebo-adjusted effect.

**Provenance limit, recorded on purpose:** sponsor analysis plans use a 0.3%-point
non-inferiority margin and cite FDA guidance, but the guidance itself was not
read. Nothing in the repo calls 0.3 an FDA threshold. Don't add it without
reading the primary source.

**A test can keep passing while testing nothing.** The clamp assertion used 0.1
as "below the anchor" — true at a 0.3 floor, vacuous at 0.0. Now `0.1 → 0.5` plus
`-0.2 → 0.0`. When you move a constant, hunt every assertion derived from the old
one. A new assertion pins the live registry anchors so config and test can't drift.

### Open, in priority order
1. **Cross-objective anchoring inconsistency.** `erosive_esophagitis_healing` is
   95/50 (plausible-range); A1c is zero-based. Same 0–10 display, different
   meanings.
   **CORRECTION (same day):** the claim that changing the PPI anchor "moves
   published figures" was wrong, as was "bites when P2-4 compares across
   objectives". All five PPI records are `label_sourced_noncomparable`, so they
   never reach `transform()` — the 95/50 anchor scores nothing today (proved by
   setting it to 60/59: scoped response byte-identical, legacy grid unchanged).
   And nothing in D3 or the design says tiers compare across objectives. The real
   bite is that **P2-4 is what makes PPI records rankable** (2026-12-12 handoff:
   "tiers are what make the PPIs rankable again"), so P2-4 is exactly when that
   anchor goes live — and 95/50 is miscalibrated: lansoprazole's 95.4 sits ABOVE
   the ceiling and clamps to 10.0, with three of five PPIs at >= 9.5.
1b. **SETTLED (2026-12-23, user: "Rule + gate").** The anchoring rule is now
   written down in **`methodology/scoring-anchors.md`** and enforced in code.
   The rule: **floor = the no-treatment reference for that quantity type** — 0.0
   for a placebo-adjusted *difference* (A1c), the *sourced placebo rate* for an
   absolute *rate* (PPI healing %) — and **ceiling = class-achievable with
   headroom above the best stored value**. A difference has a natural zero; a
   level does not, which is why the two objectives could never share a floor.
   Anchors are fixed a priori and never derived from the set being ranked.
   **The gate:** `anchor_provisional: true` on an objective's `evidence` block
   makes `contract_ok()` fail closed with reason `anchor_provisional`, checked
   LAST so a record with a real data problem still reports that instead. The PPI
   anchor is flagged. `api/conditions.json` → 1.3.0. Inert today (PPI records
   stop at `noncomparable_evidence` first), and the scoped and legacy outputs are
   unchanged.
   **This is what gates P2-4.** To ship tiers, someone must source the placebo
   healing rate for erosive esophagitis from the labels — the same work P2-5 did
   for A1c — and set a ceiling above 95.4, then clear the flag. Clearing it
   without fixing the anchor fails `test_anchors_have_headroom_above_stored_values`
   immediately, with the numbers (95 vs 95.4).

2. **P2-4 efficacy tiers** — unblocked by P2-5, but now gated by 1b above.
3. **dapagliflozin, saxagliptin** — values clear (0.7, 0.6), trial duration absent
   from their tables. A human confirming 24 weeks adds two to the ranked set.
4. ~~**`rag-queries/kaggle_gate_verify.py` is still stale**~~ — **done** in
   `0536383`. The repo now holds the script the kernel actually runs, with
   `__HEAD__` / `__PATCH__` placeholders and an `EXPECTED_GRID` check that fails
   on a wrong or errored grid hash. v24 and v25 were both built from it.

### Verification
Kaggle `dqf-gate-verify-cpu` **v23**, clean clone @ 7af9dbf: **PASS** — 7 suites,
gate 43/43, audit smoke 49/49, api grid 352/0, grid before == after ==
`ff2b679e…`, negative control @ `10996c1` rc 1. Mac mini agreed.
Artifact: `rag-queries/curation/gate-verification-7af9dbf.json`. Records: QMS
`VER-2026-12-23-DQF-A1C-ANCHORS-D9-006.json`, trace `dqf-a1c-anchors-d9.pm1`,
MemPalace `dqf-a1c-anchors-d9.txt`, crashlog --complete, retrace (trace-clean).

### Verification of 65226e8 (the anchoring rule)
Kaggle `dqf-gate-verify-cpu` **v25**, clean clone @ `65226e8`: **PASS** — 7 suites
rc 0, gate **46/46**, audit smoke 49/49, api grid 352/0, grid
`ff2b679e…` before == after **and** `grid_matches_expected: True` against the hash
now pinned in the repo's own script, negative control @ `10996c1` rc 1. The Mac
mini ran the same tree before the commit (46/46) — that is a second architecture,
not a second clean clone.

This commit also carries `0536383`, which had no verification record of its own.

Read the grid claim narrowly. With `PATCH_B64` empty, `before == after` is
vacuous; the load-bearing check is `grid_matches_expected`, and the 704-query grid
covers the **legacy** path only, so the evidence for the *scoped* path — which is
what `contract_ok` sits on — is the 46-check gate suite, not the grid.

> **Correction (same day).** The line above originally read "`65226e8` is the first
> commit to touch `contract_ok`". False. `git log -L :contract_ok:api/eligibility.py`
> lists `e67e8ef` (created it), `2a18f83`, `91cd9b8`, `dfdc396` and `65226e8` — and
> `dfdc396`, which put the `OPTIONAL_CONTRACT_FIELDS` loop into this same function,
> was verified by Kaggle v22 on a clean clone. The function has been exercised in a
> clean clone before, more than once. Inferred, not checked; the same failure as the
> "published figures" claim corrected earlier today. The false sentence is also in
> the pushed commit message `ab4aedb`, which was not rewritten. The point the
> sentence was supporting is unaffected.

Artifact: `rag-queries/curation/gate-verification-65226e8.json`. Records: QMS
`VER-2026-12-23-DQF-ANCHORING-RULE-007.json`, trace `dqf-anchoring-rule.pm1`,
MemPalace `dqf-anchoring-rule.txt`, crashlog --complete, retrace (trace-clean).
