# Pregnancy cells awaiting approval: label read-through (2026-12-27)

Nothing here is applied except the cells under "Settled". Source: the harvested key sentences in `label_safety_raw.json` (18 cells) and
`label_safety_seven_raw.json` (5 PPI cells), **not the full labels**. Judgements are Claude's and need a
pharmacist's check.

## Rule order: Option B (user decision 2026-12-28)

An explicit "use only if the benefit justifies" instruction now outranks the stock sentence "There are no
adequate and well-controlled studies in pregnant women", and nothing else. nifedipine, bisoprolol,
furosemide, methyldopa and indapamide are proposed as "use if clearly needed". dulaglutide and exenatide
keep "insufficient human data" from their risk summaries; felodipine keeps it too (no such instruction).
The classifier proposes **16 cells, all WITHHELD -> RANKED** (15 now that glimepiride is settled, below); indapamide's stored value no longer changes.
omeprazole and esomeprazole (PPI batch) still read as insufficient.

## Settled 2026-12-28 (user-approved, applied)

glimepiride and glipizide: "caution - discontinue before delivery (label)". pantoprazole and lansoprazole: "advise of
potential fetal harm (label)". glyburide: "not recommended (label)". Evidence, measurements and limits are in
`pregnancy_advice_values_APPROVED.json`. glimepiride has left the pending batch: **15 cells remain.**

## Ranks, with something the pharmacist should know

- **terazosin** (C): "not recommended during pregnancy unless the potential benefit justifies the potential risk".
- **propranolol** (C): growth retardation, small placentas and congenital abnormalities reported in neonates.
- **hydralazine** (C): teratogenic in mice, possibly rabbits.

## No conflict found (only sentences matching a risk-word filter were read, cut at 330 characters)

acarbose (B), bisoprolol, clonidine, diltiazem, furosemide, insulin aspart, insulin degludec, insulin lispro,
liraglutide, methyldopa, nifedipine, verapamil. (nifedipine reports animal embryo-fetal findings.)

`label_sourcing_seven_mapped.json` should NOT be regenerated (an earlier version of this sheet called it stale). It is a
hand-reviewed decision record: it already HOLDS all five PPIs because the classifier's value is not supported by
their labels. (pantoprazole and lansoprazole have since been settled, above.) The current classifier still gives omeprazole and esomeprazole "insufficient human data"; do not apply
that, because their labels do carry human data. rabeprazole's "insufficient human data" is supported (its label says no
human data are available) and is already pending in `label_sourcing_pregnancy_ondisk7_PROPOSED.json`.

Liraglutide and diltiazem report animal embryo-fetal findings. For clonidine, diltiazem and the
three insulins, "use if clearly needed" is DQF's wording for "no restriction found" (P5), not a label quote.
