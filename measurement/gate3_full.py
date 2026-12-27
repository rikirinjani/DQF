"""Extended gate grid, run in FULL. Measures and prints hashes. RE-PINS NOTHING.

Covers the three axes run_gate2.py samples only at the corners (renal, hepatic,
pregnancy) plus the objective-scoped route it never calls at all.

Correctness notes, both learned the hard way in this session:
  - the legacy route's ranked drugs are in r["results"]; the SCOPED route's are in
    r["eligible_ranked"]. Reading "results" on a scoped response silently reports zero
    ranked drugs for every query.
  - the legacy route's normal status is "objective_required" -- it still returns all 95
    scored drugs. That status is not an error and not an empty answer.
"""
import asyncio, hashlib, itertools, json, sys, time
sys.path.insert(0, "api")
import server, eligibility
from server import QueryRequest

CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
LEVELS = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]
OBJ = sorted((eligibility.REGISTRY.get("objectives") or {}).keys())
CUR = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"

def run(levels_renal, levels_hep, pregs, objective=None, classes=CLASSES):
    h, n, stats = hashlib.sha256(), 0, {"ranked": 0, "withheld": 0, "excluded": 0}
    statuses = {}
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                classes, [30,70], levels_renal, pregs, ["no","yes"], levels_hep):
            kw = dict(age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                      pain_type=pain, drug_class=cls, prioritize="balanced",
                      pregnancy_status=preg, lactation=lac, hepatic_function=hep)
            if objective: kw["objective"] = objective
            r = asyncio.run(server.query_drugs(QueryRequest(**kw)))
            rk = r.get("eligible_ranked") if objective else r.get("results")
            stats["ranked"] += len(rk or [])
            stats["withheld"] += len(r.get("eligible_unranked") or [])
            stats["excluded"] += len(r.get("excluded") or [])
            statuses[r.get("status")] = statuses.get(r.get("status"), 0) + 1
            h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
    return h.hexdigest(), n, stats, statuses

out = {}
t0 = time.time()
# 1. reproduce the live pin exactly, as a control
h, n, st, stt = run(["normal","severe"], ["normal","severe"], ["not_pregnant","third_trimester"])
out["control_current_grid"] = {"sha": h, "queries": n, "reproduces_live_pin": h == CUR,
                               "seconds": round(time.time()-t0, 1)}
# 2. the extended legacy grid
t1 = time.time()
h, n, st, stt = run(LEVELS, LEVELS, PREG)
out["extended_legacy"] = {"sha": h, "queries": n, "seconds": round(time.time()-t1, 1),
                          "row_totals": st, "statuses": stt}
# 3. the scoped route, per objective
for o in OBJ:
    t2 = time.time()
    h, n, st, stt = run(LEVELS, LEVELS, PREG, objective=o, classes=["any"])
    out[f"scoped_{o}"] = {"sha": h, "queries": n, "seconds": round(time.time()-t2, 1),
                          "row_totals": st, "statuses": stt,
                          "PROBE_IS_LIVE": "unsupported" not in stt and st["ranked"] + st["withheld"] > 0}
out["total_seconds"] = round(time.time()-t0, 1)
out["total_queries"] = sum(v["queries"] for k, v in out.items() if isinstance(v, dict) and "queries" in v)
print(json.dumps(out, indent=1))
