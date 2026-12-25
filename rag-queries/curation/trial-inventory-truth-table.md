# Trial inventory — the hand-read truth table

**2026-12-24. Hand-read, before any extractor exists.** HEAD `bf195e9`.

The inventory (design §3c) compares the placebo-controlled **monotherapy** trials a
label *states* against the ones the classifier *finds*. An extractor that is
written first and checked afterwards grades its own homework, so the counts below
were read by hand from the harvest's own prose, with the quote that establishes
each. The extractor must reproduce this table; where it cannot, it reports
`unknown`, never a guess.

Every quote below is verbatim from `rag-queries/curation/raw/a1c_raw.json`.

---

## 0. What the two columns mean

**Stated** — placebo-controlled monotherapy trials the label's own section-14 prose
says exist. Not the drug's whole programme: saxagliptin's *"4148 patients … in six,
double-blind, controlled clinical trials"* and alogliptin's *"11 double-blind,
placebo- or active-controlled"* are programme counts and are **not** this number.

**Found** — distinct monotherapy studies the classifier can see a table for, **at
any duration**, counted per study and not per candidate row. Deliberately *before*
the horizon filter and before `contract_ok`: sitagliptin's 18-week study is real
and accounted for even though D6 excludes it. Counting only horizon-passing studies
would flag every label that reports one trial inside the window and one outside,
which is the contract working, not a defect.

A disagreement is a **review flag, never an edit**.

---

## 1. The table

| drug | setid | stated | found | verdict | the quote that fixes "stated" |
|---|---|---|---|---|---|
| empagliflozin | `faf3dd6a` | 1 | 1 | **agree** | "participated in **a** double-blind, placebo-controlled trial to evaluate the efficacy of JARDIANCE monotherapy" |
| ertugliflozin | `e6f3e718` | 1 | 1 | **agree** | "participated in **a** randomized, double-blind, multi-center, 26-week, placebo-controlled study (NCT01958671)" |
| exenatide | `e6cb5c8f` | 1 | 1 | **agree** | "In **a** randomized, double-blind, placebo-controlled trial of 24 weeks duration" |
| sitagliptin | `f85a48d0` | 2 | 2 | **agree** | "participated in **two** double-blind, placebo-controlled studies, one of 18-week and another of 24-week duration" |
| linagliptin | `cbdbd4b2` | 2 | 2 | **agree** | "participated in **2** double-blind, placebo-controlled studies, one of 18 weeks' and another of 24 weeks' duration" |
| pioglitazone | `d2ddc491` | 3 | 3 | **agree** *(only since `bf195e9`)* | "**Three** randomized, double-blind, placebo-controlled trials with durations from 16 to 26 weeks were conducted to evaluate the use of ACTOS as monotherapy" |
| **saxagliptin** | `e286ffd4` | **2** | **1** | **DISAGREE** | "participated in **two** 24-week, double-blind, placebo-controlled trials evaluating the efficacy and safety of saxagliptin monotherapy" |
| **dapagliflozin** | `91373924` | **2** | **1** | **DISAGREE** | "participated in **2** placebo-controlled trials to evaluate the safety and efficacy of monotherapy with dapagliflozin" |
| **canagliflozin** | `b9057d3b` | **1** | **0** | **DISAGREE** | "participated in **a** 26-week double-blind, placebo-controlled trial to evaluate the efficacy and safety of INVOKANA" |
| **repaglinide** | `6ae28683` | **1** | **0** | **DISAGREE** | "**A** double-blind, placebo-controlled trial was carried out in 362 patients treated for 24 weeks" |
| **rosiglitazone** | `ef14122b` | **2** | **0** | **DISAGREE** | "**two** 26-week placebo-controlled studies" |
| **glimepiride** | `9b74fbac` | **1** | **0** | **DISAGREE** | "participated in a 14-week, multicenter, randomized, double-blind, placebo-controlled trial evaluating the safety and efficacy of glimepiride monotherapy" |
| alogliptin | `a3768c7e` | **unknown** | 1 | **unknown** | no prose count: the "Monotherapy" passage in this SPL is flattened table content. Only the caption says it, singular — "Glycemic Parameters at Week 26 in a Placebo-Controlled Monotherapy Trial of NESINA" |
| metformin | `0f251f2c` | **unknown** | 0 | **unknown** | no "Monotherapy" heading in this SPL at all |

**Six** disagreements, two unknowns. **`unknown` is not agreement** and must never
be collapsed into 1 — alogliptin is the case that would hide a miscount silently.

> **Four of these counts were wrong in this document's first draft**, caught by
> checking each against the classifier rather than by re-reading my own prose.
> Glimepiride was `agree` and is `DISAGREE`: its label's Tables 3 and 4 are
> flattened into the section text and the walked sections hold **no tables at all**,
> so nothing is found. Sitagliptin and linagliptin looked like disagreements to a
> table-identity count and are agreements, because both of their studies sit in one
> table as separate columns (§4). Dapagliflozin counted 2 mechanically and is 1,
> because `arm_type` labels its renal-impairment table "monotherapy" — the
> disagreement stands, for a different reason than the count suggested.

---

## 2. The six disagreements are three different faults

Worth separating, because today the proposal reports the last three identically as
"gaps", which reads as a statement about the *label* when it is a statement about
*our parse*.

**(a) The label reports two trials and gives results for one.**
`saxagliptin`, `dapagliflozin`. Both are in the typed store. Neither record's
`value` is wrong; the store is simply silent about the other trial.

**(b) The label reports a monotherapy trial whose table we lost.**
`canagliflozin`: the harvest holds Tables 16 and 20 only, while the section text
carries the heading *"Table 10: Results from 26-Week Placebo-Controlled Clinical
Trial with INVOKANA as Monotherapy"*. The table is in the document and absent from
the parse. Its gap reason — *"no monotherapy placebo-adjusted A1c table in section
14; only add-on trials"* — **is false.**
`rosiglitazone`: the whole label parsed to **zero** tables. Same class, worse.
`glimepiride`: both walked sections hold zero tables while Tables 3 and 4 sit in
the section text. Its gap is a parse, not an absence — and its trial is 14 weeks,
so the contract would exclude it anyway once visible. The point is that the
proposal cannot currently tell those two outcomes apart.

**(c) The label reports a monotherapy trial with no table anywhere.**
`repaglinide`: section "14.1 Monotherapy Trials" exists with 0 tables, and no
`Table N:` heading for it appears in the text either. The result is prose-only and
possibly not placebo-adjusted: *"HbA1c for the repaglinide-treated groups (1 and
4 mg groups combined) at the end of the study was decreased compared to the
placebo-treated group … by 2.1% and 1.7%, respectively"* — a within-group fall by
prior-treatment stratum, not a placebo-adjusted difference. A genuine evidence gap,
correctly bucketed, for the wrong stated reason.

---

## 3. The finding that needs a decision

**Dapagliflozin is ranked, states two monotherapy trials, reports one, and its
record does not say so.** The stored `caveat` reads in full:

> "The label footnotes this cell: 'Sensitivity analyses yielded smaller estimates
> of treatment difference with placebo.' No smaller estimate is given. Source is
> the NDA holder's own SPL (AstraZeneca); an earlier draft of this record cited a
> REMEDYREPACK repackaging of the same label."

Nothing about a second trial. I checked this before the approval and wrote it in
the pre-approval review — *"Two monotherapy trials exist (840 patients across 2) but
only NCT00528372 is reported"* — and then did not carry it into the record. So the
fact reached the review and not the data, and the approval was given without it.

This is **not** the saxagliptin case. There, the label reported results for both
trials and the store carried the higher one. Here the label reports results for one
only, so there is no competing value to disclose or prefer. The record's value
stands. What is missing is the disclosure, in a drug that is ranked third on
efficacy.

The fix is one sentence added to `caveat`, changing no value — but it is still an
edit to `api/evidence.json`, so it is **proposed, not applied**:

> The label states 840 patients participated in 2 placebo-controlled monotherapy
> trials; it reports results for one of them (NCT00528372), which this record
> cites. No placebo-adjusted A1c is given for the other.

---

## 4. A second finding, in two ranked records: D5 applied to the wrong axis

Sitagliptin and linagliptin each report **two monotherapy studies inside one
table**, as separate columns — 18 weeks and 24 weeks. The classifier reads that
table as one study with several arms, and D5 ("highest approved dose arm") then
takes `max` across columns that are *different studies*, not different doses.

| drug | columns read | stored | which column is in horizon |
|---|---|---|---|
| sitagliptin | −0.6 and **−0.8** | **0.8** at 24 wk | the 24-week one, −0.8 |
| linagliptin | −0.6 and **−0.7** | **0.7** at 24 wk | the 24-week one, −0.7 |

**Both stored values are correct, and correct by coincidence.** In each case the
in-horizon study happens to have the larger effect, so `max` lands on it. Had the
18-week study shown the bigger fall, D5 would have taken an out-of-horizon study's
value and stored it under a 24-week horizon, with a quote that reads correctly in
isolation. Linagliptin's candidate even carries `weeks [18, 24]`, both durations,
and still resolves to a single record.

Nothing needs changing today. It belongs here because the inventory cannot be
written without deciding it: a tool that counts studies per table has to know that
columns are sometimes studies, and `arm_labels()` currently assumes they are arms.

## 5. Expected verdicts, fixed before the extractor is written

The extractor is correct when it reproduces §1 exactly: **agree** for
empagliflozin, ertugliflozin, exenatide, sitagliptin, linagliptin and
pioglitazone; **disagree** for saxagliptin, dapagliflozin, canagliflozin,
glimepiride, repaglinide and rosiglitazone; **unknown** for alogliptin and
metformin.

Three of those are the real tests. Sitagliptin and linagliptin report two studies
in one table, one outside the horizon: an extractor that counts "found" after the
horizon filter flags both, and is wrong; one that counts tables rather than studies
also flags both, and is wrong for a second reason (§4). Alogliptin has no prose
count at all: an extractor that defaults a missing count to 1 calls it agreement,
and is wrong. Dapagliflozin must disagree **at 1 found, not 2** — counting its
renal-impairment table as a monotherapy study reaches the right verdict by the
wrong route, and would mask the real one.

The remaining twelve drugs of the 26 state no monotherapy trial and have no
monotherapy table. Calling each of those `agree` overstates it — nothing was
reconciled — so the extractor reports a fourth value, **`no_claim`**: nothing
stated and nothing found. Without it, sixteen `unknown`s buried the five
disagreements that matter.

---

## 5a. What the extractor achieved against this table

Written after §1–§5 were fixed, and scored against them:

| | |
|---|---|
| counts reproduced (stated and found both) | **13 / 14** |
| verdicts reproduced | **12 / 14** |

Across all 26 drugs: 5 `agree`, 5 `disagree`, 5 `unknown`, 11 `no_claim`.
(24 entries, not 26 — two drugs have no usable US label and are gapped before the
inventory runs.) Ten flagged for review.

**Both misses fail safe, and both for one reason: a lost caption.**

- **exenatide** — counts right (1 and 1), verdict `unknown` instead of `agree`. Its
  table's caption is empty, so the extractor cannot show that the one table it
  found *is* the one trial the prose states, and it will not claim an agreement it
  cannot see.
- **dapagliflozin** — `unknown` at 2 found instead of `disagree` at 1. Its
  renal-impairment table is labelled monotherapy by `arm_type()`, and unlike
  saxagliptin's — which sits in a section titled "14.2 Renal Impairment" and is
  excluded on that — dapagliflozin's sits in "14.1 Glycemic Control in Adults"
  under a caption the parse lost. Excluding it needs §3b.

So **§3c cannot finish without §3b** for these two labels. That is a dependency the
design did not state, and the reason the ordering argument that put §3c first is
only half right: the inventory catches more on its own, but two of its verdicts
stay provisional until captions are recovered.

Neither miss produces a false agreement, which is the property that matters: the
flag is raised in both cases, only with less information attached.

> **RESOLVED 2026-12-25 — §3b built, and both misses closed exactly as predicted.**
>
> | | before | now |
> |---|---|---|
> | **exenatide** | `unknown`, 1 and 1 | **`agree`**, 1 and 1, `tables_identifiable` true |
> | **dapagliflozin** | `unknown` at 2 found | **`disagree`** at 1 found, `tables_identifiable` true |
>
> Recovery reads exenatide's caption back from the section's running text
> (`Table 7: Results of 24-Week Placebo-Controlled Trial of Exenatide used as
> Monotherapy`), so the extractor can now show that the one table it found is the
> one trial the prose states. Dapagliflozin's renal table likewise gets its caption
> (`Table 13: … and Renal Impairment (eGFR 45 to less than 60 …)`), and
> `excluded_population()` drops it, taking `found` from 2 to 1.
>
> The second half needed a change this page did not anticipate: **`decide()` was not
> consulting `excluded_population()` at all** — it was called at one site, inside
> `found()`, so it set the inventory verdict and nothing else. Handing the renal
> table a caption therefore fixed the *verdict* while making the same table qualify
> as a second monotherapy study in `decide()`, which held dapagliflozin in
> `needs_review`. With the filter in both places, `Table 7` stands alone and the
> drug proposes **0.7 @ 24 wk — its stored value**. Saxagliptin likewise moves to
> `proposed` at **0.6 @ 24 wk**.
>
> So the dependency ran deeper than "§3c needs §3b": §3b in turn needed the
> population filter in `decide()`, or it would have made this page's dapagliflozin
> verdict right and the drug's value wrong at the same time.

### What the extractor got right that the first attempts did not

Five corrections, each measured rather than reasoned:

1. **"14.1" supplied the count.** The `1` of the section number matched as a digit
   and consumed the span through "trials", so pioglitazone's "Three" was never
   reachable — `finditer` does not overlap. Section numbers are now stripped and a
   count may not reach its noun across another count.
2. **"type 2 diabetes" supplied the count.** Empagliflozin read 2 for a label
   stating one trial.
3. **Flattened tables supplied the count.** `"Table 5 Results at Week 24 … N=224"`
   read as five trials. Only a table *number* reliably marks that content —
   measured, genuine prose carries *more* figures than the flattened samples (8
   against 5), so numeric density discriminates the wrong way round.
4. **A mention cut the window.** `NEXT_HEAD` matched "insulin" inside "a concurrent
   reduction in insulin", ending rosiglitazone's passage 120 characters in, before
   its count sentence. Heading words must now look like headings.
5. **A programme count outranked the trial count.** Rosiglitazone's "6 double-blind
   studies, which included two 26-week placebo-controlled studies" gave 6 until the
   count was required to attach to the placebo-controlled phrase itself.

### Correction: 3b was the wrong remedy for two of the three

Written after the population filter was fixed, and it overturns what 5a says above.

**exenatide never needed caption recovery.** Run on the NDA holder's own label
(BYETTA, `53d03c03`) the extractor returns stated 1, found 1, identifiable **True** ->
**agree**, matching this table's hand-read answer. Said precisely: nobody hand-read
BYETTA — the exenatide row in section 1 was read from Amneal `e6cb5c8f` — so this is the
extractor's result on an unread label, not a second hand reading. What makes it
trustworthy is that the string section 1c records as living "in the section text only"
is a proper caption here: `Table 7: Results of 24-Week Placebo-Controlled Trial of BYETTA
used as Monotherapy`, against the same stated sentence. Same trial, same table; only the
location of the heading differs. Its `unknown` is an artifact of which SPL
`pick_label()` chooses, nothing more. `pick_label()` sorts on
`(repackager, -effective)` — non-repackager, newest — so a generic filed last month
outranks the brand label filed last year, and the generics are where the captions are
missing: measured across the four drugs holding both kinds, brand labels lose **0 of 20**
captions and generics **20 of 49 (40%)**. Saxagliptin's *cited* generic loses 9 of 10
where its two sibling generics lose none.

**dapagliflozin was never a caption problem at all.** On the NDA holder's label the
caption is present and complete and reads `Table 13: Results at Week 24 of
Placebo-Controlled Trial for FARXIGA in Adults with Type 2 Diabetes Mellitus and Renal
Impairment (eGFR 45 to less than 60 mL/min)` — and the title-only population test counted
it as monotherapy regardless, giving 2 found against 2 stated: a **false `agree`** that
cancels the drug's flag. 3b would have handed `arm_type()` a caption it already had.
Fixed by letting the filter read the table's own caption as well as its section title,
which is narrower than a section's text and safe where that is not. Dapagliflozin on the
brand label now returns stated 2, found 1 -> **`disagree`**, this table's answer.

The fix changes the count on **three** labels in the harvest — the AstraZeneca SPL and
the two repackaged FARXIGA copies, which carry the same Table 13 caption — so **one
non-repackager** label, not one label. (I wrote "exactly one" first, having counted with
repackagers skipped.) No verdict on a currently chosen label moves: the evidence for that
is the regenerated proposal coming back unchanged, not an assumption about captions.

It is a precondition rather than an improvement, and only a necessary one. The filter
lives in `found()`; `arm_type()` still types Table 13 as monotherapy, and `classify()`
still returns both tables. So this has to land *before* any change to which label is read
— otherwise preferring the brand label publishes that false agreement — but it has not
been shown sufficient. Which bucket dapagliflozin lands in on the brand label is a
separate question, still unasked.

**So of the three cases 5a attributes to 3b, it is the right tool for none** — exenatide
needs a label, dapagliflozin needed this filter, and semaglutide's caption is not in this
harvest. Whether 3b is worth building at all is now an open question, not a planned step.

### The two over-counts, chased

Both were flagged `unknown` with more monotherapy studies than either label has.
They turned out to be different things.

**Tirzepatide's found=3 was a defect in this extractor.** Its Table 4 has three arms
whose labels all parsed as empty strings — the header rows are footnote text — and
the repeated-arm-label rule counted three blanks as three repeats. The rule was
written for `JANUVIA 100 mg` appearing twice, which does mean two studies as
columns; a *blank* repeated label means the header parse failed and says nothing at
all. Blank and whitespace-only labels are now dropped before counting, which takes
tirzepatide to 1. Checked against every drug: that is the only count that moves, and
no verdict moves, since tirzepatide was already `unknown` on a missing prose count.
An all-blank table is still asserted as one study, which the rule cannot actually
see; no verdict depends on it today.

**Semaglutide's found=2 is real, and NOT recoverable by 3b.** I first reported its
second table as an active-comparator trial. That was wrong, and the candidate I had
already printed contradicted it: the table has a **Placebo column**, 30 weeks,
baselines 8.4/8.4/8.3 and differences of −1.1 and −1.6. It is placebo-controlled.
What it is not is monotherapy — the label's own overview states OZEMPIC was studied
"as monotherapy and in combination with metformin, metformin and sulfonylureas,
metformin and/or thiazolidinedione, and basal insulin", and its ITT arms of
133/132/131 sum to 396. I first wrote 397 there, and worse, took it from a
reviewer's recollection instead of adding the three numbers in front of me; neither
figure identifies a trial on its own, and `basal insulin` appears in this harvest only
in the overview sentence, so that trial's prose is not here either. What is established
is that the table is placebo-controlled and is NOT the monotherapy trial. Its identity
is unconfirmed. That reading is inference from the arm sizes, not a quoted caption,
because **there is no caption to quote**: the table's own caption is empty, its
numbers appear nowhere in the section text, and the text's `Table N` heads run
3, 4, 5, 6, 7, then 9. So unlike dapagliflozin and exenatide, whose headings *are*
in the text, caption recovery has nothing to work with **in this harvest**. Semaglutide stays
`unknown`, correctly, and 3b will not change that from what is here.

The method error worth keeping: I "confirmed" the active-comparator reading by
anchoring on a table row label that is identical in every table, so `find()` returned
the same offset twice and printed the same passage twice, which I read as agreement.
Then I dumped a table that was not the one in question. Anchor on the values that
distinguish a table, never on a label it shares with its neighbours.

### Negative control, four directions

- *fires* — states 2 with one table → `disagree`; states 2 with none → `disagree`.
- *does not fire* — states 1 with one table → `agree`; states 2 with two tables →
  `agree`; states nothing with nothing → `no_claim`.
- *programme counts* — "6 studies … two 26-week placebo-controlled" → 2, not 6.
- *unparsed counts* — no count with a table present → `unknown`, never `agree`.

---

## 6. Rules the extractor inherits

1. **Over-flagging is correct behaviour.** A disagreement adds a review flag and
   never removes one. An uncertain count resolves to `unknown`, which is itself a
   flag, not to a number.
2. **Scope "stated" to the monotherapy passage** — the run-in heading
   "Monotherapy", or a section titled for it. Programme-level counts are excluded
   by construction, not by hoping the regex misses them.
3. **Never bind a bare number to a trial noun across a sentence.** The survey that
   produced this table used `\b\d{1,2}\b`, which cannot match "986" and instead
   matched "type 2" and "26-week"; its sentences were useful because they were read
   by a person, not because the pattern worked. Reject digits followed by `-week`,
   `mg`, `%` or `patients`.
4. **Count "found" per study, not per candidate row.** Pioglitazone's twelve
   candidates are six tables at two measures each.
5. **Report both verdicts per trial** — whether it passes `decide()` and whether it
   passes `contract_ok` — because they are different questions and this document's
   own earlier drafts conflated them. Pioglitazone's two in-horizon trials pass
   `decide()` and *both* fail `contract_ok` on baseline.
6. **Land in two steps.** First a `trial_inventory` map in the proposal with the
   buckets unchanged, so the gate's existing reproduction step covers it and the
   false-flag rate can be read. Only then, with that rate seen, may a disagreement
   move a drug's bucket.
