"""Read and judge the pages discover found: the source pass and call 1, one page at a time.

For each record queued with basis `found`, whose page text discover keeps in
raw/<source>/pages/:

  1. enrich_context, source pass: the model is given the whole page and writes down the
     eight facts -> context/<source>.jsonl
  2. extract_gate: it is given the record and that reading, not the page, and answers the
     gates' questions -> proposals/extract_gate.<date>.jsonl. Only where the reading says
     several agents, or does not say how many.

It writes proposals. `run.py derive` makes the labels and a person decides. The prompts are
the files the /classify-incidents skill uses, whole; only the batching differs. The model is
called as in screen.py: no tools, no project files, on the plan of whoever runs it. What is
already written is skipped, so a stopped run goes on where it stopped.

    python versions/0.3/pipeline/read_pages.py [--limit N] [source_id ...]
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "pipeline"))
import discover  # noqa: E402
import screen  # noqa: E402

MODEL, EFFORT = "claude-opus-5-5", "medium"
READ, GATE = "enrich_context.v3", "extract_gate.v7"
WORKERS = int(os.environ.get("SCREEN_WORKERS", "4"))
TRIES, TIMEOUT, GIVE_UP = 3, 900, 6
FACTS = ["agents", "interaction", "multiplicity", "setting", "cooperation", "objectives",
         "mechanism", "harm"]


def obj(props, **more):
    return {"type": "object", "additionalProperties": False, "required": list(props),
            "properties": props, **more}


def one_of(*values):
    return {"type": "string", "enum": list(values)}


TEXT = {"type": "string"}
READ_SCHEMA = obj({
    "agent_count": one_of("none", "one", "several", "unknown"),
    "attack": {"type": "boolean"},
    "depth": one_of("secondary", "primary_partial", "primary_full"),
    "note": TEXT,
    "facts": obj({f: obj({"status": one_of("stated", "not_stated", "not_applicable", "unread"),
                          "text": TEXT, "quote": TEXT}) for f in FACTS})})
GATE_SCHEMA = obj({
    "n_ai_agents": {"type": ["integer", "null"]},
    "agent_names": {"type": "array", "items": TEXT},
    "interaction_present": {"type": ["boolean", "null"]},
    "interaction_kind": one_of("communication", "one-acting-on-another", "shared-environment",
                               "none", "unclear"),
    "setting": one_of("deployed", "researcher_built", "narrow_probe", "none"),
    "stakes": one_of("real", "simulated", "none"),
    "environment_controlled_by": one_of("experimenter", "operator", "nobody", "unclear"),
    "single_agent_counterfactual": one_of("could", "could_not", "unclear"),
    "multiplicity_role": one_of("load_bearing", "incidental", "unreported", "not_applicable"),
    "cooperation_occurred": one_of("yes", "no", "unclear"),
    "cooperation_expected": one_of("expected", "unexpected", "unclear"),
    "objective_relation": one_of("identical", "mixed", "opposing", "unclear"),
    "harm_status": {"type": ["string", "null"], "enum": ["done", "could", "none", "unclear", None]},
    "confidence": one_of("high", "medium", "low"),
    "uncertainty_reason": TEXT,
    "quotes": {"type": "object", "additionalProperties": TEXT}})

READ_ASK = """Source pass. The record is flagged. Its page was fetched for you and is given
whole below; fetch nothing else.

- The page may describe several failures. Read for one: the failure that most plainly arises
  between two or more AI agents. All eight facts are about that one. Name the others, one
  short phrase each, in `note`.
- `depth`: `primary_full` if the page is the account of those who ran, observed or
  investigated the event themselves; `primary_partial` if it summarises a fuller paper or
  report of their own that is not given here; `secondary` if it retells somebody else's
  event or paper. Say in `note` which fuller source there is.
- Give your answer as the structured output: `depth` and `note` stand for the `read` list.
"""


class Failed(Exception):
    pass


def ask(prompt, schema, text, cwd):
    """-> (answer, cost). Raises Failed when the model gives none."""
    cmd = ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--tools", "",
           "--system-prompt-file", str(TREE / "prompts" / f"{prompt}.md"),
           "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--output-format", "json",
           "--json-schema", json.dumps(schema)]
    try:
        r = subprocess.run(cmd, input=text, capture_output=True, text=True, cwd=cwd,
                           timeout=TIMEOUT, env={**os.environ, "DISABLE_PROMPT_CACHING": "1"})
        got = json.loads(r.stdout)
    except subprocess.TimeoutExpired:
        raise Failed(f"no answer in {TIMEOUT} s") from None
    except ValueError:
        raise Failed(" ".join((r.stderr or r.stdout).split())[:200] or "no output") from None
    if not isinstance(got.get("structured_output"), dict):
        why = got.get("result") or got.get("subtype") or "no answer"
        raise Failed(" ".join(str(why).split())[:200])
    return got["structured_output"], got.get("total_cost_usd") or 0


def holds(quote, text):
    """Is a quote in the text, each part of it where it is cut with an ellipsis?"""
    parts = [screen._plain(p) for p in re.split(r"\[?(?:…|\.\.\.)\]?", quote)]
    parts = [p for p in parts if p]
    return bool(parts) and all(p in text for p in parts)


def bad_quotes(facts, text):
    return [n for n, f in facts.items() if f["status"] == "stated" and not holds(f["quote"], text)]


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source_id", nargs="*")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    today = date.today().isoformat()
    with open(TREE / "ledger" / "ledger.csv", encoding="utf-8", newline="") as f:
        queue = [r["record_key"] for r in csv.DictReader(f) if r["queue_basis"] == "found"
                 and (not args.source_id or r["source_id"] in args.source_id)]
    sources = {k.split(":", 1)[0] for k in queue}
    records = {r["record_key"]: r for s in sources
               for r in read_jsonl(TREE / "records" / f"{s}.jsonl")}
    context = {r["record_key"]: r for s in sources
               for r in read_jsonl(TREE / "context" / f"{s}.jsonl")}
    judged = {r["record_key"] for p in (TREE / "proposals").glob("extract_gate.*.jsonl")
              for r in read_jsonl(p)}
    due = [k for k in queue if k not in context
           or context[k]["agent_count"] in ("several", "unknown") and k not in judged]
    due = due[:args.limit]
    print(f"{len(due)} of {len(queue)} pages to read and judge with {MODEL}", flush=True)
    lock, state = threading.Lock(), dict(done=0, cost=0.0, row=0, stop=False)

    def append(path, row):
        with lock, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def attempt(prompt, schema, text, good=lambda a: True):
        """The first answer that is good, else the last one given."""
        last, why = None, ""
        for _ in range(TRIES):
            try:
                last, cost = ask(prompt, schema, text, cwd)
            except Failed as e:
                why = str(e)
                continue
            with lock:
                state["cost"] += cost
            if good(last):
                break
        if last is None:
            raise Failed(why)
        return last

    def read(key, rec):
        sid, rid = key.split(":", 1)
        page = json.loads(discover.cache_path(TREE / "raw" / sid, rid).read_text("utf-8"))
        plain = screen._plain(f"{page['title']}\n{page['text']}")
        a = attempt(READ, READ_SCHEMA, READ_ASK + f"""
Record: {json.dumps({k: rec[k] for k in ('source_id', 'source_record_id', 'title', 'date', 'url')}, ensure_ascii=False)}

<document>
<title>{page['title']}</title>
<date>{page['date']}</date>
{page['text']}
</document>""", lambda x: not bad_quotes(x["facts"], plain))
        note = a["note"]
        for name in bad_quotes(a["facts"], plain):
            # a fact whose quote is not on the page is not stated by it
            a["facts"][name].update(status="unread", quote="")
            note += f" The quote given for {name} is not on the page; the fact is left unread."
        row = {"record_key": key, "source_id": sid, "source_record_id": rid,
               "agent_count": a["agent_count"], "attack": a["attack"],
               "read": [{"url": rec["url"], "depth": a["depth"], "read_on": today,
                         "note": note.strip()}],
               "facts": {n: a["facts"][n] for n in FACTS},
               "provenance": {"method": "enrich_context@v3", "prompt_id": "enrich_context",
                              "prompt_version": "v3", "pass": "source", "model": MODEL,
                              "effort": EFFORT, "run_date": today}}
        append(TREE / "context" / f"{sid}.jsonl", row)
        return row

    def one(key):
        if state["stop"]:
            return
        rec = records[key]
        try:
            ctx = context.get(key) or read(key, rec)
            if ctx["agent_count"] in ("several", "unknown"):
                shown = {k: rec[k] for k in ("source_id", "source_record_id", "title", "date",
                                             "url", "text")}
                a = attempt(GATE, GATE_SCHEMA, "Record:\n" + json.dumps(shown, ensure_ascii=False)
                            + "\n\nContext row:\n" + json.dumps(
                                {k: ctx[k] for k in ("agent_count", "attack", "read", "facts")},
                                ensure_ascii=False)
                            + "\n\nGive your answer for this one record.")
                append(TREE / "proposals" / f"extract_gate.{today}.jsonl",
                       {"record_key": key, "source_id": rec["source_id"],
                        "source_record_id": rec["source_record_id"], **a,
                        "prompt_id": "extract_gate", "prompt_version": "v7",
                        "model": MODEL, "run_date": today})
        except Failed as e:
            with lock:
                state["row"] += 1
                print(f"  note  {key}: {e}", flush=True)
                if state["row"] >= GIVE_UP and not state["stop"]:
                    state["stop"] = True
                    print(f"  note  {GIVE_UP} failures in a row; the rest is left", flush=True)
            return
        with lock:
            state.update(done=state["done"] + 1, row=0)
            if state["done"] % 10 == 0:
                print(f"  {state['done']} of {len(due)}, ${state['cost']:.2f} at list price",
                      flush=True)

    with tempfile.TemporaryDirectory(prefix="read_") as cwd:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(one, due))
    print(f"done: {state['done']} of {len(due)}, ${state['cost']:.2f} at list price")


if __name__ == "__main__":
    main()
