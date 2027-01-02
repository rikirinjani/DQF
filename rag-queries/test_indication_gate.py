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
# Stage 1d (2026-12-25): stated restrictions EXCLUDE as well. Hard-coded on
# purpose -- deriving them from eligibility's own tables would only check the
# tables against themselves.
PREG_RESTRICTED_IDS = {
    "apixaban", "atenolol", "atorvastatin", "canagliflozin", "candesartan",
    "captopril", "dapagliflozin", "empagliflozin", "enalapril", "ertugliflozin",
    "glyburide", "irbesartan", "lisinopril", "losartan", "olmesartan", "perindopril",
    "pitavastatin", "pravastatin", "ramipril", "rosiglitazone", "rosuvastatin",
    "simvastatin", "spironolactone", "telmisartan", "trandolapril", "valsartan",
}
# empagliflozin and dapagliflozin were label-sourced 2026-12-25 (user-approved):
# bare "C" -> the same "avoid - not recommended in pregnancy or in 2nd/3rd
# trimester (label)" string canagliflozin and ertugliflozin already carried. All
# four SGLT2 inhibitors now behave alike, which is the point of that apply.
# C/D: excluded in the THIRD trimester only, mirroring server._compute_safety.
# Nine NSAIDs plus metoprolol.
PREG_CD_IDS = {
    "aspirin", "celecoxib", "diclofenac", "ibuprofen", "indomethacin",
    "ketorolac", "meloxicam", "metoprolol", "naproxen", "piroxicam",
}
# A stated restriction at severe, from the drug's own label. rabeprazole joined
# on 2026-12-26: "Avoid use ... in patients with severe hepatic impairment"
# (8.6), hand-adjudicated in label_sourcing_hepatic_mapped11. It is the only
# gate change in that batch -- the other three PPIs became bare "caution".
HEP_RESTRICTED_IDS = {
    "apixaban", "canagliflozin", "celecoxib", "doxazosin", "edoxaban", "ertugliflozin",
    "rabeprazole", "rivaroxaban",
}
# Labels that name MODERATE impairment as well as severe (user decision 2026-12-31).
HEP_RESTRICTED_MODERATE_IDS = {"edoxaban", "rivaroxaban"}
# Label: stop two to four weeks before delivery. Third trimester only, like C/D.
PREG_DELIVERY_IDS = {"glimepiride", "glipizide"}
HEP_CI = {"atorvastatin", "rosuvastatin", "simvastatin", "pravastatin", "pitavastatin",
          "lovastatin", "carvedilol", "nebivolol", "methyldopa", "acarbose"}


def _ids(rows):
    return {r["id"] for r in rows}


def _rules(row):
    return {r["rule"] for r in row["reasons"] if r.get("state") == "failed"}


def test_legacy_no_patient_factors_unchanged():
    res = asyncio.run(server.query_drugs(_req()))
    assert res["excluded"] == [] and res["eligible_unranked"] == []
    assert set(res["hard_gates_applied"]) == {
        "pregnancy_x", "hepatic_contraindicated",
        "pregnancy_restricted", "hepatic_restricted", "renal_restricted"}


def test_legacy_pregnancy_x_excluded():
    res = asyncio.run(server.query_drugs(_req(pregnancy_status="third_trimester")))
    # Three sets, not one: category X, stated restrictions, and C/D in the
    # third trimester. Before stage 1d only PREG_X was excluded, which left the
    # ACE inhibitors, ARBs and statins ranked for a third-trimester patient.
    assert _ids(res["excluded"]) == PREG_X | PREG_RESTRICTED_IDS | PREG_CD_IDS | PREG_DELIVERY_IDS
    assert not (_ids(res["results"]) & _ids(res["excluded"])), "excluded drug was ranked"
    # the reason must name WHICH rule, so the audit trail distinguishes
    # "contraindicated" from "advised against"
    by_id = {r["id"]: r for r in res["excluded"]}
    for i in PREG_X:
        assert any(x["rule"] == "pregnancy_x" and x["state"] == "failed"
                   for x in by_id[i]["reasons"]), i
    for i in PREG_RESTRICTED_IDS | PREG_CD_IDS | PREG_DELIVERY_IDS:
        assert any(x["rule"] == "pregnancy_restricted" and x["state"] == "failed"
                   for x in by_id[i]["reasons"]), i
    # Three buckets, not two. Before the 2026-12-25 stage-1c fix no production
    # rule could return unknown, so eligible_unranked was always empty and
    # results + excluded happened to total 95. A drug whose pregnancy safety was
    # never assessed now lands in the third bucket, so the invariant worth
    # asserting is that every drug lands in exactly ONE of the three.
    unranked = res.get("eligible_unranked") or []
    assert len(res["results"]) + len(res["excluded"]) + len(unranked) == 95
    buckets = [_ids(res["results"]), _ids(res["excluded"]), _ids(unranked)]
    assert set.union(*buckets) == {d["id"] for d in server.drugs}
    for i in range(len(buckets)):
        for j in range(i + 1, len(buckets)):
            assert not (buckets[i] & buckets[j]), (i, j, buckets[i] & buckets[j])
    assert unranked, "no drug reached the unknown bucket in the legacy path"
    # Either pregnancy rule may be the one that fired: category X, or a stated
    # restriction. What must hold is that one of them did, and no OTHER rule
    # family is responsible for a pregnancy-only query.
    for row in res["excluded"]:
        fired = _rules(row)
        assert fired & {"pregnancy_x", "pregnancy_restricted"}, (row["id"], fired)
        assert not (fired & {"hepatic_contraindicated", "hepatic_restricted"}), row["id"]


def test_legacy_hepatic_contraindicated_excluded():
    res = asyncio.run(server.query_drugs(_req(hepatic_function="severe")))
    assert _ids(res["excluded"]) == HEP_CI | HEP_RESTRICTED_IDS
    _by = {r["id"]: r for r in res["excluded"]}
    for i in HEP_RESTRICTED_IDS:
        assert any(x["rule"] == "hepatic_restricted" and x["state"] == "failed"
                   for x in _by[i]["reasons"]), i
    assert "omeprazole" in _ids(res["results"])


def test_legacy_hepatic_mild_moderate_not_excluded():
    """Contraindications gate at severe only; at moderate just the two drugs whose
    label names moderate are excluded, and nothing is withheld that was ranked."""
    base = {r["id"]: r for r in asyncio.run(server.query_drugs(_req()))["results"]}
    for level in ("mild", "moderate"):
        res = asyncio.run(server.query_drugs(_req(hepatic_function=level)))
        gone = HEP_RESTRICTED_MODERATE_IDS if level == "moderate" else set()
        assert _ids(res["excluded"]) == gone, f"{level}: {_ids(res['excluded'])}"
        ranked = {r["id"]: r for r in res["results"]}
        # Every other drug stays ranked, HEP_UNKNOWN ones included: widening the
        # level guard instead of keying on the value would withhold them here.
        assert set(ranked) == set(base) - gone, (level, set(base) - gone - set(ranked))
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
    # Stage 1d: lovastatin is category X, and the other five carry "avoid - may
    # cause fetal harm; discontinue when pregnancy is recognized (label)", which
    # applies in ANY trimester -- not just the third. So the whole class goes.
    assert _ids(res["excluded"]) == {"lovastatin", "atorvastatin", "rosuvastatin",
                                     "simvastatin", "pravastatin", "pitavastatin"}
    assert res["results"] == []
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
    # Derive from what the gate ACTUALLY excluded for this patient, not from a
    # frozen pair of sets: before stage 1d this named 12 drugs and silently
    # skipped the 23 restricted ones, so a leak among them went unchecked.
    blocked_names = {r["name"] for r in res["excluded"]}
    assert len(blocked_names) > len(PREG_X | HEP_CI), (
        "the excluded set shrank below the old hard-coded pair -- check the gate")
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
        assert (state == "failed") == (
            d["id"] in PREG_X | HEP_CI | PREG_RESTRICTED_IDS
                      | PREG_CD_IDS | PREG_DELIVERY_IDS | HEP_RESTRICTED_IDS), d["id"]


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


# --- stage 1c: unknown safety reaches the gate from SHIPPED data ------------
# The pre-existing test_unknown_safety_withholds_ranking injects an artificial
# rule returning None. That proves the dispatcher handles unknown when someone
# supplies one; it does NOT prove a production rule ever produces one. Before
# the 2026-12-25 fix no production rule could, so the invariant at the top of
# eligibility.py was documentation only. These tests use real catalogue records
# and real patients, with no injected rule.

A1C = "glycemic_control_a1c"


def test_production_rule_returns_unknown_for_not_studied_hepatic():
    """sitagliptin's label says severe hepatic impairment was not studied.

    Review C2 listed it as 'Ranked, safety 9.0'. A not-studied fact is unknown,
    so it must withhold ranking rather than pass as safe.
    """
    drug = BY_ID["sitagliptin"]
    assert drug["hepatic_safety"] == "not studied in (severe) hepatic impairment (label)"
    res = eligibility._rule_hepatic_contraindicated(drug, _patient(hepatic_function="severe"))
    assert res is None, f"production rule returned {res!r}, not unknown"
    state, reasons = eligibility.evaluate(drug, A1C, _patient(hepatic_function="severe"))
    assert state == "eligible_unranked", state
    assert {r["rule"] for r in reasons} >= {"hepatic_contraindicated", "safety_unknown"}


def test_production_rule_returns_unknown_for_insufficient_pregnancy_data():
    """'insufficient human data' is an absent assessment, not FDA category C."""
    drug = BY_ID["pioglitazone"]
    assert drug["pregnancy_safety"] == "insufficient human data (label)"
    res = eligibility._rule_pregnancy_x(drug, _patient(pregnancy_status="third_trimester"))
    assert res is None, f"production rule returned {res!r}, not unknown"
    state, _ = eligibility.evaluate(drug, A1C, _patient(pregnancy_status="third_trimester"))
    assert state == "eligible_unranked", state


def test_absent_safety_field_is_unknown_not_a_default():
    """vildagliptin and gliclazide ship with all three safety fields null.

    test_no_null_safety_fields_left exempts them from completeness; they must
    still not pass the gate as though the facts were established.
    """
    for did in ("vildagliptin", "gliclazide"):
        d = BY_ID[did]
        assert d.get("pregnancy_safety") is None and d.get("hepatic_safety") is None
        assert eligibility._rule_pregnancy_x(d, _patient(pregnancy_status="third_trimester")) is None, did
        assert eligibility._rule_hepatic_contraindicated(
            d, _patient(hepatic_function="severe")) is None, did


def test_known_dispositions_are_unchanged():
    """Only unknown changed. A category, a stated restriction and a stated
    contraindication keep the disposition they had before the fix."""
    cases = [
        ("empagliflozin", "pregnancy_status", "pregnant", eligibility._rule_pregnancy_x, False),
        ("warfarin", "pregnancy_status", "pregnant", eligibility._rule_pregnancy_x, True),
    ]
    for did, pkey, pval, rule, want in cases:
        got = rule(BY_ID[did], _patient(**{pkey: pval}))
        assert got is want, f"{did}: {got!r} != {want!r}"
    # hepatic: 'safe' and 'caution' do not apply; 'contraindicated' does
    sev = _patient(hepatic_function="severe")
    byval = {}
    for d in server.drugs:
        byval.setdefault(d.get("hepatic_safety"), d)
    for val, want in (("safe", False), ("caution", False), ("contraindicated", True)):
        if val in byval:
            got = eligibility._rule_hepatic_contraindicated(byval[val], sev)
            assert got is want, f"hepatic_safety={val!r}: {got!r} != {want!r}"


def test_safety_vocabulary_is_total():
    """Every stored value must be classified explicitly.

    Unlisted values fall to unknown, which is safe but silent. This test makes a
    new string in drugs.json a visible failure instead.
    """
    missing = {"pregnancy_safety": set(), "hepatic_safety": set()}
    for d in server.drugs:
        pv = d.get("pregnancy_safety")
        if pv not in eligibility.PREG_KNOWN and pv not in eligibility.PREG_UNKNOWN:
            missing["pregnancy_safety"].add(repr(pv))
        hv = d.get("hepatic_safety")
        if hv not in eligibility.HEP_KNOWN and hv not in eligibility.HEP_UNKNOWN:
            missing["hepatic_safety"].add(repr(hv))
    assert not any(missing.values()), f"unclassified safety values: {missing}"
    # the two sets must not overlap, or membership order would decide the answer
    assert not (eligibility.PREG_KNOWN & eligibility.PREG_UNKNOWN)
    assert not (eligibility.HEP_KNOWN & eligibility.HEP_UNKNOWN)


def test_no_drug_is_eligible_while_a_rule_is_unknown():
    """The property, not just the state: if EITHER hard rule returns None for a
    patient, that drug must not come back eligible for any objective."""
    objs = [A1C, OBJECTIVE]
    conds = [dict(pregnancy_status="third_trimester"), dict(hepatic_function="severe"),
             dict(pregnancy_status="third_trimester", hepatic_function="severe")]
    seen, checked = set(), 0
    for d in server.drugs:
        for c in conds:
            pat = _patient(**c)
            unknown = [r["id"] for r in eligibility.HARD_RULES
                       if r["applies"](d, pat) is None]
            for o in objs:
                state, reasons = eligibility.evaluate(d, o, pat)
                seen.add(state)
                assert state in ("eligible", "eligible_unranked", "excluded"), state
                if unknown:
                    checked += 1
                    assert state != "eligible", (d["id"], o, c, unknown)
                    if state == "eligible_unranked":
                        rules = {x["rule"] for x in reasons}
                        assert set(unknown) <= rules, (d["id"], unknown, rules)
    assert checked, "no drug/patient pair had an unknown rule -- nothing was tested"
    assert "eligible_unranked" in seen, "no row reached eligible_unranked"


def test_scoped_query_withholds_without_imputing_scores():
    """End to end: under third trimester + severe hepatic the scoped handler
    answers without an exception, withheld candidates carry reasons and NO
    score, and whatever stays ranked still carries a real number.

    NOTE: three drugs remain ranked here, so this does not assert that no best
    option is named. Whether a stated restriction ("avoid ...", "not
    recommended") should also withhold is an open decision, not covered here.
    """
    req = QueryRequest(age=30, renal_function="normal", cv_risk="low", gi_risk="low",
                       pain_type="none", drug_class="any", prioritize="balanced",
                       pregnancy_status="third_trimester", lactation="no",
                       hepatic_function="severe", objective=A1C)
    res = server._query_scoped(req)
    unranked = res["eligible_unranked"]
    ranked = res["eligible_ranked"]
    # Status is NOT pinned to "ok" here. It was, and that only held because
    # empagliflozin and dapagliflozin were ranked on an unsourced bare "C"; once
    # they were label-sourced (2026-12-25) nothing is rankable for this patient
    # and the status is no_rankable. What must hold is the COUPLING -- "ok" means
    # something is ranked, and no_rankable means nothing is.
    assert res["status"] in ("ok", "no_rankable"), res["status"]
    assert (res["status"] == "ok") == bool(ranked), (res["status"], len(ranked))
    assert unranked, "nothing was withheld under third trimester + severe hepatic"
    # a withheld candidate carries reasons and NO score -- never an imputed number
    for r in unranked:
        assert "scores" not in r and "overall" not in r, r["id"]
        assert any(x["state"] == "unknown" for x in r["reasons"]), r["id"]
    # sitagliptin and exenatide are withheld on hepatic; the dipeptidyl group on pregnancy
    ids = {r["id"] for r in unranked}
    assert {"sitagliptin", "exenatide", "pioglitazone"} <= ids, sorted(ids)
    # whatever remains ranked must still carry a real score, not a placeholder.
    # NOTE this loop is vacuous when nothing is ranked, which is now the case for
    # THIS patient -- test_no_drug_is_eligible_while_a_rule_is_unknown covers the
    # ranked-with-a-real-score property across every drug and risk state.
    for r in ranked:
        assert isinstance(r["overall"], (int, float)), r["id"]



# --- stage 1d: a stated restriction EXCLUDES, and says which rule -----------

def test_stated_restriction_excludes_not_withholds():
    """"avoid" is a KNOWN fact. It must fail the gate, not land in unknown --
    safety_unknown would be a false reason for a drug whose label is explicit.

    Goes through hard_gate, NOT evaluate: most restricted drugs are mapped to
    no objective, so evaluate returns excluded on objective_mismatch before a
    safety rule ever runs, and the assertion would pass with the rules deleted.
    The registry itself is covered by the ertugliflozin case below.
    """
    pat = _patient(pregnancy_status="third_trimester")
    for i in ("enalapril", "atorvastatin", "lisinopril", "apixaban"):
        assert eligibility._rule_pregnancy_restricted(BY_ID[i], pat) is True, i
        state, reasons = eligibility.hard_gate(BY_ID[i], pat)
        assert state == "failed", (i, state, reasons)
        assert any(x["rule"] == "pregnancy_restricted" and x["state"] == "failed"
                   for x in reasons), (i, reasons)
        assert not any(x["rule"] == "safety_unknown" for x in reasons), i


def test_restricted_rules_are_registered_in_hard_rules():
    """The unit tests above call the rule functions directly, so they would
    still pass if the rules were never registered. This asserts the wiring, end
    to end, on the one restricted drug that IS mapped to an objective."""
    ids = [r["id"] for r in eligibility.HARD_RULES]
    assert "pregnancy_restricted" in ids and "hepatic_restricted" in ids, ids
    assert A1C in eligibility.mapped_objectives("ertugliflozin"), \
        "ertugliflozin is no longer mapped to A1c -- this test is then vacuous"
    state, reasons = eligibility.evaluate(
        BY_ID["ertugliflozin"], A1C, _patient(pregnancy_status="third_trimester"))
    assert state == "excluded", (state, reasons)
    assert any(x["rule"] == "pregnancy_restricted" for x in reasons), reasons
    # and the hepatic twin, same drug, same route
    state, reasons = eligibility.evaluate(
        BY_ID["ertugliflozin"], A1C, _patient(hepatic_function="severe"))
    assert state == "excluded", (state, reasons)
    assert any(x["rule"] == "hepatic_restricted" for x in reasons), reasons


def test_literal_D_and_avoid_string_behave_identically():
    """lisinopril stores 'D'; enalapril stores the 'avoid - fetal toxicity'
    string. Same class, same risk -- the gate must not split them on string
    formatting. This is why the rule classifies per value instead of per
    _norm_preg category."""
    pat = _patient(pregnancy_status="third_trimester")
    assert BY_ID["lisinopril"]["pregnancy_safety"] == "D"
    assert "avoid" in BY_ID["enalapril"]["pregnancy_safety"]
    assert (eligibility._rule_pregnancy_restricted(BY_ID["lisinopril"], pat)
            is eligibility._rule_pregnancy_restricted(BY_ID["enalapril"], pat) is True)


def test_apixaban_restriction_is_missed_by_category_normalisation():
    """apixaban's 'not recommended (label)' normalises to C, so a rule written
    against _norm_preg categories would rank it. The guard is that the stored
    value is classified directly."""
    assert eligibility._norm_preg(BY_ID["apixaban"]["pregnancy_safety"]) == "C"
    assert eligibility._rule_pregnancy_restricted(
        BY_ID["apixaban"], _patient(pregnancy_status="third_trimester")) is True


def test_cd_excludes_in_third_trimester_only():
    """C/D mirrors server._compute_safety, which penalises it by 6 at
    third_trimester (ductus closure) and by 2 otherwise. So the ten C/D drugs
    stay rankable in the first and second trimesters."""
    for i in sorted(PREG_CD_IDS):
        assert BY_ID[i]["pregnancy_safety"] == "C/D", i
        third = eligibility._rule_pregnancy_restricted(
            BY_ID[i], _patient(pregnancy_status="third_trimester"))
        first = eligibility._rule_pregnancy_restricted(
            BY_ID[i], _patient(pregnancy_status="first_trimester"))
        assert third is True and first is False, (i, third, first)
    # and not pregnant at all leaves every one of them alone
    for i in sorted(PREG_CD_IDS):
        assert eligibility._rule_pregnancy_restricted(BY_ID[i], _patient()) is False, i


def test_hepatic_restriction_follows_the_level_the_label_names():
    """Severe restricts every listed drug. Moderate restricts only the values that
    name moderate; for the rest it remains a score penalty in _compute_safety."""
    for i in sorted(HEP_RESTRICTED_IDS):
        assert eligibility._rule_hepatic_restricted(
            BY_ID[i], _patient(hepatic_function="severe")) is True, i
        for level in ("normal", "mild", "moderate"):
            assert eligibility._rule_hepatic_restricted(
                BY_ID[i], _patient(hepatic_function=level)) is (
                    level == "moderate" and i in HEP_RESTRICTED_MODERATE_IDS), (i, level)
    assert {i for i, d in BY_ID.items() if "moderate/severe" in str(d.get("hepatic_safety"))
            } == HEP_RESTRICTED_MODERATE_IDS
    assert eligibility.HEP_RESTRICTED_MODERATE <= eligibility.HEP_RESTRICTED


def test_child_pugh_b_only_label_is_unknown_at_severe():
    """dabigatran's label reports Child-Pugh B and says nothing about severe.
    Silence about severe is unknown, not "no problem at severe"."""
    raw = BY_ID["dabigatran"]["hepatic_safety"]
    assert raw == "moderate (Child-Pugh B): no consistent change (label)"
    assert raw in eligibility.HEP_UNKNOWN and raw not in eligibility.HEP_KNOWN
    assert eligibility._rule_hepatic_contraindicated(
        BY_ID["dabigatran"], _patient(hepatic_function="severe")) is None


def test_safety_vocabulary_sets_are_disjoint_and_total():
    """Three-way, not two: unknown, and within known, restricted vs not. Every
    stored value must be classified, so a new string cannot land silently."""
    E = eligibility
    assert not (E.PREG_UNKNOWN & E.PREG_KNOWN)
    assert not (E.HEP_UNKNOWN & E.HEP_KNOWN)
    # restricted is a SUBSET of known -- a restriction is a known fact
    assert E.PREG_RESTRICTED <= E.PREG_KNOWN, E.PREG_RESTRICTED - E.PREG_KNOWN
    assert E.PREG_RESTRICTED_THIRD_TRI <= E.PREG_KNOWN
    assert E.HEP_RESTRICTED <= E.HEP_KNOWN, E.HEP_RESTRICTED - E.HEP_KNOWN
    assert not (E.PREG_RESTRICTED & E.PREG_RESTRICTED_THIRD_TRI)
    for d in server.drugs:
        pv, hv = d.get("pregnancy_safety"), d.get("hepatic_safety")
        assert pv in E.PREG_UNKNOWN or pv in E.PREG_KNOWN, (d["id"], pv)
        assert hv in E.HEP_UNKNOWN or hv in E.HEP_KNOWN, (d["id"], hv)


def test_every_class_member_excluded_answers_without_a_best_option():
    """Statin + third trimester now excludes all six. The legacy handler must
    answer without an exception and must NOT name a best option."""
    res = asyncio.run(server.query_drugs(
        _req(drug_class="Statin", pregnancy_status="third_trimester")))
    assert res["results"] == []
    assert len(res["excluded"]) == 6
    assert not res.get("eligible_unranked")
    # "best_option" is NOT a response key -- grep server.py, it appears nowhere.
    # The recommendation lives in the summary TEXT, so that is what must not
    # name a winner. Asserting `"best_option" not in res` was vacuous.
    summary = res.get("summary") or ""
    assert summary, "no summary was produced for an all-excluded class"
    assert "Best option" not in summary, summary
    assert "No eligible option" in summary, summary


def test_restriction_never_makes_a_drug_more_permissive():
    """Stage 1d may only move a drug toward exclusion. For every drug and every
    risk state, a drug the gate excludes must never also appear as ranked, and
    a restricted drug must never come back eligible."""
    conds = [dict(pregnancy_status=t) for t in
             ("first_trimester", "second_trimester", "third_trimester")]
    conds += [dict(hepatic_function="severe"),
              dict(pregnancy_status="third_trimester", hepatic_function="severe")]
    checked = 0
    for d in server.drugs:
        for c in conds:
            pat = _patient(**c)
            restricted = (eligibility._rule_pregnancy_restricted(d, pat) is True
                          or eligibility._rule_hepatic_restricted(d, pat) is True)
            # hard_gate, not evaluate: an unmapped drug is excluded on
            # objective_mismatch regardless of safety, which would make this
            # pass with the rules removed.
            state, reasons = eligibility.hard_gate(d, pat)
            if restricted:
                checked += 1
                assert state == "failed", (d["id"], c, state, reasons)
    assert checked, "no drug was restricted under any condition -- nothing tested"



# --- the no_rankable summary must name the RIGHT cause ----------------------
# Regression guard for 2026-12-25: the summary said "lack compatible evidence"
# for drugs withheld purely on safety. api/server.py:935 required the reasons to
# be EXACTLY {noncomparable_evidence} for the precise wording and sent
# everything else to one generic evidence sentence.

def _scoped(objective, **patient):
    base = dict(age=32, renal_function="normal", cv_risk="low", gi_risk="low",
                pain_type="none", prioritize="balanced", pregnancy_status="not_pregnant",
                lactation="no", hepatic_function="normal", objective=objective)
    base.update(patient)
    return server._query_scoped(server.QueryRequest(**base))


def test_summary_names_safety_when_only_safety_withheld():
    """The exact case that was wrong. Every unranked row here carries only
    safety rules, so the summary must not blame the evidence."""
    res = _scoped(A1C, pregnancy_status="third_trimester")
    assert res["status"] == "no_rankable", res["status"]
    rules = {r["rule"] for u in res["eligible_unranked"] for r in u["reasons"]}
    safety_ids = {r["id"] for r in eligibility.HARD_RULES} | {"safety_unknown"}
    assert rules and rules <= safety_ids, rules      # the premise of this test
    summary = res["summary"]
    assert "safety" in summary.lower(), summary
    assert "compatible evidence" not in summary, summary
    assert "cannot be compared" not in summary, summary


def test_summary_still_names_evidence_when_only_evidence():
    """Unchanged behaviour: the precise noncomparable wording must survive."""
    res = _scoped(OBJECTIVE)
    assert res["status"] == "no_rankable", res["status"]
    rules = {r["rule"] for u in res["eligible_unranked"] for r in u["reasons"]}
    assert rules == {"noncomparable_evidence"}, rules
    assert "cannot be compared head to head" in res["summary"], res["summary"]
    assert "safety" not in res["summary"].lower(), res["summary"]


def test_summary_names_both_when_reasons_are_mixed():
    """Mixed is unreachable from shipped data, so it is reached with an injected
    hard rule -- the same device test_legacy_unknown_safety_withheld uses."""
    rule = {"id": "test_mixed_summary",
            "applies": lambda d, p: None if d["id"] == "omeprazole" else False}
    eligibility.HARD_RULES.append(rule)
    try:
        res = _scoped(OBJECTIVE)
    finally:
        eligibility.HARD_RULES.remove(rule)
    assert res["status"] == "no_rankable", res["status"]
    rules = {r["rule"] for u in res["eligible_unranked"] for r in u["reasons"]}
    assert "test_mixed_summary" in rules and "noncomparable_evidence" in rules, rules
    summary = res["summary"]
    assert "safety" in summary.lower() and "evidence" in summary.lower(), summary


def test_summary_safety_side_is_derived_from_the_registry():
    """A rule added to HARD_RULES must count as SAFETY without the summary code
    being edited. The old code hard-coded one evidence id and defaulted
    everything else to an evidence sentence, which is how a safety reason came to
    be described as missing evidence."""
    rule = {"id": "a_brand_new_rule_nobody_listed", "applies": lambda d, p: None}
    eligibility.HARD_RULES.append(rule)
    try:
        res = _scoped(A1C)
    finally:
        eligibility.HARD_RULES.remove(rule)
    # every drug is now safety-unknown, so nothing ranks and nothing is evidence-unranked
    assert res["status"] == "no_rankable", res["status"]
    rules = {r["rule"] for u in res["eligible_unranked"] for r in u["reasons"]}
    assert "a_brand_new_rule_nobody_listed" in rules, rules
    assert "safety" in res["summary"].lower(), res["summary"]
    assert "compatible evidence" not in res["summary"], res["summary"]


def test_summary_never_blames_evidence_for_a_safety_only_withholding():
    """The property, across every objective and risk state: if the unranked rows
    carry only safety reasons, the summary must not mention evidence."""
    checked = 0
    for obj in (A1C, OBJECTIVE):
        for pat in (dict(pregnancy_status="third_trimester"),
                    dict(pregnancy_status="first_trimester"),
                    dict(hepatic_function="severe"),
                    dict(pregnancy_status="third_trimester", hepatic_function="severe")):
            res = _scoped(obj, **pat)
            if res["status"] != "no_rankable":
                continue
            rules = {r["rule"] for u in res["eligible_unranked"] for r in u["reasons"]}
            safety_ids = {r["id"] for r in eligibility.HARD_RULES} | {"safety_unknown"}
            if rules and rules <= safety_ids:
                checked += 1
                low = res["summary"].lower()
                assert "evidence" not in low, (obj, pat, res["summary"])
                assert "safety" in low, (obj, pat, res["summary"])
    assert checked, "no safety-only no_rankable case occurred -- nothing was tested"


def test_pregnancy_label_advice_values():
    """User-approved label values: advice ranks; stop-before-delivery excludes late."""
    for i in ("pantoprazole", "lansoprazole"):
        for t in ("first_trimester", "second_trimester", "third_trimester"):
            assert eligibility._rule_pregnancy_restricted(
                BY_ID[i], _patient(pregnancy_status=t)) is False, (i, t)
    for i in sorted(PREG_DELIVERY_IDS):
        for t, want in (("first_trimester", False), ("second_trimester", False),
                        ("third_trimester", True)):
            assert eligibility._rule_pregnancy_restricted(
                BY_ID[i], _patient(pregnancy_status=t)) is want, (i, t)


def _preg_concerns(drug, status):
    """Worst case for the display cap: every other patient risk is switched on."""
    return server._generate_concerns(
        drug, dict.fromkeys(("target", "selectivity", "efficacy", "safety", "convenience", "pk"), 1.0),
        "high", "high", "severe", "acute", status, "yes", "severe")


def test_pregnancy_warning_wording_and_cap():
    """Label-specific wording is shown, and no pregnancy warning is lost to the 4-item cap."""
    want = {
        "pantoprazole": "Pregnancy: label advises of potential fetal harm",
        "lansoprazole": "Pregnancy: label advises of potential fetal harm",
        "glimepiride": "Pregnancy: stop before delivery (see label for timing)",
        "glipizide": "Pregnancy: stop before delivery (see label for timing)",
        "rivaroxaban": "Pregnancy: obstetric bleeding risk",
        "enoxaparin": "Pregnancy: clot risk with mechanical heart valves",
    }
    for i, text in want.items():
        assert text in _preg_concerns(BY_ID[i], "second_trimester"), i
        assert not [c for c in _preg_concerns(BY_ID[i], "not_pregnant") if "regnancy" in c], i
    # Every mapped string must be a value the gate knows, or it could never be shown.
    assert set(server.PREG_LABEL_CONCERNS) <= eligibility.PREG_KNOWN
    generic = 0
    for i in ("ibuprofen", "aspirin", "diclofenac", "meloxicam"):
        got = _preg_concerns(BY_ID[i], "second_trimester")
        generic += any(c.startswith("Pregnancy caution") for c in got)
    assert generic == 4, generic


def test_celecoxib_halve_dose_at_moderate():
    """Label: halve the dose at moderate, not recommended at severe. Sourcing the
    severe half must not make celecoxib look safer at moderate than "caution" did."""
    drug = BY_ID["celecoxib"]
    text = "Moderate liver impairment: label says halve the dose"
    assert set(server.HEP_MODERATE_DOSE_CONCERNS) <= eligibility.HEP_RESTRICTED
    assert drug["hepatic_safety"] in server.HEP_MODERATE_DOSE_CONCERNS
    plain = dict(drug, hepatic_safety="caution")
    for level in ("normal", "mild", "moderate"):
        args = ("low", "low", "normal", 45, "not_pregnant", "no", level)
        assert server._compute_safety(drug, *args) == server._compute_safety(plain, *args), level
    scores = dict.fromkeys(("target", "selectivity", "efficacy", "safety", "convenience", "pk"), 1.0)
    # Every other risk switched on: the dose instruction must survive the 4-item cap.
    for preg in ("not_pregnant", "first_trimester"):
        for level in ("normal", "mild", "moderate"):
            got = server._generate_concerns(
                drug, scores, "high", "high", "severe", "acute", preg, "yes", level)
            assert (text in got) is (level == "moderate"), (preg, level, got)


def test_organ_risk_warnings_are_never_hidden():
    """The 4-item cap may drop dosing and efficacy notes, never a warning about the
    patient's own GI, CV, renal or hepatic risk. Every other risk is switched on."""
    liver = 0
    for i, d in sorted(BY_ID.items()):
        scores = dict.fromkeys(("target", "selectivity", "efficacy", "safety", "convenience", "pk"), 1.0)
        for preg in ("not_pregnant", "first_trimester", "third_trimester"):
            got = server._generate_concerns(
                d, scores, "high", "high", "severe", "inflammatory", preg, "yes", "moderate")
            l3, want = d["l3_systems"], set()
            if d["class"] == "NSAID":
                want |= {t for t, k, n in (("GI risk", "gi_risk", 2), ("CV risk", "cv_risk", 2),
                                           ("Renal risk", "renal_risk", 1)) if server._num(l3.get(k)) >= n}
            if d["class"] == "Mucosal Protectant":
                want.add("Aluminum toxicity (CKD)")
            if d.get("hepatic_safety") == "caution":
                want.add("Caution in hepatic impairment")
                liver += 1
            assert want <= set(got), (i, preg, want - set(got))
    assert liver, "no caution-grade drug was tested"


def test_label_hepatic_and_lactation_values_package_a():
    """19 label-read cells (2027-01-02). Each must still warn or cost a point."""
    avoid = ("lisinopril", "irbesartan", "apixaban", "dabigatran", "edoxaban",
             "dapagliflozin", "empagliflozin", "diltiazem")
    choose = ("losartan", "hydrochlorothiazide", "chlorthalidone", "ibuprofen")
    scores = dict.fromkeys(("target", "selectivity", "efficacy", "safety", "convenience", "pk"), 1.0)

    def safety(i, lact, hep):
        return server._compute_safety(BY_ID[i], "low", "low", "normal", 45, "not_pregnant", lact, hep)

    def concerns(i, lact, hep):
        return server._generate_concerns(
            BY_ID[i], scores, "high", "high", "severe", "acute", "not_pregnant", lact, hep)

    for i in ("hydrochlorothiazide", "chlorthalidone", "ranitidine", "dulaglutide", "liraglutide"):
        for level, cost in (("mild", 1), ("moderate", 2), ("severe", 2)):
            assert safety(i, "no", "normal") - safety(i, "no", level) == cost, (i, level)
        assert "Caution in hepatic impairment" in concerns(i, "no", "moderate"), i
    for i in avoid:
        assert safety(i, "no", "normal") - safety(i, "yes", "normal") == 4, i
        assert any(c.startswith("Avoid while breastfeeding") for c in concerns(i, "yes", "normal")), i
    for i in choose:
        assert BY_ID[i]["lactation_safety"] == "caution - discontinue nursing or the drug (label)", i
    for i in choose + ("ranitidine", "sucralfate"):
        assert safety(i, "no", "normal") - safety(i, "yes", "normal") == 1, i


def test_hepatic_label_values_by_level():
    """Below severe a label value costs what the label says at that level; missing is never safe."""
    def pen(i, lvl):
        f = lambda h: server._compute_safety(BY_ID[i], "none", "none", "normal", 50, "not_pregnant", False, h)
        return f("normal") - f(lvl)
    for i in ("rabeprazole", "canagliflozin", "ertugliflozin", "valsartan"):
        assert (pen(i, "mild"), pen(i, "moderate")) == (0, 0), i
    assert (pen("apixaban", "mild"), pen("apixaban", "moderate")) == (0, 2)
    for i in ("doxazosin", "rivaroxaban", "edoxaban", "sitagliptin", "dabigatran",
              "atenolol", "terazosin", "clonidine", "hydralazine", "vildagliptin", "gliclazide"):
        assert (pen(i, "mild"), pen(i, "moderate")) == (1, 2), i
    assert server._norm_hep("a value nobody listed", "mild") == "caution"
    assert server._norm_hep(None, "severe") == "caution"
    res = eligibility._rule_hepatic_contraindicated(BY_ID["valsartan"], _patient(hepatic_function="severe"))
    assert res is None, res      # None = not known, so the gate withholds it
    for i in ("apixaban", "doxazosin"):
        assert BY_ID[i]["hepatic_safety"] in eligibility.HEP_RESTRICTED, i
    # "safe" below severe was read off these labels one by one: a new holder must be too.
    assert {i for i, d in BY_ID.items()
            if "safe" in server.HEP_LABEL_LEVELS.get(d.get("hepatic_safety"), ())} == {
        "rabeprazole", "canagliflozin", "ertugliflozin", "valsartan", "apixaban"}


def test_olmesartan_stricter_label_section_governs():
    """8.2 says choose nursing or the drug; 17 says do not breastfeed. The stricter one is stored."""
    d = BY_ID["olmesartan"]
    assert d["lactation_safety"] == "avoid - breastfeeding not recommended (label)"
    f = lambda lact: server._compute_safety(d, "none", "none", "normal", 50, "not_pregnant", lact, "normal")
    assert f("no") - f("yes") == 4, (f("no"), f("yes"))


def test_renal_values_match_the_approved_table():
    """All 95 stored values, and what the rule does with them at every level."""
    path = Path(__file__).parent / "curation" / "renal_rules_APPROVED.json"
    table = {o["id"]: o for o in json.load(open(path, encoding="utf-8"))["drugs"]}
    assert set(table) == set(BY_ID) and len(table) == 95
    assert not eligibility.REN_KNOWN & eligibility.REN_UNKNOWN
    want = {"exclude": True, "withhold": None}
    for i, d in BY_ID.items():
        raw, row = d.get("renal_safety"), table[i]
        assert raw == row["stored_value"], i
        assert raw in eligibility.REN_KNOWN or raw in eligibility.REN_UNKNOWN, (i, raw)
        got = {lv: eligibility._rule_renal_restricted(d, _patient(renal_function=lv))
               for lv in ("normal", "mild", "moderate", "severe")}
        assert got["normal"] is False and got["mild"] is False, i
        assert got["severe"] is want.get(row["severe"], False), (i, got)
        assert got["moderate"] is want.get(row["moderate"], False), (i, got)
    for raw in (None, "a value nobody listed"):
        fake = dict(BY_ID["linagliptin"], renal_safety=raw)
        assert eligibility._rule_renal_restricted(fake, _patient(renal_function="severe")) is None


def test_renal_rule_is_wired_and_says_why():
    """Both routes, with the reason in words next to the rule id."""
    for objective in (None, A1C):
        for level, key, state, text in (
                ("severe", "excluded", "failed", "eGFR below 45: not recommended for lowering glucose (label)"),
                ("moderate", "eligible_unranked", "unknown", "limit falls inside moderate (30-59): eGFR below 45")):
            kw = dict(renal_function=level, drug_class="any")
            if objective:
                kw["objective"] = objective
            res = asyncio.run(server.query_drugs(_req(**kw)))
            row = next(r for r in res[key] if r["id"] == "dapagliflozin")
            hit = [r for r in row["reasons"] if r["rule"] == "renal_restricted"]
            assert len(hit) == 1 and hit[0]["state"] == state, (objective, level, row)
            assert hit[0]["detail"].startswith(text), hit


def test_renal_warnings_show_at_severe_only_and_survive_the_cap():
    scores = dict.fromkeys(("target", "selectivity", "efficacy", "safety", "convenience", "pk"), 1.0)
    n = 0
    for i, d in BY_ID.items():
        text = server.REN_SEVERE_CONCERNS.get(d["renal_safety"])
        for level in ("normal", "mild", "moderate", "severe"):
            got = server._generate_concerns(d, scores, "high", "high", level, "inflammatory",
                                            "third_trimester", "yes", "moderate")
            kidney = [c for c in got if c.startswith("Severe kidney impairment")]
            assert kidney == ([text] if text and level == "severe" else []), (i, level, kidney)
            n += bool(kidney)
    assert n == 54, n


def test_a1c_trials_that_do_not_fit_the_kidney_level_are_not_ranked():
    """The approved four, at their level only, and nobody else changes."""
    want = {"severe": {"sitagliptin", "saxagliptin", "alogliptin"}, "moderate": {"empagliflozin"}}
    stored = {(i, lv) for i, recs in eligibility.EVIDENCE["evidence"].items()
              for r in recs.values() for lv in r.get("not_rankable_at_renal", {})}
    assert stored == {(i, lv) for lv, ids in want.items() for i in ids}, stored
    for level in ("normal", "mild", "moderate", "severe"):
        res = _scoped(A1C, renal_function=level)
        rule = "trial_does_not_fit_kidney_level"
        hit = {r["id"]: r["reasons"] for r in res["eligible_unranked"]
               if any(x["rule"] == rule for x in r["reasons"])}
        assert set(hit) == want.get(level, set()), (level, hit)
        assert all(r[0]["detail"] for r in hit.values())
        ranked = [r["id"] for r in res["eligible_ranked"]]
        assert ranked[0] == "linagliptin" or level in ("normal", "mild"), (level, ranked)
        assert not set(hit) & set(ranked)
        if level == "severe":
            assert ranked == ["linagliptin"], ranked
        if level == "moderate":
            assert {"sitagliptin", "saxagliptin", "alogliptin"} <= set(ranked), ranked


def test_moderate_kidney_warnings_match_the_approved_table():
    """Each approved text shows at moderate, only there, and pushes nothing off the list."""
    path = Path(__file__).parent / "curation" / "renal_moderate_warnings_APPROVED.json"
    want = {o["id"]: o["warning"] for o in json.load(open(path, encoding="utf-8"))["drugs"]}
    have = {d["id"]: d["renal_moderate_warning"] for d in server.drugs if "renal_moderate_warning" in d}
    assert have == want and len(want) == 23
    assert not {"linagliptin", "valsartan"} & set(have)
    for d in server.drugs:
        bare = {k: v for k, v in d.items() if k != "renal_moderate_warning"}
        for level in ("normal", "mild", "moderate", "severe"):
            for hep in ("normal", "moderate"):
                args = ({"efficacy": 5}, "high", "high", level, "none", "not_pregnant", "no", hep)
                got, before = server._generate_concerns(d, *args), server._generate_concerns(bare, *args)
                added = [want[d["id"]]] if level == "moderate" and d["id"] in want else []
                assert [c for c in got if c not in before] == added, (d["id"], level, got)
                assert [c for c in got if c not in added] == before, (d["id"], level)


def test_acarbose_creatinine_limit_withholds_at_moderate():
    """Creatinine is not asked for, so moderate is unknown, and the reason says "may"."""
    for cls in ("any", "Diabetes"):
        for level, key in (("mild", None), ("moderate", "eligible_unranked"), ("severe", "excluded")):
            res = asyncio.run(server.query_drugs(_req(renal_function=level, drug_class=cls)))
            assert ("acarbose" in {r["id"] for r in res["results"]}) == (key is None), (cls, level)
            if key:
                row = next(r for r in res[key] if r["id"] == "acarbose")
                text = next(r["detail"] for r in row["reasons"] if r["rule"] == "renal_restricted")
                want = "serum creatinine above 2 mg/dL: not recommended (label)"
                assert text == ("limit may fall inside moderate (30-59): " if level == "moderate" else "") + want


def test_moderate_kidney_warning_reaches_both_answers():
    """End to end, on the class route and the A1c route."""
    base = dict(age=55, renal_function="moderate", cv_risk="low", gi_risk="low", pain_type="none",
                prioritize="balanced", pregnancy_status="not_pregnant", lactation="no",
                hepatic_function="normal")
    legacy = asyncio.run(server.query_drugs(QueryRequest(drug_class="Statin", **base)))
    scoped = asyncio.run(server.query_drugs(QueryRequest(drug_class="any", objective=A1C, **base)))
    for rows, i in ((legacy["results"], "pitavastatin"), (scoped["eligible_ranked"], "alogliptin")):
        row = next(r for r in rows if r["id"] == i)
        assert BY_ID[i]["renal_moderate_warning"] in row["concerns"], (i, row["concerns"])


def test_ranitidine_withdrawal_is_never_hidden():
    for level in ("normal", "mild", "moderate", "severe"):
        for hep in ("normal", "mild", "moderate"):
            got = server._generate_concerns(BY_ID["ranitidine"], {"efficacy": 5}, "high", "high", level,
                                            "none", "first_trimester", "yes", hep)
            assert "Withdrawn (NDMA)" in got, (level, hep, got)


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
