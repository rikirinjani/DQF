# Adversarial review — Drug Quantification Framework

**Verdict: Reject the current clinical decision-support and validation claims. Retain the underlying pharmacological profiling project.**

I found three defects fatal to the project's stated claims, several clinically consequential errors in the shipped data, and multiple ways to defeat the evidence contract. Some failures require no malformed inputs, configuration changes, or hypothetical future features.

The most damaging result is that **the system recommends a drug for a patient population in which that drug's own cited FDA label advises against its use, while awarding it 10/10 for safety.**

I reviewed commit `513f9ef`, with 132 commits in history. All repository inspection was read-only. Counterfactual tests changed Python objects in memory only.

## Severity summary

| Severity | Finding | Evidence |
|---|---|---|
| Fatal | A clinically inappropriate drug wins the live objective-scoped ranking | Reproduced |
| Fatal | The fingerprint-only thesis contradicts both the implementation and the public interface | Verified |
| Fatal | The evidence contract accepts unsourced, wrong-outcome records | Reproduced |
| Critical | Multiple anticoagulant dosing instructions contradict US labeling | Verified against labels |
| Critical | Unknown safety information permits ranking | Reproduced |
| Critical | The A1c importer selects effect magnitude instead of approved dose | Reproduced on real proposal |
| Critical | Legacy mode bypasses evidence restrictions and supplies recommendations | Reproduced |
| Major | Guideline concordance includes unvalidated observations counted as successes | Verified |
| Major | Holdout results include assumed answers and contaminated prediction ranges | Verified |
| Major | V3 measures a superseded engine and contains guaranteed agreements | Reproduced |
| Major | L3 extraction can convert irrelevant prose into a substantial risk score | Reproduced |
| Major | The same evidence is explicitly counted in multiple weighted dimensions | Reproduced |
| Major | Clinical values, confidence intervals and provenance disagree across stores | Verified |
| Minor | UI and metadata misrepresent the contracts and available coverage | Verified |

---

# I. Fatal findings

## F1. The live recommendation engine recommends ertugliflozin in severe renal impairment

**Verified against the shipped application and FDA labeling.**

I submitted the following request through the actual `QueryRequest` model and query handler.

```json
{
  "age": 55,
  "renal_function": "severe",
  "cv_risk": "low",
  "gi_risk": "low",
  "pain_type": "none",
  "drug_class": "any",
  "prioritize": "balanced",
  "pregnancy_status": "not_pregnant",
  "lactation": "no",
  "hepatic_function": "normal",
  "objective": "glycemic_control_a1c"
}
```

The response begins with this recommendation.

> Best option among ranked candidates for glycemic control (A1c) in the evaluated catalogue: Ertugliflozin (overall 6.0/10).

The actual results were:

| Drug | Efficacy | Safety | PK | Mechanism | Overall |
|---|---:|---:|---:|---:|---:|
| **Ertugliflozin** | 3.5 | **10.0** | 5.0 | 5.0 | **6.0** |
| Linagliptin | 3.5 | 10.0 | 5.0 | 5.0 | 6.0 |
| Empagliflozin | 4.5 | 10.0 | 2.0 | 5.0 | 5.8 |
| Sitagliptin | 4.0 | 10.0 | 2.0 | 5.0 | 5.6 |
| Saxagliptin | 3.0 | 10.0 | 3.0 | 5.0 | 5.5 |

The only concern attached to ertugliflozin is `"Lower efficacy"`.

Changing the priority to **safety** makes ertugliflozin the winner at **7.2/10**.

The [STEGLATRO prescribing information, §§2.2 and 8.6](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=e6f3e718-bb99-48f1-ab94-b9f0af05fed6) advises against use below eGFR 45 mL/min/1.73 m². The project's own `validation/V4-edge-case-audit.md:89–94` associates an eGFR of 20 with `severe`.

### Why this happens

Three independent implementation defects combine.

- `api/eligibility.py:93–96` contains exactly two hard rules. Neither evaluates renal function.
- `api/server.py:258–259` subtracts `l3_systems.renal_risk`. **None of the 28 diabetes drugs has that field.** The numeric fallback supplies zero.
- `api/server.py:393–397` penalizes renal excretion only when it exceeds 50%. Ertugliflozin stores exactly `50` at `api/drugs.json:6566`.

That last detail is particularly bad.

The same STEGLATRO label reports urinary recovery of approximately **50.2% of drug-related radioactivity**, with only **1.5% of the administered dose recovered unchanged in urine**.

I changed `50` to `50.2` in memory. The winner changed to linagliptin.

Neither interpretation of urinary recovery constitutes a defensible substitute for the drug's renal prescribing restrictions.

I also reversed the catalogue order without changing any data values. Linagliptin won. The original winner was selected by the stable sort's treatment of an exact tie.

**Reviewer objection:** A clinically consequential recommendation depends on catalogue ordering, rounding a mass-balance measurement, and the absence of a safety field.

This alone disqualifies the current engine from patient-specific recommendation use.

---

## F2. The central thesis is false for the delivered product

These are categorical claims.

- `CONCLUSION.md:71` — “The framework does not rank drugs. It fingerprints them.”
- `methodology/framework-ontology.md:5` — “It does not produce a single score or rank.”
- `methodology/limitations.md:54` — explicitly denies producing a ranked output, composite score or best-drug recommendation.

The implementation does all three.

| Operation | Location |
|---|---|
| Defines author-selected dimension weights | `api/server.py:780–784` |
| Calculates a weighted composite | `api/server.py:901–908` |
| Sorts candidates by that composite | `api/server.py:917–919` |
| Selects the first candidate as best | `api/server.py:930–933` |
| Labels the result “Recommendation” | `api/query-tool.html:1374–1385` |
| Assigns numerical ranks and highlights first place | `api/query-tool.html:1394–1417` |

The user selects one of three presets. The author decides that balanced means 30% efficacy, 30% safety, 20% PK and 20% mechanism.

There is no facility for users to supply their own numerical weights. The interface defaults to balanced at `api/query-tool.html:1087`.

The strongest possible defense is that the framework and its application are conceptually separate.

That defense could work for an explicitly separated descriptive database. It fails for the current documentation, which makes a categorical denial about outputs that the accompanying application produces.

Even `CONCLUSION.md:59` anticipates an interactive ranked comparison.

**The defensible claim is considerably narrower:** DQF constructs multidimensional profiles, then applies a separately defined, unvalidated multicriteria ranking model.

The disclaimer currently obscures responsibility for the ranking model's assumptions. I cannot establish whether that is intentional.

---

## F3. The evidence contract accepts a number with no source and the wrong endpoint

**Reproduced.**

The A1c contract declares the outcome, source, population, comparator, horizon, dose rule and baseline constraints in `api/conditions.json:42–73`.

The executable check in `api/eligibility.py:219–259` enforces only a subset.

I constructed this record in memory under the empagliflozin A1c key.

```json
{
  "value": 1.9,
  "unit": "percentage_points",
  "comparator": "placebo",
  "horizon_weeks": 24,
  "population": "type 2 diabetes, monotherapy",
  "baseline_a1c": 7.9,
  "outcome": "weight loss"
}
```

It has no source, dose, quote, evidence status or uncertainty. Its outcome explicitly contradicts the objective.

The results were:

```text
contract_ok → (True, None)
efficacy    → 9.5
overall     → 7.8
winner      → Empagliflozin
```

A second experiment removed the source, quote, status and dose from the existing empagliflozin record, changed its outcome, and retained its original numerical value.

**All 46 indication-gate tests still passed.**

The defects are structural.

- `CONTRACT_FIELDS` at `api/eligibility.py:172` excludes outcome, source and dose.
- `UNRANKABLE_STATUS` at lines 187–190 is a blacklist containing two strings. Missing, misspelled and novel statuses pass.
- The value check at line 234 rejects `None` only.
- Python `True` therefore becomes an efficacy score of **5.0**, which I reproduced.

This is a data-integrity failure. Ordinary HTTP clients cannot directly submit evidence records, but an erroneous import, data migration or manual curation change can produce precisely this state.

The claim that the framework refuses to publish numbers failing its written evidence contract is therefore false.

---

# II. Critical clinical and data failures

## C1. The anticoagulant profiles contain incorrect dosing instructions

These are shipped L4 fields exposed through `/api/drugs`, independently of whether the objective-scoped ranking currently supports anticoagulants.

### Apixaban

`api/drugs.json:8527`:

> 2.5 mg BID if >=2 of: age >=80, weight <=60 kg, CrCl 15-30

The US NVAF dose-reduction criterion uses **serum creatinine ≥1.5 mg/dL**, alongside the age and weight criteria. The profile substitutes creatinine clearance.

Consider an 82-year-old weighing 75 kg with serum creatinine 1.6 mg/dL and CrCl 38 mL/min.

- The US label's age and serum-creatinine criteria are satisfied.
- DQF identifies only the age criterion.

The same database entry advises a blanket 50% reduction with combined strong CYP3A4/P-gp inhibitors. The label instead advises avoiding such coadministration for patients already receiving 2.5 mg twice daily.

[ELIQUIS prescribing information, §§2.1 and 2.6](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=a454cd24-0c6d-46e8-b1e4-197388606175)

For completeness, I verified that the nearby ARISTOTLE major-bleeding HR of `0.69 (0.60–0.80)` and intracranial bleeding HR of `0.41 (0.30–0.57)` agree with the label.

That makes the dosing error more dangerous. Correct neighboring values lend credibility to incorrect instructions.

### Edoxaban

`api/drugs.json:8709` presents renal impairment, low body weight and P-gp inhibition as a single dose-reduction rule.

The [SAVAYSA label, §§2.1–2.2](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=e77d3400-56ad-11e3-949a-0800200c9a66) distinguishes NVAF from DVT/PE treatment.

For NVAF, a 55 kg patient with CrCl 70 mL/min would satisfy DQF's weight-based reduction rule even though weight alone does not trigger that reduction under the US NVAF indication.

The profile also omits the NVAF restriction above CrCl 95.

### Enoxaparin

`api/drugs.json:8947`:

> Adjust in severe renal impairment (CrCl <30): 1 mg/kg once daily (label)

The same profile includes VTE prophylaxis.

The [LOVENOX label's severe renal impairment dosage table](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=de6fb917-a94a-41ea-9d7d-937d4080ffcd) distinguishes prophylaxis from treatment.

For a 70 kg medical prophylaxis patient, the stored generic rule implies 70 mg daily. The labeled prophylaxis regimen is 30 mg daily.

**This is an ontology failure with a direct medication-error pathway.** A drug-level `dose_reduction_criteria` string cannot safely represent indication-specific dosing.

---

## C2. Unknown safety facts routinely pass the gate

The claimed invariant appears at `api/eligibility.py:16`.

The actual rules at lines 63–89 behave as follows:

- Missing pregnancy data becomes category C.
- Missing hepatic data fails to equal `"contraindicated"`.
- Neither production rule explicitly returns `None` to represent missing information.

I tested real catalogue records.

| Drug | Shipped information | Result |
|---|---|---|
| Vildagliptin | All three safety fields absent | Hard gate passes |
| Gliclazide | All three safety fields absent | Hard gate passes |
| Sitagliptin | Severe hepatic impairment not studied | Ranked, safety 9.0 |
| Ertugliflozin | Severe hepatic impairment not recommended | Ranked, safety 9.0 |

Sources include `api/drugs.json:6639, 6988, 7270, 7808` and `api/server.py:307–317`.

Under third-trimester pregnancy and severe hepatic impairment, both vildagliptin and gliclazide still appear in legacy results with safety **7.0**.

The test suite explicitly exempts missing safety records at `rag-queries/test_indication_gate.py:508–519`.

The unknown-safety tests at lines 138–146 and 495–505 inject an artificial rule returning `None`.

They prove that the dispatcher handles an unknown result when someone supplies one. They do not establish that the production rules recognize unknown data.

That distinction destroys the claimed invariant.

---

## C3. The A1c engine recommends empagliflozin during breastfeeding and late pregnancy

With the same baseline request as F1, changing only `lactation` to `"yes"` produced:

```text
Best option: Empagliflozin
Overall: 6.0
Safety: 9.0
Concerns: Lower efficacy
```

Changing only pregnancy status to `"third_trimester"` produced empagliflozin as the winner at 5.5.

`api/drugs.json:3595–3597` stores:

```json
"pregnancy_safety": "C",
"lactation_safety": "unknown",
"hepatic_safety": "safe"
```

The [JARDIANCE label, §§8.1–8.2](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=faf3dd6a-9cd0-39c2-0d2e-232cb3f67565) advises against use during the second and third trimesters and while breastfeeding.

DQF converts unknown lactation information into a one-point penalty, then generates no breastfeeding concern.

The relevant logic is `api/server.py:131–151, 294–304, 756–758`.

A weak safety penalty permits an efficacy score to compensate for a clinically important restriction. The recommendation remains affirmative.

---

## C4. The A1c importer implements the wrong dose rule

This is among the most consequential code defects I found.

The written policy requires the highest approved dose arm.

`rag-queries/curation/classify_a1c.py:604`:

```python
out["proposed_value"] = max(a["value"] for a in out["arms"])
```

`rag-queries/curation/apply_a1c.py:49`:

```python
arm = max(c["arms"], key=lambda a: a["value"])
```

The same selection appears again at line 129.

These operations select the largest observed effect.

### Real failure using the committed proposal

`rag-queries/curation/a1c-proposal.json:524–542` contains:

| Saxagliptin arm | Effect | Baseline |
|---|---:|---:|
| 2.5 mg | 0.6 | 7.9 |
| 5 mg | 0.6 | 8.0 |

Running `record()` in memory selects **2.5 mg**, because the first arm wins the tie.

The resulting record claims that the highest approved dose rule was applied.

The manually curated record at `api/evidence.json:363–393` correctly uses 5 mg. The [saxagliptin label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f3ea58bb-0002-4a5d-9213-7e9066e3dc9c) confirms the distinction between the arms.

**The current record is correct. The documented importer cannot reproduce it.**

An approved reapplication of the current proposal would silently regress that record's dose and baseline while leaving the headline effect unchanged.

### Worse, the importer discards the sign

`classify_a1c.py:600–603` applies `abs()`.

I passed a synthetic placebo-adjusted table through the actual classifier and record builder.

| Dose | Label difference |
|---|---:|
| 5 mg | +0.9 |
| 10 mg | −0.5 |

The pipeline selected 5 mg, stored a beneficial magnitude of 0.9, and passed the evidence contract.

A worsening outcome becomes the largest benefit.

The quotation check at lines 610–616 still passes because it verifies the occurrence of the magnitude in the source string.

---

## C5. The classifier can attribute another endpoint to A1c

**Reproduced with a synthetic, structurally plausible table.**

The classifier tracks the current parameter block using a finite regex vocabulary at `classify_a1c.py:71–73`.

An unrecognized parameter heading does not clear the preceding block.

I supplied this row sequence:

```text
HbA1c (%)
Baseline                       8.1     8.0
Serum uric acid (mg/dL)
Difference from placebo       -1.1    -0.5
```

The classifier interpreted the uric-acid result as an A1c result, retained the earlier A1c baseline, and proposed `1.1 percentage_points`.

The record passed `contract_ok()`.

The relevant state handling is `classify_a1c.py:455–505`.

This breaks the cross-endpoint invariant upstream of the eligibility gate. Once falsely typed, the record looks completely ordinary downstream.

I did not establish that any of the nine currently stored A1c records suffers from this particular error.

---

## C6. Legacy mode defeats the refusal policy

The most important example is the PPI objective.

The scoped query correctly returns `no_rankable` for all five PPIs.

Omit the objective, or supply an empty string, and the same drugs receive efficacy scores, composite scores and ranked positions.

`api/server.py:963–964` selects between these behaviors using truthiness.

The UI defaults to the legacy path at `api/query-tool.html:1093–1103`.

The underlying values also disagree.

| PPI | Audited evidence | Legacy L4 | Legacy regimen figure |
|---|---:|---:|---:|
| Omeprazole | 74.0% | 85% | 92% |
| Esomeprazole | 93.5% | 90% | 92% |
| Pantoprazole | 92.6% | 89% | 92% |
| Lansoprazole | 95.4% | 86% | 92% |
| Rabeprazole | 84.0% | 84% | 92% |

Sources include `api/drugs.json:1122,1229,1341,1451,1564`, `api/evidence.json:4–148` and `api/regimens.json:11–18`.

The legacy response attaches this suggestion to PPIs:

> Best as monotherapy — PPI monotherapy

It includes `healing_rate: 92` and `evidence: "Strong"`.

The UI displays that percentage at `api/query-tool.html:1552–1555`.

Consequently, the same application can refuse to compare a drug's healing rate, publish a different individual healing rate, and display a third class-level healing rate on its comparison card.

The legacy disclaimer does not prevent that behavior.

---

# III. Source-data audit

## D1. Celecoxib has the wrong dose-associated NNT

`api/drugs.json:296–299`:

```json
{
  "value": 2.5,
  "ci_95": "2.0-3.2",
  "dose": "200mg"
}
```

The project's own `profiles/celecoxib.md:94–100` associates NNT 2.5 with **400 mg** and reports 3.0 for 200 mg.

`validation/V1b-nsaid-guideline-concordance.md:84` also validates the 400 mg figure.

The [Cochrane review of single-dose celecoxib](https://www.cochrane.org/evidence/CD004233_single-dose-oral-celecoxib-postoperative-pain) reports the following for at least 50% postoperative pain relief.

| Dose | Cochrane NNT | 95% CI |
|---|---:|---:|
| 200 mg | 4.2 | 3.4–5.6 |
| 400 mg | 2.6 | 2.3–3.0 |

The application's 200 mg NNT of 2.5 is outside the review's corresponding interval.

Using the current acute-pain scoring function at `api/server.py:161–175`:

- Stored NNT 2.5 produces efficacy **9.8**.
- NNT 4.2 produces efficacy **5.5**.

The balanced composite would fall by approximately 1.29 points before rounding.

That is enough to materially reorganize the ranking.

I could not establish the original source for the stored `2.0–3.2` confidence interval.

## D2. Indomethacin receives maximum efficacy from an unsourced NNT

`api/drugs.json:2405–2409` supplies a 50 mg NNT of **1.8**, with CI 1.4–2.5.

`api/evidence.json:626–646` explicitly identifies it as `legacy_unsourced`.

The acute-pain query gives indomethacin:

```text
Efficacy: 10.0
Safety: 10.0
Overall: 8.0
Strengths: Fast onset, Good efficacy
Concerns: none
```

The [Cochrane review of postoperative indometacin](https://www.cochrane.org/evidence/CD004308_danjiliangyinduomeixinzhiliaojixingshuhoutengtong) found insufficient evidence to establish efficacy, with the evaluated 50 mg evidence failing to demonstrate significant benefit over placebo.

I cannot exclude another source for a different condition, route or population.

That is exactly the problem. DQF has no source, condition, comparator or horizon associated with this NNT, yet awards maximum efficacy for acute pain.

## D3. Empagliflozin confuses cardiovascular mortality with a composite outcome

`api/drugs.json:3574`:

> EMPA-REG OUTCOME showed 14% CV mortality reduction

The [JARDIANCE prescribing information, EMPA-REG OUTCOME results](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=faf3dd6a-9cd0-39c2-0d2e-232cb3f67565) reports:

| Outcome | HR | Relative reduction |
|---|---:|---:|
| Primary composite cardiovascular endpoint | 0.86 | 14% |
| Cardiovascular death | 0.62 | 38% |

The stored percentage belongs to the wrong endpoint.

This is particularly revealing because a clinical-outcome claim is embedded in `l2_pk.special`, outside the typed clinical evidence system entirely.

## D4. Lovastatin's provenance names the wrong trial

`rag-queries/curation/label_sourcing_n6_batch4.json:383–401` derives lovastatin's five-year NNT of 50 from event rates of 3.5% and 5.5%.

The arithmetic is correct.

The artifact identifies the source as `"LIPID study"` and states `"Dose from LIPID arm"`.

Those event rates belong to [AFCAPS/TexCAPS, a lovastatin primary-prevention study](https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=f208f4a4-cb3f-40bd-9873-bba0c8ae8bd4&type=pdf#page=3). The [LIPID study evaluated pravastatin](https://pubmed.ncbi.nlm.nih.gov/9841303/) in patients with prior coronary disease.

Furthermore, the lovastatin endpoint includes unstable angina and sudden cardiac death. The database collapses it into generic `nnt_mace_5yr`.

A user comparing that NNT against another statin's differently defined cardiovascular endpoint is comparing different populations and event definitions.

The numerical result survived. Its scientific identity did not.

## D5. Estimated statin outcomes acquire unexplained confidence intervals

`profiles-statins/pitavastatin.md:117–124` explicitly describes the MACE reduction as assumed from the class relationship.

`api/drugs.json:877–880` supplies:

```json
{
  "value": 50,
  "ci_95": "35-70",
  "dose": "2-4mg"
}
```

That is exactly the same NNT and confidence interval as atorvastatin at lines 514–517.

Both are `legacy_unsourced` in `api/evidence.json`.

A reader receives two apparently equivalent, statistically quantified estimates despite one profile explicitly acknowledging extrapolation.

I found no defensible statistical derivation for the pitavastatin interval in the material examined. I cannot prove that it was fabricated.

## D6. The typed A1c records are more accurate than their representation suggests

I matched all nine stored A1c point estimates to candidate rows in the locally archived cited labels. I also independently opened selected original DailyMed tables.

I did **not** find a demonstrated wrong point estimate or wrong horizon among the nine current stored records.

I did find material problems with their interpretation.

| Record | Verified problem |
|---|---|
| Empagliflozin | Its interval is a **97.5% CI**. The typed record preserves the numbers in a quotation but loses structured coverage information. |
| Sitagliptin | The stored 24-week −0.8 is correct. The accompanying 95% CI remains embedded in prose rather than structured uncertainty. |
| Exenatide | The 10 mcg BID arm began at 5 mcg BID for four weeks. The stored dose omits that titration history. |
| Ertugliflozin | Baseline 8.4 is the selected 15 mg arm's mean. The other arms are 8.1 and 8.2. The contract describes a trial mean. |
| Dapagliflozin | The label's sensitivity analyses yielded smaller treatment differences. The caveat survives in JSON but has no influence on ranking. |
| Pioglitazone | The record says `label_sourced_contract_matched` despite failing the live baseline contract. |

Primary sources: [JARDIANCE Table 5](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=faf3dd6a-9cd0-39c2-0d2e-232cb3f67565), [JANUVIA Table 6](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f85a48d0-0407-4c50-b0fa-7673a160bf01), [exenatide Table 7](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=e6cb5c8f-e97f-4a6a-95a4-939fd2393949), [STEGLATRO Table 4](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=e6f3e718-bb99-48f1-ab94-b9f0af05fed6), [FARXIGA Table 7](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=72ad22ae-efe6-4cd6-a302-98aaee423d69), [ACTOS Tables 17–18](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=d2ddc491-88a9-4063-9150-443b4fa4330c).

Six of nine typed A1c records lack a structured `uncertainty` object. Five of the eight rankable records lack one.

The engine nevertheless differentiates drugs on 0.1-point A1c differences and prints a unique winner.

Overlapping individual intervals alone cannot establish equivalence or lack of statistical significance. DQF has simply performed no valid cross-treatment statistical comparison.

---

# IV. The anchors and scoring mathematics

## A1. The zero floor has a defensible interpretation. The rest of the scale lacks calibration.

A placebo-adjusted difference has a natural null value of zero.

That supports the interpretation of the floor in `methodology/scoring-anchors.md:14–26`.

It does not establish:

- A clinically meaningful ceiling of 2.0.
- Linear clinical utility between zero and two.
- Equal value for each additional 0.1 percentage point.
- A clinically justified exchange rate between efficacy, safety, PK and mechanism.

For the balanced objective, a 0.1-point A1c difference contributes 0.15 composite points. A one-point PK bonus contributes 0.20.

Consequently, the system can prefer a drug with a smaller measured effect simply because a free-text PK description contains `"active metabolite"`.

This already occurs.

Saxagliptin's A1c efficacy is 0.6, versus dapagliflozin's 0.7. The normal baseline query ranks saxagliptin higher because it receives a PK bonus.

`api/server.py:408–417` awards that bonus without considering whether the active metabolite creates a benefit, accumulation concern, interaction or toxicity.

The clinical exchange rate is invented.

## A2. The claim that anchors cannot change rankings is mathematically false

Commit `7af9dbf` argues that the linear transformation moves only absolute scores.

For efficacy alone, a correctly oriented linear transformation preserves ordering before clipping and rounding. In a weighted composite, changing the slope changes efficacy's relative contribution.

I tested the live catalogue with `prioritize="safety"` and alternative positive A1c ceilings.

| Ceiling | First | Second |
|---:|---|---|
| 2.0 | Empagliflozin | Sitagliptin |
| 2.5 | Empagliflozin | Saxagliptin |
| 3.2 | Saxagliptin | Empagliflozin |

These are sensitivity experiments, not recommended replacement anchors.

The historical five-setting experiment establishes stability for that particular candidate set and those inputs. It cannot establish general invariance.

### The a priori claim is also unsupported

Git history establishes the sequence:

1. `dfdc396` introduces live A1c ranking with a 0.3 floor.
2. `7af9dbf` changes the floor to zero after examining candidate anchor pairs.
3. `65226e8` formalizes the anchor rule.

`api/conditions.json:68` subsequently describes the anchor as fixed a priori.

That chronology supports retrospective calibration with a defensible rationale. It does not demonstrate prospective specification before observing the data.

## A3. The absolute-rate anchor rule has no unique solution

I independently checked the placebo-controlled PPI label tables.

| Drug | Active healing | Placebo healing | Difference |
|---|---:|---:|---:|
| [Omeprazole](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=b6761f84-53ac-4745-a8c8-1e5427d7e179) | 74.0% | 14.0% | 60.0 |
| [Pantoprazole](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=08098cb2-c048-4640-f387-6beec4a38936) | 92.6% | 39.7% | 52.9 |
| [Lansoprazole](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=71ba78cb-7e46-43eb-9425-fa130f537f84) | 95.4% | 52.5% | 42.9 |
| [Rabeprazole](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1eb38279-0237-4967-be7a-c53a826c1138) | 84.0% | 12.0% | 72.0 |

The placebo arms span 40.5 percentage points. The active arms span 21.4.

Sourcing a placebo rate cannot solve what is fundamentally a cross-trial comparability problem.

Choosing any common placebo floor preserves the ordering of the raw active rates. Choosing trial-specific absolute differences reverses the observed order. Other effect measures can yield another interpretation.

`rag-queries/curation/ppi-ee-placebo-review.md:59–77` contains evidence of this contradiction, while the normative rule remains unchanged.

The PPI gate correctly withholds scoped scores today. Any future attempt to clear it merely by choosing a sourced floor would be scientifically inadequate.

## A4. Invalid anchors can manufacture neutral scores

`api/eligibility.py:262–295`:

| Configuration defect | Actual behavior |
|---|---|
| Missing A1c anchors | Returns 5.0 |
| Equal anchors | Returns 5.0 |
| Reversed anchors | Rewards smaller effects |
| Unknown transform | Returns `None`, followed by a server arithmetic exception |

I reproduced all four.

With the A1c anchor removed, every otherwise eligible drug receives neutral efficacy and saxagliptin becomes the winner at 6.7.

`rag-queries/test_indication_gate.py:661–662` explicitly tests for the neutral fallback.

The provisional-anchor flag is manually asserted. The implementation does not independently validate the scientific rule it claims to enforce.

The shipped valid transforms are bounded and weakly monotonic. Clipping and rounding destroy strict ordering, and malformed configurations can reverse it.

---

# V. L3 and double counting

## L1. L3 is simultaneously decorative and decision-critical

In the diabetes class, all 28 profiles contain:

- A1c reduction
- Weight effect
- Cardiovascular benefit
- Renal benefit
- GI tolerability
- DDI risk
- Hypoglycemia risk

The live calculation ignores most of these.

The safety scorer does not consume diabetes-specific hypoglycemia risk, cardiovascular benefit, renal benefit or GI tolerability.

Empagliflozin has `hypoglycemia_risk: 3` at `api/drugs.json:3605`. It still receives 10/10 safety under the baseline query.

Meanwhile, a single L3 DDI score can change the winner.

At age 70, the baseline scoped query produced:

| Drug | Overall |
|---|---:|
| Sitagliptin | 6.4 |
| Empagliflozin | 6.3 |

I changed only empagliflozin's `ddi_risk` from 2 to 1.

Empagliflozin became the winner at 6.5.

Thus a one-category disagreement between two L3 curators can reverse a recommendation.

The existing limitations disclosure does nothing to quantify that instability.

## L2. The extraction algorithm can misinterpret ordinary English as interaction evidence

`rag-queries/extract_l3.py:732–738` contains the following diabetes DDI keywords:

```python
["drug interaction", "interaction", "renal clearance",
 "tubular secretion", "contrast"]
```

I executed `_score_risk()` with the production keyword arguments.

| Synthetic finding | DDI risk |
|---|---:|
| “Empagliflozin significantly reduced HbA1c.” | 1 |
| “In contrast to placebo, empagliflozin reduced HbA1c significantly.” | **3** |

The second sentence contains `"contrast"` and an intensifier matching `"significant"`.

It contains no drug interaction whatsoever.

The scorer at `extract_l3.py:1342–1373` nevertheless produces maximum interaction risk.

The default merge locks at `rag-queries/merge_l3.py:110–119` limit automatic overwriting of adjudicated values. They do not establish that existing values were originally free of such errors, or protect every new empty field.

I have not confirmed that this exact sentence caused any shipped score.

## L3. The same DDI evidence is literally counted twice

This is stronger than the general causal-dependence objection in `limitations.md:34`.

For an older patient receiving a PPI:

- `api/server.py:337–341` penalizes `l3.ddi_risk` in safety.
- `api/server.py:400–405` penalizes the identical field in PK.

I changed only omeprazole's DDI risk from 3 to 1 for a 70-year-old.

| DDI risk | Safety | PK |
|---:|---:|---:|
| 3 | 7.5 | 1.5 |
| 1 | 9.5 | 3.5 |

One changed fact moves the balanced overall score by **1.0 full point**.

The same implementation also penalizes sucralfate's renal aluminum accumulation in both safety and PK at lines 366–371 and 458–464.

The project has no demonstrated calibration establishing that these repeated penalties represent distinct independently valued consequences.

## L4. The apparent mechanistic score depends on wording

`api/server.py:475–491` searches the selectivity string for a short list of substrings.

Meloxicam's profile says:

- `mechanism`: `"COX-2 preferential inhibition"`
- `selectivity`: `"COX-2 > COX-1 (~10x)"`

`api/drugs.json:2445–2446`.

For inflammatory pain, the current score is **3**.

Replacing the selectivity text with the already stored mechanism wording produces **7**.

For diclofenac, the analogous change moves the score from 5 to 9.

No pharmacological evidence changed. The representation changed.

That is incompatible with a claim of standardized molecular quantification.

---

# VI. Validation does not establish the claimed credibility

## V1. Guideline concordance counts silence as agreement

I could not reproduce the stated 84–90% overall guideline concordance figure from the validation documents. The documents contain several different metrics and denominators.

The most objectionable example is `validation/V1b-nsaid-guideline-concordance.md:114–121`.

It awards agreement for the following:

| Feature | Guideline evidence recorded by DQF | Verdict awarded |
|---|---|---|
| Ibuprofen ASIC1a | Not mentioned | Match |
| Diclofenac P2X3 | Not mentioned | Match |
| Celecoxib selectivity | Recognized | Match |
| Paracetamol AM404 | Not discussed mechanistically | Match |

The resulting score is **4/4**.

Three observations have no external validation target. They cannot be counted as positive concordance.

The report then includes all four in its headline **15/16 = 94%** at lines 137–143.

Removing the three unassessable observations leaves at most 12/13 on the remaining scoring convention. That recalculation still does not establish the validity of the remaining comparisons.

The problem is the definition of success.

A framework that introduces additional unsupported findings can increase its reported concordance by counting guideline silence as approval.

### Additional failure — the validated NSAID hierarchy disagrees with the shipped engine

The same report at lines 103–108 describes celecoxib as lowest GI risk and diclofenac as highest.

The shipped data contains:

| Drug | Current GI risk |
|---|---:|
| Celecoxib | 3 |
| Ibuprofen | 3 |
| Diclofenac | 2 |
| Paracetamol | 2 |

`api/drugs.json:38,144,257,363`.

For inflammatory pain with high GI risk, the application gives diclofenac safety 8.0 and celecoxib safety 7.0.

The supposedly validated ordering has reversed.

## V1c. The statin validation reports distinctions the engine cannot make

`validation/V1c-statin-guideline-concordance.md:135–165` reports perfect myopathy ordering and 20/20 overall concordance.

Every one of the six current statins has `myopathy_risk: 3`.

See `api/drugs.json:468,565,660,754,839,921`.

Pravastatin's own record states `"lowest myopathy risk"` at line 758 while carrying the maximum numerical risk.

The engine generates the same myopathy warning for all six statins.

A historical narrative comparison cannot validate a subsequently changed data representation that no longer contains the claimed ordering.

## V2. The formulary benchmark is nearly trivial and selectively aggregated

`validation/V2-formulary-tier-comparison.md:91–99` predicts Tier 1 for every conventional NSAID in the benchmark and OTC for paracetamol.

A rule using generic availability and OTC status can reproduce that result without L1, L2, L3 or clinical outcome data.

The statin section is worse.

Line 73 shows pitavastatin receiving Tier 1 placement from Express Scripts and CVS Caremark. Line 134 aggregates its actual status into `"NF/Tier 2-3"` and counts the prediction as correct.

The resulting 10/10 headline at line 209 is a drug-level consensus score that conceals payer-level discordance.

There is no demonstrated incremental performance over a cheap baseline.

## Holdout validation. At least one result is explicitly circular

`validation/statin-holdout-results.md:116` records the following for the held-out pitavastatin profile.

- Prediction: approximately 22% RRR per mmol/L.
- Actual: approximately 22% RRR, **assumed**.
- Verdict: consistent.

The held-out answer was generated from the same class relationship being tested.

That observation provides no independent evidence of generalization.

A second problem appears in the rosuvastatin holdout at line 38.

The reported training half-life range is 2–19 hours. Rosuvastatin's actual half-life is about 19 hours, described as the longest and counted as a successful prediction at the range edge.

The other four statins in the present database have half-lives of 14, 3, 1.5 and 12 hours.

The reported upper training bound includes the held-out extreme. The report needs to identify the independent training observation that supplied 19 hours.

### The NSAID holdout also weakens its own falsifiability

`methodology/validation-protocol.md:26–55` declares unique-target misses informative and predicts paracetamol's deliberate failure in advance.

`validation/holdout-results.md:271–305` subsequently counts the absence of all predicted paracetamol L3 features as a successful framework outcome.

That may demonstrate a useful class-boundary illustration. It does not estimate prospective predictive accuracy.

The distinction matters because `CONCLUSION.md:62` proposes future L1/L2 prediction of L3/L4.

**Git-history limitation:** The original profiles and validation reports entered Git together in `556acdb`. I found no independently frozen pre-validation predictions. I cannot prove intentional guideline leakage, but the repository cannot establish blinding or prospective independence.

## V3. The proposed independent validation would test the wrong system

I replayed the exact query objects for all 12 scenarios in `validation/v3-scenarios.json`.

**Every scenario returned legacy status `objective_required`.**

None tests the current A1c ranking. None measures the current PPI refusal behavior.

Five scenarios have changed overall scores since the frozen instrument.

| Scenario | Material difference |
|---|---|
| S01 | Two candidate scores changed |
| S02 | Former sole winner now shares the displayed top score |
| S06 | Pravastatin replaced by pitavastatin |
| S08 | A former tie changed |
| S11 | Edoxaban replaced by apixaban, all four scores changed |

For S11, `validation/v3-scenarios.json:1052–1056` freezes edoxaban at 7.7 and apixaban at 7.5.

The current engine returns apixaban 7.0 and edoxaban 6.2.

### S09 guarantees top-choice agreement

`validation/v3-scenarios.json:859–863` assigns all five candidates an identical overall score of 6.2.

`validation/v3_agreement.py:154–160` counts any member of the top tie as a top-choice match.

I passed opposite candidate rankings through the metric implementation.

| Synthetic rater ordering | Top-1 agreement | Top-3 Jaccard | Spearman |
|---|---:|---:|---:|
| Original candidate order | True | 1.0 | NaN |
| Reverse candidate order | True | 0.2 | NaN |

The aggregate drops NaN values at lines 285–287 while retaining the guaranteed top-choice successes.

Thus a scenario with zero engine discrimination improves the top-choice metric while disappearing from the correlation denominator.

### The precision justification is unsupported

`methodology/v3-inter-rater-protocol.md:49–55` claims that 12 scenarios provide a Fisher-z-based 95% interval of approximately ±0.15–0.20.

For an ordinary correlation of 0.7 with 12 independent observations, the conventional Fisher calculation yields approximately **0.21–0.91**.

The proposed statistic is actually a mean of scenario-specific correlations involving small, overlapping candidate sets. Its precision needs a separate sampling argument. The document provides none.

Finally, V3 asks pharmacists to rank drugs. It does not ask independent curators to reconstruct L3 profiles from the same evidence.

Even a successful V3 would leave the central L3 reproducibility question unanswered.

## V4. The edge-case audit contains a reversed physiological fact

`validation/V4-edge-case-audit.md:128` states that rosuvastatin has approximately 90% renal excretion and therefore receives a three-point PK penalty in severe CKD.

The [CRESTOR prescribing information, §12.3](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=325a5d0e-9a72-4015-9fcd-1655fb504cee) describes approximately 90% excretion in **feces**.

The current JSON contains renal excretion of 10% at `api/drugs.json:552`.

I replayed V4's severe-renal-impairment statin scenario. Rosuvastatin received PK **5.0**, without the claimed three-point clearance penalty.

The audit's conclusion that PK compensates for the safety scorer's omission rests on an incorrect premise.

---

# VII. Engineering and test-suite failures

## T1. Several tests prove narrower properties than their names imply

| Test | What survives the test |
|---|---|
| `test_indication_gate.py:127–135` | An objective mismatch excludes before contraindications are evaluated. The test still claims objective-independent contraindication handling. |
| `:138–146` | An injected unknown rule passes the test even when every real missing safety field passes the gate. |
| `:260–274` | Removing a PPI evidence record causes unranking, but the test does not distinguish the missing-evidence reason from other existing refusal reasons. |
| `:368–377` | Legacy recommendation-bearing regimen fields survive because the test searches only the summary. |
| `:495–519` | Artificial unknown safety works, while actually missing coverage is explicitly exempted. |
| `:522–527` | The shared-path test calls `hard_gate()` directly and never compares the two complete query responses. |
| `:620–632` | Live A1c ranking tests membership and baseline, without checking source, dose, uncertainty or clinical applicability. |
| `:661–662` | Neutral imputation under missing anchors is deliberately accepted. |

The strongest evidence of inadequate coverage remains the successful source-removal mutation against all 46 gate tests.

## T2. Trial-inventory warnings cannot prevent an incorrect import

`rag-queries/curation/prose-reader-design.md:499–506` requires discrepant trial inventories to move to review.

The shipped implementation explicitly leaves the inventory advisory at `classify_a1c.py:885–894`.

The committed proposal has:

- Dapagliflozin: two stated trials, one found, `disagree`.
- Saxagliptin: two stated trials, one found, `disagree`.

See `a1c-proposal.json:1760–1767,1841–1848`.

Both remain proposed.

`apply_a1c.py:102–106,125–131` iterates every proposed drug without consulting the inventory.

The current manually curated caveats address these particular records. The executable workflow has no durable means of preserving that adjudication.

## T3. Reapplying proposals destroys curated evidence

I compared the in-memory output of `apply_a1c.record()` against the shipped records.

Reapplication would:

- Replace saxagliptin's manually chosen SPL and 5 mg arm.
- Replace dapagliflozin's NDA-holder SPL with a different manufacturer record.
- Remove structured uncertainty from saxagliptin, ertugliflozin and dapagliflozin.
- Remove their curated caveats.

The builder at `apply_a1c.py:47–81` constructs a replacement object. It has no field-level preservation or explicit adjudication model.

The script's backups offer recovery after corruption. They do not prevent scientific regression.

## T4. The evidence-graded fingerprint is absent from the API data model

`methodology/evidence-hierarchy.md:3` promises an evidence level for every datum.

`methodology/framework-ontology.md:131` repeats the claim.

I searched all 95 loaded drug objects for `evidence_level` fields. **Zero contained one.**

The ontology at line 95 explains that original evidence flags are stripped at merge time.

That admission makes the inconsistency explicit.

A downstream consumer cannot distinguish a replicated clinical estimate, a single-study estimate, a class extrapolation and a curator-assigned fallback through the advertised evidence hierarchy.

The legacy evidence store contains **77 records marked `legacy_unsourced`**. The legacy scorer still consumes the originating profile values.

The hierarchy is documentation without an enforced computational role.

## T5. Catalogue disposition is complete today, but the runtime invariant is unenforced

I verified the shipped partition.

- 95 unique catalogue IDs.
- 14 mapped.
- 81 unsupported.
- No overlap or missing IDs.

I could not break the current static partition.

However, substituting a new drug ID in memory caused `evaluate()` to return `objective_mismatch`, despite that ID appearing in neither disposition collection.

`api/eligibility.py:107–112,151–154` treats missing mappings and deliberately unsupported drugs identically. `is_unsupported()` is not consulted by `evaluate()`.

The test at `test_indication_gate.py:78–100` checks completeness outside runtime.

A partial data deployment can therefore hide a missing disposition behind an apparently legitimate exclusion.

A related clinical presentation failure already exists. Metformin's A1c exclusion is displayed as `"objective_mismatch"` even though the actual reason is unsupported evidence coverage. A reader can interpret that as metformin being inappropriate for glycemic control.

---

# VIII. Minor defects that expose larger architectural problems

### The A1c horizon renders incorrectly

`api/query-tool.html:1285` interpolates `ev.horizon_weeks` directly.

A1c defines the horizon as an object containing minimum and maximum values.

The resulting JavaScript string is:

```text
at [object Object] weeks
```

### The UI hides the evidence contract's most consequential qualifiers

`api/server.py:816–822` omits baseline, dose, source, anchor and uncertainty information from the objective metadata response.

`api/query-tool.html:1505–1525` displays generic dimension descriptions instead of the attached trial evidence.

A user sees “L4 Clinical Efficacy” without seeing the dose, selected population or uncertainty that created the efficacy score.

### The class filter omits three entire classes

`api/query-tool.html:1042–1051` exposes seven class checkboxes.

Diabetes, Antihypertensive and Anticoagulant are missing.

The backend contains all ten classes. The only currently rankable objective belongs to one of the missing classes.

### The objective-scoped mechanism score is decorative

`api/server.py:827–843` gives every diabetes drug a mechanism score of 5.0.

The function does not inspect any diabetes binding target.

The UI nevertheless describes that number as a target-engagement and selectivity assessment at `query-tool.html:1507–1509`.

A fabricated constant is being presented as measured pharmacology.

---

# IX. Which claims survived the attack?

| Claimed invariant | Verdict |
|---|---|
| No neutral-score imputation | **Broken.** Missing anchors, unsupported mechanism and legacy efficacy all produce neutral scores. |
| No cross-endpoint fallback | **Partially survives.** Removing scoped evidence correctly withholds the candidate. Wrongly typed evidence passes, and I reproduced cross-endpoint classifier contamination. |
| Unknown safety withholds ranking | **Broken using shipped records.** |
| Every drug has an explicit disposition | **Currently true.** Enforced by a test, insufficiently enforced during runtime. |
| Correctly configured transforms are monotonic | **True, weakly.** Rounding and clipping create ties. |
| PPI scoped ranking remains disabled | **True.** The default legacy route still produces scores and regimen advice. |
| Current audited A1c point estimates correspond to selected label arms | **Survived the checks performed.** Comparative validity remains unestablished. |
| L3 has downstream decision impact | **True.** Its impact can be substantial and inadequately justified. |

---

# X. What I suspect but could not establish

These are concerns requiring additional evidence. I would not present them as proven misconduct or factual errors.

1. **Systematic fabrication of legacy confidence intervals.** The repeated intervals and class-patterned NNTs at `api/drugs.json:514–517,877–880` warrant investigation. I did not establish their original generation process.

2. **Deliberate validation leakage.** The historical sequence and circular holdout examples prevent a credible independence claim. I could not establish what the original author knew during each extraction.

3. **The prevalence of erroneous L3 extraction in the shipped catalogue.** I demonstrated an extraction failure and sensitivity to L3 changes. A full PMID-by-PMID reconstruction would be needed to estimate the actual error rate.

4. **Intentional selection of favorable A1c trials.** The importer structurally favors larger effects. I found insufficient evidence to conclude that the current manually curated records were deliberately cherry-picked.

5. **Actual patient harm.** The medication-error pathways are concrete. I did not investigate deployments, clinical use or adverse events.

## Verification boundary

I inspected the requested methodology, application, evidence and curation files, the validation reports, test suites and Git history. I exercised the actual scoring functions and query handlers, replayed all 12 V3 scenarios, and checked selected primary-source label tables.

The anticoagulant and caption suites passed directly. The normal asynchronous runner stalled in this Windows environment. I ran the remaining assertions using an in-memory synchronous coroutine driver, including the 46 gate tests, 10 typed-evidence tests and eight merge-lock tests. This verifies handler behavior and assertions, without establishing HTTP transport behavior.

I did not exhaustively verify every field of all 95 drugs, every archived abstract, every cited guideline or every payer formulary. I did not perform browser-based interaction testing, independent pharmacist assessment or prospective clinical validation.

No repository files were edited.

---

# XI. What would have to change before I would reconsider rejection?

In priority order:

1. **Withdraw patient-specific best-option recommendations.** The reproduced renal, pregnancy and lactation failures justify immediate suspension of this output.
2. **Correct the anticoagulant dosing records** and introduce indication-, formulation- and population-specific regimen objects.
3. **Make evidence eligibility executable.** Require explicit approved status, outcome identity, signed effect, source identity, dose, population and uncertainty classification. Reject malformed values and configurations.
4. **Retire the legacy ranking route.** Preserve descriptive exploration through an explicitly unsorted profile interface.
5. **Separate extraction from adjudication.** Store immutable trial-arm observations and explicit curator decisions. Regenerating proposals must preserve reviewed decisions and provenance.
6. **Establish a clinically justified comparison methodology.** Quantify uncertainty, treatment-effect comparability, sensitivity to weights and anchor changes, and abstention thresholds.
7. **Repeat validation against a frozen release.** Use independently defined targets, genuinely withheld evidence, meaningful baseline comparators, blinded raters, and separate measurement of extraction reproducibility.
8. **Rewrite the thesis to match the product.** Every published numerical claim needs a traceable route from original evidence to its displayed interpretation.

## Final judgment

The four-level ontology remains a reasonable way to organize pharmacological knowledge. I found no fatal objection to maintaining such a structured reference database in code.

The fatal mistake is treating the existence of that structure as evidence that the resulting numerical comparisons are clinically meaningful.

The clearest demonstration is the severe-renal-impairment experiment. The framework retrieves a genuine efficacy measurement from an identifiable FDA label, ignores a prescribing restriction in that same label, awards maximum safety, and chooses the winner using catalogue order.

**That is a failure of scientific validity, clinical safety and the project's central evidence contract in a single ordinary request.**
