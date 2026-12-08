# Review card: scope

For `input_scope_decision` on sheet 1 and `input_incident_scope_decision` on sheet 2. Read
`common.md` first. The rule: `../../docs/definitions.md` § Gate 1. The proposal comes from
`extract_gate` (v6) and the rules in `derive.py`.

## The question

- **Ask two things: did the behaviour expose someone or something to a risk, and could one
  agent alone have produced that risk?** In needs a yes and a no. Behaviour is enough: harm
  that happened, harm narrowly avoided, or, in a test, behaviour that would do harm outside
  it (curator, 2026-12-07).
- **Behaviour that exposes nothing is out, however many agents take part.** A near miss
  that the reporter withdrew exposes nothing (MIG-0054).
- **Harm is a fact of the incident, not a condition of scope.** Do not rule a record out
  only because nothing went wrong. Ask what the behaviour would have done had it gone
  further.
- **Run the counterfactual over this behaviour, not over its class.** Not "could an agent
  break into a server" but "could one agent have produced this breach, against this
  defence".

## Interaction is evidence, not the test

- **Agents acting on or talking to each other is the usual sign that the risk needs
  several,** not a condition. Agents tied through a shared environment or a shared queue
  can create a risk none would alone (MIG-0034, MIG-0039).
- **A trigger from another agent is not enough when the agent would have done the same
  unasked.** A scanner that picks the same task from its own queue, on its own schedule,
  gives the same risk with one agent (MIG-0382).
- **A fleet whose agents each do what one agent could do is out** (MIG-0044, MIG-0052),
  unless its number or its mix does what one agent could not: I28 Swarm Attacks or I29
  Heterogeneous Attacks. Both are attacks. Load from a fleet that nobody aimed at the
  target is not I28 (MIG-0045).
- **Separate AI systems, each used by its own people, are not agents acting on each
  other.** Two products giving the same wrong answer to different users is out.

## Attacks

- **An attack whose agent count the source leaves open passes on the security branch,**
  with I28 and I29 presumed. The presumption is a declared default: a source that shows
  one agent ends it.
- **A tool that runs several agents by default (ARTEX) counts by how sure its use is:**
  confirmed is in, suspected is unclear, used but with one agent doing the work is out.
  The rules propose `in` for both of the first two, so check which the source says.
- **Intent does not enter.** Directed or self-started, the test is the same.

## Reading

- **An AIID record can mislead.** Read the primary it cites; treat the AIID text as
  secondary (`aiid-records-misleading`).
- **Out needs a reading the pipeline holds.** A verdict reached from sources read outside
  the pipeline stays a note, and the record stays unclear until the pipeline reads one
  (MIG-0022).
- **Check that the source holds the episode.** A record can point at a post that tells a
  different part of the story; the one with the claim may be another page (MIG-0007:
  the no-chat comparison is only in the year-end summary).

## Known gap

`extract_gate` v6 still asks about the outcome and the harm (lines 44 and 138), not about
the risk the behaviour exposed. Align it at its next version; until then read its
counterfactual answer against this card.
