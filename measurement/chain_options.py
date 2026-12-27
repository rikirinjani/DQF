"""Options paper probe for the api/server.py:308 / :765 bare-string hepatic chain.

api/server.py is NOT edited in either tree. Both consumers are WRAPPED so they see
a drug dict whose hepatic_safety has been mapped to a bare equivalent; the real
scoring code then runs unchanged. The GATE is untouched in every arm -- it reads
the raw value through api/eligibility.py -- so no option can move a bucket.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server, smoke_api_grid as g
from server import QueryRequest

RESTRICTED = {"moderate/severe impairment: not recommended (label)",
              "severe impairment: not recommended (label)"}
UNKNOWNISH = {"moderate (Child-Pugh B): no consistent change (label)",
              "no data in severe impairment (label)", "not studied (unknown) (label)",
              "not studied in (severe) hepatic impairment (label)"}
BARE = {"safe", "caution", "contraindicated"}

def norm_statusquo(raw, lvl):
    return raw                                   # unchanged: falls to penalty 1
def norm_A(raw, lvl):                            # mirror _norm_lact
    if raw in BARE: return raw
    return "caution"                             # narrative AND None -> caution
def norm_B(raw, lvl):                            # gate-deferred
    if raw in BARE: return raw
    if raw in RESTRICTED:
        # the label permits normal dosing below the restricted level; the gate owns severe
        if raw == "severe impairment: not recommended (label)":
            return "safe" if lvl != "severe" else "caution"
        return "caution" if lvl in ("moderate", "severe") else "safe"
    return "caution"                             # unknown / None: cannot claim safe
def norm_C(raw, lvl):                            # strict
    if raw in BARE: return raw
    if raw in RESTRICTED: return "contraindicated"
    return "caution"

OPTIONS = {"status_quo": norm_statusquo, "A_mirror_norm_lact": norm_A,
           "B_gate_deferred": norm_B, "C_strict": norm_C}

_cs, _gc = server._compute_safety, server._generate_concerns
def install(fn):
    def cs(drug, gi, cv, renal, age, preg, lact, hep):
        d = dict(drug); d["hepatic_safety"] = fn(drug.get("hepatic_safety"), hep)
        return _cs(d, gi, cv, renal, age, preg, lact, hep)
    def gc(drug, scores, gi, cv, renal, pain, preg, lact, hep):
        d = dict(drug); d["hepatic_safety"] = fn(drug.get("hepatic_safety"), hep)
        return _gc(d, scores, gi, cv, renal, pain, preg, lact, hep)
    server._compute_safety, server._generate_concerns = cs, gc

AFFECTED = sorted(d["id"] for d in server.drugs
                  if d.get("hepatic_safety") not in BARE)

def cases():
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                g.CLASSES, [30, 70], ["normal", "severe"],
                ["not_pregnant", "third_trimester"], ["no", "yes"], ["normal", "severe"]):
            yield dict(age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                       pain_type=pain, drug_class=cls, prioritize="balanced",
                       pregnancy_status=preg, lactation=lac, hepatic_function=hep)

def arm():
    h = hashlib.sha256(); rows = []
    for kw in cases():
        r = asyncio.run(server.query_drugs(QueryRequest(**kw)))
        h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode())
        rows.append({"ranked": {x["id"]: x["overall"] for x in r["results"]},
                     "buckets": (len(r["results"]), len(r.get("eligible_unranked", [])),
                                 len(r["excluded"])),
                     "hepline": sorted(x["id"] for x in r["results"]
                                       if any("hepat" in c.lower() or "liver" in c.lower()
                                              for c in x["concerns"]))})
    return h.hexdigest(), rows

def levels(name):
    out = {}
    for cls in ("Anticoagulant", "Diabetes", "Antihypertensive"):
        for lvl in ("normal", "mild", "moderate", "severe"):
            r = asyncio.run(server.query_drugs(QueryRequest(age=55, renal_function="normal",
                cv_risk="low", gi_risk="low", pain_type="none", drug_class=cls,
                prioritize="balanced", pregnancy_status="not_pregnant", lactation="no",
                hepatic_function=lvl)))
            for x in r["results"]:
                if x["id"] in AFFECTED:
                    out.setdefault(x["id"], {})[lvl] = {
                        "safety": x["scores"]["safety"],
                        "line": bool([c for c in x["concerns"]
                                      if "hepat" in c.lower() or "liver" in c.lower()])}
    return out

R = {"affected_drugs": AFFECTED, "n_affected": len(AFFECTED), "options": {}}
base_rows = base_sha = None
for name, fn in OPTIONS.items():
    install(fn)
    sha, rows = arm()
    lv = levels(name)
    if name == "status_quo":
        base_sha, base_rows = sha, rows
        R["options"][name] = {"grid_sha": sha, "levels": lv, "note": "baseline"}
        # dead-probe guard
        cens = [sum(r["buckets"][i] for r in rows) for i in range(3)]
        assert all(c > 0 for c in cens), cens
        R["bucket_census_baseline"] = cens
        continue
    rose = fell = 0; gained = set(); lost = set(); bucket_moved = 0
    for a, b in zip(base_rows, rows):
        if a["buckets"] != b["buckets"]: bucket_moved += 1
        for did in set(a["ranked"]) & set(b["ranked"]):
            d = b["ranked"][did] - a["ranked"][did]
            if d > 1e-9: rose += 1
            elif d < -1e-9: fell += 1
        gained |= set(b["hepline"]) - set(a["hepline"])
        lost |= set(a["hepline"]) - set(b["hepline"])
    R["options"][name] = {"grid_sha": sha, "differs_from_baseline": sha != base_sha,
        "scores_that_ROSE": rose, "scores_that_FELL": fell,
        "cases_where_a_BUCKET_moved": bucket_moved,
        "concern_line_GAINED": sorted(gained), "concern_line_LOST": sorted(lost),
        "levels": lv}
server._compute_safety, server._generate_concerns = _cs, _gc
print(json.dumps(R, indent=1))
