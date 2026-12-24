#!/usr/bin/env python3
"""N6b narrow vertical slice tests — eligibility gate + evidence contract + three states.

Covers the Astra review's required assertions:
  - objective match / mismatch
  - hard contraindication (global, objective-independent)
  - unknown safety withholds ranking (unknown != false)
  - no neutral-score imputation (missing evidence -> eligible_unranked, null score)
  - no cross-endpoint fallback (one objective, one contract)
  - recommendation-path closure (combo suggestions disabled in scoped v1)
  - legacy path flagged deprecated + runs the shared hard gate (Phase 1)
Run: python rag-queries/test_indication_gate.py
"""
import asyncio
import contextlib
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))

import eligibility
import server
from server import QueryRequest

OBJECTIVE = "erosive_esophagitis_healing"
PPIS = ["omeprazole", "esomeprazole", "pantoprazole", "lansoprazole", "rabeprazole"]
BY_ID = {d["id"]: d for d in server.drugs}


def _req(**kw):
    base = dict(age=45, renal_function="normal", cv_risk="low", gi_risk="low",
                pain_type="none", drug_class="any", prioritize="balanced",
                pregnancy_status="not_pregnant", lactation="no", hepatic_function="normal")
    base.update(kw)
    return QueryRequest(**base)


@contextlib.contextmanager
def _comparable():
    """Live PPI evidence is label_sourced_noncomparable (P2-3, option B), so nothing ranks.
    Ranking mechanics are tested on a copy with that flag cleared."""
    orig = eligibility.EVIDENCE
    ev = copy.deepcopy(orig)
    for recs in ev["evidence"].values():
        # Since P2-5 a drug may carry records for other objectives too, so only
        # the ones under test are cleared.
        if OBJECTIVE in recs:
            recs[OBJECTIVE].pop("status", None)
    eligibility.EVIDENCE = ev
    # The PPI anchor is anchor_provisional, which fails closed, so clearing the
    # record status alone no longer makes anything rankable -- this fixture
    # exists to exercise ranking mechanics, so it must clear both. The live gate
    # is tested on its own in test_anchor_provisional_fails_closed.
    eligibility.REGISTRY, orig_reg = _clear_provisional_anchor()
    try:
        yield
    finally:
        eligibility.EVIDENCE = orig
        eligibility.REGISTRY = orig_reg


def _patient(**kw):
    base = dict(pregnancy_status="not_pregnant", hepatic_function="normal",
                renal_function="normal", age=45)
    base.update(kw)
    return base


# --- registry / mapping -----------------------------------------------------
def test_objective_exists():
    assert eligibility.objective_exists(OBJECTIVE)
    assert not eligibility.objective_exists("no_such_objective")


def test_mapping_disposition_complete():
    mapped = set(eligibility.CONDITION_MAP["map"])
    unsupported = set(eligibility.CONDITION_MAP["unsupported_in_v1"])
    all_ids = {d["id"] for d in server.drugs}
    assert mapped | unsupported == all_ids, "every drug must have an explicit disposition"
    assert mapped & unsupported == set(), "mapped and unsupported must be disjoint"
    # Every mapped drug is mapped to an objective that exists, and the PPIs are
    # exactly the drugs carrying the erosive-esophagitis objective. Asserting
    # `mapped == PPIS` encoded the one-objective world and broke as soon as P2-5
    # added glycemic_control_a1c.
    known = set(eligibility.REGISTRY["objectives"])
    for drug_id, spec in eligibility.CONDITION_MAP["map"].items():
        assert spec["objectives"], drug_id
        assert set(spec["objectives"]) <= known, (drug_id, spec["objectives"])
    by_obj = {}
    for drug_id, spec in eligibility.CONDITION_MAP["map"].items():
        for o in spec["objectives"]:
            by_obj.setdefault(o, set()).add(drug_id)
    assert by_obj[OBJECTIVE] == set(PPIS)
    # and every mapped drug has evidence for each objective it is mapped to
    for drug_id, spec in eligibility.CONDITION_MAP["map"].items():
        for o in spec["objectives"]:
            assert o in eligibility.EVIDENCE["evidence"].get(drug_id, {}), (drug_id, o)


# --- stage 1: eligibility ---------------------------------------------------
def test_objective_mismatch_excludes():
    statin = BY_ID["atorvastatin"]
    state, reasons = eligibility.evaluate(statin, OBJECTIVE, _patient())
    assert state == "excluded"
    assert reasons[0]["rule"] == "objective_mismatch"


def test_hard_contraindication_pregnancy_x():
    drug = copy.deepcopy(BY_ID["omeprazole"])
    drug["pregnancy_safety"] = "X"  # synthetic: mapped drug with an absolute contraindication
    state, reasons = eligibility.evaluate(drug, OBJECTIVE, _patient(pregnancy_status="first_trimester"))
    assert state == "excluded", state
    assert any(r["rule"] == "pregnancy_x" and r["state"] == "failed" for r in reasons)


def test_hard_contraindication_hepatic():
    drug = copy.deepcopy(BY_ID["omeprazole"])
    drug["hepatic_safety"] = "contraindicated"
    state, reasons = eligibility.evaluate(drug, OBJECTIVE, _patient(hepatic_function="severe"))
    assert state == "excluded"
    assert any(r["rule"] == "hepatic_contraindicated" for r in reasons)


def test_contraindication_is_objective_independent():
    # same drug, same patient, different objective -> the global rule still applies
    drug = copy.deepcopy(BY_ID["omeprazole"])
    drug["pregnancy_safety"] = "X"
    for obj in (OBJECTIVE, "some_other_objective"):
        state, reasons = eligibility.evaluate(drug, obj, _patient(pregnancy_status="third_trimester"))
        assert state == "excluded"
        # for the other objective the mismatch fires first, but the drug is excluded either way
        assert reasons


def test_unknown_safety_withholds_ranking():
    orig = eligibility.HARD_RULES
    eligibility.HARD_RULES = orig + [{"id": "test_unknown", "applies": lambda d, p: None}]
    try:
        state, reasons = eligibility.evaluate(BY_ID["omeprazole"], OBJECTIVE, _patient())
        assert state == "eligible_unranked", state
        assert any(r["rule"] == "safety_unknown" for r in reasons)
    finally:
        eligibility.HARD_RULES = orig


# --- stage 2: evidence contract --------------------------------------------
def test_contract_rejects_missing_evidence():
    ok, why = eligibility.contract_ok(None, eligibility.objective_contract(OBJECTIVE))
    assert not ok and why == "no_compatible_evidence"


def test_contract_rejects_incomplete_evidence():
    ev = {"value": 90, "unit": "percent", "comparator": None, "horizon_weeks": 8,
          "population": "erosive esophagitis"}
    ok, why = eligibility.contract_ok(ev, eligibility.objective_contract(OBJECTIVE))
    assert not ok and why == "incomplete_evidence"


def _field_contract():
    """The live contract with anchor_provisional stripped.

    For tests of FIELD logic that assert a record passes: the live PPI objective
    cannot return (True, None) by design while its anchor is provisional, so
    asserting against the live contract would only re-test the gate.
    """
    return {k: v for k, v in eligibility.objective_contract(OBJECTIVE).items()
            if k != "anchor_provisional"}


def _clear_provisional_anchor():
    """Registry copy with OBJECTIVE's anchor_provisional cleared, and the original.

    The live PPI anchor is provisional and fails closed, so any helper that makes
    PPI evidence rankable must clear the flag as well as the record status -- or
    every field-level assertion collapses to ["anchor_provisional"]. One place,
    so a third copy cannot drift.
    """
    orig = eligibility.REGISTRY
    reg = copy.deepcopy(orig)
    reg["objectives"][OBJECTIVE]["evidence"].pop("anchor_provisional", None)
    return reg, orig


def _assess_omeprazole_with(**overrides):
    """assess() omeprazole alone with its evidence record patched."""
    orig = eligibility.EVIDENCE
    ev = copy.deepcopy(orig)
    ev["evidence"]["omeprazole"][OBJECTIVE].pop("status", None)
    ev["evidence"]["omeprazole"][OBJECTIVE].update(overrides)
    eligibility.EVIDENCE = ev
    eligibility.REGISTRY, orig_reg = _clear_provisional_anchor()
    try:
        return eligibility.assess([BY_ID["omeprazole"]], OBJECTIVE, _patient())
    finally:
        eligibility.EVIDENCE = orig
        eligibility.REGISTRY = orig_reg


def test_contract_mismatch_per_field():
    cases = {"unit": {"unit": "nnt"},
             "comparator": {"comparator": "no treatment"},
             "horizon_weeks": {"horizon_weeks": 4},
             "population": {"population": "non-erosive reflux disease"}}
    for field, override in cases.items():
        res = _assess_omeprazole_with(**override)
        assert res["eligible_ranked"] == [], field
        rules = [r["rule"] for r in res["eligible_unranked"][0]["reasons"]]
        assert rules == ["contract_mismatch:" + field], (field, rules)


def test_contract_rejects_unsourced_evidence():
    res = _assess_omeprazole_with(status="legacy_unsourced")
    assert res["eligible_ranked"] == [] and res["status"] == "no_rankable"
    assert res["eligible_unranked"][0]["reasons"][0]["rule"] == "unsourced_evidence"


def test_contract_normalised_match():
    contract = _field_contract()
    ev = {"value": 88, "unit": " Percent ", "comparator": "ACTIVE", "horizon_weeks": 8,
          "population": "Erosive Esophagitis"}
    assert eligibility.contract_ok(ev, contract) == (True, None)
    # horizon range form (for the D2 ~24-26 wk contract)
    rng = dict(contract, horizon_weeks={"min": 6, "max": 8})
    assert eligibility.contract_ok(dict(ev, horizon_weeks=6), rng) == (True, None)
    assert eligibility.contract_ok(dict(ev, horizon_weeks=12), rng) == \
        (False, "contract_mismatch:horizon_weeks")


def test_contract_missing_field_fails_closed():
    contract = dict(eligibility.objective_contract(OBJECTIVE))
    del contract["populations"]
    ev = dict(eligibility.evidence_for("omeprazole", OBJECTIVE))
    ev.pop("status", None)
    assert eligibility.contract_ok(ev, contract) == (False, "contract_incomplete:population")


def test_ppi_evidence_noncomparable_but_fields_meet_contract():
    contract = _field_contract()
    for pid in PPIS:
        ev = eligibility.evidence_for(pid, OBJECTIVE)
        assert eligibility.contract_ok(ev, contract) == (False, "noncomparable_evidence"), pid
        cleared = {k: v for k, v in ev.items() if k != "status"}
        ok, why = eligibility.contract_ok(cleared, contract)
        assert ok, (pid, why)


def test_transform_bounded_monotonic():
    contract = eligibility.objective_contract(OBJECTIVE)
    hi = eligibility.transform({"value": 90}, contract)
    lo = eligibility.transform({"value": 84}, contract)
    assert hi > lo, "higher healing must score higher"
    assert 0.0 <= lo <= 10.0 and 0.0 <= hi <= 10.0
    assert eligibility.transform({"value": 200}, contract) == 10.0  # bounded above
    assert eligibility.transform({"value": 0}, contract) == 0.0    # bounded below


def test_no_neutral_imputation():
    # a mapped drug with its evidence removed must be unranked, never given a number
    orig = eligibility.EVIDENCE
    ev = copy.deepcopy(orig)
    del ev["evidence"]["omeprazole"]
    eligibility.EVIDENCE = ev
    try:
        res = eligibility.assess([BY_ID["omeprazole"]], OBJECTIVE, _patient())
        assert res["status"] == "no_rankable"
        assert res["eligible_ranked"] == []
        assert res["eligible_unranked"][0]["id"] == "omeprazole"
        assert "overall" not in res["eligible_unranked"][0]
    finally:
        eligibility.EVIDENCE = orig


# --- server scoped path -----------------------------------------------------
def test_scoped_noncomparable_unranked():
    # P2-3 option B: label-sourced PPI values are not comparable across trials -> no ranking
    res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    assert res["mode"] == "objective_scoped"
    assert res["status"] == "no_rankable"
    assert res["eligible_ranked"] == []
    assert {u["id"] for u in res["eligible_unranked"]} == set(PPIS)
    assert all([r["rule"] for r in u["reasons"]] == ["noncomparable_evidence"]
               for u in res["eligible_unranked"])
    assert len(res["excluded"]) == 90
    assert "cannot be compared" in res["summary"], res["summary"]


def test_scoped_three_states():
    with _comparable():
        res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    assert res["mode"] == "objective_scoped"
    assert res["status"] == "ok"
    assert len(res["eligible_ranked"]) == 5
    assert len(res["eligible_unranked"]) == 0
    assert len(res["excluded"]) == 90
    assert {r["id"] for r in res["eligible_ranked"]} == set(PPIS)


def test_scoped_ranking_uses_evidence_transform():
    with _comparable():
        res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    ranked = res["eligible_ranked"]
    assert len(ranked) == 5
    # esomeprazole (93.5%) must out-score rabeprazole (84%) on efficacy
    eff = {r["id"]: r["scores"]["efficacy"] for r in ranked}
    assert eff["esomeprazole"] > eff["rabeprazole"], eff
    # overall sorted descending
    overalls = [r["overall"] for r in ranked]
    assert overalls == sorted(overalls, reverse=True)


def test_scoped_ranked_row_matches_legacy_row():
    """D-P3-3: one renderer draws both shapes, so a scoped ranked row must carry
    every field the table and compare card read from a legacy row. No live data
    reaches status ok yet, so without this the ok path would ship unrendered."""
    with _comparable():
        scoped = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    assert scoped["status"] == "ok", scoped["status"]
    legacy = asyncio.run(server.query_drugs(_req()))
    ppi = next(r for r in legacy["results"] if r["class"] == "PPI")
    row = scoped["eligible_ranked"][0]
    missing = set(ppi) - set(row)
    assert not missing, f"scoped row lacks fields the renderer reads: {sorted(missing)}"
    assert set(ppi["scores"]) <= set(row["scores"])
    for key in ("id", "name", "class", "overall", "strengths", "concerns"):
        assert key in row, key


def test_scoped_combo_suggestions_disabled():
    with _comparable():
        res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    assert len(res["eligible_ranked"]) == 5
    assert all(r["combo_suggestions"] == [] for r in res["eligible_ranked"])


def test_scoped_unsupported_objective():
    res = asyncio.run(server.query_drugs(_req(objective="not_a_real_objective")))
    assert res["status"] == "unsupported"
    assert res["eligible_ranked"] == []


def test_scoped_class_filter_reported():
    res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE, drug_class="PPI")))
    assert res["filter_effects"]["class_filter"] == ["PPI"]
    assert res["filter_effects"]["removed"] == 90
    assert len(res["eligible_unranked"]) == 5
    with _comparable():
        res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE, drug_class="PPI")))
    assert len(res["eligible_ranked"]) == 5


def test_scoped_excluded_reasons_structured():
    res = asyncio.run(server.query_drugs(_req(objective=OBJECTIVE)))
    ex = res["excluded"][0]
    assert "reasons" in ex and ex["reasons"][0]["rule"] == "objective_mismatch"


# --- legacy path ------------------------------------------------------------
def test_legacy_flagged_deprecated():
    res = asyncio.run(server.query_drugs(_req()))
    assert res["mode"] == "legacy"
    assert res["deprecated"] is True
    assert "results" in res and len(res["results"]) == 95


def test_legacy_never_recommends():
    """Legacy (no objective) scores but never names a best choice (RES-01)."""
    for kw in ({}, dict(age=70, pain_type="inflammatory"), dict(drug_class="NSAID"),
               dict(drug_class="Statin", hepatic_function="severe")):
        res = asyncio.run(server.query_drugs(_req(**kw)))
        assert res["status"] == "objective_required", kw
        assert "Best choice" not in res["summary"], kw
        for r in res["results"]:
            assert {"id", "name", "overall", "scores"} <= set(r), kw
            assert r["name"] not in res["summary"], (kw, r["name"])


# --- legacy hard gates (design Phase 1, review F06/F07/F15) -----------------
# Label-sourced (2026-10-17, label_sourcing_safety_fields.json): current statin
# labels no longer contraindicate pregnancy (-> D, penalty only); lovastatin's
# old-format labels still do. Hepatic: label contraindications (acute liver failure /
# decompensated cirrhosis / active liver disease / severe impairment / cirrhosis).
PREG_X = {"lovastatin", "warfarin"}
HEP_CI = {"atorvastatin", "rosuvastatin", "simvastatin", "pravastatin", "pitavastatin",
          "lovastatin", "carvedilol", "nebivolol", "methyldopa", "acarbose"}


def _ids(rows):
    return {r["id"] for r in rows}


def _rules(row):
    return {r["rule"] for r in row["reasons"] if r.get("state") == "failed"}


def test_legacy_no_patient_factors_unchanged():
    res = asyncio.run(server.query_drugs(_req()))
    assert res["excluded"] == [] and res["eligible_unranked"] == []
    assert set(res["hard_gates_applied"]) == {"pregnancy_x", "hepatic_contraindicated"}


def test_legacy_pregnancy_x_excluded():
    res = asyncio.run(server.query_drugs(_req(pregnancy_status="third_trimester")))
    assert _ids(res["excluded"]) == PREG_X
    assert not (_ids(res["results"]) & PREG_X), "excluded drug was ranked"
    assert len(res["results"]) + len(res["excluded"]) == 95
    for row in res["excluded"]:
        assert "pregnancy_x" in _rules(row)


def test_legacy_hepatic_contraindicated_excluded():
    res = asyncio.run(server.query_drugs(_req(hepatic_function="severe")))
    assert _ids(res["excluded"]) == HEP_CI
    assert "omeprazole" in _ids(res["results"])


def test_legacy_hepatic_mild_moderate_not_excluded():
    """Hepatic gate is severe-only; mild/moderate stay safety penalties."""
    base = {r["id"]: r for r in asyncio.run(server.query_drugs(_req()))["results"]}
    for level in ("mild", "moderate"):
        res = asyncio.run(server.query_drugs(_req(hepatic_function=level)))
        assert res["excluded"] == [], f"{level}: {_ids(res['excluded'])}"
        ranked = {r["id"]: r for r in res["results"]}
        assert HEP_CI <= set(ranked), level
        for i in HEP_CI:
            assert ranked[i]["scores"]["safety"] < base[i]["scores"]["safety"], (level, i)
        state, _ = eligibility.hard_gate(BY_ID["atorvastatin"],
                                         _patient(hepatic_function=level))
        assert state == "pass", level


def test_legacy_all_failures_reported():
    res = asyncio.run(server.query_drugs(
        _req(pregnancy_status="first_trimester", hepatic_function="severe")))
    row = next(r for r in res["excluded"] if r["id"] == "lovastatin")
    assert _rules(row) == {"pregnancy_x", "hepatic_contraindicated"}


def test_legacy_class_filter_all_excluded_scoped_summary():
    res = asyncio.run(server.query_drugs(
        _req(drug_class="Statin", pregnancy_status="second_trimester")))
    assert _ids(res["excluded"]) == {"lovastatin"}
    assert len(res["results"]) == 5
    res = asyncio.run(server.query_drugs(_req(drug_class="Statin", hepatic_function="severe")))
    assert res["results"] == [] and len(res["excluded"]) == 6
    rule = {"id": "test_block", "applies": lambda drug, p: drug["class"] == "Statin"}
    eligibility.HARD_RULES.append(rule)
    try:
        res = asyncio.run(server.query_drugs(_req(drug_class="Statin")))
    finally:
        eligibility.HARD_RULES.remove(rule)
    assert res["results"] == [] and len(res["excluded"]) == 6
    assert "No eligible option found in the evaluated catalogue/filter" in res["summary"]
    assert "Best choice" not in res["summary"]


def test_legacy_no_excluded_leakage():
    res = asyncio.run(server.query_drugs(
        _req(pregnancy_status="third_trimester", hepatic_function="severe")))
    blocked_names = {BY_ID[i]["name"] for i in PREG_X | HEP_CI}
    text = res["summary"] + " ".join(
        " ".join(r["strengths"] + r["concerns"]) for r in res["results"])
    for name in blocked_names:
        assert name not in text, f"{name} leaked into recommendation text"
    for r in res["results"]:
        for c in r["combo_suggestions"]:
            assert c.get("add_on_drug") not in blocked_names


def test_legacy_combo_skips_blocked_add_on():
    """Block the first-listed drug of each combo add-on class; the combo must
    fall back to an admissible drug, or be dropped when none is left."""
    first = {}
    for d in server.drugs:
        first.setdefault(d["class"], d["id"])
    blocked = {first[c] for c in ("Alginate", "H2RA", "Antacid", "Mucosal Protectant")}
    rule = {"id": "test_block", "applies": lambda drug, p: drug["id"] in blocked}
    eligibility.HARD_RULES.append(rule)
    try:
        res = asyncio.run(server.query_drugs(_req(drug_class="PPI")))
    finally:
        eligibility.HARD_RULES.remove(rule)
    blocked_names = {BY_ID[i]["name"] for i in blocked}
    combos = [c for r in res["results"] for c in r["combo_suggestions"]
              if c["type"] == "combo"]
    assert combos, "expected PPI combos with admissible add-ons"
    for c in combos:
        assert c["add_on_drug"] not in blocked_names
    # single-drug classes (Alginate, Mucosal Protectant) have no admissible add-on
    assert not {c["add_on_class"] for c in combos} & {"Alginate", "Mucosal Protectant"}


def test_legacy_unknown_safety_withheld():
    rule = {"id": "test_unknown", "applies":
            lambda drug, p: None if drug["id"] == "omeprazole" else False}
    eligibility.HARD_RULES.append(rule)
    try:
        res = asyncio.run(server.query_drugs(_req()))
    finally:
        eligibility.HARD_RULES.remove(rule)
    assert "omeprazole" not in _ids(res["results"]), "unknown safety must not rank"
    row = next(r for r in res["eligible_unranked"] if r["id"] == "omeprazole")
    assert {r["rule"] for r in row["reasons"]} == {"test_unknown", "safety_unknown"}


def test_no_null_safety_fields_left():
    """Every drug except the two non-US drugs has all three safety fields set,
    except the four whose labels are silent on hepatic impairment."""
    no_label = {"vildagliptin", "gliclazide"}
    hep_silent = {"atenolol", "terazosin", "clonidine", "hydralazine"}
    for d in server.drugs:
        if d["id"] in no_label:
            continue
        assert d.get("pregnancy_safety") is not None, d["id"]
        assert d.get("lactation_safety") is not None, d["id"]
        if d["id"] not in hep_silent:
            assert d.get("hepatic_safety") is not None, d["id"]


def test_scoped_and_legacy_share_gate():
    """Same hard verdicts on both paths (design §5.1: one shared evaluator)."""
    patient = _patient(pregnancy_status="third_trimester", hepatic_function="severe")
    for d in server.drugs:
        state, _ = eligibility.hard_gate(d, patient)
        assert (state == "failed") == (d["id"] in PREG_X | HEP_CI), d["id"]


def test_anchor_provisional_fails_closed():
    """The anchoring rule's gate (methodology/scoring-anchors.md, 2026-12-23).

    An objective whose anchors do not satisfy the rule must publish no score,
    even when the evidence itself is perfect. This is what stops P2-4 from making
    the PPI records rankable under the miscalibrated 95/50 anchor.
    """
    base = {"value": 88, "unit": "percent", "comparator": "active",
            "horizon_weeks": 8, "population": "erosive esophagitis"}
    good = _field_contract()
    assert eligibility.contract_ok(base, good) == (True, None)
    # same record, same fields, provisional anchor -> no score
    assert eligibility.contract_ok(base, dict(good, anchor_provisional=True)) == \
        (False, "anchor_provisional")
    # checked LAST: a real data problem still reports itself, not the anchor
    prov = dict(good, anchor_provisional=True)
    assert eligibility.contract_ok(dict(base, unit="nnt"), prov) == \
        (False, "contract_mismatch:unit")
    assert eligibility.contract_ok(dict(base, comparator=None), prov) == \
        (False, "incomplete_evidence")
    # an explicit false is not a gate
    assert eligibility.contract_ok(base, dict(good, anchor_provisional=False)) == (True, None)


def test_ppi_anchor_is_provisional_and_scores_nothing():
    """The PPI anchor is latent: 95/50 has never scored anything.

    All five records are label_sourced_noncomparable, so they stop before
    transform(). Proved rather than asserted from reading: an absurd anchor
    leaves the scoped response byte-identical. If this test ever fails, a PPI
    score has become reachable and the anchor must be re-derived first.
    """
    spec = eligibility.REGISTRY["objectives"][OBJECTIVE]["evidence"]
    assert spec.get("anchor_provisional") is True, "PPI anchor must stay flagged"
    before = json.dumps(asyncio.run(server.query_drugs(_req(objective=OBJECTIVE))),
                        sort_keys=True)
    orig = spec["anchor"]
    try:
        spec["anchor"] = {"best": 60, "worst": 59}
        after = json.dumps(asyncio.run(server.query_drugs(_req(objective=OBJECTIVE))),
                           sort_keys=True)
    finally:
        spec["anchor"] = orig
    assert before == after, "the PPI anchor reached an output; it is no longer latent"


def test_anchors_have_headroom_above_stored_values():
    """A ceiling at or below a stored value clamps to 10.0 and hides the gap
    between 'best available' and 'better than anything we have'. Required of
    every non-provisional objective; the PPI anchor fails it (95 < 95.4), which
    is part of why it is flagged."""
    for obj_id, spec in eligibility.REGISTRY["objectives"].items():
        ev = spec["evidence"]
        values = [recs[obj_id]["value"] for recs in eligibility.EVIDENCE["evidence"].values()
                  if obj_id in recs and recs[obj_id].get("value") is not None]
        if not values or ev.get("anchor_provisional"):
            continue
        best = (ev.get("anchor") or {}).get("best")
        assert best is not None and best > max(values), (obj_id, best, max(values))


def test_optional_contract_field_baseline_a1c():
    """D10: baseline_a1c constrains only the objectives that define it.

    It is NOT in CONTRACT_FIELDS: putting it there would make every PPI record
    incomplete over a diabetes-specific field. But once an objective defines it,
    a record without it is incomplete, never waved through.
    """
    contract = {"unit": "percentage_points", "comparators": ["placebo"],
                "horizon_weeks": {"min": 24, "max": 26},
                "populations": ["type 2 diabetes, monotherapy"],
                "baseline_a1c": {"min": 7.5, "max": 8.5}}
    base = {"value": 0.9, "unit": "percentage_points", "comparator": "placebo",
            "horizon_weeks": 24, "population": "type 2 diabetes, monotherapy"}
    ok, why = eligibility.contract_ok(dict(base, baseline_a1c=7.9), contract)
    assert ok and why is None, why
    ok, why = eligibility.contract_ok(dict(base, baseline_a1c=10.3), contract)
    assert not ok and why == "contract_mismatch:baseline_a1c", why
    for edge, want in ((7.5, True), (8.5, True), (7.4, False), (8.6, False)):
        ok, _ = eligibility.contract_ok(dict(base, baseline_a1c=edge), contract)
        assert ok is want, edge
    # defined by the contract but absent from the record: incomplete, not ranked
    ok, why = eligibility.contract_ok(dict(base), contract)
    assert not ok and why == "incomplete_evidence:baseline_a1c", why
    # an objective that does not define it is unaffected by its absence
    loose = {k: v for k, v in contract.items() if k != "baseline_a1c"}
    ok, why = eligibility.contract_ok(dict(base), loose)
    assert ok, why


def test_a1c_live_ranking_excludes_high_baseline():
    """The live effect of D10: pioglitazone's 10.3% trials are not ranked."""
    res = eligibility.assess(server.drugs, "glycemic_control_a1c", _patient())
    assert res["status"] == "ok"
    ranked = {r["drug"]["id"] for r in res["eligible_ranked"]}
    assert "pioglitazone" not in ranked
    assert ranked == {"alogliptin", "dapagliflozin", "empagliflozin", "ertugliflozin", "exenatide", "linagliptin", "saxagliptin", "sitagliptin"}
    reasons = {u["id"]: [r["rule"] for r in u["reasons"]] for u in res["eligible_unranked"]}
    assert reasons.get("pioglitazone") == ["contract_mismatch:baseline_a1c"], reasons
    # every ranked trial sits inside the band
    for r in res["eligible_ranked"]:
        b = eligibility.EVIDENCE["evidence"][r["drug"]["id"]]["glycemic_control_a1c"]["baseline_a1c"]
        assert 7.5 <= b <= 8.5, (r["drug"]["id"], b)


def test_points_higher_better_transform():
    """P2-5: absolute-difference transform, bounded and monotonic like the others.

    An unknown transform name returns None, which would leave every drug
    unscored instead of failing, so the name is part of the contract.
    """
    c = {"transform": "points_higher_better", "anchor": {"best": 2.0, "worst": 0.0}}
    assert eligibility.transform({"value": 0.0}, c) == 0.0
    assert eligibility.transform({"value": 2.0}, c) == 10.0
    # D9: the floor is 0.0 (no placebo-adjusted effect), so the score is
    # proportional to effect size and no drug scores 0 merely for being last in
    # the current set -- which is what a range-normalised floor would do.
    assert eligibility.transform({"value": 1.0}, c) == 5.0
    assert eligibility.transform({"value": 0.3}, c) == 1.5
    # the anchors this pins are the live ones
    live = eligibility.REGISTRY["objectives"]["glycemic_control_a1c"]["evidence"]["anchor"]
    assert live == {"best": 2.0, "worst": 0.0}, live
    assert eligibility.transform({"value": 1.6}, c) == 8.0   # pioglitazone's arm
    # bounded outside the anchors, monotonic inside. With the floor at 0.0 only
    # a drug WORSE than placebo is below it; 0.1 is now a real low score, not a
    # clamp, which is the point of the change.
    assert eligibility.transform({"value": 0.1}, c) == 0.5
    assert eligibility.transform({"value": -0.2}, c) == 0.0
    assert eligibility.transform({"value": 3.0}, c) == 10.0
    vals = [eligibility.transform({"value": v}, c) for v in (0.4, 0.8, 1.2, 1.6)]
    assert vals == sorted(vals), vals
    # degenerate or absent anchors fall back to neutral, never to None
    assert eligibility.transform({"value": 1.0}, {"transform": "points_higher_better"}) == 5.0
    assert eligibility.transform({"value": None}, c) is None
    # an unknown name still returns None (the failure mode this guards)
    assert eligibility.transform({"value": 1.0}, {"transform": "points_lower_better"}) is None


# --- Phase 3: /api/conditions + the render contract the UI depends on --------
def test_api_conditions_shape():
    """D-P3-1: the selector is built from this, so its shape is a contract."""
    res = asyncio.run(server.get_conditions())
    ids = [o["id"] for o in res["objectives"]]
    assert ids == sorted(set(ids)), "ids must be unique"
    assert OBJECTIVE in ids, ids
    assert ids == [o["id"] for o in sorted(res["objectives"], key=lambda o: o["display"])]
    for o in res["objectives"]:
        assert o["display"] and isinstance(o["eligible_classes"], list)
        ev = o["evidence"]
        assert set(ev) == {"outcome", "unit", "comparators", "horizon_weeks", "populations"}
    spec = next(o for o in res["objectives"] if o["id"] == OBJECTIVE)
    assert spec["eligible_classes"] == ["PPI"] and spec["evidence"]["unit"] == "percent"


def test_api_conditions_matches_registry():
    """No second source of truth: every registry objective is offered, and no other."""
    res = asyncio.run(server.get_conditions())
    assert {o["id"] for o in res["objectives"]} == set(eligibility.REGISTRY["objectives"])


def test_render_contract_both_paths():
    """D-P3-3: the page reads eligible_ranked ?? results, and status drives the
    banner. Both keys must therefore never be absent at once, and every status
    the page labels must be one the server can actually return."""
    LABELLED = {"objective_required", "no_rankable", "no_eligible", "unsupported", "ok"}
    req = dict(age=45, renal_function="normal", cv_risk="low", gi_risk="low",
               pain_type="none", drug_class="any", prioritize="balanced",
               pregnancy_status="not_pregnant", lactation="no", hepatic_function="normal")
    scoped = asyncio.run(server.query_drugs(QueryRequest(**req, objective=OBJECTIVE)))
    legacy = asyncio.run(server.query_drugs(QueryRequest(**req)))
    for res in (scoped, legacy):
        # Key presence, not truthiness: 0 ranked drugs is an answer, and the page
        # must read it as one (hence ?? in query-tool.html, not ||).
        assert isinstance(res.get("eligible_ranked", res.get("results")), list)
        assert res["status"] in LABELLED, res["status"]
        assert res["summary"]
        for key in ("excluded", "eligible_unranked"):
            for row in res[key]:
                assert row.get("name") or row.get("id")
                assert isinstance(row.get("reasons"), list)
    assert legacy["status"] == "objective_required"
    # Not vacuous: this patient is hard-gated, so both paths must list drugs with
    # reasons. The earlier assertions passed over empty lists before this.
    gated = dict(req, pregnancy_status="third_trimester", hepatic_function="severe")
    for res in (asyncio.run(server.query_drugs(QueryRequest(**gated, objective=OBJECTIVE))),
                asyncio.run(server.query_drugs(QueryRequest(**gated)))):
        assert res["excluded"], "a hard-gated patient must produce excluded rows"
        for row in res["excluded"]:
            assert row.get("name") and isinstance(row.get("reasons"), list) and row["reasons"]
    unknown = asyncio.run(server.query_drugs(
        QueryRequest(**req, objective="no_such_objective")))
    assert unknown["status"] == "unsupported" and unknown["summary"]
    # Every status the server emits must have a banner label in query-tool.html,
    # or an unlabelled one silently reads as "Recommendation".
    html = (ROOT / "api" / "query-tool.html").read_text(encoding="utf-8")
    import re as _re
    block = _re.search(r"const STATUS_LABEL = \{(.*?)\};", html, _re.S).group(1)
    labelled = set(_re.findall(r"(\w+):", block))
    emitted = set(_re.findall(r'"status": "(\w+)"|status = "(\w+)"', 
                              (ROOT / "api" / "server.py").read_text(encoding="utf-8")))
    emitted = {x for pair in emitted for x in pair if x} | {"ok", "no_rankable", "no_eligible",
                                                            "unsupported", "objective_required"}
    assert emitted <= labelled, f"statuses with no UI label: {sorted(emitted - labelled)}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"  FAIL {t.__name__}: {e}")
        except Exception as e:
            failed += 1
            print(f"  ERROR {t.__name__}: {e!r}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
