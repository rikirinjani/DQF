# P2-4 precondition: the erosive-esophagitis placebo rate

**Status: SOURCED. Nothing applied.** `api/conditions.json`, `api/evidence.json`
and the `anchor_provisional` flag are untouched. Raw:
`ppi-ee-placebo-sourcing.json`.

**Headline: the placebo rate was never a precondition for P2-4. I was wrong about
that, in `65226e8`'s own documentation.** The sourcing is still worth having, for
a different reason. Both parts are below.

## 1. What was asked

`methodology/scoring-anchors.md` says the floor for an **absolute rate** is "the
placebo/untreated rate for that condition, which must be sourced, not guessed".
`erosive_esophagitis_healing` carries `anchor_provisional` because its floor of 50
was never sourced and its ceiling of 95 sits below lansoprazole's stored 95.4.

## 2. Method

No new network fetch. The section-14 tables were harvested on 2026-10-17 into
`ppi_ee_raw.json` during P2-3 — the placebo columns were in that file the whole
time, in the same tables as the drug values we took. For the four
placebo-controlled drugs, each stored value was re-traced to its own cell in the
same table as the placebo cell. Esomeprazole is not a single cell: its 93.5 is the
patient-weighted mean of the three NEXIUM **40 mg** arms in Studies 2–4
(654 + 576 + 1216 = 2446, mean 93.45), which I recomputed to confirm.

All five stored values are correct. Nothing in `evidence.json` needs correcting.

## 3. The placebo arms

| drug | dose | drug n | drug wk8 | placebo n | **placebo wk8** |
|---|---|---|---|---|---|
| omeprazole | 20 mg | 83 | 74.0% | 43 | **14.0%** |
| pantoprazole | 40 mg | 162 | 92.6% | 68 | **39.7%** |
| lansoprazole | 30 mg | 65 | 95.4% | 63 | **52.5%** |
| rabeprazole | 20 mg | 25 | 84.0% | 25 | **12.0%** |
| esomeprazole | 40 mg | 2446 | 93.5% | — | **none** |

Esomeprazole has no placebo arm to source: Nexium's four studies are
active-controlled against omeprazole 20 mg.

## 4. There is no single placebo rate

**12.0% to 52.5% — a 40.5-point spread.** The active arms span 21.4 points. The
between-trial variation is nearly double the between-drug variation.

The labels do not agree on what "erosive" means. Prevacid's text reads "mucosal
grading of two or more and **grades three and four signifying erosive disease**" —
grade 2 entrants are not erosive on that scale. Protonix and Aciphex both count
grade 2 on the (modified) Hetzel-Dent scale as EE, and Protonix quantifies its
severe fraction: "approximately 25% … grade 3, and 10% had grade 4".

But grading does not explain the spread on its own: **pantoprazole and
rabeprazole use the same grade-2+ Hetzel-Dent entry and their placebo arms are
39.7% and 12.0%.** Whatever drives this, it is not only the stated scale. Nobody
has read the trial protocols, and the labels do not say.

## 5. The order is not identifiable, and I nearly got this wrong

| measure | order |
|---|---|
| raw rate | lanso 95.4 > panto 92.6 > rabe 84.0 > ome 74.0 |
| absolute difference | rabe 72.0 > ome 60.0 > panto 52.9 > lanso 42.9 |
| relative of healable, (d−p)/(100−p) | lanso 90.3 > panto 87.7 > rabe 81.8 > ome 69.8 |

My first write-up led with the middle row as a **rank reversal** — proof that the
raw ranking was an artefact of trial severity. That does not survive the third
row. An absolute difference is ceiling-limited by the placebo rate (lansoprazole's
largest possible difference is 47.5, so a high-placebo trial cannot win on that
measure by construction), and the relative measure reproduces the raw order
exactly. The reversal was an artefact of **my choice of measure**, not of the
trials.

The defensible finding is weaker and more useful: **the order is not identifiable
from cross-trial label data.** That confirms the `label_sourced_noncomparable`
status these records already carry.

## 6. What P2-4 actually is — and why this was not its precondition

I wrote in `65226e8`'s handoff (item 1b), in its commit message and in QMS 007
that clearing `anchor_provisional` "gates P2-4", and that shipping tiers needs
the placebo rate sourced and a ceiling above 95.4. **Reading the P2-4 design shows
that is wrong.** From `n6b-phase2-typed-evidence-plan.md` line 56:

> **P2-4 Tiers (G5).** Response adds `efficacy_tier` (overlapping CIs share a
> tier) and an efficacy-only order

and from the 2026-12-12 handoff:

> Tiers are what make the PPIs rankable again, with values flagged noncomparable
> treated as a tier, **not a score**.

Tiers group on **overlapping confidence intervals**, which are already stored in
`evidence.json`. They never call `transform()`, so they never read an anchor.
Non-comparability is not P2-4's blocker — it is P2-4's **premise**, known since
P2-3 and the reason tiers were designed at all.

Run on the stored Wilson intervals, tiers today would give:

- **tier 1:** lansoprazole 95.4, esomeprazole 93.5, pantoprazole 92.6, rabeprazole 84.0
- **tier 2:** omeprazole 74.0

No anchor, no floor, no placebo rate required. The `anchor_provisional` gate was
already verified inert for these records — the status check fires first — so it
does not block this either. What I built in `65226e8` is sound; the claim I
attached to it about what it gates is not.

## 7. So what is the placebo rate good for?

It bears on whether the tier boundary in §6 is real. That boundary separates
omeprazole alone, and it survives two of the three measures (raw, relative) but
not the third: on absolute placebo-adjusted difference omeprazole scores 60.0,
**above** pantoprazole's 52.9 and lansoprazole's 42.9, which would move it out of
the bottom tier and put lansoprazole in it.

So the sourcing turns a 5-drug ranking question into a single honest question for
P2-4: **is the one tier boundary we would publish a property of the drugs, or of
the trials?** The placebo arms say we cannot tell from labels alone. That is worth
knowing before shipping tiers, which is a better outcome than the anchor fix I
set out to make.

## 8. Options

**(a) Ship P2-4 as designed, on CIs, and leave the anchor flagged.**
The design never needed the anchor. Tiers publish a tier name, not a score, which
is exactly what non-comparable evidence supports. §7's caveat belongs in the
response or the docs. **Recommended.**

**(b) Also re-contract the objective as placebo-adjusted, like A1c (D2).**
Gives a quantity whose floor is 0.0 by the rule, with no sourcing needed, and
would let the objective produce real scores one day. Costs: esomeprazole drops out
(no placebo arm); absolute vs relative must be decided, and §5 shows that decision
changes the answer; rabeprazole's arms are n=25 each; and it is still four
different populations.

**(c) Pool the four placebo arms into one floor.**
The rule does tell you to source the placebo rate from the labels, so pooling is a
defensible reading of it — the objection is not the rule but the data. Pooling a
12-to-52.5 spread into one number hides the disagreement instead of resolving it,
and every drug's score would then depend on a constant none of its own trials
support. **Not recommended.**

## 9. Proposed amendment to the rule — NOT applied

Proposed added sentence for `methodology/scoring-anchors.md`, for approval:

> Where an objective's labels carry more than one placebo rate and they disagree
> materially, sourcing does not produce a floor. Say so and leave the objective
> unranked, or re-contract to a placebo-adjusted difference; do not pool
> disagreeing placebo arms into a single floor, which publishes a constant no
> individual trial supports.

## 10. Open

- **Three places now say something I have shown to be wrong**, pending this
  decision: the `labels.anchor` text in `api/conditions.json`, handoff item 1b,
  and QMS 007. All three assert that sourcing the placebo rate is what clears the
  flag and unblocks P2-4. Left unedited deliberately — correcting them is part of
  whichever option is chosen.
- **Lansoprazole's stored `population: "erosive esophagitis"` is questionable.**
  Its own label says grades 3–4 signify erosive disease while the trial enrolled
  grade 2 and above, so some of that 95.4% is non-erosive healing. The *value* is
  right and the record is not edited here; the population field is the issue.
- `horizon_weeks: 8` matches all four tables. Lansoprazole reports the same 95.4%
  at week 6, so its figure is a plateau, not a peak.
- `comparators: ["placebo", "active"]` admits both into one objective. Under (b)
  it must narrow to placebo, which is what drops esomeprazole.
