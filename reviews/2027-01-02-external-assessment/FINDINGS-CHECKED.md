# External assessment, 2027-01-02: findings checked against the code

Snapshot `13b5d68`. Reviewers worked separately from the same pack and did not see the December
Codex review. Checked by Claude: code and data by running the snapshot, drug facts against US labels
(openFDA). Nothing in `api/` was changed because of this review.

Reviews: GPT-6 Astra, GPT-6.3 Astra, Gemini 4 Neon (full text beside this file). Cost $4.51, including one
empty Neon reply ($0.73). All three reach the same verdict: suitable for research on evidence and software, not for
choosing, excluding or dosing a drug for a patient.

## Confirmed
| # | Finding | What the check showed |
|---|---|---|
| 1 | Kidney function never excludes a drug (fixed after this review, see the ranked table) | `HARD_RULES` holds only pregnancy and liver rules. Severe renal: ertugliflozin is named "best option" for A1c (label: not recommended below eGFR 45); metformin ranks 19th with safety 10 and no renal warning (label: contraindicated below 30); celecoxib is 2nd for acute pain (label: not recommended); ketorolac ranks 7th (label: contraindicated in advanced renal impairment) |
| 2 | Missing or unused risks score as safe | `_num` turns null into 0. 85 of 95 drugs have no `gi_risk` or `cv_risk`. `hypoglycemia_risk`, `electrolyte_risk` and `heart_rate_effect` are never read. All 6 anticoagulants score safety 10 at severe renal |
| 3 | Apixaban dose-reduction text is wrong | Stored "CrCl 15-30". US label (three versions read): serum creatinine >= 1.5 mg/dL, for the atrial fibrillation dose. Shown by `GET /api/drugs`; not used in scoring |
| 4 | Breastfeeding never excludes, and "discontinue nursing or the drug" is not shown | `eligibility.py` has no lactation rule. All six statins rank with a warning only. Losartan, enalapril and olmesartan show no warning in the snapshot |
| 5 | NSAID stomach risk contradicts the project's own data | `gi_risk` celecoxib 3, diclofenac 2; `nnh_gi` celecoxib 150, diclofenac 30 (higher is safer). Diclofenac ranks first at age 70 with high GI risk |
| 6 | Null is read as "not anti-inflammatory" | `server.py:199`. Six NSAIDs are null; naproxen, piroxicam and meloxicam fall to 7th, 8th and 10th for inflammatory pain |
| 7 | "Short half-life requires frequent dosing" is wrong for PPIs | All five get it; their own evidence is once daily |
| 8 | The older route scores classes it has no model for | Blood pressure, diabetes and anticoagulants get a fixed efficacy 5.0, then a "Lower efficacy" warning, and a statin mechanism rule |
| 9 | Unsourced values are live | 77 endpoints are `legacy_unsourced`; the older route scores NSAIDs and statins from the matching NNT fields in `drugs.json` |
| 10 | Liver "contraindicated" applies only at severe | Methyldopa ranks at moderate while its warning says contraindicated. Label: active hepatic disease, which is not a severity grade |
| 11 | Empagliflozin text is wrong | Stored "14% CV mortality reduction". Label: combined outcome HR 0.86 (14%); cardiovascular death HR 0.62 (38%) |
| 12 | `contract_ok` does not require a source or dose | Confirmed by reading. No present record is shown to slip through |
| 13 | Validation claims go too far | V1b's 15/16 counts "not mentioned by any guideline" as agreement; V4 says "valid for the general population"; the holdout mean is given as 3.2, and 2.5, 2.5, 3.6 average 2.87 |
| 14 | Unknown liver safety passes at moderate (Neon) | 12 of 12 drugs with unknown liver safety rank at moderate impairment; 10 stored as contraindicated also rank, with a warning. Valsartan is among the 12 but has a label instruction for moderate, so it should stay |
| 15 | Auto-extracted risk scores are unreliable (Neon) | 89 of 95 records still say "Review before merging". Low-blood-sugar risk is 3 for empagliflozin and 2 for insulin aspart; paracetamol stomach risk is 2; all six statins have muscle risk 3; "Wasabi" is stored as an ibuprofen target |
| 16 | Ranitidine is still ranked (Neon) | Ranks 2nd of 3 H2 blockers, with the warning "Withdrawn (NDMA)" |
| 17 | Two pregnancy fields disagree (Neon) | Pantoprazole and lansoprazole: "advise of potential fetal harm" at the top level, "Category B" inside the clinical record |
| 18 | Metformin is refused for A1c as if it were off-topic (Neon, reason checked here) | With the A1c objective, metformin and semaglutide are excluded as `objective_mismatch`, the same reason ibuprofen gets. They are simply not listed for this objective in `condition_map.json`, so the user is not told that evidence is missing |

## Ranked fixes
Route: **A1c** = the route that says "Best option". **Older** = the route that says "scored, not
recommended" and is marked deprecated. **Known** = already in the December Codex review.

| Order | Fix | Rows | Route | Known? |
|---|---|---|---|---|
| 1 | **Applied 2027-01-02.** Add kidney rules: exclude or withhold by drug, from the label | 1 | both | ertugliflozin yes (F1), open until this fix; the other drugs new |
| 2 | Correct the apixaban and empagliflozin text | 3, 11 | shown to users, not scored | yes (C1, D3), still open |
| 3 | Never give 10/10 safety when a needed risk value is missing | 2 | both | partly (C2, L1) |
| 4 | Stop the older route ranking classes it has no model for, and mixed classes | 8, 9 | older | partly (C6) |
| 5 | Quarantine the auto-extracted risk scores, NSAID stomach risk first | 5, 15 | older | partly (L1, V1c) |
| 6 | Small code faults: null read as "not anti-inflammatory", the frequent-dosing warning, `objective_mismatch`, source and dose checks | 6, 7, 12, 18 | 6 older; 7 both; 12 and 18 A1c | 12 and 18 yes (F3, T5); 6 and 7 new |
| 7 | Withdraw or relabel the validation claims; update `INDEX.md` and `limitations.md` | 13 | documents | yes (V1, V4, holdout) |
| 8 | Remove the second pregnancy field; decide whether ranitidine should be excluded | 16, 17 | 16 older; 17 data only | new |

## Decisions, not bugs: these follow rules the author approved
- **Row 4, breastfeeding.** "Avoid" is a penalty with a warning, not an exclusion. All three reviewers
  want exclusion. The missing "discontinue nursing or the drug" warning is a separate gap in the display.
- **Row 14, moderate liver impairment.** `50f0e63` ranks unknown values with caution on purpose. The 12 are
  not alike: six have no value at all (atenolol, terazosin, clonidine, hydralazine, vildagliptin,
  gliclazide); valsartan, exenatide, sitagliptin and pramlintide lack data in severe impairment; dabigatran
  has a moderate-level finding; enoxaparin is not studied at all.
- **Row 10.** "Contraindicated" excludes only at severe.

## Judgement calls, for the author
- Whether separate placebo-controlled trials can support a named "best option" at all.
- Pregnancy: letter categories favour thiazides while methyldopa is withheld. Linked to the package on hold.
- Missing inputs: current medicines, allergies, heart valve, diabetes type, week of pregnancy.

## Partly right or needing care
- Dabigatran: the stored text is the EU/Canada rule. The US label gives a reduced dose at CrCl 15-30 for atrial
  fibrillation, so excluding it is a choice, not a US label rule. See `renal_rules_APPROVED.md`, judgement call 3.
- "Missing safety never counts as safe" holds for liver scoring since `50f0e63`, not for the other risks.

## Not checked, or contradicted
The reviews make about 41 numbered findings with many details. Anything not in the table above is unchecked.
- Neon says paracetamol loses an extra point through the elderly NSAID rule. Not checked line by line; its
  safety in that sample is 9.0, which does not fit the size of penalty Neon describes.
- Neon and GPT-6.3 treat the dabigatran text as a flat contraindication; the US label does not.
- Not verified: first-line pregnancy drugs, Beers criteria, thiazide advice, saxagliptin heart failure warning.
