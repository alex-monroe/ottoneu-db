-- Migration 069: offensive EPA on the team volume tables, plus an nfl_games schedule table.
--
-- Both feed the NFL Teams section (/nfl-teams, /nfl-teams/[team]): a
-- fantasy-focused home page per real-life team.
--
-- 1. EPA columns on nfl_team_weekly_volume and nfl_team_volume.
--    Ingested by scripts/backfill_nfl_team_volume.py from the same nflverse
--    play-by-play pass that already fills these tables. Stored as *sums and
--    play counts* rather than per-play averages so any span of weeks can be
--    re-aggregated exactly (sum of epa / sum of plays). Offense only: a
--    team's defensive EPA is its opponents' offensive rows (join on
--    opponent_team), so storing it again would be redundant.
--      epa_plays      scrimmage plays (pass, rush, sack) with a non-null epa
--      epa_total      sum of epa over those plays
--      success_plays  those plays with epa > 0 (nflverse `success`)
--      pass_epa_*     the dropback subset (pass attempts, sacks, scrambles)
--      rush_epa_*     the designed-rush subset (rushes that were not dropbacks)
--
-- 2. nfl_games: one row per NFL game from nflverse games.csv — schedule,
--    final scores and the closing/current spread and total. Ingested by
--    scripts/backfill_nfl_games.py. spread_line follows nflverse: positive
--    means the HOME team is favored by that many points.

ALTER TABLE nfl_team_weekly_volume
  ADD COLUMN IF NOT EXISTS epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS epa_total double precision NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS success_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS pass_epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS pass_epa_total double precision NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS rush_epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS rush_epa_total double precision NOT NULL DEFAULT 0;

ALTER TABLE nfl_team_volume
  ADD COLUMN IF NOT EXISTS epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS epa_total double precision NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS success_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS pass_epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS pass_epa_total double precision NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS rush_epa_plays integer NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS rush_epa_total double precision NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS nfl_games (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  game_id text NOT NULL UNIQUE,
  season integer NOT NULL,
  week integer NOT NULL,
  game_type text NOT NULL,             -- nflverse: REG, WC, DIV, CON, SB
  gameday date,
  gametime text,                       -- kickoff, ET, "HH:MM"
  weekday text,
  away_team text NOT NULL,
  home_team text NOT NULL,
  away_score integer,                  -- NULL until the game is played
  home_score integer,
  spread_line double precision,        -- positive = home favored
  total_line double precision,
  roof text,
  stadium text,
  created_at timestamp with time zone DEFAULT timezone('utc'::text, now()) NOT NULL,
  updated_at timestamp with time zone DEFAULT timezone('utc'::text, now()) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_nfl_games_season_week ON nfl_games(season, week);

ALTER TABLE public.nfl_games ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Enable read access for all users" ON public.nfl_games
  FOR SELECT TO anon USING (true);
