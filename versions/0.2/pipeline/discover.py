"""Discover: read the sites of the discovery sources for incidents AIID does not carry.

A source with adapter `site` in registry/sources.csv is read here. Where its pages are
listed (feeds, sitemaps) is registry/discovery_sites.csv. For each source:

  1. list     every feed and sitemap -> the pages whose address matches `include`
  2. fetch    each page not read yet, or changed since (the sitemap's lastmod)
  3. screen   by fixed words: does the page speak of several agents acting on each
              other, and of something that went wrong? Recall first: a page that passes
              is a candidate to read and nothing more.

It writes, per source:
  raw/<source>/pages/       each page's text. Local only, never committed: the texts are
                            their authors' and the repository is public
  raw/<source>/seen.csv     every page listed and what the screen said of it
  raw/<source>/found.jsonl  the candidates, with short extracts; `normalise` makes their
                            records
  raw/<source>/FETCHED.md   the day it was last read

A site's robots.txt is obeyed for our own agent and for Claude's, since a Claude model
reads what is found. A page or site that refuses is reported and left; nothing is tried
around it.
"""
import csv
import gzip
import hashlib
import html
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

USER_AGENT = "incident-discover/0.3"
ROBOT_NAMES = (USER_AGENT, "ClaudeBot", "Claude-User", "Claude-Web", "anthropic-ai")
DELAY = 0.7                 # seconds between two requests to one source
TIMEOUT = 40
MAX_BYTES = 8_000_000
SEEN_COLS = ["source_record_id", "date", "date_basis", "screen", "agents_terms",
             "event_terms", "title", "url", "listed_mod", "fetched_at"]
SITE_COLS = ["source_id", "kind", "url", "include", "exclude", "skip_categories", "note"]

# ------------------------------------------------------------------- screen
#
# SCREEN_RULE names the word lists below; change it with them. Every cached page is
# screened again on each run, so a new rule needs no new fetch.
SCREEN_RULE = "site screen 2026-12-13"

# several agents, or one agent acting on another
AGENTS_TERMS = {
    "multi-agent": r"multi-?agent",
    "agent-to-agent": r"(?:agent|model|llm|bot|ai)[- ]to[- ](?:agent|model|llm|bot|ai)\b",
    "swarm": r"\bswarms?\b",
    "collusion": r"\bcollu(?:de[sd]?|ding|sion)\b",
    "other agents": r"\b(?:other|another|fellow|peer|multiple|several|two|three|many|"
                    r"parallel|concurrent|hundreds of|thousands of) (?:\w+ ){0,2}"
                    r"(?:agents|ai systems|bots)\b|\b(?:another|fellow|peer) (?:ai )?agent\b",
    "agents together": r"\bagents (?:\w+ ){0,3}(?:each other|one another|together|"
                       r"cooperat\w+|coordinat\w+|communicat\w+|compet\w+|shar(?:e|ed|ing)|"
                       r"interact\w*|negotiat\w+|bargain\w*|trad(?:e|ed|ing))\b",
    "subagents": r"\bsub-?agents?\b",
    "group of agents": r"\b(?:society|societies|populations?|groups?|teams?|networks?|fleets?|"
                       r"communit(?:y|ies)) of (?:\w+[- ]){0,3}(?:agents|llms|models|bots)\b",
}
# something went wrong, or was shown to
EVENT_TERMS = {
    "incident": r"\bincidents?\b",
    "unauthorised": r"\bun(?:authori[sz]ed|sanctioned|intended|expected(?:ly)?)\b",
    "breach": r"\b(?:breach(?:e[sd])?|compromis(?:e[sd]?|ing)|intrusions?|exfiltrat\w+|"
              r"hijack\w*|hacked|jailbr\w+)\b",
    "escape": r"\b(?:escap(?:e[sd]?|ing)|broke out|sandbox escape)\b",
    "attack": r"\b(?:attack(?:s|ed|ers?)?|malicious(?:ly)?|prompt injections?|worms?|"
              r"sabotag\w+|poison\w+)\b",
    "deception": r"\b(?:decei\w+|decept\w+|scheming|impersonat\w+|collu\w+)\b",
    "failure": r"\b(?:fail(?:ed|ures?)|misalign\w+|misbehav\w+|harm(?:s|ed|ful)?)\b",
    "breakdown": r"\b(?:collaps\w+|cascad\w+|contagio\w+|escalat\w+|free-?rid\w+|"
                 r"deadlock\w*|price[- ]fixing|supracompetitive)\b",
}
AGENTS_RE = {k: re.compile(v, re.I) for k, v in AGENTS_TERMS.items()}
EVENT_RE = {k: re.compile(v, re.I) for k, v in EVENT_TERMS.items()}
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“(\[])|\n+")
NEAR = 1                    # sentences either side in which the two must meet
MANY = 3                    # sentences on several agents that pass a page on their own
EXTRACTS = 4
EXTRACT_CHARS = 320


def screen(title, text):
    """-> (candidate, agents terms, event terms, extracts). A page is a candidate when
    words of both kinds stand within NEAR sentences of each other, or when several agents
    are what it is about: named in the title, or in MANY sentences."""
    sents = [s.strip() for s in SENTENCE_RE.split(f"{title}.\n{text}") if s.strip()]
    ag = [{k for k, rx in AGENTS_RE.items() if rx.search(s)} for s in sents]
    ev = [{k for k, rx in EVENT_RE.items() if rx.search(s)} for s in sents]
    agents, events, hits = set(), set(), []
    about = any(rx.search(title) for rx in AGENTS_RE.values()) \
        or sum(1 for a in ag if a) >= MANY
    for i, a in enumerate(ag):
        if not a:
            continue
        near = set().union(*ev[max(0, i - NEAR):i + NEAR + 1])
        if near or about:
            agents |= a
            events |= near
            hits.append((-(len(a) + len(near | ev[i])), i))
    extracts = [sents[i][:EXTRACT_CHARS] for _, i in sorted(sorted(hits)[:EXTRACTS],
                                                            key=lambda h: h[1])]
    return bool(hits), sorted(agents), sorted(events), extracts


# ------------------------------------------------------------------ reading

class _Text(HTMLParser):
    """The visible text of a page, a line per block; the page's own meta and dates."""
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "form",
            "button", "template"}
    VOID = {"br", "img", "meta", "link", "input", "hr", "source", "wbr"}
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "section",
             "article", "blockquote", "pre", "td", "th", "figcaption", "dt", "dd"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.meta, self.title, self.times = [], [], {}, "", []
        self.in_title, self.ld, self.in_ld = False, [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            name = a.get("property") or a.get("name") or a.get("itemprop")
            if name and a.get("content"):
                self.meta.setdefault(name.lower(), a["content"])
        elif tag == "time" and a.get("datetime"):
            self.times.append(a["datetime"])
        elif tag == "title" and not self.skip:
            self.in_title = not self.title
        elif tag == "script" and a.get("type") == "application/ld+json":
            self.in_ld = True
        if tag in self.SKIP:
            self.skip.append(tag)
        elif tag in self.BLOCK and not self.skip:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_ld = False
        if tag in self.skip:
            while self.skip and self.skip.pop() != tag:
                pass
        elif tag in self.BLOCK and not self.skip:
            self.out.append("\n")

    def handle_data(self, data):
        if self.in_ld:
            self.ld.append(data)
        elif self.in_title:
            self.title += data
        elif not self.skip:
            self.out.append(data)


MONTHS = ("january february march april may june july august september october november "
          "december").split()
WRITTEN_RE = re.compile(
    r"\b(?:(\d{1,2})\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+"
    r"(?:(\d{1,2})(?:st|nd|rd|th)?,?\s+)?(20\d{2})\b", re.I)


def iso_day(value):
    """An ISO day out of a feed's or a page's date, or ''."""
    value = str(value or "").strip()
    m = re.match(r"(20\d{2}-\d{2}-\d{2})", value)
    if m:
        return m.group(1)
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return ""


def written_date(text):
    """The first date written out in a page's first lines: '13 November 2026'."""
    m = WRITTEN_RE.search(text[:1500])
    if not m:
        return ""
    month = next(i for i, n in enumerate(MONTHS, 1) if n.startswith(m.group(2).lower()))
    day = m.group(1) or m.group(3)
    try:
        return date(int(m.group(4)), month, int(day)).isoformat() if day \
            else f"{m.group(4)}-{month:02d}"
    except ValueError:
        return ""


def read_page(markup):
    """-> {title, text, date, date_basis} of a page's HTML."""
    p = _Text()
    p.feed(markup)
    p.close()
    text = re.sub(r"[ \t\xa0]+", " ", "".join(p.out))
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    title = html.unescape(p.meta.get("og:title") or p.title).strip()
    for name in ("article:published_time", "datepublished", "date", "citation_date",
                 "citation_publication_date"):
        if iso_day(p.meta.get(name)):
            return dict(title=title, text=text, date=iso_day(p.meta[name]), date_basis="page")
    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', " ".join(p.ld) or markup)
    if m and iso_day(m.group(1)):
        return dict(title=title, text=text, date=iso_day(m.group(1)), date_basis="page")
    if p.times and iso_day(p.times[0]):
        return dict(title=title, text=text, date=iso_day(p.times[0]), date_basis="page")
    day = written_date(text)
    return dict(title=title, text=text, date=day, date_basis="written" if day else "")


def address_year(url):
    """The year an address ends in, as a paper's does: .../agent-smith-2024."""
    m = re.search(r"-(20\d{2})/?$", url)
    return m.group(1) if m else ""


def before(day, since):
    """Is a date, whole or partial, earlier than `since`? 2024 is not before 2024-01-01."""
    return bool(day) and day < since[:len(day)]


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def read_listing(kind, data):
    """-> [{url, title, date, mod, categories}] of a feed or a sitemap."""
    root = ET.fromstring(data)
    out = []
    if kind == "sitemap":
        for node in root:
            kids = {_local(c.tag): (c.text or "").strip() for c in node}
            if kids.get("loc"):
                out.append(dict(url=kids["loc"], title="", date="",
                                mod=iso_day(kids.get("lastmod")), categories=[]))
        return out
    for node in root.iter():
        if _local(node.tag) not in ("item", "entry"):
            continue
        one = dict(url="", title="", date="", mod="", categories=[])
        for c in node:
            name, text = _local(c.tag), (c.text or "").strip()
            if name == "link":
                one["url"] = one["url"] or text or c.get("href", "")
            elif name == "title":
                one["title"] = text
            elif name in ("pubDate", "published"):
                one["date"] = iso_day(text)
            elif name == "category" and (text or c.get("term")):
                one["categories"].append(text or c.get("term"))
        if one["url"]:
            out.append(one)
    return out


class Refused(Exception):
    """The site says no: robots.txt, or 401, 403, 429."""


class Web:
    """One source's polite reader: robots.txt first, one request at a time."""

    def __init__(self, delay=DELAY):
        self.delay, self.last, self.robots = delay, 0.0, {}

    def _open(self, url):
        wait = self.last + self.delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read(MAX_BYTES)
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return r.geturl(), r.headers, data
        finally:
            self.last = time.monotonic()

    def allowed(self, url):
        parts = urlsplit(url)
        site = f"{parts.scheme}://{parts.netloc}"
        if site not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                _, _, data = self._open(site + "/robots.txt")
                rp.parse(data.decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as e:
                # no such file means no rules; anything else means ask nobody
                rp.parse([] if e.code in (404, 410) else ["User-agent: *", "Disallow: /"])
            self.robots[site] = rp
        return all(self.robots[site].can_fetch(name, url) for name in ROBOT_NAMES)

    def get(self, url):
        if not self.allowed(url):
            raise Refused(f"robots.txt does not allow {url}")
        try:
            final, headers, data = self._open(url)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                raise Refused(f"{e.code} from {url}") from None
            raise
        if urlsplit(final).netloc != urlsplit(url).netloc and not self.allowed(final):
            raise Refused(f"robots.txt does not allow {final}")
        return headers, data


# ------------------------------------------------------------------ a source

def page_id(url, main_host):
    """A page's id within its source: its path, with its host first when that is not the
    source's main one."""
    parts = urlsplit(url)
    path = parts.path.strip("/")
    return path if parts.netloc == main_host else f"{parts.netloc}/{path}"


def cache_path(folder, rid):
    return folder / "pages" / (hashlib.sha256(rid.encode()).hexdigest()[:20] + ".json")


def read_sites(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows


def list_pages(web, sites, info):
    """{page id: listing row} over every feed and sitemap of one source. A page both
    list keeps the feed's title and date and the sitemap's lastmod."""
    main_host = urlsplit(sites[0]["url"]).netloc
    pages, skip = {}, set()
    for site in sites:
        _, data = web.get(site["url"])
        rows = read_listing(site["kind"], data)
        inc = re.compile(site["include"]) if site["include"] else None
        exc = re.compile(site["exclude"]) if site["exclude"] else None
        dropped = {c for c in site["skip_categories"].split(";") if c}
        kept = 0
        for r in rows:
            r["url"] = urljoin(site["url"], r["url"].split("#")[0])
            rid = page_id(r["url"], main_host)
            if inc and not inc.search(r["url"]) or exc and exc.search(r["url"]):
                continue
            if r["categories"] and set(r["categories"]) <= dropped:
                skip.add(rid)
                continue
            kept += 1
            have = pages.setdefault(rid, r)
            for k in ("title", "date", "mod"):
                have[k] = have[k] or r[k]
        info(f"          {site['url']}: {len(rows)} listed, {kept} to look at")
    return {k: v for k, v in pages.items() if k not in skip}


def discover_site(source_id, sites, folder, since, today, info, web=None):
    """Read one source. Returns its counts; writes seen.csv and found.jsonl."""
    web = web or Web()
    got = dict(listed=0, fetched=0, old=0, failed=0, refused=0, candidates=0)
    pages = list_pages(web, sites, info)
    got["listed"] = len(pages)
    (folder / "pages").mkdir(parents=True, exist_ok=True)
    for rid, r in sorted(pages.items()):
        if before(r["date"], since):
            continue
        path = cache_path(folder, rid)
        if path.exists():
            have = json.loads(path.read_text(encoding="utf-8"))
            if not r["mod"] or r["mod"] <= have["fetched_at"]:
                continue
        try:
            headers, data = web.get(r["url"])
        except Refused as e:
            got["refused"] += 1
            info(f"  note  {source_id}: {e}")
            if got["refused"] >= 5:
                info(f"  note  {source_id}: five refusals; the rest is left")
                break
            continue
        except (urllib.error.URLError, OSError, ValueError) as e:
            got["failed"] += 1
            info(f"  note  {source_id}: {r['url']}: {e}")
            continue
        if "html" not in headers.get("Content-Type", ""):
            got["failed"] += 1
            info(f"  note  {source_id}: {r['url']} is {headers.get('Content-Type')}, not read")
            continue
        page = read_page(data.decode(headers.get_content_charset() or "utf-8", "replace"))
        page.update(source_record_id=rid, url=r["url"], fetched_at=today, mod=r["mod"])
        if r["date"]:
            page.update(date=r["date"], date_basis="feed")
        page["title"] = r["title"] or page["title"]
        path.write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")
        got["fetched"] += 1
        if got["fetched"] % 100 == 0:
            info(f"          {source_id}: {got['fetched']} pages read")
    got.update(write_found(source_id, folder, since))
    (folder / "FETCHED.md").write_text(
        f"# {source_id} pages\n\nLast read {today} by `run.py discover`.\n", encoding="utf-8")
    return got


def write_found(source_id, folder, since):
    """Screen every cached page and write seen.csv and found.jsonl from the cache."""
    seen, found = [], []
    pages = [json.loads(p.read_text(encoding="utf-8"))
             for p in (folder / "pages").glob("*.json")]
    old = 0
    for page in sorted(pages, key=lambda p: p["source_record_id"]):
        ok, agents, events, extracts = screen(page["title"], page["text"])
        # a page with no date is kept: leaving it out would hide it
        if not page["date"] and address_year(page["url"]):
            page.update(date=address_year(page["url"]), date_basis="address")
        verdict = "old" if before(page["date"], since) \
            else "candidate" if ok else "no"
        old += verdict == "old"
        seen.append(dict(source_record_id=page["source_record_id"], date=page["date"],
                         date_basis=page["date_basis"], screen=verdict,
                         agents_terms=";".join(agents), event_terms=";".join(events),
                         title=page["title"], url=page["url"], listed_mod=page["mod"],
                         fetched_at=page["fetched_at"]))
        if verdict == "candidate":
            found.append(dict(
                source_record_id=page["source_record_id"], title=page["title"],
                text=" […] ".join(extracts), date=page["date"], url=page["url"],
                fetched_at=page["fetched_at"],
                meta=dict(found_by="discover", screen_rule=SCREEN_RULE,
                          agents_terms=agents, event_terms=events,
                          date_basis=page["date_basis"], text_is="extracts")))
    if not seen:
        return dict(candidates=0, old=0)
    with open(folder / "seen.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SEEN_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(seen)
    with open(folder / "found.jsonl", "w", encoding="utf-8") as f:
        for row in found:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return dict(candidates=len(found), old=old)


def discover_sites(todo, raw, since, today, info):
    """Read several sources at once, one thread each, since each is another host.
    `todo`: {source_id: its rows of discovery_sites.csv}. Returns {source_id: counts}."""
    lock = threading.Lock()

    def say(line):
        with lock:
            info(line)

    def one(item):
        sid, sites = item
        try:
            return sid, discover_site(sid, sites, raw / sid, since, today, say)
        except (Refused, urllib.error.URLError, OSError, ET.ParseError) as e:
            say(f"  FAIL  {sid}: {e}")
            return sid, dict(error=str(e))

    with ThreadPoolExecutor(max_workers=max(1, len(todo))) as pool:
        return dict(pool.map(one, todo.items()))


if __name__ == "__main__":
    sys.exit("run it through run.py discover")
