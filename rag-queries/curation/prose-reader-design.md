# The prose reader — design

**2026-12-24. Design only. No code in this change.** HEAD `ea80656`.

Commissioned as the work D11 holds saxagliptin for. Measuring it first changed
what it should be, so §0 comes before the design.

---

## 0. A correction that moves the ground under D11

**I told you both of saxagliptin's readings satisfy the contract. I never ran
that check, and it is false.**

```
record: value 0.4, 24 weeks, 5 mg, placebo, monotherapy, no baseline_a1c
contract_ok -> (False, 'incomplete_evidence:baseline_a1c')
```

D10 constrains `baseline_a1c` to 7.5–8.5, and `baseline_a1c` is in
`OPTIONAL_CONTRACT_FIELDS` — meaning *the objective does not have to constrain
it, but once it does, a record missing it is refused*. The second trial's
passage gives only an entry criterion, *"(A1C ≥7% to ≤10%)"*, which is a
recruitment range, not a trial mean. There is no table for that trial, so no
`Baseline (mean)` row either. The value cannot be made contract-complete from
this label without inventing a baseline.

So **Table 4's −0.6 is the only contract-complete monotherapy reading saxagliptin
has.** The claim that it was a choice between two valid readings is wrong.

Where the wrong claim is now written: the commit messages of `2f67ed4` and
`ea80656`, D11 in `a1c-three-records-review.md`, the 2026-12-24 handoff, and QMS
012 and 013. All of them need the correction; I have not edited the pushed commit
messages and will not rewrite history for it.

> **CLOSED, same day, by D12.** The user chose option 1: saxagliptin is entered at
> 0.6 (commit `8fce427`), with the second trial and its non-rankability disclosed
> in the record's own `caveat`. The three options below are kept as the reasoning
> that produced that choice; they are no longer open. §6's first bullet is closed
> with them. Everything else in this design stands unchanged — §1a and §3c have
> nothing to do with saxagliptin.

**What this does not settle.** The hold itself may still be right. The second
trial is real, reported, and lower, and a store that silently carries −0.6 while
the label also says −0.4 is still making a claim the label does not quite make.
That is an argument about what the contract *should* require, not about what it
currently accepts — and it is yours, not mine. **I have not un-held saxagliptin** — superseded the same day; see the banner above.
Three ways forward, for you to pick:

1. **Enter −0.6 as contract-complete.** Defensible today: it is the only reading
   that passes. The second trial goes in the record's `caveat` so the store is
   honest about it.
2. **Keep the hold** and treat the missing baseline as the thing to resolve — the
   FDA review or the trial publication (NCT00121667 and its sibling) would carry a
   mean baseline the label omits. That leaves the objective's source rule as-is
   and widens where evidence may come from.
3. **Keep the hold and change the contract** so a drug whose label reports
   several monotherapy trials cannot be ranked from one of them. That is a real
   methodology position and would affect more than saxagliptin.

The design below is worth building under any of the three, because the defects in
§1 are independent of which you choose.

---

## 1. What is actually broken — measured, not assumed

Three separate defects. Only the second is what "prose reading" was meant to fix,
and the first is the one I would fix first.

### 1a. The dedup key silently drops 136 tables

`classify_a1c.py` skips a table it has already seen, keyed `(caption, row_count)`:

```python
key = (cap, len(tb.get("rows") or []))
if key in seen: continue
```

The key exists because the parent section repeats its children's tables. But
**with an empty caption it degenerates to the row count alone**, so two genuinely
different tables of equal length collide and the second is discarded before any
matching runs.

**Re-counted inside the real loop (the provisional 136 was wrong).** Walking
`sections()` exactly as `classify()` does, over the 534 tables it actually reaches:

| | |
|---|---|
| dedup hits that are genuinely the same table | **0** |
| dedup hits that discard a **different** table | **68** |
| of those, carrying a placebo reference | **27** |
| of those, no placebo reference (filtered out anyway) | 41 |

136 double-counted: my first pass walked every `clinical_studies` entry, so a
parent and child copy of one collision were tallied twice.

**The zero is the finding.** The guard exists to suppress the parent section
repeating its children's tables — and that repetition does not occur in what it
guards, because `sections()` returns either the children or the parent, never
both. Every one of its 68 hits discards a different table. The key is not merely
too coarse; on this harvest it has no upside at all.

This is worse than the false negative that started all of it, because the
candidate lists the classifier prints are *incomplete* and nothing says so. A
reviewer reading "16 candidates" cannot tell that others were never offered.

**Fix (written, verified, Kaggle v33 PASS):** key on `(caption, the rows
themselves)` — a tuple of row tuples, so no hash and no collision risk, and no new
import. It still collapses a table that genuinely repeats, and drops nothing that
differs; both directions are covered by the negative control below.

**What it caught on the first run — a second saxagliptin.** Pioglitazone moves
`proposed` → `needs_review`, because the ACTOS label reports *three*
placebo-controlled monotherapy trials and two satisfy the contract:

| table | weeks | difference from placebo |
|---|---|---|
| Table 17 | 26 | −1.0 / −1.0 / −1.6 (15/30/45 mg) |
| **Table 18** | **24** | **−1.5 / −1.5 — dropped by the old key** |
| Table 19 | 16 | correctly excluded by D6 |

The stored typed record cites Table 17 at 1.6 pp. Table 18 was discarded before
the placebo filter ever saw it, so the classifier reported one pivotal result
where the label states two — the §3c defect, in a record already in the store.
No ranking moves: both trials' baselines are 10.2–10.8, outside D10's 7.5–8.5, so
pioglitazone stays unranked on `contract_mismatch:baseline_a1c` either way.

Saxagliptin goes 8 → 21 candidate tables with **0 qualifying either side**, so
`8fce427` stands. Every other drug keeps its bucket and its single candidate.

**Negative control, both directions** (the lesson from `6a3eaea`):

- *Must fire:* reverting the fix gives 1 qualifying pioglitazone table, not 2.
- *Must not over-fire:* on a synthetic label holding one table twice the new key
  still yields 1 candidate; on two tables of equal shape with different values it
  yields 2, where the old key yields 1.

### 1b. 287 tables have no caption at all

27% of the 1047 tables in the harvest (`287`) carry an empty caption. That is what
hid dapagliflozin's duration and its `Monotherapy` arm label, and what sent two
sourced drugs to `needs_review`.

### 1c. One drug has a monotherapy result stated only in prose

Searching every label's section-14 text for a sentence containing
`placebo-corrected|placebo-adjusted|placebo-subtracted` **and** a percentage:
**saxagliptin only**, consistently across three of its four SPLs. (An
empagliflozin hit is a flattened table leaking into the `text` field, not prose.)

So the prose-only-result phenomenon is rare — but §0 shows it does not even
produce a usable record here, which is the strongest argument for treating it as
a *reporting* problem rather than an extraction problem. See §3c.

> Caveat on this count: the regex names three hyphenated forms. A broader sweep on
> "versus placebo" and "compared with placebo" matches hundreds of table
> fragments and has not been separated from genuine prose. The figure is a lower
> bound, and §5 requires the broader sweep before implementation.

---

## 2. What not to build

**"When the caption is empty, read the duration from the section prose" is wrong
on this data, and the classifier already says so:**

```python
# The section prose is NOT used -- it covers many trials at once, so it would tie
# a table to a duration that belongs to a different study.
```

Quantified: of the **228** tables with no duration of their own, only **12** sit
in a section whose prose names exactly one duration. **195** sit in sections
naming two or more, where borrowing is a coin flip, and 21 in sections naming
none.

Saxagliptin itself is the proof. Its 14.1 prose covers the whole monotherapy *and*
add-on programme and names many durations; "take the duration from the section
prose" would not have resolved it. The record's `duration_quote` was me picking
the right sentence by hand, which is not an algorithm.

**Duration recovery has to be local to the table, not to the section.** That is
what §3b does.

---

## 3. The design

Three components, independently landable, in the order I would land them.

### 3a. Content-based dedup — fix 1a first

Smallest change, largest effect, and it needs no new concepts. It will *increase*
candidate counts, so land it alone and read the diff: every drug whose bucket
changes is a table that was being dropped.

### 3b. Caption recovery — strict, and allowed to abstain

> **BUILT 2026-12-25. Gated on the Mac mini: 9/9 suites, 704-query grid
> `ff2b679e…`, `api_untouched`, `reproduces_committed_proposal`.**
>
> Re-measured on the uncapped harvest (the figures below were taken on text cut
> at 12,000 characters) and implemented as `recover_captions()` in
> `classify_a1c.py`, with negative controls in
> `rag-queries/test_caption_recovery.py`.
>
> | on the 394 captioned tables `sections()` exposes | |
> |---|---|
> | accepted | **366** |
> | right table number | **366** — precision **100%** |
> | **recovered text equal to the stored caption** | **366 — exact, every one** |
> | abstained | 28 |
>
> Recall on uncaptioned tables: **111 of 144**. The report is committed at
> `rag-queries/curation/caption-recovery-report.json` and regenerated by
> `rag-queries/validate_caption_recovery.py`, which is in both gate suite lists
> and exits non-zero unless wrong = 0 *and* text-exact = accepted.
>
> **The denominator in §5 item 2 is wrong: it is 394, not 760.** 760 counts raw
> `clinical_studies`, where the parent repeats each child's tables; 394 is the
> count through `sections()`, which is the view the classifier reads. Same
> parent/child double-count as the 45-vs-102 at-cap figures.
>
> **Four rules had to be added that this section does not state, and they are what
> the precision rests on.** Rules 1 and 4 are load-bearing for values; 2 and 3 are
> guards (see the ablation table below). "Nearest preceding heading" presumes you know where a
> table sits in the section text; finding that is the hard part, and three
> prototypes got it wrong three ways before the bar was met — each one silently
> relabelling combination tables as monotherapy, the exact error this section
> exists to prevent:
>
> 1. **Anchor only on cells occurring exactly once in the whole section text.**
>    Uniqueness among the section's *stored* tables is not enough: `tables_of()`
>    keeps only the A1c-bearing table (`fetch_a1c_labels.py:116` — a table is kept
>    only if `A1C` matches its cells or its caption), so canagliflozin's `14.1`
>    holds one table against 30,785 characters containing ten tables' content,
>    where every cell is trivially unique. A shared row label then anchored it at the first table in
>    the text and recovered `Table 10 … INVOKANA as Monotherapy` for its
>    combination `Table 16`.
> 2. **Placements must strictly increase**; abstain on any table that cannot be
>    placed in order. This was added after a prototype placed linagliptin's tables
>    `[1474, 6066, 9942, 13529, 4214, …]` and its combination `Table 9` recovered
>    `Table 5 … Monotherapy`. **On the shipped code, ablating this rule changes no
>    value** — rule 1 already prevents that case — so it is kept as a guard, not
>    credited with a fix.
> 3. **A `Table N` followed by `)` is a prose cross-reference, not a heading.**
>    Without this, pioglitazone recovered 625 characters of running prose —
>    `Table 25). The mean daily insulin dose at baseline in both treatment groups
>    was approximately 70 units. …` — and glimepiride recovered the bare string
>    `Table 4).`. **Length is not the test and a bound would be wrong**: these
>    labels write captions up to **975** characters themselves (ertugliflozin's
>    carry their footnotes inside the caption element) and 106 of the 394 stored
>    captions run past 200, so rejecting long spans would discard real captions
>    while keeping `Table 4).`.
> 4. **A table whose own first row is its caption claims the heading matching its
>    own number, and is then skipped.** `tables_of()` sometimes parses the caption
>    into a cell instead of the caption element — pioglitazone's every table is
>    like this, `row[0][0]` reading `Table 17. Glycemic Parameters in a 26-Week …
>    Monotherapy Trial`. Such a table cannot be anchored, because its one long cell
>    is the caption and the caption also appears in the prose, so it abstained and
>    **let the next table claim its heading**. Every table in the section then
>    shifted by one: `14.1` gave Table 17's heading to Table 18's data, and the
>    drug returned to `proposed`. The 1.6 itself is right — it is Table 17's own
>    45 mg cell and an approved `evidence.json` record — but Table 18 (24 weeks,
>    45 mg at 1.5) also satisfies the contract, so the correct verdict is
>    `needs_review` and the shift would undo §3a's finding. Caught by §5 item 1 —
>    it was the third drug to change bucket, which this section's acceptance list
>    forbids. Full mechanism in `a1c-store-audit.md`.
>
> **The span question is answered, and not by picking a length.** This section
> required a verbatim quote without saying where the quote ends, and the end
> decides what `durations()` sees. The caption ends where the table's grid
> begins: at the first header cell *followed immediately by the second*. The first
> header cell alone is not enough — "Placebo" matches "Placebo-Controlled" inside
> the caption itself, which truncated 9 of 366. Measured against the stored
> captions: the header pair reproduces **366/366 exactly**; a fixed 220-character
> span reproduces **10**.
>
> **`decide()` had to start consulting `excluded_population()`, and that is part of
> this change, not a separate cleanup.** The filter was called at exactly one
> site, inside `found()`, so it set the inventory flag and nothing else. It was
> unreachable only because the tables concerned had no caption to be excluded by;
> recovery supplies exactly that caption. Without the filter, recovery gives
> dapagliflozin's renal `Table 13` everything it needs to qualify, `decide()` sees
> two monotherapy studies and holds the drug in `needs_review` — **blocked by the
> renal trial itself.** With it, `Table 7` stands alone.
>
> **Which rules are load-bearing, measured by ablating each against the real
> harvest and re-deriving the proposal** (not by argument):
>
> | rule switched off | effect on the proposal |
> |---|---|
> | 1. unique anchor cells | **dapagliflozin and saxagliptin both leave `proposed`** |
> | 2. strictly increasing placements | no value changes |
> | 3. cross-reference rejection | no value changes; it removes garbage captions (`Table 4).`, 625 characters of running prose) |
> | 4. self-captioned tables — **both halves** | **pioglitazone returns to `proposed`**, because Table 18's candidate inherits Table 17's caption, reports `[16, 24, 26]`, and is dropped — see `a1c-store-audit.md` |
> | `decide()`'s population filter | **dapagliflozin leaves `proposed`** |
>
> Rule 4 is implemented twice over — the table claims its heading *and* is skipped
> when captions are emitted — and **either half alone prevents the regression**, so
> a one-half ablation shows nothing. No synthetic reproduces rule 4 either: a
> self-captioned table cannot be anchored with the rule off any more than with it
> on, and the harm appears only in a section whose other tables then shift onto its
> heading. Its control is therefore on the real label, in
> `rag-queries/validate_caption_recovery.py`.
>
> **Result on the store** — `proposed 6 | excluded 2 | needs_review 3 | gaps 17`
> → **`8 | 2 | 1 | 17`**. Exactly the two drugs §5 item 1 permits change bucket:
>
> | | |
> |---|---|
> | **dapagliflozin** | `needs_review` → `proposed` **0.7 @ 24 wk**, which **equals its stored value** |
> | **saxagliptin** | `needs_review` → `proposed` **0.6 @ 24 wk**, the value already entered under D12 from a different label |
>
> Inventory: dapagliflozin `unknown`→`disagree`, exenatide `unknown`→`agree`,
> semaglutide `found` 2→1, saxagliptin `identifiable` True. Nothing is written to
> `evidence.json`; both new values await approval.
>
> **The `624`-week hazard this section names was live and is now closed.** `WEEKS`
> required a boundary only *after* the digits, so a footnote glued to a duration
> (`…n=136` + `24-week trial:` → `13624-week`) matched its last three digits and
> yielded a 624-week trial. The regex now requires a boundary before them, so that
> text matches nothing and the candidate goes to review for having no duration
> rather than a fabricated one. A plausible range (1–260 weeks) is enforced, and a
> candidate naming anything outside it fails to review rather than having the bad
> duration quietly dropped. Both changed no value on this harvest — they are
> protective, not corrective.


> **AMENDED 2026-12-24, after e58865f. Read this before building any of it.**
>
> The premise below — that the captions are merely mislaid inside the document — is
> true less often than I assumed, and where it is true a cheaper remedy usually
> exists. Three measurements, all on the committed harvest:
>
> **1. Caption loss tracks the LABEL, not the parser.** `pick_label()` sorts on
> `(repackager, -effective)` — non-repackager, newest — so the label in use is
> whichever was filed most recently, and caption completeness is not a factor.
> Saxagliptin's *chosen* generic loses 9 of 10 captions where its two sibling
> generics lose none. For labels like that the caption is not lost at all; we are
> reading the wrong document. **This much holds.** What does *not* hold is the
> brand/generic story I originally told here — see the correction below.
>
> > **CORRECTED 2026-12-24 (workflow wf_91d26ef6-447, re-verified by hand).** This
> > measurement first read "across the four drugs whose harvest holds both a brand
> > and a generic SPL: brand 0/20, generic 20/49 (40%)". **That was a selection
> > effect, and it pointed the remedy the wrong way.** The set excluded every brand
> > label that loses captions. Saxagliptin supplied 9 of those 20 generic losses
> > while holding *no* non-repackager brand SPL at all, so it was never one of "the
> > drugs holding both"; and the two drugs that genuinely hold both and whose brand
> > *does* lose captions were left out. Over all **five** drugs that actually hold
> > both — alogliptin, dapagliflozin, exenatide, linagliptin, liraglutide:
> >
> > | | captions empty |
> > |---|---|
> > | brand (NDA holder) labels | **11 / 40 (28%)** |
> > | generic labels | **17 / 44 (39%)** |
> >
> > The gap nearly vanishes, and **the single worst label in the harvest is an NDA
> > holder's own**: `VICTOZA (LIRAGLUTIDE) INJECTION [NOVO NORDISK]` at **10/10**
> > empty. `ACTOS [TAKEDA]` loses 9/9. So "prefer the NDA holder over a newer
> > generic" is wrong exactly where it would bite: for liraglutide it would select
> > VICTOZA (10/10) over the chosen Teva (3/3) *and* over Mylan (0/10); for
> > alogliptin it would pin NESINA (1/10) over Padagis (0/9). The rule the data
> > supports has no brand/generic term in it at all — **prefer the label that
> > parses**. Keep the provenance question separate: it is about citing the right
> > document, not about which one the parser can read.
>
> **2. The premise has a hard counterexample — and the harvest is cutting the text.**
> Semaglutide's chosen label is missing the caption for its add-on table *and* the
> heading for it. The correct phrasing throughout is "unrecoverable **from this
> harvest**", and 2026-12-24 found out why that qualifier is load-bearing:
> **`fetch_a1c_labels.py`'s `parse()` stored `txt[:12000]`**, so every section's text
> was truncated at 12,000 characters. (It is now the `--max-chars` option, default
> 12000; pass 0 for no cap.) Semaglutide's `14.1` is *exactly* 12,000 and ends
> mid-word ("…imputed using multiple imputation bas"). Its heads run 3, 4, 5, 6, 7 —
> the **9** I first reported came from a different section (`14.2`, the
> cardiovascular trial), so the add-on table's heading is not demonstrably absent
> from the label; it is simply **past the cut**.
>
> **45 sections across the harvest sit exactly on the cap, and 13 of the 26 drugs'
> *chosen* labels are affected** — counted through `sections()`, the view the
> classifier reads; the raw file holds 102 at-cap sections across 60 labels — — alogliptin, canagliflozin, dapagliflozin,
> dulaglutide, empagliflozin, ertugliflozin, insulin-degludec, linagliptin,
> liraglutide, rosiglitazone, saxagliptin, semaglutide, sitagliptin. This reaches
> further than §3b: **`stated()` reads section text**, so a label whose "participated
> in N placebo-controlled trials" sentence falls past 12,000 characters yields no
> count and lands in `no_claim` or `unknown` for a reason that has nothing to do with
> the label. How many of the inventory's 11 `no_claim` verdicts that explains cannot
> be told from the harvest — answering it needs a re-fetch at a higher cap and a
> diff. **Nothing downstream should be trusted to distinguish "the label is silent"
> from "the harvest cut it off" until that runs.**
>
> **3. Two of the three cases I built this for have other fixes.** Dapagliflozin was
> never a caption problem: on the NDA holder's label the caption is present and
> complete and reads `Table 13: … and Renal Impairment (eGFR 45 to less than 60
> mL/min)`, and the population filter was simply not reading it — fixed in e58865f,
> and §3b would have handed `arm_type()` a caption it already had. Exenatide on
> BYETTA returns the hand-read verdict directly.
>
> **What this does NOT establish, and I nearly wrote that it did.** On the labels
> `pick_label()` *currently* chooses, all three still come back `unknown` with
> `identifiable=False`. §3b would fix that, and the population filter does not. So
> §3b is not dead — it is **narrowed** to one case: a label whose caption is lost
> from the caption field, present in the section text, and for which no better label
> exists in the harvest. Nobody has counted that set.
>
> **So the order changes.** Measure that set first; then compare it against the far
> cheaper change of teaching `pick_label()` to prefer a label whose captions survive.
> If the set is small, §3b is not worth its 100%-precision bar. **But the two are not
> substitutes** (corrected 2026-12-24): run on each claimed better sibling, switching
> the label changes *nothing* for alogliptin (`unknown`→`unknown`, same proposed
> value), pioglitazone (`agree`→`agree`, same bucket) and liraglutide
> (`no_claim`→`no_claim`); and for dapagliflozin the two remedies actively disagree —
> switching to FARXIGA gives `found` 2→1 and `unknown`→`disagree`, while recovering
> the captions on the *chosen* Macleods label keeps `found=2`/`unknown` but turns a
> `needs_review` into a proposed 0.7 @ 24 wk value. "§3b buys nothing" cannot be
> inferred from "the label switch is cheaper"; they fix different things. One caution if the label change
> goes first: it must land *after* the population filter, which it now has, or
> dapagliflozin's brand label publishes a false `agree` at 2 found against 2 stated —
> the flag vanishing entirely. That ordering is the one thing here that is settled.

The captions are not missing from the document. They sit in the section's `text`
field as `Table N: …` headings, immediately before the flattened table content.
The parser lost the association; the data is there, and it is tracked — so the
classifier can recover it **without re-fetching**, which matters because the gate
reproduces from the committed harvest.

**The naive version does not work, and fails in the dangerous direction.** Taking
the nearest preceding `Table N:` heading, validated against the 760 tables that
*do* have captions:

| | |
|---|---|
| recovered caption matches the stored one | 392 (51%) |
| recovered but **different** | **71** |
| no anchor found in the section text | 297 |

The 71 are not random. Ertugliflozin's add-on Tables 7, 8 and 9 all come back as
*"Table 4: Results at Week 26 from a Placebo-Controlled **Monotherapy** Study"* —
an add-on table relabelled as the monotherapy one. That is the exact error the
whole thread exists to prevent, produced at scale.

**The strict version works.** Accept a heading only when exactly one anchored
table claims it; abstain otherwise:

| | |
|---|---|
| accepted (made a claim) | 226 |
| **correct** | **224** |
| **wrong** | **2** |
| abstained | 534 |
| **precision on accepted** | **99%** |

> **Both error counts are lower bounds.** The comparison scores a 0.75 fuzzy ratio,
> which rates "Table 7 … Week 26 … Add-on" against "Table 8 … Week 18 … Add-on" as a
> match. So "2 wrong" and the naive variant's "71 wrong" are floors, not totals.
> Re-run both requiring the table NUMBER to match exactly before relying on either
> figure — §5's 100%-precision bar is defined against the strict comparison, not
> this one.

That is the usable shape: low recall, near-zero error, and silence where it cannot
tell. Recall matters far less than precision here — an abstention sends a drug to
`needs_review`, which is where it already is.

**Requirements:**

- Precision on the captioned validation set must be **100%** before it is used on
  uncaptioned tables. The 2 current failures are to be read individually and
  either excluded by a sharpened rule or accepted with a written reason.
- A recovered caption is a **verbatim quote** from the label's own text, stored in
  the candidate as `caption_recovered` with the character offset it came from.
  It never overwrites `table_caption`; a reviewer must be able to see that it was
  reconstructed.
- Recovered captions carry inlined footnote text, so the `624`-week hazard from
  rejected fix 2 (`…n=136` + `24-week trial:` → `n=13624-week`) gets worse. The
  weeks regex must require a boundary before the digits, and any duration outside
  a plausible range (say 1–260) fails the candidate to review rather than being
  used.
- Validation runs per label, and the report lists every disagreement. It is a
  gate-able artifact, not a one-off notebook check.

### 3c. The trial inventory — the part that actually protects the store

**This is the component I would not drop, even though it is not what was asked
for.** Neither 3a nor 3b would have stopped the saxagliptin record. Extraction was
never the failure; *not noticing that something was unextracted* was.

For each drug and label, independently of any value extraction, produce:

```
monotherapy_trials_stated : from prose ("participated in two 24-week ...
                            placebo-controlled trials ... monotherapy")
monotherapy_results_found : the count the table pass produced
agreement                 : stated == found
```

When they disagree, the drug goes to `needs_review` **with the discrepancy named**
— "label states 2 monotherapy trials, 1 result extracted" — regardless of how
clean the one extracted result looks. Saxagliptin would have been held on the
first run, for the right reason, and I would not have offered it for approval.

The inventory should also carry, for every candidate it emits, the `contract_ok`
verdict *and reason*. §0 is the case in point: a reading can be real, correctly
extracted, and still not rankable, and the person deciding needs to see which.

Counting "trials stated" from prose is itself approximate — number words, ranges,
and trials described without a count. **It is allowed to be approximate because it
only ever adds a review flag; it must never remove one.** An uncertain inventory
that over-flags is correct behaviour.

---

## 4. What the reader must not do

It surfaces readings. It does not choose between them.

Where a label yields more than one contract-matching monotherapy result, every one
is emitted with its source, and the drug goes to review. No "prefer the
tabulated", no "prefer the larger N", no "prefer the brand". Rejected fix 2 is the
precedent: a preference rule that looked harmless silently moved two accepted
records onto different sources.

---

## 5. Acceptance

Before any of this is proposed for apply:

1. **Full-document before/after comparison** of `a1c-proposal.json`. Only
   dapagliflozin and saxagliptin may change bucket. Any other drug moving is a
   regression to explain, not a bonus. (3a will legitimately change candidate
   *counts* — land it separately so that diff is readable on its own.)
2. **Caption recovery at 100% precision** on the ~~760~~ **394**-table validation
   set, with the report committed. **MET 2026-12-25** — 366/366 by table number
   and 366/366 by exact caption text, report at
   `rag-queries/curation/caption-recovery-report.json`, regenerated and enforced
   by `rag-queries/validate_caption_recovery.py` in both gate suite lists; see the
   BUILT note in §3b for the denominator correction.
3. **The broad prose sweep** from §1c's caveat, separating genuine prose from
   flattened-table text, so the inventory's scope is known rather than assumed.
4. **An audit of the six older stored A1c records** — alogliptin, empagliflozin,
   exenatide, linagliptin, pioglitazone, sitagliptin. They were entered before
   anyone asked "does this label report more than one monotherapy trial?", and
   none has had the check dapagliflozin and ertugliflozin got. Run the inventory
   against them. **This should happen before the implementation, not after**: if
   it finds another saxagliptin, the design changes.
5. **The gate step.** The suites do not import the classifier, so the existing
   reproduction step in `kaggle_gate_verify.py` is what covers it — and it compares
   against the committed proposal, so it will fail the moment the proposal legitimately
   changes. Update the committed proposal and the step in the same commit.
6. **A negative control for each new check**, both directions: that it fires when
   it should *and* that it does not fire when it should not. The `api_files_dirty`
   bug in `6a3eaea` passed the first test and failed the second, and only the first
   had been run. **MET 2026-12-25 for 3b** — `rag-queries/test_caption_recovery.py`,
   43 controls, in the gate's suite list. Both directions for: the weeks boundary,
   the 1–260 range, contested-heading abstention, the header-pair terminator, and
   `decide()`'s population filter (it refuses a renal table, it still proposes a
   monotherapy one, and a renal table alongside does not block the real result).
   The placement rules are checked by **ablation** — the rule is switched off and
   the control must then produce the specific wrong answer, which reproduces the
   canagliflozin and linagliptin failures. The first version of this file had
   three controls that passed without reaching the branch they named: "two
   indistinguishable tables both abstain" returned `{}` because neither table
   could be anchored at all, so the contested branch never ran.

## 6. Open, for you

- ~~**§0 — which of the three ways forward for saxagliptin.**~~ **Closed by D12:**
  entered at 0.6 in `8fce427`. Everything else here proceeds regardless, as stated.
- **Does `dose_regimen: "highest approved dose arm"` mean the highest dose, or the
  highest dose *of the trial the record cites*?** Saxagliptin's second trial has a
  5 mg arm too; the question is live as soon as two trials are in scope.
- **Provenance when the classifier and the store disagree on the label.** The
  classifier proposes dapagliflozin from the generic `91373924`; the stored record
  cites AstraZeneca `72ad22ae`. Both carry the same value today. There is no rule
  saying which should win, and `pick_label()` prefers newest-non-repackager, which
  is the generic.
