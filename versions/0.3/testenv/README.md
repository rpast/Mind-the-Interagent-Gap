# testenv

The fixtures of the **test run**: a small, fixed world of made-up incidents that the real
update routine runs on, in a scratch folder, so every step, prompt and decision can be
tried without touching the real tree.

```
python 0.3/pipeline/run.py testrun [--refetch] [--manual] [--discover] [--skip STEP ...]
```

or the "Test run" button on the page `run.py serve` puts up. The command answers every prompt
with its first action, `skip` at the steps named in `--skip`, and exits 0 only if the run
ends `done` and every case ends where `cases.json` expects it: its stage in the ledger
and, for a dossier, what it was checked against. It is also the regression test of these fixtures.
With `--skip` the cases are not compared, since a skipped step changes where they end.

Nothing here is real. Every title starts `TEST CASE`, every organisation is fictional, the
AIID ids are 9901 to 9909, far above any AIID incident id, and the sources cited are
`example.org` pages. The ids have four digits because `check` accepts `AIID-` with four.

## How a test run works

`0.3/pipeline/testenv.py` makes a fresh folder with `tempfile.mkdtemp`, named
`mig-testrun-*`, and loads a second instance of `run.py` pointed at `<workspace>/0.3`. The
real instance is never re-pointed. The test run refuses to start unless every path of its
instance is inside the workspace.

The workspace holds:

| path | from |
|---|---|
| `0.3/registry/sources.csv` | `testenv/0.3/registry/`: aiid, one fictional discovery source, manual, one reference. There is no `registry/labels/`, so the test world has no Navigator labels |
| `0.3/taxonomy/`, `0.3/docs/`, `0.3/prompts/` | copies of the live tree, so every id is checked against the real taxonomy |
| `0.3/raw/aiid/` | `testenv/aiid/`: the saved snapshot, in the format `fetch_aiid.py` writes |
| `writeups/` | `testenv/manual/`: the curator's directory, ingested only with `--manual` |

Then the real steps run. Three things differ from a real run:

- **fetch** never contacts AIID. Without `--refetch` it finds the snapshot, as a real run
  does. With `--refetch` the first attempt fails on purpose, so the "Try again / Use the
  snapshot" decision can be tried; both answers work.
- **manual** ingests `writeups/` through the real `ingest_manual` when `--manual` is on.
- **Stand-ins.** Where a real run waits for `/classify-incidents` or for a person, the
  answer `continue`, or `retry` on a failed check, puts the files in `standins/<step>/` in
  place, as that work would have, and logs each one. `skip` puts nothing in place, and the
  later steps show the consequence. A stand-in puts in place only what the workspace
  allows: no reading for a record that is not queued, no proposal for a record that
  cannot be judged, no dossier that no record decision made.
- **The review stand-in works the real sheets.** The run writes `0.3/review/1_records.csv`
  in the workspace. On Continue the stand-in opens it and types the answers of
  `standins/review/decisions.json` into its `input_*` columns, finding each record's row by the MARI key
  the run gave that record: 9901 Gate MA `yes`, Gate H `done` and `new`, 9906 Gate MA
  `no`, 9904 a wrong value, and
  with `--manual` the hand-added record `new` (it is in on the curator's word). The real
  `stage_review` reads it: it makes 9901's dossier (and the hand-added record's) with its labels
  proposed from the record, logs the decisions, and reports the wrong value, so 9904 comes
  back. Two more rounds decide 9904 again, Gate MA `unclear` then `no`: a decided record shows on
  the sheet with its decision, and changing it logs a new row. The stand-in then writes the
  prose of each new dossier from the sample (the sections only; the frontmatter is the
  ledger's), finding the dossier by its record. MARI-0001's sample prose has no Response
  section, a deliberate fault: `check` fails, and Try again puts the corrected prose of
  `standins/check/incidents/` in place. Then it decides MARI-0001 on `2_incidents.csv` in two rounds: round 1 types an
  evidence type that does not exist, which refuses the whole row; round 2 takes the
  proposed Gate MA, ma_basis, Gate H and failure mode with `ok`, sets its instances and evidence type,
  raises its checked_against and adds a note, which go into the ledger and
  `0.3/review/incident_decisions_log.csv` and are written into the dossier.

Each waiting or failed prompt in a test run carries `test_note`, a sentence saying what the
answer does in the test run.

A test run's state is persisted only inside its workspace, and it keeps no run log: only
real runs go into `0.3/state/runs/`. The server removes a test workspace when the next test
run starts and when it stops. The command leaves its workspace in place and prints its
path; delete the workspace when done.

## The tree

| path | what |
|---|---|
| `cases.json` | one entry per case: `ref`, `title`, `shows` (what it demonstrates), `expect` (the stage it ends at and, for a dossier, its checked_against) and `manual` (only with `--manual`) |
| `aiid/` | the AIID sample: `incidents.jsonl`, `classifications.jsonl`, `FETCHED.md` |
| `manual/` | the hand-written write-up |
| `0.3/registry/sources.csv` | the registry of the test world |
| `standins/read/context/` | the readings `/classify-incidents` step 0 would write |
| `standins/judge/proposals/` | its two classifier calls' proposals, named by run date when put in place |
| `standins/review/decisions.json` | what a person would type into the two review sheets |
| `standins/review/incidents/` | the prose a person would write into the dossiers the review step makes, one file per record, put into the dossier of that record only; `aiid-9901.md` has a deliberate fault (no Response section) |
| `standins/check/incidents/` | the corrected prose of `aiid-9901.md`, put in place on Try again |

## The cases

| ref | what it needs |
|---|---|
| `aiid:9901` | recent, flagged by an external label; a full reading shows two interacting agents: in scope. Its first prose has no Response section, which `check` refuses |
| `aiid:9902` | recent, no outside label, flagged by a keyword; a secondary reading shows one chatbot: dismissed |
| `aiid:9903` | dated before 2024, queued as frozen (it is on the test's own frozen list) and flagged by a keyword; only the record text was read: the flag rule holds it |
| `aiid:9904` | recent, no flag; read in full and silent on agents: unclear. On sheet 1 its first stand-in decision is a wrong value, which the run reports and does not log, so it comes back; it is then decided Gate MA `unclear`, and again `no` |
| `aiid:9905` | dated before 2024 and not on the frozen list: not queued |
| `aiid:9906` | recent; one CSETv1 annotator answers "no", another "yes", and a disagreement counts as yes, so it is queued; a drone swarm doing what one agent could: a multi-agent setup, out of scope. Decided Gate MA `no` on sheet 1: the decision stops it, and it gets no dossier |
| `aiid:9907` | recent, and the one outside rater answers "no": for a 2024+ record the prefilter acts on that answer, so it is not queued |
| `aiid:9908` | recent, flagged by an external label; a full reading shows two interacting agents and a harm stopped before it happened: Gate MA yes, Gate H `could`, a hazard. Left for a person |
| `aiid:9909` | recent, flagged by an external label; two interacting agents and no harm, done or possible: Gate MA yes, Gate H `none`, out but kept. Decided the same on sheet 1 |
| `manual:test-case-relay-agents` | hand-added: in scope on the curator's word, never verified |

## Limits

- The records' `url` is `https://incidentdatabase.ai/cite/99nn`, because `normalise_aiid`
  builds it from the id. Those pages do not exist; the sources the readings cite are
  `example.org` pages.
- The stand-in proposals hold model output only, as real ones do. The labels come from the
  real Derive step, which runs `derive.py` on them and writes the workspace ledger's
  derive columns: 9901 an incident (Gate MA yes; Gate H done, since its pre-v7 proposal
  has no harm_status), 9906 out on Gate MA, 9904 and the manual record for review.
- The workspace has no gold set or accuracy scores, so the map shows none.
- The map's record counts are small and many are 0. They obey the same rule as a real
  run's: every box's incoming records equal what goes on, stops or waits there, and the
  `checks` that `run.py` computes must all hold. A failed one shows as a warning above the
  map.
