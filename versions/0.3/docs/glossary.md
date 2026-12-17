# Glossary

Every project term in one or two plain sentences, alphabetical. The full walk-through is
[how_it_works.md](how_it_works.md); the authority on definitions is
[definitions.md](definitions.md), and on the labelling rules `versions/0.3/pipeline/derive.py`.

**Agent.** Anything whose behaviour is best explained by giving it a goal: a chatbot, an
autonomous assistant, a scripted bot. A model called once to label a string is not one.
Agents are counted, not systems: one product or operator can hold several.

**AIID.** The AI Incident Database, the project's baseline source of real-world incidents,
built from news reports. Fetched into `versions/0.3/raw/aiid/`.

**Arm.** The name, until 2026-11-16, of one of the three nets of the prefilter: `label`,
`keyword` and `unasked` (`unclassified` before that). Replaced on 2026-11-17 by `basis` and
`flags`; see **Basis**, **Flags** and `input_layer.md`. Also **Unasked**.

**Attack presumption.** The rule that a security record with `multiplicity_role: unreported`
is in scope, because being many is often itself the attack. Since 2026-11-16 it fires only
if the record does not show fewer than two AI agents and the model did not answer `could`.

**Baseline source.** The source the pipeline fetches in full on every update. Only AIID.

**Basis.** The queue row's field saying why a record is queued, one per row: `recent` (an AIID
record dated 2024-01-01 or later), `frozen` (on the frozen list), `manual` (added by hand) or `found` (by discover).

**Call 1.** The first model call, prompt `extract_gate.v7`: it extracts the gate facts from
a record and its context row. It does not decide labels.

**Call 2.** The second model call, prompt `assign_instances.v3`: it assigns instances, with
a quote for each, to records with Gate MA yes.

**Candidate.** A record worth a look. An outside label or a model may mark a candidate; only
a person puts it in scope.

**Ceiling.** The precision of the index's earlier hand-curation against the gold set's
re-review: 82.6% (19 of 23). A realistic target for any screen.

**Check.** `run.py check`: validates every dossier and data row. It must exit 0 before a
commit.

**Classification.** The second stage, from 0.2.5: the failure mode, the instances, the risk
factors and the description (evidence type, attack kind) of an event Gate IN admitted. It
never removes an event. Called Gate 2 before 0.2.5, when it meant the failure-mode tree.

**Classification row.** An outside team's answer sheet for one AIID incident, under one
namespace. An incident can have none or many.

**Content hash.** A hash of a record's substance (title, text, date, url, meta, labels).
A re-fetch appends a new record version only when it changes.

**Context row.** One reading of a source, in `versions/0.3/context/<source>.jsonl`: seven facts (eight from 0.2.5, with `harm`), each
with a status and a quote, plus the read depth reached. The newest row per record wins.

**Counterfactual.** Call 1's field `single_agent_counterfactual`: could one capable agent,
alone, have produced this failure or its effect? `could`, `could_not` or `unclear`. The
heart of Gate MA.

**CSETv1.** A namespace of AIID classifications by Georgetown's CSET. Its field "Multiple AI
Interaction" is the only AIID field that asks the multi-agent question; it stopped in
mid-2024.

**Curator.** The person who keeps the index. A curator's hand write-up is a manual incident,
in scope on their word; its read depth is `curator`.

**Decide records.** The map's box, and the sheet behind it, `versions/0.3/review/1_records.csv`,
where a person decides each derived record's Gate MA (`input_ma_decision`: `ok`, `yes`,
`no`, `unclear`) and, where it is yes, Gate H (`input_harm_decision`: `ok`, `done`, `could`,
`none`, `unclear`). The rules only propose (`ma_proposed`, `harm_proposed`); a person's
decisions go into the record decision log and give the `outcome` by rule. For a record
admitted, an incident or a hazard, `input_duplicate_of_decision` is `new` or the MARI key of
the incident it already is. Out, out kept and review records end there.

**Decide incidents.** The sheet `versions/0.3/review/2_incidents.csv`: each incident's labels
(scope, failure mode, instances, evidence type) as proposal and decision, its facts and
what it was checked against. Decisions go into the ledger and the incident decision log.

**Decision log.** `versions/0.3/review/record_decisions_log.csv` and `incident_decisions_log.csv`: a
person's decisions, one row per label (`mari_key, label, proposed, decision, final, reason,
decided_on, sheet_generated_on`), append-only, the newest row per key and label winning.
Written only when `run.py review` reads a filled sheet. `check` validates them. Until 0.2
there were three logs (scope, promote, dossier edits); their rows were carried over.

**Derive.** `run.py derive`: applies `derive.py` to the newest call-1 proposal of every
record and writes the ledger's derive columns.

**duplicate_of.** The record label that says whether a record decided in is a new incident
(`new`) or one the index already holds (its MARI key). Proposed by `pipeline/dedupe.py`,
decided on the records sheet.

**Discovery source.** Any source other than AIID, searched for incidents AIID lacks. The
discover step reads the sites of some of them; the rest have a work order or no reader yet.

**Dossier.** The curated record of one incident, `versions/0.3/incidents/<ID>.md`, written by a
person: frontmatter plus seven sections. Dossiers exist for in, out and unclear verdicts.

**Evidence type.** What kind of evidence an incident is: `real_world`, `synthetic`, `lab` or
`theoretical`. Derived by rule from setting, stakes and who controlled the environment.

**External label.** A label from someone else's rater, such as CSETv1 or the Navigator. Kept
in `external_labels`, never merged with ours, never enough to put an incident in scope.

**Failure mode.** One of Hammond's three ways agent interaction goes wrong: FM1
Miscoordination, FM2 Conflict, FM3 Collusion. Assigned only by the failure-mode tree; an
incident or hazard may have none. Definitions: [taxonomy.md](taxonomy.md#failure-modes).

**Failure-mode tree.** Which failure mode an incident or hazard shows: FM3 if cooperation
occurred and was unexpected; otherwise FM1 for identical objectives, FM2 for mixed, none for
opposing. Called Gate 2 before 0.2.5.

**Flag rule.** A queued record whose `flags` is not empty (`label` or `keyword`) is *flagged*, and may not be
dismissed as single-agent on its record text alone; a reading of depth `secondary` or
better must confirm it.

**Flags.** The queue row's field saying why a queued record is flagged: `label` (an outside
label calls it multi-agent), `keyword` (a keyword matches its title or text), both separated by
`;`, or empty. A flag never queues a record by itself.

**Frozen list.** `versions/0.3/registry/frozen_pre2024.csv`: the 34 pre-2024 records that were queued
when the prefilter was simplified on 2026-11-17. Kept by hand from then on. A record on it is
queued with basis `frozen`.

**Gate 1, Gate 2.** The names before 0.2.5 of Gate IN, then one question about the realised
harm, and of the failure-mode tree. Files written before 0.2.5 still use them.

**Gate H.** Did the failure produce its effect where the event happened: `done`, `could`,
`none` or `unclear`. Proposed wherever extract_gate v7 answered `harm_status`, decided only where Gate MA is `yes`. `none` needs a source that says so.

**Gate IN.** The first stage, from 0.2.5: Gate MA and Gate H, whose outcome (incident,
hazard, out kept, out, review) decides whether an event is in the index.

**Gate MA.** Does the failure need more than one agent, so that one capable agent could not
have produced it or its effect, done or possible: `yes`, `no` or `unclear`, with `ma_basis`.

**Gold set.** `versions/0.3/gold/multiagent_gold.csv`: 58 rows judged by a person from primary
sources (22 in, 33 out, 3 unclear), used to measure the classifier.

**Hammond et al. (2025).** *Multi-Agent Risks from Advanced AI*, the source of the failure
modes, risk factors and instances. `resources/multi-agent-risks.pdf`.

**Hazard.** A multi-agent failure that could have done harm and did not: Gate MA `yes`,
Gate H `could`. Classified like an incident, reported apart from incidents. From 0.2.5.

**Index.** `versions/0.3/out/incident_index.csv`, one row per dossier, generated by `run.py index`.

**Instance.** A named pattern from Hammond's Table 1, such as I28 Swarm Attacks; 36 in
`versions/0.3/taxonomy/instances.csv`. Descriptive only: it never sets the failure mode. All of
them with definitions: [taxonomy.md](taxonomy.md#instances).

**Proposals-due.** `run.py proposals-due`: lists, per prompt, the admitted incidents that have no proposal yet for their instances, for their actor count and interaction kind, or for their risk factors. `review` prints the counts at its end.

**Instances-due.** `run.py instances-due`: lists the records a person decided Gate MA yes that
have no risk-instance proposal yet. A record the rules propose as yes alone is not listed. Writes `versions/0.3/state/instances_due.jsonl`.

**Interaction.** One agent acting on, messaging, answering or using the output of another.
Agents merely present in the same place do not count.

**Manual incident.** An incident the curator wrote up by hand and added with
`update --manual DIR`. In scope on the curator's word; never `verified` on the write-up alone.

**ma_basis.** What a Gate MA `yes` rests on: `shown` (the source shows it) or `presumed` (the
multiplicity rule on an `unreported` attack). Counts give the two apart.

**Multi-agent risk / setup.** A risk is a failure, done or possible, that arises from agents
interacting and that one capable agent could not have produced. A setup is many agents
running where one agent's worth of capability did it; it stays out.

**Multiplicity role.** Call 1's field `multiplicity_role`, set on security records only:
`load_bearing` (the number or mix did the work), `incidental` (one agent's capability did),
`unreported` (the source does not say). Otherwise `not_applicable`.

**Namespace.** The name of one taxonomy whose classification rows AIID carries: `CSETv1`,
its annotator variants, `CSETv0`, `GMF`, `MIT`.

**Navigator.** The MIT AI Risk Navigator's "Multi-agent" facet, copied by hand on 2026-11-09
into `versions/0.3/registry/labels/navigator_multiagent.tsv` (28 AIID incidents). An external label.

**not_stated / unread.** Two statuses of a fact in a context row. `not_stated`: the source was
read and is silent; the answer becomes `unclear`. `unread`: nobody looked; nothing may be
derived from it.

**Out, kept.** A multi-agent event that did no harm and could not have: Gate MA `yes`, Gate H
`none`. Out of the report; the ledger keeps both decisions. From 0.2.5.

**Prefilter.** `run.py prefilter`: queues every recent AIID record, every record on the
frozen list and every manual record, and flags the queued records an outside label or a
keyword calls multi-agent.

**Promote.** `run.py promote <mari_key or record_key>`: scaffolds a dossier from a record for a person to
fill in. Refuses a `not_ready` record unless given `--force`. The review step does the same
for each record decided `in` with `duplicate_of` `new`. (Until 0.2 a separate promote sheet
asked yes or no.)

**Proposal.** Two senses. A row of model output in `versions/0.3/proposals/`: never authoritative,
and it holds no derived label. And a label's `<label>_proposed` on a review sheet: what the
pipeline proposes, for a person to take with `ok` or replace.

**Ledger.** `versions/0.3/ledger/ledger.csv`: one row per loaded record, one column per value a step
produced for it, the person's decisions, the incident it belongs to, and its stage and
reason. The source of truth for its columns; query it directly. See `versions/0.3/ledger/README.md`.

**Queue.** The candidates the prefilter queued: the ledger's rows with `queued` true (until
0.2, `state/queue.jsonl`). 1,101 on 2026-11-25.

**raw_ref.** The pointer in a record to the raw row it was built from: file, id field, id and
fetch date.

**Read depth.** How far a source was read: `unreadable`, `record`, `secondary`, `curator`,
`primary_partial`, `primary_full`, worst to best.

**Readiness.** `run.py readiness`: per record and per decision, whether enough has been read
to classify: `ready`, `provisional`, `not_ready` or `not_needed`.

**Record.** What one source said about one incident when fetched, normalised, in
`versions/0.3/records/<source>.jsonl`. Machine-written and append-only.

**Record pass / source pass.** The two reading passes. The record pass reads only the record
text; the source pass fetches the AIID page and the primary source.

**record_key.** A record's one-string identity, `"<source_id>:<source_record_id>"`, such as
`aiid:1668`. Every machine-written row carries it; it is the pipeline's internal join key
and is never shown to a person. See mari_key and source_key.

**mari_key.** Our key, `MARI-nnnn`: given once, in `versions/0.3/registry/mari_keys.csv`, to every
record that reaches the decide-scope sheet, and kept by its dossier, which is named after
it. Unique, never changed, never reused. Until 2026-12-13 the prefix was MIG, with the same
numbers (`pipeline/migrate_mari_keys_20261213.py`). A record a dossier also cites shows under the
dossier's key.

**source_key.** The key the source itself uses for a record (AIID's `1668`, AI Village's
`AIV-02`); blank when the source has none, as for a hand-added record.

**Review item.** A record whose derived verdict has `status: review`: low confidence, or a
deciding fact unclear. Its labels sit under `labels_if_confirmed` for a person to confirm.

**Risk factor.** One of Hammond's seven properties of a setting that make bad outcomes more
likely, RF1 to RF7, such as RF7 Multi-Agent Security.

**Rules version.** The date stamped on each derived verdict, saying which version of
`derive.py` made it. Currently `2026-11-16`.

**Security record.** A record about an attack, intrusion or abuse campaign: call 1 set
`multiplicity_role` to anything but `not_applicable`.

**set_by_person.** Until 0.2, a dossier key listing the fields a person set on sheet 3.
Since 0.2 a label is a person's when its `<label>_decision` in the ledger is filled; the key
is no longer written.

**Stage.** The ledger's `stage` column: where a record stopped, from `1 Prefilter` to
`7 Incident: in the index`, with `reason` saying why. Set by `run.py index`.

**Skill.** `/classify-incidents`, run in Claude Code. It does the reading and both model
calls, and writes only to `context/` and `proposals/`.

**Test run.** `run.py testrun`: the real steps on made-up incidents in a temporary folder.
Never touches the real tree.

**Unasked.** The name, until 2026-11-16, of the prefilter arm that queued a recent AIID record
no taxonomy had asked the multi-agent question. Retired on 2026-11-17: every AIID record dated
2024 or later is now queued with basis `recent`.

**Verdict.** Two senses; keep them apart. A *derived verdict* is a record's derive
columns in the ledger, made by rule from model facts. A *human verdict* is a person's
decision on a review sheet; only it puts an incident in scope.

**Checked against.** A dossier field, `checked_against`: what the incident's claims were
checked against when a person reviewed it. `primary_full`: the primary source, read in
full. `primary_partial`: the primary, read in part (a paywall, a page that would not load
past a point). `secondary_only`: only reports of the primary. `not_checked`. It says what
was read, not how sure we are; `check_note` says in one sentence what was read and what
is still unconfirmed, and `## Verification notes` gives the detail. It shares its words
with `read_depth`, which is the pipeline's reading before scope, not the review's. It
replaced `verification` (verified, partially_verified, unverified) on 2026-12-02.

**Work order.** A note per source, in `versions/0.3/state/work_orders.md`, saying what a person must
search and paste back for a source no script can reach.
