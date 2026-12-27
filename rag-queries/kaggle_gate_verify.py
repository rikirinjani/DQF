# ============================================================
# DQF verification gate on Kaggle CPU (reusable).
#
# Push: copy this file into a kernel dir as dqf-gate-verify-cpu.py, set EXPECTED_HEAD
# to the pushed commit, `kaggle kernels push -p <dir>`; pull results with
# `kaggle kernels output rikirinjani/dqf-gate-verify-cpu -p <dir>`.
#
# Steps: clone @ EXPECTED_HEAD -> deps -> 704-query legacy grid -> optional patch
# -> grid again -> 9 suites in parallel -> classifier reproduction -> negative
# control on a pre-fix commit.
# Output: /kaggle/working/gate_results.json
#
# READ THIS BEFORE TRUSTING grid_before == grid_after:
# with PATCH_B64 empty, both hashes are taken from the SAME tree, so their being
# equal proves nothing. That comparison is only meaningful when a patch is
# applied between them. What makes the grid check real either way is
# EXPECTED_GRID below, which pins the hash to the value established across
# platforms; a silent change to legacy scoring fails there, not in before/after.
#
# The 704-query grid covers the LEGACY path only. It is NOT evidence about the
# objective-scoped path (eligible_ranked / eligible_unranked / excluded).
#
# AND NEITHER THE GRID NOR THE SUITES REACH THE CURATION SCRIPTS. No suite imports
# rag-queries/curation/*, so a green run says nothing about a change to one of them;
# 77aca33 (the A1c classifier fix) would have passed this gate unchanged either way.
# That is what the classifier-reproduction step below is for: it re-derives the
# proposal from the TRACKED raw harvest and compares it to the committed file. Add a
# step of the same shape for any other curation script a change touches.
# ============================================================
import json
import os
import subprocess
import sys

REPO = "https://github.com/rikirinjani/DQF.git"
EXPECTED_HEAD = "__HEAD__"
# Optional: base64 of a `git diff` against EXPECTED_HEAD, applied after the clone so
# uncommitted work can be verified before the user approves a commit/push.
PATCH_B64 = "__PATCH__"
REPO_DIR = "/tmp/dqf-repo"
# The legacy grid hash. Re-pinned 2026-12-27 to the value BOTH platforms produce
# at de84139: Kaggle (Linux x86, kernel v45) and the Mac mini (Darwin arm64,
# run_gate2.py) each returned 5b13fcb6...f78c over 704 queries, so the hash is not
# platform-specific. The two gates' GRID blocks are token-for-token identical
# (225 tokens each; they differ only in line wrapping), which is what makes one
# shared pin meaningful.
# This pin had been left at ff2b679e for FOUR re-pins -- ff2b679e -> cc0e99dc
# (stage 1c) -> 0cc9a07c (SGLT2 pregnancy) -> 3e6c199f (hepatic) -> 5b13fcb6
# (L1 lactation) -- against the rule stated on the next line, so the Kaggle arm
# silently reported a grid mismatch while the Mac arm was green. If you change
# legacy scoring, set this to "" for the measuring run and update it in the SAME
# commit that changes the behaviour, never afterwards.
EXPECTED_GRID = "5b13fcb669aad07bcb593a7a3ceb55c708a59eb04883de52303fe0929f9cf78c"
RESULTS = {"expected_head": EXPECTED_HEAD}

subprocess.run(["git", "clone", "--depth", "1", REPO, REPO_DIR], check=True, timeout=300)
head = subprocess.run(["git", "-C", REPO_DIR, "rev-parse", "--short=7", "HEAD"],
                      capture_output=True, text=True).stdout.strip()
RESULTS["head"] = head
print("HEAD:", head, "| expected:", EXPECTED_HEAD, flush=True)
assert head == EXPECTED_HEAD[:7], f"HEAD mismatch: {head} != {EXPECTED_HEAD}"
subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "fastapi", "uvicorn", "pydantic", "requests"], check=True)

GRID = r"""
import asyncio, hashlib, itertools, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server, smoke_api_grid as g
from server import QueryRequest
h = hashlib.sha256(); n = 0
for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
    for cls, age, renal, preg, lac, hep in itertools.product(g.CLASSES, [30, 70], ["normal", "severe"],
            ["not_pregnant", "third_trimester"], ["no", "yes"], ["normal", "severe"]):
        r = asyncio.run(server.query_drugs(QueryRequest(age=age, renal_function=renal, cv_risk=cv, gi_risk="high",
            pain_type=pain, drug_class=cls, prioritize="balanced", pregnancy_status=preg, lactation=lac, hepatic_function=hep)))
        h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
print(json.dumps({"queries": n, "sha256": h.hexdigest()}))
"""
def grid_hash():
    r = subprocess.run([sys.executable, "-c", GRID], cwd=REPO_DIR, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"error": r.stderr[-600:]}
RESULTS["grid_before"] = grid_hash()
if PATCH_B64 and PATCH_B64 != "__PATCH__":
    import base64
    import hashlib
    patch = base64.b64decode(PATCH_B64)
    RESULTS["patch_sha256"] = hashlib.sha256(patch).hexdigest()
    subprocess.run(["git", "-C", REPO_DIR, "apply", "--whitespace=nowarn", "-"],
                   input=patch, check=True)
    print("applied patch", RESULTS["patch_sha256"][:12], flush=True)


SUITES = [
    "rag-queries/test_indication_gate.py",
    "rag-queries/test_scorer_hardening.py",
    "rag-queries/test_anticoagulant_scorer.py",
    "rag-queries/test_merge_lock.py",
    "rag-queries/test_typed_evidence.py",
           "rag-queries/test_caption_recovery.py",
           "rag-queries/validate_caption_recovery.py",
    "rag-queries/smoke_audit_fixes.py",
    "rag-queries/smoke_api_grid.py",
]
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
RESULTS["grid_after"] = grid_hash()
ok = RESULTS["grid_before"] == RESULTS["grid_after"] and "sha256" in RESULTS["grid_after"]
if EXPECTED_GRID:
    RESULTS["grid_expected"] = EXPECTED_GRID
    RESULTS["grid_matches_expected"] = RESULTS["grid_after"].get("sha256") == EXPECTED_GRID
    ok &= RESULTS["grid_matches_expected"]
print("grid before/after:", RESULTS["grid_before"], RESULTS["grid_after"], flush=True)
from concurrent.futures import ThreadPoolExecutor
def run_suite(t, cwd=REPO_DIR):
    return subprocess.run([sys.executable, t], cwd=cwd, capture_output=True, text=True, env=env)
with ThreadPoolExecutor(4) as ex:
    RUNS = dict(zip(SUITES, ex.map(run_suite, SUITES)))
# negative control: the new checks must fail on the code before fde0203
PRE = "10996c1"
OLD = "/tmp/dqf-old"
subprocess.run(["git", "clone", "-q", "--no-checkout", REPO, OLD], check=True)
subprocess.run(["git", "-C", OLD, "checkout", "-q", PRE], check=True)
import shutil
shutil.copy(REPO_DIR + "/rag-queries/smoke_audit_fixes.py", OLD + "/rag-queries/smoke_audit_fixes.py")
c = run_suite("rag-queries/smoke_audit_fixes.py", OLD)
RESULTS["negative_control"] = {"commit": PRE, "rc": c.returncode, "lines": c.stdout.splitlines(), "stderr": c.stderr[-600:]}
ok &= c.returncode == 1
RESULTS["audit_lines"] = RUNS["rag-queries/smoke_audit_fixes.py"].stdout.splitlines()
for t in SUITES:
    r = RUNS[t]
    lines = (r.stdout or "").strip().splitlines()
    fails = [l for l in lines if l.strip().startswith(("FAIL", "ERROR"))]
    RESULTS[t] = {"rc": r.returncode, "tail": lines[-1] if lines else "",
                  "fails": fails[:10], "stderr": (r.stderr or "")[-600:] if r.returncode else ""}
    ok &= r.returncode == 0
    print(f"{t}: rc={r.returncode} | {RESULTS[t]['tail']}", flush=True)

# ---------------------------------------------------------------
# Classifier reproduction. THIS is the check that exercises 77aca33: none of the
# seven suites imports classify_a1c.py and the legacy grid never reaches it, so
# they would all be green with or without that fix. The raw harvest is tracked,
# so a clean clone can re-derive the proposal and compare it to the committed one.
# ---------------------------------------------------------------
REPRO = "/tmp/a1c-repro.json"
def _api_status():
    return subprocess.run(["git", "-C", REPO_DIR, "status", "--porcelain", "--", "api/"],
                          capture_output=True, text=True).stdout.strip()
# Snapshot api/ BEFORE the run. Under PATCH_B64 the patch legitimately dirties
# api/, so comparing against "" would fail the gate for the patch's own edits --
# it did exactly that on v28. What this step may assert is only that the
# classifier itself changed nothing, i.e. that api/ is the same either side.
_api_before = _api_status()
rc = subprocess.run([sys.executable, "rag-queries/curation/classify_a1c.py", "--out", REPRO],
                    cwd=REPO_DIR, capture_output=True, text=True, env=env)
cls = {"rc": rc.returncode, "stdout_head": rc.stdout.splitlines()[:1],
       "stderr": rc.stderr[-400:] if rc.returncode else ""}
if rc.returncode == 0:
    with open(REPRO, encoding="utf-8") as f:
        got = json.load(f)
    with open(REPO_DIR + "/rag-queries/curation/a1c-proposal.json", encoding="utf-8") as f:
        want = json.load(f)
    cls["counts"] = got["counts"]
    cls["reproduces_committed_proposal"] = got == want
    cls["ertugliflozin_bucket"] = next(
        (b for b in ("proposed", "excluded_by_contract", "needs_review", "gaps")
         if "ertugliflozin" in got[b]), None)
    e = got["proposed"].get("ertugliflozin") or {}
    cls["ertugliflozin"] = {"value": e.get("proposed_value"), "weeks": e.get("horizon_weeks"),
                            "setid": e.get("setid"), "arms": len(e.get("arms") or [])}
    cls["api_before"] = _api_before
    cls["api_after"] = _api_status()
    cls["classifier_touched_api"] = cls["api_after"] != cls["api_before"]
    ok &= (cls["reproduces_committed_proposal"]
           and cls["ertugliflozin_bucket"] == "proposed"
           and cls["ertugliflozin"]["value"] == 0.7
           and cls["ertugliflozin"]["weeks"] == 26
           and not cls["classifier_touched_api"])
else:
    ok = False
RESULTS["classifier_repro"] = cls
print("classifier repro:", json.dumps(cls)[:400], flush=True)

SNAP = r'''
import asyncio, json, sys
sys.path.insert(0, "api")
import server, eligibility
from server import QueryRequest
base = dict(age=45, renal_function="normal", cv_risk="low", gi_risk="low", pain_type="none",
            drug_class="any", prioritize="balanced", pregnancy_status="not_pregnant",
            lactation="no", hepatic_function="normal")
out = {}
r = asyncio.run(server.query_drugs(QueryRequest(**base, objective="erosive_esophagitis_healing")))
out["scoped"] = {"status": r["status"], "ranked": [x["id"] for x in r["eligible_ranked"]],
                 "unranked": len(r["eligible_unranked"]), "excluded": len(r["excluded"])}
for name, kw in (("pregnant", {"pregnancy_status": "third_trimester"}),
                 ("hepatic_moderate", {"hepatic_function": "moderate"}),
                 ("hepatic_severe", {"hepatic_function": "severe"})):
    r = asyncio.run(server.query_drugs(QueryRequest(**dict(base, **kw))))
    out[name] = {"results": len(r["results"]), "excluded": sorted(x["id"] for x in r["excluded"])}
r = asyncio.run(server.query_drugs(QueryRequest(**dict(base, age=70, pain_type="inflammatory"))))
out["legacy_status"] = r.get("status")
out["legacy_summary"] = r["summary"]
out["legacy_top3"] = [x["id"] for x in r["results"][:3]]
nulls = {f: sorted(d["id"] for d in server.drugs if d.get(f) is None)
         for f in ("pregnancy_safety", "lactation_safety", "hepatic_safety")}
out["null_safety_fields"] = nulls
print(json.dumps(out))
'''
r = subprocess.run([sys.executable, "-c", SNAP], cwd=REPO_DIR, capture_output=True, text=True,
                   env=env)
try:
    RESULTS["snapshot"] = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    RESULTS["snapshot"] = {"error": (r.stderr or r.stdout)[-800:]}
    ok = False
print(json.dumps(RESULTS["snapshot"], indent=1), flush=True)

RESULTS["verdict"] = "PASS" if ok else "FAIL"
with open("/kaggle/working/gate_results.json", "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, indent=1)
print("VERDICT:", RESULTS["verdict"], flush=True)
