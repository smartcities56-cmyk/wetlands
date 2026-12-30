"""Validation and publication of climate indicator datasets.

The rules mirror the portal's loader (frontend/lib/data/climate.ts) and the
format document (frontend/data/climate/README.md): a file that passes here is
guaranteed to load on the site.
"""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeGuard

from app.core.config import settings

CLIMATE_THEMES: dict[str, str] = {
    "wetland-drought": "Wetland Drought",
    "precipitation-extremes": "Precipitation Extremes",
    "heat-waves": "Heat Waves",
    "cold-waves": "Cold Waves",
}

# Stop reporting after this many problems: enough to fix a file, not a flood.
_MAX_ERRORS = 50


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    summary: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


@lru_cache
def ramsar_site_ids(path: Path | None = None) -> frozenset[str]:
    """Official Ramsar Site numbers (as strings) from the portal's site list."""
    source = path or settings.RAMSAR_SITES_FILE
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    return frozenset(str(site["id"]) for site in data["sites"])


def _is_non_empty_str(value: Any) -> TypeGuard[str]:
    return isinstance(value, str) and value.strip() != ""


def validate_climate_dataset(raw: bytes, theme: str) -> ValidationResult:
    result = ValidationResult()
    errors = result.errors

    def add(message: str) -> None:
        if len(errors) < _MAX_ERRORS:
            errors.append(message)

    if theme not in CLIMATE_THEMES:
        add(f'Unknown theme "{theme}".')
        return result

    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        add("The file is not UTF-8 text.")
        return result
    except json.JSONDecodeError as exc:
        add(f"The file is not valid JSON (line {exc.lineno}, column {exc.colno}: {exc.msg}).")
        return result

    if not isinstance(data, dict):
        add("The top level of the file must be a JSON object.")
        return result

    if data.get("theme") != theme:
        add(f'"theme" must be "{theme}" for this upload (found {json.dumps(data.get("theme"))}).')
    for name in ("source", "baseline"):
        if not _is_non_empty_str(data.get(name)):
            add(f'"{name}" is required and must be non-empty text.')
    for name in ("method", "updated"):
        if name in data and not isinstance(data[name], str):
            add(f'"{name}" must be text if present.')

    years = data.get("years")
    if (
        not isinstance(years, list)
        or not years
        or not all(isinstance(y, int) and not isinstance(y, bool) for y in years)
    ):
        add('"years" must be a non-empty list of whole numbers.')
        years = None
    elif any(b <= a for a, b in zip(years, years[1:], strict=False)):
        add('"years" must be in increasing order without repeats.')

    metrics = data.get("metrics")
    if not isinstance(metrics, list) or not metrics:
        add('"metrics" must be a non-empty list.')
        return result

    known_ids = ramsar_site_ids()
    seen_keys: set[str] = set()
    covered_sites: set[str] = set()
    for i, metric in enumerate(metrics, start=1):
        where = f"metrics[{i}]"
        if not isinstance(metric, dict):
            add(f"{where} must be an object.")
            continue
        key = metric.get("key")
        if _is_non_empty_str(key):
            where = f'metric "{key}"'
            if key in seen_keys:
                add(f"{where} appears more than once.")
            seen_keys.add(key)
        for prop in ("key", "label", "unit"):
            if not _is_non_empty_str(metric.get(prop)):
                add(f'{where}: "{prop}" is required and must be non-empty text.')
        if "description" in metric and not isinstance(metric["description"], str):
            add(f'{where}: "description" must be text if present.')

        values = metric.get("values")
        if not isinstance(values, dict) or not values:
            add(f'{where}: "values" must be an object keyed by Ramsar Site number.')
            continue
        for site_id, series in values.items():
            if not site_id.isdigit() or site_id not in known_ids:
                add(f'{where}: "{site_id}" is not a Ramsar Site number in the portal\'s site list.')
                continue
            covered_sites.add(site_id)
            if not isinstance(series, list):
                add(f"{where}, site {site_id}: values must be a list.")
                continue
            if years is not None and len(series) != len(years):
                add(
                    f"{where}, site {site_id}: {len(series)} values for {len(years)} years "
                    "(use null for a missing year)."
                )
            for v in series:
                if v is None:
                    continue
                if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
                    add(f"{where}, site {site_id}: values must be numbers or null (found {v!r}).")
                    break

    if len(errors) >= _MAX_ERRORS:
        errors.append("Further problems were not listed. Fix the ones above and upload again.")
    if not errors:
        result.summary = {
            "source": data["source"],
            "baseline": data["baseline"],
            "years": [years[0], years[-1]] if years else None,
            "metrics": [{"key": m["key"], "label": m["label"], "unit": m["unit"]} for m in metrics],
            "siteCount": len(covered_sites),
        }
    return result


def publish_climate_file(raw: bytes, theme: str) -> Path:
    """Atomically writes the file the portal serves for `theme`."""
    target_dir = Path(settings.CLIMATE_PUBLISH_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{theme}.json"
    fd, tmp = tempfile.mkstemp(dir=target_dir, prefix=f".{theme}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return target


def unpublish_climate_file(theme: str) -> None:
    (Path(settings.CLIMATE_PUBLISH_DIR) / f"{theme}.json").unlink(missing_ok=True)


# --- CSV uploads ---------------------------------------------------------------
#
# A CSV has one row per site and year and one column per indicator, the same
# layout as the portal's CSV download, so a downloaded file can be edited and
# uploaded again:
#
#   ramsar_site_id,site_name,state,year,hw_events (events/year),hw_days (days/year)
#   2441,Lonar Lake,Maharashtra,2024,2,9
#
# Metric columns are "key (unit)" or just "key" when the theme's current dataset
# already defines the key. An empty cell is a missing value. Labels,
# descriptions, source, baseline and method carry over from the theme's
# published dataset unless given with the upload.

_SITE_COLUMNS = ("ramsar_site_id", "site_id", "ramsar_id", "ramsar_site_no", "site_no")
_YEAR_COLUMNS = ("year",)
# Descriptive columns of the download format; ignored on upload.
_IGNORED_COLUMNS = ("site_name", "name", "state", "district")
_HEADER = re.compile(r"^\s*([A-Za-z0-9_]+)\s*(?:\((.*)\))?\s*$")


def _decode_text(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Spreadsheet programs on Windows often save CSV in the ANSI code page.
        return raw.decode("cp1252", errors="replace")


def _norm(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


@dataclass
class CsvConversion:
    content: bytes | None = None
    errors: list[str] = field(default_factory=list)


def csv_to_climate_json(
    raw: bytes,
    theme: str,
    *,
    previous: dict[str, Any] | None = None,
    source: str | None = None,
    baseline: str | None = None,
    method: str | None = None,
) -> CsvConversion:
    """Builds the portal's JSON dataset from a CSV upload (validated afterwards)."""
    out = CsvConversion()
    errors = out.errors

    def add(message: str) -> bool:
        if len(errors) < _MAX_ERRORS:
            errors.append(message)
        return len(errors) < _MAX_ERRORS

    text = _decode_text(raw)
    if not text.strip():
        add("The CSV file is empty.")
        return out
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        add("The CSV file needs a header row and at least one data row.")
        return out

    header = rows[0]
    names = [_norm(h) for h in header]
    site_col = next((i for i, n in enumerate(names) if n in _SITE_COLUMNS), None)
    year_col = next((i for i, n in enumerate(names) if n in _YEAR_COLUMNS), None)
    if site_col is None:
        add('The CSV needs a "ramsar_site_id" column with the official Ramsar Site number.')
    if year_col is None:
        add('The CSV needs a "year" column.')
    if errors or site_col is None or year_col is None:
        return out

    prev_metrics = {m["key"]: m for m in (previous or {}).get("metrics", []) if "key" in m}
    metric_cols: list[tuple[int, dict[str, Any]]] = []
    seen: set[str] = set()
    for i, title in enumerate(header):
        if i in (site_col, year_col) or names[i] in _IGNORED_COLUMNS or not title.strip():
            continue
        match = _HEADER.match(title)
        if not match:
            add(
                f'Column "{title}": write metric columns as "key (unit)", '
                'e.g. "hw_days (days/year)".'
            )
            continue
        key, unit = match.group(1), (match.group(2) or "").strip()
        if key in seen:
            add(f'Column "{key}" appears more than once.')
            continue
        seen.add(key)
        known = prev_metrics.get(key, {})
        unit = unit or known.get("unit", "")
        if not unit:
            add(f'Column "{key}": add the unit in brackets, e.g. "{key} (days/year)".')
            continue
        metric: dict[str, Any] = {"key": key, "label": known.get("label") or key, "unit": unit}
        if known.get("description"):
            metric["description"] = known["description"]
        metric_cols.append((i, metric))
    if not metric_cols and not errors:
        add("The CSV has no indicator columns besides the site and year.")
    if errors:
        return out

    cells: dict[tuple[str, int], list[float | None]] = {}
    for line_no, row in enumerate(rows[1:], start=2):
        row = row + [""] * (len(header) - len(row))
        site = row[site_col].strip()
        year_text = row[year_col].strip()
        if site.endswith(".0"):
            site = site[:-2]
        if not site.isdigit():
            if not add(f'Row {line_no}: "{site}" is not a Ramsar Site number.'):
                break
            continue
        try:
            year = int(float(year_text))
        except ValueError:
            if not add(f'Row {line_no}: "{year_text}" is not a year.'):
                break
            continue
        if (site, year) in cells:
            if not add(f"Row {line_no}: site {site}, year {year} appears more than once."):
                break
            continue
        values: list[float | None] = []
        for i, metric in metric_cols:
            cell = row[i].strip()
            if cell == "" or cell.lower() in ("na", "nan", "null", "none", "-"):
                values.append(None)
                continue
            number: float | None
            try:
                number = float(cell)
            except ValueError:
                number = None
                if dialect.delimiter != ",":
                    # Semicolon CSV from a locale with a decimal comma.
                    try:
                        number = float(cell.replace(",", "."))
                    except ValueError:
                        number = None
            if number is None or not math.isfinite(number):
                add(f'Row {line_no}, column "{metric["key"]}": "{cell}" is not a number.')
                values.append(None)
                continue
            values.append(int(number) if number.is_integer() else number)
        cells[(site, year)] = values
    if errors:
        if len(errors) >= _MAX_ERRORS:
            errors.append("Further problems were not listed. Fix the ones above and upload again.")
        return out

    years = sorted({year for _, year in cells})
    index = {year: n for n, year in enumerate(years)}
    sites = sorted({site for site, _ in cells}, key=int)
    metrics = []
    for m, (_, metric) in enumerate(metric_cols):
        by_site: dict[str, list[float | None]] = {}
        for site in sites:
            series: list[float | None] = [None] * len(years)
            for year in years:
                row_values = cells.get((site, year))
                if row_values is not None:
                    series[index[year]] = row_values[m]
            by_site[site] = series
        metrics.append({**metric, "values": by_site})

    prev = previous or {}
    dataset: dict[str, Any] = {
        "theme": theme,
        "source": (source or "").strip() or prev.get("source", ""),
        "baseline": (baseline or "").strip() or prev.get("baseline", ""),
        "updated": datetime.now(UTC).date().isoformat(),
        "years": years,
        "metrics": metrics,
    }
    chosen_method = (method or "").strip() or prev.get("method")
    if chosen_method:
        dataset["method"] = chosen_method
    if not dataset["source"]:
        add("Enter the data source: this theme has no published dataset to take it from.")
    if not dataset["baseline"]:
        add(
            "Enter the baseline / reference period: this theme has no published dataset "
            "to take it from."
        )
    if not errors:
        out.content = json.dumps(dataset, ensure_ascii=False).encode("utf-8")
    return out


# --- Adding years to the published dataset ----------------------------------


def merge_climate_datasets(previous: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """The published dataset with the new file's values added on top.

    Used to add years (e.g. 2026) without re-uploading the whole record:
    - years are the union of both, in order;
    - a value in the new file sets that site and year (new or corrected);
      an empty value (null) in the new file leaves the published value as is;
    - metrics and sites only in one of the two are kept, with null where the
      other has no value;
    - source, baseline and method come from the new file (a CSV upload takes
      them from the published version unless typed in the upload form).
    Both inputs must already be valid datasets for the same theme.
    """
    years: list[int] = sorted(set(previous["years"]) | set(new["years"]))
    position = {year: i for i, year in enumerate(years)}

    def series_by_year(
        dataset: dict[str, Any], metric: dict[str, Any]
    ) -> dict[str, dict[int, Any]]:
        return {
            site: dict(zip(dataset["years"], values, strict=True))
            for site, values in metric["values"].items()
        }

    old_metrics = {m["key"]: m for m in previous["metrics"]}
    new_metrics = {m["key"]: m for m in new["metrics"]}
    order = list(old_metrics) + [k for k in new_metrics if k not in old_metrics]

    metrics = []
    for key in order:
        old, fresh = old_metrics.get(key), new_metrics.get(key)
        base = {k: v for k, v in (fresh or old or {}).items() if k != "values"}
        if old and fresh and "description" not in fresh and old.get("description"):
            base["description"] = old["description"]
        combined: dict[str, list[Any]] = {}
        old_values = series_by_year(previous, old) if old else {}
        new_values = series_by_year(new, fresh) if fresh else {}
        for site in sorted(set(old_values) | set(new_values), key=int):
            row: list[Any] = [None] * len(years)
            for year, value in old_values.get(site, {}).items():
                row[position[year]] = value
            for year, value in new_values.get(site, {}).items():
                if value is not None:
                    row[position[year]] = value
            combined[site] = row
        metrics.append({**base, "values": combined})

    merged: dict[str, Any] = {
        "theme": new["theme"],
        "source": new.get("source") or previous.get("source"),
        "baseline": new.get("baseline") or previous.get("baseline"),
        "updated": datetime.now(UTC).date().isoformat(),
        "years": years,
        "metrics": metrics,
    }
    method = new.get("method") or previous.get("method")
    if method:
        merged["method"] = method
    return merged
