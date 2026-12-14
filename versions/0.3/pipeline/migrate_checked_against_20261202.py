#!/usr/bin/env python3
"""Replace an incident's `verification` with `checked_against` and `check_note`. One-off,
kept for provenance.

Until now an incident carried verification: verified, partially_verified or unverified.
The words said how sure we were, but what they recorded was what had been read, and
partially_verified covered both a primary read in part and only reports of it. From now:

  checked_against  primary_full, primary_partial, secondary_only or not_checked
                   (run.CHECKED_AGAINST): what the claims were checked against
  check_note       one sentence: what was read and what is still unconfirmed

The mapping was decided by the curator on 2026-12-02 from each dossier's
## Verification notes: verified is primary_full; partially_verified and unverified are
mapped one by one in MAP below. The notes in NOTE are written from the same section.

This script:
1. reads the old ledger column `verification` from the file as it stands;
2. writes checked_against and check_note into the ledger's incident columns;
3. appends one row per incident to the incident log, label checked_against (and
   check_note where there is one), proposed the old value, reason "migrated";
4. writes every dossier's frontmatter from the ledger (decide.render), which drops
   `verification`; a dossier with no ledger row is written directly.

    python 0.2/pipeline/migrate_checked_against_20261202.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
import ledger  # noqa: E402
import decide  # noqa: E402

# the old column, read without error for this run only
ledger.RETIRED_COLUMNS = (*ledger.RETIRED_COLUMNS, "verification")

DEFAULT = {"verified": "primary_full", "partially_verified": "primary_full",
           "unverified": "not_checked", "": "not_checked"}
MAP = {
    # partially_verified, read in part
    "MIG-0049": "primary_partial", "MIG-0051": "primary_partial",
    "MIG-0441": "primary_partial",
    # partially_verified, only reports of it read
    "MIG-0015": "secondary_only", "MIG-0022": "secondary_only",
    "MIG-0031": "secondary_only", "MIG-0032": "secondary_only",
    "MIG-0034": "secondary_only", "MIG-0035": "secondary_only",
    "MIG-0036": "secondary_only", "MIG-0044": "secondary_only",
    # unverified
    "MIG-0048": "secondary_only", "MIG-0052": "secondary_only",
    "MIG-0012": "primary_full",
}
NOTE = {
    "MIG-0007": "AI Village's original post read; the no-chat comparison is asserted only in the year-end summary, without details.",
    "MIG-0011": "AI Village's post read; the episode is one sentence there and the original X post would not load.",
    "MIG-0012": "LessWrong post read in full; agent counts likely inflated, and no log shows agents acting on each other.",
    "MIG-0017": "rubyhack.ai read in full; the OpenAI attribution is the authors' belief, and the agent count and key theft are unconfirmed.",
    "MIG-0019": "Dream Research Labs read in full; the target and China are named only by the press, and the vendor's archive is undisclosed.",
    "MIG-0030": "CMU's news release read; no paper stands behind it and the operators are unknown.",
    "MIG-0033": "The SDNY indictment read; the March 2026 plea is known only from the press.",
    "MIG-0039": "Waymo's blog read in full; it is the operator's own account, with no independent source.",
    "MIG-0043": "NorForge's report read in full; the Deere and SharkNinja victims come from Reuters, not read.",
    "MIG-0045": "Wikimedia's post read in full; the OpenAI attribution is a belief and the outage link only a may-have.",
    "MIG-0046": "Microsoft's report read in full; ARTEX use is Microsoft's assertion, data theft unconfirmed, Reuters not read.",
    "MIG-0047": "CrowdStrike read in full; two or more agents rests on Microsoft, the bank breaches on a Korean report not read.",
    "MIG-0049": "DHSC's response read in part; the Tobacco Control paper's own wording on AI bots is not read.",
    "MIG-0051": "CrowdStrike's post read in full, but its full report is gated and Clarín not read; no date for this actor.",
    "MIG-0441": "Acronis read verbatim in its first half; the Taipei 119 section, victims and attribution only as a summary.",
    "MIG-0015": "Giskard's analysis of the X posts read; the posts themselves and Bankr's statements were not.",
    "MIG-0022": "Reuters read; it could not establish whether the cases were linked to the rogue agent.",
    "MIG-0031": "The Register read; Michael Eisen's own post, which it quotes, would not load.",
    "MIG-0032": "ABC News read; Tim Graham's analysis is unpublished, and operators and coordination are not stated.",
    "MIG-0034": "TechCrunch and NBC Bay Area read; the mechanism is the reporters' reading of livestream videos.",
    "MIG-0035": "Rest of World read; the NewsGuard report it rests on refused automated reading.",
    "MIG-0036": "NZ Herald read; the Norton report it cites was neither linked nor read.",
    "MIG-0044": "TechCrunch read in full; the CERT-In advisory timed out.",
    "MIG-0048": "Decrypt and Let's Data Science read; both rest on the Washington Post, which refused the fetch.",
    "MIG-0052": "TechCrunch and Reuters read; OpenAI's own entry did not render.",
    "MIG-0002": "Not checked: recorded before verification notes were kept.",
    "MIG-0005": "Not checked: recorded before verification notes were kept.",
    "MIG-0013": "Not checked: recorded before verification notes were kept.",
    "MIG-0025": "Not checked: recorded before verification notes were kept.",
}


def main():
    with open(run.LEDGER, encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    if not raw or "verification" not in raw[0]:
        sys.exit("the ledger has no verification column; this migration runs once")
    bad = [k for k, v in NOTE.items() if len(v) > 200 or "\n" in v]
    if bad:
        sys.exit(f"check_note too long: {', '.join(bad)}")
    old = {r[ledger.KEY]: r["verification"] for r in raw
           if r["canonical"] == "true" and r["incident_key"]}
    by_inc = {r["incident_key"]: r[ledger.KEY] for r in raw
              if r["canonical"] == "true" and r["incident_key"]}
    updates, log = {}, []
    for inc, key in sorted(by_inc.items()):
        was = old[key]
        value = MAP.get(inc, DEFAULT[was])
        note = NOTE.get(inc, "")
        updates[key] = {"checked_against": value, "check_note": note}
        log.append({"mig_key": inc, "label": "checked_against", "proposed": was,
                    "decision": value, "final": value,
                    "reason": "migrated from verification", "decided_on": run.TODAY,
                    "sheet_generated_on": ""})
        if note:
            log.append({"mig_key": inc, "label": "check_note", "proposed": "",
                        "decision": note, "final": note,
                        "reason": "migrated from ## Verification notes",
                        "decided_on": run.TODAY, "sheet_generated_on": ""})
    ledger.write(run.LEDGER, "incidents", updates, keep_absent=True)
    decide.append_log(run.THIS, "incident", log)
    n = decide.render(run.THIS)
    loose = 0
    for path in run.all_dossiers():
        meta, body = run.read_dossier(path)
        if "verification" not in meta:
            continue
        inc = meta.get("mig_key")
        meta["checked_against"] = MAP.get(inc, DEFAULT[meta.pop("verification") or ""])
        if NOTE.get(inc):
            meta["check_note"] = NOTE[inc]
        run.write_dossier_body(path, meta, body)
        loose += 1
    print(f"{len(updates)} incident(s) migrated in the ledger, {len(log)} log row(s); "
          f"{n} dossier(s) written from the ledger, {loose} directly")


if __name__ == "__main__":
    main()
