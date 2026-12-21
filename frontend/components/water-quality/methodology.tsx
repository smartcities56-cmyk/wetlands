import type { IndexDefinition } from "@/types/water-quality";

/**
 * Compact methodology summary. Formulas, status classes, references and
 * limitations are rendered from the backend's index definitions; the text
 * follows the project specification (docs/gee-functional-specification.md §29).
 */
export function Methodology({ indices }: { indices: IndexDefinition[] }) {
  return (
    <section
      aria-labelledby="wq-methodology"
      className="rounded-sm border border-border border-t-4 border-t-sedge bg-card p-5"
    >
      <h2
        id="wq-methodology"
        className="text-sm font-semibold tracking-wide text-muted-foreground uppercase"
      >
        Methodology &amp; limitations
      </h2>
      <div className="mt-3 grid gap-6 text-sm leading-relaxed text-foreground/85 lg:grid-cols-2">
        <div className="space-y-3">
          <p>
            <strong className="text-foreground">Satellite observations.</strong> Sentinel-2 MSI
            Level-2A surface reflectance, retrieved at request time from the{" "}
            <strong className="text-foreground">
              Copernicus Data Space Ecosystem through Sentinel Hub
            </strong>
            ; values are harmonized across ESA processing baselines.
          </p>
          <p>
            <strong className="text-foreground">Analysis area.</strong> Every result is computed
            only inside the wetland&apos;s boundary polygon (the ROI). The polygon defines{" "}
            <em>where</em> the analysis runs; Sentinel-2 provides the observations. Sites without a
            validated polygon are not analysed, and boundaries are never approximated from point
            coordinates.
          </p>
          <p>
            <strong className="text-foreground">Map.</strong> A composite of every Sentinel-2
            acquisition from 1 June 2025 to today: certain cloud (cloud probability 100 %), snow
            (snow probability 5 % or more), cloud shadow and thin cirrus are masked per pixel, and
            each pixel shows its most recent valid observation of the selected index, at 10 m where
            the wetland size allows (coarser for very large sites).
          </p>
          <p>
            <strong className="text-foreground">Time series.</strong> 5-day composites from 1
            November 2023 to today. In every window, no-data, defective, cloud, cloud-shadow, cirrus
            and snow pixels are masked (Sentinel-2 scene classification); the median of the valid
            pixels is averaged over the wetland at about 20,000 pixels per site (never finer than 20
            m). The dashed line is the period mean; the dark line is a linear trend.
          </p>
          <p>
            <strong className="text-foreground">Gap filling.</strong> Every window gives one
            observation, so every site has the same number of observations. A window without valid
            pixels is filled in this order: (1) valid pixels within ±10 days; (2) linear
            interpolation between valid windows at most 30 days apart, using images from up to 90
            days before the start as anchors; (3) the same window of the previous 3 years, shifted
            to join the nearest real values; (4) the nearest available value. Each window&apos;s
            source is listed in the data table and CSV. Statistics are calculated over all
            observations.
          </p>
          <p>
            <strong className="text-foreground">Status class.</strong> An indicative screening class
            derived from the period mean, not a calibrated measurement.
          </p>
        </div>
        <div>
          <table className="w-full border-collapse text-left text-sm">
            <caption className="mb-2 text-left text-xs text-muted-foreground">
              Indices (normalized differences of Sentinel-2 bands; range −1 to +1)
            </caption>
            <thead>
              <tr className="border-b border-border text-xs text-muted-foreground">
                <th className="py-1.5 pr-3 font-semibold">Index</th>
                <th className="py-1.5 pr-3 font-semibold">Formula and status classes</th>
              </tr>
            </thead>
            <tbody>
              {indices.map((index) => (
                <tr key={index.key} className="border-b border-border last:border-b-0">
                  <td className="py-2 pr-3 align-top">
                    <span className="font-semibold text-foreground">{index.key}</span>
                    <span className="block text-xs text-muted-foreground">{index.name}</span>
                  </td>
                  <td className="py-2 pr-3 align-top text-xs">
                    <span className="font-mono text-foreground">{index.formula}</span>
                    <span className="block text-muted-foreground">
                      {index.purpose} Bands: {index.band_note}.
                    </span>
                    <span className="mt-1 block text-foreground/85">
                      {index.classes.map((c) => `${c.range} ${c.name.toLowerCase()}`).join(" · ")}
                    </span>
                    <span className="mt-1 block text-muted-foreground">
                      Limitations: {index.limits}
                    </span>
                    <span className="mt-1 block text-muted-foreground italic">
                      {index.reference}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-xs text-muted-foreground">
            Bands: B03 green (10 m), B04 red (10 m), B05 red edge 1 (20 m), B08 near-infrared (10
            m), B11 short-wave infrared 1 (20 m). Each map lists its data provenance.
          </p>
        </div>
      </div>
    </section>
  );
}
