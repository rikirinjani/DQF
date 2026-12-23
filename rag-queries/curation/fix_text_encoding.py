#!/usr/bin/env python3
"""Repair double-encoded (cp1252 -> UTF-8) text in api/drugs.json. Display text only.

A run of non-ASCII characters is replaced only when encoding it as cp1252 gives
valid UTF-8; correct characters fail that test and are left alone. The file is
edited as text, so formatting and line endings are kept.

  python rag-queries/curation/fix_text_encoding.py              # report only
  python rag-queries/curation/fix_text_encoding.py --out FILE   # write the result to FILE
  python rag-queries/curation/fix_text_encoding.py --proposal FILE   # write the change list

There is no in-place mode: applying needs user approval (evidence-first rule).
"""
import argparse
import json
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "api" / "drugs.json"
RUN = re.compile(r"[^\x00-\x7f]+")


def fix(s):
    def one(m):
        try:
            return m.group().encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return m.group()
    return RUN.sub(one, s)


def walk(a, b, path=""):
    """Yield (path, old, new) for changed strings; anything else changing is an error."""
    assert type(a) is type(b), path
    if isinstance(a, dict):
        assert list(a) == list(b), path
        for k in a:
            yield from walk(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            yield from walk(x, y, f"{path}/{x.get('id', i) if isinstance(x, dict) else i}")
    elif a != b:
        assert isinstance(a, str), path
        yield path, a, b


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=SRC)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--proposal", type=Path)
    args = ap.parse_args()
    old = args.src.read_bytes().decode("utf-8")
    new = fix(old)
    changes = list(walk(json.loads(old), json.loads(new)))
    lines = sum(a != b for a, b in zip(old.split("\n"), new.split("\n")))
    assert old.count("\n") == new.count("\n") and lines == len(changes), (lines, len(changes))
    assert fix(new) == new, "not idempotent"
    print(f"{len(changes)} strings in {len({p.split('/')[2] for p, _, _ in changes})} drugs")
    print("non-ASCII characters after the fix:", "".join(sorted(set("".join(RUN.findall(new))))))
    if args.out:
        assert args.out.resolve() != SRC.resolve(), "refusing to overwrite api/drugs.json"
        args.out.write_bytes(new.encode("utf-8"))
    if args.proposal:
        doc = {"id": "text-encoding-fix", "status": "PROPOSED",
               "rule": "cp1252 -> UTF-8 round trip per non-ASCII run; display text only, no values",
               "count": len(changes),
               "changes": [{"path": p, "old": a, "new": b} for p, a, b in changes]}
        args.proposal.write_bytes(
            (json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
