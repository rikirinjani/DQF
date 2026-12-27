"""Does the extended grid catch each PENDING proposal that the live 704 pin cannot see?

Three pending changes are known to leave the live pin 3e6c199f untouched:
  - edoxaban restricted at moderate hepatic (hepatic_edoxaban_moderate_DEFECT.json)
  - the pregnancy first-trimester rule        (pregnancy_first_trimester_DEFECT.json)
and one has never been tested against any pin:
  - the three hepatic T2 cells                (label_sourcing_hepatic_T2_PROPOSED.json)

If the extended grid moves for each, the extension catches the work actually queued for
decision -- which is a stronger claim than the A/B/C discrimination result, because these
are the real proposals rather than three hypothetical scoring tables.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import server, eligibility
from server import QueryRequest

CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
LEVELS = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]
CUR = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
EXT = "b55061a42b55699ea060b0f7a910dc6cfd0e1d8a1746fa15c8af22ec4b0e230c"

T2 = {"dulaglutide": "caution", "liraglutide": "caution",
      "valsartan": "no data in severe impairment (label)"}
NEW_TRI = "avoid - not recommended in 2nd/3rd trimester (label)"
SGLT2_SIX = ["spironolactone", "canagliflozin", "ertugliflozin", "rosiglitazone",
             "dapagliflozin", "empagliflozin"]

_orig_hep = eligibility._rule_hepatic_restricted
_orig_preg = eligibility._rule_pregnancy_restricted
_rules = list(eligibility.HARD_RULES)

def grid(levels_hep, levels_renal, pregs):
    h, n = hashlib.sha256(), 0
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30,70], levels_renal, pregs, ["no","yes"], levels_hep):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=age, renal_function=renal, cv_risk=cv, gi_risk="high", pain_type=pain,
                drug_class=cls, prioritize="balanced", pregnancy_status=preg,
                lactation=lac, hepatic_function=hep)))
            h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
    return h.hexdigest(), n

def both(label, setup, teardown):
    setup()
    try:
        p704, _ = grid(["normal","severe"], ["normal","severe"], ["not_pregnant","third_trimester"])
        pext, _ = grid(LEVELS, LEVELS, PREG)
    finally:
        teardown()
    return {"name": label, "pin_704": p704, "pin_704_MOVES": p704 != CUR,
            "extended": pext, "extended_MOVES": pext != EXT,
            "CAUGHT_ONLY_BY_THE_EXTENSION": p704 == CUR and pext != EXT}

base = copy.deepcopy(server.drugs)
out = []

# control
out.append(both("control_no_change", lambda: None, lambda: None))

# 1. edoxaban at moderate
VAL = "moderate/severe impairment: not recommended (label)"
def set_edox():
    def patched(drug, patient):
        if patient.get("hepatic_function", "normal") == "moderate":
            return drug.get("hepatic_safety") == VAL
        return _orig_hep(drug, patient)
    eligibility._rule_hepatic_restricted = patched
    eligibility.HARD_RULES = [dict(r, applies=patched) if r["id"] == "hepatic_restricted"
                              else r for r in _rules]
def unset_hep():
    eligibility._rule_hepatic_restricted = _orig_hep
    eligibility.HARD_RULES = _rules
out.append(both("edoxaban_moderate_rule", set_edox, unset_hep))

# 2. the first-trimester rule + its six carriers' new value
def set_tri():
    SECOND_THIRD = {NEW_TRI}
    def patched(drug, patient):
        status = patient.get("pregnancy_status", "not_pregnant")
        if status == "not_pregnant": return False
        raw = drug.get("pregnancy_safety")
        if raw in SECOND_THIRD:
            return status in ("second_trimester", "third_trimester") or None
        return _orig_preg(drug, patient)
    eligibility._rule_pregnancy_restricted = patched
    eligibility.HARD_RULES = [dict(r, applies=patched) if r["id"] == "pregnancy_restricted"
                              else r for r in _rules]
    server.drugs = copy.deepcopy(base)
    for d in server.drugs:
        if d["id"] in SGLT2_SIX and "2nd/3rd" in str(d.get("pregnancy_safety")):
            d["pregnancy_safety"] = NEW_TRI
def unset_tri():
    eligibility._rule_pregnancy_restricted = _orig_preg
    eligibility.HARD_RULES = _rules
    server.drugs = base
out.append(both("pregnancy_first_trimester_rule", set_tri, unset_tri))

# 3. the three hepatic T2 cells
def set_t2():
    server.drugs = copy.deepcopy(base)
    for d in server.drugs:
        if d["id"] in T2: d["hepatic_safety"] = T2[d["id"]]
def unset_t2():
    server.drugs = base
out.append(both("hepatic_T2_three_cells", set_t2, unset_t2))

print(json.dumps({
 "controls": {"control_reproduces_live_pin": not out[0]["pin_704_MOVES"],
              "control_reproduces_extended_baseline": not out[0]["extended_MOVES"]},
 "arms": out[1:],
 "summary": {a["name"]: ("caught ONLY by the extension" if a["CAUGHT_ONLY_BY_THE_EXTENSION"]
             else "moves the live pin too" if a["pin_704_MOVES"]
             else "INVISIBLE TO BOTH") for a in out[1:]},
}, indent=1))
