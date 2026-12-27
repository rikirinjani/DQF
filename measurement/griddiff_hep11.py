"""Diff the 704-query legacy grid, OFF (HEAD's drugs.json) vs ON (applied).

No file is ever written or swapped: server.drugs is a plain module global that
query_drugs reads, and eligibility loads conditions/condition_map/evidence only,
never drugs.json. So the arms are swapped in memory. This is the fix for the
2026-12-25 incident, where a file swap left api/drugs.json mutated because the
write sat outside the try.
"""
import asyncio, hashlib, itertools, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server, smoke_api_grid as g
from server import QueryRequest

PIN_OFF = "0cc9a07c2563289df26da099fe1617b6604870480fb81690202be745740139c1"
OFF_FILE = sys.argv[1]

on_list = server.drugs                       # what is on disk now
off_list = json.load(open(OFF_FILE, encoding="utf-8"))["drugs"]
assert len(on_list) == len(off_list) == 95, (len(on_list), len(off_list))

def cases():
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                g.CLASSES, [30, 70], ["normal", "severe"],
                ["not_pregnant", "third_trimester"], ["no", "yes"],
                ["normal", "severe"]):
            yield dict(age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                       pain_type=pain, drug_class=cls, prioritize="balanced",
                       pregnancy_status=preg, lactation=lac, hepatic_function=hep)

def run_arm(lst):
    server.drugs = lst
    h = hashlib.sha256(); rows = []; n = 0
    for kw in cases():
        r = asyncio.run(server.query_drugs(QueryRequest(**kw)))
        h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
        rows.append({
            "ranked": {x["id"]: x["overall"] for x in r.get("results", [])},
            "safety": {x["id"]: x["scores"]["safety"] for x in r.get("results", [])},
            "hepconcern": sorted(x["id"] for x in r.get("results", [])
                                 if any("hepatic" in c.lower() or "liver" in c.lower()
                                        for c in x.get("concerns", []))),
            "unranked": sorted(x["id"] for x in r.get("eligible_unranked", [])),
            "excluded": sorted(x["id"] for x in r.get("excluded", [])),
            "status": r.get("status"), "summary": r.get("summary"),
        })
    return n, h.hexdigest(), rows

n_off, sha_off, off = run_arm(off_list)
n_on,  sha_on,  on  = run_arm(on_list)
server.drugs = on_list                        # leave the module as we found it

out = {
  "queries": {"off": n_off, "on": n_on},
  "off_sha": sha_off, "on_sha": sha_on,
  "off_reproduces_pin": sha_off == PIN_OFF,
  "pin_off": PIN_OFF,
}
assert n_off == n_on == 704, (n_off, n_on)

diff_cases = 0; newly_ranked = []; rose = []; fell = 0
left_excluded = []; newly_excluded = []; dropped_from_ranked = []
movers = set(); unexplained = []
RESTRICTED = {"moderate/severe impairment: not recommended (label)",
              "severe impairment: not recommended (label)"}
by_id_on = {d["id"]: d for d in on_list}

for i, (a, b) in enumerate(zip(off, on)):
    if a == b:
        continue
    diff_cases += 1
    for did in set(a["ranked"]) | set(b["ranked"]) | set(a["excluded"]) | set(b["excluded"]) \
             | set(a["unranked"]) | set(b["unranked"]):
        in_a = (did in a["ranked"], did in a["unranked"], did in a["excluded"])
        in_b = (did in b["ranked"], did in b["unranked"], did in b["excluded"])
        if in_a != in_b or (did in a["ranked"] and did in b["ranked"]
                            and a["ranked"][did] != b["ranked"][did]):
            movers.add(did)
        if did in b["ranked"] and did not in a["ranked"]:
            newly_ranked.append((i, did))
        if did in a["ranked"] and did not in b["ranked"]:
            dropped_from_ranked.append((i, did))
        if did in a["excluded"] and did not in b["excluded"]:
            left_excluded.append((i, did))
        if did in b["excluded"] and did not in a["excluded"]:
            newly_excluded.append((i, did))
            if by_id_on[did].get("hepatic_safety") not in RESTRICTED:
                unexplained.append((i, did, by_id_on[did].get("hepatic_safety")))
        if did in a["ranked"] and did in b["ranked"]:
            d = b["ranked"][did] - a["ranked"][did]
            if d > 1e-9:
                rose.append((i, did, a["ranked"][did], b["ranked"][did]))
            elif d < -1e-9:
                fell += 1

out["diff_cases"] = diff_cases
out["newly_ranked"] = newly_ranked
out["scores_that_ROSE"] = rose
out["score_drops"] = fell
out["dropped_from_ranked"] = len(dropped_from_ranked)
out["dropped_from_ranked_ids"] = sorted({d for _, d in dropped_from_ranked})
out["left_excluded"] = left_excluded
out["newly_excluded_n"] = len(newly_excluded)
out["newly_excluded_ids"] = sorted({d for _, d in newly_excluded})
out["exclusions_unexplained_by_a_restricted_value"] = unexplained
out["movers"] = sorted(movers)
hep_gained = sorted({d for a, b in zip(off, on) for d in set(b["hepconcern"]) - set(a["hepconcern"])})
hep_lost = sorted({d for a, b in zip(off, on) for d in set(a["hepconcern"]) - set(b["hepconcern"])})
out["hepatic_concern_line_GAINED"] = hep_gained
out["hepatic_concern_line_LOST"] = hep_lost
print(json.dumps(out, indent=1))
