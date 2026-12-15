"""Make the SYNTHETIC multi-theme test data (ADR-0028, suunnitelma_teemoittainen_lahtoaineisto.md
luku 9, K-12) from the test plan of ``tests/data``.

Three invented themes, each a GeoPackage of its own with a boundary and layers whose names tell
their role (P-3). The features are those of the test plan (EPSG:3878), copied as such:

* **Kaupunkirakenne** (the main theme): all area reservations, sub-areas 1–6 and a line;
* **Viherverkko**: copies of three area reservations, a sub-area shared with the main theme
  (*kaupunkivihreän kehittämisalue*), an own sub-area and a line shared with Liikennejärjestelmä;
  the layer name *viherverkko_täydentävät_aluekohteet* has ä (match.fold, P-3);
* **Liikennejärjestelmä**: copies of two area reservations, own sub-areas, lines (one shared) and
  all points.

Every theme has a boundary (the test plan's) with a synthetic general regulation text in the
field *yleismaaraykset* (2.1) and the field ``testiaineiston_lahde`` saying the data is synthetic.
Theme names and texts are invented, not Tampere's.

``tests/data/teemat/rikottu/`` has the same data with planted problems (luku 9): in Viherverkko a
copy with another text (K-4, R-37), a copy 3 mm off (merged) and a copy 2 cm off (not merged:
K-3); the boundary of Liikennejärjestelmä 5 cm off (K-6).

    python tools/make_theme_test_data.py [--ulos tests/data/teemat]
"""

from __future__ import annotations

import argparse
import sqlite3
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kaavamaaraysavustaja.core import gpkg  # noqa: E402

DATA = ROOT / "tests" / "data"
SOURCE = (
    "Synteettinen testiaineisto (tekoäly 15.12.2026): teemat, niiden tasot ja yleismääräykset on tehty "
    "Kaavamääräysavustajan testikaavasta; ne eivät ole minkään kaavan todellisia teemoja tai määräyksiä."
)
PLAN_NAME = "Teemojen testikaava (synteettinen vaiheyleiskaava)"
PLAN_NUMBER = "TEEMAT-1"
FEATURE_FIELDS = ["kaavamaarays_otsikko", "kaavamaarays_teksti", "testiaineiston_lahde"]
BOUNDARY_FIELDS = ["kaavan_nimi", "kunnan_kaava_nro", "yleismaaraykset", "testiaineiston_lahde"]

# Theme: name, file stem, boundary table, national planning themes (kaavoitusteema), general
# regulation text and layers (table, source file, fids of the source).
THEMES: list[dict[str, Any]] = [
    {
        "nimi": "Kaupunkirakenne",
        "tiedosto": "kaupunkirakenne",
        "rajaus": "kaupunkirakenne_kaavarajaus",
        "kansalliset": ["01", "02"],
        "yleismaaraykset": (
            "Asemakaavoituksessa on otettava huomioon yhdyskuntarakenteen eheytyminen ja olemassa olevan "
            "infrastruktuurin hyödyntäminen.\n\n"
            "Täydennysrakentaminen on sovitettava ympäröivään kaupunkikuvaan."
        ),
        "tasot": [
            ("kaupunkirakenne_aluevaraukset", "kaava_aluevaraukset", list(range(1, 16))),
            ("kaupunkirakenne_taydentavat_aluekohteet", "kaava_taydentavat_aluekohteet", [1, 2, 3, 4, 5, 6]),
            ("kaupunkirakenne_viivakohteet", "kaava_viivakohteet", [3]),
        ],
    },
    {
        "nimi": "Viherverkko",
        "tiedosto": "viherverkko",
        "rajaus": "viherverkko_kaavarajaus",
        "kansalliset": ["17", "18"],
        "yleismaaraykset": (
            "Viher- ja virkistysyhteydet on turvattava yhtenäisinä asemakaavoituksessa.\n\n"
            "Luonnon monimuotoisuuden kannalta arvokkaat alueet on otettava huomioon maankäytön suunnittelussa."
        ),
        "tasot": [
            ("viherverkko_aluevaraukset", "kaava_aluevaraukset", [8, 12, 13]),
            ("viherverkko_täydentävät_aluekohteet", "kaava_taydentavat_aluekohteet", [4, 7]),
            ("viherverkko_viivakohteet", "kaava_viivakohteet", [4]),
        ],
    },
    {
        "nimi": "Liikennejärjestelmä",
        "tiedosto": "liikennejarjestelma",
        "rajaus": "liikenne_kaavarajaus",
        "kansalliset": ["12"],
        "yleismaaraykset": (
            "Liikennejärjestelmän suunnittelussa on edistettävä kestäviä kulkutapoja.\n\n"
            "Joukkoliikenteen solmukohtien ympäristöt on suunniteltava tehokkaasti."
        ),
        "tasot": [
            ("liikenne_aluevaraukset", "kaava_aluevaraukset", [4, 14]),
            ("liikenne_taydentavat_aluekohteet", "kaava_taydentavat_aluekohteet", [8, 9]),
            ("liikenne_viivakohteet", "kaava_viivakohteet", [1, 2, 4, 5, 6]),
            ("liikenne_pistekohteet", "kaava_pistekohteet", list(range(1, 9))),
        ],
    },
]
# The planted problems of the broken data (table, source fid) → what is done.
BROKEN = {
    ("viherverkko_aluevaraukset", 8): ("teksti", " Kopiossa on lisätty lause (rikottu testitapaus K-4)."),
    ("viherverkko_aluevaraukset", 12): ("siirto", 0.003),
    ("viherverkko_aluevaraukset", 13): ("siirto", 0.02),
}
BROKEN_BOUNDARY = {"Liikennejärjestelmä": 0.05}
SETTINGS_TAIL = DATA / "kaava_asetukset.yaml"


# --------------------------------------------------------------------------------------
# WKB and the GeoPackage (standard library)


def _points(points) -> bytes:
    return struct.pack("<I", len(points)) + b"".join(struct.pack("<dd", p[0], p[1]) for p in points)


def wkb(geometry: dict[str, Any]) -> bytes:
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "MultiPolygon":
        return struct.pack("<BII", 1, 6, len(coords)) + b"".join(
            struct.pack("<BI", 1, 3) + struct.pack("<I", len(polygon)) + b"".join(_points(r) for r in polygon)
            for polygon in coords
        )
    if kind == "MultiLineString":
        return struct.pack("<BII", 1, 5, len(coords)) + b"".join(
            struct.pack("<BI", 1, 2) + _points(line) for line in coords
        )
    if kind == "MultiPoint":
        return struct.pack("<BII", 1, 4, len(coords)) + b"".join(
            struct.pack("<BIdd", 1, 1, p[0], p[1]) for p in coords
        )
    raise ValueError(kind)


def _flat(coords) -> list:
    if coords and isinstance(coords[0], (int, float)):
        return [coords]
    return [p for item in coords for p in _flat(item)]


def shifted(geometry: dict[str, Any], dx: float) -> dict[str, Any]:
    def move(coords):
        if coords and isinstance(coords[0], (int, float)):
            return [coords[0] + dx, coords[1], *coords[2:]]
        return [move(c) for c in coords]

    return {"type": geometry["type"], "coordinates": move(geometry["coordinates"])}


def srs_row(srid: int) -> tuple:
    with sqlite3.connect(DATA / "kaava_aluevaraukset.gpkg") as con:
        return con.execute(
            "SELECT srs_name, srs_id, organization, organization_coordsys_id, definition, description "
            "FROM gpkg_spatial_ref_sys WHERE srs_id = ?",
            (srid,),
        ).fetchone()


def write_gpkg(
    path: Path, srid: int, tables: list[tuple[str, str, list[str], list[tuple[dict, dict]]]]
) -> None:
    """``tables``: (name, geometry type, columns, rows of (attributes, GeoJSON))."""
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
                srs_row(srid),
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
        for table, kind, columns, rows in tables:
            points = [p for _, geometry in rows for p in _flat(geometry["coordinates"])]
            con.execute(
                "INSERT INTO gpkg_contents (table_name, data_type, identifier, last_change, min_x, min_y, max_x, "
                "max_y, srs_id) VALUES (?, 'features', ?, '2026-12-15T00:00:00.000Z', ?, ?, ?, ?, ?)",
                (
                    table,
                    table,
                    min(p[0] for p in points),
                    min(p[1] for p in points),
                    max(p[0] for p in points),
                    max(p[1] for p in points),
                    srid,
                ),
            )
            con.execute(
                "INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, ?, 0, 0)", (table, kind, srid)
            )
            fields = "".join(f', "{c}" TEXT' for c in columns)
            con.execute(
                f'CREATE TABLE "{table}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom {kind}{fields})'
            )
            for fid, (attributes, geometry) in enumerate(rows, 1):
                blob = b"GP" + bytes([0, 1]) + struct.pack("<i", srid) + wkb(geometry)
                marks = ", ".join("?" for _ in range(len(columns) + 2))
                con.execute(
                    f'INSERT INTO "{table}" VALUES ({marks})',
                    [fid, blob, *(attributes.get(c) for c in columns)],
                )
        con.commit()
    finally:
        con.close()


# --------------------------------------------------------------------------------------
# The data


def source_rows(stem: str) -> tuple[str, int, dict[int, tuple[dict, dict]]]:
    layer, rows = gpkg.read_features(DATA / f"{stem}.gpkg")
    return layer.geometry_type, layer.srid, {int(r.fid): (r.attributes, r.geometry) for r in rows}


def make(out: Path, *, broken: bool) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    _, srid, boundary_rows = source_rows("kaavarajaus")
    boundary_geometry = next(iter(boundary_rows.values()))[1]
    written = []
    for theme in THEMES:
        tables = []
        geometry = boundary_geometry
        if broken and theme["nimi"] in BROKEN_BOUNDARY:
            geometry = shifted(geometry, BROKEN_BOUNDARY[theme["nimi"]])
        boundary = {
            "kaavan_nimi": PLAN_NAME,
            "kunnan_kaava_nro": PLAN_NUMBER,
            "yleismaaraykset": theme["yleismaaraykset"],
            "testiaineiston_lahde": SOURCE,
        }
        tables.append((theme["rajaus"], "MULTIPOLYGON", BOUNDARY_FIELDS, [(boundary, geometry)]))
        for table, stem, fids in theme["tasot"]:
            kind, layer_srid, rows = source_rows(stem)
            assert layer_srid == srid
            items = []
            for fid in fids:
                attributes, feature_geometry = rows[fid]
                attributes = {k: attributes.get(k) for k in FEATURE_FIELDS[:2]}
                attributes["testiaineiston_lahde"] = SOURCE
                change = BROKEN.get((table, fid)) if broken else None
                if change and change[0] == "teksti":
                    attributes["kaavamaarays_teksti"] = (attributes["kaavamaarays_teksti"] or "") + change[1]
                elif change and change[0] == "siirto":
                    feature_geometry = shifted(feature_geometry, change[1])
                items.append((attributes, feature_geometry))
            tables.append((table, kind, FEATURE_FIELDS, items))
        path = out / f"{theme['tiedosto']}.gpkg"
        write_gpkg(path, srid, tables)
        written.append(path)
    settings = out / ("teemat_rikottu_asetukset.yaml" if broken else "teemat_asetukset.yaml")
    settings.write_text(settings_text(broken), encoding="utf-8")
    written.append(settings)
    return written


def settings_text(broken: bool) -> str:
    """The settings (version 2): the themes with their layers; the roles come from the layer names.
    The decisions and letter codes are those of the test plan (kaava_asetukset.yaml)."""
    lines = [
        "# SYNTEETTINEN monen teeman testiaineisto (ADR-0028, K-12); tools/make_theme_test_data.py tekee.",
        "# Teemat, tasot ja yleismääräykset on tehty testikaavasta: ne eivät ole minkään kaavan todellisia.",
    ]
    if broken:
        lines.append(
            "# Rikotut tapaukset (luku 9): Viherverkon kopio eri tekstillä (K-4, R-37), kopio 3 mm (yhdistyy) ja "
            "2 cm (ei yhdisty, K-3) sivussa; Liikennejärjestelmän rajaus 5 cm sivussa (K-6)."
        )
    lines += [
        "versio: 2",
        "kentat:",
        "  otsikkokentta: kaavamaarays_otsikko",
        "  tekstikentta: kaavamaarays_teksti",
        "teemat:",
    ]
    for theme in THEMES:
        boundary = theme["rajaus"]
        lines += [
            f"  - nimi: {theme['nimi']}",
            "    kansalliset_teemat: [" + ", ".join(f'"{c}"' for c in theme["kansalliset"]) + "]",
            "    tasot:",
            f"      - {{ tiedosto: {theme['tiedosto']}.gpkg, taso: {boundary}, nimikentta: kaavan_nimi, "
            "numerokentta: kunnan_kaava_nro, yleismaaraystekstikentta: yleismaaraykset }",
        ]
        lines += [
            f"      - {{ tiedosto: {theme['tiedosto']}.gpkg, taso: {table} }}"
            for table, _, _ in theme["tasot"]
        ]
    lines += ["kaava:", "  kaavalaji: vaiheyleiskaava", "  mittakaava: 8000", ""]
    tail = SETTINGS_TAIL.read_text(encoding="utf-8")
    start = tail.index("# Tekoälyn testivalinnat")
    return "\n".join(lines) + tail[start:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--ulos", type=Path, default=DATA / "teemat")
    args = parser.parse_args(argv)
    for path in [*make(args.ulos, broken=False), *make(args.ulos / "rikottu", broken=True)]:
        print(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
