# N6b Phase 3 — expose the objective-scoped path in the UI

**Date:** 2026-12-23 · **Status:** design + implementation (user: "go for all", 2026-12-23)
**Prior:** Phase 1 gates (`6164210`), Phase 2 typed evidence (`d673c61` … `91cd9b8`), handoff `handoffs/2026-12-23-audit-smoke-text-encoding.md`

## 1. The problem

`POST /api/query` has had the objective-scoped path since the N6b slice, but
`api/query-tool.html` never sends `objective`, so **a user of the tool can only
reach the legacy path** — the one that, by design since `c3ab28c`, refuses to
name a best choice because cross-indication scores are not comparable. The whole
point of N6b is unreachable from the interface.

Two further gaps: the objectives are only discoverable by reading
`api/conditions.json`, and the `excluded` / `eligible_unranked` lists (which carry
the *reason* a drug was dropped — the clinically interesting part) are never shown.

## 2. Response shapes (the constraint that drives the design)

| | legacy | objective-scoped |
|---|---|---|
| `schema_version` | 1.1 | 2.0 |
| ranked drugs | `results` | `eligible_ranked` |
| `status` | `objective_required` | `ok` / `no_rankable` / `no_eligible` / `unknown_objective` |
| gated drugs | `excluded`, `eligible_unranked` | same |

The page currently hard-requires `data.results` to be an array and throws
"Unexpected response format" otherwise. So the renderer must normalise both
shapes rather than branch everywhere.

## 3. Decisions

- **D-P3-1 — one new read endpoint.** `GET /api/conditions` returns
  `{objectives: [{id, display, eligible_classes, evidence: {outcome, unit,
  comparators, horizon_weeks, populations}}]}`, read straight from the registry
  `eligibility.REGISTRY`. No new data file; `conditions.json` stays the source of
  truth and now fails closed (`85661f7`) if it is missing.
- **D-P3-2 — the goal selector defaults to "No specific goal".** Changing the
  default would silently change what every existing user sees. "No specific goal"
  keeps the legacy path and its honest "scores only" banner; picking a goal sends
  `objective` and switches to the scoped path.
- **D-P3-3 — normalise in one place.** `renderResults` reads
  `data.eligible_ranked ?? data.results ?? []`. One expression, so nothing else
  in the page needs to know which path answered.
- **D-P3-4 — show the gated drugs, with reasons, collapsed by default.** Two
  sections under the table: "Not eligible" (`excluded`) and "Eligible, not ranked"
  (`eligible_unranked`), each row `drug — rule, rule`. Collapsed so the ranked
  answer stays the focus; the count is in the heading, visible without opening.
  Rule ids are shown verbatim (`noncomparable_evidence`,
  `contract_mismatch:horizon_weeks`): they are the audit trail, and inventing
  friendlier wording here would put a second vocabulary in front of the user.
- **D-P3-5 — status drives the banner.** `ok` → "Recommendation";
  `no_rankable` → "No ranking — evidence not comparable"; `no_eligible` → "No
  eligible option"; `objective_required` → the existing "Scores only — not a
  recommendation". The server's own `summary` is always the body text; the page
  never composes clinical wording of its own.
- **D-P3-6 — class filter and goal are independent.** The goal already implies
  `eligible_classes`, but the filter is how a user narrows the catalogue, and
  the response's `filter_effects` reports the interaction. Forcing the classes
  from the goal would hide that.

## 4. Not in this change

- Efficacy tiers (P2-4, decision D3: after a second objective exists). Until
  then `erosive_esophagitis_healing` legitimately shows 0 ranked and 5 unranked,
  and the UI will say so rather than hide it.
- Retiring the legacy path (Phase 3's remaining half) — it still backs the
  352-query grid and every scorer suite.

## 5. Verification

`GET /api/conditions` shape test and a scoped-vs-legacy render contract test in
`rag-queries/test_indication_gate.py`; the full gate on the Mac mini and on
Kaggle (clean clone); the 704-query grid hash must stay
`ff2b679e…`, since no scoring code changes.
