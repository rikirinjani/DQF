"""Adapter + positive control + measured L1 patch over every readable lactation cell."""
import sys, json, os, re, importlib.util, collections
REPO = sys.argv[1]; os.chdir(REPO)
spec = importlib.util.spec_from_file_location("clf", "rag-queries/curation/classify_label_safety.py")
clf = importlib.util.module_from_spec(spec); spec.loader.exec_module(clf)

def norm_sections(secs):
    """Every corpus shape -> {axis: [str, ...]} as classify_* expects."""
    out = {}
    for k, v in (secs or {}).items():
        if isinstance(v, str): out[k] = [{"text": v}]
        elif isinstance(v, list):
            out[k] = [b if (isinstance(b, dict) and "text" in b) else {"text": (b.get("text") if isinstance(b, dict) else str(b)) or ""} for b in v]
        else: out[k] = []
    return out

def recs_for(did):
    """Return [(source_label, rec)] -- one per LABEL, never a union."""
    got = []
    for f in ("label_safety_raw.json", "label_safety_seven_raw.json"):
        s = json.load(open("rag-queries/curation/" + f, encoding="utf-8")); s = s.get("drugs", s)
        v = s.get(did)
        if isinstance(v, dict) and (v.get("sections") or v.get("key_sentences")):
            got.append((f"{f}:{str(v.get('title'))[:40]}",
                        {"sections": norm_sections(v.get("sections")),
                         "key_sentences": norm_sections(v.get("key_sentences"))}))
    g = json.load(open("rag-queries/curation/label_safety_gap15_raw.json", encoding="utf-8"))["drugs"].get(did)
    if isinstance(g, dict):
        for i, l in enumerate(g.get("labels") or []):
            got.append((f"gap15[{i}]:{str(l.get('title'))[:40]}",
                        {"sections": norm_sections(l.get("sections")),
                         "key_sentences": norm_sections(l.get("key_sentences"))}))
    p = None
    for stem in (did, did.replace("-", "_")):
        q = f"rag-queries/curation/n6_raw/{stem}.txt"
        if os.path.exists(q): p = q
    if p:
        raw = open(p, encoding="utf-8", errors="replace").read()
        got.append((f"n6_raw/{os.path.basename(p)}", {"sections": {"lactation": [{"text": raw}]}, "key_sentences": {}}))
    return got

EXTRA = (r"|nursing should (?:not be undertaken|be discontinued)"
         r"|should be discontinued while .{0,40}(?:is administered|therapy)"
         r"|alternative method of (?:infant )?feeding"
         r"|should not be (?:administered|given) to (?:a |an |the )?(?:nursing|lactating|breastfeeding)"
         r"|(?:patient|mother)s? should stop nursing"
         r"|(?:do not|don't) (?:use|administer) .{0,40}(?:nursing|lactating)")
ORIG = clf.classify_lactation
SRC = None
def patched(rec):
    """Re-implement the cascade with L1 widened -- the real fix, applied in memory only."""
    contra = clf.sentences(rec, "contraindications")
    hit = clf.first(contra, r"\blactation\b|nursing|breast", r"not contraindicated")
    if hit: return "avoid - lactation listed in contraindications (label)", "L0a contraindicated", hit
    sents = clf.sentences(rec, "lactation") or clf.sentences(rec, "lactation_any")
    hit = clf.first(sents, r"breastfeeding is not recommended|not recommended .{0,40}(breast|nursing)|"
                           r"do not use .{0,40}nursing|should not breastfeed|"
                           r"advise .{0,40}not to breastfeed|lactation\b.{0,20}contraindicat" + EXTRA)
    if hit: return "avoid - breastfeeding not recommended (label)", "L1+ stop instruction", hit
    for rest in (ORIG,):
        v, r_, h = rest(rec)
        return v, r_, h
    return None, "L0", None
def run(rec, fn):
    try: return fn(rec)
    except Exception as e: return ("ERROR", type(e).__name__ + ": " + str(e)[:60], None)
