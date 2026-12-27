"""Measure applying the corrected classifier output to drugs.json: up to 22 cells.

Arms: OFF = HEAD's drugs.json. ON = each target cell set to the value the FIXED rule
chain produces. drugs.json is swapped IN MEMORY; no file written, no rule patched.
Reports the gate grid, every bucket transition, and every score move, per trimester.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import server
from server import QueryRequest, _norm_preg

T = json.load(open("pllr_targets.json", encoding="utf-8"))
EXPECTED_GRID = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
PREG = ("not_pregnant","first_trimester","second_trimester","third_trimester")

off_list = copy.deepcopy(server.drugs)
on_list = copy.deepcopy(server.drugs)
applied = {}
for d in on_list:
    if d["id"] in T:
        applied[d["id"]] = {"from": d["pregnancy_safety"], "to": T[d["id"]],
                            "norm_from": _norm_preg(d["pregnancy_safety"]),
                            "norm_to": _norm_preg(T[d["id"]])}
        d["pregnancy_safety"] = T[d["id"]]
assert len(applied) == len(T), (len(applied), len(T))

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
    server.drugs = lst
    res = {}
    for preg in PREG:
        r = asyncio.run(server.query_drugs(QueryRequest(
            age=55, renal_function="normal", cv_risk="low", gi_risk="low", pain_type="none",
            drug_class="any", prioritize="balanced", pregnancy_status=preg,
            lactation="no", hepatic_function="normal")))
        rank = {x["id"]: x["overall"] for x in r["results"]}
        unr = {x["id"] for x in r.get("eligible_unranked", [])}
        exc = {x["id"] for x in r.get("excluded", [])}
        for i in T:
            res[f"{preg}|{i}"] = ("RANKED", rank[i]) if i in rank else \
                ("WITHHELD", None) if i in unr else \
                ("EXCLUDED", None) if i in exc else ("ABSENT", None)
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
trans, moved = {}, {}
for k in off_b:
    a, b = off_b[k], on_b[k]
    if a[0] != b[0]:
        trans.setdefault(f"{a[0]}->{b[0]}", []).append(k)
    elif a[0] == "RANKED" and a[1] != b[1]:
        moved[k] = [a[1], b[1]]
print(json.dumps({
 "cells_applied": len(applied), "applied": applied,
 "gate_grid": {"queries": len(off_rows), "off_sha": offs, "on_sha": ons,
   "off_reproduces_pin": offs == EXPECTED_GRID, "rows_differing":
   sum(1 for a,b in zip(off_rows,on_rows) if a != b), "PIN_WOULD_MOVE": offs != ons},
 "transition_counts": {k: len(v) for k, v in trans.items()},
 "transitions": {k: sorted(v) for k, v in trans.items()},
 "scores_moved": moved, "n_scores_moved": len(moved),
 "scores_that_ROSE": {k: v for k, v in moved.items() if v[1] > v[0]},
 "scores_that_FELL": {k: v for k, v in moved.items() if v[1] < v[0]},
 "not_pregnant_unchanged": all(off_b[k] == on_b[k] for k in off_b if k.startswith("not_pregnant|")),
}, indent=1))
