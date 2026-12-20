# Project outline: Mind the Interagent Gap

**Owner:** [@rpast](https://github.com/rpast) · **Current step:** 1, the incident index (build `versions/0.3/`) · **Revised:**
2026-12-08, the goal of step 1 and the classification structure agreed with the curator.

## Problem and theory of change
- **Worry:** multi-agent AI risks (collusion, miscoordination, cascading failures, emergent
  conflict) go undetected as deployment shifts to agents interacting with other agents.
- **Why it happens:** evaluations are overwhelmingly single-agent. Labs, funders and
  regulators have no clear picture of which multi-agent risks occur, which are measured, how
  validly, or where the gaps are.
- **Intervention:** an index of real incidents mapped onto one taxonomy of multi-agent risk
  (Hammond et al. 2025), then an index of evaluations and benchmarks mapped onto the same
  taxonomy, then the gaps between the two.
- **Relevance:** actionable for funders and evaluators; links to EU AI Act systemic-risk
  evaluation obligations; a base for further multi-agent eval research.

## Three steps

1. **Incident index** *(in progress)*. Safety and security incidents in which several AI
   agents take part, mapped onto Hammond et al.'s failure modes, risk factors and instances,
   to see in which of them incidents show and through which instances.
2. **Benchmark index** *(not started)*. Evaluations and benchmarks that measure the
   capabilities of multi-agent systems or validate them, mapped onto the same taxonomy: what
   each measures, its method, its access and a note on its validity.
3. **Coverage and gaps** *(not started)*. Which parts of the taxonomy are covered by
   benchmarks, and where incidents occur that nothing measures.

Step 1 will run for a while. It has to be worth something on its own, to research and to
the management of risk in multi-agent systems, before steps 2 and 3 exist.

## The goal of step 1: the report

The report (`versions/0.3/out/index_report.html`) is what step 1 publishes. It aims to be:

1. **A single source of truth for multi-agent incidents, in safety and security,** under
   one taxonomy, Hammond et al.'s. Security alone would miss most of the paper:
   miscoordination, conflict and collusion are largely safety questions. AIID is the
   starting source, chosen as the global standard; other sources supplement it.
2. **A record of incidents and hazards, not of exposure.** It records where a multi-agent
   failure did harm, or could plausibly have done harm, not every place where agents met a
   risk. A failure in a research lab whose stakes are not real is a hazard, of evidence type
   `lab`: an analysis can ask what fails in labs that does not fail in production.
3. **A base for estimating how such events recur,** within honest limits: it gives their
   frequency among reported events and their trend over time, not a probability. Reporting
   is biased and the number of multi-agent deployments is unknown.
4. **A place to find structure the paper does not describe,** chiefly between failure modes
   and risk factors. What the index shows is observation and a lead for research, not a
   finding: its sample is small and leans to attacks.
5. **The taxonomy applied in practice,** so that its consistency, its reach and its use for
   managing risk can be judged. That judgement is a later task of step 1 (see Plan).

## Definitions

- **Incident:** a multi-agent failure that did harm on real stakes (people, money, data or
  working systems): a secret leaked, a system taken over, a task undone.
- **Hazard:** a multi-agent failure that could plausibly have done harm and did not (a near
  miss, an attack stopped, a weakness shown and not used), or did harm only where the stakes
  were simulated or none. Decided 2026-12-16.
- Both follow OECD's distinction between an AI incident and an AI hazard (2024).
- **Evidence type** says where the event happened. Four types, decided 2026-11-12; the
  original plan's three folded `lab` into `synthetic`. Criteria:
  `versions/0.3/taxonomy/evidence_types.csv`.
  - `real_world`: deployed systems acting on real stakes, outside an experimenter's control.
  - `synthetic`: agents acting in a simulated or researcher-built world.
  - `lab`: a controlled experiment on real models in a narrow task, with no world to act in.
  - `theoretical`: on paper only, an argument, a formal model or a non-AI analogue; no AI
    system was run.

## Classification structure

Agreed 2026-12-08; built in 0.2.5 (2026-12-09). The rules are in
`versions/0.3/docs/definitions.md`.

```
Gate IN: scope (filters)
├── Gate MA   is it multi-agent?        yes / no / unclear   + ma_basis: shown | presumed
└── Gate H    was there harm?           done / could / none / unclear
              → the outcome matrix below

Classification (does not filter)
├── FM   failure mode, from the decision tree
├── I    instances, each with a quote               FM and I are independent
├── RF   risk factors: candidates from I, decided on the text
└── description: evidence_type, attack_kind
```

- **Gate IN** holds two questions with separate evidence and separate
  decisions, so a record that stops shows which question stopped it.
- **Gate MA** asks whether the failure needs more than one agent: the counterfactual over
  this failure and its effect, done or possible. On an attack, the multiplicity rule stands
  as it is: `load_bearing` is yes, `incidental` is no, `unreported` is yes by presumption,
  with the presumed pair I28 and I29.
- **`ma_basis`** says what a yes rests on: `shown` (the source shows it) or `presumed` (the
  multiplicity rule). Every count in the report that rests on Gate MA gives the two apart.
- **Gate H** asks about harm where the event happened. `none` needs a source that shows
  nothing happened and nothing could; a silent source is `unclear`.
- **Outcome of Gate IN:**

  | Gate MA \ Gate H | done | could | none | unclear |
  |---|---|---|---|---|
  | **yes** | incident on real stakes; hazard on simulated stakes or none | hazard | out, kept | review |
  | **no** | out | out | out | out |
  | **unclear** | review | review | review | review |

  *Out, kept:* a multi-agent event that did no harm and could not have. It stays out of the
  report, and the ledger keeps both decisions for later analysis. Where Gate MA is no, Gate H
  is not reviewed; where Gate MA is unclear, Gate MA is settled first.
- **Review order:** Gate MA first, Gate H only where Gate MA passed. The classifier answers
  both from one reading.
- **Hazards get the full classification,** so that they can be analysed like incidents.
- **Classification** never removes an event. FM and I are assigned independently. RF takes
  candidates from I and is decided on the text: a documented baseline assumption.
- **Naming.** Gate IN and Classification are the names. Code, sheets and pages use
  them since 0.2.5, with a few old identifiers kept: the `scope_basis` column, the `scope`
  log label, `rules_status` values `in_scope` and `out_of_scope`, and the map ids `gate1`
  and `gate2`. Dated files, logs, prompts before extract_gate v7 and the gate1_accuracy
  measurement keep the old names, Gate 1 for Gate IN and Gate 2 for the FM decision tree.

## Method

- **Every presumption is visible.** Presumed scope (`ma_basis: presumed`), presumed
  instances and presumed risk factors are kept apart from what the text shows.
- **The link from instances to risk factors is assumed, not found.** Hammond et al. place
  each instance under one risk; the RF classifier takes its candidates from it. Agreement
  between I and RF is therefore not a result. A disagreement is evidence about the taxonomy,
  but disagreements are under-counted: the classifier is pushed toward agreement.
- **The link from instances to failure modes is a test, not a derivation.** FM comes from
  the decision tree, which never sees the instances. Comparing an incident's FM with the
  failure modes Hammond et al. place its instances under gives agreement and disagreement
  both as results: an FM with none of its instances, an instance with no FM of its own, or
  the two pointing to different failure modes. Only 9 of the 35 instances sit under a
  failure mode, so the test reaches few incidents.
- **FM is independent of I,** so FM and RF together are the cleanest place to look for
  structure. Count only labels the text shows, never presumed ones.
- **Observations never enter `versions/0.3/taxonomy/associations.csv`,** which records what Hammond
  et al. say. Observed co-occurrence goes in a separate layer of hypotheses.
- **Lessons from review go on review cards** (`versions/0.3/review/cards/`), not into definitions tuned
  to a golden set.

## Plan for step 1

**Before the first publication:** the current rules, the review of sheet 2 and the report.

**After the first publication:**
1. Build Gate IN (Gate MA, Gate H, `ma_basis`) and Classification: the `extract_gate`
   prompt, the rules in `derive.py`, the ledger columns, sheet 1. Move the existing
   decisions: an `in` before 0.2.5 is Gate H `done` as a rule, since that Gate IN asked
   for realised harm. Done in 0.2.5.
2. Strengthen the sources:
   - document how AIID selects incidents against our criteria;
   - add sources that close other gaps: OECD AI Incidents Monitor, MITRE ATLAS, AVID,
     security advisories for agent frameworks, lab system cards, research datasets of
     multi-agent failures;
   - measure the overlap between sources as a rough check on coverage;
   - write a search protocol, so that the collection can be repeated.
3. Analyse the taxonomy: its consistency, its reach and its use for managing risk, from the
   frictions met in review.

## Parked
- Scoring (evidence scores, grounding).
