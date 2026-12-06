"""GeoPackage and WKB reader of the standard library (ADR-0025, plan chapter 5)."""

import struct

import pytest

from kaavamaaraysavustaja.core import gpkg

DATA = "tests/data"


def _wkb_point(x, y, *, order="<", z=None):
    code = 1 if z is None else 1001
    body = struct.pack(order + "dd", x, y) if z is None else struct.pack(order + "ddd", x, y, z)
    return struct.pack(order + "BI", 1 if order == "<" else 0, code) + body


def _gpkg_blob(wkb: bytes, srs_id=3067, envelope=0):
    flags = 1 | (envelope << 1)
    header = b"GP" + bytes([0, flags]) + struct.pack("<i", srs_id)
    return header + (b"\0" * (32 if envelope == 1 else 0)) + wkb


def test_layers_of_test_data(root):
    (layer,) = gpkg.layers(root / DATA / "kaava_aluevaraukset.gpkg")
    assert layer.name == "kaava_aluevaraukset"
    assert layer.geometry_type == "MULTIPOLYGON"
    assert layer.srid == 3878
    assert {"kaavamaarays_otsikko", "kaavamaarays_teksti"} <= set(layer.columns)
    assert layer.fid_column == "fid"


@pytest.mark.parametrize(
    ("name", "count", "kind"),
    [
        ("kaavarajaus", 1, "MultiPolygon"),
        ("kaava_aluevaraukset", 15, "MultiPolygon"),
        ("kaava_taydentavat_aluekohteet", 9, "MultiPolygon"),
        ("kaava_viivakohteet", 6, "MultiLineString"),
        ("kaava_pistekohteet", 8, "MultiPoint"),
    ],
)
def test_read_features(root, name, count, kind):
    layer, features = gpkg.read_features(root / DATA / f"{name}.gpkg")
    assert layer.name == name
    assert len(features) == count
    for feature in features:
        assert feature.geometry["type"] == kind
        assert feature.geometry["coordinates"]
        assert not feature.had_z
    if kind == "MultiPolygon":
        ring = features[0].geometry["coordinates"][0][0]
        assert ring[0] == ring[-1] and len(ring) >= 4


def test_attributes_and_fid(root):
    _, features = gpkg.read_features(root / DATA / "kaava_aluevaraukset.gpkg")
    by_fid = {f.fid: f for f in features}
    assert by_fid[3].attributes["kaavamaarays_otsikko"].startswith("KESKUSTATOIMINTOJEN JA VIRKISTYKSEN")
    assert by_fid[11].attributes["kaavamaarays_teksti"] is None
    assert "geometry" not in by_fid[3].attributes


def test_unknown_layer(root):
    with pytest.raises(gpkg.GpkgError, match="ei ole"):
        gpkg.read_features(root / DATA / "kaavarajaus.gpkg", "puuttuva")


def test_wkb_point_little_and_big_endian():
    assert gpkg.parse_wkb(_wkb_point(1.5, 2.5)) == ({"type": "Point", "coordinates": [1.5, 2.5]}, False)
    assert gpkg.parse_wkb(_wkb_point(1.5, 2.5, order=">"))[0]["coordinates"] == [1.5, 2.5]


def test_wkb_z_is_dropped_and_reported():
    geometry, had_z = gpkg.parse_wkb(_wkb_point(1.0, 2.0, z=99.0))
    assert geometry == {"type": "Point", "coordinates": [1.0, 2.0]}
    assert had_z


def test_wkb_polygon_and_multi():
    ring = [(0, 0), (10, 0), (10, 10), (0, 0)]
    polygon = struct.pack("<BII", 1, 3, 1) + struct.pack("<I", len(ring))
    polygon += b"".join(struct.pack("<dd", *p) for p in ring)
    multi = struct.pack("<BII", 1, 6, 2) + polygon + polygon
    geometry, _ = gpkg.parse_wkb(multi)
    assert geometry["type"] == "MultiPolygon"
    assert geometry["coordinates"][1][0][2] == [10.0, 10.0]
    line = struct.pack("<BII", 1, 2, 2) + struct.pack("<dddd", 0, 0, 5, 5)
    assert gpkg.parse_wkb(line)[0] == {"type": "LineString", "coordinates": [[0.0, 0.0], [5.0, 5.0]]}


def test_gpkg_blob_with_envelope():
    geometry, srs_id, had_z = gpkg.parse_gpkg_geometry(_gpkg_blob(_wkb_point(3, 4), envelope=1))
    assert geometry == {"type": "Point", "coordinates": [3.0, 4.0]}
    assert srs_id == 3067 and not had_z


def test_gpkg_blob_errors():
    with pytest.raises(gpkg.GpkgError):
        gpkg.parse_gpkg_geometry(b"XX" + b"\0" * 10)
    with pytest.raises(gpkg.GpkgError, match="Geometriatyyppi"):
        gpkg.parse_wkb(struct.pack("<BI", 1, 7))
