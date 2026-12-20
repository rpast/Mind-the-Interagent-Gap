"""The two review sheets and their logs.

Sheet 1, 1_records.csv: one row per record awaiting a person. Labels `ma` (Gate MA: yes,
no, unclear), `harm` (Gate H: done, could, none, unclear; asked where Gate MA is yes) and,
for a record whose two decisions put it in the index (an incident or a hazard),
`duplicate_of` (new, or an existing MARI key).
Sheet 2, 2_incidents.csv: one row per incident. Labels `incident_ma`, `incident_ma_basis`,
`incident_harm`, `failure_mode`, `instances`, `evidence_type`, ...; then the incident's
facts and what it was checked against. The outcome (incident, hazard, out kept, out,
review) follows from the two gates by rule (derive.outcome) and is never typed.

Until 0.2.5 sheet 1 asked `scope` and sheet 2 `incident_scope` (in, out, unclear). Their
log rows stay as they were written, and read as the gates: in is Gate MA yes and Gate H
done (that scope asked about realised harm), out is Gate MA no, unclear is Gate MA
unclear (SCOPE_AS_GATES).

The sheets are CSV files. A column a person fills in is named `input_<column>` in the
file (input_ma_decision, input_checked_against, input_reason); every other column is for
reading. Beside each sheet: `.<sheet>.snapshot.json`, what the sheet showed when it was
written, and `<sheet>_help.txt`, how to fill it in.

Every label has a proposal, a reason and a decision. In a decision cell a person writes
a value: the proposed one to agree, or another; blank is never agreement. `ok` is still
read as the proposed value (no list offers it). A log row stores the concrete value. An
`ok` given to a proposal that changed after the sheet was written is refused.

Two logs, append-only, one row per label decision:
  review/record_decisions_log.csv    mari_key is the record's key
  review/incident_decisions_log.csv  mari_key is the incident's key

The incident columns of the ledger are the source of the incident's labels and facts;
the dossier's frontmatter is written from them (render) after every review run.

Every function takes `rm`, the run.py module instance it works for (the test run has its
own), so this module holds no paths of its own.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path

import ledger

LOG_COLS = ["mari_key", "label", "proposed", "decision", "final", "reason",
            "decided_on", "sheet_generated_on"]
LOGS = {"record": "record_decisions_log.csv", "incident": "incident_decisions_log.csv"}
RECORDS = {"file": "1_records.csv", "title": "Decide records"}
INCIDENTS = {"file": "2_incidents.csv", "title": "Decide incidents"}
# the prefix of every column a person fills in: a CSV file has no colours, so the name
# says it
INPUT = "input_"
SCOPES = ("in", "out", "unclear")
# Gate IN since 0.2.5 (docs/definitions.md § Gate IN)
GATE_MA = ("yes", "no", "unclear")
GATE_H = ("done", "could", "none", "unclear")
MA_BASIS = ("shown", "presumed")
# how a scope decision made before 0.2.5 reads: (Gate MA, Gate H)
SCOPE_AS_GATES = {"in": ("yes", "done"), "out": ("no", ""), "unclear": ("unclear", "")}
LABELS = ["incident_ma", "incident_ma_basis", "incident_harm", "stakes", "failure_mode",
          "instances", "evidence_type", "attack_kind", "actor_count", "interaction_kind",
          "risk_factors"]
# labels added after sheets were in use: a sheet written before them lacks their columns,
# and is read without them. stakes since 2026-12-16 (an incident needs real stakes)
LATER_LABELS = ("incident_ma", "incident_ma_basis", "incident_harm", "stakes",
                "attack_kind", "actor_count", "interaction_kind", "risk_factors")
# the attack kinds that make an incident a multi-agent attack: it keeps RF7, presumed
# where no RF7 property is decided (definitions.md, An attack keeps RF7; 2026-12-05)
ATTACKS = ("cyberattack", "social_engineering")
# labels sheet 2 no longer shows (harm_domain and intent since 2026-11-27, verification
# since 2026-12-02, replaced by checked_against; incident_scope since 0.2.5, read as the
# gates): their older log rows stay valid
RETIRED_LABELS = ("harm_domain", "intent", "verification", "incident_scope")
# Facts a person may change on sheet 2, as run.parse_edit knows them (dossier field name).
FACTS = {"checked_against": "checked_against", "check_note": "check_note",
         "last_verified": "last_verified",
         "incident_title": "title", "occurrence_date": "occurrence_date",
         "systems": "systems", "instances_presumed": "instances_presumed",
         "primary_url": "primary_url", "primary_source_kind": "primary_source_kind",
         "external_record_check": "external_record_check",
         "external_record_departure": "external_record_departure"}
# Shown on sheet 2 for reading, never changed there. Empty since 2026-11-29: title, date,
# systems and the presumed instances are facts a person may change (the rules set the
# presumed instances when the dossier is made; a person replaces them when a source
# settles the mechanism, definitions.md, The presumed instances).
# risk_factors_presumed since 2026-12-05: RF7 on an attack whose decided risk factors do
# not hold it, set by rule from attack_kind and risk_factors (presumed_risk_factors).
SHOWN = ["risk_factors_presumed"]
NOTES = ["reason", "verification_note"]


# --------------------------------------------------------------------- logs

def log_path(rm, kind):
    return rm.REVIEW / LOGS[kind]


def ensure_logs(rm):
    rm.REVIEW.mkdir(parents=True, exist_ok=True)
    for kind in LOGS:
        p = log_path(rm, kind)
        if not p.exists():
            with open(p, "w", newline="", encoding="utf-8") as f:
                csv.writer(f, lineterminator="\n").writerow(LOG_COLS)


def read_log(rm, kind):
    p = log_path(rm, kind)
    return rm.read_csv(p) if p.exists() else []


# the reason of a log row that takes a Gate H decision away because Gate MA is no longer
# yes (an empty final): Gate H is asked only where Gate MA is yes
CLEARED = "opened again"


def cleared_reason(ma):
    return f"{CLEARED}: Gate MA decided {ma}, so Gate H is asked again if it is yes"


# reason: a reason written on a decided record's row with its decision left as it was.
# scope: the label before 0.2.5, read as the gates (SCOPE_AS_GATES)
RECORD_LABELS = {"ma": GATE_MA, "harm": GATE_H, "scope": SCOPES, "duplicate_of": None,
                 "dossier": ("no",), "reason": None}


def outcome(rm, ma, harm, stakes=""):
    """The Gate IN outcome of two decisions and the stakes (derive.outcome): incident,
    hazard, out_kept, out or review. None where Gate MA is not decided. Gate H counts
    only where Gate MA is yes; a done is an incident only on real stakes (2026-12-16)."""
    if not ma:
        return None
    return rm.rules.outcome(ma, harm if ma == "yes" else "", stakes)


def admitted(rm, ma, harm, stakes=""):
    """The two decisions put the event in the index: an incident or a hazard."""
    return outcome(rm, ma, harm, stakes) in rm.rules.ADMITTED


def check_logs(rm, problems):
    """Both logs: header, labels, keys, values, dates."""
    _, by_key = rm.mari_index()
    incidents = {p.stem for p in rm.all_dossiers()} | merged_incidents(rm)
    vocab = ({r["instance_id"] for r in rm.read_csv(rm.TAXONOMY / "instances.csv")}
             | set(rm.retired_instances()),
             [r["risk_id"] for r in rm.read_csv(rm.TAXONOMY / "risks.csv")
              if r["risk_id"].startswith("FM")])
    choices = rm.edit_choices()
    for kind in LOGS:
        p = log_path(rm, kind)
        if not p.exists():
            continue
        rel = p.relative_to(rm.ROOT)
        with open(p, newline="", encoding="utf-8") as f:
            header = next(csv.reader(f), [])
        if header != LOG_COLS:
            problems.append(f"{rel}: the header is {header}, it must be {LOG_COLS}")
            continue
        for n, r in enumerate(rm.read_csv(p), 2):
            where = f"{rel}:{n}"
            if kind == "record":
                if r["mari_key"] not in by_key:
                    problems.append(f"{where}: {r['mari_key']!r} is no record's MARI key")
                if r["label"] not in RECORD_LABELS:
                    problems.append(f"{where}: label {r['label']!r} is not one of "
                                    f"{', '.join(RECORD_LABELS)}")
                elif RECORD_LABELS[r["label"]] and r["final"] not in RECORD_LABELS[r["label"]] \
                        and not (r["label"] == "harm" and r["decision"] == r["final"] == ""
                                 and r["reason"].startswith(CLEARED)):
                    problems.append(f"{where}: {r['label']} {r['final']!r} is not allowed")
                elif r["label"] == "duplicate_of" and r["final"] != "new" \
                        and not re.fullmatch(rm.MARI_PATTERN, r["final"]):
                    problems.append(f"{where}: duplicate_of {r['final']!r} is neither new nor "
                                    f"a MARI key")
            else:
                if r["mari_key"] not in incidents:
                    problems.append(f"{where}: {r['mari_key']!r} is no incident")
                if r["label"] in RETIRED_LABELS:
                    continue
                if r["label"] not in LABELS + list(FACTS) + NOTES + SHOWN:
                    problems.append(f"{where}: label {r['label']!r} is not one sheet 2 sets")
                # the value logged must be one sheet 2 would have accepted
                try:
                    if r["label"] in LABELS and not (r["decision"] == r["final"] == ""
                                                     and r["reason"].startswith("opened again")):
                        label_value(rm, r["label"], r["final"], *vocab)
                    elif r["label"] in FACTS:
                        rm.parse_edit(FACTS[r["label"]], r["final"], choices)
                except ValueError as e:
                    problems.append(f"{where}: {e}")
            for col in ("decided_on", "sheet_generated_on"):
                if r[col] and not rm.parse_iso(r[col])[0]:
                    problems.append(f"{where}: {col} {r[col]!r} is not an ISO date")


def append_log(rm, kind, rows):
    ensure_logs(rm)
    if not rows:
        return
    with open(log_path(rm, kind), "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLS, lineterminator="\n")
        for r in rows:
            w.writerow({c: r.get(c, "") for c in LOG_COLS})


def newest(rows):
    """{(mari_key, label): the newest row}: a later row wins."""
    return {(r["mari_key"], r["label"]): r for r in rows}


def gate_rows(r):
    """A record log row as the Gate IN rows it stands for: an `ma` or `harm` row as
    itself; a `scope` row, written before 0.2.5, as an `ma` row and, for in, a `harm`
    row done (SCOPE_AS_GATES); out and unclear leave Gate H undecided. Other rows: []."""
    if r["label"] in ("ma", "harm"):
        return [r]
    if r["label"] != "scope" or r["final"] not in SCOPE_AS_GATES:
        return []
    ma, harm = SCOPE_AS_GATES[r["final"]]
    old = SCOPE_AS_GATES.get(r["proposed"], ("", ""))
    out = [{**r, "label": "ma", "proposed": old[0], "final": ma, "decision": ma,
            "_from_scope": True}]
    out.append({**r, "label": "harm", "proposed": old[1], "final": harm, "decision": harm,
                "_from_scope": True})
    return out


def record_decisions(rm):
    """{record_key: {label: newest row}} from the record log, in the order it was written:
    a later row wins. A `scope` row reads as the gates (gate_rows); a `harm` row it gives
    with no value (out, unclear) takes an earlier Gate H away. A hand-added record is
    Gate MA yes and Gate H done on the curator's word unless the log says otherwise."""
    _, by_key = rm.mari_index()
    out = {}
    for r in read_log(rm, "record"):
        pair = by_key.get(r["mari_key"])
        if not pair:
            continue
        labels = out.setdefault(rm.record_key(*pair), {})
        rows = gate_rows(r) if r["label"] in ("ma", "harm", "scope") else [r]
        for x in rows:
            if x["label"] == "harm" and not x["final"]:
                labels.pop("harm", None)
            else:
                labels[x["label"]] = x
            if x["label"] == "ma" and x["final"] != "yes":
                # Gate H is asked only where Gate MA is yes: a later yes asks it afresh
                labels.pop("harm", None)
    for sid, rid in rm.latest_records():
        if sid == rm.MANUAL:
            labels = out.setdefault(rm.record_key(sid, rid), {})
            if "ma" not in labels:
                base = {"mari_key": "", "proposed": "", "reason": rm.HAND_ADDED_REASON,
                        "decided_on": "", "sheet_generated_on": ""}
                labels["ma"] = {**base, "label": "ma", "decision": "yes", "final": "yes"}
                labels["harm"] = {**base, "label": "harm", "decision": "done", "final": "done"}
    return out


def record_outcome(rm, labels, stakes=""):
    """The outcome of a record's newest decisions (outcome), None if undecided. `stakes`
    is the record's (ledger gate_stakes) until it is an incident."""
    return outcome(rm, (labels.get("ma") or {}).get("final", ""),
                   (labels.get("harm") or {}).get("final", ""), stakes)


def write_decision_columns(rm):
    """The ledger's record decision columns, from the newest row of each label: the value,
    the date and the reason given with it. A reason written later on a decided record,
    its decisions kept (label `reason`), is added to the Gate MA reason, as sheet 1 shows
    it in scope_basis."""
    dec = record_decisions(rm)
    rows = ledger.read(rm.LEDGER)
    updates = {}
    for key, labels in dec.items():
        if key not in rows:
            continue
        u = {}
        for label in ("ma", "harm", "duplicate_of", "dossier"):
            r = labels.get(label)
            if r:
                u[f"{label}_decision"] = r["final"]
                u[f"{label}_decided_on"] = r["decided_on"]
                if label != "dossier":
                    u[f"{label}_reason"] = (r.get("reason") or "").strip()
        note = labels.get("reason")
        if note and labels.get("ma") and note.get("reason") \
                and note["decided_on"] >= (labels["ma"].get("decided_on") or ""):
            said = u.get("ma_reason", "")
            u["ma_reason"] = (f"{said.rstrip(' .')}. Then on {note['decided_on']}: "
                              if said else f"On {note['decided_on']}: ") + note["reason"].strip()
        updates[key] = u
    ledger.write(rm.LEDGER, "decisions", updates)


# ----------------------------------------------------------------- the turn
#
# Incident values live on the canonical row. Placement (which records make an incident,
# which one is canonical) follows the dossiers' sources, which only promote and merge
# change. Values follow the ledger; only a dossier the ledger has never held is read in.

def effective(row, label):
    """A label's value: the person's decision, else the proposal."""
    return row.get(f"{label}_decision") or row.get(f"{label}_proposed", "")


def pipeline_proposals(rm, row, inst_prop):
    """The proposals the pipeline makes for an incident from its canonical record."""
    out = {}
    if row.get("rules_status"):
        out["incident_ma"] = (row.get("ma_proposed", ""), row.get("ma_why", ""))
        out["incident_ma_basis"] = (row.get("rules_ma_basis", ""), rm.ma_basis_why(row))
        out["incident_harm"] = (row.get("harm_proposed", ""), row.get("harm_why", ""))
        out["stakes"] = (row.get("gate_stakes", ""), rm.stakes_why(row))
        out["failure_mode"] = (row.get("rules_failure_mode") or "none",
                               rm.classification_why(row, "failure_mode"))
        out["evidence_type"] = (row.get("rules_evidence_type", ""),
                                rm.classification_why(row, "evidence_type"))
    else:
        for label in ("incident_ma", "incident_ma_basis", "incident_harm"):
            out[label] = ("", rm.NO_GATE_WHY)
    if inst_prop:
        ids, why = rm.adoptable_instances(inst_prop)
        out["instances"] = ("; ".join(ids) or "none", f"assign_instances: {why or 'none adoptable'}")
    attack = rm.attack_kind_rule(row)
    if attack[1]:
        out["attack_kind"] = attack
    out.update(rm.describe_proposals(row))
    if row.get("incident_key"):
        out.update(rm.risk_factor_proposals(row["incident_key"]))
    return out


def presumed_risk_factors(values):
    """RF7 for an attack whose risk factors, decided or proposed, do not hold it."""
    rfs = ledger.as_list(effective(values, "risk_factors"))
    return "RF7" if effective(values, "attack_kind") in ATTACKS and "RF7" not in rfs else ""


def pipeline_made(rm, why):
    """Did the pipeline write this why? Then its proposal may be refreshed. The prefixes
    come from the constants that write the texts (rm.pipeline_why_prefixes)."""
    return not why or why.startswith(rm.pipeline_why_prefixes())


def new_incident(rm, pair, row, inst_prop, rec):
    """The incident columns of a dossier made from one record now."""
    ok, precision = rm.parse_iso(rec.get("date") or "")
    out = {"incident_title": rec.get("title", ""), "occurrence_date": rec.get("date", ""),
           "occurrence_date_precision": precision or "year",
           "systems": row.get("gate_agent_names", ""), "primary_url": "",
           "primary_source_kind": "", "external_record_check": "",
           "external_record_departure": "",
           "instances_presumed": row.get("rules_instances_presumed", ""),
           "checked_against": "not_checked", "check_note": "", "last_verified": ""}
    for label, (p, why) in pipeline_proposals(rm, row, inst_prop).items():
        out[f"{label}_proposed"], out[f"{label}_why"] = p, why
    said = record_decisions(rm).get(rm.record_key(*pair), {})
    for gate, label in (("ma", "incident_ma"), ("harm", "incident_harm")):
        if said.get(gate):
            out[f"{label}_decision"] = said[gate]["final"]
    out["incident_outcome"] = incident_outcome(rm, out) or ""
    return out


def place_incidents(rm, fresh=None):
    """Write the incident columns: placement from the dossiers, values from the ledger
    (moved with the canonical record), pipeline proposals refreshed. `fresh` gives the
    values of incidents made in this run. Returns the number of incidents."""
    fresh = fresh or {}
    rows = ledger.read(rm.LEDGER)
    index = rm.mari_index()
    inst = rm.proposal_rows("assign_instances")
    held = {r["incident_key"]: {c: r[c] for c in ledger.INCIDENT_COLUMNS}
            for r in rows.values() if r["canonical"] == "true" and r["incident_key"]}
    retired = rm.retired_instances()
    logged = newest(read_log(rm, "incident"))
    updates, reopened = {}, []
    for key in rows:
        mari = rm.mari_key_of(rm.split_key(key), index)
        if mari:
            updates[key] = {"mari_key": mari}
    n = 0
    for path in rm.all_dossiers():
        meta, body = rm.read_dossier(path)
        inc = meta.get("mari_key")
        canon = rm.canonical_pair(meta)
        if not canon:
            continue
        for s in meta.get("sources") or []:
            pair = (s.get("source_id"), str(s.get("record_id")))
            key = rm.record_key(*pair)
            updates.setdefault(key, {}).update(
                {"mari_key": rm.mari_key_of(pair, index) or inc, "incident_key": inc,
                 "canonical": pair == canon})
        ck = rm.record_key(*canon)
        if inc in fresh:
            values = fresh[inc]
        elif inc in held:
            values = dict(held[inc])
        else:   # a dossier the ledger never held: read it in, labels as the dossier marks them
            rm.info(f"  note  {inc}: not in the ledger yet; its labels are read from the "
                    f"dossier")
            values = rm.incident_columns(meta, body, rows.get(ck, {}), inst.get(canon))
        for label, (p, why) in pipeline_proposals(rm, rows.get(ck, {}), inst.get(canon)).items():
            if pipeline_made(rm, values.get(f"{label}_why", "")) or not values.get(f"{label}_proposed"):
                values[f"{label}_proposed"], values[f"{label}_why"] = p, why
        reopened += drop_retired(rm, inc, values, retired)
        restore_decisions(inc, values, logged)
        values["risk_factors_presumed"] = presumed_risk_factors(values)
        values["incident_outcome"] = incident_outcome(rm, values) or ""
        updates[ck].update(values)
        n += 1
    ledger.write(rm.LEDGER, "incidents", updates)
    append_log(rm, "incident", reopened)
    return n


def restore_decisions(inc, values, logged):
    """A label the ledger holds no decision for, whose newest incident-log row is a
    person's decision, takes that decision back. This is how a decision made before the
    label had its own columns (actor_count and interaction_kind, until 2026-11-27) reaches
    them; a decision opened again is logged blank, so it is not restored."""
    for label in LABELS:
        r = logged.get((inc, label))
        if r and r["decision"] and not values.get(f"{label}_decision"):
            values[f"{label}_decision"] = r["final"]
    # the newest reason a person gave for the incident (2026-12-16, OPEN.md 78), read from
    # the log on every run, so decisions made before the column have theirs too
    said = [r for (i, _), r in logged.items() if i == inc and (r.get("reason") or "").strip()]
    values["incident_reason"] = max(said, key=lambda r: r.get("decided_on") or "")[
        "reason"].strip() if said else ""


def drop_retired(rm, inc, values, retired):
    """Take the retired instance ids (taxonomy/instances_retired.csv) out of an
    incident's instances. A proposal loses them. A decision that holds one is opened
    again: it becomes the proposal, without the retired ids, and the label waits for a
    person on sheet 2. Returns the log rows for the decisions opened."""
    def without(value):
        ids = ledger.as_list(value) if value not in ("", "none") else []
        kept = [i for i in ids if i not in retired]
        return ("; ".join(kept) or "none") if ids else value, [i for i in ids if i in retired]

    if values.get("instances_decision"):
        kept, gone = without(values.get("instances_decision", ""))
        if not gone:
            return []
        why = (f"your decision {values['instances_decision']} without "
               f"{', '.join(f'{i}, retired on {retired[i]}' for i in gone)}")
        values.update(instances_proposed=kept, instances_why=why,
                      instances_decision="")
        rm.info(f"  note  {inc}: instances decided again on sheet 2: "
                f"{', '.join(gone)} is retired from the taxonomy")
        return [{"mari_key": inc, "label": "instances", "proposed": kept, "decision": "",
                 "final": "", "reason": f"opened again: {', '.join(gone)} retired from "
                 f"taxonomy/instances.csv", "decided_on": rm.TODAY}]
    kept, gone = without(values.get("instances_proposed", ""))
    if gone:
        values["instances_proposed"] = kept
    return []


def frontmatter_from(rm, meta, row):
    """A dossier's frontmatter with its labels and facts as the ledger row says."""
    new = dict(meta)
    # only a person's decision puts an incident in or out: an undecided Gate MA or Gate H
    # is shown as unclear, never as its proposal (a machine label never sets scope)
    ma = row.get("incident_ma_decision") or "unclear"
    new["multi_agent"] = {"yes": True, "no": False}.get(ma, "unclear")
    new["multi_agent_label_source"] = "ours" if row.get("incident_ma_decision") else ""
    new["ma_basis"] = effective(row, "incident_ma_basis") if ma == "yes" else ""
    new["harm"] = (row.get("incident_harm_decision") or "unclear") if ma == "yes" else ""
    new["stakes"] = effective(row, "stakes")
    new["outcome"] = incident_outcome(rm, row) or "review"
    fm = effective(row, "failure_mode")
    new["failure_mode"] = None if fm in ("", "none") else fm
    why = row.get("failure_mode_why", "")
    new["failure_mode_source"] = "ours" if row.get("failure_mode_decision") else (
        why if why.startswith("classifier:") else
        f"classifier:{why.split(' from ', 1)[1].split('; ')[0]}" if why.startswith("rules ") and " from " in why
        and new["failure_mode"] else "")
    inst = effective(row, "instances")
    new["instances"] = [] if inst in ("", "none") else ledger.as_list(inst)
    new["evidence_type"] = effective(row, "evidence_type")
    new["attack_kind"] = effective(row, "attack_kind")
    rfs = effective(row, "risk_factors")
    new["risk_factors"] = [] if rfs in ("", "none") else ledger.as_list(rfs)
    new["risk_factors_presumed"] = ledger.as_list(row.get("risk_factors_presumed", ""))
    for gone in RETIRED_LABELS:      # no longer a dossier field
        new.pop(gone, None)
    new["title"] = row.get("incident_title") or meta.get("title", "")
    new["occurrence_date"] = row.get("occurrence_date", "")
    new["occurrence_date_precision"] = row.get("occurrence_date_precision", "")
    ac = effective(row, "actor_count")
    new["actor_count"] = int(ac) if ac.isdigit() else (ac or "unclear")
    new["interaction_kind"] = effective(row, "interaction_kind") or "unclear"
    # A system name may hold a ';' (six PoC dossiers do). The ledger escapes it now
    # (ledger.cell); a cell written before, unescaped, that still says what the
    # dossier's list says keeps the list as it is, not split on the ';'.
    systems = list(meta.get("systems") or [])
    new["systems"] = systems \
        if row.get("systems", "") == "; ".join(str(s) for s in systems) \
        else ledger.as_list(row.get("systems", ""))
    new["instances_presumed"] = ledger.as_list(row.get("instances_presumed", ""))
    # the primary source a person found (sheet 2); the records' own urls stay in sources
    # what the sources are worth and whether the external record holds up (sheet 2);
    # written only when a person said, so an unchecked dossier carries none of them
    for key in ("primary_url", "primary_source_kind", "external_record_check",
                "external_record_departure"):
        if row.get(key):
            new[key] = row[key]
        else:
            new.pop(key, None)
    new["checked_against"] = row.get("checked_against", "") or "not_checked"
    if row.get("check_note"):
        new["check_note"] = row["check_note"]
    else:
        new.pop("check_note", None)
    new["last_verified"] = row.get("last_verified", "")
    new.pop(rm.SET_BY_PERSON, None)
    return new


RENDERED = ["title", "occurrence_date", "occurrence_date_precision", "actor_count",
            "interaction_kind", "systems", "evidence_type", "multi_agent",
            "multi_agent_label_source", "ma_basis", "harm", "stakes", "outcome", "failure_mode", "failure_mode_source", "instances",
            "instances_presumed", "checked_against", "check_note", "last_verified",
            "attack_kind", "primary_url",
            "primary_source_kind", "external_record_check", "external_record_departure",
            "risk_factors", "risk_factors_presumed"]


def norm(v):
    if isinstance(v, list):
        return [str(x) for x in v]
    return "" if v is None else str(v)


def drift(rm, meta, row):
    """The rendered fields where a dossier's frontmatter differs from its ledger row."""
    want = frontmatter_from(rm, meta, row)
    return [f for f in RENDERED if norm(meta.get(f)) != norm(want.get(f))] \
        + [f for f in RETIRED_LABELS if f in meta]


def canonical_rows(rm):
    return {r["incident_key"]: r for r in ledger.read(rm.LEDGER).values()
            if r["canonical"] == "true" and r["incident_key"]}


def render(rm):
    """Write every dossier's labels and facts from the ledger, where they differ."""
    rows = canonical_rows(rm)
    n = 0
    for path in rm.all_dossiers():
        meta, body = rm.read_dossier(path)
        row = rows.get(meta.get("mari_key"))
        if row and drift(rm, meta, row):
            rm.write_dossier_body(path, frontmatter_from(rm, meta, row), body)
            n += 1
    return n


# ------------------------------------------------------------------- sheets

def sheet_file(column, editable):
    """A column's name in the sheet file: `input_` before every column a person fills in,
    so the header alone says which cells ask for input."""
    return INPUT + column if column in editable else column


def sheet_column(name):
    """A header name -> the column it is: `input_scope_decision` -> `scope_decision`."""
    name = name.strip()
    return name[len(INPUT):] if name.startswith(INPUT) else name


def companions(path):
    """The files written beside a sheet: its snapshot (what the sheet showed when it was
    written, so a review sees what a person changed) and its help."""
    return {"snapshot": path.with_name(f".{path.stem}.snapshot.json"),
            "help": path.with_name(f"{path.stem}_help.txt")}


def book(rm, title, columns, rows, editable, choices, help_lines, snap_cols, path,
         typed=None):
    """Write a review sheet: a CSV file, UTF-8 with a byte-order mark so a spreadsheet
    program reads it as UTF-8, comma-separated. Every column a person fills in is named
    `input_<column>`. Beside it: the snapshot (hidden, a dot file) and the help, with the
    values each column takes. `typed` ({mari_key: {column: text}}): what a person typed on
    a row that was refused, shown again in the input cells; the snapshot keeps the
    ledger's values, so the next read sees it as typed and tries it again."""
    typed = typed or {}
    side = companions(path)
    rm.REVIEW.mkdir(parents=True, exist_ok=True)
    tmp = {k: p.with_name(p.name + ".tmp") for k, p in {"sheet": path, **side}.items()}
    with open(tmp["sheet"], "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([sheet_file(c, editable) for c in columns])
        for row in rows:
            shown = {**row, **{c: v for c, v in typed.get(row.get("mari_key"), {}).items()
                               if c in editable}}
            w.writerow([rm.clean(shown.get(c, "")) for c in columns])
        if not rows:
            w.writerow([rm.NOTHING_LEFT] + [""] * (len(columns) - 1))
    snap = {"sheet": title, "generated_on": rm.TODAY, "columns": snap_cols,
            "rows": {row["mari_key"]: {c: rm.clean(row.get(c, "")) for c in snap_cols}
                     for row in rows}}
    tmp["snapshot"].write_text(json.dumps(snap, ensure_ascii=False, indent=1) + "\n",
                               encoding="utf-8")
    lines = [f"{title}: {path.name}", ""]
    lines += [f"- {line}" for line in help_lines]
    lines += ["", f"Columns that ask for your input (named {INPUT}...): "
              + ", ".join(sheet_file(c, editable) for c in columns if c in editable) + "."]
    if choices:
        lines += ["", "Values each one takes:"]
        lines += [f"- {sheet_file(col, editable)}: {', '.join(allowed)}"
                  for col, allowed in choices.items()]
    tmp["help"].write_text("\n".join(lines) + "\n", encoding="utf-8")
    # the snapshot first: a sheet is never newer than the snapshot it is read against
    os.replace(tmp["snapshot"], side["snapshot"])
    os.replace(tmp["help"], side["help"])
    os.replace(tmp["sheet"], path)
    return path


def read_book(rm, cfg, needed):
    """(generated_on, rows, snapshot) of a filled sheet, None when there is none. The
    sheet is read as a spreadsheet program may have saved it: with or without the
    byte-order mark, and separated by commas or, as a Polish or German Excel saves CSV,
    by semicolons. Each row's cells are keyed by column, `input_` taken off."""
    path = rm.REVIEW / cfg["file"]
    if not path.exists():
        return None
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("it is not UTF-8 text: save it as CSV in UTF-8 (Excel: CSV UTF-8; "
                         "LibreOffice: character set Unicode UTF-8)") from None
    snap_path = companions(path)["snapshot"]
    try:
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(f"its snapshot {snap_path.name} is missing or unreadable, so what "
                         f"you changed cannot be told from what it showed; delete the "
                         f"sheet and run review to write it again") from None
    first = text.split("\n", 1)[0]
    delimiter = ";" if first.count(";") > first.count(",") else ","
    table = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    if not table:
        raise ValueError("it is empty: the header row is gone")
    head = {sheet_column(h): i for i, h in enumerate(table[0]) if h.strip()}
    for need in needed:
        if need not in head:
            raise ValueError(f"the column {need!r} ({INPUT}{need} if it asks for input) is "
                             f"gone from the header row")
    rows = []
    for n, r in enumerate(table[1:], 2):
        cells = {name: rm.cell_text(r[i] if i < len(r) else None) for name, i in head.items()}
        if cells.get("mari_key") and cells["mari_key"] != rm.NOTHING_LEFT:
            rows.append({"row": n, "id": cells["mari_key"], "cells": cells})
    snapshot = {k: {c: rm.cell_text(v) for c, v in r.items()}
                for k, r in (snap.get("rows") or {}).items()}
    return snap.get("generated_on", ""), rows, snapshot


# ------------------------------------------------------------- sheet 1: records

RECORDS_LEAD = ["mari_key", "source_id", "source_key", "ask", "needs_you", "title", "date",
                "url",
                "ma_proposed", "ma_why", "ma_decision",
                "harm_proposed", "harm_why", "harm_decision", "outcome",
                "duplicate_of_proposed", "duplicate_of_why", "duplicate_of_decision",
                "reason", "scope_basis"]
RECORDS_EDIT = ["ma_decision", "harm_decision", "duplicate_of_decision", "reason"]
RECORDS_SNAP = ["ma_proposed", "harm_proposed", "duplicate_of_proposed", "ma_decision",
                "harm_decision", "ask"]
SAVE_HELP = (
    "Save it as CSV, UTF-8, keeping the header row as it is (comma- or semicolon-separated "
    "both read). Close it, then run `python versions/0.3/pipeline/run.py review` or press Continue "
    "on the page. Excel turns a date such as 2026-06 into its own format when it saves: "
    "LibreOffice, or a text editor, keeps what you typed.")
RECORDS_HELP = [
    "Decide records: does each record show a multi-agent failure (Gate MA), did it do "
    "harm (Gate H), and is it one the index already holds?",
    "Fill in only the columns whose name starts with input_; every other column is for "
    "reading. Each label has a proposal (`*_proposed`), the reason for it (`*_why`) and "
    "your decision (`input_*_decision`). Write the proposed value to agree with it, or "
    "another. A blank decision is not agreement: the row comes back next time.",
    "input_ma_decision (Gate MA): yes, no or unclear. yes: the failure needed two or more "
    "AI agents, done or only possible; one agent could not have produced it. no: one "
    "agent, or many doing what one could. unclear: the source was read and does not say. "
    "docs/definitions.md, Gate MA.",
    "input_harm_decision (Gate H), needed where Gate MA is yes: done (the failure had its "
    "effect where it happened, in an experiment too), could (shown possible, stopped, "
    "disclosed, a near miss), none (the source shows nothing happened and nothing could) "
    "or unclear (the source does not say). Not read where Gate MA is no or unclear. "
    "docs/definitions.md, Gate H; review/cards/gate_h.md.",
    "outcome, for reading: what your two decisions give, by rule: incident (yes, done), "
    "hazard (yes, could), out_kept (yes, none), out (no), review (unclear). You never "
    "type it.",
    "input_duplicate_of_decision, needed for every record whose decisions make it an "
    "incident or a hazard: new (a dossier is made) or the MARI key of the incident it "
    "already is (the record joins that dossier); write the proposed one to agree with it.",
    "input_reason is optional; a line is worth writing. It goes into the log, also on a "
    "decided row whose decision you leave as it is (label reason); on an incident's row "
    "(ask incident) it is added to the dossier's scope basis, with or without new "
    "decisions.",
    "scope_basis, for reading: why the scope is what it is now. For an incident, its "
    "dossier's multi_agent_basis; for a decided record, the reason logged with the "
    "decision.",
    "needs_you: a decided Gate H (done, inferred from an older scope `in`, no log row of "
    "its own) that differs from the pipeline's current proposal; a Gate MA from an older "
    "scope decision was your own judgement and is not flagged. Decide it again, to the proposed value or to another, and it is logged as "
    "yours. To keep the migrated value, leave the cell as it shows and write why in "
    "input_reason: that is logged as your decision and the flag clears. Without a reason "
    "a cell left as it shows is no decision, and the flag stays.",
    "ask: yes = decide this; check = the rules leave it out, decide only to sample-check "
    "them; duplicate = you decided it in, it still needs duplicate_of; decided = decided "
    "before and in no incident: its decision shows, change it to decide again (the log "
    "keeps the old one); incident = the record of an incident whose decisions leave it out "
    "of the index, which is not on sheet 2: its decisions show, change them to make it an "
    "incident or a hazard and put it back on sheet 2 (duplicate_of is not asked: it "
    "already is that incident).",
    "Right of input_reason: everything the pipeline extracted for the record (the "
    "model's answers with quotes, the rules' steps, the reading of the source).",
    SAVE_HELP,
]


def incident_outcome(rm, row):
    """The outcome of an incident's decided gates (its canonical ledger row), None where
    Gate MA is not decided. Gate MA yes with Gate H undecided is review. The stakes are
    the person's on sheet 2, else extract_gate's proposal."""
    return outcome(rm, row.get("incident_ma_decision", ""), row.get("incident_harm_decision", ""),
                   effective(row, "stakes"))


def incident_left(row):
    """Did a person decide this incident (its canonical ledger row) out of the index: Gate
    MA no or unclear, or Gate MA yes and Gate H none or unclear? Then it is not in the
    index and not on sheet 2. Gate MA yes with Gate H undecided stays: sheet 2 asks it."""
    ma, harm = row.get("incident_ma_decision"), row.get("incident_harm_decision")
    return ma in ("no", "unclear") or (ma == "yes" and harm in ("none", "unclear"))


def records_state(rm, records=None):
    """The records sheet 1 lists: record_key -> ask (yes, check, duplicate, decided,
    incident). Every record with a verdict that is in no incident: the undecided ones to
    decide, the decided ones so a decision can be changed. And the canonical record of
    every incident decided out or unclear (`incident`): its scope is the incident's."""
    rows = ledger.read(rm.LEDGER)
    dec = record_decisions(rm)
    gates = rm.proposal_rows("extract_gate")
    out = {}
    for key, r in rows.items():
        if r["incident_key"]:
            # an incident a person put out of scope, or unclear, is not on sheet 2; its
            # canonical record is listed here, decided, so its scope can be changed
            if r["canonical"] == "true" and incident_left(r):
                out[key] = "incident"
            continue
        if not (r["rules_status"] or r["source_id"] == rm.MANUAL):
            continue
        d = dec.get(key, {})
        if d.get("ma") is None:
            say = r["ma_proposed"]
            conf = (gates.get(rm.split_key(key)) or {}).get("confidence")
            out[key] = "yes" if say == "yes" or conf == "low" else "check"
        elif record_outcome(rm, d, r["gate_stakes"]) in rm.rules.ADMITTED \
                and "duplicate_of" not in d \
                and "dossier" not in d:
            out[key] = "duplicate"
        else:
            out[key] = "decided"
    return out


def records_rows(rm, state, records):
    evidence = {r["_pair"]: r for r in rm.scope_sheet_rows(
        {**rm.review_state(records), "scope_shown": sorted(state, key=rm.natural)}, records)}
    rows = ledger.read(rm.LEDGER)
    dec = record_decisions(rm)
    out = []
    order = {"yes": 0, "duplicate": 0, "check": 1, "decided": 2, "incident": 2}
    inc_log = newest(read_log(rm, "incident"))
    # built once: it reads every dossier, so one per row made a review take 20 minutes
    index = rm.mari_index()
    for key in sorted(state, key=lambda k: (order[state[k]], rm.natural(k))):
        r, pair = rows[key], rm.split_key(key)
        row = dict(evidence.get(pair, {}))
        row.update({**rm.key_fields(pair, index), "ask": state[key], "title": r["title"],
                    "date": r["date"], "url": r["url"],
                    "ma_proposed": r["ma_proposed"], "ma_why": r["ma_why"],
                    "harm_proposed": r["harm_proposed"], "harm_why": r["harm_why"],
                    "duplicate_of_proposed": r["duplicate_of_proposed"],
                    "duplicate_of_why": r["duplicate_of_why"]})
        if state[key] in ("duplicate", "decided"):
            row["ma_decision"] = dec[key]["ma"]["final"]
            row["harm_decision"] = (dec[key].get("harm") or {}).get("final", "")
            row["outcome"] = record_outcome(rm, dec[key], r["gate_stakes"]) or ""
            said = dec[key]["ma"]
            # only Gate H is flagged: a Gate MA from an old scope row was the curator's
            # own judgement; the harm `done` was inferred from scope `in`
            row["needs_you"] = " | ".join(migrated_gate_disagreements(
                [("harm", (dec[key].get("harm") or {}).get("final", ""), r["harm_proposed"],
                  not (dec[key].get("harm") or {}).get("_from_scope")
                  and (dec[key].get("harm") or {}).get("reason") != rm.HAND_ADDED_REASON)]))
            row["scope_basis"] = (f"{said['final']} on {said['decided_on'] or 'an earlier '
                                  'sheet'}: {said['reason']}" if said.get("reason")
                                  else f"{said['final']}, no reason given")
            # a reason logged later, with the decision kept
            note = dec[key].get("reason")
            if note and note["decided_on"] >= (said.get("decided_on") or ""):
                row["scope_basis"] = (row["scope_basis"].rstrip(" .") + ". Then on "
                                      f"{note['decided_on']}: {note['reason']}")
        elif state[key] == "incident":
            meta, _ = rm.read_dossier(rm.dossier_path(r["incident_key"]))
            row["scope_basis"] = meta.get("multi_agent_basis") or "no basis written"
            # the incident's gates, decided on sheet 2 or here; it already is an incident,
            # so there is no duplicate_of to decide
            row["ma_proposed"] = r["incident_ma_proposed"]
            row["harm_proposed"] = r["incident_harm_proposed"]
            row["ma_decision"] = r["incident_ma_decision"]
            row["harm_decision"] = r["incident_harm_decision"]
            row["outcome"] = incident_outcome(rm, r) or ""
            row["needs_you"] = " | ".join(migrated_gate_disagreements(
                [i for i in incident_gate_items(r, inc_log) if i[0] == "harm"]))
            row["duplicate_of_proposed"] = r["incident_key"]
            row["duplicate_of_why"] = (f"it is incident {r['incident_key']}, decided "
                                       f"{row['outcome']}: change its decisions to make it an "
                                       f"incident or a hazard and put it back on sheet 2")
        out.append(row)
    return out


def records_columns(rm):
    tail = [c for c in rm.SCOPE_COLUMNS if c not in RECORDS_LEAD
            and c not in ("rules_say", "decision", "ask")]
    return RECORDS_LEAD + tail


def write_records_sheet(rm, records, typed=None):
    state = records_state(rm, records)
    rows = records_rows(rm, state, records)
    book(rm, RECORDS["title"], records_columns(rm), rows, RECORDS_EDIT,
         {"ma_decision": GATE_MA, "harm_decision": GATE_H}, RECORDS_HELP, RECORDS_SNAP,
         rm.REVIEW / RECORDS["file"], typed)
    return state


def unread_edits(rm, cfg, editable):
    """What a person typed on a sheet that no review has read yet: {mari_key: {column:
    text}}, the editable cells that differ from the sheet's snapshot (a column the
    snapshot lacks counts when it is filled, unless it is a fact the sheet showed for
    reading only when it was written). {} when there is no sheet."""
    got = read_book(rm, cfg, ["mari_key"])
    if got is None:
        return {}
    _, rows, snapshot = got
    out = {}
    for r in rows:
        snap, c = snapshot.get(r["id"], {}), r["cells"]
        typed = {}
        for col in editable:
            text = c.get(col, "")
            if col in snap:
                if text != snap[col]:
                    typed[col] = text
            elif text and col not in FACTS:
                typed[col] = text
        if typed:
            out[r["id"]] = typed
    return out


def sheet_is_open(rm, cfg):
    """LibreOffice and Excel leave a lock file beside a workbook they hold open."""
    path = rm.REVIEW / cfg["file"]
    return any(p.exists() for p in (path.with_name(f".~lock.{path.name}#"),
                                    path.with_name(f"~${path.name}")))


def resolve(cell, proposed_now, proposed_then, allowed=None):
    """A decision cell -> (final, decision as logged). Raises ValueError."""
    text = cell.strip()
    if text.lower() == "ok":
        if proposed_now != proposed_then:
            raise ValueError(f"ok given to {proposed_then!r}, but the proposal is now "
                             f"{proposed_now!r}")
        if not proposed_now:
            raise ValueError("ok, but nothing is proposed")
        return proposed_now, "ok"
    if allowed is not None and text.lower() not in allowed:
        raise ValueError(f"{text!r} is not one of {', '.join(allowed)}")
    return (text.lower() if allowed is not None else text), text


def read_records_sheet(rm, records):
    """Read sheet 1: log the decisions, make the dossiers of `in` + `new`, join the
    records decided duplicates to their incident. Returns (decided, fresh incidents)."""
    got = read_book(rm, RECORDS, ["mari_key"] + RECORDS_EDIT)
    if got is None:
        return 0, {}
    generated, rows, snapshot = got
    state = records_state(rm, records)
    ledger_rows = ledger.read(rm.LEDGER)
    _, by_key = rm.mari_index()
    incidents = {p.stem for p in rm.all_dossiers()}
    logged, fresh, seen = [], {}, set()
    context = rm.load_context()
    made = []
    for r in rows:
        c, mari = r["cells"], r["id"]
        # A decision shown because it was made before is not made again by being there.
        ma_cell, harm_cell = c.get("ma_decision", ""), c.get("harm_decision", "")
        ma_then = (snapshot.get(mari) or {}).get("ma_decision", "")
        harm_then = (snapshot.get(mari) or {}).get("harm_decision", "")
        # an incident's row (ask incident) is also read for a reason alone
        if ma_cell == ma_then and harm_cell == harm_then \
                and not c.get("duplicate_of_decision") and not (
                c.get("reason") and (snapshot.get(mari) or {}).get("ask") == "incident"):
            # a reason written on a decided record, its decision kept, is still logged
            if c.get("reason") and ma_then:
                where = f"{RECORDS['file']} row {r['row']} {mari}"
                kept = keep_migrated_record_gates(rm, by_key.get(mari), state, ledger_rows,
                                                  c["reason"], mari, generated, where)
                logged += [None] * (kept or log_record_reason(
                    rm, mari, c["reason"], by_key, state, generated, where))
            continue
        where = f"{RECORDS['file']} row {r['row']} {mari}"
        pair = by_key.get(mari)
        key = rm.record_key(*pair) if pair else ""
        snap = snapshot.get(mari)
        if not pair or key not in state or snap is None or key in seen:
            rm.info(f"  warn  {where}: not a record this sheet asks about now (decided, "
                    f"in a dossier, or on the sheet twice); not read")
            continue
        seen.add(key)
        lr = ledger_rows[key]
        if state[key] == "incident":
            n = decide_incident_gates(rm, lr, ma_cell, harm_cell, snap, c, generated, where)
            logged += [None] * n
            continue
        try:
            ma, ma_dec, harm, harm_dec = read_gates(ma_cell, ma_then, harm_cell, harm_then,
                                                    lr, snap)
            result = outcome(rm, ma, harm, lr["gate_stakes"])
            in_index = result in rm.rules.ADMITTED
            if not (ma_dec or harm_dec) and not in_index:
                raise ValueError(f"duplicate_of is only for a record whose decisions make it "
                                 f"an incident or a hazard; this one is {result}")
            dup = dup_dec = None
            if in_index:
                if not c.get("duplicate_of_decision"):
                    raise ValueError(f"decided {result}, but duplicate_of_decision is blank: "
                                     f"write new, an existing MARI key, or ok")
                dup, dup_dec = resolve(c["duplicate_of_decision"], lr["duplicate_of_proposed"],
                                       snap.get("duplicate_of_proposed", ""))
                dup = dup.upper() if dup.upper().startswith("MARI-") else dup.lower()
                if dup != "new" and dup not in incidents:
                    raise ValueError(f"duplicate_of {dup!r} is neither new nor an incident")
        except ValueError as e:
            rm.info(f"  warn  {where}: {e}. Not logged; the record comes back.")
            continue
        base = {"mari_key": mari, "reason": c.get("reason", ""), "decided_on": rm.TODAY,
                "sheet_generated_on": generated}
        new_rows = []
        if ma_dec is not None:
            new_rows.append({**base, "label": "ma", "proposed": lr["ma_proposed"],
                             "decision": ma_dec, "final": ma})
        if harm_dec is not None:
            new_rows.append({**base, "label": "harm", "proposed": lr["harm_proposed"],
                             "decision": harm_dec, "final": harm})
        if ma_dec is not None and ma != "yes" and harm_dec is None \
                and record_decisions(rm).get(key, {}).get("harm"):
            new_rows.append({**base, "label": "harm", "proposed": lr["harm_proposed"],
                             "decision": "", "final": "", "reason": cleared_reason(ma)})
        gates = [x for x in new_rows if x["label"] in ("ma", "harm")]
        if dup is not None:
            new_rows.append({**base, "label": "duplicate_of",
                             "proposed": lr["duplicate_of_proposed"], "decision": dup_dec,
                             "final": dup})
        # act before logging: a refused promote leaves the record on the sheet
        if dup == "new":
            append_log(rm, "record", gates)
            try:
                doc_id = rm.promote_one(key, records, context, made)
            except rm.PromoteRefused as e:
                rm.info(f"  warn  {where}: no dossier made: {e} Its duplicate_of is not "
                        f"logged; it comes back.")
                logged += gates
                continue
            if not doc_id:
                # its dossier exists already (made by hand, say): `new` made nothing, so
                # it is not logged, and the record comes back once review has placed it
                rm.info(f"  warn  {where}: its dossier exists already, so no new one was "
                        f"made. Its duplicate_of is not logged; it comes back.")
                logged += gates
                continue
            else:
                made.append(doc_id)
                incidents.add(doc_id)   # a later row of this sheet may name it
                dpath = rm.dossier_path(doc_id)
                dmeta, dbody = rm.read_dossier(dpath)
                said = record_decisions(rm).get(key, {}).get("ma", {})
                why = (c.get("reason") or said.get("reason") or "").strip()
                dmeta["multi_agent_basis"] = sentence(
                    f"Gate MA `{ma}`, Gate H `{harm}` ({result}) decided by a person on "
                    f"sheet 1 on {said.get('decided_on') or rm.TODAY}"
                    + (f": {why}" if why else "; no reason given"))
                rm.write_dossier_body(dpath, dmeta, dbody)
                fresh[doc_id] = new_incident(rm, pair, lr,
                                             rm.proposal_rows("assign_instances").get(pair),
                                             records.get(pair, {}))
            append_log(rm, "record", [x for x in new_rows if x["label"] == "duplicate_of"])
        else:
            if dup:
                join_incident(rm, dup, pair, records.get(pair, {}))
            append_log(rm, "record", new_rows)
        logged += new_rows
        rm.info(f"  ok    {mari}: " + ", ".join(f"{x['label']} {x['final']}" for x in new_rows))
    return len(logged), fresh


def read_gates(ma_cell, ma_then, harm_cell, harm_then, lr, snap):
    """Sheet 1's two gate cells -> (ma, its decision as logged or None, harm, its decision
    or None). A cell left as the sheet showed it is no new decision. Gate H is read only
    where Gate MA is yes, and is then required. Raises ValueError."""
    if ma_then and ma_cell == ma_then:
        ma, ma_dec = ma_then, None
    else:
        ma, ma_dec = resolve(ma_cell, lr["ma_proposed"], snap.get("ma_proposed", ""), GATE_MA)
    if ma != "yes":
        return ma, ma_dec, "", None
    if harm_then and harm_cell == harm_then:
        return ma, ma_dec, harm_then, None
    if not harm_cell.strip():
        raise ValueError("Gate MA is yes, but harm_decision is blank: write done, could, "
                         "none, unclear, or ok")
    harm, harm_dec = resolve(harm_cell, lr["harm_proposed"], snap.get("harm_proposed", ""),
                             GATE_H)
    return ma, ma_dec, harm, harm_dec


def keep_migrated_record_gates(rm, pair, state, ledger_rows, reason, mari, generated, where):
    """Sheet 1, a decided record whose Gate MA or Gate H came from the 0.2.5 migration and
    differs from the proposal (needs_you names it), left as it shows with a reason: each
    such decision is logged as the person's own, with the reason, so it is no longer
    migrated. Returns the number of log rows written; 0 where nothing is migrated."""
    key = rm.record_key(*pair) if pair else ""
    if state.get(key) not in ("decided", "duplicate"):
        return 0
    lr, dec = ledger_rows[key], record_decisions(rm).get(key, {})
    rows = []
    for label in ("harm",):      # a Gate MA from an old scope row was the curator's own
        x = dec.get(label) or {}
        if x.get("_from_scope") and migrated_gate_disagreements(
                [(label, x["final"], lr[f"{label}_proposed"], False)]):
            rows.append({"mari_key": mari, "label": label, "proposed": lr[f"{label}_proposed"],
                         "decision": x["final"], "final": x["final"], "reason": reason.strip(),
                         "decided_on": rm.TODAY, "sheet_generated_on": generated})
    append_log(rm, "record", rows)
    for x in rows:
        rm.info(f"  ok    {mari}: {x['label']} {x['final']} kept, logged as a decision")
    return len(rows)


def log_record_reason(rm, mari, reason, by_key, state, generated, where):
    """Sheet 1, a decided record whose decision was left as it was but given a reason: the
    reason is logged under label `reason`, unless it is the newest one already logged for
    the record. Returns the number of log rows written."""
    reason = reason.strip()
    pair = by_key.get(mari)
    if not pair or state.get(rm.record_key(*pair)) != "decided":
        rm.info(f"  warn  {where}: not a decided record this sheet shows now; its reason is "
                f"not read")
        return 0
    said = [r["reason"].strip() for r in read_log(rm, "record")
            if r["mari_key"] == mari and r["label"] in ("scope", "ma", "harm", "reason")]
    if said and said[-1] == reason:
        rm.info(f"  note  {where}: the reason is the one already written; not added again")
        return 0
    append_log(rm, "record", [{"mari_key": mari, "label": "reason", "proposed": "",
                               "decision": reason, "final": reason, "reason": reason,
                               "decided_on": rm.TODAY, "sheet_generated_on": generated}])
    rm.info(f"  ok    {mari}: reason logged, decision kept")
    return 1


def decide_incident_gates(rm, lr, ma_cell, harm_cell, snap, c, generated, where):
    """Sheet 1, the row of an incident whose decisions leave it out of the index. New
    gate decisions are the incident's: they go into the incident log and the incident's
    ledger columns (render writes the dossier's labels); an incident or a hazard puts it
    back on sheet 2. A reason, with or without new decisions, is added to the dossier's
    scope basis and logged. Returns the number of log rows written."""
    inc = lr["incident_key"]
    if lr["incident_ma_decision"] != snap.get("ma_decision", "") \
            or lr["incident_harm_decision"] != snap.get("harm_decision", ""):
        rm.info(f"  warn  {where}: the gates of {inc} were decided again after the sheet was "
                f"written; not read, the record comes back")
        return 0
    if c.get("duplicate_of_decision"):
        rm.info(f"  warn  {where}: it already is incident {inc}, so duplicate_of_decision is "
                f"not read")
    if not ma_cell.strip():
        rm.info(f"  warn  {where}: a decision is not taken back by blanking it; write yes, "
                f"no or unclear. Not read")
        return 0
    lr_view = {"ma_proposed": lr["incident_ma_proposed"],
               "harm_proposed": lr["incident_harm_proposed"]}
    try:
        ma, ma_dec, harm, harm_dec = read_gates(
            ma_cell, lr["incident_ma_decision"], harm_cell, lr["incident_harm_decision"],
            lr_view, snap)
    except ValueError as e:
        rm.info(f"  warn  {where}: {e}. Not logged; the record comes back.")
        return 0
    if ma_dec is not None and ma == lr["incident_ma_decision"]:
        ma_dec = None
    if harm_dec is not None and harm == lr["incident_harm_decision"]:
        harm_dec = None
    changed = ma_dec is not None or harm_dec is not None
    reason = (c.get("reason") or "").strip()
    said = {k: r["final"] for k, r in newest(read_log(rm, "incident")).items()}
    # a migrated decision left as it shows, with a reason: the person's, logged
    kept = [(label, value, ma_dec if label == "incident_ma" else harm_dec)
            for label, value in (("incident_harm", harm),)   # sheet 1 flags only Gate H
            if reason and value and migrated_gate_disagreements(
                [(label, value, lr[f"{label}_proposed"], (inc, label) in said)])
            and value == lr[f"{label}_decision"]
            and (ma_dec if label == "incident_ma" else harm_dec) is None]
    if reason and not changed and not kept \
            and reason == said.get((inc, "reason"), "").strip():
        rm.info(f"  note  {where}: the reason is the one already written; not added again")
        reason = ""
    if not changed and not reason:
        return 0
    base = {"mari_key": inc, "reason": reason, "decided_on": rm.TODAY,
            "sheet_generated_on": generated}
    rows = []
    result = outcome(rm, ma, harm, effective(lr, "stakes"))
    if changed:
        values = {col: lr[col] for col in ledger.INCIDENT_COLUMNS}
        values.update(incident_ma_decision=ma, incident_harm_decision=harm)
        values["incident_outcome"] = incident_outcome(rm, values) or ""
        ledger.write(rm.LEDGER, "incidents", {lr[ledger.KEY]: values}, keep_absent=True)
        if ma_dec is not None:
            rows.append({**base, "label": "incident_ma", "proposed": lr["incident_ma_proposed"],
                         "decision": ma_dec, "final": ma})
        if harm_dec is not None:
            rows.append({**base, "label": "incident_harm",
                         "proposed": lr["incident_harm_proposed"], "decision": harm_dec,
                         "final": harm})
        elif ma_dec is not None and ma != "yes" and lr["incident_harm_decision"]:
            rows.append({**base, "label": "incident_harm",
                         "proposed": lr["incident_harm_proposed"], "decision": "",
                         "final": "", "reason": cleared_reason(ma)})
    for label, value, _ in kept:
        rows.append({**base, "label": label, "proposed": lr[f"{label}_proposed"],
                     "decision": value, "final": value})
    if reason:
        rows.append({**base, "label": "reason", "proposed": "", "decision": reason,
                     "final": reason})
    append_log(rm, "incident", rows)
    path = rm.dossier_path(inc)
    meta, body = rm.read_dossier(path)
    meta["multi_agent_basis"], retired = scope_basis(
        rm, meta.get("multi_agent_basis"), 1,
        gates_said(ma, harm, result) if changed else None, reason)
    body = rm.to_history(body, "multi_agent_basis", retired)
    rm.write_dossier_body(path, meta, body)
    rm.info(f"  ok    {inc}: " + ", ".join(
        [f"{gates_said(ma, harm, result)}, decided on sheet 1"
         + (": back on sheet 2" if result in rm.rules.ADMITTED else "")] * changed
        + ["scope reason added to the dossier"] * bool(reason)))
    return len(rows)


def gates_said(ma, harm, result):
    """'Gate MA `yes`, Gate H `could` (hazard)': the gates as a dossier's basis says them."""
    return f"Gate MA `{ma}`" + (f", Gate H `{harm}`" if ma == "yes" else "") + f" ({result})"


def scope_basis(rm, basis, sheet, scope, reason):
    """(basis, retired): a dossier's multi_agent_basis as it stands now, and the text it
    takes out of force. A new scope decision starts the basis afresh, with the reason if one
    was given, and retires the old one, which goes to ## Notes history; a reason alone is
    added to the decision in force."""
    if scope:
        said = f"{scope} decided by a person on sheet {sheet} on {rm.TODAY}"
        said += f": {reason.strip()}" if reason and reason.strip() else "; no reason given"
    else:
        said = f"Scope reason given by a person on sheet {sheet} on {rm.TODAY}: {reason.strip()}"
    if scope:
        return sentence(said), (basis or "").strip()
    return f"{sentence(basis or '')} {sentence(said)}".strip(), ""


def sentence(text):
    """The text ending in exactly one full stop (or its own ? or !); "" stays ""."""
    text = (text or "").strip().rstrip(".").rstrip()
    return text if not text or text[-1] in "?!" else text + "."


def join_incident(rm, inc, pair, rec):
    """Add a record to an incident's dossier as a further source. An AIID record joining
    an incident no AIID record attests becomes its canonical record (check's rule): the
    incident keeps its MARI key, and place_incidents moves its values to the new row."""
    path = rm.dossier_path(inc)
    meta, body = rm.read_dossier(path)
    meta["sources"] = list(meta.get("sources") or []) + [
        {"source_id": pair[0], "record_id": pair[1], "url": rec.get("url", ""),
         "first_seen": rm.TODAY}]
    if pair[0] == rm.MA_SOURCE and meta.get("canonical_source") != rm.MA_SOURCE:
        rm.info(f"  note  {inc}: {rm.record_key(*pair)} is its first AIID record, so it is "
                f"now the canonical source (was {meta.get('canonical_source')!r})")
        meta["canonical_source"] = pair[0]
        meta["source_key"] = rm.source_key(*pair)
    body = rm.add_to_section(body, "Sources", f"- {pair[0]}: {rec.get('url', '')}") or body
    rm.write_dossier_body(path, meta, body)
    rm.info(f"  ok    {rm.record_key(*pair)} joins {inc} as a further source")


def merge_incidents(rm, gone, kept, reason):
    """Make the incident `gone` part of the incident `kept`: one event, two dossiers. A
    person decides it (`run.py merge`); this step only carries it out.

    - every source of `gone` joins `kept`, with its first_seen;
    - each of those records gets a `duplicate_of` row naming `kept` in the record log,
      with the reason, so the decision is replayed like one made on sheet 1;
    - `gone`'s dossier moves, word for word, to incidents/merged/, with the merge noted in
      its ## Notes history. Its key is never used again.

    `kept` keeps its labels, facts and prose. Raises ValueError and writes nothing where
    the two cannot be merged."""
    if gone == kept:
        raise ValueError(f"{gone} cannot be merged into itself")
    if not (reason or "").strip():
        raise ValueError("a merge needs a reason")
    gone_path, kept_path = rm.dossier_path(gone), rm.dossier_path(kept)
    for inc, path in ((gone, gone_path), (kept, kept_path)):
        if not path.exists():
            raise ValueError(f"{inc} has no dossier in {path.parent.name}/")
    g_meta, g_body = rm.read_dossier(gone_path)
    k_meta, k_body = rm.read_dossier(kept_path)
    pair_of = lambda s: (s.get("source_id"), str(s.get("record_id")))
    moving = list(g_meta.get("sources") or [])
    if any(s.get("source_id") == rm.MA_SOURCE for s in moving) \
            and k_meta.get("canonical_source") != rm.MA_SOURCE:
        raise ValueError(f"{gone} has an AIID record and {kept} has none: merge {kept} into "
                         f"{gone} instead, so the AIID record stays canonical")
    keys = {(r["source_id"], str(r["source_record_id"])): r["mari_key"]
            for r in rm.read_mari_registry()}
    unknown = [pair_of(s) for s in moving if pair_of(s) not in keys]
    if unknown:
        raise ValueError(f"{gone}: no MARI key for {unknown[0]}")
    has = {pair_of(s) for s in k_meta.get("sources") or []}
    new = [s for s in moving if pair_of(s) not in has]
    k_meta["sources"] = list(k_meta.get("sources") or []) + new
    for s in new:
        k_body = rm.add_to_section(k_body, "Sources",
                                   f"- {s['source_id']}: {s.get('url', '')}") or k_body
    said = sentence(reason)
    g_body = rm.add_to_section(g_body, rm.HISTORY, f"**Merged into {kept}, {rm.TODAY}.** {said}") \
        or g_body.rstrip() + f"\n\n## {rm.HISTORY}\n\n**Merged into {kept}, {rm.TODAY}.** {said}\n"
    merged = gone_path.parent / "merged" / gone_path.name
    merged.parent.mkdir(exist_ok=True)
    rm.write_dossier_body(kept_path, k_meta, k_body)
    rm.write_dossier_body(merged, g_meta, g_body)
    gone_path.unlink()
    append_log(rm, "record", [
        {"mari_key": keys[pair_of(s)], "label": "duplicate_of", "proposed": "",
         "decision": kept, "final": kept, "reason": reason.strip(), "decided_on": rm.TODAY}
        for s in moving])
    rm.info(f"  ok    {gone} merged into {kept}: {len(new)} source(s) joined; its dossier is "
            f"kept in {merged.parent.relative_to(rm.ROOT)}/")


def merged_incidents(rm):
    """The keys of the incidents merged into another one: their log rows stay valid."""
    folder = rm.INCIDENTS / "merged"
    return {p.stem for p in folder.glob("*.md")} if folder.exists() else set()


# ----------------------------------------------------------- sheet 2: incidents

INCIDENT_HELP = [
    "Decide incidents: confirm or correct each incident's labels and facts.",
    "Only incidents and hazards, or events not yet decided, are listed. Decide Gate MA no "
    "or unclear, or Gate H none or unclear, and it leaves this sheet on the next run: its "
    "record shows on sheet 1 (ask = incident), where its decisions can be changed back.",
    "needs_you: start here. It names what on the row wants your judgement: a label with "
    "no proposal, a Gate MA or Gate H decided in the 0.2.5 migration (no log row of its "
    "own) that differs from the proposal (to keep that decision, leave its cell as it shows "
    "and write why in input_reason; that is logged as your decision and clears the flag), "
    "or risk factors that rest on less than a quoted finding (an "
    "instance's factor the classifier did not find, factors found only possible). RF7 "
    "presumed on an attack is the rule's answer and asks nothing by itself. A blank needs_you means every open proposal can be agreed as "
    "it stands: write ok, or the proposed value, in its decision cell.",
    "Fill in only the columns whose name starts with input_; every other column is for "
    "reading. For each label - incident_ma, incident_ma_basis, incident_harm, stakes, "
    "failure_mode, instances, evidence_type, "
    "attack_kind, actor_count, interaction_kind - the proposal (`*_proposed`), its "
    "reason (`*_why`), and your decision (`input_*_decision`). Write the proposed value "
    "to agree with it, or another. A decision you made before shows as its value; change "
    "it to change the label. A blank decision is not agreement.",
    "incident_ma (Gate MA): yes, no or unclear. incident_ma_basis: shown (the source "
    "shows the agents needed) or presumed (the multiplicity rule on an attack whose "
    "multiplicity is unreported). incident_harm (Gate H): done, could, none or unclear. "
    "stakes: real, simulated or none - what the setting put at stake (people, money, "
    "data or working systems are real stakes); proposed from extract_gate. "
    "The outcome follows by rule: yes and done on real stakes an incident, yes and done on "
    "simulated stakes or none a hazard, yes and could a hazard (2026-12-16). "
    "failure_mode: FM1, FM2, FM3, or none. "
    "instances: ids separated by ';' (versions/0.3/taxonomy/instances.csv), or none. "
    "evidence_type: real_world, synthetic, lab, theoretical.",
    "attack_kind: cyberattack, social_engineering, none (no adversary) or unclear; "
    "proposed by rule from whether extract_gate made the record a security record: none "
    "when it did not; which kind of attack is a person's call. actor_count: a "
    "whole number, a lower bound such as 100+ (at least 100 agents) when the source gives "
    "no count, or unclear. interaction_kind: communication, one-acting-on-another, "
    "orchestration, shared-environment, none or unclear. Both proposed by the "
    "describe_incident prompt, else from extract_gate. All values: versions/0.3/docs/taxonomy.md.",
    "risk_factors: RF ids separated by ';' (versions/0.3/taxonomy/risks.csv), or none. Proposed by "
    "the assess_risk_factors prompt: the factors with a property the text shows happening, "
    "quoted, whether or not it is shown to have led to the harm (curator, 2026-12-06); "
    "risk_factors_why says which contributed and which only occurred, and lists the "
    "possible ones. An instance's factor is a "
    "candidate, never the answer (definitions.md, Instances). risk_factors_presumed, for "
    "reading: RF7 on an attack (attack_kind cyberattack or social_engineering) whose "
    "risk_factors do not hold it; it goes when RF7 is decided in.",
    "failure_mode_proposed_names and instances_proposed_names repeat the proposal with "
    "each id's name, for reading only; the decision takes ids.",
    "input_checked_against, input_check_note, input_last_verified, input_incident_title, "
    "input_occurrence_date, input_systems and input_instances_presumed show their "
    "current value: change a cell to change it. systems and instances_presumed are lists "
    "separated by ';'.",
    "url is the first record's address, for reading. input_primary_url, blank until you "
    "fill it: the primary source you checked the incident against (https://...). It goes "
    "into the dossier as primary_url; the records' own addresses stay in its sources.",
    "input_instances_presumed: the rules set it when the dossier is made (I28; I29 for a "
    "fleet attack whose mechanism the source does not state). It is either empty or I28; "
    "I29; empty it when a source settles the mechanism.",
    "input_primary_source_kind: what kind of source the incident rests on, the best one "
    "you checked: peer_reviewed, preprint, official_report, operator_report, investigation, "
    "vendor_report, researcher_disclosure, press_release, news or none "
    "(versions/0.3/taxonomy/source_kinds.csv). A description, not a score.",
    "input_external_record_check: does the record the incident came from (AIID, the "
    "Agent Incident Registry) agree with the primary source? matches, departs or "
    "not_checked; blank is not_checked. For departs, input_external_record_departure "
    "says in one sentence what the record gets wrong (\"calls them anti-vandalism bots; "
    "the study found interlanguage-link bots\"). The report counts these.",
    "input_checked_against: what you checked the incident's claims against. primary_full "
    "(the primary source, read in full), primary_partial (the primary, read in part: a "
    "paywall, a page that would not load), secondary_only (only reports of it) or "
    "not_checked. It says what was read, not how sure we are. input_check_note: one "
    "sentence on one line, about 160 characters, saying what was read and what is still "
    "unconfirmed; the report shows it beside the check.",
    "input_reason goes into the incident's scope basis, or only into the log when the row "
    "changes other labels. input_verification_note is the whole note in force: it replaces "
    "## Verification notes, and the note before it moves to ## Notes history. Raising checked_against sets last_verified "
    "to today unless you set it.",
    "A row that would break a dossier rule (run.py check) is not written. An edit to a value "
    "or a decision that changed after the sheet was written is refused. A refused row "
    "keeps what you typed on the fresh sheet, so you can correct it.",
    SAVE_HELP,
]


# the labels whose values are ids: the sheet shows each proposed id with its name too
NAMED = ("failure_mode", "instances", "risk_factors")
# the labels whose decision cell shows its id with its name (4.2 Cyberattacks, ...), and
# takes the id, the name or both
NAMED_DECISION = ()


def sheet2_columns():
    cols = ["mari_key", "title", "needs_you", "url"]
    for label in LABELS:
        cols.append(f"{label}_proposed")
        if label in NAMED:
            cols.append(f"{label}_proposed_names")
        cols += [f"{label}_why", f"{label}_decision"]
    return cols + list(FACTS) + SHOWN + NOTES


def taxonomy_names(rm):
    """{id: name} for every failure mode and instance: FM3 -> Collusion."""
    names = {r["risk_id"]: r["risk"] for r in rm.read_csv(rm.TAXONOMY / "risks.csv")}
    names.update({r["instance_id"]: r["instance"]
                  for r in rm.read_csv(rm.TAXONOMY / "instances.csv")})
    return names


def with_names(value, names):
    """'I26; I28' -> 'I26 Emergent ...; I28 Swarm Attacks'; an unknown id is shown as is."""
    ids = [v.strip() for v in str(value or "").split(";") if v.strip()]
    return "; ".join(f"{i} {names[i]}" if i in names else i for i in ids)


def shown_decision(label, r, names):
    """What the decision cell shows: blank when undecided, else the value, with its name
    for a label in NAMED_DECISION."""
    v = r[f"{label}_decision"]
    if not v:
        return ""
    return with_names(v, names) if label in NAMED_DECISION else v


def migrated_gate_disagreements(items):
    """A decided Gate IN label that differs from the current proposal, where the decision
    has no log row of its own: it came from the 0.2.5 migration's reading of a scope
    decision (SCOPE_AS_GATES), which a person never made for this label. `items` is
    [(name, decided, proposed, has_own_row)]; the phrases name each: "harm: decided done
    (migrated), proposed could". A blank proposal is no disagreement."""
    return [f"{name}: decided {d} (migrated), proposed {p}; to keep it, write why in "
            f"input_reason"
            for name, d, p, own in items if d and p and d != p and not own]


def incident_gate_items(r, logged):
    """The Gate IN labels of an incident's ledger row, for migrated_gate_disagreements."""
    inc = r["incident_key"]
    return [(name, r[f"{label}_decision"], r[f"{label}_proposed"],
             (inc, label) in logged)
            for name, label in (("ma", "incident_ma"), ("harm", "incident_harm"))]


def needs_you(rm, inc, r, logged=None):
    """What on this row wants a person's judgement, in short phrases; blank when every
    open label has a proposal that can be agreed as it stands (write ok or the value).
    An open label with no proposal, a decided Gate MA or Gate H that has no log row and
    differs from the proposal (migrated, never decided on this sheet), and risk factors
    resting on less than quoted contributions (rm.risk_factor_attention), are named."""
    out = [f"{label}: no proposal" for label in LABELS
           if not r[f"{label}_decision"] and not r[f"{label}_proposed"]]
    logged = newest(read_log(rm, "incident")) if logged is None else logged
    out += migrated_gate_disagreements(incident_gate_items({**r, "incident_key": inc}, logged))
    if not r["risk_factors_decision"]:
        insts = [i for i in ledger.as_list(effective(r, "instances")) if i != "none"]
        said = rm.risk_factor_attention(inc, insts)
        if said:
            out.append(f"risk_factors: {'; '.join(said)}")
    return " | ".join(out)


def incident_rows(rm):
    out = []
    srcs = {}
    for p in rm.all_dossiers():
        m, _ = rm.read_dossier(p)
        srcs[m.get("mari_key")] = (m.get("sources") or [{}])[0].get("url", "")
    names = taxonomy_names(rm)
    logged = newest(read_log(rm, "incident"))
    for inc, r in sorted(canonical_rows(rm).items()):
        row = {"mari_key": inc, "title": r["incident_title"], "url": srcs.get(inc, "")}
        if incident_left(r):
            continue        # out or unclear: not in the index; its record is on sheet 1
        row["needs_you"] = needs_you(rm, inc, r, logged)
        for label in LABELS:
            row[f"{label}_proposed"] = r[f"{label}_proposed"]
            if label in NAMED:
                row[f"{label}_proposed_names"] = with_names(r[f"{label}_proposed"], names)
            row[f"{label}_why"] = r[f"{label}_why"]
            row[f"{label}_decision"] = shown_decision(label, r, names)
        for col in list(FACTS) + SHOWN:
            row[col] = r[col]
        out.append(row)
    return out


def write_incidents_sheet(rm, typed=None):
    rows = incident_rows(rm)
    names = taxonomy_names(rm)
    fms = [r["risk_id"] for r in rm.read_csv(rm.TAXONOMY / "risks.csv")
           if r["risk_id"].startswith("FM")]
    snap_cols = [f"{l}_proposed" for l in LABELS] + [f"{l}_decision" for l in LABELS] \
        + list(FACTS)
    book(rm, INCIDENTS["title"], sheet2_columns(), rows,
         [f"{l}_decision" for l in LABELS] + list(FACTS) + NOTES,
         {"incident_ma_decision": list(GATE_MA),
          "incident_ma_basis_decision": list(MA_BASIS),
          "incident_harm_decision": list(GATE_H),
          "stakes_decision": list(rm.rules.STAKES),
          "failure_mode_decision": [*fms, "none"],
          "evidence_type_decision": list(rm.EVIDENCE_TYPES),
          "attack_kind_decision": list(rm.ATTACK_KINDS),
          "interaction_kind_decision": list(rm.INTERACTION_KINDS),
          "checked_against": rm.CHECKED_AGAINST,
          "primary_source_kind": rm.SOURCE_KINDS,
          "external_record_check": rm.RECORD_CHECKS},
         INCIDENT_HELP, snap_cols, rm.REVIEW / INCIDENTS["file"], typed)
    return rows


def label_value(rm, label, text, insts, fms):
    t = text.strip()
    gate_values = {"incident_ma": GATE_MA, "incident_ma_basis": MA_BASIS,
                   "incident_harm": GATE_H, "incident_scope": SCOPES}
    if label in gate_values:
        if t.lower() not in gate_values[label]:
            raise ValueError(f"{label} {t!r} is not one of {', '.join(gate_values[label])}")
        return t.lower()
    if label == "failure_mode":
        if t.lower() == "none":
            return "none"
        if t.upper() not in fms:
            raise ValueError(f"failure_mode {t!r} is not none or one of {', '.join(fms)}")
        return t.upper()
    if label == "instances":
        if t.lower() == "none":
            return "none"
        ids = [p.strip().upper() for p in t.split(";") if p.strip()]
        bad = [i for i in ids if i not in insts]
        if bad or not ids:
            raise ValueError(f"instances {t!r}: not instance ids ({', '.join(bad) or 'empty'})")
        return "; ".join(ids)
    if label == "risk_factors":
        if t.lower() == "none":
            return "none"
        rfs = [r["risk_id"] for r in rm.read_csv(rm.TAXONOMY / "risks.csv")
               if r["risk_id"].startswith("RF")]
        ids = [p.strip().upper() for p in t.split(";") if p.strip()]
        bad = [i for i in ids if i not in rfs]
        if bad or not ids:
            raise ValueError(f"risk_factors {t!r}: not risk factor ids "
                             f"({', '.join(bad) or 'empty'})")
        return "; ".join(sorted(set(ids), key=ids.index))
    if label == "stakes":
        if t.lower() not in rm.rules.STAKES:
            raise ValueError(f"stakes {t!r} is not one of {', '.join(rm.rules.STAKES)}")
        return t.lower()
    if label == "attack_kind":
        if t.lower() not in rm.ATTACK_KINDS:
            raise ValueError(f"attack_kind {t!r} is not one of "
                             f"{', '.join(rm.ATTACK_KINDS)}")
        return t.lower()
    if label == "interaction_kind":
        if t.lower() not in rm.INTERACTION_KINDS:
            raise ValueError(f"interaction_kind {t!r} is not one of "
                             f"{', '.join(rm.INTERACTION_KINDS)}")
        return t.lower()
    if label == "actor_count":
        return rm.parse_edit("actor_count", t, rm.edit_choices())[1]
    if t not in rm.EVIDENCE_TYPES:
        raise ValueError(f"evidence_type {t!r} is not one of {', '.join(rm.EVIDENCE_TYPES)}")
    return t


def read_incidents_sheet(rm):
    """Read sheet 2: write the decided labels and changed facts into the ledger, log
    them, add the notes to the dossiers. Returns (log rows, refused): `refused` holds
    what was typed on each refused row, {mari_key: {column: text}}, for the fresh sheet
    to show again."""
    got = read_book(rm, INCIDENTS, ["mari_key"] + [f"{l}_decision" for l in LABELS
                                                  if l not in LATER_LABELS]
                    + list(FACTS) + NOTES)
    if got is None:
        return 0, {}
    generated, rows, snapshot = got
    insts = {r["instance_id"] for r in rm.read_csv(rm.TAXONOMY / "instances.csv")}
    fms = [r["risk_id"] for r in rm.read_csv(rm.TAXONOMY / "risks.csv")
           if r["risk_id"].startswith("FM")]
    current = canonical_rows(rm)
    names = taxonomy_names(rm)
    ledger_all = ledger.read(rm.LEDGER)
    choices = rm.edit_choices()
    env = None
    logged, updates, seen, refused, dossiers = [], {}, set(), {}, []
    # a note is written once: the same text again (a sheet saved before the last run
    # still holds it) is not added a second time
    own_rows = newest(read_log(rm, "incident"))
    noted = {k: r["final"] for k, r in own_rows.items() if k[1] in NOTES}

    def refuse(inc, c):
        # what was typed, a cell emptied included: one that differs from the snapshot
        snap = snapshot.get(inc) or {}
        refused[inc] = {k: v for k, v in c.items()
                        if v or (k in snap and snap[k] != v)}

    for r in rows:
        inc, c = r["id"], r["cells"]
        where = f"{INCIDENTS['file']} row {r['row']} {inc}"
        snap, now = snapshot.get(inc), current.get(inc)
        if snap is None or now is None or inc in seen:
            if any(c.values()):
                why = ("on the sheet twice" if inc in seen else
                       "not an incident this sheet was written for" if snap is None else
                       "no longer an incident in the ledger")
                rm.info(f"  warn  {where}: {why}; not read")
            continue
        seen.add(inc)
        new, entries, bad = dict(now), [], []
        for label in LABELS:
            text = c.get(f"{label}_decision", "")
            if text == snap.get(f"{label}_decision", ""):
                # a migrated Gate IN decision left as it shows, with a reason on the row,
                # is the person's decision: logged, so it is no longer migrated
                keep = (c.get("reason") or "").strip()
                # (not Gate H where this row's Gate MA is no or unclear: it is taken away below)
                if keep and text and label in ("incident_ma", "incident_harm") \
                        and (label == "incident_ma" or new["incident_ma_decision"] == "yes") \
                        and now[f"{label}_decision"] == text \
                        and migrated_gate_disagreements([(label, text, now[f"{label}_proposed"],
                                                          (inc, label) in own_rows)]):
                    entries.append({"label": label, "proposed": now[f"{label}_proposed"],
                                    "decision": text, "final": text, "reason": keep})
                continue
            if not text:
                bad.append(f"{label}: a decision is not taken back by blanking it; write "
                           f"the value you want")
                continue
            # as for the facts: a decision made since this sheet was written is not
            # overwritten from a stale copy
            shown_now = shown_decision(label, now, names)
            if shown_now != snap.get(f"{label}_decision", ""):
                bad.append(f"{label} was decided again after the sheet was written")
                continue
            try:
                if text.strip().lower() == "ok":
                    final, _ = resolve(text, now[f"{label}_proposed"],
                                       snap.get(f"{label}_proposed", ""))
                    dec = "ok"
                else:
                    final, dec = label_value(rm, label, text, insts, fms), text
            except ValueError as e:
                bad.append(str(e))
                continue
            entries.append({"label": label, "proposed": now[f"{label}_proposed"],
                            "decision": dec, "final": final})
            new[f"{label}_decision"] = final
        # Gate H is asked only where Gate MA is yes: a Gate MA no or unclear takes a Gate H
        # decision away, and logs it, so a later yes asks it afresh
        if new["incident_ma_decision"] != "yes":
            if any(e["label"] == "incident_harm" for e in entries):
                bad.append("incident_harm: Gate H is asked only where Gate MA is yes")
            elif new["incident_harm_decision"]:
                entries.append({"label": "incident_harm",
                                "proposed": now["incident_harm_proposed"], "decision": "",
                                "final": "",
                                "reason": cleared_reason(new["incident_ma_decision"])})
                new["incident_harm_decision"] = ""
        for col, field in FACTS.items():
            # a sheet written while the column was for reading only (before 2026-11-29)
            # has no snapshot of it: it was not edited there
            if col not in snap:
                continue
            text = c.get(col, "")
            if text == snap.get(col, ""):
                continue
            if now[col] != snap.get(col, ""):
                bad.append(f"{col} changed after the sheet was written")
                continue
            try:
                value, canon = rm.parse_edit(field, text, choices)
            except ValueError as e:
                bad.append(str(e))
                continue
            entries.append({"label": col, "proposed": now[col], "decision": canon,
                            "final": canon})
            new[col] = canon
            if col == "occurrence_date":
                new["occurrence_date_precision"] = rm.parse_iso(canon)[1]
        # raising checked_against (rm.CHECKED_AGAINST runs from deepest to none) dates
        # it today, unless the person dated it; lowering it leaves the date as it was
        rank = {v: i for i, v in enumerate(rm.CHECKED_AGAINST)}
        raised = rank.get(new["checked_against"], len(rank)) < rank.get(
            now["checked_against"] or "not_checked", len(rank))
        if raised and any(e["label"] == "checked_against" for e in entries) and not any(
                e["label"] == "last_verified" for e in entries):
            new["last_verified"] = rm.TODAY
            entries.append({"label": "last_verified", "proposed": now["last_verified"],
                            "decision": rm.TODAY, "final": rm.TODAY})
        if bad:
            rm.info(f"  warn  {where}: {'; '.join(bad)}. Nothing in this row is written; "
                    f"what you typed is kept on the fresh sheet.")
            refuse(inc, c)
            continue
        notes = {k: c.get(k, "") for k in NOTES if c.get(k, "")}
        for k in [k for k, v in notes.items() if v.strip() == noted.get((inc, k), "").strip()]:
            rm.info(f"  note  {where}: {k} is the one already written; not added again")
            del notes[k]
        if not entries and not notes:
            continue
        path = rm.dossier_path(inc)
        meta, body = rm.read_dossier(path)
        # the rule follows the row's new attack_kind and risk factors: RF7 decided takes
        # the presumed RF7 away, before the dossier rules are checked
        new["risk_factors_presumed"] = presumed_risk_factors(new)
        # a quoted I28 or I29 replaces the presumed pair (definitions.md, Instances)
        if {"I28", "I29"} & set(ledger.as_list(effective(new, "instances"))) \
                and new.get("instances_presumed"):
            entries.append({"label": "instances_presumed", "proposed": new["instances_presumed"],
                            "decision": "", "final": ""})
            new["instances_presumed"] = ""
        new_meta = frontmatter_from(rm, meta, new)
        # gates that changed are written into the basis; an ok to the gate it had is not
        moved = [e for e in entries if e["label"] in ("incident_ma", "incident_harm")
                 and e["final"] != now[f"{e['label']}_decision"]]
        new["incident_outcome"] = incident_outcome(rm, new) or ""
        scope_now = gates_said(new["incident_ma_decision"], new["incident_harm_decision"],
                               new["incident_outcome"] or "review") if moved else None
        new_body = body
        # a reason given with other labels only (instances, say) is theirs: it stays in the
        # log and is no reason for the scope
        labels = {e["label"] for e in entries}
        about_scope = not labels or labels & {"incident_ma", "incident_ma_basis", "incident_harm"}
        if scope_now or (notes.get("reason") and about_scope):
            new_meta["multi_agent_basis"], retired = scope_basis(
                rm, meta.get("multi_agent_basis"), 2, scope_now, notes.get("reason", ""))
            new_body = rm.to_history(new_body, "multi_agent_basis", retired)
        if notes.get("verification_note"):
            # ## Verification notes says only what holds now: the new note replaces the one
            # before it, which moves to ## Notes history
            new_body = rm.replace_notes(new_body,
                                        f"Curator, {rm.TODAY}: {notes['verification_note']}")
            if new_body is None:
                rm.info(f"  warn  {where}: no ## Verification notes section; not written")
                refuse(inc, c)
                continue
        env = env or rm.check_env()
        before, _ = rm.check_dossier(path, meta, body, env)
        after, _ = rm.check_dossier(path, new_meta, new_body, env)
        fresh = [p for p in after if p not in before]
        if fresh:
            rm.info(f"  warn  {where}: not written, it would break a dossier rule: "
                    + " | ".join(p.split(": ", 1)[-1] for p in fresh))
            refuse(inc, c)
            continue
        dossiers.append((path, new_meta, new_body))
        updates[inc] = new
        for k, v in notes.items():
            entries.append({"label": k, "proposed": "", "decision": v, "final": v})
        for e in entries:
            logged.append({"mari_key": inc, "reason": notes.get("reason", ""),
                           "decided_on": rm.TODAY, "sheet_generated_on": generated, **e})
        rm.info(f"  ok    {inc}: " + ", ".join(f"{e['label']} {e['final']}" for e in entries))
    if updates:
        out = {}
        for key, row in ledger_all.items():
            if row["canonical"] == "true" and row["incident_key"] in updates:
                out[key] = {col: updates[row["incident_key"]][col]
                            for col in ledger.INCIDENT_COLUMNS}
        ledger.write(rm.LEDGER, "incidents", out, keep_absent=True)
    append_log(rm, "incident", logged)
    # the dossiers last: their frontmatter is a copy of the ledger, so a run stopped
    # before this point loses nothing the next render cannot write again
    for path, new_meta, new_body in dossiers:
        rm.write_dossier_body(path, new_meta, new_body)
    return len(logged), refused


# ------------------------------------------------------------------ selftest

def selftest():
    """The Gate H clearing rule on the real functions, with a stand-in `rm`:
    `python decide.py --selftest`. A Gate MA decision other than yes takes the Gate H
    decision away (a replayed log pops it), and a later yes asks Gate H afresh."""
    import copy
    import tempfile
    from types import SimpleNamespace
    import derive as rules

    results = []

    def check(name, got, want):
        results.append((name, got == want, got, want))

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pair = ("aiid", "1")
        rm = SimpleNamespace(
            REVIEW=tmp, LEDGER=tmp / "ledger.csv", TODAY="2026-12-09", MANUAL="manual",
            HAND_ADDED_REASON="added by hand", rules=rules,
            read_csv=lambda p: list(csv.DictReader(open(p, newline="", encoding="utf-8"))),
            mari_index=lambda: ({pair: "MARI-0001"}, {"MARI-0001": pair,
                                                    "MARI-0002": ("aiid", "2"),
                                                    "MARI-0004": ("aiid", "4")}),
            record_key=lambda s, r: f"{s}:{r}", latest_records=lambda: [],
            info=lambda *_: None, ROOT=tmp, TAXONOMY=tmp, INCIDENTS=tmp / "incidents", MARI_PATTERN=r"MARI-\d{4}",
            all_dossiers=lambda: [], retired_instances=lambda: {},
            edit_choices=lambda: {}, parse_iso=lambda t: (t, "day"))
        (tmp / "instances.csv").write_text("instance_id\nI01\n")
        (tmp / "risks.csv").write_text("risk_id\nFM1\n")
        ensure_logs(rm)

        def log(label, final, decision=None, reason=""):
            append_log(rm, "record", [{"mari_key": "MARI-0001", "label": label, "proposed": "",
                                       "decision": final if decision is None else decision,
                                       "final": final, "reason": reason}])

        def now():
            labels = record_decisions(rm).get("aiid:1", {})
            return tuple((labels.get(k) or {}).get("final", "") for k in ("ma", "harm"))

        log("ma", "yes"); log("harm", "done")
        check("replay: ma yes, harm done", now(), ("yes", "done"))
        log("ma", "no")
        check("replay: a later ma no takes the old harm away, with no harm row", now(),
              ("no", ""))
        log("ma", "yes")
        check("replay: a later ma yes does not bring the old harm back", now(), ("yes", ""))
        log("harm", "could")
        check("replay: a fresh harm decision counts", now(), ("yes", "could"))
        log("ma", "unclear"); log("harm", "", "", cleared_reason("unclear"))
        check("replay: ma unclear and its logged empty harm row", now(), ("unclear", ""))
        problems = []
        check_logs(rm, problems)
        check("check_logs accepts the empty harm row of a cleared decision", problems, [])
        log("harm", "", "", "no reason of that kind")
        problems = []
        check_logs(rm, problems)
        check("check_logs refuses an empty harm row that is not a clearing", len(problems), 1)

        # the incident equivalent on a ledger row: sheet 1's incident path logs the clearing
        cols = {c: "" for c in ledger.COLUMNS}
        cols.update({ledger.KEY: "aiid:1", "incident_key": "MARI-0001", "canonical": "true",
                     "incident_ma_decision": "yes", "incident_harm_decision": "done",
                     "incident_ma_proposed": "yes", "incident_harm_proposed": "done"})
        with open(rm.LEDGER, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=ledger.COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerow(cols)
        rm.dossier_path = lambda inc: tmp / f"{inc}.md"
        rm.read_dossier = lambda path: ({}, "")
        rm.write_dossier_body = lambda *a: None
        rm.to_history = lambda body, *_: body
        lr = ledger.read(rm.LEDGER)["aiid:1"]
        snap = {"ma_decision": "yes", "harm_decision": "done"}
        decide_incident_gates(rm, lr, "no", "done", snap, {}, "2026-12-09", "t")
        after = ledger.read(rm.LEDGER)["aiid:1"]
        check("incident: ma no clears the ledger's Gate H", after["incident_harm_decision"], "")
        rows = [(r["label"], r["final"]) for r in read_log(rm, "incident")]
        check("incident: ma no logs an empty incident_harm row",
              rows, [("incident_ma", "no"), ("incident_harm", "")])
        newest_rows = newest(read_log(rm, "incident"))
        check("incident replay: the newest incident_harm row is empty",
              newest_rows[("MARI-0001", "incident_harm")]["final"], "")
        # a later yes with the old harm cell shown again is refused: Gate H is asked afresh
        lr = ledger.read(rm.LEDGER)["aiid:1"]
        try:
            read_gates("yes", "no", "", "", {"ma_proposed": "yes", "harm_proposed": "done"},
                       {"ma_proposed": "yes", "harm_proposed": "done"})
            refused = False
        except ValueError:
            refused = True
        check("a later yes with a blank Gate H is refused", refused, True)

        # keeping a migrated decision: the cell as it shows, plus a reason
        append_log(rm, "record", [{"mari_key": "MARI-0002", "label": "scope", "proposed": "",
                                   "decision": "in", "final": "in", "reason": "old"}])
        inc_cols = {**cols, ledger.KEY: "aiid:3", "incident_key": "MARI-0003",
                    "incident_harm_decision": "done", "incident_harm_proposed": "could"}
        rec_cols = {**{c: "" for c in ledger.COLUMNS}, ledger.KEY: "aiid:2",
                    "ma_proposed": "yes", "harm_proposed": "could"}
        with open(rm.LEDGER, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=ledger.COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows([rec_cols, inc_cols, {**rec_cols, ledger.KEY: "aiid:4",
                                              "ma_proposed": "yes"}])
        append_log(rm, "record", [{"mari_key": "MARI-0004", "label": "scope", "proposed": "",
                                   "decision": "out", "final": "out", "reason": "old"}])
        led = ledger.read(rm.LEDGER)
        state = {"aiid:2": "decided"}
        check("record: the migrated harm is flagged",
              len(migrated_gate_disagreements([("harm", "done", "could", False)])), 1)
        n_before = len(read_log(rm, "record"))
        n = keep_migrated_record_gates(rm, ("aiid", "2"), state, led, "agreed: both needed",
                                       "MARI-0002", "2026-12-09", "t")
        check("record: with a reason the migrated harm is logged as a decision", n, 1)
        check("record: that row carries the reason and the proposal",
              [(r["label"], r["final"], r["proposed"], r["reason"])
               for r in read_log(rm, "record")[n_before:]],
              [("harm", "done", "could", "agreed: both needed")])
        check("record: it is no longer migrated",
              keep_migrated_record_gates(rm, ("aiid", "2"), state, led, "again",
                                         "MARI-0002", "2026-12-09", "t"), 0)
        check("record: a migrated ma no from scope out, proposal yes, is NOT flagged or kept",
              keep_migrated_record_gates(rm, ("aiid", "4"), {"aiid:4": "decided"}, led,
                                         "why", "MARI-0004", "2026-12-09", "t"), 0)
        check("record: the replayed ma is still from scope, differing from the proposal",
              [(x["final"], bool(x.get("_from_scope"))) for x in
               [record_decisions(rm)["aiid:4"]["ma"]]], [("no", True)])
        lr = ledger.read(rm.LEDGER)["aiid:3"]
        snap = {"ma_decision": "", "harm_decision": "done"}
        lr["incident_ma_decision"] = "yes"
        lr["incident_ma_proposed"] = "yes"
        ledger.write(rm.LEDGER, "incidents", {"aiid:3": {c: lr[c] for c in
                                                         ledger.INCIDENT_COLUMNS}},
                     keep_absent=True)
        lr = ledger.read(rm.LEDGER)["aiid:3"]
        snap = {"ma_decision": "yes", "harm_decision": "done"}
        decide_incident_gates(rm, lr, "yes", "done", snap, {}, "2026-12-09", "t")
        check("incident: no reason logs nothing",
              [r for r in read_log(rm, "incident") if r["mari_key"] == "MARI-0003"], [])
        decide_incident_gates(rm, lr, "yes", "done", snap, {"reason": "agreed"},
                              "2026-12-09", "t")
        check("incident: a reason logs the migrated harm as a decision",
              [(r["label"], r["final"], r["proposed"]) for r in read_log(rm, "incident")
               if r["mari_key"] == "MARI-0003" and r["label"] != "reason"],
              [("incident_harm", "done", "could")])

        # merging two incidents: sources and decisions move, the dossier is kept aside
        store, inc_dir = {}, tmp / "incidents"
        inc_dir.mkdir()
        rm.MA_SOURCE, rm.HISTORY = "aiid", "Notes history"
        rm.read_mari_registry = lambda: [
            {"source_id": "blog", "source_record_id": n, "mari_key": k}
            for n, k in (("a", "MARI-0005"), ("b", "MARI-0006"), ("c", "MARI-0007"))]
        rm.dossier_path = lambda inc: inc_dir / f"{inc}.md"
        rm.read_dossier = lambda path: copy.deepcopy(store[path])
        rm.add_to_section = lambda body, name, text: body + f"|{name}: {text}"

        def put(path, meta, body):
            store[path] = (meta, body)
            path.write_text("x")
        rm.write_dossier_body = put
        src = lambda n: {"source_id": "blog", "record_id": n, "url": f"u/{n}"}
        put(rm.dossier_path("MARI-0005"), {"canonical_source": "blog", "sources": [src("a")]}, "")
        put(rm.dossier_path("MARI-0006"), {"canonical_source": "blog",
                                           "sources": [src("b"), src("c")]}, "")
        n_before = len(read_log(rm, "record"))
        try:
            merge_incidents(rm, "MARI-0006", "MARI-0005", " ")
            refused = False
        except ValueError:
            refused = True
        check("merge: refused without a reason, nothing written",
              (refused, len(read_log(rm, "record"))), (True, n_before))
        merge_incidents(rm, "MARI-0006", "MARI-0005", "one event")
        check("merge: the kept incident has every source, its own first",
              [s["record_id"] for s in store[rm.dossier_path("MARI-0005")][0]["sources"]],
              ["a", "b", "c"])
        check("merge: every moved record is logged as a duplicate of it",
              [(r["mari_key"], r["label"], r["final"], r["reason"])
               for r in read_log(rm, "record")[n_before:]],
              [(k, "duplicate_of", "MARI-0005", "one event") for k in ("MARI-0006", "MARI-0007")])
        check("merge: the other dossier is kept in merged/, no longer an incident",
              (rm.dossier_path("MARI-0006").exists(), merged_incidents(rm)),
              (False, {"MARI-0006"}))

    # needs_you: a migrated decision that differs from its proposal
    check("migrated disagreement named",
          migrated_gate_disagreements([("harm", "done", "could", False)]),
          ["harm: decided done (migrated), proposed could; to keep it, write why in "
           "input_reason"])
    check("a decision with its own log row is not flagged",
          migrated_gate_disagreements([("harm", "done", "could", True)]), [])
    check("a blank proposal is no disagreement",
          migrated_gate_disagreements([("harm", "done", "", False)]), [])

    for name, ok, got, want in results:
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f"  got {got!r}, want {want!r}"))
    failed = [r for r in results if not r[1]]
    print(f"{len(results) - len(failed)} of {len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    sys.exit(__doc__)
