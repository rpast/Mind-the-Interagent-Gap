# Mind the Interagent Gap

The project's name. Its published report is the **Multi-Agent Risk Index** (MARI).

Evidence-graded index of multi-agent AI risks (Hammond et al. 2025 failure modes and risk
factors) and an inventory of agent-to-agent incidents.

Read `docs/project_outline.md` first: it gives the goal, the three steps (incident index,
benchmark index, coverage and gaps), the goal of the report and the classification
structure agreed for after its first publication.

## Four trees in `versions/` — do not mix them

- **`versions/poc/` is frozen.** Reference only. It still builds, but it gets no new data and no new
  features. Do not add incidents, columns or files to it. See `versions/poc/README.md`.
- **`versions/mvp/` is frozen** since 2026-11-25, at commit 61aaa9f. It was copied whole to `versions/0.2/`,
  which carries its data on. It still runs, but gets no new data and no new features. Do
  not write to it. See `versions/mvp/README.md`.
- **`versions/0.2/` is frozen** since 2026-12-14. It holds report 0.2.5.1 and was copied whole to
  `versions/0.3/`, which carries its data on. Do not write to it. See `versions/0.2/README.md`.
- **`versions/0.3/` is the live build.** Everything new goes here. It continues `versions/0.2/`, which was
  rebuilt around one ledger and two review sheets. Its name matches
  the report's version. Work on it happens on one `development/<feature>` branch per
  feature; a merged branch is archived as the tag `archive/<feature>` and deleted.
- The first three trees moved into `versions/` on 2026-12-08. Files written before then, such as
  logs, records, dossiers and dated docs, still name them `0.2/`, `mvp/` and `poc/`.

Project-level files stay at the root: `resources/` (source documents),
`docs/project_outline.md`, `docs/sources.txt`, `RESOURCES.md`, `OPEN.md`.

## Layout

- `resources/` holds the source documents (papers, reports), starting with Hammond et al.
  2025. Ground every classification and incident claim in these files and cite file and page.
- **Two keys name every incident and every record a person reviews.** `mari_key`, MARI-nnnn,
  is ours: unique, given once in `versions/0.3/registry/mari_keys.csv` when a record first reaches the
  records sheet (sheet 1), kept by its dossier (`versions/0.3/incidents/<mari_key>.md`), never changed or
  reused. Until 2026-12-13 the prefix was MIG: a MIG-nnnn in an older file is the MARI key of the
  same number. `source_key` is the key the source itself uses (AIID's `794`), blank when it has
  none. Never name an incident by its source (no `AIID-nnnn` ids). `record_key`
  (`aiid:794`) is only the pipeline's internal join key on its own files, the ledger
  among them; no sheet, log, dossier or report shows it.
- `versions/0.3/ledger/ledger.csv` is the ledger: one row per record ever loaded, one column per
  value a step produced for it (loaded, queued, read, the model's answers, the rules'
  labels). It is the source of truth for those columns. Only `run.py` writes it, each step
  its own columns (`versions/0.3/pipeline/ledger.py`); never edit it by hand. Query it directly. See
  `versions/0.3/ledger/README.md`.
- `versions/0.3/registry/sources.csv` is the source registry: the machine-readable spine the pipeline
  reads. `RESOURCES.md` is the human lead list. `docs/sources.txt` is the per-row audit
  trail. A source may appear in all three, but each note belongs to exactly one.
- `versions/0.3/docs/source_register.md` is the source register for readers, linked from the
  root `README.md`. `run.py index` generates it from `sources.csv` and the ledger: never edit
  it by hand. When a source is added or its reader is built, fill in `access`,
  `implemented_in` (report version), `implemented_on` and `comment` in `sources.csv`.
- `versions/0.3/taxonomy/` holds risks, the instance repository, FM–RF associations and the evidence
  types. The pipeline and the classifiers read it; it is hand-curated.
- `versions/0.3/raw/<source>/` is verbatim fetch output. Never hand-edit it. `versions/0.3/raw/manual/` holds
  machine-made copies of the curator's hand write-ups.
- `versions/0.3/records/<source>.jsonl` is normalised, append-only and content-hashed. Machine-written.
  `versions/0.3/records/manual.jsonl` holds the incidents added by hand.
- `versions/0.3/context/<source>.jsonl` is what each source says about the facts the gates need: a
  reading, with quotes and the depth read. Machine-written. See `versions/0.3/docs/context_layer.md`.
- `versions/0.3/review/` holds the two sheets a person fills in, CSV files (`1_records.csv`: Gate MA,
  Gate H and duplicate_of per record; `2_incidents.csv`: each incident's labels and facts;
  generated, committed with their snapshot and help; every column a person fills in is named `input_<column>`, the
  rest are for reading) and their logs (`record_decisions_log.csv`,
  `incident_decisions_log.csv`; data, committed, append-only, written only by
  `run.py review` when it reads a filled sheet). Every label has a proposal and a
  decision: the proposed value agrees, any other replaces it, blank is never agreement. See
  `versions/0.3/review/README.md`.
- `versions/0.3/incidents/<ID>.md` is the incident's dossier: one per incident. Its prose (the
  sections, `multi_agent_basis`, `sources`) is written by hand, or by Claude when the
  curator asks (see Rules). Its labels and facts (Gate MA with its basis, Gate H, failure mode, instances,
  evidence type, title, date, actors, systems, checked_against, check_note) are a copy written from the
  ledger by `run.py review`: never edit them in the dossier, change them on sheet 2.
  `check` fails on a dossier whose labels differ from the ledger.
  `## Verification notes` and `multi_agent_basis` say only what holds now; what they said
  before is kept word for word in `## Notes history`, which nothing in force may rest on.
- `versions/0.3/proposals/` holds classifier output. It is never authoritative; a human promotes.
- `versions/0.3/out/` is generated. Never edit it by hand. Where every record stopped, and why, is
  the ledger's `stage` and `reason` (set by `run.py index`); there is no separate index
  workbook since 0.2. `versions/0.3/out/index_report.html` is the published report for readers, built by
  `run.py report` from `versions/0.3/pipeline/report/`. `report` also writes the same page to
  `index.html` at the repository's root, for GitHub Pages: generated, never edited by hand.
- `CHANGELOG.md` at the root records every report version: what a reader would notice. Write
  its entry by hand whenever `versions/0.3/pipeline/report/VERSION` changes.
- `versions/0.3/testenv/` holds the test run's fixtures: made-up incidents and the stand-ins for
  skill and human work. `run.py testrun` runs the real steps on them in a temp folder. Never
  put real incidents there. See `versions/0.3/testenv/README.md`.

## Workflow

On the Raspberry Pi host, run every command below with `.venv/bin/python` instead of
`python`: system Python lacks the pipeline's packages.

1. `python versions/0.3/pipeline/run.py update [--refetch] [--manual DIR] [--discover]`, or start the
   same run from the page `python versions/0.3/pipeline/run.py serve` puts on 127.0.0.1. Default: the
   AIID baseline from the saved snapshot. `--discover` also reads
   the sites of the discovery sources (`registry/discovery_sites.csv`) for new candidates.
2. Run `/classify-incidents` in Claude Code to read the sources and write proposals. It
   runs `python versions/0.3/pipeline/run.py derive`, which derives the labels by rule
   (`versions/0.3/pipeline/derive.py`) into the ledger, and assigns instances to the
   records `python versions/0.3/pipeline/run.py instances-due` lists. After step 3 admits new
   incidents, run it again: `run.py proposals-due` lists those with no proposal for their
   instances, their actor count and interaction kind, or their risk factors.
3. Decide records on `versions/0.3/review/1_records.csv` (`python versions/0.3/pipeline/run.py review`
   writes it): Gate IN, `input_ma_decision` (yes, no, unclear: does the failure need more
   than one agent) and, where it is yes, `input_harm_decision` (done, could, none,
   unclear). The pair gives the outcome by rule (`versions/0.3/docs/definitions.md` § The
   outcome of Gate IN): yes + done is an incident, yes + could a hazard; both are admitted
   and reported apart. For every record admitted, `input_duplicate_of_decision` (`new`, or
   the MARI key of the incident it already is; the pipeline proposes one from
   `pipeline/dedupe.py`, and `OPEN.md` lists known overlaps). Run `review`: admitted +
   `new` makes the dossier, with its labels proposed from the record; admitted + a MARI key
   adds the record to that incident's sources. `ma_basis` (shown, presumed) is decided on
   sheet 2.
4. Write each new dossier's prose by hand, or ask Claude to (see Rules). Decide each
   incident's labels and facts on `versions/0.3/review/2_incidents.csv` (the proposed value or yours) and
   run `review`: they go into the ledger and the incident log, and the dossier's
   frontmatter is written from the ledger.
5. `python versions/0.3/pipeline/run.py check` — must exit 0.
6. `python versions/0.3/pipeline/run.py index` (the ledger's stage and reason, the index table)
   and `viz` (the map).
7. When the index is worth reporting: `python versions/0.3/pipeline/run.py report` builds the
   published report, `versions/0.3/out/index_report.html`. It is a step of its own, never
   part of `update`, and so is publishing it to its claude.ai page. See
   `versions/0.3/pipeline/report/README.md`.
8. Commit the records, the dossiers, the rebuilt `versions/0.3/out/` and the root `index.html`
   together, with a `CHANGELOG.md` entry when the version changes.

## Rules

- Add an incident only if the behaviour arises from interaction between two or more AI
  agents. A swarm doing what one capable agent could have done is a multi-agent *setup*, not a
  multi-agent *risk*. Ask first whether one agent could produce the failure by acting on its
  environment, which may be a person, infrastructure or another agent. If it could, the
  incident is out. So one agent attacking, injecting into or deceiving another is out. Expected
  rivalry is decided case by case: it counts only where both sides act as agents. See
  `versions/0.3/docs/definitions.md` § Gate MA (decided 2026-12-15).
- Verify every claim against the primary source before adding it. Record what the claims
  were checked against in `checked_against` (`primary_full` · `primary_partial` ·
  `secondary_only` · `not_checked`: what was read, not how sure we are), in one sentence
  what was read and what is still unconfirmed in `check_note`, and the detail in
  `## Verification notes`. A primary source beats a summary.
- **An external or machine label may mark a candidate. It may never, by itself, put an
  incident in scope.** Only a human verdict sets `multi_agent: true` with
  `multi_agent_label_source: ours`. Inherited labels go in `external_labels`, never
  overwritten and never merged with ours.
- **Read before you judge.** No label is derived from a fact nobody looked for. A source that
  was read and is silent is `not_stated` and yields `unclear`; a fact not looked for is
  `unread` and yields nothing. `run.py readiness` says which records can be classified.
- **Count agents, not systems.** One product, platform or operator can hold several agents.
  A record that shows one agent only, or none, is out of scope.
- **The flag rule.** A record queued by the `label` or `keyword` prefilter arm is never
  dismissed as single-agent on its record text alone; a `secondary` or better reading must
  confirm it.
- **Manual incidents**, added with `update --manual DIR`, are in scope on the curator's word, which is a
  human verdict. Their failure mode, evidence type and instances are still judged, and a
  dossier resting only on the write-up stays `checked_against: not_checked`: the write-up
  is not a primary source.
- **Claude-written dossiers.** Claude writes a dossier's prose only when the curator asks,
  and only from what the pipeline holds: the record decisions, the ledger, the
  `extract_gate` facts, the context reading and the `assign_instances` proposal. Claude
  never writes a dossier's labels or facts: they come from the ledger, proposed by the
  pipeline and decided by a person on sheet 2. Its `## Verification notes` open with
  "Written by Claude". Its `checked_against` and `check_note` record what Claude read, are
  set on sheet 2 like any other fact, and stand only once a person has confirmed them
  against the primary source.
- For file changes, use the Edit tool, not python/sed/heredoc scripts. If you need a script,
  write it to a file first, then run it.
- One fact per field. Never encode information in parentheses.
- Multi-value fields hold `;`-separated IDs. Dates are ISO, partial allowed (`2026`,
  `2026-06`, `2026-06-18`). Use the event date, or the publication date for studies.
- `evidence_type` is one of: `real_world` · `synthetic` · `lab` · `theoretical`.
- The failure mode comes only from the Classification tree. Instances are descriptive and assigned
  independently; neither is derived from the other (`versions/0.3/docs/definitions.md` § Instances).
- Never infer an FM–RF link from two tags on one row; associations come only from Hammond
  et al., with `basis` recording which.
- Scoring is parked. No E1–E5 anywhere in `versions/0.3/`.
- Never read `versions/0.3/pipeline/pipeline_flow.html` whole: it is about 140 KB.
  Search it (`grep -n`), or read only the lines you need with an offset
  and limit.
