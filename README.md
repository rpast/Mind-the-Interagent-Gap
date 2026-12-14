# Mind the Interagent Gap

An evidence index of incidents in which several AI agents act on one another, mapped onto
the taxonomy of multi-agent risk in Hammond et al. (2025), *[Multi-Agent Risks from
Advanced AI](https://arxiv.org/abs/2502.14143)*: its failure modes, risk factors and
instances.

## Read the report: the Multi-Agent Risk Index

**[Latest report, version 0.2.5.1](https://rpast.github.io/Mind-the-Interagent-Gap/)** ·
[changelog](CHANGELOG.md) · [also on claude.ai](https://claude.ai/artifact/G3KdUPig9twkMrjEjBtdD8)

> **Work in progress.** The report is still being built. Its incidents, labels and counts
> can change from one version to the next.

## What the report is for

Multi-agent risks, such as miscoordination, conflict, collusion and attacks that spread
from agent to agent, go largely unmeasured: evaluations are mostly of one agent at a time.
The project first records where these risks have actually shown up, then (later steps)
maps the benchmarks that measure them onto the same taxonomy, and shows the gaps between the
two.

**Where the incidents come from:** the [source register](versions/0.3/docs/source_register.md)
lists every source, how it is read, what it has given and when it was last asked.

The report is that first step. It aims to be:

1. **one source of truth** for multi-agent safety and security incidents, under Hammond et
   al.'s taxonomy, starting from the [AI Incident Database](https://incidentdatabase.ai/)
   and adding other sources;
2. **a record of incidents**, kept apart by evidence type: real-world, simulated
   environments, lab experiments, theory;
3. **a guide to how often such events are reported** and how that changes over time, not a
   probability;
4. **a place to spot structure** the paper does not describe, offered as leads for
   research;
5. **the taxonomy applied in practice**, so that it can be judged.

The full goal, definitions and plan: [docs/project_outline.md](docs/project_outline.md).

## Current version

| | |
|---|---|
| **Report** | 0.2.5.1, published 2026-12-13: 35 incidents, 1 hazard |
| **Build** | [`versions/0.3/`](versions/0.3/README.md), the live pipeline. Everything new goes here. |
| **Next** | report 0.3: new sources beside the AI Incident Database, then an analysis of the taxonomy: see the plan in the outline |

## Versions

All builds live in [`versions/`](versions/). Only the current one changes; the others are
frozen and kept for reference.

| folder | what it is | state |
|---|---|---|
| [`versions/0.3/`](versions/0.3/README.md) | the current build: one ledger, two review sheets, a proposal and a person's decision for every label | **live** |
| [`versions/0.2/`](versions/0.2/README.md) | the build of reports 0.2 to 0.2.5.1, 2026-11-25 to 2026-12-14 | frozen |
| [`versions/mvp/`](versions/mvp/README.md) | the first pipeline, 2026-11-12 to 2026-11-25; report 0.1 | frozen |
| [`versions/poc/`](versions/poc/README.md) | the proof of concept: the first ontology and scoring | frozen |

## Where things are

| path | what it holds |
|---|---|
| `index.html` | the published report, for GitHub Pages; generated, never edited by hand |
| `CHANGELOG.md` | what changed in each report version |
| `docs/project_outline.md` | the project's goal, the report's goal, the classification structure, the plan |
| `docs/sources.txt` | the audit trail: which source backs which row, and what was screened out |
| `resources/` | source documents, starting with Hammond et al. 2025, and design notes |
| `RESOURCES.md` | sources worth reading, and what blocks reading them |
| `OPEN.md` | open decisions and next tasks |
| `versions/0.3/incidents/` | one dossier per incident: what happened, the labels, the sources |
| `versions/0.3/ledger/ledger.csv` | the source of truth: one row per record, one column per step's output |
| `versions/0.3/review/` | the two sheets a person decides on, their logs, the review cards |
| `versions/0.3/taxonomy/` | the risks, instances and risk-factor properties the classifiers use |
| `versions/0.3/registry/` | the sources the pipeline reads, and the MARI key of every record |
| `versions/0.3/docs/source_register.md` | every source of incidents: access, counts, dates; generated |
| `versions/0.3/pipeline/` | the code: `run.py` runs every step; `report/` builds the report |
| `versions/0.3/prompts/` | the instructions the models follow, versioned |
| `versions/0.3/docs/` | how the build works: definitions, classifiers, glossary |
| `versions/0.3/out/` | generated output: the index, the pipeline map, the report |

## Running

```
pip install -r requirements.txt

python versions/0.3/pipeline/run.py update      # fetch, screen and queue incidents
python versions/0.3/pipeline/run.py review      # read the filled review sheets
python versions/0.3/pipeline/run.py check       # must pass
python versions/0.3/pipeline/run.py index       # the index, then viz and report
python versions/0.3/pipeline/run.py report      # the report, and index.html here
```

The full workflow, step by step: [versions/0.3/README.md](versions/0.3/README.md).

## Branches

Work happens on one `development/<feature>` branch per feature and is merged into `main`,
which GitHub Pages publishes. A finished branch is archived as a tag, `archive/<feature>`,
and deleted.

## Data reuse

Incident rows cite their sources. The Agent Incident Registry asks users to contact Enkrypt
AI before reusing its dataset. The MIT AI Risk Navigator is a research prototype,
"preliminary and not yet validated", and asks that its visualizations not be redistributed.
`versions/0.3/registry/sources.csv` records the reuse status of every source.
