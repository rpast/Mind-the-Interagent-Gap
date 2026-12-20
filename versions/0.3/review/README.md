# review

Where a person decides. Two sheets, two logs. Since 0.2; the
code is `../pipeline/decide.py`.

| file | what | who writes it |
|---|---|---|
| `1_records.csv` | sheet 1: one row per record awaiting a person: its Gate MA and Gate H and, if admitted, whether it is an incident the index already holds | `run.py review`; a person fills it |
| `2_incidents.csv` | sheet 2: one row per incident: its labels and facts | `run.py review`; a person fills it |
| `1_records_help.txt`, `2_incidents_help.txt` | how to fill each sheet in, and the values each input column takes | `run.py review`, with its sheet |
| `.1_records.snapshot.json`, `.2_incidents.snapshot.json` | hidden: what each sheet showed when it was written, so review can tell what you changed | `run.py review`, with its sheet; never edit it |
| `record_decisions_log.csv` | every decision made on sheet 1, one row per label | `run.py review`, when it reads sheet 1 |
| `incident_decisions_log.csv` | every decision made on sheet 2, one row per label or fact | `run.py review`, when it reads sheet 2 |
| `spot_checks.md` | each sample check on sheet 1: how the sample was drawn, what it found, what was decided | by hand, with each check |
| `cards/` | review cards: what to check before agreeing with a classifier, one card per classifier and `common.md` for all; learned from past decisions | by hand, when a review teaches something new |

## The sheets are CSV files

Since 2026-11-30 the sheets are CSV, not workbooks: UTF-8 with a byte-order mark,
comma-separated, one header row. **A column you fill in is named `input_<column>`**
(`input_ma_decision`, `input_checked_against`, `input_reason`); every other column is for
reading. That prefix is the only mark: a CSV file has no colours and no dropdowns, so the
values each input column takes are listed in the sheet's `_help.txt`.

- Open it in LibreOffice, Excel or a text editor; keep the header row as it is.
- Save it as CSV in UTF-8. A sheet saved with semicolons (as a Polish or German Excel
  does) is read too. A sheet in another encoding is refused, and left as it is.
- Excel turns a date such as `2026-06` into its own format when it saves; LibreOffice, or a
  text editor, keeps what you typed. A date that is not ISO is refused on its row.
- The snapshot beside the sheet must stay: without it review cannot tell what you changed,
  and refuses the sheet. Delete both and run review to get them again.

Both logs have the same columns: `mari_key, label, proposed, decision, final, reason,
decided_on, sheet_generated_on`. `proposed` is what the pipeline proposed, `decision` what
the person wrote, `final` the value it settled on. They are append-only;
the newest row per `mari_key` and label wins. The current values are also in the ledger
(`../ledger/ledger.csv`): the record decisions in its `ma_*`, `harm_*`,
`duplicate_of_*` and `dossier_*` columns, the incident's in its incident columns. A ledger `*_decision` column
holds the log's `final`, the value settled on.

The sheets are generated and, since 2026-11-30, committed with their snapshot and help, so
they show in a file browser that hides ignored files. A sheet and its snapshot are
committed together: one without the other cannot be read. The logs are data and are
committed. Do not edit the logs by hand.

## Proposal and decision

Every label on both sheets has three columns:

| column | holds |
|---|---|
| `<label>_proposed` | the pipeline's proposal |
| `<label>_why` | why: the rule, the confidence, the evidence |
| `input_<label>_decision` | yours: the proposed value to agree with it, or another |

Below, a column is named without its `input_` prefix where the prose is about the value
(`ma_decision`); in the file it is `input_ma_decision`.

- **Blank is never agreement.** A label you leave blank stays undecided.
- Writing the proposed value is agreement. A typed `ok` is still read as the proposed
  value.
- For a list (instances), your list replaces the proposed one whole.
- If the proposal changed after the sheet was written (a new prompt, a new reading), an
  `ok` is refused and the row comes back with the new proposal. The log keeps the value
  you agreed to.

## Sheet 1: decide records

One row per record that has a verdict and is in no incident yet, with no decision. Gate IN
is decided here, in two labels (`../docs/definitions.md` § Gate IN). Column `ask`: `yes`
(the rules propose it in, or the model's confidence is low: decide it), `check` (the
rules propose out: decide only to sample-check them), `duplicate` (you admitted it; it
still needs `duplicate_of`), `decided` (decided before; change it to decide again),
`incident` (the record of an incident whose decisions leave it out of the index; see
sheet 2).

- `ma_decision` (Gate MA): `yes`, `no` or `unclear`.
  - yes: the failure needed two or more AI agents, done or only possible; one agent could
    not have produced it;
  - no: one agent, or many doing what one could have done;
  - unclear: the source was read and does not say.
- `harm_decision` (Gate H), where Gate MA is yes: `done` (the failure had its effect where
  it happened, in an experiment too), `could` (shown possible, stopped, disclosed, a near
  miss), `none` (the source shows nothing happened and nothing could) or `unclear`. Card:
  `cards/gate_h.md`.
- `outcome`, for reading: what the two decisions give, by rule: `incident` (yes, done),
  `hazard` (yes, could), `out_kept` (yes, none), `out` (no), `review` (unclear). Never
  typed. Incidents and hazards are admitted: they get a dossier and are reported apart.
- `duplicate_of_decision`, needed for every record admitted: `new`, or the MARI key of the
  incident the record already is. The proposal comes from `pipeline/dedupe.py` (same url,
  or close text and dates).

Every proposal is the rules' one answer: a reason to ask you (`why_a_person`) sends the
row to you and never changes the proposal (rules 2026-12-09).
- `reason`: optional, one line; it goes into the log. On a decided row whose decision you
  leave as it is, it is logged under label `reason`, so a spot check leaves its trace. On
  an incident's row (`ask` `incident`) it is also added to the dossier's scope basis
  (`multi_agent_basis`), with or without new decisions.
- `scope_basis`, for reading: why the scope is what it is now. For an incident, its
  dossier's `multi_agent_basis`; for a decided record, the reason logged with its decision.
  Every change of an incident's scope, on either sheet, is added to `multi_agent_basis`
  with its date and reason.

What the next run does: admitted + `new` makes the dossier (its labels proposed from the
record; its Gate MA and Gate H decided, by you); admitted + a MARI key adds the record to
that incident's sources; any other outcome is logged and the record leaves the sheet. A
row with a value that is not allowed, or admitted with no `duplicate_of`, is reported and
comes back.

Right of `input_reason`: everything extracted for the record (the model's answers with
quotes, the rules' steps, the reading of the source).

## Sheet 2: decide incidents

One row per incident that is admitted (an incident or a hazard), or not yet decided: what
the index holds. An incident whose decisions leave it out (Gate MA no or unclear, Gate H
none or unclear) leaves the sheet on the next run. Its dossier and MARI key stay, and its
canonical record shows on sheet 1 with `ask` `incident` and its decisions; changing them
to an incident or a hazard puts it back on sheet 2 (the decision goes into the incident
log).

Eleven labels, each with its proposal, the proposal's reason, and your decision:

| label | values | proposed by |
|---|---|---|
| `incident_ma` | yes, no, unclear (Gate MA) | the rules (derive.py) |
| `incident_ma_basis` | shown, presumed: what a yes rests on | the rules; for a hand-added incident, nobody: you decide |
| `incident_harm` | done, could, none, unclear (Gate H) | the rules, from extract_gate's `harm_status` |
| `stakes` | real, simulated, none: what the setting put at stake. A done is an incident only on real stakes (people, money, data or working systems); on simulated stakes or none it is a hazard (2026-12-16) | extract_gate's `stakes` |
| `failure_mode` | FM1, FM2, FM3, none | the rules, from the Classification tree |
| `instances` | ids separated by `;`, or none | the `assign_instances` prompt |
| `evidence_type` | real_world, synthetic, lab, theoretical | the rules |
| `attack_kind` | cyberattack, social_engineering, none, unclear | a rule from extract_gate's security flag (below) |
| `actor_count` | a whole number, a lower bound such as `100+` (at least 100 agents), or unclear | the `describe_incident` prompt, else extract_gate |
| `interaction_kind` | communication, one-acting-on-another, orchestration, shared-environment, none, unclear | the `describe_incident` prompt, else extract_gate |
| `risk_factors` | RF ids separated by `;`, or none | the `assess_risk_factors` prompt |

The three Gate IN labels always carry a proposal, or a reason why there is none (a record
extract_gate never judged); `check` fails otherwise. Their outcome, `incident_outcome`, is
the matrix over your decisions: an incident and a hazard are counted apart.

`attack_kind` sets cyberattacks and social engineering apart from incidents with no
adversary. Its proposal is a rule on the ledger's `rules_is_attack`, whether extract_gate
made the record a security record: not one is `none`; for one the rule proposes nothing,
since it cannot tell a cyberattack from social engineering, and you decide. All values: `../docs/taxonomy.md`.

A label you decided before shows its value in the decision column; change it to change the
label. Column `needs_you` names what on the row wants your judgement; blank, every open
proposal can be agreed as it stands. `needs_you` also names a Gate MA or Gate H decided in
the 0.2.5 migration (no log row of its own) that differs from the proposal ("harm: decided
done (migrated), proposed could"). Sheet 1 flags only Gate H (`harm`, the `done` inferred
from an old scope `in`; a Gate MA from an old scope row was the curator's own judgement);
sheet 2 flags `incident_ma` and `incident_harm`. You keep it by leaving the decision cell as it shows and writing why in
`input_reason`: `review` logs the value as your decision (reason = your text, proposed =
the current proposal) and the flag clears. Without a reason nothing is logged and the flag
stays; typing another value decides as usual. `failure_mode_proposed_names`
and `instances_proposed_names` repeat the proposal with each id's name (`I28 Swarm
Attacks`), for reading only; their decision takes ids. An instance id retired from the
taxonomy (`../taxonomy/instances_retired.csv`) leaves every proposal; a decision that held
one is opened again, with that decision minus the retired id as its proposal, and the
incident log says so.

Then `checked_against`, `check_note` and `last_verified`, filled with their current value:
change a cell to change it. `checked_against` says what the incident's claims were checked
against: `primary_full` (the primary source, read in full), `primary_partial` (the
primary, read in part), `secondary_only` (only reports of it) or `not_checked`. It records
what was read, not how sure we are. `check_note` is one sentence on one line, about 160
characters: what was read and what is still unconfirmed; the report shows it beside the
check. Raising `checked_against` sets `last_verified` to today unless you set it. Until
2026-12-02 the field was `verification` (verified, partially_verified, unverified);
`pipeline/migrate_checked_against_20261202.py` replaced it.
`incident_title`, `occurrence_date`, `systems` and `instances_presumed` follow, the same way:
the first three come from the record, the rules set the presumed instances (empty, or
`I28; I29`) when the dossier is made; change a cell to change it. `primary_url`, blank
until you fill it, is the primary source you checked the incident against; it goes into
the dossier as `primary_url`. `url`, left of it, is the first record's address and is for
reading: the records' own addresses stay in the dossier's `sources`.

Two facts record what the sources are worth, added 2026-11-30. Both are blank until you
fill them, and go into the dossier, the index and the report:

- `primary_source_kind`: what kind of source the incident rests on, the best one you
  checked: `peer_reviewed`, `preprint`, `official_report`, `operator_report`,
  `investigation`, `vendor_report`, `researcher_disclosure`, `press_release`, `news` or
  `none` (`../taxonomy/source_kinds.csv`). It describes, it does not score: scoring is
  parked.
- `external_record_check`: whether the record the incident came from (AIID, the Agent
  Incident Registry) agrees with the primary source: `matches`, `departs` or
  `not_checked` (blank is `not_checked`). For `departs`, `external_record_departure` says
  in one sentence what the record gets wrong; `check` fails on `departs` without it, and on
  a departure under any other value. This is how the report shows what we found against
  AIID (`../docs/aiid_background.md`, Record text found misleading).

`reason` goes into the incident's `multi_agent_basis` when the row decides Gate MA, its basis
or Gate H, or nothing else; given with other labels, it stays in the log. A new Gate MA or Gate
H starts the basis afresh. `verification_note` is the whole note in force, dated: it replaces
`## Verification notes`, so write everything that still holds, not only what changed. What was
replaced, note or basis, moves word for word to `## Notes history`. The same note again is not
written twice.

A row is not written when a value is not allowed, when a fact changed after the sheet was
written, or when the result would break a dossier rule (`run.py check`).

## The dossier is written from the ledger

An incident's labels and facts live in the ledger. After every review run the dossier's
frontmatter is written from it. Do not edit them in the dossier: `run.py check` fails on a
dossier whose labels differ from the ledger, and the next review writes them back. The
dossier's prose (its sections, `multi_agent_basis`, `sources`) is written by hand.

## What happens on the next run

Save the files and close them. Then run `python versions/0.3/pipeline/run.py review`, or press
Continue on the page `run.py serve` puts up (the Review step), or run `update` again. The
run reads sheet 1 and acts on it, places the incidents in the ledger, reads sheet 2,
writes the dossiers from the ledger, proposes duplicates, and writes both sheets again.

To get fresh sheets without a review run (after a change to the pipeline, or to see the
ledger as it is now): `python versions/0.3/pipeline/run.py sheets [--only records|incidents]`. It
reads nothing and decides nothing; what you typed and no review has read yet stays in its
cells for the next review. A sheet open in LibreOffice (it leaves a `.~lock` file
beside it) is left alone.

## Two incidents that are one event

Sheet 1 asks `duplicate_of` only of a record that is not an incident yet. When two incidents
turn out to be one event, a person decides which stays, and one command carries it out:

    python versions/0.3/pipeline/run.py merge MARI-0468 MARI-0001 --reason "why they are one event"

The sources of the first join the second, which keeps its key, labels, facts and prose.
Each moved record gets a `duplicate_of` row in `record_decisions_log.csv` with the reason.
The first one's dossier moves to `../incidents/merged/`, unchanged but for a note of the
merge, and its key is not used again. Anything worth keeping from its prose is added to the
other dossier by hand. An incident with an AIID record can only be the one that stays, unless
both have one.

## Before 0.2

The three sheets of 0.1 (`1_decide_scope`, `2_promote`, `3_edit_dossiers`) and their logs
were retired on 2026-11-25. `pipeline/migrate_logs_20261125.py` carried every logged
decision into the two logs above: a scope decision as label `scope`; a promote `yes` as
`duplicate_of` `new`; a promote `no` as label `dossier` `no`, as the person wrote it.
