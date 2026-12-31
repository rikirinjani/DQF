"""Edoxaban and rivaroxaban at moderate hepatic impairment, measured without editing api/.

Arms: E = gate rule only; R = rivaroxaban's stored value only; ER = both.
Run from the repo root. Prints JSON.
"""
import asyncio, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import eligibility, server
from server import QueryRequest

VAL = "moderate/severe impairment: not recommended (label)"
PIN = "dd6192bc4a791c78c975087a049cf3f54e0750a8ca4ff7965bb5ef876504598c"
CLASSES = ["any", "NSAID", "Statin", "PPI", "H2RA", "Antacid", "Alginate", "Mucosal Protectant",
           "Anticoagulant", "Antihypertensive", "Diabetes"]
OBJ = sorted(json.load(open("api/conditions.json", encoding="utf-8"))["objectives"])
RIV = next(d for d in server.drugs if d["id"] == "rivaroxaban")
orig, rules, riv0 = eligibility._rule_hepatic_restricted, eligibility.HARD_RULES, RIV["hepatic_safety"]


def patched(drug, patient):
    if patient.get("hepatic_function", "normal") == "moderate":
        return drug.get("hepatic_safety") == VAL
    return orig(drug, patient)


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


def cells():
    out = {}
    base = dict(renal_function="normal", cv_risk="low", gi_risk="low", pain_type="none",
                prioritize="balanced", pregnancy_status="not_pregnant", lactation="no", age=55)
    routes = [("class:" + c, dict(drug_class=c)) for c in CLASSES]
    routes += [("objective:" + o, dict(drug_class="any", objective=o)) for o in OBJ]
    for (name, kw), hep in itertools.product(routes, ["normal", "mild", "moderate", "severe"]):
        r = ask(**{**base, **kw, "hepatic_function": hep})
        for pos, x in enumerate(r["results"] if "results" in r else r["eligible_ranked"], 1):
            out[name, hep, x["id"]] = ("RANKED", x.get("overall", json.dumps(x.get("scores"), sort_keys=True)), tuple(x.get("concerns", [])), pos)
        for key, tag in (("eligible_unranked", "WITHHELD"), ("excluded", "EXCLUDED")):
            for x in r.get(key, []):
                out[name, hep, x["id"]] = (tag, None, tuple(sorted(str(q.get("rule", q.get("id"))) for q in x.get("reasons", []))), None)
    return out


def arm(gate, value):
    eligibility.HARD_RULES = [dict(r, applies=patched) if gate and r["id"] == "hepatic_restricted" else r for r in rules]
    eligibility._rule_hepatic_restricted = patched if gate else orig
    RIV["hepatic_safety"] = VAL if value else riv0
    return grid(), cells()


try:
    A = {n: arm(*v) for n, v in {"base": (0, 0), "E": (1, 0), "R": (0, 1), "ER": (1, 1), "base2": (0, 0)}.items()}
finally:
    eligibility.HARD_RULES, eligibility._rule_hepatic_restricted, RIV["hepatic_safety"] = rules, orig, riv0
g0, b = A["base"]
assert g0 == PIN and A["base2"] == A["base"], "harness does not reproduce the pin, or does not restore"
rep = {"pin_reproduced": True, "objectives": len(OBJ), "arms": {}}
for n in ("E", "R", "ER"):
    g, c = A[n]
    assert set(c) == set(b)
    mv = {k: (b[k], c[k]) for k in b if b[k][0] != c[k][0]}
    other = [k for k in b if b[k][0] == c[k][0] and b[k][:3] != c[k][:3]]
    empt = sorted({(k[0], k[1]) for k in b if any(v[0] == "RANKED" for q, v in b.items() if q[:2] == k[:2])
                   and not any(v[0] == "RANKED" for q, v in c.items() if q[:2] == k[:2])})
    rep["arms"][n] = {"grid": g, "grid_moves": g != g0,
        "bucket_moves": sorted(f"{k[1]} | {k[0]} | {k[2]}: {x[0]} (rank {x[3]}) -> {y[0]}" for k, (x, y) in mv.items()),
        "drugs_moved": sorted({k[2] for k in mv}), "levels_moved": sorted({k[1] for k in mv}),
        "score_or_text_changes_elsewhere": [f"{k}: {b[k]} -> {c[k]}" for k in other][:20],
        "queries_left_with_nothing_ranked": empt}
print(json.dumps(rep, indent=1))
