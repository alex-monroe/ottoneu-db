"use client";

import { useMemo, useState } from "react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TargetSharePoint, TargetShareSeries, UsageShares } from "@/lib/types";

/**
 * Rolling 3-game target share for a team's pass-catchers, one line per player.
 * Faint dots are single-game share; a dashed bridge spans games a player
 * missed. Everything is computed on the server (lib/nfl-team-stats.ts); this
 * only draws it.
 *
 * Colors follow the player, not his rank: a player keeps the slot he was given
 * when selected, and up to six can be on at once (--series-1…6).
 *
 * The long-dashed flat line in a player's color is what the active projection
 * model assumed coming into the season (its prior-seasons share features); the
 * table under the chart puts that next to season-to-date and the last 3 games.
 */

type Metric = "share3" | "airShare3" | "wopr3";

const METRICS: { key: Metric; label: string }[] = [
  { key: "share3", label: "Target share" },
  { key: "airShare3", label: "Air-yards share" },
  { key: "wopr3", label: "WOPR" },
];

/** The UsageShares field that matches each rolling metric. */
const USAGE_KEY: Record<Metric, keyof UsageShares> = {
  share3: "share",
  airShare3: "airShare",
  wopr3: "wopr",
};

const MAX_SELECTED = 6;
const TABLE_ROWS = 8;
const DEFAULT_SELECTED = 4;
const slotColor = (slot: number) => `var(--series-${slot + 1})`;

function formatValue(metric: Metric, v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return metric === "wopr3" ? v.toFixed(2) : `${Math.round(v * 100)}%`;
}

/** A gap between two values: "+12 pts" for shares, "+0.25" for WOPR. */
function formatDelta(metric: Metric, d: number | null): string {
  if (d === null) return "—";
  const sign = d > 0 ? "+" : d < 0 ? "−" : "";
  const abs = Math.abs(d);
  return metric === "wopr3" ? `${sign}${abs.toFixed(2)}` : `${sign}${Math.round(abs * 100)} pts`;
}

/** His most recent rolling value for the metric, if he has one yet. */
function latestValue(s: TargetShareSeries, metric: Metric): number | null {
  for (let i = s.points.length - 1; i >= 0; i--) {
    const v = s.points[i][metric];
    if (v !== null) return v;
  }
  return null;
}

interface Props {
  series: TargetShareSeries[];
  /** Last week to draw on the x-axis. */
  maxWeek: number;
}

export default function TargetShareChart({ series, maxWeek }: Props) {
  const [metric, setMetric] = useState<Metric>("share3");
  const hasProjection = series.some((s) => s.projected !== null);
  const [showProjection, setShowProjection] = useState(true);
  const key = USAGE_KEY[metric];
  // player id → color slot (0-based)
  const [slots, setSlots] = useState<Map<string, number>>(
    () => new Map(series.slice(0, DEFAULT_SELECTED).map((s, i) => [s.playerId, i])),
  );

  const toggle = (id: string) => {
    setSlots((prev) => {
      const next = new Map(prev);
      if (next.has(id)) {
        next.delete(id);
      } else if (next.size < MAX_SELECTED) {
        const used = new Set(next.values());
        let slot = 0;
        while (used.has(slot)) slot++;
        next.set(id, slot);
      }
      return next;
    });
  };

  const selected = series.filter((s) => slots.has(s.playerId));
  const pointBy = useMemo(() => {
    const m = new Map<string, Map<number, TargetSharePoint>>();
    for (const s of series) m.set(s.playerId, new Map(s.points.map((p) => [p.week, p])));
    return m;
  }, [series]);

  const data = useMemo(() => {
    const rows: Record<string, number | null>[] = [];
    for (let week = 1; week <= maxWeek; week++) {
      const row: Record<string, number | null> = { week };
      for (const s of series) {
        const p = pointBy.get(s.playerId)?.get(week);
        row[s.playerId] = p ? p[metric] : null;
        row[`${s.playerId}:g`] = p && metric === "share3" ? p.share : null;
      }
      rows.push(row);
    }
    return rows;
  }, [series, pointBy, metric, maxWeek]);

  const yMax = metric === "wopr3" ? 1.2 : metric === "airShare3" ? 0.6 : 0.5;
  const ticks =
    metric === "wopr3" ? [0, 0.3, 0.6, 0.9, 1.2] : metric === "airShare3" ? [0, 0.2, 0.4, 0.6] : [0, 0.1, 0.2, 0.3, 0.4, 0.5];

  if (series.length === 0) {
    return <p className="text-sm text-ink-subtle">No receiving data for this season yet.</p>;
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Metric">
        {METRICS.map((m) => (
          <button
            key={m.key}
            type="button"
            aria-pressed={metric === m.key}
            onClick={() => setMetric(m.key)}
            className={`rounded-full border px-3 py-1.5 text-sm transition-colors ${
              metric === m.key
                ? "border-ink bg-ink text-ink-inverse"
                : "border-line-strong text-ink-muted hover:text-ink"
            }`}
          >
            {m.label}
          </button>
        ))}
        {hasProjection && (
          <label className="ml-auto flex cursor-pointer items-center gap-2 text-sm text-ink-muted">
            <input
              type="checkbox"
              checked={showProjection}
              onChange={(e) => setShowProjection(e.target.checked)}
              className="h-4 w-4 accent-[var(--ink)]"
            />
            <svg aria-hidden width="22" height="6" className="text-ink-muted">
              <line x1="0" y1="3" x2="22" y2="3" stroke="currentColor" strokeWidth="1.5" strokeDasharray="6 3" />
            </svg>
            Projection
          </label>
        )}
      </div>

      <div className="h-72 sm:h-80">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis
              dataKey="week"
              type="number"
              domain={[1, maxWeek]}
              ticks={Array.from({ length: maxWeek }, (_, i) => i + 1)}
              tick={{ fill: "var(--ink-subtle)", fontSize: 11 }}
              tickLine={false}
              axisLine={{ stroke: "var(--line-strong)" }}
            />
            <YAxis
              domain={[0, yMax]}
              ticks={ticks}
              allowDataOverflow
              tickFormatter={(v: number) => formatValue(metric, v)}
              tick={{ fill: "var(--ink-subtle)", fontSize: 11 }}
              tickLine={false}
              axisLine={false}
              width={44}
            />
            <Tooltip
              content={({ active, label }) =>
                active && typeof label === "number" ? (
                  <WeekTooltip
                    week={label}
                    metric={metric}
                    players={selected.map((s) => ({
                      name: s.name,
                      color: slotColor(slots.get(s.playerId)!),
                      point: pointBy.get(s.playerId)?.get(label),
                      projected: showProjection ? (s.projected?.[key] ?? null) : null,
                    }))}
                  />
                ) : null
              }
            />
            {showProjection &&
              selected.map((s) => {
                const v = s.projected?.[key];
                if (v === null || v === undefined) return null;
                return (
                  <ReferenceLine
                    key={`${s.playerId}:proj`}
                    y={v}
                    stroke={slotColor(slots.get(s.playerId)!)}
                    strokeOpacity={0.55}
                    strokeWidth={1.5}
                    strokeDasharray="6 3"
                  />
                );
              })}
            {selected.map((s) => {
              const color = slotColor(slots.get(s.playerId)!);
              return [
                // Faint single-game dots (target share only)
                <Line
                  key={`${s.playerId}:g`}
                  dataKey={`${s.playerId}:g`}
                  stroke="none"
                  dot={{ r: 2.5, fill: color, fillOpacity: 0.3, stroke: "none" }}
                  activeDot={false}
                  isAnimationActive={false}
                  legendType="none"
                />,
                // Dashed bridge across missed games, drawn under the solid line
                <Line
                  key={`${s.playerId}:bridge`}
                  dataKey={s.playerId}
                  stroke={color}
                  strokeOpacity={0.6}
                  strokeWidth={1.5}
                  strokeDasharray="2 4"
                  dot={false}
                  activeDot={false}
                  connectNulls
                  isAnimationActive={false}
                />,
                <Line
                  key={s.playerId}
                  dataKey={s.playerId}
                  stroke={color}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4, stroke: "var(--raised)", strokeWidth: 2 }}
                  isAnimationActive={false}
                />,
              ];
            })}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="flex flex-wrap gap-2" role="group" aria-label="Players shown">
        {series.map((s) => {
          const slot = slots.get(s.playerId);
          const on = slot !== undefined;
          const full = !on && slots.size >= MAX_SELECTED;
          return (
            <button
              key={s.playerId}
              type="button"
              aria-pressed={on}
              disabled={full}
              onClick={() => toggle(s.playerId)}
              title={full ? `Up to ${MAX_SELECTED} players at once` : undefined}
              className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors disabled:opacity-40 ${
                on ? "border-line-strong bg-raised text-ink" : "border-line text-ink-subtle hover:text-ink"
              }`}
            >
              <span
                aria-hidden
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: on ? slotColor(slot) : "var(--line-strong)" }}
              />
              <span>{s.name}</span>
              <span className="text-xs text-ink-subtle">
                {s.position} · {formatValue(metric, latestValue(s, metric))}
              </span>
            </button>
          );
        })}
      </div>

      {hasProjection && <VsProjectionTable series={series.slice(0, TABLE_ROWS)} metric={metric} />}
    </div>
  );
}

function VsProjectionTable({ series, metric }: { series: TargetShareSeries[]; metric: Metric }) {
  const key = USAGE_KEY[metric];
  const label = METRICS.find((m) => m.key === metric)!.label;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <caption className="pb-2 text-left text-xs text-ink-subtle">
          {label} against the projection model&apos;s preseason assumption (its recency-weighted
          share over the prior three seasons). Gap = last 3 games minus projection.
        </caption>
        <thead>
          <tr className="border-b border-line text-left text-xs text-ink-subtle">
            <th className="py-1.5 pr-3 font-medium">Player</th>
            <th className="px-3 py-1.5 text-right font-medium">Projected</th>
            <th className="px-3 py-1.5 text-right font-medium">Season</th>
            <th className="px-3 py-1.5 text-right font-medium">Last 3</th>
            <th className="py-1.5 pl-3 text-right font-medium">Gap</th>
          </tr>
        </thead>
        <tbody>
          {series.map((s) => {
            const proj = s.projected?.[key] ?? null;
            const last3 = latestValue(s, metric);
            const gap = proj !== null && last3 !== null ? last3 - proj : null;
            return (
              <tr key={s.playerId} className="border-b border-line/60 last:border-0">
                <td className="py-1.5 pr-3 text-ink">
                  {s.name} <span className="text-xs text-ink-subtle">{s.position}</span>
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums text-ink-muted">
                  {proj === null ? <span className="text-xs text-ink-subtle">no prior</span> : formatValue(metric, proj)}
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums text-ink">
                  {formatValue(metric, s.seasonShares[key])}
                </td>
                <td className="px-3 py-1.5 text-right tabular-nums text-ink">{formatValue(metric, last3)}</td>
                <td className="py-1.5 pl-3 text-right tabular-nums font-medium text-ink">
                  {gap !== null && Math.abs(gap) >= 0.005 && (
                    <span aria-hidden className="mr-1 text-ink-subtle">
                      {gap > 0 ? "▲" : "▼"}
                    </span>
                  )}
                  {formatDelta(metric, gap)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function WeekTooltip({
  week,
  metric,
  players,
}: {
  week: number;
  metric: Metric;
  players: {
    name: string;
    color: string;
    point: TargetSharePoint | undefined;
    projected: number | null;
  }[];
}) {
  return (
    <div className="min-w-52 rounded-lg border border-line-strong bg-raised px-3 py-2 text-xs shadow-lg">
      <div className="mb-1 font-semibold text-ink">Week {week}</div>
      {players.map((p) => (
        <div key={p.name} className="flex justify-between gap-4 py-0.5">
          <span className="flex items-center gap-1.5 text-ink">
            <span className="inline-block h-2 w-2 rounded-full" style={{ background: p.color }} />
            {p.name}
          </span>
          <span className="tabular-nums text-ink">
            {p.point ? (
              <>
                {formatValue(metric, p.point[metric])}{" "}
                <span className="text-ink-subtle">
                  ({p.point.targets}/{p.point.teamTargets} tgt)
                </span>
              </>
            ) : (
              <span className="text-ink-subtle">no game</span>
            )}
            {p.projected !== null && (
              <span className="ml-2 text-ink-subtle">proj {formatValue(metric, p.projected)}</span>
            )}
          </span>
        </div>
      ))}
    </div>
  );
}
