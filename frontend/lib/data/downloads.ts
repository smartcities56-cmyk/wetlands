// Server-side only: public downloads of the published datasets (no values are changed).
import { climateThemeDefs, getClimateDataset, type ClimateThemeKey } from "@/lib/data/climate";
import { RAMSAR_SOURCE, getRamsarSites } from "@/lib/data/ramsar";

export type DownloadFormat = "csv" | "json";

export type Download = { body: string; contentType: string; filename: string };

const CONTENT_TYPE: Record<DownloadFormat, string> = {
  csv: "text/csv; charset=utf-8",
  json: "application/json; charset=utf-8",
};

function csvCell(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "";
  const text = String(value);
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function csv(rows: (string | number | null | undefined)[][]): string {
  // BOM so spreadsheet programs read the UTF-8 site names correctly.
  return "﻿" + rows.map((row) => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
}

/** One row per site and year, one column per indicator; empty cell = no value. */
async function climateCsv(theme: ClimateThemeKey): Promise<string | null> {
  const data = await getClimateDataset(theme);
  if (!data) return null;
  const sites = getRamsarSites();
  const header = [
    "ramsar_site_id",
    "site_name",
    "state",
    "year",
    ...data.metrics.map((m) => `${m.key} (${m.unit})`),
  ];
  const rows: (string | number | null)[][] = [header];
  for (const site of [...sites].sort((a, b) => a.id - b.id)) {
    const series = data.metrics.map((m) => m.values[String(site.id)]);
    if (series.every((s) => !s)) continue;
    data.years.forEach((year, i) => {
      rows.push([site.id, site.name, site.state, year, ...series.map((s) => s?.[i] ?? null)]);
    });
  }
  return csv(rows);
}

function ramsarSites(format: DownloadFormat): string {
  const sites = [...getRamsarSites()].sort((a, b) => a.id - b.id);
  if (format === "json") {
    return JSON.stringify({ source: RAMSAR_SOURCE, sites }, null, 2) + "\n";
  }
  return csv([
    [
      "ramsar_site_id",
      "site_name",
      "state",
      "district",
      "designation_date",
      "area_ha",
      "latitude",
      "longitude",
    ],
    ...sites.map((s) => [
      s.id,
      s.name,
      s.state,
      s.district,
      s.designationDate,
      s.areaHa,
      s.latitude,
      s.longitude,
    ]),
  ]);
}

export async function getDownload(name: string, format: string): Promise<Download | null> {
  if (format !== "csv" && format !== "json") return null;
  const filename = `${name}.${format}`;
  if (name === "ramsar-sites") {
    return { body: ramsarSites(format), contentType: CONTENT_TYPE[format], filename };
  }
  if (!(name in climateThemeDefs)) return null;
  const theme = name as ClimateThemeKey;
  if (format === "json") {
    const data = await getClimateDataset(theme);
    return data
      ? { body: JSON.stringify(data) + "\n", contentType: CONTENT_TYPE.json, filename }
      : null;
  }
  const body = await climateCsv(theme);
  return body ? { body, contentType: CONTENT_TYPE.csv, filename } : null;
}
