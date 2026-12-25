"""Validate the PROPOSED L3 claim store, and show the derived view.

Stdlib only. Reads nothing under api/ except drugs.json, and writes nothing.

Run:  python -I validate_l3_claims.py
Exit: 0 all checks pass, 1 otherwise.

Two jobs:
  1. Validate l3_claims_sample.json against the schema's intent.
  2. NEGATIVE CONTROL -- feed today's real api/drugs.json off_targets through the
     vocabulary rules and report what they reject. A validator that only passes
     its own samples proves nothing.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SAMPLE = HERE / "l3_claims_sample.json"
DRUGS = ROOT / "api" / "drugs.json"

SOURCE_STATUS = {"verbatim_sourced", "retrieved_unverified", "cited_not_in_repo", "unsourced"}
PREDICATES = {"engages", "inhibits", "activates", "suppresses", "spares", "penetrates",
              "accumulates_in", "no_effect_on"}
DIRECTIONS = {"increase", "decrease", "none", "unknown"}
KINDS = {"target", "pathway", "tissue_compartment", "process", "cell_type"}

# Labels that are not targets, however they are spelled. A receptor family, a
# ligand, a cell type or a nickname is not a queryable target.
# CAVEAT: this list was written from labels already seen in api/drugs.json, so it
# is a blocklist, not a vocabulary. It cannot reject a bad label it has not met.
# Replacing it with resolution against IUPHAR/BPS is the real fix.
NOT_A_TARGET = {
    "platelet", "histamine", "purinergic", "prostanoid", "thromboxane",
    "ppar", "wasabi",
}
NICKNAMES = {"wasabi": "TRPA1"}
# An action verb welded onto a target name: the direction belongs in `predicate`.
ACTION_SUFFIX = re.compile(r"\b(blockade|inhibition|antag(onism)?|activation|suppression)\s*$", re.I)
# A causal chain crammed into one label.
CHAIN_MARKER = re.compile(r"(->|\u2192|\u21d2)")
# An editorial aside -- prose in parentheses. A single-token parenthetical such
# as "(PGI2)" is an abbreviation gloss, not an aside, so it is allowed.
ASIDE = re.compile(r"\(([^)]*\s[^)]*)\)")


def label_problems(kind, label):
    """Return the reasons this label is unusable, worst first."""
    out = []
    raw = (label or "").strip()
    if not raw:
        return ["empty label"]
    low = raw.lower()
    if CHAIN_MARKER.search(raw):
        out.append("a causal chain in a label; model it as a chain of edges")
    if ASIDE.search(raw):
        out.append("an editorial aside in a label")
    if ACTION_SUFFIX.search(raw):
        out.append("direction welded onto the name; it belongs in `predicate`")
    bare = ACTION_SUFFIX.sub("", ASIDE.sub("", raw)).strip().lower()
    if kind == "target" and bare in NOT_A_TARGET:
        if bare in NICKNAMES:
            out.append(f"a nickname for {NICKNAMES[bare]}, not a target name")
        else:
            out.append("not a target (a family, ligand or cell type)")
    if kind == "target" and bare != low and bare in NOT_A_TARGET:
        pass
    return out


def check_claim(drug_id, c, known_ids):
    errs = []
    cid = c.get("claim_id") or "<no claim_id>"
    where = f"{drug_id}/{cid}"

    src = c.get("source")
    if not isinstance(src, dict) or src.get("status") not in SOURCE_STATUS:
        errs.append(f"{where}: missing or invalid source.status")
    else:
        st = src["status"]
        if st == "verbatim_sourced" and not (src.get("pmid") and src.get("quote")):
            errs.append(f"{where}: verbatim_sourced requires BOTH a pmid and a quote")
        if st == "cited_not_in_repo" and not src.get("pmid"):
            errs.append(f"{where}: cited_not_in_repo requires the cited pmid")

    if c.get("predicate") not in PREDICATES:
        errs.append(f"{where}: invalid predicate {c.get('predicate')!r}")
    if c.get("direction") not in DIRECTIONS:
        errs.append(f"{where}: invalid direction {c.get('direction')!r}")
    if c.get("predicate") == "no_effect_on" and c.get("direction") != "none":
        errs.append(f"{where}: no_effect_on must carry direction 'none'")

    for slot in ("object", "tissue"):
        ent = c.get(slot)
        if ent is None:
            continue
        if not isinstance(ent, dict) or ent.get("kind") not in KINDS:
            errs.append(f"{where}: {slot} has invalid kind {(ent or {}).get('kind')!r}")
            continue
        for p in label_problems(ent["kind"], ent.get("label")):
            errs.append(f"{where}: {slot} label {ent.get('label')!r} -- {p}")
        if ent.get("resolved") and not ent.get("ontology_id"):
            errs.append(f"{where}: {slot} marked resolved with no ontology_id")
        if ent.get("ontology_id") and not ent.get("resolved"):
            errs.append(f"{where}: {slot} has an ontology_id but resolved is false")

    mag = c.get("magnitude")
    if not isinstance(mag, dict) or "kind" not in mag:
        errs.append(f"{where}: missing magnitude.kind")
    return errs


LEVEL_FIELD = {"l1": "l1_binding", "l3": "l3_systems", "l4": "l4_clinical"}


def check_chain(drug_id, ch, known_ids, catalogue=None):
    errs = []
    chid = ch.get("chain_id") or "<no chain_id>"
    steps = ch.get("steps") or []
    if len(steps) < 2:
        errs.append(f"{drug_id}/{chid}: a chain needs at least 2 steps")
    for i, s in enumerate(steps):
        if s.get("level") not in {"l1", "l3", "l4"}:
            errs.append(f"{drug_id}/{chid} step {i}: invalid level {s.get('level')!r}")
        if s.get("level") == "l3":
            if not s.get("claim_id"):
                errs.append(f"{drug_id}/{chid} step {i}: an l3 step must name a claim_id")
            elif s["claim_id"] not in known_ids:
                errs.append(f"{drug_id}/{chid} step {i}: unknown claim_id {s['claim_id']!r}")
        if s.get("level") in {"l1", "l4"} and not s.get("key"):
            errs.append(f"{drug_id}/{chid} step {i}: an {s['level']} step must name a key to reference")
        # Resolve the key against the real catalogue: an invented key is a silent
        # dangling edge, which is exactly what a chain-of-references must not have.
        if catalogue is not None and s.get("key") and s.get("level") in LEVEL_FIELD:
            rec = catalogue.get(s.get("drug_id") or drug_id) or {}
            block = rec.get(LEVEL_FIELD[s["level"]]) or {}
            if s["key"] not in block:
                errs.append(
                    f"{drug_id}/{chid} step {i}: {s['level']}.{s['key']!r} does not exist in "
                    f"api/drugs.json {LEVEL_FIELD[s['level']]} (has: {sorted(block)[:6]})")
    return errs


def derived_view(entry):
    """Counts by direction and source status. Deliberately NOT a 1-3 score:
    scoring-anchors.md makes anchors the user's decision, not the extractor's."""
    claims = entry.get("claims") or []
    by_dir = Counter(c.get("direction") for c in claims)
    by_src = Counter((c.get("source") or {}).get("status") for c in claims)
    by_origin = Counter(c.get("origin") for c in claims)
    unresolved = sum(
        1 for c in claims for slot in ("object", "tissue")
        if isinstance(c.get(slot), dict) and not c[slot].get("resolved")
    )
    return {
        "claims": len(claims),
        "studied_negatives": sum(1 for c in claims if c.get("predicate") == "no_effect_on"),
        "by_direction": dict(by_dir),
        "by_source_status": dict(by_src),
        "by_origin": dict(by_origin),
        "entity_refs_unresolved": unresolved,
        "chains": len(entry.get("chains") or []),
        "l3_content_present": entry.get("l3_content_present"),
        "misfiled_as_l3": entry.get("misfiled_as_l3") or [],
    }


def main():
    store = json.loads(SAMPLE.read_text(encoding="utf-8"))
    dr_raw = json.loads(DRUGS.read_text(encoding="utf-8"))
    _raw = dr_raw.get("drugs") or dr_raw
    _list = _raw if isinstance(_raw, list) else list(_raw.values())
    catalogue = {d["id"]: d for d in _list}
    errs = []
    if store.get("status") != "PROPOSED":
        errs.append("store must be marked PROPOSED until approved")

    print("=" * 64)
    print("1. VALIDATE the proposed store")
    print("=" * 64)
    for drug_id, entry in store["drugs"].items():
        known = {c.get("claim_id") for c in (entry.get("claims") or [])}
        for c in entry.get("claims") or []:
            errs.extend(check_claim(drug_id, c, known))
        for ch in entry.get("chains") or []:
            errs.extend(check_chain(drug_id, ch, known, catalogue))
        if entry.get("l3_content_present") is False and (entry.get("claims") or []):
            errs.append(f"{drug_id}: l3_content_present false but claims are present")
    if errs:
        for e in errs:
            print("  FAIL", e)
    else:
        print("  all claims and chains pass")

    print()
    print("=" * 64)
    print("2. NEGATIVE CONTROL -- today's real off_targets through the same rules")
    print("=" * 64)
    drugs = _list
    seen, rejected, accepted = set(), [], []
    for d in drugs:
        for t in (d.get("l3_systems") or {}).get("off_targets") or []:
            if t in seen:
                continue
            seen.add(t)
            probs = label_problems("target", t)
            if probs:
                rejected.append((d["id"], t, probs))
            else:
                accepted.append(t)
    print(f"  distinct off_target labels in api/drugs.json: {len(seen)}")
    print(f"  rejected by the vocabulary rules:            {len(rejected)}")
    print()
    for did, t, probs in sorted(rejected):
        print(f"    {did:14} {t!r}")
        for p in probs:
            print(f"                   -> {p}")
    print()
    print(f"  ACCEPTED ({len(accepted)}) -- printed so the rules' blind spots are visible,")
    print("  e.g. 'COX' and 'Ppar' are families, not single targets:")
    for t in sorted(accepted):
        print(f"    {t!r}")
    if not rejected:
        errs.append("negative control rejected nothing -- the rules are inert")

    print()
    print("=" * 64)
    print("3. DERIVED VIEW (counts, not a score)")
    print("=" * 64)
    for drug_id, entry in store["drugs"].items():
        v = derived_view(entry)
        print(f"  {drug_id}")
        for k, val in v.items():
            print(f"      {k:26} {val}")
        print()

    print("=" * 64)
    print("RESULT:", "FAIL" if errs else "PASS")
    print("=" * 64)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
