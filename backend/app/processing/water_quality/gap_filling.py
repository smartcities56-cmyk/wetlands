"""GEE time-series gap filling and statistics (the script's client-side steps).

Every window is resolved in this order; the first step that gives a value wins:
  1. observed      median of the valid pixels inside the window
  2. wide          if empty, the same within +/- SEARCH_HALF_WIDTH_DAYS
  3. interpolated  linear between the nearest valid windows at most MAX_INTERP_DAYS
                   apart (lookback windows before the series start are anchors)
  4. seasonal      the same window of the previous SEASONAL_YEARS years (median),
                   shifted so that it joins the nearest real values
  5. copied        last resort: the value of the nearest window that has one
Steps 1, 2 and the seasonal window values come from Sentinel Hub; this module
only combines them, exactly as the GEE functions of the same names do.
"""

import calendar
import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Literal

from app.processing.water_quality.methodology import MAX_INTERP_DAYS, SEASONAL_YEARS

Source = Literal["observed", "wide", "interpolated", "seasonal", "copied"]
SOURCES: tuple[Source, ...] = ("observed", "wide", "interpolated", "seasonal", "copied")
_DAY_MS = 86_400_000


def _ms(day: date) -> int:
    return int(datetime.combine(day, time.min, tzinfo=UTC).timestamp() * 1000)


@dataclass
class Row:
    start: date
    end: date  # exclusive
    scenes: int | None
    lead: bool  # lookback window before the series start
    value: float | None = None
    source: Source | None = None

    @property
    def mid_ms(self) -> float:
        return (_ms(self.start) + _ms(self.end)) / 2


@dataclass(frozen=True)
class Summary:
    mean: float
    median: float
    st_dev: float
    min: float
    max: float
    total: int
    counts: dict[str, int]


def minus_years(day: date, years: int) -> date:
    """ee.Date.advance(-years, 'year'): 29 Feb becomes 28 Feb."""
    year = day.year - years
    return date(year, day.month, min(day.day, calendar.monthrange(year, day.month)[1]))


def median_of(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    return ordered[(n - 1) // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def init_rows(
    windows: list[tuple[date, date]],
    own: dict[date, float | None],
    wide: dict[date, float | None],
    scenes: dict[date, int] | None,
    series_start: date,
) -> list[Row]:
    """Steps 1 and 2: own window, otherwise the wider search."""
    rows = []
    for start, end in sorted(windows):
        observed, widened = own.get(start), wide.get(start)
        row = Row(
            start, end, scenes.get(start, 0) if scenes is not None else None, start < series_start
        )
        if observed is not None:
            row.value, row.source = observed, "observed"
        elif widened is not None:
            row.value, row.source = widened, "wide"
        rows.append(row)
    return rows


def interpolate_rows(rows: list[Row]) -> None:
    """Step 3 (GEE interpolateRows)."""
    valid = [i for i, r in enumerate(rows) if r.value is not None]
    for a, b in zip(valid, valid[1:], strict=False):
        if b - a < 2:
            continue
        span = rows[b].mid_ms - rows[a].mid_ms
        if span / _DAY_MS > MAX_INTERP_DAYS:
            continue
        va, vb = rows[a].value, rows[b].value
        assert va is not None and vb is not None
        for j in range(a + 1, b):
            t = (rows[j].mid_ms - rows[a].mid_ms) / span
            rows[j].value = va + t * (vb - va)
            rows[j].source = "interpolated"


def nearest_valid(rows: list[Row], i: int, direction: int) -> int:
    j = i + direction
    while 0 <= j < len(rows):
        if rows[j].value is not None:
            return j
        j += direction
    return -1


def seasonal_targets(rows: list[Row]) -> list[int]:
    """Still-empty series windows plus their nearest valid windows (GEE seasonalTargets)."""
    targets: set[int] = set()
    for i, r in enumerate(rows):
        if r.lead or r.value is not None:
            continue
        targets.add(i)
        for direction in (-1, 1):
            j = nearest_valid(rows, i, direction)
            if j >= 0:
                targets.add(j)
    return sorted(targets)


def apply_seasonal(rows: list[Row], previous: dict[int, list[float | None]]) -> None:
    """Step 4 (GEE applySeasonal). previous: row index -> values of the same window
    1..SEASONAL_YEARS years earlier (None where that window had no valid pixel)."""
    clim: dict[int, float] = {}
    for i, values in previous.items():
        found = [v for v in values[:SEASONAL_YEARS] if v is not None]
        if found:
            clim[i] = median_of(found)

    empties = [
        (i, nearest_valid(rows, i, -1), nearest_valid(rows, i, 1))
        for i, r in enumerate(rows)
        if not r.lead and r.value is None
    ]
    for i, left, right in empties:
        if i not in clim:
            continue
        off_left = _offset(rows, clim, left)
        off_right = _offset(rows, clim, right)
        offset = 0.0
        if off_left is not None and off_right is not None:
            span = rows[right].mid_ms - rows[left].mid_ms
            t = (rows[i].mid_ms - rows[left].mid_ms) / span if span > 0 else 0.0
            offset = off_left + t * (off_right - off_left)
        elif off_left is not None:
            offset = off_left
        elif off_right is not None:
            offset = off_right
        rows[i].value = max(-1.0, min(1.0, clim[i] + offset))
        rows[i].source = "seasonal"


def _offset(rows: list[Row], clim: dict[int, float], j: int) -> float | None:
    value = rows[j].value if j >= 0 else None
    return value - clim[j] if value is not None and j in clim else None


def copy_nearest(rows: list[Row]) -> None:
    """Step 5 (GEE copyNearest): the nearest window with a value; ties go to the earlier."""
    valid = [i for i, r in enumerate(rows) if r.value is not None]
    if not valid:
        return
    for r in rows:
        if r.lead or r.value is not None:
            continue
        best = valid[0]
        for j in valid:
            if abs(rows[j].mid_ms - r.mid_ms) < abs(rows[best].mid_ms - r.mid_ms):
                best = j
        r.value = rows[best].value
        r.source = "copied"


def summarize(rows: list[Row]) -> Summary | None:
    """GEE summarizeSeries over the period's windows (population standard deviation)."""
    counts: dict[str, int] = dict.fromkeys(SOURCES, 0)
    values = []
    for r in rows:
        if r.source:
            counts[r.source] += 1
        if r.value is not None:
            values.append(r.value)
    if not values:
        return None
    n = len(values)
    mean = sum(values) / n
    variance = sum((v - mean) ** 2 for v in values) / n
    return Summary(
        mean=mean,
        median=median_of(values),
        st_dev=math.sqrt(variance),
        min=min(values),
        max=max(values),
        total=n,
        counts=counts,
    )
