"""Re-measure option D against the GATE'S OWN 704-query grid and the scoped route.

The first pass used a 264-query grid of my own shape and compared ids and `overall`
only, then inferred that the pin would not move. That inference is replaced here by
the real thing: the same itertools.product grid run_gate2.py:110 builds, hashed the
same way, in both arms. And scoped() is swept across all four pregnancy statuses --
the earlier probe hard-coded not_pregnant, which made its 'scoped UNCHANGED' finding
vacuous (the same defect as querying the non-existent objective a1c_reduction).
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import eligibility, server
from server import QueryRequest

NEWVAL = "avoid - not recommended in 2nd/3rd trimester (label)"
SGLT2 = ["canagliflozin", "dapagliflozin", "empagliflozin", "ertugliflozin"]
OLD = "avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)"
EXPECTED_GRID = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]

off_list = copy.deepcopy(server.drugs)
on_list = copy.deepcopy(server.drugs)
n = 0
for d in on_list:
    if d["id"] in SGLT2:
        assert d["pregnancy_safety"] == OLD, (d["id"], d["pregnancy_safety"])
        d["pregnancy_safety"] = NEWVAL; n += 1
assert n == 4, n

_orig_rule = eligibility._rule_pregnancy_restricted
_orig_known = set(eligibility.PREG_KNOWN)
_orig_rules = list(eligibility.HARD_RULES)

def _patched(drug, patient):
    status = patient.get("pregnancy_status", "not_pregnant")
    if drug.get("pregnancy_safety") == NEWVAL:
        if status == "not_pregnant":   return False
        if status == "first_trimester": return None
        return True
    return _orig_rule(drug, patient)

def gate_grid(lst):
    """EXACTLY run_gate2.py's GRID block: the outer (pain, cv) loop that doubles 352
    to 704, gi_risk='high', and json.dumps(..., ensure_ascii=False) as the hash input.
    My first attempt dropped the outer loop and used gi_risk='low', which produced a
    352-row grid of a different shape -- a different grid, not a failing pin."""
    server.drugs = lst
    out = []
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30, 70], ["normal", "severe"],
                ["not_pregnant", "third_trimester"], ["no", "yes"], ["normal", "severe"]):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                pain_type=pain, drug_class=cls, prioritize="balanced",
                pregnancy_status=preg, lactation=lac, hepatic_function=hep)))
            out.append(json.dumps(r, sort_keys=True, ensure_ascii=False))
    return out

def scoped(lst, objective, preg, hep="normal"):
    server.drugs = lst
    r = server._query_scoped(QueryRequest(age=55, renal_function="normal", cv_risk="low",
        gi_risk="low", pain_type="none", prioritize="balanced",
        pregnancy_status=preg, lactation="no", hepatic_function=hep, objective=objective))
    return {"status": r["status"],
            "ranked": [(x["id"], x.get("overall")) for x in r["eligible_ranked"]],
            "unranked": sorted(x["id"] for x in r["eligible_unranked"]),
            "excluded": sorted(x["id"] for x in r.get("excluded", []))}

R = {}
try:
    off_rows = gate_grid(off_list)
    off_scoped = {f"{o}|{p}": scoped(off_list, o, p)
                  for o in ("glycemic_control_a1c", "erosive_esophagitis_healing")
                  for p in ("not_pregnant","first_trimester","second_trimester","third_trimester")}
    eligibility._rule_pregnancy_restricted = _patched
    eligibility.PREG_KNOWN = _orig_known | {NEWVAL}
    eligibility.HARD_RULES = [dict(r_, applies=_patched) if r_["id"] == "pregnancy_restricted"
                              else r_ for r_ in _orig_rules]
    on_rows = gate_grid(on_list)
    on_scoped = {f"{o}|{p}": scoped(on_list, o, p)
                 for o in ("glycemic_control_a1c", "erosive_esophagitis_healing")
                 for p in ("not_pregnant","first_trimester","second_trimester","third_trimester")}
finally:
    eligibility._rule_pregnancy_restricted = _orig_rule
    eligibility.PREG_KNOWN = _orig_known
    eligibility.HARD_RULES = _orig_rules
    server.drugs = off_list

def _h(rows):
    h = hashlib.sha256()
    for s in rows: h.update(s.encode())
    return h.hexdigest()
offs, ons = _h(off_rows), _h(on_rows)
R["gate_grid"] = {
 "queries": len(off_rows),
 "off_sha": offs, "on_sha": ons,
 "off_reproduces_EXPECTED_GRID": offs == EXPECTED_GRID,
 "on_reproduces_EXPECTED_GRID": ons == EXPECTED_GRID,
 "rows_differing": sum(1 for a, b in zip(off_rows, on_rows) if a != b),
 "PIN_WOULD_MOVE": offs != ons,
}
assert all(v["status"] != "unsupported" for v in off_scoped.values()), "vacuous scoped probe"
R["scoped"] = {k: {"off": off_scoped[k], "on": on_scoped[k],
                   "changed": off_scoped[k] != on_scoped[k]} for k in off_scoped}
R["scoped_summary"] = {k: v["changed"] for k, v in R["scoped"].items()}
print(json.dumps(R, indent=1))
