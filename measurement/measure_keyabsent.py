"""Six drugs have no hepatic_safety key. The scorer defaults them to 'safe' (penalty 0);
the gate reads None and withholds them at severe. Measures making the scorer agree with
the gate, i.e. treating an absent key as unknown rather than safe.

Implemented by giving those six an explicit null for SCORING only -- eligibility already
sees None for them, so the gate is unaffected by construction and the arms differ in the
score alone.
"""
import asyncio, hashlib, itertools, json, sys, collections
sys.path.insert(0, "api")
import server
from server import QueryRequest
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
LEVELS = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]
CUR = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
EXT = "b55061a42b55699ea060b0f7a910dc6cfd0e1d8a1746fa15c8af22ec4b0e230c"
ABSENT = sorted(d["id"] for d in server.drugs if "hepatic_safety" not in d)
_s, _c = server._compute_safety, server._generate_concerns

def arms(on):
    def ps(drug, *a, **k):
        d = dict(drug)
        if on and "hepatic_safety" not in drug: d["hepatic_safety"] = None
        return _s(d, *a, **k)
    def pc(drug, *a, **k):
        d = dict(drug)
        if on and "hepatic_safety" not in drug: d["hepatic_safety"] = None
        return _c(d, *a, **k)
    server._compute_safety, server._generate_concerns = ps, pc
    try:
        h704, hext = hashlib.sha256(), hashlib.sha256()
        for tgt, lv, pg in ((h704, ["normal","severe"], ["not_pregnant","third_trimester"]),
                            (hext, LEVELS, PREG)):
            for pain, cv in (("inflammatory","moderate"), ("none","low")):
                for cls, age, renal, preg, lac, hep in itertools.product(
                        CLASSES, [30,70], lv, pg, ["no","yes"], lv):
                    r = asyncio.run(server.query_drugs(QueryRequest(
                        age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                        pain_type=pain, drug_class=cls, prioritize="balanced",
                        pregnancy_status=preg, lactation=lac, hepatic_function=hep)))
                    tgt.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode())
        cells = {}
        for hep in LEVELS:
            r = asyncio.run(server.query_drugs(QueryRequest(age=55, renal_function="normal",
                cv_risk="low", gi_risk="low", pain_type="none", drug_class="any",
                prioritize="balanced", pregnancy_status="not_pregnant", lactation="no",
                hepatic_function=hep)))
            for x in r["results"]:
                if x["id"] in ABSENT:
                    cells[f"{hep}|{x['id']}"] = (x["overall"], x["scores"]["safety"],
                        any("liver" in c.lower() or "hepatic" in c.lower() for c in x["concerns"]))
        return h704.hexdigest(), hext.hexdigest(), cells
    finally:
        server._compute_safety, server._generate_concerns = _s, _c

off704, offext, offc = arms(False)
on704, onext, onc = arms(True)
moved = {k: {"off": offc[k], "on": onc.get(k)} for k in offc if offc[k] != onc.get(k)}
print(json.dumps({
 "drugs_with_no_hepatic_safety_key": ABSENT,
 "controls": {"off_reproduces_live_pin": off704 == CUR,
              "off_reproduces_extended_baseline": offext == EXT},
 "pin_704": {"off": off704, "on": on704, "MOVES": off704 != on704},
 "extended": {"off": offext, "on": onext, "MOVES": offext != onext},
 "cells_changed": len(moved),
 "by_level": {lv: sorted(k.split("|")[1] for k in moved if k.startswith(lv+"|")) for lv in LEVELS},
 "sample": dict(list(moved.items())[:6]),
}, indent=1))
