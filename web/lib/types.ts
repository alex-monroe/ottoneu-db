/**
 * Shared TypeScript type definitions for Ottoneu DB frontend.
 *
 * This module provides type safety across the application for player data,
 * analysis metrics, chart components, and UI helpers.
 */

import type React from "react";

// === Core Player Types ===
// Layered type hierarchy: CorePlayer → RosteredPlayer → StatsPlayer
// Each layer adds data from a different source.

/** Core identity — always available from the `players` table. */
export interface CorePlayer {
  player_id: string;
  ottoneu_id: number;
  name: string;
  position: string;
  nfl_team: string;
  birth_date: string | null;
  is_college: boolean;
}

/** CorePlayer + Ottoneu league context from `league_prices`. */
export interface RosteredPlayer extends CorePlayer {
  price: number;            // from league_prices (0 if unrostered)
  team_name: string | null; // from league_prices (null if FA)
}

/** RosteredPlayer + current season stats from `player_stats`. */
export interface StatsPlayer extends RosteredPlayer {
  total_points: number;
  games_played: number;
  snaps: number;
  ppg: number;
  pps: number;
  // Expected games played (0–17) for the projection that set `ppg`, from
  // player_projections.projected_games (#587). Only populated on the projection
  // value paths (arbitration/projected modes); undefined on observed-PPG pages.
  // Value math (calculateVorp) uses it to availability-discount projected PPG;
  // `ppg` itself stays the raw rate for display.
  projected_games?: number | null;
}

/** Full player with stats — used by analysis pages (VORP, surplus, arb, etc.). */
export type Player = StatsPlayer;

export interface VorpPlayer extends Player {
  replacement_ppg: number;
  vorp_per_game: number;
  full_season_vorp: number;
}

export interface SurplusPlayer extends VorpPlayer {
  dollar_value: number;
  surplus: number;
}

export interface ProjectedSalaryPlayer extends SurplusPlayer {
  recommendation: string;
}

/**
 * A player priced from what he actually scored (web/lib/earned-value.ts) rather
 * than from a projection. Deliberately NOT a `SurplusPlayer` — it carries no
 * `dollar_value`/`surplus`, because mixing a projected value and an earned one
 * on the same row is how the two silently get compared to each other.
 */
export interface EarnedValuePlayer extends Player {
  replacement_points: number;
  points_above_replacement: number;
  earned_value: number;
  /** Salary the spot has cost over the window; equals `price` on a full season. */
  salary_to_date: number;
  realized_surplus: number;
  /** Dollars earned per dollar paid, or null for an unpriced spot. */
  return_on_salary: number | null;
}

export interface ArbitrationTarget extends SurplusPlayer {
  salary_after_arb: number;
  surplus_after_arb: number;
}

/** Rostered player with PPG and games — used by the public arb planner. */
export interface PublicArbPlayer extends RosteredPlayer {
  ppg: number;
  games_played: number;
}

export interface TeamAllocation {
  team: string;
  suggested: number;
  players: {
    name: string;
    position: string;
    price: number;
    dollar_value: number;
    surplus: number;
    surplus_after_arb: number;
  }[];
}

export interface SimulationResult extends SurplusPlayer {
  mean_arb: number;
  std_arb: number;
  min_arb: number;
  max_arb: number;
  pct_protected: number;
  salary_after_arb: number;
  surplus_after_arb: number;
}

// === Chart Types ===

export interface ChartPoint {
  name: string;
  position: string;
  nfl_team: string;
  total_points: number;
  ppg: number;
  pps: number;
  price: number;
  cost_per_ppg: number;
  cost_per_pps: number;
  games_played: number;
  snaps: number;
}

// === Tier Breakdown Types ===

export interface TierStat {
  label: string;     // "#1", "#12", "#24", "#36"
  tierSize: number;  // requested rank (1, 12, 24, 36)
  n: number;         // actual player count at this position (0 = no player at this rank)
  ppg: number;       // PPG of the Nth-ranked player
  price: number;     // salary of the Nth-ranked player
}

export interface PositionTierData {
  position: Position;
  tiers: TierStat[];
}

export interface FlexTierData {
  top36: TierStat;  // composite RB + WR + TE pool, top 36 by PPG
}

export interface TooltipProps {
  active?: boolean;
  payload?: Array<{ payload: ChartPoint }>;
  metric?: 'PPG' | 'PPS';
}

// === Player Card Types ===

export interface SeasonStats {
  season: number;
  total_points: number | null;
  games_played: number | null;
  snaps: number | null;
  ppg: number | null;
  pps: number | null;
}

export interface MultiSeasonStats {
  player_id: string;
  season: number;
  ppg: number;
  games_played: number;
  h1_snaps?: number;
  h1_games?: number;
  h2_snaps?: number;
  h2_games?: number;
}

/**
 * Player list item for the /players directory page.
 * Uses `id` (not `player_id`) because it maps directly from the players table.
 * Stats and price are nullable because not all players have current-season data.
 */
export interface PlayerListItem {
  id: string;
  ottoneu_id: number;
  name: string;
  position: string;
  nfl_team: string;
  price: number | null;
  team_name: string | null;
  total_points: number | null;
  ppg: number | null;
  games_played: number | null;
}

export interface Transaction {
  id: string;
  transaction_type: string;
  team_name: string | null;
  from_team: string | null;
  salary: number | null;
  transaction_date: string | null;
  raw_description: string | null;
}

export interface PlayerCardData {
  id: string;
  ottoneu_id: number;
  name: string;
  position: string;
  nfl_team: string;
  birth_date: string | null;
  price: number | null;
  team_name: string | null;
  seasonStats: SeasonStats[];
  transactions: Transaction[];
}

// === Backtest Types ===

export interface BacktestPlayer {
  player_id: string;
  name: string;
  position: string;
  nfl_team: string;
  team_name: string | null;
  price: number;
  projected_ppg: number;
  actual_ppg: number;
  error: number;              // actual - projected (signed)
  abs_error: number;
  seasons_used: string;       // pre-serialized: "2022, 2023, 2024"
  games_played: number;
  projection_method: string;  // active model name (e.g. "v25_draft_capital_residual"), "college_prospect", or "model" for ad-hoc backtests
  feature_values?: Record<string, number | null> | null;
}

// === Projection Model Types ===

export interface ProjectionModel {
  id: string;
  name: string;
  version: number;
  description: string | null;
  features: string[];
  is_baseline: boolean;
  is_active: boolean;
}

export interface BacktestMetrics {
  model_id: string;
  season: number;
  position: string | null;
  player_count: number | null;
  mae: number | null;
  bias: number | null;
  r_squared: number | null;
  rmse: number | null;
}

// === Arbitration Planner Types ===

export interface ArbitrationPlan {
  id: string;
  name: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ArbitrationPlanWithAllocations extends ArbitrationPlan {
  allocations: Record<string, number>; // player_id -> amount (0-4)
}

export interface TeamBudgetStatus {
  team_name: string;
  allocated: number;
  isValid: boolean;
}

// === DataTable Types ===

/**
 * Column definition for DataTable, generic over the row type so renderCell
 * receives a typed `row` instead of an opaque `TableRow`.
 *
 * `key` stays `string` (not `keyof Row`) on purpose — pages routinely add
 * derived columns (computed deltas, projection method labels, etc.) that
 * don't exist on the source row's static type.
 */
export interface Column<Row = TableRow> {
  key: string;
  label: string;
  /**
   * `"team"` renders the cell through `TeamName` (link + team icon). Unlike a
   * `renderCell`, it is plain data, so a server component can pass it.
   */
  format?: "currency" | "number" | "decimal" | "percent" | "team";
  renderCell?: (value: unknown, row: Row) => React.ReactNode;
  /**
   * Glossary term for this column, rendered as a "?" beside the header.
   * Keys come from `web/lib/glossary.ts`; typed loosely here because lib/types
   * must not import from a module that pulls in React components.
   */
  explain?: string;
}

export interface HighlightRule<Row = TableRow> {
  key: keyof Row & string;
  op: "lt" | "gt" | "gte" | "lte" | "eq";
  value: number | string;
  className: string;
}

/**
 * Default row shape for tables that don't supply a generic argument.
 * Loosened to `unknown` (from a primitive union) so rows carrying nested
 * objects — e.g. BacktestPlayer.feature_values — can flow through DataTable
 * without an unsafe cast.
 */
export type TableRow = Record<string, unknown>;

// === Player Hover Card Types ===

export interface PlayerHoverData {
  ottoneu_id: number;
  position: string;
  nfl_team: string;
  price: number;
  team_name: string | null;
  ppg: number;
  games_played: number;
  projected_ppg?: number;
  projection_method?: string;
  ds_auction_value?: number | null;
  market_auction_value?: number | null;
  /**
   * What this player's actual production was worth (web/lib/earned-value.ts),
   * for the season whose stats the page is showing. Absent when the caller did
   * not pass a full league pool — replacement level is a property of the pool,
   * so a filtered list cannot produce an honest one.
   */
  earned_value?: number;
  /**
   * Where he finishes at his position this season — "WR17"
   * (web/lib/positional-rank.ts). Always the **current** stats season's
   * actual finish, whatever pool the rest of the card was built from: several
   * callers pass projection-merged rows, and a rank taken from those would be
   * a projected rank under an actual-rank label.
   */
  positional_rank?: PositionalRank;
}

// === Positional Rank ===

/**
 * A player's finish within his position for one season: rank 6 of 38 QBs is
 * "QB6". Ordered by total fantasy points among players who have played a game.
 * See web/lib/positional-rank.ts.
 */
export interface PositionalRank {
  position: Position;
  rank: number;
  /** How many players at the position were ranked — "6th of 38". */
  of: number;
  season: number;
  /**
   * His PPG rank at the position among players with at least `ppg_min_games`
   * games. Absent when he has fewer, or when the caller did not know how deep
   * the season is.
   */
  ppg_rank?: number;
  ppg_min_games?: number;
  /** Set only when the PPG and total-points ranks disagree dramatically. */
  heat?: Heat;
}

/** 🔥 rate far better than total; ❄️ total far better than rate. */
export type Heat = "fire" | "ice";

/**
 * One season's positional ranks in the compact shape the root layout ships to
 * every page (see `PositionalRanksProvider`), keyed by **Ottoneu ID** — the one
 * identifier every player-name call site already has. A row is
 * `[position, rank, of, ppg_rank | null, heat | null]`; the season and the PPG
 * games floor are the same for every row, so they are stored once.
 */
export interface RankTable {
  season: number;
  ppg_min_games: number | null;
  rows: Record<number, [Position, number, number, number | null, Heat | null]>;
}

/**
 * Which teams have an icon, in the shape the root layout ships to every page
 * (see `TeamIconsProvider`): normalized team name (`teamIconKey`) → the icon's
 * `updated_at` in epoch ms. The version goes in the icon URL, so a new upload
 * is a new URL and the old one can be cached forever.
 */
export type TeamIconVersions = Record<string, number>;

// === Position Constants ===

export type Position = 'QB' | 'RB' | 'WR' | 'TE' | 'K';

export const POSITIONS: readonly Position[] = ["QB", "RB", "WR", "TE", "K"];

/**
 * Position badge fills, paired with white text.
 *
 * These were the 500-weight Tailwind hues, every one of which failed WCAG AA
 * against the white label they carry — TE at 2.15:1 and WR at 2.54:1 were
 * effectively unreadable at the 10-12px the badge renders at. The 600/700
 * weights below keep the same hue identity and clear 4.5:1.
 *
 * `POSITION_COLORS_DARK` is the same set lightened for a dark ground, where the
 * badge is drawn with dark text instead; `PositionBadge` picks between them.
 */
export const POSITION_COLORS: Record<Position, string> = {
  QB: '#B91C1C', // red-700    5.94:1
  RB: '#1D4ED8', // blue-700   6.98:1
  WR: '#047857', // emerald-700 4.99:1
  TE: '#B45309', // amber-700  4.94:1
  K: '#6D28D9',  // violet-700 7.15:1
};

/** Lightened fills for dark mode; these carry dark text, not white. */
export const POSITION_COLORS_DARK: Record<Position, string> = {
  QB: '#FCA5A5', // red-300
  RB: '#93C5FD', // blue-300
  WR: '#6EE7B7', // emerald-300
  TE: '#FCD34D', // amber-300
  K: '#C4B5FD',  // violet-300
};

// === Playoff Odds (web/lib/playoff-odds.ts) ===

/** What a team's simulated weekly mean was built from, best source first. */
export type ScoreMeanSource = "projection" | "season_ppg" | "league_average";

/** The trade-deadline read on a team: improve now, cash out, or stand pat. */
export type DeadlineSignal = "buyer" | "seller" | "hold";

/** One team's Monte Carlo result. Probabilities are 0..1. */
export interface TeamPlayoffOdds {
  team_id: number;
  team_name: string;
  playoff_odds: number;
  top_seed_odds: number;
  /** Final regular-season wins, averaged over the simulations (includes wins banked). */
  expected_wins: number;
  /** The weekly mean the simulation drew this team's remaining scores around. */
  weekly_mean: number;
  weekly_sd: number;
  mean_source: ScoreMeanSource;
  /** Playoff odds if this team's lineup gained `boost_ppg` points per game. */
  boosted_playoff_odds: number;
  /** boosted_playoff_odds - playoff_odds. */
  odds_gain: number;
  signal: DeadlineSignal;
}

/** One regular-season game still to be decided, as the simulation sees it. */
export interface ProjectedGame {
  game_id: number;
  week: number;
  home_team_id: number;
  home_team_name: string;
  away_team_id: number;
  away_team_name: string;
  /** Each side's projected score for that week (bye-week lineups included), or its live projection. */
  home_mean: number;
  away_mean: number;
  /** 0..1, exact under the simulation's normal model. */
  home_win_prob: number;
  /** True for a game already under way, drawn around its live projection. */
  live: boolean;
}

export interface PlayoffOdds {
  season: number;
  simulations: number;
  seed: number;
  slots: number;
  /** The per-game upgrade the buy/sell signal is measured against. */
  boost_ppg: number;
  /** Regular-season games still to be decided, league-wide. */
  games_remaining: number;
  /** The league's trade deadline (league_calendar), or null when unknown. */
  trade_deadline: string | null;
  /** True while the deadline is known and not yet passed — the only time the signal is shown. */
  signal_active: boolean;
  /** The NFL week the projection means were taken from, or null when none were used. */
  projection_week: number | null;
  /** Standings order. */
  teams: TeamPlayoffOdds[];
  /** Every game still to be decided, in schedule order, with its 1v1 odds. */
  games: ProjectedGame[];
}

/**
 * One `keeper_outlook` row: the distribution of a player's next-season dollar
 * value as it looked after `asOfWeek` of `season` (week 0 = offseason). See
 * docs/references/keeper-value.md.
 */
export interface KeeperOutlook {
  playerId: string;
  season: number;
  asOfWeek: number;
  valueSeason: number;
  /** 20 equal-probability quantiles (2.5% … 97.5%) of next season's dollar value, ascending, floored at $1. */
  quantiles: number[];
  mean: number;
  p10: number;
  p50: number;
  p90: number;
  /** w = n / (n + k): how much of the outlook is the player's own data (vs. the population prior). */
  ownWeight: number;
  yearsInLeague: number;
  draftBucket: string;
}

/** A keeper outlook read against one salary: the option value of keeping the contract. */
export interface KeeperRead {
  /** E[max(0, V − salary)]: what keeping him is worth, with the free offseason cut priced in. */
  optionValue: number;
  /** P(V > salary). */
  pKeepable: number;
  p10: number;
  p50: number;
  p90: number;
  ownWeight: number;
  /** The snapshot it was read from. */
  season: number;
  asOfWeek: number;
}

// ─── NFL Teams section (/nfl-teams) ─────────────────────────────────────────

/** One team-game of offensive volume + EPA (nfl_team_weekly_volume). EPA fields
 *  are sums so any span of weeks re-aggregates exactly; they are 0 for rows
 *  ingested before migration 069. */
export interface NflTeamWeekRow {
  team: string;
  week: number;
  opponent_team: string | null;
  plays: number;
  pass_attempts: number;
  rush_attempts: number;
  neutral_pass_attempts: number;
  neutral_rush_attempts: number;
  epa_plays: number;
  epa_total: number;
  success_plays: number;
  pass_epa_plays: number;
  pass_epa_total: number;
  rush_epa_plays: number;
  rush_epa_total: number;
}

/** A team's season to date, offense and defense, with league ranks (1 = best). */
export interface NflTeamSummary {
  team: string;
  games: number;
  playsPerGame: number;
  /** Neutral-script pass rate: pass / (pass + rush) when 20–80% WP, within 7, outside the last 2 min of a half. */
  neutralPassRate: number | null;
  offEpa: number | null;
  offPassEpa: number | null;
  offRushEpa: number | null;
  offSuccess: number | null;
  defEpa: number | null;
  defPassEpa: number | null;
  defRushEpa: number | null;
  defSuccess: number | null;
  ranks: {
    offEpa: number | null;
    offPassEpa: number | null;
    offRushEpa: number | null;
    defEpa: number | null;
    defPassEpa: number | null;
    defRushEpa: number | null;
    playsPerGame: number | null;
    neutralPassRate: number | null;
  };
}

/** One NFL game (nfl_games). spread_line > 0 means the home team is favored. */
export interface NflGame {
  game_id: string;
  season: number;
  week: number;
  game_type: string;
  gameday: string | null;
  gametime: string | null;
  away_team: string;
  home_team: string;
  away_score: number | null;
  home_score: number | null;
  spread_line: number | null;
  total_line: number | null;
}

/** A game seen from one team's side. */
export interface NflTeamGame {
  gameId: string;
  week: number;
  gameday: string | null;
  gametime: string | null;
  opponent: string;
  home: boolean;
  /** Points for/against once played; null before. */
  pointsFor: number | null;
  pointsAgainst: number | null;
  /** This team's spread: negative = favored (sportsbook convention). */
  spread: number | null;
  total: number | null;
  /** (total − spread) / 2 from this team's side. */
  impliedTotal: number | null;
}

/** One player-game of receiving usage (nfl_weekly_stats), the input to target share. */
export interface ReceivingGameRow {
  playerId: string;
  ottoneuId: number | null;
  name: string;
  position: string;
  week: number;
  targets: number;
  airYards: number;
}

/** A receiver's rolling usage point for one game he played. */
export interface TargetSharePoint {
  week: number;
  targets: number;
  teamTargets: number;
  /** Single-game target share. */
  share: number | null;
  /** Rolling 3-games-played target share: Σtargets / Σteam targets. Null until 3 games. */
  share3: number | null;
  /** Rolling 3-game air-yards share. */
  airShare3: number | null;
  /** Rolling 3-game WOPR = 1.5 × share3 + 0.7 × airShare3. */
  wopr3: number | null;
}

/** Target share, air-yards share and WOPR over some span of games. */
export interface UsageShares {
  share: number | null;
  airShare: number | null;
  wopr: number | null;
}

export interface TargetShareSeries {
  playerId: string;
  ottoneuId: number | null;
  name: string;
  position: string;
  seasonTargets: number;
  points: TargetSharePoint[];
  /** Season to date, over the games he played: Σtargets / Σteam targets. */
  seasonShares: UsageShares;
  /**
   * What the active projection model assumed coming into the season: its
   * recency-weighted prior-seasons target_share_raw / air_yards_share_raw /
   * wopr_raw features. Null for a player without that history (rookies, RBs).
   */
  projected: UsageShares | null;
}

/** One side of a game tile in the game page's matchup switcher. */
export interface MatchupSwitcherSide {
  name: string;
  /** Null before the game is under way. */
  score: number | null;
  /** The viewer's own team. */
  mine: boolean;
}

/** One of the week's games in the game page's matchup switcher. */
export interface MatchupSwitcherGame {
  gameId: number;
  home: MatchupSwitcherSide;
  away: MatchupSwitcherSide;
}
