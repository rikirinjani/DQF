# DQF unattended runs - 2026-12-26: run 1 (05:28-08:24) and run 2 (08:51-09:07)

## RUN 2 ADDED (08:51-09:19)

Measurement-only by design. Run 1's lesson was that every withdrawn claim came from writing before
running the control; run 2 ran controls first - and **still had to withdraw a headline**, because
one enumeration crashed mid-print and I read the partial output as complete. Details below.

- **One new defect, and it holds.** apixaban's lactation value `'unknown - avoid (label)'` is
  scored as *caution* (penalty 1), not *avoid* (penalty 4): `_norm_lact` tests prefixes in the
  order safe -> caution -> avoid -> compatible -> unknown, so `'unknown'` wins and the `avoid` is
  never read. Measured at `lactation='yes'`: rank **2/6**, safety 9.0, **no warning** as stored;
  rank **6/6**, safety 6.0, warning shown if the same two words are reordered; bare `'avoid'`
  control identical to the reorder. One cell. -> sheet row 21.
- **The structural result, demoted after an end-to-end run.** The three *normalisers* really do
  differ - lactation `_norm_lact` **prefix**, pregnancy `_norm_preg` **substring**, hepatic
  **exact** - and that is why apixaban's `avoid` goes unread. But run the string through the real
  query and the difference is not three-way: on lactation it **ranks** (2/6, safety 9.0); on
  pregnancy at first trimester and hepatic at severe it is **withheld**; on hepatic at moderate it
  ranks, the rule returning False below severe. `_norm_preg`'s `D` is never reached. So end to end
  the difference is just that **lactation has no hard rule** - Codex F1's and C3's finding, not
  mine. Also corrected: an unlisted *hepatic* string is penalised (safety 9.0), **not** defaulted
  to `"safe"` - that default fires only on an absent key.
- **WITHDRAWN: "33 of 95 drugs sit outside the pregnancy vocabulary."** My enumeration of
  `eligibility`'s collections crashed on a `None` after three sets, and I read it as complete.
  **`PREG_UNKNOWN` exists** and holds exactly the four values I called "outside" - `None`,
  `'insufficient data (label)'`, `'insufficient human data (label)'`, `'limited data (label)'`.
  Pregnancy is built exactly like hepatic. The 33-withheld measurement is right; its explanation
  was wrong. Also gone: "edoxaban and dabigatran are new scope", and "four spellings decided by
  the classifier's wording".
- **Provenance, after two wrong answers.** Not the classifier; and my "the string is in no `.py`
  file" came from a grep truncated by `head -6`. It **is** in `rag-queries/_add_e1_anticoagulants.py`
  line 46, and `git show --stat da124aa` lists that script (+228) beside `api/drugs.json` (+250) -
  a one-off insertion script for the six anticoagulant records. So fix option C, scoped to the
  classifier, would not have caught it: the guard belongs on stored values in `drugs.json`.
- **WITHDRAWN TWICE, then reversed: "rows 3 and 4 empty the PPI class."** First it used row 4's
  `'unknown'` arm (withdrawn in run 1); then an option-A placement in `PREG_RESTRICTED` that the
  held block does not offer; and both applied the new value to four PPIs when it describes two.
  Measured at row 4's **actual** option (value in `PREG_KNOWN` only) on the two advisory-sentence
  labels: **5 ranked, 0 withheld**; plus row 3, **4 ranked, 1 withheld** - which is row 3 alone.
  **The rows are independent.** Better: option A is the measured **fix** for the warning
  anti-correlation - it moves the pregnancy concern onto lansoprazole and pantoprazole, whose
  labels carry "advise of potential fetal harm", for 2.0 safety points each and no loss of place.
- **Counts corrected twice over.** My 77 counted each `def check(` line; my 74 then covered only three of the four files — and I briefly wrote two *invented* filenames into this handoff before re-deriving them. Verified: **109** `check()` calls across **four** script-style files, pytest collecting 0 items from each. The objective figure likewise went 31 → **16 call sites**, two of them deliberately fake objectives.
- **One negative result:** the NSAIDs are handled correctly - nine store `C/D` and are excluded at
  third trimester, leaving only paracetamol.
- **Row 16 costed under two labelled mappings** rather than one guessed: `avoid` restricts → 14 withheld (**all six statins**); `avoid` + unknown/null → 25, adding **5 of 6 anticoagulants** and leaving warfarin. The apixaban defect also decides which mapping catches it.
- **A second negative result, now scoped down.** The six drugs I hand-read in the largest value class are all correct. The boilerplate-trap contrast I built on them is **withdrawn**: ibuprofen and sucralfate carry the same generic preamble, so "lactation boilerplate is always a real no-data statement" is false.
- **The run's biggest finding, after three withdrawn drafts.** Read at **section level** — whole lactation/nursing section per label, no keyword filter, no slice — all 42 readable cells classify by the label's own instruction: DO-NOT 8, CHOOSE 6, CAUTION 4, DATA-ONLY 18, no section 5. **Every disagreement runs one way, toward leniency. Not one cell is harsher than its label.** My "errors run both ways" rested entirely on diltiazem, and diltiazem was my own regex missing *"an alternative method of infant feeding should be instituted"* — a sentence with no nursing/breast/milk token in it.
- **And the four bare `safe` cells are v1 seed data.** `git blame` puts all four in `556acdb`, the first commit; no label pass ever revisited them, which is why no sourcing file covers them. So this is not "the label contradicts the cell" — a bare `safe` makes no label claim. It swaps an **unsourced seed** for the label's instruction, and which governs is your call.
- **A policy question, recorded not proposed.** Five no-data labels sit at penalty 0 while **35** no-data *values* sit at penalty 1 — the same epistemic state priced two ways. That's the question `fe06e98` settled for pregnancy and hepatic.
- **The sharpest-looking defect was correct.** The ARB split — olmesartan `caution` against three ARBs at `avoid`, penalty 1 vs 4 inside one class — **tracks the labels' own imperative**: "choose to discontinue nursing or drug" against "do not breastfeed". All 8 readable `avoid` cells check out. Earned, not arbitrary.
- **And correcting them still shows no warning.** Measured: the breastfeeding concern stays absent after all four changes, because `server.py:756` fires it only at `avoid`. The whole `caution` tier — **57 cells** by `Counter(_norm_lact)` — is penalised **silently**. Positive control run: all 6 statins *do* print the concern, so these are real absences. Not new (C3 and Codex F1 hold the avoid-only threshold); what's new is the size of the tier it silences.

Nothing applied, committed or downloaded in either run.

## CURRENT STATE (read this first; written 08:15, clock read from `date`; every number below printed in the preceding minutes)

**Nothing was applied.** HEAD is `d98bc3a`, unchanged since 05:28. `git status` shows nothing
modified or staged and 33 untracked entries, all mine. The eight watched files - `api/drugs.json`,
`api/evidence.json`, `api/conditions.json`, `api/server.py`, `api/eligibility.py` and the three
real test modules - hash equal to HEAD on the laptop (8/8), and the five `api/` files hash equal to HEAD
on the Mac. The suite is **86 passed**. 106 curation JSONs parse, 0 unparseable. 0 downloads.

**What the run produced:** 12 Codex findings verified by hand (55 distinct checks), a 10-agent
workflow over sections III-VIII (46 verified / 46 challenged, 5 adjustments - all five correcting
the *verifier*, not the review), 4 source-data proposals (D1-D4), and 5 axis findings.

**What awaits you:** 20 decisions in the Decision Sheet below, plus the corrections that follow it.
**Read the corrections** - three sheet rows are wrong as written, and rows 2 and 4 were measured
only after the sheet was built.

**How to read this.** The **Decision Sheet** below is authoritative — its rows were edited in
place as each was measured, so a row and its file agree. Sections above the sheet were written
earlier in the run and may contain figures the sheet later corrected; where they differ, the sheet
is right. Claims withdrawn outright: cv coverage is not a gate gap; "nulling withholds" is false;
`'unknown'` is not specially graded (a nonsense control scores identically); and row 4 is about
pregnancy codes, not oesophagitis grades.

**One finding was not new.** `neutral_imputation_on_null_FINDING.json` is largely a rediscovery of
**IC-7** in the already-committed `invented-constants-audit.json` (41b83fa), which had catalogued
the `nnt = 4.0` fallback, marked it `documented: true`, rated it **low**, and already concluded
that "a documented neutral fallback is a defensible design choice". I wrote it up as a finding
without checking whether the repo already knew. It is kept for the measured rank consequences in
rows 5 and 6 — not for the mechanism.


Follows `2026-12-26-unattended-2h.md`, whose own outcome section mis-stated the clock: that run
ran 04:45:21 → 05:28, i.e. 43 minutes, not the 1h33 I wrote. The work and the checks in it
are unaffected; only the elapsed-time line was wrong.

The user approved examining the 29 PLLR carriers, then asked for five more hours. **Stop starting new items at 09:45**; records and the outcome
section get written whatever else is unfinished.

## Standing rules (unchanged, all still in force)
1. **Heavy work on the Mac mini** — Tailscale (address in the private notes), `~/agent-work/dqf`,
   `./.venv/bin/python`. its `.local` name does NOT resolve. Kaggle is fallback.
2. **Evidence first.** Data changes go PROPOSED → explicit user approval → separate apply
   commit. Never touch `drugs.json`/`evidence.json` values, `api/`, or the gate without it.
3. **Commit/push only when the user asks.** Nothing was committed in the 2-hour run.
4. **No downloads** without the owner's go-ahead (MAC_MINI_GUIDE rule 3). That blocks the
   32-drug fetch and the 12 sweep-only re-harvest.
5. Records after the run: QMS JSON in `<home>\Agentic Layer\qms\records\verifications\`,
   `pm1-trace trace --agent <x> --action "..."` (a console script on PATH, NOT in
   self-harness/tools), MemPalace note, `crashlog.py --complete`, `retrace.py`.
6. Never read or print `.env`. Never touch the POS PCs.

## Queue
- [ ] **A. The 29 drugs carrying `insufficient human data (label)`** (user-approved). Separate
  the ones whose value came from the stock PLLR background-risk paragraph (the artifact —
  see [[label-classifier-boilerplate-trap]]) from those with a genuine drug-specific
  data-absence sentence. Watch the DIRECTION: a label that actually carries a restriction
  while DQF withholds is under-restrictive and matters most. 7 of the 29 are sweep-only
  (acarbose, furosemide, glimepiride, methyldopa, nifedipine, sitagliptin, verapamil) and
  cannot be settled from disk.
- [ ] **B. edoxaban at moderate hepatic.** Its value is `moderate/severe impairment: not
  recommended (label)` yet it is still RANKED at moderate — `_rule_hepatic_restricted`
  returns False before reading the value unless `hepatic_function == "severe"`. A concrete
  under-restriction. Measure, then propose.
- [ ] **C. The five statins' bare `contraindicated` at mild.** Penalty 3 at mild and
  exclusion only via the gate; check whether their labels contraindicate at mild at all.
- [ ] **D. The renal `> 50` boundary.** No `renal_safety` field exists, `renal_risk` is absent
  on all 28 diabetes drugs, and the comparison is strict with nine drugs sitting at exactly
  50. Audit and quantify.
- [ ] **E. Codex findings III–VII**, still unverified.
- [ ] **F. Prototype the extended gate** — scoped route + mild/moderate rows — as a PROPOSAL
  with measurements. Do NOT re-pin; both additions move the pin and that needs approval.

## Established facts not to re-derive
- 95 drugs, 10 classes. Objectives are ONLY `erosive_esophagitis_healing` and
  `glycemic_control_a1c`; `a1c_reduction` does not exist and returns `unsupported`.
- `eligibility.evaluate(drug, objective, patient)` → `(state, reasons)`.
- The drug list is `server.drugs` (lowercase); swap it IN MEMORY, never write the file.
  `eligibility` never loads `drugs.json`, so an in-memory swap is sufficient and safe.
- `HARD_RULES` holds function references — patching the module attribute alone does NOT take
  effect; rebuild the list too.
- The gate's 704-grid: outer `for pain, cv in (("inflammatory","moderate"),("none","low"))`,
  then `itertools.product(CLASSES, [30,70], ["normal","severe"],
  ["not_pregnant","third_trimester"], ["no","yes"], ["normal","severe"])`, `gi_risk="high"`,
  `prioritize="balanced"`, hashed with `ensure_ascii=False`. Live pin
  `3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05`.
- `overall` is TOP-LEVEL on a result row, not inside `scores`. The unranked key is
  `eligible_unranked`.
- `read_bytes().decode()` keeps CRLF; detect `nl` and join with it, or an anchor matches 0×.
- A check that cannot fail reads exactly like a check that passed. Assert the probe is live
  (status != unsupported, arms differ, the drug APPEARS in the output) before believing it.

## Stop condition
`git status` shows untracked only; local and Mac LF shas for `api/` and the suites equal HEAD;
68/68 green; then write the records and the outcome section, and call `wrap_up` once.

---

## OUTCOME (written 2026-12-26 ~06:20, run started 05:28)

**Nothing was applied.** `api/` is untouched in both trees; `api/drugs.json`, `api/server.py`,
`api/eligibility.py` and `rag-queries/test_indication_gate.py` all hash equal to HEAD locally
*and* on the Mac; `test_indication_gate` is 68/68; `git status` shows untracked files only; no
downloads. The gate pin is unchanged at `3e6c199f`.

### Queue items A–F

| | item | result |
|---|---|---|
| A | the 29 PLLR carriers | **done** — root cause found in `classify_pregnancy`: P4 fires on stock PLLR boilerplate ("background risk … is unknown"), misses the real phrasings, and shadows P4c. 22 cells would change. |
| B | edoxaban at moderate hepatic | **done** — and *reframed*: `test_indication_gate.py:1047` documents it as a deliberate known limit. What is new is the **cost**: 2 bucket moves, zero collateral, 4 lines. |
| C | the statins' bare `contraindicated` at mild | **done, not a defect** — documented design (F06, Phase 3) and the labels confirm its premise. Five read "Acute liver failure"; **lovastatin reads "Active liver disease"**. |
| D | the renal `> 50` boundary | **done, and it grew** — Codex F1 already had the three structural findings. New: `renal_excretion_pct` **does not hold one quantity**. |
| E | Codex findings | **done** — twelve verified by hand (F1, F2, F3, C1, C2, C3, C4, C5, C6, L3, L4, V4) plus a ten-agent workflow over sections III–VIII covering 46 more. |
| F | the extended gate | **done** — 9.4× the queries for **~1.9 extra seconds**, and it *discriminates*. |

### The three findings worth your attention

1. **Codex F1 reproduces verbatim and is still live.** Ertugliflozin wins the A1c ranking at
   *severe renal impairment* with safety **10/10** and one concern, "Lower efficacy". It ties
   linagliptin on **all four sub-scores**, so reversing the catalogue order — changing no data
   — flips the winner. See `codex_F1_VERIFIED.json`.

2. **`renal_excretion_pct` is not one quantity.** The repo's own evidence file defines
   rivaroxaban's 66 as "33% unchanged + 33% metabolites" and dabigatran's 80-85 as "unchanged".
   42 of the 51 drugs at ≥50% are hepatically metabolised. **Sucralfate stores 100** while its
   own record says "Minimal systemic absorption (<5%)". See `renal_axis_AUDIT.json`.

3. **The same "unknown" state fails closed in the gate and open in the scorer.** Six drugs have
   **no `hepatic_safety` key**; `server.py`'s `.get(..., "safe")` scores them penalty **0** while
   the gate withholds them. Lactation has **no hard rule at all** — 14 vocabulary values, none
   able to withhold, and `eligibility.py` names lactation **0 times**.

### Two corrections to my own earlier work

- **The first-trimester proposal DOES need a re-pin.** I recorded "the pin does not move,
  measured not inferred". True — *of the rule*. The proposal also renames a value string, and
  the rename alone moves the live pin. Both halves measured separately.
- **The six "None" hepatic drugs take penalty 0, not 1.** I counted them with
  `.get(...) is None`, which cannot distinguish an absent key from a null one. Found by a hash
  that would not reconcile, not by inspection.

### Still not done

- The 12 sweep-only drugs and the 32 with no raw text — both need a **download** (your call).
- `run_gate2.py` is still not version controlled (copy in `tools-unversioned/`).
- The Mac's `.synced_head` is still stale at `843713b2`.
- **User-only:** revoke the hard-coded HF token flagged in the private notes;
  add the Kaggle RAG secrets; confirm the the pending OS updates.

---

## WORKFLOW RESULT (appended 07:29)

The parallel workflow over Codex review sections III–VIII **completed**: 10 agents, 0 errors,
0 skipped, 0 empty returns, 1.73 M subagent tokens, 625 tool calls, 95.8 minutes.

**Structural check passed** — 5/5 sections, **46 verified / 46 challenged, zero findings without
a challenge verdict, zero `challenge_error`.** (This mattered: the script's `.filter(Boolean)`
would have dropped a dead section silently.)

**41 of 46 verdicts survived the adversarial challenge unchanged.** Stage 1 returned 39 CONFIRMED
and 7 PARTLY, 0 REFUTED. Of the five verdicts that moved, **all five corrected the verifier's own
additions, not the review.** The review came through essentially intact.

The one that matters most: **`V1-repro` went PARTLY → CONFIRMED.** Stage 1 said the review
attributed a nonexistent "84–90% guideline concordance" figure to the validation documents.
Stage 2 confirmed the figure is absent from the repo — then traced it to **the commissioning
brief we gave Codex** (the Codex transcript in the scratchpad, matched on workdir, session
timestamp and containing the review's own text; line 73 of the brief). Codex was accurately
reporting that it could not reproduce a number *we handed it*. My earlier relay of stage 1 —
"the agent caught Codex overstating this" — was wrong.

**Two corrections to my own work came out of it:**
1. I reported **"68/68 green"** as the gate state all run. I then wrote "86 tests in six files",
   which is ALSO wrong — see the corrections section below; it is 86 across **three**.
   `pytest rag-queries/ -q` → **86 passed in 3.04 s**, green at HEAD. 68 was true of
   `test_indication_gate.py` and incomplete as a gate statement.
2. The challenge agent **cited this project's own memory note** ("Gate covers the legacy route
   only") to catch the verifier's mild/moderate blind spot, and its controlled probe — losartan
   10.0 → 8.0 at moderate while all four `hep_silent` drugs hold 10.0, identical to the `safe`
   control — **independently reproduces my absent-key finding from the opposite direction.**

### Final stop checks (re-run AFTER the workflow, since 10 agents had Bash access here)
- `git rev-parse HEAD` → `d98bc3a`, unchanged.
- Nothing modified or staged. 24 untracked at that point, all mine. (Superseded below: two
  gitignored `.pyc` files did appear inside an agent's window; no tracked content changed.)
- Local LF shas == HEAD: `api/drugs.json`, `api/server.py`, `api/eligibility.py`,
  `rag-queries/test_indication_gate.py` — 4/4 **OK**.
- Mac shas == HEAD: the same four — 4/4 **OK**. (Later widened to **eight** files; see below.)
- `pytest rag-queries/ -q` → **86 passed**.
- 0 downloads. `api/` edited in neither tree. Mac load back to 1.63 (the owner's render finished).

Records written: QMS `VER-2026-12-26-DQF-UNATTENDED-5H-040.json` (corrected), `pm1-trace`,
MemPalace note, `crashlog --complete` (rc=0), `retrace` (trace-clean).

---

## CORRECTIONS AND FOUR PROPOSALS (appended 07:55)

An advisor pass after the workflow caught three errors in what I had written above. Corrected in
place in the curation files; recorded here because the earlier sections are wrong as written.

1. **The gate figure, three times over.** "68/68 green" covers one file. "86/86 across six files"
   was also wrong — it is **86 across three** (`test_indication_gate` 68, `test_merge_lock` 8,
   `test_typed_evidence` 10). The other three `test_*.py` files (583 lines) define **no tests**:
   script-style, a print-based `check()` and a module-level `sys.exit(1)`. And my claim that a
   regression there "would surface as a collection error" is wrong too — **measured** on a
   synthetic copy: pytest raises `INTERNALERROR`, reports **"no tests ran"**, exits **rc=3**, and
   the other tests in the directory **never run**. It cannot silently pass, but one failure there
   suppresses all 86 real results behind a traceback.
2. **C2 is re-verdicted.** I headlined it "closed by fe06e98". The workflow's challenge agent
   refuted that rationale, and it matches what I measured myself: `eligibility.py` reads
   `hepatic_safety` only at `severe`, so C2 is **stale at the rows it tabulates and live at
   mild/moderate**, where the scorer still defaults absent data to `safe`.
3. **"No agent wrote into the repo" was too strong.** Two gitignored `apply_a1c*.pyc` files
   appeared at 06:17–06:18 inside an agent's window. No tracked content changed; all **eight**
   `api/` and suite files match HEAD on both trees (the earlier note said four).
4. Also: all **five** challenge adjustments corrected the verifier, not four; **55** distinct
   checks, not 58; **29** untracked, not 24.
   **[run 2] The count, verified:** those files hold **109 `check()` calls** that pytest collects **nothing** from — `smoke_audit_fixes.py` 35, `test_anticoagulant_scorer.py` 15, `test_caption_recovery.py` 43, `test_scorer_hardening.py` 16 (= 109, each confirmed 0 items by `--collect-only`). Three of the four are *named* `test_*` and run as nothing. The 86 pytest does collect come from three other files: `test_indication_gate.py` 68, `test_typed_evidence.py` 10, `test_merge_lock.py` 8.

### Four source-data proposals, from in-repo evidence only
- **`D2_indomethacin_unsourced_PROPOSED.json`** — the catalogue's best pain NNT (1.8) with no
  source anywhere; `profiles/` has no indomethacin page and `git log -S` traces the value to the
  initial commit. Clamp headroom ends at **2.4**; nulling costs 1.2 overall. Counted: **all ten**
  NSAIDs carry `legacy_unsourced`, so the structural option removes the NSAID route entirely.
- **`D1_celecoxib_nnt_PROPOSED.json`** — the 400 mg value on the 200 mg label, CI matching no row
  in the repo. Reproduced stage 1 exactly (rank 2 / 8.1 / 9.8 → 7 / 7.8 / 8.5 → 9 / 6.9 / 5.5).
  The dose label is **inert** to scoring. I first recommended taking 3.0 from row 96 — withdrawn:
  that row's Source cell is *"Moderate — lower than ibuprofen 400 mg"*, not a source.
- **`D3_empagliflozin_cv_endpoint_PROPOSED.json`** — "14% CV mortality reduction" is the
  *composite's* figure; the label cached in-repo gives CV death at HR 0.62 (**38%**). Replacement
  wording supplied; no scoring impact, checked against all six `l2_pk.special` gates.
- **`D4_lovastatin_provenance_PROPOSED.json`** — the NNT of 50 is **correct**; the trial
  attribution is not. Checked both ways: `n6_raw/lovastatin.txt` does not exist, and the one
  "LIPID" hit in the profile is the heading "### Lipid + Safety Outcomes", so it reaches no page.

**Final state:** HEAD `d98bc3a`, nothing modified or staged, 33 untracked all mine, 8/8 shas match
HEAD locally and on the Mac, `pytest rag-queries/ -q` → **86 passed**, 106 curation JSONs parse,
0 downloads, nothing applied.

---

## DECISION SHEET

Everything waiting on you, with what it costs where I measured it. Nothing here is applied.

### Data cells — small, reversible
| # | Decision | Measured cost | File |
|---|---|---|---|
| 1 | 3 hepatic T2 cells (dulaglutide, liraglutide, valsartan); irbesartan held | moves the 704 pin to `c56e656f…` | `label_sourcing_hepatic_T2_PROPOSED.json` |
| 2 | T3's held cells: captopril, enalapril | MEASURED. Both store `'caution'` on ACE-inhibitor DILI boilerplate only. The held block's option B (treat as unknown) withholds at severe — defensible — but at **moderate** it raises enalapril 13→11 and **deletes** the hepatic concern line. Recommend **A or C, not B**, and not before row 9. | `label_sourcing_hepatic_T3_REVIEWED.json`, worked example in `hepatic_scoring_chain_OPTIONS.json` |
| 3 | 2 pregnancy cells: glyburide (2015 SPL caveat), rabeprazole | **MEASURED (run 2), and the two differ.** `'not recommended (label)'` is in `PREG_RESTRICTED`, so glyburide becomes **EXCLUDED** in both trimesters. `'insufficient human data (label)'` is in **`PREG_UNKNOWN`** — an enumerated unknown state — so rabeprazole is **WITHHELD**. Both inert at `not_pregnant`. **Independent of row 4**: measured at row 4's actual option and scope, the two rows do not interact (my earlier "0 of 5 PPIs" used arms nobody offered). | `row3_pregnancy_cells_and_row4_interaction_MEASURED.json` |
| 4 | esomeprazole `B` vs omeprazole `C` — **pregnancy** letter codes | **Option A measured at its real two-drug scope (run 2):** adding `'advise of potential fetal harm (label)'` to `PREG_KNOWN` and applying it to lansoprazole and pantoprazole — the two whose labels carry the advisory sentence — withholds **nothing** and moves the pregnancy concern onto exactly those two, for **2.0 safety points** and 0.6–0.7 overall each. That is the measured **fix** for the warning anti-correlation. | `ppi_pregnancy_letter_codes_FINDING.json`, `row3_pregnancy_cells_and_row4_interaction_MEASURED.json` |

### Source data — the four new proposals
| # | Decision | Measured cost | File |
|---|---|---|---|
| 5 | **D2** indomethacin: null the unsourced 1.8 | MEASURED at all three pain types: rank → 9/10 in every arm; overall −1.2 acute, −1.6 inflammatory, −1.5 none; efficacy 6.0 / 2.0 / 5.0. **At `pain_type='none'` the unsourced 1.8 currently ranks it FIRST of ten NSAIDs.** Nulling falls back to a documented class-median `nnt=4.0`, so it does **not** withhold. Clamp headroom ends at 2.4. | `D2_indomethacin_unsourced_PROPOSED.json` |
| 6 | **D1** celecoxib: recommendation is **A** (take row 97's 2.5 with its dose label) | B withdrawn — row 96's Source cell is *"Moderate — lower than ibuprofen 400 mg"*, not a source. C withdrawn as a *withholding* — measured, nulling keeps it ranked (acute 8/10, inflammatory 3/10, none 9/10). A moves no score and is the only option whose value, CI and dose come from one cited row. | `D1_celecoxib_nnt_PROPOSED.json` |
| 7 | **D3** empagliflozin: fix "14% CV mortality" in 3 places | no scoring impact (checked against all six `special` gates) | `D3_empagliflozin_cv_endpoint_PROPOSED.json` |
| 8 | **D4** lovastatin: strip the LIPID attribution | none — curation-only, reaches no page, no re-pin | `D4_lovastatin_provenance_PROPOSED.json` |

### Behaviour — these move the pin
| # | Decision | Measured cost | File |
|---|---|---|---|
| 9 | Hepatic penalty table A / B / C | identical on the 704 pin, **three distinct hashes** on the extended grid | `hepatic_scoring_chain_OPTIONS.json` |
| 10 | Should an **absent** `hepatic_safety` key score safe or unknown? | 12 cells, safety 10.0 → 9.0; 704 pin unmoved, extended grid moves | same file |
| 11 | First-trimester gate relaxation | **needs a re-pin to `2661daba…`** (rule alone leaves it; the rename moves it) | `pregnancy_first_trimester_DEFECT.json` |
| 12 | Classifier P4 fix + its 22 cells | **zero** states become rankable — the risk I feared is not there | `pregnancy_classifier_P4_DEFECT.json` |
| 13 | Edoxaban hepatic rule at moderate | 2 bucket moves, no collateral; breaks a test that pins the limit *by design* | `hepatic_edoxaban_moderate_DEFECT.json` |
| 14 | **D2 option C** — make `legacy_unsourced` block the legacy route | **up to 272 of 704 rows (38.6%)**: 208 emptied, 64 thinned. All 77 endpoint drugs are `legacy_unsourced`, across four whole classes. That figure is the **upper bound**, assuming the rule blocks a *drug*; 9 of the 77 (the A1c drugs) also hold a sourced record in the `evidence` container, so a per-*record* rule spares their A1c route. | `D2_…PROPOSED.json` |
| 15 | A renal hard rule, and what `renal_excretion_pct` means (`>50`→`>=50`) | 27 cells / 120 rows on the legacy grid. **Scoped route measured (run 2):** no movement at `renal=normal` (full eight-row list identical; ertugliflozin sits at rank 5 either way); at `renal=severe` **ertugliflozin falls rank 1 → 6 of 8** on one unit of one field — it is currently the top A1c recommendation for severe renal impairment *because* its value is exactly 50 and the gate is `> 50`. | `renal_axis_AUDIT.json` |
| 16 | A lactation hard rule, and which of its 14 values restrict | **Both mappings now costed (run 2).** `avoid` restricts → **14 withheld**, including **all six statins**. `avoid` + unknown/null withholds (as pregnancy and hepatic already do) → **25 withheld**, adding **5 of 6 anticoagulants** and leaving warfarin, the one stored `'compatible (label)'`. **Both "that is the conventional position" lines are withdrawn** — general knowledge, not disk. The counts come from stored values, not from running a rule. Normalisation is by **prefix** → penalty 0/1/4. Also hand-read the 6 (of 23) drugs in the largest value class that have label text: **6 of 6 correct**. | `lactation_gate_cost_and_handread_MEASURED.json` |
| 17 | `cv_risk='high'` — give it a branch, or drop it to two values | byte-identical to `moderate` in **all 18 cells where the axis does anything** (the other 15 of 33 are cells where `cv_risk` is inert, so my first "33/33" was partly vacuous). **Six** behavioural reads in `server.py`, none distinguishing them. The UI offers Low / **Moderate (default)** / High. | `cv_risk_axis_FINDING.json` |
| 18 | Adopt the extended gate (**after** 9–17, not before) | 9.4× the queries for ~1.9 s; the cv axis is **not** a gap after all | `gate_extension_PROPOSED.json` |

### Needs a download, so needs your approval
| # | Decision | Note |
|---|---|---|
| 19 | Run `fetch_label_safety.py` (32 drugs) | Mac guide rule 3. **Edoxaban returns the most** — it is the sharpest case in three separate findings |
| 20 | Re-harvest the 12 sweep-only drugs | **does not settle C1** — that belongs to row 19. `fetch_label_safety.py` *does* list apixaban, edoxaban and enoxaparin, but it stores sections **by safety axis**, so a Dosage and Administration table is kept only where its text mentions one. It may settle C1's renal criteria and probably not the rest. |
| 21 | **NEW (run 2)** — apixaban's `'unknown - avoid (label)'` is scored as *caution*, not *avoid* | `_norm_lact` tests the `unknown` prefix and never reads the `avoid`. Measured at `lactation='yes'`: rank **2/6**, safety 9.0, **no warning** as stored, versus rank **6/6**, safety 6.0, warning shown if the same two words are reordered. One cell; apixaban is the only drug with that value. | `lactation_prefix_order_DEFECT.json`  **Option B costed on the Mac (run 2):** the 704-grid hash changes `3e6c199f` → `ede221c8`, while ranked/unranked/excluded stay **identical** at 6688/2368/3104 — scores and ordering only, no eligibility movement anywhere. The baseline arm reproduced the pinned hash exactly. |
| 22 | **Six lactation cells graded below their own label's instruction** — verapamil, diltiazem (group A1) + ibuprofen, chlorthalidone, hydrochlorothiazide, sucralfate (group A2) | **All 42 readable cells read at section level (run 2).** Every disagreement runs **one way, toward leniency** — not one cell is harsher than its label. **A1:** labels say *stop* ("nursing should be discontinued", "an alternative method of infant feeding should be instituted") but sit at penalty 1; at `avoid` both drop rank 16/17 → **32 of 33** and **gain the warning**. **A2:** instruction-bearing labels stored bare `safe`; applied together, ibuprofen 1→2 of 10, HCTZ 5→8, chlorthalidone 6→9 of 33, sucralfate 1→1, **no warning appears**. `git blame`: all four bare cells are **v1 seed** (`556acdb`), untouched by any label pass. | `lactation_safe_cells_four_PROPOSED.json`  *(ranks superseded by the combined arm below)* |
| 23 | **The SGLT2 lactation split** — the same four drugs DQF already harmonised on *pregnancy* are still split on *lactation* | **Measured; prior art makes it airtight.** All four carry the same label language on both axes. `label_sourcing_seven_mapped.json` called this *"pure provenance"* on the pregnancy axis; that half was **approved 2026-12-25 and applied** — all four now share one pregnancy value — while lactation was explicitly *"NOT approved in this batch"*. The corrected value `'avoid - breastfeeding not recommended (label)'` was **already drafted by the same classifier run** under `also_found_not_proposed`. Settled arm: empagliflozin **4→24**, dapagliflozin 5→25 of 28, both gain the warning; on the scoped A1c route **rank 1 passes from empagliflozin to sitagliptin**. C3 reached the missing-warning half first. | `lactation_store37_sglt2_PROPOSED.json` |
| 24 | **trandolapril** — label says *"should not be administered to nursing mothers"*, cell reads `'caution - see label (label)'` | **Measured (run 2).** The bluntest wording found in all 79 readable labels, held at penalty 1 with no warning. At `avoid`: rank 12 → 29 of 33, overall 5.8 → 4.9, warning appears. | `lactation_store37_sglt2_PROPOSED.json`  *(ranks superseded by the combined arm below)* |
| 25 | **warfarin — flagged, not proposed** | Human data are reassuring (*"not present in human milk from… a limited published study"*) but the label says *"Monitor breastfeeding infants for bruising or bleeding"*, and warfarin is **rank 1 of 6** for a breastfeeding patient today. A separate arm at `caution` moves rank 1 to rivaroxaban and **still shows no warning** — penalty 1 is silent. None of the six anticoagulants warns today. | `lactation_fetched15_PROPOSED.json` |
| 26 | **Five PPI lactation values already drafted and never proposed** | **Found by prior-art check (run 2), not measured.** `label_sourcing_seven_mapped.json` holds, under `also_found_not_proposed`: omeprazole + esomeprazole `'caution - benefit/risk statement only (label)'`, pantoprazole + lansoprazole `'caution - unknown excretion/infant effect (label)'`, rabeprazole `'caution - see label (label)'`. Produced by the same classifier run as the approved SGLT2 pregnancy batch, scoped out of it, never put to you. Three of the five are stored bare `safe` today. | `label_sourcing_seven_mapped.json` |
| 27 | **Six more cells from the fetched labels** — lisinopril, losartan, apixaban, dabigatran, edoxaban, cimetidine | **Fetched and measured (run 2).** **lisinopril** stores `safe` against *"advise women not to breastfeed during treatment"* — rank **2→25** of 33, and it is the only ACE inhibitor in the catalogue without a label-sourced value. **losartan** stores `safe` against the discontinue-or-drug formula — rank **1→3**; the top two antihypertensives for a breastfeeding patient are both mis-graded. The three DOACs say *"breastfeeding is not recommended"* at penalty 1; apixaban's label adds a **30:1 milk:plasma** ratio. **cimetidine**: *"nursing should not be undertaken"*, stored `safe`. **semaglutide was withdrawn** — only one of its three labels instructs a stop, and that is the SNAC oral tablet. | `lactation_fetched15_PROPOSED.json` |
| 28 | **`fetch_label_safety.py` overstates what it captured** | **Found while reading the fetch (run 2).** `axes_found` names an axis whose `sections[axis]` is empty in **28 cases across 6 of 15 drugs**, so the run summary printed *"lactation found for 15/15"* when only **14** carry text — famotidine's three labels are all OTC Pepcid AC with no §8.2. This is the tool for the remaining **hepatic and pregnancy** gaps, so its summary cannot be trusted as a capture count. Fix: derive `axes_found` from the stored sections. Not fixed; committed script untouched. | `lactation_fetched15_PROPOSED.json` |
| 29 | **indapamide — a 16th cell, found by a completeness sweep** | **Measured (run 2).** Stored `'caution - unknown excretion/infant effect (label)'`. Label: *"if use of this drug is deemed essential, **the patient should stop nursing**"*. Arm A: rank **23→33** of 33 with the warning; arm B (priced as the choose-formula): **23→20**, no warning. It and diltiazem are the two conditional stops, which is why the arm is offered both ways. | `lactation_fetched15_PROPOSED.json` |
| 30 | **Which label section governs when one label instructs at two strengths** | **Method question, not a cell (run 2).** olmesartan's §8.2 is the mild choose-formula (penalty 1, matching) but its **§17 says "advise nursing women not to breastfeed"** — what candesartan, telmisartan and valsartan carry at penalty 4. candesartan runs the opposite way: its **Highlights bullet is milder than its own §8.2**. So the ARB split is correct *as read from §8.2* and vanishes if §17 governs. Every proposal in this run reads §8.2 first, so they are at least mutually consistent. | `lactation_fetched15_PROPOSED.json` |
| 31 | **`classify_lactation`'s L1 misses conditional stops — four cells are ONE defect** | **Root cause confirmed and the fix MEASURED (run 2).** `git blame` split the cells into three cohorts; the four from `a272dfe` passed *through* the classifier. Six clauses added to L1's alternation, run against the unpatched cascade over all 92 readable drugs, flip **exactly four** — verapamil (L4b), trandolapril (L5), indapamide (L4), cimetidine (L5) — with **zero** collateral, all to an existing value string. A positive control ran first; **my first adapter failed it** with `TypeError` on every drug. **diltiazem is NOT one of them** — its MATZIM LA label hits L2 and returns the stored value from its own sentence. | `lactation_classifier_L1_DEFECT.json`  **APPLIED 11:42** — six cells written, see row 33.  **CONFIRMED — kept.** |
| 32 | **acarbose and rosiglitazone — two more, found by reading the cells nobody had read** | **Measured (run 2).** Both store `'caution - unknown excretion/infant effect (label)'` against *"should not be administered to **a** nursing woman"* — an unconditional stop. Both were hidden from my own L1 clause by the **indefinite article**: it required `to (nursing|lactating)`. With `to (a |an |the )?` added the fix flips **six** cells, not four, and the positive control re-passed. Diabetes, 28 ranked: rosiglitazone **16→26**, acarbose 24→27, both gain the warning; class warnings **3→7**. | `lactation_fetched15_PROPOSED.json` |
| 33 | **Re-pin the gate's `EXPECTED_GRID`?** | **APPROVED and DONE 2026-12-27 (`VER-2026-12-27-DQF-GATE-REPIN-043`): pinned to `5b13fcb6…f78c` in both copies after re-deriving it from a fresh run; the gate now returns verdict PASS, 9/9 suites, `api_untouched` true. As measured before the re-pin:** Applying the six cells changed the 704-query grid hash from `3e6c199f…c4b05` to **`5b13fcb6…f78c`**, so `run_gate2.py` reports **FAIL** on that one item while all 9 suites pass. On the gate's own grid, buckets are **identical** — ranked 6688 / unranked 2368 / excluded 3104 before and after — so **no drug's eligibility changed**; what moved is scores and **+240 breastfeeding warnings** (304 → 544). The gate is named in your no-change-without-approval rule, so the pin is untouched in both copies. | `VER-2026-12-26-DQF-L1-LACTATION-APPLY-042.json` |

### Yours only
Revoke the hard-coded HF token flagged in the private notes; add the Kaggle
`AWS_*` secrets; confirm the the pending OS updates. Also still open: `run_gate2.py` is not version
controlled, the Mac's `.synced_head` is stale at `843713b2`, and spironolactone's vocabulary gap.

## Run 2 closed 10:11 — why early

The measurable work ran out, not the clock (08:51 → 10:11, about 1h20m of 5h). What is left needs
one of three things this run cannot supply:

1. **Your decision.** 22 decision-sheet rows, 9 `PROPOSED`/`OPTIONS` files and 4 filed `DEFECT`
   files are all waiting on approval. Nothing has been applied.
2. **A label fetch — but for 18 cells, not 53.** I said 53; that counted files in `n6_raw/` and
   ignored `label_safety_raw.json` (56 drugs) and `label_safety_seven_raw.json` (7). **79 of 95**
   have label text; **35** of them were readable without downloading anything, and reading them
   produced the run's notable finding. Only **18** genuinely need the fetch.
3. **Opening a new axis**, which this run's own record argues against: six claims were withdrawn
   here, and the later ones were withdrawn precisely because they were written fast and late.

I checked P4 as a candidate before stopping — it is already a complete filed proposal (29 cells
hand-read, root cause in `classify_label_safety.py`, 22 cell changes grouped for approval), so
re-reading its 13 on-disk cells would have repeated filed work.

**State mid-run (superseded — the user then approved the fetch and the run continued):** `HEAD d98bc3a`, nothing modified or staged, 38 untracked, 86 tests pass, 0 downloads. 

## Addendum — the 37 cells that were already on disk

The "53 unreadable" figure was wrong, and wrong the same way as the others: a file count standing in
for a data population. Reading the 35 cells held in `label_safety_raw.json` produced **five more
proposals**, one of which C3 had already reached on its display half.

**All four SGLT2 inhibitors carry the same operative sentence** — *"advise women/patients that use of
[DRUG] is not recommended while breastfeeding"* — and the same Highlights bullet. Canagliflozin and
ertugliflozin are priced at **penalty 4**; dapagliflozin and empagliflozin at **penalty 1**, stored
as bare `'unknown'`. No judgement about the sentence is needed: the project already answered it
twice, on the siblings.

Corrected, dapagliflozin goes rank 5 → 25 and empagliflozin 4 → 24 of 28 on the legacy route, and
**both gain the warning**. On the **scoped A1c route empagliflozin is currently rank 1** at 6.0 — the
single highest-ranked glycemic agent DQF offers a breastfeeding patient is a drug whose label says
not recommended while breastfeeding, shown with no warning at all. This is the one finding that
crosses the concern-line threshold; every other is a silent 0-vs-1 nudge.

Also: **trandolapril** holds the bluntest wording found in all 79 labels — *"Trandolapril should not
be administered to nursing mothers"* — in a value that literally reads `'caution - see label
(label)'`, penalty 1 (rank 12 → 29 if corrected). **Warfarin** is flagged not pressed: its human
data are genuinely reassuring but the label says *"Monitor breastfeeding infants for bruising or
bleeding"*, and it is rank 1 for a breastfeeding patient today. Omeprazole joins the policy group.
Twenty-nine cells confirmed, including all four statins and ramipril.

## Where the lactation axis stands

The fetch turned out to be 15 drugs, not 53, and all 15 returned. **92 of 95 cells are readable**;
the three that are not each have a reason — gliclazide and vildagliptin are not FDA-approved, and
ranitidine was withdrawn from the US market in 2020. (famotidine has only OTC Pepcid AC labels with
no §8.2, so it is readable-but-empty rather than unreadable.)

**18 of the 92 readable cells are graded below their own label's instruction.** Every readable cell
has now been read, so that is a count and not a floor. The claim is still one-sided on purpose. I can support that no cell stored at `avoid` lacks a stop instruction — I aimed
the likeliest counterexample at it, candesartan, and its §8.2 does say "breastfeeding is not
recommended" even though its Highlights bullet is milder. I have **not** tested the converse for
penalty-1 cells with reassuring human data, which is a policy question rather than a reading one. The
45 cells no stop pattern had matched were then read: the dominant pattern is the PLLR risk-benefit
sentence at penalty 0 or 1 (the policy group already filed), and *"caution should be exercised when X
is administered to a nursing woman"* on atenolol, bisoprolol, furosemide, methyldopa and propranolol,
which penalty 1 matches exactly. Two were not boilerplate — see row 32.

### The ranks — one settled arm, 18 cells

*(The "before" column below is **pre-apply**. Six of the eighteen have since been written to `drugs.json`, so a fresh query now starts from the "after" value for verapamil, trandolapril, indapamide, cimetidine, acarbose and rosiglitazone.)*

Earlier files measured their proposals separately, which let two drugs each be reported landing at
rank 29. These supersede all of them (age 33, `lactation='yes'`, everything else normal; NSAID at
inflammatory pain). **Arm A** prices the two *conditional* stops at `avoid`; **arm B** prices them at
`caution`, where the project already puts the choose-formula and where losartan sits.

| class | top before → after | arm A moves | warnings |
|---|---|---|---|
| **Antihypertensive** (33) | **losartan → amlodipine** | losartan **1→3**, lisinopril **2→25**, HCTZ 5→7, chlorthalidone 6→8, trandolapril 12→26, diltiazem 16→30, verapamil 17→31, indapamide 23→33 | 5 → **10** |
| **Anticoagulant** (6) | warfarin, unchanged | apixaban **2→4**, edoxaban 4→5, dabigatran 5→6 | 0 → **3** |
| **Diabetes** (28) | metformin, unchanged | empagliflozin **4→22**, dapagliflozin 5→23, rosiglitazone 16→26, acarbose 24→27 | 3 → **7** |
| **scoped A1c** (8) | **empagliflozin → sitagliptin** | empagliflozin **1→6**, dapagliflozin 4→7 | 1 → **3** |
| **NSAID** (10) | celecoxib, unchanged | ibuprofen 2→3 | 0 → 0 |
| **H2RA** (3) | famotidine, unchanged | cimetidine 3→3, 5.8→4.5 | 0 → **1** |

**Arm B** differs only for the two conditional cells: diltiazem 16→**14** and indapamide 23→**20**,
both *without* a warning, which pushes lisinopril to 27, trandolapril to 28 and verapamil to 32.
Antihypertensive warnings land at 8 instead of 10. A separate arm putting **warfarin** at caution
moves rank 1 to rivaroxaban — and warfarin still shows no warning, because penalty 1 is silent.

**What this costs the user, in one line:** for a breastfeeding patient the top-ranked antihypertensive
and the top-ranked glycemic agent both change, and the drug currently at rank 2 of 33
antihypertensives has a label that says *advise women not to breastfeed during treatment*.

### Six of the eighteen are one classifier defect, measured

`git blame` split the cells into three cohorts, and the four from `a272dfe` had passed *through* the
classifier. Six clauses added to `classify_lactation`'s L1 alternation, monkeypatched in memory and
run against the unpatched cascade over all 92 readable drugs, flip **exactly six** cells —
verapamil, trandolapril, indapamide, cimetidine, acarbose, rosiglitazone — with **zero** unintended flips, all to a value
string that already exists. A positive control ran first (ramipril, valsartan, candesartan,
telmisartan must reach L1 and match stored; olmesartan and captopril L2) — my first adapter failed it
with `TypeError` on every drug, so without the control I would have reported no flips and believed it.

### Three claims of mine died when measured

**semaglutide** is withdrawn as a cell: of its three labels only one carries the stop instruction, and
that is the SNAC oral-tablet formulation; DQF's record names no route. **diltiazem** is not a
classifier fall-through: its MATZIM LA label hits L2 and returns the stored value from its own
"decision should be made" sentence. And **insulin-glargine**'s label supports the stored `safe`.

### Credit

`codex_C3_lactation_VERIFIED.json` recorded that `unknown`-valued cells get no concern line and named
eight drugs; its category covers five of the sixteen here. C3 found the **display** half — the missing
warning. This run found the **sourcing** half — the stored value disagreeing with the label — and
measured both.

---

**State at close (22:29, clock from `date`).** `HEAD d98bc3a` — **not committed**. Modified: **3** —
`api/drugs.json rag-queries/curation/apply_label_safety.py rag-queries/curation/classify_label_safety.py`. Untracked: **44**. Tests: **86 passed in 4.78s**. Curation JSON: **116 files, 0 unparseable**. Decision
sheet: **33 rows**.

**Applied and confirmed** (asked whether to keep or back out; user: *"Keep them"*): the six L1 clauses, a per-cell
`supersedes_label` marker in `apply_label_safety.py` (its KEEP rule would otherwise have written only
cimetidine), and **six `lactation_safety` cells** — acarbose, cimetidine, indapamide, rosiglitazone,
trandolapril, verapamil. Backup at
`rag-queries/l3_output/_backups/drugs_20261226_113449_label_safety.json`.

**Caveats carried out of the verification, not into it.** Three of the six clauses did the work;
clause 2 is redundant and clauses 3 and 6 fired on nothing — clause 3 because `sentences()` discards
diltiazem's stop sentence as a 1,623-character piece before any pattern runs, **a second defect**
that also bounds the "zero collateral" claim to text surviving that filter. Five of the six cells
reproduce by running the committed classifier on `label_safety_raw.json`; **cimetidine does not**,
because the fetcher's output shape is one the classifier cannot read. The gate reports **FAIL** on
its pinned grid hash alone and was **not re-pinned**. The Mac's `api/drugs.json` is the applied,
uncommitted copy and must follow whatever you decide.
