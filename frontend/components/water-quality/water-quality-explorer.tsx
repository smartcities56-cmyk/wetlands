"use client";

import { useQuery } from "@tanstack/react-query";
import { Download, ExternalLink, Loader2, Play } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { ChartFigure } from "@/components/charts/chart-figure";
import {
  AnalysisError,
  ProvenancePanel,
  SOURCE_LABELS,
  SeriesStatistics,
  UnavailableNotice,
  boundarySourceLabel,
} from "@/components/water-quality/analysis-panels";
import { IndexLegend } from "@/components/water-quality/index-legend";
import { IndexMap } from "@/components/water-quality/index-map";
import { IndexTimeSeriesChart } from "@/components/water-quality/index-time-series-chart";
import { Methodology } from "@/components/water-quality/methodology";
import { SiteSelector } from "@/components/water-quality/site-selector";
import {
  type AnalysisParams,
  fetchAnalysisBoundary,
  fetchIndexMap,
  fetchIndexTimeSeries,
  geotiffUrl,
} from "@/lib/api/water-quality";
import { cn } from "@/lib/utils";
import type {
  IndexDefinition,
  IndexKey,
  TimeSeriesResponse,
  WaterQualitySite,
} from "@/types/water-quality";

// Fixed analysis periods of the reference application (set by the backend; not editable).
const MAP_PERIOD_START = "2025-06-01";
const SERIES_PERIOD_START = "2023-11-01";

const dayLabel = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso).toLocaleDateString("en-IN", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  });

/** The day before an exclusive end date. */
const lastIncludedDay = (endExclusive: string) =>
  new Date(Date.parse(`${endExclusive}T00:00:00Z`) - 86_400_000).toISOString().slice(0, 10);

const num = (v: number | null, digits = 3) =>
  v === null
    ? "n/a"
    : v.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits });

function SiteInfo({ site }: { site: WaterQualitySite }) {
  return (
    <section
      aria-labelledby="wq-site"
      className="rounded-sm border border-border bg-card p-4 sm:p-5"
    >
      <div>
        <h2 id="wq-site" className="text-lg font-semibold text-foreground">
          {site.name}
        </h2>
        <p className="text-sm text-muted-foreground">
          Ramsar Site no. {site.id} · {site.state}
        </p>
      </div>
      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 xl:grid-cols-3">
        <div>
          <dt className="text-xs text-muted-foreground">Designated</dt>
          <dd className="font-medium">{site.designationYear}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Area (Ramsar)</dt>
          <dd className="font-medium tabular-nums">
            {site.areaHa.toLocaleString("en-IN", { maximumFractionDigits: 1 })} ha
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Coordinates</dt>
          <dd className="font-medium tabular-nums">
            {site.latitude.toFixed(4)}° N, {site.longitude.toFixed(4)}° E
          </dd>
        </div>
        <div className="sm:col-span-2 xl:col-span-3">
          <dt className="text-xs text-muted-foreground">Analysis boundary</dt>
          <dd className="font-medium">
            {site.availability === "available"
              ? boundarySourceLabel(site.analysisSource)
              : "No validated analysis boundary"}
          </dd>
        </div>
      </dl>
      <Link
        href={`/wetlands/${site.id}`}
        className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
      >
        Site profile
        <ExternalLink className="size-3.5" aria-hidden="true" />
      </Link>
    </section>
  );
}

/** One row per window, with the step that gave each value. */
function toCsv(series: TimeSeriesResponse) {
  const header = "Window_start,Window_end,Site,Index,Interval,Value,Scenes,Source";
  const site = `"${series.wetland.name.replace(/"/g, '""')}"`;
  const rows = series.points.map((p) =>
    [
      p.window_start,
      p.window_end,
      site,
      series.index.key,
      series.window.label,
      p.value ?? "",
      p.scene_count ?? "",
      p.source ?? "",
    ].join(","),
  );
  return [header, ...rows].join("\n");
}

function LoadingState({ message }: { message: string }) {
  return (
    <div
      role="status"
      className="flex items-center gap-2 rounded-sm border border-dashed border-input bg-muted px-4 py-6 text-sm text-muted-foreground"
    >
      <Loader2 className="size-4 shrink-0 animate-spin" aria-hidden="true" />
      <span>
        {message}
        <span className="mt-1 block text-xs">
          The first analysis of a site and index can take 2–3 minutes; after that it loads from the
          cache.
        </span>
      </span>
    </div>
  );
}

export function WaterQualityExplorer({
  sites,
  indices,
  serviceError,
  initialSiteId,
}: {
  sites: WaterQualitySite[];
  indices: IndexDefinition[];
  serviceError: string | null;
  initialSiteId: number | null;
}) {
  const [siteId, setSiteId] = useState<number | null>(initialSiteId);
  const [indexKey, setIndexKey] = useState<IndexKey>((indices[0]?.key as IndexKey) ?? "NDCI");
  const [submitted, setSubmitted] = useState<AnalysisParams | null>(null);

  const site = useMemo(() => sites.find((s) => s.id === siteId) ?? null, [sites, siteId]);
  const available = site?.availability === "available";
  const activeIndex = indices.find((i) => i.key === (submitted?.index ?? indexKey)) ?? indices[0];

  const selectSite = (id: number) => {
    setSiteId(id);
    setSubmitted(null); // never reuse another site's request
    window.history.replaceState(null, "", `?site=${id}`);
  };

  const boundary = useQuery({
    queryKey: ["wq-boundary", siteId],
    queryFn: () => fetchAnalysisBoundary(siteId as number),
    enabled: available,
    retry: false,
    staleTime: Infinity,
  });
  const map = useQuery({
    queryKey: ["wq-map", submitted],
    queryFn: () => fetchIndexMap(submitted as AnalysisParams),
    enabled: submitted !== null,
    retry: false,
    staleTime: Infinity,
  });
  const series = useQuery({
    queryKey: ["wq-series", submitted],
    queryFn: () => fetchIndexTimeSeries(submitted as AnalysisParams),
    enabled: submitted !== null,
    retry: false,
    staleTime: Infinity,
  });

  // The results on screen always belong to the last run; flag when the index differs.
  const settingsChanged = submitted !== null && submitted.index !== indexKey;

  const run = () => {
    if (!site || !available) return;
    setSubmitted({ siteId: site.id, index: indexKey });
  };

  const csvHref = useMemo(() => {
    if (!series.data) return null;
    return `data:text/csv;charset=utf-8,${encodeURIComponent(toCsv(series.data))}`;
  }, [series.data]);

  return (
    <div className="space-y-8">
      {serviceError ? (
        <p
          role="alert"
          className="rounded-sm border border-destructive/30 bg-destructive/5 p-3 text-sm"
        >
          {serviceError}
        </p>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <SiteSelector sites={sites} selectedId={siteId} onSelect={selectSite} />

        <div className="min-w-0 space-y-5">
          {!site ? (
            <div className="rounded-sm border border-dashed border-input bg-muted p-6 text-sm text-muted-foreground">
              Select a Ramsar Site from the list to view its analysis availability and run the
              water-quality analysis.
            </div>
          ) : (
            <>
              <SiteInfo site={site} />

              {!available ? (
                <UnavailableNotice site={site} />
              ) : (
                <>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      run();
                    }}
                    className="rounded-sm border border-border bg-card p-4 sm:p-5"
                    aria-labelledby="wq-controls"
                  >
                    <h2
                      id="wq-controls"
                      className="text-xs font-bold tracking-[0.14em] text-muted-foreground uppercase"
                    >
                      Analysis
                    </h2>
                    <fieldset className="mt-3">
                      <legend className="text-sm font-medium text-foreground">Index</legend>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                        {indices.map((index) => (
                          <label
                            key={index.key}
                            className={cn(
                              "flex cursor-pointer flex-col rounded-sm border px-3 py-2 text-sm transition-colors",
                              indexKey === index.key
                                ? "border-primary bg-primary/5"
                                : "border-border hover:border-primary/50",
                            )}
                          >
                            <span className="flex items-center gap-2">
                              <input
                                type="radio"
                                name="index"
                                value={index.key}
                                checked={indexKey === index.key}
                                onChange={() => setIndexKey(index.key)}
                                className="accent-[var(--primary)]"
                              />
                              <span className="font-semibold">{index.key}</span>
                            </span>
                            <span className="mt-0.5 text-xs text-muted-foreground">
                              {index.name}
                            </span>
                            <span className="mt-0.5 text-xs text-foreground/70">
                              {index.purpose}
                            </span>
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    <p className="mt-3 text-xs text-muted-foreground">
                      Fixed analysis periods: the map is a composite from {MAP_PERIOD_START} to
                      today; the time series uses 5-day windows from {SERIES_PERIOD_START} to today.
                      Clouds, cloud shadow, cirrus and snow are masked per pixel.
                    </p>
                    <button
                      type="submit"
                      disabled={map.isFetching || series.isFetching}
                      className="mt-4 inline-flex h-9 items-center gap-2 rounded-sm bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/85 disabled:opacity-50"
                    >
                      {map.isFetching || series.isFetching ? (
                        <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                      ) : (
                        <Play className="size-4" aria-hidden="true" />
                      )}
                      Run analysis
                    </button>
                    {settingsChanged && submitted ? (
                      <p
                        role="status"
                        className="mt-3 rounded-sm border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-950"
                      >
                        The results below are for {submitted.index}. Run the analysis again to show{" "}
                        {indexKey}.
                      </p>
                    ) : null}
                  </form>
                </>
              )}
            </>
          )}
        </div>
      </div>

      {site && available ? (
        <div className="space-y-5">
          <section
            aria-labelledby="wq-map-title"
            className="rounded-sm border border-border bg-card"
          >
            <div className="border-b border-border px-4 py-3">
              <h2 id="wq-map-title" className="font-semibold text-foreground">
                {submitted ? `${submitted.index} map` : "Analysis boundary"}
              </h2>
              <p className="mt-0.5 text-sm text-muted-foreground">
                {map.data
                  ? `Composite of ${map.data.composite.scene_count.toLocaleString("en-IN")} Sentinel-2 tiles, ${dayLabel(map.data.composite.start)} to ${dayLabel(lastIncludedDay(map.data.composite.end_exclusive))}: each pixel shows its most recent cloud-free observation.`
                  : "Run the analysis to load the index composite."}
              </p>
            </div>
            <div className="grid gap-0 xl:grid-cols-[minmax(0,1fr)_19rem]">
              <div className="relative min-w-0">
                <IndexMap
                  key={site.id}
                  latitude={site.latitude}
                  longitude={site.longitude}
                  boundary={boundary.data?.geometry ?? null}
                  raster={
                    map.data
                      ? {
                          dataUri: map.data.image.data_uri,
                          coordinates: map.data.image.coordinates,
                        }
                      : null
                  }
                  ariaLabel={`${site.name}: ${submitted?.index ?? "analysis boundary"} over satellite imagery`}
                  className="h-[24rem] sm:h-[30rem]"
                />
                {map.isFetching ? (
                  <div className="absolute inset-x-3 bottom-3">
                    <LoadingState message="Building the cloud-masked Sentinel-2 composite of the index via Sentinel Hub…" />
                  </div>
                ) : null}
              </div>
              <div className="space-y-4 border-t border-border p-4 xl:border-t-0 xl:border-l">
                {activeIndex ? <IndexLegend index={activeIndex} /> : null}
                {boundary.isError ? <AnalysisError error={boundary.error} /> : null}
                {map.isError ? <AnalysisError error={map.error} /> : null}
                {map.data ? (
                  <div className="text-xs text-muted-foreground">
                    <p>
                      Mean {map.data.index.key} {num(map.data.value_summary.mean)} (min{" "}
                      {num(map.data.value_summary.min)}, max {num(map.data.value_summary.max)}) over{" "}
                      {map.data.pixel_counts.valid.toLocaleString("en-IN")} valid pixels at{" "}
                      {map.data.traceability.spatial.resolution_m} m;{" "}
                      {map.data.pixel_counts.cloud_masked.toLocaleString("en-IN")} cloud-masked.
                    </p>
                    {submitted ? (
                      <a
                        href={geotiffUrl(submitted)}
                        className="mt-2 inline-flex items-center gap-1 font-medium text-primary hover:underline"
                      >
                        <Download className="size-3.5" aria-hidden="true" />
                        Index values (GeoTIFF, float32)
                      </a>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </div>
          </section>

          {submitted ? (
            series.isFetching ? (
              <LoadingState message="Computing the wetland-mean index for every 5-day window of the period and filling cloud gaps (Sentinel Hub Statistical API)…" />
            ) : series.isError ? (
              <AnalysisError error={series.error} />
            ) : series.data ? (
              <>
                <SeriesStatistics series={series.data} />
                <ChartFigure
                  title={`${series.data.index.key} ${series.data.window.label} Composite – ${series.data.wetland.name}`}
                  subtitle={`${series.data.points.length} windows from ${dayLabel(series.data.traceability.date_range.start)}; each point is the wetland mean of the window's cloud-free median. Dashed line: period mean; dark line: linear trend.`}
                  source={`Copernicus Sentinel-2 L2A via Copernicus Data Space Ecosystem (Sentinel Hub Statistical API); analysis boundary: ${boundarySourceLabel(series.data.traceability.roi.source)}.`}
                  table={{
                    columns: ["Window start", "Window end", "Value", "Source", "Tiles"],
                    rows: series.data.points.map((p) => [
                      p.window_start,
                      p.window_end,
                      num(p.value),
                      p.source ? SOURCE_LABELS[p.source] : "n/a",
                      p.scene_count ?? "n/a",
                    ]),
                  }}
                >
                  {series.data.summary ? (
                    <IndexTimeSeriesChart
                      points={series.data.points}
                      indexKey={series.data.index.key}
                      windowLabel={series.data.window.label}
                      mean={series.data.summary.mean}
                      color={series.data.index.chart_color}
                      visMin={series.data.index.vis_min}
                      visMax={series.data.index.vis_max}
                    />
                  ) : (
                    <p className="px-2 py-10 text-center text-sm text-muted-foreground">
                      Sentinel Hub returned no valid observations for this wetland and period.
                    </p>
                  )}
                  {csvHref ? (
                    <a
                      href={csvHref}
                      download={`ramsar${series.data.wetland.ramsar_site_id}_${series.data.index.key}_${series.data.window.key}_composite.csv`}
                      className="mx-2 mb-2 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                    >
                      <Download className="size-3.5" aria-hidden="true" />
                      Download time series (CSV)
                    </a>
                  ) : null}
                </ChartFigure>
              </>
            ) : null
          ) : null}

          {map.data ? (
            <ProvenancePanel trace={map.data.traceability} title="Map data provenance" />
          ) : null}
        </div>
      ) : null}

      {indices.length ? <Methodology indices={indices} /> : null}
    </div>
  );
}
