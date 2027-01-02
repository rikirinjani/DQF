"""N6b narrow vertical slice — eligibility gate + evidence contract + three-state ranking.

Implements the Astra-reviewed design (rag-queries/curation/n6b-indication-boundary-design.md v2):

  Stage 1 ELIGIBILITY (binary, no scores)
    a) objective match (curated condition_map)
    b) hard contraindication (global rules, evaluated independently of objective)
    c) safety-assessment completeness (unknown != false)
  Stage 2 RANKABILITY (typed evidence contract)
    compatible evidence -> eligible_ranked
    no compatible evidence -> eligible_unranked (null score, never imputed)

Design invariants enforced here:
  - no neutral-score imputation (missing evidence is not a number)
  - no cross-endpoint fallback (one objective, one evidence contract)
  - unknown safety facts withhold ranking, never silently pass
  - every drug has an explicit disposition (mapped or unsupported_in_v1)

This module is data-driven: conditions.json / condition_map.json / evidence.json.
"""
import json
from pathlib import Path

_DIR = Path(__file__).resolve().parent


class MissingGateData(RuntimeError):
    """A data file the eligibility gate needs is absent or has no usable content.

    Fail closed. The previous `_load` returned {} for a missing file, so an
    incomplete checkout or a half-written deploy left CONDITION_MAP empty: every
    drug then mapped to no objective and the gate silently passed on empty data
    instead of refusing to run (found 2026-12-23 when api/condition_map.json was
    not copied to the Mac mini and test_indication_gate degraded to 24/36 rather
    than failing). A gate that cannot see its own rules must not answer at all.
    """


def _load(name, require_keys=()):
    p = _DIR / name
    if not p.exists():
        raise MissingGateData(f"{name} not found at {p} — the eligibility gate cannot run without it")
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise MissingGateData(f"{name}: expected a JSON object, got {type(data).__name__}")
    # A file that exists but lacks its top-level section fails the same way a
    # missing file used to, so the shape is checked here too.
    for key in require_keys:
        if not data.get(key):
            raise MissingGateData(f"{name}: required section {key!r} is missing or empty")
    return data


REGISTRY = _load("conditions.json", ("objectives",))
CONDITION_MAP = _load("condition_map.json", ("map", "unsupported_in_v1"))
EVIDENCE = _load("evidence.json", ("evidence",))


# ---------------------------------------------------------------------------
# Hard contraindication rules (global; evaluated independently of objective)
# ---------------------------------------------------------------------------
def _norm_preg(raw):
    """Normalize pregnancy_safety to A..X (mirrors server._norm_preg semantics)."""
    if raw in ("A", "B", "C", "C/D", "D", "X"):
        return raw
    if not isinstance(raw, str):
        return "C"
    low = raw.lower()
    for frag, code in (("contraindicated", "X"), ("avoid", "D"), ("high risk", "D")):
        if frag in low and ("not " + frag) not in low:
            return code
    return "C"


# --- safety-assessment completeness (stage 1c) ------------------------------
# The hard rules below are TOTAL classifiers: every stored value maps to applies
# (True), does not apply (False) or unknown (None), and anything not in the
# vocabulary is unknown. Before this, a missing field became a definite value --
# _norm_preg turned None into "C" and `None == "contraindicated"` was False --
# so neither rule could ever return None and the dispatcher's unknown branch was
# unreachable from shipped data. The invariant at the top of this module was
# therefore documentation only. Adversarial review C2, 2026-12-25.
#
# Membership is EXACT, never substring: "not contraindicated" once matched
# "contraindicated" and imposed a teratogen penalty on drugs whose label denies
# one. Every value in api/drugs.json must appear in one of these sets;
# test_safety_vocabulary_is_total enforces that, so a new string cannot land on
# the unknown default unnoticed.

# Values asserting the assessment was never made. Unknown, not safe.
PREG_UNKNOWN = {
    None,
    "insufficient human data (label)",
    "insufficient data (label)",
    "limited data (label)",
}
# Values carrying a disposition -- a category, a stated restriction or a stated
# caution. A stated restriction is a decision, not an absence, so these keep the
# disposition they had before this change.
PREG_KNOWN = {
    "A", "B", "C", "C/D", "D", "X",
    "avoid - fetal toxicity; discontinue when pregnancy is detected (label)",
    "avoid - may cause fetal harm; discontinue when pregnancy is recognized (label)",
    "avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)",
    "contraindicated in pregnancy (label)",
    "contraindicated (except mechanical heart valves) (label)",
    "caution - obstetric hemorrhage risk (label)",
    "caution - mechanical valve thrombosis risk (label)",
    "use if clearly needed (label)",
    "not recommended (label)",
    "advise of potential fetal harm (label)",
    "caution - discontinue before delivery (label)",
}

HEP_UNKNOWN = {
    None,
    "not studied in (severe) hepatic impairment (label)",
    "no data in severe impairment (label)",
    "not studied (unknown) (label)",
    # Says nothing about SEVERE, only that Child-Pugh B showed no consistent
    # change (dabigatran). Treating silence about severe as "no problem at
    # severe" is the same imputation this module exists to refuse.
    "moderate (Child-Pugh B): no consistent change (label)",
}
HEP_KNOWN = {
    "safe",
    "caution",
    "contraindicated",
    "caution - effect may be increased (label)",
    "severe impairment: not recommended (label)",
    "moderate/severe impairment: not recommended (label)",
    "halve dose in moderate, not recommended in severe impairment (label)",
    "no dosing advice in moderate, not recommended in severe impairment (label)",
    "monitor in mild/moderate, not recommended in severe impairment (label)",
}


# --- stated restrictions (stage 1d) -----------------------------------------
# A label that says "avoid" or "not recommended" states a KNOWN fact, so these
# EXCLUDE rather than withhold: safety_unknown would be a false reason. They are
# separate rules with their own ids, so the audit trail distinguishes "advised
# against" from "contraindicated" -- query-tool.html prints rule ids verbatim.
#
# Before this, _norm_preg mapped "avoid ..." to D and _rule_pregnancy_x excluded
# only on X, so 20 drugs whose label says avoid -- the ACE inhibitors, the ARBs
# and the statins -- were still RANKED for a third-trimester patient while drugs
# whose safety was merely never assessed were withheld. The gate was stricter on
# silence than on a stated prohibition. User decision 2026-12-25: "Yes,
# complete it." Adversarial review C3.
#
# Classified per stored value, NOT through _norm_preg: apixaban's "not
# recommended (label)" normalises to C, so a category test would miss it, and
# literal "D" (lisinopril, losartan) must behave like the "avoid" strings or the
# same class splits on string formatting alone.

PREG_RESTRICTED = {
    "D",
    "avoid - fetal toxicity; discontinue when pregnancy is detected (label)",
    "avoid - may cause fetal harm; discontinue when pregnancy is recognized (label)",
    "avoid - not recommended in pregnancy or in 2nd/3rd trimester (label)",
    "not recommended (label)",
}
# Severe in the third trimester only, mirroring server._compute_safety, which
# penalises C/D by 6 at third_trimester (ductus arteriosus closure) and by 2
# otherwise. The ten drugs carrying C/D -- nine NSAIDs plus metoprolol -- stay
# rankable earlier in pregnancy, exactly as they are now.
# The second value (2026-12-28): the label says stop two to four weeks before delivery.
# There is no weeks-to-delivery input, so the whole third trimester excludes.
PREG_RESTRICTED_THIRD_TRI = {"C/D", "caution - discontinue before delivery (label)"}

HEP_RESTRICTED = {
    "severe impairment: not recommended (label)",
    "moderate/severe impairment: not recommended (label)",
    "halve dose in moderate, not recommended in severe impairment (label)",
    "no dosing advice in moderate, not recommended in severe impairment (label)",
    "monitor in mild/moderate, not recommended in severe impairment (label)",
}
# Values whose label names moderate impairment too. Keyed on the value: widening the
# level guard instead would withhold every HEP_UNKNOWN drug at moderate.
HEP_RESTRICTED_MODERATE = {"moderate/severe impairment: not recommended (label)"}


def _rule_pregnancy_restricted(drug, patient):
    """The label advises against use in pregnancy (distinct from category X)."""
    status = patient.get("pregnancy_status", "not_pregnant")
    if status == "not_pregnant":
        return False
    raw = drug.get("pregnancy_safety")
    if raw in PREG_UNKNOWN or raw not in PREG_KNOWN:
        return None
    if raw in PREG_RESTRICTED:
        # NOTE: "...or in 2nd/3rd trimester" also excludes in the FIRST
        # trimester. That is the conservative reading of a merged string; the
        # four drugs carrying it are spironolactone, canagliflozin,
        # ertugliflozin and rosiglitazone.
        return True
    return raw in PREG_RESTRICTED_THIRD_TRI and status == "third_trimester"


def _rule_hepatic_restricted(drug, patient):
    """The label advises against use at this level of hepatic impairment."""
    level = patient.get("hepatic_function", "normal")
    raw = drug.get("hepatic_safety")
    if level == "moderate":
        return raw in HEP_RESTRICTED_MODERATE
    if level != "severe":
        return False
    if raw in HEP_UNKNOWN or raw not in HEP_KNOWN:
        return None
    return raw in HEP_RESTRICTED


def _rule_pregnancy_x(drug, patient):
    if patient.get("pregnancy_status", "not_pregnant") == "not_pregnant":
        return False
    raw = drug.get("pregnancy_safety")
    if raw in PREG_UNKNOWN or raw not in PREG_KNOWN:
        return None
    return _norm_preg(raw) == "X"


def _rule_hepatic_contraindicated(drug, patient):
    # Severe only: the label contraindications behind hepatic_safety name severe
    # states (acute liver failure, decompensated cirrhosis, active liver disease,
    # severe impairment). Mild/moderate stay penalties in server._compute_safety
    # until an active_liver_disease input exists (design F06, Phase 3).
    if patient.get("hepatic_function", "normal") != "severe":
        return False
    raw = drug.get("hepatic_safety")
    if raw in HEP_UNKNOWN or raw not in HEP_KNOWN:
        return None
    return raw == "contraindicated"


# --- kidney function (user approval 2027-01-02) ------------------------------
# Levels, as stated on the page: mild 60-89, moderate 30-59, severe 15-29 mL/min and
# not on dialysis. Below 15 or dialysis is not covered.
REN_RESTRICTED = {
    "severe impairment: contraindicated (label)",
    "severe impairment: contraindicated (EU product information)",
    "severe impairment: not recommended (label)",
    "advanced renal disease: avoid unless benefit outweighs risk (label)",
    "serum creatinine above 2 mg/dL: not recommended (label)",
    "eGFR below 30: not recommended for lowering glucose (label)",
    "eGFR below 30: contraindicated, starting at 30-45 not recommended (label)",
    "eGFR below 45: not recommended for lowering glucose (label)",
    "eGFR below 45: not recommended (label)",
}
# The limit falls INSIDE the moderate band, so which side the patient is on is unknown.
REN_LIMIT_INSIDE_MODERATE = {v for v in REN_RESTRICTED if "45" in v}
# A creatinine limit: whether it falls inside moderate depends on age and sex, and sex is not
# asked (user approval 2027-01-02, rag-queries/curation/creatinine_limits_APPROVED.md).
REN_LIMIT_MAYBE_MODERATE = {"serum creatinine above 2 mg/dL: not recommended (label)"}
REN_UNKNOWN = {
    None,
    "severe impairment: not established (label)",
    "severe impairment: no advice given (label)",
    "no kidney advice (label)",
    "no US label found",
}
REN_KNOWN = REN_RESTRICTED | {
    "severe impairment: lower dose or dose limit (label)",
    "severe impairment: caution or monitor (label)",
    "severe impairment: blood-level data only, no instruction (label)",
    "no dose adjustment in renal impairment (label)",
}


def _rule_renal_restricted(drug, patient):
    """The label advises against use at this level of kidney function."""
    level = patient.get("renal_function", "normal")
    raw = drug.get("renal_safety")
    if level == "moderate":
        return None if raw in REN_LIMIT_INSIDE_MODERATE | REN_LIMIT_MAYBE_MODERATE else False
    if level != "severe":
        return False
    if raw in REN_UNKNOWN or raw not in REN_KNOWN:
        return None
    return raw in REN_RESTRICTED


def _renal_detail(drug, patient):
    """Why the kidney rule fired, in words a reader can use."""
    raw = drug.get("renal_safety") or "no kidney information stored"
    if patient.get("renal_function") == "moderate":
        verb = "may fall" if raw in REN_LIMIT_MAYBE_MODERATE else "falls"
        return f"limit {verb} inside moderate (30-59): {raw}"
    return raw


# Each rule returns True (applies -> exclude), False (does not apply), or None (unknown).
# An optional "detail" gives the reader the reason in words, next to the rule id.
HARD_RULES = [
    {"id": "pregnancy_x", "applies": _rule_pregnancy_x},
    {"id": "hepatic_contraindicated", "applies": _rule_hepatic_contraindicated},
    {"id": "pregnancy_restricted", "applies": _rule_pregnancy_restricted},
    {"id": "hepatic_restricted", "applies": _rule_hepatic_restricted},
    {"id": "renal_restricted", "applies": _rule_renal_restricted, "detail": _renal_detail},
]


def objective_exists(objective):
    return objective in (REGISTRY.get("objectives") or {})


def objective_contract(objective):
    return (REGISTRY.get("objectives", {}).get(objective, {}) or {}).get("evidence", {})


def mapped_objectives(drug_id):
    return (CONDITION_MAP.get("map", {}).get(drug_id, {}) or {}).get("objectives", []) or []


def is_unsupported(drug_id):
    return drug_id in (CONDITION_MAP.get("unsupported_in_v1") or [])


def hard_gate(drug, patient):
    """Hard contraindication gate, objective-independent (design §5.1).

    Shared by every request path (scoped and legacy) so a contraindication can
    never disappear because of how the drug was queried.

    Returns (state, reasons):
      state: "pass" | "failed" | "unknown"
      reasons: structured {rule, state} dicts — every failed and unknown rule
               is reported (review F21), not just the first.
    """
    reasons = []
    for rule in HARD_RULES:
        try:
            res = rule["applies"](drug, patient)
        except Exception:
            res = None
        if res is False:
            continue
        reason = {"rule": rule["id"], "state": "failed" if res is True else "unknown"}
        if rule.get("detail"):
            reason["detail"] = rule["detail"](drug, patient)
        reasons.append(reason)
    if any(r["state"] == "failed" for r in reasons):
        return "failed", reasons
    if reasons:
        # unknown != false: an unevaluable hard rule withholds ranking
        reasons.append({"rule": "safety_unknown", "state": "unknown"})
        return "unknown", reasons
    return "pass", reasons


def evaluate(drug, objective, patient):
    """Stage 1. Return (state, reasons).

    state: "eligible" | "eligible_unranked" | "excluded"
    reasons: list of {rule, ...} dicts (structured; all evaluated failures returned)
    """
    # (a) objective match
    if objective not in mapped_objectives(drug["id"]):
        return "excluded", [{"rule": "objective_mismatch", "objective": objective}]

    # (b) hard contraindications (global, objective-independent)
    # (c) safety completeness: unknown withholds ranking
    gate, reasons = hard_gate(drug, patient)
    if gate == "failed":
        return "excluded", reasons
    if gate == "unknown":
        return "eligible_unranked", reasons
    return "eligible", reasons


# ---------------------------------------------------------------------------
# Stage 2 — typed evidence contract
# ---------------------------------------------------------------------------
def evidence_for(drug_id, objective):
    return (EVIDENCE.get("evidence", {}).get(drug_id, {}) or {}).get(objective)


CONTRACT_FIELDS = ("unit", "comparator", "horizon_weeks", "population")

# Fields that only some objectives constrain. Checked ONLY when that objective's
# contract defines them -- but once defined, a record missing the field is
# incomplete, not waved through. Adding baseline_a1c to CONTRACT_FIELDS instead
# would make every PPI record incomplete over a diabetes-specific field.
# baseline_a1c: the trial's mean starting A1c (D10, user 2026-12-23). A higher
# baseline mechanically yields a larger fall, so pioglitazone's 10.3% trials are
# not comparable with the 7.8-8.0% trials of the rest.
OPTIONAL_CONTRACT_FIELDS = ("baseline_a1c",)

# Evidence statuses that are never ranked, whatever their fields say.
# legacy_unsourced: P2-0 records with no source. label_sourced_noncomparable: P2-3 PPI
# label values from trials that cannot be compared head to head (user decision B,
# 2026-12-12); unranked until efficacy tiers (P2-4 / D3).
UNRANKABLE_STATUS = {
    "legacy_unsourced": "unsourced_evidence",
    "label_sourced_noncomparable": "noncomparable_evidence",
}


def _norm(s):
    return s.strip().lower() if isinstance(s, str) else s


def _field_matches(field, value, contract):
    """Return True/False, or None if the contract does not define the field."""
    if field == "unit":
        want = contract.get("unit")
        return None if want is None else _norm(value) == _norm(want)
    if field in ("comparator", "population"):
        allowed = contract.get(field + "s")
        if not allowed:
            return None
        return _norm(value) in {_norm(a) for a in allowed}
    if field in ("horizon_weeks", "baseline_a1c"):
        want = contract.get(field)
        if want is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        if isinstance(want, dict):
            return want.get("min", value) <= value <= want.get("max", value)
        return value == want
    return None


def contract_ok(ev, contract):
    """Return (ok, reason). A drug is rankable only if its evidence satisfies the contract.

    Field-by-field against the normalised objective contract (conditions.json):
    unit exact, comparator in comparators, horizon_weeks exact or {min,max},
    population in populations. A field the contract does not define fails
    closed (contract_incomplete:<field>), never a wildcard.
    """
    if not ev:
        return False, "no_compatible_evidence"
    if ev.get("status") in UNRANKABLE_STATUS:
        return False, UNRANKABLE_STATUS[ev["status"]]
    for field in CONTRACT_FIELDS:
        if ev.get(field) is None:
            return False, "incomplete_evidence"
    if ev.get("value") is None:
        return False, "no_compatible_evidence"
    contract = contract or {}
    for field in CONTRACT_FIELDS:
        m = _field_matches(field, ev[field], contract)
        if m is None:
            return False, "contract_incomplete:" + field
        if not m:
            return False, "contract_mismatch:" + field
    for field in OPTIONAL_CONTRACT_FIELDS:
        if contract.get(field) is None:
            continue                      # this objective does not constrain it
        if ev.get(field) is None:
            return False, "incomplete_evidence:" + field
        if not _field_matches(field, ev[field], contract):
            return False, "contract_mismatch:" + field
    # The anchoring rule (methodology/scoring-anchors.md) fails closed: an
    # objective whose anchors do not satisfy it must not publish a score. Checked
    # LAST, so this fires only for a record that would otherwise rank -- a record
    # with a real data problem still reports that problem, which is the more
    # useful answer. Inert today: the PPI records stop at noncomparable_evidence
    # above. This is what gates P2-4, since efficacy tiers are the mechanism that
    # would make those records rankable.
    if contract.get("anchor_provisional"):
        return False, "anchor_provisional"
    return True, None


def renal_mismatch(ev, patient):
    """Why this record's trial does not fit this kidney level, or None.

    Stored per record as not_rankable_at_renal: {level: reason}. The trial used a dose
    the label does not allow at that level, or the drug's own kidney trial found a
    different effect (user approval 2027-01-02). The stored figure itself is unchanged.
    """
    level = patient.get("renal_function", "normal")
    return ((ev or {}).get("not_rankable_at_renal") or {}).get(level)


def transform(ev, contract):
    """Bounded, monotonic transform per contract.transform. Returns None if not applicable."""
    kind = contract.get("transform")
    anchor = contract.get("anchor", {}) or {}
    v = ev.get("value")
    if v is None:
        return None
    if kind == "percent_higher_better":
        best = anchor.get("best", 95)
        worst = anchor.get("worst", 50)
        if best == worst:
            return 5.0
        s = (v - worst) / (best - worst) * 10.0
        return round(max(0.0, min(10.0, s)), 1)
    if kind == "points_higher_better":
        # An absolute difference in the outcome's own units, bigger is better
        # (P2-5: placebo-adjusted A1c fall in percentage points). Same shape as
        # percent_higher_better, but named for what it measures -- an unknown
        # transform silently returns None, so a mis-named one would leave every
        # drug unscored rather than fail.
        best = anchor.get("best")
        worst = anchor.get("worst")
        if best is None or worst is None or best == worst:
            return 5.0
        s = (v - worst) / (best - worst) * 10.0
        return round(max(0.0, min(10.0, s)), 1)
    if kind == "nnt_lower_better":
        best = anchor.get("best", 2)
        worst = anchor.get("worst", 8)
        if best == worst:
            return 5.0
        s = (worst - v) / (worst - best) * 10.0
        return round(max(0.0, min(10.0, s)), 1)
    return None


def assess(drugs, objective, patient):
    """Run both stages over a drug list.

    Returns dict with eligible_ranked / eligible_unranked / excluded and status.
    """
    contract = objective_contract(objective)
    ranked, unranked, excluded = [], [], []
    for drug in drugs:
        state, reasons = evaluate(drug, objective, patient)
        if state == "excluded":
            excluded.append({"id": drug["id"], "name": drug["name"],
                             "class": drug["class"], "reasons": reasons})
            continue
        if state == "eligible_unranked":
            unranked.append({"id": drug["id"], "name": drug["name"],
                             "class": drug["class"], "reasons": reasons})
            continue
        # eligible -> rankability
        ev = evidence_for(drug["id"], objective)
        ok, why = contract_ok(ev, contract)
        if not ok:
            unranked.append({"id": drug["id"], "name": drug["name"], "class": drug["class"],
                             "reasons": [{"rule": why, "state": "unrankable"}]})
            continue
        misfit = renal_mismatch(ev, patient)
        if misfit:
            unranked.append({"id": drug["id"], "name": drug["name"], "class": drug["class"],
                             "reasons": [{"rule": "trial_does_not_fit_kidney_level",
                                          "state": "unrankable", "detail": misfit}]})
            continue
        ranked.append({"drug": drug, "evidence": ev, "efficacy": transform(ev, contract)})

    if ranked:
        status = "ok"
    elif unranked:
        status = "no_rankable"
    else:
        status = "no_eligible"
    return {"eligible_ranked": ranked, "eligible_unranked": unranked,
            "excluded": excluded, "status": status}
