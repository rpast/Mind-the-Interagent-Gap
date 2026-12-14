#!/usr/bin/env python3
"""Move what no longer holds out of a dossier's notes into ## Notes history. One-off, kept
for provenance.

Until now ## Verification notes and multi_agent_basis only grew: each dossier carried the
text it was made with, saying `unverified`, I28 and I29 presumed or no failure mode after
those had been decided otherwise. Decided by the curator on 2026-12-13: the notes in force
say only what holds now, and everything before goes to the history.

For every dossier this script:
1. keeps in ## Verification notes the curator's notes that still hold, with the edits in EDIT
   (a paragraph with an edit says it was revised), or the text in WHOLE;
2. moves every other paragraph, and the original of every edited one, word for word to
   ## Notes history;
3. keeps in multi_agent_basis the statements since Gate IN was decided (2026-12-09), or the
   last one where there are none, and moves the older ones to the history.

No label or fact is touched. The wording in EDIT and WHOLE was written by Claude from the
incident log, the ledger and the notes themselves. MIG-0040 is left to sheet 2, where its
note waits with a label change. A dossier that has a ## Notes history is skipped.

    python versions/0.2/pipeline/migrate_notes_history_20261213.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402

DAY = "2026-12-13"
SKIP_NOTES = {"MIG-0040"}

# words of the label `verification`, replaced by checked_against on 2026-12-02
OLD_LABEL = re.compile(r"(?:: |; )(?:partially_verified|unverified)\.|"
                       r" Stays partially_verified\.")

EDIT = {
    "MIG-0006": [(" - the url field points to an aggregator; replace with this", "")],
    "MIG-0008": [(" - the url field points to an aggregator; replace with this", ""),
                 (" and should be removed from systems", "")],
    "MIG-0016": [("I35 and I28 kept, both quoted.",
                  "I35 kept, quoted. I28 (swarm attacks) dropped by the curator on 2026-12-05, "
                  "after collusion.wiki was read again in full: it shows no attack, the agents' "
                  "posts being 'all in service of their timed information-retrieval tasks', and "
                  "it does not tie the moderator's 'losing battle' to the number of agents.")],
    "MIG-0017": [(" I28; I29 presumed.", "")],
    "MIG-0019": [(" I28 from PoC had no quote: now presumed.", "")],
    "MIG-0029": [("our Gate 2 tree", "our failure-mode tree")],
    "MIG-0030": [(" I28; I29 presumed by rule.", "")],
    "MIG-0042": [("In scope only for one vendor:", "The only link between agents is at one vendor:")],
}

# a paragraph added to the notes that hold: facts only an older paragraph or the log gave
ADD = {
    "MIG-0016": "The Vanderbilt link shortener is part of this incident by the curator's decision "
                "that both are one swarm. FM3 and I35 rest on the wiki evidence: nothing on the "
                "Vanderbilt side shows one agent acting on another's message. How the agents got in "
                "there is unknown, and the FBI queries are the visitors' claims, not confirmed.",
    "MIG-0021": "Village days 405-420; the date is the post's.",
    "MIG-0027": "Village days 423-444; the date is the post's.",
    "MIG-0038": "I28 and I29 are not presumed: the source states the mechanism, which is I30.",
    "MIG-0053": "FM3: uninstructed, the agents made the cache a channel and passed an attack "
                "method on. I12: stale notes in it misled other agents.",
}

WHOLE = {
    "MIG-0005": "Never checked against the primary source. Screened out on 2026-11-13: not "
                "multi-agent.",
    "MIG-0007": "The original post (29 August 2025) shows two copying instances; the no-chat "
                "comparison is asserted only in the year-end summary, without details. Gate MA "
                "stays unclear.",
    "MIG-0013": "Never checked against the primary source. Screened out on 2026-11-13: not "
                "multi-agent.",
    "MIG-0014": "Post of 25 March 2026. The operators assigned the saboteur roles, so the "
                "deception was designed, not emergent. Small sample.",
    "MIG-0022": "Event dates are not given; the date is the Reuters report's. Reuters could not "
                "establish whether these cases were linked to the rogue agent, and the record "
                "shows no agent acting on another. Gate MA stays unclear.",
    "MIG-0025": "Never checked: no source beyond the schedule entry was found. Gate MA stays "
                "unclear.",
}

CLAUDE_PROSE = ("Written by Claude (claude-opus-5-5)", "Source-pass quotes came through")
PROSE = ("The sections above were written by Claude from the pipeline's readings; their quotes "
         "came through WebFetch's summariser and are not known to have been checked against the "
         "page.")


def notes_in_force(inc, text):
    """(the notes that hold, the paragraphs that go to the history)"""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if inc in WHOLE:
        return [f"Curator, {DAY}: Written by Claude. {WHOLE[inc]}"], paras
    keep, old, edits = [], [], list(EDIT.get(inc, []))
    for p in paras:
        m = re.match(r"Curator, (\d{4}-\d\d-\d\d): ", p)
        if not m:
            old.append(p)
            continue
        new = OLD_LABEL.sub(".", p) if "Stays partially" not in p else OLD_LABEL.sub("", p)
        for pair in [e for e in edits if e[0] in new]:
            new = new.replace(*pair)
            edits.remove(pair)
        if new != p:
            old.append(p)
            new = new.replace(m.group(0), f"Curator, {m.group(1)}, revised {DAY}: ", 1)
        keep.append(new)
    if edits:
        sys.exit(f"{inc}: edit not found: {edits}")
    if inc in ADD:
        keep.append(f"Curator, {DAY}: Written by Claude. {ADD[inc]}")
    if all(c in text for c in CLAUDE_PROSE):
        keep.insert(0, PROSE)
    if not keep:
        sys.exit(f"{inc}: no note in force")
    return keep, old


STATEMENT = re.compile(r"(?<=[.?!]) (?=Scope reason given by|Scope decided `|Gate MA `|"
                       r"Promoted on sheet)")


def basis_in_force(basis):
    parts = STATEMENT.split(basis.strip())
    dated = [re.search(r" on (20\d\d-\d\d-\d\d)", p) for p in parts]
    first = next((i for i, d in enumerate(dated) if d and d.group(1) >= "2026-12-09"
                  and parts[i].startswith(("Scope", "Gate"))), len(parts) - 1)
    return " ".join(parts[first:]), " ".join(parts[:first])


def main():
    done = 0
    for path in run.all_dossiers():
        meta, body = run.read_dossier(path)
        inc = meta["mig_key"]
        if run.section_text(body, run.HISTORY):
            continue
        before = body
        meta["multi_agent_basis"], old_basis = basis_in_force(meta.get("multi_agent_basis") or "")
        if inc not in SKIP_NOTES:
            text = run.section_text(body, "Verification notes")
            keep, old = notes_in_force(inc, text)
            # replace_notes moves the whole old section; only what no longer holds goes
            body = run.replace_notes(body, "\n\n".join(keep)).split(f"\n## {run.HISTORY}\n")[0]
            body = run.to_history(body.rstrip() + "\n", "Verification notes", "\n\n".join(
                p for p in old if not p.startswith("_pending")))
        body = run.to_history(body, "multi_agent_basis", old_basis)
        if body != before or old_basis:
            run.write_dossier_body(path, meta, body)
            done += 1
    print(f"{done} dossiers written")


if __name__ == "__main__":
    main()
