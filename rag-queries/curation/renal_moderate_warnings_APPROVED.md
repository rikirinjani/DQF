# Kidney dose warnings at moderate: APPROVED and applied (2027-01-02)

All four parts are applied, Part C at moderate only. Base: `24a4d92`. Quotes and label ids: `renal_moderate_warnings_APPROVED.json`.
Moderate means 30 to 59 mL/min. Source: openFDA labels read today, up to 100 per drug, single-drug products only.

## The gap
Before this change DQF showed kidney dose warnings only at severe. 22 drugs it ranks at moderate have a label dose instruction that applies
to some or all moderate patients, and the page says nothing.

## Part A: the whole moderate range (5)
| Drug | Warning on the page | Labels matching | Others |
|---|---|---|---|
| alogliptin | Moderate kidney impairment: label halves the dose to 12.5 mg | 6 of 6 | all agree |
| pitavastatin | Moderate kidney impairment: label starts at 1 mg, maximum 2 mg | 12 of 15 | 1 other says the same; 2 are incomplete records |
| famotidine | Moderate kidney impairment: label lowers the maximum dose | 30 of 81 | 30 use this table; the other prescription labels also lower the dose, some from below 50; over-the-counter packs give none; limit depends on the condition treated |
| canagliflozin | Moderate kidney impairment: label maximum is 100 mg | 5 of 5 | all agree |
| perindopril | Moderate kidney impairment: label starts at 2 mg, maximum 8 mg | 1 of 1 | all agree; one label; its wording covers mild too |

## Part B: the limit falls inside the range (10)
DQF does not know the exact kidney figure, so the warning names the limit.

| Drug | Warning on the page | Labels matching | Others |
|---|---|---|---|
| sitagliptin | If kidney function is below 45: label halves the dose to 50 mg | 28 of 30 | 2 did not match; the one read has no such text |
| saxagliptin | If kidney function is below 45: label limits the dose to 2.5 mg | 3 of 3 | all agree |
| ranitidine | If kidney function is below 50: label lowers the dose to 150 mg a day | 5 of 9 | the other 4 are over-the-counter packs; withdrawn drug |
| rivaroxaban | If kidney function is 50 or below: label lowers the atrial fibrillation dose to 15 mg | 11 of 28 | 16 are for other uses only, mostly 2.5 mg tablets; 1 is a suspension without this line; atrial fibrillation only |
| edoxaban | If kidney function is 50 or below: label halves the dose to 30 mg | 1 of 1 | all agree |
| spironolactone | If kidney function is 50 or below: label suggests a lower starting dose in heart failure | 88 of 92 | 4 have no such text; heart failure only |
| bisoprolol | If kidney function is below 40: label starts at 2.5 mg | 29 of 30 | 1 is an incomplete record |
| ramipril | If kidney function is 40 or below: label starts at 1.25 mg for high blood pressure | 38 of 39 | 1 is an incomplete record; high blood pressure |
| repaglinide | If kidney function is 40 or below: label starts at 0.5 mg before each meal | 10 of 10 | all agree; the label calls 20 to 40 severe |
| atenolol | If kidney function is 35 or below: label maximum is 50 mg a day | 90 of 91 | 1 is an incomplete record |

## Part C: the label says "kidney impairment" without a level (7)
| Drug | Warning on the page | Labels matching | Others |
|---|---|---|---|
| glimepiride | Kidney impairment: label starts at 1 mg | 74 of 74 | all agree |
| glipizide | Kidney impairment: label advises conservative dosing | 67 of 91 | 24 others say start at 2.5 mg; low blood sugar |
| glyburide | Kidney impairment: label advises conservative dosing | 37 of 37 | all agree; low blood sugar |
| clonidine | Kidney impairment: label says a lower starting dose may help | 85 of 100 | most others also adjust by degree of impairment |
| methyldopa | Kidney impairment: label says smaller doses may be enough | 2 of 2 | all agree |
| captopril | Kidney impairment: label lowers the starting dose if it is significant | 16 of 16 | all agree; "significant" is not defined |
| ketorolac | Kidney impairment: label lowers the dose | 80 of 98 | the misses read are eye drops; contraindicated in advanced disease |

Recommended: show these at moderate only. The same words could cover mild (60 to 89), which would be a wider change.

## Part D: a fault, now fixed
With severe kidney plus moderate liver impairment, ranitidine's "Withdrawn (NDMA)" warning was missing: hidden in 4 of 4
real queries, and in none when the kidney warning from `3bc111d` is switched off in memory. The list stopped at four items
and that warning took the last place. It is now always shown.

## How it would work
- A new field, `renal_moderate_warning`, in `drugs.json`, shown at moderate only. It comes on top of the four-item limit.
  Severe lists keep their limit.
- No drug is added, removed, re-scored or re-ordered.

## Measured in memory
- 192 queries, three routes, four kidney levels: only the 22 drugs change, only at moderate, and nothing else differs.
- Parts A to C push no existing warning off. Linagliptin and valsartan, used as controls, stay without one.
- Parts A to C leave the 704-query fingerprint as it is, also with the new field in place; that grid has no moderate queries, so new tests are needed.
- Part D moves ranitidine's warning to the front of its list, so the fingerprint changes from `5781ef8e` to `13c9ab35` and
  both gate copies need the new value.

## Left out, with the reason
- apixaban: its limit is a blood creatinine value plus age or weight.
- dabigatran: lower dose only together with certain other drugs. Its stored rule is the European one.
- dulaglutide, liraglutide: older labels advised caution when raising the dose; the current ones dropped it.
- cimetidine, and lisinopril, trandolapril, nebivolol, lovastatin: the instruction starts at severe or 30.
- insulins: closer glucose checks, no dose figure. Water tablets: general caution, no dose.
- exenatide: the twice-daily labels (Byetta and its generic) start at 30. The weekly product was not on openFDA, so it is unchecked.
- vildagliptin, gliclazide, sodium alginate, rosiglitazone: no US label found.

## Found along the way, to decide separately
- Acarbose is not recommended above creatinine 2 mg/dL. Some moderate patients are above that, and DQF ranks it there.
- Pitavastatin and canagliflozin have dose caps at moderate, so their stored effect may come from a dose not allowed.
- Edoxaban should not be used for atrial fibrillation above 95 mL/min, per its label. DQF has no rule for that.

## Added the same day
Enalapril, the 23rd warning: "If blood creatinine is above 1.6 mg/dL: label starts at 2.5 mg in heart failure". See
`creatinine_limits_APPROVED.md`. Acarbose, listed above, is now withheld at moderate.

## Checked after applying
- Mac gate PASS: 9 suites, indication gate 82/82 (three new tests), fingerprint `13c9ab35` in both gate copies.
- 624 queries before and after: the 22 warnings appear at moderate only. No score, rank or group changes.
- Ranitidine's withdrawal warning is back in the 12 severe-kidney queries that hid it. "Lower efficacy" drops off its list
  there instead, because severe lists keep the four-item limit. The efficacy score still shows.
- The page was read in a browser at both levels, with and without the A1c goal.
