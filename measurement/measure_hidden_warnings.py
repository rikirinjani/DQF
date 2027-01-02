"""Which warnings does the 4-item display cap hide, and what does protecting them change?

Arms (api/ is not edited; the real function is rebuilt from its own source with one edit):
  H  protect "Caution in hepatic impairment"
  S  protect every warning triggered by the patient's own organ risks
Truth is the same function without a cap. Run from the repo root. Prints JSON.
"""
import asyncio, collections, hashlib, inspect, itertools, json, sys
sys.path.insert(0, "api")
import server
from server import QueryRequest

PIN = "57a82786b28a7c08d289e29e734c5c1878e2c18bb5414aeccd9c7c38f1aaf216"
ORIG = server._generate_concerns
SRC = inspect.getsource(ORIG)
LIVER = ("Caution in hepatic impairment",)
ORGAN = ("GI risk", "CV risk", "Renal risk", "Aluminum toxicity (CKD)") + LIVER
CLASSES = ["any", "NSAID", "Statin", "PPI", "H2RA", "Antacid", "Alginate", "Mucosal Protectant",
           "Anticoagulant", "Antihypertensive", "Diabetes"]


def build(old, new):
    assert SRC.count(old) == 1, old
    ns = {}
    exec(SRC.replace(old, new), server.__dict__, ns)
    return ns["_generate_concerns"]


MARK = '"Pregnancy caution")'
ARMS = {"base": ORIG,
        "H": build(MARK, '"Pregnancy caution", *%r)' % (LIVER,)),
        "S": build(MARK, '"Pregnancy caution", *%r)' % (ORGAN,)),
        "full": build("advisory[:max(0, 4 - len(critical))]", "advisory")}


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


PROFILES = list(itertools.product(["normal", "mild", "moderate", "severe"], ["low", "high"],
    ["low", "high"], ["normal", "severe"], ["inflammatory", "none"],
    ["not_pregnant", "first_trimester", "third_trimester"], ["no", "yes"]))


def rows():
    out = {}
    for p in PROFILES:
        hep, gi, cv, ren, pain, pr, lac = p
        r = ask(age=70, drug_class="any", hepatic_function=hep, gi_risk=gi, cv_risk=cv, renal_function=ren,
                pain_type=pain, pregnancy_status=pr, lactation=lac, prioritize="balanced")
        for i, x in enumerate(r["results"], 1):
            out[p, x["id"]] = (i, json.dumps({k: v for k, v in x.items() if k != "concerns"}, sort_keys=True), x["concerns"])
    return out


try:
    R = {}
    for n, f in ARMS.items():
        server._generate_concerns = f
        R[n] = (grid(), rows())
finally:
    server._generate_concerns = ORIG
assert R["base"][0] == PIN, R["base"][0]
b, full = R["base"][1], R["full"][1]
rep = {"pin_reproduced": True, "profiles": len(PROFILES), "ranked_rows": len(b), "arms": {}}
for n in ("base", "H", "S"):
    g, c = R[n]
    assert set(c) == set(full) and all(set(c[k][2]) <= set(full[k][2]) for k in c)
    hid, tot, by, newly = (collections.Counter() for _ in range(4))
    for k in c:
        tot.update(full[k][2]); gone = set(full[k][2]) - set(c[k][2]); hid.update(gone)
        if gone & set(ORGAN): by[k[1]] += 1
        newly.update(set(b[k][2]) - set(c[k][2]))
    rep["arms"][n] = {"grid": g, "organ_warnings_hidden": {t: f"{hid[t]} of {tot[t]}" for t in ORGAN},
        "rows_with_a_hidden_organ_warning": sum(by.values()), "worst_drugs": dict(by.most_common(8)),
        "other_hidden": {t: v for t, v in hid.most_common() if t not in ORGAN},
        "newly_hidden_vs_today": dict(newly),
        "list_lengths": dict(sorted(collections.Counter(len(v[2]) for v in c.values()).items())),
        "rows_whose_list_changes": sum(c[k][2] != b[k][2] for k in c),
        "only_order_changes": sum(c[k][2] != b[k][2] and sorted(c[k][2]) == sorted(b[k][2]) for k in c),
        "rank_score_or_other_field_changes": sum(c[k][:2] != b[k][:2] for k in c)}
print(json.dumps(rep, indent=1, ensure_ascii=False))
