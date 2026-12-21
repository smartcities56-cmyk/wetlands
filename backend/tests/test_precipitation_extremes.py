"""Precipitation extremes dataset built from the team-supplied indices archive."""

import json

import pytest

from app.core.config import BACKEND_DIR, settings
from app.services.datasets.climate import ramsar_site_ids, validate_climate_dataset
from app.tools import import_precipitation_extremes as tool

SITES_FILE = BACKEND_DIR.parent / "frontend" / "data" / "ramsar-sites.json"


@pytest.fixture(scope="module")
def dataset():
    original = settings.RAMSAR_SITES_FILE
    settings.RAMSAR_SITES_FILE = SITES_FILE
    try:
        yield tool.build(tool.DEFAULT_SRC)
    finally:
        settings.RAMSAR_SITES_FILE = original


def series(dataset, key, site_id):
    metric = next(m for m in dataset["metrics"] if m["key"] == key)
    return dict(zip(dataset["years"], metric["values"][str(site_id)], strict=True))


def test_all_sites_and_indices_pass_the_upload_validator(dataset, monkeypatch):
    monkeypatch.setattr(settings, "RAMSAR_SITES_FILE", SITES_FILE)
    ramsar_site_ids.cache_clear()
    raw = json.dumps(dataset).encode()
    result = validate_climate_dataset(raw, "precipitation-extremes")
    ramsar_site_ids.cache_clear()
    assert result.ok, result.errors
    assert dataset["years"] == list(range(1951, 2026))
    assert [m["key"] for m in dataset["metrics"]] == [
        "r95p",
        "r99p",
        "rx1day",
        "r10mm",
        "sdii",
        "prcptot",
        "cdd",
        "cwd",
    ]
    assert all(len(m["values"]) == 101 for m in dataset["metrics"])


def test_values_are_as_supplied_and_names_are_mapped(dataset):
    assert series(dataset, "rx1day", 229)[2020] == 59.0  # Chilika Lake, 59.00396238
    # CSV names that differ from the portal's site names.
    assert series(dataset, "prcptot", 1161)[2000] is not None  # "Ropar Lake"
    assert series(dataset, "prcptot", 1213)[2000] is not None  # "Tsomoriri Lake"


def test_years_without_input_data_are_null_not_zero(dataset):
    # Pala Wetland: every day 0 mm in 1951-2008, 2011 and 2012 (no input data).
    for key in ("r95p", "rx1day", "cdd", "prcptot"):
        pala = series(dataset, key, 2484)
        assert pala[1951] is None and pala[2012] is None
        assert pala[2013] is not None


def test_missing_day_marker_blanks_only_the_indices_it_corrupts(dataset):
    # Chhari Dhand and Khijadia each have one -999 day in 2023: the supplied PRCPTOT
    # includes it as a value (negative totals), as do CDD and CWD.
    for site_id in (2588, 2464):
        for key in ("prcptot", "cdd", "cwd"):
            assert series(dataset, key, site_id)[2023] is None
        for key in ("r95p", "rx1day", "r10mm"):
            assert series(dataset, key, site_id)[2023] is not None
    assert all(
        v is None or v >= 0 for m in dataset["metrics"] for s in m["values"].values() for v in s
    )
