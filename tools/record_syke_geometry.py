"""Record Syke's answers for the broken test plan (ADR-0025 part 4C-1; development key RYHTI_API_KEY).

Sends the plan of ``tests/data/rikottu/`` (``tools/make_broken_plan.py``) to Syke's test
environment and saves the answers into ``tests/data/syke_geometria/`` (HTTP status and the
answer; no key, no plan: the unit tests make the same plan again):

* ``rikottu_21.json``: as such (a self-intersecting sub-area);
* ``rikottu_korjattu_21.json``: the sub-area fixed with :data:`BOW_TIE_FIX` as an approved fix
  (K-10), so that Syke checks the topology;
* ``rikottu_korjattu_22.json``: the same as a phase plan (22), where Syke does not check the
  cover (T-26).

    python tools/record_syke_geometry.py [--kuiva]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.make_broken_plan import X0, Y0  # noqa: E402

DATA = ROOT / "tests" / "data"
OUT = DATA / "syke_geometria"
# The bow tie of rikottu_osa_alueet/1 as two triangles (what makeValid Structure gives).
BOW_TIE_FIX = {
    "type": "MultiPolygon",
    "coordinates": [
        [[[X0 + 100, Y0 + 100], [X0 + 150, Y0 + 150], [X0 + 100, Y0 + 200], [X0 + 100, Y0 + 100]]],
        [[[X0 + 150, Y0 + 150], [X0 + 200, Y0 + 100], [X0 + 200, Y0 + 200], [X0 + 150, Y0 + 150]]],
    ],
}


def broken_project(plan_type: str = "21", fixed: bool = False):
    """The broken test plan as ``kma kaava`` makes it; ``fixed``: with the approved bow tie fix."""
    from kaavamaaraysavustaja.core import geometry
    from kaavamaaraysavustaja.core import plan as plan_log
    from kaavamaaraysavustaja.knowledge.base import KnowledgeBase

    kb = KnowledgeBase.load()
    settings = plan_log.load_settings(DATA / "rikottu" / "kaava_rikottu_asetukset.yaml")
    settings.plan["kaavalaji"] = plan_type
    project = plan_log.build(kb, settings, plan_log.read_sources(settings)).project
    if fixed:
        feature = next(f for f in project.features if f.layer == "rikottu_osa_alueet" and str(f.fid) == "1")
        proposal = geometry.fix_proposal(kb, project, feature.key, BOW_TIE_FIX, self_intersecting=True)
        geometry.approve_fixes(project, [proposal])
    return kb, project


def main(argv: list[str] | None = None) -> int:
    from kaavamaaraysavustaja.exporters import ryhti_plan
    from kaavamaaraysavustaja.validation.syke_public_api import api_key, validate_plan

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--kuiva", action="store_true", help="tee kaavat, älä lähetä")
    args = parser.parse_args(argv)
    key = api_key()
    if not key and not args.kuiva:
        print("Aseta RYHTI_API_KEY.")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    for name, plan_type, fixed in (
        ("rikottu_21", "21", False),
        ("rikottu_korjattu_21", "21", True),
        ("rikottu_korjattu_22", "22", True),
    ):
        kb, project = broken_project(plan_type, fixed)
        plan = ryhti_plan.plan_json(kb, project)
        if args.kuiva:
            print(f"{name}: kohteita {len(plan['planObjects'])}")
            continue
        result = validate_plan(plan, key=key, plan_type=plan_type, area=project.plan.municipality or "837")
        body = {"http": result.status, "vastaus": result.body}
        (OUT / f"{name}.json").write_text(
            json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        print(f"{name}: HTTP {result.status}, havaintoja {len(result.findings)}")
        for finding in result.findings:
            print(f"  {finding.rule} {finding.instance}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
