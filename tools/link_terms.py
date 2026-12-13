"""Propose links from regulation types to terminologies for the search (T-28 H1).

Usage::

    python tools/link_terms.py rakymp <vienti.jsonld>   # Rakennetun ympäristön pääsanasto
    python tools/link_terms.py yso [--kuiva]            # YSO from Finto (api.finto.fi)

Writes a proposal for the user to check once:

* ``lahtoaineistot/sanastot/koodit_rakymp.yaml``
* ``lahtoaineistot/yso/koodit_yso.yaml``

A concept is proposed for a code when one of its Finnish terms means the same as the code's
name up to inflection or number (``core.search.near_terms``): ``Vapaa-ajan asumisen alue`` ~
*vapaa-ajan asunto* (synonym *loma-asunto*). The user deletes wrong concepts or terms and sets
``tarkistettu`` (a date) and ``tarkistaja``; only then ``tools/build_knowledge.py`` takes the
terms into ``knowledge/rules/hakusanat.yaml``. A checked file is not overwritten without
``--korvaa``.

Only what the search needs is kept: the concept URI, the preferred term and the Finnish
synonyms (no definitions or notes), with the source and its terms of use (T-29). The whole
export stays outside the repository. Finto is called only here, never by the plugin.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kaavamaaraysavustaja.core.search import near_terms, term_key  # noqa: E402
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase  # noqa: E402
from kaavamaaraysavustaja.knowledge.codelists import Code  # noqa: E402

PLAN_LEVELS = ("yleiskaava", "asemakaava", "maakuntakaava")
TARGETS = {
    "rakymp": ROOT / "lahtoaineistot" / "sanastot" / "koodit_rakymp.yaml",
    "yso": ROOT / "lahtoaineistot" / "yso" / "koodit_yso.yaml",
}
RAKYMP = {
    "nimi": "Rakennetun ympäristön pääsanasto",
    "uri": "https://iri.suomi.fi/terminology/rakymp/",
    "kayttoehto": (
        "Yhteentoimivuusalustan sisältöjä saa selata ja ladata omaan käyttöön ilman käyttöoikeuksien "
        "hakemista (T-29, 12.12.2026). Säilössä vain hakuun tarvittavat termit lähdeviitteineen."
    ),
}
YSO = {
    "nimi": "YSO",
    "uri": "http://www.yso.fi/onto/yso/",
    "lisenssi": "CC BY 4.0, http://creativecommons.org/licenses/by/4.0/ (tarkistettu Finton sivulta 13.12.2026, T-39)",
}
FINTO = "https://api.finto.fi/rest/v1"
# YSO uses plurals (asunnot); the Built Environment terminology singulars (asunto).
SLACK = {"rakymp": 5, "yso": 6}

HEADER = """\
# Kaavamääräyslajien kytkentä sanastoon {nimi} (T-28 H1).
# Ehdotuksen teki tools/link_terms.py {lahde}. TARKISTA KERRAN:
#  1. Poista väärät käsitteet (koko kohta - kasite: …) tai yksittäiset synonyymit ja alakäsitteet.
#     'osuma' kertoo, mikä käsitteen oma termi muistutti koodin nimeä; sitä ei käytetä hakusanana.
#     'alakasitteet' (YSO) ovat käsitettä suppeampia käsitteitä, esim. kesämökit; nekin ovat
#     hakusanoja. Ne eivät kytke käsitettä koodiin.
#  2. Merkitse tarkistettu: <päivä> (esim. 2026-12-14) ja tarkistaja: <nimi tai yksikkö>.
#  3. Aja python tools/build_knowledge.py. Vasta tarkistettu tiedosto tulee hakuun.
# Hakusanoiksi tulevat käsitteen termi ja synonyymit. Määritelmiä ja huomautuksia ei tallenneta.
"""


@dataclass
class Concept:
    uri: str
    term: str
    synonyms: list[str] = field(default_factory=list)
    narrower: list[str] = field(default_factory=list)  # preferred terms of narrower concepts (YSO)

    @property
    def terms(self) -> list[str]:
        """The concept's own terms: only these link it to a code. A narrower concept's term
        does not (hautausmaat would link the broader erityisalueet with its siblings to
        Hautausmaa); the narrower concept is found and linked by its own search."""
        return [self.term, *self.synonyms]


def codes_to_link(kb: KnowledgeBase) -> dict[str, Code]:
    """The codes the user may choose on some plan level (K5), by value."""
    from kaavamaaraysavustaja.core.convert import choosable_codes

    out: dict[str, Code] = {}
    for level in PLAN_LEVELS:
        for code in choosable_codes(kb, level):
            out.setdefault(code.value, code)
    return dict(sorted(out.items()))


def propose(codes: dict[str, Code], concepts: Iterable[Concept], slack: int = 5) -> dict[str, Any]:
    """``{code: {nimi, kasitteet: [{kasite, termi, osuma, synonyymit}]}}`` for the codes that
    have at least one concept whose term is near the code name."""
    concepts = list(concepts)
    keyed = [(c, [(t, term_key(t)) for t in c.terms]) for c in concepts]
    out: dict[str, Any] = {}
    for value, code in codes.items():
        name = code.name.get("fi") or ""
        key = term_key(name)
        if not key:
            continue
        linked = []
        for concept, terms in keyed:
            hit = next((t for t, k in terms if near_terms(key, k, slack=slack)), None)
            if hit is None:
                continue
            entry = {
                "kasite": concept.uri,
                "termi": concept.term,
                "osuma": hit,
                "synonyymit": list(dict.fromkeys(concept.synonyms)),
            }
            if concept.narrower:
                entry["alakasitteet"] = list(dict.fromkeys(concept.narrower))
            linked.append(entry)
        if linked:
            out[value] = {"nimi": name, "kasitteet": linked}
    return out


def write_proposal(
    target: Path, source: str, info: dict[str, Any], links: dict[str, Any], replace: bool
) -> None:
    if target.exists() and not replace:
        old = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
        if old.get("tarkistettu"):
            raise SystemExit(
                f"{target} on jo tarkistettu ({old['tarkistettu']}); korvaa vain valitsimella --korvaa."
            )
    target.parent.mkdir(parents=True, exist_ok=True)
    document = {"sanasto": info, "tarkistettu": None, "tarkistaja": None, "koodit": links}
    text = HEADER.format(nimi=info["nimi"], lahde=source) + yaml.safe_dump(
        document, allow_unicode=True, sort_keys=False, width=100
    )
    target.write_text(text, encoding="utf-8")
    concepts = sum(len(v["kasitteet"]) for v in links.values())
    print(
        f"kirjoitettu {target.relative_to(ROOT)}: {len(links)} koodia, {concepts} käsitettä tarkistettavaksi"
    )


# --------------------------------------------------------------------------------------
# Rakennetun ympäristön pääsanasto (JSON-LD export of sanastot.suomi.fi, SKOS-XL)

RAKYMP_SYNONYMS = ("skos:altLabel", "term:notRecommendedSynonym", "skos:hiddenLabel")


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def read_rakymp(path: Path) -> tuple[list[Concept], dict[str, Any]]:
    """Concepts with their Finnish terms and the export's modification date."""
    data = json.loads(path.read_text(encoding="utf-8"))
    graph = data["@graph"]
    labels = {
        n["@id"]: n.get("skos-xl:literalForm") or {} for n in graph if n.get("@type") == "skos-xl:Label"
    }

    def finnish(refs: Any) -> list[str]:
        out = []
        for ref in _as_list(refs):
            form = labels.get(ref.get("@id")) if isinstance(ref, dict) else None
            if form and form.get("@language") == "fi" and form.get("@value"):
                out.append(" ".join(form["@value"].split()))
        return out

    prefix = data.get("@context", {}).get("rakymp", RAKYMP["uri"])
    concepts = []
    for node in graph:
        if node.get("@type") != "skos:Concept":
            continue
        preferred = finnish(node.get("skos:prefLabel"))
        if not preferred:
            continue
        synonyms = [s for key in RAKYMP_SYNONYMS for s in finnish(node.get(key)) if s != preferred[0]]
        uri = node["@id"].replace("rakymp:", prefix, 1)
        concepts.append(Concept(uri, preferred[0], synonyms))
    scheme = next((n for n in graph if n.get("@type") == "skos:ConceptScheme"), {})
    modified = scheme.get("dcterms:modified")
    modified = modified.get("@value") if isinstance(modified, dict) else modified
    return concepts, {"muokattu": str(modified)[:10] if modified else None}


# --------------------------------------------------------------------------------------
# YSO from Finto's REST API (Skosmos)

Fetch = Callable[[str], Any]


def finto_get(url: str) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "link_terms"})
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 (fixed https host)
        return json.loads(response.read().decode("utf-8"))


def _texts(value: Any, lang: str = "fi") -> list[str]:
    """Skosmos JSON-LD labels: a string, {lang, value} or {@language, @value}, or a list."""
    out = []
    for item in _as_list(value):
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and (item.get("lang") or item.get("@language")) == lang:
            out.append(item.get("value") or item.get("@value") or "")
    return [" ".join(t.split()) for t in out if t and t.strip()]


def _uri(node: Any) -> str | None:
    return (node.get("uri") or node.get("@id")) if isinstance(node, dict) else node


def search_query(name: str) -> str:
    """``vapaa-ajan asumisen`` → ``vapaa-ajan as*``: enough to find plurals and other forms."""
    key = term_key(name)
    cut = max(4, round(0.7 * len(key)))
    return key[:cut].rstrip(" -") + "*"


def yso_concept(uri: str, fetch: Fetch) -> Concept | None:
    """The concept's Finnish preferred, alternative and hidden labels and narrower concepts."""
    query = urllib.parse.urlencode({"uri": uri, "format": "application/ld+json"})
    data = fetch(f"{FINTO}/yso/data?{query}")
    graph = data.get("graph") or data.get("@graph") or []
    nodes = {_uri(n): n for n in graph if isinstance(n, dict)}
    node = nodes.get(uri)
    if node is None:
        return None
    preferred = _texts(node.get("prefLabel") or node.get("skos:prefLabel"))
    if not preferred:
        return None
    synonyms = [
        *_texts(node.get("altLabel") or node.get("skos:altLabel")),
        *_texts(node.get("hiddenLabel") or node.get("skos:hiddenLabel")),
    ]
    synonyms = [s for s in dict.fromkeys(synonyms) if s != preferred[0]]
    narrower_terms = []
    for narrower in _as_list(node.get("narrower") or node.get("skos:narrower")):
        target = nodes.get(_uri(narrower)) or {}
        narrower_terms += _texts(target.get("prefLabel") or target.get("skos:prefLabel"))[:1]
    narrower_terms = [t for t in dict.fromkeys(narrower_terms) if t != preferred[0] and t not in synonyms]
    return Concept(uri, preferred[0], synonyms, narrower_terms)


def read_yso(codes: dict[str, Code], fetch: Fetch = finto_get, slack: int = SLACK["yso"]) -> list[Concept]:
    """YSO concepts whose Finnish labels are near some code name (one search per code)."""
    found: dict[str, Concept] = {}
    for code in codes.values():
        name = code.name.get("fi") or ""
        key = term_key(name)
        if not key:
            continue
        query = urllib.parse.urlencode(
            {"vocab": "yso", "lang": "fi", "query": search_query(name), "maxhits": 100}
        )
        for result in fetch(f"{FINTO}/search?{query}").get("results") or []:
            uri = result.get("uri")
            labels = [result.get("prefLabel"), result.get("altLabel"), result.get("hiddenLabel")]
            if (
                not uri
                or uri in found
                or not any(
                    isinstance(label, str) and near_terms(key, term_key(label), slack=slack)
                    for label in labels
                )
            ):
                continue
            concept = yso_concept(uri, fetch)
            if concept is not None:
                found[uri] = concept
    return list(found.values())


# --------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="lahde", required=True)
    rakymp = sub.add_parser("rakymp", help="Rakennetun ympäristön pääsanaston JSON-LD-vienti")
    rakymp.add_argument("vienti", type=Path)
    rakymp.add_argument("--vientipaiva", default=None, help="viennin päivä (oletus: tiedoston päivä)")
    yso = sub.add_parser("yso", help="YSO Fintosta (verkko)")
    yso.add_argument("--kuiva", action="store_true", help="näytä haut, älä kutsu Fintoa")
    for command in (rakymp, yso):
        command.add_argument("--korvaa", action="store_true", help="korvaa myös tarkistettu tiedosto")
    args = parser.parse_args(argv)

    kb = KnowledgeBase.load()
    codes = codes_to_link(kb)
    if args.lahde == "rakymp":
        concepts, meta = read_rakymp(args.vienti)
        exported = args.vientipaiva or date.fromtimestamp(args.vienti.stat().st_mtime).isoformat()
        info = {**RAKYMP, "muokattu": meta["muokattu"], "haettu": exported}
        links = propose(codes, concepts, slack=SLACK["rakymp"])
        write_proposal(TARGETS["rakymp"], "rakymp <vienti.jsonld>", info, links, args.korvaa)
        return 0
    if args.kuiva:
        for value, code in codes.items():
            print(f"{value}: {search_query(code.name.get('fi') or '')}")
        return 0
    concepts = read_yso(codes)
    info = {**YSO, "haettu": date.today().isoformat()}
    links = propose(codes, concepts, slack=SLACK["yso"])
    write_proposal(TARGETS["yso"], "yso", info, links, args.korvaa)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
