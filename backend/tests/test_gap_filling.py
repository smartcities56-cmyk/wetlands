"""GEE time-series steps on plain values: windows, scale, gap filling and statistics."""

from datetime import date, timedelta

import pytest

from app.processing.water_quality import gap_filling
from app.processing.water_quality.gap_filling import Row
from app.processing.water_quality.methodology import WINDOWS
from app.services.copernicus import statistics

FIVE = WINDOWS["5-day"]
START = date(2024, 1, 1)


def _rows(values: list[float | None], lead: int = 0) -> list[Row]:
    rows = []
    for i, v in enumerate(values):
        a = START + timedelta(days=5 * (i - lead))
        row = Row(a, a + timedelta(days=5), 1, i < lead)
        if v is not None:
            row.value, row.source = v, "observed"
        rows.append(row)
    return rows


# --- windows and scale (GEE buildWindowStarts, lookbackSteps, seriesScale) ---


def test_five_day_windows_with_lookback():
    windows = statistics.build_windows(date(2023, 11, 1), date(2023, 11, 12), FIVE)
    # 90 days / 5 = 18 lookback windows, then ceil(11 / 5) = 3 windows.
    assert len(windows) == 21
    assert windows[0].start == date(2023, 11, 1) - timedelta(days=90)
    assert windows[18].start == date(2023, 11, 1)
    assert windows[-1] == statistics.Window(date(2023, 11, 11), date(2023, 11, 16))
    assert all(a.end == b.start for a, b in zip(windows, windows[1:], strict=False))


def test_monthly_windows_ceil_part_months():
    monthly = WINDOWS["monthly"]
    windows = statistics.build_windows(date(2023, 11, 1), date(2024, 1, 15), monthly)
    assert [w.start for w in windows] == [
        date(2023, 8, 1),
        date(2023, 9, 1),
        date(2023, 10, 1),  # ceil(90 / 30) = 3 lookback months
        date(2023, 11, 1),
        date(2023, 12, 1),
        date(2024, 1, 1),  # part month counts
    ]
    assert statistics.window_count(date(2023, 11, 1), date(2024, 1, 1), monthly) == 2
    assert statistics.add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)


def test_series_scale():
    assert statistics.series_scale_m(10) == 20  # never finer than 20 m
    assert statistics.series_scale_m(116_500) == 241  # sqrt(1.165e9 / 20000) = 241.35
    assert statistics.series_scale_m(1600) == 28  # sqrt(800) = 28.28


def test_window_chunks_are_about_a_year_and_contiguous():
    windows = statistics.build_windows(date(2023, 11, 1), date(2026, 10, 30), FIVE)
    chunks = statistics.window_chunks(windows)
    assert sum(len(c) for c in chunks) == len(windows)
    assert all((c[-1].end - c[0].start).days <= 366 for c in chunks)
    assert all(a[-1].end == b[0].start for a, b in zip(chunks, chunks[1:], strict=False))


def test_minus_years_clamps_leap_day():
    assert gap_filling.minus_years(date(2024, 2, 29), 1) == date(2023, 2, 28)
    assert gap_filling.minus_years(date(2024, 3, 6), 3) == date(2021, 3, 6)


# --- steps 1 and 2 ---


def test_init_rows_prefers_own_window_then_wide():
    windows = [
        (START, START + timedelta(days=5)),
        (START + timedelta(days=5), START + timedelta(days=10)),
    ]
    own = {START: 0.1, START + timedelta(days=5): None}
    wide = {START + timedelta(days=5): 0.3}
    rows = gap_filling.init_rows(windows, own, wide, {START: 2}, START)
    assert [(r.value, r.source, r.scenes) for r in rows] == [(0.1, "observed", 2), (0.3, "wide", 0)]
    assert not rows[0].lead
    assert gap_filling.init_rows(windows, {}, {}, None, START)[0].scenes is None


# --- step 3 ---


def test_interpolation_only_between_close_anchors():
    rows = _rows([0.0, None, None, 0.3, None, None, None, None, None, None, 0.9])
    gap_filling.interpolate_rows(rows)
    assert [r.value for r in rows[:4]] == pytest.approx([0.0, 0.1, 0.2, 0.3])
    assert rows[1].source == "interpolated"
    # 0.3 -> 0.9 anchors are 35 days apart (> 30): not interpolated.
    assert all(r.value is None for r in rows[4:10])


def test_lookback_rows_are_anchors():
    rows = _rows([0.2, None, 0.4], lead=1)
    gap_filling.interpolate_rows(rows)
    assert rows[1].value == pytest.approx(0.3)


# --- step 4 ---


def test_seasonal_targets_include_anchors_and_skip_lead():
    rows = _rows([None, 0.1, None, None, 0.5, None], lead=1)
    assert gap_filling.seasonal_targets(rows) == [1, 2, 3, 4, 5]


def test_seasonal_fill_offsets_climatology_to_join_real_values():
    rows = _rows([0.5, None, None, None, 0.8])
    previous = {
        0: [0.4, 0.3, None],  # median 0.35 -> offset +0.15
        1: [0.2, 0.2, 0.2],
        2: [0.3, None, None],
        3: [None, None, None],  # no climatology: stays empty
        4: [0.6],  # offset +0.2
    }
    gap_filling.apply_seasonal(rows, previous)
    assert rows[1].value == pytest.approx(0.2 + 0.15 + 0.25 * 0.05)
    assert rows[2].value == pytest.approx(0.3 + 0.175)
    assert rows[1].source == rows[2].source == "seasonal"
    assert rows[3].value is None


def test_seasonal_fill_one_anchor_constant_offset_and_clamp():
    rows = _rows([None, None, 0.9])
    gap_filling.apply_seasonal(rows, {0: [0.5], 1: [0.95], 2: [0.1]})
    assert rows[0].value == 1.0  # 0.5 + 0.8 clamped to the index range
    assert rows[1].value == 1.0


# --- step 5 and statistics ---


def test_copy_nearest_ties_go_to_earlier_and_skip_lead():
    rows = _rows([None, 0.1, None, 0.3, None], lead=1)
    gap_filling.copy_nearest(rows)
    assert rows[0].value is None  # lead window is never filled
    assert rows[2].value == 0.1 and rows[2].source == "copied"  # equidistant: earlier wins
    assert rows[4].value == 0.3


def test_summary_population_stddev_and_counts():
    rows = _rows([0.1, 0.2, 0.3, 0.6])
    rows[1].source, rows[3].source = "wide", "copied"
    summary = gap_filling.summarize(rows)
    assert summary.mean == pytest.approx(0.3)
    assert summary.median == pytest.approx(0.25)
    assert summary.st_dev == pytest.approx(0.187083, abs=1e-6)
    assert (summary.min, summary.max, summary.total) == (0.1, 0.6, 4)
    assert summary.counts == {
        "observed": 2,
        "wide": 1,
        "interpolated": 0,
        "seasonal": 0,
        "copied": 1,
    }
    assert gap_filling.summarize(_rows([None, None])) is None
