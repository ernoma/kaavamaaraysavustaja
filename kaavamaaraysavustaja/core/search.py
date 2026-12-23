"""Search of regulation types (kaavamääräyslaji) for the user (T-28 H1).

``search_codes`` answers what the user types in the search field; ``suggest_codes`` proposes
codes for a group heading before anything is typed. Every hit tells why it was found: the
letter code (the short name in the national code list or Katja annex 4), the name, a word of the
name, an inflected form, a synonym (with its source), the annex 4 title, the Swedish name, the
description or a part inside a word. One or two letters are a letter code and search only those
(ADR-0033).

Synonyms are data (``knowledge/rules/hakusanat.yaml``, built by ``tools/build_knowledge.py``
from the own search vocabulary and the user-checked links to the Built Environment
terminology and YSO). Annex 4 is read from the knowledge base as such. The plan level limits
the codes as before (``convert.choosable_codes``); nothing outside the plan level's
definition hierarchy is returned.
"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.match import fold, same_stem, words
from kaavamaaraysavustaja.core.versions import GEOMETRY_OF_TYPE
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase
from kaavamaaraysavustaja.knowledge.codelists import REGULATION_TYPE, Code

# Words that do not tell the use of an area (also in match.STOP_WORDS).
STOP = match.STOP_WORDS | {"alue", "alueen", "alueet", "kohde", "kohteet", "jolla", "joilla"}

# Display names of the search term sources, unless the built file names them.
SOURCE_NAMES = {"oma": "hakusanasto", "rakymp": "Rakennetun ympäristön pääsanasto", "yso": "YSO"}


@dataclass(frozen=True)
class Hit:
    code: Code
    score: float
    reason: str  # shown to the user in small print, e.g. "synonyymi: loma-asunto (YSO)"

    @property
    def value(self) -> str:
        return self.code.value


# --------------------------------------------------------------------------------------
# Text helpers (also used by the tools that propose links to terminologies)


def parts(text: str) -> list[str]:
    """Words and their hyphen-separated parts: ``loma-asunto`` → loma-asunto, loma, asunto."""
    out: list[str] = []
    for word in words(text):
        out.append(word)
        if "-" in word:
            out.extend(p for p in word.split("-") if p)
    return out


def term_key(text: str) -> str:
    """The content of a name or a term for comparison: stop words out and a trailing *alue*
    cut from a long compound (``Vapaa-ajan asumisen alue`` → ``vapaa-ajan asumisen``,
    ``LOMA-ASUNTOALUE`` → ``loma-asunto``)."""
    content = [w for w in words(text) if w not in STOP]
    if content and len(content[-1]) > 8 and content[-1].endswith("alue"):
        content[-1] = content[-1][:-4].rstrip("-")
    return " ".join(content)


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        n += 1
    return n


def near_terms(a: str, b: str, slack: int = 5) -> bool:
    """Two term keys mean the same up to inflection or number: ``vapaa-ajan asumisen`` ~
    ``vapaa-ajan asunto``, ``energiahuollon`` ~ ``energiahuolto``. ``slack`` = letters that may
    differ at the end (6 lets a plural through: ``vapaa-ajan asunnot``)."""
    if not a or not b:
        return False
    if a == b:
        return True
    common, longest = _common_prefix(a, b), max(len(a), len(b))
    return longest - common <= slack and common >= 0.6 * longest


def _level(text: str, query: str) -> str | None:
    """How a field matches the query: exact, prefix (every query word begins a word or a part
    of the field), stem (an inflected form) or substring; None if not at all."""
    field, wanted = fold(text), fold(query)
    if not field or not wanted:
        return None
    if field == wanted:
        return "exact"
    tokens, field_parts = words(query), parts(text)
    if not tokens:
        return None
    if all(any(p.startswith(t) for p in field_parts) for t in tokens):
        return "prefix"
    if all(any(same_stem(t, p) for p in field_parts) for t in tokens):
        return "stem"
    if all(t in field for t in tokens):
        return "substring"
    return None


# Scores by field and level; the best one of a code decides its place.
# A part inside a word (tori in moottoritie) is the loosest of all: always last (ADR-0033).
NAME = {"exact": 100, "prefix": 90, "stem": 80, "substring": 20}
SYNONYM = {"exact": 86, "prefix": 78, "stem": 72, "substring": 18}
ANNEX_TITLE = {"exact": 85, "prefix": 75, "stem": 68}
SWEDISH = {"exact": 60, "prefix": 55, "stem": 50}
DESCRIPTION = {"exact": 30, "prefix": 30, "stem": 25}
LETTER_CODE = 95  # the same letters; the same case too: +1.5
LETTER_CODE_PREFIX = 70  # AK for A; the same case too: +1.5
LETTER_QUERY = 2  # a query this short is a letter code, not the beginning of a word
SUBSTRING_QUERY = 4  # a shorter query is not looked for inside words ("tie" in "tietoteollisuus")
INSIDE_WORD = "sanan osa"  # the reason of such a hit
LETTER_BEGINS = "tunnuksen alku"  # the reason of a longer letter code
LOOSE = 30  # the best score of a hit found only in the description or inside a word


# --------------------------------------------------------------------------------------
# Data


def allowed_codes(kb: KnowledgeBase, plan_level: str, values: Iterable[str] | None = None) -> list[Code]:
    """The codes to search: those the user may choose for K5 on the plan level, or the given
    code values (Muokkaa: also quantities and restrictions)."""
    if values is None:
        from kaavamaaraysavustaja.core.convert import choosable_codes  # convert imports match

        return choosable_codes(kb, plan_level)
    out = [kb.code(REGULATION_TYPE, value) for value in values]
    return [c for c in out if c is not None]


def source_name(kb: KnowledgeBase, source: str) -> str:
    named = ((kb.search_terms.get("lahteet") or {}).get(source) or {}).get("nimi")
    return named or SOURCE_NAMES.get(source, source)


def synonyms(kb: KnowledgeBase, value: str) -> list[dict[str, Any]]:
    """Search terms of a code: ``{"sana": "loma-asunto", "lahde": "rakymp", …}``."""
    return list((kb.search_terms.get("koodit") or {}).get(value) or [])


def annex_rows(kb: KnowledgeBase, plan_level: str) -> dict[str, list[dict[str, Any]]]:
    """Annex 4 rows of the plan level by regulation type."""
    out: dict[str, list[dict[str, Any]]] = {}
    for row in kb.annex.get(plan_level, []):
        for code in row.get("kaavamaarayslajit") or []:
            if isinstance(code, str):
                out.setdefault(code, []).append(row)
    return out


def _annex_label(row: dict[str, Any]) -> str:
    letter = row.get("kirjaintunnus")
    return f"liite 4: {row['otsikko']}" + (f" ({letter})" if letter else "")


# --------------------------------------------------------------------------------------
# Search


def _letter_hits(code: Code, rows: list[dict[str, Any]], query: str) -> Iterable[Hit]:
    """Hits by letter code: the short name in the code list, then annex 4 of the plan level. A
    short query also finds the codes that begin with it (A → A, AK, AP)."""
    letter = match.base_letter_code(query)
    named = [(code.short_name, "kirjaintunnus")] if code.short_name else []
    named += [(row["kirjaintunnus"], "liite 4") for row in rows if row.get("kirjaintunnus")]
    for n, (own, source) in enumerate(named):
        same_case = 1.5 if own.startswith(letter) else 0
        if own.casefold() == letter.casefold():
            yield Hit(code, LETTER_CODE + same_case - (0.5 if n else 0), f"{source}: {own}")
        elif len(letter) <= LETTER_QUERY and own.casefold().startswith(letter.casefold()):
            score = LETTER_CODE_PREFIX + same_case - (0.5 if n else 0)
            yield Hit(code, score, f"{LETTER_BEGINS}: {own}")


def _best(found: dict[str, Hit], hit: Hit) -> None:
    current = found.get(hit.value)
    if current is None or hit.score > current.score:
        found[hit.value] = hit


def _ranked(found: dict[str, Hit], limit: int | None) -> list[Hit]:
    hits = sorted(found.values(), key=lambda h: (-h.score, fold(h.code.name.get("fi") or h.value)))
    return hits[:limit] if limit else hits


def search_codes(
    kb: KnowledgeBase,
    plan_level: str,
    query: str,
    *,
    values: Iterable[str] | None = None,
    limit: int | None = None,
) -> list[Hit]:
    """Codes matching what the user typed, best first, each with the reason."""
    query = query.strip()
    if not fold(query):
        return []
    rows = annex_rows(kb, plan_level)
    only_letters = len(match.base_letter_code(query)) <= LETTER_QUERY
    inside_words = len(fold(query)) >= SUBSTRING_QUERY
    found: dict[str, Hit] = {}
    for code in allowed_codes(kb, plan_level, values):
        for hit in _letter_hits(code, rows.get(code.value, []), query):
            _best(found, hit)
        if only_letters:
            continue
        name = code.name.get("fi") or ""
        level = _level(name, query)
        if level == "substring" and not inside_words:
            level = None
        if level:
            reason = {
                "exact": "nimi",
                "prefix": "nimen sana",
                "stem": "taivutusmuoto",
                "substring": INSIDE_WORD,
            }[level]
            _best(found, Hit(code, NAME[level] + (1 if fold(name).startswith(fold(query)) else 0), reason))
        for row in rows.get(code.value, []):
            level = _level(row.get("otsikko") or "", query)
            if level in ANNEX_TITLE:
                _best(found, Hit(code, ANNEX_TITLE[level], _annex_label(row)))
        for term in synonyms(kb, code.value):
            level = _level(term["sana"], query)
            if level == "substring" and not inside_words:
                level = None
            if level in SYNONYM:
                text = f"synonyymi: {term['sana']} ({source_name(kb, term['lahde'])})"
                _best(found, Hit(code, SYNONYM[level], text))
        swedish = code.name.get("sv") or ""
        level = _level(swedish, query)
        if level in SWEDISH:
            _best(found, Hit(code, SWEDISH[level], f"ruotsiksi: {swedish}"))
        level = _level(code.description.get("fi") or "", query)
        if level in DESCRIPTION:
            _best(found, Hit(code, DESCRIPTION[level], "kuvaus"))
    return _ranked(found, limit)


# Words that join two uses in a query: "asuminen ja virkistys", "asuminen, virkistys"
_JOINED = re.compile(r"\s*,\s*|\s+(?:ja|sekä|tai)\s+", re.IGNORECASE)


def search_groups(
    kb: KnowledgeBase,
    plan_level: str,
    query: str,
    *,
    values: Iterable[str] | None = None,
    limit: int | None = None,
) -> list[tuple[str, list[Hit]]]:
    """``[(the searched words, hits)]``. Usually one group for the whole query. When no code has
    it all (at most in the description or inside a word), two uses joined in the query are searched
    one by one; without any hits, so is every word."""
    allowed = None if values is None else list(values)
    hits = search_codes(kb, plan_level, query, values=allowed, limit=limit)
    whole = [(query.strip(), hits)] if hits else []
    if hits and hits[0].score > LOOSE:
        return whole
    uses = [u for u in _JOINED.split(query.strip()) if len(fold(u)) > LETTER_QUERY]
    if len(uses) < 2:
        if hits:
            return whole
        uses = [w for w in words(query) if w not in STOP and len(w) > LETTER_QUERY]
    if len(uses) < 2:
        return whole
    groups = [(use, search_codes(kb, plan_level, use, values=allowed, limit=limit)) for use in uses]
    return [(use, found) for use, found in groups if found] + whole


# --------------------------------------------------------------------------------------
# Suggestions from a heading


def _word_in(name_word: str, heading_words: list[str]) -> bool:
    """A word of a code name in the heading: inflected (``kehittämis`` ~ ``kehittämisen``) or
    as a part of a compound (``varikko`` in ``raitiotievarikko``)."""
    for word in heading_words:
        if same_stem(name_word, word):
            return True
        if len(name_word) >= 5 and (word.endswith(name_word) or word.startswith(name_word)):
            return True
    return False


def _key_words(text: str) -> list[str]:
    return term_key(text).split()


def suggest_codes(
    kb: KnowledgeBase,
    plan_level: str,
    heading: str,
    *,
    values: Iterable[str] | None = None,
    limit: int = 5,
) -> list[Hit]:
    """At most ``limit`` codes for a group heading, best first (shown on the card before the
    user types anything). Heading modifiers (UUSI, KEHITETTÄVÄ …) are not part of the use."""
    if not fold(heading):
        return []
    codes = {c.value: c for c in allowed_codes(kb, plan_level, values)}
    found: dict[str, Hit] = {}
    stripped, _ = match.split_modifiers(kb, heading)
    heading_key = term_key(stripped)
    heading_words = heading_key.split()

    # Annex 4 title of the plan level (as the conversion uses it)
    for annex in match.find_annex(kb, plan_level, heading, None):
        for value in annex.row.get("kaavamaarayslajit") or []:
            if isinstance(value, str) and value in codes:
                _best(found, Hit(codes[value], 100, _annex_label(annex.row)))

    # The code name in the heading (as the rule-based conversion finds it)
    for name_hit in match.find_codes_by_name(kb, plan_level, heading):
        code = codes.get(name_hit.code.value)
        if code is not None:
            reason = "nimi" if name_hit.how == "nimi" else "taivutusmuoto"
            _best(found, Hit(code, 90 + 8 * min(name_hit.score, 1.0), reason))

    for code in codes.values():
        # synonyms: the term is the heading or begins a word of it ("loma-asunto" in
        # "YHTEISÖJEN LOMA-ASUNTOALUE", "keskuspuisto" in "KESKUSPUISTOVERKOSTO")
        for term in synonyms(kb, code.value):
            key = term_key(term["sana"])
            if not key:
                continue
            text = f"synonyymi: {term['sana']} ({source_name(kb, term['lahde'])})"
            if key == heading_key:  # the exact term before a near one (loma-asunto, not loma-asutus)
                _best(found, Hit(code, 94, text))
            elif near_terms(heading_key, key):
                _best(found, Hit(code, 92, text))
            elif len(key) >= 5 and (
                f" {key}" in f" {heading_key}" or any(w.startswith(key) for w in heading_words)
            ):
                _best(found, Hit(code, 84, text))
        # every word of the name somewhere in the heading
        name_words = _key_words(code.name.get("fi") or "")
        if name_words and heading_words and all(_word_in(w, heading_words) for w in name_words):
            coverage = len(name_words) / len(heading_words)
            _best(found, Hit(code, 60 + 15 * min(coverage, 1.0), "nimen sana"))

    # The search vocabulary's heading keywords (otsikon_avainsanat, K5 of the conversion)
    keyword = match.find_keyword(kb, heading)
    if keyword and keyword.get("kaavamaarayslaji") in codes:
        _best(found, Hit(codes[keyword["kaavamaarayslaji"]], 80, "hakusanasto"))

    # Last: the search as if the user had typed the heading without modifiers
    for hit in search_codes(kb, plan_level, stripped, values=codes):
        _best(found, Hit(hit.code, hit.score * 0.6, hit.reason))
    return _ranked(found, limit)


# --------------------------------------------------------------------------------------
# The geometry of the plan object (ADR-0033): the description of a code in the national code list
# tells it. A guide, not a rule: a code of another geometry is listed later, never hidden.

TO_GEOMETRY = {"alue": "alueelle", "viiva": "viivalle", "piste": "pisteelle"}
INTO_GEOMETRY = {"alue": "alueeseen", "viiva": "viivaan", "piste": "pisteeseen"}


def geometry_of_type(group_type: str) -> str:
    """``alue`` | ``viiva`` | ``piste`` of a feature type, "" when it is not known."""
    return (GEOMETRY_OF_TYPE.get(group_type) or [""])[0]


def fits(code: Code, plan_level: str, geometry: str) -> bool:
    """The code is for the geometry, or the geometry or the description leaves it open."""
    told = code.geometry.get(plan_level)
    return not geometry or not told or geometry in told["main"] or geometry in told["also"]


def _listed(names: list[str], last: str = "tai") -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} {last} {names[-1]}"


# --------------------------------------------------------------------------------------
# The result list (question card and Muokkaa): what each row says


BACK = "takaisin"  # the key of the row that closes a branch


@dataclass(frozen=True)
class ResultRow:
    """One row of the result list: a code, a header, or a header that opens and closes the rows
    under it (``toggle`` = its key)."""

    title: str
    value: str | None = None
    reason: str = ""
    depth: int = 0  # a narrower code under a hit: 1, 2 …
    toggle: str = ""
    open: bool = False
    path: str = ""  # the broader codes, "Viheralue → Virkistysalue" (ADR-0037 part D)

    @property
    def header(self) -> bool:
        return self.value is None

    @property
    def text(self) -> str:
        indent = "      " * self.depth
        if self.toggle == BACK:
            return f"← {self.title}"
        if self.toggle:
            return f"{indent}{'▾' if self.open else '▸'} {self.title}"
        below = " · ".join(t for t in (self.path, self.reason) if t)
        return f"{indent}{self.title}" + (f"\n{indent}    {below}" if below else "")


SEARCH_LIMIT = 40
NOT_SELECTABLE = "(yläkoodi, ei valittavissa)"
NO_HITS = (
    "Ei osumia. Kokeile sanan alkua, toista sanaa tai kirjaintunnusta (esim. RA), tai tyhjennä haku ja "
    "selaa ryhmiä. Kaikille asioille ei ole omaa kaavamääräyslajia."
)


def narrower_codes(kb: KnowledgeBase, value: str, values: Iterable[str]) -> list[tuple[str, int]]:
    """The narrower codes of a code in the national code list (``parent``), all levels, among
    ``values`` and in their order: ``[(value, depth)]``. ``virkistysalue`` → lähivirkistysalue,
    uimaranta, puisto …; ``tyopaikkojenAlue`` → toimitilojenAlue → palvelujenAlue …"""
    order = list(values)
    children: dict[str, list[str]] = {}
    for candidate in order:
        code = kb.code(REGULATION_TYPE, candidate)
        if code is not None and code.parent:
            children.setdefault(code.parent, []).append(candidate)
    out: list[tuple[str, int]] = []

    def walk(parent: str, depth: int) -> None:
        for child in children.get(parent, []):
            if all(child != v for v, _ in out) and child != value:
                out.append((child, depth))
                walk(child, depth + 1)

    walk(value, 1)
    return out


@dataclass(frozen=True)
class Level:
    """A code on the way from the top of the code list to a code. Some levels only group the codes
    or belong to another plan level: they cannot be chosen."""

    value: str
    name: str
    selectable: bool


def _level_of(kb: KnowledgeBase, value: str, names: dict[str, str]) -> Level:
    code = kb.code(REGULATION_TYPE, value)
    name = names.get(value) or (code.name.get("fi") if code is not None else "") or value
    return Level(value, name.strip(), value in names)


def hierarchy(kb: KnowledgeBase, value: str, choices: Iterable[Any]) -> tuple[Level, ...]:
    """The broader codes of a code in the national code list, the broadest first."""
    names = {c.value: c.name for c in choices}
    out: list[Level] = []
    code = kb.code(REGULATION_TYPE, value)
    while code is not None and code.parent and all(code.parent != level.value for level in out):
        out.append(_level_of(kb, code.parent, names))
        code = kb.code(REGULATION_TYPE, code.parent)
    return tuple(reversed(out))


def branch_codes(kb: KnowledgeBase, value: str, choices: Iterable[Any]) -> list[tuple[Level, int]]:
    """A code and all the choices under it with their depth; a level that cannot be chosen is
    there when something under it can."""
    names = {c.value: c.name for c in choices}
    children: dict[str, list[str]] = {}
    for candidate in names:
        way, code = [candidate], kb.code(REGULATION_TYPE, candidate)
        while way[-1] != value and code is not None and code.parent and code.parent not in way:
            way.append(code.parent)
            code = kb.code(REGULATION_TYPE, code.parent)
        if way[-1] != value:
            continue
        for child, parent in zip(way, way[1:], strict=False):
            if child not in children.setdefault(parent, []):
                children[parent].append(child)
    out: list[tuple[Level, int]] = []

    def walk(at: str, depth: int) -> None:
        out.append((_level_of(kb, at, names), depth))
        for child in children.get(at, []):
            walk(child, depth + 1)

    walk(value, 0)
    return out


# A hit found only in the description, the Swedish name or inside a word is too loose to bring its
# narrower codes along; so is a longer letter code (AK for A).
NO_NARROWER = ("kuvaus", "ruotsiksi", INSIDE_WORD, LETTER_BEGINS)
# The user's word is the very name, letter code or synonym of the code (search_codes).
EXACT = {NAME["exact"], NAME["exact"] + 1, SYNONYM["exact"], ANNEX_TITLE["exact"]}


def is_exact(hit: Hit) -> bool:
    return hit.score in EXACT or LETTER_CODE - 0.5 <= hit.score < NAME["exact"]


class _Rows:
    """The rows of one list; ``toggled`` = the headers the user has turned from their default."""

    def __init__(self, kb, plan_level: str, choices: list[Any], geometry: str, toggled: Iterable[str]):
        self.kb, self.plan_level, self.geometry = kb, plan_level, geometry
        self.choices = choices
        self.by_value = {c.value: c for c in choices}
        self.toggled = frozenset(toggled)
        self.out: list[ResultRow] = []

    def fits(self, value: str) -> bool:
        return fits(self.kb.code(REGULATION_TYPE, value), self.plan_level, self.geometry)

    def header(self, title: str) -> None:
        self.out.append(ResultRow(title))

    def toggle(self, key: str, title: str, *, opened: bool = False, depth: int = 0) -> bool:
        is_open = opened != (key in self.toggled)
        self.out.append(ResultRow(title, depth=depth, toggle=key, open=is_open))
        return is_open

    def code(self, value: str, reason: str = "", depth: int = 0, *, path: bool = False) -> None:
        code = self.kb.code(REGULATION_TYPE, value)
        name = self.by_value[value].name.strip()
        told = (
            "" if self.fits(value) else "koodiston mukaan " + _listed(code.geometry[self.plan_level]["main"])
        )
        title = f"{name}   {code.short_name}" if code.short_name else name
        if told and not reason:  # browsing: one line for each code
            title, told = f"{title}   · {told}", ""
        above = " → ".join(level.name for level in hierarchy(self.kb, value, self.choices)) if path else ""
        self.out.append(
            ResultRow(title, value, " · ".join(t for t in (reason, told) if t), depth, path=above)
        )

    def narrower(self, value: str, key: str, values: Iterable[str], skip: Iterable[str] = ()) -> None:
        """*Tarkempia koodeja (n)* under a code; codes that have a row of their own are left out."""
        skip = set(skip)
        found = [(v, depth) for v, depth in narrower_codes(self.kb, value, values) if v not in skip]
        if found and self.toggle(f"alle:{key}:{value}", f"Tarkempia koodeja ({len(found)})", depth=1):
            for v, depth in found:
                self.code(v, depth=depth)

    def hits(self, title: str, key: str, hits: list[Hit]) -> None:
        own = [h for h in hits if self.fits(h.value)]
        others = [h for h in hits if not self.fits(h.value)]
        listed = [h.value for h in hits]

        def rows(part: list[Hit]) -> None:
            for hit in part:
                self.code(hit.value, hit.reason, path=True)
                if not hit.reason.startswith(NO_NARROWER):
                    self.narrower(hit.value, key, self.by_value, listed)

        if own:
            to = f", sopii {TO_GEOMETRY[self.geometry]}" if others else ""
            self.header(f"{title}{to} ({len(own)})")
            rows(own)
        if others:
            name = f"Koodiston mukaan muulle geometrialle ({len(others)})"
            if self.toggle(f"muut:{key}", name, opened=not own or any(is_exact(h) for h in others)):
                rows(others)


def result_rows(
    kb: KnowledgeBase,
    plan_level: str,
    query: str,
    choices: list[Any],
    *,
    heading: str | None = None,
    group_type: str = "",
    chosen: str | None = None,
    toggled: Iterable[str] = (),
    branch: str | None = None,
) -> list[ResultRow]:
    """The rows of the code search. ``choices`` are the codes in browsing order
    (``editor.code_choices`` or ``editor.regulation_choices``): ``value``, ``name`` and ``group``.

    With a query: the hits, best first, each with the reason; those the code list describes for
    another geometry than that of ``group_type`` in a part of their own. Without one: the saved
    choice, the suggestions for the heading and the code list's groups, closed (ADR-0033).
    ``branch``: the codes under that code instead, and first the way back (ADR-0037 part D)."""
    rows = _Rows(kb, plan_level, choices, geometry_of_type(group_type), toggled)
    if branch is not None:
        found = branch_codes(kb, branch, choices)
        count = sum(level.selectable for level, _ in found)
        back = "Takaisin hakutuloksiin" if fold(query) else "Takaisin ehdotuksiin ja ryhmiin"
        rows.out.append(ResultRow(back, toggle=BACK))
        rows.header(f"Koodiston haara: {found[0][0].name} ({count})")
        for level, depth in found:
            if level.selectable:
                rows.code(level.value, depth=depth)
            else:
                rows.out.append(ResultRow(f"{level.name} {NOT_SELECTABLE}", depth=depth))
        return rows.out
    if fold(query):
        groups = search_groups(kb, plan_level, query, values=list(rows.by_value), limit=SEARCH_LIMIT)
        for used, hits in groups:
            rows.hits("Hakutulokset" if len(groups) == 1 else f"Hakutulokset: {used}", used, hits)
        return rows.out or [ResultRow(NO_HITS)]
    if chosen in rows.by_value:
        rows.header("Valittu")
        rows.code(chosen, path=True)
    if heading:
        suggestions = suggest_codes(kb, plan_level, heading, values=list(rows.by_value))
        if suggestions:
            rows.header(f"Ehdotukset otsikon perusteella ({heading})")
            for hit in sorted(suggestions, key=lambda h: not rows.fits(h.value)):
                rows.code(hit.value, hit.reason, path=True)
    groups_: dict[str, list[str]] = {}
    for choice in choices:
        groups_.setdefault(choice.group or "Kaikki kaavatason koodit", []).append(choice.value)
    if groups_:
        rows.header("Koodiston ryhmät")
    for name, values in groups_.items():
        if not rows.toggle(f"ryhma:{name}", f"{name} ({len(values)})", opened=len(groups_) == 1):
            continue
        members = set(values)
        for value in values:
            if kb.code(REGULATION_TYPE, value).parent not in members:
                rows.code(value)
                rows.narrower(value, name, values)
    return rows.out


# --------------------------------------------------------------------------------------
# The details of the chosen code under the list

LINK = "koodi:"  # href of a narrower code: chooses it
BRANCH = "haara:"  # href of a level of the hierarchy: its codes to the list


@dataclass(frozen=True)
class CodeDetails:
    title: str
    letter_code: str
    description: str
    geometry: str  # "" when the description does not tell it
    use: str
    note: str  # the code is described for another geometry than the object's
    path: tuple[Level, ...]  # the broader codes, the broadest first
    narrower: tuple[tuple[str, str], ...]  # (value, name)
    value: str


def code_details(
    kb: KnowledgeBase, plan_level: str, value: str, choices: Iterable[Any], group_type: str = ""
) -> CodeDetails | None:
    choices = list(choices)
    by_value = {c.value: c for c in choices}
    code = kb.code(REGULATION_TYPE, value)
    if code is None or value not in by_value:
        return None
    told = code.geometry.get(plan_level) or {"main": [], "also": []}
    geometry = _listed(told["main"]) if told["main"] else ""
    if told["also"]:
        geometry += (", myös " if geometry else "") + _listed(told["also"])
    wanted = geometry_of_type(group_type)
    note = ""
    if not fits(code, plan_level, wanted):
        note = (
            "Koodiston kuvauksen mukaan koodi liittyy lähtökohtaisesti "
            f"{_listed([INTO_GEOMETRY[g] for g in told['main'] or told['also']])}, ei {INTO_GEOMETRY[wanted]}. "
            "Voit silti valita sen."
        )
    use = (
        "Voi olla alueen pääkäyttötarkoitus. Osa-alueella, viivalla ja pisteellä koodia käytetään ilman "
        "pääkäyttötarkoitusta."
        if by_value[value].reservation
        else "Ei voi olla alueen pääkäyttötarkoitus."
    )
    return CodeDetails(
        by_value[value].name.strip(),
        code.short_name or "",
        " ".join((code.description.get("fi") or "").split()),
        geometry,
        use,
        note,
        hierarchy(kb, value, choices),
        tuple(
            (v, by_value[v].name.strip()) for v, depth in narrower_codes(kb, value, by_value) if depth == 1
        ),
        value,
    )


def details_html(details: CodeDetails | None) -> str:
    if details is None:
        return "<small>Valitse kaavamääräyslaji, niin sen kuvaus näkyy tässä.</small>"
    e = html.escape

    def links(codes: tuple[tuple[str, str], ...]) -> str:
        return ", ".join(f'<a href="{LINK}{e(value)}">{e(name)}</a>' for value, name in codes)

    letter = f" ({e(details.letter_code)})" if details.letter_code else ""
    lines = [f"<b>{e(details.title)}</b>{letter}"]
    if details.note:
        lines.append(f"<b>ⓘ {e(details.note)}</b>")
    lines.append(e(details.description))
    if details.geometry:
        lines.append(f"<small>Geometria koodiston mukaan:</small> {e(details.geometry)}")
    lines.append(f"<small>Käyttö:</small> {e(details.use)}")
    if details.path or details.narrower:
        levels = [(level.value, level.name) for level in details.path]
        way = [f'<a href="{BRANCH}{e(value)}">{e(name)}</a>' for value, name in levels]
        own = e(details.title)
        way.append(f'<a href="{BRANCH}{e(details.value)}">{own}</a>' if details.narrower else own)
        lines.append(f"<small>Koodiston hierarkia:</small> {' → '.join(way)}")
    if details.narrower:
        lines.append(f"<small>Tarkempia koodeja:</small> {links(details.narrower)}")
    lines.append(f"<small>Koneluettava koodi: {e(details.value)}</small>")
    return "<br>".join(lines)
