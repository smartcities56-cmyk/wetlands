"""Methodology constants for reproducing the GEE application on Sentinel Hub.

The GEE collection `COPERNICUS/S2_SR_HARMONIZED` is the scientific reference.
Sentinel Hub `sentinel-2-l2a` is the closest available source, but it is not
identical; every known difference is listed in PROCESSING_DIFFERENCES and is
returned with each analysis (docs/gee-functional-specification.md §2.2, §29).

The values below follow the GEE script "Indian Ramsar Wetlands - Multi-Index
Monitoring App" (CONFIG and GAP-FILLING SETTINGS blocks).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Literal

REFERENCE_COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"
SENTINEL_HUB_DATA_TYPE = "sentinel-2-l2a"

# GEE `new Date()` is the viewer's local date; the portal's viewers are in India.
LOCAL_TIMEZONE = timezone(timedelta(hours=5, minutes=30))  # IST

# --- Map composite ---------------------------------------------------------------
# GEE: INITIAL_DATE -> today (if inside COMPOSITE_YEAR), else 31 Dec COMPOSITE_YEAR;
# the end date is included (ee.Filter.date gets end + 1 day).
MAP_INITIAL_DATE = date(2025, 6, 1)
MAP_COMPOSITE_YEAR = 2026

# GEE: CLOUDY_PIXEL_PERCENTAGE < 100 (strictly less than), tile-level metadata.
DEFAULT_MAX_CLOUD_PERCENT = 100.0

# GEE maskCloudAndShadowsSR: keep MSK_CLDPRB < 100 and MSK_SNWPRB < 5, drop SCL 3
# (cloud shadow) and 10 (thin cirrus). Sentinel Hub CLD / SNW are the same Sen2Cor
# cloud and snow probability layers.
MAP_MAX_CLOUD_PROBABILITY = 100
MAP_MAX_SNOW_PROBABILITY = 5
MAP_MASK_SCL_CLASSES = (3, 10)

# Map: target ground resolution (native for B03/B04/B08) and the largest
# raster side requested from the Process API.
MAP_TARGET_RESOLUTION_M = 10.0
MAP_MAX_SIDE_PX = 2500

# Sentinel Hub input processing. harmonizeValues=true removes the processing
# baseline 04.00 BOA_ADD_OFFSET like the HARMONIZED collection does; DN units
# keep GEE's SR x 10000 encoding (the scale cancels in a normalized difference).
HARMONIZE_VALUES = True
INPUT_UNITS = "DN"

# --- Time series ---------------------------------------------------------------
# GEE: CHART_START .. CHART_END; the series stops at today if CHART_END is later.
SERIES_START = date(2023, 11, 1)
SERIES_END = date(2026, 12, 30)


@dataclass(frozen=True)
class WindowDefinition:
    key: str
    label: str
    step: int
    unit: Literal["day", "month"]

    @property
    def interval(self) -> str:
        """ISO-8601 duration of one window (Sentinel Hub aggregationInterval)."""
        return f"P{self.step}D" if self.unit == "day" else f"P{self.step}M"


# GEE WINDOWS / WINDOW_ORDER / DEFAULT_WINDOW (the GEE UI is fixed to 5-day).
WINDOWS: dict[str, WindowDefinition] = {
    "5-day": WindowDefinition("5day", "5-Day", 5, "day"),
    "10-day": WindowDefinition("10day", "10-Day", 10, "day"),
    "monthly": WindowDefinition("monthly", "Monthly", 1, "month"),
}
DEFAULT_WINDOW = "5-day"

# GEE maskCloudsForSeries: SCL 0 no data, 1 saturated/defective, 3 cloud shadow
# (MASK_CLOUD_SHADOW = true), 8/9 cloud medium/high probability, 10 thin cirrus,
# 11 snow/ice.
SERIES_MASK_SCL_CLASSES = (0, 1, 3, 8, 9, 10, 11)

# GEE seriesScale: about SERIES_TARGET_PIXELS pixels per site, at least
# SERIES_MIN_SCALE_M metres.
SERIES_MIN_SCALE_M = 20
SERIES_TARGET_PIXELS = 20000
# The mask must stay categorical when bands are resampled to the series scale.
SERIES_DOWNSAMPLING = "NEAREST"
SERIES_REDUCER = "mean"

# GEE GAP-FILLING SETTINGS.
LOOKBACK_DAYS = 90
MAX_INTERP_DAYS = 30
SEARCH_HALF_WIDTH_DAYS = 10
SEASONAL_YEARS = 3

# Sentinel Hub requests run at the same time for one series (wider search and
# seasonal windows are one request each, as GEE evaluates one window each).
SERIES_MAX_PARALLEL_REQUESTS = 4
# Consecutive windows sent in one Statistical API request (about one year).
SERIES_WINDOWS_PER_REQUEST_DAYS = 366


def today() -> date:
    return datetime.now(UTC).astimezone(LOCAL_TIMEZONE).date()


def composite_end(on: date) -> date:
    """Last day (included) of the GEE map composite."""
    return on if on.year == MAP_COMPOSITE_YEAR else date(MAP_COMPOSITE_YEAR, 12, 31)


def series_end(on: date) -> date:
    """GEE SERIES_END: windows start before this date."""
    return min(on, SERIES_END)


@dataclass(frozen=True)
class ProcessingDifference:
    code: str
    applies_to: tuple[Literal["map", "timeseries"], ...]
    summary: str


PROCESSING_DIFFERENCES: tuple[ProcessingDifference, ...] = (
    ProcessingDifference(
        "X1",
        ("map",),
        "Cloud mask: GEE uses MSK_CLDPRB, MSK_SNWPRB and SCL; Sentinel Hub provides the same "
        "Sen2Cor layers as CLD, SNW and SCL, so the mask rules are applied unchanged. Their "
        "equality across the two archives is under validation.",
    ),
    ProcessingDifference(
        "X2",
        ("map", "timeseries"),
        "Tiles: GEE processes each Sentinel-2 granule (MGRS tile) as a separate image; Sentinel "
        "Hub mosaics the tiles of one orbit pass. Where tiles overlap, GEE can count the same "
        "acquisition twice in a window median, while Sentinel Hub counts it once.",
    ),
    ProcessingDifference(
        "X3",
        ("timeseries",),
        "Aggregation scale: GEE reads mean-aggregated image pyramids at the series scale and "
        "weights partially covered pixels; Sentinel Hub resamples to the same scale with "
        "NEAREST (so the scene-classification mask stays categorical) and counts pixels whose "
        "centre lies in the ROI. Values can differ slightly, most for very small wetlands.",
    ),
    ProcessingDifference(
        "X4",
        ("map", "timeseries"),
        "Processing baseline: GEE and Copernicus Data Space may hold different ESA processing "
        "versions (Collection-1 reprocessing, up to 2023-12-13) of the same acquisition. "
        "No correction is applied; under validation.",
    ),
    ProcessingDifference(
        "X5",
        ("map", "timeseries"),
        "Low values: Sentinel Hub harmonizeValues clamps negative reflectance to 0. GEE's "
        "handling of the same pixels is under validation; no further clamping or replacement "
        "is applied here. Pixels where both bands are 0 have no defined index and are "
        "treated as no observation.",
    ),
    ProcessingDifference(
        "X6",
        ("map",),
        "Cloud threshold: GEE keeps tiles with CLOUDY_PIXEL_PERCENTAGE < threshold; the "
        "Sentinel Hub maxCloudCoverage filter keeps tiles with cloud cover <= threshold, so "
        "tiles exactly at the threshold are included (their pixels are still masked per pixel).",
    ),
)


def differences_for(kind: Literal["map", "timeseries"]) -> list[ProcessingDifference]:
    return [d for d in PROCESSING_DIFFERENCES if kind in d.applies_to]
