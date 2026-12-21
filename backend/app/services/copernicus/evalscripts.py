"""Evalscript generators for the four GEE indices.

Both scripts compute exactly (a - b) / (a + b) from the shared index table and
are multi-temporal (mosaicking ORBIT: one sample per orbit pass, newest first).
Nothing is clamped or rescaled here; a sample gives no index value where it is
Sentinel Hub no-data, masked by the cloud rules, or where a + b = 0 (the ratio
is undefined).

- Map (GEE buildIndexComposite): each pixel takes its most recent valid sample.
- Statistics (GEE windowMean): each pixel takes the median of its valid samples
  in the aggregation interval; the Statistical API then averages over the ROI.
"""

import json

from app.processing.water_quality.indices import IndexDefinition
from app.processing.water_quality.methodology import (
    INPUT_UNITS,
    MAP_MASK_SCL_CLASSES,
    MAP_MAX_CLOUD_PROBABILITY,
    MAP_MAX_SNOW_PROBABILITY,
    SERIES_MASK_SCL_CLASSES,
)

# Values of the second band of the map raster.
PIXEL_NO_DATA = 0  # outside the ROI or no Sentinel-2 data in the period
PIXEL_VALID = 1
PIXEL_CLOUD_MASKED = 2  # every sample with data was masked by the cloud rules
PIXEL_UNDEFINED = 3  # unmasked samples exist, but a + b == 0 in all of them


def map_evalscript(index: IndexDefinition) -> str:
    """Process API: FLOAT32 [index value (NaN if none), pixel status]."""
    a, b = index.band_a, index.band_b
    return f"""//VERSION=3
// {index.key}: {index.formula}  (GEE: {index.gee_expression})
// Most recent valid observation per pixel (GEE: sort('system:time_start').mosaic()).
const SCL_MASKED = {json.dumps(list(MAP_MASK_SCL_CLASSES))};

function setup() {{
  return {{
    input: [{{ bands: ["{a}", "{b}", "CLD", "SNW", "SCL", "dataMask"], units: "{INPUT_UNITS}" }}],
    output: {{ bands: 2, sampleType: "FLOAT32" }},
    mosaicking: "ORBIT",
  }};
}}

function evaluatePixel(samples) {{
  let status = {PIXEL_NO_DATA};
  for (let i = 0; i < samples.length; i++) {{
    const s = samples[i];
    if (s.dataMask === 0) continue;
    const clear = s.CLD < {MAP_MAX_CLOUD_PROBABILITY} && s.SNW < {MAP_MAX_SNOW_PROBABILITY};
    if (!clear || SCL_MASKED.includes(s.SCL)) {{
      if (status === {PIXEL_NO_DATA}) status = {PIXEL_CLOUD_MASKED};
      continue;
    }}
    const sum = s.{a} + s.{b};
    if (sum === 0) {{
      status = {PIXEL_UNDEFINED};
      continue;
    }}
    return [(s.{a} - s.{b}) / sum, {PIXEL_VALID}];
  }}
  return [NaN, status];
}}
"""


def statistics_evalscript(index: IndexDefinition) -> str:
    """Statistical API: per-pixel median of the masked index in each interval."""
    a, b = index.band_a, index.band_b
    return f"""//VERSION=3
// {index.key}: {index.formula}  (GEE: {index.gee_expression})
// Median of the valid samples in the interval (GEE: winCol.median()).
const SCL_MASKED = {json.dumps(list(SERIES_MASK_SCL_CLASSES))};

function setup() {{
  return {{
    input: [{{ bands: ["{a}", "{b}", "SCL", "dataMask"], units: "{INPUT_UNITS}" }}],
    output: [
      {{ id: "index", bands: 1, sampleType: "FLOAT32" }},
      {{ id: "dataMask", bands: 1 }},
    ],
    mosaicking: "ORBIT",
  }};
}}

function median(values) {{
  values.sort((x, y) => x - y);
  const m = Math.floor(values.length / 2);
  return values.length % 2 ? values[m] : (values[m - 1] + values[m]) / 2;
}}

function evaluatePixel(samples) {{
  const values = [];
  for (let i = 0; i < samples.length; i++) {{
    const s = samples[i];
    if (s.dataMask === 0 || SCL_MASKED.includes(s.SCL)) continue;
    const sum = s.{a} + s.{b};
    if (sum === 0) continue;
    values.push((s.{a} - s.{b}) / sum);
  }}
  if (values.length === 0) return {{ index: [NaN], dataMask: [0] }};
  return {{ index: [median(values)], dataMask: [1] }};
}}
"""
