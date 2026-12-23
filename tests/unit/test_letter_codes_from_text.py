"""Letter codes from a text field of the source data (ADR-0035 part D): the field has codes, other
texts and mostly nothing (user's note 23.12.2026)."""

import copy

import pytest

from kaavamaaraysavustaja.core import plan
from kaavamaaraysavustaja.core import versions as log
from kaavamaaraysavustaja.core.model import Decision

AREA = {"type": "Polygon", "coordinates": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}


@pytest.mark.parametrize(
    "value", ["A", "AP", "A/V", "VR-1", "c-1", "km", "sm-12", "/s", "luo", "R(200)", " AP ", "KTY", "jk/pp"]
)
def test_letter_codes(kb, value):
    assert plan.letter_code_from_text(kb, value) == value.strip()


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "  ",
        "NULL",
        "VOIMALINJAN YHTEYSTARVE",
        "110-400 KV SÄHKÖLINJA, 2021-2025",
        "Pyhäjärven lähivaluma-alue - Länsi",
        "Länsi",
        "Itä",
        "Keskusta",
        "AP Pientaloalue",
        "2025",
        "110",
        "-",
    ],
)
def test_other_texts_are_not_letter_codes(kb, value):
    assert plan.letter_code_from_text(kb, value) is None


@pytest.mark.parametrize("name", ["karttamerkinta_teksti", "lahtoaineisto_teksti"])
def test_the_field_is_the_letter_code_never_the_text(name):
    columns = ["fid", name, "kaavamaarays_otsikko", "kaavamaarays_teksti"]
    found = plan.guess_fields(columns)
    assert found["letter_code"] == name and found["text"] == "kaavamaarays_teksti"
    assert "text" not in plan.guess_fields(["fid", "kaavamaarays_otsikko", name])
    own = plan.guess_fields([*columns, "kirjaintunnus"])
    assert own["letter_code"] == "kirjaintunnus"  # a field of its own first
    assert "letter_code" not in plan.guess_fields(["kaavamaarays_otsikko", "kaavamaarays_teksti"])


def test_a_saved_project_does_not_get_the_field_by_itself():
    source = plan.LayerSource("a.gpkg", "taso", "aluevaraus", "kaavamaarays_otsikko")
    columns = ["kaavamaarays_otsikko", "kaavamaarays_teksti", "karttamerkinta_teksti"]
    plan.prepare_layer(source, "taso", "alue", columns, [])
    assert source.letter_code_field is None and source.text_field == "kaavamaarays_teksti"


def source_layer(field="karttamerkinta_teksti"):
    return plan.LayerSource(
        "a.gpkg", "alueet", "aluevaraus", "otsikko", text_field="teksti", letter_code_field=field
    )


def features(rows, field="karttamerkinta_teksti"):
    out = []
    for n, (title, value) in enumerate(rows, 1):
        geometry = copy.deepcopy(AREA)
        for point in geometry["coordinates"][0]:
            point[0] += 1000 * n
        attributes = {"otsikko": title, "teksti": f"{title} teksti.", field: value}
        out.append(plan.source_feature(source_layer(field), "alueet", n, attributes, geometry, "3067", False))
    return out


def gather(kb, rows, field="karttamerkinta_teksti"):
    settings = plan.PlanSettings(plan.PlanSource(None, [source_layer(field)]), {})
    data = plan.SourceData(None, features(rows, field), [], "")
    found = plan.combine_copies(kb, settings.source, data)
    again = plan.combine_copies(kb, settings.source, data)
    assert found[3] == again[3]  # reading and converting use the same data
    return plan.group_features(found[0]), found[3]


def test_each_value_is_judged_alone(kb):
    grouping, notes = gather(
        kb,
        [
            ("Asuminen", "AP"),
            ("Asuminen", None),
            ("Asuminen", ""),
            ("Voimalinja", "VOIMALINJAN YHTEYSTARVE"),
            ("Valuma-alue", "Pyhäjärven lähivaluma-alue - Länsi"),
        ],
    )
    assert [(u.heading, u.letter_code) for u in grouping.units] == [
        ("Asuminen", "AP"),  # one group: the objects without a value get the code of the same regulation
        ("Voimalinja", None),
        ("Valuma-alue", None),
    ]
    (note,) = notes
    assert "karttamerkinta_teksti" in note and "kirjaintunnus 1 kohteelle" in note
    assert "2 arvoa ei ole tunnuksia" in note and "VOIMALINJAN YHTEYSTARVE" in note


def test_two_codes_for_the_same_regulation(kb):
    grouping, notes = gather(kb, [("Asuminen", "AP"), ("Asuminen", "AK"), ("Asuminen", None)])
    assert [u.letter_code for u in grouping.units] == ["AP", "AK", None]
    assert any("eri kirjaintunnuksia (AP, AK)" in n for n in notes)


def test_an_empty_field_gives_no_note(kb):
    grouping, notes = gather(kb, [("Asuminen", None), ("Virkistys", "")])
    assert [u.letter_code for u in grouping.units] == [None, None] and notes == []


def test_a_field_of_letter_codes_is_used_as_it_is(kb):
    grouping, notes = gather(kb, [("Asuminen", "Oma tunnus")], field="kirjaintunnus")
    assert grouping.units[0].letter_code == "Oma tunnus" and notes == []


def build(kb, value, decisions=(), versions=()):
    settings = plan.PlanSettings(plan.PlanSource(None, [source_layer()]), {"kaavalaji": "yleiskaava"})
    data = plan.SourceData(None, features([("LOMA-ASUNTOALUE", value)]), [], "")
    return plan.build(kb, settings, data, decisions=list(decisions), versions=list(versions)).project


@pytest.mark.parametrize(("before", "after"), [(None, "RA"), ("RA", None)])
def test_answers_and_versions_follow_the_group_to_its_code(kb, before, after):
    """Taking the field into use in a project that has answers must not lose them."""
    answer = Decision(
        "u001-K5",
        "u001",
        "koodi:vapaaAjanAsumisenAlue",
        kind="K5",
        heading="LOMA-ASUNTOALUE",
        letter_code=before,
    )
    project = build(kb, before, [answer])
    version = log.from_proposal(project.units[0], project.units[0].proposal)
    again = build(kb, after, project.decisions, [version])
    unit = again.units[0]
    assert unit.letter_code == after
    assert unit.proposal.regulations[0].type.value == "vapaaAjanAsumisenAlue"
    assert again.decisions[0].letter_code == after
    assert log.state(unit, log.find([version], unit)) == log.state(
        project.units[0], version_of(project, before)
    )


def version_of(project, code):
    unit = project.units[0]
    return log.from_proposal(unit, unit.proposal)


def test_a_version_of_another_text_does_not_follow(kb):
    project = build(kb, None)
    version = log.from_proposal(project.units[0], project.units[0].proposal)
    version.source_hash = "toinen teksti"
    build(kb, "RA", versions=[version])
    assert version.letter_code is None
