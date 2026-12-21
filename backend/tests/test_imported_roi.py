"""Imported ROIs (team-supplied shapefiles and GeoJSON): provenance, geometry, availability."""

import json
import zipfile

import pyogrio
import pytest
from shapely.geometry import shape

from app.core.config import BACKEND_DIR, settings
from app.services.wetlands import boundaries as b
from app.services.wetlands import imported as im
from app.services.wetlands.resolver import RoiUnavailable, resolve_analysis_roi

IMPORTED = BACKEND_DIR / "data" / "imported-roi"
ARCHIVES = BACKEND_DIR / "data" / "Ramsar Wetland Shapefiles"
MANIFEST = json.loads((IMPORTED / "manifest.json").read_text(encoding="utf-8"))["imports"]
# Mappings that were uncertain, confirmed by the project team on 2026-10-14.
TEAM_CONFIRMED_6 = {230, 1207, 1208, 1209, 1210, 2078}


@pytest.fixture
def real_imported(monkeypatch):
    monkeypatch.setattr(settings, "IMPORTED_ROI_DIR", IMPORTED)


def test_manifest_records_actual_origin_never_gee():
    assert len(MANIFEST) == 30
    origins = {e["ramsarSiteId"]: e["origin"] for e in MANIFEST}
    assert set(origins.values()) == {
        "rsis_feature",
        "rsis_feature_repaired_by_supplier",
        "rsis_feature_repaired_here",
        "supplied_shapefile",
        "supplied_geojson",
    }
    assert {i for i, o in origins.items() if o == "supplied_geojson"} == {1214}
    # Repaired copies of the invalid published RSIS geometry: documented, not repaired here.
    assert {i for i, o in origins.items() if o == "rsis_feature_repaired_by_supplier"} == {
        2408,
        2413,
    }
    assert {i for i, o in origins.items() if o == "rsis_feature"} == {2464}
    assert {i for i, o in origins.items() if o == "rsis_feature_repaired_here"} == {2548}
    for e in MANIFEST:
        assert "gee" not in e["origin"]
        if e["origin"] in ("supplied_shapefile", "supplied_geojson"):
            assert "not established" in e["originEvidence"] or "not a GEE" in e["originEvidence"]
    mapping = {e["ramsarSiteId"]: e["mapping"] for e in MANIFEST}
    assert not {i for i, m in mapping.items() if m == "manual_uncertain"}
    for e in MANIFEST:
        if e["ramsarSiteId"] in TEAM_CONFIRMED_6:
            assert e["mapping"] == "manual_confirmed"
            assert "Confirmed as the correct polygon" in e["mappingEvidence"]


@pytest.mark.parametrize("entry", MANIFEST, ids=lambda e: e["sourceArchive"])
def test_geometry_is_exactly_as_supplied(entry):
    if entry["origin"] == "supplied_geojson":
        source = ARCHIVES / entry["sourceArchive"]
        supplied = json.loads(source.read_text(encoding="utf-8"))["features"]
        parts = [shape(f["geometry"]) for f in supplied]
    else:
        archive = ARCHIVES / entry["sourceArchive"]
        layer = entry["sourceLayer"]
        assert layer in zipfile.ZipFile(archive).namelist()
        parts = list(pyogrio.read_dataframe(f"/vsizip/{archive.as_posix()}/{layer}").geometry)
    stored = json.loads((IMPORTED / entry["file"]).read_text(encoding="utf-8"))["features"]
    stored_geometry = b.assemble_parts([shape(f["geometry"]) for f in stored])
    if "repair" in entry:
        # Repaired here (make_valid): valid now, same area to within 0.01 ha.
        assert not b.assemble_parts(parts).is_valid and stored_geometry.is_valid
        assert abs(entry["repair"]["areaHaAfter"] - entry["repair"]["areaHaBefore"]) < 0.01
        assert abs(b.geodesic_area_ha(stored_geometry) - entry["repair"]["areaHaAfter"]) < 0.01
        return
    assert b.geometry_sha256(b.assemble_parts(parts)) == b.geometry_sha256(stored_geometry)


def test_team_confirmed_sites_are_used(real_imported):
    for site_id in TEAM_CONFIRMED_6:
        roi = resolve_analysis_roi(site_id)
        assert roi.source == "imported_roi"
        assert roi.mapping == "manual_confirmed"


def test_repaired_rsis_copy_is_used_with_its_provenance(real_imported):
    with pytest.raises(RoiUnavailable) as exc_info:
        resolve_analysis_roi(2408, "provided")
    assert exc_info.value.code == "roi_invalid"
    roi = resolve_analysis_roi(2408)
    assert roi.source == "imported_roi"
    assert roi.source_ids["origin"] == "rsis_feature_repaired_by_supplier"
    assert "repaired by the supplier" in roi.provenance
    # Kazhuveli: invalid as supplied; repaired here at the project team's request.
    kazhuveli = resolve_analysis_roi(2548)
    assert kazhuveli.source == "imported_roi"
    assert kazhuveli.source_ids["origin"] == "rsis_feature_repaired_here"
    assert "repaired by this application" in kazhuveli.provenance


def test_valid_provided_roi_still_takes_precedence(real_imported):
    assert im.lookup_imported(2464).status == "available"
    assert resolve_analysis_roi(2464).source == "provided_roi"
    assert resolve_analysis_roi(2464, "imported").source == "imported_roi"


def test_api_exposes_imported_source(client, real_imported):
    feature = client.get("/api/v1/wetlands/229/roi").json()
    props = feature["properties"]
    assert props["source"] == "imported_roi"
    assert "not a GEE ROI" in props["provenance"]
    assert props["gee_asset_id"] is None
    assert props["source_ids"] == {"source_archive": "chilka.zip", "origin": "supplied_shapefile"}
    # The GEE ROI itself is still not exported.
    assert client.get("/api/v1/wetlands/229/roi?source=gee").status_code == 404

    boundaries = client.get("/api/v1/wetlands/229").json()["boundaries"]
    assert boundaries["water_quality_analysis"] == {
        "status": "available",
        "source": "imported_roi",
        "reason": None,
    }
    assert boundaries["imported_roi"]["origin"] == "supplied_shapefile"
    assert boundaries["gee_roi"]["status"] == "missing_export"

    confirmed = client.get("/api/v1/wetlands/1207/roi")  # Deepor Beel (in the test site list)
    assert confirmed.status_code == 200
    assert confirmed.json()["properties"]["source"] == "imported_roi"


def test_vembanad_geojson_is_used_with_its_provenance(real_imported):
    roi = resolve_analysis_roi(1214)
    assert roi.source == "imported_roi"
    assert roi.mapping == "manual_confirmed"
    assert roi.source_ids == {
        "source_archive": "Vembanad_Lake.geojson",
        "origin": "supplied_geojson",
    }
    assert roi.provenance.startswith(
        "Imported ROI: GeoJSON file supplied by the project team (2026-10-13)"
    )
    # The Kazhuveli GeoJSON has the same geometry as the archive: recorded, not re-imported.
    kazhuveli = next(e for e in MANIFEST if e["ramsarSiteId"] == 2548)
    assert kazhuveli["alsoSuppliedAs"][0]["file"] == "Kazhuveli_Bird_Sanctuary.geojson"
