import Link from "next/link";
import PageShell from "@/components/PageShell";
import EpaScatter from "@/components/EpaScatter";
import { DIVISIONS, TEAM_NAME_BY_CODE, teamFullName } from "@/lib/nfl-divisions";
import {
  fetchLatestNflTeamSeason,
  fetchNflGames,
  fetchTeamSummaries,
  fetchTeamWeekRows,
} from "@/lib/nfl-teams";
import {
  formatEpa,
  formatRecord,
  formatSpread,
  teamRecord,
  teamSchedule,
  upcomingGames,
} from "@/lib/nfl-team-stats";
import type { NflTeamGame, NflTeamSummary } from "@/lib/types";

export const revalidate = 3600;

export const metadata = { title: "NFL Teams" };

export default async function NflTeamsPage() {
  const season = await fetchLatestNflTeamSeason();
  if (season === null) {
    return (
      <PageShell>
        <h1 className="text-3xl font-bold tracking-tight text-ink">NFL Teams</h1>
        <p className="text-ink-subtle">
          No team data yet. Run <code className="rounded bg-sunken px-1.5 py-0.5 text-xs">just backfill-nfl-team-volume</code>.
        </p>
      </PageShell>
    );
  }

  const [summaries, games, weekRows] = await Promise.all([
    fetchTeamSummaries(season),
    fetchNflGames(season),
    fetchTeamWeekRows(season),
  ]);
  const byTeam = new Map(summaries.map((s) => [s.team, s]));
  const throughWeek = weekRows.reduce((m, r) => Math.max(m, r.week), 0);

  return (
    <PageShell width="wide">
      <header>
        <h1 className="text-3xl font-bold tracking-tight text-ink">NFL Teams</h1>
        <p className="mt-1 text-sm text-ink-subtle">
          {season} regular season{throughWeek > 0 ? `, through week ${throughWeek}` : ""}. Offense
          and defense by EPA per play from nflverse play-by-play; pick a team for its schedule,
          lines and who&apos;s getting the targets.
        </p>
      </header>

      <section className="rounded-xl border border-line bg-raised p-4 sm:p-5">
        <h2 className="text-lg font-semibold text-ink">Who&apos;s good on both sides of the ball</h2>
        <p className="mb-2 text-sm text-ink-subtle">
          Top right is efficient on offense and stingy on defense. Dashed lines are the league
          average. Click a team to open it.
        </p>
        <EpaScatter teams={summaries} names={TEAM_NAME_BY_CODE} />
      </section>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {DIVISIONS.map((d) => (
          <section
            key={`${d.conference}-${d.direction}`}
            className="rounded-xl border border-line bg-raised p-4"
          >
            <h2 className="mb-2 text-sm font-semibold text-ink-muted">
              {d.conference} {d.direction}
            </h2>
            <ul className="divide-y divide-line">
              {d.teams.map((t) => (
                <TeamRow
                  key={t.code}
                  code={t.code}
                  summary={byTeam.get(t.code)}
                  schedule={teamSchedule(games, t.code)}
                />
              ))}
            </ul>
          </section>
        ))}
      </div>
    </PageShell>
  );
}

function TeamRow({
  code,
  summary,
  schedule,
}: {
  code: string;
  summary: NflTeamSummary | undefined;
  schedule: NflTeamGame[];
}) {
  const [next] = upcomingGames(schedule, 1);
  return (
    <li>
      <Link
        href={`/nfl-teams/${code}`}
        className="-mx-2 flex items-center gap-3 rounded-md px-2 py-2.5 hover:bg-sunken"
      >
        <div className="min-w-0 flex-1">
          <div className="truncate font-medium text-ink">{teamFullName(code)}</div>
          <div className="text-xs text-ink-subtle">
            {schedule.length > 0 ? formatRecord(teamRecord(schedule)) : "—"}
            {next && (
              <>
                {" · "}
                Wk {next.week} {next.home ? "vs" : "@"} {next.opponent}{" "}
                {next.spread !== null && formatSpread(next.spread)}
              </>
            )}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3 text-right text-xs tabular-nums">
          <Metric label="Off" value={summary?.offEpa ?? null} rank={summary?.ranks.offEpa ?? null} />
          <Metric label="Def" value={summary?.defEpa ?? null} rank={summary?.ranks.defEpa ?? null} />
        </div>
      </Link>
    </li>
  );
}

function Metric({ label, value, rank }: { label: string; value: number | null; rank: number | null }) {
  return (
    <div>
      <div className="text-ink">{formatEpa(value)}</div>
      <div className="text-[11px] text-ink-subtle">
        {label} {rank !== null ? `#${rank}` : ""}
      </div>
    </div>
  );
}
