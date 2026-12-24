#!/usr/bin/env python3
"""DQF P2-5: fetch DailyMed v2 SPL section 14 for the 28 Diabetes drugs (A1c).

Runs on the Mac mini (docs/MAC_MINI_GUIDE.md, the normal way), NOT on the laptop:
network-heavy, ~28 drugs x several candidate labels. Read-only against DailyMed;
writes one raw JSON next to itself and nothing else.

Pattern: rag-queries/curation/kaggle_ppi_ee_sourcing.py. This script only HARVESTS
(every section-14 table and every A1c sentence, with the deciding quote kept);
classification against the D2 contract happens on the laptop, so the rules can be
revised without re-fetching.

D2 contract (user-approved 2026-10-17): placebo-adjusted change from baseline at
~24-26 weeks, monotherapy, absolute percentage points.

  python3 fetch_a1c_labels.py --out a1c_raw.json [--only metformin,sitagliptin]
"""
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

# id, label-search names (brand first: the reference-listed label carries the
# pivotal monotherapy trial), skip reason for the ones with no US SPL.
DRUGS = [
    ["metformin", ["Glucophage", "Metformin hydrochloride"]],
    ["empagliflozin", ["Jardiance", "Empagliflozin"]],
    ["dapagliflozin", ["Farxiga", "Dapagliflozin"]],
    ["canagliflozin", ["Invokana", "Canagliflozin"]],
    ["ertugliflozin", ["Steglatro", "Ertugliflozin"]],
    ["semaglutide", ["Ozempic", "Rybelsus", "Semaglutide"]],
    ["tirzepatide", ["Mounjaro", "Tirzepatide"]],
    ["liraglutide", ["Victoza", "Liraglutide"]],
    ["dulaglutide", ["Trulicity", "Dulaglutide"]],
    ["exenatide", ["Byetta", "Bydureon", "Exenatide"]],
    ["sitagliptin", ["Januvia", "Sitagliptin"]],
    ["saxagliptin", ["Onglyza", "Saxagliptin"]],
    ["linagliptin", ["Tradjenta", "Linagliptin"]],
    ["alogliptin", ["Nesina", "Alogliptin"]],
    ["pioglitazone", ["Actos", "Pioglitazone"]],
    ["rosiglitazone", ["Avandia", "Rosiglitazone"]],
    ["glipizide", ["Glucotrol", "Glucotrol XL", "Glipizide"]],
    ["glimepiride", ["Amaryl", "Glimepiride"]],
    ["glyburide", ["Diabeta", "Glyburide"]],
    ["repaglinide", ["Prandin", "Repaglinide"]],
    ["acarbose", ["Precose", "Acarbose"]],
    ["pramlintide", ["Symlin", "Pramlintide"]],
    ["insulin-glargine", ["Lantus", "Insulin glargine"]],
    ["insulin-aspart", ["Novolog", "Insulin aspart"]],
    ["insulin-lispro", ["Humalog", "Insulin lispro"]],
    ["insulin-degludec", ["Tresiba", "Insulin degludec"]],
]
# No US SPL: EMA SmPC only. Harvesting them here would silently return a
# different drug's label, so they are recorded as gaps instead.
NO_US_LABEL = {"vildagliptin": "EMA SmPC only (Galvus)",
               "gliclazide": "EMA SmPC only (Diamicron); not FDA-approved"}

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
NS = {"v": "urn:hl7-org:v3"}
V = "{urn:hl7-org:v3}"
RX_CODE = "34391-3"        # HUMAN PRESCRIPTION DRUG LABEL
CLIN_STUDIES = "34092-7"   # CLINICAL STUDIES SECTION (section 14)
A1C = re.compile(r"a1c|hba1c|glycosylated h(a)?emoglobin|glycated h(a)?emoglobin", re.I)
# A combination product's section 14 reports the combination's A1c fall, which is
# not this drug's monotherapy value. Matching on connectives missed
# "GLYBURIDE-METFORMIN HYDROCHLORIDE TABLET" (both glyburide labels in the first
# run were that combination) and would reject a label over a manufacturer called
# "... AND COMPANY". So the test is by INGREDIENT: a candidate is rejected when
# its title names an antidiabetic other than the one being sourced.
INGREDIENTS = [
    "metformin", "empagliflozin", "dapagliflozin", "canagliflozin", "ertugliflozin",
    "semaglutide", "tirzepatide", "liraglutide", "dulaglutide", "exenatide", "lixisenatide",
    "sitagliptin", "saxagliptin", "linagliptin", "alogliptin", "vildagliptin",
    "pioglitazone", "rosiglitazone", "glipizide", "glimepiride", "glyburide", "glibenclamide",
    "gliclazide", "repaglinide", "nateglinide", "acarbose", "miglitol", "pramlintide",
    "insulin", "degludec", "glargine", "aspart", "lispro", "detemir", "bexagliflozin",
]
# Repackagers relabel someone else's product. The text is usually identical, but
# the manufacturer's own label is the one to quote, and it is kept current.
REPACKAGERS = re.compile(r"remedyrepack|a-s medication|bryant ranch|cardinal health|"
                         r"physicians total care|nucare|preferred pharmaceuticals|"
                         r"proficient rx|quality care|rebel distributors|aphena|"
                         r"carilion materials|direct rx|denton pharma|northwind|"
                         r"clinical solutions|pd-rx|st\. mary|unit dose", re.I)


def other_ingredient(title, drug_id):
    """Names of antidiabetics in the title that are not the drug being sourced."""
    t = title.lower()
    mine = {w for w in re.split(r"[^a-z]+", drug_id.lower()) if w}
    return sorted({ing for ing in INGREDIENTS if ing in t and ing not in mine
                   # "insulin aspart" is one product, not insulin + aspart.
                   and not (ing == "insulin" and drug_id.startswith("insulin"))})


def get(url, tries=4):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dqf-a1c-sourcing/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 * (i + 1))
    raise err


def text_of(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def tables_of(sec):
    out = []
    for tb in sec.iter(V + "table"):
        cap = tb.find(V + "caption")
        rows = [[text_of(c) for c in tr if c.tag in (V + "td", V + "th")]
                for tr in tb.iter(V + "tr")]
        blob = " ".join(" ".join(r) for r in rows)
        if A1C.search(blob) or A1C.search(text_of(cap) if cap is not None else ""):
            out.append({"caption": text_of(cap) if cap is not None else "", "rows": rows})
    return out


def parse(setid, max_chars=12000):
    """max_chars caps each section's stored text; 0 means no cap.

    The cap reaches "text" only. "tables" and "sentences" are built from the whole
    section before it applies, which is what makes its cost measurable from a harvest
    itself: in the one fetched 2026-12-23 at this default, 1,408 stored A1c sentences
    and 304 stored table captions were absent from their own section's text, across 96
    of its 340 sections -- every one of them a section sitting exactly on the cap.
    Re-fetched at 0, none are absent. A label whose trial-count sentence falls past the
    cut can therefore yield no count and land in no_claim for a reason that has nothing
    to do with the label, so fetch with --max-chars 0 before concluding anything about
    what a label does or does not say.

    The default is kept so an existing harvest can be re-fetched on its own terms, not
    because a re-run reproduces one: --max-labels and DailyMed's result order decide
    which labels enter a harvest, and a re-run the next day replaced two of metformin's
    four and moved pick_label's choice. The cap is reproducible; the label window is not.
    """
    root = ET.fromstring(get(f"{BASE}/spls/{setid}.xml"))
    code = root.find("v:code", NS)
    title_el = root.find("v:title", NS)
    eff = root.find("v:effectiveTime", NS)
    sections = []
    for sec in root.iter(V + "section"):
        c = sec.find("v:code", NS)
        t = sec.find("v:title", NS)
        title = text_of(t) if t is not None else ""
        if (c is not None and c.get("code") == CLIN_STUDIES) or re.match(r"\s*14\b|clinical stud", title, re.I):
            txt = text_of(sec)
            sents = [s for s in re.split(r"(?<=[.;])\s+", txt)
                     if A1C.search(s) and 15 < len(s) < 700]
            sections.append({"title": title, "sentences": sents[:60],
                             "tables": tables_of(sec),
                             "text": txt if max_chars in (0, None) else txt[:max_chars],
                             "text_truncated": bool(max_chars) and len(txt) > max_chars,
                             "text_full_len": len(txt)})
    return {"rx": code is not None and code.get("code") == RX_CODE,
            "title": text_of(title_el) if title_el is not None else "",
            "effective": eff.get("value") if eff is not None else None,
            "clinical_studies": sections}


def candidates(name):
    q = urllib.parse.quote(name)
    j = json.loads(get(f"{BASE}/spls.json?drug_name={q}&pagesize=50"))
    return [(d["setid"], d.get("title", "")) for d in j.get("data", [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="a1c_raw.json")
    ap.add_argument("--only", help="comma-separated drug ids, for a re-run")
    ap.add_argument("--max-labels", type=int, default=4)
    ap.add_argument("--max-chars", type=int, default=12000,
                    help="cap on each section's stored text; 0 for no cap. "
                         "See parse() for what the default costs and why it is kept.")
    args = ap.parse_args()
    todo = [d for d in DRUGS if not args.only or d[0] in args.only.split(",")]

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
            for setid, title in cands[:25]:
                # The search-result title is the product name; the SPL's own title
                # is marketing copy ("safely and effectively"), which is why the
                # combination filter runs here (label-safety kernel v1 lesson).
                others = other_ingredient(title, drug_id)
                if setid in seen or others:
                    if setid not in seen:
                        rec["tried"].append({"setid": setid, "title": title[:140],
                                             "rejected": "combination product",
                                             "other_ingredients": others})
                    seen.add(setid)
                    continue
                seen.add(setid)
                try:
                    p = parse(setid, args.max_chars)
                except Exception as e:  # noqa: BLE001
                    rec["tried"].append({"setid": setid, "error": repr(e)})
                    continue
                has_a1c = any(s["sentences"] or s["tables"] for s in p["clinical_studies"])
                rec["tried"].append({"query": q, "setid": setid, "title": title[:140],
                                     "rx": p["rx"], "has_a1c": has_a1c,
                                     "effective": p["effective"]})
                if p["rx"] and has_a1c:
                    rec["labels"].append(dict(p, setid=setid, query=q, search_title=title,
                                              repackager=bool(REPACKAGERS.search(title))))
                time.sleep(0.3)
                if len(rec["labels"]) >= args.max_labels:
                    break
            if len(rec["labels"]) >= args.max_labels:
                break
        results[drug_id] = rec
        print(f"{drug_id}: {len(rec['labels'])} label(s) "
              f"{[l['setid'] for l in rec['labels']]}", flush=True)

    doc = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "contract_d2": "placebo-adjusted change from baseline, ~24-26 weeks, "
                          "monotherapy, absolute percentage points",
           "source": "DailyMed v2 SPL section 14 (34092-7), Rx labels only",
           "no_us_label": NO_US_LABEL, "drugs": results}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    got = sum(bool(r["labels"]) for r in results.values())
    print(f"with labels: {got}/{len(results)}; gaps: {sorted(NO_US_LABEL)}")


if __name__ == "__main__":
    main()
