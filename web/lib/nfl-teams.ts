/**
 * Server-only fetchers for the NFL Teams section (/nfl-teams). Reads
 * nfl_team_weekly_volume (offensive volume + EPA, from nflverse play-by-play),
 * nfl_games (schedule, scores, lines) and nfl_weekly_stats (per-player targets).
 * The math lives in nfl-team-stats.ts so it can be unit-tested without I/O.
 *
 * Every fetcher degrades to an empty result rather than throwing, so a table
 * that has not been backfilled yet (e.g. nfl_games before its first run) blanks
 * one panel instead of the whole page.
 */

import { cache } from "react";
import { supabase, fetchAllRows } from "./supabase";
import { fetchActiveProjectionModel } from "./data";
import { projectedUsage, summarizeTeams, targetShareSeries } from "./nfl-team-stats";
import type {
  NflGame,
  NflTeamSummary,
  NflTeamWeekRow,
  ReceivingGameRow,
  TargetShareSeries,
  UsageShares,
} from "./types";

const REGULAR_SEASON = "REG";

/** The most recent season with team play-by-play, or null if none. */
export const fetchLatestNflTeamSeason = cache(async (): Promise<number | null> => {
  const { data, error } = await supabase
    .from("nfl_team_weekly_volume")
    .select("season")
    .order("season", { ascending: false })
    .limit(1);
  if (error) {
    console.error("fetchLatestNflTeamSeason error", error);
    return null;
  }
  return data?.[0]?.season ?? null;
});

/** Every team-game of the regular season (≈ 32 × 17 rows). */
export const fetchTeamWeekRows = cache(async (season: number): Promise<NflTeamWeekRow[]> => {
  try {
    // select("*") rather than a column list: before migration 069 the EPA
    // columns don't exist, and a named missing column would fail the query.
    const rows = await fetchAllRows<Partial<NflTeamWeekRow> & { team: string; week: number }>(
      (from, to) =>
        supabase
          .from("nfl_team_weekly_volume")
          .select("*")
          .eq("season", season)
          .eq("season_type", REGULAR_SEASON)
          .order("id")
          .range(from, to),
    );
    return rows.map((r) => ({
      team: r.team,
      week: r.week,
      opponent_team: r.opponent_team ?? null,
      plays: r.plays ?? 0,
      pass_attempts: r.pass_attempts ?? 0,
      rush_attempts: r.rush_attempts ?? 0,
      neutral_pass_attempts: r.neutral_pass_attempts ?? 0,
      neutral_rush_attempts: r.neutral_rush_attempts ?? 0,
      epa_plays: r.epa_plays ?? 0,
      epa_total: r.epa_total ?? 0,
      success_plays: r.success_plays ?? 0,
      pass_epa_plays: r.pass_epa_plays ?? 0,
      pass_epa_total: r.pass_epa_total ?? 0,
      rush_epa_plays: r.rush_epa_plays ?? 0,
      rush_epa_total: r.rush_epa_total ?? 0,
    }));
  } catch (e) {
    console.error(`fetchTeamWeekRows(${season}) error`, e);
    return [];
  }
});

/** Season summaries for all 32 teams, with league ranks. */
export async function fetchTeamSummaries(season: number): Promise<NflTeamSummary[]> {
  return summarizeTeams(await fetchTeamWeekRows(season));
}

/** The full schedule for a season (all game types). Empty if nfl_games is missing. */
export const fetchNflGames = cache(async (season: number): Promise<NflGame[]> => {
  try {
    return await fetchAllRows<NflGame>((from, to) =>
      supabase
        .from("nfl_games")
        .select(
          "game_id, season, week, game_type, gameday, gametime, away_team, home_team, away_score, home_score, spread_line, total_line",
        )
        .eq("season", season)
        .order("id")
        .range(from, to),
    );
  } catch (e) {
    console.error(`fetchNflGames(${season}) error`, e);
    return [];
  }
});

type ReceivingRow = {
  player_id: string;
  week: number;
  targets: number | null;
  receiving_air_yards: number | null;
  players: PlayerRef | PlayerRef[] | null;
};
type PlayerRef = { name: string; position: string | null; ottoneu_id: number | null };

/** Rolling target share for every pass-catcher who saw a target for `team`. */
export async function fetchTargetShare(
  team: string,
  season: number,
): Promise<TargetShareSeries[]> {
  let rows: ReceivingRow[];
  try {
    rows = await fetchAllRows<ReceivingRow>((from, to) =>
      supabase
        .from("nfl_weekly_stats")
        .select("player_id, week, targets, receiving_air_yards, players(name, position, ottoneu_id)")
        .eq("season", season)
        .eq("season_type", REGULAR_SEASON)
        .eq("team", team)
        .order("id")
        .range(from, to),
    );
  } catch (e) {
    console.error(`fetchTargetShare(${team}, ${season}) error`, e);
    return [];
  }
  const games: ReceivingGameRow[] = rows.map((r) => {
    const p = (Array.isArray(r.players) ? r.players[0] : r.players) ?? null;
    return {
      playerId: r.player_id,
      ottoneuId: p?.ottoneu_id ?? null,
      name: p?.name ?? "Unknown",
      position: p?.position ?? "",
      week: r.week,
      targets: r.targets ?? 0,
      airYards: r.receiving_air_yards ?? 0,
    };
  });
  const series = targetShareSeries(games);
  const priors = await fetchProjectedUsage(
    series.map((s) => s.playerId),
    season,
  );
  return series.map((s) => ({ ...s, projected: priors.get(s.playerId) ?? null }));
}

/**
 * The active projection model's prior-seasons usage features for these
 * players' `season` projections, keyed by player id. Empty on any error, so
 * the chart just loses its projection overlay.
 */
async function fetchProjectedUsage(
  playerIds: string[],
  season: number,
): Promise<Map<string, UsageShares>> {
  const out = new Map<string, UsageShares>();
  if (playerIds.length === 0) return out;
  const model = await fetchActiveProjectionModel();
  if (!model) return out;
  // pagination-safe: one row per (model, season, player), filtered to one team's ~20 receivers
  const { data, error } = await supabase
    .from("model_projections")
    .select("player_id, feature_values")
    .eq("model_id", model.id)
    .eq("season", season)
    .in("player_id", playerIds);
  if (error || !data) {
    if (error) console.error(`fetchProjectedUsage(${season}) error`, error);
    return out;
  }
  for (const row of data) {
    const usage = projectedUsage(row.feature_values);
    if (usage) out.set(row.player_id, usage);
  }
  return out;
}
