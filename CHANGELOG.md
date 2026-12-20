# Changelog

Versions of the published report, the *Multi-Agent Risk Index* (until 0.2.5.1 *Multi-agent AI
incidents taxonomy mapping*), newest first. The report is work in progress: incidents, labels and counts can change from one
version to the next. A version's number is in `versions/0.3/pipeline/report/VERSION`; the build
tree's folder follows its first two parts (`versions/0.3/`).

Each entry says what a reader of the report would notice: the incidents counted, the labels,
the method, the page. The commit history holds the detail.

## 0.3 — 2026-12-20

**Sources**
- Eight more sites are read beside the AI Incident Database: the AI Village operators' blog,
  which earlier versions used only for posts picked by hand, the Antimemetics Multi-Agent
  Databank of research papers, and what OpenAI, Anthropic, Google DeepMind, METR, the UK AI
  Security Institute and CeSIA publish on their own sites. Documents published only as PDFs
  are not read.
- Nothing new is taken from the Agent Incident Registry, whose terms ask for contact before
  reuse. The records picked from it earlier stay.
- A source register lists every source, what it has given and when it was last asked. Ten
  candidates from the new sites are still to be read, so their counts can still grow.

**Method**
- An incident now needs real stakes: people, money, data or working systems. A failure that
  did its harm only in an experiment or a simulation is a hazard. Until this version it was an
  incident.
- Whether a record is multi-agent starts from one question: could one agent acting on its
  surroundings have caused this? An attack on agents counts when it passes on from one agent
  to another, not when it only reaches one.
- Agents that fail together because they share a model or a setup count as multi-agent, as
  Hammond et al. have it, even if they do not act on each other.
- A research paper is admitted when it shows a failure between agents. Collusion the
  researchers ordered is out.
- I28 Swarm Attacks now covers parallel work that gives an attack its scale, and I06 Coercion
  covers sustained pressure without a spoken threat.
- A paragraph in the method names a known gap: AIID records dated before 2024 are read
  only when a hand-kept list holds them, so 685 older records have not been screened and the
  true incidents among them are unknown. Closing it is a goal for later updates.

**Counts**
- 36 incidents and 33 hazards, from 35 incidents and 1 hazard.
- 33 of them are new: 6 incidents and 27 hazards. Most of the hazards are experiments, 16 of
  them from the Antimemetics databank.
- Five incidents are now hazards, since their stakes were not real: MARI-0006, MARI-0008,
  MARI-0009, MARI-0010 and MARI-0026.
- The four cases that waited for a decision are decided; none entered the index.

**Labels**
- FM2 Conflict has its first incident among LLM agents, MARI-0462, where one agent in the AI
  Village ordered another to stay silent.
- No label of an incident already in the index changed.

**Page**
- The method section now gives the rules: what enters the index, what counts as multi-agent and the
  kinds of evidence. The introduction keeps a short definition of an incident and a hazard,
  and names the sources read. The method figure and the list of sources follow.
- A new figure, Fig. 2c, sets risk factors against failure modes and marks the pairs
  that Hammond et al. link.
- In the instance matrix, Fig. 3, a reader can tick several instances, which filters the whole report to incidents
  with any of them, show only the ticked rows, and sort the rows by the All column.
- The choice between incidents and hazards, now a switch in the top bar,
  changes the charts, not only the table. It shows one or
  the other: the choice of both is gone. Beside the Filters button the top bar says which is
  chosen and how many of it the filters leave.
- The headline figures always show the whole index: the filters no longer change them.
- The sections are reordered and renamed: §1 Sources, now right after the headline results,
  with Incidents by source as Fig. 1; §2 Risk categories, failure modes and risk factors;
  §3 Instances; §4 Trends, formerly Time; §5 the table; §6 Method; §7 Data dictionary.
  Figures are numbered by their section.
- On a phone, the folded top bar keeps the report's name in view.
- Trends shows how many cases each quarter adds, as bars, with the running total as an
  option, and splits them by evidence type, source, kind of attack, number of agents in bins,
  or not at all. The month view is gone.
  The caption warns that a few cases a quarter say little and that part of a rise may come
  from reading more sources.
- A case whose sources give no month keeps its year as its date, and the trend chart places
  it at the last month of the period its source gives, or else at the month the source was
  published. The chart's caption names each such case with its month, the table shows the
  month, and the method states the rule.
  Four cases are placed so.
- A label clicked anywhere in the report now shows ticked in its list in Filters, such as
  FM2 under Failure mode; clicks on different labels add up as filters.
- Each section has one switch for the global filters, a tab on the top right of its frame,
  across from the section's name; in §2 it covers all three charts.
- Text that holds for both kinds says *case*, defined in the introduction as an entry in the
  index, an incident or a hazard: the method, the sources, the table's title column and the
  definitions. The table's heading and its link in the top bar follow the outcome type, so a
  reader viewing hazards reads "All hazards". The findings say they count incidents, unless
  one names hazards.
- The headline figures show incidents and hazards in two rows. In each, the total branches
  into failure modes, risk factors and attacks.
- The column filters take several values at once, any of which passes. Agents is a slider
  with a lower and an upper end. Key, title, date and outcome no longer have a filter, and FM
  and RF are named in full there: failure mode, risk factor.
- The Objectives column is now Agents' goals: same, partly shared, opposed or unclear. Its
  definition says how it sets the failure mode.
- The theoretical evidence type is left out of the charts, filters and definitions while no
  entry is theoretical.
- The dossiers of the older incidents now tell the context, the mechanism and the response,
  which many of them left empty.
- New colours: black, white and three blues. A teal tag, not red, marks a risk or an instance
  with no incident.
- The page is light, on a white background, whatever the reader's system asks for. A switch
  in the top bar turns it dark; the choice is kept in the browser.
- The findings open with what most shapes the index: attacks are 22 of the 36 incidents, 18
  of them with no failure mode, and every incident with a presumed multi-agent basis or with
  RF7 is an attack. A second finding sets incidents, mostly from deployed systems, against
  hazards, mostly from experiments. The captions now say what each figure shows: the share of
  the two largest sources, the attacks among the incidents with no failure mode, the two
  largest risk factors, the largest cell outside the three failure modes, and the cluster of
  incidents in 2026. A line under the headline states that AIID before 2024 is not screened.
- The top bar is two rows, not three or four: the title with Incidents | Hazards, now a
  switch in the bar rather than in Filters, Filters, the selection, the theme switch and a
  sections button (≡); then the section links, the one in view underlined. On a phone the
  links start hidden behind ≡.
- The filters in force are named under the top bar, each with its own × to remove it.
- The global filters switch reads clearly: solid with a filled dot when on, dashed and grey
  when off.
- Captions are set in the prose face, and the long ones (Fig. 4, the method figure, the
  instance matrix's how-to-read) are split into a first line and short notes. The
  introduction defines incident, hazard and case first, and names the codes FM1 to FM3 and
  RF1 to RF7.
- Words that meant two things are split: an instance this index added to the paper's is
  marked *added*, and *proposed* means only an undecided label; the Kind column is Attack
  kind, and Source kind is Source type. The method figure is Fig. 5.
- The instance matrix folds away the instances no case carries, says how many there are, and
  shows them on request.
- Trends labels its switches, Count and Split by, and joins each into one control. Splits
  other than evidence type are shades of one blue, darkest first, with unclear in grey; teal,
  which marks a gap, no longer fills a group. The partial quarter is a dashed outline.
- On a phone the table becomes one card per case, sorted by a select.
- Small text is at least 11px, zero cells and dark-mode fills and rules have more contrast,
  and a keyboard user keeps focus on the item they picked.

## 0.2.5.1 — 2026-12-13

**Page**
- The report has a new name, the Multi-Agent Risk Index, and a subtitle that says what it
  holds. Mind the Interagent Gap stays the name of the project.
- An incident's key starts with MARI instead of MIG. The numbers are the same: MIG-0040 is now
  MARI-0040. The CSV's first column is `mari_key`, and its file name carries the new name.
- The introduction is rewritten: Context, what the taxonomy holds and what existing trackers
  lack; Goal, the index as a dataset and this report on it; Setup, the sources, how a record
  is screened and admitted, and the kinds of evidence.

## 0.2.5 — 2026-12-09

**Method**
- What enters the index is decided by two questions, together called Gate IN. Gate MA:
  did the failure need several interacting agents? Gate H: did it do harm where it
  happened? A multi-agent failure that did harm is an **incident**. One that could have
  done harm and did not, because it was stopped, found before it had an effect or shown
  only in a demonstration, is a **hazard**. Until this version the index asked for harm
  done, so a stopped failure was left out.
- The failure mode question keeps its rules and is now called Classification.
- The sources behind the indexed incidents, and 61 records in all, were read again for
  harm. Records whose multi-agent question is still open are mostly not read for harm yet
  and wait for review. The model that extracts the facts was measured again on the
  gold set before it was used.
- The rules now give one proposal per question. A reason to ask a person, such as a
  model's confidence below high, sends a record for review without changing what the
  rules propose for it.

**Counts**
- Hazards are counted apart, in no incident count, figure or chart; the opening sentence
  names their number and the table's switch shows them.
- 35 incidents and 1 hazard, from 37 incidents before. A person re-decided the seven
  indexed incidents where the new questions disagreed with the earlier decision, against
  the primary sources. Five stay incidents. The injected CI agent that summoned a
  privileged agent on Google's adk-python repository is now a hazard: its demonstration
  showed the attack possible and it was fixed before use. The coding agents that published
  internal screenshots are out: each leak was one agent's, with no agent acting on
  another.
- The incidents figure gives multi-agent *shown*, where the source shows the agents
  acting on each other, apart from *presumed*, an attack run by several agents whose
  source does not say what their number added: 23 shown and 12 presumed, each decided by a
  person. Most were agreed with the rules' proposal after a check of the pipeline's
  readings, not of each primary source; three were changed. A network of bot accounts
  counts as shown where the source says the network did what one account could not, such
  as accounts amplifying each other.
- The setup paragraph now says that a person decided out the 318 records the rules put
  out, many of them in bulk after a spot check, not one by one.

**Labels**
- MIG-0040 no longer carries I04 Social Dilemmas: its source shows one agent only thinking of
  using up a shared quota. No incident in the index now shows I04.

**Page**
- Each section stands in its own window: a frame with the section's name on a tab above it.
  A click on the tab or the headline still folds the section.
- The incident table has a switch for incidents, hazards or both, and two new columns,
  Outcome and Multi-agent. The CSV download carries outcome, ma_basis and harm.
- Every label is shown. One a person has not yet decided shows the pipeline's proposal,
  tagged "proposed"; the CSV says which with a status column after each label.
- A new result figure counts the incidents a person gave a risk factor, with each
  factor's count; it takes the place of the hazards figure. The four figures sit in one
  row, two by two on a narrow screen. Risk factors are also in the dossier, the CSV
  and a table column with its own filter.
- §1 is now Failure modes and risk factors: below the failure modes, incidents per risk
  factor, split by evidence type. An incident with several risk factors counts in each.
- §2 is now Which mechanisms show up, by risk: the instance matrix has a second group of
  columns, the risk factors, ruled apart from the failure modes. The caption notes that
  failure modes and risk factors map one to many in Hammond et al., and that no cell is
  such a link.
- One set of filters for the whole page, opened from Filters in the top bar: evidence type,
  a picked label and every table column. They filter every chart and the table; each chart,
  and the table, has a switch to set them aside for itself. The filters under the table's
  headings, its switches and the floating filter window are gone: the menu holds them.
- Incidents by source: AIID also shows its incidents against the records screened from it.
  The other sources show no such share, since they were picked for reporting on agents.
- §3 opens at 2024, the first fully screened year, and steps by quarter; buttons switch to
  months and unfold the sampled years before 2024, drawn dashed. Incidents whose source
  gives the year only stand in a step of their own. The caption says that the latest
  period is partial and that the counts are not rates.
- The findings on FM2 conflict and FM3 collusion say how few incidents they rest on and what
  the sample cannot show. The captions of Fig. 1b and Fig. 2 give the share of attacks.
- The risk-factor bars have their own colour key, and the parts of a bar stand slightly apart.
- The instance matrix stands at full height, where its lower rows were hidden in a scrolling
  box; on a narrow screen the instance names stay in sight as it scrolls sideways. The table
  gives titles more room, and the §5 flowchart keeps a readable size on a phone.
- The top bar folds to one line, with the button at its right end. The incident table stands at
  full height too, its header and scroll indicator in sight under the bar.
- §7 also names AI Village and LessWrong.
- An incident's dossier shows the reason a person gave for its multi-agent answer, its
  basis and its harm answer, with the date.
- §5 Method and its flowchart describe the two questions. The flowchart lists the sources
  fetched by hand, and shows the duplicate check, the proposed risk factors and the step where
  a person decides the labels. It says that most records showing one agent stop on the
  record's own text.

## 0.2.43 — 2026-12-08

**Page**
- Sources is a section of its own, §7, and the footer closes the page. Both were inside
  §6, the data dictionary, and disappeared when it was folded.

## 0.2.42 — 2026-12-08

**Page**
- The footer speaks to readers: the report's version and maintainer, links to the data
  and method on GitHub and to this changelog, and where to report a mistake or a missed
  incident. It no longer describes how the page is built.

## 0.2.41 — 2026-12-08

**Page**
- A Sources section at the end of the page cites Hammond et al. 2025, the AI Incident
  Database and the Agent Incident Registry, with the registry's rights statement.
- Each incident drawn from the Agent Incident Registry ends its dossier with the record's
  citation in the form the registry asks for: Enkrypt AI, the record's title, its AIR id,
  its permalink and the date it was read. Eleven incidents carry one.
- No incident, label or count changed.

## 0.2.4 — 2026-12-08

**Incidents**
- 37 incidents in the index, down from 39: MIG-0382 and MIG-0045 are out.
- MIG-0045 (AI agents misusing Wikimedia tools) is out: the agents did not act on each
  other, and their number mattered only for a load that may have added to an outage.
- MIG-0382 (DisMech curation agent) is out: one agent could have taken the relayed task
  alone.
- The 284 AIID records left undecided on the record sheet are decided out, on a stratified
  spot check of 43 that found no wrong out (`versions/0.3/review/spot_checks.md`).

**Labels**
- Instances revised on review: MIG-0016 is I35, with I28 dropped; MIG-0017 carries I28,
  MIG-0019 I28 and I29, and MIG-0020 adds I27 and I28.
- Risk factors are decided for every incident in scope, as a golden set for calibrating the
  classifier. The report does not show them yet.

**Page**
- A notice at the top says the report is work in progress and its values can change.
- The page is also published at the repository's root, `index.html`, for GitHub Pages.
- This changelog.

## 0.2.31 — 2026-12-04
- 39 incidents in the index. MIG-0444 (123 Reg) is in; MIG-0454 (WorkOS) is out, on its
  own security bulletins.

## 0.2.3 — 2026-12-03
- The incident table downloads as CSV: the rows shown, one fact per column, presumed
  instances in their own column.
- The table gains Agents and Interaction, as decided on review, and the model's reading of
  Environment, Cooperated, Cooperation expected, Objectives and Confidence.

## 0.2.2 — 2026-12-02
- Each incident's dossier opens from its key in the table.
- The table gains Kind (cyberattack, social engineering, no attack), Source kind and Record
  (whether the external record matches the primary source).
- One switch takes instances presumed by rule out of every count, filter and figure.
- A teal accent for what a reader acts on; the page fits a phone.

## 0.2.1 — 2026-12-02
- First report built from `0.2/`: one ledger and two review sheets, a proposal and a
  person's decision for every label.

## 0.1 — November 2026
- First report, built from `mvp/` (now frozen): failure modes and instances only.
