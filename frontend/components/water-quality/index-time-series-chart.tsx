"use client";

import type { EChartsOption } from "echarts";
import ReactECharts from "echarts-for-react";
import { useMemo } from "react";

import { SOURCE_LABELS } from "@/components/water-quality/analysis-panels";
import { axisStyle, baseChartOption } from "@/lib/charts/theme";
import { chartPalette } from "@/lib/maps/palette";
import type { TimeSeriesPoint } from "@/types/water-quality";

const fmt = (v: number | null) =>
  v === null
    ? "n/a"
    : v.toLocaleString("en-IN", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-IN", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });

/** Axis bounds fitted to the values (0.1 steps), kept inside the index range. */
function fittedRange(values: number[], visMin: number, visMax: number) {
  if (!values.length) return { min: visMin, max: visMax };
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = Math.max((hi - lo) * 0.1, 0.05);
  return {
    min: Math.max(visMin, Math.floor((lo - pad) * 10) / 10),
    max: Math.min(visMax, Math.ceil((hi + pad) * 10) / 10),
  };
}

/** Ordinary least-squares line through (time, value), as a chart's linear trendline. */
function linearTrend(xy: [number, number][]): [number, number][] | null {
  if (xy.length < 2) return null;
  const n = xy.length;
  const mx = xy.reduce((a, [x]) => a + x, 0) / n;
  const my = xy.reduce((a, [, y]) => a + y, 0) / n;
  const sxx = xy.reduce((a, [x]) => a + (x - mx) ** 2, 0);
  if (sxx === 0) return null;
  const slope = xy.reduce((a, [x, y]) => a + (x - mx) * (y - my), 0) / sxx;
  const x0 = xy[0][0];
  const x1 = xy[n - 1][0];
  return [
    [x0, my + slope * (x0 - mx)],
    [x1, my + slope * (x1 - mx)],
  ];
}

/**
 * Wetland-mean index for every fixed window of the period: one line through
 * all windows (each marker is a window; the tooltip says how its value was
 * obtained), the period mean as a dashed line and a linear trend.
 */
export function IndexTimeSeriesChart({
  points,
  indexKey,
  windowLabel,
  mean,
  color,
  visMin,
  visMax,
  height = 340,
}: {
  points: TimeSeriesPoint[];
  indexKey: string;
  windowLabel: string;
  mean: number;
  color: string;
  visMin: number;
  visMax: number;
  height?: number;
}) {
  const option = useMemo<EChartsOption>(() => {
    const base = baseChartOption();
    const valued = points.filter((p): p is TimeSeriesPoint & { value: number } => p.value !== null);
    const xy = valued.map((p) => [Date.parse(p.mid), p.value] as [number, number]);
    const byTime = new Map(valued.map((p) => [Date.parse(p.mid), p]));
    const range = fittedRange([...xy.map(([, y]) => y), mean], visMin, visMax);
    const trend = linearTrend(xy);
    const first = xy[0]?.[0];
    const last = xy[xy.length - 1]?.[0];
    return {
      ...base,
      aria: {
        enabled: true,
        label: {
          description: `${indexKey} ${windowLabel} composite wetland mean for ${valued.length} windows; period mean ${fmt(mean)}`,
        },
      },
      grid: { ...(base.grid as object), top: 16, bottom: 84 },
      legend: { bottom: 34, textStyle: { color: chartPalette.text, fontSize: 11 } },
      tooltip: {
        ...base.tooltip,
        trigger: "item",
        formatter: (params) => {
          const item = Array.isArray(params) ? params[0] : params;
          if (item.seriesIndex !== 0) {
            return `${item.seriesName}: <strong>${fmt((item.value as [number, number])[1])}</strong>`;
          }
          const p = byTime.get((item.value as [number, number])[0]);
          if (!p) return "";
          return [
            `<strong>${dayLabel(p.window_start)} – ${dayLabel(p.window_end)}</strong>`,
            `${indexKey}: <strong>${fmt(p.value)}</strong>`,
            p.source ? SOURCE_LABELS[p.source] : "",
            p.scene_count !== null ? `Sentinel-2 tiles in window: ${p.scene_count}` : "",
          ]
            .filter(Boolean)
            .join("<br/>");
        },
      },
      xAxis: { type: "time", ...axisStyle, splitLine: { show: false } },
      yAxis: { type: "value", min: range.min, max: range.max, ...axisStyle },
      dataZoom: [
        { type: "inside", filterMode: "none" },
        {
          type: "slider",
          height: 18,
          bottom: 8,
          filterMode: "none",
          borderColor: chartPalette.axis,
        },
      ],
      series: [
        {
          name: `${indexKey} ${windowLabel} Composite`,
          type: "line",
          data: xy,
          symbol: "circle",
          symbolSize: 4,
          lineStyle: { color, width: 1.5 },
          itemStyle: { color },
          emphasis: { scale: 1.8 },
        },
        {
          name: `Period Mean (${mean.toFixed(3)})`,
          type: "line",
          data:
            first !== undefined && last !== undefined
              ? [
                  [first, mean],
                  [last, mean],
                ]
              : [],
          symbol: "none",
          lineStyle: { color: "#c0392b", width: 2, type: [6, 4] },
          itemStyle: { color: "#c0392b" },
        },
        {
          name: "Linear Trend",
          type: "line",
          data: trend ?? [],
          symbol: "none",
          lineStyle: { color: "#34495e", width: 2, opacity: 0.7 },
          itemStyle: { color: "#34495e" },
        },
      ],
    };
  }, [points, indexKey, windowLabel, mean, color, visMin, visMax]);

  return <ReactECharts option={option} style={{ height }} notMerge lazyUpdate />;
}
