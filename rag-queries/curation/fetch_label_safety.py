#!/usr/bin/env python3
"""Harvest DailyMed SPL safety sections for the DQF drugs that have no raw text.

WRITTEN 2026-12-26, DELIBERATELY NOT RUN. docs/MAC_MINI_GUIDE.md rule 3 says to ask
the owner before downloading anything, and a DailyMed harvest is a download. The
command is in RUN_ME below; it needs the owner's go-ahead first.

Why it exists
-------------
32 of the 95 drugs have no entry in label_safety_raw.json or
label_safety_seven_raw.json at all, and those 32 ARE the whole remaining gap: 27 of
the hepatic cells, 27 of the pregnancy cells and 27 of the lactation cells that are
not label-sourced belong to them. Nothing more can be adjudicated from disk without
this.

Pattern: rag-queries/curation/fetch_a1c_labels.py (same DailyMed v2 API, same SPL
walk, same combination-product filter by INGREDIENT rather than by connective).

Two defects measured on 2026-12-26 are designed out of this one
--------------------------------------------------------------
1. NO TEXT CAP BY DEFAULT. fetch_a1c_labels.py defaults --max-chars 12000 and its
   own docstring records what that cost: 1,408 A1c sentences and 304 table captions
   absent from their section's stored text. A safety harvest cannot afford to lose
   a sentence, because one sentence IS the whole verdict -- "Avoid use ... in
   patients with severe hepatic impairment" is 9 words. Default here is 0 (no cap).

2. NO SEPARATE "_any" SWEEP. The existing corpus stores both a sectioned extract
   ("hepatic") and a document-wide sweep ("hepatic_any"), and the sweep is NOT a
   superset. Measured over the 43 drugs that carry both: the sweep drops at least
   one sentence of the section for 26 of them, and for 3 it drops an INSTRUCTION --
   dulaglutide lost "therefore, use TRULICITY with caution in these patient
   populations", liraglutide lost "Therefore, liraglutide injection should be used
   with caution in this patient population", pioglitazone lost "In patients with
   abnormal liver tests, pioglitazone should be initiated with caution". Both GLP-1
   cells were adjudicated wrong as a result. Worse, 12 drugs have ONLY the sweep,
   so for them a dropped instruction is invisible. This script therefore stores a
   LIST of every matching section verbatim and never synthesises a sweep that can
   diverge from it.

Always captures CONTRAINDICATIONS, for every axis
-------------------------------------------------
On 2026-12-26 a hepatic verdict was nearly changed from "contraindicated" to an
unknown value on the strength of nebivolol's 5.11, which says only "have not been
studied in patients with severe hepatic impairment". Section 4 CONTRAINDICATIONS
lists "Patients with severe hepatic impairment (Child-Pugh >B)" outright. A safety
verdict is not complete without section 4, so it is harvested unconditionally.

RUN_ME (on the Mac, after the owner says yes)
---------------------------------------------
    cd ~/agent-work/dqf
    ./.venv/bin/python rag-queries/curation/fetch_label_safety.py \
        --out rag-queries/curation/label_safety_gap32_raw.json

Read-only against DailyMed. Writes exactly one JSON and touches nothing else. About
32 drugs x up to 3 queries x up to 25 candidates, with a 0.3 s pause per parsed
label: budget roughly 20-40 minutes and well under one core.
"""
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

# The 32 drugs with no raw label text, with label-search names (brand first: the
# reference-listed label is the one to quote and is kept current).
DRUGS = [
    ["amlodipine", ["Norvasc", "Amlodipine besylate"]],
    ["apixaban", ["Eliquis", "Apixaban"]],
    ["aspirin", ["Durlaza", "Aspirin"]],
    ["celecoxib", ["Celebrex", "Celecoxib"]],
    ["chlorthalidone", ["Thalitone", "Chlorthalidone"]],
    ["cimetidine", ["Tagamet", "Cimetidine"]],
    ["dabigatran", ["Pradaxa", "Dabigatran etexilate"]],
    ["diclofenac", ["Cataflam", "Voltaren", "Diclofenac sodium"]],
    ["edoxaban", ["Savaysa", "Edoxaban"]],
    ["enoxaparin", ["Lovenox", "Enoxaparin sodium"]],
    ["famotidine", ["Pepcid", "Famotidine"]],
    ["hydrochlorothiazide", ["Microzide", "Hydrochlorothiazide"]],
    ["ibuprofen", ["Motrin", "Ibuprofen"]],
    ["indomethacin", ["Indocin", "Indomethacin"]],
    ["insulin-glargine", ["Lantus", "Basaglar", "Insulin glargine"]],
    ["ketorolac", ["Toradol", "Ketorolac tromethamine"]],
    ["lisinopril", ["Zestril", "Prinivil", "Lisinopril"]],
    ["losartan", ["Cozaar", "Losartan potassium"]],
    ["meloxicam", ["Mobic", "Meloxicam"]],
    ["metformin", ["Glucophage", "Metformin hydrochloride"]],
    ["metoprolol", ["Toprol-XL", "Lopressor", "Metoprolol succinate"]],
    ["naproxen", ["Naprosyn", "Anaprox", "Naproxen"]],
    ["piroxicam", ["Feldene", "Piroxicam"]],
    ["rivaroxaban", ["Xarelto", "Rivaroxaban"]],
    ["semaglutide", ["Ozempic", "Rybelsus", "Semaglutide"]],
    ["sucralfate", ["Carafate", "Sucralfate"]],
    ["tirzepatide", ["Mounjaro", "Tirzepatide"]],
    # OTC monograph products. Their SPLs are HUMAN OTC DRUG LABEL, not Rx, and they
    # usually carry no 8.x Use in Specific Populations sections at all -- expect
    # gaps rather than text. Harvested anyway so the gap is RECORDED as "label
    # exists and says nothing" rather than left as "never looked".
    ["paracetamol", ["Tylenol", "Acetaminophen"]],
    ["calcium-carbonate", ["Tums", "Calcium carbonate"]],
    ["aluminum-magnesium-hydroxide", ["Maalox", "Mylanta", "Aluminum hydroxide and magnesium hydroxide"]],
    ["sodium-alginate", ["Gaviscon", "Sodium alginate"]],
]
# No current US SPL. Harvesting these would return a different product's label, so
# they are recorded as gaps instead -- the same discipline as fetch_a1c_labels.py.
NO_US_LABEL = {
    "ranitidine": ("withdrawn from the US market in April 2020 (FDA NDMA request). No "
                   "current SPL exists; any hit would be an archived or foreign label."),
}

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
NS = {"v": "urn:hl7-org:v3"}
V = "{urn:hl7-org:v3}"
RX_CODE = "34391-3"    # HUMAN PRESCRIPTION DRUG LABEL
OTC_CODE = "34390-5"   # HUMAN OTC DRUG LABEL

# Sections to keep, by LOINC code and/or title. Code first where it is reliable;
# hepatic has no dedicated LOINC in practice, so it is matched by title.
AXES = {
    "contraindications": {
        "codes": {"34070-3"},
        "title": re.compile(r"^\s*4\b|contraindication", re.I),
        "text": re.compile(r"contraindicat", re.I)},
    "hepatic": {
        "codes": set(),
        "title": re.compile(r"hepatic impair|hepatic insufficien|impaired hepatic|"
                            r"liver impair|liver disease|hepatic dysfunction|"
                            r"hepatic failure|use in hepatic", re.I),
        "text": re.compile(r"hepatic|cirrho|child-pugh|liver", re.I)},
    "pregnancy": {
        "codes": {"42228-7", "34077-8"},
        "title": re.compile(r"\bpregnan|teratogen", re.I),
        "text": re.compile(r"pregnan|teratogen|fetus|fetal|trimester", re.I)},
    "lactation": {
        "codes": {"77290-5", "34080-2"},
        "title": re.compile(r"lactation|nursing mother", re.I),
        "text": re.compile(r"lactat|nursing|breast.?f|human milk", re.I)},
    "renal": {
        "codes": set(),
        "title": re.compile(r"renal impair|renal insufficien|impaired renal|"
                            r"kidney impair|use in renal", re.I),
        "text": re.compile(r"renal|creatinine clearance|\beGFR\b|kidney", re.I)},
}
# A combination product's safety section describes the combination. Reject by
# INGREDIENT, never by connective: "GLYBURIDE-METFORMIN HYDROCHLORIDE TABLET" has no
# connective, and a manufacturer called "... AND COMPANY" has one. Covers all ten
# DQF classes, not just the antidiabetics fetch_a1c_labels.py had to worry about.
INGREDIENTS = [
    "metformin", "empagliflozin", "dapagliflozin", "canagliflozin", "ertugliflozin",
    "semaglutide", "tirzepatide", "liraglutide", "dulaglutide", "exenatide",
    "sitagliptin", "saxagliptin", "linagliptin", "alogliptin", "vildagliptin",
    "pioglitazone", "rosiglitazone", "glipizide", "glimepiride", "glyburide",
    "gliclazide", "repaglinide", "acarbose", "pramlintide", "insulin",
    "amlodipine", "atenolol", "bisoprolol", "carvedilol", "metoprolol", "nebivolol",
    "propranolol", "lisinopril", "enalapril", "ramipril", "captopril", "perindopril",
    "trandolapril", "losartan", "valsartan", "irbesartan", "olmesartan", "telmisartan",
    "candesartan", "hydrochlorothiazide", "chlorthalidone", "indapamide", "furosemide",
    "spironolactone", "diltiazem", "verapamil", "nifedipine", "felodipine", "clonidine",
    "methyldopa", "hydralazine", "doxazosin", "terazosin", "prazosin",
    "atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin",
    "pitavastatin", "fluvastatin", "ezetimibe",
    "omeprazole", "esomeprazole", "lansoprazole", "pantoprazole", "rabeprazole",
    "famotidine", "cimetidine", "ranitidine", "nizatidine", "sucralfate",
    "aspirin", "clopidogrel", "warfarin", "apixaban", "rivaroxaban", "edoxaban",
    "dabigatran", "enoxaparin", "heparin",
    "ibuprofen", "naproxen", "diclofenac", "celecoxib", "meloxicam", "indomethacin",
    "ketorolac", "piroxicam", "acetaminophen", "paracetamol", "misoprostol",
    "amoxicillin", "clarithromycin", "metronidazole", "levodopa", "carbidopa",
]
# Repackagers relabel someone else's product. The text is USUALLY identical, but the
# irbesartan cell held on 2026-12-26 is a Bryant Ranch SPL whose only hepatic text is
# Clinical Pharmacology prose with no 8.x section at all, so "usually" is not good
# enough for a safety verdict. These are kept but FLAGGED and sorted last, so the
# manufacturer's own label is what gets quoted when one exists.
REPACKAGERS = re.compile(r"remedyrepack|a-s medication|bryant ranch|cardinal health|"
                         r"physicians total care|nucare|preferred pharmaceuticals|"
                         r"proficient rx|quality care|rebel distributors|aphena|"
                         r"carilion materials|direct rx|denton pharma|northwind|"
                         r"clinical solutions|pd-rx|st\. mary|unit dose|amici pharma|"
                         r"advanced rx|asclemed|redpharm|medsource|lake erie", re.I)


# A systemic safety section does not describe an eye drop or a gel. ketorolac has an
# ophthalmic solution, diclofenac a topical gel and a 1.5% solution, indomethacin a
# suppository -- their labels carry different (often absent) 8.x sections. Reject by
# dosage form in the title.
WRONG_ROUTE = re.compile(r"\bophthalmic|eye drop|\btopical|\bgel\b|\bcream\b|"
                         r"\bointment|transdermal|\bpatch\b|suppositor|\brectal|"
                         r"nasal spray|\binhalation|\botic\b|ear drop|"
                         r"injection, solution, concentrate", re.I)


def other_ingredient(title, drug_id):
    """Ingredients named in the title that are not the drug being sourced."""
    t = title.lower()
    mine = {w for w in re.split(r"[^a-z]+", drug_id.lower()) if w}
    # the id's own synonyms must not count against it
    if drug_id == "paracetamol":
        mine |= {"acetaminophen"}
    if drug_id == "aluminum-magnesium-hydroxide":
        mine |= {"aluminum", "magnesium", "hydroxide", "simethicone"}
    return sorted({ing for ing in INGREDIENTS if ing in t and ing not in mine
                   and not (ing == "insulin" and drug_id.startswith("insulin"))})


def get(url, tries=4):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "dqf-label-safety-sourcing/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 * (i + 1))
    raise err


def text_of(el):
    # Join with a space, not "". itertext() yields the <title> element's text and the
    # <text> element's text as neighbours, and real SPLs do not always put whitespace
    # between them -- "".join produced "8.1 PregnancyLimited data are not..." on a
    # test fixture, which would put a mangled quote into the evidence file.
    return re.sub(r"\s+", " ", " ".join(el.itertext())).strip()


def parse(setid, max_chars=0):
    """Return every section bearing on any safety axis, verbatim, losslessly.

    TWO passes, and the second is the one that matters:

    1. `sections[axis]` -- sections whose TITLE or LOINC code names the axis. This is
       the sectioned extract, the part a reader quotes.

    2. `elsewhere[axis]` -- every OTHER leaf section whose TEXT mentions the axis,
       stored whole with its title. This replaces the old corpus's derived "_any"
       blob and is a superset BY CONSTRUCTION, because it scans every section rather
       than re-deriving a summary. It is why glyburide's verdict survives: "Glyburide
       is not recommended for use in pregnancy" sits under Specific Patient
       Populations, whose title matches no axis pattern, so pass 1 alone would drop
       the one sentence the cell turns on. A section may appear under more than one
       axis here -- there is no `break` in pass 2 -- since dropping a duplicate is how
       text goes missing.

    Pass 1 keeps its `break` (one axis per section, contraindications checked first)
    so the sectioned extract stays unambiguous; nothing is lost, because pass 2 sees
    every section regardless.

    max_chars caps each stored section; 0 means no cap and is the DEFAULT, unlike
    fetch_a1c_labels.py. One sentence can be the whole verdict. When a cap IS passed,
    text_truncated and text_full_len record it per section.
    """
    root = ET.fromstring(get(f"{BASE}/spls/{setid}.xml"))
    code = root.find("v:code", NS)
    title_el = root.find("v:title", NS)
    eff = root.find("v:effectiveTime", NS)
    doc_code = code.get("code") if code is not None else None

    def store(title, ccode, txt, how):
        return {"title": title, "code": ccode, "matched_by": how,
                "text": txt if not max_chars else txt[:max_chars],
                "text_truncated": bool(max_chars) and len(txt) > max_chars,
                "text_full_len": len(txt)}

    out = {a: [] for a in AXES}
    elsewhere = {a: [] for a in AXES}
    for sec in root.iter(V + "section"):
        # leaf sections only in pass 2, so a parent does not re-store its children's
        # text; pass 1 takes parents too, since 8.1 has subsections.
        is_leaf = len(list(sec.iter(V + "section"))) == 1   # iter() includes sec itself
        c = sec.find("v:code", NS)
        tl = sec.find("v:title", NS)
        ccode = c.get("code") if c is not None else None
        title = text_of(tl) if tl is not None else ""
        txt = text_of(sec)
        if not txt:
            continue
        hit = False
        for axis, spec in AXES.items():
            by_code = bool(ccode and ccode in spec["codes"])
            if by_code or (title and spec["title"].search(title)):
                out[axis].append(store(title, ccode, txt, "code" if by_code else "title"))
                hit = True
                break
        if hit or not is_leaf:
            continue
        for axis, spec in AXES.items():
            if spec["text"].search(txt):
                elsewhere[axis].append(store(title, ccode, txt, "text"))
    return {
        "doc_code": doc_code,
        "is_rx": doc_code == RX_CODE,
        "is_otc": doc_code == OTC_CODE,
        "title": text_of(title_el) if title_el is not None else "",
        "effective": eff.get("value") if eff is not None else None,
        "sections": out,
        "elsewhere": elsewhere,
        "axes_found": sorted(a for a in AXES if out[a] or elsewhere[a]),
        "axes_sectioned": sorted(a for a in AXES if out[a]),
        "axes_only_elsewhere": sorted(a for a in AXES if elsewhere[a] and not out[a]),
    }


def candidates(name):
    q = urllib.parse.quote(name)
    j = json.loads(get(f"{BASE}/spls.json?drug_name={q}&pagesize=50"))
    return [(d["setid"], d.get("title", "")) for d in j.get("data", [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="label_safety_gap32_raw.json")
    ap.add_argument("--only", help="comma-separated drug ids, for a re-run")
    ap.add_argument("--max-labels", type=int, default=3)
    ap.add_argument("--max-chars", type=int, default=0,
                    help="cap on each stored section's text; 0 (the default) means no "
                         "cap. See parse() for why the default differs from the A1c "
                         "fetcher's.")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan and exit without touching the network")
    args = ap.parse_args()
    todo = [d for d in DRUGS if not args.only or d[0] in args.only.split(",")]

    if args.dry_run:
        print(f"would query {len(todo)} drugs, up to {args.max_labels} labels each, "
              f"max_chars={args.max_chars}")
        for i, q in todo:
            print(f"  {i:30s} {q}")
        print(f"recorded gaps (not queried): {sorted(NO_US_LABEL)}")
        return

    results = {}
    for drug_id, queries in todo:
        rec = {"tried": [], "labels": []}
        seen = set()
        for q in queries:
            try:
                cands = candidates(q)
            except Exception as e:  # noqa: BLE001
                rec["tried"].append({"query": q, "error": repr(e)})
                continue
            # non-repackager labels first, so the manufacturer's own text is preferred
            cands = sorted(cands[:25], key=lambda c: bool(REPACKAGERS.search(c[1])))
            for setid, title in cands:
                others = other_ingredient(title, drug_id)
                route = WRONG_ROUTE.search(title)
                if setid in seen or others or route:
                    if setid not in seen:
                        rec["tried"].append({
                            "setid": setid, "title": title[:140],
                            "rejected": "combination product" if others else "wrong route",
                            "other_ingredients": others,
                            "route_matched": route.group(0) if route else None})
                    seen.add(setid)
                    continue
                seen.add(setid)
                try:
                    p = parse(setid, args.max_chars)
                except Exception as e:  # noqa: BLE001
                    rec["tried"].append({"setid": setid, "error": repr(e)})
                    continue
                rec["tried"].append({"query": q, "setid": setid, "title": title[:140],
                                     "doc_code": p["doc_code"], "rx": p["is_rx"],
                                     "otc": p["is_otc"], "axes": p["axes_found"],
                                     "effective": p["effective"]})
                # Accept Rx and OTC alike: four of these drugs are OTC monograph
                # products and requiring Rx would return nothing for them. Which code
                # was accepted is recorded, because an OTC label carrying no 8.x
                # section is a real finding, not a harvest failure.
                if (p["is_rx"] or p["is_otc"]) and p["axes_found"]:
                    rec["labels"].append(dict(
                        p, setid=setid, query=q, search_title=title,
                        repackager=bool(REPACKAGERS.search(title))))
                time.sleep(0.3)
                if len(rec["labels"]) >= args.max_labels:
                    break
            if len(rec["labels"]) >= args.max_labels:
                break
        results[drug_id] = rec
        print(f"{drug_id}: {len(rec['labels'])} label(s) "
              f"{[(l['setid'][:8], l['axes_found']) for l in rec['labels']]}", flush=True)

    doc = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "purpose": ("safety-axis sections for the 32 DQF drugs with no raw label text; "
                    "they are the whole remaining hepatic/pregnancy/lactation gap"),
        "source": "DailyMed v2 SPL, Rx (34391-3) and OTC (34390-5) labels",
        "max_chars": args.max_chars,
        "shape_note": ("sections[axis] is a LIST of verbatim sections in document order, "
                       "each with its own title. There is deliberately no flattened "
                       "'_any' blob: the 2026-10-17 corpus's sweep drops a sentence of "
                       "its own sectioned text for 26 of 43 drugs and an instruction for "
                       "3, which cost two cells a correct verdict."),
        "always_includes_contraindications": ("a hepatic verdict is incomplete without "
            "section 4 -- nebivolol's 8.x says only 'have not been studied in severe' "
            "while section 4 contraindicates Child-Pugh >B"),
        "no_us_label": NO_US_LABEL,
        "drugs": results,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    got = sum(bool(r["labels"]) for r in results.values())
    print(f"\nwith labels: {got}/{len(results)}; recorded gaps: {sorted(NO_US_LABEL)}")
    for axis in AXES:
        n = sum(1 for r in results.values() if any(axis in l["axes_sectioned"] for l in r["labels"]))
        print(f"  {axis:20s} own section for {n}/{len(results)}")


if __name__ == "__main__":
    main()
