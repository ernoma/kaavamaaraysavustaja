"""Make the deliberately broken test plan of the geometry checks (ADR-0025 part 4C).

Writes small GeoPackages (standard library: ``sqlite3`` + WKB, EPSG:3067) into
``tests/data/rikottu/``. The plan is a general plan (21), so Syke checks the cover of the area
reservations. Planted errors (the expected ones are in ``tests/data/rikottu/odotetut.yaml``):

* a gap 2 m wide between area reservations (R-32);
* a gap where the only object is an area reservation layer feature without a main use
  (SELVITYSALUE, R-32, message names it);
* two area reservations overlapping by 0.5 m (R-33);
* an area reservation 1 m over the boundary (R-34), a line 5 m over it and a point outside it;
* a self-intersecting sub-area (R-35);
* a multi-part area reservation (the export splits it into two objects, GH-01).

Controls that must not be reported: a gap 5 mm wide along a whole side of an area reservation
and an overlap 5 mm wide (Syke accepts 9 mm, T-26).

    python tools/make_broken_plan.py [--ulos tests/data/rikottu]
"""

from __future__ import annotations

import argparse
import sqlite3
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
X0, Y0 = 327000.0, 6822000.0
SRID = 3067
WKT_3067 = (
    'PROJCS["ETRS89 / TM35FIN(E,N)",GEOGCS["ETRS89",DATUM["European_Terrestrial_Reference_System_1989",'
    'SPHEROID["GRS 1980",6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
    'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",27],'
    'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",500000],PARAMETER["false_northing",0],'
    'UNIT["metre",1],AUTHORITY["EPSG","3067"]]'
)


def rect(x0: float, y0: float, x1: float, y1: float) -> list[list[tuple[float, float]]]:
    """A rectangle in plan coordinates (metres from the south-west corner of the boundary)."""
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return [[(X0 + x, Y0 + y) for x, y in ring]]


def shift(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return [(X0 + x, Y0 + y) for x, y in points]


# --------------------------------------------------------------------------------------
# WKB and the GeoPackage


def _points(points) -> bytes:
    return struct.pack("<I", len(points)) + b"".join(struct.pack("<dd", x, y) for x, y in points)


def _polygon(rings) -> bytes:
    return struct.pack("<BI", 1, 3) + struct.pack("<I", len(rings)) + b"".join(_points(r) for r in rings)


def wkb(kind: str, parts: list) -> bytes:
    """Multi geometries only (as in the test data): MULTIPOLYGON, MULTILINESTRING, MULTIPOINT."""
    if kind == "MULTIPOLYGON":
        return struct.pack("<BII", 1, 6, len(parts)) + b"".join(_polygon(p) for p in parts)
    if kind == "MULTILINESTRING":
        return struct.pack("<BII", 1, 5, len(parts)) + b"".join(
            struct.pack("<BI", 1, 2) + _points(line) for line in parts
        )
    if kind == "MULTIPOINT":
        return struct.pack("<BII", 1, 4, len(parts)) + b"".join(
            struct.pack("<BIdd", 1, 1, x, y) for x, y in parts
        )
    raise ValueError(kind)


def gpkg_blob(kind: str, parts: list) -> bytes:
    return b"GP" + bytes([0, 1]) + struct.pack("<i", SRID) + wkb(kind, parts)


def write_gpkg(path: Path, table: str, kind: str, columns: list[str], rows: list[tuple[dict, list]]) -> None:
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    try:
        con.execute("PRAGMA application_id = 1196444487")  # 'GPKG'
        con.execute("PRAGMA user_version = 10400")
        con.execute(
            "CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY, "
            "organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL, "
            "description TEXT)"
        )
        con.executemany(
            "INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", None),
                ("Undefined geographic SRS", 0, "NONE", 0, "undefined", None),
                ("ETRS89 / TM35FIN(E,N)", SRID, "EPSG", SRID, WKT_3067, None),
            ],
        )
        con.execute(
            "CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL, "
            "identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME NOT NULL DEFAULT "
            "(strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, "
            "srs_id INTEGER)"
        )
        con.execute(
            "CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL, "
            "geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, m TINYINT NOT NULL, "
            "CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name))"
        )
        xs = [p[0] for _, parts in rows for p in _flatten(parts)]
        ys = [p[1] for _, parts in rows for p in _flatten(parts)]
        con.execute(
            "INSERT INTO gpkg_contents (table_name, data_type, identifier, min_x, min_y, max_x, max_y, srs_id) "
            "VALUES (?, 'features', ?, ?, ?, ?, ?, ?)",
            (table, table, min(xs), min(ys), max(xs), max(ys), SRID),
        )
        con.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, ?, 0, 0)", (table, kind, SRID))
        fields = "".join(f', "{c}" TEXT' for c in columns)
        con.execute(f'CREATE TABLE "{table}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom {kind}{fields})')
        for fid, (attributes, parts) in enumerate(rows, 1):
            values = [attributes.get(c) for c in columns]
            marks = ", ".join("?" for _ in range(len(columns) + 2))
            con.execute(f'INSERT INTO "{table}" VALUES ({marks})', [fid, gpkg_blob(kind, parts), *values])
        con.commit()
    finally:
        con.close()


def _flatten(parts) -> list[tuple[float, float]]:
    if isinstance(parts, tuple):
        return [parts]
    out = []
    for item in parts:
        out += (
            _flatten(item)
            if not (isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], float))
            else [item]
        )
    return out


# --------------------------------------------------------------------------------------
# The plan

FIELDS = ["kaavamaarays_otsikko", "kaavamaarays_teksti"]


def source_texts() -> dict[str, str]:
    """The regulation texts of the test plan by title (``tests/data/kaava_*.gpkg``), so that the
    groups convert as in the test plan (verbal regulation types; Syke then checks the geometry)."""
    from kaavamaaraysavustaja.core import gpkg

    texts: dict[str, str] = {}
    for path in sorted((ROOT / "tests" / "data").glob("kaava_*.gpkg")):
        for item in gpkg.read_features(path)[1]:
            title = " ".join(str(item.attributes.get("kaavamaarays_otsikko") or "").split())
            texts.setdefault(title, item.attributes.get("kaavamaarays_teksti") or "")
    return texts


TEXTS: dict[str, str] = {}


def feature(title: str, parts: list) -> tuple[dict, list]:
    return {"kaavamaarays_otsikko": title, "kaavamaarays_teksti": TEXTS.get(title, "")}, parts


def layers() -> dict[str, tuple[str, list[str], list]]:
    """file stem → (geometry type, fields, features)."""
    living, centre = "ASUMISEN ALUE", "KESKUSTATOIMINTOJEN ALUE"
    return {
        "kaavarajaus": (
            "MULTIPOLYGON",
            ["kaavan_nimi", "kunnan_kaava_nro"],
            [
                (
                    {"kaavan_nimi": "Rikottu testiyleiskaava", "kunnan_kaava_nro": "rikottu01"},
                    [rect(0, 0, 1000, 500)],
                )
            ],
        ),
        "rikottu_aluevaraukset": (
            "MULTIPOLYGON",
            FIELDS,
            [
                # 1: 1 m over the boundary on the west (R-34); a 5 mm gap to 2 and 3 (control)
                feature(living, [rect(-1, 0, 399.995, 500)]),
                # 2 and 3 overlap by 0.5 m (R-33)
                feature(centre, [rect(400, 0, 700, 250)]),
                feature(centre, [rect(400, 249.5, 700, 500)]),
                # 4: a 2 m gap to 2 (R-32)
                feature(living, [rect(702, 0, 1000, 200)]),
                # 5: two parts (GH-01: the export splits it); part 1 overlaps 4 by 5 mm (control)
                feature(living, [rect(700, 199.995, 1000, 300), rect(700, 400, 1000, 500)]),
                # 6: no main use: the area between the parts of 5 is a gap (R-32)
                feature("SELVITYSALUE", [rect(700, 300, 1000, 400)]),
            ],
        ),
        "rikottu_osa_alueet": (
            "MULTIPOLYGON",
            FIELDS,
            [
                # 1: self-intersecting (a bow tie, R-35)
                feature(
                    "TÄYDENTYVÄ KESKUSTA",
                    [[shift([(100, 100), (200, 200), (200, 100), (100, 200), (100, 100)])]],
                ),
                feature("UUDISTUVA KESKUSTA", [rect(450, 300, 650, 450)]),
            ],
        ),
        "rikottu_viivat": (
            "MULTILINESTRING",
            FIELDS,
            [
                # 1: 5 m over the boundary on the east (R-34)
                feature("PYÖRÄLIIKENTEEN ALUEELLINEN PÄÄREITISTÖ", [shift([(500, 120), (1005, 120)])]),
                feature("LIIKENTEEN YHTEYSTARVE", [shift([(100, 50), (300, 50)])]),
            ],
        ),
        "rikottu_pisteet": (
            "MULTIPOINT",
            FIELDS,
            [
                # 1: outside the boundary (R-34)
                feature("ALUEKESKUS", [(X0 + 500, Y0 + 510)]),
                feature("VAIHTOPYSÄKKI", [(X0 + 300, Y0 + 300)]),
            ],
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--ulos", type=Path, default=ROOT / "tests" / "data" / "rikottu")
    args = parser.parse_args(argv)
    args.ulos.mkdir(parents=True, exist_ok=True)
    TEXTS.update(source_texts())
    for stem, (kind, columns, rows) in layers().items():
        write_gpkg(args.ulos / f"{stem}.gpkg", stem, kind, columns, rows)
        print(f"{stem}.gpkg: {len(rows)} kohdetta ({kind})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
