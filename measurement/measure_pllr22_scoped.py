"""Does the 22-cell pregnancy apply create DQF's first A1c recommendation in pregnancy?

Measured today: the scoped glycemic_control_a1c route returns no_rankable in ALL 192
pregnancy states (64 per trimester) and ok only in the 64 not_pregnant states. So DQF
currently recommends nothing for A1c to any pregnant patient.

Seven of the 22 proposed cells are Diabetes drugs moving from a value that the gate reads
as UNKNOWN (so pregnancy_restricted returns None -> withheld) to one it reads as KNOWN and
unrestricted. If any of them also carries an A1c evidence record, it becomes rankable and
the answer changes from 'no recommendation' to a named drug. That is a far larger
consequence than the 0.2-point score moves measured on the legacy route.

measure_pllr22.py never set QueryRequest.objective, so this was not covered.
"""
import asyncio, copy, json, sys, collections, itertools
sys.path.insert(0, "api")
import server, eligibility
from server import QueryRequest

CELLS = {
 "acarbose": "B", "hydralazine": "C", "propranolol": "C", "terazosin": "C", "verapamil": "C",
 "bisoprolol": "use if clearly needed (label)", "furosemide": "use if clearly needed (label)",
 "liraglutide": "use if clearly needed (label)", "methyldopa": "use if clearly needed (label)",
 "nifedipine": "use if clearly needed (label)", "clonidine": "use if clearly needed (label)",
 "diltiazem": "use if clearly needed (label)", "felodipine": "use if clearly needed (label)",
 "glimepiride": "use if clearly needed (label)",
 "insulin-aspart": "use if clearly needed (label)",
 "insulin-degludec": "use if clearly needed (label)",
 "insulin-lispro": "use if clearly needed (label)",
 "esomeprazole": "use if clearly needed (label)", "lansoprazole": "use if clearly needed (label)",
 "omeprazole": "use if clearly needed (label)", "pantoprazole": "use if clearly needed (label)",
 "indapamide": "insufficient human data (label)",
}
LEV = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]

byid = {d["id"]: d for d in server.drugs}
diabetes = sorted(i for i in CELLS if byid.get(i, {}).get("class") == "Diabetes")
print(f"# diabetes drugs among the 22: {diabetes}", file=sys.stderr)
for i in diabetes:
    has = bool((byid[i].get("l4_clinical") or {}).get("a1c_efficacy"))
    print(f"#   {i:18s} a1c_efficacy record: {has}  old={byid[i].get('pregnancy_safety')!r} new={CELLS[i]!r}",
          file=sys.stderr)

def scoped_states(lst):
    server.drugs = lst
    out = {}
    for age, renal, preg, lac, hep in itertools.product([30,70], LEV, PREG, ["no","yes"], LEV):
        r = asyncio.run(server.query_drugs(QueryRequest(age=age, renal_function=renal,
            cv_risk="low", gi_risk="high", pain_type="none", drug_class="any",
            prioritize="balanced", pregnancy_status=preg, lactation=lac,
            hepatic_function=hep, objective="glycemic_control_a1c")))
        out[(age,renal,preg,lac,hep)] = (
            r.get("status"),
            tuple(sorted((x["id"], x.get("overall")) for x in (r.get("eligible_ranked") or []))),
            tuple(sorted(x["id"] for x in (r.get("eligible_unranked") or []))))
    return out

off_list = copy.deepcopy(server.drugs)
on_list = copy.deepcopy(server.drugs)
for d in on_list:
    if d["id"] in CELLS:
        d["pregnancy_safety"] = CELLS[d["id"]]
try:
    off, on = scoped_states(off_list), scoped_states(on_list)
finally:
    server.drugs = off_list

st_off = collections.Counter(v[0] for v in off.values())
st_on  = collections.Counter(v[0] for v in on.values())
newly_ok = [k for k in off if off[k][0] != "ok" and on[k][0] == "ok"]
first_rank = collections.Counter()
for k in newly_ok:
    for i, s in on[k][1]:
        first_rank[i] += 1
by_preg_on = collections.defaultdict(collections.Counter)
for k, v in on.items():
    by_preg_on[k[2]][v[0]] += 1
print(json.dumps({
 "diabetes_cells_in_the_22": diabetes,
 "distinct_states": len(off),
 "status_OFF": dict(st_off), "status_ON": dict(st_on),
 "states_that_become_rankable": len(newly_ok),
 "by_pregnancy_status_ON": {k: dict(v) for k, v in by_preg_on.items()},
 "drugs_newly_ranked_in_those_states": dict(first_rank.most_common()),
 "example_newly_ok_state": (lambda k: {"patient": dict(zip(("age","renal","pregnancy","lactation","hepatic"), k)),
    "off": {"status": off[k][0], "ranked": off[k][1][:4], "withheld": off[k][2][:6]},
    "on": {"status": on[k][0], "ranked": on[k][1][:4], "withheld": on[k][2][:6]}})(newly_ok[0]) if newly_ok else None,
}, indent=1))
