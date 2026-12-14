"""One-off: take out what discover's first screen, by fixed words, had put in (2026-12-14).

On 2026-12-13 discover screened pages by fixed words and loaded 152 records. The same day a
model's screen replaced it (screen.py). The curator decided on 2026-12-14 that the replaced
screen leaves no trace: nobody had read or judged any of its records.

What it removes:
  records/<source>.jsonl   every version the word screen made (`meta.screen_rule`)
  ledger/ledger.csv        the row of each record that has no version left

It stops if such a record has been read, judged, decided or given a MARI key. An exception
to "append-only", made once. Run from the repository's root:
    python versions/0.2/pipeline/migrate_drop_word_screen_20261214.py
"""
import csv
import json
import os
import sys
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "pipeline"))
import ledger  # noqa: E402

TOUCHED = ("read_depth", "gate_prompt", "ma_decision", "mari_key", "incident_key")


def main():
    keep, gone, lines = {}, set(), 0
    for path in sorted((TREE / "records").glob("*.jsonl")):
        rows = [(line, json.loads(line)) for line in path.read_text("utf-8").splitlines() if line]
        stay = [(line, r) for line, r in rows if "screen_rule" not in (r.get("meta") or {})]
        if len(stay) == len(rows):
            continue
        lines += len(rows) - len(stay)
        gone |= {r["record_key"] for _, r in rows} - {r["record_key"] for _, r in stay}
        keep[path] = "".join(line + "\n" for line, _ in stay)
    path = TREE / "ledger" / "ledger.csv"
    rows = ledger.read(path)
    used = [k for k in gone if any(rows[k][c] for c in TOUCHED)]
    if used:
        sys.exit(f"stopped, nothing written: {', '.join(sorted(used))} have been worked on")
    for p, text in keep.items():
        p.write_text(text, encoding="utf-8")
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ledger.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(r for k, r in rows.items() if k not in gone)
    os.replace(tmp, path)
    print(f"records: {lines} versions removed; ledger: {len(gone)} of {len(rows)} rows removed")


if __name__ == "__main__":
    main()
