"""HTML markup in the source texts (ADR-0032, part B).

The text fields of a plan's layers may hold HTML (``<p>``, ``<b>``, ``&nbsp;``). Ryhti gets plain
text: the markup is removed, the words stay (CLAUDE.md rule 6). Only known elements are removed, so
that "< 50 m" and "a < b" stay as they are. ``<p>``, ``<div>``, ``<li>``, headings and two
``<br>`` in a row are paragraph breaks. The raw text is kept in the project; the panel shows it
formatted with :func:`display`.
"""

from __future__ import annotations

import html
import re

BLOCKS = frozenset(
    "p div li ul ol dl dt dd h1 h2 h3 h4 h5 h6 blockquote table tr section article header footer hr "
    "pre body html thead tbody tfoot".split()
)
CELLS = frozenset({"td", "th"})
INLINE = frozenset(
    "b strong i em u s strike del ins sub sup span font a small big mark code tt abbr cite q label "
    "img center meta link head title style script o:p".split()
)
_NAMES = "|".join(sorted(BLOCKS | CELLS | INLINE | {"br"}, key=len, reverse=True))
# Attributes only with a value, so that "a <b ja c> d" is not an element.
_ATTRIBUTES = r"""(?:\s+[\w:-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>]+))*"""
TAG = re.compile(rf"<(/?)({_NAMES}){_ATTRIBUTES}\s*(/?)>", re.IGNORECASE)
# No text of the document: comments, the document type and the contents of style, script and title.
HIDDEN = re.compile(
    r"<!--.*?-->|<!DOCTYPE[^>]*>|<(style|script|title)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
ENTITY = re.compile(r"&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")
SCRIPT_DIGITS = re.compile(r"<(sup|sub)>\s*(\d+)\s*</\1>", re.IGNORECASE)
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
SHOWN = frozenset("b strong i em u ul ol li sub sup".split())


def _entity(found: re.Match) -> str:
    text = html.unescape(found.group(0))
    return " " if text == "\xa0" else text


def _digits(found: re.Match) -> str:
    """``m<sup>2</sup>`` → ``m²``: without the markup "m2" would mean something else."""
    table = SUPERSCRIPT if found.group(1).lower() == "sup" else SUBSCRIPT
    return found.group(2).translate(table)


def strip(text: str) -> tuple[str, list[str]]:
    """(the text without markup, what was removed: ``<p>``, ``<b>``, ``&nbsp;``). A text without
    HTML is returned as it is."""
    found: list[str] = []
    entities = list(dict.fromkeys(e for e in ENTITY.findall(text) if html.unescape(e) != e))
    has_tags = bool(TAG.search(text) or HIDDEN.search(text))
    if not has_tags and not entities:
        return text, []
    if has_tags:
        found += list(dict.fromkeys(f"<{m.group(2).lower()}>" for m in TAG.finditer(text)))
        text = HIDDEN.sub("", text)
        text = SCRIPT_DIGITS.sub(_digits, text)
        # A line break of the markup is a space: "melu-⏎ja" is not a word split at the line end.
        text = re.sub(r"-[ \t]*\n(?=[ \t]*\S)", "- ", text)
        text = _breaks(text)
    text = ENTITY.sub(_entity, text)
    return text, [*found, *entities]


def _breaks(text: str) -> str:
    text = re.sub(r"(?:<br\s*/?>\s*){2,}", "\n\n", text, flags=re.IGNORECASE)

    def replace(found: re.Match) -> str:
        name = found.group(2).lower()
        if name in BLOCKS:
            return "\n\n"
        if name == "br":
            before = text[: found.start()].rstrip()
            return " " if before.endswith("-") else "\n"
        return " " if name in CELLS else ""

    out = TAG.sub(replace, text)
    # Lines with only spaces would not be paragraph breaks (normalize_lines).
    return re.sub(r"\n[ \t\n]*\n", "\n\n", out).strip()


def plain(text: str | None) -> str:
    return strip(text or "")[0]


def one_line(text: str | None) -> str:
    """A title without markup, on one line."""
    return " ".join(plain(text).split())


def is_html(text: str | None) -> bool:
    return bool(text) and bool(TAG.search(text))


def display(text: str) -> str:
    """The text formatted for the panel (Qt rich text): paragraphs, bold, italics and lists. Only
    known elements without attributes get through: no links, pictures, styles or scripts."""
    if not is_html(text):
        return "".join(
            f"<p>{html.escape(p, quote=False)}</p>" for p in plain(text).split("\n\n") if p.strip()
        )
    text = HIDDEN.sub("", text)
    out, position = [], 0

    def words(part: str) -> str:
        return html.escape(ENTITY.sub(_entity, part), quote=False)

    opened: list[str] = []
    for found in TAG.finditer(text):
        out.append(words(text[position : found.start()]))
        position = found.end()
        closing, name = bool(found.group(1)), found.group(2).lower()
        if name == "br":
            out.append("<br>")
        elif name in SHOWN:
            if not closing:
                opened.append(name)
                out.append(f"<{name}>")
            elif name in opened:  # close what was left open inside it
                while True:
                    last = opened.pop()
                    out.append(f"</{last}>")
                    if last == name:
                        break
        elif name in BLOCKS:
            out.append("</p>" if closing else "<p>")
        elif name in CELLS:
            out.append(" ")
    out.append(words(text[position:]))
    out += [f"</{name}>" for name in reversed(opened)]
    return "".join(out)
