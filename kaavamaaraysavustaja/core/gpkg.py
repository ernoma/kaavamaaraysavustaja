"""A small GeoPackage reader of the standard library (``sqlite3`` + WKB), ADR-0025.

Reads the feature tables of a GeoPackage for ``kma kaava`` without QGIS: points, lines, polygons
and their multi variants as GeoJSON dictionaries. Z and M values are dropped (Ryhti does not
accept them: ``req-geom-2d-z-value-not-allowed``) and the caller is told. No coordinate
transformation: that is done in QGIS.
"""

from __future__ import annotations

import sqlite3
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WKB_TYPES = {
    1: "Point",
    2: "LineString",
    3: "Polygon",
    4: "MultiPoint",
    5: "MultiLineString",
    6: "MultiPolygon",
}
ENVELOPE_BYTES = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
EWKB_Z, EWKB_M, EWKB_SRID = 0x80000000, 0x40000000, 0x20000000


class GpkgError(ValueError):
    """The file is not a readable GeoPackage, or a geometry is of an unsupported kind."""


@dataclass
class GpkgLayer:
    name: str
    geometry_column: str
    geometry_type: str  # as in gpkg_geometry_columns, e.g. MULTIPOLYGON
    srid: int
    columns: list[str] = field(default_factory=list)  # attribute columns (no fid, no geometry)
    fid_column: str = "fid"


@dataclass
class GpkgFeature:
    fid: int
    attributes: dict[str, Any]
    geometry: dict[str, Any] | None  # GeoJSON; None = empty geometry
    had_z: bool = False  # Z or M values were dropped


# --------------------------------------------------------------------------------------
# WKB


class _Reader:
    def __init__(self, data: bytes, offset: int = 0):
        self.data, self.offset = data, offset
        self.had_z = False

    def take(self, fmt: str) -> tuple:
        size = struct.calcsize(fmt)
        if self.offset + size > len(self.data):
            raise GpkgError("Geometria on katkennut (WKB loppui kesken).")
        values = struct.unpack_from(fmt, self.data, self.offset)
        self.offset += size
        return values

    def geometry(self) -> dict[str, Any]:
        (order,) = self.take("B")
        endian = "<" if order == 1 else ">"
        (code,) = self.take(endian + "I")
        dims = 2
        if code & (EWKB_Z | EWKB_M | EWKB_SRID):  # EWKB (PostGIS)
            dims += bool(code & EWKB_Z) + bool(code & EWKB_M)
            if code & EWKB_SRID:
                self.take(endian + "I")
            code &= 0x0FFFFFFF
        else:  # ISO WKB: 1000 Z, 2000 M, 3000 ZM
            dims += {0: 0, 1: 1, 2: 1, 3: 2}.get(code // 1000, 0)
            code %= 1000
        if dims > 2:
            self.had_z = True
        kind = WKB_TYPES.get(code)
        if kind is None:
            raise GpkgError(
                f"Geometriatyyppiä {code} ei tueta (vain pisteet, viivat, alueet ja niiden multit)."
            )
        point = endian + "d" * dims

        def coords() -> list[float]:
            return list(self.take(point)[:2])

        def sequence() -> list[list[float]]:
            (n,) = self.take(endian + "I")
            return [coords() for _ in range(n)]

        if kind == "Point":
            return {"type": kind, "coordinates": coords()}
        if kind == "LineString":
            return {"type": kind, "coordinates": sequence()}
        if kind == "Polygon":
            (rings,) = self.take(endian + "I")
            return {"type": kind, "coordinates": [sequence() for _ in range(rings)]}
        (n,) = self.take(endian + "I")
        parts = [self.geometry() for _ in range(n)]
        return {"type": kind, "coordinates": [part["coordinates"] for part in parts]}


def parse_wkb(data: bytes) -> tuple[dict[str, Any], bool]:
    """WKB (ISO or EWKB) → (GeoJSON geometry in 2D, Z or M values dropped)."""
    reader = _Reader(data)
    geometry = reader.geometry()
    return geometry, reader.had_z


def parse_gpkg_geometry(blob: bytes) -> tuple[dict[str, Any] | None, int, bool]:
    """A GeoPackage geometry blob → (GeoJSON or None when empty, srs id, Z or M dropped)."""
    if len(blob) < 8 or blob[:2] != b"GP":
        raise GpkgError("Geometria ei ole GeoPackage-muotoinen (tunniste GP puuttuu).")
    flags = blob[3]
    endian = "<" if flags & 1 else ">"
    (srs_id,) = struct.unpack_from(endian + "i", blob, 4)
    envelope = (flags >> 1) & 0b111
    if envelope not in ENVELOPE_BYTES:
        raise GpkgError(f"Tuntematon GeoPackage-geometrian rajausmuoto {envelope}.")
    if flags & 0b10000:  # empty geometry
        return None, srs_id, False
    geometry, had_z = parse_wkb(blob[8 + ENVELOPE_BYTES[envelope] :])
    return geometry, srs_id, had_z


# --------------------------------------------------------------------------------------
# GeoPackage


def _connect(path: Path) -> sqlite3.Connection:
    path = Path(path)
    if not path.exists():
        raise GpkgError(f"Tiedostoa ei löydy: {path}")
    try:
        connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        connection.execute("select 1 from gpkg_contents limit 1")
    except sqlite3.Error as error:
        raise GpkgError(f"{path.name} ei ole GeoPackage: {error}") from error
    return connection


def layers(path: Path) -> list[GpkgLayer]:
    """The feature layers of the file."""
    connection = _connect(path)
    try:
        result = []
        rows = connection.execute(
            "select c.table_name, g.column_name, g.geometry_type_name, g.srs_id "
            "from gpkg_contents c join gpkg_geometry_columns g on g.table_name = c.table_name "
            "where c.data_type = 'features' order by c.table_name"
        ).fetchall()
        for table, column, kind, srid in rows:
            info = connection.execute(f'pragma table_info("{table}")').fetchall()
            fid = next((row[1] for row in info if row[5]), "fid")  # primary key
            columns = [row[1] for row in info if row[1] not in (fid, column)]
            result.append(GpkgLayer(table, column, str(kind).upper(), int(srid), columns, fid))
        return result
    finally:
        connection.close()


def read_features(path: Path, layer: str | None = None) -> tuple[GpkgLayer, list[GpkgFeature]]:
    """All features of ``layer`` (default: the only feature layer of the file), in fid order."""
    found = layers(path)
    if layer is None:
        if len(found) != 1:
            names = ", ".join(item.name for item in found) or "ei tasoja"
            raise GpkgError(f"Tiedostossa {Path(path).name} on useita tasoja; valitse taso ({names}).")
        chosen = found[0]
    else:
        chosen = next((item for item in found if item.name == layer), None)
        if chosen is None:
            raise GpkgError(f"Tasoa {layer} ei ole tiedostossa {Path(path).name}.")
    connection = _connect(path)
    try:
        names = [chosen.fid_column, chosen.geometry_column, *chosen.columns]
        quoted = ", ".join(f'"{name}"' for name in names)
        rows = connection.execute(
            f'select {quoted} from "{chosen.name}" order by "{chosen.fid_column}"'
        ).fetchall()
    finally:
        connection.close()
    features = []
    for fid, blob, *values in rows:
        geometry, had_z = None, False
        if blob is not None:
            geometry, _, had_z = parse_gpkg_geometry(bytes(blob))
        features.append(GpkgFeature(fid, dict(zip(chosen.columns, values, strict=True)), geometry, had_z))
    return chosen, features
