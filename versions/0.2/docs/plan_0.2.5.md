# Plan 0.2.5: Gate IN and Classification

Owner: [@rpast](https://github.com/rpast). Written 2026-12-08, on
`development/methodology-optimisation`. Builds the classification structure agreed in
`docs/project_outline.md` § Classification structure (step 1 of its Plan, after the first
publication). Where this plan and the outline disagree, the outline holds.

## 1. What changes, in one paragraph

Today one question, Gate 1, decides scope, and it asks about the realised harm: could one
agent have produced *this harm*. From 0.2.5 scope is two questions with separate evidence and
separate decisions. **Gate MA** asks whether the failure needed more than one agent, done or
possible, and records what a yes rests on (`ma_basis`: `shown` or `presumed`). **Gate H** asks
whether harm happened where the event happened: `done`, `could`, `none` or `unclear`. The
outcome matrix turns the pair into **incident**, **hazard**, **out, kept**, **out** or
**review**. Gate 2, the failure-mode tree, and the instance and risk-factor steps become
**Classification**, which never removes an event and is applied to hazards as to incidents.
The report shows incidents and hazards apart.

## 2. Definitions to write

Into `docs/definitions.md`, replacing § Gate 1 and § Gate 2 headings and the "unit is the
realised harm" sentence. Old text that still holds (what counts as an agent, the security
branch, the multiplicity rule, I28 and I29, intent) moves under Gate MA unchanged.

**Gate MA.** *Does this failure need more than one agent, so that a single sufficiently
capable agent could not have produced it or its effect?* The counterfactual runs over this
failure, against this defence, whether its effect happened or was only possible. Answers
`yes`, `no`, `unclear`.

- `ma_basis: shown`: the source shows the multiplicity mattered, or shows agents acting on
  each other in a way one agent could not.
- `ma_basis: presumed`: an attack whose multiplicity is `unreported`, put in by the
  multiplicity rule as it stands (`definitions.md` § The security branch), with the presumed
  pair I28 and I29.

**Gate H.** *Did harm happen where the event happened?* Asked only where Gate MA is `yes`.

| value | meaning | example |
|---|---|---|
| `done` | the failure produced its effect in the setting where it happened: damage, loss, a wrong outcome, a system compromised, in the world or in the experiment | a live outage; agents in a lab market that did collude |
| `could` | the failure was shown possible but did not produce its effect: a vulnerability found and disclosed, an attack path shown on a test target and stopped, a near miss, an argument that it would happen | a disclosed injection chain never used; a theoretical paper |
| `none` | the source shows nothing happened and nothing could | agents interacted and the setting shows no route to harm |
| `unclear` | the source does not say | a news summary silent on effects |

- Harm counts where the event happened (the outline § Definitions): an experiment whose
  agents colluded is `done` in the experiment, and a lab incident is an incident.
- `none` needs a source that says so. A silent source is `unclear`, never `none`.
- `theoretical` evidence (no AI system was run) can only be `could`: nothing ran, so nothing
  happened. This is a rule in code, not a model answer.

**Outcome** (the outline's matrix, applied in `derive.py`):

| Gate MA \ Gate H | done | could | none | unclear |
|---|---|---|---|---|
| yes | incident | hazard | out, kept | review |
| no | out | out | out | out |
| unclear | review | review | review | review |

## 3. The pipeline, step by step

| step | today | 0.2.5 |
|---|---|---|
| reading (`enrich_context`) | seven facts | an eighth, `harm`: what effect the failure had, with a quote. Read only for records whose Gate MA is not `no` (see decision D1) |
| model (`extract_gate`) | v6: counterfactual over the realised harm | v7: counterfactual over the failure, done or possible; a new field `harm_status` (`done`, `could`, `none`, `unclear`) with a quote; the multiplicity rule unchanged |
| rules (`derive.py`) | `gate1`, `status`, `multi_agent` | `gate_ma` (yes, no, unclear), `ma_basis`, `gate_h`, `outcome` (incident, hazard, out_kept, out, review); Classification as before, for incident and hazard |
| readiness | scope needs agents, interaction, multiplicity | Gate MA needs the same; Gate H needs `harm`; `harm` `unread` makes Gate H `not_ready`, never `none` |
| sheet 1 | `input_scope_decision` (in, out, unclear) | `input_ma_decision` (yes, no, unclear) and `input_harm_decision` (done, could, none, unclear), the second only where the first is yes; the outcome is shown, computed |
| sheet 2 | `incident_scope` (in, out, unclear) | `ma` and `harm` as two labels, each with proposal and decision; `ma_basis` a fact; the outcome computed |
| dossier | `scope: in` | `multi_agent`, `ma_basis`, `harm`, `outcome` written from the ledger |
| index and report | 37 incidents | incidents and hazards apart; every count resting on Gate MA gives `shown` and `presumed` apart |

## 4. Moving the decisions already made

The ledger holds 432 decisions on sheet 1 (40 in, 384 out, 8 unclear) and 57 incident
decisions on sheet 2 (37 in, 16 out, 4 unclear). The logs are not rewritten: they are
append-only, and an old `scope` or `incident_scope` row is read through one fixed mapping
(`decide.SCOPE_AS_GATES`), so every decision ever made stays in the log as it was made. A
migration script (`pipeline/migrate_gate_in_20261208.py`) moves the ledger's decided
incident labels onto the gates, writes `incident_outcome`, `outcome` and the dossiers, and
refuses to run while either sheet holds edits not yet read. The mapping:

- **in** → Gate MA `yes`, Gate H `done`, by rule: today's scope asked for realised harm
  (the outline § Plan). An incident's `ma_basis` is proposed from `rules_ma_basis`
  (`presumed` for an attack record whose multiplicity is unreported, else `shown`) and
  decided on sheet 2.
- **out** → Gate MA `no`, Gate H not asked. An out whose only reason was that nothing
  happened could be a hazard and would go back to review. The 16 incident outs, read, and the 387
  logged record outs, searched for harm words, hold none. Each incident out names a reason on Gate MA (one agent could have
  done it, no agent acted on another, no agent shown). MARI-0012 (Moltbook) names both no
  harm and no agent acting on another, so it stays out on Gate MA. The outs that are not
  events at all (a survey, a year's trends: MARI-0011, MARI-0036, MARI-0037) stay out too.
- **unclear** → Gate MA `unclear`, review. Among the 4 unclear incidents, MARI-0007 (AI
  Village agents copying each other's choices; "the copying did no harm") is a candidate
  for `out, kept` or hazard once Gate MA is settled.

No decision changes its outcome. The 37 incidents stay 37 incidents.

## 5. Ledger columns

The curator's requirement (2026-12-08): the ledger catches every key value 0.2.5 produces.
Every value below has a column, owned by the step that makes it; prose and quotes stay in
the evidence files the `*_ref` columns name, as today.

| owner | column | values | replaces |
|---|---|---|---|
| readiness | `read_harm_status` | stated, not_stated, not_applicable, unread | (new fact) |
| derive, model | `gate_harm_status` | done, could, none, unclear | (new field) |
| derive, model | `gate_single_agent_counterfactual` | could, could_not, unclear; over the failure from v7, `gate_prompt` says which | (kept) |
| derive, rules | `rules_gate_ma` | yes, no, unclear, curator | `rules_gate1` |
| derive, rules | `rules_ma_basis` | shown, presumed; proposed for every ruled record, not blank where Gate MA is not yes (B6a) | (new) |
| derive, rules | `rules_gate_h` | done, could, none, unclear, not_asked, not_ready | (new) |
| derive, rules | `rules_gate_h_basis` | model (harm_status, v7 on), theoretical (the rule), legacy (a pre-v7 row: its counterfactual asked about realised harm, so Gate MA yes or curator is done; Gate MA unclear is not_ready, no is not_asked) | (new) |
| derive, rules | `rules_outcome` | incident, hazard, out_kept, out, review | none: `rules_status` stays (in_scope, out_of_scope, review) beside it |
| derive | `ma_proposed`, `ma_why` | the proposal sheet 1 shows for Gate MA | `scope_proposed`, `scope_why` |
| derive | `harm_proposed`, `harm_why` | the proposal sheet 1 shows for Gate H | (new) |
| decisions | `ma_decision`, `ma_decided_on` | yes, no, unclear | `scope_decision`, `scope_decided_on` |
| decisions | `harm_decision`, `harm_decided_on` | done, could, none, unclear | (new) |
| incidents | `incident_ma_*`, `incident_ma_basis_*`, `incident_harm_*` | proposed, why, decision, as every sheet-2 label; `ma_basis` is decided here only, for an incident | `incident_scope_*` |
| incidents | `incident_outcome` | incident, hazard, out_kept, out, review: the matrix over the decided pair | (new) |
| outcome | `outcome` | the record's final class, from the decisions | `in_index` keeps its meaning: incident or hazard in the report |

The replaced columns go to `RETIRED_COLUMNS`: read once by the migration, gone at the next
write.

**The guard.** `run.py check` fails when a value can be lost on its way to the ledger:

1. a key `derive()` returns, or one of its labels, with no ledger column in a declared map;
2. a reading fact without its `read_*_status` column, or a model field without its `gate_*`
   column (both checked today; `harm` and `harm_status` join them);
3. an `input_*` column on either sheet without the decision column it is written to;
4. a row whose `outcome` or `incident_outcome` differs from the matrix applied to its
   decided Gate MA and Gate H.

A round trip, in `run.py check` since `derive_columns` and `verdict_of` live in `run.py`: a
verdict written to ledger columns and read back equals the verdict, for every cell of the
matrix (B4).

## 6. Phases

Each phase ends with `derive.py --selftest`, `run.py check` exit 0, `run.py testrun`
passing, and a commit.

| phase | work | done when |
|---|---|---|
| B1 | Definitions: `definitions.md` § Gate IN (Gate MA, Gate H, outcome) and § Classification; `context_layer.md` adds the `harm` fact; glossary. Review card `cards/gate_h.md` with the examples above. | The curator approves the text. |
| B2 | Rules: `derive.py` computes `gate_ma`, `ma_basis`, `gate_h`, `outcome`; self-test cases for every cell of the matrix, the theoretical rule, and `harm` unread. | Self-test passes; on today's ledger the rules give the same in and out as before for every record. Done 2026-12-08: 76 of 76 cases; 453 verdicts, none differing. |
| B3 | Prompts: `extract_gate.v7` (counterfactual over the failure, `harm_status`); `enrich_context.v3` (the `harm` fact). Testenv fixtures for a hazard and an out, kept. | `testrun` produces an incident, a hazard and an out, kept. |
| B4 | Ledger and sheets: the columns of § 5 and its guard; `decide.py`; the migration of § 4. | The guard passes; every logged decision reads through the mapping; outcomes equal today's. |
| B5 | Re-read and re-run: the `harm` reading for every record whose Gate MA is `yes` or `unclear`; `extract_gate.v7` on them; MARI-0007 reviewed for Gate MA and Gate H. | Every record past Gate MA has a Gate H answer or a review row; MARI-0007 decided. Run 2026-12-08: extract_gate v7 calibrated on gold (Gate MA precision 95.2%, recall 90.9%; v6 90.5%, 86.4%); harm read for all 52 records, extract_gate v7 run on them, derive re-run. The disagreements with the decided labels wait on sheet 2, MARI-0007 among them. |
| B6 | Index, map and report: incidents and hazards apart, `shown` and `presumed` apart; the renames (Gate 1 → Gate IN, Gate 2 → Classification) in code, columns, report and docs written from now on. Report `VERSION` 0.2.5, CHANGELOG entry. | `check`, `index`, `report` pass; the report shows both counts. Done 2026-12-09: `rules_gate1` retired for `rules_gate_ma`; check, index, viz, report and testrun pass; 37 incidents, 0 hazards; multi-agent 17 shown, 13 presumed, 7 with no basis yet (v7 proposes review or out for them). Note 2026-12-09, after B6a: the proposals are 22 shown and 15 presumed, none decided yet. |
| B6a | One proposal per gate (curator, 2026-12-09). The rules kept two Gate MA answers: the one the facts give (`ma_proposed`), and one overwritten to `unclear` by any review reason (`rules_gate_ma`). The basis and Gate H followed the overwritten one, so the sheets showed a Gate MA `yes` with no basis, and an incident decided `yes` against a proposed `no` with no Gate H. Now: Gate MA is the answer the facts give, `unclear` only when they give none; review reasons send it to a person and never change it. `ma_basis` is what a yes rests on, proposed for every record (`if Gate MA is yes` where the proposal is not yes). Gate H is the model's `harm_status` wherever extract_gate v7 gave one, whatever Gate MA says; the outcome still follows Gate MA. `check` fails on a sheet-2 label decided with no proposal and no reason why. | Self-test passes; no sheet-2 label has an empty proposal without a reason; every record's in and out by status are as before. |
| B7 | Skill `/classify-incidents`, CLAUDE.md, README, memory. | No live doc says Gate 1 for Gate IN. Done 2026-12-09: the skill runs enrich_context v3 (with the harm pass) and extract_gate v7 and names the sheet-1 columns `input_ma_decision` and `input_harm_decision`; CLAUDE.md, the outline, the READMEs (0.2, ledger, review), definitions, classifiers, how_it_works, context and input layer, gold set and gate1_accuracy (with the v7 run), the map's guides and dossier counts (by outcome), and memory. Gate 1 and Gate 2 remain only in dated files and as notes on the old names. |
| B8 | Adversarial review round (2026-12-09): fixes to the docs to match the code (glossary, definitions, classifiers, how_it_works, context_layer, READMEs, outline, CHANGELOG, this plan); the code rules for Gate H legacy rows, an unread harm reading, review reasons split by gate, a Gate MA decision clearing Gate H, `needs_you` on a migrated decision, and the new `check` failures; A3 re-read: the ten records (sources of MARI-0033, 0036, 0037, 0041, 0044, 0045, 0049, 0052, 0382, 0454) got a harm pass and extract_gate v7, closing the B5 gap; the report shows every label, a proposal tagged `proposed`. | `check`, `testrun` and the self-tests pass. Done 2026-12-09: the curator decided the seven migrated disagreements on sheet 2 (MARI-0010, 0023, 0035, 0039, 0040, 0042, 0053); index 35 incidents, 1 hazard (MARI-0023), MARI-0042 out; multi-agent 22 shown, 13 presumed, of which MARI-0040 and MARI-0053 decided shown. 2026-12-10: the curator decided ma_basis for every incident and the hazard on sheet 2, each with a reason in input_reason: 26 agreed in bulk after Claude's triage of the readings (not a fresh primary check), 8 reviewed one by one; changed from the proposal: MARI-0020 and MARI-0035 to shown, MARI-0019 to presumed; rule for influence networks on card `common.md`; the Vanderbilt part of MARI-0016 confirmed as the same swarm. Multi-agent 23 shown, 12 presumed, all decided. The report's dossier shows the logged reasons for Gate MA, its basis and Gate H. Open: OPEN.md item 68 (are simple bots agents: MARI-0030, 0032, 0038, 0444). |

## 7. Decisions for the curator

Approved by the curator, 2026-12-08, with the ledger requirement of § 5.

- **D1. Read harm only past Gate MA.** 735 records stop at the reading with one agent or
  none, and 384 more were decided out on sheet 1; none of them needs Gate H. Proposed: read
  `harm` only for records whose Gate MA is `yes` or `unclear`, as the review order (Gate MA
  first) already implies.
- **D2. Two labels on the sheets, the outcome computed.** Proposed: a person decides Gate MA
  and Gate H; nobody types "hazard". The outcome follows by rule, so the matrix cannot be
  broken by hand.
- **D3. Old `in` is Gate H `done` without re-reading.** As the outline says. B5 re-reads
  harm for them anyway, so a disagreement surfaces as a review row, not a silent change.
- **D4. Hazards in the report.** Proposed: a count of their own beside the incidents, the
  same table with a filter, and no hazard in the incident counts or the time chart.

## 8. Not in 0.2.5

Phase C (sources) and phase D (taxonomy analysis), as the outline's Plan orders them. The
risk-factor classifier stays as it is; it runs on hazards too once they exist.
