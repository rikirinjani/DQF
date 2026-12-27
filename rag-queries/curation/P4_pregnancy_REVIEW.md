# Pregnancy cells awaiting approval: label read-through (2026-12-27)

Nothing here is applied. Source: the harvested key sentences in `label_safety_raw.json` (18 cells) and
`label_safety_seven_raw.json` (5 PPI cells), **not the full labels**. Judgements are Claude's and need a
pharmacist's check.

## Hyphen defect: fixed in the working tree (not committed)

The pushed P4 pattern missed "well-controlled". With that fixed, nifedipine, felodipine, bisoprolol,
furosemide and methyldopa return to "insufficient human data" and stay withheld, so the batch now has
**13 cells: 12 drugs would become ranked, indapamide withheld**. Where a label says both "no adequate
studies" and "only if benefit justifies", the first still wins. That order is a rule decision, still open.
omeprazole and esomeprazole (PPI batch) also read as insufficient under the fixed rule.

## Do not apply as proposed

| Drug | Proposed | The label also says |
|---|---|---|
| glimepiride | use if clearly needed | "should be discontinued at least two weeks before expected delivery" (neonatal hypoglycaemia). The value drops a third-trimester restriction. |
| pantoprazole (PPI batch) | use if clearly needed | "Advise pregnant women of the potential risk of fetal harm"; highlights: "Based on animal data, may cause fetal harm". |

Why pantoprazole slips through: rule P3 matches only "may/can cause fetal harm". The section 8.1 wording
here is "potential risk of fetal harm", and the sentence that would match sits in `pregnancy_any`, which the
classifier reads only when there is no `pregnancy` section.

## Disputed

**indapamide** (proposed: insufficient human data, so it becomes WITHHELD). The label says "no adequate and
well controlled studies" and also "should be used during pregnancy only if clearly needed". It is now treated
the same as the five drugs above. It also notes possible fetal or neonatal jaundice and thrombocytopenia.

## Ranks, with something the pharmacist should know

- **terazosin** (C): "not recommended during pregnancy unless the potential benefit justifies the potential risk".
- **propranolol** (C): growth retardation, small placentas and congenital abnormalities reported in neonates.
- **hydralazine** (C): teratogenic in mice, possibly rabbits.

## No conflict found (only sentences matching a risk-word filter were read, cut at 330 characters)

acarbose (B), clonidine, diltiazem, insulin aspart, insulin degludec, insulin lispro, liraglutide, verapamil.
PPI batch: lansoprazole, and rabeprazole (becomes WITHHELD; its label says there are no available human
data). The committed `label_sourcing_seven_mapped.json` is stale: it still proposes "insufficient human data"
for all five PPIs from the old rule.

Liraglutide and diltiazem report animal embryo-fetal findings. For clonidine, diltiazem and the
three insulins, "use if clearly needed" is DQF's wording for "no restriction found" (P5), not a label quote.
