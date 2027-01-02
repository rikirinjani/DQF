# Creatinine limits at moderate kidney impairment: APPROVED and applied (2027-01-02)

Option 1 and Part 2 are applied. Base: `2904e88`. Quotes and label ids: `creatinine_limits_APPROVED.json`.

## Part 1: acarbose
> Long-term clinical trials in diabetic patients with significant renal dysfunction (serum creatinine > 2.0 mg/dL) have not been conducted. Therefore, treatment of these patients with acarbose tablets is not recommended.

7 of 7 labels say this. DQF excluded acarbose at severe but ranked it at moderate (30 to 59 mL/min) with no warning.

DQF does not ask for creatinine or sex. Kidney function at a creatinine of 2.0 mg/dL (my conversion with the CKD-EPI 2021
formula, not the label's):

| Age | Man | Woman |
|---|---|---|
| 30 | 45 | 34 |
| 55 | 39 | 29 |
| 70 | 35 | 26 |
| 85 | 32 | 24 |

So the limit falls inside moderate for men at every age shown and for younger women. For women of about 55 and older no
moderate patient is above it, so the label's advice does not apply to them.

- **Option 1, recommended: stop ranking it at moderate.** It stays listed, with the reason "limit may fall inside moderate
  (30-59): serum creatinine above 2 mg/dL: not recommended (label)". Metformin, dapagliflozin and ertugliflozin are
  handled this way. Cost: it also stops ranking acarbose for patients the limit does not reach, older women above all.
- **Option 2: keep ranking it, with the warning** "If blood creatinine is above 2 mg/dL: label advises against use".

| In memory, 624 queries | Option 1 | Option 2 |
|---|---|---|
| Moderate queries where acarbose is ranked | 12 now, 0 after | 12 now, 12 after |
| First place changes | 0 | 0 |
| Other drugs: score, warnings, order or group changed | 0 | 0 |
| Queries where acarbose, already unranked for pregnancy, gains this reason | 12 | 0 |
| Queries where the count of scored drugs drops by one | 12 | 0 |
| 704-query fingerprint | unchanged | unchanged |

Acarbose is never near the top at moderate: 13th to 25th of 25 diabetes drugs.

## Part 2: enalapril, found by the same search
> In patients with heart failure who have hyponatremia (serum sodium less than 130 mEq/L) or with serum creatinine greater than 1.6 mg/dL, therapy should be initiated at 2.5 mg daily under close medical supervision

68 of 68 labels say this, 8 of them in slightly different words. It was missed by the last round, which searched for kidney-function limits only. By the
same formula, a creatinine of 1.6 means 59 down to 31 mL/min at every age above, man or woman: inside moderate. Proposed warning at moderate, like the other 22:
"If blood creatinine is above 1.6 mg/dL: label starts at 2.5 mg in heart failure". In 624 queries only that text is added.

## Searched
4,394 US labels of the 92 drugs DQF ranks at moderate, up to 100 per drug, for an instruction next to a creatinine figure.
Not proposed:
- apixaban: 1.5 mg/dL counts only together with age or weight.
- lisinopril and enalapril at 3 mg/dL: the label ties this to 30 mL/min or less, which is severe.
- lisinopril, caution above 2 mg/dL after a heart attack: 1 label of 67. Spironolactone, 2.5 mg/dL: 4 older labels of 92.
No US label was found for sodium alginate, vildagliptin, rosiglitazone and gliclazide.

## Applied
Option 1 and the enalapril warning. `REN_LIMIT_MAYBE_MODERATE` in `api/eligibility.py` holds acarbose's limit and gives the
"may fall" wording. The warning is enalapril's `renal_moderate_warning` in `drugs.json`.

Checked after applying: Mac gate PASS (9 suites, indication gate 83/83, fingerprint `13c9ab35` unchanged). In 624 queries
before and after, 30 change, all at moderate, and nothing differs beyond these two changes. First place never changes.
