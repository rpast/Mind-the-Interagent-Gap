"""The small part of Markdown a dossier body uses, as HTML for the report.

Headings (## and ###), paragraphs, `- ` lists, **bold**, `code` and [text](url) links.
Everything else is text. The text is escaped first, so a dossier can never put markup
into the page; a link keeps only an http(s) address and opens in a new tab.
"""
from __future__ import annotations

import re
from html import escape

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
BOLD = re.compile(r"\*\*(.+?)\*\*")
CODE = re.compile(r"`([^`]+)`")


def without(body: str, *headings: str) -> str:
    """The body without the named ## sections, heading and text, up to the next ##."""
    out, skip = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            skip = line[3:].strip() in headings
        if not skip:
            out.append(line)
    return "\n".join(out)


def without_paragraphs(body: str, *openings: str) -> str:
    """The body without the paragraphs that open with one of the given texts, such as
    `**Classifier answers**`, which names the pipeline's internal fields."""
    paras = re.split(r"\n\s*\n", body)
    return "\n\n".join(p for p in paras if not p.lstrip().startswith(openings))


def inline(text: str) -> str:
    out = escape(text, quote=False)
    out = CODE.sub(lambda m: f"<code>{m.group(1)}</code>", out)
    out = LINK.sub(lambda m: f'<a href="{escape(m.group(2))}" target="_blank" rel="noopener">'
                             f"{m.group(1)}</a>", out)
    return BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", out)


def to_html(body: str) -> str:
    html, para, items = [], [], []

    def flush():
        if para:
            html.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
        if items:
            html.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in body.splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("### "):
            flush()
            html.append(f"<h4>{inline(s[4:])}</h4>")
        elif s.startswith("## "):
            flush()
            html.append(f"<h3>{inline(s[3:])}</h3>")
        elif s.startswith("- "):
            if para:
                flush()
            items.append(s[2:])
        elif items and line.startswith("  "):
            items[-1] += " " + s          # a list item carried onto the next line
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "\n".join(html)
