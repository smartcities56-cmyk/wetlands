"""The four GEE indices: definitions, classes, evalscripts (run in Node) and palette rendering."""

import json
import shutil
import subprocess

import numpy as np
import pytest

from app.processing.water_quality.indices import INDICES, IndexKey
from app.processing.water_quality.raster import colorize
from app.services.copernicus.evalscripts import (
    PIXEL_CLOUD_MASKED,
    PIXEL_NO_DATA,
    PIXEL_UNDEFINED,
    PIXEL_VALID,
    map_evalscript,
    statistics_evalscript,
)

# Straight from the GEE script's INDICES object: bands, palette, legendLabels.
GEE_REFERENCE = {
    "NDCI": (("B5", "B4"), ["lightblue", "7CFC00", "808000", "006400"]),
    "NDTI": (("B4", "B3"), ["#00008B", "#A6CAE0", "red"]),
    "NDMI": (("B8", "B11"), ["#00008B", "#800080", "lightgreen", "darkgreen"]),
    "NDWI": (("B3", "B8"), ["green", "yellow", "blue"]),
}
SENTINEL_HUB_BANDS = {"B3": "B03", "B4": "B04", "B5": "B05", "B8": "B08", "B11": "B11"}


def test_exactly_the_four_gee_indices_in_gee_order():
    assert list(INDICES) == [IndexKey.NDCI, IndexKey.NDTI, IndexKey.NDMI, IndexKey.NDWI]


@pytest.mark.parametrize("key", list(GEE_REFERENCE))
def test_bands_palette_and_range_match_gee(key):
    index = INDICES[IndexKey(key)]
    (gee_a, gee_b), gee_palette = GEE_REFERENCE[key]
    assert (index.gee_band_a, index.gee_band_b) == (gee_a, gee_b)
    assert (index.band_a, index.band_b) == (SENTINEL_HUB_BANDS[gee_a], SENTINEL_HUB_BANDS[gee_b])
    assert list(index.gee_palette) == gee_palette
    assert (index.vis_min, index.vis_max) == (-1.0, 1.0)
    assert index.formula == f"({index.band_a} - {index.band_b}) / ({index.band_a} + {index.band_b})"
    # Legend: highest class first, class i in palette colour i (GEE updateLegend).
    assert [e.color for e in index.legend] == list(reversed(index.palette))
    assert [e.label for e in index.legend] == list(reversed(index.legend_labels))
    assert len(index.classes) == len(index.legend_labels)


def test_css_colour_names_resolved_to_hex():
    assert INDICES[IndexKey.NDCI].palette[0] == "#ADD8E6"  # lightblue
    assert INDICES[IndexKey.NDTI].palette[2] == "#FF0000"  # red
    assert INDICES[IndexKey.NDWI].palette == ("#008000", "#FFFF00", "#0000FF")  # green, ...
    assert INDICES[IndexKey.NDMI].palette[2:] == ("#90EE90", "#006400")  # lightgreen, darkgreen


def test_status_classes_and_ranges_match_gee():
    ndci, ndmi = INDICES[IndexKey.NDCI], INDICES[IndexKey.NDMI]
    assert [ndci.class_range(i) for i in range(4)] == ["≤ 0", "0 – 0.25", "0.25 – 0.5", "> 0.5"]
    assert ndmi.class_range(0) == "≤ −0.5" and ndmi.class_range(1) == "−0.5 – 0"
    # First class whose max >= mean (boundaries belong to the lower class).
    assert [ndci.classify(v).name for v in (-0.2, 0, 0.1, 0.25, 0.4, 0.9)] == [
        "MINIMAL",
        "MINIMAL",
        "LOW",
        "LOW",
        "MODERATE",
        "HIGH",
    ]
    assert INDICES[IndexKey.NDTI].classify(0.3).name == "HIGH"


def _run_node(script: str, pixels: list) -> list:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js not available to execute evalscripts")
    program = f"{script}\nconsole.log(JSON.stringify({json.dumps(pixels)}.map(evaluatePixel)));"
    result = subprocess.run([node, "-e", program], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


@pytest.mark.parametrize("key", list(GEE_REFERENCE))
def test_map_evalscript_keeps_most_recent_valid_sample(key):
    index = INDICES[IndexKey(key)]
    a, b = index.band_a, index.band_b

    def sample(va=3000, vb=1000, scl=6, cld=0, snw=0, data=1):
        return {a: va, b: vb, "SCL": scl, "CLD": cld, "SNW": snw, "dataMask": data}

    pixels = [  # one pixel per entry; samples newest first
        [sample(va=1000, vb=3000), sample()],  # newest valid wins
        [sample(scl=3), sample(scl=10), sample()],  # shadow and cirrus masked -> older
        [sample(cld=100), sample(snw=5), sample(cld=99, snw=4)],  # probability thresholds
        [sample(scl=8), sample(scl=9)],  # SCL cloud classes are not in the map mask
        [sample(cld=100)],  # only masked samples
        [sample(va=0, vb=0), sample(cld=100)],  # undefined ratio
        [sample(data=0)],  # no data
        [],  # no acquisition at all
    ]
    out = _run_node(map_evalscript(index), pixels)
    assert out[0] == [pytest.approx(-0.5), PIXEL_VALID]
    assert out[1] == [pytest.approx(0.5), PIXEL_VALID]
    assert out[2] == [pytest.approx(0.5), PIXEL_VALID]
    assert out[3] == [pytest.approx(0.5), PIXEL_VALID]
    assert out[4] == [None, PIXEL_CLOUD_MASKED]  # NaN serializes as null
    assert out[5] == [None, PIXEL_UNDEFINED]
    assert out[6] == [None, PIXEL_NO_DATA]
    assert out[7] == [None, PIXEL_NO_DATA]


@pytest.mark.parametrize("key", list(GEE_REFERENCE))
def test_statistics_evalscript_is_median_of_valid_samples(key):
    index = INDICES[IndexKey(key)]
    a, b = index.band_a, index.band_b

    def sample(va, vb, scl=4, data=1):
        return {a: va, b: vb, "SCL": scl, "dataMask": data}

    pixels = [
        [sample(3000, 1000), sample(1000, 3000), sample(1000, 1000)],  # 0.5, -0.5, 0 -> 0
        [sample(3000, 1000), sample(1000, 1000)],  # even count: mean of the middle two
        # every masked SCL class is dropped, as is a + b == 0 and no data
        [sample(3000, 1000, scl=c) for c in (0, 1, 3, 8, 9, 10, 11)]
        + [sample(0, 0), sample(1000, 3000, data=0), sample(1000, 3000, scl=5)],
        [sample(3000, 1000, scl=3)],
    ]
    out = _run_node(statistics_evalscript(index), pixels)
    assert out[0] == {"index": [pytest.approx(0.0)], "dataMask": [1]}
    assert out[1] == {"index": [pytest.approx(0.25)], "dataMask": [1]}
    assert out[2] == {"index": [pytest.approx(-0.5)], "dataMask": [1]}
    assert out[3] == {"index": [None], "dataMask": [0]}


@pytest.mark.parametrize("key", list(GEE_REFERENCE))
def test_evalscripts_are_multitemporal_dn(key):
    for script in (
        map_evalscript(INDICES[IndexKey(key)]),
        statistics_evalscript(INDICES[IndexKey(key)]),
    ):
        assert 'mosaicking: "ORBIT"' in script
        assert 'units: "DN"' in script


def test_colorize_matches_gee_palette_interpolation():
    ndti = INDICES[IndexKey.NDTI]  # 00008B at -1, A6CAE0 at 0, red at +1
    values = np.array([[-1.0, 0.0, 1.0, -5.0, 5.0, -0.5, np.nan]], dtype=np.float32)
    rgba = colorize(values, ndti)[0]
    assert tuple(rgba[0]) == (0x00, 0x00, 0x8B, 255)
    assert tuple(rgba[1]) == (0xA6, 0xCA, 0xE0, 255)
    assert tuple(rgba[2]) == (255, 0, 0, 255)
    assert tuple(rgba[3]) == (0x00, 0x00, 0x8B, 255)  # clamped below min
    assert tuple(rgba[4]) == (255, 0, 0, 255)  # clamped above max
    # Halfway between 00008B and A6CAE0.
    assert tuple(rgba[5]) == (83, 101, 182, 255)
    assert rgba[6][3] == 0  # no value -> transparent


def test_colorize_four_stop_palette_positions():
    ndci = INDICES[IndexKey.NDCI]  # stops at -1, -1/3, 1/3, 1
    rgba = colorize(np.array([[-1 / 3, 1 / 3]], dtype=np.float32), ndci)[0]
    assert tuple(rgba[0][:3]) == (0x7C, 0xFC, 0x00)
    assert tuple(rgba[1][:3]) == (0x80, 0x80, 0x00)
