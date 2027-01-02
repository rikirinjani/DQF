"""Measure what changing a few stored drug cells does to the ranking service.

Reads a JSON arm specification, checks it against the live data in api/ without
ever editing a file, then measures every route x patient x hepatic x pregnancy x
lactation query for the base and for each arm.  Run from the repository root:

    python measurement/measure_cells.py SPEC.json --pin HASH [--out FILE]
"""
import asyncio, hashlib, itertools, json, sys

sys.path.insert(0, "api")
import server, eligibility


class SpecError(ValueError):
    """A malformed or inconsistent arm specification."""


CLASSES = ["any", "NSAID", "Statin", "PPI", "H2RA", "Antacid", "Alginate", "Mucosal Protectant",
           "Anticoagulant", "Antihypertensive", "Diabetes"]
FIELDS = ("hepatic_safety", "pregnancy_safety", "lactation_safety")
RESERVED = ("base", "combined")
LEVELS = ("normal", "mild", "moderate", "severe")
PREGNANCY = ("not_pregnant", "first_trimester", "second_trimester", "third_trimester")
LACTATION = ("no", "yes")
PATIENTS = (("low", dict(age=55, renal_function="normal", cv_risk="low", gi_risk="low", pain_type="none")),
            ("high", dict(age=70, renal_function="severe", cv_risk="high", gi_risk="high", pain_type="inflammatory")))


def _objectives():
    with open("api/conditions.json", encoding="utf-8") as f:
        return tuple(sorted(json.load(f)["objectives"]))


OBJECTIVES = _objectives()


# --- specification ---------------------------------------------------------

def load_spec(path):
    """Read a UTF-8 JSON spec, check it, and return it."""
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    check_spec(spec)
    return spec


def check_spec(spec):
    """Raise SpecError for any bad arm specification; return None if it is good."""
    if not isinstance(spec, dict):
        raise SpecError("spec must be a JSON object")
    arms = spec.get("arms")
    if arms is None:
        raise SpecError("spec has no arms")
    if not isinstance(arms, dict):
        raise SpecError("arms must be an object")
    if not arms:
        raise SpecError("arms is empty")
    new_values = spec.get("new_values")
    if new_values is None:
        new_values = []
    if not isinstance(new_values, list):
        raise SpecError("new_values must be a list")
    drugs = {d["id"]: d for d in server.drugs}
    # An absent field counts as None now, so None is a value in use too.
    used_now = {field: [d.get(field) for d in server.drugs] for field in FIELDS}
    for name, arm in arms.items():
        if name in RESERVED:
            raise SpecError(f"arm {name!r}: name is reserved")
        if not isinstance(arm, list):
            raise SpecError(f"arm {name!r}: arm must be a list")
        _check_arm(name, arm, drugs, used_now, new_values)
    if spec.get("combine") is not None:
        _check_combine(spec["combine"], arms)


def _check_arm(name, arm, drugs, used_now, new_values):
    seen = set()
    for o in arm:
        if not isinstance(o, dict):
            raise SpecError(f"arm {name!r}: override {o!r} needs drug, field, stored and value")
        missing = [k for k in ("drug", "field", "stored", "value") if k not in o]
        if missing:
            raise SpecError(f"arm {name!r}: drug {o.get('drug')!r}: field {o.get('field')!r}: "
                            f"missing {', '.join(missing)}")
        drug_id, field, stored, value = o["drug"], o["field"], o["stored"], o["value"]
        if not isinstance(drug_id, str) or drug_id not in drugs:
            raise SpecError(f"arm {name!r}: drug {drug_id!r}: field {field!r}: unknown drug")
        if field not in FIELDS:
            raise SpecError(f"arm {name!r}: drug {drug_id!r}: field {field!r}: "
                            f"not one of {', '.join(FIELDS)}")
        now = drugs[drug_id].get(field)
        if now != stored:
            raise SpecError(f"arm {name!r}: drug {drug_id!r}: field {field!r}: "
                            f"stored {stored!r} but the drug has {now!r} now")
        cell = (drug_id, field)
        if cell in seen:
            raise SpecError(f"arm {name!r}: drug {drug_id!r}: field {field!r}: same cell twice")
        seen.add(cell)
        if value not in used_now[field] and value not in new_values:
            raise SpecError(f"arm {name!r}: drug {drug_id!r}: field {field!r}: "
                            f"value {value!r} is used by no drug now and is not in new_values")


def _check_combine(combine, arms):
    if not isinstance(combine, list):
        raise SpecError("combine must be a list of arm names")
    merged = {}
    for name in combine:
        if not isinstance(name, str) or name not in arms:
            raise SpecError(f"combine names unknown arm {name!r}")
        for o in arms[name]:
            cell = (o["drug"], o["field"])
            if cell in merged and merged[cell] != o["value"]:
                raise SpecError(f"arm {name!r}: drug {o['drug']!r}: field {o['field']!r}: "
                                f"value {o['value']!r} conflicts with {merged[cell]!r}")
            merged[cell] = o["value"]


# --- service queries -------------------------------------------------------

def ask(**kw):
    return asyncio.run(server.query_drugs(server.QueryRequest(**kw)))


def grid_hash():
    """The pin hash, computed exactly like grid() in measure_hidden_warnings.py."""
    h = hashlib.sha256()
    for pain, cv in (("inflammatory", "moderate"), ("none", "low")):
        for c, age, ren, pr, lac, hep in itertools.product(
                CLASSES, [30, 70], ["normal", "severe"], ["not_pregnant", "third_trimester"],
                ["no", "yes"], ["normal", "severe"]):
            h.update(json.dumps(ask(age=age, renal_function=ren, cv_risk=cv, gi_risk="high",
                pain_type=pain, drug_class=c, prioritize="balanced", pregnancy_status=pr,
                lactation=lac, hepatic_function=hep), sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()


def routes():
    out = [("class:" + c, {"drug_class": c}) for c in CLASSES]
    out += [("objective:" + o, {"drug_class": "any", "objective": o}) for o in OBJECTIVES]
    return out


def queries():
    """Every (query key, query keywords) collect() asks."""
    out = []
    for (rname, rkw), (pname, pkw), hep, pr, lac in itertools.product(
            routes(), PATIENTS, LEVELS, PREGNANCY, LACTATION):
        kw = {"prioritize": "balanced"}
        kw.update(pkw)
        kw.update(rkw)
        kw.update(hepatic_function=hep, pregnancy_status=pr, lactation=lac)
        out.append(((rname, pname, hep, pr, lac), kw))
    return out


def collect():
    """Ask every query once and key every returned row by (route, patient, hep, preg, lac, drug)."""
    out = {}
    for key, kw in queries():
        r = ask(**kw)
        ranked = r["eligible_ranked"] if "objective" in kw else r["results"]
        for pos, x in enumerate(ranked, 1):
            rest = {k: v for k, v in x.items() if k not in ("overall", "scores", "concerns")}
            out[key + (x["id"],)] = {
                "state": "RANKED", "rank": pos,
                "overall": x["overall"], "safety": x["scores"]["safety"],
                "concerns": tuple(x.get("concerns", [])),
                "rules": (),
                "rest": json.dumps(rest, sort_keys=True)}
        for list_key, state in (("eligible_unranked", "WITHHELD"), ("excluded", "EXCLUDED")):
            for x in r.get(list_key, []):
                rules = tuple(sorted(str(q["rule"]) for q in x.get("reasons", [])))
                if "objective_mismatch" in rules:
                    continue
                out[key + (x["id"],)] = {
                    "state": state, "rank": None,
                    "overall": None, "safety": None,
                    "concerns": (), "rules": rules, "rest": None}
    return out


# --- comparison ------------------------------------------------------------

def _delta(new, old):
    if new is None or old is None:
        return 0.0
    return round(new - old, 4) + 0.0


def _flags(row):
    """The fields whose difference marks another drug as changed; rank and concern order are ignored."""
    return (row["state"], row["overall"], row["safety"], frozenset(row["concerns"]),
            row["rules"], row["rest"])


def _ranked_queries(rows):
    return {key[:5] for key, row in rows.items() if row["state"] == "RANKED"}


def compare(base, arm, targets):
    """Describe how one arm's collection differs from the base collection."""
    if set(base) != set(arm):
        raise RuntimeError(f"key sets differ: {len(set(base) - set(arm))} only in base, "
                           f"{len(set(arm) - set(base))} only in arm")
    targets = set(targets)
    base_q, arm_q = _ranked_queries(base), _ranked_queries(arm)
    return {
        "bucket_moves": _bucket_moves(base, arm),
        "ranked_changes": _ranked_changes(base, arm, targets),
        "by_hepatic": _by_hepatic(base, arm, targets),
        "other_drugs_changed": _other_drugs(base, arm, targets),
        "emptied_queries": [list(q) for q in sorted(base_q - arm_q)],
        "filled_queries": [list(q) for q in sorted(arm_q - base_q)],
    }


def _bucket_moves(base, arm):
    groups = {}
    for key, b in base.items():
        a = arm[key]
        if b["state"] == a["state"]:
            continue
        g = groups.setdefault((key[5], b["state"], a["state"]), {
            "drug": key[5], "from": b["state"], "to": a["state"], "count": 0,
            "hepatic": set(), "pregnancy": set(), "lactation": set(),
            "patients": set(), "routes": set()})
        g["count"] += 1
        g["hepatic"].add(key[2])
        g["pregnancy"].add(key[3])
        g["lactation"].add(key[4])
        g["patients"].add(key[1])
        g["routes"].add(key[0])
    out = []
    for g in groups.values():
        for field in ("hepatic", "pregnancy", "lactation", "patients", "routes"):
            g[field] = sorted(g[field])
        out.append(g)
    out.sort(key=lambda e: (e["drug"], e["from"], e["to"]))
    return out


def _stats(base, arm, drug, keys):
    """Aggregate the keys ranked in both base and arm; None when there are none."""
    rows, safety_delta, overall_delta = 0, [], []
    better = worse = same = 0
    added, removed = {}, {}
    for key in keys:
        b, a = base[key], arm[key]
        if b["state"] != "RANKED" or a["state"] != "RANKED":
            continue
        rows += 1
        safety_delta.append(_delta(a["safety"], b["safety"]))
        overall_delta.append(_delta(a["overall"], b["overall"]))
        if a["rank"] < b["rank"]:
            better += 1
        elif a["rank"] > b["rank"]:
            worse += 1
        else:
            same += 1
        b_concerns, a_concerns = set(b["concerns"]), set(a["concerns"])
        for text in a_concerns - b_concerns:
            added[text] = added.get(text, 0) + 1
        for text in b_concerns - a_concerns:
            removed[text] = removed.get(text, 0) + 1
    if not rows:
        return None
    return {"drug": drug, "rows": rows,
            "safety_delta": [min(safety_delta), max(safety_delta)],
            "overall_delta": [min(overall_delta), max(overall_delta)],
            "rank_better": better, "rank_worse": worse, "rank_same": same,
            "concerns_added": {t: added[t] for t in sorted(added)},
            "concerns_removed": {t: removed[t] for t in sorted(removed)}}


def _ranked_changes(base, arm, targets):
    out = []
    for drug in sorted(targets):
        stats = _stats(base, arm, drug, [k for k in base if k[5] == drug])
        if stats is not None:
            out.append(stats)
    return out


def _row_changed(base, arm, keys):
    for key in keys:
        b, a = base[key], arm[key]
        if b["state"] != "RANKED" or a["state"] != "RANKED":
            continue
        if (b["safety"] != a["safety"] or b["overall"] != a["overall"]
                or set(b["concerns"]) != set(a["concerns"])):
            return True
    return False


def _by_hepatic(base, arm, targets):
    out = []
    for drug in sorted(targets):
        for level in LEVELS:
            keys = [k for k in base if k[5] == drug and k[2] == level]
            if not _row_changed(base, arm, keys):
                continue
            stats = _stats(base, arm, drug, keys)
            if stats is not None:
                stats["level"] = level
                out.append(stats)
    return out


def _other_drugs(base, arm, targets):
    changed = set()
    for key in base:
        if key[5] not in targets and _flags(base[key]) != _flags(arm[key]):
            changed.add(key[5])
    return sorted(changed)


# --- measurement -----------------------------------------------------------

def _find_drug(drug_id):
    for drug in server.drugs:
        if drug["id"] == drug_id:
            return drug
    raise RuntimeError(f"drug {drug_id!r} disappeared from server.drugs")


def _apply(overrides):
    saved = []
    try:
        for o in overrides:
            drug, field = _find_drug(o["drug"]), o["field"]
            saved.append((drug, field, field in drug, drug.get(field)))
            drug[field] = o["value"]
    except BaseException:
        _restore(saved)
        raise
    return saved


def _restore(saved):
    for drug, field, present, old in reversed(saved):
        if present:
            drug[field] = old
        else:
            drug.pop(field, None)


def _union(arms, names):
    cells, out = set(), []
    for name in names:
        for o in arms[name]:
            cell = (o["drug"], o["field"])
            if cell in cells:
                continue
            cells.add(cell)
            out.append(o)
    return out


def measure(spec, pin):
    """Run the base and every arm, restoring the stored cells after each arm."""
    check_spec(spec)
    base_hash = grid_hash()
    if base_hash != pin:
        raise RuntimeError(f"base grid hash {base_hash} does not match pin {pin}")
    base = collect()
    plan = [(name, list(arm)) for name, arm in spec["arms"].items()]
    combine = spec.get("combine")
    if combine is not None:
        plan.append(("combined", _union(spec["arms"], combine)))
    reported = {}
    for name, overrides in plan:
        saved = _apply(overrides)
        try:
            grid = grid_hash()
            got = collect()
            entry = {"overrides": overrides, "grid": grid, "grid_moves": grid != base_hash}
            entry.update(compare(base, got, {o["drug"] for o in overrides}))
        finally:
            _restore(saved)
        reported[name] = entry
    if grid_hash() != base_hash or collect() != base:
        raise RuntimeError("the base grid changed after the arms; the cells were not restored")
    return {"pin_reproduced": True, "restored": True,
            "queries_per_arm": len(queries()), "rows": len(base), "arms": reported}


# --- command line ----------------------------------------------------------

USAGE = "usage: measure_cells.py SPEC.json --pin HASH [--out FILE]"


def _parse(argv):
    path = pin = out = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--pin" or arg == "--out":
            i += 1
            if i >= len(argv):
                return None
            if arg == "--pin":
                pin = argv[i]
            else:
                out = argv[i]
        elif arg.startswith("--pin="):
            pin = arg.split("=", 1)[1]
        elif arg.startswith("--out="):
            out = arg.split("=", 1)[1]
        elif arg.startswith("-"):
            return None
        elif path is None:
            path = arg
        else:
            return None
        i += 1
    if path is None or pin is None:
        return None
    return path, pin, out


def main(argv=None):
    parsed = _parse(list(sys.argv[1:] if argv is None else argv))
    if parsed is None:
        print(USAGE, file=sys.stderr)
        return 2
    path, pin, out = parsed
    try:
        report = measure(load_spec(path), pin)
    except SpecError as exc:
        print(f"spec error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if out is None:
        print(text)
    else:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        for name, entry in report["arms"].items():
            print(f"{name}: {len(entry['bucket_moves'])} bucket moves, "
                  f"grid moves {'yes' if entry['grid_moves'] else 'no'}, "
                  f"{len(entry['other_drugs_changed'])} other drugs changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
