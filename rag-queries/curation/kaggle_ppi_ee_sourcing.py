# DQF P2-3: PPI erosive-esophagitis healing re-sourcing from DailyMed v2 SPL §14.
# Repo copy of the Kaggle kernel rikirinjani/dqf-ppi-ee-sourcing-cpu (read-only pull,
# no repo writes). Pattern: kaggle_label_safety_sourcing.py. For each PPI, tries the
# brand (reference-listed) label first, then generics; keeps every §14 table (rows as
# cell text) and every §14 sentence mentioning erosive esophagitis / healing, so the
# local classifier (classify_ppi_ee.py) can keep the deciding quote for each value.
# Output: /kaggle/working/ppi_ee_raw.json
import json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

DRUGS = [
    ["omeprazole", "Omeprazole", ["Prilosec", "Omeprazole"]],
    ["esomeprazole", "Esomeprazole", ["Nexium", "Esomeprazole magnesium"]],
    ["pantoprazole", "Pantoprazole", ["Protonix", "Pantoprazole sodium"]],
    ["lansoprazole", "Lansoprazole", ["Prevacid", "Lansoprazole"]],
    ["rabeprazole", "Rabeprazole", ["Aciphex", "Rabeprazole sodium"]],
]
BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
NS = {"v": "urn:hl7-org:v3"}
V = "{urn:hl7-org:v3}"
RX_CODE = "34391-3"        # HUMAN PRESCRIPTION DRUG LABEL
CLIN_STUDIES = "34092-7"   # CLINICAL STUDIES SECTION (§14)
EE = re.compile(r"erosive|esophagitis|EE\b|healing|healed", re.I)


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dqf-ppi-sourcing/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            err = e
            time.sleep(2 * (i + 1))
    raise err


def text_of(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def tables_of(sec):
    out = []
    for tb in sec.iter(V + "table"):
        cap = tb.find(V + "caption")
        rows = []
        for tr in tb.iter(V + "tr"):
            rows.append([text_of(c) for c in tr if c.tag in (V + "td", V + "th")])
        out.append({"caption": text_of(cap) if cap is not None else "", "rows": rows})
    return out


def parse(setid):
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
            sents = [s for s in re.split(r"(?<=[.;])\s+", txt) if EE.search(s) and 15 < len(s) < 700]
            sections.append({"title": title, "sentences": sents[:40], "tables": tables_of(sec),
                             "text": txt[:6000]})
    return {"rx": code is not None and code.get("code") == RX_CODE,
            "title": text_of(title_el) if title_el is not None else "",
            "effective": eff.get("value") if eff is not None else None,
            "clinical_studies": sections}


def candidates(name):
    q = urllib.parse.quote(name)
    j = json.loads(get(f"{BASE}/spls.json?drug_name={q}&pagesize=50"))
    return [(d["setid"], d.get("title", "")) for d in j.get("data", [])]


def single_entity(title, name):
    t = title.upper()
    bad = (" AND ", "/", "KIT", "SODIUM BICARBONATE", "AMOXICILLIN", "CLARITHROMYCIN",
           "NAPROXEN", "ASPIRIN", "DICLOFENAC")
    return not any(b in t for b in bad)


results = {}
for drug_id, name, queries in DRUGS:
    rec = {"name": name, "tried": [], "labels": []}
    seen = set()
    for q in queries:
        try:
            cands = candidates(q)
        except Exception as e:
            rec["tried"].append({"query": q, "error": repr(e)})
            continue
        for setid, title in cands[:25]:
            if setid in seen or not single_entity(title, name):
                continue
            seen.add(setid)
            try:
                p = parse(setid)
            except Exception as e:
                rec["tried"].append({"setid": setid, "error": repr(e)})
                continue
            has_ee = any(s["sentences"] or s["tables"] for s in p["clinical_studies"])
            rec["tried"].append({"query": q, "setid": setid, "title": p["title"][:140],
                                 "rx": p["rx"], "has_ee": has_ee})
            if p["rx"] and has_ee:
                rec["labels"].append(dict(p, setid=setid, query=q))
            time.sleep(0.3)
            if len(rec["labels"]) >= 3:
                break
        if len(rec["labels"]) >= 3:
            break
    results[drug_id] = rec
    print(drug_id, len(rec["labels"]), [l["setid"] for l in rec["labels"]], flush=True)

with open("/kaggle/working/ppi_ee_raw.json", "w", encoding="utf-8") as f:
    json.dump({"generated": time.strftime("%Y-%m-%d"), "drugs": results}, f,
              ensure_ascii=False, indent=1)
print("with labels:", sum(bool(r["labels"]) for r in results.values()), "/", len(results))
