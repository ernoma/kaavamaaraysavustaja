"""Approve proposals for approved conversions (hyväksytyt muunnokset, vaihe C, ADR-0023).

The proposal file comes from the dock (*Vienti → Ehdotus hyväksytyiksi muunnoksiksi*) or from
``kma learn``. The person responsible for the policies reviews it and approves the chosen
entries; they are added to ``knowledge/org/tampere/hyvaksytyt.yaml`` (an entry with the same
heading, letter code and plan level is replaced). Then the knowledge base is rebuilt.

Usage::

    python tools/approve_conversions.py work/k1_hyvaksyttavat.yaml --hyvaksyja yleiskaavoitus
    python tools/approve_conversions.py ehdotus.yaml --hyvaksyja yleiskaavoitus --valitse 1,3 --kuiva
    python tools/approve_conversions.py ehdotus.yaml --hyvaksyja yleiskaavoitus --paivamaara 2026-12-01

``--hyvaksyja`` is a unit or a role (e.g. ``yleiskaavoitus``), not a person's name: the
repository is public. Codes are checked against the knowledge base; an entry with problems is
not approved. After approving, run::

    python tools/build_knowledge.py
    python -m pytest
    python tools/evaluate.py

Approved conversions are also examples for the language model and change the result of the
same headings, so the evaluation is run again and the recorded language model responses
(``tests/recorded_llm/``) may need re-recording.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kaavamaaraysavustaja.core import approved  # noqa: E402
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase  # noqa: E402

APPROVED = ROOT / approved.APPROVED_FILE


def _choose(entries: list, chosen: str | None) -> list[int]:
    if not chosen:
        return list(range(len(entries)))
    out = []
    for part in chosen.split(","):
        n = int(part.strip())
        if not 1 <= n <= len(entries):
            raise SystemExit(f"--valitse: ehdotuksia on {len(entries)}, saatiin {n}")
        out.append(n - 1)
    return out


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ehdotus", type=Path, help="*_hyvaksyttavat.yaml")
    parser.add_argument("--hyvaksyja", required=True, help="yksikkö tai rooli (ei henkilön nimeä)")
    parser.add_argument("--paivamaara", type=date.fromisoformat, default=date.today(), help="vvvv-kk-pp")
    parser.add_argument("--perustelu", default="", help="hyväksynnän perustelu (kaikille valituille)")
    parser.add_argument("--valitse", help="hyväksyttävien ehdotusten numerot, esim. 1,3 (oletus kaikki)")
    parser.add_argument("--kohde", type=Path, default=APPROVED, help="hyväksyttyjen muunnosten tiedosto")
    parser.add_argument("--kuiva", action="store_true", help="näytä tulos kirjoittamatta")
    args = parser.parse_args(argv)

    document = yaml.safe_load(args.ehdotus.read_text(encoding="utf-8")) or {}
    entries = list(document.get("ryhmat") or [])
    if not entries:
        print("Ehdotuksessa ei ole ryhmiä.")
        return 1
    kb = KnowledgeBase.load()
    has_code = approved.kb_has_code(kb)
    chosen, failed = [], []
    for n in _choose(entries, args.valitse):
        entry = approved.approve(entries[n], args.hyvaksyja, args.paivamaara, args.perustelu)
        problems = approved.problems(entry, has_code, approved=True)
        if problems:
            failed += [f"{n + 1}. {p}" for p in problems]
        else:
            chosen.append(entry)
    for line in failed:
        print(f"ei hyväksytty: {line}")
    if not chosen:
        print("Yhtään ehdotusta ei hyväksytty.")
        return 1
    merged = approved.merge_text(args.kohde.read_text(encoding="utf-8"), chosen, args.paivamaara)
    data = yaml.safe_load(merged.text)
    problems = approved.duplicates(data["ryhmat"])
    problems += [p for e in data["ryhmat"] for p in approved.problems(e, has_code, approved=True)]
    if problems:
        print("Hyväksyttyjen muunnosten tiedostossa on ongelmia:", *problems, sep="\n  ")
        return 1
    for name in merged.added:
        print(f"lisätty: {name}")
    for name in merged.replaced:
        print(f"korvattu: {name}")
    if args.kuiva:
        print("(kuiva ajo: tiedostoa ei kirjoitettu)")
        print(merged.text)
        return 0
    args.kohde.write_text(merged.text, encoding="utf-8")
    print(f"kirjoitettu {args.kohde}")
    print("Seuraavaksi: python tools/build_knowledge.py; python -m pytest; python tools/evaluate.py")
    print(approved.NEXT_STEPS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
