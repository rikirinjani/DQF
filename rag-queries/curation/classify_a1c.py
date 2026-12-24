#!/usr/bin/env python3
"""DQF P2-5: turn the harvested DailyMed section 14 into PROPOSED A1c evidence.

Reads rag-queries/curation/raw/a1c_raw.json (fetch_a1c_labels.py) and writes a
proposal. It NEVER writes api/drugs.json or api/evidence.json: standing rule 3
(evidence first) means a data value changes only after the user approves it.

D2 contract (user-approved 2026-10-17): placebo-adjusted change from baseline at
~24-26 weeks, monotherapy, absolute percentage points.

What it does and does not decide
--------------------------------
The label states the contract value directly, in the "Difference from placebo
(adjusted mean)" row of a section 14 table, so nothing is computed from two
numbers unless marked derived.

What it will not do is guess a column. A caption like "18- and 24-Week
Placebo-Controlled Studies" covers two studies whose columns are flattened into
one row by the SPL-to-text step, and the colspan that said which value belongs to
which study is gone. Where a row carries one value and the caption one duration,
the value is proposed. Where either is ambiguous, every candidate is emitted with
status "needs_review" and the verbatim row, for the user to resolve. Picking the
larger, the first or the last would be inventing evidence.

  python3 classify_a1c.py [--raw ...] [--out ...]
"""
import argparse
import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_RAW = ROOT / "rag-queries" / "curation" / "raw" / "a1c_raw.json"
DEFAULT_OUT = ROOT / "rag-queries" / "curation" / "a1c-proposal.json"

HORIZON = (24, 26)                      # D2
DIFF_ROW = re.compile(r"difference\s+(?:from|vs\.?|versus)\s+placebo", re.I)
CHANGE_ROW = re.compile(r"change\s+from\s+baseline", re.I)
# "HbA1c" has no word boundary before the A, so \ba1c\b misses it and every
# table using that spelling was dropped as having no A1c row.
A1C_ROW = re.compile(r"hba1c|\ba1c\b|h(?:a)?emoglobin\s+a1c", re.I)
# Both orders: "24-Week Study" and "Results at Week 24". Only matching the first
# left empagliflozin's Week 24 monotherapy table with no duration at all.
# Both orders, and a trailing footnote marker must not hide the number:
# "Change at Week 30b" is 30 weeks, but \b after the digits refuses the "b".
WEEKS = re.compile(r"(\d{1,3})(?!\d)\s*-?\s*weeks?\b|\bweeks?\s*(\d{1,3})(?!\d)", re.I)
# A value in percentage points: -0.8, −0.8, 0.8. The bracketed CI that follows is
# kept in the quote but never read as a value.
VALUE = re.compile(r"[-−–]?\d+\.\d+")
MONO = re.compile(r"monotherapy|as monotherapy|initial therapy", re.I)
ADDON = re.compile(r"add-?on|combination|in combination|plus metformin|"
                   r"with metformin|insulin|dual|triple", re.I)
PLACEBO = re.compile(r"placebo", re.I)
# A section 14 table stacks parameter blocks: HbA1c, then FPG, then body weight,
# each with its own "Change from baseline" and "Difference from placebo" rows.
# Reading the whole table for an A1c mention let an FPG row through as A1c
# (pioglitazone came out at 2.2 points that way), so the block is tracked.
PARAM_HEADING = re.compile(r"^\s*(hba1c|a1c|h(?:a)?emoglobin\s*a1c|fpg|fasting plasma glucose|"
                           r"ppg|post-?prandial|body ?weight|weight|systolic|diastolic|"
                           r"blood pressure|bmi|triglycerid|hdl|ldl|cholesterol)\b", re.I)


def pick_label(rec):
    """The manufacturer's own label when there is one, newest first."""
    labels = rec.get("labels") or []
    if not labels:
        return None
    return sorted(labels, key=lambda l: (l.get("repackager", False),
                                         -int(l.get("effective") or 0)))[0]


def sections(label):
    """Section 14's subsections only, deduplicated.

    parse() keeps "14 CLINICAL STUDIES" and every "14.x", so the parent repeats
    each child's tables. The subsection titles are the monotherapy / add-on
    signal, so the children are what we classify; the parent is used only when a
    label has no subsections. A table seen twice is never corroboration.
    """
    secs = label.get("clinical_studies") or []
    children = [s for s in secs if re.match(r"\s*14\.\d", s.get("title", ""))]
    # PROPOSED FIX (2026-12-23): some labels put every table on the PARENT and
    # leave the 14.x children empty -- Steglatro's 14.1/14.2 hold none of its
    # seven tables. "children or secs" then returned the empty children and
    # discarded every table before any row matching ran, so the drug was
    # reported as having no A1c-vs-placebo row when its label carries one.
    # Fall back to the parent when the children hold no tables between them.
    if children and not any(s.get("tables") for s in children):
        return secs
    return children or secs


OTHER_DRUG = re.compile(
    r"metformin|sitagliptin|saxagliptin|linagliptin|alogliptin|pioglitazone|rosiglitazone|"
    r"glipizide|glimepiride|glyburide|glibenclamide|gliclazide|repaglinide|nateglinide|"
    r"acarbose|insulin|sulfonylurea|sulphonylurea|empagliflozin|dapagliflozin|canagliflozin|"
    r"ertugliflozin|liraglutide|dulaglutide|exenatide|semaglutide|tirzepatide", re.I)


def arm_type(sec_title, caption, header_rows=(), drug_id=""):
    """monotherapy / add_on, from the prose and then from the column headings.

    Several labels leave the caption empty and give the section a neutral title
    ("14.1 Glycemic Control in Adults with Type 2 Diabetes"), so prose alone
    returned "unclear" for every dapagliflozin table. The column headings are the
    reliable signal: an add-on arm names its partner ("Dapagliflozin 10 mg +
    Metformin"), a monotherapy arm does not.
    """
    text = f"{sec_title} {caption}"
    if ADDON.search(text):
        return "add_on"
    if MONO.search(text):
        return "monotherapy"
    mine = {w for w in re.split(r"[^a-z]+", drug_id.lower()) if w}
    # A label-only header row carries the partner in its FIRST cell
    # ("In Combination with Sulfonylurea"), so that cell counts too; in a row
    # that holds values, cell 0 is just the parameter name.
    cols = []
    for row in header_rows:
        label_only = not any(re.search(r"\d", c) for c in row[1:])
        cols += [c for c in (row if label_only else row[1:]) if c.strip()]
    if not cols:
        return "unclear"
    for c in cols:
        for m in OTHER_DRUG.findall(c):
            if m.lower() not in mine:
                return "add_on"
    return "monotherapy"


def durations(*texts):
    """Week numbers named in any of these texts.

    The duration is not always in the caption: several labels leave the caption
    empty and put it in the row label ("Change at Week 26") or in the section
    prose, so the caller passes all three.
    """
    out = []
    for t in texts:
        for a, b in WEEKS.findall(t or ""):
            out.append(int(a or b))
    return sorted(set(out))


def study_groups(header_rows, width):
    """Column index -> the study it belongs to, when a spanning header says so.

    A table reporting two studies side by side keeps a span row above the detail
    row:
        ['', '18-Week Study', '24-Week Study']                  <- 2 groups
        ['', 'JANUVIA', 'Placebo', 'JANUVIA', 'Placebo']        <- 4 columns
    The colspan is gone after flattening, but 4 columns over 2 groups divides
    exactly, so column i belongs to group i // 2. The division must be exact and
    every group must name a duration, otherwise nothing is returned and the
    candidate goes to review rather than being guessed.
    """
    for row in header_rows:
        groups = [c.strip() for c in row[1:] if c.strip()]
        if len(groups) < 2 or len(groups) >= width - 1:
            continue
        if not all(WEEKS.search(g) for g in groups):
            continue
        cols = width - 1
        if cols % len(groups):
            continue
        per = cols // len(groups)
        return {i: groups[(i - 1) // per] for i in range(1, width)}
    return {}


def arm_labels(header_rows, width):
    """Column index -> its heading, only when the mapping is unambiguous.

    A header row of the same width as the data row maps one-to-one. When the
    table stacks two studies under spanning headers (e.g. "18-Week Study" /
    "24-Week Study"), the flattened rows no longer line up and the colspan that
    carried the mapping is gone, so this returns nothing and the candidate goes
    to review rather than being guessed.
    """
    for row in header_rows:
        if len(row) == width and any(c.strip() for c in row[1:]):
            return {i: row[i].strip() for i in range(1, width)}
        # Some labels omit the leading label cell in the column-heading row
        # (linagliptin: ['Linagliptin 5 mg', 'Placebo', 'Linagliptin 5 mg',
        # 'Placebo'] over a 5-cell data row), so the headings line up with
        # columns 1..width-1 instead.
        if len(row) == width - 1 and all(c.strip() for c in row):
            return {i + 1: row[i].strip() for i in range(width - 1)}
    return {}


def row_values(cells):
    """Values in a flattened row, with the cell each came from."""
    found = []
    for i, c in enumerate(cells[1:], start=1):
        # The value is the number the cell LEADS with. What follows is the
        # confidence interval and the p-value, e.g.
        #   "-1.6 (-2.2, -1.0)" -> -1.6, and
        #   "-1.0p <=0.05 vs. placebo (-1.6, -0.4)" -> -1.0.
        # Reading every number in the cell made pioglitazone's CI bound (2.2)
        # look like its A1c fall.
        m = re.match(r"\s*([-−–]?\d+(?:\.\d+)?)", c)
        if not m:
            continue
        found.append({"value": float(m.group(1).replace("−", "-").replace("–", "-")),
                      "cell_index": i, "cell": c[:120]})
    return found


def classify(drug_id, label):
    """Every A1c-versus-placebo candidate in this label, with its quote."""
    out, seen = [], set()
    for sec in sections(label):
        stitle = sec.get("title", "")
        for tb in sec.get("tables") or []:
            cap = tb.get("caption", "")
            # Key on the table's CONTENT, not its shape. (caption, row count)
            # collapses to the row count alone when the caption is empty, which
            # 27% of these tables are, so two different tables of equal length
            # collided and the second was dropped before the placebo filter below
            # ever saw it. Measured on the current harvest: 68 such drops, 27 of
            # them tables carrying a placebo reference, and NOT ONE true
            # duplicate -- sections() returns either the children or the parent,
            # never both, so the repetition this guard was written for does not
            # occur in what it guards. Comparing the rows themselves keeps the
            # guard honest if a future harvest does repeat a table, and drops
            # nothing that differs.
            key = (cap, tuple(tuple(r) for r in (tb.get("rows") or [])))
            if key in seen:
                continue
            seen.add(key)
            if not PLACEBO.search(f"{cap} {stitle}") and not any(
                    PLACEBO.search(" ".join(r)) for r in tb.get("rows") or []):
                continue
            # A duration stated anywhere in the table applies to the table: several
            # labels put it in a row label ("Change at Week 26") rather than the
            # caption, and not always in the row holding the values. The section
            # prose is NOT used -- it covers many trials at once, so it would tie
            # a table to a duration that belongs to a different study.
            row_labels = " ".join(r[0] for r in (tb.get("rows") or []) if r)
            weeks = durations(cap, stitle, row_labels)
            header = [r for r in (tb.get("rows") or [])[:3]]
            arm = arm_type(stitle, cap, header, drug_id)
            block = None
            baseline = {}   # cell index -> that arm's baseline A1c
            for cells in tb.get("rows") or []:
                if not cells:
                    continue
                head = cells[0]
                hm = PARAM_HEADING.match(head)
                if hm:
                    # A heading row names the block; a row like "HbA1c (%)" has
                    # no values of its own.
                    block = hm.group(1).lower()
                    if not VALUE.search(" ".join(cells[1:])):
                        continue
                # Baseline A1c per arm, captured BEFORE the difference-row test
                # (that test skips every other row, this one included). Kept so
                # the trials behind a ranked set stay auditable: they are
                # separate trials, and ranking them together assumes their
                # baselines are close (D8, 2026-12-23).
                if re.match(r"\s*baseline", head, re.I):
                    baseline = {v["cell_index"]: v["value"] for v in row_values(cells)}
                    continue
                is_diff = DIFF_ROW.search(head)
                is_change = CHANGE_ROW.search(head)
                if not (is_diff or is_change):
                    continue
                # Only rows inside the A1c block count. With no block heading at
                # all, fall back to the row's own text (some labels write
                # "Hemoglobin A1c (%) Baseline Change at week 26" in one cell).
                in_a1c = (block is not None and A1C_ROW.search(block)) or \
                         (block is None and A1C_ROW.search(head))
                if not in_a1c:
                    continue
                vals = row_values(cells)
                if not vals:
                    continue
                # Each value's own column heading carries the dose, so a
                # multi-dose table is several arms rather than an ambiguity.
                cols = arm_labels(header, len(cells))
                row_weeks = durations(head)
                groups = study_groups(header, len(cells))
                for v in vals:
                    v["arm_label"] = cols.get(v["cell_index"], "")
                    v["is_placebo_column"] = bool(PLACEBO.search(v["arm_label"]))
                    v["baseline_a1c"] = baseline.get(v["cell_index"])
                    v["study"] = groups.get(v["cell_index"], "")
                    v["study_weeks"] = durations(v["study"]) if v["study"] else []
                out.append({
                    "drug": drug_id,
                    "arm": arm,
                    "measure": "placebo_adjusted" if is_diff else "change_from_baseline",
                    "weeks": sorted(set(weeks + row_weeks)),
                    "weeks_from_row": row_weeks,
                    "columns_mapped": bool(cols),
                    "candidates": vals,
                    "table_caption": cap[:300],
                    "header_rows": [[c[:60] for c in r] for r in header],
                    "quote_row": [c[:200] for c in cells],
                    "section": stitle,
                    "setid": label["setid"],
                    "label_title": label.get("search_title", "")[:140],
                    "effective": label.get("effective"),
                    "repackager": label.get("repackager", False),
                })
    return out


def decide(cands):
    """Per drug: the qualifying monotherapy arms, or everything for review.

    An arm qualifies when it is the contract measure (placebo-adjusted),
    monotherapy, at one duration inside 24-26 weeks, and its column is mapped to
    a heading so the value's dose is known. D2 does not say which dose to use
    when a label reports several, so every qualifying dose arm is proposed and
    the dose rule is left to the user (decision D5, below).
    """
    good = []
    for c in cands:
        if c["measure"] != "placebo_adjusted" or c["arm"] != "monotherapy":
            continue
        weeks = [w for w in c["weeks"] if HORIZON[0] <= w <= HORIZON[1]]
        if not weeks or not c["columns_mapped"]:
            continue
        arms = [v for v in c["candidates"] if not v["is_placebo_column"]]
        spanned = [v for v in arms if v["study_weeks"]]
        if spanned:
            # A spanning header states each column's own duration, so it wins
            # over the table-level scan: "18- and 24-Week" in a caption does not
            # even parse as two durations, and without this the 18-week column
            # was kept as an arm of a table that looked single-duration.
            arms = [v for v in spanned
                    if all(HORIZON[0] <= w <= HORIZON[1] for w in v["study_weeks"])]
            if not arms:
                continue
            weeks = sorted({w for v in arms for w in v["study_weeks"]})
            if len(weeks) != 1:
                continue
        elif len(c["weeks"]) != 1:
            # Several durations and no header to tell the columns apart: the
            # mapping is unrecoverable, so this goes to review rather than a guess.
            continue
        if not arms:
            continue
        good.append((c, weeks[0], arms))
    if not good:
        # A duration that IS known and sits outside the horizon is the contract
        # doing its job, not an open question. Reported separately so the two
        # are never confused: one is answered, the other is not.
        mono = [c for c in cands
                if c["measure"] == "placebo_adjusted" and c["arm"] == "monotherapy"]
        known = [c for c in mono if c["weeks"]]
        if mono and known and all(
                all(w < HORIZON[0] or w > HORIZON[1] for w in c["weeks"]) for c in known):
            return None, {"excluded_by_contract": True,
                          "rule": "contract_mismatch:horizon_weeks",
                          "weeks_in_label": sorted({w for c in known for w in c["weeks"]}),
                          "horizon": list(HORIZON), "candidates": known}
        return None, cands
    # One table is the monotherapy pivotal result; more than one means a choice
    # that is not ours to make.
    if len(good) > 1:
        return None, cands
    c, week, arms = good[0]
    out = dict(c)
    out["status"] = "proposed"
    out["horizon_weeks"] = week
    out["arms"] = [{"dose": a["arm_label"], "value": abs(a["value"]),
                    "baseline_a1c": a.get("baseline_a1c"),
                    "sign_in_label": "negative" if a["value"] < 0 else "positive",
                    "quote_cell": a["cell"]} for a in arms]
    out["proposed_value"] = max(a["value"] for a in out["arms"])  # see D5
    out["dose_rule_applied"] = "highest approved dose arm (D5, user 2026-12-23)"
    # Mechanical guard: a proposed number must be readable in the cell it came
    # from, and be a possible A1c fall. Flattening tables loses column alignment
    # quietly, so a value that cannot be found in its own quote is a parse fault,
    # not evidence.
    for a in out["arms"]:
        txt = a["quote_cell"].replace("−", "-").replace("–", "-")
        shown = f"{a['value']:g}"
        if shown not in txt and f"{a['value']:.1f}" not in txt:
            raise AssertionError(f"{out['drug']}: {shown} is not in its quote {txt!r}")
        if not 0.05 <= a["value"] <= 3.5:
            raise AssertionError(f"{out['drug']}: {shown} is not a possible A1c fall")
    return out, []


# --- trial inventory (design 3c) ------------------------------------------
# Compares the placebo-controlled MONOTHERAPY trials a label STATES against the
# ones found above. It only ever adds a review flag: a disagreement moves no
# bucket, and an uncertain count is reported, never guessed. Verdicts are fixed
# in rag-queries/curation/trial-inventory-truth-table.md, hand-read before this
# code existed; 13 of its 14 counts and 12 of its 14 verdicts reproduce here.

WORD2NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
# A heading that ENDS the monotherapy passage.
NEXT_HEAD = re.compile(
    # Heading-shaped only: the word must be capitalised AND introduce a heading,
    # not merely appear. Matching any mention cut rosiglitazone's window at "a
    # concurrent reduction in insulin", 120 characters past its own heading and
    # long before the sentence that states its trial count. Words that read as
    # ordinary prose (Insulin, Cardiovascular, Renal) are deliberately absent.
    r"(?:Add-?on|Combination|Initial Combination|Active-Controlled|Pediatric)"
    r"(?=\s+(?:Therapy|Use|Combination|with|to)\b|\s+[A-Z])")
# A run-in heading: "14.1 MonotherapyIn clinical studies..." has no boundary after
# the heading word, so \bMonotherapy\b misses it -- rosiglitazone's whole passage.
MONO_HEAD = re.compile(r"Monotherapy(?=[A-Z\s]|$)")
SECNUM = re.compile(r"\b\d{1,2}\.\d{1,2}\b")
# Flattened table content living in the section's text field. The caption and every
# row arrive as one long string, so a "count" read from it is a table number or an
# arm's N, not a trial count: "Table 5 Results ... JARDIANCE10 mgN=224" yielded 5.
TABLEY = re.compile(r"\bTable\s*\d")
NEQ = re.compile(r"\bN\s*=", re.I)
NUMS = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
# How labels actually report an inventory of trials.
REPORTING_VERB = re.compile(r"\b(participated|were conducted|was conducted|was carried out|"
                            r"were carried out|were randomi[sz]ed|was evaluated|were evaluated|"
                            r"have been|has been|were treated|was used|were used|received)\b", re.I)
# A number that could be a COUNT: not a duration, dose, percentage or population.
COUNTISH = re.compile(r"(?<![\d.])\d{1,2}\b(?!\s*(?:-\s*)?(?:week|mg|mcg|%|patient|year|month|hour))")
TRIAL_N = re.compile(
    # The count, then descriptors, then the trial noun. "mid" may hold no digit, so
    # a number cannot reach across an intervening figure to claim a distant noun --
    # the "1" of "14.1" did exactly that and made pioglitazone's "Three" unreachable,
    # because finditer does not overlap.
    r"(?<![\d.])(?<!type )\b(?:(?P<art>an?)|"
    r"(?P<word>one|two|three|four|five|six|seven|eight|nine|ten)|"
    r"(?P<dig>\d{1,2})(?!\s*(?:-\s*)?(?:week|mg|mcg|%|patient|year|month|hour)))\b"
    r"(?P<mid>[^.;]{0,70}?)\b(?P<noun>trials?|studies|study)\b", re.I)
PLACEBO_CTRL = re.compile(r"placebo[- ]controlled", re.I)
SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


def mono_windows(sections):
    """Text windows that describe MONOTHERAPY, so programme counts are excluded."""
    out = []
    for sec in sections:
        txt = re.sub(r"\s+", " ", sec.get("text") or "")
        title = sec.get("title", "")
        if re.search(r"monotherap", title, re.I):
            out.append(txt)                      # the whole section is monotherapy
            continue
        for mm in MONO_HEAD.finditer(txt):
            w = txt[mm.start():mm.start() + 3000]
            nx = NEXT_HEAD.search(w, 12)
            out.append(w[:nx.start()] if nx else w)
    return out


def stated(sections):
    """How many placebo-controlled MONOTHERAPY trials the prose says exist.

    None means the prose does not say -- never 1, never agreement.
    """
    for w in mono_windows(sections):
        for s in SPLIT.split(w):
            # Prose only. Flattened table content is not a statement about trials.
            # Prose only. Flattened table content is not a statement about trials:
            # its caption and every row arrive as one string, so "Table 5 Results ...
            # JARDIANCE10 mgN=224" offered 5 as a trial count. But a single "(n =
            # 1,401)" is ordinary prose -- rosiglitazone's real sentence carries one
            # -- so the test is a table NUMBER, several arm Ns, or a wall of figures.
            # Measured: exenatide's genuine prose carries 8 figures and three
            # "(n=77)" arm sizes, while a flattened table sample carries 5 and none,
            # so numeric density discriminates the wrong way round. A table NUMBER is
            # the signal that holds.
            if (TABLEY.search(s) or not PLACEBO_CTRL.search(s)
                    or not REPORTING_VERB.search(s)):
                continue
            s_clean = SECNUM.sub(" ", s)
            mm = None
            for cand in TRIAL_N.finditer(s_clean):
                # The count must reach its noun without stepping over another count:
                # the "1" of "14.1" claimed a distant "trials" that way, leaving
                # pioglitazone's "Three" unmatched, since finditer does not overlap.
                mid = cand.group("mid") or ""
                if COUNTISH.search(mid):
                    continue
                # The count must be attached to the placebo-controlled phrase itself.
                # Without this, rosiglitazone's "treated with AVANDIA as monotherapy
                # in 6 double-blind studies, which included two 26-week
                # placebo-controlled studies" yields 6 -- its whole monotherapy
                # programme -- instead of the 2 the contract cares about.
                if not PLACEBO_CTRL.search(mid):
                    continue
                mm = cand
                break
            if not mm:
                continue
            n = 1 if mm.group("art") else (WORD2NUM[mm.group("word").lower()]
                                           if mm.group("word") else int(mm.group("dig")))
            if 1 <= n <= 10:
                # The FIRST qualifying prose sentence in document order, not the
                # largest: taking a maximum let any noisy match win.
                return n, s.strip()[:300]
    return None, None


def _identifiable(c):
    """Can this table be told apart from another in the same section?"""
    cap = c.get("table_caption") or ""
    hdr = " ".join(x for r in (c.get("header_rows") or []) for x in r)
    return bool(re.search(r"Table\s*\d+", cap + " " + hdr)
                or re.search(r"\d{1,3}\s*-?\s*Week\s+Stud", cap + " " + hdr, re.I)
                or len(cap.strip()) > 25)


# A trial in a special population is not a monotherapy trial, however the column
# headings read. arm_type() calls saxagliptin's "Table 13: A1C at Week 12 in a
# Placebo-Controlled Trial of Saxagliptin in Patients with Renal Impairment"
# monotherapy, and dapagliflozin's renal table likewise; each then looks like a
# second monotherapy study and hides a real disagreement behind a false agreement.
POPULATION = re.compile(r"renal impairment|hepatic impairment|\bESRD\b|end[- ]stage renal|"
                        r"pediatric|paediatric|adolescent|moderate to severe renal", re.I)


def excluded_population(section_title, caption=None):
    """The section title and the table's OWN caption -- never a section's full text.

    A whole section's text excludes everything, since most sections mention a
    special population somewhere; measured, it dropped found to 0 for all 14 drugs.
    A caption is as narrow as a title and names its own table's population, so it
    is safe where free text is not.

    Reading the caption is what catches dapagliflozin. Saxagliptin's renal table is
    excluded by its section title, "14.2 Renal Impairment"; dapagliflozin's sits in
    "14.1 Glycemic Control in Adults" and is named only by its caption, "Table 13:
    ... and Renal Impairment (eGFR 45 to less than 60 mL/min)". I recorded that as
    needing 3b's caption recovery. It does not: on the NDA holder's own label that
    caption is PRESENT AND COMPLETE, and the title-only test counted a renal trial
    as monotherapy anyway -- 2 found against 2 stated, a FALSE AGREE that cancels
    the drug's flag. 3b would have handed arm_type() a caption it already had.
    """
    return bool(POPULATION.search(section_title or "")
                or (caption and POPULATION.search(caption)))


def found(cands, context=None):
    """Distinct monotherapy STUDIES with a table, at ANY duration.

    Counted per study, not per candidate row: a table whose non-placebo arm label
    repeats is reporting several studies side by side as columns (sitagliptin's
    18- and 24-week studies sit in one table that way), so it counts once per
    repeat. Deliberately before the horizon filter and before contract_ok.
    """
    mono = [c for c in cands if c["arm"] == "monotherapy"]
    tables, ident = {}, True
    for c in mono:
        if excluded_population(c.get("section", ""), c.get("table_caption", "")):
            continue
        key = (c.get("table_caption", ""),
               tuple(tuple(r) for r in (c.get("header_rows") or [])))
        labels = [a["arm_label"] for a in c["candidates"]
                  if a["arm_label"].strip()
                  and not re.match(r"\s*placebo", a["arm_label"], re.I)]
        # Blank labels are a failed header parse, not a repeated arm. Counting them
        # as repeats made tirzepatide's single Table 4 -- whose three arm labels all
        # came back empty -- look like three monotherapy studies.
        n = max(Counter(labels).values()) if labels else 1
        tables[key] = max(tables.get(key, 0), n)
        if not _identifiable(c):
            ident = False
    return sum(tables.values()), len(tables), ident


def verdict(n_stated, n_found, identifiable):
    if n_stated is None:
        # Nothing stated and nothing found is not a flag: most of these 26 labels
        # carry no monotherapy A1c section at all, and calling each one "unknown"
        # buries the five that matter under sixteen that do not.
        return "no_claim" if n_found == 0 else "unknown"
    if n_stated != n_found:
        return "disagree"
    if not identifiable:
        # counts match, but the tables cannot be told apart, so the match is not
        # evidence. Never report agreement we cannot see.
        return "unknown"
    return "agree"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(DEFAULT_RAW))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    raw = json.load(open(args.raw, encoding="utf-8"))
    drugs = json.load(open(ROOT / "api" / "drugs.json", encoding="utf-8"))["drugs"]
    stored = {d["id"]: (d.get("l4_clinical") or {}).get("a1c_efficacy")
              for d in drugs if d["class"] == "Diabetes"}

    proposals, review, gaps = {}, {}, dict(raw.get("no_us_label") or {})
    excluded = {}
    inventory = {}
    for drug_id, rec in raw["drugs"].items():
        label = pick_label(rec)
        if label is None:
            gaps[drug_id] = "no usable DailyMed label found"
            continue
        cands = classify(drug_id, label)
        n_stated, stated_quote = stated(sections(label))
        n_found, n_tables, identifiable = found(cands)
        inventory[drug_id] = {
            "monotherapy_trials_stated": n_stated,
            "monotherapy_studies_found": n_found,
            "tables_contributing": n_tables,
            "tables_identifiable": identifiable,
            "verdict": verdict(n_stated, n_found, identifiable),
            "stated_quote": stated_quote,
            "setid": label["setid"],
        }
        if not cands:
            gaps[drug_id] = f"no A1c-vs-placebo row in section 14 ({label['setid']})"
            continue
        mono = [c for c in cands
                if c["measure"] == "placebo_adjusted" and c["arm"] == "monotherapy"]
        if not mono:
            # Every A1c-vs-placebo table in this label is an add-on trial, so the
            # label states no monotherapy value at all. That is a gap in the
            # source, not something a reviewer can resolve from these tables.
            gaps[drug_id] = (f"no monotherapy placebo-adjusted A1c table in section 14 "
                             f"({label['setid']}); only add-on trials")
            continue
        good, rest = decide(cands)
        if good:
            good["stored_value"] = (stored.get(drug_id) or {}).get("value")
            proposals[drug_id] = good
        elif isinstance(rest, dict) and rest.get("excluded_by_contract"):
            excluded[drug_id] = dict(rest,
                                     stored_value=(stored.get(drug_id) or {}).get("value"))
        else:
            review[drug_id] = {"stored_value": (stored.get(drug_id) or {}).get("value"),
                               "candidates": rest}

    doc = {
        "generated_from": pathlib.Path(args.raw).name,
        "contract_d2": raw.get("contract_d2"),
        "status": "PROPOSED — no data file is changed by this script",
        "horizon_weeks": list(HORIZON),
        "horizon_decision": "D6 (user, 2026-12-23): keep 24-26 weeks strict; a drug whose "
                            "only monotherapy trial is longer is excluded, not rescaled",
        "counts": {"proposed": len(proposals), "excluded_by_contract": len(excluded),
                   "needs_review": len(review), "gaps": len(gaps)},
        "proposed": proposals, "excluded_by_contract": excluded,
        "needs_review": review, "gaps": gaps,
        "trial_inventory": inventory,
        "trial_inventory_note": (
            "Design 3c. Review flags only -- no bucket is moved by a verdict here. "
            "stated: placebo-controlled monotherapy trials the label's prose states, "
            "None when it does not say. found: distinct monotherapy studies with a "
            "table, at any duration, counted per study (a table whose non-placebo arm "
            "label repeats is reporting several studies as columns). Verdicts: agree, "
            "disagree, unknown (counts match but the tables cannot be told apart, or a "
            "count could not be read while tables exist), no_claim (nothing stated and "
            "nothing found). Expected verdicts are fixed in "
            "rag-queries/curation/trial-inventory-truth-table.md."),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"proposed {len(proposals)} | excluded by contract {len(excluded)} | "
          f"needs_review {len(review)} | gaps {len(gaps)}")
    for d, c in sorted(proposals.items()):
        print(f"  {d:18}{c['stored_value']!s:>6} -> {c['proposed_value']:<6} "
              f"{c['horizon_weeks']}wk  {len(c['arms'])} arm(s)  "
              f"{(c['table_caption'] or c['section'])[:52]}")
    for d, c in sorted(excluded.items()):
        print(f"  EXCL   {d}: label reports {c['weeks_in_label']} weeks, horizon {HORIZON}")
    for d in sorted(review):
        print(f"  REVIEW {d} ({len(review[d]['candidates'])} candidates)")
    for d, why in sorted(gaps.items()):
        print(f"  GAP    {d}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
