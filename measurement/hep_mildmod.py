"""What the 704-grid cannot see: mild and moderate hepatic rows, for the four
drugs this apply touches. In-memory arm swap, no file is written."""
import asyncio, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server
from server import QueryRequest

on_list = server.drugs
off_list = json.load(open(sys.argv[1], encoding="utf-8"))["drugs"]
FOUR = ["rabeprazole", "omeprazole", "lansoprazole", "esomeprazole"]

def probe(lst, hep):
    server.drugs = lst
    r = asyncio.run(server.query_drugs(QueryRequest(
        age=55, renal_function="normal", cv_risk="low", gi_risk="high",
        pain_type="none", drug_class="ppi", prioritize="balanced",
        pregnancy_status="not_pregnant", lactation="no", hepatic_function=hep)))
    out = {}
    for x in r["results"]:
        if x["id"] in FOUR:
            out[x["id"]] = {"overall": x["overall"], "safety": x["scores"]["safety"],
                            "hep_concern": [c for c in x["concerns"]
                                            if "hepatic" in c.lower() or "liver" in c.lower()]}
    for x in r["excluded"]:
        if x["id"] in FOUR:
            out[x["id"]] = {"EXCLUDED": [y["rule"] for y in x["reasons"]
                                         if y.get("state") == "failed"]}
    return out

rows = {}
for hep in ("normal", "mild", "moderate", "severe"):
    rows[hep] = {"off": probe(off_list, hep), "on": probe(on_list, hep)}
server.drugs = on_list

for hep in ("normal", "mild", "moderate", "severe"):
    print(f"=== hepatic_function = {hep} ===")
    for d in FOUR:
        a = rows[hep]["off"].get(d); b = rows[hep]["on"].get(d)
        print(f"  {d:14s} OFF {a}")
        print(f"  {'':14s} ON  {b}{'   <-- UNCHANGED' if a == b else ''}")
    print()
