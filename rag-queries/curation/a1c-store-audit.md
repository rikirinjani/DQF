# The six older stored A1c records — audit

Design §5 item 4: *"An audit of the six older stored A1c records — alogliptin,
empagliflozin, exenatide, linagliptin, pioglitazone, sitagliptin. They were
entered before anyone asked 'does this label report more than one monotherapy
trial?', and none has had the check dapagliflozin and ertugliflozin got. Run the
inventory against them. This should happen before the implementation, not after:
if it finds another saxagliptin, the design changes."*

Run 2026-12-25 against the committed harvest and the classifier at `5ccedc7`.

## Corrections this audit forces

Three statements of mine were wrong. All three came from reading the wrong field.

1. **"Four of the six disagree with their label-derived value."** Withdrawn.
   That compared `api/drugs.json`'s `l4_clinical.a1c_efficacy` against the label.
   The audited store is `api/evidence.json`, where every A1c record carries
   `status: label_sourced_contract_matched` — and it **agrees with the classifier
   on five of the six**. `l4_clinical.a1c_efficacy` is a stale summary field, and
   `classify_a1c.py:827` reads it as `stored_value`, which is why every
   "disagreement" this session reported was against the wrong number.

2. **"Both new values await approval; nothing is written to `evidence.json`"** —
   in commit `5ccedc7` and twice in session. Withdrawn. **dapagliflozin 0.7 @ 24 wk
   and saxagliptin 0.6 @ 24 wk are already in `evidence.json`**, entered in
   `2f67ed4`, `8fce427` and `bc74c17`. §3b changes no value in the store. What it
   changes is that the classifier can now *reproduce* records that were entered by
   hand — which is the actual result, and a better one than a new value.

3. **"Pioglitazone proposed 1.6 against a stored 0.9"** — in `5ccedc7`, the design
   doc, the classifier comment, the test comment, QMS 031 and MemPalace. Wrong at
   both ends. **1.6 is Table 17's own 45 mg cell** (`-1.6 (-2.2, -1.0)`), and it is
   what `evidence.json` holds as an approved, contract-matched record. The 0.9 is
   the stale `l4_clinical` field. What rule 4 prevents is **the bucket move**, not a
   wrong number — see the mechanism below.

## Result

| drug | `evidence.json` (audited) | `l4_clinical` (stale) | classifier today | inventory | in-horizon trials |
|---|---|---|---|---|---|
| alogliptin | 0.6 @ 26 wk | 0.6 | **0.6 @ 26** ✓ | **`unknown`** | 1 |
| empagliflozin | 0.9 @ 24 wk | 0.8 `"10-25mg"` | **0.9 @ 24** ✓ | `agree` 1/1 | 1 |
| exenatide | 0.7 @ 24 wk | 0.9 `"5-10mcg BID…"` | **0.7 @ 24** ✓ | `agree` 1/1 | 1 |
| linagliptin | 0.7 @ 24 wk | 0.6 | **0.7 @ 24** ✓ | `agree` 2/2 | 1 |
| pioglitazone | **1.6 @ 26 wk** | 0.9 | **`needs_review`** ✗ | `agree` 3/3 | **2** |
| sitagliptin | 0.8 @ 24 wk | 0.6 | **0.8 @ 24** ✓ | `agree` 2/2 | 1 |

**Item 4's own question — is there another saxagliptin among the six? — is
answered: no new one.** The one that exists, pioglitazone, was already found by
§3a and is already held in `needs_review`; design §1c records it as "a second
saxagliptin" with the same three-table breakdown re-derived here. Five of the six
labels report exactly as many in-horizon monotherapy trials as the classifier
finds. Alogliptin's count could not be read at all, so for that one the question
is **unanswered rather than answered yes** — see below.

## pioglitazone — the one record the classifier will not reproduce

The ACTOS label (`d2ddc491`, the same SPL `evidence.json` cites) reports three
placebo-controlled monotherapy trials, and **two of them satisfy the contract**:

| table | weeks | difference from placebo | in horizon |
|---|---|---|---|
| Table 17 | 26 | −1.0 / −1.0 / **−1.6** (15 / 30 / 45 mg) | yes |
| Table 18 | 24 | −1.5 / **−1.5** (30 mg forced-titration / 45 mg) | **yes** |
| Table 19 | 16 | −1.4 (30 mg) | no, D6 |

`decide()` therefore returns `needs_review` on `len(good) > 1` — two tables
qualify and choosing between them is not the classifier's call. That verdict is
**correct**, and the stored 1.6 is **also** a correctly-read number. They are not
in conflict about the value; they are in conflict about whether one trial or two
is in scope. The record was entered from Table 17 alone.

`evidence.json` cites this record's section as the bare `14.1 Monotherapy`.
Today's `apply_a1c.py` provenance fix cannot repair it: pioglitazone's captions
sit in `header_rows`, not in the caption element, so `cap_of()` returns nothing
for them. Its provenance stays a section title until the caption is read out of
the row.

**D5 against the dose labels.** The code takes `max(value)` over the qualifying
arms. In Table 17 that is the 45 mg arm at 1.6; in Table 18 the 45 mg arm is 1.5.
The 45 mg arm — the highest approved dose — appears in **both** in-horizon trials
at two different values, so D5 alone does not pick one. This is §6's open
question, "highest approved dose, or highest dose *of the trial the record
cites*", and pioglitazone is the case that makes it bite.

### D13 (user, 2026-12-25): keep Table 17's 1.6, disclose Table 18 — APPLIED

The deciding fact is in the captions, which name the two trials' designs:

| table | weeks | design | 45 mg arm |
|---|---|---|---|
| **Table 17** | 26 | **Dose-Ranging** (15 / 30 / 45 mg) | **−1.6 (−2.2, −1.0)** |
| Table 18 | 24 | **Forced-Titration** | −1.5 (−2.0, −1.0) |
| Table 19 | 16 | — | excluded by D6 |

Table 17 assigns 45 mg as a **fixed dose**; Table 18's 45 mg is the **endpoint of a
forced titration**, so it is not a clean fixed-dose reading and is the weaker basis
for a dose-specific value. The record stays at 1.6.

Applied to `api/evidence.json` the same day. The value, dose, horizon and status
are untouched; what changed is 4 lines:

- `source.section` now names the table — `14.1 Monotherapy -- Table 17. Glycemic
  Parameters in a 26-Week Placebo-Controlled Dose-Ranging Monotherapy Trial` —
  where it previously read the bare `14.1 Monotherapy` and so did not say which of
  the three tables the record came from.
- a `caveat` stating all three trials, which two satisfy the contract, why Table 17
  was kept, that the classifier **cannot** reproduce the record and that
  `needs_review` is nonetheless correct, and that D10 leaves the drug unranked.
- a `trial_inventory_note` carrying the 3/3 `agree` verdict and that two of the
  three are in-horizon.

Verified after applying: `test_typed_evidence`, `test_indication_gate` and
`test_scorer_hardening` all rc=0, and the gate PASSes (label `PIO`) with
`api_untouched` still true — that check compares the `api/` tree before and after
the *classifier* runs, so it does not conflict with a deliberate edit.

**Two gaps left open deliberately**, both recorded in the caveat: the record has no
`uncertainty` block, because the `(-2.2, -1.0)` interval has not been entered and
the table states no per-arm n; and `drugs.json`'s stale `l4_clinical.a1c_efficacy`
read 0.9 when this record was written, which the sync below has since settled.

Two further facts, neither of which resolves it: the drug is **unranked** under
D10 anyway (baseline A1c 10.3, outside the approved 7.5–8.5 band), so no published
comparison moves either way; and the stale `l4_clinical` 0.9 matches **none** of
1.6, 1.5 or 1.4, so it is not a third reading but an unrelated legacy number.

## What rule 4 actually prevents

Measured, not argued. With both halves of rule 4 switched off, every table in
pioglitazone's section 14 takes the **previous** table's heading:

| candidate | own heading | caption it is given | weeks it then reports |
|---|---|---|---|
| Table 17's | `Table 17 … 26-Week` | — | `[26]` |
| Table 18's | `Table 18 … 24-Week` | **`Table 17 … 26-Week`** | `[16, 24, 26]` |
| Table 19's | `Table 19 … 16-Week` | **`Table 18 … 24-Week`** | `[16, 24]` |

Table 18's candidate now carries three durations with no spanning header to tell
its columns apart, so `decide()` drops it on `len(c["weeks"]) != 1`. Table 17 is
then the **only** qualifying table and the drug proposes 1.6 as though one trial
were in scope. So the harm is not that 1.6 is wrong — it is right, and approved.
The harm is that recovery would **undo §3a's finding** and convert a disclosed
two-trial ambiguity back into a false single answer. Either half of rule 4
prevents this; that is why a one-half ablation shows nothing.

The rule-4 block in `validate_caption_recovery.py` was checked against the
both-halves-off module and does fail there — `[('14.1 Monotherapy', [1, 2]),
('14.2 Combination Therapy', [1, 2, 3, 4, 5])]` — so it is a real control and not
one that passes by construction.

## alogliptin — the one question the inventory did not answer

Verdict `unknown`: `monotherapy_trials_stated: None`, one study found. The
inventory could not read a trial count from the NESINA label's prose at all, so
this is not a clean bill. The value agrees everywhere (0.6 @ 26 wk, `Table 3 …
Week 26 … Monotherapy Trial of NESINA`, 25 mg arm, `-0.6p<0.01 … (-0.8, -0.3)`),
and nothing suggests a second trial — but nothing rules one out either.

Alogliptin also sits on the unresolved `pick_label()` tie (tied
`(repackager, -effective)` keys, with `metformin` and `insulin-degludec`), so the
label this was read from is not pinned. Both are open.

## The two stores

`evidence.json` is the audited record and is sound for all six. The stale field
is `drugs.json`'s `l4_clinical.a1c_efficacy`, which disagrees with it for five of
the six and which the classifier reports as `stored_value`.

Three of the five stale values carry a **dose range** rather than a dose
(`"10-25mg"`, `"5-10mcg BID / 2mg ER/week"`, `"15-45mg"`), so they were never
single-arm readings under D5. Exenatide's 0.9 appears in **no column** of its
24-week monotherapy table. Linagliptin's and sitagliptin's 0.6 each **equals** the
first data column of a two-study table — the 18-week study, which `study_groups()`
now excludes — but on this evidence that is a coincidence worth noting, not a
demonstrated cause.

### Synced 2026-12-25 (user: "Sync it to evidence")

`l4_clinical.a1c_efficacy` now takes the audited value and dose for all nine
audited drugs — five by value (empagliflozin 0.8→0.9, exenatide 0.9→0.7,
linagliptin 0.6→0.7, pioglitazone 0.9→1.6, sitagliptin 0.6→0.8) and four by dose
only, where a range gave way to the single arm the value actually comes from.
`stored_value` therefore now equals `proposed_value` for every drug that showed a
spurious diff, and pioglitazone's `needs_review` is visibly about trial count
rather than value.

**Scope was narrowed after a first attempt failed.** An A1c number lives in four
places, not two:

| where | role | synced? |
|---|---|---|
| `evidence[d].glycemic_control_a1c` | the audited record | source of truth |
| `drugs.json l4_clinical.a1c_efficacy` | summary field, read as `stored_value` | **yes** |
| `endpoints[d].a1c_reduction` | frozen P2-1 migration snapshot | **no, by design** |
| `l4_clinical.nnt_bp_control.a1c_reduction` | the legacy root it derives from | **no, by design** |

The first attempt rewrote `endpoints` to carry the audited provenance and broke
four tests: `test_all_legacy_unsourced` pins every endpoint to
`status: legacy_unsourced` with `source`/`comparator`/`horizon_weeks`/`population`
null, `test_values_equal_legacy_source` pins its value and dose to the legacy
root, and `test_migration_idempotent` asserts `build_endpoints(DRUGS) ==
ENDPOINTS` — the endpoint store is a *pure function of `drugs.json`'s root*. Those
records describe where the **migration** got its numbers, which is still the
legacy root; re-stamping them would have made them claim a provenance they do not
have. Moving the root instead would regenerate them with audited values still
stamped `legacy_unsourced`, which is the same error one level down.

So the two legacy entries stay byte-identical and **now differ from
`a1c_efficacy` for the five synced drugs, deliberately**.
`test_drugs_json_a1c_efficacy` was amended to match: the field equals the audited
record where one exists and the legacy endpoint only where none does, with
assertions that both branches are exercised and that the two rules are
distinguishable — without the last one, the audited branch would prove nothing if
every audited value happened to equal its endpoint.

Nothing reads either legacy entry: `api/eligibility.py:57` loads only the
`("evidence",)` branch and line 169 reads the audited record, and a grep of
`api/*.py` finds no reader of `nnt_bp_control` or `a1c_reduction` at all — they
appear only in `l4_schema_map.json`'s own schema audit. **Whether to move the
legacy root remains open**, and on that evidence it would change no ranking; it
is a question about what the frozen migration record should mean, not about
numbers.
