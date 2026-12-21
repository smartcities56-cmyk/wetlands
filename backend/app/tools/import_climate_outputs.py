"""Publish the team-supplied heat wave, cold wave and wetland drought outputs.

    python -m app.tools.import_climate_outputs [--theme heat-waves|cold-waves|wetland-drought]

Input (backend/data, supplied 2026-10-14, definitions in 'Indices Terminology.docx'):
- Heatwave_Outputs_Apr-Jun.zip: per site and year (1951-2025), April-June heat waves:
  >= 3 consecutive days with Tmax above the site's 90th percentile (Apr-Jun, 1991-2020);
- Coldwave_Outputs_Nov-Feb.zip: per site and winter (Dec-Feb, labelled by its Jan-Feb year,
  1952-2025): >= 2 consecutive days with Tmin below the site's 10th percentile (1991-2020);
- Drought_Duration_Frequency_Severity_Outputs.zip: per site and year (1951-2025), Wetland
  Drought Index (WDI, multi-scale SPI) drought months, events and months per severity class.
Output: CLIMATE_PUBLISH_DIR/<theme>.json, checked with the admin upload validator.

Values are published as supplied, never recomputed. The supplied heat-wave intensity is 0.0
in years without a heat wave (checked: exactly the years with no event); that is published
as null, since 0 degrees C is not a heat-wave temperature. Cold-wave intensity is already
blank in years without a cold wave.
"""

import argparse
import csv
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

from app.core.config import BACKEND_DIR, settings
from app.services.datasets.climate import publish_climate_file, validate_climate_dataset
from app.tools.import_precipitation_extremes import NAME_ALIASES, _norm

DATA = BACKEND_DIR / "data"
SUPPLIED = "2026-10-14"
# Column names in these files that differ from the portal's site names (beyond
# underscores, case and punctuation, which _norm ignores).
EXTRA_ALIASES = {"hokerawetland29": "Hokera Wetland"}

HEAT = "Heatwave_Outputs_Apr-Jun.zip"
COLD = "Coldwave_Outputs_Nov-Feb.zip"
DROUGHT = "Drought_Duration_Frequency_Severity_Outputs.zip"
DROUGHT_DIR = "Drought_Duration_Frequency_Severity_Outputs/"


def _wave_file(kind: str, period: str, quantity: str) -> str:
    scope = "Seasonal" if "-" in period else "Monthly"
    return f"Combined_All_Sites/{quantity}/{period}_{scope}_{kind}_{quantity}_for_101_Sites.csv"


# theme -> (archive, metric specs, dataset text). A spec names the supplied file and how
# its cells are read: "zero_is_none" publishes 0 as null.
THEMES: dict[str, dict[str, Any]] = {
    "heat-waves": {
        "archive": HEAT,
        "source": "Daily maximum temperature per Ramsar Site, heat-wave outputs for "
        f"April–June supplied by the project team ({SUPPLIED})",
        "baseline": "1991–2020 (90th percentile of April–June daily maximum temperature)",
        "method": "Seasonal (April–June) heat-wave counts per site and year, as supplied. "
        "No intensity is shown in a year without a heat wave.",
        "metrics": [
            (
                "hw_events",
                "Heat-wave events",
                "events/year",
                "Apr-Jun",
                "Frequency",
                False,
                "Number of heat waves between April and June.",
            ),
            (
                "hw_days",
                "Heat-wave days",
                "days/year",
                "Apr-Jun",
                "Duration",
                False,
                "Number of days between April and June that belong to a heat wave.",
            ),
            (
                "hw_intensity",
                "Peak heat-wave temperature",
                "°C",
                "Apr-Jun",
                "Intensity",
                True,
                "Highest daily maximum temperature reached during the year's heat waves.",
            ),
            (
                "hw_days_apr",
                "Heat-wave days in April",
                "days/year",
                "April",
                "Duration",
                False,
                None,
            ),
            ("hw_days_may", "Heat-wave days in May", "days/year", "May", "Duration", False, None),
            ("hw_days_jun", "Heat-wave days in June", "days/year", "June", "Duration", False, None),
        ],
        "kind": "Heatwave",
    },
    "cold-waves": {
        "archive": COLD,
        "source": "Daily minimum temperature per Ramsar Site, cold-wave outputs for "
        f"December–February supplied by the project team ({SUPPLIED})",
        "baseline": "1991–2020 (10th percentile of December–February daily minimum temperature)",
        "method": "Winter (December–February) cold-wave counts per site, as supplied. Each "
        "winter is labelled by the year of its January and February (2025 = December 2024 to "
        "February 2025). No intensity is shown in a winter without a cold wave.",
        "metrics": [
            (
                "cw_events",
                "Cold-wave events",
                "events/winter",
                "Dec-Feb",
                "Frequency",
                False,
                "Number of cold waves between December and February.",
            ),
            (
                "cw_days",
                "Cold-wave days",
                "days/winter",
                "Dec-Feb",
                "Duration",
                False,
                "Number of days between December and February that belong to a cold wave.",
            ),
            (
                "cw_intensity",
                "Lowest cold-wave temperature",
                "°C",
                "Dec-Feb",
                "Intensity",
                False,
                "Lowest daily minimum temperature reached during the winter's cold waves.",
            ),
            (
                "cw_days_dec",
                "Cold-wave days in December",
                "days/winter",
                "December",
                "Duration",
                False,
                None,
            ),
            (
                "cw_days_jan",
                "Cold-wave days in January",
                "days/winter",
                "January",
                "Duration",
                False,
                None,
            ),
            (
                "cw_days_feb",
                "Cold-wave days in February",
                "days/winter",
                "February",
                "Duration",
                False,
                None,
            ),
        ],
        "kind": "Coldwave",
    },
    "wetland-drought": {
        "archive": DROUGHT,
        "source": "Wetland Drought Index (WDI) per Ramsar Site, drought duration, frequency "
        f"and severity outputs supplied by the project team ({SUPPLIED})",
        "baseline": "Multi-scale SPI, Indian drought classes (WDI)",
        "method": "Annual drought counts per site, as supplied. A drought event is counted in "
        "the year it starts, so a year can have drought months without a new event. "
        "The four severity classes can add up to fewer months than the drought months, as "
        "supplied.",
        "metrics": [
            (
                "drought_months",
                "Drought months",
                "months/year",
                "Duration.csv",
                None,
                False,
                "Months of the year in drought (WDI above 0).",
            ),
            (
                "drought_events",
                "Drought events",
                "events/year",
                "Frequency.csv",
                None,
                False,
                "Number of drought events starting in the year.",
            ),
            (
                "drought_mild",
                "Mild drought months",
                "months/year",
                "Severity/Mild.csv",
                None,
                False,
                "Months in mild drought: 0 < WDI ≤ 2.",
            ),
            (
                "drought_moderate",
                "Moderate drought months",
                "months/year",
                "Severity/Moderate.csv",
                None,
                False,
                "Months in moderate drought: 2 < WDI ≤ 4.",
            ),
            (
                "drought_severe",
                "Severe drought months",
                "months/year",
                "Severity/Severe.csv",
                None,
                False,
                "Months in severe drought: 4 < WDI ≤ 6.",
            ),
            (
                "drought_extreme",
                "Extreme drought months",
                "months/year",
                "Severity/Extreme.csv",
                None,
                False,
                "Months in extreme drought: WDI > 6.",
            ),
        ],
    },
}


def _site_ids(header: list[str]) -> list[int]:
    sites = json.loads(Path(settings.RAMSAR_SITES_FILE).read_text(encoding="utf-8"))["sites"]
    by_name = {_norm(s["name"]): s["id"] for s in sites}
    for alias, name in {**NAME_ALIASES, **EXTRA_ALIASES}.items():
        by_name[alias] = by_name[_norm(name)]
    unknown = [h for h in header if _norm(h) not in by_name]
    if unknown:
        raise ValueError(f"Wetland names not in the portal's site list: {unknown}")
    ids = [by_name[_norm(h)] for h in header]
    if len(set(ids)) != len(ids):
        raise ValueError("Two columns map to the same Ramsar site.")
    return ids


def _read(archive: zipfile.ZipFile, name: str) -> tuple[list[int], list[int], list[list[str]]]:
    rows = list(csv.reader(io.StringIO(archive.read(name).decode("utf-8-sig"))))
    ids = _site_ids([h.strip() for h in rows[0][1:]])
    return ids, [int(r[0]) for r in rows[1:]], [r[1:] for r in rows[1:]]


def _cell(cell: str, zero_is_none: bool) -> float | None:
    cell = cell.strip()
    if cell in ("", "NA", "NaN"):
        return None
    value = round(float(cell), 2)
    return None if zero_is_none and value == 0 else value


def build(theme: str, src_dir: Path = DATA) -> dict[str, Any]:
    spec = THEMES[theme]
    years: list[int] | None = None
    metrics = []
    with zipfile.ZipFile(src_dir / spec["archive"]) as archive:
        for key, label, unit, part, quantity, zero_is_none, description in spec["metrics"]:
            name = _wave_file(spec["kind"], part, quantity) if quantity else DROUGHT_DIR + part
            ids, file_years, body = _read(archive, name)
            if years is None:
                years = file_years
            elif file_years != years:
                raise ValueError(f"{name}: years differ from the other files.")
            values = {
                str(site_id): [_cell(row[col], zero_is_none) for row in body]
                for col, site_id in enumerate(ids)
            }
            metric: dict[str, Any] = {"key": key, "label": label, "unit": unit}
            if description:
                metric["description"] = description
            metric["values"] = values
            metrics.append(metric)
    assert years is not None
    return {
        "theme": theme,
        "source": spec["source"],
        "baseline": spec["baseline"],
        "method": spec["method"],
        "updated": SUPPLIED,
        "years": years,
        "metrics": metrics,
    }


def publish(theme: str, src_dir: Path = DATA) -> str:
    raw = json.dumps(build(theme, src_dir), ensure_ascii=False, separators=(",", ":")) + "\n"
    result = validate_climate_dataset(raw.encode(), theme)
    if not result.ok:
        raise ValueError(f"{theme}: " + "; ".join(result.errors))
    target = publish_climate_file(raw.encode(), theme)
    summary = result.summary or {}
    return f"{target}: {summary.get('siteCount')} sites, {summary.get('years')}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--theme", choices=sorted(THEMES))
    parser.add_argument("--src", type=Path, default=DATA)
    args = parser.parse_args(argv)
    for theme in [args.theme] if args.theme else list(THEMES):
        print(publish(theme, args.src))
    return 0


if __name__ == "__main__":
    sys.exit(main())
