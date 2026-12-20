# The report

The published report: one page for readers, the successor to the PoC's
`versions/poc/build/dashboard_template.html`. Built by its own step, from what the last `index`
wrote:

    python versions/0.3/pipeline/run.py index     # if the dossiers changed
    python versions/0.3/pipeline/run.py report    # -> versions/0.3/out/index_report.html and ./index.html

`report` is deliberately not part of `update`, `viz` or `serve`. The index is rebuilt on
every run; a report is built when someone decides the index is worth reporting.

| file | what |
|---|---|
| `head.html` | title, fonts and all CSS |
| `body.html` | the sections; the §6 flowchart SVG is pasted in from `flow.py` |
| `app.js` | renders every figure and the table from the inlined data; the shared click filter and side panel |
| `VERSION` | the report's version, shown in the top bar and above the title |
| `flow.py` | writes the §6 method flowchart as SVG (`flow.svg`), to paste into `body.html` by hand |

`stage_report` in `run.py` gathers the data (`report_data`) and joins the three parts into
one file with the data inlined; it opens on file://. The data is
`versions/0.3/out/incident_index.csv`, each dossier's canonical link, `versions/0.3/taxonomy/risks.csv` and
`instances.csv`, `associations.csv` (the pairs Fig. 2c frames), and
`versions/0.3/registry/sources.csv`.

The report shows the incidents and hazards in the index: the dossiers whose decided Gate MA
and Gate H make them admitted (`in_index`). Those decided out, out kept or unclear are left
out of it entirely; they stay in `versions/0.3/out/incident_index.csv` with their outcome,
and in their dossiers. The headline figures show both, each in its
own row; the findings are over incidents. The outcome switch
in Filters sets what the charts and the table count: incidents or hazards, one at a time; the
two are never shown together. Beside the Filters button the bar says which, and how many of
it the global filters leave ("Selected hazards: 14"). With no
hazard yet, the chip says "none yet" and cannot be clicked into an empty table.

**The report always shows the labels, and never lets a proposal pass for a decision.**
Where a person has decided a label it shows the decision; where nobody has, it shows the
pipeline's proposal, marked `proposed` in the table cell, the dossier view and the CSV, and
counted apart ("proposed, not yet decided") wherever a count rests on it. `report_data`
carries, per incident, `p`: the labels that are proposals (from the ledger's `*_decision`
and `*_proposed` columns). The CSV adds a `<label>_status` column, `decided` or `proposed`,
after each label. The dossier's "Classifier answers" paragraph and its "Verification
notes" are left out of the page.

## Version and dates

- **Version** comes from `VERSION`. Change it by hand when a release's scope changes:
  0.1 mapped failure modes only, built from `versions/mvp/`; 0.2 from `versions/0.2/`, 0.3 from
  `versions/0.3/`: the folder's name follows this version. Every version gets an entry in `CHANGELOG.md` at the
  repository's root, written by hand with the version: what a reader would notice.
- **Work in progress.** A notice at the top of the page says the report is still being
  built and its values can change, and links to the changelog. It stays until the curator
  decides the report is stable.
- **AIID last fetched** is the AIID fetch date in `versions/0.3/raw/aiid/FETCHED.md`. Sources
  added by hand have no fetch date, so the page shows none for them. The date of the other
  sites is written in `app.js`: change it by hand when `discover` reads them again.
- **Index as of** is `generated_at` in `versions/0.3/state/pipeline.json`, written by `index`.

## Publishing

The claude.ai page is a separate copy. It changes only when
`versions/0.3/out/index_report.html` is published to it, which is always a deliberate step,
never automatic.

GitHub Pages serves `index.html` at the repository's root. `report` writes it as a copy of
`versions/0.3/out/index_report.html`, so the two never differ; never edit it by hand. It goes live
when it reaches the branch Pages publishes from, so merging to that branch publishes the
report too.

## Design decisions

- Counts only. No score or grounding, since scoring is parked.
- Failure modes come only from the dossier's `failure_mode`. Risk factors come only from the
  incident's `risk_factors`, decided by a person on sheet 2; no incident is given one through
  its instances or its failure mode, and no figure links the two. §2 counts them in rows of
  their own below the failure modes; an incident with several counts in each.
- The result figures sit in two rows, incidents and hazards; in each the total branches into
  failure modes, risk factors and attacks. Below 860px each row stands as a vertical tree.
  They always count the whole index: the global filters never change them, though a click on
  one of their labels still sets a filter for the rest of the page.
- Sections, in order: the headline results, §1 Sources (Incidents by source as Fig. 1, then
  the citations), §2 Risk categories, §3 Instances, §4 Trends, §5 the table, §6 Method, §7
  Data dictionary. A figure is numbered by its section: Fig. 2, 2b, 2c in §2.
- §4 Trends counts by quarter only. Two switches: Per quarter (stacked bars, the default) or
  Cumulative (stacked step areas, the total as a line on top); and Total, Evidence type (the
  default) or Source, the three canonical sources that give the most cases in view and the
  rest together. The years before 2024 stay folded behind their button; opened, one slot a
  year, faded behind a mark at 2024. Per quarter leaves them out while folded and says so.
  Kind and Agents (bins: 2, 3 to 5, 6 to 20, 21 or more, unclear) are splits too.
- A case dated to the year alone carries `pm`, the month the charts place it at, and `pb`,
  why: `period`, from `registry/date_placements.csv` (kept by hand, with the quote), or
  `publication`, its canonical record's date. `PRED.q` counts it in that quarter; it is drawn
  hatched in its group's segment and the table shows "placed". Rule:
  `versions/0.3/docs/definitions.md` § Dates.
- A click on a label that a column filter can hold (failure mode, risk factor, instance,
  canonical source, check, record, source kind, multi-agent basis, attack kind, or the
  evidence type chip) sets that filter, so the Filters menu shows it ticked; a second click on
  the same label takes it back. Only labels with no column (a quarter, a year, a source that
  also reports, "has a risk factor") stay a picked label. `keyActive` marks what is in force.
- Light by default; the switch left of the fold button turns the page dark, kept in the
  browser (`mari-theme`), set before the page draws by a line in `head.html`. The dark theme
  keeps the five colour roles with darker or lighter values of the same hues.
- Beside the Filters button the bar names the outcome type chosen and how many of it the
  filters leave, as plain text. Folded below
  640px the bar keeps the title on a line of its own.
- Words. Text true of both kinds says *case*: an entry in the index, an incident or a hazard,
  defined in the introduction. Text about what is on screen, in class `oc`, is written for
  incidents and turned to hazards by `say()` when hazards are chosen: the chart notes and
  captions, the table's heading and its link in the top bar. Text about incidents alone (the
  findings, AIID's screened share) says so, or is hidden for hazards (`inconly`).
- One set of filters for the whole page, the global filters: the evidence type, a label picked
  by a click on any label, number, bar, quarter or year, and column filters. Every column but the key, the title, the
  date and the outcome has one: a list where any number of values can be ticked, any of which
  passes, or for Agents a slider with a lower and an upper end that moves over the agent counts
  there are (n+ counts as n; an unclear count passes only the full range). A column filter is
  named in full (Failure mode, Risk factor) where the table heading is a code. An evidence type
  with no entry, theoretical in 0.3, is left out of the report: chips, legends and §7. They are set
  in the Filters menu under the top bar's button and apply to every chart and to the table.
  Each section with a chart or the table has one switch that sets them aside for all of it, a
  tab on the top right of its frame (inside the frame below 620px). The table's
  outcome switch (incidents or hazards) and the presumed-instances switch live in the
  same menu; the outcome switch sets what the table and the charts count.
  The table itself carries no filters. The headline figures, the lede, the findings and the
  check line describe the whole index and are not filtered.
- The instance matrix (§3) lists instances flat, in id order, against two groups of columns
  ruled apart: failure modes, then risk factors, each with its own None. An incident has at
  most one failure mode and can have several risk factors, so the groups are counted apart
  and shaded on their own scales. Failure modes and risk factors map one to many in Hammond
  et al.; the page says so and draws no such link. It stands at full height, its header stuck
  under the top bar; below 900px it scrolls sideways with the instance's id and name pinned.
  The incident table (§5) stands at full height too, with its header stuck the same way.
- Each section is a window (`.fold`): a frame with the § label on a tab above it. The tab and
  the headline fold it.
- The top bar folds to its title and Filters; the choice is kept in the reader's browser.
