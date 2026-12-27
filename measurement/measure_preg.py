"""Measure the T2 proposals. OFF = what is on disk (HEAD, d98bc3a). ON = OFF with
the three T2 changes applied IN MEMORY. No file is written in either tree."""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server, smoke_api_grid as g
from server import QueryRequest

PIN_OFF = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
T2 = {"glyburide": "not recommended (label)",
      "rabeprazole": "insufficient human data (label)"}

off_list = server.drugs
on_list = copy.deepcopy(off_list)
for d in on_list:
    if d["id"] in T2:
        assert d["pregnancy_safety"] == "B", (d["id"], d["pregnancy_safety"])
        d["pregnancy_safety"] = T2[d["id"]]
assert len(on_list) == len(off_list) == 95
R = {}

# ---- 704-query legacy grid, both arms -------------------------------------
def cases():
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                g.CLASSES, [30, 70], ["normal", "severe"],
                ["not_pregnant", "third_trimester"], ["no", "yes"], ["normal", "severe"]):
            yield dict(age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                       pain_type=pain, drug_class=cls, prioritize="balanced",
                       pregnancy_status=preg, lactation=lac, hepatic_function=hep)

def arm(lst):
    server.drugs = lst
    h = hashlib.sha256(); rows = []; n = 0
    for kw in cases():
        r = asyncio.run(server.query_drugs(QueryRequest(**kw)))
        h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
        rows.append({"ranked": {x["id"]: x["overall"] for x in r.get("results", [])},
                     "unranked": sorted(x["id"] for x in r.get("eligible_unranked", [])),
                     "excluded": sorted(x["id"] for x in r.get("excluded", []))})
    return n, h.hexdigest(), rows

import os
if os.environ.get("LEVELS_ONLY"):
    pass
n_off, sha_off, off = arm(off_list)
n_on, sha_on, on = arm(on_list)
assert n_off == n_on == 704
R["grid"] = {"off_sha": sha_off, "on_sha": sha_on,
             "off_reproduces_current_pin": sha_off == PIN_OFF}

# -- the dead-probe guard: the arms must not be identical, and the buckets must
#    not all be one value, or this comparison proves nothing.
tot = {k: sum(len(r[k]) for r in off) for k in ("ranked", "unranked", "excluded")}
R["grid"]["off_bucket_census"] = tot
assert all(v > 0 for v in tot.values()), f"a bucket is empty: {tot}"
assert sha_off != sha_on, "arms identical -- the probe measured nothing"

rose, fell, newly_ranked, left_excl, newly_excl, newly_unranked, movers = [], 0, [], [], [], [], set()
diff = 0
for i, (a, b) in enumerate(zip(off, on)):
    if a == b: continue
    diff += 1
    for did in set(a["ranked"]) | set(b["ranked"]) | set(a["unranked"]) | set(b["unranked"]) \
             | set(a["excluded"]) | set(b["excluded"]):
        sa = (did in a["ranked"], did in a["unranked"], did in a["excluded"])
        sb = (did in b["ranked"], did in b["unranked"], did in b["excluded"])
        if sa != sb: movers.add(did)
        if did in b["ranked"] and did not in a["ranked"]: newly_ranked.append((i, did))
        if did in a["excluded"] and did not in b["excluded"]: left_excl.append((i, did))
        if did in b["excluded"] and did not in a["excluded"]: newly_excl.append((i, did))
        if did in b["unranked"] and did not in a["unranked"]: newly_unranked.append((i, did))
        if did in a["ranked"] and did in b["ranked"]:
            d = b["ranked"][did] - a["ranked"][did]
            if d > 1e-9: rose.append((i, did, a["ranked"][did], b["ranked"][did])); movers.add(did)
            elif d < -1e-9: fell += 1; movers.add(did)
R["grid"].update({"cases_differing": diff, "scores_that_ROSE": rose, "score_drops": fell,
  "newly_ranked": newly_ranked, "left_excluded": left_excl,
  "newly_excluded": sorted({d for _, d in newly_excl}),
  "newly_WITHHELD_n": len(newly_unranked),
  "newly_WITHHELD_ids": sorted({d for _, d in newly_unranked}),
  "movers": sorted(movers)})

# ---- all four hepatic levels, the three drugs ------------------------------
FOUR = list(T2)
def probe(lst, preg, cls):
    server.drugs = lst
    r = asyncio.run(server.query_drugs(QueryRequest(age=55, renal_function="normal",
        cv_risk="low", gi_risk="low", pain_type="none", drug_class=cls,
        prioritize="balanced", pregnancy_status=preg, lactation="no",
        hepatic_function="normal")))
    out = {}
    for x in r["results"]:
        if x["id"] in FOUR:
            out[x["id"]] = {"overall": x["overall"], "safety": x["scores"]["safety"],
                "hep_concern": [c for c in x["concerns"] if "hepat" in c.lower() or "liver" in c.lower()]}
    for x in r.get("eligible_unranked", []):
        if x["id"] in FOUR: out[x["id"]] = {"WITHHELD": [y.get("rule") for y in x.get("reasons", [])]}
    for x in r["excluded"]:
        if x["id"] in FOUR: out[x["id"]] = {"EXCLUDED": [y.get("rule") for y in x.get("reasons", []) if y.get("state") == "failed"]}
    return out
R["levels"] = {}
for cls in ("Diabetes", "PPI"):
    for preg in ("not_pregnant", "first_trimester", "second_trimester", "third_trimester"):
        a, b = probe(off_list, preg, cls), probe(on_list, preg, cls)
        if a or b:
            R["levels"][f"{cls}@{preg}"] = {"off": a, "on": b, "changed": a != b}

# ---- scoped route ----------------------------------------------------------
def scoped(lst, objective, preg, hep="normal"):
    server.drugs = lst
    r = server._query_scoped(QueryRequest(age=55, renal_function="normal", cv_risk="low",
        gi_risk="low", pain_type="none", prioritize="balanced",
        pregnancy_status=preg, lactation="no", hepatic_function=hep,
        objective=objective))
    return {"status": r["status"], "ranked": [(x["id"], x.get("overall")) for x in r["eligible_ranked"]],
            "unranked": sorted(x["id"] for x in r["eligible_unranked"])}
R["scoped"] = {}
for objective in ("glycemic_control_a1c", "erosive_esophagitis_healing"):
    for preg in ("not_pregnant","first_trimester","second_trimester","third_trimester"):
        a, b = scoped(off_list, objective, preg), scoped(on_list, objective, preg)
        assert a["status"] != "unsupported", f"DEAD PROBE: {objective} is not a real objective"
        R["scoped"][f"{objective}@{preg}"] = {"off": a, "on": b, "changed": a != b}
server.drugs = off_list
print(json.dumps(R, indent=1))
