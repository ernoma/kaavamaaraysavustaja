"""The texts of the window Asetukset… (ADR-0034) and the panel Teemaprojekti (ADR-0036)."""

from kaavamaaraysavustaja.core import panels, workflow


def test_llm_note_only_with_a_model():
    assert workflow.llm_note(workflow.NO_LLM, 2.0) == ""
    assert workflow.llm_note("claude", 2.0) == "Kielimalli: Claude, budjettiraja 2,00 $"
    assert workflow.LLM_CHOICES[0][0] == workflow.NO_LLM


def test_title_of_the_top_part_of_the_theme_project():
    title = panels.top_title("luontokaava_teema.kma.json", True, "ei luovutettu")
    assert title == "Teemaprojekti · luontokaava_teema.kma.json ● tallentamaton · ei luovutettu"
    assert panels.top_title("ei tallennettu", False, "luovutettu 1.1.2027").endswith(
        "tallennettu · luovutettu 1.1.2027"
    )
    assert "· luontokaava_teema ●" in panels.top_title(
        "luontokaava_teema.kma.json", True, "ei luovutettu", lambda t: len(t) <= 66
    )
    for room in (60, 57):
        short = panels.top_title(
            "luontokaava_teema.kma.json", True, "ei luovutettu", lambda t, n=room: len(t) <= n
        )
        assert "…" in short and short.endswith("● tallentamaton · ei luovutettu") and len(short) <= room
