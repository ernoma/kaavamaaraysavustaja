"""Add synthetic general regulations to the boundary of the test plan (tests/data/kaavarajaus.gpkg).

Yleismääräykset paikkatietoaineistosta, K-8 (15.12.2026): the test plan's boundary gets the
fields ``yleismaaraykset_otsikko`` and ``yleismaaraykset_teksti`` with a SYNTHETIC text written by
the AI assistant (not the plan's real general regulations) and ``testiaineiston_lahde`` saying so.
Replace the text with the real one when it is available (K-8 c). Running again overwrites the
values. Usage: ``python tools/add_test_general_regulations.py [gpkg]``.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "tests" / "data" / "kaavarajaus.gpkg"

TITLE = "YLEISMÄÄRÄYKSET"
TEXT = (
    "Kaava-alueen suunnittelussa ja rakentamisessa on otettava huomioon hulevesien hallinta siten, että "
    "hulevedet viivytetään ja imeytetään mahdollisuuksien mukaan syntypaikallaan.\n"
    "\n"
    "Asemakaavoituksessa on turvattava riittävät ja yhtenäiset viher- ja virkistysyhteydet.\n"
    "\n"
    "Melulle altistuvilla alueilla on asemakaavoituksen yhteydessä selvitettävä melutaso ja tarvittavat "
    "meluntorjuntatoimet."
)
SOURCE = (
    "Yleismääräykset ovat synteettinen testiteksti (tekoäly 15.12.2026), eivät kaavan todellisia määräyksiä."
)
COLUMNS = {
    "yleismaaraykset_otsikko": TITLE,
    "yleismaaraykset_teksti": TEXT,
    "testiaineiston_lahde": SOURCE,
}


def _points(coordinates):
    if coordinates and isinstance(coordinates[0], (int, float)):
        yield coordinates
        return
    for item in coordinates or []:
        yield from _points(item)


def _spatial_functions(connection: sqlite3.Connection) -> None:
    """The functions the GeoPackage R-tree triggers call (an update of any column runs them)."""
    sys.path.insert(0, str(ROOT))
    from kaavamaaraysavustaja.core.gpkg import parse_gpkg_geometry

    def extent(blob, axis, pick):
        if blob is None:
            return None
        geometry = parse_gpkg_geometry(blob)[0]
        values = [p[axis] for p in _points((geometry or {}).get("coordinates"))]
        return pick(values) if values else None

    connection.create_function("ST_IsEmpty", 1, lambda b: int(extent(b, 0, min) is None))
    connection.create_function("ST_MinX", 1, lambda b: extent(b, 0, min))
    connection.create_function("ST_MaxX", 1, lambda b: extent(b, 0, max))
    connection.create_function("ST_MinY", 1, lambda b: extent(b, 1, min))
    connection.create_function("ST_MaxY", 1, lambda b: extent(b, 1, max))


def main(path: Path) -> None:
    connection = sqlite3.connect(path)
    _spatial_functions(connection)
    try:
        (table,) = connection.execute(
            "SELECT table_name FROM gpkg_contents WHERE data_type = 'features'"
        ).fetchone()
        existing = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
        for name, value in COLUMNS.items():
            if name not in existing:
                connection.execute(f'ALTER TABLE "{table}" ADD COLUMN "{name}" TEXT')
            connection.execute(f'UPDATE "{table}" SET "{name}" = ?', (value,))
        connection.commit()
    finally:
        connection.close()
    print(f"{path}: {', '.join(COLUMNS)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
