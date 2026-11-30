# review

Where a person decides. Two spreadsheets, two logs. Since 0.2 (`../docs/plan.md`, P5); the
code is `../pipeline/decide.py`.

| file | what | who writes it |
|---|---|---|
| `1_records.xlsx` | sheet 1: one row per record awaiting a person: its scope and, if in, whether it is an incident the index already holds | `run.py review`; a person fills it |
| `2_incidents.xlsx` | sheet 2: one row per incident: its labels and facts | `run.py review`; a person fills it |
| `record_decisions_log.csv` | every decision made on sheet 1, one row per label | `run.py review`, when it reads sheet 1 |
| `incident_decisions_log.csv` | every decision made on sheet 2, one row per label or fact | `run.py review`, when it reads sheet 2 |

Both logs have the same columns: `mig_key, label, proposed, decision, final, reason,
decided_on, sheet_generated_on`. `proposed` is what the pipeline proposed, `decision` what
the person wrote, `final` the value it settled on. They are append-only;
the newest row per `mig_key` and label wins. The current values are also in the ledger
(`../ledger/ledger.csv`): the record decisions in its `scope_*`, `duplicate_of_*` and
`dossier_*` columns, the incident's in its incident columns.

The sheets are generated and not committed (`.gitignore`). The logs are data and are
committed. Do not edit them by hand.

## Proposal and decision

Every label on both sheets has three columns:

| column | holds |
|---|---|
| `<label>_proposed` | the pipeline's proposal |
| `<label>_why` | why: the rule, the confidence, the evidence |
| `<label>_decision` (yellow) | yours: the proposed value to agree with it, or another |

- **Blank is never agreement.** A label you leave blank stays undecided.
- No list offers `ok`: picking the proposed value is agreement. A typed `ok` is still read
  as the proposed value.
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
- `reason`: optional, one line; it goes into the log. On an incident's row (`ask`
  `incident`) it is also added to the dossier's scope basis (`multi_agent_basis`), with or
  without a new scope decision.
- `scope_basis`, for reading: why the scope is what it is now. For an incident, its
  dossier's `multi_agent_basis`; for a decided record, the reason logged with its decision.
  Every change of an incident's scope, on either sheet, is added to `multi_agent_basis`
  with its date and reason.

What the next run does: `in` + `new` makes the dossier (its labels proposed from the
record; its scope decided, by you); `in` + a MIG key adds the record to that incident's
sources; `out` and `unclear` are logged and the record leaves the sheet. A row with a value
that is not allowed, or `in` with no `duplicate_of`, is reported and comes back.

Right of the yellow columns: everything extracted for the record (the model's answers
with quotes, the rules' steps, the reading of the source).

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
| `attack_kind` | cyberattack, social_engineering, none, unclear | a rule from the kind of harm (below) and extract_gate's security flag |
| `actor_count` | a whole number, a lower bound such as `100+` (at least 100 agents), or unclear | the `describe_incident` prompt, else extract_gate |
| `interaction_kind` | communication, one-acting-on-another, orchestration, shared-environment, none, unclear | the `describe_incident` prompt, else extract_gate |

`attack_kind` sets cyberattacks and social engineering apart from incidents with no
adversary. Its proposal rests on a harm domain and intent from the MIT AI Risk Repository:
AIID's MIT classification when the incident has one, else the `classify_harm` prompt
(`run.py harm-due` lists the incidents due). Neither is on the sheet or in the dossier
since 2026-11-27: every incident here is multi-agent, so the MIT taxonomy does not set them
apart on its own. All values: `../docs/taxonomy.md`.

A label you decided before shows its value in the decision column; change it to change the
label. Column `ask` lists the labels with no decision yet. `failure_mode_proposed_names`
and `instances_proposed_names` repeat the proposal with each id's name (`I28 Swarm
Attacks`), for reading only; their decision takes ids. An instance id retired from the
taxonomy (`../taxonomy/instances_retired.csv`) leaves every proposal; a decision that held
one is opened again, with that decision minus the retired id as its proposal, and the
incident log says so.

Then `verification` and `last_verified`, filled with their current value: change a cell to
change it. Raising `verification` sets `last_verified` to today unless you set it.
`incident_title`, `occurrence_date`, `systems` and `instances_presumed` follow, the same way:
the first three come from the record, the rules set the presumed instances (empty, or
`I28; I29`) when the dossier is made; change a cell to change it. `primary_url`, blank
until you fill it, is the primary source you checked the incident against; it goes into
the dossier as `primary_url`. `url`, left of it, is the first record's address and is for
reading: the records' own addresses stay in the dossier's `sources`.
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

Save the files and close them. Then run `python 0.2/pipeline/run.py review`, or press
Continue on the page `run.py serve` puts up (the Review step), or run `update` again. The
run reads sheet 1 and acts on it, places the incidents in the ledger, reads sheet 2,
writes the dossiers from the ledger, proposes duplicates, and writes both sheets again.

To get fresh sheets without a review run (after a change to the pipeline, or to see the
ledger as it is now): `python 0.2/pipeline/run.py sheets [--only records|incidents]`. It
reads nothing and decides nothing; what you typed and no review has read yet stays in its
cells for the next review. A sheet open in a spreadsheet program is left alone.

Without openpyxl the step says `install openpyxl: pip install -r requirements.txt`, skips
the sheets, and the rest of the run goes on.

## Before 0.2

The three sheets of 0.1 (`1_decide_scope`, `2_promote`, `3_edit_dossiers`) and their logs
were retired on 2026-11-25. `pipeline/migrate_logs_20261125.py` carried every logged
decision into the two logs above: a scope decision as label `scope`; a promote `yes` as
`duplicate_of` `new`; a promote `no` as label `dossier` `no`, as the person wrote it.
