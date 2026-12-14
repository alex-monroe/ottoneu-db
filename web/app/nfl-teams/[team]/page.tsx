import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import PageShell from "@/components/PageShell";
import TargetShareChart from "@/components/TargetShareChart";
import { TEAM_NAME_BY_CODE, teamDivision, teamFullName } from "@/lib/nfl-divisions";
import {
  fetchLatestNflTeamSeason,
  fetchNflGames,
  fetchTargetShare,
  fetchTeamSummaries,
} from "@/lib/nfl-teams";
import {
  formatEpa,
  formatRecord,
  formatSpread,
  ordinal,
  teamRecord,
  teamSchedule,
  upcomingGames,
} from "@/lib/nfl-team-stats";
import type { NflTeamGame, NflTeamSummary } from "@/lib/types";

export const revalidate = 3600;

interface Props {
  params: Promise<{ team: string }>;
}

export async function generateMetadata({ params }: Props) {
  const { team } = await params;
  const code = team.toUpperCase();
  return { title: TEAM_NAME_BY_CODE[code] ? teamFullName(code) : "NFL Team" };
}

const UPCOMING = 3;
const TEAM_COUNT = 32;
/** Ranks at or past SOFT_RANK are bottom-quarter; at or under TOUGH_RANK, top-quarter. */
const SOFT_RANK = 25;
const TOUGH_RANK = 8;

export default async function NflTeamPage({ params }: Props) {
  const { team } = await params;
  const code = team.toUpperCase();
  if (!TEAM_NAME_BY_CODE[code]) notFound();
  if (code !== team) redirect(`/nfl-teams/${code}`);

  const season = await fetchLatestNflTeamSeason();
  if (season === null) notFound();

  const [summaries, games, targets] = await Promise.all([
    fetchTeamSummaries(season),
    fetchNflGames(season),
    fetchTargetShare(code, season),
  ]);
  const byTeam = new Map(summaries.map((s) => [s.team, s]));
  const summary = byTeam.get(code);
  const schedule = teamSchedule(games, code);
  const next = upcomingGames(schedule, UPCOMING);
  const lastWeek = targets.reduce(
    (m, s) => Math.max(m, ...s.points.map((p) => p.week)),
    0,
  );
  const division = teamDivision(code);

  return (
    <PageShell width="wide">
      <header>
        <Link href="/nfl-teams" className="text-sm text-ink-subtle hover:text-ink">
          ← NFL Teams
        </Link>
        <h1 className="mt-1 text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          {teamFullName(code)}
        </h1>
        <p className="mt-1 text-sm text-ink-subtle">
          {[division, schedule.length > 0 ? formatRecord(teamRecord(schedule)) : null, `${season} season`]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </header>

      <TeamStats summary={summary} />

      <section className="rounded-xl border border-line bg-raised p-4 sm:p-5">
        <h2 className="text-lg font-semibold text-ink">Upcoming matchups</h2>
        <p className="mb-3 text-sm text-ink-subtle">
          Lines from nflverse; implied total is this team&apos;s share of the over/under. Opponent
          defensive ranks are EPA/play allowed (1st = toughest).
        </p>
        {next.length === 0 ? (
          <p className="text-sm text-ink-subtle">No upcoming games on the schedule.</p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {next.map((g) => (
              <MatchupCard key={g.gameId} game={g} opponent={byTeam.get(g.opponent)} />
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-line bg-raised p-4 sm:p-5">
        <h2 className="text-lg font-semibold text-ink">Who&apos;s getting the targets</h2>
        <p className="mb-3 text-sm text-ink-subtle">
          Each line is a player&apos;s share of team targets over his last three games played; faint
          dots are single games and dashes bridge games he missed. Switch to air-yards share or
          WOPR (1.5 × target share + 0.7 × air-yards share), and pick up to six players.
        </p>
        <TargetShareChart series={targets} maxWeek={Math.max(lastWeek, 1)} />
      </section>

      <section className="rounded-xl border border-line bg-raised p-4 sm:p-5">
        <h2 className="mb-3 text-lg font-semibold text-ink">Schedule</h2>
        <ScheduleTable schedule={schedule} byTeam={byTeam} />
      </section>
    </PageShell>
  );
}

function TeamStats({ summary }: { summary: NflTeamSummary | undefined }) {
  if (!summary) {
    return <p className="text-sm text-ink-subtle">No play-by-play for this team yet.</p>;
  }
  const r = summary.ranks;
  const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);
  const offense = [
    { label: "EPA / play", value: formatEpa(summary.offEpa), rank: r.offEpa, hero: true },
    { label: "Pass EPA / dropback", value: formatEpa(summary.offPassEpa), rank: r.offPassEpa },
    { label: "Rush EPA / carry", value: formatEpa(summary.offRushEpa), rank: r.offRushEpa },
    { label: "Success rate", value: pct(summary.offSuccess), rank: null },
    { label: "Plays / game", value: summary.playsPerGame.toFixed(1), rank: r.playsPerGame },
    { label: "Neutral pass rate", value: pct(summary.neutralPassRate), rank: r.neutralPassRate },
  ];
  const defense = [
    { label: "EPA / play allowed", value: formatEpa(summary.defEpa), rank: r.defEpa, hero: true },
    { label: "Pass EPA allowed", value: formatEpa(summary.defPassEpa), rank: r.defPassEpa },
    { label: "Rush EPA allowed", value: formatEpa(summary.defRushEpa), rank: r.defRushEpa },
    { label: "Success rate allowed", value: pct(summary.defSuccess), rank: null },
  ];
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
      <StatGroup title="Offense" stats={offense} className="lg:col-span-3" />
      <StatGroup title="Defense" stats={defense} className="lg:col-span-2" />
    </div>
  );
}

function StatGroup({
  title,
  stats,
  className = "",
}: {
  title: string;
  stats: { label: string; value: string; rank: number | null; hero?: boolean }[];
  className?: string;
}) {
  return (
    <section className={`rounded-xl border border-line bg-raised p-4 sm:p-5 ${className}`}>
      <h2 className="mb-3 text-sm font-semibold text-ink-muted">{title}</h2>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-3">
        {stats.map((s) => (
          <div key={s.label}>
            <dt className="text-xs text-ink-subtle">{s.label}</dt>
            <dd className={`tabular-nums text-ink ${s.hero ? "text-3xl font-bold" : "text-xl font-semibold"}`}>
              {s.value}
            </dd>
            {s.rank !== null && (
              <dd className={`text-xs ${rankTone(s.rank)}`}>{ordinal(s.rank)} of {TEAM_COUNT}</dd>
            )}
          </div>
        ))}
      </dl>
    </section>
  );
}

/** Rank text colour: top quarter positive, bottom quarter negative. */
function rankTone(rank: number): string {
  if (rank <= TOUGH_RANK) return "text-positive";
  if (rank >= SOFT_RANK) return "text-negative";
  return "text-ink-subtle";
}

/** An opposing defense from the offense's side: a weak defense (high rank) is good news. */
function matchupTone(rank: number | null): string {
  if (rank === null) return "text-ink-subtle";
  if (rank >= SOFT_RANK) return "text-positive";
  if (rank <= TOUGH_RANK) return "text-negative";
  return "text-ink";
}

function formatGameDate(g: NflTeamGame): string {
  if (!g.gameday) return "";
  const d = new Date(`${g.gameday}T00:00:00Z`);
  const day = d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });
  return g.gametime ? `${day}, ${formatKickoff(g.gametime)} ET` : day;
}

function formatKickoff(hhmm: string): string {
  const [h, m] = hhmm.split(":").map(Number);
  const suffix = h >= 12 ? "pm" : "am";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return m ? `${h12}:${String(m).padStart(2, "0")}${suffix}` : `${h12}${suffix}`;
}

function MatchupCard({ game, opponent }: { game: NflTeamGame; opponent: NflTeamSummary | undefined }) {
  const passRank = opponent?.ranks.defPassEpa ?? null;
  const rushRank = opponent?.ranks.defRushEpa ?? null;
  return (
    <div className="rounded-lg border border-line bg-page p-4">
      <div className="text-xs text-ink-subtle">
        Week {game.week} · {formatGameDate(game)}
      </div>
      <div className="mt-1 text-lg font-semibold text-ink">
        {game.home ? "vs" : "@"}{" "}
        <Link href={`/nfl-teams/${game.opponent}`} className="hover:underline">
          {teamFullName(game.opponent)}
        </Link>
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-sm tabular-nums">
        <div>
          <dt className="text-xs text-ink-subtle">Spread</dt>
          <dd className="font-semibold text-ink">{formatSpread(game.spread)}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-subtle">Total</dt>
          <dd className="font-semibold text-ink">{game.total ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-subtle">Implied</dt>
          <dd className="font-semibold text-ink">{game.impliedTotal?.toFixed(1) ?? "—"}</dd>
        </div>
      </dl>
      <div className="mt-3 flex gap-4 border-t border-line pt-3 text-xs">
        <span className="text-ink-subtle">
          Opp pass D <span className={matchupTone(passRank)}>{ordinal(passRank)}</span>
        </span>
        <span className="text-ink-subtle">
          Opp rush D <span className={matchupTone(rushRank)}>{ordinal(rushRank)}</span>
        </span>
      </div>
    </div>
  );
}

function ScheduleTable({
  schedule,
  byTeam,
}: {
  schedule: NflTeamGame[];
  byTeam: Map<string, NflTeamSummary>;
}) {
  if (schedule.length === 0) {
    return (
      <p className="text-sm text-ink-subtle">
        No schedule loaded yet (run <code className="rounded bg-sunken px-1 text-xs">just backfill-nfl-games</code>).
      </p>
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-xs text-ink-subtle">
            <th className="py-2 pr-3 font-medium">Wk</th>
            <th className="py-2 pr-3 font-medium">Opponent</th>
            <th className="py-2 pr-3 font-medium">Result / line</th>
            <th className="py-2 pr-3 text-right font-medium">Implied</th>
            <th className="py-2 text-right font-medium">Opp D EPA</th>
          </tr>
        </thead>
        <tbody>
          {schedule.map((g) => {
            const played = g.pointsFor !== null && g.pointsAgainst !== null;
            const outcome = played
              ? g.pointsFor! > g.pointsAgainst! ? "W" : g.pointsFor! < g.pointsAgainst! ? "L" : "T"
              : null;
            const opp = byTeam.get(g.opponent);
            return (
              <tr key={g.gameId} className="border-b border-line last:border-0">
                <td className="py-2 pr-3 tabular-nums text-ink-subtle">{g.week}</td>
                <td className="py-2 pr-3 text-ink">
                  {g.home ? "vs" : "@"}{" "}
                  <Link href={`/nfl-teams/${g.opponent}`} className="hover:underline">
                    {teamFullName(g.opponent)}
                  </Link>
                </td>
                <td className="py-2 pr-3 tabular-nums">
                  {played ? (
                    <span className={outcome === "W" ? "text-positive" : outcome === "L" ? "text-negative" : "text-ink"}>
                      {outcome} {g.pointsFor}–{g.pointsAgainst}
                    </span>
                  ) : (
                    <span className="text-ink-muted">
                      {formatSpread(g.spread)}
                      {g.total !== null ? ` · o/u ${g.total}` : ""}
                    </span>
                  )}
                </td>
                <td className="py-2 pr-3 text-right tabular-nums text-ink-muted">
                  {g.impliedTotal?.toFixed(1) ?? "—"}
                </td>
                <td className="py-2 text-right tabular-nums text-ink-muted">
                  {formatEpa(opp?.defEpa ?? null)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
