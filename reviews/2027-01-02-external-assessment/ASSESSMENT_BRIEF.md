# DQF: brief for an outside assessor

Snapshot: commit `13b5d68` of github.com/rikirinjani/DQF (2027-01-02). This page describes what the
code does today. `INDEX.md` and `methodology/limitations.md` are older and wrong in places: they
say 2 classes and 9 drugs, and that the framework does not rank. It covers 95 drugs in 10 classes,
and it does rank.

## What it is
A pharmacist-built tool that stores a four-level record per drug (binding, pharmacokinetics, systems
effects, clinical outcomes) and, for one patient profile, returns an ordered list with scores and
warnings. It has never been tested with clinicians or patients. It is a research prototype.

## How a query runs
1. `api/eligibility.py` puts each drug in one of three states: ranked, withheld (safety not known)
   or excluded (a stated restriction applies).
2. `api/server.py` scores ranked drugs 0-10 on efficacy, safety, pharmacokinetics and mechanism,
   and weights them by the chosen priority.
3. Two routes exist. With an `objective`, only drugs with comparable evidence for that outcome are
   ranked. Two objectives exist: A1c lowering, and esophagitis healing (whose records are not
   comparable, so it ranks nothing). Without an objective, the older route ranks by class or across
   all classes.

## Rules the project sets for itself
- A value is sourced (paper, label, named database) or null. Nothing is invented.
- Missing safety information must never count as safe.
- Where a label gives two instructions, the stricter one is meant to win (decided 2027-01-02).

## What the project's own tests do and do not show
- A regression gate runs test suites and a pinned hash of 704 queries. It shows that output did not
  change by accident. It does not show that the output is clinically right.
- The pinned grid covers only the older route, normal and severe liver function, and not-pregnant
  and third trimester.
- The inter-rater study (V3) has an instrument but no results.

## Known and open
- Pregnancy values for 12 drugs are withheld on purpose while their wording is reviewed.
- Olmesartan is stored as "caution" in lactation in this snapshot. A change to "avoid" is approved.
- Scoring weights and anchors are judgement calls, not fitted to outcomes.
