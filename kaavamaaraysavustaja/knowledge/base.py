"""The active knowledge base (tietopohja) as one object: manifest, code lists, annex 4,
vocabulary, rules metadata, value types and units, Ryhti validation messages, policies and
approved conversions.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from kaavamaaraysavustaja.knowledge.codelists import URI_PREFIX, Code, CodelistIndex
from kaavamaaraysavustaja.knowledge.manifest import knowledge_dir, load_manifest


@dataclass
class KnowledgeBase:
    directory: Path
    manifest: dict[str, Any]
    index: CodelistIndex
    annex: dict[str, list[dict[str, Any]]]  # plan level -> annex 4 rows
    corrections: dict[str, dict[str, Any]]  # correction id -> correction
    vocabulary: dict[str, Any]
    rules: dict[str, Any]
    approved: list[dict[str, Any]]
    ryhti_messages: dict[str, str] = field(default_factory=dict)  # rule_key(rule id) -> plain message
    schema: dict[str, Any] | None = None
    # rules/arvotyypit.yaml (ADR-0021): {"lisatiedot": {code: spec}, "kaavamaaraykset": {code: spec}}
    value_types: dict[str, Any] = field(default_factory=dict)
    # ryhti/ristiriidat.yaml (ADR-0024): known Ryhti–code list conflicts by id (RK-01 …)
    conflicts: dict[str, dict[str, Any]] = field(default_factory=dict)
    # rules/hakusanat.yaml (H1): search terms of regulation types by code value and the display
    # names of their sources: {"lahteet": {source: {...}}, "koodit": {code: [{sana, lahde, ...}]}}
    search_terms: dict[str, Any] = field(default_factory=dict)
    # ryhti/geometria.yaml (T-26, ADR-0025 4C): the geometry tolerance, how Syke applies the
    # geometry rules by plan type and its observations (GH-01, GH-02)
    geometry: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, directory: Path | None = None) -> KnowledgeBase:
        directory = directory or knowledge_dir()
        manifest = load_manifest(directory)

        def read_yaml(relative: str) -> Any:
            return yaml.safe_load((directory / relative).read_text(encoding="utf-8"))

        annex_doc = read_yaml(manifest["katja"]["liite4"])
        corrections = read_yaml(manifest["katja"]["korjaukset"])["korjaukset"]
        messages: dict[str, str] = {}
        with (directory / manifest["ryhti"]["validointiviestit"]).open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                messages[rule_key(row["Sääntö_ID_en"])] = row["Selkokielinen paluuarvo"].strip()
        rules = read_yaml(manifest["saannot"])
        for extra in rules.get("ryhti_lisasaannot") or []:  # returned by Syke, not in Arho's list
            messages.setdefault(rule_key(extra["tunnus"]), str(extra["viesti"]).strip())
        conflicts = read_yaml(manifest["ristiriidat"])["ristiriidat"] if manifest.get("ristiriidat") else []
        return cls(
            directory=directory,
            manifest=manifest,
            index=CodelistIndex.load(directory / manifest["koodistoindeksi"]),
            annex=annex_doc["kaavalajit"],
            corrections={c["id"]: c for c in corrections},
            vocabulary=read_yaml(manifest["sanasto"]),
            rules=rules,
            approved=read_yaml(manifest["hyvaksytyt"])["ryhmat"],
            ryhti_messages=messages,
            value_types=read_yaml(manifest["arvotyypit"]) if manifest.get("arvotyypit") else {},
            conflicts={c["tunnus"]: c for c in conflicts},
            search_terms=read_yaml(manifest["hakusanat"]) if manifest.get("hakusanat") else {},
            geometry=read_yaml(manifest["geometria"]) if manifest.get("geometria") else {},
        )

    @property
    def version(self) -> str:
        return self.manifest["tietopohja"]

    @property
    def valid_on(self) -> date:
        return date.fromisoformat(str(self.manifest["voimassa_alkaen"]))

    def load_schema(self) -> dict[str, Any]:
        if self.schema is None:
            path = self.directory / self.manifest["ryhti"]["skeema"]
            self.schema = json.loads(path.read_text(encoding="utf-8"))
        return self.schema

    # -- codes ----------------------------------------------------------------------------

    def code(self, codelist: str, value: str) -> Code | None:
        return self.index.get(codelist, value)

    def uri(self, codelist: str, value: str) -> str:
        code = self.index.get(codelist, value)
        return code.uri if code else f"{URI_PREFIX}{codelist}/code/{value}"

    def codelist_version(self, codelist: str) -> str | None:
        try:
            return self.index.version(codelist)
        except KeyError:
            return None

    def ryhti_message(self, rule_id: str) -> str | None:
        return self.ryhti_messages.get(rule_key(rule_id))

    # -- Ryhti–code list conflicts (ADR-0024) ---------------------------------------------

    def conflict_for(self, rule_id: str, case: str) -> dict[str, Any] | None:
        """The known conflict that the rule ``rule_id`` recognises in its case ``case``."""
        return next(
            (c for c in self.conflicts.values() if c.get("saanto") == rule_id and c.get("tapaus") == case),
            None,
        )

    def conflicts_of_ryhti_rule(self, ryhti_rule: str) -> list[dict[str, Any]]:
        """Known conflicts whose Ryhti rules include ``ryhti_rule`` (to explain a Syke finding)."""
        key = rule_key(ryhti_rule)
        return [
            c
            for c in self.conflicts.values()
            if key in {rule_key(r) for r in (c.get("ryhti") or {}).get("saannot") or []}
        ]


def normalize_ryhti_rule_id(rule_id: str) -> str:
    """Syke API ``quality__req_a_b`` → CSV form ``quality/req-a-b`` (vaihe 0, tehtävä 2)."""
    rule_id = rule_id.strip()
    if "/" in rule_id:
        return rule_id
    category, sep, rest = rule_id.partition("__")
    if not sep:
        return rule_id.replace("_", "-")
    return f"{category}/{rest.replace('_', '-')}"


def rule_key(rule_id: str) -> str:
    """Comparison key for Ryhti rule ids: the CSV has odd spellings such as
    ``additionalInfoType`` and ``section-area -mandatory``."""
    return "".join(normalize_ryhti_rule_id(rule_id).split()).lower()