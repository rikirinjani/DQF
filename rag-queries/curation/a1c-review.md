# P2-5 Diabetes A1c — PROPOSED, needs your decision

Source: DailyMed section 14, a1c_raw.json (fetched 2026-12-23 on the Mac mini).
Contract D2: placebo-adjusted change from baseline, ~24-26 weeks, monotherapy, absolute percentage points.

**Nothing in `api/drugs.json` or `api/evidence.json` has been changed.**

- proposed: 2
- need your call: 10
- no contract value available: 16

## 1. Proposed (clean contract match)

| drug | stored | proposed | weeks | dose arm | label quote |
|---|---|---|---|---|---|
| alogliptin | 0.6 | **0.6** | 26 | NESINA 25 mg | `-0.6p<0.01 compared to placebo (-0.8, -0.3)` |
| pioglitazone | 0.9 | **1.6** | 26 | ACTOS 45 mg Once Daily | `-1.6 (-2.2, -1.0)` |

Both are placebo-adjusted, monotherapy, single duration inside 24–26 weeks, with the value readable in its own cell.

### The dose question (D5, open)

D2 fixes the comparator, horizon and unit but says nothing about dose. Where a label reports several dose arms I took the **highest approved dose** — provisional. Pioglitazone moves 0.9 → 1.6 purely because 45 mg is the top arm; at 15 mg and 30 mg the label says 1.0. Alogliptin has one arm, so it is unaffected.

## 2. Need your call

Each has a real A1c-versus-placebo table that one of the contract tests could not settle mechanically — most often a table covering two durations at once (e.g. "18- and 24-Week Studies"), where flattening the SPL loses which column belongs to which study. The quotes are in `a1c-proposal.json` under `needs_review`.

- **canagliflozin** (stored 0.8) — 1 candidate rows, durations seen: none stated
- **dapagliflozin** (stored 0.7) — 16 candidate rows, durations seen: none stated
- **dulaglutide** (stored 1.2) — 18 candidate rows, durations seen: [26, 52]
- **empagliflozin** (stored 0.8) — 14 candidate rows, durations seen: [26, 52]
- **exenatide** (stored 0.9) — 4 candidate rows, durations seen: [4, 16, 24, 30]
- **linagliptin** (stored 0.6) — 14 candidate rows, durations seen: [24]
- **saxagliptin** (stored 0.6) — 8 candidate rows, durations seen: [12]
- **semaglutide** (stored 1.5) — 1 candidate rows, durations seen: none stated
- **sitagliptin** (stored 0.6) — 17 candidate rows, durations seen: [2, 18, 24]
- **tirzepatide** (stored 2.1) — 6 candidate rows, durations seen: [22, 30, 40]

## 3. No contract value from a US label

| drug | why |
|---|---|
| acarbose | no A1c-vs-placebo row in section 14 (656769ee-e292-4950-83df-a38e6b1a9d6e) |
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
| metformin | no A1c-vs-placebo row in section 14 (48846f1d-54df-479f-9f24-4c9adb1f8829) |
| pramlintide | no A1c-vs-placebo row in section 14 (4aea30ff-eb0d-45c1-b114-3127966328ff) |
| repaglinide | no A1c-vs-placebo row in section 14 (6ae28683-28cc-408e-90f9-6a3dddfc668d) |
| rosiglitazone | no A1c-vs-placebo row in section 14 (ef14122b-7fff-45fa-b13b-0ea9e48bd57d) |
| vildagliptin | EMA SmPC only (Galvus) |

The insulins, metformin, the sulfonylureas, repaglinide, acarbose and rosiglitazone are not missing by accident: their labels are either pre-dating the modern section 14 table format or report active-controlled rather than placebo-controlled monotherapy. A placebo-adjusted A1c fall is not something those labels state.

## 4. What this means for the objective

A1c as the second objective would currently rank **2 of 28** diabetes drugs and leave the rest `eligible_unranked` — the same shape the PPIs are in. Resolving section 2 would lift it to about 12. Section 3 cannot be fixed from labels at all; those need trial sources, which is the PubMed RAG batch still waiting on the Kaggle secrets.
