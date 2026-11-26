# Code review of the 0.2 pipeline, 2026-11-25

Four Sonnet reviewers, one area each, on branch `development/pipeline-0.2` at 8740c5e plus
the uncommitted `mdrender.py` and docs tab. Findings are numbered per area: L (ledger and
steps), M (map, testenv, tree copy), D (dedupe, markdown, docs tab), R (review sheets).
No critical findings. Major: M1, M2, D1, D2, D3. All others minor.

## L: Review of the ledger and the steps that write it

I found no critical bugs. `check` exits 0 and `testrun` completes. `ledger.py` is sound as designed. The findings below are all minor.

### L1 (minor) `run.py` `stage_derive` (~1551) and `ledger.write`: one stray proposal aborts the whole derive
`stage_derive` builds `updates` from every `extract_gate` proposal row. `ledger.write` raises `LedgerError` if any key is not in the ledger. Nothing is written, so every derive column keeps its old state.
- **Scenario:** a skill writes a proposal for a mistyped or unloaded record id. `derive` dies with "run normalise first", and a single bad row blocks the whole run.
- **Contrast:** `write_reading_columns` tolerates strays: it warns and skips them.
- **Confidence:** confirmed by reading.
- **Fix:** filter `updates` to keys in `ledger.read(LEDGER)` and warn about the rest, as `write_reading_columns` does.

### L2 (minor) `ledger_outcome` / `rules_reason` (~2187-2268): a record the rules put in, awaiting a person, gets the wrong stage and reason
The final `else` branch gives every record without a person decision either "3 Rules: out, not decided…" or "3 Rules: unsettled…". `STAGES` has no stage for "rules say in, awaiting a person".
- **Scenario:** a settled `in_scope` record, or a review item with `scope_proposed=in`, that nobody has decided reaches the unsettled branch. `rules_reason` then returns "The rules could not settle scope (not settled)" with empty `review_why`, which is false for a settled in.
- **Current data:** the ledger holds 1 `in_scope` and 61 `review/in` rows. They all have decisions, so the bug is latent and shows only when new records arrive.
- **Confidence:** confirmed by reading, not triggered by current data.
- **Fix:** branch on `rules_say(v) == "in"` and add a stage such as "3 Rules: in, awaiting a person decision". Make `rules_reason` say that the rules propose in.

### L3 (minor) `check_ledger` (3343): staleness checks are weaker than the docstring claims
- **Prefilter:** its columns are never compared to what the prefilter would produce now. New records or changed flags go unnoticed.
- **Reading:** `read != {k … if r["read_depth"]}` compares only which keys have a reading. A context row that deepens an existing reading (for example `record` to `primary_full`) never warns. The `*_status` columns and `read_depth` stay stale, and `readiness` consumers misread them.
- **Derive:** only `rules_status` is compared, and only up to the first mismatch. A `rules_version` bump that changes labels but not status is not flagged.
- **Outcome:** `in_index`, `stage` and `reason` are never checked, though `report_data` and `ledger_stages` read them directly.
- **Fix:** compare `read_depth` and the `*_status` columns against `reading_columns` for every context row. Compare `rules_version` and `rules_multi_agent` against `rules.RULES_VERSION` and the freshly derived labels. Add a staleness warning for the outcome columns.

### L4 (minor) `report_data` (3744) and `ledger_stages`: report can disagree with the current ledger
The report filters on `in_index` and `stage`, which only `index` refreshes. If `review` changes a scope decision or incident columns after the last `index`, `report` (a separate step) publishes a stale membership. `check` does not catch it (see L3).
- **Fix:** have `report_data` call `decide.effective(r, "incident_scope") == "in"` on canonical rows instead of `in_index`. Alternatively, warn when the outcome is stale.

### L5 (minor) `ledger_load` (652): `loaded_on` is not really "never changes"
Rows are replaced with blank load columns when a record is missing from `latest_records()`, for example a deleted `records/*.jsonl`. `loaded_on` is then lost. When the record reappears it is reset to `TODAY`, not the original date. `check` reports "no loaded_on" for the interim row.
- **Related:** `loaded_on` was backfilled from the newest version's `fetched_at`. The data currently has no multi-version records, so there is no damage yet.
- **Fix:** keep `loaded_on` when a record vanishes, using `ledger.write` with `keep_absent` for that column or a separate carry-over. In the backfill, use the earliest `fetched_at` across versions.

### L6 (minor) `stage_dedupe` (842): scope and KeyError
- **Scope:** it proposes a duplicate for every record with a `rules_status`, including those the rules put out (390 rows today). The docs say it covers "a record that could be decided in". This wastes work and produces noisy `duplicate_of_*` values on out records.
- **KeyError:** `recs[k]` raises `KeyError` if a ledger row has `rules_status` but its record is no longer in `latest_records()`. This is the same vanished-record case as L5.
- **Fix:** filter on `scope_proposed != "out"`, or on the sheet-1 criterion. Use `recs.get(k)` and skip when it is missing.

### L7 (minor) `stage_prefilter` (1275): early return leaves a stale queue
With no records it returns before writing, so `queued` keeps its old values. This is harmless in practice because `normalise` has run. It is inconsistent with the replace semantics.

### L8 (minor) `ledger.py` `cell` / `as_list` (62-80): `;` inside list elements is not round-trip safe
`cell` joins lists with "; ", and `as_list` splits on ";". An element containing ";" is split on read-back.
- **Current effect:** the only list columns read back through `as_list` are `why_a_person` (from the fixed `review_why` strings), `rules_instances_presumed` and instance ids. These contain no ";", so there is no current damage.
- **Not read back:** `agent_names`, `systems` and `external_ma_label` are written but not read back as lists.
- **Risk:** it becomes a bug if a free-text list such as `systems` is later read back.
- **Fix:** either document the rule or reject or replace ";" in list elements in `cell`.

### L9 (minor) `ledger_load` (652): possible "None=…" label text
`f"{l.get('namespace') or l.get('source')}={l.get('value')}"` yields "None=…" when a label has neither field. `prefilter`'s `label_values` uses the same expression. The two stay consistent with each other, but the value is meaningless.

### L10 (minor) `ledger_outcome` (2205): ordering of stage tests
An unqueued record with a person decision, but with no incident yet, falls through to "1 Prefilter…". The same happens for a queued record with `agent_count` in one/none and no `rules_status`, which gets stage 2 before `scope_final` is consulted. A person's decision is not looked at in either case. This is currently unreachable: no ledger rows have both a decision and a stage 1 or 2. It is a latent ordering fragility, and putting the `scope_final` tests first would remove it.

### L11 (minor) `TODAY`, `ledger.write` durability
- **`TODAY`:** it is computed at import. A long-running `serve` process across midnight stamps a stale `loaded_on`.
- **`ledger.write`:** it does not fsync the temp file. It is atomic against concurrent readers but not durable against a power loss. This is relevant on a Raspberry Pi.

### Migrations
- **`migrate_ledger_20261125.py`:**
  - It derives columns with `gates.get(pair, {})`. A verdict whose gate proposal is missing would get `is_attack=False` and blank gate fields.
  - The verification compares only the verdict fields, so that case would pass undetected.
  - The current ledger has no such gap.
  - The one-run guard and the rebuild-and-compare before deleting the files are sound.
- **`migrate_paths_20261125.py`:**
  - The rewrite is safe: no `"path": "mvp/` strings are left in `records/`.
  - All 1844 `content_hash` values still match `record_hash`, since `raw_ref` is not hashed.
  - The regex is idempotent and bounded.

### Checked and found correct
- `ledger.write` replace semantics:
  - Only owned columns are written, and alien columns are rejected.
  - Blanking is correct except in the vanished-record case (L5).
  - The temp file lives under the lock, and the `os.replace` swap is atomic.
- `flock` on a separate fd also excludes threads in the same process. The `serve` threads are covered.
- `natural()` sorting never mixes int and str, because `re.split` alternates the types.
- `split_key` handles ids containing ":" (`split(":", 1)`), and `row_pair` is consistent with it. No ledger key has more than one colon today.
- The `derive_columns` and `verdict_of` round trip: the migration verified it exactly, and `labels` / `labels_if_confirmed` and the `curator` gate1 are restored correctly. `rules_say` agrees.
- `read_queue` order matches the old queue order. `read_verdicts` filters on `rules_status`.
- `proposal_files` and `proposal_rows` use identical selection, so `gate_ref` names the file of the newest row.
- `stage_readiness` and `stage_derive` both refresh the reading columns.
- Ledger data: 1844 rows, no `source_id`/key mismatches, no empty `loaded_on`, every `stage` filled, and no incident row left in the queue.
- `check_ledger`:
  - The key-set checks, the `GATE_FIELDS` and `CONTEXT_FACTS` sync, and the non-canonical incident-columns check are correct.
  - There are no manual rows in the ledger yet, so the `source_id == manual` paths are untested on real data. `testrun` exercises them and passes.
## M: Map, test run, tree copy (most severe first)

**M1 (major) – `0.2/pipeline/testenv.py` + `0.2/testenv/{cases.json,README.md,standins/}`: the test run claims more than it exercises, and asserts nothing**
- Four things the fixtures promise no longer happen.
  - **9902 and 9906.** Both are dated 2024+ with `CSETv1=no`, so the prefilter's outside-rater rule (`outside_says_no`) leaves them unqueued. Their ledger stage is `1 Prefilter: outside rater said no`. `cases.json` and the README say 9902 is "queued, then dismissed as single-agent" and 9906 is "recent, although a CSETv1 label answers no (an outside label never keeps a record out)... decided `out` on sheet 1".
  - **9906's `out` decision.** `decisions.json` still carries it. `fill_book` finds no row for it and skips it without a word. The run log shows "filled in 1_records.xlsx for 3 record(s)", not 4. The testrun's judge step also logs "left out 1: their records cannot be judged yet", which is the 9906 proposal.
  - **The deliberate fault in `standins/review/incidents/MIG-0001.md`.** It puts the incident in scope on `multi_agent_label_source: external:aiid`, and `README.md` and `TEST_NOTES[("review","waiting")]` say `check` catches it. `put_prose` now copies only the body. The frontmatter comes from the ledger, so the fault is never applied. `check` always passes ("2 dossiers, no problems").
  - **The check stand-in.** The `("check","retry")` stand-in `standin_check` and `standins/check/incidents/MIG-0001.md` are therefore dead code. The "Try again on a failed check" path of the README is never run.
- The CLI's `cli()` only checks that the run ends `done`. Nothing compares outcomes with `cases.json`, so every `testrun` variant I ran (`--manual`, `--skip read|judge|review`, `--refetch --discover --skip derive`) exits 0 while the cases are untested.
- Failure scenario: a regression in the dedupe, flag or check logic still gives a green testrun.
- Confidence: confirmed by running (`testrun --manual`, ledger of the workspace).
- Fix: make the fixtures match the current prefilter, for example give 9902 and 9906 no `CSETv1=no` or add keyword and label flags. Re-create a real check fault that survives `render`, for example a dossier-body fault or a drifted frontmatter. Add a per-case assertion step (expected stage or outcome per ref) to `cli()`.

**M2 (major, latent in real data) – `run.py:2227-2231` (`ledger_outcome`): flag rule not applied to "one agent or none"**
- The stage is `r["agent_count"] in ("one","none") and not r["rules_status"]` -> `2 Reading: one agent or none`, with the reason "Only one AI agent acts in the event". It does not use `readiness(...)`/`out_of_scope(...)` with `flagged=`. The map's `queue_stage` does use them, and puts such a flagged record-depth record in `wait_source` (held), not in `outscope`.
- Failure scenario, seen in the testrun workspace: aiid:9903 is keyword-flagged and read at record depth (`agent_count` one). The map holds it as "waiting for a source reading", but the ledger and the report say "2 Reading: one agent or none, Only one AI agent acts". The CLAUDE.md flag rule says it must not be dismissed on the record text alone.
- The real tree is currently consistent: 711 in the ledger equals 711 on the map, and no flagged record sits at record depth. The next one that does will be mislabelled, and the "ledger: every record has one stage" check only sums, so it will not catch it.
- Confidence: confirmed by running (workspace ledger row for aiid:9903).
- Fix: in `ledger_outcome`, reuse `queue_stage`/`out_of_scope(readiness(ctx, flagged=...))`. Otherwise add a stage for "flagged, record text only" and a check that ties the ledger's `2 Reading` count to the map's `outscope.n`.

**M3 (minor) – `run.py:3067-3070` (map check "ledger: incidents in the index = incidents in scope on the map")**
- It compares the dossier-based `d_in` with `in_index` in the ledger. `in_index` is written only by `run.py index`, but `review` rewrites dossier frontmatter (`decide.render`) and the ledger's incident labels.
- Failure scenario: a person sets `incident_scope` on sheet 2 and runs `review` or the Review step. Dossier `multi_agent` changes, the ledger's stage and `in_index` stay old, and the map check goes red until the next `index`. The update run's `_refresh` after the review step shows it.
- Confidence: confirmed by reading.
- Fix: compute the expectation from `decide.effective(canon, "incident_scope")`, as `ledger_outcome` does. Or only run this check when the ledger's stage is newer than the last review.

**M4 (minor) – `run.py:1604-1623` (`instances_due`): double listing**
- A dossier with refs A and B and empty `instances` is skipped from the "dossier" rows when A has an assign_instances proposal (`any(r in have ...)`). It does not add its refs to `seen`. If B is decided `in` and has no proposal itself, B is emitted as a "decided" row. The incident is covered, and `stage_instances_due` and the step_review count over-report it.
- Confidence: confirmed by reading.
- Fix: add the dossier's refs to `seen` before the `have` skip, or test `have` against all of a dossier's refs in the "decided" loop.

**M5 (minor) – `serve.py:52,433` and `serve.py:229-232`**
- `OPEN_SUFFIXES` has no `.xlsx`, but `MAP_ARTIFACTS["scope"|"review"|"dossiers"]` point at `review/1_records.xlsx` and `review/2_incidents.xlsx`. The page's "where it is kept" links for the two sheets get a 400 "xlsx files are not opened from the page". Inherited from `mvp/`, where the sheets had other names.
- `code_files()` (stale-code warning) lists only `run.py`, `derive.py` and `serve.py`. `decide.py`, `ledger.py` and `dedupe.py` now carry most of the review, so an edit to them does not set `server_stale_code`.
- Confidence: confirmed by reading.
- Fix: add `.xlsx` to `OPEN_SUFFIXES` and the three modules to `code_files`.

**M6 (minor) – flow and text leftovers**
- `step_review` (`run.py:4299-4322`) never waits on sheet 2. `promote_left` is hard-coded 0, so the incidents' open labels (`res["incidents"]["left"]`) are only logged and counted. A run ends at `index` with undecided labels while the wait text names only sheet 1. This looks intentional but is undocumented. `REVIEW_DECIDED["promote"]` is dead.
- `TEST_NOTES[("review","waiting")]` (testenv.py) still describes "scope: one in, one out, one wrong value; promote: yes ... deliberate fault". The `run.py` module docstring (lines 14-20) still says "sheet 2 ... which in-scope records get a dossier". The `derive.py:7` docstring still names `state/verdicts.jsonl`.
- `run.py derive` (main) runs `stage_derive()` then `stage_review()`, so the skill's `derive` call also places incidents, writes dossiers and rewrites both sheets. `UpdateRun.step_derive` does not.
- Confidence: confirmed by reading.

**M7 (minor) – `testrun --skip STEP` accepts steps that never wait**
- `--skip derive`, `--skip check`, `--skip index` and so on pass validation (`cli`, testenv.py) but do nothing, since those steps have no prompt. The run exits 0 as if the skip had been tested.
- Confidence: confirmed by running (`--skip derive` ran derive normally).
- Fix: reject steps that never prompt, or say "skip had no effect".

## Checked and found correct
- No undefined names in `run.py`, `testenv.py`, `serve.py`, `decide.py`, `ledger.py`, `dedupe.py` or `derive.py`. I used an AST scan, because pyflakes is not installed; the only hits were `__file__`. Every `rm.X` used by `decide.py`, `testenv.py`, `serve.py` and `dedupe.py` exists in `run.py`. No live reference to `SHEETS`, `ensure_logs` (it is `decide.ensure_logs`), `write_incident_columns` or `index_report.py`. The `EDIT`/`SET_BY_PERSON` leftovers are still used by `decide.py` and `check`.
- `run.pipeline_state(run.index_rows())` is read-only and runs on the real tree. All 66 map checks hold, and ledger stages equal the map (711, 319, 61, 7, 3, 52...). `MAP_ARTIFACTS` paths exist except `manual/*`, which is expected with no manual records.
- `UpdateRun` flow:
  - Waiting steps (`read`, `judge`, `review`) wait once and then run with `override="recheck"`, so none waits forever.
  - `cli_wait` returns skip, or stop on a failed step.
  - The test `--skip read|judge|review` and `--refetch --discover` runs all end `done`.
- `_Here`/`THIS` correctly resolves names in the instance's own globals. The test instance is private, with `guard()` and `is_workspace()` checking every `PATH_NAMES` path. `testenv.py` writes only under the temp workspace. `RUN_FILE` and persistence of a test run stay in the workspace. `decide.py` and `ledger.py` hold no module-level paths, so isolation holds.
- The `dedupe` subcommand is wired (`stage_dedupe(measure)`); `main()` dispatch is complete.
- `serve.py` `/api/open`:
  - Rejects `..` and dot components, and resolves symlinks before `is_relative_to(tree)`.
  - Uses a suffix allowlist and no shell.
  - Uses the renamed `rm.TREE`/`test_tree`.
  - The Host and Origin checks are intact.
- `check` on the real tree: "52 dossiers, no problems", with only warnings. The `.claude/skills/classify-incidents` symlink points to `0.2/skills`, and `CLAUDE.md` is already updated to `0.2/`. No code path in `0.2/` reads or writes `mvp/`; the remaining `mvp` strings are historical notes, `DOC_SKIP`, or the migration scripts.
- Docs mentioning `queue.jsonl`, `verdicts.jsonl`, the old sheets and logs, `index_report.xlsx` or `set_by_person` are in historical notes, migration scripts, `plan.md` or the glossary. The only live-text leftover is `derive.py:7`.
## D: dedupe.py, mdrender.py, docs_payload and the Documentation tab

All findings below were reproduced by running code, unless marked otherwise. I ran `dedupe --measure` (12 of 12 merged records found, 10 false alarms of 64, matching the comment in `dedupe.py`) and rendered the 34 real docs through `docs_payload()`.

## Findings, most severe first

**D1 (major) `mdrender.py:252-288`: a NUL byte in doc text hangs the build and forges placeholders**
- Placeholders are `\x00N\x00` strings, and the loop `while "\x00" in text: re.sub(...)` only ends when no NUL is left.
- A lone NUL (or `\x00` + non-digits) can never be substituted, so the loop never ends. Reproduced: `render("text \x00 `code <b>` x")` hangs forever.
- A doc that contains a literal `\x000\x00` gets the first held fragment spliced in. `"a \x000\x00 b `c`"` gives `a <code>c</code> b <code>c</code>`.
- A NUL inside a code span also yields nested `<code>`.
- Confidence: confirmed by running.
- Fix: strip or replace `\x00` from the input at the start of `render`, and loop a bounded number of times, or only substitute indices that exist in `keep`.

**D2 (major) `mdrender.py:272-274`: the bare-URL autolink does not escape quotes, so it allows attribute injection**
- `html.escape(text, quote=False)` leaves `"` in place, the URL regex allows `"`, and the href is written unescaped.
- Input `see http://a.com/x"onmouseover="alert(1) now` gives `<a href="http://a.com/x"onmouseover="alert(1" ...>`, which is a live `onmouseover` attribute.
- The `<http://...>` autolink at line 268 does escape; only the bare form is affected.
- Confidence: confirmed by running.
- Fix: build the href with `html.escape(url, quote=True)`, or exclude `"` and `'` from the URL character class.

**D3 (major) `run.py:3659-3661` with `mdrender.py:259-266`: `javascript:` and `data:` link targets pass through**
- The `link()` callback in `docs_payload` treats any `scheme:` target as external and returns it unchanged. `mdrender` emits it as `<a href=... target=_blank>`.
- `[x](javascript:location='//evil')` gives `href="javascript:location='//evil'"`.
- Link targets also stop at the first `)`, so `[x](javascript:alert(1))` gives the href `javascript:alert(1` and a stray `)`.
- Only repo-authored docs go in, so exploitability is low, but the module claims raw HTML never passes through.
- Confidence: confirmed by running.
- Fix: allow only `http`, `https` and `mailto`. Render any other scheme as plain text or as a `file`-kind span.

**D4 (minor) `dedupe.py:72-82`: `days_apart` ignores date precision and rejects datetimes**
- A partial date is read as a point: a missing month becomes July and a missing day becomes the 1st.
- `("2026-06", "2026-06-20")` gives 19 days, so it is not "close" although it is the same month. `("2026", "2026-07-03")` gives 2 days, a false "close".
- `"2026-06-18T10:00:00Z"` returns `None` (the third part fails `int()`), so the date evidence is silently dropped. `"2026-02-30"` also returns `None`.
- This only matters for pairs with a cosine between 0.15 and 0.30, but it hurts recall, which is the stated goal.
- Confidence: confirmed by running.
- Fix: take the first 10 characters before parsing. Treat a partial date as an interval and measure the distance between the intervals.

**D5 (minor) `dedupe.py:101-107`: the date check uses only the best-cosine member**
- `near` is the date gap to the single member with the highest cosine. If that member has no date, or a date far away, another member with a close date and a cosine of at least 0.15 is ignored.
- Example: members A (cosine 0.22, no date) and B (cosine 0.18, 3 days apart) give "not close", so the record is proposed as `new`.
- Confidence: confirmed by reading.
- Fix: treat the incident as date-close if any member with cosine >= WITH_DATE is within NEAR_DAYS. Take the smallest gap among those members.

**D6 (minor) `dedupe.py:85-86`: `norm_url` does not strip query or fragment, and a shared generic URL gives score 1.0**
- `https://www.x.com/a/?utm=1#f` does not equal `http://x.com/a/`, so the same article with tracking parameters is missed.
- Conversely, two records whose url is the same generic page (a feed or listing) match with score 1.0 and the url return wins over everything.
- Confidence: confirmed by running for the first case. The second is plausible.
- Fix: drop `#...` and `utm_*`. Consider ignoring URLs with an empty path.

**D7 (minor) `run.py:3646-3650`: `__DOCS__` is substituted before `__DATA__`, so docs text containing `__DATA__` is clobbered**
- If any included doc mentions the token `__DATA__` (poc/README does, and it is excluded only by `DOC_SKIP`), the second `replace` rewrites it inside the docs JSON. It splices the full pipeline payload into a doc.
- The same thing happens if a doc contains `__DOCS__` and the replacement order is ever changed.
- Confidence: confirmed by reading. It is latent today because no included doc has the token.
- Fix: substitute both placeholders in one pass (`re.sub` with a callback), or put `__DATA__` in first.

**D8 (minor) `mdrender.py:20-21,65`: `* * *` and `- - -` become nested empty lists, not rules**
- `HR` is excluded when `ITEM` matches, so `* * *` renders as `<ul><li><ul><li><ul><li></li>...`.
- Confidence: confirmed by running. No real doc triggers it.
- Fix: test `HR` before `ITEM` when the line has at least three marker characters.

**D9 (minor) `mdrender.py:95-100,285`: hard line breaks are never produced**
- Paragraph lines are `.strip()`ed before joining, so the `" {2,}\n"` rule at line 285 can never match. `"a  \nb"` gives `a\nb`.
- Confidence: confirmed by running.
- Fix: use `rstrip("\n")` and keep trailing spaces, or detect them before stripping.

**D10 (minor) `mdrender.py:234-240`: slug collisions can still give duplicate ids**
- The counter only dedupes exact repeats. `# A`, `# A`, `## A 1`, `## A` give ids `a`, `a-1`, `a-1`, `a-2`, so `a-1` is duplicated.
- No real doc triggers it. The JS prefixing hides the clash with map ids, but anchor links go to the first match.
- Confidence: confirmed by running.
- Fix: loop until the candidate id is unused, and record every id handed out.

**D11 (minor) `mdrender.py:19`: the heading regex strips a trailing `#` that belongs to the text**
- `# F#` renders as `<h1 id="f">F</h1>`. Closing `#`s should only count when preceded by a space.
- Confidence: confirmed by running.
- Fix: use `(?:\s+#+)?\s*$`.

**D12 (minor) `mdrender.py:277-283`: inline emphasis is imperfect**
- `0.2/*.md and 0.2/*.jsonl` becomes `0.2/<em>.md and 0.2/</em>.jsonl`.
- `***x***` gives misnested `<strong><em>x</strong></em>`.
- `\*` and `\_` escapes are unsupported, so `\_x\_` becomes `\<em>x\</em>`.
- `__init__` outside a code span becomes bold.
- Link targets containing `)` are truncated (`http://a.com/(b)` gives `http://a.com/(b` plus a stray `)`).
- Confidence: confirmed by running. The real docs show no breakage, because they use code spans.
- Fix: require the opening `*` to be preceded by whitespace or start of line, handle backslash escapes, and use a balanced-paren matcher for link targets.

**D13 (minor) `pipeline_flow.html` JS, around lines 2300-2387: hash routing misses some cases**
- `route()` ignores any hash that is not `#doc/...`. Pressing Back from a doc to an entry with no hash leaves the Documentation tab showing the old doc.
- `setTab("map")` strips the hash with `replaceState`. Returning to the Documentation tab does not restore `#doc/...`, because `current` is set and `show()` is skipped, so a reload then lands on the map.
- `popstate` and `hashchange` both fire on Back, so `route()` runs twice (harmless).
- `decodeURIComponent` at line 2362 throws on a path containing a lone `%`.
- Confidence: confirmed by reading.
- Fix: in `route()`, call `setTab("map")` when the hash is not a doc hash and the tab is docs. In `setTab("docs")`, re-sync the hash with `show(current, ...)`.

**D14 (minor) `pipeline_flow.html:2275` (map script's resize handler) with `setZoom`/`fit()` at lines 1535 and 1542: a window resize while the docs tab is open resets the map zoom**
- The map's `resize` handler runs with `scroller.clientWidth == 0` while the map is hidden, so `fit()` sets zoom to 0.35. The `resize` event that `setTab("map")` dispatches then refits it, so the map recovers.
- A zoom the user set by hand is lost.
- Confidence: plausible (read, not executed in a browser).
- Fix: skip `fit()` when `scroller.clientWidth === 0`.

**D15 (minor) `run.py:3686-3692`: title and frontmatter extraction**
- The title regex `^#\s+(.+)$` also matches a `# comment` line inside a fenced block when the doc has no H1 before it.
- The frontmatter regex uses `\n`, so a CRLF file is not recognised.
- `` .strip("`") `` on the title leaves an unbalanced backtick for titles like `` `run.py` x ``.
- Confidence: confirmed by reading. No real doc currently hits it.
- Fix: search for the title after masking fences, and use `\r?\n` in the frontmatter regex.

## Checked and found correct
- `propose` never matches a record to an incident through itself. `members` drops `key`, and an incident left with no members is skipped. Tie handling is deterministic: strict `>` keeps the first incident, and a url match returns the first.
- TF-IDF maths: the idf is positive for every term (`log(n/(1+d)) + 1`), vectors are L2-normalised, and `cosine` swaps to iterate the smaller vector. Empty vectors give 0 (the norm falls back to 1.0).
- `measure`'s leave-one-out is consistent, because `propose` excludes the record from its own incident. Single-record incidents are compared only with other incidents. `stage_dedupe` skips records that already have an incident key.
- Raw HTML is escaped: `<script>`/`<img onerror>` in text come out as `&lt;...`. The `<mig_key>` case, `link()` hrefs from `[..](..)` (`quote=True`) and the file-link `title` attribute are escaped.
- The `</` escape protects the inline JSON in the page script, and all doc HTML is escaped, so `<!--` cannot occur.
- Lists:
  - Nested lists work at any indent.
  - Lazy continuation, tight and loose handling, and `start="3"` for ordered lists work.
  - `1)` works, and a fenced code block inside an item works.
  - An unclosed fence consumes the rest of the document without hanging.
- Tables: pipes inside code spans, `\|` escapes and short rows are handled. Text after a table starts a paragraph.
- Real docs: none of the 34 produced duplicate heading ids, `local`-kind links, dead `#doc/...` targets or dead anchors.
- JS:
  - `#doc/` slicing and the `::` anchor split are correct.
  - Heading ids are prefixed with `doc-`, and `CSS.escape` is used in the attribute selector.
  - The search index uses `textContent`.
  - The title and path are escaped.
  - Initial-load routing works.
  - `hashchange` and `popstate` do not conflict with the map, which never reads or writes `location.hash` except at line 2275.
  - `route` and `esc` are IIFE-local, so there are no clashes with the map script's globals.
- `DOC_SKIP` excludes poc/mvp/data folders. The group and sort order are correct.
## R: The two review sheets and incident labels (0.2/pipeline/decide.py, run.py review parts)

I found no critical or major defect. `run.py testrun` and `testrun --manual` pass. `run.py check` on the real tree exits 0. `decide.drift` finds 0 of the 52 real dossiers drifting. All scenarios below ran in scratch copies under /tmp (`mig-testrun-rev*`) with a private `run` instance; I touched nothing in the repo.

### Findings, most severe first

**R1 (minor, confirmed by running) - `decide.py:630-640` `join_incident` leaves the dossier failing `check` when the joined record is AIID and the dossier's canonical source is not.**
- Scenario: in `testrun --manual`, join `aiid:9904` into the hand-added MIG-0003 (canonical_source `manual`).
- Result: the join succeeds and logs. `check_dossier` then reports "AIID attests this incident, so it is the canonical source, but canonical_source is 'manual'".
- Review neither switches `canonical_source` and `source_key` (as CLAUDE.md step 3 says) nor warns. Later sheet-2 edits on that incident still go through, because `fresh = after - before` ignores problems that already exist.
- Fix: on join, make AIID canonical (set `canonical_source` and `source_key`) or refuse and say so. `place_incidents` already moves values with the canonical record.

**R2 (minor, confirmed by running and reading) - Refused sheet-2 rows lose the person's input.**
- `read_incidents_sheet` refuses a whole row ("Nothing in this row is written"), and `stage_review` then rewrites `2_incidents.xlsx` from the ledger.
- Scenario: a row carries a valid `reason` and `verification_note` plus one bad value (a bogus evidence_type, as in testrun round 1). Everything typed on that row is gone from the sheet. The only trace is an `info` line, not the log.
- Rows with `snap is None` or `now is None` (`decide.py:~760`) are skipped with no message at all.
- Fix: warn on the silent skips. Consider keeping refused rows' typed cells when rewriting, or logging refusals.

**R3 (minor, confirmed by running) - `parse_iso` accepts non-zero-padded dates, and `actor_count` has no validation.**
- Dates: `run.parse_edit("occurrence_date","2026-6-5")` returns `('2026-6-5','2026-6-5')`. `parse_iso` uses `strptime`, so a non-ISO string gets into the ledger and frontmatter and passes `check`.
- `actor_count`: `parse_edit("actor_count","abc")` and `"-1"` are accepted as text, and `check_dossier` does not check the field.
- Fix: require `re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?")` in `parse_iso`. Restrict `actor_count` to digits or `unclear`.

**R4 (minor, confirmed by running) - `multi_agent_basis` ends in ".." when the reason ends with a period.**
- `read_records_sheet` appends `"." ` unconditionally. In testrun it produced `...harm needed both..`. `read_incidents_sheet` has the same pattern when concatenating basis and reason.
- Fix: `rstrip(".")` the reason, or add the period only if the text lacks one.

**R5 (minor, confirmed by reading) - `frontmatter_from` (`decide.py:256-262`) renders an undecided proposal as a scope.**
- For `incident_scope`, `effective` falls back to `_proposed`. An undecided `in` proposal becomes `multi_agent: True` with `multi_agent_label_source: ""`. An empty scope becomes `False`.
- This contradicts "a machine label never puts an incident in scope". It is not reachable today, because every dossier has a scope decision (all 52 are decided). It would be reached by a ledger row with a blank scope decision, for example after a hand edit.
- `check_dossier` would flag it afterwards.
- Fix: when `incident_scope_decision` is blank, render `multi_agent` as `"unclear"` or False, never from the proposal.

**R6 (minor, confirmed by reading) - `decide.py:~807` sets `last_verified` to today whenever `verification` changes to anything other than `unverified`.**
- That includes lowering it (verified to partially_verified), while the help text says "Raising". The automatic last_verified change is not logged either.

**R7 (minor, plausible) - Write order is not crash-safe.**
- `read_incidents_sheet` writes each dossier inside the loop, but the ledger update comes after the loop and the log append comes last. An exception on row N (a KeyError, or `check_dossier` raising) leaves dossiers written without the ledger update or log rows.
- The next `render` then reverts those dossiers from the ledger, silently losing the decisions.
- `read_records_sheet` has the same shape: the dossier is made and the basis written before `append_log(duplicate_of)`.
- Fix: accumulate and write ledger plus log first (or per row), then the dossier. Or wrap the per-row work in try/except and refuse the row.

**R8 (minor, confirmed by reading) - Sheet 1 cannot name an incident made earlier in the same read.**
- `incidents = {p.stem ...}` is computed before the loop. A record whose `duplicate_of` is a MIG key the same review run just created is refused ("neither new nor an incident").
- It comes back next run, so it only delays the decision.

**R9 (minor, plausible) - `promote_one` returns `None` when the dossier already exists, and the code still logs the `duplicate_of new` row.**
- Sequence at `decide.py:~606`: `if doc_id:` is skipped, then `append_log(duplicate_of)` runs. That logs `new` with no dossier made.
- It needs a dossier already citing the record while the ledger's `incident_key` is still empty, for example a hand-made dossier before the next `place_incidents`.
- Fix: refuse the row when `doc_id` is `None`.

**R10 (minor, confirmed by reading) - `check_logs` validates only `label` and `mig_key` for the incident log.**
- `final` is never checked: a log row with `incident_scope` final `true` passes, as does `evidence_type` final `foo`. The record log does check its finals.
- Fix: reuse `label_value`, `parse_edit` and `SCOPES` for the incident log.

**R11 (minor, confirmed by reading) - Decisions on sheet 2 have no staleness check, only facts and `ok` do.**
- An explicit label value overwrites a decision made after the sheet was written. The sheet is rewritten every run, so this only shows with a stale open file. `resolve` is only used for `ok`.

### Checked and found correct
- **`ok` resolution:** `resolve` compares the proposal now against the snapshot's proposal, refuses an empty proposal, and returns the concrete value to log. I confirmed it by running: a changed `scope_proposed` made an `ok` refused and nothing was logged.
- **Sheet-1 flows:**
  - Re-deciding out to `in`+`new` makes the dossier (MIG-0002) with a valid basis, and `check_dossier` and `check_ledger` are clean.
  - Join leaves consistent state: the ledger's `incident_key` and canonical flag are right, the log rows are right, and the dossier gets the source.
  - A refused promote logs the scope row only, so the record comes back as `duplicate`.
  - A decided or `duplicate` row with no change is skipped.
  - Hand-added `manual` records get a synthetic scope `in` and flow through `new_incident` with `ours`.
- **Sheet-2 round trips:**
  - A datetime typed in `occurrence_date` and an int typed in `actor_count` both read back correctly (`cell_text`), and the precision updates.
  - `last_verified` as a date, `systems` split on `;`, `reason` appended to the basis and `verification_note` added to the body all worked, and the dossier was written from the ledger with no drift.
  - Stale fact detection (`now[col] != snap`) works.
  - Blanking a decision is refused.
- **Empty sheets:** the "nothing left" row is skipped on read.
- **`place_incidents`:**
  - Values move with the canonical record via `held`.
  - Pipeline proposals refresh only when `pipeline_made(why)`, so carried-over and person-set proposals are kept.
  - Decisions are kept.
- **Rendering and drift:** no false positives on the 52 real dossiers; None/'none', list order, int versus string and dates compare correctly through `norm`. `failure_mode_source` and `multi_agent_label_source` derivation is consistent with CLAUDE.md. `set_by_person` removal matches plan.md line 167, and no dossier has the field.
- **Record keys and MIG keys:** a joined record's own MIG key stays resolvable through `by_key`, so old log rows still map. Keys with `:` split correctly (`split_key`, `split(":",1)`).
- **`migrate_logs_20261125.py`:** logic is sound for the rows it maps. The real incident log is empty (header only) and the record log has 132 rows, `check` passes, and the one-off guard blocks a re-run.
- **Check hooks:** `check_review_logs` and `check_ledger`'s canonical, drift and non-canonical-columns checks fire as intended.
