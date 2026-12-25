"""Caption-recovery validation report (design 3b / acceptance 5.2). Gate-able.

Exits non-zero unless, on every captioned table the recovery places:
  * the recovered table NUMBER matches the stored caption's, and
  * the recovered TEXT equals the stored caption exactly.

Both bars, not just the first. The number alone cannot catch a terminator that
cuts the caption short or runs it into the table body, and the terminator is what
decides whether durations() sees a week the caption does not state.

Writes the report to rag-queries/curation/caption-recovery-report.json so the
figures quoted in the design doc are an artifact, not a notebook run.

  python3 rag-queries/validate_caption_recovery.py [--raw ...] [--out ...]
"""
import argparse
import collections
import difflib
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "classify_a1c", ROOT / "rag-queries" / "curation" / "classify_a1c.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

NUM = re.compile(r"table\s*(\d+)", re.I)


def num(t):
    m = NUM.search(t or "")
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(ROOT / "rag-queries" / "curation" / "raw" / "a1c_raw.json"))
    ap.add_argument("--out", default=str(ROOT / "rag-queries" / "curation" / "caption-recovery-report.json"))
    a = ap.parse_args()
    raw = json.loads(pathlib.Path(a.raw).read_text(encoding="utf-8"))

    S = collections.Counter()
    wrong_number, text_differs, lengths, per_drug = [], [], [], collections.defaultdict(collections.Counter)

    for did, d in raw["drugs"].items():
        for L in d.get("labels", []):
            for sec in C.sections(L):
                tables = sec.get("tables") or []
                caps = [(tb.get("caption") or "").strip() for tb in tables]
                S["captioned"] += sum(1 for c in caps if c)
                S["uncaptioned"] += sum(1 for c in caps if not c)
                # live run: what production actually recovers
                for ti, (cap, off) in C.recover_captions(sec).items():
                    if not caps[ti]:
                        S["recovered_on_uncaptioned"] += 1
                        lengths.append(len(cap))
                        per_drug[did]["recovered"] += 1
                # validation run: blank every caption so the captioned tables,
                # which recovery skips by design, become testable
                probe = json.loads(json.dumps(sec))
                for tb in probe.get("tables") or []:
                    tb["caption"] = ""
                got = C.recover_captions(probe)
                for ti, cap in enumerate(caps):
                    if not cap:
                        continue
                    if ti not in got:
                        S["abstained"] += 1
                        per_drug[did]["abstained"] += 1
                        continue
                    S["accepted"] += 1
                    rec, off = got[ti]
                    if num(cap) is not None and num(cap) == num(rec):
                        S["number_correct"] += 1
                    else:
                        S["number_wrong"] += 1
                        wrong_number.append({"drug": did, "setid": L["setid"],
                                             "stored": cap[:200], "recovered": rec[:200],
                                             "stored_number": num(cap), "recovered_number": num(rec)})
                    if cap == rec:
                        S["text_exact"] += 1
                    else:
                        S["text_differs"] += 1
                        text_differs.append({
                            "drug": did, "setid": L["setid"], "offset": off,
                            "ratio": round(difflib.SequenceMatcher(None, cap.lower(), rec.lower()).ratio(), 4),
                            "stored": cap[:200], "recovered": rec[:200]})

    acc = S["accepted"]
    report = {
        "generated_from": pathlib.Path(a.raw).name,
        "validation_set": "captioned tables visible through sections() -- NOT raw clinical_studies, "
                          "where the parent repeats each child's tables",
        "counts": dict(S),
        "number_precision": (S["number_correct"] / acc) if acc else None,
        "text_exact_rate": (S["text_exact"] / acc) if acc else None,
        "recovered_caption_length": {
            "n": len(lengths),
            "min": min(lengths) if lengths else None,
            "median": sorted(lengths)[len(lengths) // 2] if lengths else None,
            "max": max(lengths) if lengths else None,
            "over_200_chars": sum(1 for x in lengths if x > 200),
            "histogram_by_50": dict(sorted(collections.Counter((x // 50) * 50 for x in lengths).items())),
        },
        "wrong_number": wrong_number,
        "text_differs": text_differs,
        "per_drug": {k: dict(v) for k, v in sorted(per_drug.items())},
    }
    pathlib.Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"captioned {S['captioned']} | accepted {acc} | abstained {S['abstained']}")
    print(f"  number correct {S['number_correct']}  wrong {S['number_wrong']}")
    print(f"  text exact     {S['text_exact']}  differs {S['text_differs']}")
    print(f"  recovered on uncaptioned: {S['recovered_on_uncaptioned']} of {S['uncaptioned']}")
    lr = report["recovered_caption_length"]
    print(f"  recovered caption length: min {lr['min']} median {lr['median']} max {lr['max']}"
          f" ({lr['over_200_chars']} over 200 chars)")
    print(f"  report -> {a.out}")
    # --- rule 4 regression, on the real label (see test_caption_recovery.py) ---
    # pioglitazone's every section-14 table is self-captioned: tables_of() parsed the
    # caption into row[0][0] instead of the caption element. Such a table cannot be
    # anchored, so before rule 4 it abstained and the section's other tables shifted
    # onto its heading -- 14.1 gave Table 17's heading to Table 18's data and the drug
    # silently drops Table 18 and the drug then proposes 1.6 as though one trial were in scope. The 1.6 is right; the bucket is not.
    # No synthetic reproduces this; the label does.
    pio = raw["drugs"].get("pioglitazone")
    pio_fail = []
    if pio:
        L = C.pick_label(pio)
        for sec in (C.sections(L) if L else []):
            tabs = sec.get("tables") or []
            if not tabs:
                continue
            selfcap = [ti for ti, tb in enumerate(tabs)
                       if any(C.TABLE_HEAD.match((c or "").strip())
                              for r in (tb.get("rows") or [])[:1] for c in r)]
            given = set(C.recover_captions(sec)) & set(selfcap)
            if given:
                pio_fail.append(f"{sec.get('title','')[:40]!r} tables {sorted(given)}")
    report["rule4_self_captioned_regression"] = {
        "drug": "pioglitazone",
        "self_captioned_tables_given_a_recovered_caption": pio_fail,
        "expected": "none -- a self-captioned table claims its own heading and is skipped",
    }
    if pio_fail:
        print(f"  FAIL rule 4: self-captioned tables were given recovered captions: {pio_fail}")

    bad = S["number_wrong"] or S["text_differs"] or pio_fail
    if bad:
        for w in (wrong_number + text_differs)[:10]:
            print(f"  FAIL {w['drug']}: stored {w['stored'][:90]!r}")
            print(f"       recovered {w['recovered'][:90]!r}")
        print(f"FAIL: {S['number_wrong']} wrong number, {S['text_differs']} text mismatches")
        return 1
    if not acc:
        print("FAIL: nothing accepted, so nothing was validated")
        return 1
    print("PASS: every placed caption matches the label's own, by number and by text")
    return 0


if __name__ == "__main__":
    sys.exit(main())
