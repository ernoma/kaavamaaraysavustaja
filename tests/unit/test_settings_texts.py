"""The texts of the window Asetukset… and the tab Ehdotus (ADR-0034)."""

from types import SimpleNamespace

from kaavamaaraysavustaja.core import workflow


def test_llm_note_only_with_a_model():
    assert workflow.llm_note(workflow.NO_LLM, 2.0) == ""
    assert workflow.llm_note("claude", 2.0) == "Kielimalli: Claude, budjettiraja 2,00 $"
    assert workflow.LLM_CHOICES[0][0] == workflow.NO_LLM


def test_open_questions_in_the_tab_title():
    def questions(*states):
        return [SimpleNamespace(is_open=state) for state in states]

    assert workflow.proposal_tab_text([]) == "Ehdotus"
    assert workflow.proposal_tab_text(questions(False)) == "Ehdotus"
    assert workflow.proposal_tab_text(questions(True, False)) == "Ehdotus (1 avoin)"
    assert workflow.proposal_tab_text(questions(True, True)) == "Ehdotus (2 avointa)"
