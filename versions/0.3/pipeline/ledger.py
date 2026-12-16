"""The ledger: one row per record the pipeline has loaded, one column per value a step
produced for it. versions/0.3/ledger/ledger.csv.

The ledger is the source of truth for every column it holds. Each column has exactly one
owner, the step that writes it; a step can write only its own columns, and writing them
replaces them on every row (a row the step did not produce gets its columns blanked).
Only the `load` step adds rows. Writes are atomic and one at a time.

Values are short strings: no newlines, lists `;`-separated, booleans `true` / `false`,
missing as empty. Long text (whole readings, model answers) stays in the evidence files
the `*_ref` columns name. Since 2026-12-16 a person's reason for each record decision
(`*_reason`) and each fact's quote from the reading (`read_*_quote`, with `read_url`) are
kept here too, on one line, so a decision and what it rests on can be read from the
ledger alone.
"""
from __future__ import annotations

import csv
import fcntl
import os
import re
from contextlib import contextmanager
from pathlib import Path

# The facts a reading looks for (run.CONTEXT_FACTS; harm since 0.2.5) and the
# extract_gate answers the ledger holds (run.MODEL_FIELDS without uncertainty_reason,
# which is prose; harm_status since v7). run.py check verifies these match.
CONTEXT_FACTS = ["agents", "interaction", "multiplicity", "setting",
                 "cooperation", "objectives", "mechanism", "harm"]
GATE_FIELDS = ["n_ai_agents", "agent_names", "interaction_present", "interaction_kind",
               "setting", "stakes", "environment_controlled_by",
               "single_agent_counterfactual", "multiplicity_role", "cooperation_occurred",
               "cooperation_expected", "objective_relation", "harm_status", "confidence"]

# A column's prefix says who produced it: read_ the reading (context layer), gate_ the
# model (extract_gate), rules_ the rules (derive.py). Since 2026-12-03 (0.2.3).
READ_STATUS = {f: f"read_{f}_status" for f in CONTEXT_FACTS}
# each fact's quote, and read_url, the address read deepest, where the quotes come from;
# a decision's quote is kept here since 2026-12-16 (OPEN.md 78)
# only the facts a Gate IN decision rests on: Gate MA (interaction, multiplicity,
# mechanism), Gate H (harm), the stakes (setting). The others stay in context/
QUOTED_FACTS = ["interaction", "multiplicity", "mechanism", "harm", "setting"]
READ_QUOTE = {f: f"read_{f}_quote" for f in QUOTED_FACTS}
GATE = {f: f"gate_{f}" for f in GATE_FIELDS}
# Gate IN since 0.2.5 (derive.py): Gate MA and its basis, Gate H and its basis, the
# outcome of the matrix.
RULES = ["rules_version", "rules_is_attack", "rules_presumption_fires",
         "rules_counterfactual", "rules_by_presumption", "rules_status",
         "rules_why_a_person", "rules_gate_ma", "rules_ma_basis", "rules_gate_h",
         "rules_gate_h_basis", "rules_outcome", "rules_evidence_type",
         "rules_failure_mode", "rules_instances_presumed"]

# the labels a person decides on sheet 2, each with proposed, why and decision columns
# Gate IN since 0.2.5: incident_ma (Gate MA), incident_ma_basis, incident_harm (Gate H);
# incident_scope before; stakes since 2026-12-16 (a done is an incident only on real stakes)
INCIDENT_LABELS = ["incident_ma", "incident_ma_basis", "incident_harm", "stakes",
                   "failure_mode", "instances", "evidence_type", "attack_kind", "actor_count",
                   "interaction_kind", "risk_factors"]

# owner -> its columns, in pipeline order. The file's columns are these, in this order.
# A *_decision column holds the value decided (the log keeps what the person typed, such
# as ok); blank when nobody decided.
OWNERS = {
    "load": ["record_key", "source_id", "source_key", "title", "date", "url",
             "loaded_on", "content_hash", "external_ma_label"],
    "prefilter": ["queued", "queue_basis", "flags", "keyword_terms", "label_values"],
    "readiness": ["read_depth", "read_agent_count"] + list(READ_STATUS.values())
                 + list(READ_QUOTE.values()) + ["read_url", "read_ref"],
    "derive": ["gate_prompt", "gate_run_date"] + list(GATE.values()) + ["gate_ref"]
              + RULES + ["ma_proposed", "ma_why", "harm_proposed", "harm_why"],
    # whether the record reports an incident the index already holds (dedupe.py)
    "dedupe": ["duplicate_of_proposed", "duplicate_of_why"],
    # a person's newest decision on the records sheet, per label (decide.py); the full
    # history is review/record_decisions_log.csv. ma is Gate MA, harm Gate H (0.2.5)
    # and the reason the person gave with it (`*_reason`, since 2026-12-16)
    "decisions": [f"{label}_{part}" for label in ("ma", "harm", "duplicate_of", "dossier")
                  for part in ("decision", "decided_on")]
                 + [f"{label}_reason" for label in ("ma", "harm", "duplicate_of")],
    # mari_key: the record's own key (as the sheets show it); incident_key: the incident
    # (dossier) the record belongs to; canonical: the record that carries the incident's
    # columns. The rest are incident level, on the canonical row only.
    "incidents": ["mari_key", "incident_key", "canonical", "incident_title",
                  "occurrence_date", "occurrence_date_precision", "systems",
                  "primary_url", "primary_source_kind", "external_record_check",
                  "external_record_departure"]
                 + [f"{label}_{part}" for label in INCIDENT_LABELS
                    for part in ("proposed", "why", "decision")]
                 # the newest reason a person gave for the incident's labels: sheet 2 has
                 # one input_reason per row (since 2026-12-16)
                 + ["incident_reason", "incident_outcome", "instances_presumed", "risk_factors_presumed",
                    "checked_against", "check_note", "last_verified"],
    # where every record ended, and why (run.py ledger_outcome, at index); outcome is
    # the Gate IN outcome of the person's decisions (incident, hazard, out_kept, out,
    # review), blank where nobody decided
    "outcome": ["in_index", "outcome", "stage", "reason"],
}
# Columns a ledger written before still has: read without error, and gone at the next
# write. actor_count is a label since 2026-11-27 (actor_count_proposed, ...). The scope
# columns gave way to Gate IN in 0.2.5 (pipeline/migrate_gate_in_20261208.py moves them).
RETIRED_COLUMNS = ("actor_count", "scope_proposed", "scope_why", "scope_decision",
                   "scope_decided_on", "incident_scope_proposed", "incident_scope_why",
                   "incident_scope_decision", "rules_gate1",
                   # written by one review run on 2026-12-16, then cut back: one reason per
                   # incident, quotes only for the facts a decision rests on
                   "dossier_reason",
                   *[f"{label}_reason" for label in INCIDENT_LABELS],
                   *[f"read_{f}_quote" for f in CONTEXT_FACTS if f not in QUOTED_FACTS])
INCIDENT_COLUMNS = [c for c in OWNERS["incidents"]
                    if c not in ("mari_key", "incident_key", "canonical")]
COLUMNS = [c for cols in OWNERS.values() for c in cols]
OWNER_OF = {c: o for o, cols in OWNERS.items() for c in cols}
KEY = "record_key"


class LedgerError(Exception):
    pass


def cell(value) -> str:
    """A value as ledger text."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        # a ';' inside an element is escaped, so as_list gives the element back whole
        return "; ".join(cell(v).replace("\\", "\\\\").replace(";", "\\;") for v in value)
    return str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")


def as_bool(text: str):
    return {"true": True, "false": False}.get(text)


def as_list(text: str) -> list[str]:
    """A list cell's elements: split on ';', but not on an escaped '\\;'."""
    parts, buf, i = [], "", 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in "\\;":
            buf += text[i + 1]
            i += 2
            continue
        if ch == ";":
            parts.append(buf)
            buf = ""
        else:
            buf += ch
        i += 1
    parts.append(buf)
    return [p.strip() for p in parts if p.strip()]


def natural(key: str):
    """Sort key: aiid:99 before aiid:1015 (as run.natural)."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(key))]


def read(path: Path) -> dict[str, dict[str, str]]:
    """record_key -> row. Every column present, as text."""
    if not path.exists():
        return {}
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        # A column the file lacks is a column added since it was written: blank until
        # its owner writes it. A column the schema lacks is an error.
        alien = [c for c in reader.fieldnames or []
                 if c not in OWNER_OF and c not in RETIRED_COLUMNS]
        if alien:
            raise LedgerError(f"{path}: unknown columns {', '.join(alien)}")
        return {r[KEY]: {c: r.get(c) or "" for c in COLUMNS} for r in reader}


@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def write(path: Path, owner: str, updates: dict[str, dict], *, keep_absent=False) -> int:
    """Write `owner`'s columns. `updates` is record_key -> {column: value}.

    Every row's owner columns are replaced: from `updates` where the row is named, blank
    where it is not (unless keep_absent, which leaves those rows as they are). Only the
    `load` owner may add rows; any other owner naming an unknown record fails, and so
    does any column the owner does not own. Returns the number of rows written."""
    if owner not in OWNERS:
        raise LedgerError(f"unknown ledger owner {owner!r}")
    own = OWNERS[owner]
    for key, values in updates.items():
        alien = [c for c in values if c not in own]
        if alien:
            raise LedgerError(f"{owner} may not write {', '.join(alien)} ({key})")
    with _locked(path):
        rows = read(path)
        unknown = [k for k in updates if k not in rows]
        if unknown and owner != "load":
            raise LedgerError(f"{owner}: {len(unknown)} record(s) not in the ledger, "
                              f"e.g. {unknown[0]}; run normalise first")
        for key in unknown:
            rows[key] = {c: "" for c in COLUMNS}
        for key, row in rows.items():
            if key in updates:
                values = updates[key]
                for c in own:
                    row[c] = cell(values.get(c, row[c] if keep_absent else ""))
                row[KEY] = key
            elif not keep_absent:
                for c in own:
                    if c != KEY:
                        row[c] = ""
        tmp = path.with_suffix(".csv.tmp")
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            for key in sorted(rows, key=natural):
                w.writerow(rows[key])
            # on disk before the swap, so a power cut never leaves a short ledger
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)            # and the swap itself
        finally:
            os.close(dir_fd)
    return len(updates)
