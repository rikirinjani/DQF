"""Measure option D for the merged first-trimester string.

D: add a vocabulary value that excludes at 2nd/3rd trimester and WITHHOLDS at the
first, mirroring the existing PREG_RESTRICTED_THIRD_TRI machinery for C/D. The four
SGLT2 labels say "limited data ... not sufficient to determine a drug-associated
risk" (first trimester) and "not recommended during the second and third trimesters".
Three states, one per trimester band -- which is what eligibility.py already models.

Nothing on disk is edited: drugs.json is swapped in memory and the rule is replaced
with a wrapper, then both are restored in a finally.
"""
import asyncio, copy, hashlib, json, sys
sys.path.insert(0, "api")
import eligibility, server
from server import QueryRequest

NEWVAL = "avoid - not recommended in 2nd/3rd trimester; limited 1st-trimester data (label)"
SGLT2 = ["canagliflozin", "dapagliflozin", "empagliflozin", "ertugliflozin"]
OLD = "avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)"
PIN_OFF = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]

off_list = copy.deepcopy(server.drugs)
on_list = copy.deepcopy(server.drugs)
n = 0
for d in on_list:
    if d["id"] in SGLT2:
        assert d["pregnancy_safety"] == OLD, (d["id"], d["pregnancy_safety"])
        d["pregnancy_safety"] = NEWVAL
        n += 1
assert n == 4, n

_orig_rule = eligibility._rule_pregnancy_restricted
_orig_known = set(eligibility.PREG_KNOWN)
_orig_rules = list(eligibility.HARD_RULES)

def _patched(drug, patient):
    status = patient.get("pregnancy_status", "not_pregnant")
    if drug.get("pregnancy_safety") == NEWVAL:
        if status == "not_pregnant":
            return False
        if status == "first_trimester":
            return None                      # withhold: the label has limited data
        return True                          # exclude at 2nd and 3rd
    return _orig_rule(drug, patient)

def grid(lst):
    server.drugs = lst
    rows = []
    for cls in CLASSES:
        for preg in ("not_pregnant","first_trimester","second_trimester","third_trimester"):
            for hep in ("normal","severe"):
                for pri in ("balanced","efficacy","safety"):
                    r = asyncio.run(server.query_drugs(QueryRequest(
                        age=55, renal_function="normal", cv_risk="low", gi_risk="low",
                        pain_type="none", drug_class=cls, prioritize=pri,
                        pregnancy_status=preg, lactation="no", hepatic_function=hep)))
                    rows.append({
                        "k": f"{cls}|{preg}|{hep}|{pri}",
                        "ranked": [(x["id"], x["overall"]) for x in r["results"]],
                        "unranked": sorted(x["id"] for x in r.get("eligible_unranked", [])),
                        "excluded": sorted(x["id"] for x in r.get("excluded", [])),
                    })
    return rows

def sha(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()

try:
    off = grid(off_list)
    # turn the rule on
    eligibility._rule_pregnancy_restricted = _patched
    eligibility.PREG_KNOWN = _orig_known | {NEWVAL}
    eligibility.HARD_RULES = [dict(r, applies=_patched)
                              if r["id"] == "pregnancy_restricted" else r
                              for r in _orig_rules]
    on = grid(on_list)
finally:
    eligibility._rule_pregnancy_restricted = _orig_rule
    eligibility.PREG_KNOWN = _orig_known
    eligibility.HARD_RULES = _orig_rules
    server.drugs = off_list

offs, ons = sha(off), sha(on)
rose, fell, newrank, newexcl, newwith, leftexcl = [], [], [], [], [], []
diff = 0
for a, b in zip(off, on):
    assert a["k"] == b["k"]
    if a == b: continue
    diff += 1
    ao, bo = dict(a["ranked"]), dict(b["ranked"])
    for i in set(ao) | set(bo):
        if i in ao and i in bo and bo[i] != ao[i]:
            (rose if bo[i] > ao[i] else fell).append((a["k"], i, ao[i], bo[i]))
        elif i in bo and i not in ao: newrank.append((a["k"], i))
    for i in set(b["excluded"]) - set(a["excluded"]): newexcl.append((a["k"], i))
    for i in set(b["unranked"]) - set(a["unranked"]): newwith.append((a["k"], i))
    for i in set(a["excluded"]) - set(b["excluded"]): leftexcl.append((a["k"], i))

print(json.dumps({
 "off_sha": offs, "on_sha": ons,
 "off_reproduces_current_pin": offs == PIN_OFF,
 "queries": len(off), "cases_differing": diff,
 "scores_that_ROSE": rose[:20], "n_rose": len(rose),
 "scores_that_FELL": len(fell),
 "newly_ranked": sorted({i for _, i in newrank}), "n_newly_ranked": len(newrank),
 "newly_EXCLUDED": sorted({i for _, i in newexcl}), "n_newly_excluded": len(newexcl),
 "newly_WITHHELD": sorted({i for _, i in newwith}), "n_newly_withheld": len(newwith),
 "LEFT_excluded": sorted({i for _, i in leftexcl}), "n_left_excluded": len(leftexcl),
 "left_excluded_by_trimester": sorted({k.split("|")[1] for k, _ in leftexcl}),
 "newly_withheld_by_trimester": sorted({k.split("|")[1] for k, _ in newwith}),
}, indent=1))
