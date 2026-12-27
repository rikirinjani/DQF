"""Measure the 7 PLLR-artifact proposals: 6 -> 'use if clearly needed (label)', verapamil -> 'C'.

All of these, and the value they replace, normalize to "C" via server._norm_preg, so the
pregnancy PENALTY (3) is identical in both arms. The change is purely a GATE change:
'insufficient human data (label)' is in PREG_UNKNOWN and withholds, while both replacements
are in PREG_KNOWN and not restricted, so the drugs become rankable. This script checks that
claim rather than asserting it -- if any score moves, the normalize assumption is wrong.

drugs.json is swapped IN MEMORY; no file is written and no rule is patched.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import server
from server import QueryRequest, _norm_preg

OLD = "insufficient human data (label)"
T = {"bisoprolol": "use if clearly needed (label)",
     "furosemide": "use if clearly needed (label)",
     "hydralazine": "use if clearly needed (label)",
     "liraglutide": "use if clearly needed (label)",
     "nifedipine": "use if clearly needed (label)",
     "propranolol": "use if clearly needed (label)",
     "verapamil": "C"}
EXPECTED_GRID = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
PREG = ("not_pregnant","first_trimester","second_trimester","third_trimester")

# the normalize claim, checked up front
assert all(_norm_preg(v) == _norm_preg(OLD) == "C" for v in T.values()), \
    {v: _norm_preg(v) for v in T.values()}

off_list = copy.deepcopy(server.drugs)
on_list = copy.deepcopy(server.drugs)
n = 0
for d in on_list:
    if d["id"] in T:
        assert d["pregnancy_safety"] == OLD, (d["id"], d["pregnancy_safety"])
        d["pregnancy_safety"] = T[d["id"]]; n += 1
assert n == len(T), n

def gate_grid(lst):
    server.drugs = lst
    out = []
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30,70], ["normal","severe"], ["not_pregnant","third_trimester"],
                ["no","yes"], ["normal","severe"]):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=age, renal_function=renal, cv_risk=cv, gi_risk="high", pain_type=pain,
                drug_class=cls, prioritize="balanced", pregnancy_status=preg,
                lactation=lac, hepatic_function=hep)))
            out.append(json.dumps(r, sort_keys=True, ensure_ascii=False))
    return out

def buckets(lst):
    """Per-trimester buckets for the 7, across every class that holds them."""
    server.drugs = lst
    res = {}
    for cls in ("any", "Antihypertensive", "Diabetes"):
        for preg in PREG:
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=55, renal_function="normal", cv_risk="low", gi_risk="low",
                pain_type="none", drug_class=cls, prioritize="balanced",
                pregnancy_status=preg, lactation="no", hepatic_function="normal")))
            rank = {x["id"]: x["overall"] for x in r["results"]}
            unr = {x["id"] for x in r.get("eligible_unranked", [])}
            exc = {x["id"] for x in r.get("excluded", [])}
            for i in T:
                st = ("RANKED", rank[i]) if i in rank else \
                     ("WITHHELD", None) if i in unr else \
                     ("EXCLUDED", None) if i in exc else ("ABSENT", None)
                res[f"{cls}|{preg}|{i}"] = st
    return res

try:
    off_rows, off_b = gate_grid(off_list), buckets(off_list)
    on_rows, on_b = gate_grid(on_list), buckets(on_list)
finally:
    server.drugs = off_list

def _h(rows):
    h = hashlib.sha256()
    for s in rows: h.update(s.encode())
    return h.hexdigest()
offs, ons = _h(off_rows), _h(on_rows)

# did any SCORE move? (the normalize claim)
moved_scores = {k: (off_b[k], on_b[k]) for k in off_b
                if off_b[k][0] == on_b[k][0] == "RANKED" and off_b[k][1] != on_b[k][1]}
transitions = {}
for k in off_b:
    if off_b[k][0] != on_b[k][0]:
        transitions.setdefault(f"{off_b[k][0]}->{on_b[k][0]}", []).append(k)

print(json.dumps({
 "normalize_claim_holds": True,
 "gate_grid": {"queries": len(off_rows), "off_sha": offs, "on_sha": ons,
               "off_reproduces_pin": offs == EXPECTED_GRID,
               "on_reproduces_pin": ons == EXPECTED_GRID,
               "rows_differing": sum(1 for a,b in zip(off_rows,on_rows) if a != b),
               "PIN_WOULD_MOVE": offs != ons},
 "scores_that_moved": moved_scores,
 "n_scores_moved": len(moved_scores),
 "bucket_transitions": {k: sorted(v) for k, v in transitions.items()},
 "transition_counts": {k: len(v) for k, v in transitions.items()},
 "not_pregnant_unchanged": all(off_b[k] == on_b[k] for k in off_b if "|not_pregnant|" in k),
}, indent=1))
