"""Syke's geometry tolerances (T-26): gaps, overlaps, objects over the boundary, invalid geometry.

Builds the test plan of ``tests/data/kaava_asetukset.yaml`` (as ``kma kaava``), takes its plan
header and regulation groups and sends minimal synthetic plans to Syke's public validation API:
two area reservations (main use) side by side in a 1000 m x 500 m plan boundary in EPSG:3067,
with a gap, an overlap or an object over the boundary of a given width. ``--koko`` sends the
whole test plan instead. The results are recorded in ``knowledge/ryhti/geometria.yaml``.

Usage (development key ``RYHTI_API_KEY``)::

    python tools/syke_toleranssikoe.py [--kaavalaji 21] [--tapaukset rako_] [--ulos work/t26]
    python tools/syke_toleranssikoe.py --koko --kaavalaji 21

Every request and response is saved to ``<ulos>/koe_<tapaus>_<kaavalaji>.json``.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kaavamaaraysavustaja.core import plan as plan_log  # noqa: E402
from kaavamaaraysavustaja.exporters import ryhti_plan  # noqa: E402
from kaavamaaraysavustaja.knowledge.base import KnowledgeBase  # noqa: E402
from kaavamaaraysavustaja.validation.syke_public_api import api_key, validate_plan  # noqa: E402

SETTINGS = ROOT / "tests" / "data" / "kaava_asetukset.yaml"
NS = uuid.UUID("6f1d2a8e-26a0-4c26-9e26-000000000026")
X0, Y0 = 327000.0, 6822000.0  # Tampere, EPSG:3067
W, H = 1000.0, 500.0
MAIN_USE = "paakayttotarkoitus"
UNDERGROUND = "http://uri.suomi.fi/codelist/rytj/RY_MaanalaisuudenLaji/code/02"
WIDTHS = (0.0001, 0.0005, 0.001, 0.002, 0.005, 0.006, 0.007, 0.008, 0.009, 0.01, 0.1)


def test_plan() -> dict[str, Any]:
    kb = KnowledgeBase.load()
    settings = plan_log.load_settings(SETTINGS)
    result = plan_log.build(kb, settings, plan_log.read_sources(settings))
    return ryhti_plan.plan_json(kb, result.project)


def rect(x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    return {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}


def has_main_use(group: dict[str, Any]) -> bool:
    return any(
        MAIN_USE in info["type"]
        for regulation in group["planRegulations"]
        for info in regulation.get("additionalInformations", [])
    )


class Builder:
    def __init__(self, source: dict[str, Any]) -> None:
        groups = source["planRegulationGroups"]
        self.main = [g for g in groups if has_main_use(g)]
        self.a, self.b = self.main[:2]
        lines = {
            o["planObjectKey"] for o in source["planObjects"] if "Line" in o["geometry"]["geometry"]["type"]
        }
        line_key = next(
            r["planRegulationGroupKey"]
            for r in source["planRegulationGroupRelations"]
            if r["planObjectKey"] in lines
        )
        self.line = next(g for g in groups if g["planRegulationGroupKey"] == line_key)
        skip = ("planObjects", "planRegulationGroups", "planRegulationGroupRelations")
        self.head = {k: v for k, v in source.items() if k not in skip}
        self.head["planKey"] = str(uuid.uuid5(NS, "plan"))

    def plan(self, objects: list[tuple[dict, dict]], boundary: dict[str, Any]) -> dict[str, Any]:
        plan = copy.deepcopy(self.head)
        plan["geographicalArea"] = {"srid": "3067", "geometry": boundary}
        plan_objects, relations, used = [], [], {}
        for n, (group, geometry) in enumerate(objects):
            key = str(uuid.uuid5(NS, f"object/{n}"))
            plan_objects.append(
                {
                    "planObjectKey": key,
                    "lifeCycleStatus": self.head["lifeCycleStatus"],
                    "undergroundStatus": UNDERGROUND,
                    "geometry": {"srid": "3067", "geometry": geometry},
                }
            )
            relations.append(
                {"planObjectKey": key, "planRegulationGroupKey": group["planRegulationGroupKey"]}
            )
            used[group["planRegulationGroupKey"]] = group
        plan["planObjects"] = plan_objects
        plan["planRegulationGroups"] = [copy.deepcopy(g) for g in used.values()]
        for number, group in enumerate(plan["planRegulationGroups"], 1):
            group["groupNumber"] = number
        plan["planRegulationGroupRelations"] = relations
        return plan

    def two(self, left_x1: float, right_x0: float, *, height: float = H, extra=()) -> dict[str, Any]:
        objects = [
            (self.a, rect(X0, Y0, left_x1, Y0 + height)),
            (self.b, rect(right_x0, Y0, X0 + W, Y0 + height)),
            *extra,
        ]
        return self.plan(objects, rect(X0, Y0, X0 + W, Y0 + height))


def cases(builder: Builder) -> dict[str, dict[str, Any]]:
    xm = X0 + W / 2
    boundary = rect(X0, Y0, X0 + W, Y0 + H)
    out = {"tasan": builder.two(xm, xm)}
    for d in WIDTHS:
        tag = f"{d * 1000:g}mm"
        out[f"rako_{tag}"] = builder.two(xm - d, xm)
        out[f"paallekkain_{tag}"] = builder.two(xm + d, xm)
        out[f"yli_rajan_{tag}"] = builder.plan(
            [(builder.a, rect(X0, Y0, xm, Y0 + H)), (builder.b, rect(xm, Y0, X0 + W + d, Y0 + H))], boundary
        )
        line = {"type": "LineString", "coordinates": [[X0 + 100, Y0 + 100], [X0 + W + d, Y0 + 100]]}
        out[f"viiva_yli_{tag}"] = builder.two(xm, xm, extra=[(builder.line, line)])
    for d in (1.0, 10.0, 100.0):
        out[f"rako_{d:g}m"] = builder.two(xm - d, xm)
    # a short shared edge (2 m): is the tolerance a width or an area?
    for d in (0.001, 0.01):
        tag = f"{d * 1000:g}mm"
        out[f"lyhyt_rako_{tag}"] = builder.two(xm - d, xm, height=2.0)
        out[f"lyhyt_paallekkain_{tag}"] = builder.two(xm + d, xm, height=2.0)
    out["puolet_puuttuu"] = builder.plan([(builder.a, rect(X0, Y0, xm, Y0 + H))], boundary)
    hole_ring = [[X0 + 100, Y0 + 100], [X0 + 100, Y0 + 110], [X0 + 110, Y0 + 110], [X0 + 110, Y0 + 100]]
    with_hole = {
        "type": "Polygon",
        "coordinates": [rect(X0, Y0, xm, Y0 + H)["coordinates"][0], [*hole_ring, hole_ring[0]]],
    }
    out["reika_10m"] = builder.plan(
        [(builder.a, with_hole), (builder.b, rect(xm, Y0, X0 + W, Y0 + H))], boundary
    )
    bow = {"type": "Polygon", "coordinates": [[[X0, Y0], [xm, Y0 + H], [xm, Y0], [X0, Y0 + H], [X0, Y0]]]}
    out["itseleikkaus"] = builder.plan(
        [(builder.a, bow), (builder.b, rect(xm, Y0, X0 + W, Y0 + H))], boundary
    )
    # a multi-part area reservation with separate parts (K-9; Ryhti req-geom-unity-area?)
    parts = [rect(X0, Y0, X0 + 200, Y0 + H)["coordinates"], rect(X0 + 300, Y0, xm, Y0 + H)["coordinates"]]
    out["moniosainen"] = builder.plan(
        [
            (builder.a, {"type": "MultiPolygon", "coordinates": parts}),
            (builder.b, rect(X0 + 200, Y0, X0 + 300, Y0 + H)),
            (builder.b, rect(xm, Y0, X0 + W, Y0 + H)),
        ],
        boundary,
    )
    s1, s2, s3, s4 = (
        rect(X0, Y0, X0 + 200, Y0 + H),
        rect(X0 + 200, Y0, X0 + 300, Y0 + H),
        rect(X0 + 300, Y0, xm, Y0 + H),
        rect(xm, Y0, X0 + W, Y0 + H),
    )
    multi = {"type": "MultiPolygon", "coordinates": [s1["coordinates"], s3["coordinates"]]}
    out["moniosainen_taytteen_jalkeen"] = builder.plan(
        [(builder.b, s2), (builder.a, multi), (builder.b, s4)], boundary
    )
    # the same four strips in two object orders: erilliset kohteet peräkkäin vs. vuorotellen
    out["jarjestys_erilliset_perakkain"] = builder.plan(
        [(builder.a, s1), (builder.a, s3), (builder.b, s2), (builder.b, s4)], boundary
    )
    out["jarjestys_vierekkaiset_perakkain"] = builder.plan(
        [(builder.a, s1), (builder.b, s2), (builder.a, s3), (builder.b, s4)], boundary
    )
    out["moniosainen_yksi_osa"] = builder.plan(
        [
            (builder.a, {"type": "MultiPolygon", "coordinates": [rect(X0, Y0, xm, Y0 + H)["coordinates"]]}),
            (builder.b, rect(xm, Y0, X0 + W, Y0 + H)),
        ],
        boundary,
    )
    # strips across the plan: how many objects and groups before the cover rule fails?
    for count in (2, 3, 4):
        edges = [X0 + W * k / count for k in range(count + 1)]
        strips = [rect(edges[k], Y0, edges[k + 1], Y0 + H) for k in range(count)]
        out[f"kaistat_{count}_eri_ryhmat"] = builder.plan(
            list(zip(builder.main[:count], strips, strict=True)), boundary
        )
        out[f"kaistat_{count}_kaksi_ryhmaa"] = builder.plan(
            [(builder.a if k % 2 == 0 else builder.b, s) for k, s in enumerate(strips)], boundary
        )
    dup = {
        "type": "Polygon",
        "coordinates": [[[X0, Y0], [xm, Y0], [xm, Y0], [xm, Y0 + H], [X0, Y0 + H], [X0, Y0]]],
    }
    out["toistuva_piste"] = builder.plan(
        [(builder.a, dup), (builder.b, rect(xm, Y0, X0 + W, Y0 + H))], boundary
    )
    return out


def whole_plan_cases(source: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The test plan as such, and with *Selvitysalue* (no main use) moved to a main-use group."""
    fixed = copy.deepcopy(source)
    groups = {g["planRegulationGroupKey"]: g for g in fixed["planRegulationGroups"]}
    main = next(k for k, g in groups.items() if has_main_use(g))
    study = next(k for k, g in groups.items() if g["titleOfPlanRegulation"]["fin"] == "Selvitysalue")
    for relation in fixed["planRegulationGroupRelations"]:
        if relation["planRegulationGroupKey"] == study:
            relation["planRegulationGroupKey"] = main
    fixed["planRegulationGroups"] = [g for k, g in groups.items() if k != study]
    return {"koko": source, "koko_selvitysalue_paakaytto": fixed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--kaavalaji", default="22", help="RY_Kaavalaji-koodiarvo (oletus 22 kuten testikaava)"
    )
    parser.add_argument("--tapaukset", default="", help="vain tapaukset, joiden nimi alkaa tällä")
    parser.add_argument("--koko", action="store_true", help="koko testikaava synteettisten tapausten sijaan")
    parser.add_argument("--ulos", type=Path, default=ROOT / "work" / "t26")
    args = parser.parse_args(argv)
    key = api_key()
    if not key:
        print("Aseta Syken API-avain ympäristömuuttujaan RYHTI_API_KEY.")
        return 2
    args.ulos.mkdir(parents=True, exist_ok=True)
    source = test_plan()
    plans = whole_plan_cases(source) if args.koko else cases(Builder(source))
    for name, plan in plans.items():
        if not name.startswith(args.tapaukset):
            continue
        result = validate_plan(plan, key=key, plan_type=args.kaavalaji, area="837", env="test")
        found = [(f.rule, f.details.get("instance", "")) for f in result.findings]
        (args.ulos / f"koe_{name}_{args.kaavalaji}.json").write_text(
            json.dumps(
                {"kaava": plan, "http": result.status, "vastaus": result.body}, ensure_ascii=False, indent=1
            ),
            encoding="utf-8",
        )
        print(f"{name} (kaavalaji {args.kaavalaji}): HTTP {result.status} {found or ''}", flush=True)
        time.sleep(0.5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
