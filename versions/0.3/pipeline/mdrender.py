"""Markdown to HTML, for the project's own docs, with no dependency.

Covers what the docs use: headings (with GitHub-style ids), paragraphs, bullet and
numbered lists nested by any indent, continuation lines, fenced code (a `mermaid` fence is
shown as code), indented code, tables with alignment, block quotes, rules, and inline code,
links, bold, italic, strikethrough and autolinks. Raw HTML is never passed through: text
like `<mari_key>` is shown as written.

`render(text, link)` returns HTML; `link(href)` turns a link target into (href, kind), so
the caller decides what a relative link to another doc becomes. `headings(html)` is not
needed: ids are set here.
"""
from __future__ import annotations

import html
import re

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+-]*)\s*$")
# closing #s count only after a space: `# F#` keeps its #
HEADING = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
HR = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")
ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +|$)(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
QUOTE = re.compile(r"^ {0,3}> ?(.*)$")
# an href may be a web or mail link, or one with no scheme (a path or an anchor)
SAFE_HREF = re.compile(r"^(https?:|mailto:|(?![a-z][a-z0-9+.-]*:))", re.I)


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_blank(line: str) -> bool:
    return not line.strip()


class Renderer:
    def __init__(self, link=None):
        self.link = link or (lambda href: (href, "external" if "://" in href else "local"))
        self.ids = {}
        self.used = set()
        self.keep = []

    # ------------------------------------------------------------ blocks
    def starts_block(self, lines, i):
        line = lines[i]
        return bool(HEADING.match(line) or FENCE.match(line) or HR.match(line)
                     or QUOTE.match(line) or ITEM.match(line)
                     or (line.lstrip().startswith("|") and i + 1 < len(lines)
                         and TABLE_SEP.match(lines[i + 1])))

    def blocks(self, lines):
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if is_blank(line):
                i += 1
                continue
            m = FENCE.match(line)
            if m:
                i = self.fence(lines, i, m, out)
                continue
            m = HEADING.match(line)
            if m and indent(line) < 4:
                level, text = len(m.group(1)), m.group(2)
                out.append(f'<h{level} id="{self.slug(text)}">{self.inline(text)}</h{level}>')
                i += 1
                continue
            if HR.match(line):              # before lists: `* * *` is a rule, not an item
                out.append("<hr>")
                i += 1
                continue
            if line.lstrip().startswith("|") and i + 1 < len(lines) \
                    and TABLE_SEP.match(lines[i + 1]):
                i = self.table(lines, i, out)
                continue
            if QUOTE.match(line):
                body = []
                while i < len(lines) and (QUOTE.match(lines[i]) or
                                          (body and not is_blank(lines[i])
                                           and not self.starts_block(lines, i))):
                    q = QUOTE.match(lines[i])
                    body.append(q.group(1) if q else lines[i])
                    i += 1
                out.append(f"<blockquote>{self.blocks(body)}</blockquote>")
                continue
            if ITEM.match(line):
                i = self.list_(lines, i, out)
                continue
            if indent(line) >= 4:
                code = []
                while i < len(lines) and (is_blank(lines[i]) or indent(lines[i]) >= 4):
                    code.append(lines[i][4:])
                    i += 1
                while code and is_blank(code[-1]):
                    code.pop()
                out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
                continue
            # trailing spaces are kept: two or more before a line end are a hard break
            para = [line.lstrip()]
            i += 1
            while i < len(lines) and not is_blank(lines[i]) and not self.starts_block(lines, i):
                para.append(lines[i].lstrip())
                i += 1
            out.append(f"<p>{self.inline(chr(10).join(para).rstrip())}</p>")
        return "\n".join(out)

    def fence(self, lines, i, m, out):
        pad, mark, lang = len(m.group(1)), m.group(2), m.group(3)
        i += 1
        code = []
        while i < len(lines):
            close = FENCE.match(lines[i])
            if close and close.group(2)[0] == mark[0] and len(close.group(2)) >= len(mark) \
                    and not close.group(3):
                i += 1
                break
            code.append(lines[i][pad:] if lines[i][:pad].strip() == "" else lines[i])
            i += 1
        cls = f' class="lang-{html.escape(lang)}"' if lang else ""
        note = '<div class="codenote">A diagram in Mermaid notation, shown as its source.</div>' \
            if lang == "mermaid" else ""
        out.append(f"{note}<pre{cls}><code>{html.escape(chr(10).join(code))}</code></pre>")
        return i

    def table(self, lines, i, out):
        def cells(line):
            line = line.strip()
            if line.startswith("|"):
                line = line[1:]
            if line.endswith("|") and not line.endswith("\\|"):
                line = line[:-1]
            parts, buf, tick = [], "", False
            for ch_i, ch in enumerate(line):
                if ch == "`":
                    tick = not tick
                if ch == "|" and not tick and (ch_i == 0 or line[ch_i - 1] != "\\"):
                    parts.append(buf)
                    buf = ""
                else:
                    buf += ch
            parts.append(buf)
            return [p.strip().replace("\\|", "|") for p in parts]
        head = cells(lines[i])
        aligns = []
        for spec in cells(lines[i + 1]):
            left, right = spec.startswith(":"), spec.endswith(":")
            aligns.append("center" if left and right else "right" if right else
                          "left" if left else "")
        i += 2
        rows = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            rows.append(cells(lines[i]))
            i += 1

        def tag(name, c, k):
            a = aligns[k] if k < len(aligns) and aligns[k] else ""
            style = f' style="text-align:{a}"' if a else ""
            return f"<{name}{style}>{self.inline(c)}</{name}>"
        thead = "".join(tag("th", c, k) for k, c in enumerate(head))
        body = "".join("<tr>" + "".join(tag("td", c, k) for k, c in
                                         enumerate((r + [""] * len(head))[:len(head)]))
                       + "</tr>" for r in rows)
        out.append(f'<div class="tablewrap"><table><thead><tr>{thead}</tr></thead>'
                   f"<tbody>{body}</tbody></table></div>")
        return i

    def list_(self, lines, i, out):
        first = ITEM.match(lines[i])
        base = len(first.group(1))
        ordered = first.group(2)[0].isdigit()
        items, loose = [], False
        while i < len(lines):
            m = ITEM.match(lines[i])
            if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != ordered \
                    or HR.match(lines[i]):
                break
            content_col = base + len(m.group(2)) + len(m.group(3) or " ")
            body = [m.group(4)]
            i += 1
            while i < len(lines):
                line = lines[i]
                if is_blank(line):
                    # a blank line belongs to the item if more of the item follows
                    j = i
                    while j < len(lines) and is_blank(lines[j]):
                        j += 1
                    if j < len(lines) and indent(lines[j]) > base:
                        body.extend([""] * (j - i))
                        loose = True
                        i = j
                        continue
                    break
                sub = ITEM.match(line)
                if indent(line) > base:
                    body.append(line)
                    i += 1
                    continue
                if sub or self.starts_block(lines, i):
                    break
                body.append(line)      # a lazy continuation line
                i += 1
            if i < len(lines) and is_blank(lines[i - 1] if i else "") and ITEM.match(lines[i]) \
                    and len(ITEM.match(lines[i]).group(1)) == base:
                loose = True
            items.append(self.dedent(body, content_col))
            # a blank line then a sibling item
            j = i
            while j < len(lines) and is_blank(lines[j]):
                j += 1
            if j > i and j < len(lines):
                n = ITEM.match(lines[j])
                if n and len(n.group(1)) == base and n.group(2)[0].isdigit() == ordered:
                    loose = True
                    i = j
        tagname = "ol" if ordered else "ul"
        start = ""
        if ordered:
            num = int(re.match(r"\d+", first.group(2)).group())
            start = f' start="{num}"' if num != 1 else ""
        parts = []
        for body in items:
            inner = self.blocks(body)
            if not loose and inner.startswith("<p>"):
                inner = re.sub(r"^<p>(.*?)</p>", r"\1", inner, count=1, flags=re.S)
            parts.append(f"<li>{inner}</li>")
        out.append(f"<{tagname}{start}>{''.join(parts)}</{tagname}>")
        return i

    @staticmethod
    def dedent(body, col):
        """The item's lines, its own text first; the rest moved left by the item's
        content column, or by as much as they are indented, whichever is less."""
        rest = body[1:]
        ind = [indent(l) for l in rest if not is_blank(l)]
        cut = min([col] + ind) if ind else 0
        return [body[0]] + [l[cut:] if indent(l) >= cut else l.lstrip() for l in rest]

    # ------------------------------------------------------------ inline
    def slug(self, text):
        plain = re.sub(r"<[^>]+>", "", self.inline(text))
        plain = html.unescape(plain).lower()
        s = re.sub(r"[^\w\- ]", "", plain).strip().replace(" ", "-")
        # self.used holds every id handed out, so `a-1` made for a second `A` is never
        # given again to a heading that reads `A 1`
        n = self.ids.get(s, 0)
        cand = s if n == 0 else f"{s}-{n}"
        while cand in self.used:
            n += 1
            cand = f"{s}-{n}"
        self.ids[s] = n + 1
        self.used.add(cand)
        return cand

    def inline(self, text):
        # one list for every call, so a fragment held by an outer call (a code span in a
        # link's label) is still found when an inner call resolves its text
        keep = self.keep

        def hold(fragment):
            keep.append(fragment)
            return f"\x00{len(keep) - 1}\x00"

        # code spans first: nothing inside them is markup. A span may run over the lines
        # of one paragraph; a line break inside it is shown as a space
        text = re.sub(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", lambda m: hold(
            f"<code>{html.escape(m.group(2).replace(chr(10), ' ').strip())}</code>"),
            text, flags=re.S)
        # a backslash escape: the character is shown as written, never read as markup
        text = re.sub(r"\\([\\*_\[\]()#+\-.!|~{}<>])", lambda m: hold(html.escape(m.group(1))),
                      text)
        # links, before escaping, so the target is read as written
        def link(m):
            label, href = m.group(1), m.group(2).strip()
            if href.startswith("<") and href.endswith(">"):
                href = href[1:-1]
            target, kind = self.link(href)
            label_html = self.inline(label)
            if not SAFE_HREF.match(target):
                kind = "file"               # javascript:, data: and the like: no href
            if kind == "file":
                return hold(f'<span class="filelink" title="{html.escape(href)}">'
                            f"{label_html}</span>")
            attrs = ' target="_blank" rel="noopener"' if kind == "external" else ""
            return hold(f'<a href="{html.escape(target, quote=True)}" data-kind="{kind}"'
                        f"{attrs}>{label_html}</a>")
        # a target may hold balanced parentheses: `http://a.com/(b)`
        text = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]"
                      r"\(((?:[^()\s]|\([^()\s]*\))+(?:\s+\"[^\"]*\")?)\)", link, text)
        text = re.sub(r"<(https?://[^>\s]+)>", lambda m: hold(
            f'<a href="{html.escape(m.group(1))}" target="_blank" rel="noopener" '
            f'data-kind="external">{html.escape(m.group(1))}</a>'), text)
        text = html.escape(text, quote=False)
        # the text is escaped already, but quotes are not: a quote ends the url, so none
        # reaches the href attribute
        text = re.sub(r"(?<![\w/\"'=])(https?://[^\s<)\]\"']*[^\s<)\].,;:!?'\"])", lambda m: hold(
            f'<a href="{m.group(1)}" target="_blank" rel="noopener" data-kind="external">'
            f"{m.group(1)}</a>"), text)
        # emphasis may run over the lines of one paragraph
        # an opening * never follows a word character or a slash (`versions/0.3/*.md`); `__init__`,
        # a name, is not bold
        s = re.S
        text = re.sub(r"(?<![\w*/])\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", r"<strong><em>\1</em></strong>",
                      text, flags=s)
        text = re.sub(r"(?<![\w*/])\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text,
                      flags=s)
        text = re.sub(r"(?<![\w*])__(?!\w+__(?!\w))(?=\S)(.+?)(?<=\S)__(?![\w*])",
                      r"<strong>\1</strong>", text, flags=s)
        text = re.sub(r"(?<![\w*/])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>",
                      text, flags=s)
        text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>",
                      text, flags=s)
        text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", text, flags=s)
        text = re.sub(r" {2,}\n", "<br>\n", text)
        # a held fragment may hold another placeholder; the input has no NUL (render
        # strips it), so every NUL here is one of ours and the loop ends
        for _ in range(len(keep) + 1):
            if "\x00" not in text:
                break
            text = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)
        return text


def render(text: str, link=None) -> str:
    # NUL marks a held fragment inside `inline`, so none may come from the text
    text = text.replace("\x00", "�")
    text = text.replace("\r\n", "\n").replace("\t", "    ")
    return Renderer(link).blocks(text.split("\n"))
