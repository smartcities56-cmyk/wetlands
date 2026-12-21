# Climate indicator datasets

The four climate monitoring pages read one JSON file per theme from this folder:

| Theme | File | Page |
|---|---|---|
| Wetland Drought | `wetland-drought.json` | `/climate/drought` |
| Precipitation Extremes | `precipitation-extremes.json` | `/climate/precipitation` |
| Heat Waves | `heat-waves.json` | `/climate/heat-waves` |
| Cold Waves | `cold-waves.json` | `/climate/cold-waves` |

If a file is missing, its page shows a "dataset not loaded" notice. The portal never estimates or fills in values. Files are checked when the site is built (`npm run build`), and a file that breaks any rule below stops the build with a message naming the problem.

## File format

```jsonc
{
  "theme": "heat-waves",              // must match the file name
  "source": "IMD gridded Tmax/Tmin, 0.25°",   // shown on the page as the data source
  "baseline": "1991–2020",            // reference period for the percentiles
  "method": "Optional one-paragraph description of how the values were computed.",
  "updated": "2026-10-01",            // optional, date the file was produced
  "years": [1991, 1992, 1993],        // one entry per year, in order
  "metrics": [
    {
      "key": "hw_days",
      "label": "Heat-wave days",
      "unit": "days/year",
      "description": "Optional. Shown under the metric selector.",
      "values": {
        "2441": [null, null, null],   // Ramsar Site no. → one value per entry in "years"
        "229":  [null, null, null]
      }
    }
  ]
}
```

(The `null`s above only show the shape. Put the computed numbers there.)

Rules:

- **Site keys** are official Ramsar Site numbers, as used in `data/ramsar-sites.json` (for example Lonar Lake is `2441`, Chilika Lake is `229`). An unknown number stops the build.
- **Each values array must have exactly as many entries as `years`.** Use `null` for a year with no valid value (for example missing input data). Don't use `0` for that, because `0` means "none occurred".
- A site that is missing from a metric simply shows as "no data" (grey) on the map.
- A file can hold any number of metrics. The page offers them in the order given.

## Agreed indicator definitions

These are the definitions of the datasets supplied by the project team (see 'Indices Terminology.docx' in backend/data). They are shown on each theme page.

| Theme | Definition | Recommended metrics (`key`, unit) |
|---|---|---|
| Heat waves | ≥ 3 consecutive April–June days with daily **Tmax above the 90th percentile** of April–June Tmax (1991–2020) | `hw_events` events/year · `hw_days` days/year · `hw_intensity` °C |
| Cold waves | ≥ 2 consecutive December–February days with daily **Tmin below the 10th percentile** of December–February Tmin (1991–2020); winters labelled by their January–February year | `cw_events` events/winter · `cw_days` days/winter · `cw_intensity` °C |
| Precipitation extremes | Wet day ≥ 2.5 mm; very wet day = rainfall above the **95th percentile of wet-day rainfall over 1951–2025** (supplied dataset); dry spell = run of days with 0 mm | `r95p` `r99p` mm/year · `rx1day` mm · `r10mm` days/year · `sdii` mm/day · `prcptot` mm/year · `cdd` `cwd` days |
| Wetland drought | **Wetland Drought Index** (WDI) from multi-scale SPI; mild 0–2, moderate 2–4, severe 4–6, extreme > 6 | `drought_months` months/year · `drought_events` events/year · `drought_mild` … `drought_extreme` months/year |

Use these keys where possible so the pages stay consistent across themes. Other metrics are also accepted.

`precipitation-extremes.json` is generated from the supplied indices with `python -m app.tools.import_precipitation_extremes` (backend); see that tool for the definitions verified against the daily data and the values left as `null`.

`heat-waves.json`, `cold-waves.json` and `wetland-drought.json` are generated from the supplied output archives with `python -m app.tools.import_climate_outputs` (backend).
