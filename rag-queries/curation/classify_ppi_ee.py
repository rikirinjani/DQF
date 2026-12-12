#!/usr/bin/env python3
"""P2-3: turn DailyMed §14 PPI tables (kaggle_ppi_ee_sourcing.py output) into PROPOSED
erosive_esophagitis_healing evidence records. Proposal only; it never writes api/.

Selection rule (one per drug, applied in order):
  1. the drug's own reference-listed (brand) label, newest effective date;
  2. adult EE healing trial at the standard labelled healing dose, Week 8 row;
  3. placebo-controlled trial if the label has one, else active-controlled.
Every value keeps its deciding quote (table caption + header + Week 8 row, verbatim)
and is re-read from the raw table here, so a typo in SPEC fails loudly.
uncertainty = Wilson 95% interval from the reported % and arm n (derived: labels give
no CI); for esomeprazole the arm-n-weighted pool of the 3 studies at 40 mg.

Usage: python classify_ppi_ee.py <ppi_ee_raw.json> <out_proposal.json>
"""
import json
import math
import re
import sys

# drug -> (setid, caption regex, header regex for the arm, week-8 row label, n,
#          comparator, dose, extra notes). esomeprazole is pooled (rows list).
SPEC = {
    "omeprazole": {"setid": "b6761f84-53ac-4745-a8c8-1e5427d7e179", "section": r"^14\.5 ",
                   "arm_col": 1, "n": 83, "comparator": "placebo", "dose": "20 mg once daily",
                   "placebo_col": 3},
    "pantoprazole": {"setid": "08098cb2-c048-4640-f387-6beec4a38936", "caption": r"^Table 8: Erosive Esophagitis Healing",
                     "arm_col": 3, "n": 162, "comparator": "placebo", "dose": "40 mg once daily",
                     "placebo_col": 4},
    "lansoprazole": {"setid": "71ba78cb-7e46-43eb-9425-fa130f537f84", "caption": r"^Table 18\. Erosive Esophagitis Healing",
                     "arm_col": 2, "n": 65, "comparator": "placebo", "dose": "30 mg once daily",
                     "placebo_col": 4},
    "rabeprazole": {"setid": "1eb38279-0237-4967-be7a-c53a826c1138", "caption": r"^Table 7: Healing of Erosive",
                    "arm_col": 2, "n": 25, "comparator": "placebo", "dose": "20 mg once daily",
                    "placebo_col": 4},
    "esomeprazole": {"setid": "f4853677-1622-4037-688b-fdf533a11d96", "caption": r"^Table 11: EE Healing Rate",
                     "pool_arm": "NEXIUM 40 mg", "comparator": "active", "dose": "40 mg once daily"},
}
# Alternatives worth showing the user (same label, other comparator / larger n).
ALT = {
    "pantoprazole": {"caption": r"^Table 9: Erosive Esophagitis Healing", "arm_col": 2, "n": 70,
                     "comparator": "active (nizatidine 150 mg bid)"},
    "lansoprazole": {"caption": r"^Table 19\. Erosive Esophagitis Healing", "arm_col": 1, "n": 115,
                     "comparator": "active (ranitidine 150 mg bid)"},
    "rabeprazole": {"caption": r"^Table 8: Healing of Erosive", "arm_col": 1, "n": 167,
                    "comparator": "active (ranitidine 150 mg qid)"},
}


# PubMed RAG check (user decision "Labels + RAG check"). One public /api/ask per drug
# (personas ["plain"], top 3), every PMID confirmed via /api/paper; raw responses in
# ppi_ee_rag_check_raw.json. A retrieved trial is a "fingerprint_match" only if its
# abstract reproduces the label trial's arms, comparator and N; otherwise "related".
# The RAG check never changes a label value.
RAG_CHECK = {
    "omeprazole": {
        "label_trial": "no_match_in_rag",
        "found": [
            {"pmid": "16642422", "fit": "related", "study": "RCT, esomeprazole 40 mg vs omeprazole 20 mg, n=1148",
             "omeprazole_20mg_week8": 89.8, "note": "life-table estimate, 95% CI 87.2-92.4; this is Nexium label Study 3"},
            {"pmid": "8792693", "fit": "related", "study": "RCT, lansoprazole 30/15 mg vs omeprazole 20 mg vs placebo, n=1284",
             "omeprazole_20mg_week8": 90.7, "note": "omeprazole arm n=431; placebo 40.0%"},
        ],
        "finding": "Same 20 mg dose reaches ~90% in larger active-controlled trials; the label's own "
                   "placebo-controlled trial (n=83, per protocol, grade >=2) gives 74. The gap is "
                   "trial population/analysis, not dose.",
    },
    "esomeprazole": {
        "label_trial": "fingerprint_match (Study 3 only)",
        "found": [
            {"pmid": "16642422", "fit": "fingerprint_match", "study": "RCT, esomeprazole 40 mg vs omeprazole 20 mg, n=1148 (576+572)",
             "esomeprazole_40mg_week8": 92.2, "ci95": [89.9, 94.5], "note": "label Study 3 row: 576 / 92.2% vs 572 / 89.8%"},
        ],
        "not_found": "label Studies 2 (n=654/656/650) and 4 (n=1216/1209)",
        "finding": "Study 3 reproduced exactly, with a reported CI. The proposed 93.5 is DQF's own "
                   "n-weighted pool of Studies 2-4, not a label number.",
    },
    "pantoprazole": {
        "label_trial": "fingerprint_match",
        "found": [
            {"pmid": "11095320", "fit": "fingerprint_match", "study": "RCT, pantoprazole 10/20/40 mg vs placebo, n=603, Hetzel-Dent grade >=2",
             "pantoprazole_40mg_week8": 88, "placebo_week8": 33,
             "note": "abstract: cumulative 8-wk healing (all randomised); label Table 8 is per protocol (n=541): 92.6 vs 39.7"},
        ],
        "finding": "Same trial; 88 (abstract) vs 92.6 (label per protocol) is an analysis-population "
                   "difference. The current DQF value 89 is close to the abstract figure.",
    },
    "lansoprazole": {
        "label_trial": "no_match_in_rag",
        "found": [
            {"pmid": "8792693", "fit": "related", "study": "RCT, lansoprazole 30/15 mg vs omeprazole 20 mg vs placebo, n=1284",
             "lansoprazole_30mg_week8": 90.0, "placebo_week8": 40.0, "note": "lansoprazole 30 mg arm n=422"},
        ],
        "not_found": "label Table 18 trial (15/30/60 mg vs placebo, N=63-72 per arm) and Table 19 (vs ranitidine, N=115/127)",
        "finding": "A trial ~6x larger gives 90.0 for 30 mg, below the label's 95.4 (n=65).",
    },
    "rabeprazole": {
        "label_trial": "no_match_in_rag",
        "found": [
            {"pmid": "9892879", "fit": "related", "study": "RCT, rabeprazole 20 mg vs omeprazole 20 mg, n=100/102 (Europe)",
             "week8": "92%-94%", "note": "abstract does not say which arm is 92 and which 94"},
            {"pmid": "11199361", "fit": "related", "study": "RCT, rabeprazole 20 mg qd / 10 mg bid vs omeprazole 20 mg, n=310",
             "week8": None, "note": "abstract states equivalence, gives no rates"},
        ],
        "not_found": "label Table 7 (10/20/40 mg vs placebo, N=25-27 per arm) and Table 8 (vs ranitidine, N=167/169)",
        "finding": "Related active-controlled trial reports ~92-94% at 8 weeks for 20 mg, above the "
                   "label's 84 (n=25).",
    },
}

CAVEATS = [
    "NOT FOR CROSS-DRUG RANKING AS-IS: the five values come from different trials (placebo- vs "
    "active-controlled, per-protocol vs life-table, Hetzel-Dent vs LA grading, n=25 to n=2446). "
    "Differences between drugs mostly reflect trial design, not the drug.",
    "Esomeprazole 93.5 is a DQF-derived pool of three active-controlled studies (comparator active), "
    "not a single label number.",
    "uncertainty is a Wilson 95% interval computed by DQF (labels give no CI); for esomeprazole it is "
    "applied to life-table rates and is approximate.",
    "The RAG check confirmed the label trial for pantoprazole and esomeprazole (Study 3) only; for "
    "omeprazole, lansoprazole and rabeprazole it found related trials, which point the other way "
    "from the label values (omeprazole higher, lansoprazole lower, rabeprazole higher).",
]

RANKING_DECISION = {
    "why": "Each proposed record has status label_sourced and passes the P2-2 contract "
           "(percent / placebo-or-active / 8 / erosive esophagitis), so applying it as-is WOULD rank "
           "the PPIs on these values.",
    "options": {
        "A_apply_and_rank": "Apply; scoped ranking uses the label values (expected shift: lansoprazole "
                            "up, omeprazole down). Needs a pre-apply Kaggle run with updated snapshot.",
        "B_apply_unranked": "Apply the sourcing (source, uncertainty, PMIDs) but flag the records so "
                            "contract_ok returns them unranked (e.g. status 'label_sourced_noncomparable'); "
                            "all 5 PPIs become eligible_unranked until tiers (P2-4/D3).",
        "C_keep_current_values": "Record sources/PMIDs as evidence only; leave ranking on the current "
                                 "values until tiers.",
    },
    "decision": {"option": "B_apply_unranked", "user_words": "B: apply, unranked",
                 "date": "2026-12-12",
                 "status_applied": "label_sourced_noncomparable",
                 "contract_ok_reason": "noncomparable_evidence"},
}

# PMIDs whose abstract reproduces the label trial behind the value (fingerprint_match).
# "related" trials did not produce the value and stay in rag_check only.
TRIAL_PMIDS = {"pantoprazole": ["11095320"], "esomeprazole": ["16642422"]}


def pct(cell):
    m = re.match(r"\s*(\d+(?:\.\d+)?)", cell)
    if not m:
        raise ValueError(f"no number in {cell!r}")
    return float(m.group(1))


def wilson(p, n, z=1.96):
    p = p / 100.0
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h), 1), round(100 * (c + h), 1)


def find_label(drug, setid):
    for lab in drug["labels"]:
        if lab["setid"] == setid:
            return lab
    raise KeyError(setid)


def find_table(lab, spec):
    for sec in lab["clinical_studies"]:
        if "section" in spec and not re.search(spec["section"], sec["title"]):
            continue
        for tb in sec["tables"]:
            if "caption" in spec and not re.search(spec["caption"], tb["caption"]):
                continue
            return sec, tb
    raise LookupError(spec)


def week8(tb):
    for row in tb["rows"]:
        if row and re.fullmatch(r"(Week\s*)?8", row[0].strip()):
            return row
    raise LookupError("no Week 8 row")


def quote(sec, tb, row):
    head = " | ".join(" / ".join(c for c in r if c) for r in tb["rows"][:2])
    return {"section": sec["title"], "caption": tb["caption"], "header": head,
            "week8_row": " | ".join(row)}


def simple(lab, spec):
    sec, tb = find_table(lab, spec)
    row = week8(tb)
    v = pct(row[spec["arm_col"]])
    out = {"value": v, "n": spec["n"], "ci95": wilson(v, spec["n"]), "quote": quote(sec, tb, row)}
    if "placebo_col" in spec:
        out["placebo_value"] = pct(row[spec["placebo_col"]])
    return out


def pooled(lab, spec):
    sec, tb = find_table(lab, spec)
    arms = []
    for row in tb["rows"]:
        cells = [c for c in row if c != ""]
        for i, c in enumerate(cells):
            if c == spec["pool_arm"] and i >= 1 and i + 2 < len(cells):
                arms.append({"n": int(cells[i - 1]), "week8": pct(cells[i + 2]),
                             "row": " | ".join(row)})
    if len(arms) != 3:
        raise LookupError(f"expected 3 {spec['pool_arm']} arms, got {arms}")
    n = sum(a["n"] for a in arms)
    v = round(sum(a["n"] * a["week8"] for a in arms) / n, 1)
    q = quote(sec, tb, [])
    q.pop("week8_row")
    q["arm_rows"] = [a["row"] for a in arms]
    return {"value": v, "n": n, "ci95": wilson(v, n), "studies": arms, "quote": q,
            "method": "arm-n-weighted mean of 3 studies (life-table Week 8)"}


def main(raw_path, out_path):
    raw = json.load(open(raw_path, encoding="utf-8"))["drugs"]
    old = json.load(open("api/evidence.json", encoding="utf-8"))["evidence"]
    props = {}
    for drug_id, spec in SPEC.items():
        lab = find_label(raw[drug_id], spec["setid"])
        got = pooled(lab, spec) if "pool_arm" in spec else simple(lab, spec)
        rec = {
            "value": got["value"], "unit": "percent", "comparator": spec["comparator"],
            "horizon_weeks": 8, "population": "erosive esophagitis", "dose": spec["dose"],
            "source": {"kind": "fda_label", "system": "DailyMed SPL", "setid": spec["setid"],
                       "label": lab["query"], "effective": lab["effective"],
                       "section": got["quote"]["section"],
                       "trial_pmids": TRIAL_PMIDS.get(drug_id, []),
                       **({"trial_pmids_note": "label Study 3 only; Studies 2 and 4 not "
                           "found in the RAG"} if drug_id == "esomeprazole" else {})},
            "uncertainty": {"kind": ("wilson_95_derived_approx_lifetable" if "studies" in got
                                     else "wilson_95_derived"), "low": got["ci95"][0],
                            "high": got["ci95"][1], "n": got["n"]},
            "value_kind": "dqf_derived_pool" if "studies" in got else "label_table",
            "derived_from": old[drug_id]["erosive_esophagitis_healing"]["source"],
            "status": RANKING_DECISION["decision"]["status_applied"],
        }
        props[drug_id] = {"current_value": old[drug_id]["erosive_esophagitis_healing"]["value"],
                          "proposed": rec, "deciding_quote": got["quote"],
                          **({"placebo_week8": got["placebo_value"]} if "placebo_value" in got else {}),
                          **({"pool": got["studies"], "method": got["method"]} if "studies" in got else {})}
        props[drug_id]["rag_check"] = RAG_CHECK[drug_id]
        if drug_id in ALT:
            a = simple(lab, ALT[drug_id])
            props[drug_id]["alternative"] = {"value": a["value"], "n": a["n"], "ci95": a["ci95"],
                                             "comparator": ALT[drug_id]["comparator"],
                                             "quote": a["quote"]}
    out = {"id": "P2-3-PPI-EE-SOURCING", "status": "PROPOSED",
           "kernel": "rikirinjani/dqf-ppi-ee-sourcing-cpu v1",
           "rule": __doc__.split("Selection rule")[1].split("Usage")[0].strip(),
           "rag_check_method": "public /api/ask (personas plain, top 3) x5 + /api/paper per PMID, "
                               "2026-12-12; raw: ppi_ee_rag_check_raw.json",
           "caveats": CAVEATS, "ranking_decision": RANKING_DECISION,
           "apply_scope": "api/evidence.json evidence section only; api/drugs.json untouched",
           "drugs": props}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k, p in props.items():
        r = p["proposed"]
        print(f"{k:13s} {p['current_value']:>5} -> {r['value']:>5}  CI {r['uncertainty']['low']}-"
              f"{r['uncertainty']['high']} n={r['uncertainty']['n']} vs {r['comparator']}"
              + (f"  [alt {p['alternative']['value']} n={p['alternative']['n']}]" if "alternative" in p else ""))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
