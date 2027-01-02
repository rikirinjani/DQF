# Kidney rules: APPROVED and applied (2027-01-02)

Base: working tree on `13b5d68` with the uncommitted olmesartan change. All 95 drugs with their source text:
`renal_rules_APPROVED.json` (`verbatim: false` marks a summary, not a quote).
Reads: saved DailyMed labels, two Databricks models, a text search, then Claude. A second search looked for missed
restrictions in other manufacturers' labels of the ranked drugs: the only adult, single-drug hits were four older
spironolactone labels. The rest were combination pills (amlodipine, olmesartan, lisinopril), esomeprazole's strontium
salt, and a rivaroxaban line about children. Rosiglitazone was not on openFDA, and sentences about children were skipped.

## One rule per group, severe kidney disease
| Group | The label says | Drugs |
|---|---|---|
| Exclude | contraindicated, not recommended, or avoid | 17 |
| Withhold | safety not established, or nothing about severe kidney disease, or no US label | 6 |
| Rank, "lower dose or dose limit" | gives a dose instruction | 28 |
| Rank, "use caution, monitor" | asks for caution, monitoring or a doctor's advice | 20 |
| Rank, "blood-level data only" | reports similar blood levels, no instruction | 6 |
| Rank, no kidney warning | no dose adjustment needed | 18 |

**Exclude**

| Drug | At moderate | Label | Other labels agreeing |
|---|---|---|---|
| ibuprofen | rank | Therefore, treatment with ibuprofen tablets is not recommended in these patients with advanced renal disease. | 99 of 100 |
| diclofenac | rank | Avoid the use of diclofenac potassium tablets in patients with advanced renal disease unless the benefits are expected to outweigh the risk of worsening renal function. | 91 of 100 (the four misses read are topical or eye products) |
| celecoxib | rank | Celecoxib is not recommended in patients with severe renal insufficiency [see Warnings and Precautions (5.6) and Clinical Pharmacology (12.3) ]. | 100 of 100 |
| naproxen | rank | Naproxen-containing products are not recommended for use in patients with moderate to severe and severe renal impairment (creatinine clearance <30 mL/min). | 100 of 100 |
| indomethacin | rank | Avoid the use of indomethacin capsules in patients with advanced renal disease unless the benefits are expected to outweigh the risk of worsening renal function. | 75 of 79 (10 extended-release labels use the same wording) |
| meloxicam | rank | The use of Meloxicam tablets in subjects with severe renal impairment is not recommended. | 98 of 100 |
| piroxicam | rank | Avoid the use of piroxicam in patients with advanced renal disease unless the benefits are expected to outweigh the risk of worsening renal function. | 18 of 18 |
| ketorolac | rank | Ketorolac tromethamine is CONTRAINDICATED in patients with advanced renal impairment and in patients at risk for renal failure due to volume depletion (see WARNINGS ). | 83 of 100 (the four misses read are eye drops) |
| metformin | withhold | Metformin hydrochloride tablets/Metformin hydrochloride extended-release tablets are contraindicated in patients with an estimated glomerular filtration rate (eGFR) below 30 mL/minute/1.73 m 2 . | 93 of 100 |
| empagliflozin | rank | JARDIANCE is not recommended for use to improve glycemic control in patients with type 2 diabetes mellitus with an eGFR less than 30 mL/min/1.73 m 2 . | 8 of 9 |
| dapagliflozin | withhold | Dapagliflozin tablets are not recommended for use to improve glycemic control in patients with type 2 diabetes mellitus with an eGFR less than 45 mL/min/1.73 m 2 . | 38 of 39 |
| perindopril | rank | Perindopril erbumine tablets are not recommended in patients with creatinine clearance <30 mL/min. | 1 of 1 |
| canagliflozin | rank | INVOKANA is not recommended for use to improve glycemic control in patients with type 2 diabetes mellitus with an eGFR less than 30 mL/min/1.73 m 2 . | 5 of 5 |
| ertugliflozin | withhold | Use of STEGLATRO is not recommended in patients with an estimated glomerular filtration rate (eGFR) less than 45 mL/min/1.73 m 2 . | 1 of 1 |
| exenatide | rank | Exenatide is not recommended in patients with severe renal impairment (creatinine clearance <30 mL/min) or end-stage renal disease and should be used with caution in patients with renal transplantation [see Use in Specific Populations (8.6) ] . | 2 of 2 |
| acarbose | withhold | Therefore, treatment of these patients with acarbose tablets is not recommended. | 7 of 7 |
| dabigatran | rank | EU product information section 4.3: contraindicated in adults with severe renal impairment (CrCL < 30 mL/min). US label: CrCl 15-30, 75 mg twice daily for atrial fibrillation; for clots at CrCl <= 30, dosing recommendations cannot be provided | see judgement call 3 |

**Withhold:** calcium-carbonate, sodium-alginate, valsartan, spironolactone, vildagliptin, gliclazide.

**Lower dose:** rosuvastatin, simvastatin, pravastatin, pitavastatin, lovastatin, cimetidine, ranitidine, famotidine, lisinopril, enalapril, ramipril, captopril, trandolapril, atenolol, bisoprolol, nebivolol, clonidine, methyldopa, sitagliptin, saxagliptin, alogliptin, glipizide, glimepiride, glyburide, repaglinide, rivaroxaban, edoxaban, enoxaparin.

**Caution:** paracetamol, aluminum-magnesium-hydroxide, sucralfate, aspirin, hydrochlorothiazide, chlorthalidone, insulin-glargine, nifedipine, diltiazem, verapamil, carvedilol, propranolol, furosemide, indapamide, hydralazine, insulin-aspart, insulin-lispro, insulin-degludec, apixaban, warfarin.

**Blood-level data only:** omeprazole, esomeprazole, pantoprazole, lansoprazole, rabeprazole, doxazosin.

**No warning:** atorvastatin, losartan, amlodipine, metoprolol, semaglutide, tirzepatide, candesartan, irbesartan, olmesartan, telmisartan, felodipine, terazosin, liraglutide, dulaglutide, linagliptin, pioglitazone, rosiglitazone, pramlintide.

## Moderate
Withhold ertugliflozin, dapagliflozin (limit 45) and metformin (starting not recommended at 30-45). The limit falls
inside DQF's moderate band, so DQF cannot tell which side the patient is on. The reason shown must say that,
not "safety unknown".

Added the same day: acarbose is withheld too. Its limit is a creatinine of 2 mg/dL, which may fall inside moderate
depending on age and sex. See `creatinine_limits_APPROVED.md`.

## Measured effect
In memory, 156 queries per kidney level, 624 in all. No drug is added and no remaining drug changes order.

| Level | Answers that change | First place changes |
|---|---|---|
| normal, mild | 0 | 0 |
| moderate | 30 | 6 |
| severe | 72 | 25 |

- A1c, severe: linagliptin replaces ertugliflozin in first place; 4 drugs remain.
- NSAID class, severe: only paracetamol and aspirin remain. Aspirin comes first for a low-risk patient,
  paracetamol for the two higher-risk patients tested.
- Blood thinners, severe: dabigatran leaves; the order of the other five is unchanged.

## Judgement calls
1. **What "severe" means.** DQF never defines it. Proposed: 15-29 mL/min, not on dialysis, stated on the page. If it
   must also cover below 15, edoxaban and rivaroxaban move to Exclude as well.
2. **Moderate band:** withhold the three, as above, or rank them with a warning.
3. **Dabigatran:** the US label allows a reduced dose for atrial fibrillation; the EU contraindicates it below 30.
   Proposed: exclude. DQF does not know the indication, and its stored text already carries the EU rule.
4. **Diclofenac, indomethacin, piroxicam:** "avoid unless the benefits outweigh the risk". Proposed: exclude.
5. **Limits not given as eGFR:** "advanced renal disease", and acarbose's "serum creatinine > 2.0". Read as severe.
6. **Paracetamol:** the tablet label gives no kidney advice. Its caution comes from the injection labels (24 of 24).
   By the tablet label alone it would be withheld, leaving aspirin as the only ranked drug in the class.
7. **Empagliflozin, canagliflozin, dapagliflozin:** the restriction is for lowering glucose only, and the reason
   shown must say so. They have heart and kidney uses below these limits.

## Not solved by this
- Liraglutide and tirzepatide are quoted from Saxenda and Zepbound, the weight-loss labels of the same drugs.
- Insulin glargine's caution comes from the Basaglar label; the Lantus label only says blood levels were not studied.
- **A1c scores used full-dose trials** for sitagliptin, saxagliptin and alogliptin in severe disease. Fixed for the A1c
  goal on 2027-01-02, see `renal_a1c_APPROVED.md`. Without a goal, all drugs are still scored on full-dose figures.
- Safety still shows 10/10 for many drugs in severe kidney disease. This adds exclusions and warnings, not points.
- Dose warnings at moderate are not included (for example canagliflozin and sitagliptin).
- Thiazides, indapamide and furosemide are contraindicated when no urine is produced; DQF has no input for that.
- Aluminium-magnesium antacid has only "ask a doctor if you have kidney disease"; magnesium can build up.
- Four of 57 spironolactone labels contraindicate it in significant kidney impairment; the others do not.

## How it was applied
As proposed, every judgement call included.
- `api/drugs.json`: one `renal_safety` value per drug. `api/eligibility.py`: rule `renal_restricted`, fixed vocabulary,
  anything unlisted withholds. Its reasons carry a new `detail` field with the label limit in words.
- `api/server.py`: 54 drugs show a kidney warning at severe.
- `api/query-tool.html`: ranges in the kidney dropdown; the reason in words. The generic `safety_unknown` is hidden when
  every other reason explains itself (a small change to D-P3-4, rule ids verbatim). The API still returns it.
- Mac gate PASS: 9 suites, indication gate 78/78, 704 queries. Pin `23222c75` -> `5781ef8e`. With the kidney rule and
  warnings switched off, the old pin returns exactly.
- The applied rule matches the trial above in all 624 queries: same drugs, order and scores.
