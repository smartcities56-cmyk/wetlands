"""Heat wave, cold wave and wetland drought datasets built from the supplied archives."""

import json

import pytest

from app.core.config import BACKEND_DIR, settings
from app.services.datasets.climate import ramsar_site_ids, validate_climate_dataset
from app.tools import import_climate_outputs as tool

SITES_FILE = BACKEND_DIR.parent / "frontend" / "data" / "ramsar-sites.json"
AGHANASHINI, ASAN, HOKERA = 2534, 2437, 1570


@pytest.fixture(scope="module")
def datasets():
    original = settings.RAMSAR_SITES_FILE
    settings.RAMSAR_SITES_FILE = SITES_FILE
    try:
        yield {theme: tool.build(theme) for theme in tool.THEMES}
    finally:
        settings.RAMSAR_SITES_FILE = original


def value(dataset, key, site_id, year):
    metric = next(m for m in dataset["metrics"] if m["key"] == key)
    return metric["values"][str(site_id)][dataset["years"].index(year)]


@pytest.mark.parametrize("theme", sorted(tool.THEMES))
def test_every_theme_covers_all_sites_and_passes_the_validator(datasets, theme, monkeypatch):
    monkeypatch.setattr(settings, "RAMSAR_SITES_FILE", SITES_FILE)
    ramsar_site_ids.cache_clear()
    result = validate_climate_dataset(json.dumps(datasets[theme]).encode(), theme)
    ramsar_site_ids.cache_clear()
    assert result.ok, result.errors
    assert all(len(m["values"]) == 101 for m in datasets[theme]["metrics"])


def test_heat_waves_as_supplied_with_no_intensity_without_an_event(datasets):
    heat = datasets["heat-waves"]
    assert heat["years"] == list(range(1951, 2026))
    assert value(heat, "hw_events", ASAN, 1951) == 3
    assert value(heat, "hw_days", ASAN, 1951) == 14
    assert value(heat, "hw_intensity", ASAN, 1951) == 39.02
    # Supplied as 0.0 in a year without a heat wave: published as no value.
    assert value(heat, "hw_events", AGHANASHINI, 1951) == 0
    assert value(heat, "hw_intensity", AGHANASHINI, 1951) is None


def test_cold_waves_are_labelled_by_winter_and_map_misspelt_names(datasets):
    cold = datasets["cold-waves"]
    assert cold["years"] == list(range(1952, 2026))  # Dec 1951-Feb 1952 is winter 1952
    assert value(cold, "cw_days", AGHANASHINI, 1952) == 6
    assert value(cold, "cw_intensity", AGHANASHINI, 1952) == 14.85
    assert value(cold, "cw_intensity", ASAN, 1952) is None  # blank: no cold wave
    # "Hokera Wetland29" in the supplied files.
    assert str(HOKERA) in cold["metrics"][0]["values"]


def test_drought_counts_as_supplied(datasets):
    drought = datasets["wetland-drought"]
    assert drought["years"] == list(range(1951, 2026))
    assert value(drought, "drought_months", AGHANASHINI, 1951) == 4
    assert value(drought, "drought_events", AGHANASHINI, 1951) == 1
    assert [m["key"] for m in drought["metrics"]][2:] == [
        "drought_mild",
        "drought_moderate",
        "drought_severe",
        "drought_extreme",
    ]
