from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel


class LegendEntryRead(BaseModel):
    label: str
    color: str


class IndexClassRead(BaseModel):
    name: str
    # Upper bound of the class (mean <= max); None for the open upper class.
    max: float | None
    # Interval text, e.g. "≤ 0", "0 – 0.25", "> 0.5".
    range: str
    color: str
    text: str


class IndexDefinitionRead(BaseModel):
    key: str
    name: str
    menu: str
    purpose: str
    formula: str
    band_a: str
    band_b: str
    band_note: str
    reference: str
    gee_expression: str
    vis_min: float
    vis_max: float
    palette: list[str]
    gee_palette: list[str]
    # Highest class first, as the map legend shows it.
    legend: list[LegendEntryRead]
    chart_color: str
    status_title: str
    classes: list[IndexClassRead]
    limits: str


class SceneRead(BaseModel):
    id: str
    acquired_at: datetime
    cloud_cover: float | None
    tile_id: str | None
    platform: str | None
    processing_baseline: str | None
    roi_coverage: float


class ProcessingDifferenceRead(BaseModel):
    code: str
    summary: str


class WetlandRef(BaseModel):
    ramsar_site_id: int
    name: str


class RoiTrace(BaseModel):
    # provided_roi | imported_roi | gee_roi
    source: str
    provenance: str
    source_ids: dict[str, Any] = {}
    gee_asset_id: str | None = None
    gee_table_index: int | None = None
    mapping_status: str | None = None
    file: str
    version: str
    geometry_sha256: str | None = None
    area_ha: float
    feature_count: int
    crs: str


class IndexTrace(BaseModel):
    key: str
    formula: str
    band_a: str
    band_b: str
    gee_expression: str


class DateRange(BaseModel):
    start: date
    end_exclusive: date


class CloudFilter(BaseModel):
    property: str
    rule: str
    applied_by: str


class SpatialTrace(BaseModel):
    request_crs: str
    resolution_m: float
    aggregation: str


class Traceability(BaseModel):
    wetland: WetlandRef
    roi: RoiTrace
    index: IndexTrace
    reference_collection: str
    sentinel_hub_data_type: str
    sentinel_hub_api: str
    input_processing: dict[str, str | bool]
    date_range: DateRange
    cloud_filter: CloudFilter
    cloud_handling: str
    selected_scene: SceneRead | None = None
    spatial: SpatialTrace
    processing_differences: list[ProcessingDifferenceRead]
    warnings: list[str]
    generated_at: datetime
    # {"status": "hit" | "miss", "backend": "redis" | "memory" | "off"}
    result_cache: dict[str, str] | None = None


class LonLatBounds(BaseModel):
    west: float
    south: float
    east: float
    north: float


class MapImage(BaseModel):
    media_type: str
    data_uri: str
    width: int
    height: int
    raster_crs: str
    bounds: LonLatBounds
    # Corners as [lon, lat]: top-left, top-right, bottom-right, bottom-left
    # (the order a MapLibre image source expects).
    coordinates: list[list[float]]


class PixelCounts(BaseModel):
    valid: int
    cloud_masked: int
    undefined_index: int
    no_data_or_outside_roi: int


class ValueSummary(BaseModel):
    min: float | None
    max: float | None
    mean: float | None


class ScenesResponse(BaseModel):
    wetland: WetlandRef
    date_range: DateRange
    max_cloud_percent: float
    selection_rule: str
    scenes: list[SceneRead]
    selected_scene: SceneRead | None


class CompositeRead(BaseModel):
    """The scenes behind a most-recent-valid-pixel map composite."""

    start: date
    end_exclusive: date
    # Sentinel-2 L2A tiles intersecting the ROI below the cloud threshold.
    scene_count: int
    first_acquired_at: datetime | None
    last_acquired_at: datetime | None
    rule: str


class MapResponse(BaseModel):
    wetland: WetlandRef
    index: IndexDefinitionRead
    composite: CompositeRead
    image: MapImage
    pixel_counts: PixelCounts
    value_summary: ValueSummary
    traceability: Traceability


SeriesSource = Literal["observed", "wide", "interpolated", "seasonal", "copied"]


class TimeSeriesPoint(BaseModel):
    """One fixed window of the series."""

    window_start: date
    # Last day included in the window (the GEE CSV "Window_end").
    window_end: date
    # Middle of the window (the chart's x position).
    mid: datetime
    value: float | None
    # Gap-filling step that gave the value; None only if the series has no value at all.
    source: SeriesSource | None
    # Sentinel-2 L2A tiles intersecting the ROI acquired in the window (any cloud cover);
    # None when the Catalog API could not be read.
    scene_count: int | None


class SeriesWindowRead(BaseModel):
    key: str
    label: str
    step: int
    unit: str


class SeriesSummary(BaseModel):
    mean: float
    median: float
    st_dev: float
    min: float
    max: float
    total: int
    # Windows per gap-filling source: observed, wide, interpolated, seasonal, copied.
    counts: dict[str, int]


class StatusClassRead(BaseModel):
    title: str
    name: str
    color: str
    text: str


class TimeSeriesResponse(BaseModel):
    wetland: WetlandRef
    index: IndexDefinitionRead
    window: SeriesWindowRead
    points: list[TimeSeriesPoint]
    # None when no window of the period has a value.
    summary: SeriesSummary | None
    status: StatusClassRead | None
    # Shown with the statistics, e.g. when the seasonal fill was unavailable.
    note: str | None = None
    traceability: Traceability
