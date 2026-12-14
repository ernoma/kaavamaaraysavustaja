"""Smoke test of the geometry checks (ADR-0025 part 4C-1) with QGIS's own Python, without the dock.

Run locally (OSGeo4W, not in CI)::

    C:\\OSGeo4W\\bin\\python-qgis.bat tests\\qgis\\qgis_geometry_smoke.py

or through pytest: ``KMA_QGIS_PYTHON=C:\\OSGeo4W\\bin\\python-qgis.bat pytest -m qgis``.

Reads the deliberately broken plan ``tests/data/rikottu/`` (``tools/make_broken_plan.py``) as
``kma kaava`` does, runs ``linking.geometry.run_checks`` through ``core.geometry.run_check`` and
compares the issues with ``tests/data/rikottu/odotetut.yaml``: every expected error is found,
nothing else is (the 5 mm controls). Then it fixes the self-intersecting sub-area (K-10),
approves the fix and checks again: the validity error is gone, the export uses the fixed
geometry and the source layer is unchanged. Also the test plan of ``kaava_asetukset.yaml`` as a
general plan (21): its only gap is the Selvitysalue (T-26). No network, no API key.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402
from qgis.core import QgsApplication  # noqa: E402
from qgis_smoke import check  # noqa: E402

DATA = ROOT / "tests" / "data"


def load(settings_path: Path, plan_type: str | None = None):
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    settings = plan_log.load_settings(settings_path)
    if plan_type:
        settings.plan["kaavalaji"] = plan_type
    project = plan_log.build(kb, settings, plan_log.read_sources(settings)).project
    return kb, project


def summary(issues) -> list[tuple]:
    return sorted((i.rule_id, i.layer or "", str(i.fid or "")) for i in issues)


def main() -> int:
    from kaavamaaraysavustaja.core import geometry
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.linking import geometry as qgis_geometry

    kb, project = load(DATA / "rikottu" / "kaava_rikottu_asetukset.yaml")
    expected = yaml.safe_load((DATA / "rikottu" / "odotetut.yaml").read_text(encoding="utf-8"))
    result = geometry.run_check(kb, project, qgis_geometry.run_checks)
    for issue in result.issues:
        print(f"  {issue.rule_id} {issue.target}: {issue.message}")
    wanted = sorted((e["saanto"], e.get("taso", ""), str(e.get("fid", ""))) for e in expected["virheet"])
    check(summary(result.issues) == wanted, f"odotetut virheet: {summary(result.issues)} != {wanted}")
    gaps = [i for i in result.issues if i.rule_id == "R-32"]
    check(any("SELVITYSALUE" in i.message for i in gaps), "aukon viesti nimeää selvitysalueen")
    check(
        any("2 kaavakohteena" in note for note in result.notes),
        f"moniosainen jaetaan viennissä: {result.notes}",
    )
    plan = ryhti_plan.plan_json(kb, project)
    check(len(plan["planObjects"]) == len(project.features) + 1, "moniosainen aluevaraus kahtena kohteena")

    # K-10: fix the bow tie, approve, check again
    invalid = next(i for i in result.issues if i.rule_id == "R-35")
    feature = next(f for f in project.features if f.key == invalid.key)
    source = feature.geometry
    fixed = qgis_geometry.fix_geometry(geometry.clean_geometry(source), feature.feature_type)
    proposal = geometry.fix_proposal(
        kb, project, feature.key, fixed, self_intersecting=geometry.is_self_intersection(invalid)
    )
    print(f"  korjaus: {proposal.text}")
    check(proposal.geometry is not None and proposal.parts_after == 2, "rusetti korjautuu kahdeksi osaksi")
    check(proposal.recommended, "korjaus tarjotaan hyväksyttäväksi (tyyppi sama, osia ei katoa)")
    geometry.approve_fixes(project, [proposal])
    again = geometry.run_check(kb, project, qgis_geometry.run_checks)
    check(not [i for i in again.issues if i.rule_id == "R-35"], "korjauksen jälkeen ei kelvollisuusvirhettä")
    check(feature.geometry == source, "lähdegeometria ei muuttunut")
    exported = ryhti_plan.plan_json(kb, project)["planObjects"]
    item = next(o for o in exported if o["planObjectKey"] == feature.key)
    check(
        item["geometry"]["geometry"] == geometry.clean_geometry(proposal.geometry), "vienti käyttää korjausta"
    )

    # The test plan as a general plan: only the Selvitysalue gap (T-26); as a phase plan no gaps
    kb, plan21 = load(DATA / "kaava_asetukset.yaml", "21")
    result21 = geometry.run_check(kb, plan21, qgis_geometry.run_checks)
    for issue in result21.issues:
        print(f"  21: {issue.rule_id} {issue.target}: {issue.message}")
    check([i.rule_id for i in result21.issues] == ["R-32"], "testikaava 21: vain selvitysalueen aukko")
    kb, plan22 = load(DATA / "kaava_asetukset.yaml")
    result22 = geometry.run_check(kb, plan22, qgis_geometry.run_checks)
    check(not result22.issues and not result22.cover_checked, "testikaava 22: ei virheitä, ei peittävyyttä")
    print("OK: geometriatarkistukset")
    return 0


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    try:
        code = main()
    finally:
        app.exitQgis()
    sys.exit(code)
