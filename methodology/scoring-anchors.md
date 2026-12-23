# Scoring anchors: the rule

> Settled 2026-12-23 (user decision, following D9). Applies to every objective in
> `api/conditions.json`. Written because D9 exposed that the two existing
> objectives were anchored on different principles, and neither principle was
> written down.

A transform maps an evidence value onto 0–10. The anchors decide what that number
*means*. They are the most consequential invented constants in the framework, so
they are not a matter of taste.

## The rule

**Floor = the no-treatment reference for that quantity type.**

The quantity type decides it, and the two types behave differently:

| quantity | example | floor |
|---|---|---|
| a **difference** versus placebo | `glycemic_control_a1c` — placebo-adjusted A1c fall, percentage points | **0.0** — no effect |
| an **absolute rate** | `erosive_esophagitis_healing` — % healed at 8 weeks | **the placebo/untreated rate for that condition**, which must be sourced, not guessed |

A difference has a natural zero. A level does not: 0% healed is not what happens
without the drug, so a 0 floor on an absolute rate measures against something
that never occurs. This is why the two objectives cannot share a floor without
one of them being converted.

**Ceiling = class-achievable, with headroom above the best observed value.**

If a stored value sits at or above the ceiling it clamps to 10.0, which silently
destroys the distinction between "best available" and "better than anything we
have". A ceiling below an observed value is a defect, not a judgement call.

## Two corollaries, both learned the hard way

**Anchors must not be derived from the set being ranked.** A floor at the current
minimum scores the last-placed drug 0.0 for being last, and moves as soon as a
lower value is sourced — a rank dressed up as a measurement. A ceiling taken from
the best observed value has no headroom by construction. Both were rejected under
D9 for the A1c objective on exactly these grounds.

**Fixed a priori.** The anchors must be settable before seeing which drugs turn
out to be rankable, and must not change when the candidate set changes. If a
change to real behaviour requires moving an anchor, the anchor moves in the same
commit as the behaviour, never afterwards.

## Status of each objective

| objective | floor | ceiling | rule-compliant? |
|---|---|---|---|
| `glycemic_control_a1c` | 0.0 = no placebo-adjusted effect | 2.0, class-achievable; max stored value 1.6 | **yes** (D9) |
| `erosive_esophagitis_healing` | 50 | 95 | **no — `anchor_provisional: true`** |

The PPI anchor fails on both ends. Its floor of 50 is not the placebo healing
rate for erosive esophagitis — that rate has never been sourced. Its ceiling of
95 sits **below** lansoprazole's stored 95.4, which therefore clamps to 10.0,
with three of five PPIs at ≥ 9.5.

This has never affected any output: all five PPI records are
`label_sourced_noncomparable`, so they never reach `transform()` and the
objective returns `no_rankable`. Verified by setting the anchor to an absurd
60/59 — the scoped response was byte-identical and the legacy grid hash
unchanged. The anchor is latent, not live.

## The gate

`anchor_provisional: true` in an objective's `evidence` block means its anchors do
not satisfy the rule. `contract_ok()` **fails closed** on it: any record that
would otherwise be rankable is returned unranked with the reason
`anchor_provisional`, so the number is never shown.

The check sits *after* the record-status check, so a record that is already
unrankable keeps its own more specific reason. Today nothing changes: the PPI
records stop at `noncomparable_evidence` first.

**This is what gates P2-4.** Efficacy tiers are the mechanism that makes PPI
records rankable (2026-12-12 handoff: "tiers are what make the PPIs rankable
again"), so P2-4 is precisely when this anchor would go live. Clearing the flag
requires sourcing the placebo healing rate for erosive esophagitis from the
labels, the same work P2-5 did for A1c, and setting a ceiling with headroom above
95.4. Until then the gate holds and no PPI score is published.
