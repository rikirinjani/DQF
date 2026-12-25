"""Negative controls for caption recovery (design 3b) and the decide() population filter.

Design section 5, item 6: "A negative control for each new check, both directions:
that it fires when it should *and* that it does not fire when it should not. The
api_files_dirty bug in 6a3eaea passed the first test and failed the second, and
only the first had been run."

So every check here is asserted twice, once each way. The sections are synthetic
on purpose: a real label cannot be made to hold a case it does not hold, and the
point of a negative control is to construct the case the rule must refuse.
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "classify_a1c", ROOT / "rag-queries" / "curation" / "classify_a1c.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

FAILED = []
_SRC = (ROOT / "rag-queries" / "curation" / "classify_a1c.py").read_text(encoding="utf-8")


def ablate(*pairs):
    """classify_a1c with one rule switched off, to prove the rule is load-bearing.

    A control that passes because it never reached the branch it names is worth
    nothing -- the first version of this file had three of those. So each rule
    below is checked twice: the rule on gives the right answer, and the rule off
    gives a specifically WRONG answer, which is only possible if the control
    actually exercises it.
    """
    if len(pairs) == 1 and isinstance(pairs[0], list):
        pairs = pairs[0]
    src = _SRC
    for find, repl in pairs:
        assert src.count(find) == 1, f"ablation target not unique: {find!r}"
        src = src.replace(find, repl)
    mod = importlib.util.module_from_spec(_spec)
    exec(compile(src, "<ablated>", "exec"), mod.__dict__)
    return mod


ABL_UNIQUE = [('if c and len(c) > 12 and text.count(c) == 1}',
              'if c and len(c) > 12}')]
ABL_MONOTONIC = [('if pos is None or pos <= last:', 'if pos is None:')]
ABL_XREF = [('             if text[h.end():h.end() + 1] != ")"]', '             ]')]
# Rule 4 is implemented twice over: the self-captioned table CLAIMS its heading,
# and it is SKIPPED when captions are emitted. Either half alone prevents the
# regression, so a one-half ablation shows no difference -- measured on the real
# harvest, claim-off and skip-off each still give `proposed 8`, and only with both
# off does pioglitazone return to `proposed 9` -- see a1c-store-audit.md.
ABL_SELFCAP = [('        if ti in self_captioned:\n'
                '            for off in self_captioned[ti]:',
                '        if False:\n'
                '            for off in self_captioned[ti]:'),
               (' or ti in self_captioned:', ':')]


def check(name, got, want):
    ok = got == want
    print(f"  {'ok  ' if ok else 'FAIL'} {name}")
    if not ok:
        print(f"       got  {got!r}")
        print(f"       want {want!r}")
        FAILED.append(name)


def section(text, tables, title="14.1 Glycemic Control"):
    return {"title": title, "text": text, "tables": tables}


def table(rows, caption=""):
    return {"caption": caption, "rows": rows}


# --------------------------------------------------------------- weeks guard
print("WEEKS boundary before the digits")
# FIRES: a footnote glued to a duration must not yield a duration at all.
check("glued n=136 + 24-week yields nothing", C.durations("...n=13624-week trial:"), [])
check("glued is not merely range-rejected", C.durations_rejected("...n=13624-week trial:"), [])
# DOES NOT FIRE: an ordinary duration still parses, both word orders.
check("plain 24-week parses", C.durations("Results at 24-week follow-up"), [24])
check("plain Week 26 parses", C.durations("Results at Week 26"), [26])
check("two durations in one caption", sorted(C.durations("Week 52 and Week 26")), [26, 52])

print("WEEKS plausible range")
# FIRES: past 260 weeks is a parse artifact, and it is reported, not dropped.
check("300 weeks rejected", C.durations("a 300-week study"), [])
check("300 weeks reported as rejected", C.durations_rejected("a 300-week study"), [300])
# DOES NOT FIRE: the real five-year trials sit at 260 and must survive.
check("260 weeks kept", C.durations("a 260-week study"), [260])
check("260 weeks not flagged", C.durations_rejected("a 260-week study"), [])

# ------------------------------------------------------------- caption recovery
print("recover_captions: placement")
GOOD = section(
    "Intro prose. "
    "Table 7: Results at Week 24 in a Placebo-Controlled Trial of Drugium Monotherapy "
    "Efficacy Parameter Drugium 10 mg N=70 Placebo N=75 "
    "HbA1c change from baseline -0.9 -0.2 "
    "Table 8: Results at Week 24 in a Trial of Drugium plus Metformin "
    "Efficacy Parameter Drugium 10 mg + Metformin N=135 Placebo + Metformin N=137 "
    "HbA1c change from baseline -0.8 -0.3 ",
    [table([["Efficacy Parameter", "Drugium 10 mg N=70", "Placebo N=75"],
            ["HbA1c change from baseline", "-0.9", "-0.2"]]),
     table([["Efficacy Parameter", "Drugium 10 mg + Metformin N=135", "Placebo + Metformin N=137"],
            ["HbA1c change from baseline", "-0.8", "-0.3"]])])
got = C.recover_captions(GOOD)
# DOES NOT FIRE (abstain): two well-separated tables each get their own heading,
# and critically the add-on table does NOT inherit the monotherapy heading.
check("two tables recovered", sorted(got), [0, 1])
check("table 0 gets Table 7", got[0][0].startswith("Table 7:"), True)
check("table 1 gets Table 8, not Table 7", got[1][0].startswith("Table 8:"), True)
check("add-on table not called Monotherapy", "Monotherapy" in got[1][0], False)
check("offset is where the heading sits", GOOD["text"][got[0][1]:got[0][1] + 8], "Table 7:")

# FIRES: two tables that are BOTH placed, under ONE heading -> contested -> both
# abstain. The pair/singleton comparison is the point: an earlier version of this
# control used two identical tables, which produced {} because neither could be
# placed at all, so the contested branch never ran and the control proved nothing.
CONTESTED_TEXT = (
    "Table 4: Results at Week 24 of Drugium Monotherapy "
    "Alpha parameter marker one Value HbA1c -0.5 "
    "Beta parameter marker two Value HbA1c -0.6 ")
T_ALPHA = table([["Alpha parameter marker one", "Value"], ["HbA1c", "-0.5"]])
T_BETA = table([["Beta parameter marker two", "Value"], ["HbA1c", "-0.6"]])
# control half 1: ALONE, each table places and recovers -- so placement works here
check("alone, the first table recovers",
      C.recover_captions(section(CONTESTED_TEXT, [T_ALPHA]))[0][0].startswith("Table 4:"), True)
check("alone, the second table recovers",
      C.recover_captions(section(CONTESTED_TEXT, [T_BETA]))[0][0].startswith("Table 4:"), True)
# control half 2: TOGETHER they claim the same heading, so both abstain
check("together they contest the heading and both abstain",
      C.recover_captions(section(CONTESTED_TEXT, [T_ALPHA, T_BETA])), {})

# FIRES: a heading-less section recovers nothing.
check("no heading, no recovery",
      C.recover_captions(section("Just prose with no table heading. Efficacy Parameter X",
                                 [table([["Efficacy Parameter", "X"]])])), {})

print("recover_captions: placements must strictly increase")
# The tables are stored in an order that does NOT match the order their content
# appears in the text, so table 1 would place BEFORE table 0.
OOO = section(
    "Table 7: First Heading For Drugium Monotherapy "
    "Beta parameter marker two Value HbA1c -0.6 "
    "Table 8: Second Heading For Drugium Combination "
    "Alpha parameter marker one Value HbA1c -0.5 ",
    [T_ALPHA, T_BETA])
ooo = C.recover_captions(OOO)
check("out-of-order table abstains", sorted(ooo), [0])
check("the placed one keeps its own heading", ooo[0][0].startswith("Table 8:"), True)
# ABLATION: with the monotonic rule off, the out-of-order table is placed and
# takes Table 7 -- a combination table relabelled with the monotherapy heading.
_ab = ablate(ABL_MONOTONIC)
ab_ooo = _ab.recover_captions(OOO)
check("ablated: monotonic off places both", sorted(ab_ooo), [0, 1])
check("ablated: and the wrong heading is taken",
      ab_ooo[1][0].startswith("Table 7:"), True)

print("recover_captions: anchor cells must be unique in the whole section text")
# The canagliflozin case: a row label that also appears EARLIER in the text, under
# a different heading, because tables_of() stored only one of the tables whose
# content the text holds. The shared label must not be used as an anchor.
SHARED = section(
    "Table 10: Results at Week 26 with Drugium as Monotherapy "
    "Percent achieving HbA1c below seven 41.0 "
    "Table 16: Results at Week 26 of Drugium in Combination with Metformin "
    "Percent achieving HbA1c below seven 58.0 Unique combination row marker 1.23 ",
    [table([["Percent achieving HbA1c below seven", "58.0"],
            ["Unique combination row marker", "1.23"]])])
sh = C.recover_captions(SHARED)
check("shared label is not used; the unique one places it",
      sh[0][0].startswith("Table 16:"), True)
check("and it is NOT called Monotherapy", "Monotherapy" in sh[0][0], False)
# ABLATION: with the uniqueness rule off, min(hits) takes the shared label's FIRST
# occurrence and the combination table is recovered as the monotherapy one.
_ab2 = ablate(ABL_UNIQUE)
ab_sh = _ab2.recover_captions(SHARED)
check("ablated: uniqueness off takes the earlier heading",
      ab_sh[0][0].startswith("Table 10:"), True)
check("ablated: and calls a combination table Monotherapy",
      "Monotherapy" in ab_sh[0][0], True)

print("recover_captions: a 'Table N)' in prose is a cross-reference, not a heading")
# The cross-reference sits BETWEEN the real heading and the table content, so it is
# the nearest preceding match. Only rejecting it leaves the real heading in play.
XREF = section(
    "Table 10: Results at Week 24 of Drugium Monotherapy "
    "Efficacy data for all doses are summarised below (see Table 9). "
    "Alpha parameter marker one Value HbA1c -0.7 ",
    [table([["Alpha parameter marker one", "Value"], ["HbA1c", "-0.7"]])])
xr = C.recover_captions(XREF)
check("real heading wins over the cross-reference", xr[0][0].startswith("Table 10:"), True)
check("recovered caption still yields Week 24", C.durations(xr[0][0]), [24])
_ab3 = ablate(ABL_XREF)
ab_xr = _ab3.recover_captions(XREF)
check("ablated: cross-reference becomes the caption",
      ab_xr[0][0].startswith("Table 9)"), True)
check("ablated: and the week is lost", _ab3.durations(ab_xr[0][0]), [])

print("recover_captions: a table whose own first row is its caption")
# tables_of() sometimes parses the caption into a cell. Such a table cannot be
# anchored -- its one long cell is the caption, which also appears in the prose --
# so without rule 4 it abstains and the NEXT table claims its heading, shifting the
# whole section by one, which silently drops Table 18 and the drug then proposes 1.6 as though one trial were in scope.
CAP17 = "Table 17. Glycemic Parameters in a 26-Week Placebo-Controlled Monotherapy Trial"
SELFCAP = section(
    CAP17 + " "
    + CAP17 + " Placebo Drugium 45 mg HbA1c -0.2 -1.6 "
    "Table 18. Glycemic Parameters in a 24-Week Placebo-Controlled Monotherapy Trial "
    "Beta parameter marker two Value HbA1c -0.9 ",
    [table([[CAP17], ["Placebo", "Drugium 45 mg"], ["HbA1c", "-0.2", "-1.6"]]),
     table([["Beta parameter marker two", "Value"], ["HbA1c", "-0.9"]])])
sc = C.recover_captions(SELFCAP)
check("self-captioned table is not given a caption", 0 in sc, False)
check("the next table keeps its OWN heading", sc[1][0].startswith("Table 18."), True)
check("and is not given the 26-week heading", "26-Week" in sc[1][0], False)
# No ablation here, and the reason is worth stating: a synthetic cannot show what
# rule 4 prevents. A self-captioned table cannot be anchored either way -- its one
# long cell is the caption, which the prose repeats -- so with the rule off it
# still abstains, and the harm only appears in a section whose OTHER tables then
# shift onto its heading. That geometry is pioglitazone's, and reproducing it by
# hand produced a section that behaved identically with the rule on and off, which
# is no control at all. **Rule 4's control is therefore on the real label, in
# rag-queries/validate_caption_recovery.py**, where the harvest is available: with
# both halves of the rule off, pioglitazone returns to `proposed 9` -- it
# silently drops Table 18 and the drug then proposes 1.6 as though one trial were in scope -- and either half alone prevents it.

print("recover_captions: self-captioned table with its number mentioned twice")
# by_number keeps the FIRST offset for a number. If a prose mention precedes the
# real heading, the self-captioned table must still not hand its real heading to
# a later table.
TWICE = section(
    "Glycemic results are presented in Table 17 and Table 18 below. "
    + CAP17 + " Placebo Drugium 45 mg HbA1c -0.2 -1.6 "
    "Table 18. Glycemic Parameters in a 24-Week Placebo-Controlled Monotherapy Trial "
    "Beta parameter marker two Value HbA1c -0.9 ",
    [table([[CAP17], ["Placebo", "Drugium 45 mg"], ["HbA1c", "-0.2", "-1.6"]]),
     table([["Beta parameter marker two", "Value"], ["HbA1c", "-0.9"]])])
tw = C.recover_captions(TWICE)
check("twice-named: self-captioned table still gets none", 0 in tw, False)
check("twice-named: the next table keeps Table 18",
      tw[1][0].startswith("Table 18.") if 1 in tw else "ABSTAINED", True)
check("twice-named: 24-week table is not read as 26-week",
      "26-Week" in tw[1][0] if 1 in tw else False, False)

print("recover_captions: never overwrites a stored caption")
HAS = section(
    "Table 9: A Heading In The Prose Efficacy Parameter Drugium 5 mg N=12 Placebo N=13 ",
    [table([["Efficacy Parameter", "Drugium 5 mg N=12", "Placebo N=13"]],
           caption="Table 3: The Caption The Label Actually Wrote")])
check("captioned table is left alone", C.recover_captions(HAS), {})

print("terminator: the header PAIR, not one cell")
# FIRES (correct boundary): "Placebo" occurs inside the caption as
# "Placebo-Controlled". A lone-cell terminator truncates there; the pair does not.
TRUNC = section(
    "Table 5: Glycemic Parameters in a 26-Week Placebo-Controlled Monotherapy Trial "
    "Placebo Drugium 30 mg "
    "HbA1c -0.1 -0.9 ",
    [table([["Placebo", "Drugium 30 mg"], ["HbA1c", "-0.1", "-0.9"]])])
rec = C.recover_captions(TRUNC)
check("caption not truncated at Placebo-Controlled",
      rec[0][0], "Table 5: Glycemic Parameters in a 26-Week Placebo-Controlled Monotherapy Trial")
check("recovered caption yields its own week", C.durations(rec[0][0]), [26])

# ------------------------------------------------- decide() population filter
print("decide(): excluded_population")
def cand(caption, section_title="14.1 Glycemic Control in Adults", weeks=(24,)):
    return {"drug": "drugium", "arm": "monotherapy", "measure": "placebo_adjusted",
            "weeks": list(weeks), "weeks_from_row": [], "columns_mapped": True,
            "weeks_rejected": [], "table_caption": "", "caption_recovered": caption,
            "caption_source": "recovered", "caption_offset": 0, "section": section_title,
            "header_rows": [["Efficacy Parameter", "Drugium 10 mg", "Placebo"]],
            "quote_row": ["Difference from placebo", "-0.7", ""], "setid": "x",
            "label_title": "t", "effective": "20260101", "repackager": False,
            "candidates": [{"value": 0.7, "cell": "-0.7", "cell_index": 1,
                            "arm_label": "Drugium 10 mg", "is_placebo_column": False,
                            "baseline_a1c": 8.0, "study": "", "study_weeks": []},
                           {"value": 0.0, "cell": "", "cell_index": 2,
                            "arm_label": "Placebo", "is_placebo_column": True,
                            "baseline_a1c": 8.0, "study": "", "study_weeks": []}]}

MONO_CAP = "Table 7: Results at Week 24 in a Placebo-Controlled Trial of Drugium Monotherapy"
RENAL_CAP = ("Table 13: Results at Week 24 of Placebo-Controlled Trial for Drugium in Adults "
             "with Type 2 Diabetes Mellitus and Renal Impairment (eGFR 45 to less than 60)")

# DOES NOT FIRE: a genuine monotherapy table still qualifies.
good = C.decide([cand(MONO_CAP)])
check("monotherapy table proposes", bool(good and good[0]), True)
# FIRES: the renal table alone proposes nothing.
renal = C.decide([cand(RENAL_CAP)])
check("renal table proposes nothing", bool(renal and renal[0]), False)
# Both together: the renal one must not make the pair "ambiguous" and block the
# real result. This is the dapagliflozin case exactly.
both = C.decide([cand(MONO_CAP), cand(RENAL_CAP)])
check("renal table does not block the real one", bool(both and both[0]), True)
# And a rejected duration fails the candidate to review rather than being used.
bad = C.decide([dict(cand(MONO_CAP), weeks_rejected=[624])])
check("implausible duration sends to review", bool(bad and bad[0]), False)

print()
if FAILED:
    print(f"FAILED {len(FAILED)}: {FAILED}")
    sys.exit(1)
print("all caption-recovery negative controls pass")
