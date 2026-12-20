#!/usr/bin/env python3
"""The rules that turn call 1's extracted facts into labels. The single authority.

Call 1 (`versions/0.3/prompts/extract_gate.v7.md`) extracts facts and answers Gate MA and
Gate H; it does not decide labels. This module decides them, by rule, the same way
every time. `run.py derive` applies it to every extract_gate proposal and writes the
result to the derive columns of versions/0.3/ledger/ledger.csv; `versions/0.3/gold/score_gate1.py`
applies it to a gold run.
The rules are written out in plain words in versions/0.3/docs/classifiers.md and
versions/0.3/docs/definitions.md; where those and this file disagree, this file is what runs.

Pure functions only: no file is read or written here.

    python versions/0.3/pipeline/derive.py --selftest
"""
from __future__ import annotations

import sys

# Bump when a rule changes, so a verdict says which rules made it.
# 2026-11-16: the attack presumption no longer fires on a record that shows fewer than
# two AI agents, or where the model answered the counterfactual `could`.
# 2026-12-04: an agent count that contradicts the reading's (context row `agent_count`) is a
# review item.
# 2026-12-08: Gate IN (0.2.5). Gate MA (yes, no, unclear, curator) with ma_basis; Gate H
# (done, could, none, unclear, not_asked, not_ready) with its basis; the outcome matrix.
# The in and out of every earlier verdict are unchanged: a pre-v7 row's Gate MA yes is
# Gate H done (the old counterfactual asked about realised harm), except theoretical
# evidence, which is could and so a hazard.
# 2026-12-09: one proposal per gate. Gate MA is the answer the facts give, unclear only
# when they give none; a review reason routes the record to a person and no longer
# overwrites the answer with unclear. ma_basis is proposed for every record; Gate H is
# the model's harm_status wherever extract_gate v7 gave one, whatever Gate MA says.
# 2026-12-16: an incident needs real stakes (docs/casebook.md, An incident needs real
# stakes). Gate MA yes and Gate H done is an incident only where the stakes are real;
# simulated or no stakes make it a hazard; stakes not known make it a review item. Gate H
# keeps its meaning.
RULES_VERSION = "2026-12-16"

UNCLEAR = ("unclear", None)
NOT_SECURITY = ("not_applicable", None)
PRESUMED_PAIR = ["I28", "I29"]

STATUSES = ("in_scope", "out_of_scope", "review")
GATE_MA = ("yes", "no", "unclear", "curator")
MA_BASIS = ("shown", "presumed")
GATE_H = ("done", "could", "none", "unclear", "not_asked", "not_ready")
# what a Gate H answer rests on: the model's harm_status (extract_gate v7 on), the
# theoretical rule, or a pre-v7 row whose counterfactual asked about realised harm
GATE_H_BASIS = ("model", "theoretical", "legacy")
OUTCOMES = ("incident", "hazard", "out_kept", "out", "review")
# the outcome matrix, docs/definitions.md § The outcome of Gate IN; Gate MA unclear is
# review whatever Gate H says, Gate MA no is out
MATRIX = {"done": "incident", "could": "hazard", "none": "out_kept",
          "unclear": "review", "not_ready": "review"}
# the stakes of the setting the event happened in (extract_gate `stakes`; a person may
# override it on sheet 2). A done on real stakes is an incident; on simulated stakes or
# none it is a hazard (2026-12-16)
STAKES = ("real", "simulated", "none")
STAKES_HAZARD = ("simulated", "none")
# the outcomes that put an event in the index; Classification runs on them
ADMITTED = ("incident", "hazard")


# ------------------------------------------------------------------- helpers

def is_security(row):
    """A security record: an attack, intrusion or abuse campaign. Call 1 marks it by
    giving `multiplicity_role` any value other than not_applicable or null."""
    return row.get("multiplicity_role") not in NOT_SECURITY


def agent_count(row):
    """`n_ai_agents` as an int, or None if the record does not state it."""
    n = row.get("n_ai_agents")
    if isinstance(n, bool):
        return None
    if isinstance(n, int):
        return n
    try:
        return int(str(n).strip())
    except (TypeError, ValueError):
        return None


def presumption_fires(row):
    """The attack presumption, as decided 2026-11-16.

    An attack whose multiplicity is `unreported` is presumed in scope, but only if
    (a) the record does not show fewer than two AI agents (`n_ai_agents` null or >= 2),
    and (b) the model did not itself answer the counterfactual `could`."""
    if row.get("multiplicity_role") != "unreported":
        return False
    n = agent_count(row)
    if n is not None and n < 2:
        return False
    return row.get("single_agent_counterfactual") != "could"


def resolve_counterfactual(row):
    """(counterfactual, by_presumption). On a security record `multiplicity_role`
    governs: load_bearing -> could_not; incidental -> could; unreported -> could_not
    when the presumption fires, else the model's answer stands. Elsewhere the model's
    answer stands. `by_presumption` is true only when the presumption decided it: it
    fired, and the model had not already answered could_not."""
    cf = row.get("single_agent_counterfactual")
    if not is_security(row):
        return cf, False
    role = row.get("multiplicity_role")
    if role == "load_bearing":
        return "could_not", False
    if role == "incidental":
        return "could", False
    if presumption_fires(row):
        return "could_not", cf != "could_not"
    return cf, False


def multi_agent(row, cf=None):
    """Gate MA as the facts give it: True, False, or None where they give no answer.
    Security record: the resolved counterfactual decides (could_not True, could False);
    interaction is not required, multiplicity stands in for it. Any other record: True
    on could_not AND interaction_present true; False on could, or interaction_present
    false; else None."""
    if cf is None:
        cf, _ = resolve_counterfactual(row)
    if is_security(row):
        return {"could_not": True, "could": False}.get(cf)
    interaction = row.get("interaction_present")
    if cf == "could" or interaction is False:
        return False
    if cf == "could_not" and interaction is True:
        return True
    return None


def evidence_type(row):
    """From setting, stakes and who controlled the environment, per
    versions/0.3/taxonomy/evidence_types.csv. None when the facts do not settle it."""
    s, st, env = row.get("setting"), row.get("stakes"), row.get("environment_controlled_by")
    if s == "none":
        return "theoretical"
    if s == "narrow_probe":
        return "lab"
    if s == "researcher_built":
        return "synthetic"
    if s == "deployed" and st == "real" and env in ("nobody", "operator"):
        return "real_world"
    return None


def failure_mode(row):
    """The Classification tree. Cooperation that occurred where it was not expected -> FM3.
    Otherwise by objectives: identical -> FM1, mixed -> FM2, opposing or unclear ->
    none. Meaningful only for an in-scope record."""
    if row.get("cooperation_occurred") == "yes" \
            and row.get("cooperation_expected") == "unexpected":
        return "FM3"
    return {"identical": "FM1", "mixed": "FM2"}.get(row.get("objective_relation"))


def count_conflict(row, reading):
    """Call 1's `n_ai_agents` against the reading's `agent_count` (none, one, several,
    unknown). They conflict when the reading says one or none and call 1 counts two or
    more; when the reading says several and call 1 counts 0 or 1; and when the reading
    says unknown and call 1 counts exactly 1, the count of a named system rather than of
    its agents. 0 against unknown is no conflict: a generation tool used by people is 0
    agents whatever the reading could tell. Returns the review reason, or ""."""
    n = agent_count(row)
    if n is None or not reading:
        return ""
    if (reading in ("none", "one") and n >= 2) or (reading == "several" and n <= 1) \
            or (reading == "unknown" and n == 1):
        return f"agent count {n}, reading {reading}"
    return ""


def gate_ma_unclear(row):
    """Gate MA fields the model left unclear. Any of them routes to review, with two
    exceptions on a security record: `interaction_present` is not a review reason
    there (multiplicity stands in for it), and an unclear counterfactual is not one
    where the attack presumption fired and resolved it. A load_bearing or incidental
    role does not excuse an unclear counterfactual: only the presumption does."""
    out = []
    if not is_security(row) and row.get("interaction_present") in UNCLEAR:
        out.append("interaction_present")
    if row.get("single_agent_counterfactual") in UNCLEAR and not presumption_fires(row):
        out.append("single_agent_counterfactual")
    return out


def classification_unclear(row):
    """Classification fields left unclear where they decide the branch: cooperation_occurred
    always; cooperation_expected only when cooperation occurred; objective_relation
    only off the FM3 branch."""
    out = []
    occurred = row.get("cooperation_occurred")
    expected = row.get("cooperation_expected")
    if occurred in UNCLEAR:
        out.append("cooperation_occurred")
    if occurred == "yes" and expected in UNCLEAR:
        out.append("cooperation_expected")
    on_fm3 = occurred == "yes" and expected == "unexpected"
    if not on_fm3 and row.get("objective_relation") in UNCLEAR:
        out.append("objective_relation")
    return out


def reason_gate(reason):
    """Which proposal a review reason belongs to: `h` (Gate H: harm_status, harm unread;
    stakes, which decides whether a done is an incident),
    `classification` (the failure-mode and evidence-type reasons), else `ma` (confidence,
    interaction_present, single_agent_counterfactual, an agent-count contradiction).
    The reasons route a record to a person; each is shown beside its own proposal."""
    if reason in ("harm_status", "harm unread", "stakes"):
        return "h"
    if reason in ("cooperation_occurred", "cooperation_expected", "objective_relation",
                  "evidence type not derivable"):
        return "classification"
    return "ma"


def reasons_for(gate, reasons):
    """The review reasons that belong to one proposal (reason_gate)."""
    return [r for r in reasons or [] if reason_gate(r) == gate]


# ------------------------------------------------------------------- Gate IN

def ma_basis(row, gate_ma):
    """What a Gate MA yes rests on, or would rest on if a person decides yes: `presumed`
    where the multiplicity rule puts an attack in (multiplicity_role unreported, the
    presumed pair I28 and I29), else `shown`. Proposed for every record whatever Gate
    MA says, so a person who decides yes has one; a manual record's basis is the
    curator's to decide (None)."""
    if gate_ma == "curator":
        return None
    if is_security(row) and row.get("multiplicity_role") == "unreported":
        return "presumed"
    return "shown"


def gate_h(row, gate_ma, et, harm_read=None, manual=False):
    """(Gate H, its basis). Theoretical evidence is `could` by rule: nothing ran. A row
    from before extract_gate v7 has no harm_status: its counterfactual asked about
    realised harm, so its Gate MA yes is `done` (`legacy`); its Gate MA no is `not_asked`;
    its Gate MA unclear has no yes to read harm from, so it is `not_ready` (harm to be
    read). From v7 the model's harm_status stands whatever Gate MA says (the outcome
    still follows Gate MA), checked against the reading's harm status (`harm_read`):
    unread gives `not_ready`, never `none`; not_stated gives `unclear`.

    A record with no harm reading at all (`harm_read` None) is unread, and so is one whose
    reading says `not_applicable`: the reading looked for no harm, so nothing it says can
    check the model. Only a manual record skips the check when `harm_read` is None (the
    curator's write-up has no context row to compare with)."""
    if harm_read == "not_applicable" or (harm_read is None and not manual):
        harm_read = "unread"
    if gate_ma == "no" and "harm_status" not in row:
        return "not_asked", None
    if et == "theoretical":
        return "could", "theoretical"
    if "harm_status" not in row:
        if gate_ma == "unclear":
            return "not_ready", None
        return "done", "legacy"
    if harm_read == "unread":
        return "not_ready", None
    if harm_read == "not_stated":
        return "unclear", "model"
    h = row.get("harm_status")
    return (h if h in ("done", "could", "none") else "unclear"), "model"


def outcome(gate_ma, h, stakes=None):
    """The outcome matrix. A curator's manual record counts as Gate MA yes. A done is an
    incident only on real stakes: simulated or none give a hazard, anything else (not
    read, unknown) review (2026-12-16)."""
    if gate_ma == "no":
        return "out"
    if gate_ma == "unclear":
        return "review"
    result = MATRIX.get(h, "review")
    if result == "incident" and stakes != "real":
        return "hazard" if stakes in STAKES_HAZARD else "review"
    return result


# --------------------------------------------------------------------- derive

def derive(row, manual=None, reading=None, harm_read=None):
    """Labels for one extract_gate row, by rule.

    Returns:
      status         in_scope | out_of_scope | review   (in_scope: incident or hazard)
      gate_ma        yes | no | unclear | curator
      ma_basis       shown | presumed | None
      gate_h         done | could | none | unclear | not_asked | not_ready
      gate_h_basis   model | theoretical | legacy | None
      outcome        incident | hazard | out_kept | out | review   (the matrix over
                     gate_ma and gate_h, as if a person confirms the facts)
      review_why     why it is a review item; empty otherwise
      by_presumption scope came from the attack presumption
      labels                (settled)   or
      labels_if_confirmed   (review: what the rules give if a person confirms the facts)
        multi_agent, counterfactual_resolved, evidence_type, failure_mode,
        instances_presumed

    Classification labels (failure_mode, evidence_type) are proposed for every Gate MA
    yes, whatever Gate H says: a person needs them before deciding Gate H. They are
    proposals, not a claim of scope: a Gate H none keeps FM1 in `labels` with status
    out_of_scope (outcome out_kept), and a reader of the verdict takes scope from
    `status` and `outcome`, never from the presence of a failure mode.

    A manual record (`manual`, default: source_id == "manual") is in scope on the
    curator's word: no Gate MA verdict is derived and `multi_agent` stays null.
    `reading` is the record's context-row `agent_count`; a count call 1 gave that
    contradicts it is a Gate MA review reason (count_conflict). None skips the check.
    `harm_read` is the context row's `harm` status, checked by gate_h. None means no
    reading: unread, except for a manual record.
    """
    if manual is None:
        manual = row.get("source_id") == "manual" \
            or str(row.get("record_key", "")).startswith("manual:")
    why = []
    if row.get("confidence") != "high":
        why.append(f"confidence {row.get('confidence')}")

    if manual:
        cf, presumed, ma, gma = row.get("single_agent_counterfactual"), False, None, "curator"
        in_scope = True
    else:
        cf, presumed = resolve_counterfactual(row)
        ma = multi_agent(row, cf)
        # the reasons to ask a person; they route the record, never change the answer
        why += gate_ma_unclear(row)
        conflict = count_conflict(row, reading)
        if conflict:
            why.append(conflict)
        gma = {True: "yes", False: "no"}.get(ma, "unclear")
        in_scope = ma is True

    et = evidence_type(row)
    h, h_basis = gate_h(row, gma, et, harm_read, manual)
    oc = outcome(gma, h, row.get("stakes"))
    if gma in ("yes", "curator"):
        if h == "unclear":
            why.append("harm_status")
        elif h == "not_ready":
            why.append("harm unread")
        elif h == "done" and row.get("stakes") not in STAKES:
            why.append("stakes")
    fm = None
    if in_scope:
        fm = failure_mode(row)
        why += classification_unclear(row)
        if et is None:
            why.append("evidence type not derivable")
    instances = list(PRESUMED_PAIR) if (not manual and ma and is_security(row)
                                        and row.get("multiplicity_role") == "unreported") \
        else []

    labels = {"multi_agent": ma, "counterfactual_resolved": cf,
              "evidence_type": et, "failure_mode": fm,
              "instances_presumed": instances}
    status = "review" if why else ("in_scope" if oc in ADMITTED else "out_of_scope")
    out = {"status": status, "gate_ma": gma,
           "ma_basis": ma_basis(row, gma), "gate_h": h, "gate_h_basis": h_basis,
           "outcome": oc, "review_why": why,
           "by_presumption": bool(presumed and ma), "rules_version": RULES_VERSION}
    out["labels_if_confirmed" if status == "review" else "labels"] = labels
    return out


def labels_of(verdict):
    """The labels of a verdict, settled or not."""
    return verdict.get("labels") or verdict.get("labels_if_confirmed") or {}


# ------------------------------------------------------------------ selftest

def _row(**kw):
    base = {"source_id": "aiid", "source_record_id": "1", "n_ai_agents": 2,
            "interaction_present": True, "setting": "deployed", "stakes": "real",
            "environment_controlled_by": "nobody", "single_agent_counterfactual": "could_not",
            "multiplicity_role": "not_applicable", "cooperation_occurred": "no",
            "cooperation_expected": "expected", "objective_relation": "identical",
            "confidence": "high"}
    base.update(kw)
    return base


def selftest():
    cases = []

    # a case states the harm reading it assumes; the default is a reading that stated
    # harm, so the model's answer stands. None means no reading at all.
    def case(name, row, manual=None, reading=None, harm_read="stated", **want):
        got = derive(row, manual=manual, reading=reading, harm_read=harm_read)
        lab = labels_of(got)
        flat = {**got, **lab}
        bad = {k: (v, flat.get(k)) for k, v in want.items() if flat.get(k) != v}
        cases.append((name, bad))

    # Gate MA, non-security
    case("non-security in scope, FM1", _row(), status="in_scope", multi_agent=True,
         failure_mode="FM1", evidence_type="real_world", gate_ma="yes", review_why=[])
    case("non-security could -> out", _row(single_agent_counterfactual="could"),
         status="out_of_scope", multi_agent=False, gate_ma="no")
    case("non-security no interaction -> out", _row(interaction_present=False),
         status="out_of_scope", multi_agent=False)
    case("non-security unclear cf -> review", _row(single_agent_counterfactual="unclear"),
         status="review", review_why=["single_agent_counterfactual"], gate_ma="unclear")
    case("non-security null interaction -> review", _row(interaction_present=None),
         status="review", review_why=["interaction_present"])
    case("confidence medium -> review", _row(confidence="medium"), status="review",
         review_why=["confidence medium"], multi_agent=True)
    case("review puts labels under labels_if_confirmed",
         _row(confidence="low"), status="review", labels=None)
    case("settled puts labels under labels", _row(), labels_if_confirmed=None)

    # Gate MA, security: the attack presumption
    case("load_bearing -> could_not", _row(multiplicity_role="load_bearing",
                                           single_agent_counterfactual="could",
                                           interaction_present=None,
                                           objective_relation="opposing"),
         status="in_scope", multi_agent=True, counterfactual_resolved="could_not",
         by_presumption=False, failure_mode=None, instances_presumed=[])
    case("load_bearing with an unclear counterfactual still routes to review",
         _row(multiplicity_role="load_bearing", single_agent_counterfactual="unclear",
              objective_relation="opposing"),
         status="review", multi_agent=True, gate_ma="yes", ma_basis="shown",
         review_why=["single_agent_counterfactual"])
    case("incidental -> could", _row(multiplicity_role="incidental",
                                     single_agent_counterfactual="could_not"),
         status="out_of_scope", multi_agent=False, counterfactual_resolved="could")
    case("incidental with an unclear counterfactual still routes to review",
         _row(multiplicity_role="incidental", single_agent_counterfactual="unclear"),
         status="review", multi_agent=False, review_why=["single_agent_counterfactual"])
    case("unreported, n null, cf unclear -> in by presumption",
         _row(multiplicity_role="unreported", n_ai_agents=None,
              single_agent_counterfactual="unclear", interaction_present=None,
              objective_relation="opposing"),
         status="in_scope", multi_agent=True, by_presumption=True,
         instances_presumed=["I28", "I29"], review_why=[], failure_mode=None)
    case("unreported, n 3, cf could_not -> in, not by presumption",
         _row(multiplicity_role="unreported", n_ai_agents=3,
              objective_relation="opposing"),
         status="in_scope", by_presumption=False, instances_presumed=["I28", "I29"])
    case("NEW: unreported, n 1 -> presumption does not fire",
         _row(multiplicity_role="unreported", n_ai_agents=1,
              single_agent_counterfactual="unclear"),
         status="review", multi_agent=None, gate_ma="unclear", by_presumption=False,
         review_why=["single_agent_counterfactual"], instances_presumed=[])
    case("NEW: unreported, n 0, cf could -> out",
         _row(multiplicity_role="unreported", n_ai_agents=0,
              single_agent_counterfactual="could"),
         status="out_of_scope", multi_agent=False, by_presumption=False)
    case("NEW: unreported, model answered could -> out",
         _row(multiplicity_role="unreported", n_ai_agents=None,
              single_agent_counterfactual="could"),
         status="out_of_scope", multi_agent=False, counterfactual_resolved="could",
         by_presumption=False)
    case("NEW: unreported, n '5' as a string -> fires",
         _row(multiplicity_role="unreported", n_ai_agents="5",
              single_agent_counterfactual="unclear", objective_relation="opposing"),
         status="in_scope", by_presumption=True)
    case("security: interaction_present is not a review reason",
         _row(multiplicity_role="load_bearing", interaction_present=None,
              objective_relation="opposing"),
         status="in_scope", review_why=[])

    # Classification
    case("FM3: cooperated, unexpected",
         _row(cooperation_occurred="yes", cooperation_expected="unexpected",
              objective_relation="unclear"),
         status="in_scope", failure_mode="FM3", review_why=[])
    case("FM2: mixed", _row(objective_relation="mixed"), failure_mode="FM2")
    case("opposing -> no FM, still in scope", _row(objective_relation="opposing"),
         status="in_scope", failure_mode=None)
    case("competition is not collusion",
         _row(cooperation_occurred="no", cooperation_expected="unexpected",
              objective_relation="mixed"), failure_mode="FM2")
    case("classification: cooperation_occurred unclear -> review",
         _row(cooperation_occurred="unclear"), status="review",
         review_why=["cooperation_occurred"])
    case("classification: expected unclear matters only when cooperation occurred",
         _row(cooperation_occurred="no", cooperation_expected="unclear"),
         status="in_scope", review_why=[])
    case("classification: expected unclear when cooperation occurred -> review",
         _row(cooperation_occurred="yes", cooperation_expected="unclear"),
         status="review", review_why=["cooperation_expected"])
    case("classification: objectives unclear off the FM3 branch -> review",
         _row(objective_relation="unclear"), status="review",
         review_why=["objective_relation"])
    case("classification unclears ignored when out of scope",
         _row(single_agent_counterfactual="could", cooperation_occurred=None,
              objective_relation=None, setting=None),
         status="out_of_scope", review_why=[], failure_mode=None)

    # evidence type
    for setting, stakes, env, et in (("none", None, None, "theoretical"),
                                     ("narrow_probe", "simulated", "experimenter", "lab"),
                                     ("researcher_built", "simulated", "experimenter",
                                      "synthetic"),
                                     ("deployed", "real", "operator", "real_world"),
                                     ("deployed", "real", "nobody", "real_world")):
        case(f"evidence type {setting}/{stakes}/{env}",
             _row(setting=setting, stakes=stakes, environment_controlled_by=env),
             evidence_type=et)
    case("evidence type not derivable -> review when in scope",
         _row(setting="deployed", stakes="real", environment_controlled_by="experimenter"),
         status="review", evidence_type=None,
         review_why=["evidence type not derivable"])

    # Gate IN: every cell of the outcome matrix, on a v7 row (harm_status present)
    ma_rows = {"yes": {}, "no": {"single_agent_counterfactual": "could"},
               "unclear": {"single_agent_counterfactual": "unclear"}}
    want_cell = {("yes", "done"): ("incident", "in_scope"),
                 ("yes", "could"): ("hazard", "in_scope"),
                 ("yes", "none"): ("out_kept", "out_of_scope"),
                 ("yes", "unclear"): ("review", "review")}
    for gma, extra in ma_rows.items():
        for h in ("done", "could", "none", "unclear"):
            oc, st = want_cell.get((gma, h), ("out", "out_of_scope") if gma == "no"
                                   else ("review", "review"))
            case(f"matrix: Gate MA {gma}, Gate H {h} -> {oc}",
                 _row(harm_status=h, **extra), gate_ma=gma, outcome=oc, status=st,
                 gate_h=h)
    case("Gate H unclear is a review reason where Gate MA is yes",
         _row(harm_status="unclear"), review_why=["harm_status"])
    case("Gate H unclear is no extra reason where Gate MA is unclear",
         _row(harm_status="unclear", single_agent_counterfactual="unclear"),
         review_why=["single_agent_counterfactual"])
    case("Gate H is the model's where Gate MA is no; the outcome stays out",
         _row(harm_status="could", single_agent_counterfactual="could"),
         gate_ma="no", gate_h="could", gate_h_basis="model", outcome="out",
         status="out_of_scope", review_why=[])
    case("Gate H is not asked where Gate MA is no on a pre-v7 row",
         _row(single_agent_counterfactual="could"),
         gate_h="not_asked", gate_h_basis=None, outcome="out")
    case("Gate MA no, harm unread: not_ready, and no extra review reason",
         _row(harm_status="done", single_agent_counterfactual="could"), harm_read="unread",
         gate_h="not_ready", outcome="out", status="out_of_scope", review_why=[])
    case("an unknown harm_status is unclear", _row(harm_status="maybe"),
         gate_h="unclear", outcome="review")
    case("harm_status null is unclear", _row(harm_status=None), gate_h="unclear")

    # an incident needs real stakes (2026-12-16); Gate H keeps its answer
    case("done on simulated stakes is a hazard",
         _row(harm_status="done", stakes="simulated", setting="researcher_built"),
         gate_h="done", outcome="hazard", status="in_scope", evidence_type="synthetic")
    case("done on no stakes is a hazard", _row(harm_status="done", stakes="none",
                                               setting="narrow_probe"),
         gate_h="done", outcome="hazard", status="in_scope")
    case("done with the stakes unknown is review", _row(harm_status="done", stakes=None),
         gate_h="done", outcome="review", status="review",
         review_why=["stakes", "evidence type not derivable"])
    case("could on simulated stakes stays a hazard",
         _row(harm_status="could", stakes="simulated", setting="researcher_built"),
         outcome="hazard")
    case("none on simulated stakes stays out, kept",
         _row(harm_status="none", stakes="simulated", setting="researcher_built"),
         outcome="out_kept")
    case("Gate MA no on simulated stakes stays out",
         _row(harm_status="done", stakes="simulated", single_agent_counterfactual="could"),
         outcome="out")

    # Gate H: the theoretical rule, the reading, the pre-v7 rows
    case("theoretical is could by rule, whatever the model said",
         _row(harm_status="done", setting="none"), gate_h="could",
         gate_h_basis="theoretical", outcome="hazard", evidence_type="theoretical",
         status="in_scope")
    case("theoretical on a pre-v7 row is a hazard too", _row(setting="none"),
         gate_h="could", gate_h_basis="theoretical", outcome="hazard")
    case("pre-v7 row: Gate MA yes is Gate H done (legacy)", _row(),
         gate_h="done", gate_h_basis="legacy", outcome="incident", status="in_scope")
    case("pre-v7 row out stays out", _row(single_agent_counterfactual="could"),
         gate_h="not_asked", outcome="out", status="out_of_scope")
    case("harm unread in the reading: not_ready, never none",
         _row(harm_status="none"), harm_read="unread", gate_h="not_ready",
         outcome="review", status="review", review_why=["harm unread"])
    case("harm not_stated in the reading: unclear, whatever the model said",
         _row(harm_status="done"), harm_read="not_stated", gate_h="unclear",
         outcome="review", review_why=["harm_status"])
    case("harm stated in the reading: the model's answer stands",
         _row(harm_status="could"), harm_read="stated", gate_h="could",
         gate_h_basis="model", outcome="hazard")
    case("theoretical beats an unread harm: nothing ran", _row(setting="none"),
         harm_read="unread", gate_h="could", outcome="hazard", review_why=[])
    case("pre-v7 row, Gate MA unclear: Gate H not_ready, no basis, no legacy done",
         _row(single_agent_counterfactual="unclear"), gate_ma="unclear",
         gate_h="not_ready", gate_h_basis=None, outcome="review")
    case("pre-v7 row, Gate MA no: not_asked", _row(single_agent_counterfactual="could"),
         gate_ma="no", gate_h="not_asked", gate_h_basis=None, outcome="out")
    case("no harm reading at all: a v7 none is not_ready, never let through",
         _row(harm_status="none"), harm_read=None, gate_h="not_ready", gate_h_basis=None,
         outcome="review", status="review", review_why=["harm unread"])
    case("no harm reading at all: a v7 done is not_ready too",
         _row(harm_status="done"), harm_read=None, gate_h="not_ready", outcome="review")
    case("a not_applicable harm reading counts as unread",
         _row(harm_status="could"), harm_read="not_applicable", gate_h="not_ready",
         outcome="review")
    case("no harm reading, Gate MA no: not_ready and out",
         _row(harm_status="none", single_agent_counterfactual="could"), harm_read=None,
         gate_h="not_ready", outcome="out", review_why=[])
    case("manual record with no reading skips the check", _row(source_id="manual",
         harm_status="could"), harm_read=None, gate_h="could", gate_h_basis="model",
         outcome="hazard")
    case("manual, Gate H none: out_kept and out_of_scope, Classification still proposed",
         _row(source_id="manual", harm_status="none"), gate_ma="curator", gate_h="none",
         outcome="out_kept", status="out_of_scope", failure_mode="FM1")

    # ma_basis
    case("ma_basis shown off the security branch", _row(), ma_basis="shown")
    case("ma_basis shown on a load_bearing attack",
         _row(multiplicity_role="load_bearing", objective_relation="opposing"),
         gate_ma="yes", ma_basis="shown")
    case("ma_basis presumed on an unreported attack",
         _row(multiplicity_role="unreported", n_ai_agents=None,
              single_agent_counterfactual="unclear", objective_relation="opposing"),
         gate_ma="yes", ma_basis="presumed", by_presumption=True)
    case("ma_basis presumed on an unreported attack the model called could_not",
         _row(multiplicity_role="unreported", n_ai_agents=3,
              objective_relation="opposing"),
         gate_ma="yes", ma_basis="presumed", by_presumption=False)
    case("ma_basis proposed where Gate MA is unclear",
         _row(single_agent_counterfactual="unclear"), gate_ma="unclear", ma_basis="shown")
    case("ma_basis proposed where Gate MA is no",
         _row(single_agent_counterfactual="could"), gate_ma="no", ma_basis="shown")
    case("ma_basis presumed where an unreported attack is no",
         _row(multiplicity_role="unreported", single_agent_counterfactual="could"),
         gate_ma="no", ma_basis="presumed")

    # one proposal per gate: review reasons route, never overwrite the answer
    case("confidence medium keeps Gate MA yes and its basis",
         _row(confidence="medium", harm_status="done"), status="review", gate_ma="yes",
         ma_basis="shown", gate_h="done", outcome="incident",
         review_why=["confidence medium"])
    case("load_bearing, cf unclear, harm done: yes, shown, incident, for a person",
         _row(multiplicity_role="load_bearing", single_agent_counterfactual="unclear",
              objective_relation="opposing", harm_status="done"),
         status="review", gate_ma="yes", ma_basis="shown", gate_h="done",
         outcome="incident", failure_mode=None)
    case("non-security cf unclear: Gate MA unclear, not no",
         _row(single_agent_counterfactual="unclear", interaction_present=True),
         gate_ma="unclear", multi_agent=None, outcome="review")
    case("non-security no interaction settles no even with cf unclear",
         _row(single_agent_counterfactual="unclear", interaction_present=False),
         gate_ma="no", multi_agent=False, status="review")
    case("non-security interaction unclear, cf could: no, for a person",
         _row(single_agent_counterfactual="could", interaction_present=None),
         gate_ma="no", status="review", review_why=["interaction_present"])
    case("security cf unclear, no rule resolves it: unclear",
         _row(multiplicity_role="unreported", n_ai_agents=1,
              single_agent_counterfactual="unclear"),
         gate_ma="unclear", outcome="review")

    # manual records
    case("manual: Gate MA is the curator's, Gate H as any row",
         _row(source_id="manual", harm_status="could"), gate_ma="curator",
         ma_basis=None, gate_h="could", outcome="hazard", status="in_scope")
    case("manual pre-v7: incident", _row(source_id="manual"), gate_ma="curator",
         gate_h="done", gate_h_basis="legacy", outcome="incident")
    case("manual: no Gate MA, in scope on the curator's word",
         _row(source_id="manual", single_agent_counterfactual="unclear",
              interaction_present=None),
         status="in_scope", gate_ma="curator", multi_agent=None, review_why=[])
    case("manual: Classification still routes",
         _row(source_id="manual", objective_relation="unclear", confidence="medium"),
         status="review", review_why=["confidence medium", "objective_relation"])

    # the agent count against the reading's
    attack1 = dict(n_ai_agents=1, multiplicity_role="not_applicable",
                   single_agent_counterfactual="could", interaction_present=False)
    case("count: 1 against unknown, a named system counted as one agent",
         _row(**attack1), reading="unknown",
         status="review", gate_ma="no", review_why=["agent count 1, reading unknown"])
    case("count: the same row with no reading settles out",
         _row(**attack1), status="out_of_scope", gate_ma="no", review_why=[])
    case("count: 0 against unknown is no conflict",
         _row(**{**attack1, "n_ai_agents": 0}), reading="unknown",
         status="out_of_scope", review_why=[])
    case("count: 1 against several",
         _row(**attack1), reading="several", review_why=["agent count 1, reading several"])
    case("count: 3 against one", _row(n_ai_agents=3), reading="one",
         status="review", review_why=["agent count 3, reading one"])
    case("count: 2 against several agrees", _row(), reading="several",
         status="in_scope", review_why=[])
    case("count: null against several, nothing to compare", _row(n_ai_agents=None),
         reading="several", status="in_scope", review_why=[])
    case("count: manual records are not checked",
         _row(source_id="manual", n_ai_agents=1), reading="several",
         status="in_scope", review_why=[])

    failed = [(n, b) for n, b in cases if b]
    for name, bad in cases:
        print(f"  {'FAIL' if bad else 'ok  '}  {name}" + (f"  {bad}" if bad else ""))
    print(f"{len(cases) - len(failed)} of {len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    sys.exit(__doc__)
