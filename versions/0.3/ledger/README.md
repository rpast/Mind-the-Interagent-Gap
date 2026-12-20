# ledger

`ledger.csv`: one row per record the pipeline has ever loaded, one column per value a step
produced for it. It is the source of truth for every column it holds. The code that reads
and writes it is `../pipeline/ledger.py`.

- **Query it directly**: a filter in Excel, `pandas.read_csv`, or DuckDB
  (`SELECT queue_basis, count(*) FROM 'ledger.csv' GROUP BY 1`). No build step.
- **Never edit it by hand.** Each column has one owner, the step that writes it; a step
  writes only its own columns, and replaces them on every row each time it runs.
- **Values are short.** Lists are `;`-separated (a `;` inside an element is written
  `\;`), booleans `true` / `false`, missing values empty. Quotes, readings and reasons stay in the evidence files the `*_ref` columns name.
- One row per record, keyed by `record_key` (`aiid:794`), the pipeline's internal key.
- **A prefix says who produced a column**: `read_` the reading (the context layer),
  `gate_` the model's extract_gate answers, `rules_` the rules (`pipeline/derive.py`).
  Since 0.2.3 (2026-12-03); `../pipeline/migrate_ledger_20261203.py` made the change.

## Columns, by owner

| owner (step) | column | what it holds |
|---|---|---|
| load (`normalise`) | `record_key` | `<source_id>:<source_record_id>` |
| | `source_id`, `source_key` | the source, and the key it uses (blank for a hand-added record) |
| | `title`, `date`, `url` | the record as the source gives it |
| | `loaded_on` | when the record first reached the pipeline; never changes. Backfilled from the fetch date for records loaded before 2026-11-25 |
| | `content_hash` | the hash of its newest version (`records/<source>.jsonl`) |
| | `external_ma_label` | outside raters' answers to the multi-agent question, `rater=value` |
| prefilter | `queued` | `true` if a prefilter rule queued it for reading |
| | `queue_basis` | the rule: `recent`, `frozen`, `manual` or `found` |
| | `flags` | `label` (an outside rater said yes or maybe), `keyword`, or both |
| | `keyword_terms`, `label_values` | what set the flags |
| readiness | `read_depth` | how far the source was read: `record` … `primary_full`, `curator`, `unreadable` |
| | `read_agent_count` | `none`, `one`, `several`, `unknown` |
| | `read_<fact>_status` | for each of the eight facts (`harm` since 0.2.5): `stated`, `not_stated`, `not_applicable`, `unread` |
| | `read_<fact>_quote` | for the five facts a Gate IN decision rests on (interaction, multiplicity, mechanism, harm, setting), the reading's quote, on one line (since 2026-12-16); the other quotes stay in `context/` |
| | `read_url` | the address read deepest, where the quotes come from |
| | `read_ref` | the context file holding the reading and its quotes |
| derive | `gate_prompt`, `gate_run_date`, `gate_ref` | which extract_gate proposal the answers come from |
| | `gate_n_ai_agents` … `gate_confidence` | the model's extract_gate answers (quotes stay in `gate_ref`). `gate_confidence` is the model's confidence in what the source says: `high` only when it states the facts rather than implies them; not a measure of the evidence |
| | `rules_version` | the version of `pipeline/derive.py` that derived the rest |
| | `rules_is_attack`, `rules_presumption_fires`, `rules_counterfactual`, `rules_by_presumption` | the rules' intermediate steps |
| | `rules_status`, `rules_why_a_person` | the overall status (`in_scope`, `out_of_scope`, `review`) and why a person must look. A review reason sends the record to a person; it never changes the rules' answers. A `review` item's labels hold only if a person confirms the facts |
| | `rules_gate_ma`, `rules_ma_basis` | Gate MA as the facts give it (`yes`, `no`, `unclear` only where they give none, `curator` for a hand-added record), and what a yes rests on or would rest on (`shown`, `presumed`; blank for a hand-added record) |
| | `rules_gate_h`, `rules_gate_h_basis` | Gate H (`done`, `could`, `none`, `unclear`, `not_ready` where harm was not read, `not_asked` where Gate MA is no and extract_gate before v7 did not ask), and what it rests on (`model`, `theoretical`, `legacy`) |
| | `rules_outcome` | the outcome matrix over the two: `incident`, `hazard`, `out_kept`, `out`, `review` |
| | `rules_evidence_type`, `rules_failure_mode`, `rules_instances_presumed` | the labels the rules derive |
| | `ma_proposed`, `ma_why`, `harm_proposed`, `harm_why` | what sheet 1 proposes for Gate MA and Gate H, and why |
| dedupe (`review`, `dedupe`) | `duplicate_of_proposed` | for every record sheet 1 can show (judged by the rules, or added by hand; one the rules put out too, since a person may decide it in) that is in no incident yet: the existing incident it most likely reports, or `new` (`pipeline/dedupe.py`) |
| | `duplicate_of_why` | the evidence: same url, or how close the text is and how far apart the dates |
| decisions (`review`) | `ma_decision`, `_decided_on`, `_reason` | a person's newest Gate MA decision on sheet 1, the value decided (the log keeps what was written, such as `ok`), and the reason given with it (since 2026-12-16; a reason written later is added) |
| | `harm_decision`, `_decided_on`, `_reason` | a person's newest Gate H decision on sheet 1 |
| | `duplicate_of_decision`, `_decided_on`, `_reason` | for a record admitted (an incident or a hazard): `new`, or the incident it already is |
| | `dossier_decision`, `_decided_on` | `no` where a person said the record gets no dossier (0.1's promote `no`) |
| outcome (`index`) | `in_index` | `true` if the record's incident is in the index (admitted: an incident or a hazard) |
| | `outcome` | the Gate IN outcome of a person's decisions on sheet 1: `incident`, `hazard`, `out_kept`, `out`, `review`; blank where nobody decided |
| | `stage` | where the record ended: `1 Prefilter` … `7 Incident: in the index` (`run.STAGES`) |
| | `reason` | why, in a sentence; the evidence is in the files the other columns name |
| incidents (`review`, `index`) | `mari_key` | the record's own key, MARI-nnnn, as the sheets show it; blank until it reaches sheet 1 |
| | `incident_key` | the incident (dossier) the record belongs to; one incident, many records |
| | `canonical` | `true` on the one record that carries the incident's columns |
| *incident level, canonical row only* | `incident_title`, `occurrence_date`, `occurrence_date_precision`, `systems`, `primary_url`, `primary_source_kind`, `external_record_check`, `external_record_departure` | the incident's facts |
| | `<label>_proposed`, `_why`, `_decision` | for `incident_ma`, `incident_ma_basis`, `incident_harm`, `stakes` (since 2026-12-16: `real`, `simulated`, `none`; a done is an incident only on real stakes), `failure_mode`, `instances`, `evidence_type`, `attack_kind`, `actor_count`, `interaction_kind`, `risk_factors`: the proposal and its reason, and the value a person decided. `incident_reason` holds the newest reason a person gave for the incident on sheet 2 (one per row there; from the incident log, since 2026-12-16). A Gate IN label with no proposal says why |
| | `incident_outcome` | the outcome matrix over the incident's Gate MA and Gate H as a person decided them; blank where Gate MA is not decided, `review` where Gate H is not |
| | `instances_presumed`, `checked_against`, `check_note`, `last_verified` | as in the dossier |

`gate_*`, `rules_*`, `ma_proposed` and `harm_proposed` are proposals. Only a person's decision
admits a record.

**Counting incidents**: filter `canonical = true`; each incident is counted once. A label
is decided when `<label>_decision` is filled, and holds the value; otherwise
`<label>_proposed` is what the incident currently shows. `none` is an explicit empty
answer (no failure mode, no instances); blank means no value.

**The ledger is the source of an incident's labels and facts.** They are changed only on
sheet 2 (`../review/2_incidents.csv`); the dossier's frontmatter is a copy written from
the ledger after every `review`, and `check` fails where they differ. A new incident's
labels are proposed from its record when sheet 1 makes it; the pipeline refreshes the
proposals it made itself (rules, instance proposals) on every run, and never touches a
decision. When the incident columns were first built (2026-11-25), a label counted as
decided where the dossier said a person set it; the PoC's instances and evidence types,
which carried no such mark, became proposals to confirm (the curator's choice).
