#!/usr/bin/env python3
"""DQF P2-5: apply the approved A1c proposal to api/evidence.json (+ drugs.json).

Dry run by default. Nothing is written without --apply, and --apply refuses to
run unless --status is given explicitly, because that field alone decides
whether the values can be ranked (eligibility.UNRANKABLE_STATUS).

User decisions this encodes:
  D2 (2026-10-17) placebo-adjusted change from baseline, monotherapy,
     absolute percentage points
  D5 (2026-12-23) when a label reports several dose arms, use the HIGHEST
     approved dose arm
  D6 (2026-12-23) the 24-26 week horizon stays strict; a longer trial is
     excluded, not rescaled

  python3 apply_a1c.py                     # dry run: print the diff, write nothing
  python3 apply_a1c.py --apply --status label_sourced_contract_matched
"""
import argparse
import datetime
import re
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROPOSAL = ROOT / "rag-queries" / "curation" / "a1c-proposal.json"
EVIDENCE = ROOT / "api" / "evidence.json"
DRUGS = ROOT / "api" / "drugs.json"
BACKUPS = ROOT / "rag-queries" / "l3_output" / "_backups"
OBJECTIVE = "glycemic_control_a1c"


def clean_dose(label):
    """The column heading is the dose, minus the arm size glued onto it.

    SPL flattening runs the cells together: "JARDIANCE25 mgN=224". Strip the
    N=..., restore the space a digit lost against a letter, and collapse space.
    """
    t = re.sub(r"[Nn]\s*=\s*[\d,]+", " ", label)
    t = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", t)
    t = re.sub(r"[*†‡§¶]", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,;")


def record(drug_id, c, status):
    """One typed evidence record, shaped like the P2-3 PPI records."""
    arm = max(c["arms"], key=lambda a: a["value"])
    return {
        "value": arm["value"],
        "unit": "percentage_points",
        "comparator": "placebo",
        "horizon_weeks": c["horizon_weeks"],
        "population": "type 2 diabetes, monotherapy",
        "dose": clean_dose(arm["dose"]),
        "source": {
            "kind": "fda_label",
            "system": "DailyMed SPL",
            "setid": c["setid"],
            "label": c["label_title"][:80],
            "effective": c["effective"],
            # table_caption holds what the LABEL's table element wrote, and is empty
            # for a table whose caption 3b recovered from the section's running
            # text -- which is the case for dapagliflozin, exenatide and
            # saxagliptin. Reading it alone would have recorded the section TITLE
            # as each of those values' provenance and dropped the caption that
            # states the week the value is filed under.
            "section": (c.get("table_caption") or c.get("caption_recovered")
                        or c["section"])[:120],
            "section_source": c.get("caption_source", "label"),
            "section_offset": c.get("caption_offset"),
            "trial_pmids": [],
        },
        "value_kind": "label_table",
        "baseline_a1c": arm.get("baseline_a1c"),
        "quote": arm["quote_cell"],
        "derived_from": "api/drugs.json l4_clinical.a1c_efficacy",
        "dose_rule": "highest approved dose arm (D5, 2026-12-23)",
        "status": status,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write the files")
    ap.add_argument("--status", help="evidence status; required with --apply")
    ap.add_argument("--also-drugs", action="store_true",
                    help="also update l4_clinical.a1c_efficacy in drugs.json")
    args = ap.parse_args()
    if args.apply and not args.status:
        sys.exit("--apply needs --status: that field decides whether the values rank "
                 "at all (see eligibility.UNRANKABLE_STATUS). Refusing to guess.")
    status = args.status or "<unset>"

    prop = json.load(open(PROPOSAL, encoding="utf-8"))
    ev = json.load(open(EVIDENCE, encoding="utf-8"))
    drugs = json.load(open(DRUGS, encoding="utf-8"))
    stored = {d["id"]: d for d in drugs["drugs"]}

    changes = []
    for drug_id, c in sorted(prop["proposed"].items()):
        rec = record(drug_id, c, status)
        old = ((stored.get(drug_id, {}).get("l4_clinical") or {})
               .get("a1c_efficacy") or {}).get("value")
        changes.append((drug_id, old, rec["value"], rec["dose"], rec["horizon_weeks"]))

    print(f"objective: {OBJECTIVE}   status: {status}")
    print(f"{'drug':16}{'stored':>8}{'new':>7}  {'wk':>3}  dose")
    for drug_id, old, new, dose, wk in changes:
        mark = "  (unchanged)" if old == new else "  <- changes"
        print(f"{drug_id:16}{old!s:>8}{new:>7}  {wk:>3}  {dose[:30]}{mark}")
    print(f"\n{len(changes)} evidence records; "
          f"{sum(1 for _, o, n, _, _ in changes if o != n)} stored values differ")

    if not args.apply:
        print("\nDRY RUN — nothing written. Re-run with --apply --status <status>.")
        return 0

    BACKUPS.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    for path in ([EVIDENCE, DRUGS] if args.also_drugs else [EVIDENCE]):
        shutil.copy(path, BACKUPS / f"{path.stem}_{ts}_a1c.json")

    for drug_id, c in sorted(prop["proposed"].items()):
        ev["evidence"].setdefault(drug_id, {})[OBJECTIVE] = record(drug_id, c, status)
        if args.also_drugs:
            tgt = stored[drug_id].setdefault("l4_clinical", {})
            arm = max(c["arms"], key=lambda a: a["value"])
            tgt["a1c_efficacy"] = {"value": arm["value"], "unit": "percentage_points",
                                   "dose": clean_dose(arm["dose"])}
    with open(EVIDENCE, "w", encoding="utf-8") as f:
        # indent=2 and a trailing newline: these files are stored that way, and
        # writing indent=1 reformats all ~1700 lines so the real change is
        # invisible in review.
        json.dump(ev, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if args.also_drugs:
        with open(DRUGS, "w", encoding="utf-8") as f:
            json.dump(drugs, f, ensure_ascii=False, indent=2)
    print(f"\nwritten; backups in {BACKUPS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
