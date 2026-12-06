"""``kma kaava <asetukset.yaml>`` (ADR-0025): the test data from the command line."""

import json

import pytest

from kaavamaaraysavustaja import cli


def test_kma_kaava(root, tmp_path, capsys):
    pytest.importorskip("jsonschema")
    code = cli.main(["kaava", str(root / "tests/data/kaava_asetukset.yaml"), "--ulos", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == cli.EXIT_OK, out
    stem = "Eteläinen_vaiheyleiskaava_2025-2029"
    plan = json.loads((tmp_path / f"{stem}.ryhti.json").read_text(encoding="utf-8"))
    assert len(plan["planObjects"]) == 38
    assert (tmp_path / f"{stem}.kma.json").exists()
    assert (tmp_path / f"{stem}_raportti.md").exists()
    assert "Skeema (Plan): ei virheitä" in out
    assert "QGIS" in out and "3878" in out  # transformation and topology are done in QGIS
    assert "Arho-huomio" in out
    assert "K16" in out  # near-same texts: the question is shown


@pytest.mark.live
def test_kma_kaava_syke(root, tmp_path, capsys):
    """The test plan in Syke's test environment (RYHTI_API_KEY; plan 4A acceptance)."""
    from kaavamaaraysavustaja.validation.syke_public_api import api_key

    if not api_key():
        pytest.skip("RYHTI_API_KEY puuttuu")
    answer = tmp_path / "syke.json"
    code = cli.main(
        [
            "kaava",
            str(root / "tests/data/kaava_asetukset.yaml"),
            "--ulos",
            str(tmp_path),
            "--syke",
            "--tallenna",
            str(answer),
        ]
    )
    out = capsys.readouterr().out
    print(out)
    assert "Syke (test" in out
    assert code == cli.EXIT_OK, out


def test_kma_kaava_missing_file(tmp_path, capsys):
    assert cli.main(["kaava", str(tmp_path / "puuttuu.yaml")]) == cli.EXIT_USAGE
