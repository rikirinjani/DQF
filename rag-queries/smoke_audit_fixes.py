#!/usr/bin/env python3
"""Regression checks for the 10 external-audit fixes (commit fde0203).

RECONSTRUCTION (2026-12-23) from the fde0203 diff and commit message: the
original smoke_audit_fixes.py (18 checks) lived only in Temp and was lost, so
the check count here is not comparable with the "18/18" in older records.

Behaviour checks use synthetic records, never live drugs.json values, so data
edits cannot break them; expected values are ones the pre-fix code got wrong
unless marked "control". Checks marked "source" read the code because the fix
has no output that can be isolated.

Run: python rag-queries/smoke_audit_fixes.py   (needs fastapi, pydantic)
Exits non-zero if any check fails.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "rag-queries"))

import classifier_audit  # noqa: E402
import extract_l3  # noqa: E402
import merge_l3  # noqa: E402
import server  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FAILS = []
COUNT = 0


def check(name, fn, want):
    """fn is called here so that a crash is reported as a failed check."""
    global COUNT
    COUNT += 1
    try:
        got = fn()
    except Exception as e:  # noqa: BLE001
        got = f"{type(e).__name__}: {e}"
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}: {name}" + ("" if ok else f" | got {got!r}, want {want!r}"))
    if not ok:
        FAILS.append(name)


def drug(cls, l1=None, l2=None, l3=None, l4=None, **top):
    d = {"id": "synthetic", "name": "Synthetic", "class": cls,
         "pregnancy_safety": "B", "lactation_safety": "safe", "hepatic_safety": "safe",
         "l1_binding": {"mechanism": "", "selectivity": ""},
         "l2_pk": {"half_life_h": 5, "renal_excretion_pct": 10, "bioavailability": 50,
                   "special": ""},
         "l3_systems": {}, "l4_clinical": {"indications": []}}
    for key, extra in (("l1_binding", l1), ("l2_pk", l2), ("l3_systems", l3), ("l4_clinical", l4)):
        d[key].update(extra or {})
    d.update(top)
    return d


def safety(d, preg="not_pregnant", lact="no"):
    return server._compute_safety(d, "low", "low", "normal", 45, preg, lact, "normal")


def efficacy(d, pain="inflammatory", cv="low"):
    return server._compute_efficacy(d, pain, cv)


SRC = (ROOT / "rag-queries" / "extract_l3.py").read_text(encoding="utf-8")
SERVER_SRC = (ROOT / "api" / "server.py").read_text(encoding="utf-8")

print("=== F1 _score_risk saturation ===")
ONE_HIT = [{"text": "synthetic was linked to bleeding."}]
check("default=2, one keyword stays at 2",
      lambda: extract_l3._score_risk(ONE_HIT, ["bleeding"], default=2), 2)
check("control: default=1, one keyword gives 2",
      lambda: extract_l3._score_risk(ONE_HIT, ["bleeding"], default=1), 2)

print("=== F2 dead branches ===")
check("sucralfate-class ddi_risk=3 costs 2 points against ddi_risk=1",
      lambda: safety(drug("Mucosal Protectant", l3={"ddi_risk": 1}))
      - safety(drug("Mucosal Protectant", l3={"ddi_risk": 3})), 2.0)
check("'COX-2 selective' scores 8 for inflammatory pain",
      lambda: server._compute_mechanism(
          drug("NSAID", l1={"selectivity": "COX-2 selective"}), "inflammatory", "low"), 8)

print("=== F3 null safety ===")
check("NSAID with null NNT scores as the 4.0 fallback",
      lambda: efficacy(drug("NSAID", l4={"nnt_50_pain_relief": None}))
      == efficacy(drug("NSAID", l4={"nnt_50_pain_relief": {"value": 4.0}})), True)
# fde0203 used a 40.0 fallback (scoring 9.0); 667fd49 (RES-01) replaced it with neutral 5.0.
check("statin with null NNT is neutral, never best in class",
      lambda: efficacy(drug("Statin", l4={"nnt_mace_5yr": {"value": None}}), "none", "high"), 5.0)
NULL_PK = {"half_life_h": None, "renal_excretion_pct": None, "bioavailability": None}
check("PPI with null PK fields stays neutral",
      lambda: server._compute_pk(drug("PPI", l2=NULL_PK), 45, "moderate"), 5.0)
check("null l3 risks do not crash safety",
      lambda: isinstance(safety(drug("PPI", l3={"cdi_risk": None, "ddi_risk": None})), float), True)

print("=== F4 pregnancy / lactation narratives ===")
check("'contraindicated (label)' is penalised like category X",
      lambda: safety(drug("H2RA", pregnancy_safety="contraindicated (label)"), "third_trimester")
      == safety(drug("H2RA", pregnancy_safety="X"), "third_trimester")
      < safety(drug("H2RA", pregnancy_safety="C"), "third_trimester"), True)
check("'compatible (label)' does not crash and equals 'safe'",
      lambda: safety(drug("H2RA", lactation_safety="compatible (label)"), lact="yes")
      == safety(drug("H2RA"), lact="yes"), True)
check("null lactation data is caution (1 point), never safe",
      lambda: safety(drug("H2RA"), lact="yes")
      - safety(drug("H2RA", lactation_safety=None), lact="yes"), 1.0)

print("=== F5 H2RA renal penalty applied once ===")
check("moderate impairment, 70% renal clearance: 5 - 2 = 3",
      lambda: server._compute_pk(
          drug("H2RA", l2={"half_life_h": 2, "renal_excretion_pct": 70}), 45, "moderate"), 3.0)

print("=== F6 risk polarity (source) ===")
for dim in ("renal_toxicity_risk", "aluminum_exposure"):
    calls = re.findall(r'profile\["%s"\]\s*=\s*_score_risk\((.*?)drug_name=drug_name\)' % dim, SRC, re.S)
    check(f"{dim}: call found, no adverse_context_terms argument",
          lambda c=calls: bool(c) and not any("adverse_context_terms=" in x for x in c), True)

print("=== F7 CYP2C19 range ===")
check("'CYP2C19 (60-80%)' gives the midpoint 70",
      lambda: extract_l3._extract_cyp2c19([{"text": "Metabolised by CYP2C19 (60-80%)."}]), 70)
check("control: '70% via CYP2C19' gives 70",
      lambda: extract_l3._extract_cyp2c19([{"text": "Cleared 70% via CYP2C19."}]), 70)
# Verb AND preposition together — the docstring's own example, missed until 2026-12-23.
for phrase, want in (
        ("It is 70% metabolized via CYP2C19.", 70),
        ("About 70% is metabolised by CYP2C19.", 70),
        ("Roughly 25% of the dose is cleared through CYP2C19.", 25),
        ("CYP2C19 accounts for 60% of the metabolism.", 60),   # pattern 2, unchanged
):
    check(f"extracts {want} from {phrase!r}",
          lambda p=phrase: extract_l3._extract_cyp2c19([{"text": p}]), want)
check("a bare '80% CYP2C19' is not pattern 1 (strict superset of the old regex)",
      lambda: extract_l3._extract_cyp2c19(
          [{"text": "The drug inhibited 80% CYP2C19 activity."}], drug_id="omeprazole"), 70)

print("=== G2 CYP2C19 pattern 2 is sentence-scoped (2026-12-23) ===")
# Each of these used to be read as the metabolism fraction. 70 = the omeprazole
# default, i.e. the extractor declined and fell through.
for phrase, want in (
        ("CYP2C19 poor metabolisers showed a 300% higher AUC.", 70),
        ("No CYP2C19 involvement; 90% renal clearance.", 70),
        ("CYP2C19 metabolism gave a 3-fold, 250% exposure increase.", 70),
        ("CYP2C19 inhibition raised the AUC by 80%.", 70),
        ("Genotype affected 40% of patients taking the CYP2C19 substrate.", 70),
        # still extracted: unambiguous metabolism fraction
        ("CYP2C19 accounts for 60% of the metabolism.", 60),
        ("Hepatic metabolism is 55% CYP2C19-mediated.", 55),
):
    check(f"{want} from {phrase!r}",
          lambda p=phrase: extract_l3._extract_cyp2c19([{"text": p}], drug_id="omeprazole"), want)
check("62.5% is read whole, not as 5 (decimal capture)",
      lambda: extract_l3._extract_cyp2c19(
          [{"text": "CYP2C19 accounts for 62.5% of the metabolism."}], drug_id="omeprazole"), 62)
check("a percentage over 100 in the sentence makes it ambiguous, so declined",
      lambda: extract_l3._extract_cyp2c19(
          [{"text": "CYP2C19 metabolism: 150% of control and 60% of the dose."}],
          drug_id="omeprazole"), 70)
check("a sentence with two plausible percentages is ambiguous, so declined",
      lambda: extract_l3._extract_cyp2c19(
          [{"text": "CYP2C19 metabolism was 30% in one group and 60% in another."}],
          drug_id="omeprazole"), 70)
check("no drug default and nothing extractable returns None",
      lambda: extract_l3._extract_cyp2c19(
          [{"text": "CYP2C19 poor metabolisers showed a 300% higher AUC."}]), None)

print("=== F8 monotherapy suggestion, critical warnings, sort ===")
REG = {"conditions": {"gastritis_gerd": {"regimens": [
    {"id": "m1", "type": "mono", "drug_class": "PPI", "label": "PPI alone"}]}}}
check("monotherapy regimen is returned",
      lambda: [s["regimen_id"] for s in server._get_combo_suggestions(drug("PPI"), REG)], ["m1"])
check("contraindication survives the 4-item cap, listed first",
      lambda: (lambda c: (c[0], len(c)))(server._generate_concerns(
          drug("H2RA", id="cimetidine", pregnancy_safety="X", l2={"half_life_h": 2},
               l3={"ddi_risk": 3, "tolerance": True}),
          {"efficacy": 1}, "low", "low", "normal", "none", "third_trimester", "no", "normal")),
      ("Contraindicated in pregnancy (Category X)", 4))
check("ranking sorts on the unrounded score (source)",
      lambda: SERVER_SRC.count('.sort(key=lambda r: r["_overall_raw"], reverse=True)') >= 1, True)

print("=== F9 merge_l3 locks, backups, atomic write ===")


def merged(locked):
    d = {"id": "d1", "l3_systems": {"ddi_risk": 1}}
    merge_l3.merge({"d1": {"ddi_risk": 3}}, [d], write=False, locked_fields=locked)
    return d["l3_systems"]["ddi_risk"]


check("locked field keeps the expert value", lambda: merged({"ddi_risk"}), 1)
check("control: locked_fields=set() lets the pipeline value in", lambda: merged(set()), 3)


def with_temp_store(fn):
    """Point merge_l3 at a throwaway drugs.json; the real file is never touched."""
    saved = merge_l3.DRUGS_JSON, merge_l3.BACKUP_DIR
    with tempfile.TemporaryDirectory() as td:
        merge_l3.DRUGS_JSON = Path(td) / "drugs.json"
        merge_l3.BACKUP_DIR = Path(td) / "_backups"
        merge_l3.DRUGS_JSON.write_text('{"drugs": []}', encoding="utf-8")
        try:
            return fn()
        finally:
            merge_l3.DRUGS_JSON, merge_l3.BACKUP_DIR = saved


def crash_mid_write():
    real = json.dump

    def boom(obj, f, **kw):
        f.write('{"dru')
        raise OSError("simulated crash")
    json.dump = boom
    try:
        merge_l3.merge({}, [], write=True)
    except OSError:
        pass
    finally:
        json.dump = real
    return merge_l3.DRUGS_JSON.read_text(encoding="utf-8")


check("three quick backups get three distinct files",
      lambda: with_temp_store(lambda: len({merge_l3.backup_drugs_json() for _ in range(3)})), 3)
check("a crash mid-write leaves drugs.json intact",
      lambda: with_temp_store(crash_mid_write), '{"drugs": []}')

print("=== G1 gate data loads fail closed (2026-12-23) ===")


def _gate_data(mutate):
    """Import eligibility against a throwaway copy of api/; the real files stay put.

    mutate(dir) may delete or rewrite a file. Returns the raised message, or
    "loaded" when the import succeeded.
    """
    import importlib.util
    import shutil
    with tempfile.TemporaryDirectory() as td:
        api = Path(td) / "api"
        shutil.copytree(ROOT / "api", api,
                        ignore=shutil.ignore_patterns("__pycache__", "*.bak", "*.html"))
        mutate(api)
        spec = importlib.util.spec_from_file_location("eligibility_probe", api / "eligibility.py")
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception as e:  # noqa: BLE001
            return f"{type(e).__name__}: {e}"
        return "loaded"


def _raises_missing(mutate):
    msg = _gate_data(mutate)
    return msg.startswith("MissingGateData:")


check("control: the real api/ directory still loads",
      lambda: _gate_data(lambda d: None), "loaded")
for fname, section in (("condition_map.json", "map"), ("conditions.json", "objectives"),
                       ("evidence.json", "evidence")):
    check(f"missing {fname} raises MissingGateData",
          lambda f=fname: _raises_missing(lambda d, f=f: (d / f).unlink()), True)
    check(f"{fname} without {section!r} raises MissingGateData",
          lambda f=fname, s=section: _raises_missing(
              lambda d, f=f, s=s: (lambda j: (d / f).write_text(
                  json.dumps({k: v for k, v in j.items() if k != s}), encoding="utf-8"))(
                      json.loads((d / f).read_text(encoding="utf-8")))), True)

print("=== F10 dimension directions, gain_kw dedup ===")
DD = classifier_audit.DIM_DIRECTION
check("benefit dimensions registered",
      lambda: [DD.get(k) for k in ("bp_reduction", "hmgcr_inhibition", "ldl_reduction_pct")],
      ["benefit"] * 3)
check("direction-agnostic dimensions registered as None",
      lambda: [DD.get(k, "missing") for k in ("lipophilicity", "anti_inflammatory", "tolerance",
                                              "cns_penetration", "sodium_load")], [None] * 5)
check("gain_kw lists 'weight gain' once (source)",
      lambda: re.search(r"gain_kw = \[(.*?)\]", SRC, re.S).group(1).count('"weight gain"'), 1)

print()
if FAILS:
    print(f"FAILED: {len(FAILS)}/{COUNT} -> {FAILS}")
    sys.exit(1)
print(f"ALL {COUNT} CHECKS PASSED")
