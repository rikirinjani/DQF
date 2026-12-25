> **SUPERSEDED THE SAME DAY — §3b was built. Read
> `rag-queries/curation/prose-reader-design.md` §3b's BUILT note for what stands.**
>
> This document's headline is **wrong**: it reports 96.96% precision and concludes
> "do not build §3b as specified". That 96.96% was a fourth prototype artifact, on
> a locator whose "unique" meant unique among a section's *stored* tables — the
> same class of error as the three it names below. With anchors required to be
> unique in the whole section text, precision is **100%** (366/366 by table number
> *and* by exact caption text), and §3b was built.
>
> What survives from this document, and is why it is kept: the diagnosis that
> §3b never specified how a table is PLACED, which is the hard part and the thing
> every prototype got wrong; the finding that `decide()` never consulted
> `excluded_population()`; and the span-terminator problem, since answered by the
> header-pair rule. Its account of dapagliflozin publishing 0.3 from the renal
> table was already withdrawn in §4 below, and the final build proposes 0.7 from
> `Table 7 … Monotherapy`, matching the stored value.

# §3b re-decided on the uncapped harvest — 2026-12-25

Measured on the committed harvest at `843713b` (uncapped, 7,019,702 bytes), on
the Mac mini, with the committed classifier. §3b's current figures were taken on
text cut at 12,000 characters, and §3b's own caveat says its "2 wrong" is a floor
because the comparison scored a 0.75 fuzzy ratio. Both are addressed here.

> **Three of the four numbers I produced along the way were my own prototype's,
> not §3b's**: 95.1% (a scorer that could not match `Table 5Results`), then 100%
> on a locator that resolved four tables to one offset, then 96.96% on a locator
> whose "unique" meant unique among a section's *stored* tables. Each is named
> where it mattered. The numbers that stand are in §1.

## 1. The strict rule MEETS its precision bar

| | uncapped, exact table-number match |
|---|---|
| captioned tables (validation set) | 394 |
| accepted (made a claim) | 366 |
| **correct** | **366** |
| **wrong** | **0** |
| **precision** | **100%** |
| abstained | 28 (22 with no anchor) |
| table-claims dropped as contested | 10 |

Recall: **131 of 144** uncaptioned tables get a caption (91%).

§5 requires 100% on the captioned validation set before use on uncaptioned
tables. **It clears it** — but only with a placement rule §3b does not currently
specify (§2).

### Corrections to §3b's own figures
- **The validation denominator is 394, not 760.** 760 counts raw
  `clinical_studies`, where the parent repeats each child's tables; 394 is the
  count through `sections()`, the view the classifier reads. Same parent/child
  double-count as the 45-vs-102 at-cap figures.
- **§3b's "2 wrong" is not comparable to this 0.** It was scored at a 0.75 fuzzy
  ratio, which its own caveat calls a floor. This is the exact comparison §3b
  asked for.

## 2. §3b is missing its placement rule, and that is the whole difficulty

"Nearest preceding heading" presumes you know where a table sits in the text.
Finding that is the hard part, and three successive prototypes got it wrong in
three different ways before the bar was met:

- **Anchor on the longest cells and take the first match** → efficacy tables share
  row labels (`Percent of patients achieving HbA1c <7% …`), so dapagliflozin's
  seven tables all resolved to the first table's offset and the strict rule
  called them contested.
- **Scan forward from a cursor advanced past each table's start** → the cursor is
  still inside the previous table's content; all seven placed inside the first
  5,000 characters of a 28,564-character section.
- **Anchor on cells unique among the section's stored tables** → `tables_of()`
  stores only the A1c-bearing table, so canagliflozin's `14.1` holds **1 table
  against 30,785 characters containing ten tables' content**, where every cell is
  trivially "unique". It anchored at the first table in the text and recovered
  `Table 10 … INVOKANA as Monotherapy` for its combination Table 16 — the exact
  add-on-as-monotherapy error §3b exists to prevent, invisible to the strict rule
  because with one table nothing contests the claim.

**Two rules fix all of it**, and both belong in §3b:

1. Anchor only on cells occurring **exactly once in the whole section text**.
2. Require placements to be **strictly increasing**; abstain on any table that
   cannot be placed in order.

With those, canagliflozin places at 18,638 instead of 2,407 and recovers `#16`
correctly. No "unalignable section" escape hatch is needed.

## 3. What it buys — measured by running the classifier, not by reading `decide()`

Injecting the 131 recovered captions, running `classify_a1c.py --raw` on the
result, and diffing the proposal it writes:

`proposed 6 | excluded_by_contract 2 | needs_review 3 | gaps 17`
→ **`proposed 7 | excluded_by_contract 2 | needs_review 2 | gaps 17`**

| drug | effect |
|---|---|
| **saxagliptin** | `needs_review` → **`proposed` 0.6 @ 24 wk**, from the recovered `Table 4` caption — **the same value already entered under D12 from a different label**, so it corroborates rather than changes it |
| **dapagliflozin** | inventory `unknown` → **`disagree`** |
| **exenatide** | inventory `unknown` → **`agree`** |
| **semaglutide** | `found` 2 → 1, `identifiable` False → True |

Spot-checked by content, not just by number:
- **saxagliptin** — 9 tables, monotonic; `Table 4 … Monotherapy` over
  `Saxagliptin 2.5 mg | 5 mg | Placebo`, every combination heading over a
  `+ Metformin` / `+ Glyburide` / `+ Insulin` header row; `14.2 Renal Impairment`
  recovers `Table 13 … at Week 12`.
- **exenatide** — `14.1 Monotherapy` recovers `Table 7: Results of 24-Week
  Placebo-Controlled Trial of Exenatide used as monotherapy`, header
  `Placebo BID | Exenatide 5 mcg BID`.
- **semaglutide** — 6 tables, monotonic, Tables 3–8 in order; `Table 3 … as
  Monotherapy` over `Placebo | OZEMPIC 0.5 mg`.

## 4. `decide()`'s population gap is NOT independent — it is what caps the benefit

I had this backwards in an earlier draft. After recovery dapagliflozin has **four
monotherapy candidates, all at weeks [24]**:

| caption | `excluded_population()` |
|---|---|
| `Table 7: Results at Week 24 … of Dapagliflozin Monotherapy` | `False` |
| `Table 13: Results at Week 24 … and Renal Impairment (eGFR 45 to less than 60)` | **`True`** |

`excluded_population()` is called at exactly one site —
`classify_a1c.py:553`, inside `found()` — which only sets the inventory flag.
`decide()` never consults it, so **both tables qualify**, `decide()` sees two
monotherapy studies and returns `needs_review` for ambiguity.

So dapagliflozin stays in `needs_review` **because the renal trial counts as a
second qualifier**, not because it was correctly excluded. With the filter in
`decide()`, Table 13 drops, Table 7 is the sole qualifier, and the drug would
propose **0.7 @ 24 wk — which is exactly the `stored_value` already in the
committed proposal.** §3b plus the filter would *confirm* the stored value from
the label's own table.

That is a third real gain, and it is unreachable without the filter.

## 5. The span terminator is load-bearing, not optional

§3b requires the recovered caption to be a verbatim quote and never says where
the quote ends. That end decides what `durations()` sees, and **every gain above
depends on it** — Table 7 yields `weeks=[24]` only because "Results at Week 24"
falls inside the span. Measured at two spans, 10 tables disagree:

- **insulin-aspart** — a 220-character span yields weeks `[24]` and `[28]` that
  the caption does not state, pulled from `… (Trial 1) Treatment durat…` past the
  caption's end. A 90-character span yields `[]`, correctly.
- **insulin-degludec** — the caption genuinely reads `Week 52 … and Week 26`, so
  `[26, 52]` is right at 220 and a 90-character span **truncates it** to `[52]`.

Shortening fixes one and breaks the other. Neither insulin holds a record, so
nothing is wrong today, but the terminator must be specified — the current gains
rest on a fixed length happening to fall in the right place.

## 6. Decision

**Build §3b.** The strict rule meets its 100% bar on uncapped text under the
exact comparison §5 demands. Three things go in before it ships:

1. **The placement rule** (§2): globally-unique anchor cells, strictly increasing
   placements, abstain otherwise. Without it the rule silently relabels add-on
   tables as monotherapy.
2. **A caption terminator** (§5), replacing the fixed 220-character span.
3. **`decide()` must consult `excluded_population()`** (§4) — not as a separate
   cleanup but as part of this, since it is what turns dapagliflozin's recovery
   into a confirmed 0.7 @ 24 wk instead of a false ambiguity.

Nothing here changes a published value without approval. The one bucket move,
saxagliptin into `proposed` at 0.6 @ 24 wk, reproduces the value already entered
under D12, and dapagliflozin's 0.7 would reproduce its stored value.

## Not done here
- Nothing is implemented; this is the decision, not the change.
- No committed file changed. `843713b` stands, working tree clean.
- Records not yet written.
