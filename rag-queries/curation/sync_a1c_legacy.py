"""Sync api/drugs.json l4_clinical.a1c_efficacy to the audited evidence records.

User-approved 2026-12-25: "Sync it to evidence."

Scope is exactly that one field. An A1c number lives in four places:

  api/evidence.json  evidence[drug].glycemic_control_a1c            audited (9 drugs)
  api/evidence.json  endpoints[drug].a1c_reduction                  legacy snapshot (28)
  api/drugs.json     l4_clinical.a1c_efficacy                       THIS FIELD (28)
  api/drugs.json     l4_clinical.nnt_bp_control.a1c_reduction       legacy root (28)

The two legacy entries are a frozen record of the P2-1 migration and are left
BYTE-IDENTICAL. test_migration_idempotent asserts endpoints is a pure function of
drugs.json's root, and test_all_legacy_unsourced asserts every endpoints record
still reads status "legacy_unsourced" with source/comparator/horizon/population
null. A first attempt at this sync rewrote endpoints to carry the audited
provenance and broke all of that: those records describe where the MIGRATION got
its numbers, which is still the legacy root, so re-stamping them would have made
them claim a provenance they do not have.

Moving the root instead would regenerate endpoints with audited values still
stamped legacy_unsourced -- the same error one level down -- and nobody approved
touching it. It stays a separate decision.

Dose is copied VERBATIM from the audited record, which apply_a1c.py:record()
already stores as clean_dose(arm["dose"]). That is what `apply_a1c.py
--also-drugs` writes into this same field, so the two paths agree and no second
dose normaliser exists to drift. It does mean this field's style diverges from
the 19 unsynced legacy entries, which keep bare strengths like "2000mg": those
are dose RANGES for drugs with no audited single-arm reading, and narrowing them
is not something this sync can do.

Neither legacy entry is read by the ranking path (api/eligibility.py:57 loads
only the ("evidence",) branch; line 169 reads the audited record), and a grep of
api/*.py finds no reader of nnt_bp_control or a1c_reduction at all -- they appear
only in l4_schema_map.json's own schema audit. So this changes no ranking.

Run: python rag-queries/curation/sync_a1c_legacy.py [--write]
"""
import datetime, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "api" / "evidence.json"
DRUGS = ROOT / "api" / "drugs.json"
BACKUPS = ROOT / "rag-queries" / "curation" / "backups"
OBJECTIVE = "glycemic_control_a1c"


def main():
    write = "--write" in sys.argv
    ev = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    dr = json.loads(DRUGS.read_text(encoding="utf-8"))
    rawd = dr.get("drugs") or dr
    byid = {d["id"]: d for d in (rawd if isinstance(rawd, list) else rawd.values())}

    changes = []
    for drug_id, rec in sorted(ev["evidence"].items()):
        au = rec.get(OBJECTIVE)
        if not au:
            continue
        l4 = (byid.get(drug_id, {}).get("l4_clinical") or {}).get("a1c_efficacy")
        if l4 is None:
            print(f"  SKIP {drug_id}: no l4_clinical.a1c_efficacy")
            continue
        want = {"value": au["value"], "unit": "percentage_points", "dose": au["dose"]}
        if l4 != want:
            changes.append((drug_id, dict(l4), want))

    print(f"{'drug':15} {'value':>14}   dose")
    for drug_id, was, want in changes:
        print(f"{drug_id:15} {was['value']!s:>6} -> {want['value']!s:<5}   "
              f"{was['dose']!r} -> {want['dose']!r}")
    vals = sum(1 for _, w, g in changes if w["value"] != g["value"])
    n = sum(1 for r in ev["evidence"].values() if OBJECTIVE in r)
    print(f"\n{len(changes)} of {n} audited A1c records differ -- "
          f"{vals} by value, {len(changes) - vals} by dose only")

    if not write:
        print("DRY RUN -- pass --write to apply")
        return 0

    BACKUPS.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy(DRUGS, BACKUPS / f"drugs_{ts}_a1c_sync.json")
    before = EVIDENCE.read_bytes()

    for drug_id, _, want in changes:
        byid[drug_id]["l4_clinical"]["a1c_efficacy"] = want

    # indent=2 and a trailing newline: the file is stored that way, and any other
    # indent reformats every line so the real change is invisible in review.
    with open(DRUGS, "w", encoding="utf-8") as f:
        json.dump(dr, f, ensure_ascii=False, indent=2)
        f.write("\n")
    assert EVIDENCE.read_bytes() == before, "evidence.json must not be touched"
    print(f"WRITTEN -- {len(changes)} drugs in drugs.json only; "
          f"evidence.json byte-identical; backup in {BACKUPS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
