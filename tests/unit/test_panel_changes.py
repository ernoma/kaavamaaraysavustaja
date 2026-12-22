"""ADR-0032 part D: the scope of an answer, general regulations in the letter code table and the text
file of Tekstimuunnos."""

import pytest

from kaavamaaraysavustaja.core import plan, workflow
from kaavamaaraysavustaja.core.convert import convert_units
from kaavamaaraysavustaja.core.ingest import single_unit

CODE = "keskustatoimintojenAlue"


def convert(kb, policies, decisions=None):
    """Two groups that ask for a code and one whose code is found, with the same letter code base."""
    rows = [
        ("OUTO ALUE", "R-1", "Alue on outo."),
        ("VIRKISTYSALUE", "R-2", "Alue varataan virkistykseen."),
        ("KUMMA KOHDE", "R-3", "Alue on kumma."),
    ]
    units = []
    for n, (heading, code, text) in enumerate(rows, 1):
        unit = single_unit(heading, text, letter_code=code, unit_id=f"u{n:03d}")
        units.append(unit)
    return convert_units(kb, units, policies.resolve(), name="testi", decisions=decisions)


def types(unit):
    return [r.type.value for r in unit.proposal.regulations]


def k5(unit):
    return next((q for q in unit.proposal.questions if q.kind == "K5"), None)


def test_a_code_for_similar_groups_reaches_only_those_that_ask(kb, policies):
    project = convert(kb, policies)
    first, found, third = project.units
    assert k5(first).is_open and k5(third).is_open and k5(found) is None
    assert "virkistysalue" in types(found)
    units = workflow.decision_units(kb, project, first, k5(first), [])
    assert [u.id for u in units] == ["u001", "u003"]
    assert workflow.scope_text(units, "projekti") == "Koskee 2 ryhmää."
    assert workflow.scope_text(units, "merkinta") == "Koskee vain tätä ryhmää."
    decision = workflow.decision_for(first, k5(first), f"koodi:{CODE}", scope="projekti")
    again = convert(kb, policies, [decision])
    assert CODE in types(again.units[0]) and CODE in types(again.units[2])
    assert types(again.units[1]) == types(found)  # the found code stays
    assert not k5(again.units[2]).is_open


def test_an_own_answer_is_not_counted(kb, policies):
    project = convert(kb, policies)
    first, _, third = project.units
    own = workflow.decision_for(third, k5(third), "koodi:virkistysalue")
    units = workflow.decision_units(kb, project, first, k5(first), [own])
    assert [u.id for u in units] == ["u001"]
    assert "samankaltaisia ei ole" in workflow.scope_text(units, "projekti")


def test_general_regulations_are_last_in_the_letter_code_table(kb, root):
    settings = plan.load_settings(root / "tests/data/kaava_asetukset.yaml")
    project = plan.build(
        kb, settings, plan.read_sources(settings), decisions=list(settings.decisions)
    ).project
    general = plan.general_code_rows(project)
    assert len(general) == sum(1 for u in project.units if u.kind == "yleismaarays") > 0
    assert not {r.heading for r in plan.letter_code_rows(project, settings)} & set(general)


def test_text_file(tmp_path):
    good = tmp_path / "kooste.txt"
    good.write_bytes("\ufeffc-1 TÄYDENTYVÄ KESKUSTA\r\nAluetta kehitetään.".encode())
    assert workflow.read_text_file(good) == "c-1 TÄYDENTYVÄ KESKUSTA\nAluetta kehitetään."
    for name, data, message in (
        ("ansi.txt", "Määräys".encode("cp1252"), "ei ole UTF-8"),
        ("utf16.txt", "Määräys".encode("utf-16"), "ei ole UTF-8"),
        ("kaava.docx", b"PK\x03\x04", "ei ole tekstitiedosto"),
        ("kaava.pdf", b"%PDF-1.7", "ei ole tekstitiedosto"),
    ):
        path = tmp_path / name
        path.write_bytes(data)
        with pytest.raises(workflow.InputError, match=message):
            workflow.read_text_file(path)
    with pytest.raises(workflow.InputError, match="ei voi lukea"):
        workflow.read_text_file(tmp_path / "puuttuu.txt")
