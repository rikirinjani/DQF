"""The objective-scoped route, which run_gate2's 704-grid never reaches."""
import asyncio, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server
from server import QueryRequest

on_list = server.drugs
off_list = json.load(open(sys.argv[1], encoding="utf-8"))["drugs"]

def q(lst, objective, hep):
    server.drugs = lst
    r = server._query_scoped(QueryRequest(
        age=55, renal_function="normal", cv_risk="low", gi_risk="low",
        pain_type="none", prioritize="balanced", pregnancy_status="not_pregnant",
        lactation="no", hepatic_function=hep, objective=objective))
    return {"status": r["status"],
            "ranked": [(x["id"], x.get("overall")) for x in r["eligible_ranked"]],
            "unranked": sorted(x["id"] for x in r["eligible_unranked"]),
            "excluded": sorted(x["id"] for x in r["excluded"]),
            "summary": r["summary"][:150]}

for objective in ("glycemic_control_a1c", "erosive_esophagitis_healing"):
    for hep in ("normal", "severe"):
        a, b = q(off_list, objective, hep), q(on_list, objective, hep)
        print(f"=== {objective} @ hepatic={hep} ===")
        if a == b:
            print("  UNCHANGED  status=" + str(b["status"]) + "  ranked=" + str(b["ranked"]))
        else:
            for k in a:
                if a[k] != b[k]:
                    print(f"  {k}:")
                    print(f"    OFF {a[k]}")
                    print(f"    ON  {b[k]}")
        print()
server.drugs = on_list
