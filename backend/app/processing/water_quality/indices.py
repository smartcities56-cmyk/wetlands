"""The four spectral indices of the GEE water-quality application.

This table is the single source of truth for band selection, formula,
visualization range, palette, legend and status classes. Evalscripts (map and
statistics), raster colourization and the definitions served to the frontend
are all generated from it, so they cannot drift apart.

Reference: the GEE script's INDICES object on `COPERNICUS/S2_SR_HARMONIZED`,
where every index is `normalizedDifference([a, b])` = (a - b) / (a + b),
visualized with `{min: -1, max: 1, palette: [...]}`.
"""

import math
from dataclasses import dataclass
from enum import StrEnum


class IndexKey(StrEnum):
    NDCI = "NDCI"
    NDTI = "NDTI"
    NDMI = "NDMI"
    NDWI = "NDWI"


@dataclass(frozen=True)
class LegendEntry:
    label: str
    color: str  # hex, as rendered


@dataclass(frozen=True)
class IndexClass:
    """GEE `classes` entry: the first class whose max >= the mean value applies."""

    max: float  # math.inf for the open upper class
    name: str
    color: str
    text: str


@dataclass(frozen=True)
class IndexDefinition:
    key: IndexKey
    name: str
    # GEE `menu` label, e.g. "NDCI – Chlorophyll (eutrophication)".
    menu: str
    purpose: str
    # Sentinel Hub `sentinel-2-l2a` band names (numerator a, denominator b).
    band_a: str
    band_b: str
    # The same bands as named in COPERNICUS/S2_SR_HARMONIZED.
    gee_band_a: str
    gee_band_b: str
    band_note: str
    reference: str
    # Palette exactly as written in the GEE script, and the same colours in hex.
    gee_palette: tuple[str, ...]
    palette: tuple[str, ...]
    # GEE `legendLabels`, lowest class first.
    legend_labels: tuple[str, ...]
    chart_color: str
    status_title: str
    classes: tuple[IndexClass, ...]
    limits: str
    vis_min: float = -1.0
    vis_max: float = 1.0

    @property
    def formula(self) -> str:
        return f"({self.band_a} - {self.band_b}) / ({self.band_a} + {self.band_b})"

    @property
    def gee_expression(self) -> str:
        return f"normalizedDifference(['{self.gee_band_a}', '{self.gee_band_b}'])"

    @property
    def legend(self) -> tuple[LegendEntry, ...]:
        """GEE updateLegend: highest class first; class i uses palette colour i."""
        last = len(self.palette) - 1
        return tuple(
            LegendEntry(self.legend_labels[i], self.palette[min(i, last)])
            for i in range(len(self.classes) - 1, -1, -1)
        )

    def class_range(self, i: int) -> str:
        """GEE classRange: "≤ 0", "0 – 0.25", "> 0.5"."""
        current = self.classes[i]
        if i == 0:
            return f"≤ {_limit(current.max)}"
        previous = self.classes[i - 1].max
        if math.isinf(current.max):
            return f"> {_limit(previous)}"
        return f"{_limit(previous)} – {_limit(current.max)}"

    def classify(self, mean: float) -> IndexClass:
        """GEE classifyMean."""
        for index_class in self.classes:
            if mean <= index_class.max:
                return index_class
        return self.classes[-1]


def _limit(value: float) -> str:
    return f"{value:g}".replace("-", "−")


INDICES: dict[IndexKey, IndexDefinition] = {
    IndexKey.NDCI: IndexDefinition(
        key=IndexKey.NDCI,
        name="Normalized Difference Chlorophyll Index",
        menu="NDCI – Chlorophyll (eutrophication)",
        purpose="Chlorophyll-a proxy for algal biomass and eutrophication.",
        band_a="B05",
        band_b="B04",
        gee_band_a="B5",
        gee_band_b="B4",
        band_note="red-edge (B5, 705 nm) and red (B4, 665 nm)",
        reference="Mishra & Mishra (2012), Remote Sensing of Environment 117: 394–406",
        gee_palette=("lightblue", "7CFC00", "808000", "006400"),
        palette=("#ADD8E6", "#7CFC00", "#808000", "#006400"),
        legend_labels=(
            "Clear Water",
            "Low Chlorophyll Content",
            "Moderate Chlorophyll Content",
            "High Chlorophyll Content",
        ),
        chart_color="#1a7f64",
        status_title="Indicative eutrophication risk",
        classes=(
            IndexClass(
                0,
                "MINIMAL",
                "#3b8bba",
                "Negligible chlorophyll signal (mean NDCI ≤ 0): clear-water conditions.",
            ),
            IndexClass(
                0.25,
                "LOW",
                "#4c9a2a",
                "Low chlorophyll signal (mean NDCI 0 – 0.25): low phytoplankton biomass.",
            ),
            IndexClass(
                0.5,
                "MODERATE",
                "#d68910",
                "Elevated chlorophyll signal (mean NDCI 0.25 – 0.5): monitor for bloom "
                "development.",
            ),
            IndexClass(
                math.inf,
                "HIGH",
                "#c0392b",
                "Strong chlorophyll signal (mean NDCI > 0.5): consistent with bloom-prone, "
                "eutrophic conditions.",
            ),
        ),
        limits=(
            "Submerged/emergent vegetation, turbidity, sun glint and shallow-bottom reflectance "
            "can bias NDCI; validate against in-situ chlorophyll-a where available."
        ),
    ),
    IndexKey.NDTI: IndexDefinition(
        key=IndexKey.NDTI,
        name="Normalized Difference Turbidity Index",
        menu="NDTI – Turbidity potential",
        purpose="Turbidity potential of the wetland water body.",
        band_a="B04",
        band_b="B03",
        gee_band_a="B4",
        gee_band_b="B3",
        band_note="red (B4) and green (B3)",
        reference="Lacaux et al. (2007), Remote Sensing of Environment 106: 66–74",
        gee_palette=("#00008B", "#A6CAE0", "red"),
        palette=("#00008B", "#A6CAE0", "#FF0000"),
        legend_labels=("Clear Water", "Moderate Turbidity", "High Turbidity"),
        chart_color="#b9770e",
        status_title="Indicative turbidity potential",
        classes=(
            IndexClass(
                0,
                "LOW",
                "#3b8bba",
                "Low turbidity potential (mean NDTI ≤ 0): clear-water conditions.",
            ),
            IndexClass(
                0.25, "MODERATE", "#d68910", "Moderate turbidity potential (mean NDTI 0 – 0.25)."
            ),
            IndexClass(
                math.inf,
                "HIGH",
                "#c0392b",
                "High turbidity potential (mean NDTI > 0.25): suspended sediment likely.",
            ),
        ),
        limits=(
            "NDTI responds to suspended sediment but also to bright bottom, algae and residual "
            "cloud; it is a relative indicator, not a turbidity (NTU) measurement."
        ),
    ),
    IndexKey.NDMI: IndexDefinition(
        key=IndexKey.NDMI,
        name="Normalized Difference Moisture Index",
        menu="NDMI – Vegetation moisture",
        purpose="Moisture content of wetland vegetation.",
        band_a="B08",
        band_b="B11",
        gee_band_a="B8",
        gee_band_b="B11",
        band_note="near-infrared (B8) and shortwave-infrared (B11)",
        reference="Gao (1996), Remote Sensing of Environment 58: 257–266",
        gee_palette=("#00008B", "#800080", "lightgreen", "darkgreen"),
        palette=("#00008B", "#800080", "#90EE90", "#006400"),
        legend_labels=(
            "Negligible Vegetation",
            "Low Moisture Vegetation",
            "Moderate Moisture Vegetation",
            "High Moisture Vegetation",
        ),
        chart_color="#1e6b34",
        status_title="Indicative vegetation moisture",
        classes=(
            IndexClass(
                -0.5,
                "CLEAR WATER",
                "#2e4a9e",
                "Mean NDMI ≤ −0.5: clear water, negligible vegetation-moisture signal.",
            ),
            IndexClass(0, "LOW", "#8e44ad", "Low vegetation moisture (mean NDMI −0.5 – 0)."),
            IndexClass(
                0.5, "MODERATE", "#58a05a", "Moderate vegetation moisture (mean NDMI 0 – 0.5)."
            ),
            IndexClass(math.inf, "HIGH", "#1e6b34", "High vegetation moisture (mean NDMI > 0.5)."),
        ),
        limits=(
            "NDMI mixes vegetation canopy water with soil and standing water; interpret together "
            "with the other indices and local phenology."
        ),
    ),
    IndexKey.NDWI: IndexDefinition(
        key=IndexKey.NDWI,
        name="Normalized Difference Water Index",
        menu="NDWI – Fresh-water content potential",
        purpose="Fresh-water content potential of the wetland.",
        band_a="B03",
        band_b="B08",
        gee_band_a="B3",
        gee_band_b="B8",
        band_note="green (B3) and near-infrared (B8)",
        reference="McFeeters (1996), International Journal of Remote Sensing 17: 1425–1432",
        gee_palette=("green", "yellow", "blue"),
        palette=("#008000", "#FFFF00", "#0000FF"),
        legend_labels=("Low Water Content", "Moderate Water Content", "High Water Content"),
        chart_color="#2874a6",
        status_title="Indicative fresh-water content potential",
        classes=(
            IndexClass(
                0,
                "LOW",
                "#6aa84f",
                "Low water-content potential (mean NDWI ≤ 0): vegetated or dry surfaces dominate.",
            ),
            IndexClass(
                0.5,
                "MODERATE",
                "#d4ac0d",
                "Moderate water-content potential (mean NDWI 0 – 0.5).",
            ),
            IndexClass(
                math.inf,
                "HIGH",
                "#2874a6",
                "High water-content potential (mean NDWI > 0.5): open water dominates.",
            ),
        ),
        limits=(
            "NDWI can confuse built-up areas, shadow and turbid water with open water; it does "
            "not distinguish fresh from saline water."
        ),
    ),
}


def get_index(key: IndexKey | str) -> IndexDefinition:
    return INDICES[IndexKey(key)]
