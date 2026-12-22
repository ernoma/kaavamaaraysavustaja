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

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from kaavamaaraysavustaja.core import match
from kaavamaaraysavustaja.core.match import fold, same_stem, words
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
# The result list of the dock (K5 card and Muokkaa): what each row says


@dataclass(frozen=True)
class ResultRow:
    """One row of the result list. A header row only groups (not selectable)."""

    title: str
    value: str | None = None
    reason: str = ""
    summary: str = ""  # the beginning of the description; the whole one is the tooltip
    description: str = ""
    depth: int = 0  # a narrower code under a hit or a suggestion: 1, 2 …

    @property
    def header(self) -> bool:
        return self.value is None

    @property
    def text(self) -> str:
        """Plain list text: the name, then the reason and the beginning of the description.
        A narrower code is indented under its broader one."""
        indent = "    " * self.depth
        second = " · ".join(t for t in (self.reason, self.summary) if t)
        title = f"{indent}↳ {self.title}" if self.depth else self.title
        return title + (f"\n{indent}    {second}" if second else "")


SUMMARY_LENGTH = 90
MAIN_USE_HELP = (
    "Voi olla alueen pääkäyttötarkoitus. Samaa koodia voi käyttää myös osa-alueella, viivalla ja pisteellä "
    "ilman pääkäyttötarkoitusta."
)
SEARCH_LIMIT = 40
NO_HITS = (
    "Ei osumia. Kokeile sanan alkua, toista sanaa tai kirjaintunnusta (esim. RA), tai tyhjennä haku ja "
    "selaa koodeja. Kaikille asioille ei ole omaa kaavamääräyslajia."
)


def summary(description: str, limit: int = SUMMARY_LENGTH) -> str:
    """The beginning of a code description; "Ilmaisee, että kaavakohde kuvaa" says nothing."""
    text = " ".join(description.split())
    for opening in ("Ilmaisee, että kaavakohde kuvaa ", "Ilmaisee, että "):
        if text.startswith(opening):
            text = text[len(opening) :]
            break
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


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


# A hit found only in the description, the Swedish name or inside a word is too loose to bring its
# narrower codes along; so is a longer letter code (AK for A).
NO_NARROWER = ("kuvaus", "ruotsiksi", INSIDE_WORD, LETTER_BEGINS)


def with_narrower(kb: KnowledgeBase, hits: list[Hit], choices: dict[str, Any]) -> list[tuple[str, str, int]]:
    """The hits in order, each followed by its narrower codes (palaute 13.12.2026: the search
    keskuspuisto shows virkistysalue and the codes under it). ``[(value, reason, depth)]``; a
    code is listed once, at its first place."""
    out: list[tuple[str, str, int]] = []
    listed: set[str] = set()
    for hit in hits:
        if hit.value in listed:
            continue
        out.append((hit.value, hit.reason, 0))
        listed.add(hit.value)
        if hit.reason.startswith(NO_NARROWER):
            continue
        for value, depth in narrower_codes(kb, hit.value, choices):
            if value not in listed:
                parent = kb.code(REGULATION_TYPE, value).parent
                parent_name = getattr(kb.code(REGULATION_TYPE, parent), "name", {}).get("fi") or parent
                out.append((value, f"alakoodi: {parent_name}", depth))
                listed.add(value)
    return out


def result_rows(
    kb: KnowledgeBase,
    plan_level: str,
    query: str,
    choices: list[Any],
    *,
    heading: str | None = None,
    grouped: bool = False,
) -> list[ResultRow]:
    """The rows of the dock's code search. ``choices`` are the codes in browsing order
    (``editor.code_choices`` for K5, alphabetical; ``editor.regulation_choices`` for Muokkaa,
    ``grouped`` by header-level codes): ``value``, ``label``, ``description`` and ``group``.

    With a query: the hits, best first, each with the reason. Without one: the suggestions for
    the heading (K5), then every code to browse as before."""
    by_value = {c.value: c for c in choices}

    def row(value: str, reason: str = "", depth: int = 0) -> ResultRow:
        choice = by_value[value]
        description = choice.description
        if getattr(choice, "reservation", False):
            description = f"{description}\n\n{MAIN_USE_HELP}"
        return ResultRow(choice.label, value, reason, summary(choice.description), description, depth)

    if fold(query):
        groups = search_groups(kb, plan_level, query, values=list(by_value), limit=SEARCH_LIMIT)
        if not groups:
            return [ResultRow(NO_HITS)]
        out: list[ResultRow] = []
        for words_, hits in groups:
            found = with_narrower(kb, hits, by_value)
            title = "Hakutulokset" if len(groups) == 1 else f"Hakutulokset: {words_}"
            out += [ResultRow(f"{title} ({len(found)})"), *(row(*f) for f in found)]
        return out
    rows: list[ResultRow] = []
    if heading:
        suggestions = suggest_codes(kb, plan_level, heading, values=list(by_value))
        if suggestions:
            rows.append(ResultRow(f"Ehdotukset otsikon perusteella ({heading})"))
            # no narrower codes here: erityisalue alone has some twenty, and the five
            # suggestions would be lost among them; the search shows them
            rows.extend(row(h.value, h.reason) for h in suggestions)
    group: str | None = None
    for choice in choices:
        current = (choice.group if grouped else "") or "Kaikki kaavatason koodit"
        if current != group:
            group = current
            rows.append(ResultRow(f"— {group} —"))
        rows.append(row(choice.value))
    return rows
