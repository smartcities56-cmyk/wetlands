"""Process API: the GEE map composite of an index, clipped to the ROI.

GEE buildIndexComposite: every Sentinel-2 image in [start, end_exclusive) with
CLOUDY_PIXEL_PERCENTAGE below the threshold, cloud/shadow/snow masked per
pixel, then mosaicked oldest first so each pixel shows its most recent valid
observation. Here: the same period and rules with ORBIT mosaicking, samples
newest first, and the evalscript keeps the first valid one. Sentinel Hub
mosaics the tiles of one orbit pass (difference X2).
"""

import math
from dataclasses import dataclass
from datetime import date
from typing import Any

from shapely import Geometry
from shapely.geometry import mapping

from app.processing.water_quality.indices import IndexDefinition
from app.processing.water_quality.methodology import (
    HARMONIZE_VALUES,
    MAP_MAX_SIDE_PX,
    MAP_TARGET_RESOLUTION_M,
    SENTINEL_HUB_DATA_TYPE,
)
from app.services.copernicus.catalog import day_start, iso_z
from app.services.copernicus.client import CopernicusClient
from app.services.copernicus.errors import CopernicusInvalidResponse
from app.services.copernicus.evalscripts import map_evalscript
from app.services.copernicus.geometry import (
    WEB_MERCATOR_EPSG,
    epsg_uri,
    mercator_scale,
    reproject,
)


@dataclass(frozen=True)
class RasterGrid:
    width: int
    height: int
    # Ground resolution actually delivered (metres); coarser than the target
    # only when the ROI would exceed MAP_MAX_SIDE_PX.
    ground_resolution_m: float


def raster_grid(roi_lonlat: Geometry) -> RasterGrid:
    roi_3857 = reproject(roi_lonlat, 4326, WEB_MERCATOR_EPSG)
    minx, miny, maxx, maxy = roi_3857.bounds
    scale = mercator_scale(roi_lonlat.centroid.y)
    resolution = MAP_TARGET_RESOLUTION_M * scale  # Web Mercator units per pixel
    longest = max(maxx - minx, maxy - miny)
    if longest / resolution > MAP_MAX_SIDE_PX:
        resolution = longest / MAP_MAX_SIDE_PX
    width = max(1, math.ceil((maxx - minx) / resolution))
    height = max(1, math.ceil((maxy - miny) / resolution))
    return RasterGrid(width, height, round(resolution / scale, 2))


def build_map_request(
    index: IndexDefinition,
    roi_lonlat: Geometry,
    start: date,
    end_exclusive: date,
    max_cloud_percent: float,
    grid: RasterGrid,
) -> dict[str, Any]:
    return {
        "input": {
            "bounds": {
                "geometry": mapping(reproject(roi_lonlat, 4326, WEB_MERCATOR_EPSG)),
                "properties": {"crs": epsg_uri(WEB_MERCATOR_EPSG)},
            },
            "data": [
                {
                    "type": SENTINEL_HUB_DATA_TYPE,
                    "dataFilter": {
                        "timeRange": {
                            "from": iso_z(day_start(start)),
                            "to": iso_z(day_start(end_exclusive)),
                        },
                        "maxCloudCoverage": max_cloud_percent,
                        "mosaickingOrder": "mostRecent",
                    },
                    "processing": {"harmonizeValues": HARMONIZE_VALUES},
                }
            ],
        },
        "output": {
            "width": grid.width,
            "height": grid.height,
            "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}],
        },
        "evalscript": map_evalscript(index),
    }


def fetch_index_geotiff(client: CopernicusClient, request: dict[str, Any]) -> bytes:
    response = client.post(client.config.COPERNICUS_PROCESS_URL, request, accept="image/tiff")
    if not response.content:
        raise CopernicusInvalidResponse("Sentinel Hub returned an empty Process API response.")
    return response.content
