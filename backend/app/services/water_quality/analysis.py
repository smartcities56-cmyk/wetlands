"""Water-quality analysis: the GEE map and time-series workflows on Sentinel Hub.

wetland -> ROI polygon -> Catalog (scene metadata) -> Process API (map composite)
                       -> Statistical API (window means) -> gap filling (series)

Every response carries a traceability block: wetland, ROI version, index and
formula, reference collection, Sentinel Hub data type, date range, cloud rule,
spatial resolution/aggregation, known processing differences and warnings.
Every series value comes from Sentinel Hub or from the GEE gap-filling rules
applied to Sentinel Hub values; each point says which.
"""

import base64
import hashlib
import json
from collections.abc import Hashable
from concurrent.futures import Executor, ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from rasterio.errors import RasterioError

from app.core.config import settings
from app.processing.water_quality import gap_filling, methodology
from app.processing.water_quality.indices import IndexDefinition
from app.processing.water_quality.methodology import (
    DEFAULT_MAX_CLOUD_PERCENT,
    DEFAULT_WINDOW,
    HARMONIZE_VALUES,
    INPUT_UNITS,
    MAP_MASK_SCL_CLASSES,
    MAP_MAX_CLOUD_PROBABILITY,
    MAP_MAX_SNOW_PROBABILITY,
    REFERENCE_COLLECTION,
    SEARCH_HALF_WIDTH_DAYS,
    SEASONAL_YEARS,
    SENTINEL_HUB_DATA_TYPE,
    SERIES_DOWNSAMPLING,
    SERIES_MASK_SCL_CLASSES,
    SERIES_MAX_PARALLEL_REQUESTS,
    SERIES_REDUCER,
    WINDOWS,
    WindowDefinition,
    differences_for,
)
from app.processing.water_quality.raster import colorize, encode_png, read_index_geotiff
from app.schemas.water_quality import (
    CloudFilter,
    CompositeRead,
    DateRange,
    IndexClassRead,
    IndexDefinitionRead,
    IndexTrace,
    LegendEntryRead,
    LonLatBounds,
    MapImage,
    MapResponse,
    PixelCounts,
    ProcessingDifferenceRead,
    RoiTrace,
    SceneRead,
    ScenesResponse,
    SeriesSummary,
    SeriesWindowRead,
    SpatialTrace,
    StatusClassRead,
    TimeSeriesPoint,
    TimeSeriesResponse,
    Traceability,
    ValueSummary,
    WetlandRef,
)
from app.services.copernicus import catalog, process, statistics
from app.services.copernicus.client import CopernicusClient
from app.services.copernicus.errors import CopernicusError, CopernicusInvalidResponse
from app.services.copernicus.evalscripts import map_evalscript, statistics_evalscript
from app.services.copernicus.geometry import (
    WEB_MERCATOR_EPSG,
    epsg_uri,
    to_lonlat,
    utm_epsg_for,
)
from app.services.result_cache import cache_key, get_result_cache
from app.services.wetlands.boundaries import point_distance_m
from app.services.wetlands.resolver import (
    ResolvedRoi,
    RoiSource,
    RoiUnavailable,
    resolve_analysis_roi,
)
from app.services.wetlands.sites import RamsarSite, get_site

COMPOSITE_RULE = (
    "Every Sentinel-2 L2A tile intersecting the ROI in [start, end_exclusive) with tile cloud "
    "cover below the threshold; clouds, cloud shadow, thin cirrus and snow masked per pixel; "
    "each pixel shows its most recent valid observation. Reproduces GEE "
    "buildIndexComposite (sort('system:time_start').mosaic())."
)


class WetlandNotFound(Exception):
    pass


# Raised when no analysis polygon is available (re-exported for the routes).
GeometryUnavailable = RoiUnavailable


class NoScenes(Exception):
    pass


@dataclass(frozen=True)
class AnalysisRequest:
    site_id: int
    start: date
    end_exclusive: date
    # Map only: tile-level cloud threshold. The GEE series has no tile filter (None).
    max_cloud_percent: float | None
    roi_source: RoiSource = "auto"
    # Series only: a key of methodology.WINDOWS.
    window: str = DEFAULT_WINDOW


@dataclass(frozen=True)
class MapResult:
    response: MapResponse
    geotiff: bytes


def _method_fingerprint(kind: Literal["map", "timeseries"], index: IndexDefinition) -> str:
    """Hash of everything in the processing method that affects a result."""
    constants = {
        name: getattr(methodology, name)
        for name in dir(methodology)
        if name.isupper() and not name.startswith("_")
    }
    script = map_evalscript(index) if kind == "map" else statistics_evalscript(index)
    payload = json.dumps({"constants": constants, "evalscript": script}, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _result_key(
    kind: Literal["map", "timeseries"],
    index: IndexDefinition,
    request: AnalysisRequest,
    roi: ResolvedRoi,
) -> str:
    return cache_key(
        kind,
        {
            "site": request.site_id,
            "index": index.key.value,
            "start": request.start.isoformat(),
            "end_exclusive": request.end_exclusive.isoformat(),
            "max_cloud_percent": request.max_cloud_percent,
            "window": request.window,
            "roi_source": roi.source,
            "roi_version": roi.version,
            "roi_geometry_sha256": roi.geometry_sha256 or roi.version,
            "method": _method_fingerprint(kind, index),
        },
    )


def _cache_status(status: Literal["hit", "miss"]) -> dict[str, str]:
    return {"status": status, "backend": get_result_cache().backend}


def index_read(index: IndexDefinition) -> IndexDefinitionRead:
    return IndexDefinitionRead(
        key=index.key.value,
        name=index.name,
        menu=index.menu,
        purpose=index.purpose,
        formula=index.formula,
        band_a=index.band_a,
        band_b=index.band_b,
        band_note=index.band_note,
        reference=index.reference,
        gee_expression=index.gee_expression,
        vis_min=index.vis_min,
        vis_max=index.vis_max,
        palette=list(index.palette),
        gee_palette=list(index.gee_palette),
        legend=[LegendEntryRead(label=e.label, color=e.color) for e in index.legend],
        chart_color=index.chart_color,
        status_title=index.status_title,
        classes=[
            IndexClassRead(
                name=c.name,
                max=None if c.max == float("inf") else c.max,
                range=index.class_range(i),
                color=c.color,
                text=c.text,
            )
            for i, c in enumerate(index.classes)
        ],
        limits=index.limits,
    )


def _resolve(site_id: int, roi_source: RoiSource = "auto") -> tuple[RamsarSite, ResolvedRoi]:
    """The site and its analysis polygon (app.services.wetlands.resolver policy).

    Never a geometry derived from coordinates; raises RoiUnavailable instead.
    """
    site = get_site(site_id)
    if site is None:
        raise WetlandNotFound(f"No Ramsar site with number {site_id}.")
    return site, resolve_analysis_roi(site_id, roi_source)


def _scene_read(scene: catalog.Scene) -> SceneRead:
    return SceneRead(
        id=scene.id,
        acquired_at=scene.acquired_at,
        cloud_cover=scene.cloud_cover,
        tile_id=scene.tile_id,
        platform=scene.platform,
        processing_baseline=scene.processing_baseline,
        roi_coverage=scene.roi_coverage,
    )


def _geometry_warnings(site: RamsarSite, roi: ResolvedRoi) -> list[str]:
    warnings: list[str] = []
    if site.latitude is not None and site.longitude is not None:
        distance = point_distance_m(roi.geometry, site.latitude, site.longitude)
        if distance > 0:
            warnings.append(
                f"The RSIS site coordinate lies {distance:,.0f} m outside the ROI polygon."
            )
    return warnings


def _classes(values: tuple[int, ...]) -> str:
    return ", ".join(map(str, values))


def _max_cloud(request: AnalysisRequest) -> float:
    if request.max_cloud_percent is None:
        return DEFAULT_MAX_CLOUD_PERCENT
    return request.max_cloud_percent


def _traceability(
    kind: Literal["map", "timeseries"],
    site: RamsarSite,
    roi: ResolvedRoi,
    index: IndexDefinition,
    request: AnalysisRequest,
    spatial: SpatialTrace,
    warnings: list[str],
) -> Traceability:
    if kind == "map":
        api = "Catalog API (scene metadata) + Process API"
        cloud_filter = CloudFilter(
            property="eo:cloud_cover (tile level)",
            rule=f"< {_max_cloud(request):g} (strict, as GEE)",
            applied_by="Catalog API scene count; Process API maxCloudCoverage (inclusive)",
        )
        cloud_handling = (
            f"Per-pixel mask: cloud probability (CLD) < {MAP_MAX_CLOUD_PROBABILITY} and snow "
            f"probability (SNW) < {MAP_MAX_SNOW_PROBABILITY} kept; Sentinel-2 SCL classes "
            f"{_classes(MAP_MASK_SCL_CLASSES)} (cloud shadow, thin cirrus) masked. Same rules "
            "as the GEE MSK_CLDPRB / MSK_SNWPRB / SCL mask."
        )
    else:
        api = "Statistical API (+ Catalog API for scene counts)"
        cloud_filter = CloudFilter(
            property="none",
            rule="all Sentinel-2 L2A tiles (no tile-level cloud filter, as GEE)",
            applied_by="Statistical API",
        )
        cloud_handling = (
            f"Per-pixel mask: Sentinel-2 SCL classes {_classes(SERIES_MASK_SCL_CLASSES)} (no "
            "data, defective, cloud shadow, cloud medium/high probability, thin cirrus, snow) "
            "removed; median of the valid pixels per window. Empty windows are filled in a "
            f"fixed order: wider search (±{SEARCH_HALF_WIDTH_DAYS} days), interpolation, "
            f"seasonal fill (previous {SEASONAL_YEARS} years), nearest copy."
        )
    return Traceability(
        wetland=WetlandRef(ramsar_site_id=site.id, name=site.name),
        roi=RoiTrace(
            source=roi.source,
            provenance=roi.provenance,
            source_ids=roi.source_ids,
            gee_asset_id=roi.gee_entry.gee_asset_id if roi.gee_entry else None,
            gee_table_index=roi.gee_entry.gee_table_index if roi.gee_entry else None,
            mapping_status=roi.mapping,
            file=roi.file,
            version=roi.version,
            geometry_sha256=roi.geometry_sha256,
            area_ha=roi.area_ha,
            feature_count=roi.feature_count,
            crs="EPSG:4326 (WGS84 longitude/latitude); reprojected only inside requests",
        ),
        index=IndexTrace(
            key=index.key.value,
            formula=index.formula,
            band_a=index.band_a,
            band_b=index.band_b,
            gee_expression=index.gee_expression,
        ),
        reference_collection=REFERENCE_COLLECTION,
        sentinel_hub_data_type=SENTINEL_HUB_DATA_TYPE,
        sentinel_hub_api=api,
        input_processing={"harmonize_values": HARMONIZE_VALUES, "units": INPUT_UNITS},
        date_range=DateRange(start=request.start, end_exclusive=request.end_exclusive),
        cloud_filter=cloud_filter,
        cloud_handling=cloud_handling,
        spatial=spatial,
        processing_differences=[
            ProcessingDifferenceRead(code=d.code, summary=d.summary) for d in differences_for(kind)
        ],
        warnings=warnings,
        generated_at=datetime.now(UTC),
    )


def list_scenes(client: CopernicusClient, request: AnalysisRequest) -> ScenesResponse:
    site, roi = _resolve(request.site_id, request.roi_source)
    scenes = catalog.search_scenes(client, roi.geometry, request.start, request.end_exclusive)
    return ScenesResponse(
        wetland=WetlandRef(ramsar_site_id=site.id, name=site.name),
        date_range=DateRange(start=request.start, end_exclusive=request.end_exclusive),
        max_cloud_percent=_max_cloud(request),
        selection_rule=COMPOSITE_RULE,
        scenes=[_scene_read(s) for s in scenes],
        selected_scene=None,
    )


def build_map(
    client: CopernicusClient, index: IndexDefinition, request: AnalysisRequest
) -> MapResult:
    site, roi = _resolve(request.site_id, request.roi_source)
    cache = get_result_cache()
    key = _result_key("map", index, request, roi)
    cached_json, cached_tif = cache.get(key + ":json"), cache.get(key + ":tif")
    if cached_json is not None and cached_tif is not None:
        cached = MapResponse.model_validate_json(cached_json)
        cached.traceability.result_cache = _cache_status("hit")
        return MapResult(response=cached, geotiff=cached_tif)

    max_cloud = _max_cloud(request)
    scenes = catalog.below_cloud_threshold(
        catalog.search_scenes(client, roi.geometry, request.start, request.end_exclusive),
        max_cloud,
    )
    if not scenes:
        raise NoScenes(
            f"No Sentinel-2 L2A scene with cloud cover < {max_cloud:g}% "
            f"intersects the ROI between {request.start} and {request.end_exclusive} (exclusive)."
        )

    grid = process.raster_grid(roi.geometry)
    geotiff = process.fetch_index_geotiff(
        client,
        process.build_map_request(
            index, roi.geometry, request.start, request.end_exclusive, max_cloud, grid
        ),
    )
    try:
        raster = read_index_geotiff(geotiff)
    except (RasterioError, ValueError) as exc:
        raise CopernicusInvalidResponse(
            "The Process API response is not the expected 2-band GeoTIFF."
        ) from exc
    counts = raster.pixel_counts()

    warnings = _geometry_warnings(site, roi)
    if counts["valid"] == 0:
        warnings.append("No valid index pixels in the ROI for the composite period.")

    raster_epsg = raster.epsg or WEB_MERCATOR_EPSG
    west, south, east, north = raster.bounds
    top_left = to_lonlat(west, north, raster_epsg)
    top_right = to_lonlat(east, north, raster_epsg)
    bottom_right = to_lonlat(east, south, raster_epsg)
    bottom_left = to_lonlat(west, south, raster_epsg)
    png = encode_png(colorize(raster.values, index))
    height, width = raster.values.shape

    response = MapResponse(
        wetland=WetlandRef(ramsar_site_id=site.id, name=site.name),
        index=index_read(index),
        composite=CompositeRead(
            start=request.start,
            end_exclusive=request.end_exclusive,
            scene_count=len(scenes),
            first_acquired_at=scenes[0].acquired_at,
            last_acquired_at=scenes[-1].acquired_at,
            rule=COMPOSITE_RULE,
        ),
        image=MapImage(
            media_type="image/png",
            data_uri="data:image/png;base64," + base64.b64encode(png).decode("ascii"),
            width=width,
            height=height,
            raster_crs=epsg_uri(raster_epsg),
            bounds=LonLatBounds(
                west=bottom_left[0], south=bottom_left[1], east=top_right[0], north=top_right[1]
            ),
            coordinates=[list(top_left), list(top_right), list(bottom_right), list(bottom_left)],
        ),
        pixel_counts=PixelCounts(
            valid=counts["valid"],
            cloud_masked=counts["cloudMasked"],
            undefined_index=counts["undefinedIndex"],
            no_data_or_outside_roi=counts["noDataOrOutsideRoi"],
        ),
        value_summary=ValueSummary(**raster.value_summary()),
        traceability=_traceability(
            "map",
            site,
            roi,
            index,
            request,
            SpatialTrace(
                request_crs=epsg_uri(raster_epsg),
                resolution_m=grid.ground_resolution_m,
                aggregation="none (per pixel: most recent valid observation in the period)",
            ),
            warnings,
        ),
    )
    ttl = settings.RESULT_CACHE_TTL_MAP_SECONDS
    cache.set(key + ":tif", geotiff, ttl)
    cache.set(key + ":json", response.model_dump_json().encode("utf-8"), ttl)
    response.traceability.result_cache = _cache_status("miss")
    return MapResult(response=response, geotiff=geotiff)


def _window_means[K: Hashable](
    pool: Executor,
    client: CopernicusClient,
    index: IndexDefinition,
    roi: ResolvedRoi,
    spans: dict[K, tuple[date, date]],
    scale: int,
    errors: list[str],
) -> dict[K, float | None]:
    """GEE windowMean for each span (one Statistical API request each, run in parallel)."""
    futures = {
        k: pool.submit(statistics.window_mean, client, index, roi.geometry, a, b, scale)
        for k, (a, b) in spans.items()
    }
    out: dict[K, float | None] = {}
    for k, future in futures.items():
        value, interval_errors = future.result()
        out[k] = value
        errors.extend(interval_errors)
    return out


def _scene_counts(scenes: list[catalog.Scene], windows: list[statistics.Window]) -> dict[date, int]:
    """GEE raw.filterDate(a, b).size(): tiles intersecting the ROI per window."""
    counts = {w.start: 0 for w in windows}
    for scene in scenes:
        moment = scene.acquired_at
        for w in windows:
            if w.start <= moment.date() < w.end:
                counts[w.start] += 1
                break
    return counts


def _point(row: gap_filling.Row) -> TimeSeriesPoint:
    return TimeSeriesPoint(
        window_start=row.start,
        window_end=row.end - timedelta(days=1),
        mid=datetime.fromtimestamp(row.mid_ms / 1000, tz=UTC),
        value=row.value,
        source=row.source,
        scene_count=row.scenes,
    )


def _window_read(window: WindowDefinition) -> SeriesWindowRead:
    return SeriesWindowRead(key=window.key, label=window.label, step=window.step, unit=window.unit)


def build_time_series(
    client: CopernicusClient, index: IndexDefinition, request: AnalysisRequest
) -> TimeSeriesResponse:
    site, roi = _resolve(request.site_id, request.roi_source)
    cache = get_result_cache()
    key = _result_key("timeseries", index, request, roi)
    cached_json = cache.get(key)
    if cached_json is not None:
        cached = TimeSeriesResponse.model_validate_json(cached_json)
        cached.traceability.result_cache = _cache_status("hit")
        return cached

    window = WINDOWS[request.window]
    windows = statistics.build_windows(request.start, request.end_exclusive, window)
    scale = statistics.series_scale_m(roi.area_ha)
    warnings = _geometry_warnings(site, roi)
    interval_errors: list[str] = []
    note: str | None = None

    with ThreadPoolExecutor(max_workers=SERIES_MAX_PARALLEL_REQUESTS) as pool:
        # Scene metadata is independent of the statistics: fetch it alongside.
        scenes_future = pool.submit(
            catalog.search_scenes, client, roi.geometry, windows[0].start, windows[-1].end
        )
        # Step 1: own windows, about one year of windows per request.
        chunk_futures = [
            pool.submit(
                statistics.fetch_interval_means,
                client,
                index,
                roi.geometry,
                chunk[0].start,
                chunk[-1].end,
                window.interval,
                scale,
            )
            for chunk in statistics.window_chunks(windows)
        ]
        own: dict[date, float | None] = {}
        for future in chunk_futures:
            result = future.result()
            own.update(result.means)
            interval_errors.extend(result.interval_errors)

        # Step 2: wider search, only for windows without an own value.
        wide: dict[date, float | None] = {}
        if SEARCH_HALF_WIDTH_DAYS > 0:
            half = timedelta(days=SEARCH_HALF_WIDTH_DAYS)
            wide = _window_means(
                pool,
                client,
                index,
                roi,
                {
                    w.start: (w.start - half, w.end + half)
                    for w in windows
                    if own.get(w.start) is None
                },
                scale,
                interval_errors,
            )

        scene_counts: dict[date, int] | None
        try:
            scene_counts = _scene_counts(scenes_future.result(), windows)
        except CopernicusError as exc:
            scene_counts = None
            warnings.append(f"Scene metadata could not be retrieved from the Catalog API: {exc}")

        rows = gap_filling.init_rows(
            [(w.start, w.end) for w in windows], own, wide, scene_counts, request.start
        )
        # Step 3.
        gap_filling.interpolate_rows(rows)

        # Step 4: the same windows of the previous years, only where still needed.
        targets = gap_filling.seasonal_targets(rows)
        if targets:
            years = range(1, SEASONAL_YEARS + 1)
            spans = {
                (i, k): (
                    gap_filling.minus_years(rows[i].start, k),
                    gap_filling.minus_years(rows[i].end, k),
                )
                for i in targets
                for k in years
            }
            try:
                values = _window_means(pool, client, index, roi, spans, scale, interval_errors)
            except CopernicusError as exc:
                note = f"Seasonal fill unavailable ({exc}): nearest values were copied instead."
            else:
                gap_filling.apply_seasonal(
                    rows, {i: [values[(i, k)] for k in years] for i in targets}
                )

    # Step 5, then the statistics over the period's windows.
    gap_filling.copy_nearest(rows)
    period = [r for r in rows if not r.lead]
    summary = gap_filling.summarize(period)

    warnings.extend(f"Sentinel Hub interval error: {e}" for e in interval_errors)
    if note:
        warnings.append(note)
    if summary is None:
        warnings.append("Sentinel Hub returned no valid observations for this ROI and period.")
    status = index.classify(summary.mean) if summary else None

    response = TimeSeriesResponse(
        wetland=WetlandRef(ramsar_site_id=site.id, name=site.name),
        index=index_read(index),
        window=_window_read(window),
        points=[_point(r) for r in period],
        summary=SeriesSummary(**asdict(summary)) if summary else None,
        status=StatusClassRead(
            title=index.status_title, name=status.name, color=status.color, text=status.text
        )
        if status
        else None,
        note=note,
        traceability=_traceability(
            "timeseries",
            site,
            roi,
            index,
            request,
            SpatialTrace(
                request_crs=epsg_uri(utm_epsg_for(roi.geometry)),
                resolution_m=float(scale),
                aggregation=(
                    f"{SERIES_REDUCER} over the ROI of the per-pixel median of valid observations "
                    f"in each {window.label.lower()} window; {SERIES_DOWNSAMPLING} resampling "
                    f"to {scale} m"
                ),
            ),
            warnings,
        ),
    )
    # A series whose seasonal fill failed is a degraded result: do not keep it.
    if note is None:
        cache.set(
            key,
            response.model_dump_json().encode("utf-8"),
            settings.RESULT_CACHE_TTL_TIMESERIES_SECONDS,
        )
    response.traceability.result_cache = _cache_status("miss")
    return response
