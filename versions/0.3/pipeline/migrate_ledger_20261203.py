#!/usr/bin/env python3
"""Rename and trim the ledger's columns (0.2.3). One-off, kept for provenance.

The ledger had grown to 125 columns. Some were empty, some copies of others, and the
names did not say which step produced them. Decided by the curator on 2026-12-03:

- gone, never filled or no longer used: risk_factors_*, harm_domain_*, intent_* (the
  attack_kind proposal now rests on rules_is_attack);
- gone, a copy of another column: fetched_at (= loaded_on), rules_multi_agent
  (= scope_proposed: true is in, false is out), labels_settled (= rules_status is not
  review);
- each *_decision and *_final pair is one column, *_decision, holding the value decided
  (it was the final; the decision column sometimes held what the person typed, such as
  ok). The decision logs keep both, unchanged;
- a prefix says who produced a column: read_ the reading (agent_count, each fact's
  status, context_ref -> read_ref), gate_ the model's extract_gate answers, rules_ the
  rules (is_attack, presumption_fires, counterfactual, by_presumption, gate1,
  why_a_person).

The script reads the file as it stands, checks that every column it drops is empty or a
copy as stated, and writes the new header (ledger.COLUMNS), rows in the same order. It
refuses a ledger already migrated.

    python 0.2/pipeline/migrate_ledger_20261203.py
"""
from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import run  # noqa: E402

DECIDED = [f"{label}_" for label in ("scope", "duplicate_of", "dossier")] \
    + [f"{label}_" for label in ledger.INCIDENT_LABELS]
RENAME = {"agent_count": "read_agent_count", "context_ref": "read_ref",
          **{f"{f}_status": ledger.READ_STATUS[f] for f in ledger.CONTEXT_FACTS},
          **{f: ledger.GATE[f] for f in ledger.GATE_FIELDS},
          **{c: f"rules_{c}" for c in ("is_attack", "presumption_fires", "counterfactual",
                                       "by_presumption", "gate1", "why_a_person")}}
EMPTY = [f"risk_factors_{p}" for p in ("proposed", "why", "decision", "final")]
DROPPED = [f"{label}_{p}" for label in ("harm_domain", "intent")
           for p in ("proposed", "why", "decision", "final")]
COPIES = ["fetched_at", "rules_multi_agent", "labels_settled"]


def main():
    with open(run.LEDGER, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames
        raw = list(reader)
    if "labels_settled" not in header:
        sys.exit("the ledger is already migrated; this migration runs once")
    problems = []
    for r in raw:
        k = r[ledger.KEY]
        for c in EMPTY:
            if r[c]:
                problems.append(f"{k}: {c} is not empty")
        if r["fetched_at"] != r["loaded_on"]:
            problems.append(f"{k}: fetched_at {r['fetched_at']} is not loaded_on")
        want = {"true": "in", "false": "out", "": ""}.get(r["rules_multi_agent"])
        if r["scope_proposed"] != want and not (want == "" and r["scope_proposed"] == "unclear"):
            problems.append(f"{k}: rules_multi_agent {r['rules_multi_agent']} but "
                            f"scope_proposed {r['scope_proposed']}")
        settled = "" if not r["rules_status"] else \
            ("false" if r["rules_status"] == "review" else "true")
        if r["labels_settled"] != settled:
            problems.append(f"{k}: labels_settled {r['labels_settled']} but rules_status "
                            f"{r['rules_status']}")
        for p in DECIDED:
            if bool(r[f"{p}decision"]) != bool(r[f"{p}final"]):
                problems.append(f"{k}: {p}decision {r[p + 'decision']!r} but "
                                f"{p}final {r[p + 'final']!r}")
    if problems:
        sys.exit("not migrated:\n  " + "\n  ".join(problems[:20]))
    dropped = sum(1 for r in raw for c in DROPPED if r[c])
    retyped = [(r[ledger.KEY], p[:-1], r[f"{p}decision"], r[f"{p}final"])
               for r in raw for p in DECIDED if r[f"{p}decision"] != r[f"{p}final"]]
    out = []
    for r in raw:
        new = {c: "" for c in ledger.COLUMNS}
        for c, v in r.items():
            if c in EMPTY or c in DROPPED or c in COPIES or c.endswith("_final"):
                continue
            c = RENAME.get(c, c)
            if c not in new:
                sys.exit(f"no place in the new ledger for column {c}")
            new[c] = v
        for p in DECIDED:
            new[f"{p}decision"] = r[f"{p}final"]
        out.append(new)
    tmp = run.LEDGER.with_suffix(".csv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=ledger.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, run.LEDGER)
    print(f"{len(out)} row(s): {len(header)} columns -> {len(ledger.COLUMNS)}; "
          f"{dropped} harm_domain or intent value(s) dropped; "
          f"{len(retyped)} decision(s) now hold the value decided:")
    for key, label, dec, final in retyped:
        print(f"  {key}  {label}: {dec} -> {final}")


if __name__ == "__main__":
    main()
