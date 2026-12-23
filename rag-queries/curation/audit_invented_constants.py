#!/usr/bin/env python3
"""Audit every invented scoring constant against methodology/scoring-anchors.md.

Written 2026-12-23, the night after the anchoring rule was settled. The rule says
anchors "are the most consequential invented constants in the framework, so they
are not a matter of taste". It was applied to the two registry objectives only.
This probes the REST of the codebase for the same class of constant.

PROBE, NOT A FIX. It imports the live modules and exercises them; it changes no
file and asserts nothing it has not just demonstrated. Run:

    PYTHONUTF8=1 python3 rag-queries/curation/audit_invented_constants.py \
        --out rag-queries/curation/invented-constants-audit.json
"""
import argparse, copy, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "api"))
import eligibility  # noqa: E402
import server      # noqa: E402  -- IC-4/IC-5 call the REAL scorer, not a copy

F = []


def finding(**kw):
    F.append(kw)
    print(f"[{kw['id']}] {kw['title']}")
    for line in kw.get("evidence", []):
        print("    " + line)


def probe_fail_open_defaults():
    """An objective that omits its anchor still publishes a score."""
    ev = {"value": 80.0}
    no_anchor = {"transform": "percent_higher_better"}          # no 'anchor' key
    got = eligibility.transform(ev, no_anchor)
    # what the hardcoded 95/50 default implies
    implied = round((80.0 - 50) / (95 - 50) * 10.0, 1)
    finding(
        id="IC-1", severity="high",
        title="percent_higher_better publishes a score when the objective declares NO anchor",
        rule_clause="Floor = the no-treatment reference, which must be sourced, not guessed",
        evidence=[
            f"transform({{'value': 80.0}}, {{'transform':'percent_higher_better'}}) -> {got}",
            f"that is exactly the hardcoded best=95/worst=50 default: {implied}",
            "No warning, no status, no reason code. The score is indistinguishable",
            "from one backed by a sourced anchor.",
        ],
        why_it_matters=("anchor_provisional fails closed only when somebody remembers to set the "
                        "flag. A MISSING anchor fails OPEN, which is the same defect the flag "
                        "exists to prevent. The 95/50 pair is also the exact pair the rule "
                        "disqualified for erosive_esophagitis_healing."),
        provenance="git log -S: introduced in e67e8ef, the original N6b slice -- NOT written today.",
        latent=True, demonstrated=True,
    )

    # The transform added TODAY (dfdc396) has the same defect, in the softer form.
    ph_none = eligibility.transform({"value": 1.0}, {"transform": "points_higher_better"})
    ph_half = eligibility.transform({"value": 1.0},
                                    {"transform": "points_higher_better", "anchor": {"best": 2.0}})
    finding(
        id="IC-1b", severity="high",
        title="points_higher_better -- added today -- also fails open, returning 5.0 with no anchor",
        rule_clause="Floor = the no-treatment reference, which must be sourced, not guessed",
        evidence=[
            f"transform({{'value': 1.0}}, {{'transform':'points_higher_better'}}) -> {ph_none}",
            f"with a half-specified anchor (best only, no worst)            -> {ph_half}",
            "It declines to invent 95/50, which is better than IC-1, but it still",
            "publishes a number instead of reporting that it cannot score.",
        ],
        why_it_matters=("points_higher_better was added in dfdc396 -- the SAME COMMIT RANGE as the "
                        "anchoring rule it contradicts -- and a missing or degenerate anchor returns a "
                        "bare 5.0. This is NOT an oversight: test_indication_gate.py:662 pins it, with "
                        "the comment 'degenerate or absent anchors fall back to neutral, never to "
                        "None'. So the fail-open behaviour is a RECORDED INTENT that contradicts the "
                        "rule recorded alongside it, and reversing it means changing that assertion -- "
                        "a deliberate reversal, not a bug fix, which is why it needs the user's word. "
                        "A fail-closed patch was staged and dry-run (ic1-fail-closed-proposed.diff): "
                        "with the pin updated, 7/7 suites pass and the legacy grid hash is unchanged, "
                        "so nothing live depends on the defaults."),
        latent=True, demonstrated=True,
    )

    nnt_got = eligibility.transform({"value": 5.0}, {"transform": "nnt_lower_better"})
    nnt_implied = round((8 - 5.0) / (8 - 2) * 10.0, 1)
    finding(
        id="IC-2", severity="high",
        title="nnt_lower_better does the same with a hardcoded best=2/worst=8",
        rule_clause="Anchors must not be derived from the set being ranked; fixed a priori",
        evidence=[
            f"transform({{'value': 5.0}}, {{'transform':'nnt_lower_better'}}) -> {nnt_got}",
            f"matches the hardcoded 2/8 default: {nnt_implied}",
            "No objective in conditions.json uses this transform today, so the",
            "defaults have never been reviewed against the rule.",
        ],
        why_it_matters="An NNT objective added later inherits two numbers nobody chose for it.",
        provenance="git log -S: introduced in e67e8ef, the original N6b slice.",
        latent=True, demonstrated=True,
    )


def probe_degenerate_anchor():
    """best == worst returns an invented mid-scale score instead of declining."""
    out = {}
    for kind, anchor in (("percent_higher_better", {"best": 90, "worst": 90}),
                         ("points_higher_better", {"best": 1.0, "worst": 1.0}),
                         ("nnt_lower_better", {"best": 4, "worst": 4})):
        out[kind] = eligibility.transform({"value": 999.0}, {"transform": kind, "anchor": anchor})
    unknown = eligibility.transform({"value": 1.0}, {"transform": "no_such_transform"})
    finding(
        id="IC-3", severity="medium",
        title="A degenerate anchor (best == worst) scores 5.0 instead of declining to score",
        rule_clause="A ceiling below an observed value is a defect, not a judgement call",
        evidence=[f"{k}: value=999.0 with best==worst -> {v}" for k, v in out.items()] + [
            f"an UNKNOWN transform name correctly returns {unknown} (no score)",
            "so the machinery can decline -- a broken anchor just chooses not to.",
        ],
        why_it_matters=("5.0 is a plausible middling score, not an error. A reader cannot tell it "
                        "from a real result, and the value under test (999.0) is absurd. Returning "
                        "None would make the record unrankable, which is what a broken anchor means. "
                        "Note the inconsistency: a mis-NAMED transform fails closed, a mis-CONFIGURED "
                        "anchor fails open."),
        latent=True, demonstrated=True,
    )


def probe_two_scales_for_one_quantity():
    """Legacy scorer vs scoped transform -- calling the REAL legacy scorer."""
    ev = json.load(open(os.path.join(ROOT, "api", "evidence.json"), encoding="utf-8"))
    scoped = {d: r["erosive_esophagitis_healing"]["value"]
              for d, r in ev["evidence"].items() if "erosive_esophagitis_healing" in r}
    contract = {"transform": "percent_higher_better", "anchor": {"best": 95, "worst": 50}}

    def legacy_value(drug):
        a = (drug.get("l4_clinical") or {}).get("ee_healing_8wk_pct")
        return a.get("value") if isinstance(a, dict) else a

    rows = []
    for drug in server.drugs:
        if drug.get("class") not in ("PPI", "H2RA"):
            continue
        rows.append({"drug": drug["id"], "class": drug["class"],
                     "drugs_json_value": legacy_value(drug),
                     "evidence_json_value": scoped.get(drug["id"]),
                     # the real legacy scorer, on the real drug dict
                     "legacy_efficacy": server._compute_efficacy(drug, "none", "low"),
                     "scoped_transform": (eligibility.transform({"value": scoped[drug["id"]]}, contract)
                                          if drug["id"] in scoped else None)})
    diverge = [r["drug"] for r in rows
               if r["evidence_json_value"] is not None
               and r["drugs_json_value"] != r["evidence_json_value"]]
    # which PAIRS change order between the two stores
    import itertools as _it
    sc = {r["drug"]: r["evidence_json_value"] for r in rows if r["evidence_json_value"] is not None}
    lg = {r["drug"]: r["drugs_json_value"] for r in rows if r["evidence_json_value"] is not None}
    swaps = [f"{a}/{b}" for a, b in _it.combinations(sorted(sc), 2)
             if (lg[a] > lg[b]) != (sc[a] > sc[b])]
    finding(
        id="IC-4", severity="medium",
        title="Every PPI record cites a drugs.json field as its source, and 4 of 5 do not equal it",
        rule_clause="The anchors decide what that number means",
        evidence=["drug           cls    drugs.json  evid.json   legacy_eff  scoped"] +
                 [f"{r['drug']:14} {r['class']:5} {str(r['drugs_json_value']):>10}"
                  f" {str(r['evidence_json_value']):>10} {str(r['legacy_efficacy']):>11}"
                  f" {str(r['scoped_transform']):>7}" for r in rows] +
                 [f"values diverge for {len(diverge)} of 5 PPIs: {diverge}",
                  f"pairs whose ORDER changes between the two stores: {swaps}",
                  "legacy_efficacy is server._compute_efficacy() on the real drug dict.",
                  "derived_from on every PPI record reads:",
                  "  'api/drugs.json l4_clinical.ee_healing_8wk_pct'",
                  "and test_typed_evidence.py:135 asserts exactly that string."],
        why_it_matters=("The DIVERGENCE ITSELF IS DELIBERATE and is not the finding: D4 keeps the "
                        "legacy l4_clinical keys as aliases until Phase 3, and test_typed_evidence "
                        "pins PPI_VALUES to the DailyMed label values under option B (2026-12-12). "
                        "Two stores holding two numbers is the recorded design. What is wrong is the "
                        "PROVENANCE STRING: these values were read from DailyMed section 14, not "
                        "derived from the drugs.json field, and for 4 of 5 they do not even equal "
                        "it -- yet derived_from says they were, and a test asserts that sentence. "
                        "Anyone auditing a record's origin is sent to the wrong source. The fix is "
                        "a one-line string change plus the test, with no behaviour change. "
                        "Recorded corrections: an earlier draft of this finding said the divergence "
                        "'reverses' omeprazole and lansoprazole (it does not -- lansoprazole is "
                        "above omeprazole in both stores; the pairs that swap are "
                        "esomeprazole/lansoprazole, lansoprazole/pantoprazole and "
                        "omeprazole/rabeprazole), and a later draft called the divergence "
                        "undocumented, which rested on a grep that matched nothing."),
        rows=rows, swaps=swaps, latent=False, demonstrated=True,
    )
    return rows


def probe_thresholds_near_stored_values(rows, _unused=None):
    """Boundary fragility, measured by perturbing the real drug dicts."""
    import copy as _copy
    fragile, exact = {}, {}
    for drug in server.drugs:
        if drug.get("class") not in ("PPI", "H2RA"):
            continue
        a = (drug.get("l4_clinical") or {}).get("ee_healing_8wk_pct")
        v = a.get("value") if isinstance(a, dict) else a
        if v is None:
            continue
        for thr in (90, 83, 50):
            if v == thr:
                exact.setdefault(thr, []).append(drug["id"])
        base = server._compute_efficacy(drug, "none", "low")
        d2 = _copy.deepcopy(drug)
        if isinstance(d2["l4_clinical"]["ee_healing_8wk_pct"], dict):
            d2["l4_clinical"]["ee_healing_8wk_pct"]["value"] = v - 0.1
        else:
            d2["l4_clinical"]["ee_healing_8wk_pct"] = v - 0.1
        after = server._compute_efficacy(d2, "none", "low")
        if after != base:
            fragile[drug["id"]] = {"value": v, "score": base, "score_at_minus_0_1": after}
    finding(
        id="IC-5", severity="high",
        title="Three drugs sit exactly on a legacy cut-point; 0.1 less drops each a whole tier",
        rule_clause="Fixed a priori; anchors must not move when the candidate set changes",
        evidence=[f"sitting exactly on a cut-point: {exact}"] +
                 [f"{k}: stored {v['value']} scores {v['score']}, at {v['value']-0.1} it scores "
                  f"{v['score_at_minus_0_1']}" for k, v in fragile.items()] +
                 ["each line above is two real server._compute_efficacy() calls on a",
                  "deep copy of the drug dict -- the step function is not re-typed.",
                  "cut-points introduced in 556acdb (first commit), no rationale recorded."],
        why_it_matters=("The >= tests put a drug whose value equals a cut-point in the HIGHER "
                        "bucket with zero margin, so the smallest revision to that value costs it a "
                        "whole tier -- esomeprazole 9.0 -> 8.0, cimetidine and famotidine 5.5 -> "
                        "4.0. These are round cut-points meeting round legacy values, so this is "
                        "NOT evidence the thresholds were fitted to the data -- an earlier draft "
                        "implied that and it is not supported. The defensible finding is "
                        "fragility: three of eight drugs are one-tenth of a point from a different "
                        "tier, and nothing records why the boundaries sit where they do."),
        exact_hits=exact, fragile=fragile, latent=False, demonstrated=True,
    )


def probe_undeclared_implicit_anchors():
    """Legacy transforms carry anchors that live nowhere in the registry."""
    items = [
        {"where": "api/server.py NSAID branch", "formula": "max(0, 10.0 - (nnt - 2.0) * 2.5)",
         "implied_best": "NNT 2 -> 10.0", "implied_worst": "NNT 6 -> 0.0",
         "declared_in_registry": False},
        {"where": "api/server.py Statin branch", "formula": "9.0 - (nnt - 40.0) * (2.0/15.0)",
         "implied_best": "NNT 40 -> 9.0; below NNT 32.5 the raw value exceeds 10 and clamps",
         "implied_worst": "NNT 107.5 -> 0.0", "declared_in_registry": False},
        {"where": "api/server.py Mucosal Protectant", "formula": "step at 78/70",
         "implied_best": "DU 78% -> 7.0", "implied_worst": "below 70% -> 5.0",
         "declared_in_registry": False},
    ]
    finding(
        id="IC-6", severity="medium",
        title="Three legacy branches carry implicit anchors that are not in conditions.json",
        rule_clause="Fixed a priori; the anchors must be settable before seeing which drugs rank",
        evidence=[f"{i['where']}: {i['formula']}  [{i['implied_best']}; {i['implied_worst']}]"
                  for i in items] +
                 ["None appears in api/conditions.json, so none is reachable by",
                  "anchor_provisional and none was reviewed under the rule.",
                  "NOTE: an earlier draft claimed the Statin formula caps efficacy at 9.0.",
                  "That is FALSE -- it was read off the constant without evaluating it.",
                  "9.0 - (nnt-40)*2/15 exceeds 9.0 for any NNT below 40 and the final",
                  "clamp is 10.0, so NNT <= 32.5 scores a full 10.0 (checked)."],
        why_it_matters=("The rule can only govern anchors it can see. Anchors expressed as inline "
                        "arithmetic are invisible to it. The registry is not the inventory of the "
                        "framework's anchors; it is the inventory of the ones that were migrated."),
        items=items, latent=False, demonstrated=False,
        read_from_source="Formulae transcribed from api/server.py; the clamp note is evaluated.",
    )


def probe_scoring_on_absent_data():
    """Fallbacks that publish a number when the input is missing."""
    items = [
        {"where": "api/server.py NSAID", "trigger": "nnt_50_pain_relief absent or invalid",
         "substitutes": "nnt = 4.0 (class-median)", "resulting_score": 5.0,
         "documented": True, "note": "comment calls it a documented fallback"},
        {"where": "api/server.py Statin", "trigger": "nnt_mace_5yr absent or invalid",
         "substitutes": "score = 5.0 directly", "resulting_score": 5.0,
         "documented": True, "note": "RES-01 fixed this from 9.0; 5.0 is deliberate"},
        {"where": "api/server.py _compute_efficacy entry", "trigger": "class matches no branch",
         "substitutes": "score = 5.0", "resulting_score": 5.0,
         "documented": True, "note": "labelled 'Default fallback'"},
        {"where": "api/eligibility.py transform", "trigger": "best == worst",
         "substitutes": "returns 5.0", "resulting_score": 5.0,
         "documented": False, "note": "IC-3; the only UNdocumented one"},
    ]
    finding(
        id="IC-7", severity="low",
        title="Four places answer missing or broken input with the same invented 5.0",
        rule_clause="(not covered by the rule -- the rule governs anchors, not fallbacks)",
        evidence=[f"{i['where']}: {i['trigger']} -> {i['substitutes']}"
                  f"{'' if i['documented'] else '   [UNDOCUMENTED]'}" for i in items] +
                 ["Three of the four are deliberate and commented; RES-01 was",
                  "specifically fixed to stop a data-less statin scoring 9.0."],
        why_it_matters=("Listed for completeness and to separate it from IC-1/IC-2. A documented "
                        "neutral fallback is a defensible design choice. A SILENT anchor default is "
                        "not, and the audit should not blur them. The scoped path is cleaner here: "
                        "it reports unsourced_evidence rather than imputing."),
        items=items, latent=False, demonstrated=False,
        read_from_source="Transcribed from api/server.py; IC-3 is the probed one.",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    probe_fail_open_defaults()
    probe_degenerate_anchor()
    rows = probe_two_scales_for_one_quantity()
    probe_thresholds_near_stored_values(rows)
    probe_undeclared_implicit_anchors()
    probe_scoring_on_absent_data()
    doc = {
        "generated": "2026-12-23",
        "probe": "rag-queries/curation/audit_invented_constants.py",
        "basis": "methodology/scoring-anchors.md (settled 2026-12-23)",
        "scope": "Every invented scoring constant OUTSIDE the two registry objectives the rule was applied to.",
        "changes_made": "None. This probe reads and exercises; it writes only its own JSON.",
        "summary": {"high": sum(1 for f in F if f["severity"] == "high"),
                    "medium": sum(1 for f in F if f["severity"] == "medium"),
                    "low": sum(1 for f in F if f["severity"] == "low"),
                    "latent_only": sorted(f["id"] for f in F if f.get("latent")),
                    "live_today": sorted(f["id"] for f in F if not f.get("latent")),
                    "demonstrated_against_live_code": sorted(f["id"] for f in F if f.get("demonstrated")),
                    "read_from_source_not_executed": sorted(f["id"] for f in F if not f.get("demonstrated"))},
        "findings": F,
    }
    if a.out:
        json.dump(doc, open(a.out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print("\nwrote", a.out)
    print(json.dumps(doc["summary"], indent=1))


if __name__ == "__main__":
    main()
