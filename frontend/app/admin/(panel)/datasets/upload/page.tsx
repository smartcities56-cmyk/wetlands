import type { Metadata } from "next";

import { UploadForm } from "@/components/admin/upload-form";
import { climateThemeDefs, climateThemeOrder } from "@/lib/data/climate";

export const metadata: Metadata = { title: "Upload dataset | Administration" };

export default async function UploadDatasetPage({
  searchParams,
}: PageProps<"/admin/datasets/upload">) {
  const { theme } = await searchParams;
  const themes = climateThemeOrder.map((key) => ({
    key,
    title: climateThemeDefs[key].title,
    href: climateThemeDefs[key].href,
  }));

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="min-w-0">
        <h1 className="text-2xl font-bold text-foreground">Upload a climate indicator dataset</h1>
        <p className="mt-1 mb-5 text-sm text-muted-foreground">
          The file is checked before anything is published. If it has problems, you get the full
          list and the public page stays as it is.
        </p>
        <UploadForm
          themes={themes}
          initialTheme={typeof theme === "string" && theme in climateThemeDefs ? theme : undefined}
        />
      </div>

      <aside className="h-fit space-y-3 rounded-sm border border-border bg-muted p-5 text-sm">
        <h2 className="font-semibold text-foreground">CSV file</h2>
        <p className="text-foreground/85">
          One row per site and year, one column per indicator, the same layout as the CSV download
          on the public Datasets page:
        </p>
        <pre className="overflow-x-auto rounded-sm border border-border bg-card p-2 text-[11px] leading-snug">
          {`ramsar_site_id,year,hw_days (days/year)
2441,2024,9
2441,2025,
229,2024,4`}
        </pre>
        <ul className="list-disc space-y-1.5 pl-5 text-foreground/85">
          <li>
            <code className="text-xs">ramsar_site_id</code> and{" "}
            <code className="text-xs">year</code> columns are required; site name and state columns
            are ignored
          </li>
          <li>
            Indicator columns as <code className="text-xs">key (unit)</code>; the unit can be left
            out for a key the published version already has
          </li>
          <li>Leave a cell empty for a missing value, not 0</li>
          <li>
            To add a new year, upload a file with only that year&apos;s rows and choose{" "}
            <em>New or corrected years only</em>
          </li>
        </ul>
        <h2 className="border-t border-border pt-3 font-semibold text-foreground">JSON file</h2>
        <ul className="list-disc space-y-1.5 pl-5 text-foreground/85">
          <li>
            JSON with <code className="text-xs">theme</code>,{" "}
            <code className="text-xs">source</code>, <code className="text-xs">baseline</code>,{" "}
            <code className="text-xs">years</code> and <code className="text-xs">metrics</code>
          </li>
          <li>
            <code className="text-xs">theme</code> matches the theme selected here
          </li>
          <li>Years in increasing order, no repeats</li>
          <li>Sites keyed by official Ramsar Site number (e.g. Lonar Lake = 2441)</li>
          <li>
            One value per year for each site; <code className="text-xs">null</code> for a missing
            year, not 0
          </li>
          <li>Definitions and reference period as shown on the theme page</li>
        </ul>
        <p className="border-t border-border pt-3 text-xs text-muted-foreground">
          A published file shows on the public pages straight away. The full format, with the agreed
          indicator definitions, is in <code>frontend/data/climate/README.md</code> in the project
          repository.
        </p>
      </aside>
    </div>
  );
}
