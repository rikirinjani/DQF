"""Why does the identity-wrapped status-quo arm differ from the unwrapped extended grid?
Runs both IN ONE PROCESS so nothing else can vary."""
import asyncio, hashlib, inspect, itertools, json, sys
sys.path.insert(0, "api")
import server
from server import QueryRequest
CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
LEVELS = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]
print("_compute_safety   :", inspect.signature(server._compute_safety))
print("_generate_concerns:", inspect.signature(server._generate_concerns))

_s, _c = server._compute_safety, server._generate_concerns
def run():
    h, n = hashlib.sha256(), 0
    for pain, cv in (("inflammatory","moderate"), ("none","low")):
        for cls, age, renal, preg, lac, hep in itertools.product(
                CLASSES, [30,70], LEVELS, PREG, ["no","yes"], LEVELS):
            r = asyncio.run(server.query_drugs(QueryRequest(
                age=age, renal_function=renal, cv_risk=cv, gi_risk="high", pain_type=pain,
                drug_class=cls, prioritize="balanced", pregnancy_status=preg,
                lactation=lac, hepatic_function=hep)))
            h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
    return h.hexdigest(), n

bare, n1 = run()
def ps(drug, gi, cv, renal, age, preg, lac, hep, *a, **k):
    return _s(dict(drug), gi, cv, renal, age, preg, lac, hep, *a, **k)
def pc(drug, scores, gi, cv, renal, pain, preg, lac, hep, *a, **k):
    return _c(dict(drug), scores, gi, cv, renal, pain, preg, lac, hep, *a, **k)
server._compute_safety, server._generate_concerns = ps, pc
try:
    wrapped, n2 = run()
finally:
    server._compute_safety, server._generate_concerns = _s, _c
print(json.dumps({"unwrapped": bare, "identity_wrapped": wrapped,
                 "identical": bare == wrapped, "queries": [n1, n2]}, indent=1))
