"use client";

import { Upload } from "lucide-react";
import Link from "next/link";
import { useActionState } from "react";

import { uploadClimateDatasetAction } from "@/app/admin/actions";
import { FormMessage } from "@/components/admin/form-message";
import { inputClass, labelClass, primaryButton } from "@/components/admin/styles";

export type ThemeOption = { key: string; title: string; href: string };

export function UploadForm({
  themes,
  initialTheme,
}: {
  themes: ThemeOption[];
  initialTheme?: string;
}) {
  const [state, action, pending] = useActionState(uploadClimateDatasetAction, undefined);
  const dataset = state?.dataset;
  const theme = themes.find((t) => t.key === dataset?.theme);

  return (
    <div className="space-y-5">
      {state?.error ? <FormMessage tone="error" title={state.error} /> : null}
      {dataset?.status === "FAILED" ? (
        <FormMessage
          tone="error"
          title={`“${dataset.original_filename}” was not published: ${dataset.validation_errors?.length ?? 0} problem(s) found`}
          items={dataset.validation_errors ?? []}
        >
          <p className="mt-0.5">
            Fix these in the file and upload it again. The attempt is kept in the dataset history.
          </p>
        </FormMessage>
      ) : null}
      {dataset && dataset.status !== "FAILED" ? (
        <FormMessage
          tone="success"
          title={
            dataset.status === "PUBLISHED"
              ? `Published: ${dataset.name}`
              : `Valid, not published: ${dataset.name}`
          }
        >
          {dataset.summary?.mode === "add" ? (
            <p className="mt-0.5 font-medium">
              {dataset.summary.addedYears?.length
                ? `Added ${dataset.summary.addedYears.join(", ")}`
                : "No new years"}
              {dataset.summary.updatedYears?.length
                ? `; updated values for ${dataset.summary.updatedYears.join(", ")}`
                : ""}
              . The dataset now covers:
            </p>
          ) : null}
          {dataset.summary ? (
            <p className="mt-0.5">
              {dataset.summary.years
                ? `${dataset.summary.years[0]}–${dataset.summary.years[1]}`
                : ""}{" "}
              · {dataset.summary.siteCount} Ramsar Sites ·{" "}
              {dataset.summary.metrics.map((m) => m.label).join(", ")}
            </p>
          ) : null}
          <p className="mt-1.5 flex flex-wrap gap-4">
            {dataset.status === "PUBLISHED" && theme ? (
              <Link
                href={theme.href}
                className="font-semibold text-primary underline underline-offset-2"
              >
                View the public page
              </Link>
            ) : (
              <Link
                href="/admin/datasets"
                className="font-semibold text-primary underline underline-offset-2"
              >
                Publish it from Datasets
              </Link>
            )}
          </p>
        </FormMessage>
      ) : null}

      <form action={action} className="space-y-5 rounded-sm border border-border bg-card p-5">
        <div>
          <label htmlFor="theme" className={labelClass}>
            Climate theme
          </label>
          <select
            id="theme"
            name="theme"
            defaultValue={initialTheme ?? themes[0]?.key}
            className={inputClass}
          >
            {themes.map((t) => (
              <option key={t.key} value={t.key}>
                {t.title}
              </option>
            ))}
          </select>
        </div>
        <fieldset>
          <legend className={labelClass}>What does the file contain?</legend>
          <div className="mt-2 space-y-2">
            <label className="flex items-start gap-2 text-sm">
              <input
                type="radio"
                name="mode"
                value="add"
                defaultChecked
                className="mt-0.5 size-4 accent-[#243b6c]"
              />
              <span>
                <span className="font-semibold">New or corrected years only</span>
                <span className="block text-muted-foreground">
                  e.g. just 2026. Added to the data already published; earlier years are kept. An
                  empty cell leaves the published value unchanged.
                </span>
              </span>
            </label>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="radio"
                name="mode"
                value="replace"
                className="mt-0.5 size-4 accent-[#243b6c]"
              />
              <span>
                <span className="font-semibold">The complete dataset</span>
                <span className="block text-muted-foreground">
                  Replaces everything published for this theme with this file.
                </span>
              </span>
            </label>
          </div>
        </fieldset>
        <div>
          <label htmlFor="file" className={labelClass}>
            Dataset file (.csv or .json, up to 25 MB)
          </label>
          <input
            id="file"
            name="file"
            type="file"
            accept=".csv,text/csv,.json,application/json"
            required
            className="mt-1 block w-full text-sm text-foreground file:mr-3 file:h-10 file:cursor-pointer file:rounded-sm file:border file:border-border file:bg-muted file:px-3 file:text-sm file:font-medium file:text-foreground hover:file:border-primary"
          />
        </div>
        <fieldset className="space-y-3 rounded-sm border border-border p-4">
          <legend className="px-1 text-sm font-semibold text-foreground">
            For CSV files{" "}
            <span className="font-normal text-muted-foreground">
              (optional: left empty, these are kept from the version now published)
            </span>
          </legend>
          <div>
            <label htmlFor="source" className={labelClass}>
              Data source
            </label>
            <input
              id="source"
              name="source"
              maxLength={1000}
              placeholder="e.g. IMD gridded daily temperature, outputs supplied by the project team"
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="baseline" className={labelClass}>
              Baseline / reference period
            </label>
            <input
              id="baseline"
              name="baseline"
              maxLength={500}
              placeholder="e.g. 1991–2020"
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="method" className={labelClass}>
              Method note
            </label>
            <textarea
              id="method"
              name="method"
              rows={2}
              maxLength={4000}
              className={`${inputClass} h-auto py-2`}
            />
          </div>
        </fieldset>
        <div>
          <label htmlFor="description" className={labelClass}>
            Note <span className="font-normal text-muted-foreground">(optional)</span>
          </label>
          <textarea
            id="description"
            name="description"
            rows={2}
            maxLength={2000}
            placeholder="e.g. Recomputed with IMD 2025 data release"
            className={`${inputClass} h-auto py-2`}
          />
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            name="publish"
            defaultChecked
            className="mt-0.5 size-4 accent-[#243b6c]"
          />
          <span>
            <span className="font-semibold">Publish immediately if the file is valid</span>
            <span className="block text-muted-foreground">
              Replaces the version currently shown on the public page. Earlier versions stay in the
              history and can be republished.
            </span>
          </span>
        </label>
        <button type="submit" disabled={pending} className={primaryButton}>
          <Upload className="size-4" aria-hidden="true" />
          {pending ? "Validating…" : "Upload and validate"}
        </button>
      </form>
    </div>
  );
}
