"use client";

import { useRouter } from "next/navigation";
import {
  CartesianGrid,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatEpa } from "@/lib/nfl-team-stats";
import type { NflTeamSummary } from "@/lib/types";

/**
 * Every NFL team placed by offensive EPA/play (x) and defensive EPA/play
 * allowed (y, inverted so good defenses sit high). Top-right is good on both
 * sides. Clicking a team opens its page.
 */

interface Point {
  team: string;
  name: string;
  off: number;
  def: number;
}

const fmt = (v: number) => formatEpa(v);

export default function EpaScatter({
  teams,
  names,
}: {
  teams: NflTeamSummary[];
  names: Record<string, string>;
}) {
  const router = useRouter();
  const points: Point[] = teams
    .filter((t) => t.offEpa !== null && t.defEpa !== null)
    .map((t) => ({ team: t.team, name: names[t.team] ?? t.team, off: t.offEpa!, def: t.defEpa! }));

  if (points.length === 0) {
    return (
      <p className="text-sm text-ink-subtle">
        EPA has not been ingested for this season yet (run{" "}
        <code className="rounded bg-sunken px-1 text-xs">just backfill-nfl-team-volume</code>).
      </p>
    );
  }

  const avgOff = points.reduce((s, p) => s + p.off, 0) / points.length;
  const avgDef = points.reduce((s, p) => s + p.def, 0) / points.length;
  const pad = 0.03;
  const xs = points.map((p) => p.off);
  const ys = points.map((p) => p.def);
  const xDomain = [Math.min(...xs) - pad, Math.max(...xs) + pad];
  const yDomain = [Math.min(...ys) - pad, Math.max(...ys) + pad];

  return (
    <div className="h-[420px] sm:h-[480px]">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 16, right: 20, bottom: 24, left: 4 }}>
          <CartesianGrid stroke="var(--line)" />
          <XAxis
            type="number"
            dataKey="off"
            domain={xDomain}
            tickFormatter={fmt}
            tick={{ fill: "var(--ink-subtle)", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "var(--line-strong)" }}
            label={{
              value: "Offense EPA/play →  better",
              position: "insideBottom",
              offset: -14,
              fill: "var(--ink-subtle)",
              fontSize: 12,
            }}
          />
          <YAxis
            type="number"
            dataKey="def"
            domain={yDomain}
            reversed
            tickFormatter={fmt}
            tick={{ fill: "var(--ink-subtle)", fontSize: 11 }}
            tickLine={false}
            axisLine={false}
            width={72}
            label={{
              value: "Defense EPA/play allowed (better ↑)",
              angle: -90,
              position: "insideLeft",
              offset: 4,
              fill: "var(--ink-subtle)",
              fontSize: 12,
              style: { textAnchor: "middle" },
            }}
          />
          <ReferenceLine x={avgOff} stroke="var(--line-strong)" strokeDasharray="4 4" />
          <ReferenceLine y={avgDef} stroke="var(--line-strong)" strokeDasharray="4 4" />
          <Tooltip
            cursor={false}
            content={({ active, payload }) => {
              const p = active ? (payload?.[0]?.payload as Point | undefined) : undefined;
              if (!p) return null;
              return (
                <div className="rounded-lg border border-line-strong bg-raised px-3 py-2 text-xs shadow-lg">
                  <div className="font-semibold text-ink">{p.name}</div>
                  <div className="text-ink-muted">Offense {fmt(p.off)} · Defense {fmt(p.def)}</div>
                </div>
              );
            }}
          />
          <Scatter
            data={points}
            fill="var(--accent)"
            isAnimationActive={false}
            cursor="pointer"
            onClick={(p: { team?: string; payload?: Point }) => {
              const team = p.payload?.team ?? p.team;
              if (team) router.push(`/nfl-teams/${team}`);
            }}
          >
            <LabelList
              dataKey="team"
              position="top"
              offset={7}
              style={{ fill: "var(--ink-muted)", fontSize: 10.5, fontWeight: 600 }}
            />
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}
