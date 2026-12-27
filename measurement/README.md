# measurement/

One-off probes written to measure things the verification gate **cannot** see. These are
not part of the gate, nothing here is pinned, and nothing here gates a commit. `run_gate2.py`
and `rag-queries/kaggle_gate_verify.py` are the gate; these are instruments.

## Why they exist

The gate's grid is 704 queries over the legacy route: 11 classes x age {30,70} x renal
{normal,severe} x pregnancy {not_pregnant,third_trimester} x lactation {no,yes} x hepatic
{normal,severe}, against two pain/cv pairs. That grid is blind to

- the objective-scoped route, which it never reaches (`scoped_check.py`),
- mild and moderate hepatic impairment (`hep_mildmod.py`),
- first and second trimester (`measure_tri.py`, `measure_tri2.py`, `decompose_tri.py`),
- changes that move no bucket, only scores (`sensitivity.py`, `pending_sensitivity.py`,
  `gate3_full.py` — an extended grid that measures and prints hashes, and re-pins nothing).

So a proposal can be real and still move the pinned grid hash not at all. Several of these
probes exist precisely because five measured changes moved it by zero.

## Running them

Every script here except the patch is **cwd-relative**: run it from the repository root, not
from this folder.

    python measurement/measure_renal50.py

`l1_measure_adapter.py` loads `rag-queries/curation/classify_label_safety.py` by path and
monkeypatches `classify_lactation`; it is the route that reproduced cimetidine's lactation
cell. It reads the gap15 and n6_raw corpora, all of which are tracked.

## outputs/

Measured against `d98bc3a` (and in places earlier states). **A rerun today will not reproduce
them** — `api/drugs.json` has since taken the hepatic apply, the L1 lactation apply, and the
regenerated label-safety proposal. Treat them as dated evidence, not as fixtures, and never as
expected values for a test.

## classify_P4_rewrite_PROPOSED.patch

A **proposed, unapproved** rewrite of the P4 pregnancy rule in the label-safety classifier,
forked from `277962a`. Kept as a patch rather than as a second copy of the classifier, because
a runnable-looking duplicate of a safety classifier is a footgun. See the patch's own header
for what it changes and why. Applying it needs the usual route: PROPOSED, explicit approval,
then a separate apply commit.

## Deliberately not tracked

Left on disk under `tools-unversioned/`, outside git, for the owner to delete:

| file | why |
|---|---|
| `run_gate2.py.prepin-20261227` | pre-pin backup; git holds both states (`de84139` and `49d16f4`) |
| `l1_entrypoint_output_edited.json` | byte-identical (`bd97e05b`) to the committed proposal artifact |
| `l1_entrypoint_output_head.json` | proposals identical to the committed `e0853d11`; differs only in `gate_impact`, which is computed from `api/drugs.json` |
| `classify_patched.py` | superseded by the patch above |

A second copy of a committed artifact is how the staleness this repo just fixed began, so
those two JSON copies stay out on purpose.
