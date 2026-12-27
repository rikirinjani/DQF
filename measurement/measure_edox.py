"""edoxaban is RANKED at moderate hepatic impairment while its own stored value says
'moderate/severe impairment: not recommended (label)'.

_rule_hepatic_restricted returns False before reading the value unless hepatic_function
== 'severe', so the 'moderate/' half of the value has never done anything.

The fix must touch ONLY the moderate level and ONLY a value that names moderate. The
naive version -- letting moderate fall through to the existing body -- would also make
every HEP_UNKNOWN value return None at moderate, withholding a dozen drugs that are
ranked there today. This script measures the ISOLATED fix and asserts that side effect
did not happen.
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import eligibility, server
from server import QueryRequest

VAL = "moderate/severe impairment: not recommended (label)"
HEP_RESTRICTED_MODERATE = {VAL}
EXPECTED_GRID = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
carriers = sorted(d["id"] for d in server.drugs if d.get("hepatic_safety") == VAL)
print(f"# carriers of the value: {carriers}", file=sys.stderr)

_orig = eligibility._rule_hepatic_restricted
_rules = list(eligibility.HARD_RULES)

def _patched(drug, patient):
    hf = patient.get("hepatic_function", "normal")
    if hf == "moderate":
        # ONLY a value naming moderate restricts here. Unknown values keep
        # withholding at severe only, exactly as before.
        return drug.get("hepatic_safety") in HEP_RESTRICTED_MODERATE
    return _orig(drug, patient)

def gate_grid():
    out = []
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30,70], ["normal","severe"], ["not_pregnant","third_trimester"],
                ["no","yes"], ["normal","severe"]):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=age, renal_function=renal, cv_risk=cv, gi_risk="high", pain_type=pain,
                drug_class=cls, prioritize="balanced", pregnancy_status=preg,
                lactation=lac, hepatic_function=hep)))
            out.append(json.dumps(r, sort_keys=True, ensure_ascii=False))
    return out

def buckets():
    res = {}
    for cls in ("any", "Anticoagulant"):
        for hep in ("normal", "mild", "moderate", "severe"):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=55, renal_function="normal", cv_risk="low", gi_risk="low",
                pain_type="none", drug_class=cls, prioritize="balanced",
                pregnancy_status="not_pregnant", lactation="no", hepatic_function=hep)))
            rank = {x["id"]: x["overall"] for x in r["results"]}
            unr = {x["id"] for x in r.get("eligible_unranked", [])}
            exc = {x["id"] for x in r.get("excluded", [])}
            for i in sorted(set(rank) | unr | exc):
                res[f"{cls}|{hep}|{i}"] = ("RANKED", rank[i]) if i in rank else \
                    ("WITHHELD", None) if i in unr else ("EXCLUDED", None)
    return res

try:
    off_rows, off_b = gate_grid(), buckets()
    eligibility._rule_hepatic_restricted = _patched
    eligibility.HARD_RULES = [dict(r, applies=_patched)
                              if r["id"] == "hepatic_restricted" else r for r in _rules]
    on_rows, on_b = gate_grid(), buckets()
finally:
    eligibility._rule_hepatic_restricted = _orig
    eligibility.HARD_RULES = _rules

def _h(rows):
    h = hashlib.sha256()
    for s in rows: h.update(s.encode())
    return h.hexdigest()
offs, ons = _h(off_rows), _h(on_rows)
trans = {}
for k in set(off_b) | set(on_b):
    a, b = off_b.get(k, ("ABSENT", None)), on_b.get(k, ("ABSENT", None))
    if a[0] != b[0]:
        trans.setdefault(f"{a[0]}->{b[0]}", []).append(k)
moved = {k: [off_b[k][1], on_b[k][1]] for k in off_b
         if k in on_b and off_b[k][0] == on_b[k][0] == "RANKED" and off_b[k][1] != on_b[k][1]}
print(json.dumps({
 "carriers": carriers,
 "gate_grid": {"off_sha": offs, "on_sha": ons, "off_reproduces_pin": offs == EXPECTED_GRID,
   "rows_differing": sum(1 for a,b in zip(off_rows,on_rows) if a != b),
   "PIN_WOULD_MOVE": offs != ons},
 "transition_counts": {k: len(v) for k, v in trans.items()},
 "transitions": {k: sorted(v) for k, v in trans.items()},
 "scores_moved": moved,
 "SIDE_EFFECT_CHECK_no_unknown_withheld_at_moderate": not any(
     v[0] == "WITHHELD" for k, v in on_b.items()
     if "|moderate|" in k and off_b.get(k, ("",))[0] == "RANKED"
     and k.split("|")[-1] not in carriers),
 "mild_and_normal_untouched": all(off_b[k] == on_b.get(k) for k in off_b
                                  if "|normal|" in k or "|mild|" in k),
 "severe_untouched": all(off_b[k] == on_b.get(k) for k in off_b if "|severe|" in k),
}, indent=1))
