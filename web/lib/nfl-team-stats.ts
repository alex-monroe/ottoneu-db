/**
 * Pure computations behind the NFL Teams section (/nfl-teams): season EPA
 * summaries with league ranks, a team's schedule seen from its own side, and
 * rolling receiver target share. No I/O — the fetchers live in nfl-teams.ts.
 */

import type {
  NflGame,
  NflTeamGame,
  NflTeamSummary,
  NflTeamWeekRow,
  ReceivingGameRow,
  TargetSharePoint,
  TargetShareSeries,
  UsageShares,
} from "./types";

/** Games in the rolling target-share window. */
export const ROLLING_GAMES = 3;

const ratio = (num: number, den: number): number | null => (den > 0 ? num / den : null);

interface Sums {
  games: number;
  plays: number;
  neutralPass: number;
  neutralRush: number;
  epaPlays: number;
  epa: number;
  success: number;
  passPlays: number;
  passEpa: number;
  rushPlays: number;
  rushEpa: number;
}

const emptySums = (): Sums => ({
  games: 0, plays: 0, neutralPass: 0, neutralRush: 0, epaPlays: 0, epa: 0,
  success: 0, passPlays: 0, passEpa: 0, rushPlays: 0, rushEpa: 0,
});

function add(s: Sums, r: NflTeamWeekRow): void {
  s.games += 1;
  s.plays += r.plays;
  s.neutralPass += r.neutral_pass_attempts;
  s.neutralRush += r.neutral_rush_attempts;
  s.epaPlays += r.epa_plays ?? 0;
  s.epa += r.epa_total ?? 0;
  s.success += r.success_plays ?? 0;
  s.passPlays += r.pass_epa_plays ?? 0;
  s.passEpa += r.pass_epa_total ?? 0;
  s.rushPlays += r.rush_epa_plays ?? 0;
  s.rushEpa += r.rush_epa_total ?? 0;
}

/**
 * Rank values across teams. `higherIsBetter` decides direction; 1 is best.
 * Nulls get a null rank and don't take a place.
 */
export function rankBy(
  values: Record<string, number | null>,
  higherIsBetter: boolean,
): Record<string, number | null> {
  const present = Object.entries(values).filter(
    (e): e is [string, number] => e[1] !== null && Number.isFinite(e[1]),
  );
  present.sort((a, b) => (higherIsBetter ? b[1] - a[1] : a[1] - b[1]));
  const out: Record<string, number | null> = {};
  for (const team of Object.keys(values)) out[team] = null;
  present.forEach(([team], i) => {
    out[team] = i + 1;
  });
  return out;
}

/**
 * Season-to-date summaries for every team in `rows` (one row per team-game).
 * Defense is the sum of opponents' offensive rows against this team, so EPA
 * allowed — lower is better.
 */
export function summarizeTeams(rows: NflTeamWeekRow[]): NflTeamSummary[] {
  const off = new Map<string, Sums>();
  const def = new Map<string, Sums>();
  for (const r of rows) {
    if (!off.has(r.team)) off.set(r.team, emptySums());
    add(off.get(r.team)!, r);
    if (r.opponent_team) {
      if (!def.has(r.opponent_team)) def.set(r.opponent_team, emptySums());
      add(def.get(r.opponent_team)!, r);
    }
  }

  const teams = Array.from(off.keys()).sort();
  const base = teams.map((team) => {
    const o = off.get(team)!;
    const d = def.get(team) ?? emptySums();
    return {
      team,
      games: o.games,
      playsPerGame: o.games > 0 ? o.plays / o.games : 0,
      neutralPassRate: ratio(o.neutralPass, o.neutralPass + o.neutralRush),
      offEpa: ratio(o.epa, o.epaPlays),
      offPassEpa: ratio(o.passEpa, o.passPlays),
      offRushEpa: ratio(o.rushEpa, o.rushPlays),
      offSuccess: ratio(o.success, o.epaPlays),
      defEpa: ratio(d.epa, d.epaPlays),
      defPassEpa: ratio(d.passEpa, d.passPlays),
      defRushEpa: ratio(d.rushEpa, d.rushPlays),
      defSuccess: ratio(d.success, d.epaPlays),
    };
  });

  const col = (k: keyof (typeof base)[number]) =>
    Object.fromEntries(base.map((b) => [b.team, b[k] as number | null]));
  const ranks = {
    offEpa: rankBy(col("offEpa"), true),
    offPassEpa: rankBy(col("offPassEpa"), true),
    offRushEpa: rankBy(col("offRushEpa"), true),
    defEpa: rankBy(col("defEpa"), false),
    defPassEpa: rankBy(col("defPassEpa"), false),
    defRushEpa: rankBy(col("defRushEpa"), false),
    playsPerGame: rankBy(col("playsPerGame"), true),
    neutralPassRate: rankBy(col("neutralPassRate"), true),
  };

  return base.map((b) => ({
    ...b,
    ranks: {
      offEpa: ranks.offEpa[b.team],
      offPassEpa: ranks.offPassEpa[b.team],
      offRushEpa: ranks.offRushEpa[b.team],
      defEpa: ranks.defEpa[b.team],
      defPassEpa: ranks.defPassEpa[b.team],
      defRushEpa: ranks.defRushEpa[b.team],
      playsPerGame: ranks.playsPerGame[b.team],
      neutralPassRate: ranks.neutralPassRate[b.team],
    },
  }));
}

/** `team`'s games, from its own side, in week order. */
export function teamSchedule(games: NflGame[], team: string): NflTeamGame[] {
  return games
    .filter((g) => g.home_team === team || g.away_team === team)
    .sort((a, b) => a.week - b.week)
    .map((g) => {
      const home = g.home_team === team;
      // nflverse spread_line > 0 means the home team is favored by that much;
      // a team's own spread is negative when it is the favorite.
      const spread =
        g.spread_line === null ? null : home ? -g.spread_line : g.spread_line;
      const impliedTotal =
        g.total_line === null || spread === null ? null : (g.total_line - spread) / 2;
      return {
        gameId: g.game_id,
        week: g.week,
        gameday: g.gameday,
        gametime: g.gametime,
        opponent: home ? g.away_team : g.home_team,
        home,
        pointsFor: home ? g.home_score : g.away_score,
        pointsAgainst: home ? g.away_score : g.home_score,
        spread,
        total: g.total_line,
        impliedTotal,
      };
    });
}

/**
 * Rolling target share for every receiver in `rows` — all of one team's
 * player-games for a season. The team denominator for a week is the sum over
 * every player's row that week, so it is the team's targets in that game.
 * The window counts games *played* by the receiver, not calendar weeks: a value
 * right after an absence still reaches back across it.
 */
export function targetShareSeries(rows: ReceivingGameRow[]): TargetShareSeries[] {
  const teamTargets = new Map<number, number>();
  const teamAir = new Map<number, number>();
  for (const r of rows) {
    teamTargets.set(r.week, (teamTargets.get(r.week) ?? 0) + r.targets);
    teamAir.set(r.week, (teamAir.get(r.week) ?? 0) + r.airYards);
  }

  const byPlayer = new Map<string, ReceivingGameRow[]>();
  for (const r of rows) {
    const list = byPlayer.get(r.playerId) ?? [];
    list.push(r);
    byPlayer.set(r.playerId, list);
  }

  const series: TargetShareSeries[] = [];
  for (const games of byPlayer.values()) {
    games.sort((a, b) => a.week - b.week);
    const points: TargetSharePoint[] = games.map((g, i) => {
      const tt = teamTargets.get(g.week) ?? 0;
      const point: TargetSharePoint = {
        week: g.week,
        targets: g.targets,
        teamTargets: tt,
        share: ratio(g.targets, tt),
        share3: null,
        airShare3: null,
        wopr3: null,
      };
      if (i >= ROLLING_GAMES - 1) {
        const win = games.slice(i - ROLLING_GAMES + 1, i + 1);
        const sum = (f: (x: ReceivingGameRow) => number) => win.reduce((s, x) => s + f(x), 0);
        point.share3 = ratio(sum((x) => x.targets), sum((x) => teamTargets.get(x.week) ?? 0));
        // Air yards can be negative on a game; only a positive team total is a usable base.
        const teamAirSum = sum((x) => teamAir.get(x.week) ?? 0);
        point.airShare3 = teamAirSum > 0 ? sum((x) => x.airYards) / teamAirSum : null;
        point.wopr3 =
          point.share3 !== null && point.airShare3 !== null
            ? 1.5 * point.share3 + 0.7 * point.airShare3
            : null;
      }
      return point;
    });
    const first = games[0];
    const seasonTargets = games.reduce((s, g) => s + g.targets, 0);
    const seasonTeamTargets = games.reduce((s, g) => s + (teamTargets.get(g.week) ?? 0), 0);
    const seasonTeamAir = games.reduce((s, g) => s + (teamAir.get(g.week) ?? 0), 0);
    const share = ratio(seasonTargets, seasonTeamTargets);
    const airShare =
      seasonTeamAir > 0 ? games.reduce((s, g) => s + g.airYards, 0) / seasonTeamAir : null;
    series.push({
      playerId: first.playerId,
      ottoneuId: first.ottoneuId,
      name: first.name,
      position: first.position,
      seasonTargets,
      points,
      seasonShares: {
        share,
        airShare,
        wopr: share !== null && airShare !== null ? 1.5 * share + 0.7 * airShare : null,
      },
      projected: null,
    });
  }
  return series
    .filter((s) => s.seasonTargets > 0)
    .sort((a, b) => b.seasonTargets - a.seasonTargets);
}

/**
 * Read the projection model's prior-seasons usage features out of a
 * model_projections.feature_values blob (stored as JSON text or jsonb).
 * Null when the player has none of them, e.g. a rookie.
 */
export function projectedUsage(featureValues: unknown): UsageShares | null {
  let fv: unknown = featureValues;
  if (typeof fv === "string") {
    try {
      fv = JSON.parse(fv);
    } catch {
      return null;
    }
  }
  if (!fv || typeof fv !== "object") return null;
  const rec = fv as Record<string, unknown>;
  const num = (k: string) => (typeof rec[k] === "number" && Number.isFinite(rec[k]) ? (rec[k] as number) : null);
  const out: UsageShares = {
    share: num("target_share_raw"),
    airShare: num("air_yards_share_raw"),
    wopr: num("wopr_raw"),
  };
  return out.share === null && out.airShare === null && out.wopr === null ? null : out;
}

/** Win-loss(-tie) from a team's played games. */
export function teamRecord(games: NflTeamGame[]): { wins: number; losses: number; ties: number } {
  let wins = 0, losses = 0, ties = 0;
  for (const g of games) {
    if (g.pointsFor === null || g.pointsAgainst === null) continue;
    if (g.pointsFor > g.pointsAgainst) wins++;
    else if (g.pointsFor < g.pointsAgainst) losses++;
    else ties++;
  }
  return { wins, losses, ties };
}

export function formatRecord(r: { wins: number; losses: number; ties: number }): string {
  return r.ties > 0 ? `${r.wins}-${r.losses}-${r.ties}` : `${r.wins}-${r.losses}`;
}

/** Games not yet played, soonest first. */
export function upcomingGames(games: NflTeamGame[], limit?: number): NflTeamGame[] {
  const next = games.filter((g) => g.pointsFor === null).sort((a, b) => a.week - b.week);
  return limit === undefined ? next : next.slice(0, limit);
}

/** EPA per play to two or three decimals with an explicit sign: "+0.12", "−0.04". */
export function formatEpa(v: number | null, digits = 2): string {
  if (v === null) return "—";
  const s = Math.abs(v).toFixed(digits);
  // A value that rounds to zero gets no sign: "0.00", never "−0.00".
  if (Number(s) === 0) return s;
  return v > 0 ? `+${s}` : `−${s}`;
}

/** A spread in sportsbook form: "−3.5", "+7", "PK". */
export function formatSpread(v: number | null): string {
  if (v === null) return "—";
  if (v === 0) return "PK";
  return v > 0 ? `+${v}` : `−${Math.abs(v)}`;
}

/** 1 → "1st", 22 → "22nd". */
export function ordinal(n: number | null): string {
  if (n === null) return "—";
  const rem100 = n % 100;
  if (rem100 >= 11 && rem100 <= 13) return `${n}th`;
  return `${n}${{ 1: "st", 2: "nd", 3: "rd" }[n % 10] ?? "th"}`;
}
