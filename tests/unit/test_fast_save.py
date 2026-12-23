"""*Tallenna ratkaisu* is faster (ADR-0036 part D): the files of the knowledge base are read once,
the read features are used again and the geometry check is kept when nothing in it changed."""

import copy
import os

import pytest
import yaml

from kaavamaaraysavustaja.core import geometry, plan, workflow
from kaavamaaraysavustaja.knowledge.files import read_yaml


@pytest.fixture(scope="module")
def settings(root):
    return plan.load_settings(root / "tests/data/kaava_asetukset.yaml")


@pytest.fixture(scope="module")
def data(settings):
    return plan.read_sources(settings)


@pytest.fixture
def parsed(monkeypatch):
    """The texts parsed as YAML."""
    calls = []
    original = yaml.safe_load
    monkeypatch.setattr(yaml, "safe_load", lambda text: calls.append(1) or original(text))
    return calls


def test_a_file_is_read_again_only_when_it_has_changed(tmp_path, parsed):
    path = tmp_path / "a.yaml"
    path.write_text("a: [1]\n", encoding="utf-8")
    first = read_yaml(path)
    first["a"].append(2)  # a caller's change does not reach the others
    assert read_yaml(path) == {"a": [1]} and len(parsed) == 1
    path.write_text("a: [3]\n", encoding="utf-8")
    os.utime(path, ns=(1, 1))
    assert read_yaml(path) == {"a": [3]} and len(parsed) == 2


def test_a_new_conversion_reads_no_files(kb, settings, data, parsed):
    project = plan.build(kb, copy.deepcopy(settings), data).project
    plan.checks_html(plan.check_lines(kb, project), project=project, kb=kb)
    parsed.clear()
    project = plan.build(kb, copy.deepcopy(settings), data).project
    plan.checks_html(plan.check_lines(kb, project), project=project, kb=kb)
    workflow.glossary(kb)
    assert parsed == []


def test_a_conversion_does_not_change_the_read_features(kb, settings, data):
    before = copy.deepcopy(data)
    first = plan.build(kb, copy.deepcopy(settings), data).project
    assert data == before
    second = plan.build(kb, copy.deepcopy(settings), data).project
    assert [u.proposal for u in first.units] == [u.proposal for u in second.units]
    assert first.features == second.features


def test_the_geometry_check_is_kept_when_nothing_in_it_changed(kb, settings, data):
    calls = []

    def compute(_data):
        calls.append(1)
        return []

    project = plan.build(kb, copy.deepcopy(settings), data).project
    check = geometry.run_check(kb, project, compute)
    check.syke = [object()]  # of an earlier plan: Syke's findings are never kept
    again = plan.build(kb, copy.deepcopy(settings), data).project
    kept = geometry.run_check(kb, again, compute, previous=check)
    assert len(calls) == 1 and kept.digest == check.digest and kept.syke == [] and kept is not check
    moved = copy.deepcopy(again)
    moved.features.pop()
    geometry.run_check(kb, moved, compute, previous=check)
    assert len(calls) == 2


def test_the_status_line_tells_the_duration(kb):
    text = "c-1 TÄYDENTYVÄ KESKUSTA\nAluetta kehitetään.\n"
    project = workflow.rule_based(kb, workflow.ConversionRequest(text=text, legend=True))
    unit = project.units[0]
    q = next(q for q in unit.proposal.questions if q.kind == "K1")
    decision = workflow.decision_for(unit, q, "osa_alue")
    status = workflow.saved_status(kb, unit, q, decision, rerun=True, project=project, seconds=0.31)
    assert status.startswith("Ratkaisu tallennettu (0,3 s): c-1 TÄYDENTYVÄ KESKUSTA")
    assert workflow.saved_status(kb, unit, q, decision, rerun=False).startswith("Ratkaisu tallennettu: ")
