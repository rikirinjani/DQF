"""Acceptance tests for measure_cells.py. The pin is read from run_gate2.py; if a
stored value used below changes, pick another drug. From the repo root: python measurement/check_measure_cells.py measurement/measure_cells.py"""
import copy, importlib.util, json, os, sys, tempfile, time
sys.path.insert(0, "api")
p = os.path.abspath(sys.argv[1]); s = importlib.util.spec_from_file_location("measure_cells", p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
print("testing", m.__file__)
import server
import re; PIN = re.search(r'^EXPECTED_GRID = "(\w+)"', open("run_gate2.py", encoding="utf-8").read(), re.M).group(1)
HEP = "hepatic_safety"; D = {d["id"]: d for d in server.drugs}; snap = copy.deepcopy(server.drugs); bad = []
SEV = "severe impairment: not recommended (label)"; MS = "moderate/severe impairment: not recommended (label)"
CEL = D["celecoxib"][HEP]
def o(d, v, f=HEP, **k): return {"drug": d, "field": f, "stored": D[d].get(f), "value": v, **k}
def check(n, ok, info=""): print("ok  " if ok else "FAIL", n, "" if ok else str(info)[:500]); ok or bad.append(n)
def raises(n, spec, exc=None):
    try: m.check_spec(spec)
    except (exc or m.SpecError): return check(n, True)
    except Exception as e: return check(n, False, repr(e))
    check(n, False, "no error")
G = {"arms": {"a": [o("insulin-glargine", "caution")]}}
m.check_spec(G)
raises("no arms", {}); raises("empty arms", {"arms": {}}); raises("arm not list", {"arms": {"a": {}}})
raises("missing key", {"arms": {"a": [{"drug": "celecoxib", "field": HEP, "value": "safe"}]}})
raises("unknown drug", {"arms": {"a": [dict(o("celecoxib", "safe"), drug="nope")]}})
raises("bad field", {"arms": {"a": [dict(o("celecoxib", "safe"), field="class")]}})
raises("stale stored", {"arms": {"a": [dict(o("celecoxib", "safe"), stored="caution")]}})
raises("cell twice", {"arms": {"a": [o("celecoxib", "safe"), o("celecoxib", "safe")]}})
raises("new value", {"arms": {"a": [o("celecoxib", "zzz")]}}); m.check_spec({"arms": {"a": [o("celecoxib", "zzz")]}, "new_values": ["zzz"]})
raises("combine unknown", dict(G, combine=["b"])); raises("reserved", {"arms": {"base": []}}); raises("reserved2", {"arms": {"combined": []}})
raises("combine conflict", {"arms": {"a": [o("celecoxib", "safe")], "b": [o("celecoxib", "caution")]}, "combine": ["a", "b"]})
m.check_spec({"arms": {"a": [o("celecoxib", "safe")], "b": [o("celecoxib", "safe")]}, "combine": ["a", "b"]})
t = time.time()
spec = {"arms": {"noop": [], "riv": [o("rivaroxaban", SEV)], "cel": [o("celecoxib", "caution")], "glargine": [o("insulin-glargine", "caution")],
  "felo": [o("felodipine", "advise of potential fetal harm (label)", "pregnancy_safety")]}, "combine": ["riv", "glargine"]}
missing = next((d["id"] for d in server.drugs if HEP not in d), None); print("drug without the field:", missing)
if missing: spec["arms"]["absent"] = [o(missing, "caution")]
r = m.measure(spec, PIN); print("seconds", round(time.time() - t)); json.dumps(r)
check("drugs restored exactly", server.drugs == snap and [list(a) for a in server.drugs] == [list(a) for a in snap])
A = r["arms"]; check("top", r["pin_reproduced"] is True and r["restored"] is True and r["rows"] > 1000 and r["queries_per_arm"] % 64 == 0, {k: r[k] for k in r if k != "arms"})
n = A["noop"]; check("noop", n["grid"] == PIN and not n["grid_moves"] and not any(n[k] for k in ("bucket_moves", "ranked_changes", "by_hepatic", "other_drugs_changed", "emptied_queries", "filled_queries")), n)
b = A["riv"]["bucket_moves"]; check("riv only riv, moderate, excluded to ranked", b and all(x["drug"] == "rivaroxaban" and x["hepatic"] == ["moderate"] and x["from"] == "EXCLUDED" and x["to"] in ("RANKED", "WITHHELD") for x in b) and any(x["to"] == "RANKED" for x in b), b)
check("riv grid blind", A["riv"]["grid_moves"] is False and not A["riv"]["other_drugs_changed"], A["riv"]["other_drugs_changed"])
c = A["cel"]; b = c["bucket_moves"]; check("cel severe", b and {x["drug"] for x in b} == {"celecoxib"} and all(x["hepatic"] == ["severe"] and x["from"] == "EXCLUDED" for x in b), b)
mod = [x for x in c["by_hepatic"] if x["level"] == "moderate"]; check("cel moderate scores same, wording differs", len(mod) == 1 and mod[0]["safety_delta"] == [0, 0] and mod[0]["overall_delta"] == [0, 0] and "Moderate liver impairment: label says halve the dose" in mod[0]["concerns_removed"], mod)
check("cel nothing else at normal/mild", {x["level"] for x in c["by_hepatic"]} == {"moderate"}, [x["level"] for x in c["by_hepatic"]])
check("cel grid", c["grid"] == "56b516612fb30c1a6c6fc4b6ec0c0fc2f06c500402955611d3ca93e58f3abc04" or c["grid_moves"] is True)
h = {x["level"]: x for x in A["glargine"]["by_hepatic"]}; check("glargine levels", set(h) == {"mild", "moderate", "severe"} and h["mild"]["safety_delta"] == [-1, -1] and h["moderate"]["safety_delta"] == [-2, -2], h)
check("glargine warn", h["moderate"]["concerns_added"].get("Caution in hepatic impairment") == h["moderate"]["rows"] and "Caution in hepatic impairment" not in h["mild"]["concerns_added"] and h["mild"]["rank_better"] == 0, h)
check("glargine no moves", not A["glargine"]["bucket_moves"])
f = A["felo"]["bucket_moves"]; check("felo withheld to ranked in pregnancy", f and all(x["drug"] == "felodipine" and x["from"] == "WITHHELD" and "not_pregnant" not in x["pregnancy"] for x in f), f)
cm = A["combined"]; check("combined", {x["drug"] for x in cm["bucket_moves"]} == {"rivaroxaban"} and {x["drug"] for x in cm["by_hepatic"]} >= {"insulin-glargine"}, cm["bucket_moves"])
bk = {("q", "low", "normal", "not_pregnant", "no", "a"): dict(state="RANKED", rank=1, overall=5, safety=9, concerns=("x", "y"), rules=(), rest="r"), ("q", "low", "normal", "not_pregnant", "no", "b"): dict(state="EXCLUDED", rank=None, overall=None, safety=None, concerns=(), rules=("z",), rest=None)}
ak = copy.deepcopy(bk); ka, kb = list(bk); ak[ka].update(state="EXCLUDED", rank=None, overall=None, safety=None, concerns=(), rules=("k",), rest=None)
z = m.compare(bk, ak, {"a"}); check("emptied", [list(q) for q in z["emptied_queries"]] == [["q", "low", "normal", "not_pregnant", "no"]] and not z["filled_queries"] and not z["other_drugs_changed"], z)
ak = copy.deepcopy(bk); ak[kb]["rules"] = ("zz",); check("other via rules", m.compare(bk, ak, {"a"})["other_drugs_changed"] == ["b"])
ak = copy.deepcopy(bk); ak[ka]["rest"] = "s"; check("other via rest", m.compare(bk, ak, {"b"})["other_drugs_changed"] == ["a"])
ak = copy.deepcopy(bk); ak[ka]["concerns"] = ("y", "x"); check("order ignored for targets", not m.compare(bk, ak, {"a"})["by_hepatic"])
try: m.compare(bk, {ka: bk[ka]}, {"a"}); check("keys differ", False)
except RuntimeError: check("keys differ", True)
try: m.measure(G, "0" * 64); check("wrong pin", False)
except RuntimeError as e: check("wrong pin", "0" * 64 in str(e) and PIN in str(e), e)
q = tempfile.mkdtemp(); sp = os.path.join(q, "s.json"); json.dump({"arms": {"a": [dict(o("celecoxib", "safe"), stored="no")]}}, open(sp, "w", encoding="utf-8")); check("cli code 2", m.main([sp, "--pin", PIN]) == 2)
json.dump({"arms": {"a": []}}, open(sp, "w", encoding="utf-8")); op = os.path.join(q, "o.json"); check("cli out", m.main([sp, "--pin", PIN, "--out", op]) in (0, None) and b"\r" not in open(op, "rb").read() and json.load(open(op, encoding="utf-8"))["pin_reproduced"])
print("FAILED" if bad else "ALL PASS", bad); sys.exit(bool(bad))
