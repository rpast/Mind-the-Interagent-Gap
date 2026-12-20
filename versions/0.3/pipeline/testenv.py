"""The test run: the real update routine, on made-up incidents, in a scratch folder.

`python versions/0.3/pipeline/run.py testrun` and the page's "Test run" both come here. A test
run walks the same UpdateRun steps, states, prompts and decisions as a real run. What
differs, and nothing else:

- It runs on a second instance of run.py, loaded under another module name and pointed
  at a fresh workspace from tempfile.mkdtemp. The real instance is never re-pointed, so
  nothing a test run does can reach the real tree, and a real run cannot be redirected.
  A test run keeps no log: its trace is shown while it runs and goes with it.
- `fetch` never touches the network: the "AIID" it sees is a sample of made-up records
  from versions/0.3/testenv/aiid/. With --refetch the first attempt fails on purpose.
- `manual` ingests the sample write-up in versions/0.3/testenv/manual/, through ingest_manual.
- Where a real run waits for /classify-incidents or for a person, answering Continue
  (Try again, on a failed check) puts the matching files from versions/0.3/testenv/standins/ in
  place, as that work would have. Skip puts nothing in place.

Everything else - normalise, prefilter, readiness, derive, instances-due, check, index,
viz - is the real code, running on the workspace. See versions/0.3/testenv/README.md.
"""
from __future__ import annotations

import csv
import importlib.util
import itertools
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL_TREE = HERE.parent
FIXTURES = REAL_TREE / "testenv"
STANDINS = FIXTURES / "standins"
PREFIX = "mig-testrun-"
# What the stages read besides the fixtures: the live taxonomy, so every id the
# fixtures use is checked against the one real list, and the docs and prompts the map
# links to. Copied, never linked: the workspace may be written to.
LIVE_COPIES = ("taxonomy", "docs", "prompts")
NEEDED = ("cases.json", "0.3/registry/sources.csv", "aiid/incidents.jsonl",
          "aiid/classifications.jsonl", "manual", "standins")

_names = itertools.count(1)


# ------------------------------------------------------------------ fixtures

def available():
    """(True, "") if the fixture tree is complete, else (False, why)."""
    missing = [p for p in NEEDED if not (FIXTURES / p).exists()]
    if missing:
        return False, ("the test fixtures are incomplete: missing "
                       + ", ".join(f"versions/0.3/testenv/{p}" for p in missing))
    return True, ""


def cases():
    return json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))


def sample_size():
    with open(FIXTURES / "aiid" / "incidents.jsonl", encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


# ----------------------------------------------------------------- workspace

def make_workspace():
    """A fresh scratch folder holding <ws>/0.3, the curator's write-ups beside it."""
    ok, why = available()
    if not ok:
        raise RuntimeError(why)
    ws = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(FIXTURES / "0.3", ws / "0.3", ignore=skip)
    for name in LIVE_COPIES:
        shutil.copytree(REAL_TREE / name, ws / "0.3" / name, ignore=skip,
                        dirs_exist_ok=True)
    # the saved snapshot a real tree keeps in raw/aiid/, here the made-up sample
    shutil.copytree(FIXTURES / "aiid", ws / "0.3" / "raw" / "aiid", ignore=skip)
    shutil.copytree(FIXTURES / "manual", ws / "writeups", ignore=skip)
    return ws


def is_workspace(path):
    """A folder this module made: named mig-testrun-*, in the temp dir, not the repo."""
    p = Path(path).resolve()
    return (p.name.startswith(PREFIX) and p.parent == Path(tempfile.gettempdir()).resolve()
            and not p.is_relative_to(REAL_TREE.parents[1]))


def remove_workspace(path):
    if path and is_workspace(path):
        shutil.rmtree(path, ignore_errors=True)


def load_instance(real_rm, ws):
    """A second, private instance of run.py, pointed at <ws>/0.3. Not put in
    sys.modules: nothing else can import it, and it is dropped with its run."""
    spec = importlib.util.spec_from_file_location(f"mari_testrun_{next(_names)}",
                                                  real_rm.__file__)
    rm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rm)
    rm.set_paths(Path(ws) / "0.3")
    guard(rm, ws)
    return rm


def guard(rm, ws):
    """Refuse unless every path of the instance is inside the scratch workspace."""
    ws = Path(ws).resolve()
    if not is_workspace(ws):
        raise RuntimeError(f"refusing to run a test in {ws}: not a scratch workspace")
    if Path(rm.TREE).resolve() == REAL_TREE:
        raise RuntimeError("refusing to run a test on the real versions/0.3/ tree")
    for name in rm.PATH_NAMES:
        p = Path(getattr(rm, name)).resolve()
        if not p.is_relative_to(ws):
            raise RuntimeError(f"refusing to run a test: {name} is {p}, outside {ws}")


# ----------------------------------------------------------------- stand-ins
#
# What /classify-incidents or a person would have written between steps. Each stand-in
# puts in place only what that work could have produced from the workspace as it now
# is: no reading for a record that is not queued, no proposal for a record that cannot
# be judged, no dossier for a record nobody proposed. So a skipped step has its real
# consequence downstream.

def _key(row):
    """(source_id, source_record_id): from record_key when the row has one."""
    if row.get("record_key"):
        sid, rid = str(row["record_key"]).split(":", 1)
        return sid, rid
    return row["source_id"], str(row["source_record_id"])


def _append_rows(rm, src, dest, keep):
    rows = rm.read_jsonl(src)
    take = [r for r in rows if keep(_key(r))]
    if take:
        rm.write_jsonl(dest, rm.read_jsonl(dest) + take)
    return take, len(rows) - len(take)


def standin_read(rm, run):
    queued = {_key(r) for r in rm.read_queue()}
    have = set(rm.load_context())
    for src in sorted((STANDINS / "read" / "context").glob("*.jsonl")):
        dest = rm.CONTEXT / src.name
        take, left = _append_rows(rm, src, dest,
                                  lambda k: k in queued and k not in have)
        rm.info(f"  test  put {len(take)} sample reading(s) in place in "
                f"{dest.relative_to(rm.ROOT)}, as /classify-incidents would have")
        for r in take:
            rm.info("          {}:{}".format(*_key(r)))
        if left:
            rm.info(f"  test  left out {left}: not queued, or already read")


def standin_judge(rm, run):
    judgeable = set(run.judgeable())
    for src in sorted((STANDINS / "judge" / "proposals").glob("*.jsonl")):
        # the skill names its files by run date: extract_gate.<YYYY-MM-DD>.jsonl
        dest = rm.PROPOSALS / f"{src.stem}.{rm.TODAY}.jsonl"
        done = {_key(r) for r in rm.read_jsonl(dest)}
        take, left = _append_rows(rm, src, dest,
                                  lambda k: k in judgeable and k not in done)
        rm.info(f"  test  put {len(take)} sample proposal(s) in place in "
                f"{dest.relative_to(rm.ROOT)}, as /classify-incidents would have")
        for r in take:
            rm.info("          {}:{}".format(*_key(r)))
        if left:
            rm.info(f"  test  left out {left}: their records cannot be judged yet")


def fill_book(rm, cfg, answers):
    """Type into a generated review sheet the way a person would: open the CSV file the
    run wrote, set the cells the answers name, save it. `answers` is a list of
    {"record_key", "set": {column: text}}, each column named as in the file
    (input_ma_decision); the sheets show a record or an incident by its MARI key.
    Returns the keys filled in."""
    path = rm.REVIEW / cfg["file"]
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        table = list(csv.reader(f))
    head = {name: i for i, name in enumerate(table[0])}
    by_pair, _ = rm.mari_index()
    by_mari = {by_pair.get(rm.split_key(a["record_key"])): a for a in answers}
    done = []
    for row in table[1:]:
        a = by_mari.get(row[head["mari_key"]])
        if a is None:
            continue
        for col, value in a["set"].items():
            if col not in head:
                raise KeyError(f"{cfg['file']} has no column {col!r}")
            row[head[col]] = value
        done.append(f"{a['record_key']} ({row[head['mari_key']]})")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(table)
    return done


def put_prose(rm, folder):
    """Fill the made dossiers' sections from the sample: the prose only. Labels and
    facts come from the ledger, so the frontmatter is left as the run wrote it."""
    put = left = 0
    # found by its record, never by its file name: the MARI key a record gets depends on
    # which records the run reached
    made = {rm.canonical_pair(rm.read_dossier(p)[0]): p
            for p in sorted(rm.INCIDENTS.glob("MARI-*.md"))}
    for src in sorted(folder.glob("*.md")):
        meta, body = rm.read_dossier(src)
        pair = rm.canonical_pair(meta)
        dest = made.get(pair) if pair is not None else None
        if dest is None:
            left += 1
            continue
        dmeta, dbody = rm.read_dossier(dest)
        if dbody == body:
            continue
        rm.write_dossier_body(dest, dmeta, body)
        put += 1
        rm.info(f"  test  wrote the sections of {dest.relative_to(rm.ROOT)} from the "
                f"sample, as a person filling in the prose would have")
    return put, left


def standin_review(rm, run):
    """A person at the review step, with the real sheets: fill sheet 1 (Gate MA, Gate H and
    duplicate_of), let the run read it (which makes the dossiers), write the prose of
    each new dossier, then decide the incidents on sheet 2, one round per run."""
    answers = json.loads((STANDINS / "review" / "decisions.json").read_text(encoding="utf-8"))
    done = fill_book(rm, rm.decide.RECORDS, answers["records"])
    rm.info(f"  test  filled in {rm.decide.RECORDS['file']} for {len(done)} record(s), as a "
            f"person would have: {', '.join(done) or 'none listed'}")
    rm.info("  test  now the run reads it (Gate MA, Gate H and duplicate_of; the dossiers of the "
            "records decided in and new are made)")
    rm.stage_review()
    for n, round_ in enumerate(answers.get("records_again") or [], 1):
        done = fill_book(rm, rm.decide.RECORDS, round_)
        rm.info(f"  test  records round {n + 1}: changed {rm.decide.RECORDS['file']} for "
                f"{len(done)} record(s), as a person deciding again would have: "
                f"{', '.join(done) or 'none listed'}")
        rm.stage_review()
    put, left = put_prose(rm, STANDINS / "review" / "incidents")
    if not put:
        rm.info("  test  no new dossier was made, so no prose was written")
    if left:
        rm.info(f"  test  left out {left} sample dossier(s): no decision made them")
    for n, round_ in enumerate(answers.get("incidents") or [], 1):
        done = fill_book(rm, rm.decide.INCIDENTS, round_)
        rm.info(f"  test  incidents round {n}: changed {rm.decide.INCIDENTS['file']} for "
                f"{len(done)} incident(s), as a person would have: "
                f"{', '.join(done) or 'none listed'}")
        rm.info("  test  now the run reads it (labels and facts into the ledger, the "
                "dossier written from it)")
        rm.stage_review()


def standin_check(rm, run):
    put, _ = put_prose(rm, STANDINS / "check" / "incidents")
    rm.stage_review()
    if not put:
        rm.info("  test  no corrected dossier applies; the dossiers were written from the "
                "ledger again and the check runs again")


STANDIN = {("read", "continue"): standin_read, ("judge", "continue"): standin_judge,
           ("review", "continue"): standin_review, ("check", "retry"): standin_check}

TEST_NOTES = {
    ("fetch", "failed"): "In this test run the first fetch fails on purpose: Try again "
                         "fetches the made-up sample, and Use the snapshot carries on with "
                         "the sample snapshot already in the workspace.",
    ("read", "waiting"): "In this test run, Continue puts the sample readings in place, as "
                         "/classify-incidents would have, and counts again; Skip leaves "
                         "the records unread.",
    ("judge", "waiting"): "In this test run, Continue puts the sample proposals in place "
                          "for the records that can be judged, as /classify-incidents "
                          "would have.",
    ("review", "waiting"): "In this test run, Continue fills in the two generated sheets "
                           "as a person would (sheet 1: one record in and new, one out, "
                           "one wrong value then decided again twice; sheet 2: a refused "
                           "row, then the labels), lets the run read them, and writes the "
                           "sample prose of each new dossier; one has no Response section, "
                           "a deliberate fault for the check to catch.",
    ("check", "failed"): "In this test run, Try again puts the corrected prose in place "
                         "(the missing section added), as a person fixing it would, and "
                         "runs the check again.",
}
# What Continue (or Try again) would put in place, under versions/0.3/testenv/standins/: the
# waiting card links it, so the sample work can be read before choosing.
TEST_PEEK = {("read", "waiting"): "read/context",
             ("judge", "waiting"): "judge/proposals",
             ("review", "waiting"): "review/incidents",
             ("check", "failed"): "check/incidents"}
# The steps that wait for work (/classify-incidents or a person) and so offer Skip.
SKIPPABLE = ("read", "judge", "review")
DEFAULT_NOTE = ("In this test run, Try again runs the step again on the scratch "
                "workspace; nothing outside it is touched.")


# ------------------------------------------------------------------- the run

def testrun_class(rm):
    """TestRun, built on the given instance's UpdateRun, so the inherited steps read
    and write that instance's paths: the workspace's."""

    class TestRun(rm.UpdateRun):
        def __init__(self, workspace, discover=False, refetch=False, manual=False,
                     wait=None, on_change=None):
            guard(rm, workspace)
            super().__init__(discover=discover, refetch=refetch, wait=wait,
                             on_change=on_change)
            self.rm = rm                    # the instance, for comparing the cases
            self.workspace = Path(workspace).resolve()
            self.options = {"discover": bool(discover), "refetch": bool(refetch),
                            "manual": bool(manual)}
            self.fetch_attempts = 0
            self.data.update(test=True, options=dict(self.options),
                             workspace=str(self.workspace), cases=cases())

        def prompt_for(self, step, outcome):
            prompt = super().prompt_for(step, outcome)
            prompt["test_note"] = TEST_NOTES.get((step["id"], outcome.state), DEFAULT_NOTE)
            peek = TEST_PEEK.get((step["id"], outcome.state))
            if peek and (STANDINS / peek).exists():
                prompt["test_peek"] = {"label": "See the sample work",
                                       "path": str((STANDINS / peek).relative_to(REAL_TREE))}
            return prompt

        def answered(self, step, action):
            fn = STANDIN.get((step["id"], action))
            if fn is not None:
                fn(rm, self)

        def save_log(self):
            """A test run keeps no log: only real runs go into the run history."""

        def step_fetch(self, step, override):
            target = rm.RAW / "aiid"
            rm.info(f"  note  test run: AIID is never contacted. The 'AIID' here is a "
                    f"sample of {sample_size()} made-up records from versions/0.3/testenv/aiid/, "
                    f"not AIID.")
            refetch = self.options["refetch"] and override != "use_snapshot"
            if override == "use_snapshot":
                rm.info("  note  using the snapshot already on disk")
            done = []
            if refetch or not (target / "incidents.jsonl").exists():
                self.fetch_attempts += 1
                if refetch and self.fetch_attempts == 1:
                    rm.info("  FAIL  fetch: test run: the first fetch fails on purpose")
                    raise rm.StepOutcome("failed", rm.FETCH_FAILED,
                                         actions=("retry", "use_snapshot"))
                put_sample(rm, target)
                done.append("aiid")
                rm.info("  ok    aiid: fetched")
            else:
                n = rm.aiid_snapshot()["records"]
                rm.info(f"  skip  aiid: snapshot present ({n} records); "
                        f"--refetch to fetch again")
            self.count(step, "Fetched now", len(done))
            self.count(step, "AIID records in the snapshot",
                       rm.aiid_snapshot()["records"])

        def step_manual(self, step, _o):
            if not self.options["manual"]:
                rm.info("  skip  manual: not asked for; the sample write-up is left out")
                raise rm.StepOutcome("skipped")
            rm.info("  note  test run: the write-up is a made-up sample from "
                    "versions/0.3/testenv/manual/")
            files, incidents = rm.ingest_manual(self.workspace / "writeups")
            self.count(step, "Files", files)
            self.count(step, "Incidents", incidents)

    return TestRun


def put_sample(rm, target):
    """Write the sample where the real fetch writes AIID, in the same format."""
    target.mkdir(parents=True, exist_ok=True)
    for name in ("incidents", "classifications"):
        shutil.copyfile(FIXTURES / "aiid" / f"{name}.jsonl", target / f"{name}.jsonl")
        n = len(rm.read_jsonl(target / f"{name}.jsonl"))
        rm.info(f"  ok    aiid/{name}: {n} records")
    (target / "FETCHED.md").write_text(
        f"# AIID snapshot\n\nFetched {rm.TODAY} by the test run: a sample of made-up "
        f"records from versions/0.3/testenv/aiid/, not AIID.\n", encoding="utf-8")


def start(real_rm, discover=False, refetch=False, manual=False, wait=None,
          on_change=None):
    """A new workspace, a new instance pointed at it, and a TestRun on that instance.
    Returns (run, workspace). The caller runs it and removes the workspace later."""
    ws = make_workspace()
    try:
        rm = load_instance(real_rm, ws)
        run = testrun_class(rm)(ws, discover=discover, refetch=refetch, manual=manual,
                                wait=wait, on_change=on_change)
    except BaseException:
        remove_workspace(ws)
        raise
    return run, ws


# ----------------------------------------------------------------------- cli

def cli(real_rm, discover=False, refetch=False, manual=False, skip=()):
    """Run a whole test run without a person: every prompt gets its first action
    (continue, retry), or `skip` at the steps named. 0 only if the run ends done."""
    ok, why = available()
    if not ok:
        print(f"error: {why}", file=sys.stderr)
        return 2
    ids = [sid for sid, _t, _n in real_rm.STEPS]
    bad = [s for s in skip if s not in ids]
    if bad:
        print(f"error: --skip {' '.join(bad)}: no such step; the steps are "
              f"{', '.join(ids)}", file=sys.stderr)
        return 2
    never = [s for s in skip if s not in SKIPPABLE]
    if never:
        print(f"error: --skip {' '.join(never)}: that step never waits, so it cannot be "
              f"skipped; the steps that wait are {', '.join(SKIPPABLE)}", file=sys.stderr)
        return 2
    answers = {}

    def wait(run, step):
        prompt = step["prompt"] or {}
        actions = [a["id"] for a in prompt.get("actions") or []]
        answers[step["id"]] = answers.get(step["id"], 0) + 1
        if answers[step["id"]] > 3:          # a stand-in that does not settle it
            action = "cancel"
        elif step["id"] in skip and "skip" in actions:
            action = "skip"
        else:
            action = actions[0] if actions else "cancel"
        print(f"  wait  {prompt.get('text', '')}", file=sys.stderr)
        print(f"  test  {prompt.get('test_note', '')}", file=sys.stderr)
        print(f"  ->    {action}", file=sys.stderr)
        return action

    run, ws = start(real_rm, discover=discover, refetch=refetch, manual=manual,
                    wait=wait)
    opts = [o for o, on in (("--discover", discover), ("--refetch", refetch),
                            ("--manual", manual)) if on]
    opts += [f"--skip {s}" for s in skip]
    print(f"testrun {' '.join(opts)}".rstrip() + f": made-up incidents in {ws}",
          file=sys.stderr)
    state = run.run()
    snap = run.snapshot()
    print("", file=sys.stderr)
    print("steps:", file=sys.stderr)
    for s in snap["steps"]:
        counts = ", ".join(f"{label} {n}" for label, n in s["counts"])
        print(f"  {s['id']:10s} {s['state']:11s} {counts}", file=sys.stderr)
    wrong = []
    if state == "done" and skip:
        print("cases: not compared, since a skipped step changes where they end",
              file=sys.stderr)
    elif state == "done":
        wrong = compare_cases(run.rm, manual)
        print(f"cases: {'all as expected' if not wrong else f'{len(wrong)} not as expected'}",
              file=sys.stderr)
        for w in wrong:
            print(f"  FAIL  {w}", file=sys.stderr)
    print(f"{state}.", file=sys.stderr)
    print(f"workspace: {ws}", file=sys.stderr)
    return 0 if state == "done" and not wrong else 1


def compare_cases(rm, manual):
    """Where each case ended, against `expect` in cases.json: its ledger stage, and the
    checked_against of its dossier. Returns what differs, one line each."""
    rows = rm.ledger.read(rm.LEDGER)
    wrong = []
    for case in cases():
        if case.get("manual") and not manual:
            continue
        ref, expect = case["ref"], case.get("expect") or {}
        row = rows.get(ref)
        if row is None:
            wrong.append(f"{ref}: not in the ledger")
            continue
        if "stage" in expect and row["stage"] != expect["stage"]:
            wrong.append(f"{ref}: stage {row['stage']!r}, expected {expect['stage']!r}")
        if "checked_against" in expect:
            path = rm.INCIDENTS / f"{row['incident_key']}.md"
            got = (rm.read_dossier(path)[0].get("checked_against")
                   if row["incident_key"] and path.exists() else None)
            if got != expect["checked_against"]:
                wrong.append(f"{ref}: checked_against {got!r}, expected "
                             f"{expect['checked_against']!r}")
    return wrong
