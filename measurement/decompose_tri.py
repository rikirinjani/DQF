"""Earlier this session I recorded that the pregnancy first-trimester change leaves the live
704 pin untouched ("both arms hash to 3e6c199f, 0 rows differ"). A combined arm today moved
it. Decomposing: the proposal has TWO parts and they behave differently.
  part 1: the RULE -- _rule_pregnancy_restricted returns None at first trimester for the
          new value instead of True
  part 2: the VALUE RENAME -- the six carriers go from
          'avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)' to
          'avoid - not recommended in 2nd/3rd trimester (label)'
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
OLD = "avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)"
NEW = "avoid - not recommended in 2nd/3rd trimester (label)"
_orig = eligibility._rule_pregnancy_restricted
_rules = list(eligibility.HARD_RULES)
base = copy.deepcopy(server.drugs)
carriers = sorted(d["id"] for d in base if d.get("pregnancy_safety") == OLD)

def grid(lv, pg):
    h = hashlib.sha256()
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30,70], lv, pg, ["no","yes"], lv):
            r = asyncio.run(server.query_drugs(QueryRequest(age=age, renal_function=renal,
                cv_risk=cv, gi_risk="high", pain_type=pain, drug_class=cls,
                prioritize="balanced", pregnancy_status=preg, lactation=lac,
                hepatic_function=hep)))
            h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()

def measure(rule_on, rename_on):
    if rule_on:
        def patched(drug, patient):
            st = patient.get("pregnancy_status", "not_pregnant")
            if st == "not_pregnant": return False
            if drug.get("pregnancy_safety") in (NEW, OLD):
                return True if st in ("second_trimester", "third_trimester") else None
            return _orig(drug, patient)
        eligibility._rule_pregnancy_restricted = patched
        eligibility.HARD_RULES = [dict(r, applies=patched) if r["id"] == "pregnancy_restricted"
                                  else r for r in _rules]
    server.drugs = copy.deepcopy(base)
    if rename_on:
        for d in server.drugs:
            if d["id"] in carriers: d["pregnancy_safety"] = NEW
    try:
        return (grid(["normal","severe"], ["not_pregnant","third_trimester"]), grid(LEVELS, PREG))
    finally:
        eligibility._rule_pregnancy_restricted = _orig
        eligibility.HARD_RULES = _rules
        server.drugs = base

res = {}
for name, ro, rn in (("control", False, False), ("rule_only", True, False),
                     ("rename_only", False, True), ("rule_plus_rename", True, True)):
    a, b = measure(ro, rn)
    res[name] = {"pin_704": a, "pin_704_MOVES": a != CUR,
                 "extended": b, "extended_MOVES": b != EXT}
print(json.dumps({"carriers_of_the_old_string": carriers, "arms": res,
 "reading": {
   "rule_alone_moves_live_pin": res["rule_only"]["pin_704_MOVES"],
   "rename_alone_moves_live_pin": res["rename_only"]["pin_704_MOVES"],
   "rule_alone_moves_extended": res["rule_only"]["extended_MOVES"],
 }}, indent=1))
