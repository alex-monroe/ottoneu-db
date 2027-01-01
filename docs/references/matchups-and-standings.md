# Matchups, standings & the playoff picture

The in-season layer: who played whom, who won, and where that leaves the league.
Everything else this repo knows is about *players* — this is the only subsystem
that knows the league has games.

| | |
|---|---|
| **Tables** | `league_matchups` (migration 037) · `matchup_lineups` (migration 044) · `matchup_score_snapshots` (migration 053) · `matchup_score_plays` (migrations 055–059, 068) · `live_worm_state` (migrations 059, 067) · `nfl_live_games` / `nfl_live_plays` / `nfl_live_players` (migrations 066, 068) |
| **Scrapers** | `scripts/scrape_matchups.py` — `just scrape-matchups` · `scripts/scrape_lineups.py` — `just scrape-lineups` · `scripts/rebuild_score_worm.py` — `just rebuild-score-worm` (nflverse play-by-play) · `scripts/live_score_worm.py` + `scripts/cbs_pbp.py` + `scripts/espn_pbp.py` + `scripts/live_feed.py` — `just live-score-worm` (CBS Sports play-by-play by default, `--feed espn` supported) |
| **Derivation** | `web/lib/standings.ts` + `web/lib/live-matchup.ts` + `web/lib/playoff-odds.ts` + `web/lib/score-worm.ts` (pure) · `web/lib/matchups.ts` + `web/lib/matchup-lineups.ts` + `web/lib/playoff-odds-data.ts` (fetchers) |
| **Routes** | `/scoreboard` and `/scoreboard/[gameId]` (public) · the homepage league-status section |
| **MCP tools** | `get_scoreboard` · `get_standings` (incl. playoff odds) |
| **Workflow** | `.github/workflows/pull-matchups.yml` · `.github/workflows/rebuild-score-worms.yml` · `deploy/droplet/ottoneu-live-worm.*` (a systemd timer on the DigitalOcean droplet; `.github/workflows/live-score-worm.yml` is manual only) |

## The one design decision: standings are derived, not scraped

Ottoneu publishes a standings page, and scraping it into a `league_standings`
table would have been the obvious move. We store the **game log** instead and
compute standings from it at read time.

Two reasons, both practical:

1. **A stored standings row is only as fresh as its last scrape.** The point of
   an in-season scoreboard is Sunday afternoon, when three games are final and
   three are in progress. Derived standings move as the games move, from the
   same rows the scoreboard is drawing; a scraped table would show yesterday.
2. **Two sources of truth drift.** A standings table and a matchup table can
   disagree, and when they do there is no principled way to pick. One table
   cannot contradict itself.

The cost is that we have to know the league's rules rather than read them off a
page. Two are baked in, both verified against the league's real 2025 standings
(there is a test pinning the derivation to that final table — if the math ever
diverges from Ottoneu's, it fails):

- **Tiebreak is wins, then points for.**
- **Only regular-season games count.** The playoff and consolation brackets do
  not move the standings, which is exactly why `game_type` is stored per game.

**Known limitation:** the league has a single division ("The Division"), so
divisions are not modelled. A multi-division league would need the division
label, which only the standings page carries.

## Ingestion

Two public pages, plain HTTP, no browser and no login. As everywhere else in
this repo, the User-Agent is **honest** — spoofing a browser is what trips
Cloudflare (see [`scripts/ottoneu_http.py`](../../scripts/ottoneu_http.py)).

| Source | Supplies |
|---|---|
| `/football/{league}/schedule` | the authoritative game list: week numbers, the week's date window, each game's status label, and the playoff/championship/third-place icons |
| `/football/{league}/csv/schedule` | the same games as clean CSV — and the only source of Ottoneu's numeric **team ids** |

The HTML page leads because it carries the week structure and can list a game
before the CSV export catches up. The CSV supplies team ids, matched by name for
any game it has not listed yet (team ids are stable across the season, so a name
seen in *any* game identifies that team in *every* game). Either source alone
still produces rows, so a change to one does not take the feature down.

The whole regular-season schedule is published before kickoff, so the first run
of the season writes every game at 0-0 / `scheduled`, and later runs update those
same rows in place — the upsert conflicts on `(league_id, game_id)`.

### Status and game type

`status` is derived rather than read off the label, because only `Final` is a
literal we can trust; everything else Ottoneu prints is a date or a clock:

```
label ends with "Final"          -> final
any points on the board          -> in_progress
otherwise                        -> scheduled
```

Ottoneu's own words are kept verbatim in `status_label`, so a label shape we
have not seen yet is visible to a human rather than silently flattened.

`game_type` comes from the icon class on the status line
(`game-label-playoff` / `-championship` / `-third-place`). **An unbadged game in
a week that has a badged one is the consolation bracket** — Ottoneu draws those
exactly like regular-season games, and left as `regular` they would corrupt the
standings.

### Cadence

`pull-matchups.yml` runs daily at 11:00 UTC (the baseline, and off-season the
only one that matters), then every 5 minutes (GitHub's minimum cron interval)
through the Sunday afternoon and evening windows and the Thursday-, Sunday- and
Monday-night games. It also runs hourly on Tuesday 13:00–23:00 UTC: Ottoneu
marks a week's games "Final" sometime on Tuesday, well after the scores settle,
and standings and playoff odds count only final games, so without that pass
they waited for Wednesday's 11:00 run. The 5-minute cadence is what gives the *live* score worm
its resolution, and it is a target, not a guarantee: in October 2026 GitHub
fired a whole Sunday window (17:00–04:55 UTC) five times, roughly every two
hours. That is why the worm no longer depends on this schedule: during games it
is drawn play by play by a pg_cron-started loop (see
[the live worm](#the-live-worm-play-by-play-during-the-week)), and finished weeks
are redrawn from nflverse play-by-play. There is **no in-season
gate**: the schedule page is public and cheap year-round, and the daily
off-season run is what catches next season's schedule the day it posts.

## Playoff picture

`computePlayoffPicture` seeds the top `PLAYOFF_TEAMS` (6, in `config.json`) and
reports games back for everyone chasing.

`clinched` and `eliminated` are deliberately **conservative**: a team is called
eliminated only when enough other teams already have more wins than it can still
reach, and clinched only when enough other teams can no longer reach the wins it
already has. Points-for tiebreaks and head-to-head can settle a spot earlier than
that. Being silent about a settled spot is a much cheaper error than telling a
manager their season is over when it is not, so the arithmetic is one-sided on
purpose — and the UI says so.

Ottoneu's own `/playoffs` page projects the field once the season starts; it is
not scraped, because the same answer falls out of the game log we already hold.

## Playoff odds and the deadline signal

`clinched`/`eliminated` say what is settled; **playoff odds** say what is
likely. `web/lib/playoff-odds.ts` (pure) Monte Carlo simulates every
regular-season game not yet final — 5,000 seasons, seeded, so the same inputs
always give the same odds — and ranks each simulated season exactly as
`computeStandings` does (wins, then points for). Per team it reports playoff
odds, #1-seed odds and expected final wins.

**Each team's weekly score is a normal draw.**

| | From |
|---|---|
| Mean | the team's **optimal-lineup projection** (`optimizeLineup` over today's reconstructed roster, scored with `weekly_projections`); else its season PPG; else the league average |
| Spread | the SD of its own weekly scores, shrunk toward the league's pooled within-team SD (4 pseudo-games of prior) — five weeks of one team's scores is too noisy to trust alone; before anyone has two scores, 20% of the mean |
| A game in progress | drawn around its **live projection** (`live-matchup.ts`) with half the spread |

The projection is taken **per week** (`playoff-odds-data.ts`), so every
simulated game is a 1v1 matchup between what both sides can field *that
week*. The projection week's own optimal lineup — byes, injuries and all — is
used for **that week's** game. Every later week re-optimizes the same roster
with each player at his projection-week number (his previous week's when he has
no row this week, so a bye or one-week absence now is not carried forward) and
anyone whose NFL team is **on bye that week** benched. Bye weeks come from a
checked-in per-season table, `web/lib/data/nfl-bye-weeks.ts` (nflverse
`games.csv`; a team's bye is the regular-season week it has no game), looked up
through `web/lib/nfl-byes.ts`, which maps Ottoneu spellings such as `JAC` onto
nflverse codes. **Add next season's row when the schedule is released in May**
— until then that season falls back to a single bye-neutral rate for every
later week. The preseason model
is not used (it is withheld in season, #748). The weekly projections behind
the means are gated, but only team-level odds leave the loader, so the odds are
**public** like the standings.

**Head-to-head odds.** `projectGames` reports each undecided game's projected
score for both sides and the home side's win probability — exact under the
simulation's model (the difference of two independent normals), so it is the
per-game input the playoff odds are built from, without simulation noise. The
team page's schedule shows it as "Proj." scores and a Win % column; MCP
`get_standings` carries it as `remaining_games` on each row.

**Buy / sell / hold.** For each team the season is re-run with its mean raised
by **5 points per game** (a typical deadline upgrade) using the *same* random
draws — common random numbers — so the change in its odds is the upgrade's
effect, not simulation noise. Labels: **seller** if its odds stay under 15%
even with the upgrade; **buyer** if the upgrade moves them 8+ points (and it is
not already above 95%); **hold** otherwise. The signal is shown only while the
trade deadline (`league_calendar.trade_deadline`, via `season.ts`) is known and
has not passed.

**When it shows.** `getPlayoffOdds()` returns null unless the season phase is
`in_season`, the schedule's season is the league season, and at least one
regular-season game is not final — so it vanishes in the playoffs and the
offseason. It renders as extra columns on `StandingsTable` (playoff % on the
homepage; also #1 seed, expected wins and the deadline signal on
`/scoreboard`), a section on each team page, and fields on MCP `get_standings`.

**Known limits.** Rosters are today's: a trade changes the odds on the next
render, but injuries only through the projections. Head-to-head tiebreakers
are not modelled (the league's tiebreak is points for, which is).

## Backfill limitation

`/csv/schedule` and `/schedule` are **current-season only** — there is no
`/schedule/2025`. Past seasons' standings are still on Ottoneu at
`/standings/{year}`, and past playoff games appear there, but the regular-season
game log for a finished season is not retrievable. So `league_matchups` starts
accumulating from the 2026 season forward; earlier seasons will stay empty
unless someone enumerates game ids, which is not a polite thing to do to
somebody else's server.

## Lineups and the live matchup projection

`league_matchups` says who played whom; `matchup_lineups` says **who each team
actually started**. It is scraped from each game's public box score,
`/football/{league}/game/{game_id}` — both teams' full rosters with lineup slot,
`data-player-id` (Ottoneu's id, which joins straight to `players.ottoneu_id`),
the player's NFL game line and live points. One row per (game, player), bench
included; rows for a game are replaced wholesale each scrape (upsert, then prune
anyone no longer on the page), so a player cut or traded mid-week does not
linger.

`just scrape-lineups` scrapes every game of the **live fantasy week** — the one
whose `starts_on`–`ends_on` window contains today (ET). Ottoneu's windows run
Wednesday to Tuesday, so Tuesday morning's run still lands in the week Monday
night finished. `--week N` backfills a week. It runs as a second step of
`pull-matchups.yml`, on the same cadence (six requests a run, a second apart),
which now includes a Thursday-night window.

### Parsing: two traps

- **The page never closes its `<tr>`s**, so html.parser nests every row inside
  the one before it. The parser does not walk rows: it finds each
  `td[data-player-id]` and reads that player's fields by the per-player classes
  Ottoneu stamps on them (`player-points-{id}`, `player-game-info-{id}`,
  `player-stat-details-{id}`), searched inside the details table only — the
  per-team summary tables further down repeat the same classes.
- **Game state is derived from the game line**, like matchup status: a kickoff
  time (`Sun 1:00pm @IND`) is `scheduled`, a W/L/T result (`L 10-13 @SEA`) is
  `final`, `BYE` is `bye`, and anything else is `in_progress` — observed live as
  `0-3 SF Q1 2:39 SF25` (score, opponent, quarter, clock, ball on), whose clock
  the live projection reads. The line itself is
  stored verbatim in `game_info`. Unplayed points are `---` on the page and NULL
  in the table, distinct from a real 0.

A manager who has not set a lineup has every player on the bench (Marin County,
2026 Week 1). That is data, not a parse failure: the game page shows the empty
starting slots.

### Ottoneu's "Proj" column is not stored

The box score has a projection column, but Ottoneu **overwrites it with the
actual score once a player has played** (Drake Maye, Week 1: Proj 9.82, Pts
9.82). It cannot answer "what was he projected?", so it is ignored. The site's
projection is `weekly_projections.projected_points`, which the ingest freezes at
kickoff (see [weekly-projections.md](weekly-projections.md#the-kickoff-freeze)).

### The live projection is derived, not stored

Like the standings, the matchup projection is computed at read time
(`web/lib/live-matchup.ts`) from the lineup rows joined to the frozen weekly
projections:

| Starter's game | Counts toward the live projection |
|---|---|
| final / bye | his points |
| in progress | points so far + projection × share of the game left (read from the clock in the game line; ½ if unreadable) |
| not started | his original projection (0 if the source has none) |

Bench players never count. **Pre-game** is the same lineup's original
projections summed — what the matchup looked like before anyone played. Both
render on `/scoreboard/[gameId]` (slot-against-slot lineups, each player's
original projection beside his points, the benches) and the live figure on each
`/scoreboard` card. `/matchup` stays the *optimal*-lineup planner and links to
the real game; team schedules link to it too.

### The score worm

Named after cricket's "worm" chart, which plots each side's running total over
by over. `matchup_lineups` is overwritten on every scrape, so it only knows the
score *now*. That is why `scripts/scrape_lineups.py` also appends one
`matchup_score_snapshots` row per game per run, holding each side's starters'
points summed (the same figure the game page shows as the score). Pre-kickoff
runs, where no starter has points yet, write nothing. A failed snapshot write
is logged and never fails the scrape.

`web/lib/score-worm.ts` (pure) turns those rows into the chart. It sorts by
time, drops consecutive identical scores (except the
[quiet-stretch points](#win--the-worm-as-win-probability), which carry a win
probability of their own), and starts from a 0–0 origin. It
counts lead changes and each side's biggest lead, and labels the axis with the
first snapshot of each day (ET). **The x-axis is the snapshot sequence, not
clock time.** On a clock axis the empty Friday and Saturday would take up most
of the width and squash Sunday afternoon. `components/ScoreWorm.tsx` draws the
chart, with an `sr-only` table as its text equivalent. Its series colors are
the `--worm-left`/`--worm-right` tokens: categorical blue/orange, not
positive/negative.

It appears on `/scoreboard/[gameId]` (home left) and on `/matchup` (the
viewer's team first, via `flipSnapshots`, and only once the game is past
`scheduled`). It is hidden when there are fewer than two distinct scores.

#### Rebuilt play by play once the week is over

The lineup-scrape snapshots are only as fine as the cron that writes them,
which in practice is every couple of hours; during the week the live worm
(below) replaces them. Once a week's NFL games are over,
`scripts/rebuild_score_worm.py` (`just rebuild-score-worm`, daily in
`rebuild-score-worms.yml`) redraws it exactly from nflverse play-by-play. It
scores every play with the league's rules, credits the points to that game's
starters in `matchup_lineups`, and writes one `matchup_score_plays` row
(migration 055) per play that moved either side's total, plus one per 5 minutes
of play without a score. Each scoring row carries the
play's wall-clock time and a note on who scored ("J. Chase +9.40"), which the
chart's tooltip shows. `fetchScoreSnapshots` returns these rows whenever a game
has any, and falls back to the live snapshots otherwise. The chart's footnote
names the source.

- **Scoring** is `SCORING_SETTINGS` plus `SCORING_EXTRAS` in `config.json`:
  fumbles lost −2, a two-point conversion +2 to the runner or receiver and +1 to
  the passer, and a missed FG or PAT −1. Ottoneu scores these too, and so does
  every season-total pipeline (`pull_player_stats`, `backfill_nfl_stats`, the
  keeper model, weekly projections) through `FULL_SCORING` in
  `scripts/scoring.py`; see [ottoneu-rules.md](ottoneu-rules.md). Return
  and defensive touchdowns score nobody. A fumble lost is charged to
  `fumbled_1_player_id` only. These rules were checked against Ottoneu's box
  scores: for 2026 weeks 1–6, all 1,295 started player-games match to the
  hundredth, and so do the league's final scores.
- **Players** are matched to gsis ids by normalized name through that
  season's nflverse roster file. Position, then NFL team, breaks ties.
- **A week is rebuilt only when it is over on both sides.** Every NFL game of
  the week must have an `END GAME` row in play-by-play, and every league game
  of the week must be `final` in `league_matchups`. The league week is the NFL
  week of the same number. In practice Tuesday's run (15:30 UTC) picks up the
  week that Monday night finished. A day's run with nothing waiting exits
  before downloading anything.
- **Every run re-checks itself.** It prints each starter whose rebuilt points
  differ from Ottoneu's. If a side's rebuilt total still misses Ottoneu's (a
  stat correction nflverse has not picked up, or an unmatched player), a final
  row noted `Adjustment to Ottoneu's final` closes the gap.
- Already-rebuilt weeks are skipped. `--week N` or `--all` rebuilds them again,
  replacing each game's rows wholesale.

Every 2026 week from week 1 on has been rebuilt, so the worm has no gap.

#### The live worm: play by play during the week

`scripts/live_score_worm.py` (`just live-score-worm`) draws the live week's
worm with the same scoring, minutes, win probability and cone code as the
rebuild, while the games are on. It writes the same `matchup_score_plays` rows,
so the game page and `/matchup` show the full worm (Win %, Clock,
Minutes played, and the cone) for games in progress, with no separate chart code.

- **Live feed + nflverse, chosen per NFL game.** nflverse is the source of
  truth: every NFL game it has published (one with an `END GAME` row, usually
  within a day of the final whistle) comes from nflverse. Every other game
  that has kicked off comes from the selected live play-by-play feed
  (`--feed`, defaulting to `'rts'` in `scripts/rts_pbp.py`, with `--feed cbs`
  selecting `scripts/cbs_pbp.py` and `--feed espn` `scripts/espn_pbp.py`). So Thursday's game switches to nflverse on
  Friday while Sunday's are still live. Each row's `source` column
  (migration 059, widened to allow `'cbs'` in migration 068) records its feed.
- **Realtime Sports API is the default live feed** (`scripts/rts_pbp.py`,
  `REALTIME_SPORTS_API_KEY`). ESPN's site API and CBS's per-game API both
  block the droplet's IP (Dec 2026); this paid API serves ESPN's own plays,
  ids and all, from its own servers. `rts_pbp` only renames its fields into
  ESPN core-API plays (rebuilding the offense from the players' teams and the
  touchdown try from the play text), so `espn_pbp.espn_rows` scores them, and
  its rows are labelled `source = 'espn'`. A finished game's plays are kept
  until nflverse publishes it, so each game costs one metered call per pass
  only while it is on (about 18k calls a month at one pass a minute). Against
  2026 Week 14 nflverse PBP (14 games), it matched 276 of 286 skill and kicker
  scorers exactly with 0 unmapped; 8 of the 10 misses are within half a point.
  Live games need a paid plan or the 7-day trial (the free tier answers 403
  `LIVE_DATA_REQUIRES_TRIAL`).
- **CBS Sports (`--feed cbs`, `scripts/cbs_pbp.py`)**:
  `fetch_week_games` parses the Next.js Flight payload inside
  `www.cbssports.com/nfl/scoreboard/{season}/{stage}/{week}/` (Super Bowl
  skips week 22 to `/post/23/`), and `fetch_game_bundle` queries CBS
  Gametracker's composite NAPI endpoint
  (`/napi/resource/game/{id}?resources=homeTeam,awayTeam,scoringPlays,scoringPlayerStats,scoringScoreboard`)
  for status, player stats, and `scoring.plays`. `cbs_rows` reshapes each
  play into nflverse rows so `play_points` scores both feeds identically, and
  appends a synthetic `"END GAME"` row when `game["state"] == "post"`. Players
  map to gsis IDs via `CbsRosterIndex` (normalized names plus
  team/position/jersey/abbreviation fallbacks, tested in
  `scripts/tests/test_cbs_pbp.py`), handling colliding or unlisted CBS player
  IDs via `CbsRosterIndex.match_abbrev`, replay-reviewed catch+fumbles where
  `CompletePass.receiver == "0"`, out-of-bounds fumbles
  (`team_in_possession == "0"`) not treated as `fumble_lost = 1`, and two-point
  `CompletePass` subplays not setting `complete_pass = 1`. Against 2026 Week 13
  nflverse PBP (14 games, 2,207 rows), CBS rows matched 278 of 285 skill and
  kicker scorers exactly with 0 unmapped scorers; any residual difference clears
  once nflverse publishes the game.
- **ESPN fallback (`--feed espn`, `scripts/espn_pbp.py`)** reshapes ESPN
  core API plays via `espn_rows`, mapping participants through `espn_id` and
  deriving yardage from play text (edge cases covered in
  `scripts/tests/test_espn_pbp.py`, e.g., two-point try text, downfield
  holding, fumble recovery capitalization, strip-sack fumblers, and "No Play"
  penalties). Scored from ESPN alone, 2026 weeks 5, 6 and 7 match Ottoneu's
  box scores for 95, 103 and 103 of 107–108 started player-games.
- **A week still being played** differs from a rebuilt one in three ways.
  A game without an `END GAME` row stops its clock at its latest play instead
  of running to 60 minutes (`GameClock(finished=False)`). NFL games not yet
  started still count: their starters bring 60 minutes and their whole
  projection. And there is no closing "Adjustment to Ottoneu's final" row
  (`adjust=False`), because Ottoneu's live totals are a moving figure too.
  `rebuilt_weeks` ignores any week that still has a `'cbs'` or `'espn'` row, so
  the daily rebuild redoes it from nflverse alone once it is over.
- **The worm's last point is at most about 5 minutes of play old**: the last
  scoring play, or a quiet-stretch point after it. "Latest scoring play" on
  the game page skips those (`liveTotalsOf`).
- The footnote says "from live play-by-play" (`WormSource` `live`), and the
  Win % summary gives the current odds instead of a winner.
- **Open pages refresh themselves.** While the loop's heartbeat in
  `live_worm_state` is under 3 minutes old (`fetchGamesAreLive`,
  `web/lib/live-worm.ts`) and the matchup isn't final, `/scoreboard/[gameId]`
  and `/matchup` render `components/LiveRefresh.tsx`: a "Live" line that calls
  `router.refresh()` every 60 seconds, pauses while the tab is hidden, and
  catches up when it's shown again. This is keyed on the heartbeat, not on
  `league_matchups.status`, because that comes from the slower schedule scrape
  and can still say `scheduled` while the matchup's starters are playing. For
  the same reason `/matchup` fetches the worm whatever the status says.
- **The chosen view is in the URL** (`?worm=clock` / `?worm=minutes`; Win %, the
  default, leaves it out), written with `history.replaceState`. It survives the
  refresh, a full reload and a shared link. A view the game doesn't have falls
  back to its first one (Clock on a scrape-only week).
- **On a phone, a sideways drag scrubs the chart.** Its wrapper sets
  `touch-action: pan-y pinch-zoom`, so only vertical drags scroll the page. The
  screen-reader table sits inside an `sr-only` `<div>`: `sr-only` on the `<table>`
  itself can't shrink it, and its headers made the whole page scroll sideways.
- **The headline score is ESPN's, with Ottoneu's beside it** (`web/lib/live-score.ts`).
  On `/scoreboard`, `/scoreboard/[gameId]` and `/matchup`, each side's score
  is the end of the live worm, and Ottoneu's own score, the official one, is
  shown small beneath it ("Ottoneu 44.60"). The live projection is shifted by
  the gap between the two, so it agrees with the score above it. Ottoneu's
  score alone takes over once the matchup is final, once the box score has
  every starter on both sides done (`isSettled`), or once the loop's
  heartbeat goes stale, because a stopped loop's total would fall behind the
  still-scraping box score. `/scoreboard` reads only each game's last worm row
  (`fetchLiveTotals`) and also refreshes itself while games are live. The ESPN
  total can sit a little below Ottoneu's as well as above it: the two feeds
  score a play a minute or two apart, and a lateral is not modelled.

##### The live NFL feed: the same plays, for other apps

Roster Loom (`alex-monroe/fantasy-pulse`) shares this database and shows live
scores for Sleeper, Yahoo, ESPN and Ottoneu leagues with their own scoring.
Rather than scrape live play-by-play a second time, it reads the plays this
loop already fetches. Every pass, `scripts/live_feed.py` writes the week's frame
(nflverse games plus live CBS or ESPN games, as `week_frame` builds it)
*before* this league's lineups or scoring touch it (migration 066; `'cbs'`
source added in migration 068):

- `nfl_live_games`: each NFL game's state, feed and game clock.
- `nfl_live_plays`: each timed play's time, game seconds elapsed, and each
  player's stat line on it, keyed by gsis id, in **Sleeper's stat keys**
  (`pass_yd`, `rec`, `rush_td`, `fgm_40_49`, `fum_lost`, ...), so a league's
  scoring settings apply directly. A game's rows are replaced when they change.
- `nfl_live_players`: gsis id → ESPN id, name, position and team.

`play_stats` mirrors `play_points` rule for rule; scoring its output with
`OTTONEU_SLEEPER_SCORING` reproduces `play_points` exactly
(`scripts/tests/test_live_feed.py`), so the feed scores the same as the worm.
The tables and `live_worm_state` (the heartbeat) are public-read. A failed
feed write is logged and never fails a pass. Defense/special-teams stats are
not in the feed, because the worm does not score them.

##### What runs it: a timer on the droplet → a looping job

GitHub's cron can't drive minute-by-minute updates: on Nov 1, 2026 Pull
Matchups' Sunday window hadn't fired once by 18:30 UTC. Supabase pg_cron
dispatched `.github/workflows/live-score-worm.yml` instead (migration 059)
until the worm moved to the DigitalOcean droplet; migration 065 unscheduled
that, and the workflow is manual only now.

- A systemd timer on the droplet starts
  `live_score_worm.py --loop --if-due` every minute (`deploy/droplet/`).
  `--if-due` exits at once unless nflverse's schedule (`games.csv`, cached in
  `.cache/live_worm_games.csv` for 6 hours) has a kickoff less than 15 minutes
  away or one in the last 4½ hours, no heartbeat has arrived in 3 minutes, no
  GitHub dispatch is pending (the test `dispatch_live_worm()` made), and the
  `next_kickoff` in `live_worm_state` is not still in the future. So the
  decision to start needs no live feed call. Without the schedule it falls back to
  `next_kickoff` alone.
  Each run reports to Healthchecks.io (check `live-worm`).
- `just live-score-worm --loop` makes a pass every 60 seconds: Realtime Sports API (or CBS / ESPN with `--feed`), then
  nflverse when a finished game might have landed (at most every 30 minutes),
  then Ottoneu's box scores (lineups and live points, via
  `scrape_lineups.scrape_week`) every 5th pass. It rewrites only the games
  whose rows changed and then revalidates their pages. Each pass writes
  `heartbeat_at` and `next_kickoff`. While a game is in progress
  `next_kickoff` is the current time, so if the loop dies or times out
  mid-game, the timer restarts it within about 3 minutes instead of waiting
  for the next game that hasn't started. It exits when no NFL game of the week
  is in progress or kicks off within 20 minutes, or after 340 minutes; the
  timer starts the next one. It exits non-zero after 10 failed passes or 3
  failed box-score scrapes in a row, so the health check alerts. Between Sunday's late
  games and Sunday night's game it exits and is restarted 15 minutes before
  kickoff.
- With no game left in the week it sets `next_kickoff` a day out. The
  schedule already keeps off-season and mid-week runs from starting a loop;
  this keeps the timer from restarting one every minute for the rest of a
  game's window after the live feed has called it final.

#### Minutes played: the worm by lineup minutes, not the clock

A rebuilt worm has a **Win % | Clock | Minutes played** toggle. In the minutes view
each team's score is plotted against the share of *its own* lineup's game
minutes that have elapsed, which is closer to cricket's worm, where each innings
is measured in its own overs. It answers "who was ahead at the same point in
their lineups?", however the NFL schedule spread the two lineups across the
week. A team whose starters all played at 1pm Sunday looks far ahead on the
clock but may be level minute for minute.

- **The denominator** is each starter's NFL game length: 60 minutes, plus
  whatever overtime that game went to. Every lineup therefore ends at exactly
  100%, and an overtime game stretches its team's axis instead of overflowing
  it. Starters on bye bring no minutes, and empty slots aren't starters at
  all, so they bring none either.
- **The numerator** is the game time elapsed in each starter's game, read from
  play-by-play: `3600 − game_seconds_remaining` in regulation. In overtime
  nflverse restarts `game_seconds_remaining` on the overtime period's own
  clock, so the code reads `quarter_seconds_remaining` there instead. The
  series is kept non-decreasing.
- **Starter → NFL game** goes through the nflverse roster's team for that week,
  which follows trades. For a player who didn't match, it falls back to the
  lineup's team code, with Ottoneu's spellings (`JAC`, `LAR`, …) mapped to
  nflverse's.
- **Storage:** each `matchup_score_plays` row has `home_progress` and
  `away_progress` (0–1, migration 056): both sides' shares at that play.
  `buildMinutesWorm` (`web/lib/score-worm.ts`) turns each side into a step
  function of its own share. It reads both at every share where either moved,
  so a tooltip's two scores belong to the same percentage, and draws them as
  steps.
- **The toggle appears only on rebuilt weeks.** The live scrapes don't record
  the game clock, so a game whose rows lack progress shows the clock view only.

#### Win %: the worm as win probability

The first and default view, **Win %**, plots the left team's chance of winning against the
clock, from the pre-game value to 100% or 0% at the end. Its footnote gives
the pre-game favourite and the winner's low point (its comeback). The x-axis
is always the clock: win probability depends on where *both* lineups stand at
the same moment, so it has no per-team minutes axis.

The model (`WinModel` in `scripts/rebuild_score_worm.py`; one
`home_win_prob` per `matchup_score_plays` row, migration 057):

- **Expected final, per side:** points so far, plus each starter's kickoff
  projection (`weekly_projections.projected_points`) × the share of their own
  game still to play. This is the same blend as the game page's live
  projection (`expectedPoints` in `web/lib/live-matchup.ts`). Starters without
  a projection count 0, as do starters on bye.
- **Projections are used exactly as stored**, deliberately. The chart must
  agree with the live projection printed above it, and the site should have
  one set of weekly projections rather than a second one made just for this
  chart. If the projections turn out to be miscalibrated, fix them where they
  are ingested, so every page benefits.
- **Uncertainty left, per side:** `WORM_LINEUP_SD` (20.3 points, the spread of
  a lineup's actual total around its projection) × √(share of that lineup's
  minutes still to play). The win probability is the normal-curve chance that
  the expected margin holds, given both sides' remaining uncertainty. At the
  end it is settled, and a tie counts ½.
- **Each game gets a 0–0 `Kickoff` row** (seq 1, at the earliest starter's
  kickoff) holding the pre-game value. `buildWorm` moves that value onto the
  chart's origin and otherwise drops the row as a repeat of 0–0.
- **Dots mark the scoring plays** (`playPoints` on each point, `playDotRadius`),
  with area growing with the fantasy points moved, up to 10. The quiet-stretch
  points below, the origin and the adjustment row have none. Scrubbing shows a
  large solid dot on a play and a small hollow one between plays.
- **Flags mark the biggest swings** (`flagSwings`): at most `MAX_FLAGS` (3) a
  game, each at least `MIN_FLAG_SWING` (8) percentage points, in the color of
  the team helped. A swing is what the play alone did: the stored value after
  it less the same model's value at the same clocks without its points, so
  weeks without quiet-stretch points are measured fairly too. Over the 94 games
  of 2026 weeks 1–17 that is 2.3 flags a game, 2 or 3 in 73 games and none in
  14. During a live week a bigger swing later replaces the smallest flag.
- **Quiet stretches get points too.** When 5 minutes (`MAX_POINT_GAP`) pass
  without a score while a starter's game clock is moving, `build_game_plays`
  adds a row with the same totals and a NULL `note` and `source`. Without it, a
  long scoreless spell showed up all at once at the next score, so a positive
  play could look like a big drop. No row is added while every starter's clock
  stands still (overnight, halftime, a delay); counting restarts at the next
  play. Points come from the plays already fetched, never past the latest one,
  so nothing is polled more often. A last row marks the end of the final game,
  settling the odds, unless the adjustment row does.
- **Checking it:** `just rebuild-score-worm --calibrate` scores every finished
  week with the spread fitted on the *other* weeks, and prints the Brier score
  at 0/25/50/75/90% of lineup minutes against a coin flip's 0.25, plus a
  reliability table. For 2026 weeks 1–7 the Brier score was 0.254 at kickoff,
  0.225 at 25%, 0.177 at 50%, 0.135 at 75% and 0.110 at 90%. Refit
  `WORM_LINEUP_SD` (the run prints the all-weeks value) as the season goes on.
- **What the check found about the projections themselves:** the run also
  prints how much of a projected margin turned into a real one (the slope of
  actual margin on projected margin; 1 means perfectly sized). For weeks 1–7
  the slope was 0.54 over 42 games, with a margin correlation of 0.23, and
  favourites won 22 of 42. So the projections ranked lineups roughly right but
  overstated the gaps between them. That shows up here as early
  overconfidence: favourites the model gave 60–70% before kickoff won 39% of
  the time. The sample is small (the slope's uncertainty is about ±0.34), but
  it is evidence for calibrating the weekly projections where they are
  ingested, not for adjusting them inside this chart.
- **Known blind spots:** a starter injured early keeps getting his remaining
  projection until his game ends, which flatters his team, and scoring is
  assumed to be spread evenly across a game.

#### The hurricane cone: where each team was headed

On a rebuilt worm's **Clock** and **Minutes played** views, hovering (or
dragging a finger to) a point
shades each team's 80% range from there to the end, like a hurricane forecast
cone. It
has no width at the hovered moment and widens to the team's likely final-score
range. Hovered at kickoff it is wide; as the hover moves right it closes in
around the actual score line. The tooltip adds "Likely finals from here
(80%)" for both teams.

- **Same model as Win %.** From hovered moment *t*, a side's score at a later
  moment *s* is centred on `points(t) + remaining(t) − remaining(s)`. Its 80%
  half-width is `1.2816 × WORM_LINEUP_SD × √(progress(s) − progress(t))`.
  `remaining` is the side's projected points still to come: each starter's
  kickoff projection, as stored, × the share of his game not yet played. It
  is stored per play as `home_proj_remaining`/`away_proj_remaining`
  (migration 058); `progress` is from migration 056. The tooltip's final
  range uses the whole remaining projection and all minutes still to play,
  because the drawn cone ends at the last scoring play, which can come before
  the last whistle.
- **Computed in the browser** (`web/lib/worm-cone.ts`, pure, imports config
  only). One cone per hover point is cheap to work out on demand but too much
  to ship from the server. The y-axis is fixed to the widest cone the game
  ever has, so it doesn't rescale as the mouse moves. Bands are floored at 0.
- **Checking it:** `just rebuild-score-worm --calibrate` also prints how often
  a lineup's actual final landed inside its 80% range at each checkpoint, with
  the spread fitted on the other weeks. For 2026 weeks 1–7 (84 lineups) it was
  73% at kickoff, 76% at 25%, 74% at 50%, 85% at 75% and 71% at 90%. That's
  about 76% overall: close to 80% given ±4 points of sampling noise, but a
  little narrow. Refitting `WORM_LINEUP_SD` as the season goes on is the
  fix, not a cone-only fudge.
- **On the Minutes played view** the same cone is drawn with x = each side's
  share of its own lineup minutes. There progress *is* the x-axis, so from a
  hovered share x a side's cone at a later share y is centred on
  `points(x) + remaining(x) − remaining(y)`, give or take
  `1.2816 × WORM_LINEUP_SD × √(y − x)`. `buildMinutesWorm` carries each
  side's projected points still to come at its own share
  (`MinutesPoint.leftRemaining`/`rightRemaining`), and `minutesConePoints`
  adapts those points to the cone. Both views share one fixed y-axis, so
  switching between them doesn't rescale it.
- Hidden on scrape-only weeks and on the Win % view.

## Weekly pick'em

`/pickem` is a mini-game on top of the game log: signed-in accounts pick the
winner of every matchup in the current week, and a public board shows how
everyone did. Picks and board names are the only stored state
(`pickem_picks`, `pickem_players`, migration 046); **results are derived** from
`league_matchups` at read time, exactly like the standings, so the board is
live on a Sunday afternoon. Everything lives in `web/lib/pickem.ts`.

**The lock is a clock.** A week locks **Thursday 20:00 ET** of that NFL week,
fifteen minutes before Thursday Night Football, or **12:00 ET on Thanksgiving**
(first game 12:30). It is computed from `league_calendar` via the Week 1
anchor, DST-correct, with no stored lock time. `league_matchups.status` cannot
be the lock: Ottoneu flips a week to `in_progress` when the fantasy week opens
on **Wednesday**, a day before any NFL game (2026 Week 1 read in-progress on
Sep 9). Only the current NFL week can be picked, and the API re-checks the week,
the lock, the game and the team against the server's schedule on every pick. No
calendar date for the season means the week stays closed rather than guessing.
Non-Thursday openers other than Thanksgiving (a Christmas Day game before Thursday, say)
are **not** modelled; if the NFL schedules one, the lock rule needs a date
exception.

**Nobody sees anybody else's picks before the lock.** `buildBoard(…, revealed:
false)` returns a player count and nothing else, so the page has no picks to
leak. After the lock the board shows each player's record and, per game, who
picked each side.

**Scoring.** One point per pick of the winner of a **final** game. A lead in a
live game is still pending. A tied game is a push: no point, not a miss.
Players are ranked on points alone and share a rank when level (1, 2, 2, 4) —
tie-breaking on fewer misses would reward skipping games.

**Discord.** Once a week's games are all final, `post-pickem.yml` posts its
winner and the season leader to the league Discord, and it sends a reminder on
Thursday before the lock. The reminder gives a player count only. Saving a pick
fires the `pickem_pick` analytics event. The schedule is paused for now
(October 2026), so these post only when the workflow is run by hand. See
[discord-feed.md](discord-feed.md#pickem).

**Board names, not emails.** The board is public, so each player picks the name
they appear under (prefilled with their bound team). Names are unique per league
case-insensitively (a unique index), and a league franchise's name is reserved
for that franchise's own manager (`displayNameProblem`), so nobody can post
picks as someone else's team.

Picks point at Ottoneu's `game_id` and `team_id`, not at `league_matchups` rows —
there is deliberately no foreign key, so a re-drawn schedule scrape can never
cascade-delete a week of picks. `buildBoard` ignores a pick whose game or team is
no longer on the slate.

Routes: `/pickem` (`?week=N`), `PUT /api/pickem/pick` (save, change, or clear
with `teamId: null`), `PUT /api/pickem/name`.
