import fs from "node:fs";
import path from "node:path";

import { cache } from "react";
import { z } from "zod";

import { serverEnv } from "@/config/env";
import { getRamsarSites } from "@/lib/data/ramsar";

/**
 * Climate indicator datasets are supplied by the project team as JSON files
 * in data/climate/<theme>.json (format: data/climate/README.md). Nothing is
 * computed or estimated here; a missing file means the theme shows its
 * "dataset not loaded" state. Administrators publish them from the admin
 * portal; the backend serves the published version.
 */

export type ClimateThemeKey =
  "wetland-drought" | "precipitation-extremes" | "heat-waves" | "cold-waves";

export type ClimateThemeDef = {
  key: ClimateThemeKey;
  title: string;
  href: string;
  summary: string;
  /** Agreed indicator definition (percentile-based, WMO/ETCCDI style). */
  definition: string[];
  /** Metrics the team is expected to supply, in display order. */
  recommendedMetrics: { key: string; label: string; unit: string }[];
};

export const BASELINE = "1991–2020";

export const climateThemeDefs: Record<ClimateThemeKey, ClimateThemeDef> = {
  "wetland-drought": {
    key: "wetland-drought",
    title: "Wetland Drought",
    href: "/climate/drought",
    summary:
      "Deficits in water availability at each Ramsar Site, measured with the Wetland Drought Index (WDI) built from rainfall at several time scales.",
    definition: [
      "The Wetland Drought Index (WDI) is computed from the Standardised Precipitation Index (SPI) at multiple time scales and classified for Indian conditions.",
      "Severity classes: mild 0 < WDI ≤ 2, moderate 2 < WDI ≤ 4, severe 4 < WDI ≤ 6, extreme WDI > 6.",
    ],
    recommendedMetrics: [
      { key: "drought_months", label: "Drought months", unit: "months/year" },
      { key: "drought_events", label: "Drought events", unit: "events/year" },
    ],
  },
  "precipitation-extremes": {
    key: "precipitation-extremes",
    title: "Precipitation Extremes",
    href: "/climate/precipitation",
    summary:
      "Very heavy rainfall and prolonged dry spells at each Ramsar Site, using percentile thresholds from the site's own record.",
    definition: [
      "A wet day has at least 2.5 mm of rainfall. Very wet and extremely wet days are days whose rainfall exceeds the 95th and 99th percentiles of wet-day rainfall at the site over 1951–2025.",
      "Dry spells (CDD) are runs of consecutive days with no rainfall; wet spells (CWD) are runs of consecutive wet days, both counted within each year.",
    ],
    recommendedMetrics: [
      { key: "r95p", label: "Rainfall on very wet days (R95p)", unit: "mm/year" },
      { key: "rx1day", label: "Maximum 1-day rainfall (Rx1day)", unit: "mm" },
      { key: "cdd", label: "Longest dry spell (CDD)", unit: "days" },
    ],
  },
  "heat-waves": {
    key: "heat-waves",
    title: "Heat Waves",
    href: "/climate/heat-waves",
    summary:
      "Spells of unusually high daily maximum temperature at each Ramsar Site, relative to that site's own climate.",
    definition: [
      `A heat wave is a run of at least 3 consecutive days between April and June on which the daily maximum temperature exceeds the site's 90th percentile of April–June daily maximum temperature (${BASELINE}).`,
      "Percentile thresholds make the definition comparable across high-altitude, inland and coastal sites.",
    ],
    recommendedMetrics: [
      { key: "hw_events", label: "Heat-wave events", unit: "events/year" },
      { key: "hw_days", label: "Heat-wave days", unit: "days/year" },
      { key: "hw_intensity", label: "Peak heat-wave temperature", unit: "°C" },
    ],
  },
  "cold-waves": {
    key: "cold-waves",
    title: "Cold Waves",
    href: "/climate/cold-waves",
    summary:
      "Spells of unusually low daily minimum temperature at each Ramsar Site, relative to that site's own climate.",
    definition: [
      `A cold wave is a run of at least 2 consecutive days between December and February on which the daily minimum temperature falls below the site's 10th percentile of December–February daily minimum temperature (${BASELINE}).`,
      "Percentile thresholds make the definition comparable across high-altitude, inland and coastal sites.",
    ],
    recommendedMetrics: [
      { key: "cw_events", label: "Cold-wave events", unit: "events/winter" },
      { key: "cw_days", label: "Cold-wave days", unit: "days/winter" },
      { key: "cw_intensity", label: "Lowest cold-wave temperature", unit: "°C" },
    ],
  },
};

export const climateThemeOrder: ClimateThemeKey[] = [
  "wetland-drought",
  "precipitation-extremes",
  "heat-waves",
  "cold-waves",
];

const metricSchema = z.object({
  key: z.string().min(1),
  label: z.string().min(1),
  unit: z.string().min(1),
  description: z.string().optional(),
  /** Keyed by Ramsar Site number; each array aligns with `years`. */
  values: z.record(z.string().regex(/^\d+$/), z.array(z.number().nullable())),
});

const datasetSchema = z.object({
  theme: z.enum(["wetland-drought", "precipitation-extremes", "heat-waves", "cold-waves"]),
  source: z.string().min(1),
  baseline: z.string().min(1),
  method: z.string().optional(),
  updated: z.string().optional(),
  years: z.array(z.number().int()).min(1),
  metrics: z.array(metricSchema).min(1),
});

export type ClimateDataset = z.infer<typeof datasetSchema>;
export type ClimateMetric = ClimateDataset["metrics"][number];

// Bundled copies of the datasets: used when the backend cannot be reached, so
// the climate pages never break. CLIMATE_DATA_DIR overrides the folder.
const CLIMATE_DIR = process.env.CLIMATE_DATA_DIR || path.join(process.cwd(), "data", "climate");

/** Cache tag of the published datasets; admin publish actions revalidate it. */
export const CLIMATE_CACHE_TAG = "climate-datasets";
// Pages are cached and refreshed at most this often, or at once on publish.
const REVALIDATE_SECONDS = 300;
// A sleeping free-tier backend can take ~1 min to wake; don't hang a page on it.
const BACKEND_TIMEOUT_MS = 25_000;

/** Validates a dataset against the format; throws with a readable message. */
function checkDataset(raw: unknown, theme: ClimateThemeKey, where: string): ClimateDataset {
  const parsed = datasetSchema.safeParse(raw);
  if (!parsed.success) {
    throw new Error(`Invalid climate dataset ${where}:\n${z.prettifyError(parsed.error)}`);
  }
  const data = parsed.data;
  if (data.theme !== theme) {
    throw new Error(`${where} declares theme "${data.theme}", expected "${theme}"`);
  }

  if (data.years.some((year, i) => i > 0 && year <= data.years[i - 1])) {
    throw new Error(`${where}: "years" must be in increasing order without repeats`);
  }
  const keys = data.metrics.map((m) => m.key);
  if (new Set(keys).size !== keys.length) {
    throw new Error(`${where}: metric keys must be unique`);
  }

  const knownIds = new Set(getRamsarSites().map((s) => String(s.id)));
  for (const metric of data.metrics) {
    for (const [siteId, series] of Object.entries(metric.values)) {
      if (!knownIds.has(siteId)) {
        throw new Error(`${where}: metric "${metric.key}" has unknown Ramsar Site ${siteId}`);
      }
      if (series.length !== data.years.length) {
        throw new Error(
          `${where}: metric "${metric.key}", site ${siteId} has ${series.length} values for ${data.years.length} years`,
        );
      }
    }
  }
  return data;
}

/** The bundled data/climate/<theme>.json, or null if absent. */
function getBundledDataset(theme: ClimateThemeKey): ClimateDataset | null {
  const file = path.join(CLIMATE_DIR, `${theme}.json`);
  if (!fs.existsSync(file)) return null;
  return checkDataset(JSON.parse(fs.readFileSync(file, "utf8")), theme, file);
}

/**
 * The dataset published for `theme` by the portal administrators (backend
 * GET /climate/{theme}), or null when none is published. A file an admin
 * publishes shows on the site at once: no rebuild or redeploy. If the backend
 * cannot be reached, the bundled copy is shown instead.
 */
export const getClimateDataset = cache(
  async (theme: ClimateThemeKey): Promise<ClimateDataset | null> => {
    const url = `${serverEnv.apiUrl}/api/v1/climate/${theme}`;
    try {
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        next: { revalidate: REVALIDATE_SECONDS, tags: [CLIMATE_CACHE_TAG] },
        signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
      });
      if (response.status === 404) return null;
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return checkDataset(await response.json(), theme, url);
    } catch (error) {
      console.warn(`Climate dataset ${theme}: backend unavailable, using bundled copy.`, error);
      return getBundledDataset(theme);
    }
  },
);

export async function getClimateStatus() {
  const datasets = await Promise.all(climateThemeOrder.map((key) => getClimateDataset(key)));
  return climateThemeOrder.map((key, i) => {
    const data = datasets[i];
    return {
      theme: climateThemeDefs[key],
      loaded: data !== null,
      years: data ? [data.years[0], data.years[data.years.length - 1]] : null,
      siteCount: data ? new Set(data.metrics.flatMap((m) => Object.keys(m.values))).size : 0,
      source: data?.source ?? null,
    };
  });
}
