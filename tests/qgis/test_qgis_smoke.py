"""Runs ``qgis_smoke.py`` with QGIS's Python (marker ``qgis``; never in CI).

$env:KMA_QGIS_PYTHON = "C:\\OSGeo4W\\bin\\python-qgis.bat"
.\\.venv\\Scripts\\python -m pytest -m qgis
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("qgis_smoke.py")
PLAN_SCRIPT = Path(__file__).with_name("qgis_plan_smoke.py")
TEMPLATES_SCRIPT = Path(__file__).with_name("qgis_templates_smoke.py")
GEOMETRY_SCRIPT = Path(__file__).with_name("qgis_geometry_smoke.py")


@pytest.mark.qgis
def test_templates_tab_smoke_in_qgis(tmp_path):
    """The tab Kaavakohdepohjat: opens, a library loads and is saved (ADR-0026, 5B)."""
    python = os.environ.get("KMA_QGIS_PYTHON")
    if not python:
        pytest.skip("KMA_QGIS_PYTHON ei ole asetettu (esim. C:\\OSGeo4W\\bin\\python-qgis.bat)")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(
        [python, str(TEMPLATES_SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Pohjien savutesti läpi" in result.stdout
    assert (tmp_path / "tallennus" / "omat_pohjat.yaml").is_file()


@pytest.mark.qgis
def test_dock_smoke_in_qgis():
    python = os.environ.get("KMA_QGIS_PYTHON")
    if not python:
        pytest.skip("KMA_QGIS_PYTHON ei ole asetettu (esim. C:\\OSGeo4W\\bin\\python-qgis.bat)")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(
        [python, str(SCRIPT)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Savutesti läpi" in result.stdout


@pytest.mark.qgis
def test_plan_view_smoke_in_qgis(tmp_path, kb):
    """Plan from the GeoPackage test data in QGIS; the export is checked against the Plan schema."""
    python = os.environ.get("KMA_QGIS_PYTHON")
    if not python:
        pytest.skip("KMA_QGIS_PYTHON ei ole asetettu (esim. C:\\OSGeo4W\\bin\\python-qgis.bat)")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(
        [python, str(PLAN_SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Kaavan savutesti läpi" in result.stdout
    exported = tmp_path / "vienti" / "kaava_3067.ryhti.json"
    assert exported.is_file()

    from kaavamaaraysavustaja.validation.schema import validate_plan

    errors = validate_plan(json.loads(exported.read_text(encoding="utf-8")), kb.load_schema())
    assert not errors, errors


@pytest.mark.qgis
def test_geometry_checks_smoke_in_qgis():
    """The geometry checks R-32-R-35 on the broken plan and the fix (ADR-0025 part 4C-1)."""
    python = os.environ.get("KMA_QGIS_PYTHON")
    if not python:
        pytest.skip("KMA_QGIS_PYTHON ei ole asetettu (esim. C:\\OSGeo4W\\bin\\python-qgis.bat)")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(
        [python, str(GEOMETRY_SCRIPT)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK: geometriatarkistukset" in result.stdout
