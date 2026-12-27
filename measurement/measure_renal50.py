"""renal_excretion_pct > 50 is a STRICT comparison and nine drugs sit at exactly 50.

server.py:_compute_pk gates the renal-clearance penalty on `renal_pct > 50`, with the
comment "> 50 (not >= 50) -- harmonized with the generic renal-clearance" rule. The
values in drugs.json are rounded to multiples of 5, so 50 is a BUCKET rather than a
measurement, and the strict boundary falls exactly where nine drugs sit: meloxicam,
chlorthalidone, olmesartan, bisoprolol, clonidine, ertugliflozin, glyburide, acarbose
and edoxaban. All nine take no renal PK penalty at any level of impairment.

This measures flipping both comparisons to >=. No file is written: the two module
functions are not patched -- instead the DATA is nudged for a probe arm and the real
question (which drugs the boundary excludes) is answered by comparison.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import server
from server import QueryRequest

EXPECTED_GRID = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
AT_50 = sorted(d["id"] for d in server.drugs
               if d.get("l2_pk", {}).get("renal_excretion_pct") == 50)

off_list = copy.deepcopy(server.drugs)
# ON arm: nudge the nine from 50 to 50.0001. This is a PROBE of the boundary, not a
# proposed data change -- it makes `> 50` behave exactly as `>= 50` would for them
# while leaving every other drug and every other field identical.
on_list = copy.deepcopy(server.drugs)
for d in on_list:
    if d["id"] in AT_50:
        d["l2_pk"]["renal_excretion_pct"] = 50.0001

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

def scores(lst):
    server.drugs = lst
    res = {}
    for ren in ("normal","mild","moderate","severe"):
        r = asyncio.run(server.query_drugs(QueryRequest(
            age=55, renal_function=ren, cv_risk="low", gi_risk="low", pain_type="none",
            drug_class="any", prioritize="balanced", pregnancy_status="not_pregnant",
            lactation="no", hepatic_function="normal")))
        for x in r["results"]:
            if x["id"] in AT_50:
                res[f"{ren}|{x['id']}"] = (x["overall"], x["scores"]["pk"],
                                           "Renal" in " ".join(x["concerns"]))
    return res

try:
    off_rows, off_s = gate_grid(off_list), scores(off_list)
    on_rows, on_s = gate_grid(on_list), scores(on_list)
finally:
    server.drugs = off_list

def _h(rows):
    h = hashlib.sha256()
    for s in rows: h.update(s.encode())
    return h.hexdigest()
offs, ons = _h(off_rows), _h(on_rows)
moved = {k: {"off": off_s[k], "on": on_s[k]} for k in off_s if off_s.get(k) != on_s.get(k)}
print(json.dumps({
 "drugs_at_exactly_50": AT_50,
 "gate_grid": {"off_sha": offs, "on_sha": ons, "off_reproduces_pin": offs == EXPECTED_GRID,
   "rows_differing": sum(1 for a,b in zip(off_rows,on_rows) if a != b),
   "PIN_WOULD_MOVE": offs != ons},
 "cells_changed": len(moved),
 "by_level": {lv: sorted(k.split("|")[1] for k in moved if k.startswith(lv + "|"))
              for lv in ("normal","mild","moderate","severe")},
 "detail": moved,
}, indent=1))
