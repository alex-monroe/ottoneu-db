-- Migration 068: allow 'cbs' as a live play-by-play source alongside 'espn' and 'nflverse'.
--
-- ESPN's site API began blocking DigitalOcean IPs in Dec 2026, so
-- scripts/live_score_worm.py now defaults to CBS Sports' unlisted play-by-play
-- API (scripts/cbs_pbp.py) while keeping --feed espn available.

ALTER TABLE matchup_score_plays
  DROP CONSTRAINT IF EXISTS matchup_score_plays_source_check;
ALTER TABLE matchup_score_plays
  ADD CONSTRAINT matchup_score_plays_source_check
  CHECK (source IN ('nflverse', 'espn', 'cbs'));

ALTER TABLE nfl_live_games
  DROP CONSTRAINT IF EXISTS nfl_live_games_source_check;
ALTER TABLE nfl_live_games
  ADD CONSTRAINT nfl_live_games_source_check
  CHECK (source IN ('nflverse', 'espn', 'cbs'));

ALTER TABLE nfl_live_plays
  DROP CONSTRAINT IF EXISTS nfl_live_plays_source_check;
ALTER TABLE nfl_live_plays
  ADD CONSTRAINT nfl_live_plays_source_check
  CHECK (source IN ('nflverse', 'espn', 'cbs'));
