# Review card: common

Read before deciding any label on sheet 1 or sheet 2. The cards say how to check a
proposal; they do not define labels. Definitions stay in `../../docs/definitions.md`, the
taxonomy files and `resources/classifier-design-notes.md`. Each point names the incident
that taught it.

Keep each card to one page. Add a point only when a review teaches something new; drop a
point when the classifier no longer needs it.

## Reading

- **Was the primary source read?** AIID entries and press summaries can misstate who the
  agents were and what they did (MARI-0028: AIID says anti-vandalism bots, the study shows
  interlanguage-link bots; MARI-0029: AIID blames one modified algorithm on the wrong date).
  Record what was read in `checked_against`, not how sure we are.
- **Did the classifier see the deciding quote?** Classifiers see only the context reading
  (`versions/0.3/context/`), which is shallower than a review. When the evidence that decides a label
  comes from our own reading, the classifier's "no" or "possible" says little
  (MARI-0016, MARI-0020, MARI-0027, MARI-0053 on the golden set of 2026-12-07).
- **Is the quote the source's, or a summary of it?** Quotes that came through a fetch
  summariser or an AIID record must be checked against the page (MARI-0039: "at scale" is
  AIID's wording, not Waymo's).
- **What is the source silent on?** Say it in the note: no ablation, no count, the post
  would not load. Silence after reading is `not_stated`, not absence.

## Judging

- **Record what occurred, say whether it contributed.** A property the text shows happening
  counts even if its effect on the harm is not shown; the note says which (curator,
  2026-12-06). An attempt counts as an event.
- **A feature of the setup is not an event.** Agents that could message each other, share
  a model or share a store show nothing until the text shows it used.
- **Count agents, not systems.** One fleet or one product can hold many agents; a record
  that shows one agent is out of scope.
- **Challenge decided labels too.** A label decided earlier is checked against the source
  like a proposal (MARI-0016: I28 dropped on a re-read).
- **Check our own past reasoning against the source.** An earlier note can overreach
  (MARI-0053: "several agents fully exploited" was read as "each alone"; the source does not
  say how they got there).
- **An incident's proposal can rest on its weakest record.** Gate MA and its basis are
  proposed per record, so an incident with a thin record and a full one can get the thin
  record's answer. Check the basis against the incident's best source (MARI-0020: proposed
  presumed from Hugging Face's post; OpenAI's report shows a credential handoff; MARI-0040).
- **Influence networks: shown or presumed.** `shown` when the source says the network did
  something one account could not, such as accounts amplifying each other or a grassroots
  look that worked; `presumed` when it says only that there were many accounts, or that
  scale was the operator's aim (curator, 2026-12-10; MARI-0003 presumed, MARI-0035 shown).

## Notes on sheet 2

- English, about 400 characters, reasoning only. Open with "Written by Claude." when Claude
  writes it.
- Name the property or instance behind each label, give the quote, and say what is not
  shown.
- Say when the curator took a proposal without a new source check (MARI-0029).
- Write decisions on the sheet; run `run.py review` only when the curator says so.
