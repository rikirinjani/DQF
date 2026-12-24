# Overnight, unattended — 2026-12-23 into 2026-12-24

You left the laptop plugged in and asked for a stockpile of work. This is what
ran, what it found, and what needs you.

## Ground rules I held to

- **Nothing applied. Nothing committed. Nothing pushed.** `git diff --name-only`
  returns zero tracked files; every output is a new untracked file.
- **No data change** — proposed → your approval → separate apply commit.
- **P2-4 left undecided.** You hadn't answered which option, so I didn't choose.
- **No network, no Mac, no Kaggle.** Everything needed was already on disk.
  **All suite runs below are local.** A Kaggle clean-clone pre-apply run is still
  owed on anything you approve, as for P2-1 and P2-3.

Real tree at the end: 7/7 suites green, legacy grid `ff2b679e…`, 704 queries.

## Read this first

1. **The A1c gap list had a false negative.** A drug reported as having no data
   has a clean, contract-passing row in the very label the classifier cites. Cause
   traced to one line; fix is an 8-line pure addition, measured to change nothing
   else.
2. **Both records in my own proposal cited repackager SPLs** — the pipeline's own
   flag said so and I had not looked. Repointed to the NDA holders.
3. **The anchoring rule has a fail-open hole that a test deliberately pins.** Not
   an oversight: an encoded intent that contradicts the rule recorded alongside it.
4. **P2-4's blocker is not the anchor**, and on the A1c objective the spec's rule
   draws no boundary at all.

---

## 1. A gap that is not a gap — one line, traced

→ `a1c-classifier-false-negative.md`, `classify_a1c-proposed-fix1.diff`,
`classify_a1c-after-fix1.json`

`classify_a1c.py` records for ertugliflozin: *"no A1c-vs-placebo row in section
14"*. **That exact SPL contains one** — Steglatro Table 4, Week 26 placebo-
controlled **monotherapy**, 15 mg → **−0.7 (−0.9, −0.4)**, baseline **8.4**,
N=151, Merck Sharp & Dohme (checked: not a repackager, and the only ertugliflozin
label in the harvest).

**Cause.** `sections()` returns `children or secs`, assuming the parent
`14 CLINICAL STUDIES` only repeats its children's tables. Steglatro's `14.1` and
`14.2` hold **zero tables** — all seven sit on the parent — so the non-empty
children list won the `or` and every table was discarded before row matching ran.
Across all 26 drugs, **ertugliflozin is the only one affected**.

**Fix 1: 8 lines, pure addition, zero deletions.** `gaps` → `proposed`, 6 → 7.
**The whole output document is identical to the unpatched run** once ertugliflozin
is removed from both — compared in full, every bucket, every drug. (An earlier
draft claimed "byte-identical" on the strength of four fields for four drugs; this
is the real check.)

**Fix 2 I wrote, ran, and now recommend against** — kept as
`classify_a1c-rejected-fix2.diff` so the reasoning isn't lost. It preferred the
brand label over a newer generic. Measurement killed it: **no bucket change at
all** (fix 1 does the whole job); it **moves two accepted records' provenance**
(exenatide → Byetta, linagliptin → Tradjenta; values unchanged, but stored
`source.setid` would stop matching); and it **walks into a parsing bug** —
linagliptin's horizon becomes `weeks: [18, 24, 624]`, traced to Tradjenta
footnotes concatenating as `…n=136` + `24-week` → `n=13624-week`.

**What neither fix solves, now read from `decide()` rather than inferred.**
`decide()` keeps a candidate only if it is placebo-adjusted, monotherapy,
column-mapped, and has exactly one duration in 24–26. Under fix 1, dapagliflozin
picks the Macleods generic and has exactly **two** qualifying candidates, both with
`weeks: []` and an empty caption; saxagliptin's is the same. **The empty caption is
the live blocker for both** — which is what `a1c-review.md` effectively said. A
prose fallback would fix saxagliptin; dapagliflozin needs that **plus** a
monotherapy tie-break, since two survivors trip `decide()`'s "more than one table
is a choice that is not ours to make".

> Two of my accounts of this were wrong — "prefers the change-from-baseline row"
> (it emits both measures) and "18 candidates to disambiguate" (that count came
> from the rejected fix-2 run, and multiplicity is not what trips). Both were
> written before I read `decide()`.

## 2. PROPOSED: three drugs join A1c — needs your approval

→ `a1c-two-drugs-proposal.md`, `-records.json`, `a1c-ertugliflozin-proposal.json`,
`a1c-two-drugs-dry-run.diff` (+80/−6), `a1c-three-drugs-dry-run.diff` (+114/−7)

| drug | SPL | labeler | dose | baseline | value | 95% CI |
|---|---|---|---|---|---|---|
| dapagliflozin | `72ad22ae` | AstraZeneca | 10 mg | 8.0 | −0.7 | (−1.0, −0.4) |
| saxagliptin | `e286ffd4` | Glenmark (generic) | 5 mg | 8.0 | −0.6 | (−0.9, −0.4) |
| ertugliflozin | `e6f3e718` | Merck Sharp & Dohme | 15 mg | 8.4 | −0.7 | (−0.9, −0.4) |

All three return `(True, None)` from `contract_ok`. Two earlier drafts failed it —
a `unit` typo and a `population` mismatch — the gate working.

**I had to correct my own sourcing.** The first two records cited **repackager**
SPLs: `ef9e9c8c` is FARXIGA [REMEDYREPACK INC.], `d45fc842` is ONGLYZA
[PHYSICIANS TOTAL CARE, INC.] dated **2012**. Repointed; values re-read and they
agree. Saxagliptin's replacement is a **current generic**, not a brand label.

**That is not a provenance decision for you, and I twice said it was.** Printing the
labeler behind all five stored A1c records settles it: alogliptin (NESINA),
empagliflozin (JARDIANCE), pioglitazone (ACTOS) and sitagliptin (JANUVIA) are brand
labels — but **exenatide cites Amneal and linagliptin cites Sunshine Lake Pharma,
both generics.** The store already accepts generic SPLs. (A second reason to reject
fix 2: it would have moved both of those onto brand labels, silently rewriting the
provenance of accepted evidence.)

Nor is a brand label available to prefer. The raw file's `tried` log — which
records every candidate with a reason, so it *does* show what was skipped — reports
that the `Onglyza` query returned **exactly one** hit, the 2012 repackaging, before
the fetcher moved on. **Exhausted, not truncated by the 4-label cap.** For
glimepiride, `Amaryl` is queried and yields no accepted label (only DUETACT and a
Prasco combination, both rejected); its four generic hits did reach the cap, so a
deeper *generic* fetch might find one carrying tables.

> One draft of this handoff asked you for a repackager policy; the next blamed the
> harvest cap. Neither survives.

**Dry run.** Two-drug and three-drug applies rebuilt from the final records and
run separately: **7/7 green** each, legacy grid hash **recomputed in each tree** as
`ff2b679e…`/704, and **the existing five keep their exact scores** under both
`efficacy` (6.0/5.8/5.7/5.7/5.5) and `balanced` (6.3/6.2/6.0/6.0/5.9) — the
`balanced` row reproduces QMS 006, so that record's profile is `balanced`.

Two change-detectors fire as designed (`test_indication_gate.py:626`,
`test_typed_evidence.py:139`) and must move in the same commit; both diffs include
those edits. `condition_map.json` goes 1.0.0 → 1.1.0, stuck there since `e67e8ef`.

**Worth reading before approving:** under `efficacy` the three-drug set puts **five
drugs at an identical 5.7** on unequal A1c evidence; under `balanced`,
**saxagliptin outranks dapagliflozin and ertugliflozin on the worst A1c value of
the three**, carried by PK. That resembles G5 in a second objective — at its real
size: two profiles only, and exenatide and linagliptin already tie at 5.7 today.

## 3. PROPOSED: the A1c confidence intervals were sourced all along

→ `a1c-ci-proposal.json`, `a1c-ci-dry-run.diff` (+44/−8)

**Every A1c record's `quote` already contains its CI**, captured in P2-5 and never
parsed into `uncertainty` — a key **absent** from all six (not present-and-null, as
I first wrote). A parse over data already on disk. Dry-run alone: 7/7 green, grid
recomputed unchanged, **every score identical to HEAD** under both profiles.

**The coverage levels differ**, and each is now **read from that record's own
source-table row**. Jardiance's A1c row is labelled `(97.5% CI)` while the FPG and
body-weight rows in the *same table* read `(95% CI)` — so the 97.5% is specific to
the A1c endpoint. Wider by construction, handed to the **current top-ranked drug**.
Decide it; don't mix silently.

> **Correction.** The first version of that file hardcoded the levels from a lookup
> while claiming they were "read back from the label's own row label". **None of
> the stored quotes states its level** — they are bare intervals — so the claim
> could not have come from where it said. All six have since been checked against
> their source tables and held; the file now quotes the row label for each.

The record shape also differs from the PPIs' on purpose (`coverage_pct` where
theirs has `n`), and any tiering code must read both.

## 4. P2-4: the rule draws no boundary on A1c

→ `p2-4-readiness.md`

Three defensible readings of "overlapping CIs share a tier". On the **PPIs** they
disagree: one tier of five / 4+1 / 2+3. On **A1c**, every pair of the five ranked
drugs overlaps, so **all three return a single tier** — of eight with the proposals
applied. My earlier draft printed a split that was my algorithm, not the spec's,
and included pioglitazone, which D10 leaves unranked anyway.

Three decisions before code: the grouping rule, what a record with no interval
does, and the mixed coverage levels. **Neither the anchor nor the placebo rate is
on that path.**

## 5. The anchoring rule applied to the rest of the codebase

→ `invented-constants-audit.json`, probe `audit_invented_constants.py`.
Four high / three medium / one low. IC-4 and IC-5 call the **real**
`server._compute_efficacy()` on real drug dicts.

**IC-1 / IC-1b / IC-2 (high) — the anchor gate fails OPEN, and a test pins it.**
`transform({'value': 80.0}, {'transform':'percent_higher_better'})` returns **6.7**
from a hardcoded `best=95/worst=50` — the pair the rule disqualified for this
objective. `nnt_lower_better` does the same with `2/8`. **`points_higher_better`,
which I wrote in `dfdc396` alongside the rule, has it too** — and
`test_indication_gate.py:662` asserts exactly that, commented *"degenerate or
absent anchors fall back to neutral, never to None"*. **So this is a recorded
intent that contradicts the rule recorded with it**, and reversing it is a
deliberate change, not a bug fix. That is why it needs your word.

I staged the fix: `ic1-fail-closed-proposed.diff` (+23/−11). All three return
`None` with no anchor, and **the patch closes IC-3 at the same time** — a
degenerate anchor (`best == worst`) now declines instead of returning 5.0.

**Nothing live depends on the defaults**, and that is checked rather than inferred:
the registry holds exactly two objectives (`erosive_esophagitis_healing`,
`glycemic_control_a1c`) and **both declare an anchor**, so the default branch is
unreachable today; and the full scoped response for both objectives × three
profiles is **byte-identical** between HEAD and the patched tree. (The unchanged
legacy grid hash proves nothing here — the legacy path never passes `objective`, so
it never calls `transform()`. An earlier draft leaned on it.)

**IC-5 (high) — three drugs sit exactly on a legacy cut-point.** Esomeprazole's 90
on threshold 90; cimetidine's and famotidine's 50 on threshold 50. Tests are `>=`,
so each sits in the higher bucket with **zero margin**, and 0.1 less drops it a
whole tier (9.0→8.0, 5.5→4.0). Round cut-points meeting round values, so this is
**not** evidence they were fitted; the finding is fragility and no recorded
rationale (`556acdb`).

**IC-4 (medium, downgraded) — a false provenance string.** Every PPI record says
`derived_from = "api/drugs.json l4_clinical.ee_healing_8wk_pct"`, and
`test_typed_evidence.py:135` asserts that sentence — but the values were read from
DailyMed §14, and for **4 of 5** they do not equal that field. The divergence is
**deliberate** (D4 keeps the legacy keys; `PPI_VALUES` pins the label values under
option B), so my earlier "undocumented either way" was wrong — it rested on a grep
that matched nothing. What is wrong is that an auditor is sent to the wrong source.
Staged: `ic4-provenance-string-proposed.diff` (+12/−8), 7/7 green, grid unchanged,
no behaviour change.

**IC-3 / IC-6 / IC-7** a degenerate anchor returns an invented 5.0; three legacy
branches carry implicit anchors absent from `conditions.json`; four places answer
broken input with the same 5.0.

## 6. Closed, no action

`kaggle-ai/dqf_reeval_task.py`, recorded as carrying a stale `EXPECTED_HEAD`:
**the file does not exist**, at that path or anywhere in the repo.

---

## What needs you

1. ~~Approve or reject the three A1c records~~ (§2) — **PARTLY DONE 2026-12-24.**
   dapagliflozin and ertugliflozin approved and applied as `2f67ed4`
   (`evidence.json` 1.4.0, `condition_map.json` 1.1.0, eight A1c records).
   **Saxagliptin withheld**: its label reports two 24-week monotherapy trials
   with a 5 mg placebo-corrected A1c for each — Table 4 at −0.6 and a
   prose-only second trial at −0.4 (QAM) / −0.3 (QPM). Both satisfy the
   contract, so 0.6 is a choice the record did not disclose. Still open.
   **CORRECTED 2026-12-24:** "both satisfy the contract" was never checked and is
   false — the second reading fails `incomplete_evidence:baseline_a1c`, so −0.6 is
   the only contract-complete reading. See `prose-reader-design.md` §0.
   **CLOSED 2026-12-24 by D12:** saxagliptin entered at 0.6, with the second trial
   and its non-rankability disclosed in the record's `caveat`. All three A1c
   records are now in; `evidence.json` 1.5.0, nine A1c records.
   See `rag-queries/curation/a1c-three-records-review.md`.
2. ~~Apply classifier fix 1, not fix 2~~ — **DONE 2026-12-24**, on the user's word.
   Applied, then committed as `77aca33` (not pushed). `classify_a1c.py` +8/−0 (the diff
   as staged, unaltered) and the re-run regenerated the tracked
   `a1c-proposal.json` (+87/−3). Ertugliflozin moved `gaps` → `proposed`; HEAD
   and the new file are identical in every other bucket, every other drug.
   Counts 6→7 proposed, 18→17 gaps.
3. **Decide the horizon fallback** (§1): prose when the caption is empty, plus a
   monotherapy tie-break. The only change that would move the numbers.
   **Promoted to blocker 2026-12-24 by D11** — saxagliptin is held for it. Scope
   must include *reporting every* contract-matching monotherapy result found, not
   only the first, or the two-trial problem recurs silently.
4. **Decide IC-1/IC-1b/IC-2** (§5) — reversing a pinned intent; fix staged, and it
   closes IC-3 too.
5. **IC-4 provenance string** (§5) — staged, no behaviour change.
6. **Approve the CI parse** (§3) and settle the three P2-4 decisions (§4).
7. *Optional, low value:* a deeper generic fetch for glimepiride (§2).
8. **Three stale statements** still assert the anchor gates P2-4 —
   `conditions.json`'s `labels.anchor`, handoff item 1b in the 2026-12-23 file, and
   QMS 007. Left unedited on purpose.

**Dependencies, since an earlier draft wrongly said there were none:**
ertugliflozin needed fix 1 (2 before 1) — **satisfied 2026-12-24**; the drug records and the CI parse both take
`evidence.json` to **1.4.0**, so whichever lands second must be rebased on the
first and its test pin updated; the IC-4 fix takes it to 1.3.1 and would need the
same treatment. Items 3–6 are independent of each other.

## On tonight's error rate

Corrected in place, because the pattern is the useful part.

**Artefacts of my own method:** the placebo "rank reversal"; the PPI tier split;
the A1c tier split (twice); four gap-drug "candidates" from a section-title filter.
**Artefacts of truncated output:** sitagliptin's "ambiguous" interval,
dapagliflozin's "missing" one, the "79 insertions" counting diff headers.
**Measured against a file the code never reads:** the first IC-4 and IC-5.
**Asserted without running:** the grid hash, the unchanged-scores claim, and a
"byte-identical" that compared four fields — all three since actually run.
**Read wrong:** `uncertainty` null vs absent; "reverses their order" naming the
wrong pair.
**Not checked when the data was in front of me:** the repackager flag on both of my
own sources; the labelers of the five already-stored records, which answered the
"is a generic acceptable" question I was about to put to you.
**Adopted a plausible explanation without testing it:** the 4-label harvest cap —
true of 19 drugs, and not the cause for either drug I blamed it for.
**Claimed a provenance I had not used:** the CI proposal said the coverage levels
were read from each label's row label while the script hardcoded them; checked
afterwards, they held.
**Concluded without reading the code:** two different accounts of why
dapagliflozin fails, both before I read `decide()`.
**Concluded from a grep that matched nothing:** IC-4's "undocumented either way".

Nearly all made the work look more consequential; the repackager miss made it look
better sourced, and the unrun claims made it look better verified. What caught them
was printing the thing instead of describing it, and reading the code instead of
inferring it from its output.
