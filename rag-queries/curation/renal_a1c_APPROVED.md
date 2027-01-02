# A1c scores in kidney disease: APPROVED, option 1 applied to all four (2027-01-02)

Base: `3bc111d`. Figures and quotes: `renal_a1c_APPROVED.json`. Checked against the stored drugs' current labels and the
PubMed abstracts. Full papers were not read.

## The problem
In severe kidney disease DQF ranks four drugs for A1c, all on trials at full dose. Three of them must be given at a lower
dose: sitagliptin 25 mg (a quarter), saxagliptin 2.5 mg (half), alogliptin 6.25 mg (a quarter).

The lower dose is not simply a weaker one. Failing kidneys clear these drugs more slowly, and the cut is meant to bring
blood levels back to normal. So the stored score is unproven for these patients, not proven wrong.

## What trials in kidney patients found
A1c fall against placebo, in percentage points.

| Drug | DQF uses | Kidney trial | Length | Patients | Source |
|---|---|---|---|---|---|
| linagliptin 5 mg | 0.7 | 0.6 (0.3 to 0.9); 0.7 at 52 weeks | 12 weeks | 133, all eGFR below 30 | label, PMID 23033241 |
| sitagliptin 50 or 25 mg | 0.8 | 0.4 (0.1 to 0.7) | 12 weeks | 91, clearance below 50, some on dialysis | PMID 18518892 |
| saxagliptin 2.5 mg | 0.6 | 0.4 (0.1 to 0.7) | 12 weeks | 170, clearance below 50, some on dialysis | label, PMID 21332627 |
| alogliptin 6.25 mg | 0.6 | none against placebo found | - | its label counts only 4 such patients in its diabetes trials | label 8.6 |

Sitagliptin's label reads its trial more kindly: the falls were "generally similar to those observed in other
monotherapy studies". It gives no figure.

## Part 1, severe
**Option 1, recommended: stop ranking sitagliptin, saxagliptin and alogliptin.** Linagliptin stays at 0.7: its dose does
not change and its severe trial agrees. No stored figure and no A1c rule changes. The three stay listed, with the reason
"label requires a lower dose than the trial used".

**Option 2: score on the kidney trials** (0.6, 0.4, 0.4; alogliptin not ranked). This would loosen three A1c rules:
- trials of 24-26 weeks only (these are 12);
- the drug taken alone (here most patients kept their other diabetes drugs, often insulin);
- only comparable trials. Two of the three mix moderate, severe and dialysis patients, and the ranges overlap widely.

| Severe, default patient | Now | Option 1 | Option 2 |
|---|---|---|---|
| 1 | linagliptin 6.0 | linagliptin 6.0 | linagliptin 5.9 |
| 2 | sitagliptin 5.6 | - | saxagliptin 5.2 |
| 3 | saxagliptin 5.5 | - | sitagliptin 5.0 |
| 4 | alogliptin 5.3 | - | - |

Measured in memory on 96 severe queries: linagliptin is first in all 96 today and under both options.
Cost of option 1: only one drug is ranked, so it is a single supported choice, not a comparison.

## Part 2, moderate: found along the way, decided separately
Empagliflozin keeps its full dose at moderate but works less well. DQF uses 0.9. Its kidney trial found 0.4 (label, 0.3 to
0.6; PMID 24795251, 0.42) at 24 weeks in 374 patients with eGFR 30 to below 60. Here the stored figure is contradicted,
not just unproven.

- **Option 1, recommended:** do not rank it at moderate.
- **Option 2:** score it at 0.4. The length fits the rule, but patients kept their other diabetes drugs.

Empagliflozin is first in 16 of 96 moderate queries today. Under either option it is first in none.

**Left as they are at moderate, by choice:**
- alogliptin, whose dose is halved across the whole band: 12.5 mg did almost as well as 25 mg in patients with working
  kidneys (falls of 0.56 and 0.59, placebo 0.02, PMID 18809631).
- saxagliptin, halved below 45: 2.5 mg matched 5 mg there (both 0.6, label Table 4).
- sitagliptin, halved below 45: DQF cannot tell which side of 45 the patient is on. No equal trial at 50 mg was found, so
  this is the weakest of the three.

## How it was applied
Option 1 in both parts. Each of the four records in `api/evidence.json` (1.6.0) has a `not_rankable_at_renal` field with
the kidney level and the reason. `api/eligibility.py` lists the drug unranked at that level, with that reason in words.
No stored A1c figure and no A1c rule changed.

- Mac gate PASS: 9 suites, indication gate 79/79, pin `5781ef8e` unchanged.
- 1,152 queries (3 routes, 4 kidney levels): only the four drugs change, each at its own level.
- Only the A1c goal is covered. With no goal selected, all four are still scored on full-dose figures.
- Alogliptin stays ranked at moderate on its 25 mg trial, and the page shows no dose warning there.
