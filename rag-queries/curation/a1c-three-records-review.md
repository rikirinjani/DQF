# The three A1c records, checked against their own labels

**2026-12-24. Review before approval. Nothing applied.** HEAD `10f58c8`.

Written because "contract-matched" was checked on the proposal files, not on what the
diff actually lands, and because neither check asks the question that matters most:
**does the cited label report more than one result the contract accepts?**

Verdict up front:

| drug | contract | sole reported monotherapy result? | recommendation |
|---|---|---|---|
| ertugliflozin | pass | **yes** — one study, one table | **approve** |
| dapagliflozin | pass | **yes** — see §2 | **approve** |
| saxagliptin | pass | **NO — two, −0.6 and −0.4** | **hold, §3** |

---

## 1. What the diff lands is what the proposal says

Checked, because they are different objects and I had verified only one of them.
Applied `a1c-three-drugs-dry-run.diff` in a throwaway worktree, read the three
records back out of `api/evidence.json`, and compared:

- all three are **equal** to the records in the proposal JSON files;
- all three return `contract_ok -> (True, None)` *as landed*;
- baselines 8.0 / 8.0 / 8.4, all inside the D10 band 7.5–8.5;
- every existing drug keeps its exact `overall`; pioglitazone stays unranked
  (baseline 10.3 → `contract_mismatch:baseline_a1c`, which is D10 working).

Suites in that tree: 7/7 green. `evidence.json` goes to 1.4.0.

## 2. dapagliflozin — the competing candidate is not a competitor

The classifier files dapagliflozin under `needs_review` with 16 candidate groups,
two of them placebo-adjusted monotherapy — which looks like a choice being made
silently. It is not, for two reasons.

**The second candidate is from a different label.** Those groups come from the
generic SPL `91373924`, which `pick_label()` chose. The record cites the NDA
holder's own SPL, `72ad22ae` (AstraZeneca, eff. 2026-06-03).

**On the cited label, Table 7 is the only monotherapy table.** Every caption in
its section 14 was read: Tables 8, 9 are active-controlled initial combination
with metformin XR; 10, 12 add-on; 11 active-controlled vs glipizide; 13 renal
impairment; 14 pediatric add-on. Nothing else is monotherapy.

The second group's −0.3, for the record, is Table 13 — the renal-impairment
trial, which the contract excludes anyway.

**Two monotherapy trials exist; only one is reported.** The prose says *"A total
of 840 treatment-naive adult patients … participated in 2 placebo-controlled
trials … monotherapy"*, then describes only NCT00528372 (558 patients) and points
at Table 7. The second trial's result appears nowhere in section 14 — no table,
no figure in prose. Likewise the QPM cohort implied by Table 7's *"(Main Cohort AM
Doses)"*. Unreported is not a competing value.

`trial_registry: NCT00528372` was checked against the harvest: present, 8
occurrences. Sourced, not invented.

So `needs_review` here is caused by the empty caption on the generic label — the
known horizon-fallback gap — not by a genuine ambiguity.

## 3. saxagliptin — 0.6 is a choice between two reported results

**This is the finding that should stop the record.**

The cited SPL `e286ffd4` reports **two** 24-week placebo-controlled monotherapy
trials, and gives a 5 mg placebo-corrected A1c result for **both**:

1. **Table 4**, tabulated — 5 mg → **−0.6** (−0.9, −0.4), baseline 8.0,
   randomised N=106, A1c-row N=103. *This is what the record takes.*
2. **A second 24-week monotherapy trial**, in prose only — 365 patients
   randomised across 2.5 mg QAM, 5 mg QAM, 2.5 mg titrated, 5 mg QPM, placebo:
   *"Treatment with either saxagliptin 5 mg every morning or 5 mg every evening
   provided significant improvements in A1C versus placebo (mean placebo-corrected
   reductions of **−0.4%** and **−0.3%**, respectively)."*

Both are 24 weeks, placebo-controlled, monotherapy, at the highest approved dose.
Both satisfy the contract as written. The record takes the higher and does not say
the lower exists.

Why nothing caught it: the classifier matches table rows, and the second trial is
reported only in prose; my hand reading went to the table and stopped. The
contract check cannot catch it either — a record that quotes one real row passes
whether or not a second real row exists.

The record's `caveat` also does not mention it, so approving as written would
store a selection as if it were the only reading.

**The decision is yours, and it is a contract decision, not a data entry:** take
the tabulated trial, take the lower, pool them, or leave saxagliptin in review
until the horizon-fallback work reads prose properly. I have no basis to pick.

Worth noting this is the first concrete case where reading section prose changes a
*value* rather than just recovering a horizon — it strengthens the case for
pending item 3.

> **CORRECTION, 2026-12-24, after D11 was recorded.** The claim below and in §3
> that both readings "satisfy the contract" is **false, and was never checked**.
> Built as a record and run: the second trial's reading returns
> `(False, 'incomplete_evidence:baseline_a1c')`. D10 constrains `baseline_a1c`,
> the prose gives only the entry criterion "(A1C ≥7% to ≤10%)" — a recruitment
> range, not a trial mean — and that trial has no table, so no `Baseline (mean)`
> row either. **Table 4's −0.6 is saxagliptin's only contract-complete reading.**
> The hold may still be right for other reasons; see
> `prose-reader-design.md` §0, which set out three ways forward. **D12 below chose
> the first of them the same day: entered at 0.6 in `8fce427`.**

### D12 — enter saxagliptin at −0.6 (you, 2026-12-24) — supersedes D11

> "Enter −0.6"

Taken after the §0 correction: −0.6 is the only contract-complete monotherapy
reading the label offers, so entering it is not a choice between two valid
readings. The second trial is disclosed in the record's own `caveat`, with its
−0.4 / −0.3 figures and the reason it is not rankable
(`incomplete_evidence:baseline_a1c`), so the store is honest about what the label
says rather than silently carrying the higher number.

Two things in the record differ from the proposal, neither being the value:
`dose` now reads `Saxagliptin 5 mg`, the cited label's own column heading — the
proposal said `ONGLYZA 5 mg`, which this generic SPL never says — and the caveat
was rewritten from scratch rather than carrying drafting history into
`api/evidence.json`.

**D11 is superseded, not reversed on its merits.** The prose-reader work in
`prose-reader-design.md` still stands on its own: §1a's 136 silently-dropped
tables and §3c's trial inventory are independent of saxagliptin, and the
inventory is what would have flagged this label on the first run.

### D11 — hold saxagliptin for the prose work (you, 2026-12-24) — SUPERSEDED by D12

> "Hold for prose work"

Saxagliptin stays out of the typed store until section-prose reading lands. The
reasoning that follows from it: the second trial is only visible to a reader of
the prose, so the tool that will surface it should be the one that enters it.
Choosing −0.6 now would fix the higher of two contract-matching readings on the
strength of its being in a table rather than on any evidential grounds.

**This makes pending item 3 a blocker, not an improvement.** Before today it was
a coverage gap — two sourced drugs kept out by an empty caption. It is now also
the gate on a value already read and still unentered. Scope the prose work
accordingly: it must report *every* contract-matching monotherapy result it
finds, not just the first, or it will silently repeat this.

Saxagliptin's present state: in `condition_map.unsupported_in_v1`, absent from
`evidence.evidence`, legacy `endpoints.saxagliptin.a1c_reduction` untouched at
0.6 `legacy_unsourced`. The two readings, for whoever picks this up:
Table 4 **−0.6** (−0.9, −0.4), N=103/106, baseline 8.0; second trial
**−0.4** 5 mg QAM and **−0.3** 5 mg QPM, 365 randomised, prose only.

## 4. Shape inconsistencies, if the records land

The stored six share one 13-key shape and carry **no** `uncertainty`. The three
proposed records each add keys:

| | extra vs stored six | `source` missing |
|---|---|---|
| dapagliflozin | `caveat`, `uncertainty` (+ `source.trial_registry`) | — |
| saxagliptin | `caveat`, `uncertainty`, `duration_quote` | — |
| ertugliflozin | `caveat`, `uncertainty` | `kind`, `system`, `trial_pmids` |

Two problems worth settling before, not after:

**`uncertainty` collides with the pending CI parse.** Three shapes for one idea:

- dapagliflozin / saxagliptin → `{kind: "label_ci_95", low, high, n}`
- ertugliflozin → `{kind: "label_ci_95", low, high, coverage_pct}`
- the CI proposal, for all six stored → `{kind: "label_ci_95_0" | "label_ci_97_5",
  low, high, coverage_pct, coverage_source, parsed_from_quote}`

Different `kind` vocabularies, and `n` only in the first. Also `n` means a
derived-interval denominator in the PPI records (`wilson_95_derived`), but these
intervals are quoted from the label, so `n` is doing a different job under the
same name. Either strip `uncertainty` here and let the CI parse cover all nine in
one shape, or settle the shape now.

**`derived_from` is false in two of the three.** dapagliflozin and saxagliptin say
`"api/drugs.json l4_clinical.a1c_efficacy"`; the value does not come from there.
Ertugliflozin says the true thing — the SPL, section, table and row. The false
form matches the stored convention and is exactly finding **IC-4**. Matching it
keeps the store consistent and spreads the defect; fixing it here makes three
records disagree with six.

**Drafting history should come out.** "an earlier draft of this record cited a
REMEDYREPACK repackaging", "Recovered by proposed classifier fix 1" — that belongs
in the commit message and QMS, not in `api/evidence.json`. The label-content
caveats stay: the sensitivity-analysis footnote, the generic source, the prose
duration.

## 5. What approving all three would do to the rankings

Verified by running the server in the patched worktree, both trees, three profiles.

| profile | ranking |
|---|---|
| **efficacy** | empagliflozin 6.0, sitagliptin 5.8, then a **five-way tie at 5.7**: dapagliflozin, ertugliflozin, exenatide, saxagliptin, linagliptin; alogliptin 5.5 |
| **balanced** | empagliflozin 6.3, sitagliptin 6.2, **saxagliptin 6.1**, dapagliflozin 6.0, ertugliflozin 6.0, exenatide 6.0, linagliptin 6.0, alogliptin 5.9 |
| **safety** | empagliflozin 7.4, sitagliptin 7.3, **saxagliptin 7.3**, then 7.2 / 7.2 / 7.2 / 7.2, alogliptin 7.1 |

Two consequences to look at before approving:

1. **Saxagliptin ranks third on `balanced` and `safety` while holding the worst
   A1c value of the three new drugs** (0.6 against 0.7) and the lowest efficacy
   sub-score (3.0 against 3.5). Other dimensions carry it. That is the profile
   behaving as designed, not a bug — but it reads like one, and it is the number a
   pharmacist would query first.
2. **A five-way tie at 5.7 on `efficacy`** is the real state of the evidence at
   this granularity. Nothing in the output says the tie is a tie rather than an
   ordering.

`recommendation` stays `null` on the objective-scoped path, and empagliflozin
stays top in all three.

## 6. If you approve

- `apply_a1c.py` can only carry **ertugliflozin** — it reads `a1c-proposal.json`,
  where the other two sit in `needs_review`. The two hand records go in via the
  dry-run diff.
- There is **no ertugliflozin-only diff**; I would build one.
- Four files move: `api/evidence.json` (→ 1.4.0), `api/condition_map.json`, and
  the two test pins in `test_indication_gate.py` and `test_typed_evidence.py`.
- A Kaggle pre-apply run with `PATCH_B64` comes before the apply commit. Note its
  snapshot covers the PPI objective only, so it will not see the A1c ranking —
  the suites and the grid will not either.
