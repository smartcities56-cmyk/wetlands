"""Statistical API: ROI-mean index per fixed time window, reproducing the GEE series.

GEE windowMean(a, b): every image in [a, b) is SCL-masked per pixel, the index
median of the valid pixels is taken per pixel, then reduceRegion(mean) over the
ROI at the series scale (bestEffort). Windows are start + i * step (days or
months), including LOOKBACK_DAYS of windows before the series start.

Here: the ROI polygon in its UTM zone, resx = resy = the GEE series scale, the
median evalscript with ORBIT mosaicking, and one aggregation interval per
window, so the Statistical API returns the ROI mean of each window's median
composite. No images are downloaded.
"""

import calendar
import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from shapely import Geometry
from shapely.geometry import mapping

from app.processing.water_quality.indices import IndexDefinition
from app.processing.water_quality.methodology import (
    HARMONIZE_VALUES,
    LOOKBACK_DAYS,
    SENTINEL_HUB_DATA_TYPE,
    SERIES_DOWNSAMPLING,
    SERIES_MIN_SCALE_M,
    SERIES_TARGET_PIXELS,
    SERIES_WINDOWS_PER_REQUEST_DAYS,
    WindowDefinition,
)
from app.services.copernicus.catalog import day_start, iso_z
from app.services.copernicus.client import CopernicusClient
from app.services.copernicus.evalscripts import statistics_evalscript
from app.services.copernicus.geometry import epsg_uri, reproject, utm_epsg_for


@dataclass(frozen=True)
class Window:
    start: date
    end: date  # exclusive


@dataclass(frozen=True)
class WindowMeans:
    # Window start -> ROI mean of the median composite (None: no valid pixel).
    means: dict[date, float | None]
    interval_errors: list[str]


def add_months(day: date, months: int) -> date:
    """ee.Date.advance(n, 'month'): the day of month is clamped to the month's length."""
    total = day.year * 12 + (day.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def advance(day: date, amount: int, unit: str) -> date:
    return day + timedelta(days=amount) if unit == "day" else add_months(day, amount)


def lookback_steps(window: WindowDefinition) -> int:
    """GEE lookbackSteps: windows that cover LOOKBACK_DAYS before the series start."""
    per_window = 30 if window.unit == "month" else window.step
    return math.ceil(LOOKBACK_DAYS / per_window)


def window_count(start: date, end: date, window: WindowDefinition) -> int:
    """GEE ceil(end.difference(start, unit) / step): windows starting before `end`."""
    if end <= start:
        return 0
    if window.unit == "day":
        return math.ceil((end - start).days / window.step)
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if add_months(start, months) > end:
        months -= 1
    if add_months(start, months) < end:
        months += 1  # a part month counts (ceil of the fractional difference)
    return math.ceil(months / window.step)


def build_windows(start: date, end: date, window: WindowDefinition) -> list[Window]:
    """GEE buildWindowStarts: lookback windows, then start .. end (last one may pass end)."""
    windows = []
    for i in range(-lookback_steps(window), window_count(start, end, window)):
        a = advance(start, i * window.step, window.unit)
        windows.append(Window(a, advance(a, window.step, window.unit)))
    return windows


def series_scale_m(area_ha: float) -> int:
    """GEE seriesScale: sqrt(area / SERIES_TARGET_PIXELS), at least SERIES_MIN_SCALE_M, rounded."""
    scale = max(math.sqrt(area_ha * 10_000 / SERIES_TARGET_PIXELS), SERIES_MIN_SCALE_M)
    return math.floor(scale + 0.5)


def build_statistics_request(
    index: IndexDefinition,
    roi_lonlat: Geometry,
    start: date,
    end_exclusive: date,
    interval: str,
    scale_m: float,
) -> dict[str, Any]:
    utm = utm_epsg_for(roi_lonlat)
    return {
        "input": {
            "bounds": {
                "geometry": mapping(reproject(roi_lonlat, 4326, utm)),
                "properties": {"crs": epsg_uri(utm)},
            },
            "data": [
                {
                    "type": SENTINEL_HUB_DATA_TYPE,
                    # GEE series: no tile-level cloud filter (no dataFilter); masking is
                    # per pixel in the evalscript.
                    "processing": {
                        "harmonizeValues": HARMONIZE_VALUES,
                        "upsampling": SERIES_DOWNSAMPLING,
                        "downsampling": SERIES_DOWNSAMPLING,
                    },
                }
            ],
        },
        "aggregation": {
            "timeRange": {
                "from": iso_z(day_start(start)),
                "to": iso_z(day_start(end_exclusive)),
            },
            "aggregationInterval": {"of": interval},
            "lastIntervalBehavior": "SHORTEN",
            "evalscript": statistics_evalscript(index),
            "resx": scale_m,
            "resy": scale_m,
        },
    }


def fetch_interval_means(
    client: CopernicusClient,
    index: IndexDefinition,
    roi_lonlat: Geometry,
    start: date,
    end_exclusive: date,
    interval: str,
    scale_m: float,
) -> WindowMeans:
    """One Statistical API request; intervals without a valid pixel map to None."""
    request = build_statistics_request(index, roi_lonlat, start, end_exclusive, interval, scale_m)
    body = client.post_json(client.config.COPERNICUS_STATISTICS_URL, request)
    means: dict[date, float | None] = {}
    errors: list[str] = []
    for entry in body.get("data", []):
        parsed = parse_interval(entry)
        if isinstance(parsed, str):
            errors.append(parsed)
        elif parsed is not None:
            means[parsed[0]] = parsed[1]
    return WindowMeans(means, errors)


def window_mean(
    client: CopernicusClient,
    index: IndexDefinition,
    roi_lonlat: Geometry,
    start: date,
    end_exclusive: date,
    scale_m: float,
) -> tuple[float | None, list[str]]:
    """GEE windowMean for one arbitrary [start, end) window: (mean or None, errors)."""
    interval = f"P{(end_exclusive - start).days}D"
    result = fetch_interval_means(
        client, index, roi_lonlat, start, end_exclusive, interval, scale_m
    )
    return result.means.get(start), result.interval_errors


def window_chunks(windows: list[Window]) -> list[list[Window]]:
    """Consecutive windows grouped into requests of about one year each."""
    chunks: list[list[Window]] = []
    for w in windows:
        if chunks and (w.end - chunks[-1][0].start).days <= SERIES_WINDOWS_PER_REQUEST_DAYS:
            chunks[-1].append(w)
        else:
            chunks.append([w])
    return chunks


def parse_interval(entry: dict[str, Any]) -> tuple[date, float | None] | str | None:
    """(interval start, ROI mean or None if no valid pixel), an error message, or None."""
    interval_from = (entry.get("interval") or {}).get("from", "")
    if "error" in entry:
        error = entry["error"]
        message = error.get("message") if isinstance(error, dict) else error
        return f"{interval_from[:10]}: {message}"
    if not interval_from:
        return None
    day = datetime.fromisoformat(interval_from.replace("Z", "+00:00")).date()
    stats = (((entry.get("outputs") or {}).get("index") or {}).get("bands", {}).get("B0", {})).get(
        "stats"
    ) or {}
    valid = int(stats.get("sampleCount") or 0) - int(stats.get("noDataCount") or 0)
    mean = _number(stats.get("mean"))
    return day, (mean if valid > 0 else None)


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else number  # NaN
