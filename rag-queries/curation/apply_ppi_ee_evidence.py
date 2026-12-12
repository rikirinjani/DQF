#!/usr/bin/env python3
"""P2-3 apply (option B, user decision 2026-12-12 "B: apply, unranked").

Replaces the 5 PPI records in api/evidence.json `evidence` with the `proposed` records
from rag-queries/curation/p2-3-ppi-ee-proposal.json, verbatim. Status
`label_sourced_noncomparable` makes eligibility.contract_ok() return them unranked
(noncomparable_evidence) until efficacy tiers (P2-4 / D3). `endpoints` and
api/drugs.json are untouched. Version 1.1.0 -> 1.2.0.

Guards: the proposal must carry decision B and every proposed status must equal it;
each record's current value must still equal the proposal's current_value.

Usage:
  python apply_ppi_ee_evidence.py --dry-run <repo_root>   # write into a scratch copy
  python apply_ppi_ee_evidence.py                          # apply here (with backup)
"""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = ROOT / "rag-queries" / "curation" / "p2-3-ppi-ee-proposal.json"
OBJECTIVE = "erosive_esophagitis_healing"
VERSION = "1.2.0"


def build(evidence, proposal):
    dec = proposal["ranking_decision"]["decision"]
    assert dec and dec["option"] == "B_apply_unranked", dec
    assert set(proposal["drugs"]) == set(evidence["evidence"]), sorted(proposal["drugs"])
    out = dict(evidence)
    out["version"] = VERSION
    new_ev = {}
    for drug_id, recs in evidence["evidence"].items():
        p = proposal["drugs"][drug_id]
        cur = recs[OBJECTIVE]
        assert cur["value"] == p["current_value"], (drug_id, cur["value"], p["current_value"])
        assert p["proposed"]["status"] == dec["status_applied"], drug_id
        new_ev[drug_id] = {OBJECTIVE: p["proposed"]}
    out["evidence"] = new_ev
    # keep key order: version, evidence, endpoints
    return {"version": out["version"], "evidence": out["evidence"],
            "endpoints": out["endpoints"]}


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main(argv):
    proposal = json.load(open(PROPOSAL, encoding="utf-8"))
    if "--dry-run" in argv:
        target = Path(argv[argv.index("--dry-run") + 1]) / "api" / "evidence.json"
    else:
        target = ROOT / "api" / "evidence.json"
    evidence = json.load(open(target, encoding="utf-8"))
    out = build(evidence, proposal)
    if "--dry-run" not in argv:
        bdir = ROOT / "rag-queries" / "l3_output" / "_backups"
        bdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(target, bdir / f"evidence_{stamp}_p2_3.json")
        print(f"backup evidence_{stamp}_p2_3.json")
    write_json(target, out)
    for d, r in out["evidence"].items():
        print(f"{d:13s} {r[OBJECTIVE]['value']:>5} {r[OBJECTIVE]['status']}")
    print("written:", target)


if __name__ == "__main__":
    main(sys.argv[1:])
