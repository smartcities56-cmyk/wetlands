"""Wetland and water-quality endpoints with Copernicus Data Space mocked at the HTTP layer.

The mocked Sentinel Hub responses exist only to exercise request/response
handling; they are never served outside the tests.
"""

import base64
import json
from datetime import date, timedelta

import httpx
import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from shapely.geometry import shape

from app.core.config import Settings
from app.main import app
from app.processing.water_quality import methodology
from app.services.copernicus.client import CopernicusClient, get_copernicus_client
from app.services.copernicus.statistics import add_months
from tests.conftest import ROI_DIR

# A small test polygon at Chilika's RSIS point (lon/lat).
ROI_RING = [
    [85.345, 19.695],
    [85.355, 19.695],
    [85.355, 19.705],
    [85.345, 19.705],
    [85.345, 19.695],
]
TILE = "S2A_MSIL2A_20240310T044701_N0510_R076_T45QTE_20240310T082513.SAFE"
TILE_2025 = "S2B_MSIL2A_20250815T044701_N0511_R076_T45QTE_20250815T082513.SAFE"


@pytest.fixture
def chilika_roi():
    path = ROI_DIR / "chilka.geojson"
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": {"type": "Polygon", "coordinates": [ROI_RING]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    yield path
    path.unlink()


def _geotiff(request_body: dict) -> bytes:
    width = request_body["output"]["width"]
    height = request_body["output"]["height"]
    minx, miny, maxx, maxy = shape(request_body["input"]["bounds"]["geometry"]).bounds
    values = np.full((height, width), 0.3, dtype=np.float32)
    status = np.ones((height, width), dtype=np.float32)
    values[:, width // 2 :] = np.nan
    status[:, width // 2 :] = 2  # cloud-masked half
    with MemoryFile() as memfile:
        with memfile.open(
            driver="GTiff",
            width=width,
            height=height,
            count=2,
            dtype="float32",
            crs="EPSG:3857",
            transform=from_bounds(minx, miny, maxx, maxy, width, height),
        ) as ds:
            ds.write(values, 1)
            ds.write(status, 2)
        return memfile.read()


def _stats_entry(start: date, end: date, mean: float | None) -> dict:
    valid = 3 if mean is not None else 0
    return {
        "interval": {"from": f"{start}T00:00:00Z", "to": f"{end}T00:00:00Z"},
        "outputs": {
            "index": {
                "bands": {
                    "B0": {
                        "stats": {
                            "mean": mean if mean is not None else "NaN",
                            "sampleCount": 4,
                            "noDataCount": 4 - valid,
                        }
                    }
                }
            }
        },
    }


def default_window_value(start: date, days: int) -> float | None:
    """Own 5-day or monthly windows: a value except every third window; wider searches: 0.4."""
    if days != 5 and not 28 <= days <= 31:
        return 0.4
    return None if start.toordinal() % 3 == 0 else 0.25


class FakeSentinelHub:
    def __init__(self, window_value=default_window_value):
        self.requests: dict[str, list[dict]] = {"catalog": [], "process": [], "statistics": []}
        self.window_value = window_value

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "identity.example":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        body = json.loads(request.content)
        kind = request.url.path.strip("/").split("/")[0]
        self.requests[kind].append(body)
        if kind == "catalog":
            footprint = {
                "type": "Polygon",
                "coordinates": [[[85, 19], [86, 19], [86, 20], [85, 20], [85, 19]]],
            }
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "id": TILE,
                            "geometry": footprint,
                            "properties": {
                                "datetime": "2024-03-10T04:55:21Z",
                                "eo:cloud_cover": 0.4,
                            },
                        },
                        {
                            "id": "cloudier",
                            "geometry": footprint,
                            "properties": {
                                "datetime": "2023-01-02T04:55:21Z",
                                "eo:cloud_cover": 7.0,
                            },
                        },
                        {
                            "id": TILE_2025,
                            "geometry": footprint,
                            "properties": {
                                "datetime": "2025-08-15T04:55:21Z",
                                "eo:cloud_cover": 2.0,
                            },
                        },
                    ],
                    "context": {},
                },
            )
        if kind == "process":
            return httpx.Response(
                200, content=_geotiff(body), headers={"Content-Type": "image/tiff"}
            )
        aggregation = body["aggregation"]
        current = date.fromisoformat(aggregation["timeRange"]["from"][:10])
        end = date.fromisoformat(aggregation["timeRange"]["to"][:10])
        step = aggregation["aggregationInterval"]["of"]
        amount = int(step[1:-1])
        entries = []
        while current < end:
            if step.endswith("D"):
                nxt = current + timedelta(days=amount)
            else:
                nxt = add_months(current, amount)
            value = self.window_value(current, (nxt - current).days)
            entries.append(_stats_entry(current, nxt, value))
            current = nxt
        return httpx.Response(200, json={"data": entries, "status": "OK"})


def use_fake(fake: FakeSentinelHub) -> None:
    config = Settings(
        COPERNICUS_CLIENT_ID="id",
        COPERNICUS_CLIENT_SECRET="secret",
        COPERNICUS_TOKEN_URL="https://identity.example/token",
        COPERNICUS_CATALOG_URL="https://sh.example/catalog/v1/search",
        COPERNICUS_PROCESS_URL="https://sh.example/process/v1",
        COPERNICUS_STATISTICS_URL="https://sh.example/statistics/v1",
    )
    app.dependency_overrides[get_copernicus_client] = lambda: CopernicusClient(
        config, transport=httpx.MockTransport(fake), sleep=lambda s: None
    )


@pytest.fixture
def sentinel_hub():
    fake = FakeSentinelHub()
    use_fake(fake)
    yield fake
    app.dependency_overrides.pop(get_copernicus_client, None)


def trace_cache(body):
    return body["traceability"]["result_cache"]["status"]


def test_wetland_list_reports_analysis_geometry_status(client):
    body = client.get("/api/v1/wetlands").json()
    by_id = {w["ramsar_site_id"]: w for w in body}
    assert by_id[229]["analysis_geometry"]["status"] == "missing"
    assert by_id[229]["analysis_geometry"]["gee_asset_id"].endswith("/chilka")
    assert by_id[2534]["analysis_geometry"]["status"] == "no_gee_roi"
    assert by_id[229]["latitude"] == 19.7 and by_id[229]["longitude"] == 85.35


def test_wetland_detail_and_unknown_site(client):
    assert client.get("/api/v1/wetlands/229").json()["name"] == "Chilika Lake"
    assert client.get("/api/v1/wetlands/1").status_code == 404


def test_roi_endpoint(client, chilika_roi):
    missing = client.get("/api/v1/wetlands/2441/roi?source=gee")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "roi_missing"
    feature = client.get("/api/v1/wetlands/229/roi?source=gee").json()
    assert feature["type"] == "Feature"
    assert feature["geometry"]["coordinates"][0][0][:2] in (
        [85.345, 19.695],
        [85.355, 19.695],
        [85.355, 19.705],
        [85.345, 19.705],
    )
    assert feature["properties"]["gee_asset_id"] == "projects/ee-ramsarwetlands5/assets/chilka"


def test_no_analysis_without_roi_polygon(client, sentinel_hub):
    response = client.get("/api/v1/water-quality/229/NDWI/timeseries")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "roi_missing"
    assert sentinel_hub.requests == {"catalog": [], "process": [], "statistics": []}
    # Aghanashini has a provided ROI but no GEE ROI: forcing roi=gee must not fall back.
    assert (
        client.get("/api/v1/water-quality/2534/NDWI/map?roi=gee").json()["detail"]["code"]
        == "roi_no_gee_roi"
    )
    assert sentinel_hub.requests == {"catalog": [], "process": [], "statistics": []}


def test_not_configured_is_explicit(client, chilika_roi):
    response = client.get("/api/v1/water-quality/229/NDCI/map")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "copernicus_not_configured"


def test_indices_endpoint(client):
    indices = client.get("/api/v1/water-quality/indices").json()
    assert [i["key"] for i in indices] == ["NDCI", "NDTI", "NDMI", "NDWI"]
    assert indices[1]["formula"] == "(B04 - B03) / (B04 + B03)"
    assert indices[3]["formula"] == "(B03 - B08) / (B03 + B08)"
    ndci = indices[0]
    assert ndci["menu"] == "NDCI – Chlorophyll (eutrophication)"
    assert [c["range"] for c in ndci["classes"]] == ["≤ 0", "0 – 0.25", "0.25 – 0.5", "> 0.5"]
    assert ndci["classes"][-1]["max"] is None
    assert ndci["legend"][0] == {"label": "High Chlorophyll Content", "color": "#006400"}


def test_parameter_validation(client, chilika_roi):
    assert client.get("/api/v1/water-quality/229/NDVI/map").status_code == 422
    bad_range = client.get("/api/v1/water-quality/229/NDWI/map?start=2024-01-01&end=2024-01-01")
    assert bad_range.status_code == 422


def test_map_end_to_end(client, chilika_roi, sentinel_hub, monkeypatch):
    monkeypatch.setattr(methodology, "today", lambda: date(2026, 10, 30))
    response = client.get("/api/v1/water-quality/229/NDMI/map")
    assert response.status_code == 200, response.text
    body = response.json()

    # GEE composite: INITIAL_DATE .. today (included), every scene below the threshold.
    catalog_request = sentinel_hub.requests["catalog"][0]
    assert catalog_request["datetime"] == "2025-06-01T00:00:00Z/2026-10-31T00:00:00Z"
    data_filter = sentinel_hub.requests["process"][0]["input"]["data"][0]["dataFilter"]
    assert data_filter["timeRange"] == {
        "from": "2025-06-01T00:00:00Z",
        "to": "2026-10-31T00:00:00Z",
    }
    # Of the fake Catalog's three tiles only the 2025-08-15 one is in the period.
    composite = body["composite"]
    assert (composite["start"], composite["end_exclusive"]) == ("2025-06-01", "2026-10-31")
    assert composite["scene_count"] == 1
    assert composite["last_acquired_at"].startswith("2025-08-15")

    image = body["image"]
    assert base64.b64decode(image["data_uri"].split(",", 1)[1])[:4] == b"\x89PNG"
    top_left, _, bottom_right, _ = image["coordinates"]
    assert top_left[0] == pytest.approx(85.345, abs=1e-4)
    assert top_left[1] == pytest.approx(19.705, abs=1e-4)
    assert bottom_right[0] == pytest.approx(85.355, abs=2e-4)
    counts = body["pixel_counts"]
    assert counts["valid"] > 0 and counts["cloud_masked"] > 0
    assert body["value_summary"]["mean"] == pytest.approx(0.3)

    trace = body["traceability"]
    assert trace["reference_collection"] == "COPERNICUS/S2_SR_HARMONIZED"
    assert trace["sentinel_hub_data_type"] == "sentinel-2-l2a"
    assert trace["selected_scene"] is None
    assert trace["index"]["formula"] == "(B08 - B11) / (B08 + B11)"
    assert trace["roi"]["gee_table_index"] == 9
    assert trace["roi"]["mapping_status"] == "manual_confirmed"
    assert "CLD" in trace["cloud_handling"] and "SNW" in trace["cloud_handling"]
    assert {d["code"] for d in trace["processing_differences"]} >= {"X1", "X2", "X4", "X5", "X6"}
    assert trace["spatial"]["resolution_m"] == pytest.approx(10.0)


def test_map_default_end_stops_at_composite_year(client, chilika_roi, sentinel_hub, monkeypatch):
    monkeypatch.setattr(methodology, "today", lambda: date(2027, 3, 1))
    client.get("/api/v1/water-quality/229/NDCI/map")
    assert sentinel_hub.requests["catalog"][0]["datetime"].endswith("/2027-01-01T00:00:00Z")


def test_geotiff_download(client, chilika_roi, sentinel_hub):
    response = client.get("/api/v1/water-quality/229/NDTI/map.tif?start=2023-01-01&end=2024-04-01")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/tiff"
    disposition = response.headers["content-disposition"]
    assert "ramsar229_NDTI_composite_20230101-20240331.tif" in disposition


def test_time_series_end_to_end(client, chilika_roi, sentinel_hub):
    response = client.get(
        "/api/v1/water-quality/229/NDCI/timeseries?start=2024-03-01&end=2024-03-31"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    points = body["points"]
    # ceil(30 / 5) = 6 windows; the 18 lookback windows are anchors only.
    assert [p["window_start"] for p in points] == [
        "2024-03-01",
        "2024-03-06",
        "2024-03-11",
        "2024-03-16",
        "2024-03-21",
        "2024-03-26",
    ]
    assert points[0]["window_end"] == "2024-03-05"
    assert points[0]["mid"].startswith("2024-03-03T12:00:00")
    for p in points:
        empty = date.fromisoformat(p["window_start"]).toordinal() % 3 == 0
        assert (p["source"], p["value"]) == (("wide", 0.4) if empty else ("observed", 0.25))
    # The 2024-03-10 tile falls in the 03-06 window (scene counts ignore cloud cover).
    assert [p["scene_count"] for p in points] == [0, 1, 0, 0, 0, 0]

    statistics_requests = sentinel_hub.requests["statistics"]
    own = statistics_requests[0]["aggregation"]
    assert own["aggregationInterval"] == {"of": "P5D"}
    assert own["timeRange"] == {"from": "2023-12-02T00:00:00Z", "to": "2024-03-31T00:00:00Z"}
    assert own["resx"] == 20  # ~1.2 km2 ROI: never finer than 20 m
    # Every further request is a wider search; nothing was left for the seasonal fill.
    later = {r["aggregation"]["aggregationInterval"]["of"] for r in statistics_requests[1:]}
    assert later == {"P25D"}
    assert len(sentinel_hub.requests["catalog"]) == 1

    summary = body["summary"]
    assert summary["total"] == 6
    assert summary["counts"]["observed"] + summary["counts"]["wide"] == 6
    assert body["status"]["title"] == "Indicative eutrophication risk"
    assert body["window"] == {"key": "5day", "label": "5-Day", "step": 5, "unit": "day"}
    assert trace_cache(body) == "miss"

    trace = body["traceability"]
    assert "SCL classes 0, 1, 3, 8, 9, 10, 11" in trace["cloud_handling"]
    assert trace["cloud_filter"]["property"] == "none"
    assert trace["spatial"]["resolution_m"] == 20.0
    assert trace["spatial"]["request_crs"].endswith("/32645")
    assert trace["date_range"] == {"start": "2024-03-01", "end_exclusive": "2024-03-31"}
    assert {d["code"] for d in trace["processing_differences"]} >= {"X2", "X3"}
    assert "X1" not in {d["code"] for d in trace["processing_differences"]}


def test_time_series_seasonal_fill(client, chilika_roi):
    # From 2024-03-01 no own or wide value; earlier windows and earlier years have values.
    def window_value(start, days):
        if start + timedelta(days=days) > date(2024, 3, 1):
            return None
        return 0.1 if start.year < 2024 else 0.3

    use_fake(FakeSentinelHub(window_value))
    try:
        body = client.get(
            "/api/v1/water-quality/229/NDTI/timeseries?start=2024-02-20&end=2024-03-11"
        ).json()
    finally:
        app.dependency_overrides.pop(get_copernicus_client, None)
    sources = [p["source"] for p in body["points"]]
    assert sources[:2] == ["observed", "observed"]
    # Climatology 0.1 everywhere; the anchor (2024-02-25) shows 0.3 against it: 0.1 + 0.2.
    assert set(sources[2:]) == {"seasonal"}
    assert body["points"][2]["value"] == pytest.approx(0.3)
    assert body["note"] is None


def test_series_window_parameter(client, chilika_roi, sentinel_hub):
    body = client.get(
        "/api/v1/water-quality/229/NDWI/timeseries?start=2024-01-01&end=2024-03-01&window=monthly"
    ).json()
    assert [p["window_start"] for p in body["points"]] == ["2024-01-01", "2024-02-01"]
    aggregation = sentinel_hub.requests["statistics"][0]["aggregation"]
    assert aggregation["aggregationInterval"] == {"of": "P1M"}
    weekly = client.get("/api/v1/water-quality/229/NDWI/timeseries?window=weekly")
    assert weekly.status_code == 422
