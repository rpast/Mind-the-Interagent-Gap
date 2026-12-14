"""Screen: a small model reads each page discover found and says whether it reports a case.

It decides no label. It picks the pages a person and a stronger model then read and judge:
"yes" and "maybe" pass, "no" does not. The prompt is prompts/<PROMPT>.md; how it did on
documents whose answer was known is in out/calibration/screen_document_*.jsonl.

The model is called through the Claude Code command line (`claude -p`), so it runs on the
plan of whoever runs it and needs no API key. It gets one page at a time, no tools, no
project files and no settings: the page is data from outside.

Answers are kept in raw/<source>/screen/answers.jsonl, one line each, the last line of a
page being the one in force. A page is asked about again only when its text, the prompt or
the model changes, so a run that stopped halfway goes on where it stopped.
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROMPT = "screen_document.v2"
MODEL = "claude-haiku-5-5"
EFFORT = "medium"
PASS = ("yes", "maybe")
WORKERS = int(os.environ.get("SCREEN_WORKERS", "4"))    # each is a process of its own
TRIES = 2
TIMEOUT = 600
GIVE_UP = 6                 # pages failing in a row: the plan's limit, or no network
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["verdict", "cases", "reason"],
    "properties": {
        "verdict": {"type": "string", "enum": ["yes", "maybe", "no"]},
        "reason": {"type": "string"},
        "cases": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["what", "setting", "quote", "where"],
            "properties": {
                "what": {"type": "string"},
                "setting": {"type": "string",
                            "enum": ["real_world", "simulation", "experiment"]},
                "quote": {"type": "string"},
                "where": {"type": "string"}}}}}}


class ScreenError(Exception):
    """The model gave no usable answer."""


def message(page):
    return (f"<document>\n<title>{page['title']}</title>\n<date>{page['date']}</date>\n"
            f"{page['text']}\n</document>\n\nScreen this document.")


def basis_of(page, prompt_text):
    """What an answer rests on; another value means the page must be asked about again."""
    whole = "\0".join((MODEL, EFFORT, prompt_text, message(page)))
    return hashlib.sha256(whole.encode()).hexdigest()[:24]


def _plain(text):
    text = text.translate(str.maketrans("“”‘’\xa0", "\"\"'' "))
    return re.sub(r"\s+", " ", text).strip().lower()


def ask(page, prompt_file, cwd):
    """One page -> (answer, cost at list price). Raises ScreenError."""
    cmd = ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--tools", "",
           "--system-prompt-file", str(prompt_file), "--setting-sources", "",
           "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
           "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
    why = ""
    for _ in range(TRIES):
        try:
            r = subprocess.run(cmd, input=message(page), capture_output=True, text=True,
                               cwd=cwd, timeout=TIMEOUT,
                               env={**os.environ, "DISABLE_PROMPT_CACHING": "1"})
        except FileNotFoundError:
            raise ScreenError("the `claude` command is not installed") from None
        except subprocess.TimeoutExpired:
            why = f"no answer in {TIMEOUT} s"
            continue
        try:
            got = json.loads(r.stdout)
        except ValueError:
            why = (r.stderr or r.stdout).strip()[:200] or f"exit code {r.returncode}"
            continue
        answer = got.get("structured_output")
        if isinstance(answer, dict) and answer.get("verdict") in ("yes", "maybe", "no"):
            return answer, got.get("total_cost_usd") or 0
        why = " ".join(str(got.get("result") or got.get("subtype") or "no answer").split())[:200]
    raise ScreenError(why)


def answers_path(folder):
    # a folder down, since normalise reads every *.jsonl that lies in raw/<source>/
    return folder / "screen" / "answers.jsonl"


def read_answers(folder):
    """{page id: its newest answer}."""
    path = answers_path(folder)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {a["source_record_id"]: a for a in map(json.loads, filter(str.strip, f))}


def screen_pages(todo, prompts, today, info):
    """Ask about every page that has no answer in force. `todo`: {raw/<source>: its pages}.
    Returns {folder: {"screened": n, "unscreened": n}} and the cost at list price."""
    prompt_file = (Path(prompts) / f"{PROMPT}.md").resolve()    # run from an empty folder
    prompt_text = prompt_file.read_text(encoding="utf-8")
    jobs, out = [], {}
    for folder, pages in todo.items():
        have = read_answers(folder)
        due = [(folder, p, basis_of(p, prompt_text)) for p in pages]
        due = [j for j in due
               if (have.get(j[1]["source_record_id"]) or {}).get("basis") != j[2]]
        out[folder] = dict(screened=0, unscreened=len(due))
        jobs += due
        if due:
            answers_path(folder).parent.mkdir(parents=True, exist_ok=True)
    if not jobs:
        return out, 0
    info(f"          {len(jobs)} pages to screen with {MODEL}, {WORKERS} at a time")
    lock, state = threading.Lock(), dict(done=0, cost=0.0, row=0, stop=False)

    def one(job):
        folder, page, basis = job
        if state["stop"]:
            return
        try:
            answer, cost = ask(page, prompt_file, cwd)
        except ScreenError as e:
            with lock:
                state["row"] += 1
                info(f"  note  {folder.name}: {page['source_record_id']} not screened: {e}")
                if state["row"] >= GIVE_UP and not state["stop"]:
                    state["stop"] = True
                    info(f"  note  {GIVE_UP} failures in a row; the rest is left. Run "
                         f"discover again to go on")
            return
        text = _plain(f"{page['title']}\n{page['text']}")
        for c in answer["cases"]:
            c["quote_verbatim"] = bool(c["quote"].strip()) and _plain(c["quote"]) in text
        row = dict(source_record_id=page["source_record_id"], verdict=answer["verdict"],
                   reason=answer["reason"], cases=answer["cases"], prompt=PROMPT,
                   model=MODEL, effort=EFFORT, screened_on=today, basis=basis)
        with lock:
            with open(answers_path(folder), "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            out[folder]["screened"] += 1
            out[folder]["unscreened"] -= 1
            state.update(done=state["done"] + 1, cost=state["cost"] + cost, row=0)
            if state["done"] % 50 == 0:
                info(f"          {state['done']} of {len(jobs)} pages screened, "
                     f"${state['cost']:.2f} at list price")

    with tempfile.TemporaryDirectory(prefix="screen_") as cwd:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(one, jobs))
    return out, state["cost"]
