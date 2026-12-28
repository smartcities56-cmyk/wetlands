import type { Metadata } from "next";
import { connection } from "next/server";
import Link from "next/link";
import { Download } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { climateThemeDefs, climateThemeOrder, getClimateDataset } from "@/lib/data/climate";
import { RAMSAR_SOURCE, getRamsarSites } from "@/lib/data/ramsar";
import { getWaterQualityPageData } from "@/lib/data/water-quality";

export const metadata: Metadata = { title: "Datasets" };

const SOURCE_LABELS: Record<string, string> = {
  provided_roi: "Provided ROI dataset (RSIS-derived)",
  imported_roi: "Boundary files supplied by the project team",
  gee_roi: "GEE application ROI",
};

function DownloadLinks({ name }: { name: string }) {
  return (
    <div className="flex flex-wrap gap-2">
      {(["csv", "json"] as const).map((format) => (
        <a
          key={format}
          href={`/datasets/download/${name}.${format}`}
          download
          className="inline-flex items-center gap-1.5 rounded-sm border border-border px-3 py-1.5 text-sm font-medium text-primary transition-colors hover:border-primary hover:bg-muted"
        >
          <Download className="size-4" aria-hidden="true" />
          {format.toUpperCase()}
        </a>
      ))}
    </div>
  );
}

function Facts({ items }: { items: [string, React.ReactNode][] }) {
  return (
    <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 border-t border-border pt-3 text-sm">
      {items.map(([label, value]) => (
        <div key={label} className="contents">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="min-w-0">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export default async function DatasetsPage() {
  // Rendered per request: datasets can be published at any time from the admin area.
  await connection();
  const sites = getRamsarSites();
  const [climateData, waterQuality] = await Promise.all([
    Promise.all(climateThemeOrder.map((key) => getClimateDataset(key))),
    getWaterQualityPageData(),
  ]);
  const climate = climateThemeOrder.map((key, i) => ({
    theme: climateThemeDefs[key],
    data: climateData[i],
  }));
  const bySource = new Map<string, number>();
  for (const site of waterQuality.sites) {
    if (site.analysisSource) {
      bySource.set(site.analysisSource, (bySource.get(site.analysisSource) ?? 0) + 1);
    }
  }
  const covered = [...bySource.values()].reduce((a, b) => a + b, 0);

  return (
    <>
      <PageHeader
        title="Datasets"
        description={
          <p>
            The data behind the portal, with its source and coverage. Climate indicators and the
            Ramsar Site list can be downloaded as CSV or JSON, exactly as shown on the site.
          </p>
        }
      />
      <PageContainer className="section-y space-y-10">
        <section aria-labelledby="climate-heading">
          <h2 id="climate-heading" className="text-xl font-bold text-foreground">
            Climate indicators
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Annual values for each Ramsar Site, supplied by the project team. CSV files have one row
            per site and year and one column per indicator; an empty cell means no value.
          </p>
          <ul className="mt-5 grid gap-5 md:grid-cols-2">
            {climate.map(({ theme, data }) => (
              <li
                key={theme.key}
                className="flex flex-col rounded-sm border border-border border-t-4 border-t-sedge bg-card p-5"
              >
                <div className="flex items-start justify-between gap-3">
                  <h3 className="text-lg font-bold text-primary">
                    <Link href={theme.href} className="hover:underline">
                      {theme.title}
                    </Link>
                  </h3>
                  {data ? (
                    <span className="rounded-sm bg-accent px-2 py-0.5 text-xs font-semibold text-accent-foreground">
                      {data.years[0]}–{data.years.at(-1)}
                    </span>
                  ) : (
                    <span className="rounded-sm border border-border px-2 py-0.5 text-xs font-medium text-muted-foreground">
                      Not yet published
                    </span>
                  )}
                </div>
                <p className="mt-2 text-sm leading-relaxed text-foreground/85">{theme.summary}</p>
                {data ? (
                  <>
                    <Facts
                      items={[
                        ["Source", data.source],
                        ["Reference", data.baseline],
                        ["Sites", new Set(data.metrics.flatMap((m) => Object.keys(m.values))).size],
                        ...(data.updated ? [["Updated", data.updated] as [string, string]] : []),
                      ]}
                    />
                    <details className="mt-3 text-sm">
                      <summary className="cursor-pointer font-medium text-primary">
                        {data.metrics.length} indicators
                      </summary>
                      <ul className="mt-2 space-y-1 text-foreground/85">
                        {data.metrics.map((m) => (
                          <li key={m.key}>
                            {m.label} <span className="text-muted-foreground">({m.unit})</span>
                          </li>
                        ))}
                      </ul>
                    </details>
                    <div className="mt-auto pt-4">
                      <DownloadLinks name={theme.key} />
                    </div>
                  </>
                ) : (
                  <p className="mt-3 text-sm text-muted-foreground">
                    No values are available until the project dataset is published.
                  </p>
                )}
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="sites-heading" className="grid gap-5 lg:grid-cols-2">
          <h2 id="sites-heading" className="sr-only">
            Sites and boundaries
          </h2>
          <div className="flex flex-col rounded-sm border border-border bg-card p-5">
            <h3 className="text-lg font-bold text-primary">
              <Link href="/wetlands" className="hover:underline">
                Ramsar Site list
              </Link>
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-foreground/85">
              India&apos;s {sites.length} Ramsar Sites with designation date, area, coordinates,
              state and district.
            </p>
            <Facts
              items={[
                ["Source", RAMSAR_SOURCE],
                ["Sites", sites.length],
                ["State / district", "Point-in-polygon on the supplied administrative boundaries"],
              ]}
            />
            <div className="mt-auto pt-4">
              <DownloadLinks name="ramsar-sites" />
            </div>
          </div>

          <div className="flex flex-col rounded-sm border border-border bg-card p-5">
            <h3 className="text-lg font-bold text-primary">
              <Link href="/water-quality" className="hover:underline">
                Water-quality analysis boundaries
              </Link>
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-foreground/85">
              The wetland polygon each satellite water-quality analysis is computed over, from
              Copernicus Sentinel-2 Level-2A imagery.
            </p>
            {waterQuality.serviceError ? (
              <p className="mt-4 border-t border-border pt-3 text-sm text-muted-foreground">
                {waterQuality.serviceError}
              </p>
            ) : (
              <Facts
                items={[
                  ["Coverage", `${covered} of ${waterQuality.sites.length} sites`],
                  ...[...bySource.entries()].map(
                    ([source, n]) =>
                      [SOURCE_LABELS[source] ?? source, `${n} sites`] as [string, string],
                  ),
                ]}
              />
            )}
            <p className="mt-auto pt-4 text-sm text-muted-foreground">
              Each site&apos;s boundary is shown with its provenance on the{" "}
              <Link href="/water-quality" className="font-medium text-primary hover:underline">
                Water Quality
              </Link>{" "}
              page.
            </p>
          </div>
        </section>
      </PageContainer>
    </>
  );
}
