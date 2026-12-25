"""Render the checked-in user manual's intentionally small Markdown subset.

No third-party parser or remote content. GitHub and the static website use the
same prose and screenshots. Unsupported block forms should be added explicitly
with tests; HTML is escaped, not passed through.
"""
from __future__ import annotations

import html
import re

INLINE = re.compile(r"(`[^`]+?`|\*\*[^*]+?\*\*|\*[^*]+?\*|\[[^\]]+\]\([^)]+\))")
IMAGE = re.compile(r"^!\[([^\]]+)\]\((\.\./site/assets/guide/[a-z0-9-]+\.png)\)$")
HEADING = re.compile(r"^(#{1,3}) (.+)$")
LIST = re.compile(r"^(-|[0-9]+\.) (.+)$")


def inline(value: str) -> str:
    parts = []
    start = 0
    for token in INLINE.finditer(value):
        parts.append(html.escape(value[start:token.start()]))
        raw = token.group()
        if raw.startswith("`"):
            parts.append("<code>" + html.escape(raw[1:-1]) + "</code>")
        elif raw.startswith("**"):
            parts.append("<strong>" + html.escape(raw[2:-2]) + "</strong>")
        elif raw.startswith("*"):
            parts.append("<em>" + html.escape(raw[1:-1]) + "</em>")
        else:
            label, _, url = raw[1:-1].partition("](")
            # No javascript/data links or arbitrary markup.
            if not (url.startswith("https://") or url.startswith("#")):
                raise ValueError(f"Unsupported guide link: {url}")
            parts.append(f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>')
        start = token.end()
    parts.append(html.escape(value[start:]))
    return "".join(parts)


def anchor(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_guide(markdown: str) -> str:
    blocks = re.split(r"\n\s*\n", markdown.strip())
    output: list[str] = []
    toc: list[str] = []
    ids: set[str] = set()
    for block in blocks:
        lines = block.splitlines()
        heading = HEADING.fullmatch(block)
        image = IMAGE.fullmatch(block)
        if heading:
            depth, title = len(heading[1]), heading[2]
            ident = anchor(title)
            if ident in ids:
                raise ValueError(f"Duplicate guide heading: {title}")
            ids.add(ident)
            if depth == 2:
                toc.append(f'<li><a href="#{ident}">{html.escape(title)}</a></li>')
            output.append(f'<h{depth} id="{ident}">{inline(title)}</h{depth}>')
        elif image:
            alt, url = image.groups()
            # Markdown file is under docs/; site guide is under site/guide/.
            src = url.removeprefix("../site/")
            output.append(f'<figure class="shot"><img src="{{{{root}}}}{src}" loading="lazy" alt="{html.escape(alt, quote=True)}"></figure>')
        elif all(LIST.fullmatch(line) for line in lines):
            matches = [LIST.fullmatch(line) for line in lines]
            tag = "ul" if matches[0][1] == "-" else "ol"
            if any((m[1] == "-") != (tag == "ul") for m in matches):
                raise ValueError("Mixed guide list types")
            output.append(f"<{tag}>" + "".join(f"<li>{inline(m[2])}</li>" for m in matches) + f"</{tag}>")
        elif any(HEADING.match(line) or LIST.match(line) or line.startswith("![") for line in lines):
            raise ValueError("Separate guide headings, lists and images with blank lines; unsupported block")
        else:
            output.append("<p>" + inline(" ".join(lines)) + "</p>")
    if not output or not output[0].startswith("<h1"):
        raise ValueError("Guide must start with its title")
    lead = output[1]
    hero = '<div class="page-hero"><div class="wrap"><div class="crumbs"><a href="{{root}}">Home</a><span>/</span>User Guide</div><span class="kicker">Documentation</span>' + output[0] + lead.replace("<p>", '<p class="lead">', 1) + '<div class="btn-row"><a class="btn btn-primary" href="{{root}}download/">Download NovelForge</a><a class="btn" href="{{repo}}/blob/main/docs/USER_GUIDE.md">Read on GitHub</a></div></div></div>'
    return hero + '<section><div class="wrap"><ul class="toc" aria-label="Guide contents">' + "".join(toc) + '</ul><div class="prose">' + "\n".join(output[2:]) + "</div></div></section>"
