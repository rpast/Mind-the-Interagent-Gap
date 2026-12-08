# review

Where a person decides. Two sheets, two logs. Since 0.2 (`../docs/plan.md`, P5); the
code is `../pipeline/decide.py`.

| file | what | who writes it |
|---|---|---|
| `1_records.csv` | sheet 1: one row per record awaiting a person: its scope and, if in, whether it is an incident the index already holds | `run.py review`; a person fills it |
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
(`input_scope_decision`, `input_checked_against`, `input_reason`); every other column is for
reading. That prefix is the only mark: a CSV file has no colours and no dropdowns, so the
values each input column takes are listed in the sheet's `_help.txt`.

- Open it in LibreOffice, Excel or a text editor; keep the header row as it is.
- Save it as CSV in UTF-8. A sheet saved with semicolons (as a Polish or German Excel
  does) is read too. A sheet in another encoding is refused, and left as it is.
- Excel turns a date such as `2026-06` into its own format when it saves; LibreOffice, or a
  text editor, keeps what you typed. A date that is not ISO is refused on its row.
- The snapshot beside the sheet must stay: without it review cannot tell what you changed,
  and refuses the sheet. Delete both and run review to get them again.

Both logs have the same columns: `mig_key, label, proposed, decision, final, reason,
decided_on, sheet_generated_on`. `proposed` is what the pipeline proposed, `decision` what
the person wrote, `final` the value it settled on. They are append-only;
the newest row per `mig_key` and label wins. The current values are also in the ledger
(`../ledger/ledger.csv`): the record decisions in its `scope_*`, `duplicate_of_*` and
`dossier_*` columns, the incident's in its incident columns. A ledger `*_decision` column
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
(`scope_decision`); in the file it is `input_scope_decision`.

- **Blank is never agreement.** A label you leave blank stays undecided.
- Writing the proposed value is agreement. A typed `ok` is still read as the proposed
  value.
- For a list (instances), your list replaces the proposed one whole.
- If the proposal changed after the sheet was written (a new prompt, a new reading), an
  `ok` is refused and the row comes back with the new proposal. The log keeps the value
  you agreed to.

## Sheet 1: decide records

One row per record that has a verdict and is in no incident yet, with no decision. Column
`ask`: `yes` (the rules propose in, or the model's confidence is low: decide it), `check`
(the rules propose out: decide only to sample-check them), `duplicate` (you decided it in;
it still needs `duplicate_of`), `decided` (decided before; change it to decide again),
`incident` (the record of an incident decided out or unclear; see sheet 2).

- `scope_decision`: `in`, `out` or `unclear`.
  - in: two or more AI agents, and the harm came from them acting on each other;
  - out: one agent, or many doing what one could have done;
  - unclear: the source was read and does not say.
- `duplicate_of_decision`, needed for every record decided in: `new`, or the MIG
  key of the incident the record already is. The proposal comes from
  `pipeline/dedupe.py` (same url, or close text and dates).
- `reason`: optional, one line; it goes into the log. On a decided row whose decision you
  leave as it is, it is logged under label `reason`, so a spot check leaves its trace. On
  an incident's row (`ask` `incident`) it is also added to the dossier's scope basis
  (`multi_agent_basis`), with or without a new scope decision.
- `scope_basis`, for reading: why the scope is what it is now. For an incident, its
  dossier's `multi_agent_basis`; for a decided record, the reason logged with its decision.
  Every change of an incident's scope, on either sheet, is added to `multi_agent_basis`
  with its date and reason.

What the next run does: `in` + `new` makes the dossier (its labels proposed from the
record; its scope decided, by you); `in` + a MIG key adds the record to that incident's
sources; `out` and `unclear` are logged and the record leaves the sheet. A row with a value
that is not allowed, or `in` with no `duplicate_of`, is reported and comes back.

Right of `input_reason`: everything extracted for the record (the model's answers with
quotes, the rules' steps, the reading of the source).

## Sheet 2: decide incidents

One row per incident that is in scope, or not yet decided: what the index holds. An
incident decided `out` or `unclear` leaves the sheet on the next run. Its dossier and MIG
key stay, and its canonical record shows on sheet 1 with `ask` `incident` and the
incident's scope in `scope_decision`; changing that to `in` puts the incident back on
sheet 2 (the decision goes into the incident log).

Seven labels, each with its proposal, the proposal's reason, and your decision:

| label | values | proposed by |
|---|---|---|
| `incident_scope` | in, out, unclear | the rules (derive.py) |
| `failure_mode` | FM1, FM2, FM3, none | the rules, from the Gate 2 tree |
| `instances` | ids separated by `;`, or none | the `assign_instances` prompt |
| `evidence_type` | real_world, synthetic, lab, theoretical | the rules |
| `attack_kind` | cyberattack, social_engineering, none, unclear | a rule from extract_gate's security flag (below) |
| `actor_count` | a whole number, a lower bound such as `100+` (at least 100 agents), or unclear | the `describe_incident` prompt, else extract_gate |
| `interaction_kind` | communication, one-acting-on-another, orchestration, shared-environment, none, unclear | the `describe_incident` prompt, else extract_gate |

`attack_kind` sets cyberattacks and social engineering apart from incidents with no
adversary. Its proposal is a rule on the ledger's `rules_is_attack`, whether extract_gate
made the record a security record: not one is `none`; for one the rule proposes nothing,
since it cannot tell a cyberattack from social engineering, and you decide. All values: `../docs/taxonomy.md`.

A label you decided before shows its value in the decision column; change it to change the
label. Column `needs_you` names what on the row wants your judgement; blank, every open
proposal can be agreed as it stands. `failure_mode_proposed_names`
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

`reason` is added to the incident's scope basis; `verification_note` to `## Verification
notes`, dated, once (the same note again is not added twice).

A row is not written when a value is not allowed, when a fact changed after the sheet was
written, or when the result would break a dossier rule (`run.py check`).

## The dossier is written from the ledger

An incident's labels and facts live in the ledger. After every review run the dossier's
frontmatter is written from it. Do not edit them in the dossier: `run.py check` fails on a
dossier whose labels differ from the ledger, and the next review writes them back. The
dossier's prose (its sections, `multi_agent_basis`, `sources`) is written by hand.

## What happens on the next run

Save the files and close them. Then run `python versions/0.2/pipeline/run.py review`, or press
Continue on the page `run.py serve` puts up (the Review step), or run `update` again. The
run reads sheet 1 and acts on it, places the incidents in the ledger, reads sheet 2,
writes the dossiers from the ledger, proposes duplicates, and writes both sheets again.

To get fresh sheets without a review run (after a change to the pipeline, or to see the
ledger as it is now): `python versions/0.2/pipeline/run.py sheets [--only records|incidents]`. It
reads nothing and decides nothing; what you typed and no review has read yet stays in its
cells for the next review. A sheet open in LibreOffice (it leaves a `.~lock` file
beside it) is left alone.

## Before 0.2

The three sheets of 0.1 (`1_decide_scope`, `2_promote`, `3_edit_dossiers`) and their logs
were retired on 2026-11-25. `pipeline/migrate_logs_20261125.py` carried every logged
decision into the two logs above: a scope decision as label `scope`; a promote `yes` as
`duplicate_of` `new`; a promote `no` as label `dossier` `no`, as the person wrote it.
