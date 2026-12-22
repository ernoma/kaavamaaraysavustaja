"""From editing back to conversion (vaihe C of ``docs/suunnitelma_kaavamaaraysryhman_muokkaus.md``,
luku 7; ADR-0023): the metric of the report and the vocabulary suggestions.

* :func:`metrics` – how many groups were converted as such and how many the user edited, by
  the source of the assistant's structure (Katja annex 4, approved conversion, code names,
  vocabulary …) and by the kind of change. It tells what in the knowledge base is worth
  improving.
* :func:`vocabulary_suggestions` – recurring corrections as suggestions for the vocabulary
  (``knowledge/rules/sanasto_v1.yaml``): a heading word that the user turned into additional
  information (``maareet``), a heading word and the regulation type the user chose
  (``otsikon_avainsanat``), verbal regulation types the user added or removed
  (``sanallisen_lajit``), the regulation type of verbal regulations
  (``sanallisen_maarayksen_tyypit``, policy L-04) and a unit of a number (``suureet``). The
  developer or the person responsible for the vocabulary decides; nothing changes by itself.

The approved conversions themselves are in :mod:`core.approved`. Everything here is data
analysis of saved projects; QGIS is not needed.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from kaavamaaraysavustaja.core import decisions as decision_log
from kaavamaaraysavustaja.core import editor, match
from kaavamaaraysavustaja.core import edits as edit_log
from kaavamaaraysavustaja.core import versions as versions_log
from kaavamaaraysavustaja.core.model import ConversionProject, GroupProposal, SourceUnit, UserVersion
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

# The source of the assistant's structure (the method of its first rationale)
SOURCE_LABELS = {
    "hyvaksytty": "hyväksytty muunnos",
    "vakioluettelo": "vakiomääräysluettelo (liite 4)",
    "koodisto": "koodien nimet",
    "sanasto": "sanaston avainsana",
    "kayttaja": "käyttäjän ratkaisu (K1, K5)",
    "kielimalli": "kielimalli",
    "saanto": "muu sääntö tai ei vastinetta",
    "yleismaarays": "yleismääräys",
}
MINIMUM = 2  # a correction is recurring when it is made in at least this many groups
MIN_WORD = 5  # heading words shorter than this are not suggested
MIN_TEXT_WORD = 7  # nor text words shorter than this (alueen, tulee …)
MAX_WORDS = 5


def assistant_of(unit: SourceUnit) -> GroupProposal | None:
    return editor.assistant_of(unit)


def structure_source(proposal: GroupProposal | None) -> str:
    """Where the assistant's structure came from (a key of :data:`SOURCE_LABELS`)."""
    if proposal is None:
        return "saanto"
    if proposal.kind == "yleismaarays":
        return "yleismaarays"
    if proposal.model_check:
        return "kielimalli"
    for r in proposal.rationale:
        if r.method in SOURCE_LABELS:
            return r.method
    return "saanto"


@dataclass
class EditedUnit:
    unit: SourceUnit
    version: UserVersion
    assistant: GroupProposal
    changes: list[editor.Change]

    @property
    def label(self) -> str:
        return " ".join(x for x in (self.unit.id, self.unit.letter_code, self.unit.heading) if x)


def edited_units(kb: KnowledgeBase, project: ConversionProject) -> list[EditedUnit]:
    """Groups whose result is the user's version, with the changes to the assistant's proposal."""
    out = []
    for unit in project.units:
        p = unit.proposal
        if p is None or p.status != "muokattu" or unit.assistant_proposal is None:
            continue
        version = versions_log.find(project.versions, unit)
        if version is None:
            continue
        changes = editor.changes(
            kb, unit.assistant_proposal, p, editor.base_type(project, unit), version.group_type
        )
        out.append(EditedUnit(unit, version, unit.assistant_proposal, changes))
    return out


# --------------------------------------------------------------------------------------
# The metric


@dataclass
class Metrics:
    groups: int = 0  # plan regulation groups and general regulation groups
    as_such: int = 0  # the assistant's proposal is the result
    edited: int = 0  # the user's version is the result
    stale: list[str] = field(default_factory=list)  # versions not used: the source text changed
    proposal_changed: list[str] = field(default_factory=list)  # the assistant's proposal changed since
    same_as_assistant: list[str] = field(default_factory=list)  # the version equals the proposal now
    by_source: dict[str, list[int]] = field(default_factory=dict)  # source -> [groups, edited]
    changes: Counter = field(default_factory=Counter)  # change kind -> count
    details: dict[str, Counter] = field(default_factory=lambda: defaultdict(Counter))  # kind -> name -> n
    edited_labels: list[tuple[str, list[str]]] = field(default_factory=list)  # (unit, change texts)
    suggestions: Counter = field(default_factory=Counter)  # language model suggestions by state

    @property
    def edited_share(self) -> float:
        return self.edited / self.groups if self.groups else 0.0

    def add(self, other: Metrics) -> None:
        self.groups += other.groups
        self.as_such += other.as_such
        self.edited += other.edited
        self.stale += other.stale
        self.proposal_changed += other.proposal_changed
        self.same_as_assistant += other.same_as_assistant
        for source, (n, e) in other.by_source.items():
            row = self.by_source.setdefault(source, [0, 0])
            row[0] += n
            row[1] += e
        self.changes.update(other.changes)
        for kind, names in other.details.items():
            self.details[kind].update(names)
        self.edited_labels += other.edited_labels
        self.suggestions.update(other.suggestions)


def _detail(kb: KnowledgeBase, change: editor.Change) -> str:
    if change.kind in ("otsikko", "kirjaintunnus", "tyyppi"):
        return ""
    if change.kind == "kaavamaarayslaji":
        return f"{_name(kb, 'RY_Kaavamaarayslaji', change.code)} → {_name(kb, 'RY_Kaavamaarayslaji', change.regulation)}"
    if change.kind in ("kaavamaarays_lisatty", "kaavamaarays_poistettu", "arvo"):
        return _name(kb, "RY_Kaavamaarayslaji", change.regulation)
    if change.kind in ("lisatieto_lisatty", "lisatieto_poistettu"):
        return _name(kb, "RY_Kaavamaarayksen_Lisatiedonlaji", change.code)
    return _name(kb, "RY_Sanallisen_Kaavamaarayksen_Laji", change.code)


def _name(kb: KnowledgeBase, codelist: str, value: str) -> str:
    code = kb.code(codelist, value)
    return (code.name.get("fi") if code else None) or value


def metrics(kb: KnowledgeBase, project: ConversionProject) -> Metrics:
    """Groups converted as such and edited (and how), by the source of the assistant's structure."""
    out = Metrics()
    edited = {e.unit.id: e for e in edited_units(kb, project)}
    for unit in project.units:
        p = unit.proposal
        if p is None or p.kind == "ei_maarays":
            continue
        out.groups += 1
        source = structure_source(assistant_of(unit))
        row = out.by_source.setdefault(source, [0, 0])
        row[0] += 1
        for s in unit.suggestions:
            out.suggestions[s.state] += 1
        version = versions_log.find(project.versions, unit)
        state = versions_log.state(unit, version)
        label = " ".join(x for x in (unit.id, unit.letter_code, unit.heading) if x)
        if unit.id in edited:
            e = edited[unit.id]
            out.edited += 1
            row[1] += 1
            for change in e.changes:
                out.changes[change.kind] += 1
                detail = _detail(kb, change)
                if detail:
                    out.details[change.kind][detail] += 1
            out.edited_labels.append((label, [c.text for c in e.changes]))
            if state == versions_log.PROPOSAL_CHANGED:
                out.proposal_changed.append(label)
                if not e.changes:
                    out.same_as_assistant.append(label)
        else:
            out.as_such += 1
            if version is not None and state == versions_log.STALE:
                out.stale.append(label)
    return out


def markdown(kb: KnowledgeBase, project: ConversionProject, *, minimum: int = MINIMUM) -> list[str]:
    """The section *Muokkaukset ja oppiminen* of the conversion report."""
    from kaavamaaraysavustaja.core import approved as approved_log

    m = metrics(kb, project)
    out = ["## Muokkaukset ja oppiminen", ""]
    out += metrics_lines(m)
    suggestions = vocabulary_suggestions(kb, [project], minimum=minimum)
    out += ["", "### Ehdotukset sanastoon", ""]
    if suggestions:
        out.append(
            f"Toistuvat korjaukset (vähintään {minimum} ryhmässä). Sanastoa (`knowledge/rules/sanasto_v1.yaml`) "
            "ylläpitää kehittäjä; muutos vaatii tietopohjan rakennuksen ja arvioinnin."
        )
        out.append("")
        out += [f"- {s.text} *(sanasto: {s.section}; yksiköt {', '.join(s.units)})*" for s in suggestions]
    else:
        out.append(f"Ei toistuvia korjauksia (vähintään {minimum} ryhmässä).")
    found = approved_log.proposals(kb, project)
    out += ["", "### Ehdotukset hyväksytyiksi muunnoksiksi", ""]
    if found.entries:
        out.append(
            "Käyttäjän versiot, jotka voi ehdottaa hyväksytyiksi muunnoksiksi (vienti *Ehdotus hyväksytyiksi "
            "muunnoksiksi* tai `kma learn`); linjauksista vastaava hyväksyy ne (`tools/approve_conversions.py`):"
        )
        out.append("")
        for entry, comment in found.entries:
            group = entry["ryhma"]
            out.append(
                f"- {comment[0]} → {group.get('kirjaintunnus') or '–'} {group.get('otsikko')} "
                f"({len(group.get('maaraykset') or [])} kaavamääräystä, "
                f"{len(group.get('sanalliset') or [])} sanallista)"
            )
    else:
        out.append("Ei ehdotettavia käyttäjän versioita.")
    out += [f"- Ei ehdoteta: {line}" for line in found.left_out]
    return out


def metrics_lines(m: Metrics) -> list[str]:
    out = [
        f"- Kaavamääräys- ja yleismääräysryhmiä {m.groups}: avustajan ehdotus sellaisenaan {m.as_such}, "
        f"käyttäjän muokkaamia {m.edited} ({round(m.edited_share * 100)} %)."
    ]
    if m.stale:
        out.append(
            f"- Käyttäjän versioita, joita ei käytetty, koska lähdeteksti muuttui: {len(m.stale)} "
            f"({', '.join(m.stale)})."
        )
    if m.proposal_changed:
        out.append(
            f"- Avustajan ehdotus on muuttunut version tallennuksen jälkeen: {len(m.proposal_changed)} "
            f"({', '.join(m.proposal_changed)})."
        )
    if m.same_as_assistant:
        out.append(
            "- Käyttäjän versio vastaa nyt avustajan ehdotusta (esim. hyväksytty muunnos), joten ehdotuksen voi "
            f"palauttaa: {', '.join(m.same_as_assistant)}."
        )
    if m.suggestions:
        out.append(
            f"- Kielimallin ehdotuksia muokatuille ryhmille: otettu {m.suggestions.get('otettu', 0)}, "
            f"hylätty {m.suggestions.get('hylatty', 0)}, avoinna {m.suggestions.get('avoin', 0)}."
        )
    out += ["", "| Rakenteen lähde | Ryhmiä | Muokattu |", "|---|---:|---:|"]
    for source, (n, e) in sorted(m.by_source.items(), key=lambda item: (-item[1][0], item[0])):
        out.append(f"| {SOURCE_LABELS.get(source, source)} | {n} | {e} |")
    if m.changes:
        out += ["", "| Muutos | Kpl | Yleisimmät |", "|---|---:|---|"]
        for kind, n in sorted(m.changes.items(), key=lambda item: (-item[1], item[0])):
            common = ", ".join(f"{name} {k}" for name, k in m.details.get(kind, Counter()).most_common(3))
            out.append(f"| {editor.CHANGE_LABELS.get(kind, kind)} | {n} | {common or '–'} |")
    return out


# --------------------------------------------------------------------------------------
# Vocabulary suggestions


@dataclass
class VocabularySuggestion:
    """A suggestion for the vocabulary from recurring corrections (the developer decides)."""

    section: str  # maareet | otsikon_avainsanat | sanallisen_lajit | sanallisen_maarayksen_tyypit | suureet
    text: str  # in plain language
    entry: dict[str, Any]  # what to add or check in the section
    units: tuple[str, ...]
    count: int
    add: bool = True  # False: check or remove an existing entry


def _heading_words(heading: str | None) -> list[str]:
    return [w for w in dict.fromkeys(match.words(heading or "")) if len(w) >= MIN_WORD]


def _text_words(text: str) -> set[str]:
    return {w for w in match.words(text) if len(w) >= MIN_TEXT_WORD}


def _verbal_text(unit: SourceUnit, span: tuple[int, int] | None) -> str:
    return unit.normalized_text[span[0] : span[1]] if span else unit.normalized_text


def _stems_of(kb: KnowledgeBase, code: str, text: str) -> list[tuple[str, list[str]]]:
    """The vocabulary stems of a verbal regulation type found in ``text``, with the words."""
    lowered = text.casefold()
    out = []
    for stem in kb.vocabulary.get("sanallisen_lajit", {}).get(code, []):
        found = re.findall(r"\b\w*" + re.escape(stem.casefold()) + r"\w*", lowered)
        if found:
            out.append((stem, list(dict.fromkeys(found))))
    return out


def _covered(kb: KnowledgeBase, code: str, word: str) -> bool:
    return any(stem.casefold() in word for stem in kb.vocabulary.get("sanallisen_lajit", {}).get(code, []))


def _unit_of_number(text: str, number: float) -> str | None:
    """The word after the number ``number`` in the text (``6 000 kem2`` → ``kem2``)."""
    for m in re.finditer(match.NUMBER + r"\s?(?P<unit>[^\s.,;:()]+)", text):
        raw = m.group("number").replace(" ", "").replace("\u00a0", "").replace("\u202f", "").replace(",", ".")
        try:
            if float(raw) == float(number):
                return m.group("unit")
        except ValueError:
            continue
    return None


def vocabulary_suggestions(
    kb: KnowledgeBase, projects: Iterable[ConversionProject], *, minimum: int = MINIMUM
) -> list[VocabularySuggestion]:
    """Recurring corrections in the user's versions (and K5 answers) as vocabulary suggestions."""
    projects = list(projects)

    def label_of(n: int, unit: SourceUnit) -> str:  # unit ids repeat in different projects
        return unit.id if len(projects) == 1 else f"{n + 1}/{unit.id}"

    edited = [(label_of(n, e.unit), e) for n, p in enumerate(projects) for e in edited_units(kb, p)]
    modifiers = {match.fold(m["sana"]) for m in kb.vocabulary.get("maareet", [])}
    known_units = {match.fold(s["yksikko"]) for s in kb.vocabulary.get("suureet", [])}
    keywords = {match.fold(k["alku"]) for k in kb.vocabulary.get("otsikon_avainsanat", [])}

    added_modifier: dict[tuple[str, str], list[str]] = defaultdict(list)
    removed_modifier: dict[tuple[str, str], list[str]] = defaultdict(list)
    keyword: dict[tuple[str, str], dict[str, str]] = defaultdict(dict)  # (word, code) -> unit -> heading
    verbal_added: dict[str, list[tuple[str, str]]] = defaultdict(list)  # code -> (unit, text)
    verbal_removed: dict[tuple[str, str], list[tuple[str, list[str]]]] = defaultdict(list)
    verbal_class: dict[tuple[str, str], list[str]] = defaultdict(list)
    quantity: dict[tuple[str, str], list[tuple[str, Any]]] = defaultdict(list)

    def note_keyword(label: str, heading: str | None, code: str) -> None:
        for word in _heading_words(heading):
            if not any(word.startswith(k) or word.endswith(k) for k in keywords):
                keyword[(word, code)][label] = match.fold(heading or "")

    for label, e in edited:
        unit = e.unit
        stripped, found_modifiers = match.split_modifiers(kb, unit.heading or "")
        tokens = stripped.split()
        main = edit_log.main_regulation(kb, unit.proposal.regulations)
        source = structure_source(e.assistant)
        for c in e.changes:
            if (
                c.kind == "lisatieto_lisatty"
                and not c.value
                and c.code not in (edit_log.MAIN_USE, edit_log.SUB_AREA)
            ):
                if main is not None and c.regulation == main.type.value and len(tokens) > 1:
                    if tokens[0] not in modifiers and len(tokens[0]) >= 3:
                        added_modifier[(tokens[0], c.code)].append(label)
            elif c.kind == "lisatieto_poistettu":
                for m in found_modifiers:
                    if m.info_code == c.code:
                        removed_modifier[(match.fold(m.word), c.code)].append(label)
            elif c.kind in ("kaavamaarays_lisatty", "kaavamaarayslaji"):
                ref = edit_log.ref(kb, "RY_Kaavamaarayslaji", c.regulation)
                if edit_log.is_verbal_code(kb, ref):
                    if c.kind == "kaavamaarayslaji" and edit_log.is_verbal_code(
                        kb, edit_log.ref(kb, "RY_Kaavamaarayslaji", c.code)
                    ):
                        verbal_class[(c.code, c.regulation)].append(label)
                    continue
                reg = next((r for r in unit.proposal.regulations if r.type.value == c.regulation), None)
                if reg is not None and edit_log.is_quantity(kb, reg):
                    if edit_log.is_amount(reg.value) and reg.value.number is not None:
                        word = _unit_of_number(unit.normalized_text, reg.value.number)
                        if word and match.fold(word) not in known_units:
                            quantity[(word, c.regulation)].append((label, reg.value))
                    continue
                if source not in ("vakioluettelo", "hyvaksytty") and reg is main:
                    note_keyword(label, unit.heading, c.regulation)
            elif c.kind == "arvo":
                reg = next((r for r in unit.proposal.regulations if r.type.value == c.regulation), None)
                if reg is not None and edit_log.is_amount(reg.value) and reg.value.number is not None:
                    word = _unit_of_number(unit.normalized_text, reg.value.number)
                    if word and match.fold(word) not in known_units:
                        quantity[(word, c.regulation)].append((label, reg.value))
            elif c.kind == "laji_lisatty":
                verbal_added[c.code].append((label, _verbal_text(unit, c.regulation_text)))
            elif c.kind == "laji_poistettu":
                stems = _stems_of(kb, c.code, _verbal_text(unit, c.regulation_text))
                for stem, found in stems:
                    verbal_removed[(c.code, stem)].append((label, found))

    # K5 answered with a code: the heading and the code the user chose
    all_texts = []  # the verbal texts of all groups: words common to most of them are not suggested
    for n, project in enumerate(projects):
        for unit in project.units:
            p = assistant_of(unit)
            if p is None:
                continue
            all_texts += [_verbal_text(unit, r.text_span) for r in p.regulations if edit_log.carries_text(r)]
            k5 = next((q for q in p.questions if q.kind == "K5" and q.resolved_by == "kayttaja"), None)
            code = decision_log.chosen_code(k5.answer) if k5 else None
            if code:
                note_keyword(label_of(n, unit), unit.heading, code)

    out: list[VocabularySuggestion] = []
    for (word, info), units in added_modifier.items():
        if len(units) >= minimum:
            out.append(
                VocabularySuggestion(
                    "maareet",
                    f"Otsikon alun sana ”{word}” → lisätieto ”{_name(kb, 'RY_Kaavamaarayksen_Lisatiedonlaji', info)}” "
                    f"lisättiin käsin {len(units)} ryhmään: lisää määreeksi.",
                    {"sana": word, "lisatieto": info},
                    tuple(units),
                    len(units),
                )
            )
    for (word, info), units in removed_modifier.items():
        if len(units) >= minimum:
            out.append(
                VocabularySuggestion(
                    "maareet",
                    f"Määreen ”{word}” lisätieto ”{_name(kb, 'RY_Kaavamaarayksen_Lisatiedonlaji', info)}” poistettiin "
                    f"käsin {len(units)} ryhmästä: tarkista määre tai merkitse se vahvistettavaksi.",
                    {"sana": word, "lisatieto": info, "vahvistettava": True},
                    tuple(units),
                    len(units),
                    add=False,
                )
            )
    for (word, code), units in keyword.items():
        if len(set(units.values())) >= minimum:  # different headings; the same heading = approved conversion
            out.append(
                VocabularySuggestion(
                    "otsikon_avainsanat",
                    f"Otsikon sana ”{word}” → kaavamääräyslaji ”{_name(kb, 'RY_Kaavamaarayslaji', code)}” "
                    f"valittiin käsin {len(units)} eri otsikolle: lisää otsikon avainsanaksi (vartalo).",
                    {"alku": word, "kaavamaarayslaji": code},
                    tuple(units),
                    len(units),
                )
            )
    common_limit = len(all_texts) / 2 if len(all_texts) >= 4 else None
    frequency = Counter(w for t in all_texts for w in _text_words(t))
    for code, items in verbal_added.items():
        if len(items) < minimum:
            continue
        counts = Counter(w for _, t in items for w in _text_words(t))
        words = [
            w
            for w, n in sorted(counts.items(), key=lambda item: (-item[1], -len(item[0]), item[0]))
            if n >= minimum
            and not _covered(kb, code, w)
            and (common_limit is None or frequency[w] <= common_limit)
        ][:MAX_WORDS]
        name = _name(kb, "RY_Sanallisen_Kaavamaarayksen_Laji", code)
        text = f"Sanallisen määräyksen laji ”{name}” lisättiin käsin {len(items)} ryhmään"
        text += (
            f"; yhteisiä sanoja: {', '.join(words)}. Lisää lajille vartalo (sanan alku)."
            if words
            else "; teksteillä ei ole yhteisiä sanoja, joten vartaloa ei ehdoteta."
        )
        out.append(
            VocabularySuggestion(
                "sanallisen_lajit", text, {code: words}, tuple(dict.fromkeys(u for u, _ in items)), len(items)
            )
        )
    for (code, stem), items in verbal_removed.items():
        if len(items) >= minimum:
            words = list(dict.fromkeys(w for _, found in items for w in found))[:MAX_WORDS]
            name = _name(kb, "RY_Sanallisen_Kaavamaarayksen_Laji", code)
            out.append(
                VocabularySuggestion(
                    "sanallisen_lajit",
                    f"Sanallisen määräyksen laji ”{name}” poistettiin käsin {len(items)} ryhmästä; sen toi vartalo "
                    f"”{stem}” (sanat: {', '.join(words)}). Tarkista vartalo.",
                    {code: [stem]},
                    tuple(dict.fromkeys(u for u, _ in items)),
                    len(items),
                    add=False,
                )
            )
    policies = {p.policy("L-04") for p in projects}
    for (before, after), units in verbal_class.items():
        if len(units) >= minimum:
            note = (
                "lisää sanastoon tekstin sanoja (sanallisen_maarayksen_tyypit)"
                if policies == {"alakoodit"}
                else "harkitse linjauksen L-04 vaihtoehtoa alakoodit"
            )
            out.append(
                VocabularySuggestion(
                    "sanallisen_maarayksen_tyypit",
                    f"Sanallisen määräyksen kaavamääräyslaji vaihdettiin ”{_name(kb, 'RY_Kaavamaarayslaji', before)}” → "
                    f"”{_name(kb, 'RY_Kaavamaarayslaji', after)}” {len(units)} ryhmässä: {note}.",
                    {"kaavamaarayslaji": after, "aiempi": before},
                    tuple(units),
                    len(units),
                )
            )
    for (word, code), items in quantity.items():
        if len(items) >= minimum:
            value = items[0][1]
            out.append(
                VocabularySuggestion(
                    "suureet",
                    f"Numeroarvon yksikkö ”{word}” → suure ”{_name(kb, 'RY_Kaavamaarayslaji', code)}” lisättiin käsin "
                    f"{len(items)} ryhmään: lisää yksikkö sanastoon.",
                    {
                        "yksikko": word,
                        "kaavamaarayslaji": code,
                        "arvotyyppi": value.data_type,
                        "mittayksikko": value.unit,
                    },
                    tuple(dict.fromkeys(u for u, _ in items)),
                    len(items),
                )
            )
    return sorted(out, key=lambda s: (-s.count, s.section, s.text))


def suggestions_yaml(suggestions: list[VocabularySuggestion]) -> str:
    """The suggestions as YAML, grouped by the section of the vocabulary (for the developer)."""
    import yaml

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in suggestions:
        grouped[s.section].append(
            {"ehdotus": s.text, "lisaa" if s.add else "tarkista": s.entry, "yksikot": list(s.units)}
        )
    return yaml.safe_dump(dict(grouped), allow_unicode=True, sort_keys=False, width=110)
