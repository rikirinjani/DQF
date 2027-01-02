"""celecoxib's hepatic value: label says halve the dose at moderate, not recommended at severe.

Arms (api/ is not edited):
  V  existing value "severe impairment: not recommended (label)"
  N  new combined value, scored and worded exactly like "caution" below severe
  T  as N, but the moderate warning states the dose instruction and survives the 4-item cap
Run from the repo root. Prints JSON.
"""
import asyncio, collections, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import eligibility, server
from server import QueryRequest

PIN = "247d3247d94f2dfcdc1cce823766b147202e029a1e79160fe07c733fb181c2a3"
OLD = "severe impairment: not recommended (label)"
NEW = "halve dose in moderate, not recommended in severe impairment (label)"
TEXT = "Moderate liver impairment: label says halve the dose"
GENERIC = "Caution in hepatic impairment"
CLASSES = ["any", "NSAID", "Statin", "PPI", "H2RA", "Antacid", "Alginate", "Mucosal Protectant",
           "Anticoagulant", "Antihypertensive", "Diabetes"]
CEL = next(d for d in server.drugs if d["id"] == "celecoxib")
v0, cs, gc = CEL["hepatic_safety"], server._compute_safety, server._generate_concerns
known, restr = set(eligibility.HEP_KNOWN), set(eligibility.HEP_RESTRICTED)
CRIT = ("Contraindicated", "Avoid in", "Avoid while", "Pregnancy caution")


def as_caution(drug):
    return dict(drug, hepatic_safety="caution") if drug.get("hepatic_safety") == NEW else drug


def concerns_t(drug, *a, **k):
    hep = a[-1] if a else k["hepatic_function"]
    if drug.get("hepatic_safety") != NEW or hep != "moderate":
        return gc(as_caution(drug), *a, **k)
    got = gc(dict(drug, hepatic_safety="safe"), *a, **k)
    crit = [c for c in got if c.startswith(CRIT) or c in server.PREG_LABEL_CONCERNS.values()]
    adv = [c for c in got if c not in crit]
    crit = crit + [TEXT]
    return crit + adv[:max(0, 4 - len(crit))]


def ask(**k):
    return asyncio.run(server.query_drugs(QueryRequest(**k)))


def grid():
    h = hashlib.sha256()
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for c, age, ren, pr, lac, hep in itertools.product(
                CLASSES, [30, 70], ["normal", "severe"], ["not_pregnant", "third_trimester"],
                ["no", "yes"], ["normal", "severe"]):
            h.update(json.dumps(ask(age=age, renal_function=ren, cv_risk=cv, gi_risk="high",
                pain_type=pain, drug_class=c, prioritize="balanced", pregnancy_status=pr,
                lactation=lac, hepatic_function=hep), sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()


PROFILES = list(itertools.product(["any", "NSAID"], ["normal", "mild", "moderate", "severe"],
    ["low", "high"], ["low", "high"], ["normal", "severe"], ["inflammatory", "acute"],
    ["not_pregnant", "first_trimester"], ["no", "yes"]))


def rows():
    out = {}
    for p in PROFILES:
        c, hep, gi, cv, ren, pain, pr, lac = p
        r = ask(age=70, drug_class=c, hepatic_function=hep, gi_risk=gi, cv_risk=cv, renal_function=ren,
                pain_type=pain, pregnancy_status=pr, lactation=lac, prioritize="balanced")
        for i, x in enumerate(r["results"], 1):
            out[p, x["id"]] = ("RANKED", x["overall"], x["scores"]["safety"], i, tuple(x["concerns"]))
        for key, tag in (("eligible_unranked", "WITHHELD"), ("excluded", "EXCLUDED")):
            for x in r[key]:
                out[p, x["id"]] = (tag, None, None, None, ())
    return out


def arm(name):
    CEL["hepatic_safety"] = {"base": v0, "V": OLD}.get(name, NEW)
    eligibility.HEP_KNOWN.clear(); eligibility.HEP_KNOWN.update(known | ({NEW} if name in "NT" else set()))
    eligibility.HEP_RESTRICTED.clear(); eligibility.HEP_RESTRICTED.update(restr | ({NEW} if name in "NT" else set()))
    server._compute_safety = (lambda d, *a, **k: cs(as_caution(d), *a, **k)) if name in "NT" else cs
    server._generate_concerns = {"N": lambda d, *a, **k: gc(as_caution(d), *a, **k), "T": concerns_t}.get(name, gc)
    return grid(), rows()


try:
    A = {n: arm(n) for n in ("base", "V", "N", "T")}
finally:
    base2 = arm("base")
g0, b = A["base"]
assert g0 == PIN and base2 == A["base"], "harness does not reproduce the pin, or does not restore"
rep = {"pin_reproduced": True, "profiles": len(PROFILES), "arms": {}}
for n in ("V", "N", "T"):
    g, c = A[n]
    assert set(c) == set(b)
    lv = {}
    for hep in ("normal", "mild", "moderate", "severe"):
        q = [(b[k], c[k]) for k in b if k[1] == "celecoxib" and k[0][1] == hep]
        lv[hep] = {"cases": len(q), "buckets": dict(collections.Counter(f"{x[0]}->{y[0]}" for x, y in q)),
                   "safety_change": sorted({round(y[2] - x[2], 2) for x, y in q if x[2] is not None and y[2] is not None}),
                   "rank_improved": sum(1 for x, y in q if x[3] and y[3] and y[3] < x[3]),
                   "liver_warning_shown_before_after": [sum(GENERIC in x[4] for x, _ in q), sum(GENERIC in y[4] or TEXT in y[4] for _, y in q)]}
    others = [k for k in b if k[1] != "celecoxib" and (b[k][0], b[k][1], b[k][2], b[k][4]) != (c[k][0], c[k][1], c[k][2], c[k][4])]
    lost = collections.Counter(t for k in b if k[1] == "celecoxib" and k[0][1] == "moderate"
                               for t in set(b[k][4]) - set(c[k][4]))
    rep["arms"][n] = {"grid": g, "celecoxib": lv, "other_drugs_changed": len(others), "moderate_lines_displaced": dict(lost)}
cap = collections.Counter()
for (p, i), v in b.items():
    d = next(x for x in server.drugs if x["id"] == i)
    if v[0] == "RANKED" and p[1] in ("moderate", "severe") and d.get("hepatic_safety") == "caution":
        cap["rows"] += 1
        if GENERIC not in v[4]:
            cap["warning_dropped"] += 1; cap["dropped:" + i] += 1
rep["existing_cap_problem_all_caution_drugs"] = dict(cap)
print(json.dumps(rep, indent=1))
