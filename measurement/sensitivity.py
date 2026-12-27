"""Does the EXTENDED grid discriminate changes the current 704-pin cannot see?

The sharpest test available: hepatic scoring options A, B and C all produce the IDENTICAL
704-grid hash 416cb903ddcc52ed... They differ only at mild and moderate, which the pinned
grid does not sample. If the extended grid gives three DISTINCT hashes, the extension
demonstrably discriminates. If it does not, the extension proposal's premise is false.

The remap is applied ONLY to the two scoring functions. eligibility still reads the real
stored value, so the gate behaves identically in every arm -- which is what option B
depends on (it defers the restriction to the gate).
"""
import asyncio, copy, hashlib, itertools, json, sys
sys.path.insert(0, "api")
import server, eligibility
from server import QueryRequest

CLASSES = ["any","NSAID","Statin","PPI","H2RA","Antacid","Alginate","Mucosal Protectant",
           "Anticoagulant","Antihypertensive","Diabetes"]
LEVELS = ["normal","mild","moderate","severe"]
PREG = ["not_pregnant","first_trimester","second_trimester","third_trimester"]
BARE = {"safe", "caution", "contraindicated"}
CUR = "3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05"
EXT = "b55061a42b55699ea060b0f7a910dc6cfd0e1d8a1746fa15c8af22ec4b0e230c"

def remap_status_quo(v, level):  return v
def remap_A(v, level):           return v if v in BARE else "caution"
def remap_C(v, level):
    if v in BARE: return v
    return "contraindicated" if v in eligibility.HEP_RESTRICTED else "caution"
def remap_B(v, level):
    """Restricted values read 'safe' BELOW the level they restrict; the gate owns the rest."""
    if v in BARE: return v
    if v in eligibility.HEP_RESTRICTED:
        restricts_at = ("moderate", "severe") if v.startswith("moderate/severe") else ("severe",)
        return "caution" if level in restricts_at else "safe"
    return "caution"

OPTIONS = {"status_quo": remap_status_quo, "A_mirror_norm_lact": remap_A,
           "B_gate_deferred": remap_B, "C_strict": remap_C}

_safety, _concerns = server._compute_safety, server._generate_concerns

def grid(remap, levels_hep, levels_renal, pregs):
    def patched_safety(drug, gi, cv, renal, age, preg, lac, hep, *a, **k):
        d = dict(drug)
        if "hepatic_safety" in drug:  # never ADD the key: six drugs lack it and the
            d["hepatic_safety"] = remap(drug["hepatic_safety"], hep)  # scorer defaults them to safe
        return _safety(d, gi, cv, renal, age, preg, lac, hep, *a, **k)
    def patched_concerns(drug, scores, gi, cv, renal, pain, preg, lac, hep, *a, **k):
        d = dict(drug)
        if "hepatic_safety" in drug:
            d["hepatic_safety"] = remap(drug["hepatic_safety"], hep)
        return _concerns(d, scores, gi, cv, renal, pain, preg, lac, hep, *a, **k)
    server._compute_safety, server._generate_concerns = patched_safety, patched_concerns
    try:
        h, n = hashlib.sha256(), 0
        for pain, cv in (("inflammatory","moderate"), ("none","low")):
            for cls, age, renal, preg, lac, hep in itertools.product(
                    CLASSES, [30,70], levels_renal, pregs, ["no","yes"], levels_hep):
                r = asyncio.run(server.query_drugs(QueryRequest(
                    age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
                    pain_type=pain, drug_class=cls, prioritize="balanced",
                    pregnancy_status=preg, lactation=lac, hepatic_function=hep)))
                h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
        return h.hexdigest(), n
    finally:
        server._compute_safety, server._generate_concerns = _safety, _concerns

out = {"current_pin_704": {}, "extended_grid_5632": {}}
for name, fn in OPTIONS.items():
    s, n = grid(fn, ["normal","severe"], ["normal","severe"], ["not_pregnant","third_trimester"])
    out["current_pin_704"][name] = s
for name, fn in OPTIONS.items():
    s, n = grid(fn, LEVELS, LEVELS, PREG)
    out["extended_grid_5632"][name] = s

cur, ext = out["current_pin_704"], out["extended_grid_5632"]
out["verdict"] = {
 "status_quo_reproduces_live_pin": cur["status_quo"] == CUR,
 "status_quo_reproduces_extended_baseline": ext["status_quo"] == EXT,
 "distinct_hashes_under_current_pin": len(set(cur.values())),
 "distinct_hashes_under_extended_grid": len(set(ext.values())),
 "ABC_identical_under_current_pin": len({cur[k] for k in ("A_mirror_norm_lact","B_gate_deferred","C_strict")}) == 1,
 "ABC_distinct_under_extended_grid": len({ext[k] for k in ("A_mirror_norm_lact","B_gate_deferred","C_strict")}) == 3,
}
print(json.dumps(out, indent=1))
