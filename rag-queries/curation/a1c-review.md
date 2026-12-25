# P2-5 Diabetes A1c — review sheet

Source: DailyMed section 14 (`raw/a1c_raw.json`, re-fetched 2026-12-24 with no text cap,
on Kaggle). The 2026-12-23 harvest cut every section at 12,000 characters; that cost it
1,408 A1c sentences and 304 table captions and changed no reading, and metformin's cited
SPL moved with the re-fetch because DailyMed's label window had turned over.
Contract D2: placebo-adjusted change from baseline, monotherapy, absolute percentage points.
**D6 (you, 2026-12-23): the 24–26 week horizon stays strict.** A drug whose only monotherapy
trial runs longer is excluded and says so, rather than being rescaled or compared across horizons.

**No data file has been changed.** `api/drugs.json` and `api/evidence.json` are untouched.

Settled: **6** · excluded by the contract: **2** · still open: **2** · no value in the label: **18**

## 1. Settled — the label states the contract value

| drug | stored | from the label | weeks | arm used | quote |
|---|---|---|---|---|---|
| alogliptin | 0.6 | **0.6** | 26 | NESINA 25 mg | `-0.6p<0.01 compared to placebo (-0.8, ` |
| empagliflozin | 0.8 | **0.9** ⟵ changes | 24 | JARDIANCE25 mgN=224 | `-0.9b (-1.0, -0.7)` |
| exenatide | 0.9 | **0.7** ⟵ changes | 24 | Exenatide 10 mcg* BID | `-0.7 [-1.0, -0.3]` |
| linagliptin | 0.6 | **0.7** ⟵ changes | 24 | Linagliptin 5 mg | `-0.7 (-0.9, -0.5)` |
| pioglitazone | 0.9 | **1.6** ⟵ changes | 26 | ACTOS 45 mg Once Daily | `-1.6 (-2.2, -1.0)` |
| sitagliptin | 0.6 | **0.8** ⟵ changes | 24 | JANUVIA 100 mg | `-0.8 (-1.0, -0.6)` |

Three of these change a stored value, and none of the three is a rounding difference:

- **sitagliptin 0.6 → 0.8.** The stored figure is the **18-week** study; the same table's
  24-week column reads 0.8. Resolved from the spanning header over four columns.
- **linagliptin 0.6 → 0.7.** Same shape: two monotherapy studies side by side, 18 and 24 weeks.
  0.6 is the 18-week one.
- **empagliflozin 0.8 → 0.9.** The label reports 0.7 at 10 mg and 0.9 at 25 mg; 0.8 is neither.
- **exenatide 0.9 → 0.7** and **pioglitazone 0.9 → 1.6** follow from the dose rule below.

## 2. Excluded by the contract — the horizon you kept

| drug | stored | label value | trial length | |
|---|---|---|---|---|
| semaglutide | 1.5 | 1.2, 1.4 | **30 weeks** | outside 24–26 |
| tirzepatide | 2.1 | 1.6, 1.7, 42.0, 43.0 | **40 weeks** | outside 24–26 |

These are the two strongest drugs in the class, and under D6 neither can be ranked on A1c.
The gate will report them as `contract_mismatch:horizon_weeks` and the UI will list them under
"Eligible, not ranked" with that reason — visible, not silently dropped.

## 3. Proposed 2026-12-25 — both drugs, from the label's own caption

| drug | stored | proposed | from |
|---|---|---|---|
| dapagliflozin | 0.7 | **0.7 @ 24 wk** | `Table 7: Results at Week 24 (LOCF*) in a Placebo-Controlled Trial of Dapagliflozin Monotherapy` |
| saxagliptin | 0.6 | **0.6 @ 24 wk** | `Table 4: Glycemic Parameters at Week 24 in a Placebo-Controlled Trial of Saxagliptin Monotherapy` |

**Neither is settled: both await approval, and neither is in `evidence.json`.** What changed is
where the week comes from.

This said: "the table states no week anywhere ... If you can confirm both monotherapy trials ran
24 weeks, dapagliflozin becomes 0.7 and saxagliptin 0.6, and section 1 grows to eight." It did,
and **no external confirmation was needed** — the week was in the label the whole time. Both
tables carry no caption in their own table element, because these labels write the caption as a
heading in the section's running text. §3b's caption recovery, built 2026-12-25, reads it back:
366 of 366 recovered captions on the captioned validation set are byte-identical to the stored
caption, so the week these two tables "never name" is quoted from the label, with the character
offset it was read at. With both added, section 1's six values become **eight** —
its table above still lists the original six, which were not re-derived here.

The judgement this section worried about was therefore never required. What WAS required is
`decide()` consulting `excluded_population()`: dapagliflozin's renal `Table 13` is named only in
its caption, so recovery hands it a caption too, and without the filter it qualifies as a second
monotherapy study and holds the drug in `needs_review` — blocked by the renal trial rather than
by any missing week.

**Not yet in `evidence.json`.** Both values are in the proposal awaiting approval; dapagliflozin's
matches its stored value and saxagliptin's matches the figure entered under D12 from a different
label, so neither changes a published number — they source one.

**And both still carry the inventory verdict `disagree`**, which approval does not clear: each
label's prose states **two** monotherapy trials and only **one** table is found. Sourcing the week
does not find the missing trial. The value is quoted from the label; the drug's trial inventory is
still short a study, and that flag stands.

## 4. D5 — dose: settled

**D5 (you, 2026-12-23): the highest approved dose arm.** That is what the six values above use,
and what dapagliflozin's and saxagliptin's proposed values use too,
and it is why pioglitazone reads 1.6 (45 mg) rather than 1.0, empagliflozin 0.9 (25 mg) rather
than 0.7, and exenatide 0.7 (10 mcg) rather than 0.5. Each record stores the dose it used, so the
basis is auditable per drug.

### Ready to apply, waiting on two approvals

`apply_a1c.py` is written and dry-runs clean; it refuses to write without an explicit status.

**D8 — are these comparable?** This is the field that decides whether the work ranks anything.
The PPI values carry `label_sourced_noncomparable`, which is exactly why all five PPIs sit
unranked today. If A1c records get the same status, A1c ranks nothing either and P2-4 stays
blocked. The case for marking them comparable is that D2 was written precisely to pin comparator,
horizon, population, unit and now dose — if a contract-matched set still cannot be ranked, then
the contract mechanism can never rank anything and the three-state design always lands on
`no_rankable`. The case against is that these remain six separate trials with different baseline
A1c (7.9–8.1) and different placebo responses; placebo-adjustment narrows that gap without
closing it. My recommendation is to mark them comparable under a new status
(`label_sourced_contract_matched`) and keep each trial's baseline in the record so the caveat
stays auditable.

**D9 — the anchors.** Scoring needs a best/worst pair, and these are invented constants, so they
need your approval like any other. Draft: `best 2.0, worst 0.3` percentage points. The catch is
that D6 excluded the drugs that approach 2.0, so every ranked drug scores in the lower half:

| drug | A1c | score with best=2.0 | score with best=1.6 |
|---|---|---|---|
| pioglitazone | 1.6 | 7.6 | 10.0 |
| empagliflozin | 0.9 | 3.5 | 4.6 |
| sitagliptin | 0.8 | 2.9 | 3.8 |
| linagliptin | 0.7 | 2.4 | 3.1 |
| exenatide / alogliptin | 0.7 / 0.6 | 2.4 / 1.8 | 3.1 / 2.3 |

Anchoring at 2.0 says "these drugs are genuinely weaker than the best the class can do", which is
true but rates every rankable drug poorly. Anchoring at the best *rankable* value flatters the set
and hides what D6 excluded. I lean to 2.0 for honesty.

**Code already in place:** `eligibility.transform` gained `points_higher_better` (absolute
difference, bigger is better), with tests. It is inert until the objective exists —
the 704-query grid hash is unchanged.

## 5. No value in the label

| drug | why |
|---|---|
| acarbose | no A1c-vs-placebo row in section 14 (656769ee-e292-4950-83df-a38e6b1a9d6e) |
| canagliflozin | no monotherapy placebo-adjusted A1c table in section 14 (b9057d3b-b104-4f09-8a61-c61ef9d4a3f3); only add-on trials |
| dulaglutide | no monotherapy placebo-adjusted A1c table in section 14 (463050bd-2b1c-40f5-b3c3-0a04bb433309); only add-on trials |
| ertugliflozin | no A1c-vs-placebo row in section 14 (e6f3e718-bb99-48f1-ab94-b9f0af05fed6) |
| gliclazide | EMA SmPC only (Diamicron); not FDA-approved |
| glimepiride | no A1c-vs-placebo row in section 14 (9b74fbac-9e04-4927-9981-1e3dace89c6d) |
| glipizide | no usable DailyMed label found |
| glyburide | no usable DailyMed label found |
| insulin-aspart | no A1c-vs-placebo row in section 14 (1861fcee-7673-4afe-a206-08fa05c0add2) |
| insulin-degludec | no A1c-vs-placebo row in section 14 (456c5e87-3dfd-46fa-8ac0-c6128d4c97c6) |
| insulin-glargine | no A1c-vs-placebo row in section 14 (d5e07a0c-7e14-4756-9152-9fea485d654a) |
| insulin-lispro | no A1c-vs-placebo row in section 14 (c8ecbd7a-0e22-4fc7-a503-faa58c1b6f3f) |
| liraglutide | no A1c-vs-placebo row in section 14 (625ac780-70a9-41e4-a892-bcba0f803f1c) |
| metformin | no A1c-vs-placebo row in section 14 (0f251f2c-97f3-4048-84f2-81fea03685aa) |
| pramlintide | no A1c-vs-placebo row in section 14 (4aea30ff-eb0d-45c1-b114-3127966328ff) |
| repaglinide | no A1c-vs-placebo row in section 14 (6ae28683-28cc-408e-90f9-6a3dddfc668d) |
| rosiglitazone | no A1c-vs-placebo row in section 14 (ef14122b-7fff-45fa-b13b-0ea9e48bd57d) |
| vildagliptin | EMA SmPC only (Galvus) |

The insulins, metformin, the sulfonylureas, repaglinide, acarbose and rosiglitazone either
predate the modern section 14 table or report active-controlled rather than placebo-controlled
monotherapy. Canagliflozin and dulaglutide have A1c tables, but every one is an add-on trial.
No amount of parsing produces a monotherapy placebo-adjusted figure from these.

## 6. Where that leaves the objective

Under D6, A1c would rank **6 of 28** diabetes drugs today, or eight if section 3 resolves.
The other twenty would be listed as eligible-but-unranked or excluded, each with its reason.
That is a smaller objective than hoped, but an honest one — and it is enough to unblock the
efficacy tiers (P2-4), which needed a second objective to exist at all.

---

## 7. Applied (2026-12-23) — and one thing that needs your eye

**D8 (you): marked comparable.** Six records written to `api/evidence.json` under
`glycemic_control_a1c` with status `label_sourced_contract_matched`, the objective added to
`api/conditions.json`, and the six drugs mapped in `api/condition_map.json`. Backups in
`rag-queries/l3_output/_backups/`.

**It ranks.** This is the first objective in the project that returns `status: ok` rather than
refusing — which is what P2-4 (efficacy tiers) was waiting for.

| rank | drug | A1c | trial baseline A1c | efficacy | overall |
|---|---|---|---|---|---|
| 1 | Pioglitazone | 1.6 | **10.3** | 7.6 | 7.3 |
| 2 | Empagliflozin | 0.9 | 7.9 | 3.5 | 6.0 |
| 3 | Sitagliptin | 0.8 | 8.0 | 2.9 | 5.9 |
| 4 | Exenatide | 0.7 | 7.8 | 2.4 | 5.7 |
| 5 | Linagliptin | 0.7 | 8.0 | 2.4 | 5.7 |
| 6 | Alogliptin | 0.6 | 7.9 | 1.8 | 5.5 |

### The baseline problem (D10, open)

Storing the baseline — which D8's caveat called for — immediately showed why it mattered.
**Pioglitazone's monotherapy trials enrolled patients at 10.3% baseline A1c; every other drug's
trial sat at 7.8–8.0.** All three ACTOS monotherapy tables agree (10.3, 10.8, 10.3), so this is
the trial population, not a parsing artefact. A higher baseline mechanically yields a larger
fall, so pioglitazone leads this ranking substantially because it was tested in sicker patients.

That is the same class of defect D2 and D6 exist to prevent. The consistent fix is to add a
baseline band to the contract — say 7.5–8.5 — so pioglitazone is reported as
`contract_mismatch:baseline_a1c` and visible in the unranked list, exactly as the 30- and
40-week trials are. The ranking would then be led by empagliflozin at 0.9.

The cost is that it drops the top entry and leaves five drugs ranked. The alternative is to keep
it and carry the caveat, but a recommendation engine whose top answer is an artefact of trial
population is the thing this framework was built to avoid.

### D10 settled — the band is in (you, 2026-12-23)

`baseline_a1c: {min: 7.5, max: 8.5}` is now part of the objective's contract. Pioglitazone is
reported as `contract_mismatch:baseline_a1c` and appears in the unranked list with that reason.

| rank | drug | A1c | trial baseline | overall |
|---|---|---|---|---|
| 1 | Empagliflozin | 0.9 | 7.9 | 6.0 |
| 2 | Sitagliptin | 0.8 | 8.0 | 5.9 |
| 3 | Exenatide | 0.7 | 7.8 | 5.7 |
| 4 | Linagliptin | 0.7 | 8.0 | 5.7 |
| 5 | Alogliptin | 0.6 | 7.9 | 5.5 |

Unranked: pioglitazone (baseline 10.3). Every ranked trial now sits inside the band, so the
comparison is like-for-like.

**How it is implemented matters.** `baseline_a1c` is NOT in `CONTRACT_FIELDS`, which every record
must carry — putting it there would have marked every PPI record incomplete over a
diabetes-specific field. It is in a new `OPTIONAL_CONTRACT_FIELDS`, checked only by objectives
that define it, and once defined a record lacking it is `incomplete_evidence:baseline_a1c`
rather than being waved through. Both behaviours are covered by tests.

---

## 8. D9 settled — the floor is 0.0 (you, 2026-12-23)

`anchor: {best: 2.0, worst: 0.0}`; `api/conditions.json` 1.1.0 → 1.2.0.

| rank | drug | A1c | efficacy | overall |
|---|---|---|---|---|
| 1 | Empagliflozin | 0.9 | 4.5 | 6.3 |
| 2 | Sitagliptin | 0.8 | 4.0 | 6.2 |
| 3 | Exenatide | 0.7 | 3.5 | 6.0 |
| 4 | Linagliptin | 0.7 | 3.5 | 6.0 |
| 5 | Alogliptin | 0.6 | 3.0 | 5.9 |

**The anchors do not change the order.** Five candidate pairs were run through the
real endpoint and the ranking was identical under every one: the transform is
linear, so anchors move only the absolute level. What they decide is what the
number *means* to a reader, and where P2-4's tier thresholds will fall.

**Why 0.0 and not 0.3.** 0.0 is the only floor that is not invented: it means "no
placebo-adjusted effect", so the score is proportional to effect size and
readable without knowing the anchors. A drug is never scored 0 for merely being
last in the current set. The 0.3 originally proposed is the conventional
non-inferiority margin for judging two *active* drugs equivalent; as a zero point
it would assert that a 0.3-point placebo-adjusted fall is worth nothing, which is
not what the margin says. Note on provenance: sponsor statistical analysis plans
consistently use 0.3%-point and cite FDA guidance, but the guidance itself has
not been read, so nothing here records 0.3 as an FDA threshold.

**Rejected on principle, not taste.** A floor of 0.6 (the current minimum) is
range-normalisation against the set being ranked — alogliptin would score 0.0 for
being last, and the floor would move the moment a lower value is sourced. A
ceiling of 1.7 is tirzepatide at 40 weeks, a value the contract itself rejects.

### The cluster is the finding, not a defect

Earlier notes here called the 5.5–6.0 clustering a symptom to fix. That was
wrong, and it is corrected: the five sourced values span **0.6–0.9, a range of
0.3 points** — the same margin used to declare two drugs equivalent. These five
drugs are **not clinically distinguishable on A1c**. The rank order is stable but
the gaps are inside the noise, and any anchor choice that widens the apparent
spread manufactures a distinction the evidence does not support. Worth stating
plainly wherever this ranking is shown to a prescriber.

### Open: the two objectives are anchored on different principles

`erosive_esophagitis_healing` is anchored 95/50 — a plausible-range scale, not a
zero-based one. A1c is now zero-based. Both render on the same 0–10 display, so
the two numbers do not mean the same thing. Needs a decision of its own.

**Correction (2026-12-23, same day).** This section first said the PPI anchor was
left alone because changing it "would move published figures". That was wrong.
All five PPI records are `label_sourced_noncomparable`, so they never reach
`transform()` and that objective returns `no_rankable` — **the 95/50 anchor
currently scores nothing.** Verified by setting it to an absurd 60/59: the scoped
PPI response was byte-identical and the legacy grid hash unchanged. Nothing is
published from it, so there is no figure to move.
