# `classify_a1c.py` reports a gap that is not a gap

**Status: FINDING + PROPOSED FIX (fix 1 only). No repo code or data changed.**
Overnight 2026-12-23. Cause traced, two fixes written and run, effect measured on
every drug — and **one of the two fixes is recommended against** on that evidence.

Artifacts — proposed: `classify_a1c-proposed-fix1.diff` (**8 lines, pure
addition, zero deletions**), `classify_a1c-after-fix1.json` (its full run).
Rejected, kept for the record: `classify_a1c-rejected-fix2.diff` (which contains
**both** fixes, since fix 2 was written on top of fix 1) and
`classify_a1c-rejected-fix2-run.json`.

## 1. The demonstrated false negative

The classifier records, for ertugliflozin:

> `"no A1c-vs-placebo row in section 14 (e6f3e718-bb99-48f1-ab94-b9f0af05fed6)"`

**That exact SPL contains one.** Steglatro §14, *Table 4: Results at Week 26 from
a Placebo-Controlled Monotherapy Study of STEGLATRO*:

| | Placebo (N=153) | 5 mg (N=155) | 15 mg (N=151) |
|---|---|---|---|
| baseline A1c (mean) | 8.1 | 8.2 | **8.4** |
| **Difference from placebo (LS mean, 95% CI)** | — | −0.6 (−0.8, −0.4) | **−0.7 (−0.9, −0.4)** |

Clean against D2: placebo comparator, **Week 26** (inside D6), monotherapy,
percentage points, 15 mg the higher approved dose (D5), baseline **8.4** inside
the D10 band. Labeler is **MERCK SHARP & DOHME LLC**, eff. 2026-06-03 — checked, not a repackager, and the only ertugliflozin label in the harvest.

## 2. Root cause — found, not guessed

`sections()` returns `children or secs`, on the documented assumption that the
parent `14 CLINICAL STUDIES` only repeats its children's tables.

**Steglatro breaks it.** Its two 14.x children — `14.1 Glycemic Control Trials`,
`14.2 Cardiovascular Outcomes` — hold **zero tables**; all seven sit on the
parent. A non-empty children list wins the `or`, so every table is discarded
before any row matching runs. "No A1c-vs-placebo row" means the classifier never
saw a row at all.

Measured across all 26 drugs in the harvest: **ertugliflozin is the only drug
affected.** Bounded.

> **Falsified hypothesis, recorded.** I first supposed the placebo-first column
> order was to blame. It is not — Byetta's table is also placebo-first and
> classifies fine.

## 3. Fix 1 — recommended

Fall back to the parent when the children hold no tables between them.

**Measured effect, fix 1 alone:**

| bucket | before | after |
|---|---|---|
| proposed | 6 | **7** |
| gaps | 18 | **17** |
| needs_review | 2 | 2 |
| excluded_by_contract | 2 | 2 |

Ertugliflozin moves `gaps` → `proposed`, and the classifier derives on its own
**15 mg, −0.7, baseline 8.4, Week 26, monotherapy, placebo-adjusted** — matching
the hand reading in §1 exactly. That agreement is the real check.

**The whole output document is identical to the unpatched run** once
ertugliflozin is removed from both — compared in full, not field by field
(`before.json` vs `classify_a1c-after-fix1.json`, every bucket, every drug). So
"changes no data" is measured, not asserted. An earlier draft claimed
"byte-identical" on the strength of four fields for four drugs; this is the real
check.

The record `decide()` emits, read from its own `arms` and `proposed_value` rather
than from a candidates dump: `proposed_value 0.7`, `horizon_weeks 26`, dose rule
"highest approved dose arm (D5)", arms `STEGLATRO 5 mg → 0.6 (baseline 8.2)` and
`STEGLATRO 15 mg → 0.7 (baseline 8.4)`. It lists **both** arms and applies D5 to
pick 0.7; it does not "choose the 15 mg arm" by itself.

## 4. Fix 2 — written, run, and **recommended against**

The idea: `pick_label()` sorts `(repackager, -effective)`, so a *newer generic*
beats the brand, and generic SPLs carry empty table captions — which is where the
horizon is read from. `fetch_a1c_labels.py` already declares brand-first intent.
Adding `is_generic` to the sort key honours it.

**It does not survive measurement:**

1. **It achieves nothing.** Bucket counts under fix 1 and fix 1+2 are identical.
   Fix 1 alone does the whole job.
2. **It changes provenance on two already-accepted records.** Exenatide moves
   `e6cb5c8f` → `53d03c03` (Byetta) and linagliptin `cbdbd4b2` → `c797ea5c`
   (Tradjenta). Values and baselines are unchanged (−0.7/7.8 and −0.7/8.0), so
   nothing would be *wrong* — but the stored `source.setid` would no longer match
   what the classifier reports.
3. **It walks into a parsing bug.** Under fix 2, linagliptin's horizon becomes
   `weeks: [18, 24, 624]`. Traced: the Tradjenta label's footnotes concatenate
   without a separator — `…TRADJENTA, n=136` + `24-week trial:…` reads as
   `n=13624-week`, and the duration regex takes **624**. A contract that checks
   `horizon_weeks` against 24–26 would see a 624-week trial offered as a candidate.

So fix 2 trades no gain for a provenance churn and a new bad horizon. Its
motivation is still sound; the implementation needs the footnote-concatenation
bug fixed first, and there is no reason to rush it.

> **Correction.** An earlier draft of this file recommended both fixes and said
> fix 2 "recovers dapagliflozin's weeks". It does recover that one field, and it
> resolves nothing — see §5.

## 5. What neither fix solves — now read from `decide()`, not inferred

Both drugs stay in `needs_review` under every variant. My two earlier accounts
were both wrong; this one is read off the code and the run.

`decide()` keeps a candidate only when it is `placebo_adjusted`, `monotherapy`,
`columns_mapped`, and has **exactly one** duration inside 24–26. If more than one
candidate survives, it returns everything for review — "one table is the
monotherapy pivotal result; more than one means a choice that is not ours to make".

**Under fix 1 alone**, dapagliflozin picks the Macleods generic `91373924` and
yields 16 candidates, of which exactly **two** are placebo-adjusted monotherapy —
and **both have `weeks: []` and an empty caption**. So it fails at the duration
test, not at the multiplicity test.

| drug | live blocker under fix 1 |
|---|---|
| dapagliflozin | empty table captions → `weeks: []` on both qualifying candidates |
| saxagliptin | same — empty caption on its monotherapy candidate |

So **the empty caption is the live blocker for both**, which is what
`a1c-review.md` effectively said. A prose fallback for the horizon would be the
fix — but note it is **not sufficient on its own** for dapagliflozin: giving both
its qualifying candidates `weeks: [24]` would leave two survivors and trip the
`len(good) > 1` guard, so a monotherapy tie-break is needed as well.

> **Corrections, twice.** An earlier draft said the classifier "prefers the
> change-from-baseline row" — wrong; it emits both measures per table. A later
> draft said the blocker was "18 candidates to disambiguate" — that count came
> from the fix-2 run (the Farxiga label), and even there multiplicity is not what
> `decide()` tripped on. Both accounts were written before I read `decide()`.

## 6. Where my own sourcing was wrong, and what the real blocker is

`repackager` is set by matching the labeler name, and checking it changed my
sourcing:

| | label I had cited | what it actually is |
|---|---|---|
| dapagliflozin | `ef9e9c8c` | FARXIGA **[REMEDYREPACK INC.]** |
| saxagliptin | `d45fc842` | ONGLYZA **[PHYSICIANS TOTAL CARE, INC.]**, dated 2012 |

**Both records in my proposal cited repackager SPLs.** The flag was right and I had
not looked. Repointed, values re-read from the new sources, which agree:

- dapagliflozin → **`72ad22ae`, AstraZeneca Pharmaceuticals LP**, eff. 2026-06-03.
  Table 7: −0.7 (−1.0, −0.4), baseline 8.0, N=70.
- saxagliptin → **`e286ffd4`, Glenmark Pharmaceuticals**, eff. 2026-11-26 — a
  current generic, not a repackager. Identical table: −0.6 (−0.9, −0.4), baseline
  8.0, N=103. Caption empty, so the horizon is quoted from the prose.

### Is a generic an acceptable source? The store already says yes

Printing the labeler behind all five stored A1c records settles it:

| stored drug | setid | labeler |
|---|---|---|
| alogliptin | `a3768c7e` | NESINA — Takeda (brand) |
| empagliflozin | `faf3dd6a` | JARDIANCE — Boehringer Ingelheim (brand) |
| pioglitazone | `d2ddc491` | ACTOS — Takeda (brand) |
| sitagliptin | `f85a48d0` | JANUVIA — Merck Sharp & Dohme (brand) |
| **exenatide** | `e6cb5c8f` | **EXENATIDE INJECTION — Amneal (generic)** |
| **linagliptin** | `cbdbd4b2` | **LINAGLIPTIN — Sunshine Lake Pharma (generic)** |

**Two of the five accepted records already cite a generic SPL.** So saxagliptin's
generic source is precedented, not a new question — and that is also a second
reason to reject fix 2, which would have moved both of those records onto brand
labels and silently changed the provenance of accepted evidence.

### Why no brand label exists for saxagliptin or glimepiride — and it is not a cap

`fetch_a1c_labels.py` caps the harvest at `--max-labels`, default 4, and 19 of 26
drugs sit at exactly 4, so a cap looked like the explanation. **The `tried` log in
the raw file disproves it** (and answers the "does it record skipped labels?"
question — it records every candidate, accepted or rejected, with a reason):

- **saxagliptin** — the `Onglyza` query returned **exactly one** result, the
  Physicians Total Care repackaging, and the fetcher moved on to `Saxagliptin`.
  The brand query was **exhausted, not truncated.** A deeper fetch would add more
  *generics*, not a brand label.
- **glimepiride** — `Amaryl` is in the query list, and **no Amaryl-sourced label
  was accepted**; the only brand-named hits in the log are DUETACT and a Prasco
  product, both rejected as pioglitazone combinations. Its four accepted labels all
  came from the generic query, where 6 of 10 hits were dropped for `has_a1c:
  false` — and the four that qualified hit the cap exactly, so a deeper fetch could
  surface more generics with tables. No brand is coming either way.

> **Correction, twice over.** An earlier draft of this file asked you to decide
> "whether a repackager's SPL is an acceptable source for clinical data". A later
> draft replaced that with "re-fetch deeper first, the cap is probably the cause".
> **Both are wrong.** The provenance question is already answered by the store
> (two accepted records are generics), and the cap is not why the brand labels are
> missing. The only live item is glimepiride, where a deeper generic fetch might
> find a label that carries the tables.

## 7. Ruled out — do not re-find these

| drug | why it does NOT qualify |
|---|---|
| canagliflozin | No monotherapy A1c table; both Week-26 tables are "in Combination with Metformin HCl and/or Insulin". The classifier's reason is **correct**. |
| dulaglutide | Table 4 is Week 26 monotherapy, comparator **Metformin 1500–2000 mg** — active-controlled, no placebo arm. |
| liraglutide | Only monotherapy table (Table 3) is **52 weeks**, outside D6. Arguably belongs in `excluded_by_contract`. |
| glimepiride | Its only non-repackager label has no clinical tables; `Amaryl` yields no accepted label. A deeper *generic* fetch may help (§6). |

My first pass reported all four as candidates — the filter matched "monotherapy"
in a *section title* while the caption said "in Combination with…".

## 8. Why it matters, at its real size

One false negative in 18 gaps, from one cause, now fixed. Not a collapse. But a
gap looks exactly like "this drug has no data", so the list could not be trusted
as a negative result until a cause was known.

The store is not wrong about any drug it **has**. The risk is in what it omits.

## 9. Suggested order (needs your go-ahead)

1. ~~**Apply fix 1.**~~ **APPLIED 2026-12-24** on the user's word, to the working
   tree only (not committed). Verified after the fact against HEAD: ertugliflozin
   moved `gaps` → `proposed`, every other bucket and drug identical.
2. **Do not apply fix 2** as written. Fix the footnote-concatenation bug first,
   then revisit — there is no gain waiting on it.
3. **Decide the horizon fallback** (§5): read the duration from the section prose
   when the caption is empty, plus a monotherapy tie-break for labels offering
   several qualifying tables. Both are what keep two sourced drugs out, and this is
   the only change that would move the numbers.
4. Approve `a1c-ertugliflozin-proposal.json` alongside or after the two-drug
   proposal — it depends on fix 1.
5. *Optional, low value:* a deeper generic fetch for glimepiride (§6). No
   provenance policy call is needed — the store already accepts generics.
