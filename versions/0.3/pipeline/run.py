#!/usr/bin/env python3
"""The input-layer update routine.

Stages, in the order an update runs them:

    sources    load the source registry
    discover   read the sites of the discovery sources for incidents AIID does not have
               (discover.py), and write a work order for each source a script cannot read
    fetch      pull the baseline source into versions/0.3/raw/<source>/, verbatim
    manual     copy hand-written incident write-ups into versions/0.3/raw/manual/
    normalise  raw -> versions/0.3/records/<source>.jsonl, append-only, content-hashed
    prefilter  screen records into a candidate queue, recall first
    read       (claude code skill /classify-incidents, step 0: the readings)
    readiness  say, per record, whether enough has been read to classify it
    judge      (claude code skill /classify-incidents; see versions/0.3/docs/classifiers.md)
    derive     the labels, by rule (derive.py), from the newest extract_gate proposal
               of each record -> versions/0.3/ledger/ledger.csv
    review     two spreadsheets in versions/0.3/review/: a person decides each record's scope
               and duplicate_of on sheet 1, and each incident's labels and facts on
               sheet 2; this step reads the filled sheets, logs the decisions, makes
               the dossiers, writes their frontmatter from the ledger, and writes fresh
               sheets (`review` alone does the same). An update waits on sheet 1 only:
               open labels on sheet 2 are counted, not waited for. `promote` still
               makes one dossier by hand; `instances-due` lists the records a person
               put in scope with no risk-instance proposal
    check      validate the layer; exits non-zero on any problem
    index      regenerate versions/0.3/out/incident_index.csv and versions/0.3/state/pipeline.json
    viz        render the pipeline flowchart, versions/0.3/out/pipeline_flow.html

    report     the published report, versions/0.3/out/index_report.html, built from what
               the last `index` wrote. Not part of `update`: run it on its own

    update [--discover] [--manual DIR] [--refetch] [--token-file F]
    serve  [--port 8765]     the front end on http://127.0.0.1:<port>/
    testrun [--refetch] [--manual] [--discover] [--skip STEP ...]
                             the same steps on made-up incidents in a scratch folder
                             (see versions/0.3/testenv/README.md); never touches the real tree
    merge GONE KEPT --reason WHY
                             two incidents turn out to be one event: the first one's
                             sources and decisions move to the second
    runs [RUN]               the retained logs of real runs, newest first; with RUN, its trace:
                             how the map's numbers changed, step by step

`update` runs them all, step by step. A step that needs a person (a skill run, a
review) is reported with what is needed, and the run goes on; `serve` runs the same
steps and waits for the person instead. Each stage is also runnable alone.

AIID is the baseline source: the snapshot in versions/0.3/raw/aiid/ is reused unless
--refetch. Everything else is a discovery source, searched for what AIID does not
carry, or a write-up the curator adds by hand with --manual.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import inspect
import itertools
import json
import os
import re
import shutil
import sys
import threading
import traceback
from datetime import date, datetime
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("this pipeline needs PyYAML: pip install -r requirements.txt")

# The labelling rules live in one file beside this one, derive.py, and nowhere else.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import derive as rules  # noqa: E402
# The ledger, one row per record, holds every step's output: ledger.py.
import ledger  # noqa: E402
# The two review sheets and their logs: decide.py. It works on this module instance.
import decide  # noqa: E402


class _Here:
    """This module instance, as decide.py sees it: every name looked up in this
    instance's globals, so a test instance pointed elsewhere by set_paths is seen as it
    is now. (A test instance is not in sys.modules, so it cannot be named there.)"""
    def __getattr__(self, name):
        try:
            return globals()[name]
        except KeyError:
            raise AttributeError(name) from None


THIS = _Here()

# Every path the stages read or write. They live in module globals, set in one place.
# The test run (testenv.py) loads a second instance of this module and points that
# one at a scratch workspace; this instance is set once, here, and never re-pointed.
PATH_NAMES = ("TREE", "ROOT", "REGISTRY", "MARI_KEYS", "TAXONOMY", "RAW", "RECORDS",
              "INCIDENTS", "PROPOSALS", "CONTEXT", "STATE", "OUT", "RUN_FILE", "RUNS",
              "REVIEW", "LEDGER", "TAXONOMY_DOC")


def set_paths(tree_dir, root_dir=None):
    """TREE is the build tree (versions/0.3/); ROOT the repository, two levels up, which
    holds the project docs and the GitHub Pages copy of the report. The test run passes
    its workspace's tree alone, and its ROOT is the workspace."""
    global TREE, ROOT, REGISTRY, MARI_KEYS, TAXONOMY, RAW, RECORDS, INCIDENTS, PROPOSALS, \
        CONTEXT, STATE, OUT, RUN_FILE, RUNS, REVIEW, LEDGER, TAXONOMY_DOC
    TREE = Path(tree_dir).resolve()
    ROOT = Path(root_dir).resolve() if root_dir else TREE.parent
    REGISTRY = TREE / "registry" / "sources.csv"
    MARI_KEYS = TREE / "registry" / "mari_keys.csv"   # our key, MARI-nnnn, per record
    TAXONOMY = TREE / "taxonomy"
    RAW = TREE / "raw"
    RECORDS = TREE / "records"
    INCIDENTS = TREE / "incidents"
    PROPOSALS = TREE / "proposals"
    CONTEXT = TREE / "context"
    STATE = TREE / "state"
    OUT = TREE / "out"
    RUN_FILE = STATE / "run.json"
    RUNS = STATE / "runs"           # one retained log per run: <run id>.json
    REVIEW = TREE / "review"         # the two sheets a person fills in, and their logs
    LEDGER = TREE / "ledger" / "ledger.csv"   # one row per record: every step's output
    TAXONOMY_DOC = TREE / "docs" / "taxonomy.md"   # every code, made from TAXONOMY


set_paths(Path(__file__).resolve().parents[1], Path(__file__).resolve().parents[3])

TODAY = date.today().isoformat()

EVIDENCE_TYPES = ["real_world", "synthetic", "lab", "theoretical"]
INTERACTION_KINDS = ["communication", "one-acting-on-another", "orchestration",
                     "shared-environment", "none", "unclear"]
# checked_against: what a person checked the dossier against, deepest first. The words of
# READ_DEPTH, but a different reading: READ_DEPTH is the pipeline's, before scope is
# decided; this is the review's, of the incident's primary source (since 2026-12-02;
# it replaces verified / partially_verified / unverified). check_note says in one
# sentence what was read and what the source does not confirm.
CHECKED_AGAINST = ["primary_full", "primary_partial", "secondary_only", "not_checked"]
# attack_kind: whether an adversary used the agents, and to what end
# (taxonomy/attack_kinds.csv)
ATTACK_KINDS = ["cyberattack", "social_engineering", "none", "unclear"]
# primary_source_kind: what kind of source the incident rests on, its best one that a person
# checked (taxonomy/source_kinds.csv). A description, not a score: scoring is parked.
SOURCE_KINDS = ["peer_reviewed", "preprint", "official_report", "operator_report",
                "investigation", "vendor_report", "researcher_disclosure", "press_release",
                "news", "none"]
# external_record_check: does the external record (AIID, the registry) agree with the
# primary source (taxonomy/external_record_checks.csv). Blank is not_checked.
RECORD_CHECKS = ["matches", "departs", "not_checked"]
# actor_count may be a lower bound, `n+` (at least n agents), when the source gives none
ACTOR_AT_LEAST = re.compile(r"^[1-9]\d*\+$")
DATE_PRECISION = ["day", "month", "year"]

SECTIONS = ["Context", "What happened", "Mechanism", "Agents and interaction",
            "Response", "Verification notes", "Sources"]
# the last section, made when it is first needed: notes and scope bases no longer in force,
# word for word. ## Verification notes says only what holds now.
HISTORY = "Notes history"
# a dossier quotes its source: a block quote, or a quoted passage of a few words
# (check warns where none is found; OPEN.md 78, 2026-12-16)
QUOTED = re.compile(r'^> \S|“[^”\n]{12,}”|"[^"\n]{12,}"', re.M)

REQUIRED_KEYS = [
    "mari_key", "source_key", "title", "canonical_source", "sources", "occurrence_date",
    "occurrence_date_precision", "first_seen", "last_verified", "systems",
    "actor_count", "interaction_kind", "evidence_type", "multi_agent",
    "multi_agent_basis", "multi_agent_label_source", "ma_basis", "harm", "outcome",
    "external_labels",
    "failure_mode", "failure_mode_source", "instances", "instances_presumed",
    "checked_against",
]

# The multi-agent-attack presumption carries to the instance layer: an attack whose
# source does not say what multiplicity contributed is presumed to show both of
# these until the source settles it. See versions/0.3/docs/definitions.md.
PRESUMABLE_INSTANCES = {"I28", "I29"}

# The keyword net, lifted verbatim from notebooks/explore_aiid.ipynb section 8
# so the regex has exactly one home. Recall first: this is a net, not a
# classifier, and every hit still needs verifying against the primary source.
KEYWORD_TERMS = [
    r"multi-?agent",
    r"agent[- ]to[- ]agent",
    r"\bagents\b",
    r"collusion|collude|colluding",
    r"coordinat(?:e|ion|ing)",
    r"negotiat(?:e|ion|ing)",
    r"bot[- ]to[- ]bot",
    r"swarm",
    r"prompt injection",
    r"trading algorithm|algorithmic trading|flash crash",
    r"price[- ]fixing|pricing algorithm",
]
KEYWORD_RE = [(t, re.compile(t, re.I)) for t in KEYWORD_TERMS]

# Every AIID record dated on or after this day is queued unless an outside rater has
# already answered "not multi-agent" on it (outside_says_no). AIID's own multi-agent
# label (CSETv1) stops in 2024, so from here on almost every record is unlabelled and
# read by us. An outside "yes" flags a record; it never puts it in scope.
RECENT_FROM = "2024-01-01"

MA_FIELD = "Multiple AI Interaction"
MA_POSITIVE = {"yes", "maybe"}
# The source whose taxonomies carry MA_FIELD.
MA_SOURCE = "aiid"

# Why a queued record is in the queue: one of these, in this order of precedence.
BASIS_RECENT = "recent"
BASIS_FROZEN = "frozen"
BASIS_MANUAL = "manual"
BASIS_FOUND = "found"
BASES = [BASIS_RECENT, BASIS_FROZEN, BASIS_MANUAL, BASIS_FOUND]
# The adapter of a source whose site discover.py reads
SITE = "site"
# The status of a source switched off: nothing is collected from it, by script or by hand
OFF = "off"


# The context layer: what a source says, read for the facts the gates need.
# See versions/0.3/docs/context_layer.md. A fact is `stated`, `not_stated` (the source was
# read and is silent - a finding), `not_applicable`, or `unread` (nobody looked).
CONTEXT_FACTS = ["agents", "interaction", "multiplicity", "setting",
                 "cooperation", "objectives", "mechanism", "harm"]
# Facts added after readings were made: a context row written before one has no entry for
# it, and the fact reads as unread. harm since enrich_context v3 (0.2.5), read only for
# records whose Gate MA is not no (docs/context_layer.md, The harm fact).
LATER_FACTS = ("harm",)
FACT_STATUS = ["stated", "not_stated", "not_applicable", "unread"]
AGENT_COUNTS = ["none", "one", "several", "unknown"]
# Worst to best. `record` is the source record's own text; `secondary` is an
# aggregator's page read in full with the source it cites unread; `curator` is a
# write-up the curator added by hand and vouches for (manual records only).
READ_DEPTH = ["unreadable", "record", "secondary", "curator", "primary_partial",
              "primary_full"]
# scope is Gate MA; gate_h since 0.2.5
DECISIONS = ["scope", "gate_h", "evidence_type", "failure_mode", "instances"]
READY_LEVELS = ["ready", "provisional", "not_ready", "not_needed"]

# Why a queued record is flagged as a likely multi-agent case: an outside label calls
# it multi-agent (`label`), or a keyword matches (`keyword`). A flagged record may not
# be dismissed as single-agent on its record text alone.
FLAGS = ["label", "keyword"]

# Hand-written incident write-ups (update --manual DIR).
MANUAL = "manual"
MANUAL_SUFFIXES = {".txt", ".md"}

# --------------------------------------------------------------------- utils

def die(msg):
    sys.exit(f"error: {msg}")


# A step of an update run collects what its stages say. The sink is per thread, so
# the server's request threads never write into a run's log.
_LOCAL = threading.local()


def info(msg):
    sink = getattr(_LOCAL, "sink", None)
    if sink is not None:
        for line in str(msg).splitlines() or [""]:
            sink.append(line)
    print(msg, file=sys.stderr)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def registry():
    if not REGISTRY.exists():
        die(f"no source registry at {REGISTRY}")
    return {r["source_id"]: r for r in read_csv(REGISTRY)}


def content_hash(obj):
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(blob).hexdigest()[:32]


# A record's identity is the pair (source_id, source_record_id). Every file row carries
# it twice: as the two fields, and as one string, `record_key`, "<source_id>:<record_id>"
# (e.g. "aiid:1604"). It is the same string `promote` takes. Inside run.py dicts are
# keyed on the pair; every row written to a file carries the string.

def record_key(source_id, source_record_id):
    return f"{source_id}:{source_record_id}"


def split_key(key):
    """'aiid:1604' -> ('aiid', '1604'). The record id may itself hold a colon."""
    if ":" not in str(key):
        die(f"a record key is <source_id>:<record_id>, got {key!r}")
    sid, rid = str(key).split(":", 1)
    return sid, rid


def row_pair(row):
    """(source_id, source_record_id) of a file row: from `record_key` when the row has
    one, else from the two fields (rows written before the key existed, or by a skill
    that does not write it)."""
    if row.get("record_key"):
        return split_key(row["record_key"])
    return row["source_id"], str(row["source_record_id"])


# The fields a record's content_hash covers: its substance, nothing about when or how it
# was fetched. A label's `fetched_at` is stored but never hashed, so a re-fetch on a new
# date with nothing changed appends nothing.
HASHED_FIELDS = {"title": "", "text": "", "date": "", "url": "",
                 "external_labels": [], "meta": {}}


def record_hash(row):
    body = {k: row.get(k, default) for k, default in HASHED_FIELDS.items()}
    body["external_labels"] = [{k: v for k, v in label.items() if k != "fetched_at"}
                               for label in body["external_labels"] or []]
    return content_hash(body)


def make_record(source_id, source_record_id, fetched_at, body, raw_ref):
    """One record row. `raw_ref` says where in raw/ it came from; it is not hashed.

    raw_ref = {"path": the raw file, repo-relative; "id_field": the source's own id
               field in that file; "id": its value; "fetched_at": the fetch date}
    """
    rid = str(source_record_id)
    return {"source_id": source_id, "source_record_id": rid,
            "record_key": record_key(source_id, rid),
            "fetched_at": fetched_at, "raw_ref": raw_ref,
            "content_hash": record_hash(body), **body}


def repo_path(path):
    """A path as the repository names it: relative to the repo root when inside it."""
    p = Path(path).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def read_jsonl(path):
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                die(f"{path}:{n}: {e}")
    return rows


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def latest_records(source_id=None):
    """Newest version of every record, keyed (source_id, source_record_id)."""
    out = {}
    paths = sorted(RECORDS.glob("*.jsonl")) if source_id is None \
        else [RECORDS / f"{source_id}.jsonl"]
    for path in paths:
        for row in read_jsonl(path):
            out[row_pair(row)] = row
    return out


def parse_iso(value):
    """Accept YYYY, YYYY-MM or YYYY-MM-DD, zero-padded. Return (ok, precision)."""
    text = str(value)
    # strptime alone would take 2026-6-5, which is not ISO
    if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", text):
        return False, None
    for fmt, precision in (("%Y-%m-%d", "day"), ("%Y-%m", "month"), ("%Y", "year")):
        try:
            datetime.strptime(text, fmt)
            return True, precision
        except ValueError:
            continue
    return False, None


# ----------------------------------------------------------------- MARI keys
#
# Two keys name an incident. `source_key` is the key its source uses (AIID's incident
# number, AI Village's AIV-02), blank when the source has none (a hand-added record).
# `mari_key`, MARI-nnnn, is ours: given once to every record that reaches the decide-scope
# sheet, never changed and never given again. versions/0.3/registry/mari_keys.csv holds one row per
# key: the record it was given to. A dossier carries the key of its canonical record. A
# record a dossier also cites is shown under the dossier's key; a key it had before is
# retired, kept in the registry so old log rows still resolve, and never reused.
# Internally the pipeline still joins its own files on record_key, the source pair.

MARI_COLS = ["mari_key", "source_id", "source_record_id", "assigned_on", "basis"]
MARI_PATTERN = r"MARI-\d{4}"


def source_key(source_id, source_record_id):
    """The key the source itself uses for the record; blank for a hand-added record,
    whose id is our own slug."""
    return "" if source_id == MANUAL else str(source_record_id)


def read_mari_registry():
    return read_csv(MARI_KEYS) if MARI_KEYS.exists() else []


def canonical_pair(meta):
    """The source pair a dossier's mari_key belongs to: its first source of the canonical
    source."""
    refs = [(s.get("source_id"), str(s.get("record_id"))) for s in meta.get("sources") or []]
    return next((r for r in refs if r[0] == meta.get("canonical_source")),
                refs[0] if refs else None)


def mari_index():
    """{pair: mari_key} for every record that has a key, and {mari_key: pair} for every key
    ever given (a dossier's key -> its canonical pair). A record a dossier cites shows
    under the dossier's key."""
    by_pair, by_key = {}, {}
    for r in read_mari_registry():
        pair = (r["source_id"], str(r["source_record_id"]))
        by_pair.setdefault(pair, r["mari_key"])
        by_key[r["mari_key"]] = pair
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        key = meta.get("mari_key") or path.stem
        for s in meta.get("sources") or []:
            by_pair[(s.get("source_id"), str(s.get("record_id")))] = key
        pair = canonical_pair(meta)
        if pair and key not in by_key:
            by_key[key] = pair
    return by_pair, by_key


def mari_key_of(pair, index=None):
    by_pair, _ = index or mari_index()
    return by_pair.get(tuple(pair), "")


def next_mari_number(index=None):
    by_pair, by_key = index or mari_index()
    used = [int(k.rsplit("-", 1)[1]) for k in list(by_key) + list(by_pair.values())
            if re.fullmatch(MARI_PATTERN, k or "")]
    return max(used, default=0) + 1


def assign_mari_keys(pairs, basis="decide scope"):
    """Give a MARI key to each pair that has none, in record order, and append them to the
    registry. Returns {pair: new key}."""
    index = mari_index()
    by_pair, _ = index
    todo = sorted({tuple(p) for p in pairs if tuple(p) not in by_pair},
                  key=lambda p: natural(record_key(*p)))
    if not todo:
        return {}
    n = next_mari_number(index)
    new = {}
    MARI_KEYS.parent.mkdir(parents=True, exist_ok=True)
    fresh = not MARI_KEYS.exists()
    with open(MARI_KEYS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MARI_COLS, lineterminator="\n")
        if fresh:
            w.writeheader()
        for pair in todo:
            key = f"MARI-{n:04d}"
            n += 1
            new[pair] = key
            w.writerow({"mari_key": key, "source_id": pair[0], "source_record_id": pair[1],
                        "assigned_on": TODAY, "basis": basis})
    return new


def keyed_pair(fields, by_key):
    """The record a row names by mari_key, source_id and source_key: by the source's own
    key when there is one (a record a dossier also cites shows under the dossier's key,
    so the key alone would name the dossier's canonical record), else by the MARI key
    (a hand-added record has no source key). None when neither resolves."""
    sid, skey = fields.get("source_id", ""), fields.get("source_key", "")
    if sid and skey:
        return (sid, str(skey))
    return by_key.get(fields.get("mari_key", ""))


def key_fields(pair, index=None):
    """The three columns a person sees for a record: mari_key, source_id, source_key."""
    return {"mari_key": mari_key_of(pair, index), "source_id": pair[0],
            "source_key": source_key(*pair)}


def check_mari_registry(problems):
    """Every key once, of the MARI pattern, given to one record that exists; every record
    one key at most; every dossier's key in the registry, given to one of the records the
    dossier cites (its canonical record when it was made; a source linked later may
    become canonical without changing the key)."""
    rel = MARI_KEYS.relative_to(ROOT) if MARI_KEYS.is_relative_to(ROOT) else MARI_KEYS
    if not MARI_KEYS.exists():
        if all_dossiers():
            problems.append(f"{rel}: missing; every dossier's mari_key must be in it")
        return
    with open(MARI_KEYS, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f), [])
    if header != MARI_COLS:
        problems.append(f"{rel}: the header is {header}, it must be {MARI_COLS}")
        return
    records = latest_records()
    keys, pairs = {}, {}
    for n, r in enumerate(read_csv(MARI_KEYS), 2):
        pair = (r["source_id"], str(r["source_record_id"]))
        if not re.fullmatch(MARI_PATTERN, r["mari_key"]):
            problems.append(f"{rel}:{n}: {r['mari_key']!r} is not MARI-nnnn")
        if r["mari_key"] in keys:
            problems.append(f"{rel}:{n}: {r['mari_key']} is given twice")
        if pair in pairs:
            problems.append(f"{rel}:{n}: {record_key(*pair)} already has "
                            f"{pairs[pair]}; a record has one key")
        if pair not in records:
            problems.append(f"{rel}:{n}: {record_key(*pair)} is no record")
        if not parse_iso(r["assigned_on"])[0]:
            problems.append(f"{rel}:{n}: assigned_on {r['assigned_on']!r} is not a date")
        keys[r["mari_key"]] = pair
        pairs.setdefault(pair, r["mari_key"])
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        key = meta.get("mari_key")
        cited = {(s.get("source_id"), str(s.get("record_id")))
                 for s in meta.get("sources") or []}
        if key not in keys:
            problems.append(f"{path.relative_to(ROOT)}: mari_key {key!r} is not in {rel}")
        elif keys[key] not in cited:
            problems.append(f"{path.relative_to(ROOT)}: mari_key {key} was given to "
                            f"{record_key(*keys[key])}, which the dossier does not cite")


# ----------------------------------------------------------------- dossiers

def dossier_path(doc_id):
    return INCIDENTS / f"{doc_id}.md"


def read_dossier(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        die(f"{path}: no YAML frontmatter")
    _, fm, body = text.split("---\n", 2)
    try:
        # the C parser where PyYAML has it: the same safe loading, several times faster
        meta = yaml.load(fm, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
    except yaml.YAMLError as e:
        die(f"{path}: frontmatter is not valid YAML: {e}")
    return meta, body


def frontmatter_text(meta):
    ordered = {k: meta[k] for k in REQUIRED_KEYS if k in meta}
    ordered.update({k: v for k, v in meta.items() if k not in ordered})
    fm = yaml.safe_dump(ordered, sort_keys=False, allow_unicode=True,
                        default_flow_style=False, width=88)
    return f"---\n{fm}---\n"


def write_dossier(path, meta, sections):
    parts = [frontmatter_text(meta)]
    for name in SECTIONS:
        parts.append(f"\n## {name}\n\n{sections.get(name, '').rstrip()}\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(parts), encoding="utf-8")


def write_dossier_body(path, meta, body):
    """Write the frontmatter again and keep the body exactly as it is."""
    path.write_text(frontmatter_text(meta) + body, encoding="utf-8")


def all_dossiers():
    return sorted(INCIDENTS.glob("*.md")) if INCIDENTS.exists() else []


# -------------------------------------------------------------------- fetch

def stage_fetch(source_ids, force=False, token_file=None):
    """Fetch what a script can fetch. Sources a person must visit are discover's
    business: `run.py discover` writes their work orders, fetch does not."""
    reg = registry()
    done, skipped = [], []
    for sid in source_ids:
        row = reg.get(sid)
        if row is None:
            die(f"unknown source_id {sid!r}; it must be a row in {REGISTRY}")
        method, adapter = row["access_method"], row["adapter"]
        target = RAW / sid
        if method == "read_only":
            skipped.append(f"{sid}: reference source, nothing to fetch")
            continue
        if adapter == MANUAL:
            skipped.append(f"{sid}: added by hand with `update --manual DIR`")
            continue
        if method == "graphql" and adapter == "aiid":
            if target.exists() and not force:
                n = len(read_jsonl(target / "incidents.jsonl"))
                skipped.append(f"{sid}: snapshot present ({n} records); "
                               f"--refetch to fetch again")
                continue
            fetch_aiid(target, token_file)
            done.append(sid)
        else:
            skipped.append(f"{sid}: `run.py discover` reads it or writes its work order")
    for line in skipped:
        info(f"  skip  {line}")
    for line in done:
        info(f"  ok    {line}: fetched")
    return done


def work_order(row):
    """A source a script cannot reach is a stage, not a gap: say what to do."""
    return (
        f"## {row['name']} (`{row['source_id']}`)\n\n"
        f"- URL: {row['url']}\n"
        f"- Access: {row['access_method']} — a script cannot reach this.\n"
        f"- Last fetched: {row['last_fetched'] or 'never'}\n"
        f"- Reuse: {row['reuse_status']}\n"
        f"- Multi-agent label: {row['external_ma_label']}"
        f"{' at ' + row['external_ma_field'] if row['external_ma_field'] else ''}\n"
        f"- Caveat: {row['caveat']}\n\n"
        f"**To do:** open the URL, find incidents involving two or more AI agents that are "
        f"not already in `versions/0.3/records/`, and save what you find to "
        f"`versions/0.3/raw/{row['source_id']}/` as JSON lines with at least "
        f"`source_record_id`, `title`, `text`, `date` and `url`. Then run "
        f"`python versions/0.3/pipeline/run.py normalise {row['source_id']}`.\n"
    )


def fetch_aiid(target, token_file):
    """Delegate to fetch_aiid.py, imported as a library and never modified."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import fetch_aiid as fa
    except ImportError as e:
        die(f"cannot import fetch_aiid.py: {e}")
    target.mkdir(parents=True, exist_ok=True)
    token, _where = fa.resolve_token(token_file)
    client = fa.Client(token)
    schema = fa.Schema(client.query(fa.INTROSPECT))
    for collection, depth, exclude, sort in (
            ("incidents", 0, [], "incident_id"),
            ("classifications", 1, ["reports"], "_id")):
        builder = fa.SelectionBuilder(schema, depth=depth, exclude=exclude)
        selection = builder.build(schema.root_type(collection))
        rows = fa.fetch_all(client, collection, selection, 100, sort)
        fa.write_outputs(rows, str(target), collection)
        info(f"  ok    aiid/{collection}: {len(rows)} records")
    (target / "FETCHED.md").write_text(
        f"# AIID snapshot\n\nFetched {TODAY} by `versions/0.3/pipeline/run.py fetch aiid`.\n",
        encoding="utf-8")


# ---------------------------------------------------------------- normalise

def stage_normalise(source_ids):
    total = 0
    for sid in source_ids:
        if sid == "aiid":
            new = normalise_aiid()
        elif sid == MANUAL:
            new = normalise_manual()
        else:
            new = normalise_generic(sid)
        if new is not None:
            total += new
    ledger_load()
    return total


# ------------------------------------------------------------------- ledger
#
# Each step writes its own columns of ledger/ledger.csv (ledger.py). The readers below
# give the rest of the pipeline the rows it used to read from the queue and verdicts
# files (until 0.2), rebuilt from the ledger.

def ledger_load(backfill=False):
    """The load columns, for every record's newest version. A record's `loaded_on` is
    set the first time it reaches the ledger and never changed. `backfill` (the one-off
    migration only) sets a missing one from the record's fetch date instead of today."""
    old = ledger.read(LEDGER)
    updates = {}
    # the first fetch of a record, over all its versions, for the backfill
    first_fetch = {}
    if backfill:
        for path in sorted(RECORDS.glob("*.jsonl")):
            for row in read_jsonl(path):
                at, pair = row.get("fetched_at", ""), row_pair(row)
                if at and (pair not in first_fetch or at < first_fetch[pair]):
                    first_fetch[pair] = at
    records = latest_records()
    for (sid, rid), rec in records.items():
        key = record_key(sid, rid)
        first = (old.get(key) or {}).get("loaded_on") \
            or (first_fetch.get((sid, rid), "") if backfill else TODAY)
        updates[key] = {
            "record_key": key, "source_id": sid, "source_key": source_key(sid, rid),
            "title": rec.get("title", ""), "date": rec.get("date", ""),
            "url": rec.get("url", ""), "loaded_on": first,
            "content_hash": rec.get("content_hash", ""),
            "external_ma_label": [label_text(l) for l in rec.get("external_labels") or []
                                  if l.get("field") == MA_FIELD]}
    # a row whose record is gone from records/ keeps the day it was first loaded, so
    # the record keeps it if it comes back (check reports the row meanwhile)
    for key, r in old.items():
        if key not in updates and r["loaded_on"]:
            updates[key] = {"record_key": key, "loaded_on": r["loaded_on"]}
    ledger.write(LEDGER, "load", updates)
    info(f"  ok    ledger: {len(records)} records -> {LEDGER.relative_to(ROOT)}")
    return len(records)


def prefilter_columns(q):
    """A queue row as the ledger's prefilter columns."""
    return {"queued": True, "queue_basis": q.get("basis", ""), "flags": q.get("flags", ""),
            "keyword_terms": q.get("keyword_terms", ""),
            "label_values": q.get("label_values", "")}


def read_queue():
    """The queued records, as the queue rows the prefilter makes: in (source_id,
    source_record_id) order, with the record's date, title and url."""
    rows = []
    for key, r in ledger.read(LEDGER).items():
        if r["queued"] != "true":
            continue
        sid, rid = split_key(key)
        rows.append({"source_id": sid, "source_record_id": rid, "record_key": key,
                     "date": r["date"], "title": r["title"], "basis": r["queue_basis"],
                     "flags": r["flags"], "label_values": r["label_values"],
                     "keyword_terms": r["keyword_terms"], "url": r["url"]})
    rows.sort(key=lambda q: (q["source_id"], q["source_record_id"]))
    return rows


def best_read_url(ctx):
    """The address read at the deepest depth: where the reading's quotes come from."""
    reads = [r for r in (ctx or {}).get("read") or [] if r.get("depth") in READ_DEPTH]
    if not reads:
        return ""
    return max(reads, key=lambda r: READ_DEPTH.index(r["depth"])).get("url", "")


def reading_columns(pair, ctx):
    """A context row as the ledger's reading columns: depth, count, each fact's status,
    each fact's quote and the address it was read at (OPEN.md 78, 2026-12-16: the quote a
    decision rests on is kept in the ledger, not only in context/)."""
    facts = ctx.get("facts") or {}
    return {"read_depth": best_depth(ctx), "read_agent_count": ctx.get("agent_count", ""),
            **{ledger.READ_STATUS[f]: (facts.get(f) or {}).get("status", "unread")
               for f in CONTEXT_FACTS},
            **{col: (facts.get(f) or {}).get("quote") or ""
               for f, col in ledger.READ_QUOTE.items()},
            "read_url": best_read_url(ctx),
            "read_ref": f"context/{pair[0]}.jsonl"}


def derive_columns(gate, v, gate_ref=""):
    """One record's extract_gate answers and the verdict the rules derived from them, as
    the ledger's derive columns."""
    labels = rules.labels_of(v)
    return {
        "gate_prompt": v.get("prompt", ""), "gate_run_date": v.get("run_date", ""),
        **{ledger.GATE[f]: gate.get(f) for f in ledger.GATE_FIELDS}, "gate_ref": gate_ref,
        "rules_version": v.get("rules_version", ""),
        "rules_is_attack": bool(gate) and rules.is_security(gate),
        "rules_presumption_fires": bool(gate) and rules.presumption_fires(gate),
        "rules_counterfactual": labels.get("counterfactual_resolved"),
        "rules_by_presumption": bool(v.get("by_presumption")),
        "rules_status": v.get("status", ""),
        "rules_why_a_person": v.get("review_why") or [],
        "rules_gate_ma": v.get("gate_ma", ""), "rules_ma_basis": v.get("ma_basis"),
        "rules_gate_h": v.get("gate_h", ""), "rules_gate_h_basis": v.get("gate_h_basis"),
        "rules_outcome": v.get("outcome", ""),
        "rules_evidence_type": labels.get("evidence_type"),
        "rules_failure_mode": labels.get("failure_mode"),
        "rules_instances_presumed": labels.get("instances_presumed") or [],
        "ma_proposed": rules_say_ma(v),
        "ma_why": ma_why(v),
        "harm_proposed": rules_say_harm(v),
        "harm_why": harm_why(v),
    }


# Why the rules propose the Gate H they do, by the basis of their answer
HARM_WHY = {
    "model": "extract_gate harm_status, checked against the reading",
    "theoretical": "theoretical evidence: no AI system ran, so nothing happened; could by rule",
    "legacy": "extract_gate before v7 asked whether one agent could have done the realised "
              "harm, so Gate MA yes there is a harm done",
    "not_asked": "not asked: Gate MA is no, and extract_gate before v7 did not ask about harm",
    "not_ready": "the reading has not looked for harm: read the source for it (harm pass)",
}
# how a Gate MA why opens: the proposal is always settled (one answer per gate); review
# reasons only route a record to a person
MA_WHY_SETTLED = "settled by the rules: "
MA_WHY_CHECK = "a person should check: "


def ma_why(v):
    """Why the rules propose the Gate MA they do. Only Gate MA's own review reasons are
    named (confidence, interaction_present, single_agent_counterfactual, an agent-count
    contradiction); Gate H's go to harm_why, Classification's to their label's why."""
    reasons = rules.reasons_for("ma", v.get("review_why"))
    base = (f"Gate MA {v.get('gate_ma', '')}"
            + (f", {v['ma_basis']}" if v.get("ma_basis") else ""))
    return (f"{MA_WHY_CHECK}{'; '.join(reasons)}. The rules' answer: {base}" if reasons
            else f"{MA_WHY_SETTLED}{base}")


def harm_why(v):
    """Why the rules propose the Gate H they do, with Gate H's own review reasons."""
    why = HARM_WHY.get(v.get("gate_h_basis") or v.get("gate_h", ""), "")
    reasons = rules.reasons_for("h", v.get("review_why"))
    return f"{why}; {MA_WHY_CHECK}{'; '.join(reasons)}" if why and reasons else why


def classification_why(row, label):
    """Why the rules propose a Classification label (failure_mode, evidence_type): the
    rules version and prompt, with that label's own review reasons."""
    if not row.get("rules_status"):
        return ""
    why = f"rules {row.get('rules_version')} from {row.get('gate_prompt')}"
    reasons = [r for r in rules.reasons_for("classification", ledger.as_list(
        row.get("rules_why_a_person"))) if (r == "evidence type not derivable")
        == (label == "evidence_type")]
    return f"{why}; {MA_WHY_CHECK}{'; '.join(reasons)}" if reasons else why


def stakes_why(row):
    """Why sheet 2 proposes the stakes: extract_gate's answer, with the setting it sits in.
    A done is an incident only on real stakes (derive.outcome, 2026-12-16)."""
    if not row.get("gate_stakes"):
        return "extract_gate gave no stakes: a done is review until a person decides them"
    return (f"extract_gate {row.get('gate_prompt') or ''} stakes {row['gate_stakes']}, setting "
            f"{row.get('gate_setting') or 'not given'}, environment controlled by "
            f"{row.get('gate_environment_controlled_by') or 'not given'}; a done is an "
            f"incident only on real stakes").replace("  ", " ")


def rules_say_ma(verdict):
    """The rules' Gate MA as sheet 1 proposes it: yes, no or unclear, the one answer the
    facts give (rules 2026-12-09: a review reason no longer overwrites it). A manual
    record is yes, on the curator's word."""
    gma = verdict.get("gate_ma")
    if gma == "curator":
        return "yes"
    return gma if gma in ("yes", "no") else "unclear"


def pipeline_why_prefixes():
    """How every why the pipeline writes for a proposal opens, so decide.pipeline_made
    knows its own texts: built from the constants that write them, never typed twice. A
    why a person or Claude wrote (carried over from the PoC, written by Claude) is not
    here, and is never refreshed."""
    return ("rules ", MA_WHY_SETTLED, MA_WHY_CHECK, NO_GATE_WHY, HAND_ADDED_BASIS_WHY,
            *HARM_WHY.values(), "not settled",     # "not settled" was ma_why before 2026-12-09
            "assign_instances", "describe_incident", "assess_risk_factors", "extract_gate",
            "attack_kind rule")


# a dossier's outcome as the map names it, in the order the map lists them
DOSSIER_OUTCOME_WORDS = {"incident": "Incident", "hazard": "Hazard",
                         "out_kept": "Out, kept: multi-agent, no harm possible",
                         "out": "Out: not multi-agent",
                         "review": "Review: Gate MA or Gate H unclear",
                         "not decided": "Not decided yet"}

# why the basis of a hand-added record is not proposed
HAND_ADDED_BASIS_WHY = "added by hand: the basis is the curator's to decide"
# why a record with no extract_gate answer has no Gate IN proposal
NO_GATE_WHY = "no extract_gate answer for this record: the rules have nothing to propose from"


def ma_basis_why(row):
    """Why the rules propose the ma_basis they do, from a ledger row's rules columns."""
    basis = row.get("rules_ma_basis", "")
    if row.get("rules_gate_ma") == "curator":
        return HAND_ADDED_BASIS_WHY
    if not basis:
        return ""
    why = ("an attack whose multiplicity is not reported: in by the presumption"
           if basis == "presumed" else "the facts show more than one agent was needed")
    if row.get("rules_gate_ma") != "yes":
        why = f"if Gate MA is yes: {why}"
    return f"rules {row.get('rules_version')}: {why}"


def rules_say_harm(verdict):
    """The rules' Gate H as sheet 1 proposes it: done, could, none or unclear; blank where
    Gate MA is no, or the reading has not looked for harm."""
    h = verdict.get("gate_h", "")
    return h if h in ("done", "could", "none", "unclear") else ""


def verdict_of(key, r):
    """A ledger row's derive columns as the verdict derive.py returned."""
    sid, rid = split_key(key)
    # the rules' multi_agent is what ma_proposed says (none for a manual record: the
    # curator's word, not the rules'); their labels are settled unless a person is asked
    # (rules_status review)
    labels = {"multi_agent": None if r["rules_gate_ma"] == "curator"
              else {"yes": True, "no": False}.get(r["ma_proposed"]),
              "counterfactual_resolved": r["rules_counterfactual"] or None,
              "evidence_type": r["rules_evidence_type"] or None,
              "failure_mode": r["rules_failure_mode"] or None,
              "instances_presumed": ledger.as_list(r["rules_instances_presumed"])}
    return {"record_key": key, "source_id": sid, "source_record_id": rid,
            "prompt": r["gate_prompt"], "run_date": r["gate_run_date"],
            "status": r["rules_status"],
            "gate_ma": r["rules_gate_ma"], "ma_basis": r["rules_ma_basis"] or None,
            "gate_h": r["rules_gate_h"], "gate_h_basis": r["rules_gate_h_basis"] or None,
            "outcome": r["rules_outcome"],
            "review_why": ledger.as_list(r["rules_why_a_person"]),
            "by_presumption": r["rules_by_presumption"] == "true",
            "rules_version": r["rules_version"],
            ("labels" if r["rules_status"] != "review" else "labels_if_confirmed"): labels}


# Reading a dossier into the ledger's incident columns: done once for every dossier when
# the columns were built, and since then only for a dossier the
# ledger has never held (decide.place_incidents). A label counts as decided when the
# dossier says a person set it: multi_agent_label_source `ours`, failure_mode_source
# `ours`, or the field in set_by_person. Every other label is a proposal, waiting for a
# person's `ok` (the curator's choice of 2026-11-25).

def label_token(label, meta):
    """A dossier label as ledger text. `none` is an explicit empty answer (no failure
    mode, no instances); blank means no value at all."""
    if label == "incident_ma":
        return {True: "yes", False: "no"}.get(meta.get("multi_agent"),
                                              str(meta.get("multi_agent") or ""))
    if label == "incident_ma_basis":
        return str(meta.get("ma_basis") or "")
    if label == "incident_harm":
        # a dossier written before 0.2.5 in scope rests on realised harm (SCOPE_AS_GATES)
        return str(meta.get("harm") or ("done" if meta.get("multi_agent") is True else ""))
    if label == "failure_mode":
        return meta.get("failure_mode") or "none"
    if label == "instances":
        return meta.get("instances") or "none"
    if label == "risk_factors":
        return meta.get("risk_factors") or ""
    if label in ("evidence_type", "attack_kind", "actor_count", "interaction_kind"):
        return str(meta.get(label) or "")
    return ""


def label_decided(label, meta):
    by_person = set(meta.get(SET_BY_PERSON) or [])
    ours = meta.get("multi_agent_label_source") == "ours" or "multi_agent" in by_person
    return {"incident_ma": ours,
            "incident_harm": ours and meta.get("multi_agent") is True,
            "failure_mode": meta.get("failure_mode_source") == "ours"
            or "failure_mode" in by_person,
            "instances": "instances" in by_person,
            "evidence_type": "evidence_type" in by_person,
            "attack_kind": "attack_kind" in by_person}.get(label, False)


def retired_instances():
    """{instance id: retired on} from taxonomy/instances_retired.csv: ids taken out of
    the taxonomy. No proposal keeps one, and a decision that holds one is opened again."""
    path = TAXONOMY / "instances_retired.csv"
    return {r["instance_id"]: r["retired_on"] for r in read_csv(path)} if path.exists() else {}


def adoptable_instances(prop):
    """An assign_instances proposal's high and medium instances: ids, and a short why.
    A retired id is left out."""
    retired = retired_instances()
    keep = [i for i in (prop or {}).get("instances") or []
            if i.get("confidence") in ("high", "medium")
            and i.get("instance_id") not in retired]
    return ([i.get("instance_id") for i in keep],
            "; ".join(f"{i.get('instance_id')} {i.get('confidence')}" for i in keep))


def incident_columns(meta, body, row, inst_prop):
    """One dossier as the ledger's incident columns. `row` is its canonical record's
    ledger row (the rules' proposals), `inst_prop` that record's instance proposal."""
    origin = ("written by Claude from the readings" if "Written by Claude" in body
              else "carried over from the PoC")
    ids, ids_why = adoptable_instances(inst_prop)
    rules_prop = {
        "incident_ma": (row.get("ma_proposed", ""), row.get("ma_why", "")),
        "incident_ma_basis": (row.get("rules_ma_basis", ""), ma_basis_why(row)),
        "incident_harm": (row.get("harm_proposed", ""), row.get("harm_why", "")),
        "failure_mode": ((row.get("rules_failure_mode") or "none") if row.get("rules_status")
                         else "", classification_why(row, "failure_mode")),
        "instances": (ids or ("none" if inst_prop else ""),
                      f"assign_instances: {ids_why}" if inst_prop else ""),
        "evidence_type": (row.get("rules_evidence_type", ""),
                          classification_why(row, "evidence_type")),
    }
    if not row.get("rules_status"):
        for label in ("incident_ma", "incident_ma_basis", "incident_harm"):
            rules_prop[label] = ("", NO_GATE_WHY)
    out = {"incident_title": meta.get("title", ""),
           "occurrence_date": str(meta.get("occurrence_date") or ""),
           "occurrence_date_precision": meta.get("occurrence_date_precision", ""),
           "systems": meta.get("systems") or [],
           "instances_presumed": meta.get("instances_presumed") or [],
           "checked_against": meta.get("checked_against", ""),
           "check_note": meta.get("check_note") or "",
           "last_verified": str(meta.get("last_verified") or "")}
    for label in ledger.INCIDENT_LABELS:
        value = label_token(label, meta)
        if label_decided(label, meta):
            proposed, why = rules_prop.get(label, ("", ""))
            out.update({f"{label}_proposed": proposed, f"{label}_why": why,
                        f"{label}_decision": value})
        else:
            source = meta.get("failure_mode_source") or ""
            why = source if label == "failure_mode" and source.startswith("classifier:") \
                else origin if value else ""
            out.update({f"{label}_proposed": value, f"{label}_why": why})
    return out


def dedupe_inputs(rows=None):
    """What dedupe.py works on: every record by key, and {incident_key: its records}."""
    import dedupe
    rows = ledger.read(LEDGER) if rows is None else rows
    recs = {record_key(*p): r for p, r in latest_records().items()}
    incidents = {}
    for k, r in rows.items():
        if r["incident_key"]:
            incidents.setdefault(r["incident_key"], []).append(k)
    return dedupe, rows, recs, incidents


def stage_dedupe(measure=False):
    """Propose duplicate_of for every record sheet 1 can show (the rules have judged it,
    or it was added by hand) and that is not yet part of an incident: an existing
    incident's key, or `new`. Records the rules put out are included on purpose: a
    person may decide one in, and then answers duplicate_of on the same row. A repeat
    Claude found on reading (proposals/duplicates.<date>.jsonl) is proposed before the
    rules' answer; it may name a record not yet decided, which must be decided first. With
    `measure`, report how the rules do on the incidents the curator merged instead."""
    dedupe, rows, recs, incidents = dedupe_inputs()
    index = dedupe.Index(recs)
    if measure:
        others = [m[0] for m in incidents.values() if len(m) == 1] + \
                 [k for k, r in rows.items() if r["ma_proposed"] == "yes"
                  and not r["incident_key"]]
        hits, misses, alarms = dedupe.measure(recs, incidents, index, others)
        info(f"  dedupe: merged records found {len(hits)} of {len(hits) + len(misses)}; "
             f"false alarms {len(alarms)} of {len(others)}")
        for k, inc, got, why in misses:
            info(f"    miss   {k} (of {inc}) -> {got}: {why}")
        for k, got, why in alarms:
            info(f"    alarm  {k} -> {got}: {why}")
        return {"hits": len(hits), "misses": len(misses), "alarms": len(alarms)}
    updates, gone, read = {}, 0, {}
    for path in sorted(PROPOSALS.glob("duplicates.*.jsonl")) if PROPOSALS.exists() else []:
        read.update((r["record_key"], r) for r in read_jsonl(path))
    for k, r in rows.items():
        if r["incident_key"] or not (r["rules_status"] or r["source_id"] == MANUAL):
            continue
        if k not in recs:            # its record is gone from records/; check reports it
            gone += 1
            continue
        if k in read:               # what a reader found counts over the likeness of texts
            got, why = read[k]["duplicate_of"], f"found on reading: {read[k]['why']}"
        else:
            got, why, _ = dedupe.propose(k, recs[k], incidents, recs, index)
        updates[k] = {"duplicate_of_proposed": got, "duplicate_of_why": why}
    ledger.write(LEDGER, "dedupe", updates)
    dup = sum(1 for u in updates.values() if u["duplicate_of_proposed"] != "new")
    info(f"  ok    dedupe: {len(updates)} record(s), {dup} proposed as a duplicate of an "
         f"existing incident -> {LEDGER.relative_to(ROOT)}")
    if gone:
        info(f"  warn  dedupe: {gone} ledger row(s) whose record is not loaded, left out")
    return {"records": len(updates), "duplicates": dup}


def proposal_files(prompt_id):
    """(source_id, source_record_id) -> the proposals file its newest row is in."""
    out = {}
    for path in sorted(PROPOSALS.glob(f"{prompt_id}.*.jsonl")) if PROPOSALS.exists() else []:
        for row in read_jsonl(path):
            if row.get("record_key") or row.get("source_id") is not None:
                out[row_pair(row)] = f"proposals/{path.name}"
    return out


def append_records(source_id, incoming):
    """Append only what changed: a record whose content_hash (its substance; see
    record_hash) equals its newest version's is not written again. Returns how many
    versions were written."""
    path = RECORDS / f"{source_id}.jsonl"
    existing = read_jsonl(path)
    newest = {}
    for row in existing:
        newest[row_pair(row)] = row
    out = list(existing)
    added = 0
    for row in incoming:
        prev = newest.get(row_pair(row))
        if prev is not None and prev["content_hash"] == row["content_hash"]:
            continue
        out.append(row)
        added += 1
    if added:
        write_jsonl(path, out)
    info(f"  ok    {source_id}: {len(incoming)} records, {added} new or changed")
    return added


ATTACK_RULE = "attack_kind rule 2026-12-03"


def attack_kind_rule(row):
    """attack_kind's proposal, (value, why), from whether extract_gate made the record a
    security record (derive.is_security, the ledger's rules_is_attack). Not one: none, no
    adversary. One: a blank proposal, since the rules cannot tell a cyberattack from
    social engineering; a person decides. ("", "") when the rules have not run."""
    if row.get("rules_is_attack") == "false":
        return "none", f"{ATTACK_RULE}: not a security record"
    if row.get("rules_is_attack") == "true":
        return "", (f"{ATTACK_RULE}: a security record; cyberattack or social "
                    f"engineering is a person's call")
    return "", ""


DESCRIBE_PROMPT = "describe_incident"


def describe_proposals(row):
    """actor_count and interaction_kind proposals for an incident's canonical record:
    {label: (value, why)}. The describe_incident prompt's answer, else extract_gate's
    (n_ai_agents, interaction_kind). A value the sheet would refuse is left out."""
    out = {}
    if not row.get("record_key"):
        return out
    prop = proposal_rows(DESCRIBE_PROMPT).get(split_key(row["record_key"])) or {}
    for label in ("actor_count", "interaction_kind"):
        got = prop.get(label) or {}
        value = str(got.get("value") or "").strip().lower()
        try:
            if label == "actor_count":
                value = parse_edit("actor_count", value, edit_choices())[1] if value else ""
            elif value not in INTERACTION_KINDS:
                value = ""
        except ValueError:
            value = ""
        if value:
            out[label] = (value, f"{DESCRIBE_PROMPT} {prop.get('prompt_version', '')}: "
                                 f"{got.get('confidence', '')}; {got.get('why', '')}".strip())
    gate = f"extract_gate {row.get('gate_prompt', '')}".strip()
    if "actor_count" not in out and row.get("gate_prompt"):
        n = row.get("gate_n_ai_agents", "")
        out["actor_count"] = (n if n.isdigit() else "unclear", f"{gate}: n_ai_agents "
                                                                f"{n or 'not stated'}")
    if "interaction_kind" not in out and row.get("gate_interaction_kind") in INTERACTION_KINDS:
        out["interaction_kind"] = (row["gate_interaction_kind"], f"{gate}: interaction_kind")
    return out


RISK_FACTOR_PROMPT = "assess_risk_factors"


def risk_factor_row(incident_key):
    """The newest assess_risk_factors row for an incident, or None. Rows are keyed by
    mari_key; a later row in the files replaces an earlier one."""
    row = None
    for path in sorted(PROPOSALS.glob(f"{RISK_FACTOR_PROMPT}.*.jsonl")) if PROPOSALS.exists() else []:
        for r in read_jsonl(path):
            if r.get("mari_key") == incident_key and not risk_factor_row_problems(r):
                row = r
    return row


def risk_factor_row_problems(row):
    """What is wrong with an assess_risk_factors row, as a list of short texts. From v4 on,
    every property in the taxonomy is answered exactly once: in `findings`, in
    `considered_and_rejected` (close) or in `not_shown`. v1 to v3 asked only for the close
    calls, so their rows are not checked. A row with a problem is not proposed."""
    if row.get("prompt_version") in ("v1", "v2", "v3", None, ""):
        return []
    live = {r["property_id"] for r in read_csv(TAXONOMY / "risk_factor_properties.csv")}
    findings = row.get("findings") or []
    out = answer_problems([f.get("property_id") for f in findings], row, "property_id",
                          live, live)
    for f in findings:
        if f.get("verdict") not in ("contributed", "occurred", "possible"):
            out.append(f"{f.get('property_id')}: verdict {f.get('verdict')!r} is not one")
        if not f.get("quote"):
            out.append(f"no quote for {f.get('property_id')}")
    answered = row.get("candidates_answered") or {}
    given = {c.get("risk_id") for c in row.get("candidates_given") or []}
    if unanswered := sorted(given - set(answered)):
        out.append(f"candidate not answered: {', '.join(unanswered)}")
    return out


def answer_problems(found, row, id_field, live, allowed):
    """Shared by the two prompts that answer for a whole list: is every id in `live`
    answered exactly once, among `found`, `considered_and_rejected` and `not_shown`?"""
    named = (list(found) + [i.get(id_field) for i in row.get("considered_and_rejected") or []]
             + list(row.get("not_shown") or {}))
    out = []
    if missing := sorted(live - set(named)):
        out.append(f"no answer for {', '.join(missing)}")
    if twice := sorted({i for i in named if i and named.count(i) > 1}):
        out.append(f"answered more than once: {', '.join(twice)}")
    if unknown := sorted({str(i) for i in named if i not in allowed}):
        out.append(f"not in the taxonomy: {', '.join(unknown)}")
    return out


def risk_factor_findings(row):
    """{'contributed': {RF: [property ids]}, 'occurred': {...}, 'possible': {...}}. A
    factor sits under its strongest verdict only. `occurred` comes from v3 on (curator,
    2026-12-06): the property happened, its effect on the harm is not shown."""
    by = {"contributed": {}, "occurred": {}, "possible": {}}
    for f in row.get("findings") or []:
        pid = str(f.get("property_id", ""))
        if f.get("verdict") in by and re.fullmatch(r"RF\d[a-z]", pid):
            by[f["verdict"]].setdefault(pid[:3], []).append(pid)
    for rf in by["contributed"]:
        by["occurred"].pop(rf, None)
        by["possible"].pop(rf, None)
    for rf in by["occurred"]:
        by["possible"].pop(rf, None)
    return by


def risk_factors_found(by):
    """The factors a proposal holds: those with a property that contributed or occurred."""
    return set(by["contributed"]) | set(by["occurred"])


def risk_factor_attention(incident_key, instances=None):
    """Why a person must look at an incident's risk factors, as short phrases; empty when
    the proposal stands on quoted contributions alone. RF7 presumed on an attack is the
    rule's answer (definitions.md, An attack keeps RF7), so it alone asks nothing.
    `instances`, the incident's instances as they stand now, names the candidates; without
    it, the candidates the assessment was given. An instance dropped since the assessment
    then asks nothing."""
    row = risk_factor_row(incident_key)
    if row is None:
        return ["no risk factor assessment"]
    by = risk_factor_findings(row)
    out = []
    if instances is None:
        cands = [(c.get("risk_id"), c.get("instance")) for c in row.get("candidates_given") or []
                 if c.get("kind") == "quoted"]
    else:
        rid = {r["instance_id"]: r["risk_id"] for r in read_csv(TAXONOMY / "instances.csv")}
        cands = [(rid[i], i) for i in instances if rid.get(i, "").startswith("RF")]
    found = risk_factors_found(by)
    missed = sorted({f"{r} ({i})" for r, i in cands if r not in found})
    if missed:
        out.append(f"instance's factor not found: {', '.join(missed)}")
    if by["possible"]:
        out.append(f"possible only: {', '.join(sorted(by['possible']))}")
    return out


def risk_factor_proposals(incident_key):
    """The risk_factors proposal for an incident: {label: (value, why)}, from its newest
    assess_risk_factors row. The value holds the factors with a property that
    contributed or occurred; the why says which, and names the possible ones. Empty when
    no row exists."""
    row = risk_factor_row(incident_key)
    if row is None:
        return {}
    by = risk_factor_findings(row)

    def said(d):
        return ", ".join(f"{rf} ({', '.join(sorted(ps))})" for rf, ps in sorted(d.items())) \
            or "none"
    value = "; ".join(sorted(risk_factors_found(by))) or "none"
    why = (f"{RISK_FACTOR_PROMPT} {row.get('prompt_version', '')}: contributed "
           f"{said(by['contributed'])}; occurred {said(by['occurred'])}; "
           f"possible {said(by['possible'])}")
    return {"risk_factors": (value, why)}


def normalise_aiid():
    src = RAW / "aiid"
    incidents = read_jsonl(src / "incidents.jsonl")
    if not incidents:
        info("  skip  aiid: no raw snapshot; run fetch first")
        return None
    classifications = read_jsonl(src / "classifications.jsonl")
    fetched_at = aiid_fetched_at(src)

    # classifications.jsonl carries no incident_id; its only path back is the
    # expanded `incidents` list, so join on the mongo _id.
    by_mongo = {}
    for c in classifications:
        for inc in c.get("incidents") or []:
            by_mongo.setdefault(inc.get("_id"), []).append(c)

    navigator = read_navigator()
    raw_path = repo_path(src / "incidents.jsonl")

    out = []
    for inc in incidents:
        iid = str(inc.get("incident_id"))
        joined = by_mongo.get(inc.get("_id"), [])
        labels = []
        # A record nobody has classified is unscreened, not negative. That is a
        # different thing from a record CSETv1 classified as 'no', so the two
        # must be distinguishable downstream.
        meta = {"has_classification": bool(joined),
                "namespaces": sorted({c.get("namespace") or "" for c in joined})}
        for c in joined:
            ns = c.get("namespace") or ""
            for attr in c.get("attributes") or []:
                name = attr.get("short_name")
                value = decode_value(attr.get("value_json"))
                if name == MA_FIELD and value not in (None, ""):
                    # every namespace separately, so a split between the
                    # consensus and an individual annotator stays visible
                    labels.append({"source": "aiid", "namespace": ns,
                                   "field": MA_FIELD, "value": value,
                                   "fetched_at": fetched_at})
                elif name == "Risk Subdomain" and ns == "MIT" and value:
                    meta["mit_subdomain"] = value
        if iid in navigator:
            labels.append(navigator[iid])
        body = {
            "title": inc.get("title") or "",
            "text": inc.get("description") or "",
            "date": inc.get("date") or "",
            "url": f"https://incidentdatabase.ai/cite/{iid}",
            "external_labels": labels,
            "meta": meta,
        }
        out.append(make_record("aiid", iid, fetched_at, body,
                               {"path": raw_path, "id_field": "_id",
                                "id": inc.get("_id"), "fetched_at": fetched_at}))
    return append_records("aiid", out)


def aiid_fetched_at(src):
    manifest = src / "FETCHED.md"
    if manifest.exists():
        m = re.search(r"(\d{4}-\d{2}-\d{2})", manifest.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    return TODAY


def decode_value(value_json):
    if value_json in (None, ""):
        return None
    try:
        decoded = json.loads(value_json)
    except (json.JSONDecodeError, TypeError):
        return str(value_json)
    return decoded if isinstance(decoded, str) else decoded


def navigator_path():
    """Hand-made, so it lives in the registry, not in raw/ (verbatim fetch output)."""
    return TREE / "registry" / "labels" / "navigator_multiagent.tsv"


def read_navigator():
    """The Navigator's behaviour facet, copied off the rendered page by hand on
    2026-11-09. See versions/0.3/registry/labels/README.md."""
    path = navigator_path()
    if not path.exists():
        return {}
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            iid = row.get("aiid_incident_id")
            if iid:
                out[str(iid)] = {"source": "mit_navigator", "namespace": "navigator",
                                 "field": "behaviour", "value": "Multi-agent",
                                 "fetched_at": "2026-11-09"}
    return out


def normalise_generic(source_id):
    """Any source whose raw drop is already JSON lines of the right shape."""
    src = RAW / source_id
    files = sorted(src.glob("*.jsonl")) if src.exists() else []
    if not files:
        info(f"  skip  {source_id}: nothing in {src}")
        return None
    out = []
    for path in files:
        for row in read_jsonl(path):
            id_field = "source_record_id" if row.get("source_record_id") else "id"
            rid = str(row.get(id_field) or "")
            if not rid:
                die(f"{path}: a record has no source_record_id")
            fetched_at = row.get("fetched_at") or TODAY
            body = {
                "title": row.get("title") or "",
                "text": row.get("text") or row.get("description") or "",
                "date": row.get("date") or "",
                "url": row.get("url") or "",
                "external_labels": row.get("external_labels") or [],
                "meta": row.get("meta") or {},
            }
            out.append(make_record(source_id, rid, fetched_at, body,
                                   {"path": repo_path(path), "id_field": id_field,
                                    "id": row.get(id_field), "fetched_at": fetched_at}))
    return append_records(source_id, out)


# ------------------------------------------------------------------- manual
#
# The curator's own write-ups. One file is one incident, unless it holds two or more
# headings at its top level (`# `, else `## `), in which case each heading starts one.
# The files are copied verbatim to versions/0.3/raw/manual/; ORIGINS.json beside them records
# where each came from. Records, queue rows and context rows follow from the copies.

MANUAL_ORIGINS = "ORIGINS.json"
ISO_DATE_RE = re.compile(
    r"(?<![\d-])((?:19|20)\d{2})(?:-(0[1-9]|1[0-2])(?:-(0[1-9]|[12]\d|3[01]))?)?(?![\d-])")
URL_RE = re.compile(r"https?://[^\s<>()\[\]\"']+")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "untitled"


def manual_files(directory):
    return sorted(p for p in Path(directory).iterdir()
                  if p.is_file() and p.suffix.lower() in MANUAL_SUFFIXES
                  and not p.name.startswith("."))


def ingest_manual(directory):
    """Copy a directory of write-ups into versions/0.3/raw/manual/, verbatim.

    Returns (files, incidents) found. A copy is only rewritten if its bytes differ,
    so running twice on the same directory changes nothing.
    """
    src = Path(directory).expanduser().resolve()
    if not src.is_dir():
        die(f"--manual {directory!r} is not a directory")
    files = manual_files(src)
    target = RAW / MANUAL
    origins_path = target / MANUAL_ORIGINS
    origins = json.loads(origins_path.read_text(encoding="utf-8")) \
        if origins_path.exists() else {}
    copied = 0
    for path in files:
        data = path.read_bytes()
        dest = target / path.name
        if not dest.exists() or dest.read_bytes() != data:
            target.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            copied += 1
        origins[path.name] = str(path)
    if files:
        blob = json.dumps(origins, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        if not origins_path.exists() or origins_path.read_text(encoding="utf-8") != blob:
            origins_path.write_text(blob, encoding="utf-8")
    incidents = sum(len(split_manual(p.read_text(encoding="utf-8"))) for p in files)
    info(f"  ok    manual: {len(files)} file(s), {incidents} incident(s) in {src}; "
         f"{copied} copied to {target.relative_to(ROOT)}/")
    if not files:
        info(f"  note  no .txt or .md files in {src}")
    return len(files), incidents


def split_manual(text):
    """[(title, body)] for one write-up. Headings inside code fences do not count."""
    lines = text.splitlines()
    fenced, heads = False, {1: [], 2: []}
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        m = re.match(r"(#{1,2}) +\S", line)
        if m and not fenced:
            heads[len(m.group(1))].append(i)
    top = 1 if heads[1] else 2
    starts = heads[top]
    if len(starts) < 2:
        for i, line in enumerate(lines):
            if line.strip():
                title = re.sub(r"^#+\s*", "", line.strip())
                return [(title, "\n".join(lines[i + 1:]).strip("\n"))]
        return []
    out = []
    for n, start in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        title = re.sub(r"^#+\s*", "", lines[start].strip())
        out.append((title, "\n".join(lines[start + 1:end]).strip("\n")))
    return out


def first_iso_date(text):
    m = ISO_DATE_RE.search(URL_RE.sub(" ", text))
    return m.group(0) if m and parse_iso(m.group(0))[0] else ""


def first_url(text):
    m = URL_RE.search(text)
    return m.group(0).rstrip(".,;:!?") if m else ""


def normalise_manual():
    src = RAW / MANUAL
    files = manual_files(src) if src.exists() else []
    if not files:
        info(f"  skip  {MANUAL}: nothing in {src.relative_to(ROOT)}")
        return None
    origins_path = src / MANUAL_ORIGINS
    origins = json.loads(origins_path.read_text(encoding="utf-8")) \
        if origins_path.exists() else {}
    stems = {}
    for path in files:
        stems.setdefault(slug(path.stem), []).append(path)
    out = []
    for path in files:
        base = slug(path.stem)
        if len(stems[base]) > 1:      # a.txt and a.md: keep their ids apart
            base = slug(path.name)
        parts = split_manual(path.read_text(encoding="utf-8"))
        for n, (title, text) in enumerate(parts, 1):
            rid = base if len(parts) == 1 else f"{base}-{n}"
            whole = f"{title}\n{text}"
            body = {
                "title": title,
                "text": text,
                "date": first_iso_date(whole),
                "url": first_url(whole),
                "external_labels": [],
                "meta": {"manual": True, "origin_path": origins.get(path.name, ""),
                         "raw_file": path.name},
            }
            # a write-up has no id of its own: the record id is made from its file name
            out.append(make_record(MANUAL, rid, TODAY, body,
                                   {"path": repo_path(path), "id_field": "source_record_id",
                                    "id": rid, "fetched_at": TODAY}))
    # content_hash covers the body only, so an unchanged write-up is not re-appended
    added = append_records(MANUAL, out)
    ensure_manual_context()
    return added


def ensure_manual_context():
    """Every manual record gets one context row, written once: the curator's flag.

    It settles one fact, that several agents are involved, on the curator's word.
    Every other fact stays unread. See versions/0.3/docs/context_layer.md.
    """
    path = CONTEXT / f"{MANUAL}.jsonl"
    have = {row_pair(r)[1] for r in read_jsonl(path) if r.get("manual")}
    new = []
    for (sid, rid), rec in sorted(latest_records(MANUAL).items()):
        if rid in have:
            continue
        facts = {name: {"status": "unread", "text": "", "quote": ""}
                 for name in CONTEXT_FACTS}
        facts["agents"] = {"status": "stated", "quote": "",
                           "text": "several agents, on the curator's word"}
        new.append({"source_id": MANUAL, "source_record_id": rid,
                    "record_key": record_key(MANUAL, rid), "manual": True,
                    "agent_count": "several", "attack": None,
                    "read": [{"url": rec.get("url", ""), "depth": "curator",
                              "read_on": TODAY}],
                    "facts": facts, "quote": "",
                    "provenance": {"method": "manual"}})
    if new:
        write_jsonl(path, read_jsonl(path) + new)
        info(f"  ok    {MANUAL}: {len(new)} context row(s) -> "
             f"{path.relative_to(ROOT)}")
    return len(new)


# ----------------------------------------------------------------- discover

def discovery_sites():
    """{source_id: its rows of registry/discovery_sites.csv}: where a site lists its pages."""
    path = TREE / "registry" / "discovery_sites.csv"
    out = {}
    for row in read_csv(path) if path.exists() else []:
        out.setdefault(row["source_id"], []).append(row)
    return out


def stage_discover(source_ids):
    """Search the discovery sources for what AIID does not carry.

    A source with adapter `site` is read by discover.py: its candidates go to
    raw/<source>/found.jsonl, and `normalise` makes their records. A source a person must
    visit gets a work order. A source whose reader is not written is named and left, and
    one with status `off` is skipped.
    Returns {"orders": n, "sites": {source_id: counts}}.
    """
    import discover
    reg, sites = registry(), discovery_sites()
    todo, unwritten, manual = {}, [], []
    for sid in source_ids:
        row = reg.get(sid)
        if row is None:
            die(f"unknown source_id {sid!r}; it must be a row in {REGISTRY}")
        if row["role"] != "discovery" or row["adapter"] == MANUAL:
            continue
        if row["status"] == OFF:
            info(f"  skip  {sid}: switched off in {REGISTRY.name}")
            continue
        if row["adapter"] == SITE:
            if sid not in sites:
                die(f"{sid}: adapter `{SITE}` and no row in registry/discovery_sites.csv")
            todo[sid] = sites[sid]
        elif row["adapter"] == "work_order":
            manual.append(row)
        else:
            unwritten.append(row)
    for row in unwritten:
        info(f"  todo  {row['source_id']}: the {row['adapter']} reader is not written yet; "
             f"a script could reach {row['url']}")
    done = discover.discover_sites(todo, RAW, RECENT_FROM, TODAY, info,
                                   TREE / "prompts") if todo else {}
    for sid, c in sorted(done.items()):
        if "error" not in c:
            info(f"  ok    {sid}: {c['listed']} pages listed, {c['fetched']} read now, "
                 f"{c['candidates']} candidates"
                 + (f", {c['unscreened']} not screened" if c["unscreened"] else "")
                 + (f", {c['refused']} refused" if c["refused"] else "")
                 + (f", {c['failed']} failed" if c["failed"] else ""))
    if manual:
        STATE.mkdir(parents=True, exist_ok=True)
        path = STATE / "work_orders.md"
        path.write_text("\n".join(work_order(r) for r in manual), encoding="utf-8")
        info(f"  note  {len(manual)} discovery source(s) need a human: "
             f"{path.relative_to(ROOT)}")
    return {"orders": len(manual), "sites": done}


# ---------------------------------------------------------------- prefilter

def frozen_path():
    return TREE / "registry" / "frozen_pre2024.csv"


def read_frozen():
    """The frozen pre-2024 list: record_key -> row. Hand-curated; empty if absent."""
    path = frozen_path()
    return {r["record_key"]: r for r in read_csv(path)} if path.exists() else {}


def split_flags(value):
    """The flags of a queue row, as a list."""
    return [f for f in str(value or "").split(";") if f]


def basis_counts(queue):
    """Queue rows per basis."""
    out = {}
    for row in queue:
        if row.get("basis"):
            out[row["basis"]] = out.get(row["basis"], 0) + 1
    return out


def flag_counts(queue):
    """Queue rows per flag. A row with both flags counts under both."""
    out = {}
    for row in queue:
        for flag in split_flags(row.get("flags")):
            out[flag] = out.get(flag, 0) + 1
    return out


def label_text(label):
    """An external label as `who=value`: its namespace, else its source, else
    `unnamed`, so a label that names neither never reads `None=...`."""
    who = label.get("namespace") or label.get("source") or "unnamed"
    value = label.get("value")
    return f"{who}={'' if value is None else value}"


def outside_says_no(rec):
    """An outside rater answered the multi-agent question and nobody said yes or maybe:
    at least one MA_FIELD label, and no label in MA_POSITIVE or on the Navigator's
    `behaviour` facet. A disagreement between annotators counts as yes."""
    labels = rec.get("external_labels") or []
    answered = any(l.get("field") == MA_FIELD and l.get("value") not in (None, "")
                   for l in labels)
    positive = any(str(l.get("value", "")).lower() in MA_POSITIVE
                   or l.get("field") == "behaviour" for l in labels)
    return answered and not positive


def stage_prefilter():
    """Queue a record for one reason (its `basis`) and flag it for another.

    Basis, one per queued record:

      recent   an AIID record dated on or after RECENT_FROM that no outside rater has
               answered "no" on (outside_says_no). Unlabelled records are queued; an
               outside "yes" or "maybe" is queued and flagged.
      frozen   its record_key is on the frozen pre-2024 list (registry/frozen_pre2024.csv)
      manual   added by hand (update --manual)
      found    a page of a discovery source that passes discover's screen. One that
               passed under an earlier prompt only stays a record, unqueued

    Flags, any number, computed live for every queued record:

      label    an external label says yes or maybe (MA_POSITIVE), or the Navigator's
               multi-agent facet lists it
      keyword  the recall-first regex net, KEYWORD_TERMS

    A flagged record may not be dismissed as single-agent on its record text alone.
    A flag never queues a record by itself.

    Until 2026-11-17 there were three arms (label, keyword, unasked). CSETv1 stops in
    2024, so for 2024 onwards they came to "every AIID record not answered no".
    Decided by the curator 2026-11-18: where an outside rater has already answered the
    multi-agent question for a 2024+ record, its answer is acted on: "no" leaves the
    record out, "yes" or "maybe" queues and flags it. Only unlabelled records are
    queued for our own reading. Since 2024 the only outside activity is the Navigator
    list, copied by hand.
    """
    records = latest_records()
    if not records:
        info("  skip  prefilter: no records; run normalise first")
    rows = prefilter_rows(records)
    # written even when empty: the queue is replaced, never left as it was
    if LEDGER.exists():
        ledger.write(LEDGER, "prefilter", {r["record_key"]: prefilter_columns(r) for r in rows})
    if not records:
        return rows
    info(f"  ok    prefilter: {len(rows)} candidates of {len(records)} records "
         f"-> {LEDGER.relative_to(ROOT)}")
    for basis, n in sorted(basis_counts(rows).items()):
        info(f"          {basis}: {n}")
    for flag, n in sorted(flag_counts(rows).items()):
        info(f"          flagged {flag}: {n}")
    return rows


def found_now():
    """(source_id, source_record_id) of every page that passes discover's screen today."""
    return {(path.parent.name, str(r["source_record_id"]))
            for path in RAW.glob("*/found.jsonl") for r in read_jsonl(path)}


def prefilter_rows(records):
    """The queue rows the prefilter makes of these records, written nowhere."""
    known, passing = dossier_source_refs(), found_now()
    frozen = read_frozen()
    rows = []
    for (sid, rid), rec in sorted(records.items()):
        if (sid, rid) in known:
            continue
        key = record_key(sid, rid)
        if sid == MANUAL or (rec.get("meta") or {}).get("manual"):
            basis = BASIS_MANUAL
        elif sid == MA_SOURCE and rec.get("date", "") >= RECENT_FROM:
            if outside_says_no(rec):
                continue
            basis = BASIS_RECENT
        elif key in frozen:
            basis = BASIS_FROZEN
        elif (rec.get("meta") or {}).get("found_by") == "discover" and (sid, rid) in passing:
            basis = BASIS_FOUND
        else:
            continue
        label_hits = [l for l in rec.get("external_labels", [])
                      if str(l.get("value", "")).lower() in MA_POSITIVE
                      or l.get("field") == "behaviour"]
        flags = ["label"] if label_hits else []
        haystack = f"{rec.get('title', '')} {rec.get('text', '')}"
        terms = [t for t, rx in KEYWORD_RE if rx.search(haystack)]
        if terms:
            flags.append("keyword")
        rows.append({
            "source_id": sid,
            "source_record_id": rid,
            "record_key": key,
            "date": rec.get("date", ""),
            "title": rec.get("title", ""),
            "basis": basis,
            "flags": ";".join(flags),
            "label_values": ";".join(label_text(l) for l in label_hits),
            "keyword_terms": ";".join(terms),
            "url": rec.get("url", ""),
        })
    return rows


def dossier_source_refs():
    """(source_id, source_record_id) pairs already attested by a dossier."""
    out = set()
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        for s in meta.get("sources") or []:
            out.add((s.get("source_id"), str(s.get("record_id"))))
    return out


# ---------------------------------------------------------------- readiness

def load_context():
    """Newest context row per record, keyed (source_id, source_record_id)."""
    out = {}
    for path in sorted(CONTEXT.glob("*.jsonl")) if CONTEXT.exists() else []:
        for row in read_jsonl(path):
            out[row_pair(row)] = row
    return out


def is_flagged(flags):
    """A queued record whose `flags` field is not empty is flagged."""
    return bool(split_flags(flags))


def queue_flags(queue=None):
    """(source_id, source_record_id) -> flagged, for every queued record."""
    queue = read_queue() if queue is None else queue
    return {row_pair(r): is_flagged(r.get("flags")) for r in queue}


def best_depth(ctx):
    return max((r.get("depth") for r in (ctx or {}).get("read") or []
                if r.get("depth") in READ_DEPTH),
               key=READ_DEPTH.index, default="unreadable")


def single_agent_said(ctx):
    """The reading says one agent only, or none."""
    return bool(ctx) and ctx.get("agent_count") in ("none", "one") \
        and ((ctx.get("facts") or {}).get("agents") or {}).get("status") == "stated"


def readiness(ctx, flagged=False):
    """Is there enough information to make each decision? One verdict per decision.

    The rule is about what has been READ, not about what was found. A source read
    in full that says nothing about a fact has answered the question: the answer
    is `unclear`, and the record is ready. A fact nobody looked for has not been
    answered, and no label may be derived from it.

      ready        the primary source was read in full and the facts are resolved
      provisional  the facts are resolved, but from a partial or secondary reading
      not_ready    a needed fact is unread, or nothing usable has been read
      not_needed   the decision does not arise (the record is out of scope)

    `flagged`: the record has a label or keyword flag (a dossier's sources count
    as flagged). Its record text alone may not dismiss it as single-agent.
    """
    if ctx is None:
        why = "no context row: the source has not been read for the gate facts"
        return {d: {"level": "not_ready", "why": why} for d in DECISIONS}

    if ctx.get("manual") is True:
        out = {"scope": {"level": "ready",
                         "why": "added by hand: in scope on the curator's word"}}
        for d in DECISIONS[1:]:
            out[d] = {"level": "provisional",
                      "why": "to be judged from the curator's write-up"}
        return out

    depth = best_depth(ctx)
    facts = ctx.get("facts") or {}

    def status(name):
        return (facts.get(name) or {}).get("status", "unread")

    def judge(needed):
        unread = [n for n in needed if status(n) == "unread"]
        if depth == "unreadable":
            return {"level": "not_ready", "why": "the source could not be read"}
        if unread:
            return {"level": "not_ready", "why": "unread: " + ", ".join(unread)}
        if depth == "record":
            return {"level": "not_ready",
                    "why": "only the record text was read; it cannot settle this"}
        if depth == "primary_full":
            return {"level": "ready", "why": "primary source read in full"}
        return {"level": "provisional", "why": f"facts resolved from a {depth} reading"}

    out = {}
    # A source that describes one agent only, or none, is out of scope on that fact
    # alone. For an unflagged record the record text is enough. A flagged record
    # needs a reading of depth `secondary` or better to confirm it.
    if single_agent_said(ctx):
        if not flagged or READ_DEPTH.index(depth) > READ_DEPTH.index("record"):
            what = "no agent" if ctx["agent_count"] == "none" else "one agent only"
            out["scope"] = {"level": "ready", "why": f"{what} described; out of scope"}
            for d in DECISIONS[1:]:
                out[d] = {"level": "not_needed", "why": "out of scope"}
            return out
        why = (f"the record text says {ctx['agent_count']}, but a label or keyword "
               f"flagged it; read the source to confirm")
        return {d: {"level": "not_ready", "why": why} for d in DECISIONS}

    scope_needs = ["agents", "interaction"] + (["multiplicity"] if ctx.get("attack") else [])
    out["scope"] = judge(scope_needs)
    out["gate_h"] = judge(["harm"])
    out["evidence_type"] = judge(["setting"])
    out["failure_mode"] = judge(["interaction", "cooperation", "objectives"])
    out["instances"] = judge(["mechanism"])
    return out


def write_reading_columns(context=None):
    """Every record's reading, from its newest context row, into the ledger. A context
    row for a record the ledger does not hold is reported and left out."""
    context = load_context() if context is None else context
    known = ledger.read(LEDGER)
    updates, stray = {}, []
    for pair, ctx in context.items():
        key = record_key(*pair)
        if key in known:
            updates[key] = reading_columns(pair, ctx)
        else:
            stray.append(key)
    ledger.write(LEDGER, "readiness", updates)
    if stray:
        info(f"  warn  ledger: {len(stray)} context row(s) for records not loaded, "
             f"e.g. {stray[0]}")
    return len(updates)


def out_of_scope(verdict):
    """The single-agent shortcut held: scope settled, nothing else arises."""
    return verdict["scope"]["level"] == "ready" \
        and verdict["evidence_type"]["level"] == "not_needed"


def stage_readiness():
    """Report, for every record awaiting a decision, whether it can be classified."""
    records = latest_records()
    context = load_context()
    queue = read_queue()
    flags = queue_flags(queue)
    pools = {"queue": [row_pair(r) for r in queue],
             "dossiers": sorted(dossier_source_refs())}
    rows, summary = [], {}
    for pool, keys in pools.items():
        for key in keys:
            verdict = readiness(context.get(key), flagged=flags.get(key, True))
            rec = records.get(key, {})
            rows.append({"pool": pool, "source_id": key[0], "source_record_id": key[1],
                         "record_key": record_key(*key),
                         "title": rec.get("title", ""),
                         "text_chars": len(rec.get("text", "")),
                         **{d: verdict[d]["level"] for d in DECISIONS},
                         "why": verdict["scope"]["why"]})
            for d in DECISIONS:
                bucket = summary.setdefault(pool, {}).setdefault(d, {})
                bucket[verdict[d]["level"]] = bucket.get(verdict[d]["level"], 0) + 1
    STATE.mkdir(parents=True, exist_ok=True)
    write_jsonl(STATE / "readiness.jsonl", rows)
    write_reading_columns(context)
    for pool, keys in pools.items():
        info(f"  {pool}: {len(keys)} records")
        for d in DECISIONS:
            counts = summary.get(pool, {}).get(d, {})
            info(f"    {d:14s} " + "  ".join(
                f"{lvl} {counts[lvl]}" for lvl in READY_LEVELS if lvl in counts))
    info(f"  ok    readiness -> {(STATE / 'readiness.jsonl').relative_to(ROOT)}")
    return summary


# ------------------------------------------------------------------- derive
#
# Proposals hold model output only. The labels are derived from them by rule
# (derive.py), every time, into the ledger's derive columns: never edited by hand
# and never written back into a proposal.

INSTANCES_DUE = "instances_due.jsonl"


def proposal_rows(prompt_id):
    """Newest proposal row per record for one prompt (extract_gate, assign_instances),
    keyed (source_id, source_record_id). Files are read in name order, which is run
    date order, so a later row wins."""
    out = {}
    for path in sorted(PROPOSALS.glob(f"{prompt_id}.*.jsonl")) if PROPOSALS.exists() else []:
        for row in read_jsonl(path):
            if prompt_id == "assign_instances" and instance_row_problems(row):
                continue        # still due; `check` says what is wrong with it
            if row.get("record_key") or row.get("source_id") is not None:
                out[row_pair(row)] = row
    return out


def instance_row_problems(row):
    """What is wrong with an assign_instances row, as a list of short texts. From v3 on,
    every instance in the taxonomy is answered exactly once:
    it fits (`instances`), was close (`considered_and_rejected`) or is `not_shown`. v1 and
    v2 asked only for the close calls, so their rows are not checked."""
    if row.get("prompt_version") in ("v1", "v2", None, ""):
        return []
    live = {r["instance_id"] for r in read_csv(TAXONOMY / "instances.csv")}
    out = answer_problems([i.get("instance_id") for i in row.get("instances") or []], row,
                          "instance_id", live, live | set(retired_instances()))
    if bare := [i.get("instance_id") for i in row.get("instances") or [] if not i.get("quote")]:
        out.append(f"no quote for {', '.join(map(str, bare))}")
    return out


def reading_count(context, pair):
    """The reading's agent_count for a record (its newest context row), for the rules'
    count check (derive.count_conflict); None where there is no reading."""
    return (context.get(pair) or {}).get("agent_count") or None


def reading_harm(context, pair):
    """The reading's harm status for a record, for Gate H (derive.gate_h): stated,
    not_stated, not_applicable or unread (a reading made before harm was asked for);
    None where there is no reading. derive.gate_h treats None and not_applicable as
    unread for a record from a source (the model's harm_status is then not_ready, never
    let through unchecked); only a manual record, which has no reading to check against,
    skips the check on None."""
    ctx = context.get(pair)
    if not ctx:
        return None
    return ((ctx.get("facts") or {}).get("harm") or {}).get("status", "unread")


def derive_row(gate, pair, context):
    """The rules' verdict on one extract_gate answer, with what the reading says."""
    return rules.derive(gate, manual=(pair[0] == MANUAL), reading=reading_count(context, pair),
                        harm_read=reading_harm(context, pair))


def stage_derive():
    """Apply the rules to the newest extract_gate proposal of every record."""
    gates = proposal_rows("extract_gate")
    refs = proposal_files("extract_gate")
    known = ledger.read(LEDGER)
    context = load_context()
    rows, split, updates, stray = [], {s: 0 for s in rules.STATUSES}, {}, []
    for (sid, rid), gate in sorted(gates.items()):
        # a proposal for a record the ledger does not hold (a mistyped id, a record not
        # loaded) is reported and left out, so it cannot stop the derive of the rest
        if record_key(sid, rid) not in known:
            stray.append(record_key(sid, rid))
            continue
        v = derive_row(gate, (sid, rid), context)
        split[v["status"]] += 1
        v = {"record_key": record_key(sid, rid), "source_id": sid,
             "source_record_id": rid,
             "prompt": f"{gate.get('prompt_id', '')}@{gate.get('prompt_version', '')}",
             "run_date": gate.get("run_date", ""), **v}
        rows.append(v)
        updates[v["record_key"]] = derive_columns(gate, v, refs.get((sid, rid), ""))
    ledger.write(LEDGER, "derive", updates)
    write_reading_columns(context)
    if stray:
        info(f"  warn  derive: {len(stray)} extract_gate proposal(s) for records not loaded, "
             f"left out: {', '.join(stray[:5])}{' ...' if len(stray) > 5 else ''}")
    presumed = sum(1 for r in rows if r["by_presumption"])
    info(f"  ok    derive: {len(rows)} verdict(s), rules {rules.RULES_VERSION} -> "
         f"{LEDGER.relative_to(ROOT)}")
    info(f"          in scope {split['in_scope']}  out of scope {split['out_of_scope']}  "
         f"review {split['review']}  (of the review items, {presumed} would be in scope "
         f"only by the attack presumption if a person confirms them)")
    return split


def read_verdicts():
    """Every record's verdict, rebuilt from the ledger's derive columns, keyed
    (source_id, source_record_id)."""
    return {split_key(k): verdict_of(k, r) for k, r in ledger.read(LEDGER).items()
            if r["rules_status"]}


def instances_due():
    """Records a person has put in scope that have no instance proposal. One row
    per record:

      dossier  a dossier with multi_agent true and label source `ours`, an empty
               `instances` list, and no assign_instances proposal for any of its
               sources. The record named is its canonical source's.
      decided  a record a person decided `in` on sheet 1 (versions/0.3/review/), whatever the
               rules said, with no assign_instances proposal and no dossier that
               already lists instances. It need not be promoted yet.

    Risk instances are proposed only after a person admits it at Gate IN: a record the
    rules settle in_scope is not due until a person admits it.
    """
    have = set(proposal_rows("assign_instances"))
    records = latest_records()
    person = {k: r.get("decision") for k, r in scope_newest(records).items()}
    out, seen, listed = [], set(), set()
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        refs = [(s.get("source_id"), str(s.get("record_id")))
                for s in meta.get("sources") or []]
        if meta.get("instances"):
            listed.update(refs)
        # every record of a dossier is the dossier's: it is due, or not, as the incident
        # is, and never listed again on its own below
        seen.update(refs)
        if meta.get("multi_agent") is not True \
                or meta.get("multi_agent_label_source") != "ours" \
                or meta.get("instances") or not refs or any(r in have for r in refs):
            continue
        key = next((r for r in refs if r[0] == meta.get("canonical_source")), refs[0])
        out.append({"record_key": record_key(*key), "source_id": key[0],
                    "source_record_id": key[1], "why": "dossier",
                    "dossier": meta.get("mari_key", path.stem)})
    for key, v in sorted(read_verdicts().items()):
        if person.get(record_key(*key)) != "in":
            continue
        why = "decided"
        if key in have or key in seen or key in listed:
            continue
        out.append({"record_key": record_key(*key), "source_id": key[0],
                    "source_record_id": key[1], "why": why, "dossier": ""})
    return out


def stage_instances_due():
    rows = instances_due()
    STATE.mkdir(parents=True, exist_ok=True)
    write_jsonl(STATE / INSTANCES_DUE, rows)
    info(f"  ok    instances-due: {len(rows)} record(s) a person put in scope with no "
         f"risk-instance proposal -> {(STATE / INSTANCES_DUE).relative_to(ROOT)}")
    for r in rows:
        why = {"dossier": f"dossier {r['dossier']}", "decided": "decided in by a person"}[r["why"]]
        info(f"          {r['record_key']:28s} {why}")
    return rows


def proposals_due():
    """What Claude still has to propose for the incidents a person admitted, per prompt:
    {prompt: [the incident's MARI key, or the record's key where it has no dossier yet]}.
    Instances are instances_due's list. The actor count and interaction kind
    (describe_incident) and the risk factors (assess_risk_factors) are due for an incident
    on sheet 2 that has no row of the prompt and whose labels nobody has decided."""
    due = {"assign_instances": [r["dossier"] or r["record_key"] for r in instances_due()],
           DESCRIBE_PROMPT: [], RISK_FACTOR_PROMPT: []}
    described = set(proposal_rows(DESCRIBE_PROMPT))
    assessed = {r.get("mari_key") for path in PROPOSALS.glob(f"{RISK_FACTOR_PROMPT}.*.jsonl")
                for r in read_jsonl(path)
                if not risk_factor_row_problems(r)} if PROPOSALS.exists() else set()
    for inc, row in sorted(decide.canonical_rows(THIS).items()):
        if decide.incident_left(row) or row["incident_ma_decision"] != "yes":
            continue
        if split_key(row["record_key"]) not in described and not (
                row["actor_count_decision"] and row["interaction_kind_decision"]):
            due[DESCRIBE_PROMPT].append(inc)
        if inc not in assessed and not row["risk_factors_decision"]:
            due[RISK_FACTOR_PROMPT].append(inc)
    return due


def stage_proposals_due(names=True):
    """Say what proposals_due finds; with `names`, which incidents."""
    due = proposals_due()
    info("  ok    proposals-due: " + ", ".join(f"{k} {len(v)}" for k, v in due.items())
         + (" (/classify-incidents, calls 2 to 4)" if any(due.values()) else ""))
    if names:
        for prompt, keys in due.items():
            if keys:
                info(f"          {prompt}: {'; '.join(keys)}")
    return due


# ------------------------------------------------------------------ promote

class PromoteRefused(Exception):
    """promote_one will not scaffold this record; the message says why."""


def stage_promote(refs, force=False):
    records = latest_records()
    context = load_context()
    made = []
    for ref in refs:
        try:
            doc_id = promote_one(ref, records, context, made, force)
        except PromoteRefused as e:
            die(str(e))
        if doc_id:
            made.append(doc_id)
    if made:
        info("  note  a scaffold is not a record: fill every _pending_ section, verify "
             "against the primary source, and set multi_agent yourself.")
    return made


def promote_one(ref, records, context, made, force=False):
    """Scaffold the dossier of one record. Returns its id, or None when that dossier
    already exists. Raises PromoteRefused for a record it will not scaffold: the CLI
    turns that into die(); the review step reports it and goes on. `made` holds the
    ids made earlier in the same call, so two hand-added records do not share an id."""
    if re.fullmatch(MARI_PATTERN, ref):
        pair = mari_index()[1].get(ref)
        if pair is None:
            raise PromoteRefused(f"no record has the key {ref}")
        ref = record_key(*pair)
    if ":" not in ref:
        raise PromoteRefused(
            f"promote takes a MARI key or <source_id>:<record_id>, got {ref!r}")
    sid, rid = split_key(ref)
    rec = records.get((sid, rid))
    if rec is None:
        raise PromoteRefused(f"no record {ref}; run normalise first")
    flagged = queue_flags().get((sid, rid), True)
    scope = readiness(context.get((sid, rid)), flagged=flagged)["scope"]
    if scope["level"] == "not_ready" and not force:
        raise PromoteRefused(
            f"{ref} is not ready to classify ({scope['why']}). Enrich it first - "
            f"see versions/0.3/docs/context_layer.md - or pass --force to scaffold anyway.")
    # The record's own MARI key, given when it reached the decide-scope sheet; a record
    # promoted by hand without a verdict (a hand-added one) gets its key now.
    doc_id = mari_key_of((sid, rid)) or assign_mari_keys([(sid, rid)], "promote")[(sid, rid)]
    path = dossier_path(doc_id)
    if path.exists():
        info(f"  skip  {doc_id}: already exists")
        return None
    ok, precision = parse_iso(rec.get("date") or "")
    meta = {
        "mari_key": doc_id,
        "source_key": source_key(sid, rid),
        "title": rec.get("title") or "",
        "canonical_source": sid,
        "sources": [{"source_id": sid, "record_id": rid,
                     "url": rec.get("url", ""), "first_seen": TODAY}],
        "occurrence_date": rec.get("date") or "",
        "occurrence_date_precision": precision or "year",
        "first_seen": TODAY,
        "last_verified": "",
        "systems": [],
        "actor_count": "unclear",
        "interaction_kind": "unclear",
        "evidence_type": "",
        "multi_agent": False,
        "multi_agent_basis": "",
        "multi_agent_label_source": "",
        "ma_basis": "",
        "harm": "",
        "outcome": "review",
        "external_labels": rec.get("external_labels") or [],
        "failure_mode": None,
        "failure_mode_source": "",
        "instances": [],
        "instances_presumed": [],
        "checked_against": "not_checked",
    }
    pending = "_pending_"
    sections = {name: pending for name in SECTIONS}
    sections["What happened"] = rec.get("text") or pending
    sections["Sources"] = f"- {sid}: {rec.get('url', '')}"
    write_dossier(path, meta, sections)
    info(f"  ok    {doc_id}: scaffolded from {ref}")
    return doc_id


# ------------------------------------------------------------ review sheets
#
# The two sheets in versions/0.3/review/ and their logs are decide.py's. What stays here: the
# helpers both sheets use, the records' evidence columns sheet 1 shows, and read_log,
# which gives the rest of the pipeline the record decisions in the shape it reads. The
# rules never put anything in scope: a decision `in` is a person's.

NOTHING_LEFT = "(nothing is left on this sheet)"
# Decisions logged since the current update run began (an update run resets it): the
# review step can run more than once in a run, and says the total.
REVIEW_DECIDED = {"scope": 0, "edit": 0}
HAND_ADDED_REASON = "added by hand: in scope on the curator's word"


def natural(key):
    """Sort key: aiid:99 before aiid:1015."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(key))]


def read_log(kind):
    """A person's record decisions, in the shape the scope and promote logs had until
    0.2 (decide.py holds the real log, review/record_decisions_log.csv):

      scope    one row per record with a Gate MA decision: decision is in (its gates
               make it an incident or a hazard), out (Gate MA no, or out kept) or
               unclear (review: Gate MA unclear, or Gate H unclear); its newest
               decision only, from decide.record_decisions (0.2.5)
      promote  one row per duplicate_of or dossier decision: decision `yes` when the
               record was given an incident (new or an existing one), `no` when a
               person said it gets no dossier

    Each row carries record_key, from its MARI key."""
    _, by_key = mari_index()
    out = []
    if kind == "scope":
        stakes = ledger.read(LEDGER)
        for key, labels in decide.record_decisions(THIS).items():
            if "ma" not in labels:
                continue
            said = labels["ma"]
            result = decide.record_outcome(THIS, labels,
                                           stakes.get(key, {}).get("gate_stakes", ""))
            decision = ("in" if result in rules.ADMITTED else
                        "out" if result in ("out", "out_kept") else "unclear")
            out.append({**said, "decision": decision, "outcome": result,
                        "note": said.get("reason", ""), "record_key": key})
        return out
    for r in decide.read_log(THIS, "record"):
        if kind == "promote" and r["label"] in ("duplicate_of", "dossier"):
            decision = "no" if r["label"] == "dossier" else "yes"
        else:
            continue
        pair = by_key.get(r["mari_key"])
        out.append({**r, "decision": decision, "note": r.get("reason", ""),
                    "record_key": record_key(*pair) if pair else ""})
    return out


def newest_by_key(rows):
    """The newest row per record_key: the log is append-only, a later row wins."""
    return {r["record_key"]: r for r in rows if r.get("record_key")}


def scope_newest(records=None):
    """record_key -> the newest scope decision. A hand-added record is in scope on the
    curator's word, which is a person's verdict: it counts as decided `in` unless the
    log says otherwise."""
    rows = newest_by_key(read_log("scope"))
    records = latest_records() if records is None else records
    for sid, rid in records:
        if sid == MANUAL:
            key = record_key(sid, rid)
            rows.setdefault(key, {"record_key": key, "decision": "in",
                                  "reason": HAND_ADDED_REASON, "decided_on": "",
                                  "sheet_generated_on": ""})
    return rows


def rules_say(verdict):
    """What the rules would say about scope: in, out or unclear. Not a decision."""
    if verdict.get("gate_ma") == "curator":
        return "in"
    return {True: "in", False: "out"}.get(rules.labels_of(verdict).get("multi_agent"),
                                          "unclear")


def asks_a_person(verdict, gate):
    """Whether sheet 1 asks a person to judge this record. The sheet lists every record
    with no scope decision, so the ones the rules leave out can be sample-checked, but it
    asks only where a judgement matters: the rules would put the record in, or the
    model's confidence is low."""
    return rules_say(verdict) == "in" or (gate or {}).get("confidence") == "low"


def review_state(records=None):
    """What each sheet lists, from the files on disk: the keys, and what they rest on."""
    verdicts = read_verdicts()
    attested = dossier_source_refs()
    scope = scope_newest(records)
    promo = newest_by_key(read_log("promote"))
    keys = {record_key(*pair): pair for pair in verdicts}
    on_scope = sorted((k for k, p in keys.items() if k not in scope and p not in attested),
                      key=natural)
    on_promote = sorted((k for k, p in keys.items()
                         if scope.get(k, {}).get("decision") == "in"
                         and p not in attested
                         and promo.get(k, {}).get("decision") != "no"), key=natural)
    gates = proposal_rows("extract_gate")
    scope_ask = [k for k in on_scope if asks_a_person(verdicts[keys[k]], gates.get(keys[k]))]
    # Sheet 1 shows more than it asks: every record with a verdict, decided or not, and
    # every record a dossier cites, so a person can read what was extracted for each.
    # Only the rows in `scope` take a decision.
    shown = sorted(set(keys) | {record_key(*p) for p in attested}, key=natural)
    return {"verdicts": verdicts, "attested": attested, "scope_log": scope,
            "promote_log": promo, "scope": on_scope, "scope_ask": scope_ask,
            "scope_shown": shown, "promote": on_promote}


def cut(text, n=300):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def sheet_value(value):
    """A model answer as cell text: lists joined with '; ', booleans as true/false."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return "; ".join(str(v) for v in value)
    return str(value)


def reading_cell(fact):
    """One fact of a context row as cell text: status, then the reading, then the quote."""
    if not fact:
        return ""
    text = fact.get("status") or ""
    if fact.get("text"):
        text += f": {fact['text']}"
    if fact.get("quote"):
        text += f' | "{fact["quote"]}"'
    return text


def instances_cell(rows):
    """Instance proposals as cell text: id, confidence and quote (or why rejected)."""
    out = []
    for i in rows or []:
        what = i.get("quote") or i.get("why") or ""
        conf = f" {i['confidence']}" if i.get("confidence") else ""
        out.append(f"{i.get('instance_id', '')}{conf}" + (f': "{what}"' if i.get("quote")
                                                          else f": {what}" if what else ""))
    return "\n".join(out)


def dossiers_by_source():
    """(source_id, source_record_id) -> the frontmatter of the dossier that cites it."""
    out = {}
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        for s in meta.get("sources") or []:
            out[(s.get("source_id"), str(s.get("record_id")))] = meta
    return out


def scope_sheet_rows(state, records):
    gates = proposal_rows("extract_gate")
    inst = proposal_rows("assign_instances")
    context = load_context()
    dossiers = dossiers_by_source()
    asked, open_ = set(state["scope_ask"]), set(state["scope"])
    index = mari_index()
    rows = []
    for key in state["scope_shown"]:
        pair = split_key(key)
        v, rec, gate = state["verdicts"].get(pair, {}), records.get(pair, {}), gates.get(pair, {})
        ctx, prop, dos = context.get(pair) or {}, inst.get(pair) or {}, dossiers.get(pair)
        log = state["scope_log"].get(key) or {}
        ask = ("dossier" if pair in state["attested"] else "decided" if key not in open_
               else "yes" if key in asked else "check")
        say = rules_say(v) if v else ""
        labels = rules.labels_of(v)
        quotes = [q for q in (gate.get("quotes") or {}).values() if q][:2]
        answers = {}
        for field in MODEL_FIELDS:
            answers[field] = sheet_value(gate.get(field))
            if field in QUOTED_FIELDS:
                answers[f"{field}_quote"] = (gate.get("quotes") or {}).get(field, "")
        rows.append({
            **answers,
            "prompt": gate.get("prompt_id", "") + (f"@{gate['prompt_version']}"
                                                   if gate.get("prompt_version") else ""),
            "is_multiagent_attack_presumed": "yes" if gate and rules.is_security(gate) else "no",
            "presumption_fires": "yes" if gate and rules.presumption_fires(gate) else "no",
            "gate_ma": v.get("gate_ma", ""), "status": v.get("status", ""),
            "evidence_type": labels.get("evidence_type") or "",
            "failure_mode": labels.get("failure_mode") or "",
            "instances_presumed": "; ".join(labels.get("instances_presumed") or []),
            **key_fields(pair, index), "ask": ask,
            "title": rec.get("title", ""), "date": rec.get("date", ""),
            "url": rec.get("url", ""), "rules_say": say,
            "settled_by_rules": ("" if not v else "no" if v.get("status") == "review"
                                 else "yes"),
            "why_a_person": "; ".join(v.get("review_why") or []),
            "confidence": gate.get("confidence", ""),
            "counterfactual": rules.labels_of(v).get("counterfactual_resolved") or "",
            "by_presumption": "" if not v else "yes" if v.get("by_presumption") else "no",
            "key_quote": cut(" | ".join(quotes)),
            "decided": log.get("decision", ""), "decided_on": log.get("decided_on", ""),
            "decided_reason": log.get("reason", ""),
            "dossier_multi_agent": sheet_value(dos.get("multi_agent")) if dos else "",
            "dossier_failure_mode": (dos.get("failure_mode") or "") if dos else "",
            "dossier_instances": sheet_value(dos.get("instances")) if dos else "",
            "dossier_checked_against": (dos.get("checked_against") or "") if dos else "",
            "read_depth": best_depth(ctx) if ctx else "",
            "agent_count": ctx.get("agent_count", ""),
            **{f"{f}_reading": reading_cell((ctx.get("facts") or {}).get(f))
               for f in CONTEXT_FACTS},
            "instances_proposed": instances_cell(prop.get("instances")),
            "instances_rejected": instances_cell(prop.get("considered_and_rejected")),
            "instances_note": prop.get("uncertainty_reason", ""),
            "_pair": pair,
            "_order": ({"yes": 0, "check": 1, "decided": 2, "dossier": 3}[ask],
                       0 if say == "in" else 1 if v.get("status") == "review" else 2,
                       natural(key))})
    rows.sort(key=lambda r: r["_order"])
    return rows


# The model's answers to the extract_gate questions, in prompt order
# (versions/0.3/prompts/extract_gate.v7.md; harm_status since v7, absent from older
# answers). QUOTED_FIELDS also get a `<field>_quote` column.
MODEL_FIELDS = ["n_ai_agents", "agent_names", "interaction_present", "interaction_kind",
                "setting", "stakes", "environment_controlled_by",
                "single_agent_counterfactual", "multiplicity_role", "cooperation_occurred",
                "cooperation_expected", "objective_relation", "harm_status", "confidence",
                "uncertainty_reason"]
QUOTED_FIELDS = ["n_ai_agents", "agent_names", "interaction_present", "interaction_kind",
                 "setting", "stakes", "environment_controlled_by",
                 "single_agent_counterfactual", "multiplicity_role", "cooperation_occurred",
                 "cooperation_expected", "objective_relation", "harm_status"]
SCOPE_COLUMNS = (["mari_key", "source_id", "source_key", "ask", "title", "date", "url", "rules_say", "settled_by_rules",
                  "why_a_person", "confidence", "counterfactual", "by_presumption",
                  "key_quote", "decision", "reason",
                  "is_multiagent_attack_presumed", "presumption_fires", "gate_ma", "status", "evidence_type",
                  "failure_mode", "instances_presumed", "prompt"]
                 + [c for f in MODEL_FIELDS if f != "confidence"
                    for c in ([f, f"{f}_quote"] if f in QUOTED_FIELDS else [f])]
                 + ["decided", "decided_on", "decided_reason", "dossier_multi_agent",
                    "dossier_failure_mode", "dossier_instances", "dossier_checked_against",
                    "read_depth", "agent_count"]
                 + [f"{f}_reading" for f in CONTEXT_FACTS]
                 + ["instances_proposed", "instances_rejected", "instances_note"])


def clean(value):
    """Cell text: no control characters, and nothing that a spreadsheet program opening
    the CSV sheet would read as a formula."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value if value is not None else ""))
    return " " + text if text.startswith("=") else text


def stage_sheets(which=("records", "incidents")):
    """Write the review sheets again from the ledger, without reading them: nothing is
    decided, logged or rendered. What a person typed and no review has read yet is kept
    in its cells, so the next review reads it. A sheet open in a spreadsheet program is
    left alone: saving it there would undo the rewrite."""
    plan = {"records": (decide.RECORDS, decide.RECORDS_EDIT),
            "incidents": (decide.INCIDENTS, [f"{l}_decision" for l in decide.LABELS]
                          + list(decide.FACTS) + decide.NOTES)}
    for kind in which:
        cfg, editable = plan[kind]
        if decide.sheet_is_open(THIS, cfg):
            info(f"  warn  {cfg['file']} is open; close it and run sheets again")
            continue
        try:
            typed = decide.unread_edits(THIS, cfg, editable)
        except ValueError as e:
            info(f"  FAIL  {cfg['file']} cannot be read ({e}); not rewritten")
            continue
        if kind == "records":
            decide.write_records_sheet(THIS, latest_records(), typed)
        else:
            decide.write_incidents_sheet(THIS, typed)
        kept = f", keeping what you typed on {len(typed)} row(s)" if typed else ""
        info(f"  ok    {cfg['file']} written again from the ledger{kept}")


def stage_merge(gone, kept, reason):
    """Merge one incident into another on a person's word (decide.merge_incidents), then
    set the ledger and write both sheets again. What was typed on the sheets and not read
    yet is kept, except on the row of the incident that is gone."""
    for cfg in (decide.RECORDS, decide.INCIDENTS):
        if decide.sheet_is_open(THIS, cfg):
            die(f"{cfg['file']} is open; close it and run merge again")
    try:
        decide.merge_incidents(THIS, gone, kept, reason)
    except ValueError as e:
        die(f"not merged: {e}")
    decide.place_incidents(THIS)
    decide.write_decision_columns(THIS)
    decide.render(THIS)
    ledger_outcome()
    stage_sheets()


def stage_review():
    """The review step (decide.py), in order: read sheet 1 (scope, duplicate_of), make
    the dossiers of the records decided in and new, join the duplicates to their
    incident; place the incidents in the ledger; read sheet 2 (the incidents' labels and
    facts); write every dossier's frontmatter from the ledger; propose duplicates; set
    every record's stage, reason and in_index again; write both sheets again; say what
    is left."""
    decide.ensure_logs(THIS)
    records = latest_records()
    new_keys = assign_mari_keys(set(read_verdicts()) | {p for p in records if p[0] == MANUAL})
    if new_keys:
        info(f"  ok    gave {len(new_keys)} record(s) a MARI key "
             f"({min(new_keys.values())} to {max(new_keys.values())}) in "
             f"{MARI_KEYS.relative_to(ROOT)}")
    decided, fresh, unreadable = {"records": 0, "incidents": 0}, {}, set()
    typed = {}       # what was typed on refused sheet-2 rows, shown again
    sheets = {"records": decide.RECORDS, "incidents": decide.INCIDENTS}
    try:
        decided["records"], fresh = decide.read_records_sheet(THIS, records)
    except ValueError as e:
        unreadable.add("records")
        info(f"  FAIL  {decide.RECORDS['file']} cannot be read ({e}). It is left as it "
             f"is and not rewritten; fix or delete it.")
    n = decide.place_incidents(THIS, fresh)
    decide.write_decision_columns(THIS)
    try:
        decided["incidents"], typed = decide.read_incidents_sheet(THIS)
    except ValueError as e:
        unreadable.add("incidents")
        info(f"  FAIL  {decide.INCIDENTS['file']} cannot be read ({e}). It is left as "
             f"it is and not rewritten; fix or delete it.")
    rendered = decide.render(THIS)
    if rendered:
        info(f"  ok    wrote the labels and facts of {rendered} dossier(s) from the ledger")
    stage_dedupe()
    # the decisions just read move records between stages: the report and the map read
    # stage and in_index, so they are set again here, not only at index
    if LEDGER.exists():
        ledger_outcome()
    if "records" not in unreadable:
        decide.write_records_sheet(THIS, records)
    if "incidents" not in unreadable:
        decide.write_incidents_sheet(THIS, typed)
    state = decide.records_state(THIS, records)
    # sheet 2 holds the incidents not decided out or unclear
    on_sheet2 = [r for r in decide.canonical_rows(THIS).values() if not decide.incident_left(r)]
    open_labels = sum(1 for r in on_sheet2 if any(not r[f"{l}_decision"] for l in decide.LABELS))
    n = len(on_sheet2)
    for kind, k in (("records", "scope"), ("incidents", "edit")):
        REVIEW_DECIDED[k] += decided[kind]
    result = {"incidents_total": n}
    for kind, left in (("records", len(state)), ("incidents", open_labels)):
        result[kind] = {"decided": decided[kind], "left": left,
                        "path": str((REVIEW / sheets[kind]["file"]).relative_to(ROOT))}
    result["records"]["asked"] = sum(1 for v in state.values() if v in ("yes", "duplicate"))
    where = lambda kind: result[kind]["path"]
    info(f"  ok    records    decided this run {decided['records']:4d}   left "
         f"{len(state):4d} (asking you {result['records']['asked']})   {where('records')}")
    info(f"  ok    incidents  decided this run {decided['incidents']:4d}   with labels to "
         f"decide {open_labels:4d} of {n}   {where('incidents')}")
    stage_proposals_due(names=False)
    return result


def check_review_logs(records, problems, warnings):
    """How the record decisions agree with the incidents (decide.check_logs checks the
    logs themselves): an incident given to a record rests on a scope decision `in`, and
    no incident in scope rests on a record a person decided out."""
    scope = scope_newest(records)
    for key, row in sorted(newest_by_key(read_log("promote")).items()):
        if row["label"] == "duplicate_of" and scope.get(key, {}).get("decision") != "in":
            problems.append(f"versions/0.3/review/{decide.LOGS['record']}: {row['mari_key']} has "
                            f"duplicate_of {row['final']} but no newest scope decision `in`")
    real = newest_by_key(read_log("scope"))
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        for s in meta.get("sources") or []:
            key = record_key(s.get("source_id"), str(s.get("record_id")))
            decision = real.get(key, {}).get("decision")
            rel_d = path.relative_to(ROOT)
            said = f"{s.get('source_id')} {source_key(s.get('source_id'), s.get('record_id'))}"
            if decision == "out" and meta.get("multi_agent") is True:
                problems.append(f"{rel_d}: Gate MA yes, but the newest decisions for its "
                                f"source {said} leave it out. Decide again on sheet 1, or set "
                                f"incident_ma on sheet 2.")
            elif decision == "in" and meta.get("multi_agent") is False:
                warnings.append(f"{rel_d}: Gate MA no; the decisions for its source {said} "
                                f"made it an incident. The incident's decision is the later, "
                                f"fuller judgement.")


# ----------------------------------------------- the values a person types on a sheet
#
# How sheet 2 (decide.py) reads a fact a person changed: parse_edit, with the kind of
# value each field holds. Until 0.2 a third sheet edited the dossiers directly and named
# each field it set in the dossier's `set_by_person`; that key is no longer written, and
# check still validates it where an old dossier has it.

SET_BY_PERSON = "set_by_person"
# The dossier fields a person may set, and what kind of value each holds.
EDIT_FIELDS = {
    "title": "text", "multi_agent": "scope", "failure_mode": "choice",
    "instances": "list", "instances_presumed": "list", "evidence_type": "choice",
    "checked_against": "choice", "check_note": "text", "last_verified": "date",
    "actor_count": "text",
    "interaction_kind": "choice", "occurrence_date": "date", "systems": "list",
    "primary_url": "url", "primary_source_kind": "choice",
    "external_record_check": "choice", "external_record_departure": "text",
}
PERSON_SETTABLE = list(EDIT_FIELDS) + ["multi_agent_basis"]


def edit_choices():
    fms = [r["risk_id"] for r in read_csv(TAXONOMY / "risks.csv")
           if r["risk_id"].startswith("FM")]
    return {"multi_agent": ["true", "false", "unclear"], "failure_mode": fms,
            "evidence_type": EVIDENCE_TYPES, "checked_against": CHECKED_AGAINST,
            "interaction_kind": INTERACTION_KINDS, "primary_source_kind": SOURCE_KINDS,
            "external_record_check": RECORD_CHECKS}


def edit_text(field, value):
    """A dossier value as sheet text: the same value always gives the same text."""
    if field == "multi_agent":
        if value is True:
            return "true"
        if value is False:
            return "false"
        return str(value or "unclear")
    if EDIT_FIELDS.get(field) == "list":
        return "; ".join(str(v) for v in value or [])
    return "" if value is None else str(value)


def cell_text(value):
    """What a cell holds, as text, without the spaces around it. A CSV cell is text
    already; a date or a number (the test run's stand-ins, an older workbook) comes back
    as the text it was typed as."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_edit(field, text, choices):
    """Sheet text -> (dossier value, its sheet text). Raises ValueError."""
    kind = EDIT_FIELDS[field]
    if kind == "scope":
        if text.lower() not in choices[field]:
            raise ValueError(f"multi_agent {text!r} is not one of true, false, unclear")
        value = {"true": True, "false": False}.get(text.lower(), "unclear")
    elif kind == "choice":
        if not text and field == "failure_mode":
            value = None
        elif not text and field in ("primary_source_kind", "external_record_check"):
            value = ""          # blank: not yet said (external_record_check: not_checked)
        elif text not in choices[field]:
            raise ValueError(f"{field} {text!r} is not one of {', '.join(choices[field])}")
        else:
            value = text
    elif kind == "list":
        value = [p.strip() for p in text.split(";") if p.strip()]
        if field.startswith("instances"):
            value = [v.upper() for v in value]
    elif kind == "url":
        if text and (not text.startswith(("http://", "https://")) or " " in text):
            raise ValueError(f"{field} {text!r} is not a web address (http:// or https://)")
        value = text
    elif kind == "date":
        if not text and field == "last_verified":
            value = ""
        elif not parse_iso(text)[0]:
            raise ValueError(f"{field} {text!r} is not an ISO date (2026, 2026-06 or "
                             f"2026-06-18)")
        else:
            value = text
    elif field == "actor_count":
        if text.isdigit():
            value = int(text)
        elif ACTOR_AT_LEAST.match(text):
            value = text        # n+: at least n agents, when the source gives no count
        elif text.lower() == "unclear":
            value = "unclear"
        else:
            raise ValueError(f"actor_count {text!r} is not a whole number, a lower bound "
                             f"(100+) or unclear")
    else:
        if not text and field == "title":
            raise ValueError("title is empty")
        value = text
    return value, edit_text(field, value)


def add_to_section(body, name, text):
    """The body with `text` added as a paragraph at the end of section `name`. A section
    holding only the _pending_ placeholder is replaced."""
    m = re.search(rf"^## {re.escape(name)}[ \t]*\n", body, re.M)
    if not m:
        return None
    nxt = re.search(r"^## ", body[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(body)
    sec = body[m.end():end].strip()
    if sec == "_pending_":
        sec = ""
    new = "\n" + (sec + "\n\n" if sec else "") + text + "\n" + ("\n" if nxt else "")
    return body[:m.end()] + new + body[end:]


def section_text(body, name):
    """The text of section `name`, stripped; "" where the body has none."""
    m = re.search(rf"^## {re.escape(name)}[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    return m.group(1).strip() if m else ""


def to_history(body, what, text):
    """The body with `text`, no longer in force, kept word for word in ## Notes history."""
    if not text or text.startswith("_pending"):
        return body
    if not re.search(rf"^## {re.escape(HISTORY)}[ \t]*$", body, re.M):
        body = body.rstrip() + f"\n\n## {HISTORY}\n"
    return add_to_section(body, HISTORY, f"**{what}, replaced {TODAY}.**\n\n{text}")


def replace_notes(body, text):
    """The body with `text` as its ## Verification notes and the notes before it in
    ## Notes history; None where the body has no such section."""
    old = section_text(body, "Verification notes")
    m = re.search(r"^## Verification notes[ \t]*\n", body, re.M)
    if not m:
        return None
    nxt = re.search(r"^## ", body[m.end():], re.M)
    rest = body[m.end() + nxt.start():] if nxt else ""
    return to_history(body[:m.end()] + f"\n{text}\n" + (f"\n{rest}" if rest else ""),
                      "Verification notes", old)


# labels a note gives reasons for: a decision on one of them dates the note
NOTE_LABELS = ("failure_mode", "instances", "instances_presumed", "evidence_type",
               "attack_kind", "risk_factors")


def stale_note(inc, body, log):
    """What is out of date about a dossier's ## Verification notes, or "": a label the notes
    give reasons for was changed on sheet 2 after the newest date in them."""
    dates = re.findall(r"20\d\d-\d\d-\d\d", " ".join(
        re.findall(r"^Curator, .*?: ", section_text(body, "Verification notes"), re.M)))
    last, changed = {}, {}
    for r in log:
        if r["mari_key"] == inc and r["label"] in NOTE_LABELS:
            if r["label"] in last and last[r["label"]] != r["final"]:
                changed[r["label"]] = r["decided_on"]
            last[r["label"]] = r["final"]
    late = sorted(k for k, d in changed.items() if not dates or d > max(dates))
    return (f"{', '.join(late)} changed on sheet 2 after ## Verification notes was written; "
            f"write the note in force in input_verification_note") if late else ""


# -------------------------------------------------------------------- index

STAGES = [
    "1 Prefilter: not screened",
    "1 Prefilter: outside rater said no",
    "1 Prefilter: no rule queues it",
    "2 Reading: one agent or none",
    "2 Reading: not yet judged",
    "3 Rules: out, not decided by a person",
    "3 Rules: unsettled, not decided by a person",
    "3 Rules: in, awaiting a person",
    "4 Person: decided out",
    "4 Person: decided unclear",
    "5 Person: decided in, no dossier",
    "5 Person: decided in, awaiting duplicate_of",
    "6 Incident: out",
    "6 Incident: review",
    "7 Incident: in the index",
]


def rules_reason(v, g):
    """Why the rules leave a record out, unsettled or proposed in, from the verdict and
    the facts."""
    if rules_say(v) == "in":
        how = ("the curator added it" if v.get("gate_ma") == "curator"
               else "by the attack presumption" if v.get("by_presumption")
               else "the facts show interacting AI agents")
        return (f"The rules propose in ({how}); only a person's decision puts a record "
                f"in scope.")
    labels = rules.labels_of(v)
    n = rules.agent_count(g) if g else None
    cf = labels.get("counterfactual_resolved")
    if rules_say(v) == "out":
        if n is not None and n < 2:
            return f"The facts show fewer than two AI agents ({n}), so no agents interacted."
        if cf == "could":
            if g and rules.is_security(g) and g.get("multiplicity_role") == "incidental":
                return "The rules say out: the harm turned on one agent's capability."
            return "The rules say out: one capable agent could have produced this outcome."
        if not (g and rules.is_security(g)) and g.get("interaction_present") is not True:
            return "The rules say out: no interaction between AI agents is shown."
        return "The rules say out."
    return f"The rules could not settle scope ({', '.join(v.get('review_why') or []) or 'not settled'})."


def ledger_outcome(write=True):
    """Every record's stage, reason and in_index, from the ledger's other columns. One
    function, one place. With write=False the ledger is left as
    it is (check compares)."""
    rows = ledger.read(LEDGER)
    canon = decide.canonical_rows(THIS)
    verdicts = read_verdicts()
    gates = proposal_rows("extract_gate")
    frozen = read_frozen()
    records = latest_records()
    context = load_context()
    updates = {}
    for key, r in rows.items():
        pair = split_key(key)
        inc = r["incident_key"]
        if inc:
            c = canon.get(inc, {})
            # only decided gates put an incident in the index or out of it
            result = decide.incident_outcome(THIS, c)
            stage = {"incident": "7 Incident: in the index",
                     "hazard": "7 Incident: in the index",
                     "out": "6 Incident: out",
                     "out_kept": "6 Incident: out"}.get(
                result, "6 Incident: review")
            how = ("decided" if result else
                   f"not decided; proposed Gate MA {c.get('incident_ma_proposed') or 'nothing'}")
            decided = (f"Gate MA {c.get('incident_ma_decision') or 'none'}"
                     + (f", Gate H {c.get('incident_harm_decision') or 'none'}"
                        if c.get("incident_ma_decision") == "yes" else ""))
            why = (f"Incident {inc}, {result or 'undecided'}: {decided} ({how})"
                   + ("" if r["canonical"] == "true" else "; this record is a further source")
                   + ".")
            updates[key] = {"in_index": result in rules.ADMITTED, "outcome": result or "",
                            "stage": stage, "reason": why}
            continue
        rec = records.get(pair, {})
        # a person's decision comes first: it holds wherever the prefilter or the
        # reading would now leave the record
        result = decide.outcome(THIS, r["ma_decision"], r["harm_decision"], r["gate_stakes"])
        person = {
            "out": ("4 Person: decided out",
                    "A person decided Gate MA no: not a multi-agent failure."),
            "out_kept": ("4 Person: decided out",
                         "A person decided Gate MA yes and Gate H none: a multi-agent event "
                         "that did no harm and could not have; kept in the ledger."),
            "review": ("4 Person: decided unclear",
                       "A person decided the source was read and does not settle "
                       + ("Gate MA." if r["ma_decision"] == "unclear" else "Gate H.")),
        }.get(result) or ((("5 Person: decided in, no dossier",
                            f"Decided {result}, then given no dossier.")
                           if r["dossier_decision"] == "no" else
                           ("5 Person: decided in, awaiting duplicate_of",
                            f"Decided {result}; new incident or an existing one is not "
                            f"decided yet.")) if result in rules.ADMITTED else None)
        if person:
            stage, why = person
        elif r["queued"] != "true":
            if pair[0] == MA_SOURCE and r["date"] >= RECENT_FROM and outside_says_no(rec):
                stage, why = "1 Prefilter: outside rater said no", (
                    "An outside rater answered the multi-agent question no, and none said "
                    "yes or maybe; for 2024+ records the project acts on that answer.")
            elif pair[0] == MA_SOURCE and r["date"] < RECENT_FROM and key not in frozen:
                stage, why = "1 Prefilter: not screened", (
                    "Dated before 2024 and not on the frozen pre-2024 list, so the "
                    "pipeline never screened it.")
            else:
                stage, why = "1 Prefilter: no rule queues it", (
                    "Passed an earlier screen of discover, not the present one."
                    if (rec.get("meta") or {}).get("found_by") == "discover" else
                    "No prefilter rule queues it (not a recent AIID record, not on the "
                    "frozen list, not added by hand).")
        elif not r["rules_status"] and out_of_scope(
                verdict := readiness(context.get(pair), flagged=is_flagged(r["flags"]))):
            # the readiness rule, as the map applies it: a flagged record is never
            # dismissed on its record text alone (the flag rule)
            stage, why = "2 Reading: one agent or none", (
                ("No AI agent acts in the event." if r["read_agent_count"] == "none"
                 else "Only one AI agent acts in the event.")
                + f" A multi-agent incident needs two or more ({r['read_depth']} reading).")
        elif not r["rules_status"] and pair[0] != MANUAL:
            stage, why = "2 Reading: not yet judged", (
                f"Queued, but its reading is not complete: {verdict['scope']['why']}.")
        else:
            v = verdicts.get(pair)
            stage = {"out": "3 Rules: out, not decided by a person",
                     "in": "3 Rules: in, awaiting a person"}.get(
                rules_say(v) if v else None, "3 Rules: unsettled, not decided by a person")
            why = rules_reason(v, gates.get(pair, {})) if v else "No verdict."
        updates[key] = {"in_index": False, "outcome": result or "", "stage": stage,
                        "reason": why}
    if write:
        ledger.write(LEDGER, "outcome", updates)
    return updates


def ledger_stages():
    """{stage: records}, in STAGES order, from the ledger; empty before the first index."""
    if not LEDGER.exists():
        return {}
    counts = {}
    for r in ledger.read(LEDGER).values():
        if r["stage"]:
            counts[r["stage"]] = counts.get(r["stage"], 0) + 1
    return {s: counts[s] for s in STAGES if s in counts}


def stage_index():
    write_taxonomy_doc()
    if LEDGER.exists():
        decide.place_incidents(THIS)
        # the dossiers' labels are a copy of the ledger: written again here too, so a new
        # proposal (or a new label) reaches them without waiting for a review run
        rendered = decide.render(THIS)
        if rendered:
            info(f"  ok    wrote the labels and facts of {rendered} dossier(s) from the ledger")
        out = ledger_outcome()
        n_in = len({r["incident_key"] for k, r in ledger.read(LEDGER).items()
                    if r["in_index"] == "true"})
        info(f"  ok    ledger: stage and reason of {len(out)} records; {n_in} incidents in "
             f"the index")
    rows = index_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "incident_index.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["mari_key"])
        w.writeheader()
        w.writerows(rows)
    state = pipeline_state(rows)
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / "pipeline.json").write_text(
        json.dumps(state, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    info(f"  ok    index: {len(rows)} dossiers -> {path.relative_to(ROOT)}")
    import source_register
    register = source_register.write(TREE)
    if register:
        info(f"  ok    source register -> {register.relative_to(ROOT)}")
    return state


def index_rows():
    """One row per dossier, as the index table prints it."""
    rows = []
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        sources = meta.get("sources") or []
        rows.append({
            "mari_key": meta.get("mari_key", ""),
            "source_key": meta.get("source_key") or "",
            "title": meta.get("title", ""),
            "occurrence_date": meta.get("occurrence_date", ""),
            "date_precision": meta.get("occurrence_date_precision", ""),
            "canonical_source": meta.get("canonical_source", ""),
            "sources": ";".join(str(s.get("source_id")) for s in sources),
            "source_count": str(len(sources)),
            "evidence_type": meta.get("evidence_type", ""),
            "attack_kind": meta.get("attack_kind", ""),
            "actor_count": str(meta.get("actor_count", "")),
            "interaction_kind": meta.get("interaction_kind", ""),
            "multi_agent": str(meta.get("multi_agent", "")),
            "multi_agent_label_source": meta.get("multi_agent_label_source", ""),
            # Gate IN (0.2.5): what a Gate MA yes rests on, Gate H, and the outcome the
            # two give; an incident and a hazard are both in the index, counted apart
            "ma_basis": meta.get("ma_basis") or "",
            "harm": meta.get("harm") or "",
            "outcome": meta.get("outcome") or "",
            "external_label_count": str(len(meta.get("external_labels") or [])),
            "failure_mode": meta.get("failure_mode") or "",
            "instances": ";".join(meta.get("instances") or []),
            "instances_presumed": ";".join(meta.get("instances_presumed") or []),
            "risk_factors": ";".join(meta.get("risk_factors") or []),
            "risk_factors_presumed": ";".join(meta.get("risk_factors_presumed") or []),
            "checked_against": meta.get("checked_against", ""),
            "check_note": meta.get("check_note") or "",
            "primary_source_kind": meta.get("primary_source_kind") or "",
            "primary_url": meta.get("primary_url") or "",
            "external_record_check": meta.get("external_record_check") or "not_checked",
            "external_record_departure": meta.get("external_record_departure") or "",
            "first_seen": meta.get("first_seen", ""),
            "last_verified": meta.get("last_verified") or "",
            "path": str(path.relative_to(ROOT)),
        })
    rows.sort(key=lambda r: (r["occurrence_date"], r["mari_key"]))
    return rows


def pipeline_state(index_rows):
    reg = registry()
    records = latest_records()
    queue = read_queue()
    proposals = sum(len(read_jsonl(p)) for p in sorted(PROPOSALS.glob("*.jsonl"))) \
        if PROPOSALS.exists() else 0

    per_source = {}
    for (sid, _), _rec in records.items():
        per_source[sid] = per_source.get(sid, 0) + 1

    provenance = {"ours": 0, "external": 0, "machine": 0, "unlabelled": 0}
    for row in index_rows:
        src = row["multi_agent_label_source"]
        if not src:
            provenance["unlabelled"] += 1
        elif src == "ours":
            provenance["ours"] += 1
        elif src.startswith("classifier:"):
            provenance["machine"] += 1
        else:
            provenance["external"] += 1

    return {
        "generated": TODAY,
        "generated_at": datetime.now().isoformat(timespec="minutes"),
        "map": pipeline_map(reg, records, queue, proposals, index_rows),
        # The old workflow page draws `modes` as stage lists; the modes are gone, and
        # what an update visits depends only on --discover.
        "modes": {
            "update": ["sources", "records", "prefilter", "classify", "review",
                       "dossiers", "index"],
            "update --discover": ["sources", "records", "discover", "prefilter",
                                  "classify", "review", "dossiers", "index"],
        },
        "stages": [
            {"id": "sources", "label": "Sources", "count": len(reg),
             "detail": {r["role"]: sum(1 for x in reg.values()
                                       if x["role"] == r["role"]) for r in reg.values()}},
            {"id": "records", "label": "Records", "count": len(records),
             "detail": per_source},
            {"id": "discover", "label": "Discover", "count": sum(
                1 for r in reg.values() if r["role"] == "discovery"),
             "detail": {"implemented": sum(1 for r in reg.values()
                                           if r["role"] == "discovery"
                                           and r["adapter"] not in ("work_order", MANUAL)),
                        "manual": sum(1 for r in reg.values() if r["adapter"] == MANUAL),
                        "work_order": sum(1 for r in reg.values()
                                          if r["role"] == "discovery"
                                          and r["adapter"] == "work_order"
                                          and r["status"] != OFF)}},
            {"id": "prefilter", "label": "Prefilter", "count": len(queue),
             "detail": {**basis_counts(queue),
                        **{f"flagged {f}": n for f, n in flag_counts(queue).items()}}},
            {"id": "classify", "label": "Classify", "count": proposals,
             "detail": {"proposals": proposals}},
            {"id": "review", "label": "Review", "count": max(len(queue) - proposals, 0),
             "detail": {"awaiting": max(len(queue) - proposals, 0)}},
            {"id": "dossiers", "label": "Dossiers", "count": len(index_rows),
             "detail": {k: v for k, v in provenance.items() if v}},
            {"id": "index", "label": "Index", "count": len(index_rows),
             "detail": {}},
        ],
        "provenance": provenance,
        "sources": sorted(per_source),
        "incidents": index_rows,
        "queue": [{k: row.get(k, "") for k in
                   ("source_id", "source_record_id", "record_key", "date", "title",
                    "basis", "flags", "label_values", "keyword_terms", "url")} for row in queue],
        "registry": [{"source_id": r["source_id"], "name": r["name"],
                      "role": r["role"], "access_method": r["access_method"],
                      "adapter": r["adapter"], "status": r["status"],
                      "external_ma_label": r["external_ma_label"],
                      "reuse_status": r["reuse_status"]}
                     for r in sorted(reg.values(), key=lambda x: (x["role"], x["source_id"]))],
    }


# Where each step of the dataflow map keeps what it makes. Paths are relative to versions/0.3/.
# The map links to them, and marks any that do not exist yet.
MAP_ARTIFACTS = {
    "sources": [("The list of sources", "registry/sources.csv")],
    "discover": [("Where each site lists its pages", "registry/discovery_sites.csv"),
                 ("What it found, one folder per source", "raw/")],
    "fetch": [("Exact copies, as downloaded", "raw/aiid/")],
    "orders": [("The to-do notes", "state/work_orders.md")],
    "manual": [("Your write-ups, copied as given", "raw/manual/"),
               ("Their records", "records/manual.jsonl"),
               ("The curator's flag on each", "context/manual.jsonl")],
    "normalise": [("Records, one file per source", "records/")],
    "prefilter": [("The queue of candidates: column queued", "ledger/ledger.csv")],
    "outscope": [("The readings that settled it", "context/"),
                 ("The readiness report", "state/readiness.jsonl")],
    "readrec": [("Readings, one file per source", "context/"),
                ("The instructions the model follows", "prompts/enrich_context.v3.md")],
    "readsrc": [("Readings, one file per source", "context/"),
                ("The instructions the model follows", "prompts/enrich_context.v3.md")],
    "ready": [("The readiness report", "state/readiness.jsonl"),
              ("How the rule works", "docs/context_layer.md")],
    "taxonomy": [("The risk instances", "taxonomy/instances.csv"),
                 ("Risks, risk instances and their links", "taxonomy/")],
    "extract": [("The instructions the model follows", "prompts/extract_gate.v7.md"),
                ("Where its output will be saved", "proposals/")],
    "gate1": [("The written rule", "docs/definitions.md"),
              ("The rule in code", "pipeline/derive.py"),
              ("Where its answers are saved", "ledger/ledger.csv")],
    "gate2": [("The written rule", "docs/definitions.md"),
              ("The rule in code", "pipeline/derive.py"),
              ("Where its answers are saved", "ledger/ledger.csv")],
    "evtype": [("The four evidence types", "taxonomy/evidence_types.csv"),
               ("The rule in code", "pipeline/derive.py"),
               ("Where its answers are saved", "ledger/ledger.csv")],
    "instances": [("The named patterns", "taxonomy/instances.csv"),
                  ("The instructions the model follows", "prompts/assign_instances.v3.md"),
                  ("Where its output will be saved", "proposals/"),
                  ("Records in scope still without one", "state/instances_due.jsonl")],
    "proposals": [("The suggestions", "proposals/")],
    "scope": [("The sheet to fill in", "review/1_records.csv"),
              ("The decisions so far", "review/record_decisions_log.csv"),
              ("How to fill it in", "review/README.md")],
    "review": [("The sheet to fill in", "review/1_records.csv"),
               ("The decisions so far", "review/record_decisions_log.csv"),
               ("The incident files a person writes", "incidents/")],
    "dossiers": [("The incident files", "incidents/"),
                 ("The sheet for their labels and facts", "review/2_incidents.csv"),
                 ("Where the labels live", "ledger/ledger.csv")],
    "check": [("The program that runs the check", "pipeline/run.py")],
    "index": [("The finished table", "out/incident_index.csv")],
    "gold": [("The answer key", "gold/multiagent_gold.csv"),
             ("The worksheet used to judge it", "out/gold_review.html")],
    "score": [("The latest scores", "out/gate1_accuracy.json"),
              ("How to read them", "docs/gate1_accuracy.md")],
}


def queue_stage(row, ctx):
    """Where one queued record stands on the map's path, by the readiness rule.

      bypass        added by hand and ready on the curator's word: skips the reads
      unread        no reading at all: waits at "Read the record"
      oos_record    out of scope on its record text (unflagged, one agent or none)
      oos_source    out of scope on a reading deeper than the record
      wait_source   read at record depth only (or unreadable), not settled: waits
                    at "Read the source"
      unresolved    read deeper than the record, but a needed fact is still unread
      ready         scope ready or provisional: ready to judge
    """
    verdict = readiness(ctx, flagged=is_flagged(row.get("flags")))
    level = verdict["scope"]["level"]
    if row.get("basis") == BASIS_MANUAL and level in ("ready", "provisional") \
            and not out_of_scope(verdict):
        return "bypass", verdict
    if ctx is None:
        return "unread", verdict
    deeper = READ_DEPTH.index(best_depth(ctx)) > READ_DEPTH.index("record")
    if out_of_scope(verdict):
        return ("oos_source" if deeper else "oos_record"), verdict
    if not deeper:
        return "wait_source", verdict
    if level in ("ready", "provisional"):
        return "ready", verdict
    return "unresolved", verdict


def map_flow(reg, records, queue, context, index_rows, new_keys=None):
    """The record flow the map draws: one population, records, over all sources.

    Returns (nodes, checks, counts). Each node: `n` (its headline count), `in`, `out`
    (edges {to, n, label, branch}), `stop` (what ends here, finished), `held` (what
    waits here), `by_source` (the node's records per source), `groups` (breakdowns),
    `files` and `rule` (where the number comes from). A branch edge sends the same
    records on a second, descriptive path: it is not part of its source's split.
    `checks` lists every conservation equation with both sides.

    `new_keys`, {(source_id, source_record_id): "new" | "changed"}, are the records the
    last run loaded (run_new_records). Each node then also gets `run_new`, how many of
    them reached it, and `run_here`, those of them that stand at it now (it is the
    furthest box on their path), each with its title and the ledger's reason."""
    def by_source(keys):
        out = {}
        for sid, _ in keys:
            out[sid] = out.get(sid, 0) + 1
        return dict(sorted(out.items()))

    def rows(*pairs):
        return [{"label": p[0], "n": p[1], "tech": p[2] if len(p) > 2 else ""}
                for p in pairs]

    allkeys = set(records)
    manual_keys = {k for k in allkeys if k[0] == MANUAL
                   or ((records[k].get("meta") or {}).get("manual"))}
    fetched = allkeys - manual_keys
    attested = dossier_source_refs() & allkeys
    qrows = {row_pair(r): r for r in queue if row_pair(r) in allkeys}
    queued = set(qrows)
    to_dossier = attested - queued
    not_queued = allkeys - queued - to_dossier
    # the Fetch box's breakdown: which fetched records the pipeline looks at
    f_dossier = fetched & to_dossier
    f_recent = {k for k in fetched & queued if qrows[k].get("basis") == BASIS_RECENT}
    f_frozen = {k for k in fetched & queued if qrows[k].get("basis") == BASIS_FROZEN}
    f_old = {k for k in fetched & not_queued
             if k[0] == MA_SOURCE and records[k].get("date", "") < RECENT_FROM}
    f_said_no = {k for k in fetched & not_queued - f_old
                 if k[0] == MA_SOURCE and outside_says_no(records[k])}
    f_other = (fetched & not_queued) - f_old - f_said_no

    stage, verdicts_r = {}, {}
    for key, row in qrows.items():
        stage[key], verdicts_r[key] = queue_stage(row, context.get(key))
    at = lambda *names: {k for k, s in stage.items() if s in names}
    bypass = at("bypass")
    to_readrec = queued - bypass
    unread = at("unread")
    oos_record, oos_source = at("oos_record"), at("oos_source")
    wait_source, unresolved = at("wait_source"), at("unresolved")
    read_any = to_readrec - unread
    to_readsrc = read_any - oos_record
    src_ready = at("ready")
    read_deeper = to_readsrc - wait_source
    ready = src_ready | bypass

    gates = proposal_rows("extract_gate")
    extracted = {k for k in ready if k in gates}
    verdicts = read_verdicts()
    derived = {k for k in extracted if (verdicts.get(k) or {}).get("status") in rules.STATUSES}
    status_of = {k: verdicts[k]["status"] for k in derived}
    derived_att = derived & attested
    early = (queued & attested) - derived_att   # a dossier before reaching Decide scope

    # the person's two decisions (versions/0.3/review/): scope on sheet 1, promote on sheet 2.
    # A decision `in` has priority: the record goes on to Human review, and from there
    # to the dossiers. Then a record already in a dossier goes straight to the dossiers.
    # Of the rest, a decision `out` or `unclear` ends here, and the others are left.
    scope_log = scope_newest(records)
    promo_log = newest_by_key(read_log("promote"))
    decision = lambda k: (scope_log.get(record_key(*k)) or {}).get("decision")
    dec_in = {k for k in derived if decision(k) == "in"}
    a_only = derived_att - dec_in
    rest = derived - dec_in - a_only
    dec_out = {k for k in rest if decision(k) == "out"}
    dec_unc = {k for k in rest if decision(k) == "unclear"}
    left = rest - dec_out - dec_unc
    promoted = dec_in & attested
    promo_no = {k for k in dec_in - attested
                if (promo_log.get(record_key(*k)) or {}).get("decision") == "no"}
    review_left = dec_in - attested - promo_no
    rs = review_state(records)
    said = lambda k: rules_say(verdicts[k])

    # dossier facts, per record
    dossier_of, dmeta = {}, {}
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        dmeta[meta.get("mari_key", path.stem)] = meta
        for s in meta.get("sources") or []:
            dossier_of[(s.get("source_id"), str(s.get("record_id")))] = \
                meta.get("mari_key", path.stem)
    in_dossiers = to_dossier | derived_att
    # From the Dossiers box on, the map counts incidents, not records: the records
    # one dossier lists are one incident. Keyed (canonical source, mari_key), so
    # by_source counts each incident once, under its canonical source.
    d_keys = {(dmeta.get(m, {}).get("canonical_source") or "unknown", m)
              for m in {dossier_of[k] for k in in_dossiers if k in dossier_of}}
    # in the index: an incident or a hazard, the outcome of the two decided gates
    d_in = {d for d in d_keys if dmeta.get(d[1], {}).get("outcome") in rules.ADMITTED}
    d_haz = {d for d in d_in if dmeta.get(d[1], {}).get("outcome") == "hazard"}
    d_flagged = d_keys - d_in
    merged = len(in_dossiers) - len(d_keys)
    scope_word = {True: "in", False: "out"}
    d_scope = {"in": 0, "out": 0, "unclear": 0}   # per record, for the conservation check
    for k in in_dossiers:
        meta = dmeta.get(dossier_of.get(k), {})
        d_scope[scope_word.get(meta.get("multi_agent"), "unclear")] += 1
    # the same facts counted per dossier file, the unit a person reads
    f_outcome, f_ver, f_claude = {}, {}, 0
    for path in all_dossiers():
        meta, body = read_dossier(path)
        oc = meta.get("outcome") or "not decided"
        f_outcome[oc] = f_outcome.get(oc, 0) + 1
        v = meta.get("checked_against") or "not set"
        f_ver[v] = f_ver.get(v, 0) + 1
        f_claude += "Written by Claude" in (body or "")

    # risk instances: proposed only after a person decides scope. On the main path
    # they come between Decide scope and Human review, for the records decided in;
    # a person's in-scope dossier with no instances is due too (the Dossiers box).
    inst = proposal_rows("assign_instances")
    by_person = {k for k in in_dossiers
                 if dmeta.get(dossier_of.get(k), {}).get("multi_agent") is True
                 and dmeta.get(dossier_of.get(k), {}).get("multi_agent_label_source") == "ours"}
    in_scope = dec_in | by_person

    def inst_split(keys):
        has = {k for k in keys if k in inst}
        lst = {k for k in keys - has if dmeta.get(dossier_of.get(k), {}).get("instances")}
        return has, lst, keys - has - lst
    has_inst, listed, due = inst_split(in_scope)
    dec_has, dec_listed, dec_due = inst_split(dec_in)
    dos_has, dos_listed, dos_due = inst_split(by_person)
    due_rows = len(instances_due())

    def agent_count(k):
        return (context.get(k) or {}).get("agent_count") or "not said"

    depth_rows = {}
    for k in read_deeper:
        d = best_depth(context.get(k))
        depth_rows[d] = depth_rows.get(d, 0) + 1
    DEPTH_WORDS = {"secondary": "the database's own page, read in full; the article it cites not read",
                   "curator": "the curator's own write-up",
                   "primary_partial": "the original source, read in part",
                   "primary_full": "the original source, read in full"}
    conf = {}
    for k in extracted:
        c = gates[k].get("confidence") or "not given"
        conf[c] = conf.get(c, 0) + 1
    basis = basis_counts([qrows[k] for k in queued])
    flag_n = flag_counts([qrows[k] for k in queued])
    flagged = sum(1 for k in queued if is_flagged(qrows[k].get("flags")))
    levels = {}
    for k in src_ready:
        lv = verdicts_r[k]["scope"]["level"]
        levels[lv] = levels.get(lv, 0) + 1
    split ={s: sum(1 for k in derived if status_of[k] == s) for s in rules.STATUSES}
    # the attack presumption: on a settled "in" it decided the answer; on a review row it
    # only shapes the label the rules would give if a person confirmed the facts
    presumed = {s: sum(1 for k in derived if status_of[k] == s
                       and verdicts[k].get("by_presumption")) for s in rules.STATUSES}
    prompts_used = {}
    for k in derived:
        p = verdicts[k].get("prompt") or "not recorded"
        prompts_used[p] = prompts_used.get(p, 0) + 1

    # derive.py runs its rules in turn on each record: Gate IN (Gate MA, is it
    # multi-agent?, then Gate H, did it do harm?), then the evidence type (every record),
    # then Classification (only a record Gate MA let in). The map draws them in that
    # order; each box shows its own rule's answer, and the last one passes the rules'
    # final answers to Decide records.
    lab = {k: rules.labels_of(verdicts[k]) for k in derived}
    G1_WORDS = {"yes": "Yes: more than one agent was needed",
                "no": "No: one agent could have done it, or the agents did not act on each other",
                "unclear": "Unclear: a fact Gate MA turns on is unclear",
                "curator": "Added by hand: yes on the curator's word"}
    g1 = {}
    for k in derived:
        a = verdicts[k].get("gate_ma") or "not recorded"
        g1[a] = g1.get(a, 0) + 1
    MB_WORDS = {"shown": "Shown: the source shows the agents acting on each other",
                "presumed": "Presumed: an attack by several agents, what their number added "
                            "not reported"}
    mb = {}
    for k in derived:
        if verdicts[k].get("gate_ma") == "yes" and verdicts[k].get("ma_basis"):
            mb[verdicts[k]["ma_basis"]] = mb.get(verdicts[k]["ma_basis"], 0) + 1
    GH_WORDS = {"done": "Done: the failure did harm", "could": "Could: harm was possible, "
                "not done", "none": "None: no harm, and none was possible",
                "unclear": "Unclear: the source does not settle it",
                "not_ready": "Not read yet: the reading has not looked for harm"}
    gh = {}
    for k in derived:
        if verdicts[k].get("gate_ma") in ("yes", "curator"):
            a = verdicts[k].get("gate_h") or "not recorded"
            gh[a] = gh.get(a, 0) + 1
    OC_WORDS = {"incident": "Incident: multi-agent, harm done",
                "hazard": "Hazard: multi-agent, harm possible, not done",
                "out_kept": "Out, kept: multi-agent, no harm possible",
                "out": "Out: not multi-agent", "review": "Needs a person on Gate MA or Gate H"}
    oc = {}
    for k in derived:
        a = verdicts[k].get("outcome") or "not recorded"
        oc[a] = oc.get(a, 0) + 1
    # records with a rules' answer that the queue did not bring here: the box says so
    outside = set(verdicts) - derived
    oc_outside = {}
    for k in outside:
        a = verdicts[k].get("outcome") or "not recorded"
        oc_outside[a] = oc_outside.get(a, 0) + 1
    ET_WORDS = {"real_world": "Real world", "synthetic": "Synthetic: a simulation somebody built",
                "lab": "Lab: a narrow test", "theoretical": "Theoretical: an argument on paper",
                "none": "None: the facts do not settle it"}
    et = {}
    for k in derived:
        v = lab[k].get("evidence_type") or "none"
        et[v] = et.get(v, 0) + 1
    asked2 = {k for k in derived
              if lab[k].get("multi_agent") is True or verdicts[k].get("gate_ma") == "curator"}
    FM_WORDS = {"FM1": "FM1 Miscoordination", "FM2": "FM2 Conflict", "FM3": "FM3 Collusion",
                "none": "None of the three"}
    fm = {}
    for k in asked2:
        v = lab[k].get("failure_mode") or "none"
        fm[v] = fm.get(v, 0) + 1
    whys = {}
    for k in derived:
        for w in verdicts[k].get("review_why") or []:
            w = "confidence not high" if w.startswith("confidence") else w
            whys[w] = whys.get(w, 0) + 1
    WHY_WORDS = {"confidence not high": "The model was not highly confident",
                 "interaction_present": "Gate MA: unclear whether the agents acted on each other",
                 "single_agent_counterfactual": "Gate MA: unclear whether one agent could have done it",
                 "harm_status": "Gate H: unclear whether the failure did harm",
                 "harm unread": "Gate H: the reading has not looked for harm yet",
                 "cooperation_occurred": "Classification: unclear whether they cooperated",
                 "cooperation_expected": "Classification: unclear whether cooperation was expected",
                 "objective_relation": "Classification: unclear how their goals relate",
                 "evidence type not derivable": "Evidence type: the facts do not settle it"}

    def decided_as(k):
        if k in dec_in:
            return "in"
        if k in a_only:
            return "dossier"
        return decision(k) if k in dec_out | dec_unc else "left"

    cross = {}
    for k in derived:
        cross[(said(k), decided_as(k))] = cross.get((said(k), decided_as(k)), 0) + 1
    DECIDED_WORDS = {"in": "a person admitted it (incident or hazard)",
                     "out": "a person decided out", "unclear": "a person left it unclear",
                     "dossier": "already in a dossier", "left": "still to decide"}
    RULES_GATE_MA = {"in": "Gate MA yes", "out": "Gate MA no", "unclear": "Gate MA unclear"}
    cross_rows = [(f"The rules proposed {RULES_GATE_MA[r]}: {DECIDED_WORDS[d]}", cross[(r, d)],
                   f"rules_say {r}; {d}")
                  for r in ("in", "out", "unclear")
                  for d in ("in", "out", "unclear", "dossier", "left") if cross.get((r, d))]

    E = lambda to, keys, label, branch=False: {"to": to, "n": len(keys), "label": label,
                                               "branch": branch}
    nodes = [
        {"id": "fetch", "n": len(fetched), "origin": True, "in": len(fetched),
         "out": [E("normalise", fetched, "records collected")], "stop": [], "held": 0,
         "pop": fetched,
         "groups": [{"title": "Records per source", "rows": rows(
             *[(f"{sid}", n, f"records/{sid}.jsonl") for sid, n in by_source(fetched).items()])},
             {"title": "Which records the pipeline looks at",
              "note": f"AIID is fetched in full, but only incidents dated {RECENT_FROM} or "
                      "later are looked at, and of those only the ones no outside rater "
                      "has already answered \"no\" on: where an outside answer exists, it "
                      "is acted on. An earlier incident is looked at only if it is on the "
                      "frozen list: pre-2024 candidates analysed before 2026-11-17.",
              "rows": rows(
                  (f"Dated {RECENT_FROM} or later: queued as candidates", len(f_recent),
                   "queue_basis recent in ledger/ledger.csv"),
                  (f"Dated {RECENT_FROM} or later, an outside rater said not multi-agent",
                   len(f_said_no), "outside_says_no(): a Multiple AI Interaction label, none yes or maybe"),
                  ("Before 2024, on the frozen list: queued as candidates", len(f_frozen),
                   "basis frozen: registry/frozen_pre2024.csv"),
                  ("Already in a dossier: a dossier lists it as a source", len(f_dossier),
                   "dossier_source_refs()"),
                  ("Not looked at: before 2024 and not on the frozen list", len(f_old),
                   f"AIID, dated before {RECENT_FROM}, not queued in ledger/ledger.csv"),
                  *([("Not looked at: a source the prefilter does not queue", len(f_other),
                      "not queued in ledger/ledger.csv, not behind a dossier")] if f_other else []))}],
         "files": ["raw/aiid/", "records/<source>.jsonl", "registry/frozen_pre2024.csv"],
         "rule": "records of every source but manual: latest_records(). Looked at: "
                 f"AIID dated {RECENT_FROM} or later, or on registry/frozen_pre2024.csv"},
        {"id": "manual", "n": len(manual_keys), "origin": True, "in": len(manual_keys),
         "out": [E("normalise", manual_keys, "added by hand")], "stop": [], "held": 0,
         "pop": manual_keys, "groups": [],
         "files": ["raw/manual/", "records/manual.jsonl"],
         "rule": "records with source_id manual or meta.manual"},
        {"id": "normalise", "n": len(allkeys), "in": len(allkeys),
         "out": [E("prefilter", allkeys, "records")], "stop": [], "held": 0,
         "pop": allkeys, "groups": [],
         "files": ["records/<source>.jsonl"],
         "rule": "newest version of every (source_id, source_record_id): latest_records()"},
        {"id": "prefilter", "n": len(queued), "in": len(allkeys),
         "out": [E("dossiers", to_dossier, "already in a dossier"),
                 E("readrec", to_readrec, "candidates"),
                 E("ready", bypass, "added by hand: on the curator's word")],
         "stop": [s for s in (
             {"label": "not looked at: before 2024 and not on the frozen list (see Fetch)",
              "n": len(not_queued - f_said_no)},
             {"label": "an outside rater said not multi-agent (see Fetch)",
              "n": len(f_said_no)}) if s["n"]],
         "held": 0, "pop": allkeys,
         "groups": [
             {"title": "Candidates per source", "rows": rows(
                 *[(sid, n, "ledger/ledger.csv") for sid, n in by_source(queued).items()])},
             {"title": "Every record goes one of three ways", "rows": rows(
                 ("Already in a dossier: a dossier lists it as a source", len(to_dossier),
                  "dossier_source_refs() and not queued in ledger/ledger.csv"),
                 ("Queued as a candidate", len(queued), "queued true in ledger/ledger.csv"),
                 ("Not queued: before 2024 and not on the frozen list, or an outside "
                  "rater said not multi-agent", len(not_queued),
                  "neither in the queue nor behind a dossier"))},
             {"title": "Why each candidate was queued",
              "note": "Each candidate has exactly one reason, so these add up to the candidates.",
              "rows": rows(
                  (f"Recent: an AIID record dated {RECENT_FROM} or later that no outside rater answered no on",
                   basis.get(BASIS_RECENT, 0), "basis recent"),
                  ("Frozen: a pre-2024 record on the hand-kept list",
                   basis.get(BASIS_FROZEN, 0), "basis frozen: registry/frozen_pre2024.csv"),
                  ("Added by hand", basis.get(BASIS_MANUAL, 0), "basis manual"),
                  ("Found on a discovery source's site", basis.get(BASIS_FOUND, 0),
                   "basis found: discover.py"))},
             {"title": "Flagged",
              "note": "A flag never queues a record by itself. A record can carry both flags, so the two counts can add up to more than the flagged.",
              "rows": rows(
                  ("Tagged multi-agent by someone else", flag_n.get("label", 0), "flag label"),
                  ("Matched a keyword", flag_n.get("keyword", 0), "flag keyword"),
                  ("Flagged by a tag or a keyword: never dismissed on the record text alone",
                   flagged, "is_flagged(flags): flags is not empty"),
                  ("Not flagged", len(queued) - flagged, ""))}],
         "files": ["ledger/ledger.csv", "registry/frozen_pre2024.csv", "incidents/"],
         "rule": "stage_prefilter(): queued = recent AIID, frozen pre-2024 or manual; flagged = an outside label or a keyword; records behind a dossier are left out"},
        {"id": "readrec", "n": len(read_any), "in": len(to_readrec),
         "out": [E("outscope", oos_record, "screened out on the record text"),
                 E("readsrc", to_readsrc, "sent on to the source")],
         "stop": [], "held": len(unread), "held_label": "not read yet",
         "pop": to_readrec,
         "groups": [{"title": "Read so far", "rows": rows(
             ("Read: there is a reading", len(read_any), "a row in context/<source>.jsonl"),
             ("Not read yet", len(unread), "no context row"))},
             {"title": "What the reading of the record settled", "rows": rows(
                 ("Out of scope: one agent or none, and not flagged", len(oos_record),
                  "out_of_scope(readiness()) at depth record"),
                 ("Sent on: several agents, cannot tell, or flagged", len(to_readsrc),
                  "every other read record, including those already read deeper"))}],
         "files": ["context/<source>.jsonl", "ledger/ledger.csv"],
         "rule": "queued records, not added by hand; read = has a context row"},
        {"id": "readsrc", "n": len(read_deeper), "in": len(to_readsrc),
         "out": [E("outscope", oos_source, "screened out on the source"),
                 E("ready", src_ready, "ready for the questions")],
         "stop": [], "held": len(wait_source) + len(unresolved),
         "held_label": "waiting for a source reading",
         "pop": to_readsrc,
         "groups": [{"title": "Source read, by how deep", "rows": rows(
             *[(DEPTH_WORDS.get(d, d), n, d) for d, n in
               sorted(depth_rows.items(), key=lambda x: READ_DEPTH.index(x[0]))])},
             {"title": "Waiting here", "rows": rows(
                 ("Only the record text has been read", len(wait_source),
                  "best_depth() record or unreadable, not out of scope"),
                 ("Read deeper, but a needed fact is still unread", len(unresolved),
                  "readiness() scope not_ready at depth above record"))}],
         "files": ["context/<source>.jsonl"],
         "rule": "best_depth() above record: secondary, curator, primary_partial or primary_full"},
        {"id": "outscope", "n": len(oos_record) + len(oos_source),
         "in": len(oos_record) + len(oos_source), "out": [],
         "stop": [{"label": "screened out: one agent or none", "n": len(oos_record) + len(oos_source)}],
         "held": 0, "pop": oos_record | oos_source,
         "groups": [{"title": "Why, and on what reading", "rows": rows(
             ("No agent, on the record text", sum(1 for k in oos_record if agent_count(k) == "none"),
              "agent_count none, depth record"),
             ("One agent, on the record text", sum(1 for k in oos_record if agent_count(k) == "one"),
              "agent_count one, depth record"),
             ("No agent, confirmed from a source", sum(1 for k in oos_source if agent_count(k) == "none"),
              "agent_count none, depth above record"),
             ("One agent, confirmed from a source", sum(1 for k in oos_source if agent_count(k) == "one"),
              "agent_count one, depth above record"))}],
         "files": ["context/<source>.jsonl", "state/readiness.jsonl"],
         "rule": "out_of_scope(readiness()): agents stated, agent_count one or none"},
        {"id": "ready", "n": len(ready), "in": len(ready),
         "out": [E("extract", ready, "ready for the questions")], "stop": [], "held": 0,
         "pop": ready,
         "groups": [{"title": "How firm", "rows": rows(
             ("Original source read in full", levels.get("ready", 0), "scope ready"),
             ("Facts from a partial or secondary reading", levels.get("provisional", 0),
              "scope provisional"),
             ("Added by hand: Gate MA yes on the curator's word", len(bypass), "basis manual"))}],
         "files": ["state/readiness.jsonl"],
         "rule": "readiness() scope ready or provisional, not out at the reading"},
        {"id": "extract", "n": len(extracted), "in": len(ready),
         "out": [E("gate1", extracted, "facts extracted")], "stop": [],
         "held": len(ready - extracted), "held_label": "no facts extracted yet",
         "pop": ready,
         "groups": [{"title": "Model's confidence", "rows": rows(
             *[(c, n, f"confidence {c}") for c, n in sorted(conf.items())])}],
         "files": ["proposals/extract_gate.<date>.jsonl"],
         "rule": "distinct ready records with an extract_gate proposal: proposal_rows('extract_gate')"},
        {"id": "gate1", "n": len(derived), "in": len(extracted),
         "out": [E("evtype", derived, "Gate IN's answers")],
         "stop": [], "held": len(extracted - derived), "held_label": "derive not run on it yet",
         "pop": extracted,
         "groups": [{"title": "What this box counts",
                     "note": "The three counts below, Gate MA, Gate H and the outcome, cover "
                             "only the records that reached this box through the queue. "
                             "A record that went straight to a dossier (added by hand, or "
                             "from a source whose record a dossier already lists) also has "
                             "the rules' answers, and is not in them.",
                     "rows": rows(
             ("Records counted here: queued, read, extracted and derived", len(derived),
              "reached Gate MA through the queue"),
             ("Records with rules' answers that went straight to a dossier, not counted here",
              len(outside), "rules' answer, not queued"),
             *[("Of those, the rules proposed: " + OC_WORDS.get(a, a), n, f"not counted, outcome {a}")
               for a, n in sorted(oc_outside.items())])},
             {"title": "Gate MA's answer",
              "note": "Gate MA alone, before Gate H, the evidence type and "
                             "Classification. The rules' final answer, after all of them, "
                             "is on the Classification box.",
                     "rows": rows(
             *[(G1_WORDS.get(a, a), n, f"gate_ma {a}") for a, n in sorted(g1.items())])},
             {"title": "What a Gate MA yes rests on",
              "note": "Shown and presumed are counted apart wherever a count rests on Gate MA.",
              "rows": rows(*[(MB_WORDS.get(a, a), n, f"ma_basis {a}")
                             for a, n in sorted(mb.items())])},
             {"title": "Gate H's answer, for the records Gate MA let in",
              "note": "Gate H asks whether the failure did harm where it happened. It is "
                      "asked only past Gate MA; theoretical evidence is could by rule.",
              "rows": rows(*[(GH_WORDS.get(a, a), n, f"gate_h {a}")
                             for a, n in sorted(gh.items())])},
             {"title": "The outcome, by the matrix",
              "note": "Gate MA and Gate H together, as the rules would give them if a person "
                      "confirmed the facts. Incidents and hazards are admitted to the index; "
                      "a person decides both gates on the sheets.",
              "rows": rows(*[(OC_WORDS.get(a, a), n, f"outcome {a}")
                             for a, n in sorted(oc.items())])},
             {"title": "The attack presumption",
              "note": "An attack by many agents counts as Gate MA yes by default when the "
                      "source does not say what the number of agents added. These rows "
                      "rest on that default. A row that needs a person is not an answer: "
                      "it shows what the rules would say if a person confirmed the facts.",
              "rows": rows(
                  ("Settled yes by the presumption", presumed["in_scope"],
                   "status in_scope, by_presumption true"),
                  ("Needs a person; would be yes by the presumption if confirmed",
                   presumed["review"], "status review, by_presumption true"))},
             {"title": "Which prompt extracted the facts",
              "note": "Each answer rests on the facts of one extract_gate run. Older "
                      "answers keep the prompt version they were made with.",
              "rows": rows(*[(p, n, "verdict prompt") for p, n in sorted(prompts_used.items())])}],
         "files": ["ledger/ledger.csv", "pipeline/derive.py"],
         "rule": f"ledger/ledger.csv columns rules_gate_ma, rules_ma_basis, rules_gate_h, rules_outcome, rules {rules.RULES_VERSION}"},
        {"id": "evtype", "n": len(derived), "in": len(derived),
         "out": [E("gate2", derived, "with an evidence type, or none")],
         "stop": [], "held": 0, "pop": derived,
         "groups": [{"title": "Evidence type, by the rules",
                     "note": "Worked out for every record, in or out. On a record that "
                             "needs a person it is what the rules would give if the facts "
                             "were confirmed. None sends an in-scope record to a person.",
                     "rows": rows(
             *[(ET_WORDS.get(v, v), n, f"evidence_type {v}") for v, n in sorted(et.items())])}],
         "files": ["ledger/ledger.csv", "pipeline/derive.py"],
         "rule": "labels_of(verdict).evidence_type over the records Gate MA answered"},
        {"id": "gate2", "n": len(derived), "in": len(derived),
         "out": [E("scope", derived, "the rules' answers")],
         "stop": [], "held": 0, "pop": derived,
         "groups": [{"title": "Failure type, for the records Gate MA let in",
                     "note": "Classification runs on a record Gate MA let in, on one it would let in "
                             "once an unclear fact is confirmed, and on one added by hand; "
                             "the others pass through it unchanged.",
                     "rows": rows(
                         *[(FM_WORDS.get(v, v), n, f"failure_mode {v}") for v, n in sorted(fm.items())],
                         ("Not asked: Gate MA did not let it in", len(derived) - len(asked2),
                          "multi_agent not true"))},
                    {"title": "What the rules proposed",
                     "note": "The rules' final answer, after Gate IN, the evidence type and "
                             "Classification: the outcome. It goes to a person on the records "
                             "sheet as a proposal, never as a decision.",
                     "rows": rows(*[(OC_WORDS.get(a, a), n, f"outcome {a}")
                                    for a, n in sorted(oc.items())])},
                    {"title": "Why a person is needed",
                     "note": "A record can have several reasons, so these can add up to more "
                             "than the records that need a person.",
                     "rows": rows(*[(WHY_WORDS.get(w, w), n, f"review_why {w}")
                                    for w, n in sorted(whys.items(), key=lambda x: -x[1])])}],
         "files": ["ledger/ledger.csv", "pipeline/derive.py"],
         "rule": f"labels_of(verdict).failure_mode and status, rules {rules.RULES_VERSION}"},
        {"id": "scope", "n": len(derived), "in": len(derived),
         "out": [E("instances", dec_in, "decided in"),
                 E("dossiers", a_only, "already in a dossier")],
         "stop": [{"label": "decided out by a person", "n": len(dec_out)},
                  {"label": "can't tell: unclear", "n": len(dec_unc)}],
         "held": len(left), "held_label": "left to decide",
         "pop": derived,
         "groups": [{"title": "What the rules said, and what a person decided",
                     "note": "The rules never admit a record: only a person's decision "
                             "does. `The rules proposed` is a suggestion.",
                     "rows": rows(*cross_rows)},
                    {"title": "What the rules proposed", "rows": rows(
                        *[(OC_WORDS.get(a, a), n, f"outcome {a}")
                          for a, n in sorted(oc.items())])},
                    {"title": "The sheet", "rows": rows(
                        ("Rows on the sheet left to decide", len(rs["scope"]),
                         "review/1_records.csv"),
                        ("Of those, asking for your judgement", len(rs["scope_ask"]),
                         "ask = yes: the rules would put it in, or confidence is low"),
                        ("Decisions in the log, newest per record", len(
                            newest_by_key(read_log("scope"))), "review/record_decisions_log.csv"))}],
         "files": ["review/1_records.csv", "review/record_decisions_log.csv",
                   "ledger/ledger.csv"],
         "rule": "records with a derived label; decided = the newest scope row of "
                 "review/record_decisions_log.csv (a hand-added record counts as decided in); "
                 "run.py review reads the sheet"},
        {"id": "review", "n": len(dec_in), "in": len(dec_in),
         "out": [E("dossiers", promoted, "to an incident: a new dossier, or joined to one")],
         "stop": [{"label": "no dossier: a person said no", "n": len(promo_no)}],
         "held": len(review_left), "held_label": "awaiting duplicate_of",
         "pop": dec_in,
         "groups": [{"title": "Status", "rows": rows(
             ("Decided in by a person", len(dec_in), "newest scope decision in"),
             ("In an incident: a dossier lists the record", len(promoted),
              "duplicate_of new, or an incident's MARI key"),
             ("No dossier: a person said no", len(promo_no),
              "label dossier, no (0.1's promote no)"),
             ("Awaiting duplicate_of, on the records sheet", len(review_left),
              "review/1_records.csv"))}],
         "files": ["review/1_records.csv", "review/record_decisions_log.csv", "incidents/"],
         "rule": "records a person decided in; duplicate_of new makes the dossier, a MARI key "
                 "joins the record to that incident; run.py review reads the sheet"},
        {"id": "dossiers", "n": len(d_keys), "in": len(in_dossiers),
         "out": [E("check", d_keys, "one per incident, to the check")],
         "stop": [{"label": "merged: another source's report of an incident already counted",
                   "n": merged}], "held": 0, "pop": in_dossiers,
         "groups": [{"title": "Records and incidents",
                     "note": "A dossier is our file on one incident. One incident can be "
                             "told by several sources, so one dossier can list several "
                             "records. From here on the map counts incidents.",
                     "rows": rows(
                         ("Source records listed in a dossier", len(in_dossiers),
                          "dossier sources ∩ records"),
                         ("Unique incidents: dossiers", len(d_keys), "incidents/<mari_key>.md"),
                         ("Records merged into an incident already counted", merged,
                          "records - incidents"))},
             {"title": "Dossiers, by the outcome of the person's Gate IN decisions",
              "note": "Every dossier is a row of the index, whatever the outcome: an "
                      "\"out\" dossier records that someone looked, and why it was turned "
                      "away. Incidents and hazards are admitted and counted apart.",
              "rows": rows(
                  *[(DOSSIER_OUTCOME_WORDS.get(v, v), f_outcome[v],
                     f"incident_outcome {v} (ledger)")
                    for v in sorted(f_outcome, key=lambda v: (
                        list(DOSSIER_OUTCOME_WORDS).index(v)
                        if v in DOSSIER_OUTCOME_WORDS else 99))])},
             {"title": "Dossiers, by how well they were checked",
              "note": "What a person checked the dossier against: the primary source in "
                      "full or in part, or only a secondhand account. Not checked: not yet "
                      "checked facts.",
              "rows": rows(
                  *[(v.replace("_", " "), n, f"checked_against {v}")
                    for v, n in sorted(f_ver.items())],
                  ("Of all dossiers: written by Claude", f_claude,
                   "## Verification notes open with \"Written by Claude\""))},
             {"title": "Risk instances, for the records a person put in scope",
              "note": "Counted per record. A dossier in scope with no instances is on "
                      "the to-do list of /classify-incidents, call 2.",
              "rows": rows(
                  ("In scope in a person's dossier", len(by_person),
                   "dossier multi_agent true, ours"),
                  ("Risk instances proposed", len(dos_has), "assign_instances proposal"),
                  ("The dossier already lists them", len(dos_listed), "dossier instances"),
                  ("None yet", len(dos_due), "neither"))}],
         "files": ["incidents/", "review/2_incidents.csv", "ledger/ledger.csv"],
         "rule": "records listed in a dossier's sources, counted once per incident; their "
                 "labels and facts live in the ledger and are decided on sheet 2"},
        {"id": "check", "n": len(d_keys), "in": len(d_keys), "per": "incidents",
         "out": [E("index", d_keys, "passed the check")], "stop": [], "held": 0,
         "pop": d_keys, "groups": [],
         "files": ["pipeline/run.py"], "rule": "run.py check validates every dossier"},
        {"id": "index", "n": len(d_keys), "in": len(d_keys), "per": "incidents", "out": [],
         "stop": [{"label": "incidents and hazards: shown in the report", "n": len(d_in)},
                  {"label": "kept with an out or unclear outcome", "n": len(d_flagged)}],
         "held": 0, "pop": d_keys,
         "groups": [{"title": "Table", "rows": rows(
             ("Rows: one per incident", len(index_rows), "out/incident_index.csv"),
             ("Incidents: in the report", len(d_in - d_haz), "outcome: incident"),
             ("Hazards: in the report, counted apart", len(d_haz), "outcome: hazard"),
             ("Out, out kept or unclear: kept, not in the report", len(d_flagged),
              "outcome: out, out_kept or review"))},
             {"title": "Where every record ended", "note": "The ledger's stage column, set "
              "by run.py index: one stage per loaded record.", "rows": rows(
                  *[(s, n, "ledger stage") for s, n in ledger_stages().items()])}],
         "files": ["out/incident_index.csv", "ledger/ledger.csv"],
         "rule": "index_rows(): one row per dossier; ledger_outcome(): every record's stage"},
        {"id": "instances", "n": len(dec_has | dec_listed), "in": len(dec_in),
         "out": [E("review", dec_in, "to the duplicate_of decision")],
         "stop": [], "held": 0,
         "pop": dec_in,
         "groups": [{"title": "Records a person decided in", "rows": rows(
             ("Decided in on the records sheet", len(dec_in),
              "review/record_decisions_log.csv scope in"),
             ("Risk instances proposed", len(dec_has), "assign_instances proposal"),
             ("The dossier already lists them", len(dec_listed), "dossier instances"),
             ("None proposed yet", len(dec_due), "neither"))},
             {"title": "The to-do list", "rows": rows(
                 ("Rows in the to-do list, dossiers included (one per dossier, not per record)",
                  due_rows, "state/instances_due.jsonl"))}],
         "files": ["proposals/assign_instances.<date>.jsonl", "state/instances_due.jsonl"],
         "rule": "proposal_rows('assign_instances') over the records a person decided in"},
    ]
    run_flow(nodes, records, new_keys or {})
    for nd in nodes:
        nd["by_source"] = by_source(nd.pop("pop"))
        nd.setdefault("held_label", "")

    # conservation: per node, and the splits that the map states in words
    checks = []

    def check(text, lhs, rhs):
        checks.append({"eq": text, "lhs": lhs, "rhs": rhs, "ok": lhs == rhs})

    incoming = {}
    for nd in nodes:
        for e in nd["out"]:
            incoming[e["to"]] = incoming.get(e["to"], 0) + e["n"]
    for nd in nodes:
        if not nd.get("origin"):
            check(f"{nd['id']}: in = sum of the edges into it", nd["in"],
                  incoming.get(nd["id"], 0))
        outs = sum(e["n"] for e in nd["out"] if not e["branch"])
        stops = sum(s["n"] for s in nd["stop"])
        check(f"{nd['id']}: in = out + ends here + waiting", nd["in"],
              outs + stops + nd["held"])
        check(f"{nd['id']}: by source adds up", sum(nd["by_source"].values()), nd["in"])
    check("records = already in a dossier + queued + not queued", len(allkeys),
          len(to_dossier) + len(queued) + len(not_queued))
    check("queued = sent to reading + added by hand", len(queued),
          len(to_readrec) + len(bypass))
    check("read the record = read + not read yet", len(to_readrec),
          len(read_any) + len(unread))
    check("derived = incident + hazard + out kept + out + needs a person", len(derived),
          sum(oc.values()))
    check("derived = decided in + decided out + unclear + already in a dossier + left to decide",
          len(derived), len(dec_in) + len(dec_out) + len(dec_unc) + len(a_only) + len(left))
    check("left to decide = undecided rows on the decide-scope sheet", len(left),
          len(rs["scope"]))
    check("decided in = in an incident + no dossier + awaiting duplicate_of", len(dec_in),
          len(promoted) + len(promo_no) + len(rs["promote"]))
    stages = ledger_stages()
    if stages:
        check("ledger: every loaded record has one stage", len(allkeys), sum(stages.values()))
        check("ledger: one agent or none = out of scope on the map",
              stages.get("2 Reading: one agent or none", 0), len(oos_record) + len(oos_source))
        check("ledger: incidents in the index = incidents in scope on the map", len(d_in),
              len({r["incident_key"] for r in ledger.read(LEDGER).values()
                   if r["in_index"] == "true"}))
    check("in scope = proposed + already listed + waiting", len(in_scope),
          len(has_inst) + len(listed) + len(due))
    check("dossier verdicts add up", len(in_dossiers), sum(d_scope.values()))
    check("dossier files by outcome = dossiers", len(index_rows), sum(f_outcome.values()))
    # fails when a queued record got a dossier before reaching review: rerun prefilter
    check("records behind a dossier = the Dossiers box", len(attested), len(in_dossiers))
    check("incidents on the map = dossier files", len(d_keys), len(index_rows))

    counts = {"records": len(allkeys), "queued": len(queued),
              "not_queued": len(not_queued), "in_dossier_already": len(to_dossier),
              "read_record": len(read_any), "read_source": len(read_deeper),
              "out_of_scope": len(oos_record) + len(oos_source), "ready": len(ready),
              "extracted": len(extracted), "derived": len(derived),
              "dossier_records": len(in_dossiers), "incidents": len(d_keys),
              "incidents_in_scope": len(d_in), "in_scope": len(in_scope),
              "instance_records": len(has_inst), "promoted_early": len(early),
              "scope_decided_in": len(dec_in), "scope_decided_out": len(dec_out),
              "scope_decided_unclear": len(dec_unc), "scope_left": len(left),
              "review_left": len(review_left), "review_promoted": len(promoted),
              "review_not_promoted": len(promo_no),
              "verdict_split": dict(split), "verdict_prompts": dict(sorted(prompts_used.items()))}
    return nodes, checks, counts


# Boxes that are not a place a record can stand: they count incidents (check, index) or
# lie on a side path (instances). run_flow never puts a record at them.
RUN_FLOW_SKIP = {"check", "index", "instances"}

# The ledger stages where a record's way through the pipeline has ended: nothing more
# is done to it. At every other stage it waits for a person, a model or a step.
STAGES_ENDED = {
    "1 Prefilter: not screened", "1 Prefilter: outside rater said no",
    "1 Prefilter: no rule queues it", "2 Reading: one agent or none",
    "4 Person: decided out", "4 Person: decided unclear",
    "5 Person: decided in, no dossier", "6 Incident: out",
    "6 Incident: review", "7 Incident: in the index",
}


def run_flow(nodes, records, new_keys):
    """Mark on each flow node the records the last run loaded: `run_new`, how many
    reached the node, and `run_here`, the ones that stand at it now, the furthest node
    of the flow (in its order) whose records hold them. Each of those is `ended` (its
    ledger stage is in STAGES_ENDED) or `waiting`; `run_ended` and `run_waiting` count
    them. Called by map_flow while each node still has its `pop`."""
    if not new_keys:
        for nd in nodes:
            nd["run_new"], nd["run_here"] = 0, []
            nd["run_ended"] = nd["run_waiting"] = 0
        return
    marked = set(new_keys)
    at = {}
    for nd in nodes:
        if nd["id"] in RUN_FLOW_SKIP:
            continue
        for k in nd["pop"] & marked:
            at[k] = nd["id"]
    reasons = ledger.read(LEDGER) if LEDGER.exists() else {}
    for nd in nodes:
        nd["run_new"] = 0 if nd["id"] in RUN_FLOW_SKIP else len(nd["pop"] & marked)
        here = sorted((k for k, i in at.items() if i == nd["id"]),
                      key=lambda k: (k[0], k[1].zfill(12)))
        row = lambda k: reasons.get(record_key(*k)) or {}
        nd["run_here"] = [{
            "source_id": k[0], "source_key": row(k).get("source_key", ""),
            "kind": new_keys[k],
            "title": (records.get(k) or {}).get("title", "") or row(k).get("title", ""),
            "mari_key": row(k).get("mari_key", ""), "reason": row(k).get("reason", ""),
            "state": "ended" if row(k).get("stage") in STAGES_ENDED else "waiting"}
            for k in here]
        nd["run_ended"] = sum(1 for r in nd["run_here"] if r["state"] == "ended")
        nd["run_waiting"] = len(nd["run_here"]) - nd["run_ended"]


def last_run_log():
    """The newest retained update or test run log, whole; None when there is none."""
    logs = sorted(RUNS.glob("*.json")) if RUNS.exists() else []
    for p in reversed(logs):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return None


def run_new_records(log):
    """{(source_id, source_record_id): "new" | "changed"}: the records a run loaded.
    From the log's `new_records`, written by its normalise step. A log written before
    that existed, whose normalise step finished, falls back on the ledger's loaded_on:
    the records first loaded on the run's day (none of them changed ones)."""
    if not log:
        return {}
    got = log.get("new_records")
    if isinstance(got, dict):
        out = {}
        for kind in ("new", "changed"):
            for key in got.get(kind) or []:
                out[split_key(key)] = kind
        return out
    norm = next((s for s in log.get("steps") or [] if s.get("id") == "normalise"), {})
    if norm.get("state") != "done" or not LEDGER.exists():
        return {}
    day = str(log.get("id") or "")[:10]
    return {split_key(k): "new" for k, r in ledger.read(LEDGER).items()
            if r.get("loaded_on") == day}


def pipeline_map(reg, records, queue, proposals, index_rows):
    """The numbers the dataflow map (versions/0.3/pipeline/pipeline_flow.html) prints. Every
    count on the map is a number of records; `flow` carries them and `checks` the
    equations that must hold. See map_flow."""
    context = load_context()
    run_log = last_run_log()
    new_keys = run_new_records(run_log)
    flow, checks, counts = map_flow(reg, records, queue, context, index_rows,
                                    new_keys=new_keys)
    # the rules' answers over the records that reached Gate MA (the gate1 box), not every
    # verdict in the ledger: a verdict can outlive a record's readiness
    verdicts = dict(counts.get("verdict_split") or {s: 0 for s in rules.STATUSES})
    verdict_rows_all = len(read_verdicts())
    scope = {"in": 0, "out": 0, "unclear": 0}
    checked, failure_modes = {}, {}
    for path in all_dossiers():
        meta, _ = read_dossier(path)
        key = {True: "in", False: "out"}.get(meta.get("multi_agent"), "unclear")
        scope[key] += 1
        v = meta.get("checked_against", "")
        checked[v] = checked.get(v, 0) + 1
        fm = meta.get("failure_mode") or "none"
        if key == "in":
            failure_modes[fm] = failure_modes.get(fm, 0) + 1
    gold = {"rows": 0, "in": 0, "out": 0, "unclear": 0, "ceiling": None}
    gold_path = TREE / "gold" / "multiagent_gold.csv"
    if gold_path.exists():
        for row in read_csv(gold_path):
            gold["rows"] += 1
            if row.get("review_verdict") in gold:
                gold[row["review_verdict"]] += 1
    acc = OUT / "gate1_accuracy.json"
    if acc.exists():
        predictors = json.loads(acc.read_text(encoding="utf-8"))["predictors"]
        ceiling = predictors.get("ceiling_hand_curation") or {}
        gold["ceiling"] = ceiling.get("precision")
        gold["ceiling_n"] = ceiling.get("n")
        # the classifier score: model + rules on the gold rows. Its headline counts the
        # review items by the labels the rules would give if a person confirmed them;
        # `settled` is the rows the rules decided alone. Say which prompt it measured.
        classifier = predictors.get("classifier") or {}
        settled = predictors.get("classifier_settled") or {}
        run = json.loads(acc.read_text(encoding="utf-8")).get("classifier_run") or {}
        gold["classifier_precision"] = classifier.get("precision")
        gold["classifier_recall"] = classifier.get("recall")
        gold["classifier_n"] = classifier.get("n")
        gold["classifier_review_items"] = classifier.get("review_items", run.get("review_items"))
        gold["classifier_settled_n"] = settled.get("n")
        gold["classifier_settled_precision"] = settled.get("precision")
        gold["classifier_settled_recall"] = settled.get("recall")
        gold["classifier_rules"] = run.get("rules_version")
        m = re.search(r"(extract_gate)_v(\d+)", run.get("input") or "")
        gold["classifier_prompt"] = f"{m.group(1)}.v{m.group(2)}" if m else None
        gold["classifier_input"] = run.get("input")
    per_source = {}
    for (sid, _rid) in records:
        per_source[sid] = per_source.get(sid, 0) + 1
    return {
        "sources": len(reg),
        "sources_fetchable": sum(1 for r in reg.values()
                                 if r["role"] != "reference" and r["adapter"] != MANUAL),
        "sources_reference": sum(1 for r in reg.values() if r["role"] == "reference"),
        "sources_automatic": sum(1 for r in reg.values() if r["adapter"] == "aiid"),
        "sources_sites": sum(1 for r in reg.values() if r["adapter"] == SITE),
        "sources_by_hand": sum(1 for r in reg.values()
                               if r["adapter"] == "work_order" and r["status"] != OFF),
        "sources_unbuilt": sum(1 for r in reg.values()
                               if r["adapter"] in ("forummagnum", "companyscope")),
        "records": len(records), "records_by_source": per_source,
        "queue": len(queue), "queue_basis": basis_counts(queue),
        "queue_flags": flag_counts(queue),
        "flow": flow, "checks": checks, "flow_counts": counts,
        "sources_with_records": len(per_source),
        "manual": per_source.get(MANUAL, 0),
        "prefilter_rules": {
            "keywords": list(KEYWORD_TERMS), "recent_from": RECENT_FROM,
            "label_values": sorted(MA_POSITIVE),
            "where": f"versions/0.3/pipeline/run.py:{inspect.getsourcelines(stage_prefilter)[1]}"},
        "aiid_snapshot": aiid_snapshot(),
        "gate_proposals": len(proposal_rows("extract_gate")),
        "instance_proposals": len(proposal_rows("assign_instances")),
        "verdicts": verdicts,
        "verdict_rows_all": verdict_rows_all,
        "verdict_prompts": counts.get("verdict_prompts") or {},
        "verdicts_rules": rules.RULES_VERSION,
        "instances_due": len(instances_due()),
        "dossiers": len(all_dossiers()), "dossier_scope": scope,
        "dossier_checked_against": checked, "dossier_failure_modes": failure_modes,
        "risks": len(read_csv(TAXONOMY / "risks.csv")),
        "instances": len(read_csv(TAXONOMY / "instances.csv")),
        "instances_by_provenance": count_by(read_csv(TAXONOMY / "instances.csv"), "provenance"),
        "dossiers_by_canonical": count_by([read_dossier(p)[0] for p in all_dossiers()],
                                          "canonical_source"),
        "gold": gold,
        "last_run": last_run_summary(run_log, new_keys),
        "waits": waits_now(flow),
        "artifacts": {node: [{"label": label, "path": newest_prompt(path),
                              "exists": (TREE / newest_prompt(path)).exists()}
                             for label, path in items]
                      for node, items in MAP_ARTIFACTS.items()},
    }


def count_by(rows, field):
    """How many rows hold each value of `field`; a missing value counts as "not set"."""
    out = {}
    for row in rows:
        v = str(row.get(field) or "not set")
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


def newest_prompt(path):
    """A prompt path `prompts/<id>.vN.md` turned into the newest version of that prompt on
    disk, so the map never names a version that has been replaced. Other paths as given."""
    m = re.fullmatch(r"prompts/(.+)\.v\d+\.md", path)
    if not m:
        return path
    found = [(int(re.search(r"\.v(\d+)\.md$", p.name).group(1)), p.name)
             for p in (TREE / "prompts").glob(f"{m.group(1)}.v*.md")
             if re.search(r"\.v(\d+)\.md$", p.name)]
    return f"prompts/{max(found)[1]}" if found else path


# The boxes where records can wait, in map order: who moves them on, what is missing, how.
WAITS = [
    ("readrec", "Claude", "record text not read yet", "/classify-incidents"),
    ("readsrc", "Claude", "source not read yet", "/classify-incidents"),
    ("extract", "Claude", "facts not extracted yet", "/classify-incidents"),
    ("gate1", "script", "rules not run yet", "run.py derive"),
    ("scope", "you", "fill in versions/0.3/review/1_records.csv", "run.py review"),
    ("instances", "Claude", "risk instances not proposed yet", "/classify-incidents"),
    ("review", "you", "fill in duplicate_of in versions/0.3/review/1_records.csv", "run.py review"),
]


def waits_now(flow):
    """Where work waits now, counted from today's files and not from a run's log. A box's
    number is what it holds back, with two exceptions: Decide records counts only the rows
    sheet 1 asks about (ask = yes), and instances the to-do list."""
    count = {f["id"]: f.get("held", 0) for f in flow}
    count["scope"] = len(review_state()["scope_ask"])
    count["instances"] = len(instances_due())
    return [{"node": node, "n": count[node], "who": who, "text": text, "command": command}
            for node, who, text, command in WAITS if count.get(node)]


def last_run_summary(log, new_keys=None):
    """The newest retained run log, as the map shows it: its id, state, options, when it
    ended, and how many records it loaded (`new`, `changed`, and whether that was read
    from the log or, for an older log, from loaded_on)."""
    if not log:
        return None
    new_keys = new_keys or {}
    return {"id": log.get("id"), "state": log.get("state"), "test": bool(log.get("test")),
            "options": log.get("options") or {},
            "started": log.get("started") or log.get("id"),
            "ended": log.get("ended") or log.get("started"),
            "new": sum(1 for v in new_keys.values() if v == "new"),
            "changed": sum(1 for v in new_keys.values() if v == "changed"),
            "new_from": "log" if isinstance(log.get("new_records"), dict) else "loaded_on"}


def aiid_snapshot():
    """Is there an AIID snapshot to reuse, from when, and how big."""
    src = RAW / "aiid"
    path = src / "incidents.jsonl"
    if not path.exists():
        return {"present": False, "fetched": "", "records": 0}
    with open(path, encoding="utf-8") as f:
        n = sum(1 for line in f if line.strip())
    fetched = aiid_fetched_at(src) if (src / "FETCHED.md").exists() else ""
    return {"present": True, "fetched": fetched, "records": n}


# -------------------------------------------------------------------- check

def stage_check():
    problems = []
    reg = registry()
    records = latest_records()
    seen_ids = set()

    frozen_rel = frozen_path().relative_to(ROOT)
    seen_frozen = set()
    for n, row in enumerate(read_frozen().values(), 1):
        key = row.get("record_key", "")
        pair = (row.get("source_id"), str(row.get("source_record_id")))
        if key != record_key(*pair):
            problems.append(f"{frozen_rel}: record_key {key!r} does not match its "
                            f"source_id and source_record_id")
        if key in seen_frozen:
            problems.append(f"{frozen_rel}: duplicate record_key {key!r}")
        seen_frozen.add(key)
        if pair not in records:
            problems.append(f"{frozen_rel}: {key} resolves to no record")
        elif records[pair].get("date", "") >= RECENT_FROM:
            problems.append(f"{frozen_rel}: {key} is dated {RECENT_FROM} or later, so it "
                            f"is queued as recent and does not belong on the frozen list")

    # --- every dossier, one at a time (check_dossier) -----------------------
    context = load_context()
    env = check_env(records, reg, context)
    warnings = []
    for path in all_dossiers():
        meta, body = read_dossier(path)
        doc_id = meta.get("mari_key", "")
        if doc_id in seen_ids:
            problems.append(f"{path.relative_to(ROOT)}: duplicate mari_key {doc_id!r}")
        seen_ids.add(doc_id)
        p, w = check_dossier(path, meta, body, env)
        problems.extend(p)
        warnings.extend(w)
    check_mari_registry(problems)

    # --- keys, hashes and provenance on every file row ---------------------
    problems.extend(check_rows())

    # --- the context layer -------------------------------------------------
    for (sid, rid), ctx in sorted(context.items()):
        where = f"versions/0.3/context/{sid}.jsonl {rid}"
        if (sid, rid) not in records:
            problems.append(f"{where}: no such record")
        if ctx.get("agent_count") not in AGENT_COUNTS:
            problems.append(f"{where}: agent_count {ctx.get('agent_count')!r} "
                            f"not in {AGENT_COUNTS}")
        if not ctx.get("read"):
            problems.append(f"{where}: no `read` entry; a context row records a reading")
        for r in ctx.get("read") or []:
            if r.get("depth") not in READ_DEPTH:
                problems.append(f"{where}: read depth {r.get('depth')!r} not in {READ_DEPTH}")
            elif r.get("depth") == "curator" and ctx.get("manual") is not True:
                problems.append(f"{where}: read depth 'curator' belongs to a manual row; "
                                f"this row has no `manual: true`")
        method = str((ctx.get("provenance") or {}).get("method", ""))
        # a harm pass copies the other seven facts from the earlier row unchanged
        # (enrich_context v3); facts_from names that row's method, and facts copied
        # from a seeded row keep its exemption from quotes
        facts_from = str((ctx.get("provenance") or {}).get("facts_from", ""))
        if "manual" in ctx:
            rec = records.get((sid, rid)) or {}
            if ctx["manual"] is not True:
                problems.append(f"{where}: manual is {ctx['manual']!r}; it is true or absent")
            elif sid != MANUAL or not (rec.get("meta") or {}).get("manual"):
                problems.append(f"{where}: manual is true but the record is not a "
                                f"manual record")
            elif method != "manual":
                problems.append(f"{where}: a manual row has provenance method "
                                f"{method!r}, not 'manual'")
        for name in CONTEXT_FACTS:
            f = (ctx.get("facts") or {}).get(name)
            if f is None and name in LATER_FACTS:
                continue        # a reading made before the fact was asked for: unread
            if f is None or f.get("status") not in FACT_STATUS:
                problems.append(f"{where}: fact {name!r} is missing or has no valid status")
            elif (f["status"] == "stated" and not f.get("quote")
                  and not method.startswith("seeded:") and method != "manual"
                  and not (name != "harm" and facts_from.startswith("seeded:"))):
                problems.append(f"{where}: fact {name!r} is stated with no quote")

    # --- the person's decision logs (versions/0.3/review/) --------------------------
    check_review_logs(records, problems, warnings)
    # --- the ledger (versions/0.3/ledger/ledger.csv) ---------------------------------
    check_ledger(records, problems, warnings)
    # --- the code list (versions/0.3/docs/taxonomy.md), made from versions/0.3/taxonomy/ -------
    attacks = [r["attack_kind"] for r in read_csv(TAXONOMY / "attack_kinds.csv")]
    if attacks != ATTACK_KINDS:
        problems.append(f"{(TAXONOMY / 'attack_kinds.csv').relative_to(ROOT)}: lists "
                        f"{', '.join(attacks)}; the pipeline allows {', '.join(ATTACK_KINDS)}")
    for name, col, allowed in (("source_kinds.csv", "source_kind", SOURCE_KINDS),
                               ("external_record_checks.csv", "external_record_check",
                                RECORD_CHECKS)):
        listed = [r[col] for r in read_csv(TAXONOMY / name)]
        if listed != allowed:
            problems.append(f"{(TAXONOMY / name).relative_to(ROOT)}: lists "
                            f"{', '.join(listed)}; the pipeline allows {', '.join(allowed)}")
    kinds = [r["interaction_kind"] for r in read_csv(TAXONOMY / "interaction_kinds.csv")]
    if kinds != INTERACTION_KINDS:
        problems.append(f"{(TAXONOMY / 'interaction_kinds.csv').relative_to(ROOT)}: lists "
                        f"{', '.join(kinds)}; the pipeline allows "
                        f"{', '.join(INTERACTION_KINDS)}")
    for path in sorted(PROPOSALS.glob("assign_instances.*.jsonl")) if PROPOSALS.exists() else []:
        for row in read_jsonl(path):
            for p in instance_row_problems(row):
                problems.append(f"{path.relative_to(ROOT)}: {row.get('record_key')}: {p}")
    for path in sorted(PROPOSALS.glob(f"{RISK_FACTOR_PROMPT}.*.jsonl")) if PROPOSALS.exists() else []:
        for row in read_jsonl(path):
            for p in risk_factor_row_problems(row):
                problems.append(f"{path.relative_to(ROOT)}: {row.get('mari_key')}: {p}")
    live = {r["instance_id"] for r in read_csv(TAXONOMY / "instances.csv")}
    for iid in sorted(set(retired_instances()) & live):
        problems.append(f"{(TAXONOMY / 'instances_retired.csv').relative_to(ROOT)}: {iid} is "
                        f"retired and still in instances.csv")
    if not TAXONOMY_DOC.exists() or TAXONOMY_DOC.read_text(encoding="utf-8") != taxonomy_doc():
        warnings.append(f"{TAXONOMY_DOC.relative_to(ROOT)} differs from "
                        f"{TAXONOMY.relative_to(ROOT)}/; run index or viz to write it again")
    for wline in warnings:
        info(f"  warn  {wline}")

    if problems:
        for p in problems:
            info(f"  FAIL  {p}")
        info(f"check failed: {len(problems)} problem(s) over "
             f"{len(all_dossiers())} dossier(s)")
        return 1
    info(f"  ok    check: {len(all_dossiers())} dossiers, no problems")
    return 0


def ledger_lags(owner, want, rows):
    """The records whose `owner` columns differ from `want` (record_key -> {column:
    value}, as the step would write them); a row `want` leaves out should be blank."""
    cols = [c for c in ledger.OWNERS[owner] if c != ledger.KEY]
    differ = []
    for k, r in rows.items():
        w = want.get(k)
        if any(r[c] != (ledger.cell(w.get(c)) if w is not None else "") for c in cols):
            differ.append(k)
    return sorted(differ, key=natural)


# Where each value of a derive.py verdict is kept in the ledger (plan_0.2.5.md § 5, the
# guard): a key the rules return with no column here would be lost on its way.
VERDICT_COLUMNS = {"status": "rules_status",
                   "gate_ma": "rules_gate_ma", "ma_basis": "rules_ma_basis",
                   "gate_h": "rules_gate_h", "gate_h_basis": "rules_gate_h_basis",
                   "outcome": "rules_outcome", "review_why": "rules_why_a_person",
                   "by_presumption": "rules_by_presumption", "rules_version": "rules_version"}
LABEL_COLUMNS = {"multi_agent": "ma_proposed", "counterfactual_resolved": "rules_counterfactual",
                 "evidence_type": "rules_evidence_type", "failure_mode": "rules_failure_mode",
                 "instances_presumed": "rules_instances_presumed"}


def check_derive_guard(problems):
    """No value the rules give is lost on its way to the ledger. Every key of a verdict and
    of its labels has a derive column; and a verdict written to the ledger's columns and
    read back (derive_columns, verdict_of) is the verdict, for every cell of the outcome
    matrix and both kinds of Gate H basis."""
    own = set(ledger.OWNERS["derive"])
    for col in list(VERDICT_COLUMNS.values()) + list(LABEL_COLUMNS.values()):
        if col not in own:
            problems.append(f"ledger: {col} is named for a verdict value but is no derive "
                            f"column")
    samples = []
    for ma in ({}, {"single_agent_counterfactual": "could"},
               {"single_agent_counterfactual": "unclear"}):
        for h in ("done", "could", "none", "unclear"):
            samples.append(rules._row(harm_status=h, **ma))
    samples += [rules._row(), rules._row(setting="none"), rules._row(source_id="manual"),
                rules._row(multiplicity_role="unreported", n_ai_agents=None,
                           single_agent_counterfactual="unclear", objective_relation="opposing")]
    for n, gate in enumerate(samples):
        v = rules.derive(gate)
        keys = set(v) - {"labels", "labels_if_confirmed"}
        lost = sorted(keys - set(VERDICT_COLUMNS)) \
            + sorted(set(rules.labels_of(v)) - set(LABEL_COLUMNS))
        if lost:
            problems.append(f"ledger: the rules return {', '.join(lost)}, which no ledger "
                            f"column keeps")
            break
        cols = {c: ledger.cell(x) for c, x in derive_columns(gate, v).items()}
        row = {c: "" for c in ledger.COLUMNS}
        row.update(cols)
        back = verdict_of(f"{gate['source_id']}:{n}", row)
        for key in keys:
            want, got = v[key], back.get(key)
            if ledger.cell(want) != ledger.cell(got):
                problems.append(f"ledger: {key} {want!r} reads back from the ledger as "
                                f"{got!r} (sample {n})")
        if rules.labels_of(v) != rules.labels_of(back):
            problems.append(f"ledger: the labels {rules.labels_of(v)} read back as "
                            f"{rules.labels_of(back)} (sample {n})")


def check_sheet_guard(rows, problems):
    """Every decision a sheet takes has a ledger column to go to, and every outcome the
    ledger holds is the matrix applied to the decisions it holds (plan_0.2.5.md § 5)."""
    for col in decide.RECORDS_EDIT:
        if col != "reason" and col not in ledger.OWNERS["decisions"]:
            problems.append(f"ledger: sheet 1's input_{col} has no decisions column")
    for label in decide.LABELS:
        if f"{label}_decision" not in ledger.OWNERS["incidents"]:
            problems.append(f"ledger: sheet 2's input_{label}_decision has no incident column")
    for col in decide.FACTS:
        if col not in ledger.OWNERS["incidents"]:
            problems.append(f"ledger: sheet 2's input_{col} has no incident column")
    bad = []
    for key, r in rows.items():
        if r["canonical"] == "true" and r["incident_key"]:
            want = decide.incident_outcome(THIS, r) or ""
            if r["incident_outcome"] != want:
                bad.append(f"{key} incident_outcome {r['incident_outcome']!r}, decisions give "
                           f"{want!r}")
        elif not r["incident_key"] and r["outcome"]:
            want = decide.outcome(THIS, r["ma_decision"], r["harm_decision"],
                                  r["gate_stakes"]) or ""
            if r["outcome"] != want:
                bad.append(f"{key} outcome {r['outcome']!r}, decisions give {want!r}")
    for b in bad[:5]:
        problems.append(f"ledger: {b}")
    # one proposal per gate (plan_0.2.5.md B6a): a Gate IN label with no proposal says why
    empty = [f"{r['incident_key']} {label}" for r in rows.values()
             if r["canonical"] == "true" and r["incident_key"]
             for label in ("incident_ma", "incident_ma_basis", "incident_harm")
             if not r[f"{label}_proposed"] and not r[f"{label}_why"]]
    # the same for a record the rules answered: Gate MA and Gate H each say why
    empty += [f"{k} {label}" for k, r in rows.items() if r["rules_status"]
              for label in ("ma", "harm")
              if not r[f"{label}_proposed"] and not r[f"{label}_why"]]
    for e in empty[:5]:
        problems.append(f"ledger: {e} has no proposal and no reason why")
    if len(empty) > 5:
        problems.append(f"ledger: {len(empty) - 5} more Gate IN labels with no proposal "
                        f"and no reason why")
    check_gate_decisions(rows, problems)
    check_sheet_headers(problems)


def check_gate_decisions(rows, problems):
    """Gate H is asked only where Gate MA is yes; an outcome stands wherever Gate MA is
    decided; and the ledger's decision columns are what the logs replay to (a decision
    with no log row at all came from the 0.2.5 migration and is left alone)."""
    def report(found, what):
        for f in found[:5]:
            problems.append(f"ledger: {f} {what}")
        if len(found) > 5:
            problems.append(f"ledger: {len(found) - 5} more {what}")

    inc = {k: r for k, r in rows.items() if r["canonical"] == "true" and r["incident_key"]}
    report([f"{k} harm_decision {r['harm_decision']!r}, ma_decision {r['ma_decision']!r}"
            for k, r in rows.items() if r["harm_decision"] and r["ma_decision"] != "yes"],
           "holds a Gate H decision where Gate MA is not yes")
    report([f"{r['incident_key']} incident_harm_decision {r['incident_harm_decision']!r}, "
            f"incident_ma_decision {r['incident_ma_decision']!r}" for r in inc.values()
            if r["incident_harm_decision"] and r["incident_ma_decision"] != "yes"],
           "holds a Gate H decision where Gate MA is not yes")
    report([k for k, r in rows.items() if not r["incident_key"] and r["ma_decision"]
            and not r["outcome"]], "has a Gate MA decision and no outcome")
    report([r["incident_key"] for r in inc.values() if r["incident_ma_decision"]
            and not r["incident_outcome"]], "has a Gate MA decision and no incident_outcome")
    # the record log, replayed
    replay = decide.record_decisions(THIS)
    differ = []
    for k, r in rows.items():
        labels = replay.get(k, {})
        for label in ("ma", "harm", "duplicate_of", "dossier"):
            want = (labels.get(label) or {}).get("final", "")
            if r[f"{label}_decision"] != want:
                differ.append(f"{k} {label}_decision {r[f'{label}_decision']!r}, the record "
                              f"log replays to {want!r}")
    report(differ, "differs from the record log")
    # the incident log, replayed: the newest row of each label that has any
    newest_inc = decide.newest(decide.read_log(THIS, "incident"))
    differ = []
    by_inc = {r["incident_key"]: r for r in inc.values()}
    for (mari, label), x in sorted(newest_inc.items()):
        r = by_inc.get(mari)
        if r is None or label not in decide.LABELS:
            continue
        if r[f"{label}_decision"] != x["final"]:
            differ.append(f"{mari} {label}_decision {r[f'{label}_decision']!r}, the incident "
                          f"log replays to {x['final']!r}")
    report(differ, "differs from the incident log")


def check_sheet_headers(problems):
    """The columns a person fills in, read from the sheets as they are on disk: each
    `input_` column of 1_records.csv and 2_incidents.csv must be one the reader knows and
    one with a ledger column to go to."""
    sheets = ((decide.RECORDS, set(decide.RECORDS_EDIT), ledger.OWNERS["decisions"],
               lambda c: c),
              (decide.INCIDENTS, {f"{l}_decision" for l in decide.LABELS} | set(decide.FACTS)
               | set(decide.NOTES), ledger.OWNERS["incidents"], lambda c: c))
    for cfg, known, owned, _ in sheets:
        path = REVIEW / cfg["file"]
        if not path.exists():
            continue
        with open(path, newline="", encoding="utf-8-sig") as f:
            header = next(csv.reader(f), [])
        typed = [h[len(decide.INPUT):] for h in header if h.startswith(decide.INPUT)]
        for col in typed:
            if col not in known:
                problems.append(f"{path.relative_to(ROOT)}: input_{col} is a column the "
                                f"reader does not know")
            elif col not in owned and col not in decide.NOTES and col != "reason":
                problems.append(f"{path.relative_to(ROOT)}: input_{col} has no ledger column "
                                f"to go to")
        for col in sorted(known - set(typed)):
            if col.removesuffix("_decision") in decide.LATER_LABELS:
                continue      # a sheet written before the label existed lacks it
            problems.append(f"{path.relative_to(ROOT)}: the sheet has no input_{col} "
                            f"column; run review to write it again")


def check_ledger(records, problems, warnings):
    """One row per loaded record, matching it; the column lists in step with run.py's;
    each owner's columns in step with what that step would write now. A step whose
    columns lag its inputs (new context rows, new proposals) is a warning: run it."""
    rel = LEDGER.relative_to(ROOT)
    check_derive_guard(problems)
    if CONTEXT_FACTS != ledger.CONTEXT_FACTS:
        problems.append("ledger.CONTEXT_FACTS differs from run.CONTEXT_FACTS")
    if ledger.GATE_FIELDS != [f for f in MODEL_FIELDS if f != "uncertainty_reason"]:
        problems.append("ledger.GATE_FIELDS differs from run.MODEL_FIELDS")
    try:
        rows = ledger.read(LEDGER)
    except ledger.LedgerError as e:
        problems.append(str(e))
        return
    if not rows and records:
        problems.append(f"{rel}: missing; run normalise")
        return
    check_sheet_guard(rows, problems)
    keys = {record_key(*p) for p in records}
    for k in sorted(keys - set(rows), key=natural)[:5]:
        problems.append(f"{rel}: no row for record {k}; run normalise")
    for k in sorted(set(rows) - keys, key=natural)[:5]:
        problems.append(f"{rel}: a row for {k}, which is not a loaded record")
    for (sid, rid), rec in records.items():
        r = rows.get(record_key(sid, rid))
        if r and r["content_hash"] != rec.get("content_hash"):
            warnings.append(f"{rel}: {record_key(sid, rid)} lags its newest record "
                            f"version; run normalise")
            break
    for k, r in rows.items():
        if not r["loaded_on"]:
            problems.append(f"{rel}: {k} has no loaded_on")
            break
    gates = proposal_rows("extract_gate")
    context = load_context()
    derived = {record_key(*p) for p in gates}
    have = {k for k, r in rows.items() if r["rules_status"]}
    if derived != have:
        warnings.append(f"{rel}: derive columns lag the extract_gate proposals "
                        f"({len(derived - have)} without, {len(have - derived)} stale); "
                        f"run derive")
    else:
        # the rules' labels too, not only the status: a new rules version may change a
        # label and keep the status
        ruled = ["rules_version", "rules_status", "rules_gate_ma",
                 "rules_ma_basis", "rules_gate_h", "rules_gate_h_basis", "rules_outcome",
                 "ma_proposed", "harm_proposed", "rules_evidence_type", "rules_failure_mode"]
        differ = []
        for pair, gate in gates.items():
            want = derive_columns(gate, derive_row(gate, pair, context))
            row = rows[record_key(*pair)]
            if any(ledger.cell(want[c]) != row[c] for c in ruled):
                differ.append(record_key(*pair))
        if differ:
            warnings.append(f"{rel}: the rules' labels of {len(differ)} record(s) differ "
                            f"from the rules {rules.RULES_VERSION}, e.g. "
                            f"{sorted(differ, key=natural)[0]}; run derive")
    # each step's columns, against what that step would write now
    lag = {
        "prefilter": ("prefilter", {r["record_key"]: prefilter_columns(r)
                                    for r in prefilter_rows(records)}),
        "readiness": ("readiness", {record_key(*p): reading_columns(p, c)
                                    for p, c in context.items() if record_key(*p) in rows}),
        "outcome": ("index", ledger_outcome(write=False)),
    }
    for owner, (step, want) in lag.items():
        # a record review placed in an incident has left the queue; its prefilter
        # columns wait for the next update, and that is not a lag worth a warning
        among = {k: r for k, r in rows.items()
                 if owner != "prefilter" or not r["incident_key"]}
        differ = ledger_lags(owner, want, among)
        if differ:
            warnings.append(f"{rel}: the {owner} columns of {len(differ)} record(s) differ "
                            f"from what {step} would write now, e.g. {differ[0]}; "
                            f"run {step}")
    # The incidents: the ledger is the source of their labels and facts, the dossier's
    # frontmatter a copy written by review. A copy that differs was edited by hand.
    canon = decide.canonical_rows(THIS)
    inc_log = decide.read_log(THIS, "incident")
    unquoted = []
    for path in all_dossiers():
        meta, body = read_dossier(path)
        inc = meta.get("mari_key")
        late = stale_note(inc, body, inc_log)
        if late:
            warnings.append(f"{path.relative_to(ROOT)}: {late}")
        row = canon.get(inc)
        if row is None:
            problems.append(f"{rel}: no canonical row for incident {inc}; run review")
            continue
        if canonical_pair(meta) and record_key(*canonical_pair(meta)) != row["record_key"]:
            warnings.append(f"{rel}: {inc} is carried by {row['record_key']}, not its "
                            f"canonical record; run review")
        moved = decide.drift(THIS, meta, row)
        if moved:
            problems.append(f"{path.relative_to(ROOT)}: {', '.join(moved)} differ from the "
                            f"ledger. Labels and facts are changed on sheet 2 "
                            f"({decide.INCIDENTS['file']}), not in the dossier; run review "
                            f"to write the dossier from the ledger again")
        if not QUOTED.search(body):
            unquoted.append(inc)
    for k, r in rows.items():
        if r["canonical"] != "true" and any(r[c] for c in ledger.INCIDENT_COLUMNS):
            problems.append(f"{rel}: {k} holds incident columns but is not a canonical "
                            f"record")
            break
    # every decision keeps its reason and every dossier a quote (OPEN.md 78, 2026-12-16):
    # warnings, since decisions made before then often have none
    bare = sorted(((r["mari_key"] or k) for k, r in rows.items()
                   for label in ("ma", "harm", "duplicate_of")
                   if r[f"{label}_decision"] and not r[f"{label}_reason"]), key=natural)
    if bare:
        warnings.append(f"{rel}: {len(bare)} record decision(s) carry no reason, e.g. "
                        f"{bare[0]}; write one in input_reason on sheet 1")
    bare = sorted((r["incident_key"] for r in rows.values() if r["canonical"] == "true"
                   and r["incident_ma_decision"] and not r["incident_reason"]), key=natural)
    if bare:
        warnings.append(f"{rel}: {len(bare)} decided incident(s) carry no reason, e.g. "
                        f"{bare[0]}; write one in input_reason on sheet 2")
    if unquoted:
        unquoted.sort(key=natural)
        warnings.append(f"incidents/: {len(unquoted)} dossier(s) quote no source, e.g. "
                        f"{unquoted[0]}; the prose should quote what the decision rests on")
    decide.check_logs(THIS, problems)


def check_env(records=None, reg=None, context=None):
    """What check_dossier needs to know besides the dossier itself."""
    return {
        "instances": {r["instance_id"] for r in read_csv(TAXONOMY / "instances.csv")},
        "risks": {r["risk_id"] for r in read_csv(TAXONOMY / "risks.csv")},
        "reg": registry() if reg is None else reg,
        "records": latest_records() if records is None else records,
        "context": load_context() if context is None else context,
    }


def check_dossier(path, meta, body, env):
    """The rules one dossier must meet on its own (`stage_check` adds the rules that
    span dossiers). Returns (problems, warnings). Sheet 3 runs it on an edited dossier
    before writing it."""
    problems, warnings = [], []
    rel = path.relative_to(ROOT)
    taxonomy_instances, risks = env["instances"], env["risks"]
    reg, records, context = env["reg"], env["records"], env["context"]

    for key in REQUIRED_KEYS:
        if key not in meta:
            problems.append(f"{rel}: missing frontmatter key {key!r}")

    doc_id = meta.get("mari_key", "")
    if doc_id != path.stem:
        problems.append(f"{rel}: mari_key {doc_id!r} does not match the filename")
    if not re.fullmatch(MARI_PATTERN, doc_id or ""):
        problems.append(f"{rel}: mari_key {doc_id!r} is not MARI-nnnn")
    if "id" in meta:
        problems.append(f"{rel}: the key `id` is retired; the dossier's key is mari_key")
    pair = canonical_pair(meta)
    if pair and str(meta.get("source_key") if meta.get("source_key") is not None else "") \
            != source_key(*pair):
        problems.append(f"{rel}: source_key {meta.get('source_key')!r} is not the canonical "
                        f"record's key {source_key(*pair)!r}")

    ok, precision = parse_iso(meta.get("occurrence_date") or "")
    if not ok:
        problems.append(f"{rel}: occurrence_date {meta.get('occurrence_date')!r} "
                        f"is not ISO or partial-ISO")
    elif meta.get("occurrence_date_precision") != precision:
        problems.append(f"{rel}: occurrence_date_precision says "
                        f"{meta.get('occurrence_date_precision')!r} but the date is "
                        f"{precision!r}")
    for key in ("first_seen", "last_verified"):
        if meta.get(key) and not parse_iso(meta[key])[0]:
            problems.append(f"{rel}: {key} {meta[key]!r} is not a date")

    for s in meta.get("sources") or []:
        sid, rid = s.get("source_id"), str(s.get("record_id", ""))
        if sid not in reg:
            problems.append(f"{rel}: source_id {sid!r} is not in the registry")
        elif (sid, rid) not in records:
            problems.append(f"{rel}: sources entry {sid}:{rid} resolves to no record")
    if not meta.get("sources"):
        problems.append(f"{rel}: sources is empty")
    canonical = meta.get("canonical_source")
    source_ids = [s.get("source_id") for s in meta.get("sources") or []]
    if canonical not in source_ids:
        problems.append(f"{rel}: canonical_source {canonical!r} is not among sources")
    if "aiid" in source_ids and canonical != "aiid":
        problems.append(f"{rel}: AIID attests this incident, so it is the canonical "
                        f"source, but canonical_source is {canonical!r}")

    et = meta.get("evidence_type")
    if et not in EVIDENCE_TYPES:
        problems.append(f"{rel}: evidence_type {et!r} not in {EVIDENCE_TYPES}")
    if meta.get("interaction_kind") not in INTERACTION_KINDS:
        problems.append(f"{rel}: interaction_kind "
                        f"{meta.get('interaction_kind')!r} not in {INTERACTION_KINDS}")
    rf_ids = {r["risk_id"] for r in read_csv(TAXONOMY / "risks.csv")
              if r["risk_id"].startswith("RF")}
    for field in ("risk_factors", "risk_factors_presumed"):
        bad = [x for x in meta.get(field) or [] if x not in rf_ids]
        if bad:
            problems.append(f"{rel}: {field} {bad} are not risk factor ids")
    both = set(meta.get("risk_factors") or []) & set(meta.get("risk_factors_presumed") or [])
    if both:
        problems.append(f"{rel}: {sorted(both)} both decided and presumed")
    ac = str(meta.get("actor_count", ""))
    if not (ac.isdigit() or ACTOR_AT_LEAST.match(ac) or ac == "unclear"):
        problems.append(f"{rel}: actor_count {meta.get('actor_count')!r} is not a whole "
                        f"number, a lower bound (100+) or unclear")
    if str(meta.get("primary_source_kind") or "") not in ["", *SOURCE_KINDS]:
        problems.append(f"{rel}: primary_source_kind {meta.get('primary_source_kind')!r} is "
                        f"not one of {', '.join(SOURCE_KINDS)}")
    rec_check = str(meta.get("external_record_check") or "")
    if rec_check not in ["", *RECORD_CHECKS]:
        problems.append(f"{rel}: external_record_check {rec_check!r} is not one of "
                        f"{', '.join(RECORD_CHECKS)}")
    elif rec_check == "departs" and not meta.get("external_record_departure"):
        problems.append(f"{rel}: external_record_check is departs, but "
                        f"external_record_departure does not say how")
    elif rec_check != "departs" and meta.get("external_record_departure"):
        problems.append(f"{rel}: external_record_departure is filled, but "
                        f"external_record_check is {rec_check or 'not_checked'}, not departs")
    if str(meta.get("stakes") or "") not in ["", *rules.STAKES]:
        problems.append(f"{rel}: stakes {meta.get('stakes')!r} is not one of "
                        f"{', '.join(rules.STAKES)}")
    if str(meta.get("attack_kind") or "") not in ["", *ATTACK_KINDS]:
        problems.append(f"{rel}: attack_kind {meta.get('attack_kind')!r} is not one of "
                        f"{', '.join(ATTACK_KINDS)}")
    if meta.get("checked_against") not in CHECKED_AGAINST:
        problems.append(f"{rel}: checked_against {meta.get('checked_against')!r} "
                        f"not in {CHECKED_AGAINST}")
    if meta.get("check_note") and "\n" in str(meta.get("check_note")):
        problems.append(f"{rel}: check_note is one sentence on one line")

    # Gate IN (0.2.5): the outcome is the matrix over Gate MA (multi_agent) and Gate H
    ma = {True: "yes", False: "no"}.get(meta.get("multi_agent"), "unclear")
    if meta.get("ma_basis") not in ("", None, *decide.MA_BASIS):
        problems.append(f"{rel}: ma_basis {meta.get('ma_basis')!r} is not one of "
                        f"{', '.join(decide.MA_BASIS)}")
    elif ma != "yes" and meta.get("ma_basis"):
        problems.append(f"{rel}: ma_basis {meta.get('ma_basis')!r} is set, but Gate MA is "
                        f"{ma}, not yes")
    harm = meta.get("harm") or ""
    if harm not in ("", *decide.GATE_H):
        problems.append(f"{rel}: harm {harm!r} is not one of {', '.join(decide.GATE_H)}")
    elif ma != "yes" and harm:
        problems.append(f"{rel}: harm {harm!r} is set, but Gate MA is {ma}: Gate H is asked "
                        f"only where Gate MA is yes")
    stakes = str(meta.get("stakes") or "")
    # a dossier written before the stakes rule (2026-12-16) has no stakes field: its outcome
    # is checked as it was made; the ledger check flags it until review writes it again
    want = rules.outcome(ma, harm if ma == "yes" else "",
                         stakes if "stakes" in meta else "real")
    if "outcome" in meta and meta.get("outcome") != want:
        problems.append(f"{rel}: outcome {meta.get('outcome')!r}, but Gate MA {ma}, Gate H "
                        f"{harm or 'none decided'} and stakes {stakes or 'not decided'} give "
                        f"{want!r}")
    label_source = meta.get("multi_agent_label_source") or ""
    if meta.get("multi_agent") is True and label_source != "ours":
        problems.append(f"{rel}: multi_agent is true but multi_agent_label_source is "
                        f"{label_source!r}. An external or machine label may mark a "
                        f"candidate; only a human verdict puts an incident in scope.")
    if label_source and not (label_source == "ours"
                             or label_source.startswith(("external:", "classifier:"))):
        problems.append(f"{rel}: multi_agent_label_source {label_source!r} is not "
                        f"'ours', 'external:<source_id>' or 'classifier:<prompt>@<ver>'")
    if meta.get("multi_agent") is True and not (meta.get("multi_agent_basis") or "").strip():
        problems.append(f"{rel}: multi_agent is true with no multi_agent_basis")

    fm = meta.get("failure_mode")
    if fm and fm not in risks:
        problems.append(f"{rel}: failure_mode {fm!r} is not a risk id")
    for iid in meta.get("instances") or []:
        if iid not in taxonomy_instances:
            problems.append(f"{rel}: instance {iid!r} is not in taxonomy/instances.csv")

    presumed = meta.get("instances_presumed") or []
    if not isinstance(presumed, list):
        problems.append(f"{rel}: instances_presumed must be a list")
        presumed = []
    if presumed:
        if set(presumed) != PRESUMABLE_INSTANCES or len(presumed) != 2:
            problems.append(f"{rel}: instances_presumed is {presumed!r}; it is either "
                            f"empty or exactly I28 and I29, the pair an attack with "
                            f"unreported multiplicity is presumed to show")
        if meta.get("multi_agent") is not True:
            problems.append(f"{rel}: instances_presumed is set but multi_agent is not "
                            f"true; the presumption applies only to in-scope attacks")
        if meta.get("failure_mode"):
            problems.append(f"{rel}: instances_presumed is set alongside failure_mode "
                            f"{meta.get('failure_mode')!r}; an attack admitted by the "
                            f"presumption carries no failure mode")
        overlap = sorted(set(presumed) & set(meta.get("instances") or []))
        if overlap:
            problems.append(f"{rel}: {overlap} is both quoted and presumed; a quoted "
                            f"I28 or I29 replaces the presumed pair")

    # Until 0.2, the fields a person set on sheet 3. No longer written; validated where
    # an old dossier still has it.
    by_person = meta.get(SET_BY_PERSON, [])
    if not isinstance(by_person, list):
        problems.append(f"{rel}: {SET_BY_PERSON} must be a list of field names")
    else:
        for name in by_person:
            if name not in PERSON_SETTABLE:
                problems.append(f"{rel}: {SET_BY_PERSON} names {name!r}, which is not a "
                                f"field a person sets ({', '.join(PERSON_SETTABLE)})")
        if len(set(by_person)) != len(by_person):
            problems.append(f"{rel}: {SET_BY_PERSON} names a field twice")

    for key in meta:
        if re.fullmatch(r"e[1-5](_.*)?", str(key)):
            problems.append(f"{rel}: {key!r} is an evidence score; "
                            f"scoring is parked and no score belongs in a dossier")

    for name in SECTIONS:
        if not re.search(rf"^## {re.escape(name)}\s*$", body, re.M):
            problems.append(f"{rel}: missing section '## {name}'")

    # A verdict needs a reading behind it. A dossier that asserts scope either way
    # must rest on a source read for the gate facts.
    if meta.get("multi_agent") in (True, False):
        ctxs = [context.get((s.get("source_id"), str(s.get("record_id"))))
                for s in meta.get("sources") or []]
        levels = [readiness(c, flagged=True)["scope"] for c in ctxs]
        best = min((READY_LEVELS.index(v["level"]) for v in levels), default=2)
        deepest = max((best_depth(c) for c in ctxs if c),
                      key=READ_DEPTH.index, default="unreadable")
        # A curator's write-up is not a primary source: a dossier resting only on one is
        # checked against the primary only when the review names it (primary_url).
        checked = meta.get("checked_against")
        if deepest == "curator" and checked in ("primary_full", "primary_partial") \
                and not meta.get("primary_url"):
            problems.append(f"{rel}: checked_against is {checked!r} but the deepest reading "
                            f"behind it is the curator's own write-up and no primary_url "
                            f"names the primary source; name it or lower checked_against")
        # checked_against is the review's reading of the primary, not the pipeline's: a
        # dossier checked in full may rest on a pipeline reading that was partial (until
        # 2026-12-02 that failed; it was the old label's mixing of the two readings)
        if READY_LEVELS[best] == "not_ready":
            problems.append(f"{rel}: multi_agent is {meta.get('multi_agent')} but no source "
                            f"has been read far enough to decide scope "
                            f"({levels[0]['why'] if levels else 'no sources'})")
        elif READY_LEVELS[best] == "provisional":
            warnings.append(f"{rel}: Gate MA rests on a partial or secondary reading")
    return problems, warnings


RAW_REF_KEYS = ("path", "id_field", "id", "fetched_at")


def check_rows():
    """Every record row: a record_key that matches its pair, a raw_ref, a content_hash
    that is record_hash of its substance, and no version identical to the one before.
    Every queue, readiness, verdict and instances-due row: a record_key that matches its
    pair. Every context and proposal row: a record_key, if it has one, that matches it. A context or proposal row a skill wrote without one is allowed;
    run.py falls back on the pair."""
    problems = []

    def key_ok(where, row, required):
        if "record_key" not in row:
            if required:
                problems.append(f"{where}: no record_key")
            return
        if row.get("source_id") is None or row.get("source_record_id") is None:
            return
        want = record_key(row["source_id"], row["source_record_id"])
        if row["record_key"] != want:
            problems.append(f"{where}: record_key {row['record_key']!r} does not match "
                            f"its source_id and source_record_id ({want!r})")

    for path in sorted(RECORDS.glob("*.jsonl")) if RECORDS.exists() else []:
        last = {}
        for n, row in enumerate(read_jsonl(path), 1):
            where = f"{path.relative_to(ROOT)}:{n}"
            key_ok(where, row, required=True)
            ref = row.get("raw_ref")
            if not isinstance(ref, dict) or any(k not in ref for k in RAW_REF_KEYS):
                problems.append(f"{where}: raw_ref is missing or lacks one of "
                                f"{list(RAW_REF_KEYS)}")
            if row.get("content_hash") != record_hash(row):
                problems.append(f"{where}: content_hash is not the hash of the record's "
                                f"substance")
            pair = (row.get("source_id"), str(row.get("source_record_id")))
            if pair in last and last[pair] == row.get("content_hash"):
                problems.append(f"{where}: a version identical to the one before it")
            last[pair] = row.get("content_hash")
    for path, required in ((STATE / "readiness.jsonl", True),
                           (STATE / INSTANCES_DUE, True)):
        for n, row in enumerate(read_jsonl(path), 1):
            key_ok(f"{path.relative_to(ROOT)}:{n}", row, required)
    for folder in (CONTEXT, PROPOSALS):
        for path in sorted(folder.glob("*.jsonl")) if folder.exists() else []:
            for n, row in enumerate(read_jsonl(path), 1):
                key_ok(f"{path.relative_to(ROOT)}:{n}", row, required=False)
    return problems


# ---------------------------------------------------------------------- viz

PAGES = ("pipeline_flow.html",)


def render_page(name, payload):
    """A page template with the pipeline state put in, and the project's docs where the
    template asks for them (__DOCS__); None if there is no template."""
    template = Path(__file__).resolve().parent / name
    if not template.exists():
        return None
    html = template.read_text(encoding="utf-8")
    if "__DATA__" not in html:
        die(f"{template}: the __DATA__ placeholder is gone")
    fill = {"__DATA__": payload}
    if "__DOCS__" in html:
        docs = json.dumps(docs_payload(), ensure_ascii=False, separators=(",", ":"))
        # a "</" inside the data would end the script element early
        fill["__DOCS__"] = docs.replace("</", "<\\/")
    # one pass, so a doc that mentions __DATA__ is not filled in a second time
    return re.sub("|".join(fill), lambda m: fill[m.group()], html)


# The documentation tab of the map page: every Markdown doc of the project, rendered
# here (mdrender.py, no dependency) so the page reads them from disk or from the server
# alike. The frozen trees (versions/poc/, versions/mvp/) and the data folders are left out.
DOC_SKIP = re.compile(r"(^|/)(poc|mvp|standins|\.dev|dev_notes|\.claude|node_modules|venv|\.venv)/"
                      r"|^(versions/)?[^/]+/(incidents|raw|out|state|records|context|proposals)/"
                      r"|/testenv/(aiid|manual)/")
DOC_FIRST = ["README.md", "versions/0.3/README.md", "versions/0.3/docs/how_it_works.md",
             "versions/0.3/docs/glossary.md", "versions/0.3/docs/taxonomy.md"]


def doc_group(rel):
    if rel in DOC_FIRST:
        return "Start here"
    if "/" not in rel or rel.startswith("docs/"):
        return "Project"
    if rel.startswith(f"{TREE.name}/docs/"):
        return f"{TREE.name} docs"
    if "/prompts/" in rel or "/skills/" in rel:
        return "Skill and prompts"
    return f"{TREE.name} folders"


def doc_title(text, default):
    """The doc's first level-1 heading outside a code fence, without its code marks."""
    fence = None
    for line in text.split("\n"):
        f = re.match(r"\s*(`{3,}|~{3,})", line)
        if f:
            if fence is None:
                fence = f.group(1)[0]
            elif f.group(1)[0] == fence:
                fence = None
            continue
        m = re.match(r"#\s+(.+?)\s*$", line)
        if m and fence is None:
            return m.group(1).replace("`", "").strip()
    return default


def docs_payload():
    """[{path, group, title, html}] for every doc, in reading order."""
    import mdrender
    from html import escape as html_escape
    paths = sorted({p for p in list(ROOT.glob("*.md")) + list((ROOT / "docs").glob("*.md"))
                    + list(TREE.rglob("*.md"))
                    if not DOC_SKIP.search(p.relative_to(ROOT).as_posix())})
    rels = [p.relative_to(ROOT).as_posix() for p in paths]
    known = set(rels)
    groups = ["Start here", "Project", f"{TREE.name} docs", f"{TREE.name} folders",
              "Skill and prompts"]
    out = []
    for p, rel in zip(paths, rels):
        here = Path(rel).parent

        def link(href, here=here):
            if re.match(r"^(https?|mailto):", href, re.I):
                return href, "external"
            if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
                return href, "file"         # any other scheme is shown, never followed
            target, _, anchor = href.partition("#")
            if not target:
                return f"#doc/{rel}::{anchor}", "doc"
            resolved = os.path.normpath((here / target).as_posix()).replace(os.sep, "/")
            if resolved in known:
                return f"#doc/{resolved}" + (f"::{anchor}" if anchor else ""), "doc"
            return href, "file"
        text = p.read_text(encoding="utf-8").replace("\r\n", "\n")
        front = ""
        fm = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if fm:   # YAML frontmatter (a skill's header): shown as it is, not as Markdown
            front = (f'<pre class="frontmatter"><code>'
                     f"{html_escape(fm.group(1))}</code></pre>")
            text = text[fm.end():]
        out.append({"path": rel, "group": doc_group(rel), "title": doc_title(text, p.stem),
                    "html": front + mdrender.render(text, link)})
    first = {r: i for i, r in enumerate(DOC_FIRST)}
    out.sort(key=lambda d: (groups.index(d["group"]), first.get(d["path"], 99), d["path"]))
    return out


# ------------------------------------------------------------------- taxonomy doc
#
# One page with every code the labels use and what it means, made from the CSVs in
# taxonomy/ (hand-curated, the source of truth), so it cannot drift from them. Written by
# `index` and `viz`; `check` warns when it is stale.

def md_cell(value):
    """A CSV value as one Markdown table cell."""
    return " ".join(str(value or "").split()).replace("|", "\\|") or "—"


def md_table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(md_cell(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def taxonomy_doc():
    risks = read_csv(TAXONOMY / "risks.csv")
    insts = read_csv(TAXONOMY / "instances.csv")
    evid = read_csv(TAXONOMY / "evidence_types.csv")
    assoc = read_csv(TAXONOMY / "associations.csv")
    name = {r["risk_id"]: r["risk"] for r in risks}
    fms = [r for r in risks if r["risk_id"].startswith("FM")]
    rfs = [r for r in risks if r["risk_id"].startswith("RF")]
    t = TAXONOMY.relative_to(ROOT).as_posix()
    out = [
        "# Taxonomy: every code and what it means",
        "",
        f"Every code a label uses, in one place: failure modes, risk factors, instances, "
        f"evidence types, attack kinds, interaction kinds, and the "
        f"links between "
        f"failure modes and risk "
        f"factors. Made by "
        f"`run.py index` and `run.py viz` from the CSVs in `{t}/`, which are hand-curated "
        f"and the source of truth. Do not edit this page: edit the CSV, then run `index`. "
        f"How each label is decided is in [definitions.md](definitions.md).",
        "",
        "## Failure modes",
        "",
        "From the Classification tree only ([definitions.md](definitions.md#classification-the-failure-mode)). "
        "`none` on sheet 2: the incident is in scope but no failure mode fits. Hammond et "
        "al. 2025, section 2.",
        "",
        md_table(["id", "name", "section", "definition"],
                 [[r["risk_id"], r["risk"], r["section"], r["definition"]] for r in fms]),
        "",
        "## Risk factors",
        "",
        "Hammond et al. 2025, section 3. Not a label on sheet 2.",
        "",
        md_table(["id", "name", "section", "definition"],
                 [[r["risk_id"], r["risk"], r["section"], r["definition"]] for r in rfs]),
        "",
        "## Instances",
        "",
        "Named patterns, assigned independently of the failure mode: neither is derived "
        "from the other ([definitions.md](definitions.md#instances)). Each sits under the "
        "risk the paper discusses it with; that says where to read about it, not which "
        "failure mode an incident gets. `source` is the page in Hammond et al. 2025, or "
        "`authored by this project`.",
        "",
    ]
    order = [r["risk_id"] for r in risks]
    for rid in sorted({i["risk_id"] for i in insts},
                      key=lambda x: order.index(x) if x in order else 99):
        out += [f"### Under {rid} {name.get(rid, '')}".rstrip(), ""]
        out += [md_table(["id", "name", "definition", "example", "source"],
                         [[i["instance_id"], i["instance"], i["definition"], i["examples"],
                           i["source_ref"]] for i in insts if i["risk_id"] == rid]), ""]
    gone = read_csv(TAXONOMY / "instances_retired.csv") \
        if (TAXONOMY / "instances_retired.csv").exists() else []
    if gone:
        out += [
            "### Retired",
            "",
            "Taken out of the taxonomy: no proposal holds them, and a decision that held one "
            "was opened again on sheet 2. Older log rows and proposals may still name them.",
            "",
            md_table(["id", "name", "retired on", "why"],
                     [[r["instance_id"], r["instance"], r["retired_on"], r["reason"]]
                      for r in gone]),
            ""]
    out += [
        "## Evidence types",
        "",
        md_table(["id", "name", "criterion", "excludes"],
                 [[r["evidence_type"], r["display_name"], r["criterion"], r["excludes"]]
                  for r in evid]),
        "",
        "## Attack kinds",
        "",
        "The label `attack_kind` on sheet 2: whether an adversary used the agents, or "
        "attacked them, and to what end. It sets cyberattacks and social engineering apart "
        "from the incidents with no adversary; it changes neither scope nor the failure "
        "mode. Proposed by rule (`run.attack_kind_rule`) from whether extract_gate made "
        "its record a security record (the ledger's `rules_is_attack`): not one is "
        "`none`; for one the rule proposes nothing, since it cannot tell a cyberattack "
        "from social engineering, and a person decides.",
        "",
        md_table(["id", "name", "definition"],
                 [[r["attack_kind"], r["display_name"], r["definition"]]
                  for r in read_csv(TAXONOMY / "attack_kinds.csv")]),
        "",
        "## Interaction kinds",
        "",
        "The label `interaction_kind` on sheet 2: how the agents acted on each other. "
        "Proposed by the describe_incident prompt, else from extract_gate.",
        "",
        md_table(["id", "name", "definition"],
                 [[r["interaction_kind"], r["display_name"], r["definition"]]
                  for r in read_csv(TAXONOMY / "interaction_kinds.csv")]),
        "",
        "## Source kinds",
        "",
        "The fact `primary_source_kind` on sheet 2: what kind of source the incident rests "
        "on, its best one that a person checked. A description, not a score.",
        "",
        md_table(["id", "name", "definition"],
                 [[r["source_kind"], r["display_name"], r["definition"]]
                  for r in read_csv(TAXONOMY / "source_kinds.csv")]),
        "",
        "## External record checks",
        "",
        "The fact `external_record_check` on sheet 2: whether the database or registry "
        "record the incident came from agrees with the primary source. When it departs, "
        "`external_record_departure` says how.",
        "",
        md_table(["id", "name", "definition"],
                 [[r["external_record_check"], r["display_name"], r["definition"]]
                  for r in read_csv(TAXONOMY / "external_record_checks.csv")]),
        "",
        "## Failure mode and risk factor links",
        "",
        "Only links the paper makes; never inferred from two labels on one incident. A "
        "pair not listed carries no information.",
        "",
        md_table(["failure mode", "risk factor", "basis", "reference"],
                 [[f"{a['fm_id']} {name.get(a['fm_id'], '')}",
                   f"{a['rf_id']} {name.get(a['rf_id'], '')}", a["basis"],
                   a["text_reference"]] for a in assoc]),
        "",
    ]
    return "\n".join(out)


def write_taxonomy_doc():
    text = taxonomy_doc()
    if not TAXONOMY_DOC.exists() or TAXONOMY_DOC.read_text(encoding="utf-8") != text:
        TAXONOMY_DOC.write_text(text, encoding="utf-8")
        info(f"  ok    taxonomy: {TAXONOMY_DOC.relative_to(ROOT)}")


def stage_viz():
    """Render the dataflow map, the pipeline flowchart."""
    write_taxonomy_doc()
    state_path = STATE / "pipeline.json"
    if not state_path.exists():
        info("  skip  viz: no pipeline state; run index first")
        return
    payload = state_path.read_text(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in PAGES:
        html = render_page(name, payload)
        if html is None:
            info(f"  skip  viz: no template for {name}")
            continue
        target = OUT / name
        target.write_text(html, encoding="utf-8")
        info(f"  ok    viz: {target.relative_to(ROOT)}")


# ------------------------------------------------------------------- report
#
# The published report: a single page for readers, built from what the last `index`
# wrote. A step of its own, never run by `update`, `viz` or `serve`: a report is
# built when someone decides the index is worth reporting.

REPORT_PARTS = Path(__file__).resolve().parent / "report"
REPORT_PAGE = "index_report.html"
PAGES_PAGE = "index.html"   # a copy at the repository's root, for GitHub Pages


def report_data():
    """The report's data: the index rows, each dossier's canonical link, the taxonomy,
    the registry, and the dates and version the page shows."""
    state_path = STATE / "pipeline.json"
    if not LEDGER.exists() or not state_path.exists():
        die("report: no index yet; run `python versions/0.3/pipeline/run.py index` first")
    rows = ledger.read(LEDGER)
    sources = {}
    for r in rows.values():
        if r["incident_key"]:
            sources.setdefault(r["incident_key"], set()).add(r["source_id"])
    # the Agent Incident Registry asks to be cited by record: Enkrypt AI. "<title>". AIR,
    # <id>. <permalink> (accessed <date>). Its full titles are in the records, read only.
    air_text = {d["source_record_id"]: d for d in read_jsonl(RECORDS / "air_enkrypt.jsonl")} \
        if (RECORDS / "air_enkrypt.jsonl").exists() else {}
    air = {}
    for r in rows.values():
        if r["incident_key"] and r["source_id"] == "air_enkrypt":
            rec = air_text.get(r["source_key"], {})
            air.setdefault(r["incident_key"], []).append(dict(
                id=r["source_key"], u=r["url"], t=rec.get("text") or r["title"],
                a=rec.get("fetched_at") or r["loaded_on"]))
    eff = decide.effective
    # Incidents and hazards in the index only: the outcome of their decided Gate MA and
    # Gate H. Out, out kept and unclear stay in the ledger, flagged by their stage. A label
    # not yet decided shows its proposal, the same way. `p` lists the labels of the row that
    # are the pipeline's proposal because nobody has decided them: the page marks them and
    # never lets a reader take a proposal for a decision.
    shown_labels = {"ma": "incident_ma", "mb": "incident_ma_basis", "h": "incident_harm",
                    "e": "evidence_type", "fm": "failure_mode", "i": "instances",
                    "a": "attack_kind", "ac": "actor_count", "ik": "interaction_kind",
                    "rf": "risk_factors"}
    proposed = lambda r: [code for code, label in shown_labels.items()
                          if not r.get(f"{label}_decision") and r.get(f"{label}_proposed")]
    # the reason a person gave for each Gate IN decision the incident stands on, from the
    # incident log: the newest row of the label, only while its value is still the
    # decision. One reason written for several labels is shown once, with all of them.
    said = decide.newest(decide.read_log(THIS, "incident"))

    def reasons(r):
        out = []
        for code, label in (("ma", "incident_ma"), ("mb", "incident_ma_basis"),
                            ("h", "incident_harm")):
            row = said.get((r["incident_key"], label))
            final = r.get(f"{label}_decision", "")
            text = re.sub(r"^ma_basis \w+: ", "", (row or {}).get("reason", "").strip())
            if not (row and final and row["final"] == final and text):
                continue
            same = next((w for w in out if w["r"] == text), None)
            if same:
                same["l"].append([code, final])
            else:
                out.append(dict(l=[[code, final]], r=text, d=row["decided_on"]))
        return out
    # a case dated to the year alone is placed, in the charts, at the last month of the period
    # its source gives (registry/date_placements.csv, kept by hand), or else at the month its
    # canonical record was published; its date stays the year
    placed = {p["mari_key"]: p for p in read_csv(TREE / "registry" / "date_placements.csv")} \
        if (TREE / "registry" / "date_placements.csv").exists() else {}
    def placement(r):
        if len(r["occurrence_date"]) != 4:
            return {}
        p = placed.get(r["incident_key"])
        if p:
            return dict(pm=p["placed_month"], pb="period", pq=p["quote"])
        pub = r["date"][:7]
        return dict(pm=pub, pb="publication") if len(pub) == 7 and pub.startswith(r["occurrence_date"]) else {}
    inc = [dict(k=r["incident_key"], t=r["incident_title"], d=r["occurrence_date"], **placement(r),
                o=r["incident_outcome"], mb=eff(r, "incident_ma_basis"),
                h=eff(r, "incident_harm"), p=proposed(r), why=reasons(r),
                e=eff(r, "evidence_type"),
                fm="" if eff(r, "failure_mode") in ("", "none") else eff(r, "failure_mode"),
                i=[] if eff(r, "instances") in ("", "none") else ledger.as_list(eff(r, "instances")),
                v=r["checked_against"] or "not_checked", n=r["check_note"],
                pk=r["primary_source_kind"], a=eff(r, "attack_kind"),
                x=r["external_record_check"] or "not_checked",
                xd=r["external_record_departure"],
                ip=ledger.as_list(r["instances_presumed"]),
                rf=[] if eff(r, "risk_factors") in ("", "none")
                else ledger.as_list(eff(r, "risk_factors")),
                # the incident's agent count and interaction, as decided on sheet 2; the
                # rest is what extract_gate read in the canonical record's sources
                ac=eff(r, "actor_count"), ik=eff(r, "interaction_kind"),
                env=r["gate_environment_controlled_by"], co=r["gate_cooperation_occurred"],
                ce=r["gate_cooperation_expected"], obj=r["gate_objective_relation"],
                conf=r["gate_confidence"],
                c=r["source_id"], s=sorted(sources[r["incident_key"]]), u=r["url"],
                air=sorted(air.get(r["incident_key"], []), key=lambda c: c["id"]))
           for r in sorted(rows.values(),
                           key=lambda r: (str(r["occurrence_date"]), r["incident_key"]))
           if r["canonical"] == "true" and r["in_index"] == "true"]
    # the denominator: every record the prefilter let through to be read, whatever stage it
    # stopped at (stage 2 and later); and the records the rules proposed out, which a person
    # then decided out (stage 4) or nobody has decided yet (stage 3).
    stages = [(r["stage"], r["rules_outcome"]) for r in rows.values()]
    # the same denominator per source, so Fig. 0 can set each source's incidents against it
    by_src = {}
    for r in rows.values():
        if not r["stage"].startswith("1 "):
            by_src[r["source_id"]] = by_src.get(r["source_id"], 0) + 1
    funnel = dict(records=len(stages),
                  screened=sum(1 for s, _ in stages if not s.startswith("1 ")),
                  rules_out=sum(1 for s, o in stages if o == "out" and s[:2] in ("3 ", "4 ")),
                  by_src=by_src)
    # the known gap: AIID records dated before 2024, read only when the frozen list holds
    # them; the rest never reach the reading (stage 1, not screened)
    old = [r for r in rows.values() if r["source_id"] == "aiid" and r["date"][:4] < "2024"]
    gap = [r for r in old if r["stage"] == "1 Prefilter: not screened"]
    funnel.update(old_read=sum(1 for r in old if not r["stage"].startswith("1 ")),
                  old_unread=len(gap),
                  old_from=min((r["date"][:4] for r in gap), default=""))
    risks = [dict(id=r["risk_id"], n=r["risk"], k=r["risk_type"], d=r["definition"])
             for r in read_csv(TAXONOMY / "risks.csv")]
    inst = [dict(id=r["instance_id"], n=r["instance"], r=r["risk_id"], p=r["provenance"],
                 d=r["definition"]) for r in read_csv(TAXONOMY / "instances.csv")]
    src = {r["source_id"]: dict(n=r["name"], u=r["url"]) for r in read_csv(REGISTRY)}
    # the failure mode and risk factor pairs Hammond et al. link, marked in Fig. 1c: from the
    # paper only, never from two labels on one incident
    links = [[r["fm_id"], r["rf_id"]] for r in read_csv(TAXONOMY / "associations.csv")]
    # the kinds of source an incident may rest on, in the vocabulary's order
    kinds = [dict(id=r["source_kind"], n=r["display_name"], d=r["definition"])
             for r in read_csv(TAXONOMY / "source_kinds.csv")]
    # each indexed incident's dossier body, as HTML, for the reader to open from the table;
    # ## Verification notes and ## Notes history are the project's own working record and
    # stay out of the report; the note readers see is check_note
    sys.path.insert(0, str(REPORT_PARTS))
    import md as report_md  # noqa: E402
    dossiers = {}
    for x in inc:
        path = dossier_path(x["k"])
        if path.exists():
            body = report_md.without(read_dossier(path)[1], "Verification notes",
                                     HISTORY)
            # the classifier's answers name the pipeline's internal fields: not for readers
            dossiers[x["k"]] = report_md.to_html(
                report_md.without_paragraphs(body, "**Classifier answers**"))
    state = json.loads(state_path.read_text(encoding="utf-8"))
    aiid_raw = RAW / "aiid"
    return dict(inc=inc, risks=risks, inst=inst, links=links, src=src, kinds=kinds, funnel=funnel,
                dossiers=dossiers,
                version=(REPORT_PARTS / "VERSION").read_text(encoding="utf-8").strip(),
                asof=str(state.get("generated_at", ""))[:10],
                refreshed=aiid_fetched_at(aiid_raw) if (aiid_raw / "FETCHED.md").exists() else "")


def stage_report():
    """Assemble versions/0.3/out/index_report.html from versions/0.3/pipeline/report/."""
    parts = {n: (REPORT_PARTS / n).read_text(encoding="utf-8")
             for n in ("head.html", "body.html", "app.js")}
    data = json.dumps(report_data(), ensure_ascii=False, separators=(",", ":"))
    # a "</" inside the data would end the script element early
    data = data.replace("</", "<\\/")
    html = (parts["head.html"] + parts["body.html"] + "<script>\nconst D = " + data + ";\n"
            + parts["app.js"] + "</script>\n</body>\n</html>\n")
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / REPORT_PAGE
    target.write_text(html, encoding="utf-8")
    info(f"  ok    report: {target.relative_to(ROOT)}")
    # the same page at the repository's root, where GitHub Pages serves it
    pages = ROOT / PAGES_PAGE
    pages.write_text(html, encoding="utf-8")
    info(f"  ok    report: {pages.relative_to(ROOT)}, for GitHub Pages")
    return target


# ------------------------------------------------------------------- update
#
# One runner for both front ends. `update` on the command line and `serve` walk the
# same steps through UpdateRun; they differ only in `wait`, the function called when
# a step needs a person. The CLI's says what is needed and goes on; the server's
# blocks until the page sends a signal.

STEPS = [
    # (id, title, map nodes the page lights up)
    ("sources", "Sources", ["sources"]),
    ("discover", "Discover", ["discover", "orders"]),
    ("fetch", "Fetch", ["fetch"]),
    ("manual", "Manual incidents", ["manual"]),
    ("normalise", "Normalise", ["normalise"]),
    ("prefilter", "Prefilter", ["prefilter"]),
    ("read", "Read", ["readrec", "readsrc"]),
    ("ready", "Readiness", ["ready"]),
    ("judge", "Judge", ["extract", "instances", "proposals"]),
    ("derive", "Derive", ["gate1", "gate2", "evtype"]),
    ("review", "Review", ["scope", "review", "dossiers"]),
    ("check", "Check", ["check"]),
    ("index", "Index", ["index"]),
]

ACTION_LABELS = {
    "continue": "Done, continue", "skip": "Skip for now", "retry": "Try again",
    "use_snapshot": "Use the snapshot", "cancel": "Cancel the run",
}

FETCH_FAILED = ("The AIID fetch failed. It needs the AIID token (~/.config/aiid/token, "
                "--token-file or $AIID_API_TOKEN) and network access. Try again, or carry "
                "on with the snapshot already on disk.")


class StepOutcome(Exception):
    """Raised by a step to end in a state other than `done`."""

    def __init__(self, state, text="", command="", actions=()):
        super().__init__(text)
        self.state, self.text, self.command, self.actions = state, text, command, actions


def _now():
    return datetime.now().isoformat(timespec="seconds")


def current_map():
    """The map's numbers for this instance's tree, as the page prints them."""
    return pipeline_state(index_rows())["map"]


# Subtrees of the map that are not counts: left out of a run's trace.
TRACE_SKIP = {"artifacts", "prefilter_rules"}


def flat_numbers(tree, prefix=""):
    """The numeric leaves of the map, under dotted keys. Booleans, strings, lists and
    None are not numbers here."""
    out = {}
    for key, value in tree.items():
        if not prefix and key in TRACE_SKIP:
            continue
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flat_numbers(value, name + "."))
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            out[name] = value
    return out


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def claim_log_file(folder, run_id):
    """A new file in `folder` for the run's retained log: the run id with `:` as `-`,
    and a suffix if another run already holds that name. Never an existing file."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    base = str(run_id).replace(":", "-")
    for n in itertools.count(1):
        path = folder / (f"{base}.json" if n == 1 else f"{base}-{n}.json")
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            continue
        return path


def proposal_keys():
    """(source_id, source_record_id) of every proposal row: by record_key when the row
    has one, else by the pair."""
    keys = set()
    for path in sorted(PROPOSALS.glob("*.jsonl")) if PROPOSALS.exists() else []:
        for row in read_jsonl(path):
            if row.get("record_key"):
                keys.add(split_key(row["record_key"]))
            elif row.get("source_id") is not None:
                keys.add((row["source_id"], str(row.get("source_record_id", ""))))
    return keys


class UpdateRun:
    """One update run: its options, its steps and their states, as the page sees them.

    `wait(run, step)` is called when a step needs a person; it returns an action id
    from the step's prompt. `on_change(run)` is called after every change of state.

    `data["map"]` is the map of this run's own tree, recomputed when the run starts and
    each time a step changes state after doing work; `data["trace"]` gets one entry per
    recomputation, with the numbers and what changed. The whole snapshot is kept in a
    retained log, state/runs/<run id>.json (`save_log`).
    """

    def __init__(self, discover=False, refetch=False, manual_dir="", token_file=None,
                 wait=None, on_change=None):
        self.options = {"discover": bool(discover), "refetch": bool(refetch),
                        "manual_dir": manual_dir or ""}
        self.token_file = token_file
        self.wait = wait or cli_wait
        self.on_change = on_change or (lambda run: None)
        self.lock = threading.RLock()
        self.cancelled = False
        REVIEW_DECIDED.update(scope=0, edit=0)
        self.log_path = None             # the retained log, claimed on the first save
        self.ended = None                # when the run stopped, for the retained log
        self.data = {
            "id": _now(), "state": "running", "test": False,
            "options": dict(self.options),
            "current": None, "map": None, "trace": [],
            "steps": [{"id": sid, "title": title, "nodes": nodes, "state": "pending",
                       "log": [], "counts": [], "prompt": None,
                       "started": None, "ended": None}
                      for sid, title, nodes in STEPS],
        }

    # -- state -------------------------------------------------------------
    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.data))

    def step(self, sid):
        return next(s for s in self.data["steps"] if s["id"] == sid)

    def run_file(self):
        """Where `serve` keeps this run: the RUN_FILE of the module instance the run
        belongs to, so a test run's state stays in its workspace."""
        return RUN_FILE

    # -- hooks: no-ops here; the test run (testenv.py) fills them in ------------
    def prompt_for(self, step, outcome):
        """What the page shows when a step needs a person."""
        return {"text": outcome.text, "command": outcome.command,
                "actions": [{"id": a, "label": ACTION_LABELS[a]} for a in outcome.actions]}

    def answered(self, step, action):
        """Called with the person's answer, before the step runs again or moves on."""

    def _changed(self):
        self.on_change(self)

    def set_run_state(self, state):
        with self.lock:
            self.data["state"] = state
        self._changed()

    # -- the map, the trace and the retained log ----------------------------
    def begin(self):
        """The trace's start entry: the map before any step. Once per run; `run`
        calls it, and a caller may call it earlier to have the map at once."""
        with self.lock:
            if self.data["trace"]:
                return
        # the run's date, taken when it starts: a server that has been up since an
        # earlier day must not stamp that day (loaded_on, decided_on, file names)
        global TODAY
        TODAY = date.today().isoformat()
        self._refresh(None, "start")

    def _refresh(self, sid, event):
        """Recompute the map of this run's tree and add a trace entry. Called when a
        step's state changes after work, never per log line. A map that cannot be
        computed keeps the previous one and says why in the entry: it never fails a
        step. Computed outside the lock, assigned inside it."""
        new_map, error = None, None
        try:
            new_map = current_map()
            numbers = flat_numbers(new_map)
        except (Exception, SystemExit) as e:     # noqa: BLE001 - incl. die()
            new_map = None
            error = (e.code if isinstance(e, SystemExit) and isinstance(e.code, str)
                     else f"{type(e).__name__}: {e}")
        with self.lock:
            trace = self.data["trace"]
            before = trace[-1]["numbers"] if trace else None
            if new_map is None:
                numbers = dict(before or {})
                if self.data["map"] is None:
                    self.data["map"] = {}
            else:
                self.data["map"] = new_map
            changed = {} if before is None else {
                k: [before.get(k), numbers.get(k)] for k in sorted(set(before) | set(numbers))
                if before.get(k) != numbers.get(k)}
            entry = {"at": _now(), "step": sid, "event": event, "numbers": numbers,
                     "changed": changed}
            if error is not None:
                entry["error"] = error
            trace.append(entry)
        self._changed()
        self.save_log()

    def log_file(self):
        """This run's retained log: state/runs/<run id>.json, claimed once."""
        with self.lock:
            if self.log_path is None:
                self.log_path = claim_log_file(RUNS, self.data["id"])
            return self.log_path

    def log_data(self):
        """What the retained log holds: the full snapshot, with when it started and
        ended."""
        snap = self.snapshot()
        snap["started"], snap["ended"] = snap["id"], self.ended
        return snap

    def save_log(self):
        """Write the retained log, atomically. A log that cannot be written is said on
        stderr and never stops the run."""
        try:
            write_json_atomic(self.log_file(), self.log_data())
        except OSError as e:
            print(f"  warn  the run log was not saved: {e}", file=sys.stderr)

    def finish(self):
        """Mark the run as stopped and keep its log: at the end of `run`, and by a
        runner whose thread died."""
        self.ended = _now()
        self.save_log()

    # -- the walk ----------------------------------------------------------
    def run(self):
        """Walk every step. Returns the final run state."""
        self.begin()
        for sid, _title, _nodes in STEPS:
            if self.cancelled:
                break
            if not self._run_step(sid):
                break
        with self.lock:
            if self.cancelled:
                self.data["state"] = "cancelled"
            elif self.data["state"] != "failed":
                self.data["state"] = "done"
                self.data["current"] = None
        self._changed()
        self.finish()
        return self.data["state"]

    def _run_step(self, sid):
        """Run one step until it settles. False stops the run."""
        step = self.step(sid)
        fn = getattr(self, f"step_{sid}")
        override = None
        while True:
            with self.lock:
                self.data["current"] = sid
                self.data["state"] = "running"
                # a rerun keeps the earlier attempt's log, so the person sees both
                step.update(state="running", prompt=None, counts=[],
                            started=step["started"] or _now(), ended=None)
            self._changed()
            self.save_log()
            info(f"[{sid}]")
            _LOCAL.sink = _StepLog(self, step)
            outcome = None
            try:
                fn(step, override)
            except StepOutcome as o:
                outcome = o
            except SystemExit as e:          # a stage called die()
                msg = e.code if isinstance(e.code, str) else f"exit status {e.code}"
                info(f"  FAIL  {msg}")
                outcome = StepOutcome("failed", f"The step stopped: {msg}",
                                      actions=("retry", "cancel"))
            except Exception as e:           # noqa: BLE001 - a step must not kill a run
                info(f"  FAIL  {type(e).__name__}: {e}")
                for line in traceback.format_exc().splitlines()[-4:]:
                    info(f"        {line}")
                outcome = StepOutcome("failed", f"The step stopped: {type(e).__name__}: {e}",
                                      actions=("retry", "cancel"))
            finally:
                _LOCAL.sink = None
            override = None
            if outcome is None:
                self._settle(step, "done")
                return True
            if outcome.state in ("skipped", "placeholder"):
                self._settle(step, outcome.state)
                return True
            # waiting or failed: a person is needed
            prompt = self.prompt_for(step, outcome)
            with self.lock:
                # kept after the step settles, so the map can say where the run stopped
                step["waited"] = {"state": outcome.state, "text": outcome.text,
                                  "command": outcome.command}
                step.update(state=outcome.state, prompt=prompt)
                self.data["state"] = outcome.state
            self._refresh(sid, outcome.state)
            action = self.wait(self, step) if not self.cancelled else "cancel"
            with self.lock:
                step["log"].append(f"  ->    {action}")
            if action == "cancel" or self.cancelled:
                self.cancelled = True
                self._settle(step, "failed" if outcome.state == "failed" else "skipped")
                return False
            _LOCAL.sink = _StepLog(self, step)
            try:
                self.answered(step, action)
            finally:
                _LOCAL.sink = None
            self._refresh(sid, f"answered:{action}")
            if action == "skip":
                self._settle(step, "skipped")
                return True
            if action == "stop":                 # the CLI does not retry
                self._settle(step, outcome.state, keep_prompt=True)
                with self.lock:
                    self.data["state"] = "failed"
                return False
            if action == "continue":
                override = "recheck"
            elif action == "use_snapshot":
                override = "use_snapshot"
            # retry, continue, use_snapshot: run the step again

    def _settle(self, step, state, keep_prompt=False):
        with self.lock:
            step["state"] = state
            step["ended"] = _now()
            if not keep_prompt:
                step["prompt"] = None
            if self.data["state"] in ("waiting", "failed") and not keep_prompt:
                self.data["state"] = "running"
        self._refresh(step["id"], state)

    def count(self, step, label, n):
        with self.lock:
            step["counts"].append([label, n])

    # -- the steps ---------------------------------------------------------
    def step_sources(self, step, _o):
        reg = registry()
        roles = {}
        for r in reg.values():
            roles[r["role"]] = roles.get(r["role"], 0) + 1
        info(f"  ok    sources: {len(reg)} in {REGISTRY.relative_to(ROOT)}")
        self.count(step, "Sources", len(reg))
        for role in ("baseline", "discovery", "reference"):
            if role in roles:
                self.count(step, {"baseline": "Baseline", "discovery": "Discovery",
                                  "reference": "Reference only"}[role], roles[role])

    def step_discover(self, step, _o):
        if not self.options["discover"]:
            info("  skip  discover: not asked for (--discover)")
            raise StepOutcome("skipped")
        got = stage_discover([s for s, r in registry().items() if r["role"] == "discovery"])
        sites = got["sites"].values()
        self.count(step, "Sites read", sum(1 for c in sites if "error" not in c))
        self.count(step, "Pages read now", sum(c.get("fetched", 0) for c in sites))
        self.count(step, "Candidates", sum(c.get("candidates", 0) for c in sites))
        waiting = sum(c.get("unscreened", 0) for c in sites)
        if waiting:
            self.count(step, "Pages not screened", waiting)
        self.count(step, "To-do notes written", got["orders"])
        bad = sorted(s for s, c in got["sites"].items() if "error" in c)
        if bad:      # the run goes on: what was found before is still in raw/
            info(f"  note  not read this time: {', '.join(bad)}")

    def step_fetch(self, step, override):
        reg = registry()
        baseline = [s for s, r in reg.items() if r["role"] == "baseline"]
        refetch = self.options["refetch"] and override != "use_snapshot"
        if override == "use_snapshot":
            info("  note  using the snapshot already on disk")
        try:
            done = stage_fetch(baseline, force=refetch, token_file=self.token_file)
        except (SystemExit, Exception) as e:     # noqa: BLE001
            msg = e.code if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}"
            info(f"  FAIL  fetch: {msg}")
            raise StepOutcome("failed", FETCH_FAILED,
                              actions=("retry", "use_snapshot")) from None
        snap = aiid_snapshot()
        self.count(step, "Fetched now", len(done))
        self.count(step, "AIID records in the snapshot", snap["records"])

    def step_manual(self, step, _o):
        if not self.options["manual_dir"]:
            info("  skip  manual: no directory given (--manual DIR)")
            raise StepOutcome("skipped")
        files, incidents = ingest_manual(self.options["manual_dir"])
        self.count(step, "Files", files)
        self.count(step, "Incidents", incidents)

    def step_normalise(self, step, _o):
        reg = registry()
        ids = sorted(s for s, r in reg.items()
                     if (r["role"] == "baseline" or s == MANUAL or r["adapter"] == SITE)
                     and (RAW / s).exists())
        before = {k: r.get("content_hash") for k, r in latest_records().items()}
        new = stage_normalise(ids)
        records = latest_records()
        # the records this run loaded, for the map's "this run" marks (run_new_records)
        with self.lock:
            self.data["new_records"] = {
                "new": sorted(record_key(*k) for k in records if k not in before),
                "changed": sorted(record_key(*k) for k, r in records.items()
                                  if k in before and before[k] != r.get("content_hash"))}
        self.save_log()
        self.count(step, "New or changed", new)
        self.count(step, "Records", len(records))

    def step_prefilter(self, step, _o):
        rows = stage_prefilter()
        by_basis = basis_counts(rows)
        by_flag = flag_counts(rows)
        self.count(step, "Candidates", len(rows))
        for basis, label in ((BASIS_RECENT, "Recent AIID records"),
                             (BASIS_FROZEN, "On the frozen pre-2024 list"),
                             (BASIS_MANUAL, "Added by hand"),
                             (BASIS_FOUND, "Found on a discovery site")):
            if basis in by_basis:
                self.count(step, label, by_basis[basis])
        for flag, label in (("label", "Flagged: tagged by someone else"),
                            ("keyword", "Flagged: matched a keyword")):
            if flag in by_flag:
                self.count(step, label, by_flag[flag])

    def step_read(self, step, override):
        queue = read_queue()
        context = load_context()
        unread = record_only = deeper = 0
        for row in queue:
            ctx = context.get(row_pair(row))
            if ctx is None:
                unread += 1
            elif best_depth(ctx) in ("unreadable", "record"):
                record_only += 1
            else:
                deeper += 1
        self.count(step, "No reading yet", unread)
        self.count(step, "Record text read", record_only)
        self.count(step, "Source read", deeper)
        info(f"  ok    read: {unread} of {len(queue)} queued record(s) have no reading")
        if unread and override != "recheck":
            raise StepOutcome(
                "waiting", f"{unread} queued record(s) have not been read yet. In Claude "
                f"Code, run /classify-incidents; its step 0 reads them and writes "
                f"versions/0.3/context/. One run of this command also does the judging, so "
                f"you will normally not need to run it again at Judge. When it has "
                f"finished and reported back, continue: the count below is taken "
                f"again and shows what is still unread.",
                command="/classify-incidents", actions=("continue", "skip"))

    def step_ready(self, step, _o):
        summary = stage_readiness()
        scope = summary.get("queue", {}).get("scope", {})
        for lvl, label in (("ready", "Ready"), ("provisional", "Provisional"),
                           ("not_ready", "Not ready")):
            self.count(step, label, scope.get(lvl, 0))

    def judgeable(self):
        """Queued records with scope decidable and not already out of scope."""
        queue = read_queue()
        context = load_context()
        out = []
        for row in queue:
            key = row_pair(row)
            verdict = readiness(context.get(key), flagged=is_flagged(row.get("flags")))
            if verdict["scope"]["level"] in ("ready", "provisional") \
                    and not out_of_scope(verdict):
                out.append(key)
        return out

    def step_judge(self, step, override):
        keys = self.judgeable()
        have = set(proposal_rows("extract_gate"))
        missing = [k for k in keys if k not in have]
        self.count(step, "Can be judged", len(keys))
        self.count(step, "Without a proposal", len(missing))
        info(f"  ok    judge: {len(keys)} record(s) can be judged, "
             f"{len(missing)} without a proposal")
        if missing and override != "recheck":
            raise StepOutcome(
                "waiting", f"{len(missing)} record(s) are ready to judge and have no "
                f"proposal. In Claude Code, run /classify-incidents: it skips what is "
                f"already done and judges the rest. If a run from the Read step is "
                f"still going, wait for it to finish and report back. Then continue: "
                f"the count below is taken again and shows what still has no "
                f"proposal.",
                command="/classify-incidents", actions=("continue", "skip"))

    def step_derive(self, step, _o):
        split = stage_derive()
        self.count(step, "In scope", split["in_scope"])
        self.count(step, "Out of scope", split["out_of_scope"])
        self.count(step, "For a person to review", split["review"])

    def step_review(self, step, override):
        # reads the filled sheets, logs the decisions, makes the dossiers a person said
        # yes to, and writes both sheets again
        res = stage_review()
        attested = dossier_source_refs()
        on_sheets = set(decide.records_state(THIS))
        context = load_context()
        manual = sorted(k for k, c in context.items()
                        if c.get("manual") is True and k not in attested
                        and record_key(*k) not in on_sheets)
        due = stage_instances_due()
        scope_left = res["records"]["asked"]
        self.count(step, "Decided on sheet 1 this run", REVIEW_DECIDED["scope"])
        self.count(step, "Records on sheet 1", res["records"]["left"])
        self.count(step, "Of those, asking for your judgement", res["records"]["asked"])
        self.count(step, "Decided on sheet 2 this run", REVIEW_DECIDED["edit"])
        self.count(step, "Incidents with labels to decide", res["incidents"]["left"])
        self.count(step, "Hand-added incidents without a dossier", len(manual))
        self.count(step, "Put in scope by a person, no risk-instance proposal", len(due))
        info(f"  ok    review: {res['records']['asked']} record(s) ask for a decision, "
             f"{res['incidents']['left']} incident(s) have labels to decide, {len(manual)} "
             f"hand-added incident(s) without a dossier; {len(due)} record(s) a person put "
             f"in scope have no risk-instance proposal")
        for sid, rid in manual:
            info(f"  todo  python versions/0.3/pipeline/run.py promote "
                 f"{mari_key_of((sid, rid)) or record_key(sid, rid)}")
        for r in due[:50]:
            info(f"  todo  assign instances to {r['record_key']} (/classify-incidents, "
                 f"call 2)")
        if (scope_left or manual or due) and override != "recheck":
            parts = []
            if scope_left:
                parts.append(f"{scope_left} record(s) wait for a decision: fill "
                             f"input_ma_decision (ok, yes, no, unclear), for yes "
                             f"input_harm_decision (ok, done, could, none, unclear), and "
                             f"for an incident or a hazard input_duplicate_of_decision "
                             f"(ok, new, or a MARI key) in "
                             f"versions/0.3/review/{decide.RECORDS['file']}")
            if manual:
                parts.append(f"{len(manual)} hand-added incident(s) have no dossier: "
                             f"`python versions/0.3/pipeline/run.py promote <mari_key>` makes it")
            text = ("; ".join(parts) + ". ") if parts else ""
            if scope_left:
                text += ("Save the sheets, then press Continue (on a command-line run, "
                         "run `python versions/0.3/pipeline/run.py review`, or this update again): "
                         "the filled sheets are read and fresh ones written. ")
            if res["incidents"]["left"]:
                text += (f"{res['incidents']['left']} incident(s) have labels still to "
                         f"decide on {decide.INCIDENTS['file']}; the run does not wait for "
                         f"them, and reads that sheet whenever review runs. ")
            if due:
                text += (f"{len(due)} record(s) a person put in scope have no "
                         f"risk-instance proposal "
                         f"(`python versions/0.3/pipeline/run.py instances-due` lists them): run "
                         f"/classify-incidents, which assigns their instances. ")
            command = ("python versions/0.3/pipeline/run.py review" if scope_left
                       else "/classify-incidents" if due else "")
            raise StepOutcome("waiting", text.strip(), command=command,
                              actions=("continue", "skip"))

    def step_check(self, step, _o):
        problems_before = len(step["log"])
        rc = stage_check()
        fails = sum(1 for line in step["log"][problems_before:] if "FAIL" in line)
        self.count(step, "Dossiers", len(all_dossiers()))
        self.count(step, "Problems", fails)
        if rc:
            raise StepOutcome(
                "failed", f"The check found {fails} problem(s), listed in the log. Fix "
                f"them, then try again.", actions=("retry", "cancel"))

    def step_index(self, step, _o):
        state = stage_index()
        stage_viz()
        # the map itself is refreshed when the step settles, like every other step's
        self.count(step, "Dossiers", len(state["incidents"]))
        self.count(step, "Queued", len(state["queue"]))


class _StepLog:
    """The thread's sink: appends to a step's log and tells the runner."""

    def __init__(self, run, step):
        self.run, self.step = run, step

    def append(self, line):
        with self.run.lock:
            self.step["log"].append(line)
        self.run._changed()


def cli_wait(run, step):
    """The command line does not wait: say what is needed and go on."""
    prompt = step["prompt"] or {}
    if step["state"] == "failed":
        info(f"  stop  {prompt.get('text', '')}")
        return "stop"
    info(f"  note  {prompt.get('text', '')}")
    info("        Not waiting: the run goes on without it.")
    return "skip"


def stage_update(discover=False, manual_dir="", refetch=False, token_file=None):
    if manual_dir and not Path(manual_dir).expanduser().is_dir():
        die(f"--manual {manual_dir!r} is not a directory")
    opts = [o for o, on in (("--discover", discover), ("--refetch", refetch),
                            (f"--manual {manual_dir}", manual_dir)) if on]
    info(f"update {' '.join(opts)}".rstrip() + ": "
         + " -> ".join(sid for sid, _t, _n in STEPS))
    run = UpdateRun(discover=discover, refetch=refetch,
                    manual_dir=str(Path(manual_dir).expanduser().resolve())
                    if manual_dir else "",
                    token_file=token_file)
    try:
        state = run.run()
    except BaseException as e:           # ctrl-c, or a bug: the log still says so
        with run.lock:
            run.data["state"] = "cancelled" if isinstance(e, KeyboardInterrupt) \
                else "failed"
        run.finish()
        raise
    info(f"{state}.")
    info(f"log: {run.log_file().relative_to(ROOT)}")
    return 0 if state == "done" else 1


# --------------------------------------------------------------------- runs
#
# The retained logs: state/runs/<run id>.json, real runs only. A test run keeps none.
# Read-only here.

def run_logs():
    """(path, log) of every retained run, newest first."""
    out = []
    for path in sorted(RUNS.glob("*.json")) if RUNS.is_dir() else []:
        try:
            out.append((path, json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, json.JSONDecodeError):
            continue
    out.sort(key=lambda pl: (str(pl[1].get("id", "")), pl[0].name), reverse=True)
    return out


def stage_runs(ref=None):
    logs = run_logs()
    if ref is None:
        if not logs:
            info(f"no retained runs in {RUNS.relative_to(ROOT)}/")
        for path, log in logs:
            opts = " ".join(k if v is True else f"{k}={v}"
                            for k, v in (log.get("options") or {}).items()
                            if v not in (False, "", None))
            info(f"{path.stem:24s} {'test' if log.get('test') else 'real':4s} "
                 f"{log.get('state', '?'):9s} {opts}".rstrip())
        return 0
    hits = [(p, log) for p, log in logs if ref in (p.stem, log.get("id"))]
    if not hits:
        die(f"no retained run {ref!r}; `run.py runs` lists them")
    if len(hits) > 1:
        die(f"{ref!r} names {len(hits)} runs: "
            + ", ".join(str(p.relative_to(ROOT)) for p, _ in hits) + "; give the file name")
    path, log = hits[0]
    info(f"{path.relative_to(ROOT)}: {'test' if log.get('test') else 'real'} run, "
         f"{log.get('state', '?')}")
    for entry in log.get("trace") or []:
        at = str(entry.get("at", ""))[11:] or entry.get("at", "")
        changes = ", ".join(f"{k} {'-' if a is None else a} -> {'-' if b is None else b}"
                            for k, (a, b) in (entry.get("changed") or {}).items())
        if entry.get("error"):
            changes = (changes + "; " if changes else "") + f"map not computed: {entry['error']}"
        info(f"{at:8s}  {entry.get('step') or '-':10s} {entry.get('event', ''):18s} "
             f"{changes or 'no change'}".rstrip())
    return 0


# --------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    up = sub.add_parser("update", help="run every step, saying what needs a person")
    up.add_argument("--discover", action="store_true",
                    help="read the sites of the discovery sources for new candidates")
    up.add_argument("--manual", metavar="DIR", default="",
                    help="add the .txt/.md incident write-ups in DIR")
    up.add_argument("--refetch", action="store_true",
                    help="fetch AIID again instead of reusing the snapshot (needs the "
                         "token and network)")
    up.add_argument("--token-file")

    sv = sub.add_parser("serve", help="the front end, on http://127.0.0.1:<port>/")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--token-file")

    tr = sub.add_parser("testrun", help="a dry run of update on made-up incidents, in a "
                                        "scratch folder; answers every prompt itself")
    tr.add_argument("--discover", action="store_true")
    tr.add_argument("--refetch", action="store_true",
                    help="the first fetch fails on purpose; the run tries again")
    tr.add_argument("--manual", action="store_true",
                    help="include the sample hand-written write-up")
    tr.add_argument("--skip", nargs="+", action="extend", default=[], metavar="STEP",
                    help="answer `skip` at these steps instead of continuing: read, judge or review")

    rs = sub.add_parser("runs", help="list the retained run logs, or show one run's trace")
    rs.add_argument("run", nargs="?", help="a run id, or its log's file name")

    f = sub.add_parser("fetch")
    f.add_argument("source_id", nargs="+")
    f.add_argument("--token-file")
    f.add_argument("--force", action="store_true")

    n = sub.add_parser("normalise")
    n.add_argument("source_id", nargs="+")

    d = sub.add_parser("discover")
    d.add_argument("source_id", nargs="*")

    sub.add_parser("prefilter")

    p = sub.add_parser("promote")
    p.add_argument("ref", nargs="+",
                   help="the record's MARI key, e.g. MARI-0058, as the review sheets show "
                        "it; or its internal record_key, <source_id>:<record_id>")
    p.add_argument("--force", action="store_true",
                   help="scaffold even if the record is not ready to classify")

    sub.add_parser("readiness")
    sub.add_parser("derive", help="derive the labels from the extract_gate proposals, "
                                  "by rule, into ledger/ledger.csv; then run review, so "
                                  "the sheets show them (an update's Derive step does not: "
                                  "its Review step follows)")
    dd = sub.add_parser("dedupe", help="propose, for each record not yet in an incident, "
                                       "the existing incident it duplicates, or new")
    dd.add_argument("--measure", action="store_true",
                    help="report how the rules do on the incidents the curator merged")
    sub.add_parser("instances-due", help="list the records a person put in scope "
                                         "that have no risk-instance proposal")
    sub.add_parser("proposals-due", help="list the admitted incidents with no proposal yet "
                                         "for their instances, their actor count and "
                                         "interaction kind, or their risk factors")
    sub.add_parser("review", help="read the filled review sheets in versions/0.3/review/, log the "
                                  "decisions, make the dossiers a person said yes to, and "
                                  "write both sheets again")

    sh = sub.add_parser("sheets", help="write the review sheets again from the ledger, "
                        "without reading them; what you typed and no review read is kept")
    sh.add_argument("--only", action="append", choices=["records", "incidents"],
                    help="only this sheet (records is sheet 1, incidents sheet 2)")
    mg = sub.add_parser("merge", help="one event became two incidents: move the first one's "
                                      "sources and decisions to the second")
    mg.add_argument("gone", help="the MARI key of the incident that goes")
    mg.add_argument("kept", help="the MARI key of the incident that stays")
    mg.add_argument("--reason", required=True, help="why they are one event; it is logged")
    sub.add_parser("index")
    sub.add_parser("viz")
    sub.add_parser("report", help="build the published report from the last index; "
                                  "not part of update")
    sub.add_parser("check")

    args = ap.parse_args()

    if args.cmd == "update":
        sys.exit(stage_update(args.discover, args.manual, args.refetch, args.token_file))
    elif args.cmd == "serve":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import serve
        serve.serve(sys.modules[__name__], args.port, args.token_file)
    elif args.cmd == "testrun":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import testenv
        sys.exit(testenv.cli(sys.modules[__name__], discover=args.discover,
                             refetch=args.refetch, manual=args.manual, skip=args.skip))
    elif args.cmd == "runs":
        sys.exit(stage_runs(args.run))
    elif args.cmd == "fetch":
        stage_fetch(args.source_id, args.force, args.token_file)
    elif args.cmd == "normalise":
        stage_normalise(args.source_id)
    elif args.cmd == "discover":
        ids = args.source_id or [s for s, r in registry().items()
                                 if r["role"] == "discovery"]
        stage_discover(ids)
    elif args.cmd == "prefilter":
        stage_prefilter()
    elif args.cmd == "promote":
        stage_promote(args.ref, args.force)
    elif args.cmd == "readiness":
        stage_readiness()
    elif args.cmd == "dedupe":
        stage_dedupe(measure=args.measure)
    elif args.cmd == "derive":
        # fresh labels give fresh sheets. This is the whole review step, not only the
        # writing: a sheet a person has filled in is read before it is replaced. An
        # update's Derive step does not do this, since its Review step comes next.
        stage_derive()
        stage_review()
    elif args.cmd == "review":
        stage_review()
    elif args.cmd == "merge":
        stage_merge(args.gone.upper(), args.kept.upper(), args.reason)
    elif args.cmd == "sheets":
        stage_sheets(tuple(args.only) if args.only else ("records", "incidents"))
    elif args.cmd == "instances-due":
        stage_instances_due()
    elif args.cmd == "proposals-due":
        stage_proposals_due()
    elif args.cmd == "index":
        stage_index()
    elif args.cmd == "viz":
        stage_viz()
    elif args.cmd == "report":
        stage_report()
    elif args.cmd == "check":
        sys.exit(stage_check())


if __name__ == "__main__":
    main()
