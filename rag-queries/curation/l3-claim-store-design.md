# L3 claim store — design

> **Status: PROPOSED (2026-12-25). Nothing is wired to `api/`. No data changed.**
> Files: `l3_claim_schema.json`, `l3_claims_sample.json`, `validate_l3_claims.py`.
> Validator: PASS. Negative control rejects 12 of today's 39 real `off_targets`.

## What this is

A schema for L3 that stores one record per **claim** instead of one field per drug.
It is a re-merge, not a rebuild. The pipeline (`extract_l3.py`, `merge_l3.py`), the
PMID pools and the relevance gate already exist, and
`rag-queries/curation/anticoagulant_adjudication.json` already does per-cell
provenance with PMIDs and label overrides. What is missing everywhere else is
per-claim provenance, a controlled vocabulary, and a way to say "studied, found
no effect".

## How much L3 content actually exists

**Sampled one profile per class — the picture is mixed, not uniform.**

| class | sampled | what its §L3 holds |
|---|---|---|
| analgesics (`profiles/`) | all 4 | genuine mechanism: compartment tables, durations, tissue ratios |
| GI | omeprazole | genuine mechanism: intragastric pH holding time, pump recovery t½ ~27 h, relative potency |
| statins | atorvastatin | genuine dose-response: LDL reduction by dose with HMGCR occupancy duration |
| anticoagulants | apixaban | a 1–3 score table, but with **per-cell basis**: PMIDs and label-table overrides from an adjudication record |
| antihypertensives | amlodipine | a 1–3 score table, basis "auto-extracted … (evidence pool 26 PMIDs, relevance gate pass)" |
| diabetes | empagliflozin | a 1–3 score table, basis "auto-extracted … (evidence pool 25 PMIDs, relevance gate pass)" |

So real systems-response content exists for the analgesics, GI and statins.
Diabetes and antihypertensives have score tables whose provenance is a pooled
PMID list. Anticoagulants sit in between and are the model to copy.

**This is a 6-of-6 sample, one drug per class — not a census.** An earlier draft
of this document claimed "91 of 95 drugs have no L3 content" on the strength of
empagliflozin alone. That was wrong and is retracted. Counting it properly
across all 95 is the first task if this design is taken up.

## Design decisions

### 1. A claim, not a column

    (drug | metabolite) --predicate--> (object) [in tissue] => consequence

with `direction`, `magnitude`, `species`, `concentration_context`. One drug field
cannot carry a tissue, a direction and a source at once; `cox_inhibition:
"Balanced COX-1/COX-2"` throws all three away.

### 2. `no_effect_on` is a predicate

`profiles/ibuprofen.md` states "**No effect on** lipoxygenase pathway (unlike
some NSAIDs)". That is a *differentiating* fact, and today's schema cannot hold
it: an absent key means "not studied" and "studied, no effect" identically. For a
comparison tool that ambiguity is the dangerous one. `direction: none` is
required with it, and the derived view counts `studied_negatives` separately.

### 3. `engages` for a bare keyword hit

A keyword match establishes that a target was mentioned, not which way the drug
moves it. `engages` + `direction: unknown` says exactly that. Writing `inhibits`
from a keyword hit invents pharmacology — which is how `Wasabi` became an
ibuprofen off-target.

### 4. Four source states, because retrieval is not support

`extract_l3.py:37` caps retrieved text at 512 characters, so a PMID retrieved for
a query is not a PMID supporting a claim.

| status | meaning |
|---|---|
| `verbatim_sourced` | a PMID **and** a verbatim quote from an archived record |
| `retrieved_unverified` | the PMID is in this repo's retrieval output, but no quote ties it to *this* claim |
| `cited_not_in_repo` | a PMID is cited in prose with no retrieval record here |
| `unsourced` | a prose claim with no PMID at all |

Not hypothetical. PMID **28949138** is cited in `profiles/ibuprofen.md` for the
ASIC1a claim. Both ASIC1a files in `rag-queries/l3_output/ibuprofen/` hold
`result: {"error": …}` — the retrieval **errored**; it did not return nothing.
The PMID appears in `CONCLUSION.md`, `methodology/evidence-hierarchy.md`,
`profiles/ibuprofen.md` and `rag-queries/README.md`, in no retrieval record, and
not in `rag-queries/raw/`. So the status is `cited_not_in_repo`.

Measured over the 11 sample claims: **0 are `verbatim_sourced`**. Nine
`unsourced`, one `cited_not_in_repo`, one `retrieved_unverified`. That count is a
result, not a defect of the schema — it is what L3 provenance is once each claim
carries its own.

### 5. `origin` separates expert curation from a stale run

`merge_l3.py:160` keeps the existing value when the pipeline returns null —
deliberate and correct, with locked dims where the expert value wins verbatim.
But the merge cannot tell an expert value from *an earlier pipeline run's*
output, because once merged they are the same bytes. Ibuprofen's `off_targets`
shows it: the current run returns `[]`, the pre-eutils backup holds
`['Trpv1','Wasabi']`, and `drugs.json` carries them under the current run's
PMIDs. `origin: pipeline_superseded` names that state.

### 6. Chains are edges, never copies

`limitations.md` §6 admits L1→L3→L4 double-counts when presented as four
dimensions. A chain therefore holds **references** — `{level, drug_id, key}` or
`{level: l3, claim_id}` — and never the referenced values. The validator resolves
every `key` against `api/drugs.json` and fails on a dangling edge; the first
draft of this file invented `cox2_selectivity`, `gi_risk` and `cv_risk`, where
the real keys are `selectivity`, `nnh_gi` and `nnh_cv`.

### 7. No new score transform

`scoring-anchors.md` makes anchors the user's decision. The derived view is
**counts by direction, source status and origin**, plus `entity_refs_unresolved`
and `studied_negatives`. Never a 1–3 number. A field that today reads `3` would
read "5 decrease, 1 studied negative, 0 verbatim sourced" — less convenient, more
honest.

### 8. No ontology ID written from memory

Every `ontology_id` in the sample is `null` with `resolved: false`. Intended
vocabularies: IUPHAR/BPS (targets), Reactome or GO (pathways), UBERON (tissues),
ChEBI (compounds). The validator checks a label's *form*; it asserts no ID that
was never looked up. Resolving them is its own task.

## What the validator rejects

Against today's real `api/drugs.json`: **12 of 39** distinct `off_targets` fail,
in five kinds.

| kind | examples |
|---|---|
| a causal chain in a label | `PGI2 suppression → CV risk paradox`, `AM404 → TRPV1 desensitization` |
| direction welded onto the name | `ASIC1a blockade`, `TRPA1 inhibition` |
| not a target | `Platelet`, `Histamine`, `Purinergic`, `Prostanoid`, `Thromboxane`, `Ppar` |
| an editorial aside | `P2X3 blockade (unique visceral pain)` |
| a nickname | `Wasabi` — TRPA1, and `trpa1` is a *separate* token at `extract_l3.py:1015` |

A single-token parenthetical such as `(PGI2)` is an abbreviation gloss and is
allowed; the rule was narrowed after it flagged a legitimate label in the sample.

**The rules are a blocklist, not a vocabulary.** `NOT_A_TARGET` was written from
labels already seen in this repo, so it cannot reject a bad label it has not met.
The validator therefore prints all 27 accepted labels as well — among them `COX`,
a family rather than a single target, which passes. Replacing the blocklist with
resolution against IUPHAR/BPS is the real fix.

## Open questions — user decisions, not mine

1. **Are the outcome-typed dims misfiled?** `a1c_reduction`,
   `cv_outcome_benefit`, `renal_benefit`, `gi_tolerability`, `hypoglycemia_risk`,
   `weight_effect` name clinical-outcome quantities, which
   `framework-ontology.md` places at L4. But five of those six are in
   `merge_l3.py`'s `DEFAULT_LOCKED_FIELDS` as N6.1–N6.4 **adjudicated L3 dims** —
   humans deliberately curated them at L3. The schema records them neutrally as
   `outcome_typed_dims` and takes no position. Moving them is a decision with a
   migration behind it.
2. **What happens to the 1–3 scores?** They are **not** confined to a legacy
   path. `_query_scoped` — the objective-scoped, eligibility-gated handler at
   `api/server.py:846` — calls `_compute_safety` (line 895) and `_compute_pk`,
   and `_compute_safety` reads `l3_systems.renal_risk` at line 259. Only
   `api/eligibility.py`, the eligibility *gate*, is free of L3. So retiring the
   scores touches the gated path too, and the renal defect below is in the path
   the project considers its good one.
3. **Does `_evidence.pmids` stay block-level?** Keeping it alongside per-claim
   sources means two provenance systems that can disagree.

## Related defect found while checking question 2

`_compute_safety` applies no renal penalty for any of the 28 diabetes drugs,
because none carries `l3_systems.renal_risk` and `_num(None)` is 0. Separately,
`api/server.py:395` penalises renal clearance only when `renal_excretion_pct > 50`
— strictly greater — and nine drugs store exactly `50`: meloxicam,
chlorthalidone, olmesartan, bisoprolol, clonidine, ertugliflozin, glyburide,
acarbose, edoxaban. This is outside the claim store's scope and is recorded here
only so it is not lost.

## What this does not fix

A claim store makes L3 auditable and comparable. It does not make it complete.
`limitations.md` §3 — L3 reflects what has been studied, not what is true, and
publication bias inflates it for well-studied drugs — survives untouched. What
changes is that a reader can see *which* claims are unsupported instead of
inferring it from a pooled PMID list.
