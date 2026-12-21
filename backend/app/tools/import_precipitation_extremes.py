"""Publish the team-supplied precipitation extremes indices for the portal.

    python -m app.tools.import_precipitation_extremes [--src "data/precipitation-extreme/<zip>"]

Input: 'Precipitation Extremes Indices.zip' (supplied 2026-10-14): one CSV per index
(Year x wetland name, 1951-2025) and the daily precipitation they were computed from.
Output: CLIMATE_PUBLISH_DIR/precipitation-extremes.json (frontend/data/climate/README.md),
checked with the same validator as an admin upload.

Index values are published as supplied, never recomputed. Definitions shown on the portal
are the ones the values were verified against (every site-year recomputed from the daily
file): PRCPTOT is the total of all days and CDD counts days with 0 mm, which differ from the
supplied terminology document. A value is set to null (no data) where the daily input
shows it is not a measurement:
- a site-year in which every day is 0 mm (no input data, not a dry year): all indices;
- a site-year containing the -999 missing-value marker, which the supplied PRCPTOT, CDD and
  CWD include as a value: those three indices (the others only use days >= 2.5 mm).
"""

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.core.config import BACKEND_DIR, settings
from app.services.datasets.climate import publish_climate_file, validate_climate_dataset

THEME = "precipitation-extremes"
DEFAULT_SRC = BACKEND_DIR / "data" / "precipitation-extreme" / "Precipitation Extremes Indices.zip"
FOLDER = "Extreme Indices/"
DAILY = "Daily Precipitation for Wetlands 1951-2025.csv"
MISSING = -999.0
# CSV wetland names that differ from the portal's site names.
NAME_ALIASES = {"roparlake": "Ropar", "tsomoririlake": "Tsomoriri"}

# Supplied file -> published metric, in display order.
METRICS: list[dict[str, Any]] = [
    {
        "file": "R95p.csv",
        "key": "r95p",
        "label": "Rainfall on very wet days (R95p)",
        "unit": "mm/year",
        "description": "Annual total of daily rainfall above the site's 95th percentile of "
        "wet-day (≥ 2.5 mm) rainfall over 1951–2025.",
    },
    {
        "file": "R99p.csv",
        "key": "r99p",
        "label": "Rainfall on extremely wet days (R99p)",
        "unit": "mm/year",
        "description": "Annual total of daily rainfall above the site's 99th percentile of "
        "wet-day (≥ 2.5 mm) rainfall over 1951–2025.",
    },
    {
        "file": "Rx1.csv",
        "key": "rx1day",
        "label": "Maximum 1-day rainfall (Rx1day)",
        "unit": "mm",
        "description": "Highest daily rainfall of the year.",
    },
    {
        "file": "R10.csv",
        "key": "r10mm",
        "label": "Heavy rainfall days (R10mm)",
        "unit": "days/year",
        "description": "Number of days in the year with at least 10 mm of rainfall.",
    },
    {
        "file": "SDII.csv",
        "key": "sdii",
        "label": "Rainfall intensity (SDII)",
        "unit": "mm/day",
        "description": "Average rainfall on wet days (≥ 2.5 mm): wet-day total divided by the "
        "number of wet days. No value in a year without wet days.",
    },
    {
        "file": "PRCPTOT.csv",
        "key": "prcptot",
        "label": "Annual total rainfall (PRCPTOT)",
        "unit": "mm/year",
        "description": "Total rainfall of all days in the year.",
    },
    {
        "file": "CDD.csv",
        "key": "cdd",
        "label": "Longest dry spell (CDD)",
        "unit": "days",
        "description": "Longest run of consecutive days with no rainfall (0 mm) within the year.",
    },
    {
        "file": "CWD.csv",
        "key": "cwd",
        "label": "Longest wet spell (CWD)",
        "unit": "days",
        "description": "Longest run of consecutive wet days (≥ 2.5 mm) within the year.",
    },
]
# Indices that use every day's value, so a -999 day corrupts them.
USES_ALL_DAYS = {"prcptot", "cdd", "cwd"}


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _rows(archive: zipfile.ZipFile, name: str) -> list[list[str]]:
    text = archive.read(FOLDER + name).decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


def _site_ids(header: list[str]) -> list[int]:
    sites = json.loads(Path(settings.RAMSAR_SITES_FILE).read_text(encoding="utf-8"))["sites"]
    by_name = {_norm(s["name"]): s["id"] for s in sites}
    by_name.update({alias: by_name[_norm(name)] for alias, name in NAME_ALIASES.items()})
    unknown = [h for h in header if _norm(h) not in by_name]
    if unknown:
        raise ValueError(f"Wetland names not in the portal's site list: {unknown}")
    ids = [by_name[_norm(h)] for h in header]
    if len(set(ids)) != len(ids):
        raise ValueError("Two columns map to the same Ramsar site.")
    return ids


def _daily_flags(rows: list[list[str]]) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """(column, year) pairs with no input data, and pairs containing the -999 marker."""
    body = rows[1:]
    # Dates are written in two formats (01-01-1951, 01/13/1951); rows are one per day.
    start = date(1951, 1, 1)
    totals: dict[tuple[int, int], float] = defaultdict(float)
    marked: set[tuple[int, int]] = set()
    for offset, row in enumerate(body):
        day = start + timedelta(days=offset)
        m, d, y = (int(p) for p in re.split(r"[-/]", row[0]))
        if (y, m, d) != (day.year, day.month, day.day):
            raise ValueError(f"Daily file row {offset + 2}: {row[0]} is not {day.isoformat()}.")
        for col, cell in enumerate(row[1:]):
            value = float(cell)
            if value == MISSING:
                marked.add((col, day.year))
            else:
                totals[(col, day.year)] += value
    empty = {key for key, total in totals.items() if total == 0}
    return empty, marked


def _value(cell: str) -> float | None:
    cell = cell.strip()
    if cell in ("", "NA"):
        return None
    value = float(cell)
    return round(value, 2)


def build(src: Path) -> dict[str, Any]:
    with zipfile.ZipFile(src) as archive:
        daily = _rows(archive, DAILY)
        header = [h.strip() for h in daily[0][1:]]
        ids = _site_ids(header)
        empty, marked = _daily_flags(daily)
        years: list[int] | None = None
        metrics = []
        for spec in METRICS:
            rows = _rows(archive, spec["file"])
            if [h.strip() for h in rows[0][1:]] != header:
                raise ValueError(f"{spec['file']}: columns differ from the daily file.")
            file_years = [int(r[0]) for r in rows[1:]]
            if years is None:
                years = file_years
            elif file_years != years:
                raise ValueError(f"{spec['file']}: years differ from the other indices.")
            values: dict[str, list[float | None]] = {}
            for col, site_id in enumerate(ids):
                series = []
                for row, year in zip(rows[1:], years, strict=True):
                    blank = (col, year) in empty or (
                        spec["key"] in USES_ALL_DAYS and (col, year) in marked
                    )
                    series.append(None if blank else _value(row[col + 1]))
                values[str(site_id)] = series
            metrics.append({k: spec[k] for k in ("key", "label", "unit", "description")})
            metrics[-1]["values"] = values
    assert years is not None
    nulled = sorted({(header[c], y) for c, y in empty})
    return {
        "theme": THEME,
        "source": "Daily precipitation for each Ramsar Site, 1951–2025, and the extreme "
        "indices computed from it, supplied by the project team (2026-10-14)",
        "baseline": "Percentile thresholds from each site's wet days (≥ 2.5 mm), 1951–2025",
        "method": (
            "Annual ETCCDI-style indices per site. Values are shown as supplied. "
            f"No value is shown for {len(nulled)} site-years without input data (every day "
            "0 mm), and for PRCPTOT, CDD and CWD in site-years whose daily input has a "
            f"missing day ({len(marked)} site-years)."
        ),
        "updated": "2026-10-05",
        "years": years,
        "metrics": metrics,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    args = parser.parse_args(argv)

    dataset = build(args.src)
    raw = (json.dumps(dataset, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    result = validate_climate_dataset(raw, THEME)
    if not result.ok:
        print("\n".join(result.errors), file=sys.stderr)
        return 1
    target = publish_climate_file(raw, THEME)
    summary = result.summary or {}
    print(
        f"{target}: {len(dataset['metrics'])} indices, {summary.get('siteCount')} sites, "
        f"{summary.get('years')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
