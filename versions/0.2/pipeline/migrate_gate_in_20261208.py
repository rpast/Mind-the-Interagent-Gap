#!/usr/bin/env python3
"""Move the ledger from scope to Gate IN (0.2.5). One-off, kept for provenance.

Decided by the curator on 2026-12-08 (docs/plan_0.2.5.md § 4, decisions D1 to D4): scope
becomes two decisions, Gate MA and Gate H, and the outcome follows from them by rule. A
scope decided before asked whether one agent could have done the realised harm, so:

    in       Gate MA yes, Gate H done      -> incident
    out      Gate MA no                    -> out
    unclear  Gate MA unclear               -> review

The decision logs are not rewritten: they hold what people typed, and decide.py reads an
old `scope` or `incident_scope` row as the gates by this same table (SCOPE_AS_GATES). This
script moves the ledger's incident columns (incident_scope_* -> incident_ma_*,
incident_harm_*; incident_ma_basis proposed from the rules), then lets the pipeline write
what follows from them, the same way a review run would, without reading any sheet:

    decisions columns   ma_*, harm_* from the record log (decide.write_decision_columns)
    incident columns    proposals refreshed, incident_outcome (decide.place_incidents)
    outcome columns     outcome, stage, reason (run.ledger_outcome)
    dossiers            frontmatter written from the ledger (decide.render)
    sheets              written again with the Gate IN columns (nothing on them is read)

It refuses to run on a ledger already moved, and on sheets that hold decisions not yet
read. It ends by comparing every outcome with the scope it came from.

    python versions/0.2/pipeline/migrate_gate_in_20261208.py
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decide  # noqa: E402
import ledger  # noqa: E402
import run  # noqa: E402

WANT = {"in": "incident", "out": "out", "unclear": "review"}


def unread_old_sheets():
    """Decisions typed on the sheets as they were before 0.2.5 and not read yet."""
    out = {}
    for cfg, edit in ((decide.RECORDS, ["scope_decision", "duplicate_of_decision", "reason"]),
                      (decide.INCIDENTS, ["incident_scope_decision"])):
        typed = decide.unread_edits(run.THIS, cfg, edit)
        if typed:
            out[cfg["file"]] = typed
    return out


def main():
    # the scope columns are retired: ledger.read no longer returns them, so they are read
    # from the file as it stands
    with open(run.LEDGER, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        old = {r[ledger.KEY]: r for r in reader}
    if "incident_scope_decision" not in header:
        sys.exit("the ledger has no incident_scope columns: already moved; this runs once")
    typed = unread_old_sheets()
    if typed:
        sys.exit(f"the sheets hold decisions not yet read ({typed}); run review first")
    rows = ledger.read(run.LEDGER)
    before = {r["incident_key"]: r["incident_scope_decision"] for r in old.values()
              if r["canonical"] == "true" and r["incident_key"]}
    records_before = {k: r["scope_decision"] for k, r in old.items()
                      if not r["incident_key"] and r["scope_decision"]}

    updates = {}
    for key, r in rows.items():
        if r["canonical"] != "true" or not r["incident_key"]:
            continue
        values = {c: r.get(c, "") for c in ledger.INCIDENT_COLUMNS}
        o = old[key]
        ma, harm = decide.SCOPE_AS_GATES.get(o["incident_scope_decision"], ("", ""))
        pma, pharm = decide.SCOPE_AS_GATES.get(o["incident_scope_proposed"], ("", ""))
        values.update({
            "incident_ma_proposed": pma, "incident_ma_why": o["incident_scope_why"],
            "incident_ma_decision": ma,
            "incident_harm_proposed": pharm, "incident_harm_why": o["incident_scope_why"]
            if pharm else "", "incident_harm_decision": harm,
            "incident_ma_basis_proposed": r.get("rules_ma_basis", ""),
            "incident_ma_basis_why": "", "incident_ma_basis_decision": "",
        })
        values["incident_outcome"] = decide.incident_outcome(run.THIS, values) or ""
        updates[key] = values
    ledger.write(run.LEDGER, "incidents", updates, keep_absent=True)
    run.info(f"  ok    incident columns moved to Gate IN: {len(updates)} incident(s)")

    decide.write_decision_columns(run.THIS)
    n = decide.place_incidents(run.THIS)
    run.ledger_outcome()
    rendered = decide.render(run.THIS)
    records = run.latest_records()
    decide.write_records_sheet(run.THIS, records)
    decide.write_incidents_sheet(run.THIS)
    run.info(f"  ok    decisions, {n} incidents, outcomes written; {rendered} dossier(s) "
             f"rendered; both sheets written again")

    # every outcome against the scope it came from
    rows = ledger.read(run.LEDGER)
    wrong = []
    for inc, scope in before.items():
        got = next((r["incident_outcome"] for r in rows.values()
                    if r["canonical"] == "true" and r["incident_key"] == inc), None)
        if (got or "") != (WANT.get(scope, "") if scope else ""):
            wrong.append(f"{inc}: scope {scope or 'undecided'} -> {got or 'undecided'}")
    for key, scope in records_before.items():
        got = rows[key]["outcome"] if key in rows else None
        if got != WANT[scope] and not rows[key]["incident_key"]:
            wrong.append(f"{key}: scope {scope} -> {got or 'blank'}")
    tally = Counter(r["incident_outcome"] for r in rows.values()
                    if r["canonical"] == "true" and r["incident_key"])
    run.info(f"  ok    incidents by outcome: {dict(tally)}")
    run.info(f"  ok    records by outcome: "
             f"{dict(Counter(r['outcome'] for r in rows.values() if not r['incident_key']))}")
    if wrong:
        for w in wrong[:20]:
            run.info(f"  FAIL  {w}")
        sys.exit(f"{len(wrong)} outcome(s) differ from the scope they came from")
    run.info("  ok    every outcome is the one its scope gives")


if __name__ == "__main__":
    main()
