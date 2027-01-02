"""DQF gate, Mac edition. run_gate.py's 9 suites + 704-query grid, plus the
classifier-reproduction steps the Kaggle kernel has and run_gate.py does not.

  ./.venv/bin/python run_gate2.py --out gate_<label>.json --label <label>

Runs against whatever is in the tree, so the caller controls the tree state.
This folder is NOT a git checkout, so "did the classifier touch api/" is decided
by hashing api/ before and after, not by git status.
"""
import argparse, hashlib, itertools, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

PY_EXE = "./.venv/bin/python"
# Re-pinned 2026-12-25 for the stage-1c unknown-safety fix (QMS 034).
# Previous: ff2b679e0b35d94ff698bef9d1939d397f019a838fe629bb0a362905bee02716
# Verified one-directional: 192 of 704 cases differ, ALL ranked -> unranked,
# zero more permissive (griddiff.py, fix on vs off).
# Re-pinned again 2026-12-25 for stage 1d, stated restrictions (QMS 034).
# Previous (stage 1c): cc0e99dcdc6ddc3cf575e7be1cfed24b52d39b860d89a6c48809e372d76e8d47
# Verified against the cc0e99dc baseline ITSELF: the OFF arm was the untouched
# pre-1d file and its grid hashed to cc0e99dc exactly, so the diff is against
# what was really pinned. 240 of 704 cases differ; ZERO gained ranked, ZERO left
# excluded, ZERO exclusions unexplained by a restricted value for that patient.
# Includes the dabigatran HEP_UNKNOWN move: newly WITHHELD in 32 cases. (A first
# diff removed only the two registry lines, so that move sat in both arms and
# went unmeasured; redone.)
# NOTE unranked -> excluded is legitimate at 1d (atenolol was hepatic-unknown
# and is now pregnancy-restricted), so 1c's one-directional test is not reused.
# Re-pinned 2026-12-25 for the SGLT2 pregnancy APPLY (user-approved), a DATA
# change, not a rule change: empagliflozin and dapagliflozin bare "C" -> the
# "avoid ... 2nd/3rd trimester (label)" string the other two SGLT2s carried.
# Previous (stage 1d): 0b1f5f6b2e352a98e9d81b3d2f3ce908219c04c90b8b2a521afd2793db2e3f1d
# Verified: the OFF arm was HEAD's drugs.json and hashed to that pin exactly.
# 64 of 704 cases differ; ZERO gained ranked, ZERO left excluded, and the ONLY
# drugs that moved were those two -- no unexpected movers.
# Re-pinned 2026-12-26 for the mapped-hepatic-11 APPLY (user-approved), a DATA
# change, not a rule change: rabeprazole bare "safe" -> "severe impairment: not
# recommended (label)", and omeprazole/lansoprazole/esomeprazole bare "safe" ->
# bare "caution", all four hand-read from their DailyMed 8.6 sections.
# Previous (SGLT2 pregnancy apply): 0cc9a07c2563289df26da099fe1617b6604870480fb81690202be745740139c1
# Verified with griddiff_hep11.py, which swaps server.drugs IN MEMORY rather
# than swapping the file -- the 2026-12-25 incident left api/drugs.json mutated
# because a file write sat outside its try. The OFF arm was HEAD's drugs.json
# and hashed to the previous pin EXACTLY. 64 of 704 cases differ; ZERO newly
# ranked, ZERO scores ROSE, ZERO left excluded, and the only movers were those
# four drugs. All 64 newly-excluded rows are rabeprazole at severe, every one
# explained by a restricted value. The three "caution" PPIs GAINED the
# "Caution in hepatic impairment" concern line; none lost one.
# KNOWN LIMIT, measured not fixed: the grid has only normal and severe rows, so
# it cannot see that at mild/moderate rabeprazole takes a silent -1 safety with
# NO concern line -- its label-tagged value misses every branch of the bare
# string chain at server.py:308 and :765 and falls to the generic penalty. That
# defect predates this apply (5 drugs already carry restricted values); this
# makes it 6. hep_mildmod.py has the numbers.
# Re-pinned 2026-12-27 for the L1 lactation stop-rule apply (QMS 043, commit 344f9c7).
# Previous (four hand-read hepatic labels): 3e6c199ff950941ded9138e11c6c87cb7559505d0ad42e607efb00cba03c4b05
# Verified against the 3e6c199f baseline ITSELF: d98bc3a's api/drugs.json (blob
# e569be1b) was copied from the laptop -- NOT read from the Mac's own git, whose head
# is stale at 843713b2 -- hash-checked on both machines, swapped in with every other
# input at 344f9c7, and the grid hashed to 3e6c199f EXACTLY. So api/drugs.json is the
# ONLY input that moved the hash, and this pin absorbs nothing else. The applied file
# was restored and re-verified at 803c9b06 afterwards.
# Buckets are IDENTICAL across the change: ranked 6688 / unranked 2368 / excluded 3104
# before and after -- ZERO drugs changed eligibility. What moved is scores and +240
# breastfeeding warnings (304 -> 544), from six lactation_safety cells going to
# "avoid - breastfeeding not recommended (label)": acarbose, cimetidine, indapamide,
# rosiglitazone, trandolapril, verapamil.
# KNOWN LIMIT, measured not fixed: sentences() keeps only pieces of 10..600 chars, so
# diltiazem's 'alternative method of feeding' stop never reaches the classifier -- it
# splits into a 1,623-char SPL block. Fixing that filter would likely make diltiazem a
# seventh cell. See rag-queries/curation/lactation_classifier_L1_DEFECT.json.
# Re-pinned 2026-12-28, 5b13fcb6 -> 01996005 (user-approved): two new pregnancy values
# and glyburide "not recommended". Five cells: pantoprazole, lansoprazole, glimepiride,
# glipizide, glyburide. See rag-queries/curation/pregnancy_advice_values_APPROVED.json.
# This grid has no 1st/2nd trimester; those are held by test_pregnancy_label_advice_values.
# Re-pinned 2026-12-31, 01996005 -> dd6192bc (user-approved): display text only. Six drugs
# show their label's own pregnancy warning, and pregnancy warnings are listed first so the
# 4-item cap cannot drop them. Ranks and scores identical over 192 pregnant profiles.
# See rag-queries/curation/pregnancy_wording_APPROVED.json.
# Re-pinned 2026-12-31, dd6192bc -> 247d3247 (user-approved): rivaroxaban's label says avoid
# in moderate and severe hepatic impairment, so severe goes from withheld to excluded. This
# grid has NO moderate level: edoxaban and rivaroxaban at moderate are held only by
# test_indication_gate.py. See rag-queries/curation/hepatic_moderate_two_drugs_APPROVED.json.
# Re-pinned 2026-12-31, 247d3247 -> 57a82786 (user-approved): celecoxib is excluded at severe
# hepatic impairment. This grid has NO moderate level and hashes the same for a value that
# would RAISE celecoxib there; test_celecoxib_halve_dose_at_moderate holds that part.
# See rag-queries/curation/celecoxib_hepatic_APPROVED.json.
# Re-pinned 2027-01-01, 57a82786 -> 61af90e4 (user-approved): display only. The 4-item cap no
# longer hides a warning about the patient's own GI, CV, renal or hepatic risk. Ranks and
# scores identical over 384 profiles. See rag-queries/curation/hidden_warnings_APPROVED.json.
# Re-pinned 2027-01-02, 61af90e4 -> c34156f1 (user-approved "Apply A"): 19 stricter label values,
# 5 hepatic and 14 lactation. No drug changes bucket; scores only fall.
# See rag-queries/curation/pending_cells_package_A_APPROVED.json.
# Re-pinned 2027-01-02, 5781ef8e -> 13c9ab35 (user-approved "Apply all"): display only. Ranitidine's
# withdrawal warning is never hidden by the 4-item cap. The 22 moderate kidney warnings applied with
# it do not move this grid, which has no moderate level; test_indication_gate.py holds them.
# See rag-queries/curation/renal_moderate_warnings_APPROVED.json.
EXPECTED_GRID = "13c9ab35367eff8e07f51d7a4df6bb66885d0dd08960f19da8158c88545feb68"
SUITES = ["rag-queries/test_indication_gate.py", "rag-queries/test_scorer_hardening.py",
          "rag-queries/test_anticoagulant_scorer.py", "rag-queries/test_merge_lock.py",
          "rag-queries/test_typed_evidence.py", "rag-queries/test_caption_recovery.py", "rag-queries/validate_caption_recovery.py", "rag-queries/smoke_audit_fixes.py",
          "rag-queries/smoke_api_grid.py"]
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="gate_results.json")
ap.add_argument("--label", default="unlabelled")
args = ap.parse_args()

def tree_hash(d):
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(d)):
        for f in sorted(files):
            p = os.path.join(root, f)
            h.update(p.encode())
            with open(p, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()

R, ok = {"label": args.label, "synced_head": open(".synced_head").read().strip()
         if os.path.exists(".synced_head") else None}, True

# --- the harvest and proposal this run is gating, by hash ---
def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()
R["inputs"] = {
    "harvest": sha("rag-queries/curation/raw/a1c_raw.json"),
    "harvest_bytes": os.path.getsize("rag-queries/curation/raw/a1c_raw.json"),
    "committed_proposal": sha("rag-queries/curation/a1c-proposal.json"),
    "label_safety_raw": sha("rag-queries/curation/label_safety_raw.json"),
    "label_safety_proposal": sha("rag-queries/curation/label_sourcing_safety_fields.json"),
}

# --- 9 suites, 4 workers (guide rule 5: no more than 4 of 10 cores) ---
def run(t):
    return subprocess.run([PY_EXE, t], capture_output=True, text=True, env=env)
with ThreadPoolExecutor(4) as ex:
    runs = dict(zip(SUITES, ex.map(run, SUITES)))
R["suites"] = {}
for t, r in runs.items():
    lines = (r.stdout or "").strip().splitlines()
    R["suites"][t] = {"rc": r.returncode, "tail": lines[-1] if lines else "",
                      "stderr": (r.stderr or "")[-400:] if r.returncode else ""}
    ok &= r.returncode == 0

# --- 704-query legacy grid, pinned ---
GRID = r'''
import asyncio, hashlib, itertools, json, sys
sys.path.insert(0, "api"); sys.path.insert(0, "rag-queries")
import server, smoke_api_grid as g
from server import QueryRequest
h = hashlib.sha256(); n = 0
for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
    for cls, age, renal, preg, lac, hep in itertools.product(g.CLASSES, [30, 70], ["normal", "severe"],
            ["not_pregnant", "third_trimester"], ["no", "yes"], ["normal", "severe"]):
        r = asyncio.run(server.query_drugs(QueryRequest(age=age, renal_function=renal, cv_risk=cv,
            gi_risk="high", pain_type=pain, drug_class=cls, prioritize="balanced",
            pregnancy_status=preg, lactation=lac, hepatic_function=hep)))
        h.update(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()); n += 1
print(json.dumps({"queries": n, "sha256": h.hexdigest()}))
'''
r = subprocess.run([PY_EXE, "-c", GRID], capture_output=True, text=True, env=env)
try:
    R["grid"] = json.loads(r.stdout.strip().splitlines()[-1])
    R["grid"]["matches_expected"] = R["grid"]["sha256"] == EXPECTED_GRID
    ok &= R["grid"]["matches_expected"] and R["grid"]["queries"] == 704
except Exception:
    R["grid"] = {"error": (r.stderr or r.stdout)[-400:]}; ok = False

# --- classifier reproduction: the ONLY step that reaches the harvest ---
REPRO = "/tmp/a1c-repro.json"
api_before = tree_hash("api")
rc = subprocess.run([PY_EXE, "rag-queries/curation/classify_a1c.py", "--out", REPRO],
                    capture_output=True, text=True, env=env)
cls = {"rc": rc.returncode, "stderr": rc.stderr[-400:] if rc.returncode else ""}
if rc.returncode == 0:
    got = json.load(open(REPRO, encoding="utf-8"))
    want = json.load(open("rag-queries/curation/a1c-proposal.json", encoding="utf-8"))
    cls["counts"] = got["counts"]
    cls["reproduces_committed_proposal"] = got == want
    if not cls["reproduces_committed_proposal"]:
        cls["differing_top_level_keys"] = sorted(
            k for k in set(got) | set(want)
            if json.dumps(got.get(k), sort_keys=True) != json.dumps(want.get(k), sort_keys=True))
    cls["generated_from"] = got.get("generated_from")
    cls["ertugliflozin_bucket"] = next(
        (b for b in ("proposed", "excluded_by_contract", "needs_review", "gaps")
         if "ertugliflozin" in got[b]), None)
    e = got["proposed"].get("ertugliflozin") or {}
    cls["ertugliflozin"] = {"value": e.get("proposed_value"), "weeks": e.get("horizon_weeks"),
                            "arms": len(e.get("arms") or [])}
    cls["metformin_inventory_setid"] = (got["trial_inventory"].get("metformin") or {}).get("setid")
    cls["api_untouched"] = tree_hash("api") == api_before
    ok &= (cls["reproduces_committed_proposal"]
           and cls["ertugliflozin_bucket"] == "proposed"
           and cls["ertugliflozin"]["value"] == 0.7
           and cls["ertugliflozin"]["weeks"] == 26
           and cls["api_untouched"])
else:
    ok = False
R["classifier_repro"] = cls

# --- label-safety classifier reproduction -------------------------------
# The step above reaches classify_a1c.py and NOTHING ELSE. classify_label_safety.py
# was unguarded, which is exactly how 344f9c7 could widen its L1 lactation rule
# without regenerating label_sourcing_safety_fields.json while this gate stayed green.
LS_RAW = "rag-queries/curation/label_safety_raw.json"
LS_WANT = "rag-queries/curation/label_sourcing_safety_fields.json"
LS_OUT = "/tmp/label-safety-repro.json"
ls_before = sha(LS_WANT)
rc = subprocess.run([PY_EXE, "rag-queries/curation/classify_label_safety.py", LS_RAW,
                     "--out", LS_OUT], capture_output=True, text=True, env=env)
ls = {"rc": rc.returncode, "raw": LS_RAW, "stderr": rc.stderr[-400:] if rc.returncode else ""}
if rc.returncode == 0:
    got = json.load(open(LS_OUT, encoding="utf-8"))
    want = json.load(open(LS_WANT, encoding="utf-8"))
    def d(v):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)
    # Compared by EXCLUSION, so a key added to the artifact later is covered without
    # anyone remembering to edit this. gate_impact is the single exclusion and it is
    # deliberate: gate_impact() reads api/drugs.json, so it tracks the DATA, not the
    # classifier. On 2026-12-27 all four of its buckets were empty purely because
    # those proposals had since been applied. Gating on it would turn every
    # legitimate drugs.json change into a false alarm here, and a check that cries
    # wolf is a check people learn to ignore.
    SKIP = {"gate_impact"}
    ls["differing_keys"] = sorted(k for k in (set(got) | set(want)) - SKIP
                                  if d(got.get(k)) != d(want.get(k)))
    ls["reproduces_committed_proposal"] = not ls["differing_keys"]
    ls["gate_impact_differs"] = d(got.get("gate_impact")) != d(want.get("gate_impact"))
    pg, pw = got.get("proposals", {}), want.get("proposals", {})
    cells = [{"drug": x, "field": f,
              "file": (pw[x].get(f) or {}).get("proposed"),
              "classifier": (pg[x].get(f) or {}).get("proposed"),
              "rule_file": (pw[x].get(f) or {}).get("rule"),
              "rule_now": (pg[x].get(f) or {}).get("rule")}
             for x in sorted(set(pg) & set(pw))
             for f in ("pregnancy_safety", "lactation_safety", "hepatic_safety")
             if d(pg[x].get(f)) != d(pw[x].get(f))]
    ls["differing_cell_count"] = len(cells)
    ls["differing_cells"] = cells[:20]
    ls["drugs_got_want"] = [len(pg), len(pw)]
    ls["only_in_one"] = sorted(set(pg) ^ set(pw))
    # The classifier WRITES a file. Prove it wrote the temp one and not the committed
    # one: without --out it overwrites LS_WANT, and the comparison could only succeed.
    ls["committed_file_untouched"] = sha(LS_WANT) == ls_before
    ls["api_untouched"] = tree_hash("api") == api_before
    ls["coverage"] = ("54 drugs from label_safety_raw.json only. label_safety_gap15_raw.json "
                      "(cimetidine among them) and label_safety_seven_raw.json are NOT covered "
                      "by this step.")
    ok &= (ls["reproduces_committed_proposal"] and ls["committed_file_untouched"]
           and ls["api_untouched"])
else:
    ok = False
R["label_safety_repro"] = ls

R["verdict"] = "PASS" if ok else "FAIL"
R["platform"] = subprocess.run(["uname", "-sm"], capture_output=True, text=True).stdout.strip()
R["python"] = sys.version.split()[0]
json.dump(R, open(args.out, "w"), indent=1)
print(json.dumps(R, indent=1))
