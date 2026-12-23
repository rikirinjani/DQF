# P2-4 readiness: what tiers would actually publish

**Status: ANALYSIS. Nothing applied, nothing implemented.** Overnight 2026-12-23.
Supersedes my earlier draft of this file, which overstated two things; both
corrections are marked.

## 1. P2-4 needs two decisions before it needs any data

`n6b-phase2-typed-evidence-plan.md` line 56 is the whole specification:

> Response adds `efficacy_tier` (**overlapping CIs share a tier**) and an
> efficacy-only order

That sentence **does not determine the tiers** on the one objective where it
currently bites. Three defensible readings of "overlapping CIs share a tier" give
three different answers on the PPIs — and, once the A1c intervals are parsed, the
same three readings agree there:

**PPI erosive esophagitis** (stored Wilson intervals) -- the only objective where the rule bites

| reading | tiers |
|---|---|
| single-linkage (transitive overlap) | **one tier of five** |
| greedy, best-first | {lanso, esome, panto, rabe} / {ome} |
| greedy, worst-first | {ome, rabe} / {panto, esome, lanso} |

**Glycemic A1c** (intervals parsed from the stored quotes — see §3)

**All three readings give one tier.** Every pair of the five *ranked* drugs
overlaps (checked exhaustively: zero non-overlapping pairs), so single-linkage,
greedy best-first and greedy worst-first all return a single tier of five. Adding
the three proposed drugs gives one tier of eight.

> **Correction, twice over.** An earlier draft of this file printed an A1c split
> of `{pio, empa, sita, exe} / {lina, alo}`. Two errors: it included
> **pioglitazone**, which D10 leaves unranked (baseline 9.0, outside the 7.5–8.5
> band), and pioglitazone joins the upper group only by touching 1.0 at a single
> endpoint. Drop it, as the contract already does, and no boundary exists on this
> objective at all.

**So the grouping rule discriminates only on the PPIs.** On A1c, tiers report "no
distinction found" under every reading — which agrees with the evidence: the five
ranked values span 0.6–0.9, a 0.3-point range, the conventional non-inferiority
margin.

> **Correction.** My earlier draft reported the PPI split as
> {lanso, esome, panto, rabe} / {ome} and built an argument on "the one boundary
> isolates omeprazole". That was **my algorithm**, not the design's. Omeprazole
> [63.7, 82.2] overlaps rabeprazole [65.3, 93.6], so under transitive overlap
> every PPI shares one tier. Same failure as the "rank reversal" in
> `ppi-ee-placebo-review.md` §5: the method produced the finding.

So **decision 1: which grouping rule.** Note that single-linkage — arguably the
most faithful reading of the sentence — answers "no distinction found" on both
objectives. For A1c that agrees with the evidence: the five sourced values span
0.6–0.9, a 0.3-point range, the conventional non-inferiority margin.

**Decision 2: what a record with no usable interval does.** Fail-closed habit says
its own tier, or unranked — never an imputed interval.

## 2. The data gap, stated precisely

**No `glycemic_control_a1c` record has an `uncertainty` field at all.** The key is
**absent** from all six — not present-and-null.

> **Correction.** An earlier draft said "explicitly null, not absent". The reverse
> is true; I had read `.get("uncertainty")` returning `None` as a stored null.
> It matters for the apply: the PPI records *do* carry the key (it is in
> `PPI_FIELDS`, which `test_typed_evidence` pins), so adding it to the A1c records
> adds a field those records have never had. Dry-run below confirms no schema test
> objects.

| objective | intervals in `uncertainty`? | ranks today? |
|---|---|---|
| erosive esophagitis | yes — Wilson, all 5 | no (`noncomparable_evidence`) |
| glycemic A1c | **no — key absent on all 6** | yes, 5 ranked |

> **Correction.** My earlier draft said "P2-4 cannot ship on either objective".
> Too strong, and it contradicts the 2026-12-12 handoff, which says tiers are what
> make the PPIs rankable *because* their values are noncomparable. The supported
> statement: the PPIs have intervals and P2-4 could tier them; A1c has none stored;
> and P2-4 has no design proposal yet, which the 12-12 handoff also records.

## 3. The intervals were already sourced — just never parsed

→ `a1c-ci-proposal.json` (PROPOSED, nothing applied)

Every A1c record's `quote` field **already contains its confidence interval**,
captured verbatim in P2-5 and never parsed into `uncertainty`:

| drug | value | interval from quote | coverage |
|---|---|---|---|
| pioglitazone | 1.6 | 1.0 – 2.2 | 95% |
| empagliflozin | 0.9 | 0.7 – 1.0 | **97.5%** |
| sitagliptin | 0.8 | 0.6 – 1.0 | 95% |
| exenatide | 0.7 | 0.3 – 1.0 | 95% |
| linagliptin | 0.7 | 0.5 – 0.9 | 95% |
| alogliptin | 0.6 | 0.3 – 0.8 | 95% |

Each interval contains its own point value (checked). All three proposed drugs
also carry one: dapagliflozin (−1.0, −0.4), saxagliptin (−0.9, −0.4),
ertugliflozin (−0.9, −0.4).

**A third decision falls out of this: the coverage levels are not the same.**
Empagliflozin's is a **97.5%** CI against 95% for the other five. Each level is now
**read from that record's own source-table row** rather than assumed — Jardiance's
A1c row is labelled `Difference from placebo (adjusted mean) (97.5% CI)` while the
FPG and body-weight rows in the *same table* read `(95% CI)`, so the 97.5% is
specific to the A1c endpoint, not to the table or the sponsor.

A 97.5% interval is wider by construction, so tiering across mixed levels hands the
**current top-ranked drug** a systematically wider interval and makes it easier for
others to share its tier. Either convert to a common level or record the level and
refuse to tier across levels. Do not mix them silently.

> **Correction.** The first version of `a1c-ci-proposal.json` hardcoded these
> levels from a lookup while its own `method` field claimed they were "read back
> from the label's own row label". That was false. **None of the stored quotes
> states its level** — they are bare intervals — so the claim could not have come
> from the quote. Each has since been checked against its source table, and all six
> held; the file now carries a `coverage_source` quoting the row label it came
> from.

**The record shape also differs from the PPIs', deliberately.** A stored PPI
interval reads `{kind: "wilson_95_derived", low, high, n}` — derived by us from a
count, so it carries `n`. The proposed A1c interval reads
`{kind: "label_ci_95" | "label_ci_97_5", low, high, coverage_pct}` — transcribed
from the label, so `n` would be redundant with the record's own arm size and the
coverage level is the thing that varies. Worth a glance before approving, because
any tiering code will have to read both shapes.

Dry-run again after the levels were verified: **7/7 green**, grid recomputed
`ff2b679e…`/704, every score identical to HEAD under both profiles. Diff
`a1c-ci-dry-run.diff`, **+44 / −8**.

> **Correction.** My earlier draft claimed sitagliptin's interval was ambiguous
> between its 18-week and 24-week columns, and that dapagliflozin's 10 mg arm had
> no interval, and used both to justify not doing this pass. Both were artefacts
> of my own output: a `grep` dropped the header row `['', '18-Week Study',
> '24-Week Study']` that resolves sitagliptin outright, and a 110-character cell
> truncation cut the CI off the end of dapagliflozin's footnote. Neither is
> ambiguous.

## 4. What tiers would publish today, if asked

PPIs, greedy best-first (the reading my earlier draft assumed): tier 1 =
lansoprazole, esomeprazole, pantoprazole, rabeprazole; tier 2 = omeprazole. Under
single-linkage: one tier of five. Rabeprazole reaches tier 1 only on an interval
28 points wide (n=25).

**Not: "the omeprazole boundary flips under placebo adjustment."** An earlier draft
said that, leaning on `ppi-ee-placebo-review.md` — but the rank reversal that claim
rested on was itself **withdrawn** in that same file (§5): the absolute difference
is ceiling-limited by the placebo rate, and the relative measure reproduces the raw
order exactly. What survives is narrower and still worth knowing: omeprazole is the
only PPI that any greedy reading separates, and it is also the one with the lowest
placebo-adjusted headroom — suggestive, not a demonstrated flip.

A1c would publish a single tier containing every ranked drug — a true statement
about the evidence, and not a useful one for ranking. Note the tension with the
overall scores: **five drugs tie at 5.7** in the three-drug dry run
(`a1c-two-drugs-proposal.md` §6) while their intervals say all eight are
indistinguishable. Tiers would make that explicit rather than resolve it.

## 5. The path, in order

1. **Fix the classifier first** — `a1c-classifier-false-negative.md` demonstrates
   a drug wrongly reported as having no data. Tiering an incomplete set is worse
   than not tiering.
2. **Approve the CI proposal** (§3) — parses stored quotes, reads no labels.
3. **Settle the three decisions**: grouping rule, no-interval records, mixed
   coverage levels.
4. **Then** implement; at that point it is mechanical.

**The CI parse has been dry-run on its own**, in a full scratch copy with the
version pin updated: **7/7 suites green** (gate 46/46, typed evidence 10/10, audit
smoke 49/49, api grid 352/0), the legacy grid hash recomputed in that tree as
`ff2b679e0b35d94ff698bef9d1939d397f019a838fe629bb0a362905bee02716` over 704
queries, and the ranked set and every score **identical to HEAD** under both the
`efficacy` and `balanced` profiles — as expected, since parsing an interval changes
no value. Diff: `a1c-ci-dry-run.diff`, **+44 / −8**.

The two-drug and three-drug applies were dry-run separately (`+81/−6` and
`+115/−7`). So the CI parse and the new records are independent: approve either,
both, or neither.

Neither the anchor nor the placebo rate is on this path.

## 6. What this supersedes

`65226e8`'s handoff item 1b, its commit message and QMS 007 all say clearing
`anchor_provisional` gates P2-4. It does not. The real preconditions are a
trustworthy candidate set, parsed intervals, and three unmade design decisions.
Those statements are still unedited, pending your call.
