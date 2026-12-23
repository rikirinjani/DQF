# PROPOSED: three drugs join the A1c objective

**Status: PROPOSED. Nothing applied, nothing committed.** Overnight 2026-12-23.
Started as two drugs; a third (ertugliflozin) was recovered later the same night
by tracing a classifier defect, and is included here because it applies the same
way. Each can be approved on its own.

Records: `a1c-two-drugs-proposal-records.json`,
`a1c-ertugliflozin-proposal.json`. Diffs: `a1c-two-drugs-dry-run.diff` (+80/−6),
`a1c-three-drugs-dry-run.diff` (+114/−7). Both regenerated from the final records
after the saxagliptin quote was rebuilt from its actual table cells.

## 1. What was open

`a1c-review.md` left dapagliflozin and saxagliptin in `needs_review` for want of a
trial duration, and ertugliflozin in `gaps` as having no placebo-controlled row.
All three were wrong, for three different reasons.

## 2. The three records

| drug | SPL | labeler | table | dose | baseline | value | 95% CI | N |
|---|---|---|---|---|---|---|---|---|
| dapagliflozin | `72ad22ae` | AstraZeneca Pharmaceuticals LP | Table 7, Wk 24 | 10 mg | 8.0 | **−0.7** | (−1.0, −0.4) | 70 |
| saxagliptin | `e286ffd4` | Glenmark Pharmaceuticals (generic) | Table, two 24-wk trials | 5 mg | 8.0 | **−0.6** | (−0.9, −0.4) | 103 |
| ertugliflozin | `e6f3e718` | Merck Sharp & Dohme LLC | Table 4, Wk 26 | 15 mg | 8.4 | **−0.7** | (−0.9, −0.4) | 151 |

All three clear every D2 clause — 24–26 weeks (D6), highest approved monotherapy
dose (D5), placebo comparator, percentage points, baseline inside the D10 band of
7.5–8.5 — and all three return `(True, None)` from `contract_ok`.

Two earlier drafts of these records failed that check: once on a `unit` typo
(`percent_points`), once on a `population` string that did not match the five
already stored. The contract caught both, which is the gate doing its job.

## 3. Why the first pass missed them — traced, not guessed

Three separate defects, documented in full in
`a1c-classifier-false-negative.md`:

1. **ertugliflozin** — `sections()` returns `children or secs`; Steglatro's two
   14.x children hold **zero tables** (all seven sit on the parent), so every
   table was discarded before row matching. "No A1c-vs-placebo row" meant the
   classifier never saw a row. **Fix 1 recovers it**, and the patched classifier
   derives the same 15 mg, 0.7, baseline 8.4, Week 26 by applying D5 across both
   listed arms — which is the real check on both the fix and my hand reading.
2. **dapagliflozin and saxagliptin** — read from `decide()` itself: each has
   exactly two (resp. one) placebo-adjusted monotherapy candidates, **all with
   `weeks: []` and an empty table caption**, so they fail the duration test. The
   generic SPLs carry no caption, and the horizon is read from the caption.
   Fixing it needs a prose fallback *and*, for dapagliflozin, a monotherapy
   tie-break — giving both its candidates a duration would leave two survivors and
   trip `decide()`'s "more than one table is a choice that is not ours to make".

> **Two corrections.** A draft said the classifier "prefers the
> change-from-baseline row" — wrong; it emits both measures per table. A later
> draft blamed "18 candidates to disambiguate" — that count came from the
> rejected fix-2 run, and multiplicity is not what `decide()` trips on here. Both
> were written before I read `decide()`.

## 4. Provenance — I had to correct my own sourcing

**Both original records cited repackager SPLs**: `ef9e9c8c` is FARXIGA
[REMEDYREPACK INC.] and `d45fc842` is ONGLYZA [PHYSICIANS TOTAL CARE, INC.], dated
**2012**. The pipeline's own `repackager` flag was correct and I had not looked at
it. Repointed, with values re-read from the new sources, which agree.

Saxagliptin's is a **current generic**, not a brand label: no non-repackaged
Onglyza SPL exists in this harvest. Its caption is empty, so the horizon is quoted
from the section prose instead:

> "A total of 766 patients … participated in **two 24-week**, double-blind,
> placebo-controlled trials evaluating the efficacy and safety of saxagliptin
> monotherapy."

**A generic source is already precedented in this objective.** Printing the labeler
behind all five stored records: alogliptin (NESINA), empagliflozin (JARDIANCE),
pioglitazone (ACTOS) and sitagliptin (JANUVIA) are brand labels, but **exenatide
cites Amneal and linagliptin cites Sunshine Lake Pharma — both generics**. So
saxagliptin's source is in line with the store, not an exception to it.

Nor is a brand label available to prefer: the raw file's `tried` log shows the
`Onglyza` query returned **exactly one** result — the 2012 Physicians Total Care
repackaging — before the fetcher moved on. The brand query was exhausted, not
truncated by the 4-label cap.

> **Correction.** Earlier drafts of this file and of the handoff put the generic
> source to you as an open provenance decision, and one draft blamed the harvest
> cap. Neither survives: the store already accepts generics, and no brand SPL
> exists in the harvest to prefer.

## 5. Dry run — scratch copy, nothing written to the repo

Applied into full scratch copies of `api/`, `rag-queries/` and `methodology/`,
then the whole suite run against each.

**The suite catches two change-detectors, as designed:**

| test | pins |
|---|---|
| `test_indication_gate.py:626` | the ranked set to exactly those five drugs |
| `test_typed_evidence.py:139` | `evidence.json` version to `1.3.0` |

Both must be updated **in the same commit** as the apply — the anchoring rule's
own "fixed a priori" clause says a constant moves with the behaviour, never after.
The diffs above include those two edits.

With them updated: **7/7 suites green** — gate 46/46, scorer hardening,
anticoagulant, merge lock 8/8, typed evidence 10/10, audit smoke 49/49, api grid
352/0 — and the legacy grid hash recomputed in each scratch tree reads
`ff2b679e0b35d94ff698bef9d1939d397f019a838fe629bb0a362905bee02716` over 704
queries, identical to `HEAD`. (That hash was *run* in each tree; an earlier draft
asserted it without a command behind it.)

**These runs are local only. A Kaggle clean-clone pre-apply run is still owed**,
as for P2-1 and P2-3 — it cannot happen before the apply commit exists, but it
should happen before you trust the apply.

**The existing five keep their exact scores**, measured under two profiles:

| profile | before | after (three drugs) |
|---|---|---|
| `efficacy` | 6.0 / 5.8 / 5.7 / 5.7 / 5.5 | unchanged, +3 inserted |
| `balanced` | 6.3 / 6.2 / 6.0 / 6.0 / 5.9 | unchanged, +3 inserted |

Empagliflozin stays top-ranked in every case. The `balanced` row reproduces the
6.3/6.2/6.0/6.0/5.9 recorded in QMS 006 — so that record's profile is `balanced`,
which I had noted only as "a different profile".

## 6. What the dry run exposes, worth reading before approving

Under `prioritize='efficacy'`, the three-drug set produces **five drugs tied at
5.7**: dapagliflozin, ertugliflozin, exenatide, saxagliptin, linagliptin. Their
A1c evidence is not equal — 0.7, 0.7, 0.7, 0.6, 0.7.

Sharper still under `balanced`: **saxagliptin ranks above dapagliflozin and
ertugliflozin (6.1 vs 6.0) on the worst A1c value of the three** (0.6 vs 0.7),
carried there by its PK score.

This resembles **G5** — "ranking is driven by safety/PK weights, not efficacy",
logged in `n6b-phase2-typed-evidence-plan.md` against the PPIs — now appearing in
a second objective on contract-sourced data. Stated at its real size: it rests on
two profiles, and exenatide and linagliptin already tie at 5.7 **today**, without
this proposal. It is not an argument against approving; it is an argument that
**P2-4 tiers are load-bearing**, reached from a data question rather than from the
design note.

## 7. What applying it would touch

1. `api/evidence.json` — the new `glycemic_control_a1c` records; version
   1.3.0 → 1.4.0.
2. `api/condition_map.json` — each drug gains the objective; `unsupported_in_v1`
   shrinks accordingly; version **1.0.0 → 1.1.0**. This file's version has been
   stuck at `1.0.0` since `e67e8ef`, including through `dfdc396`, which added six
   diabetes drugs to it — so this is its first real bump.
3. `rag-queries/test_indication_gate.py` and `rag-queries/test_typed_evidence.py`
   — the two pinned assertions, same commit.
4. Nothing else. No existing value changes.

Write `indent=2` and keep each file's existing trailing-newline state; read the
diffstat before committing. Both traps bit tonight — the first diff read 4033
lines (CRLF) and a later count of "79 insertions" was counting the `+++`/`---`
headers.

## 8. Caveats to weigh

- **Saxagliptin's source is a generic, not the brand** (§4) — noted for the record,
  but not an open question: two of the five already-accepted records are generics
  too, and no non-repackaged brand SPL exists in the harvest.
- **Ertugliflozin depends on classifier fix 1.** Without it the classifier reports
  this drug as a gap, so the store and the classifier would disagree. Apply the fix
  with — or before — this record.
- **The drug records and the CI parse both take `evidence.json` to 1.4.0.** They
  are independent in content but not in version: whichever lands second must be
  rebased on the first, and its test pin updated accordingly.
- **All trials permitted rescue therapy** with LOCF prior to rescue. So do the five
  already accepted; noted for consistency, not as a new problem.
- **Dapagliflozin's cell carries a footnote** kept verbatim in the record:
  *"Sensitivity analyses yielded smaller estimates of treatment difference with
  placebo."* The label gives no smaller estimate.
- **Record shape differs from the stored five.** These records add `uncertainty`,
  `caveat` and (for saxagliptin) `duration_quote`. The stored A1c records have **no
  `uncertainty` key at all** — it is absent, not null. No schema test objects; the
  dry run confirms it.
