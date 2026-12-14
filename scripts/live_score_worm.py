"""Keep the live week's score worms current, play by play, while NFL games are on.

Usage:
    just live-score-worm --once --dry-run   # one pass, print, write nothing
    just live-score-worm --once             # one pass
    just live-score-worm --loop             # every minute until no game is on or about to be

Each pass builds every league game's `matchup_score_plays` rows for the live
fantasy week with scripts/rebuild_score_worm.py's own scoring, clocks, win
probability and cone, from a mix of two play-by-play feeds, chosen per NFL game:

- **nflverse**, the source of truth, for every NFL game it has published (one
  with an END GAME row). nflverse publishes a game within a day of its end.
- **Realtime Sports API** (scripts/rts_pbp.py, default: ESPN's plays, served
  from servers ESPN doesn't block), **CBS Sports** (scripts/cbs_pbp.py, `--feed
  cbs`) or **ESPN** itself (scripts/espn_pbp.py, `--feed espn`) for every other
  game that has kicked off, within a minute of each play. ESPN and CBS both
  block the droplet's IP (Dec 2026).

NFL games not yet started still count: their starters bring 60 minutes and their
whole projection, so progress and win probability reflect the games to come.
Rows are labelled with their feed (`source`), and a week is not treated as
rebuilt until none is `'cbs'` or `'espn'` — once it is over, the daily
scripts/rebuild_score_worm.py run rebuilds it from nflverse alone and closes any
gap to Ottoneu's final.

`--loop --if-due` is what the DigitalOcean droplet runs: a systemd timer starts
it every minute (deploy/droplet/ottoneu-live-worm.*), and `--if-due` exits at
once unless a kickoff is within 15 minutes or a game is on, and no other loop is
running. The kickoffs come from nflverse's published schedule (games.csv,
cached for SCHEDULE_MAX_AGE), so deciding when to start needs no external live
feed call; the live provider is only asked once a game is near. (GitHub's cron
fired too rarely on game days; Supabase pg_cron dispatched
.github/workflows/live-score-worm.yml until migration 065.) A loop polls the
live feed every `--interval` seconds, the Ottoneu box scores (lineups, live
points) every `--lineup-every` passes, nflverse every 30 minutes. It writes a
heartbeat and the next kickoff (now, while a game is on) to `live_worm_state`,
which is how `--if-due` knows when to start one and that one is running. It
exits when no NFL game of the week is in progress or kicks off within `--lead`
minutes, or at `--max-minutes`, and exits non-zero after MAX_FAILED_PASSES
failed passes or MAX_FAILED_LINEUPS failed box-score scrapes in a row, so the
droplet's health check alerts. The timer starts the next loop.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from scripts import cbs_pbp
from scripts import espn_pbp
from scripts import rts_pbp
from scripts import live_feed
from scripts import rebuild_score_worm as worm
from scripts.config import LEAGUE_ID, get_supabase_client
from scripts.scrape_lineups import games_for_week, scrape_week

STATE_TABLE = "live_worm_state"
LIVE_FEEDS = ("rts", "cbs", "espn")
# Each feed's `source` label on the rows it builds. Realtime Sports API serves
# ESPN's plays with ESPN's ids (scripts/rts_pbp.py), so its rows are 'espn'.
FEED_SOURCE = {"rts": "espn", "cbs": "cbs", "espn": "espn"}
FEED_LABEL = {"rts": "Realtime Sports API", "cbs": "CBS", "espn": "ESPN"}
NFLVERSE_REFRESH = timedelta(minutes=30)
CBS_SCHEDULE_REFRESH = timedelta(minutes=10)
CBS_POLL_LEAD = timedelta(minutes=5)
# With no game in sight, look again in a day (--if-due reads this as the next kickoff).
IDLE_RECHECK = timedelta(days=1)
# `--if-due`'s windows, the ones pg_cron's dispatch_live_worm used (migration 059).
DUE_WITHIN = timedelta(minutes=15)
HEARTBEAT_FRESH = timedelta(minutes=3)
DISPATCH_PENDING = timedelta(minutes=10)
# A loop that keeps failing exits non-zero, so the droplet's health check alerts
# (deploy/droplet/run-checked.sh); the timer starts a fresh loop a minute later.
MAX_FAILED_PASSES = 10   # ten minutes of failed live/nflverse passes
MAX_FAILED_LINEUPS = 3   # fifteen minutes of failed Ottoneu box-score scrapes
# How long `--if-due` waits after a loop gives up before starting another. Without
# it, a loop that last succeeded mid-game leaves next_kickoff in the past, so a
# feed that stays down (ESPN refusing the droplet, Dec 2026) is retried every
# minute around the clock, days after the game ended.
GIVE_UP_BACKOFF = timedelta(minutes=20)
# nflverse's schedule, for `--if-due`: a game counts as on from its kickoff until
# GAME_WINDOW later (a game with overtime and a long delay runs about four hours;
# a loop that sees it still in progress keeps going past the window anyway).
GAME_WINDOW = timedelta(hours=4, minutes=30)
SCHEDULE_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "live_worm_games.csv"
SCHEDULE_MAX_AGE = timedelta(hours=6)
_SCHEDULE_ZONE = ZoneInfo("America/New_York")  # games.csv gametime is Eastern


class FailureStreaks:
    """Consecutive failures per step; a success resets that step's count."""

    def __init__(self, limits: dict[str, int]):
        self.limits = limits
        self.counts = {step: 0 for step in limits}

    def record(self, step: str, ok: bool) -> None:
        self.counts[step] = 0 if ok else self.counts[step] + 1

    def exhausted(self) -> str | None:
        """The first step that has failed its limit times in a row, if any."""
        return next((s for s, n in self.counts.items() if n >= self.limits[s]), None)


# --- Feeds -------------------------------------------------------------------

def espn_gsis_map(season: int, raw_roster: pd.DataFrame | None = None) -> dict[str, str]:
    """ESPN athlete id -> gsis id, from the nflverse roster's `espn_id` column."""
    roster = (
        raw_roster
        if raw_roster is not None
        else pd.read_parquet(io.BytesIO(worm._download(worm.ROSTER_URL.format(season=season))))
    )
    pairs = roster[["espn_id", "gsis_id"]].dropna().drop_duplicates()
    return {str(int(float(espn))): gsis for espn, gsis in pairs.itertuples(index=False)}


def pick_sources(
    live_games: list[dict],
    nflverse_ended: set[str],
    live_source: str = "espn",
) -> dict[str, str]:
    """nfl game id -> `'nflverse'` or `live_source` for every game that has kicked off (pure).

    nflverse wins wherever it has the whole game; the live feed covers the rest.
    """
    sources = {}
    for game in live_games:
        if game["game_id"] in nflverse_ended:
            sources[game["game_id"]] = "nflverse"
        elif game["state"] != "pre":
            sources[game["game_id"]] = live_source
    return sources


def week_frame(
    week: int,
    live_games: list[dict],
    nflverse_week: pd.DataFrame,
    live_plays: dict[str, Any],
    gsis_of_espn: dict[str, str],
    *,
    live_source: str = "espn",
    cbs_index: cbs_pbp.CbsRosterIndex | None = None,
) -> tuple[pd.DataFrame, dict[str, str], list[tuple[str, str, str]]]:
    """One week's plays from both feeds (pure): `(frame, sources, games without a clock)`.

    `live_plays` maps provider event id -> plays list (`espn`) or game bundle
    dict (`cbs`), for the games covered by `live_source`. The third value lists
    every NFL game with no timed play in the frame, as `(nfl game id, home, away)`:
    games not yet started, and games called in progress before their feed has a
    play with a clock. Each gets a 0-minute clock, so its starters keep their
    minutes and projection.
    """
    ended = set(nflverse_week.loc[nflverse_week["desc"] == "END GAME", "game_id"])
    sources = pick_sources(live_games, ended, live_source=live_source)
    parts = [nflverse_week[nflverse_week["game_id"].isin(ended)]]
    live_rows = []
    for game in live_games:
        if sources.get(game["game_id"]) == live_source:
            if live_source == "cbs":
                if cbs_index is None:
                    raise ValueError("cbs_index is required when live_source='cbs'")
                live_rows += cbs_pbp.cbs_rows(live_plays.get(game["event"], {}), game, week, cbs_index)
            else:
                live_rows += espn_pbp.espn_rows(live_plays.get(game["event"], []), game, week, gsis_of_espn)
    if live_rows:
        parts.append(pd.DataFrame(live_rows))
    frame = pd.concat([p for p in parts if not p.empty], ignore_index=True) if any(
        not p.empty for p in parts) else nflverse_week.iloc[0:0]
    clocked = set(worm.game_clocks(frame)) if not frame.empty else set()
    scheduled = [(g["game_id"], g["home"], g["away"]) for g in live_games if g["game_id"] not in clocked]
    return frame, sources, scheduled


def next_kickoff(espn_games: list[dict], now: datetime) -> datetime | None:
    """The earliest kickoff of a game not yet started; None if every game has."""
    times = [_parse_time(g["kickoff"]) for g in espn_games if g["state"] == "pre"]
    return min(times) if times else None


def state_kickoff(espn_games: list[dict], now: datetime) -> datetime:
    """The `next_kickoff` to write for `--if-due`: now while a game is on.

    `--if-due` only restarts a loop whose heartbeat has gone quiet when this is
    within 15 minutes, so a game in progress has to read as a kickoff now, or a
    loop that dies (or reaches --max-minutes) mid-game stays dead until the
    next game that has not started yet.
    """
    if any(g["state"] == "in" for g in espn_games):
        return now
    return next_kickoff(espn_games, now) or now + IDLE_RECHECK


def give_up_kickoff(now: datetime) -> datetime:
    """The `next_kickoff` to write when a loop gives up: due again in GIVE_UP_BACKOFF.

    `is_due` fires once the kickoff is within DUE_WITHIN, so it is pushed out by both.
    """
    return now + GIVE_UP_BACKOFF + DUE_WITHIN


def keep_going(espn_games: list[dict], now: datetime, lead: timedelta) -> bool:
    """Whether a game is on, or kicks off within `lead`."""
    if any(g["state"] == "in" for g in espn_games):
        return True
    upcoming = next_kickoff(espn_games, now)
    return upcoming is not None and upcoming - now <= lead


def schedule_kickoffs(games: pd.DataFrame) -> list[datetime]:
    """Every regular-season kickoff in nflverse's games.csv, in UTC (pure)."""
    reg = games[(games["game_type"] == "REG") & games["gameday"].notna() & games["gametime"].notna()]
    return sorted(
        datetime.fromisoformat(f"{day}T{time_}").replace(tzinfo=_SCHEDULE_ZONE).astimezone(timezone.utc)
        for day, time_ in zip(reg["gameday"], reg["gametime"]))


def schedule_due(kickoffs: list[datetime], now: datetime) -> bool:
    """Whether a scheduled game kicks off within 15 minutes or may still be on."""
    return any(k - DUE_WITHIN <= now < k + GAME_WINDOW for k in kickoffs)


def load_kickoffs(now: datetime) -> list[datetime] | None:
    """nflverse's kickoffs, from a cache refreshed every SCHEDULE_MAX_AGE.

    A failed download falls back to the stale cache; with neither, None, and
    `is_due` goes by the stored next_kickoff alone, as before.
    """
    fresh = SCHEDULE_CACHE.exists() and (
        now - datetime.fromtimestamp(SCHEDULE_CACHE.stat().st_mtime, timezone.utc) < SCHEDULE_MAX_AGE)
    if not fresh:
        try:
            resp = requests.get(worm.GAMES_URL, timeout=60)
            resp.raise_for_status()
            SCHEDULE_CACHE.parent.mkdir(parents=True, exist_ok=True)
            SCHEDULE_CACHE.write_bytes(resp.content)
        except (requests.RequestException, OSError) as exc:
            print(f"  nflverse schedule not refreshed: {exc}", file=sys.stderr)
    try:
        return schedule_kickoffs(pd.read_csv(SCHEDULE_CACHE))
    except Exception as exc:  # noqa: BLE001 — no schedule: fall back to the stored kickoff
        print(f"  nflverse schedule unavailable: {exc}", file=sys.stderr)
        return None


def is_due(state: dict | None, now: datetime, kickoffs: list[datetime] | None = None) -> bool:
    """Whether a scheduler firing every minute should start a loop now.

    The test pg_cron's `dispatch_live_worm` made (migration 059): no other loop running
    (no heartbeat in the last 3 minutes, no GitHub dispatch in the last 10) and
    a game near or on. With nflverse's `kickoffs`, the schedule says whether one
    is, and a stored next_kickoff still in the future holds the start back: a
    loop that gave up (the backoff) or one that saw the day's games end and
    wrote the next kickoff. Without them, the stored next_kickoff decides
    alone, within 15 minutes or past; with no state, run once to learn it.
    """
    heartbeat, dispatched, kickoff = (
        _parse_time(state[k]) if state and state.get(k) else None
        for k in ("heartbeat_at", "dispatched_at", "next_kickoff"))
    if heartbeat and heartbeat > now - HEARTBEAT_FRESH:
        return False
    if dispatched and dispatched > now - DISPATCH_PENDING:
        return False
    if kickoffs is not None:
        held = kickoff is not None and kickoff > now + DUE_WITHIN
        return not held and schedule_due(kickoffs, now)
    return kickoff is None or kickoff <= now + DUE_WITHIN


def backing_off(state: dict | None) -> bool:
    """Whether the worm is failing: a loop gave up and no pass has succeeded since.

    A run that finds nothing due then exits non-zero too, so the health check
    stays down through the outage instead of reading each idle minute as a
    recovery (migration 067).
    """
    return bool(state and state.get("failing_since"))


def read_state(supabase) -> dict | None:
    rows = supabase.table(STATE_TABLE).select("*").eq("id", 1).execute().data
    return rows[0] if rows else None


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fingerprint(rows: list[dict]) -> str:
    """A digest of a game's rows, so an unchanged game is not rewritten every minute."""
    return hashlib.sha1(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()


# --- Side effects ------------------------------------------------------------

def write_state(supabase, **fields) -> None:
    """Upsert the single `live_worm_state` row. Never fatal: the worm is what matters."""
    try:
        supabase.table(STATE_TABLE).upsert({"id": 1, **fields}).execute()
    except Exception as exc:  # noqa: BLE001
        print(f"  live_worm_state not written: {exc}", file=sys.stderr)


def revalidate(game_ids: list[int]) -> None:
    """Ask the site to re-render the pages that draw these games' worms."""
    secret, site = os.environ.get("REVALIDATE_SECRET"), os.environ.get("SITE_URL")
    if not secret or not site or not game_ids:
        return
    paths = ["/scoreboard", "/matchup", *(f"/scoreboard/{g}" for g in game_ids)]
    try:
        requests.post(f"{site}/api/revalidate", json={"paths": paths}, timeout=15,
                      headers={"Authorization": f"Bearer {secret}"}).raise_for_status()
    except requests.RequestException as exc:
        print(f"  revalidate failed: {exc}", file=sys.stderr)


# --- One pass ----------------------------------------------------------------

class LiveWorm:
    """State carried between passes of the loop: feeds that are slow to fetch,
    and what was last written, so each pass does only what changed."""

    def __init__(self, supabase, league_id: int, dry_run: bool, feed_name: str = "rts"):
        self.supabase = supabase
        self.league_id = league_id
        self.dry_run = dry_run
        self.feed_name = feed_name
        self.source = FEED_SOURCE[feed_name]
        # A finished game's plays, kept until nflverse publishes it, so it is
        # not fetched again every pass (each fetch is a metered API call).
        self.final_plays: dict[str, list[dict]] = {}
        self.season: int | None = None
        self.nflverse: pd.DataFrame | None = None
        self.nflverse_at: datetime | None = None
        self.gsis_of_espn: dict[str, str] = {}
        self.cbs_index: cbs_pbp.CbsRosterIndex | None = None
        self.cbs_schedule_cache: tuple[int, int, datetime, list[dict]] | None = None
        self.roster: pd.DataFrame | None = None
        self.written: dict[int, str] = {}
        self.feed = live_feed.LiveFeedWriter(supabase, dry_run)

    def load_season(self, season: int) -> None:
        if self.season == season:
            return
        self.season = season
        raw_roster = pd.read_parquet(io.BytesIO(worm._download(worm.ROSTER_URL.format(season=season))))
        self.roster = raw_roster[["gsis_id", "full_name", "position", "team", "week"]].dropna(
            subset=["gsis_id", "full_name"]
        )
        self.gsis_of_espn = espn_gsis_map(season, raw_roster=raw_roster)
        self.cbs_index = cbs_pbp.CbsRosterIndex.from_roster(raw_roster)
        self.cbs_schedule_cache = None
        self.nflverse, self.nflverse_at = None, None

    def _fetch_cbs_week(self, season: int, week: int, now: datetime) -> list[dict]:
        if self.cbs_schedule_cache is not None:
            cached_season, cached_week, fetched_at, cached_games = self.cbs_schedule_cache
            if (cached_season, cached_week) == (season, week) and now - fetched_at < CBS_SCHEDULE_REFRESH:
                return [dict(g) for g in cached_games]
        games = cbs_pbp.fetch_week_games(season, week)
        self.cbs_schedule_cache = (season, week, now, [dict(g) for g in games])
        return games

    def refresh_nflverse(self, now: datetime, live_games: list[dict]) -> None:
        """Re-download nflverse play-by-play when a finished game might have landed."""
        stale = self.nflverse_at is None or now - self.nflverse_at >= NFLVERSE_REFRESH
        if self.nflverse is not None and not stale:
            return
        if self.nflverse is not None:
            have = set(self.nflverse.loc[self.nflverse["desc"] == "END GAME", "game_id"])
            if all(g["game_id"] in have for g in live_games if g["state"] == "post"):
                self.nflverse_at = now  # nothing new could be there yet
                return
        self.nflverse = worm.load_pbp(self.season)
        self.nflverse_at = now

    def run_pass(self, now: datetime) -> list[dict]:
        """Build and write the live week's worms; returns the week's NFL games."""
        games = games_for_week(self.supabase, self.league_id, None)
        if not games:
            print("No live fantasy week.")
            return []
        season, week = games[0]["season"], games[0]["week"]
        self.load_season(season)
        # Once per season (retried each pass until it lands).
        live_feed.write_safely(self.feed.write_players, self.roster, self.gsis_of_espn, season)

        if self.feed_name == "cbs":
            live_games = self._fetch_cbs_week(season, week, now)
            self.refresh_nflverse(now, live_games)
            nflverse_week = self.nflverse[self.nflverse["week"] == week]
            ended = set(nflverse_week.loc[nflverse_week["desc"] == "END GAME", "game_id"])
            live_plays: dict[str, Any] = {}
            for g in live_games:
                if g["game_id"] in ended:
                    g["state"] = "post"
                    continue
                near = bool(g.get("kickoff")) and _parse_time(g["kickoff"]) <= now + CBS_POLL_LEAD
                if g["state"] != "pre" or near:
                    bundle = cbs_pbp.fetch_game_bundle(g["event"], g.get("abbrev"))
                    g["state"] = cbs_pbp.bundle_state(bundle, fallback=g["state"])
                    if g["state"] != "pre":
                        live_plays[g["event"]] = bundle
            if self.cbs_schedule_cache is not None and self.cbs_schedule_cache[:2] == (season, week):
                _, _, fetched_at, _ = self.cbs_schedule_cache
                self.cbs_schedule_cache = (season, week, fetched_at, [dict(g) for g in live_games])
        else:
            feed = rts_pbp if self.feed_name == "rts" else espn_pbp
            live_games = feed.fetch_week_games(season, week)
            self.refresh_nflverse(now, live_games)
            nflverse_week = self.nflverse[self.nflverse["week"] == week]
            ended = set(nflverse_week.loc[nflverse_week["desc"] == "END GAME", "game_id"])
            live_plays = {}
            for g in live_games:
                if g["state"] == "pre" or g["game_id"] in ended:
                    continue
                plays = self.final_plays.get(g["event"]) or feed.fetch_plays(g["event"])
                if g["state"] == "post":
                    self.final_plays[g["event"]] = plays
                live_plays[g["event"]] = plays

        frame, sources, scheduled = week_frame(
            week,
            live_games,
            nflverse_week,
            live_plays,
            self.gsis_of_espn,
            live_source=self.source,
            cbs_index=self.cbs_index,
        )
        # The league-agnostic feed other apps score their own way (migration 066).
        live_feed.write_safely(self.feed.write_week, frame, live_games, season, week, sources, now.isoformat())

        starters = worm.week_starters(self.supabase, self.league_id, season, week)
        projections = worm.week_projections(self.supabase, season, week)
        index = worm.gsis_index(self.roster)
        gsis_of = {r["ottoneu_id"]: g for r in starters if (g := worm.match_gsis(r, index))}
        weekly_team = dict(self.roster.loc[self.roster["week"] == week, ["gsis_id", "team"]]
                           .itertuples(index=False))
        built = worm.week_game_rows(games, starters, projections, gsis_of, frame, weekly_team,
                                    self.league_id, sources=sources, scheduled=scheduled, adjust=False)

        feeds = {s: sum(1 for v in sources.values() if v == s) for s in ("nflverse", self.source)}
        print(f"{now:%H:%M:%S} week {week}: {feeds['nflverse']} NFL games from nflverse, "
              f"{feeds[self.source]} from {FEED_LABEL[self.feed_name]}, "
              f"{len(live_games) - len(sources)} not started")
        changed = []
        for game in games:
            rows = built[game["game_id"]]
            if not rows:
                continue
            digest = fingerprint(rows)
            if self.written.get(game["game_id"]) == digest:
                continue
            last = rows[-1]
            win = f", home win {last['home_win_prob']:.0%}" if last["home_win_prob"] is not None else ""
            print(f"  game {game['game_id']}: {len(rows)} rows, "
                  f"{last['home_points']:.2f}–{last['away_points']:.2f}{win}")
            if not self.dry_run:
                worm.replace_game(self.supabase, self.league_id, game["game_id"], rows)
            self.written[game["game_id"]] = digest
            changed.append(game["game_id"])
        if changed and not self.dry_run:
            revalidate(changed)
        return live_games


# --- Main --------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Keep the live week's score worms current.")
    parser.add_argument("--league-id", type=int, default=LEAGUE_ID)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="One pass, then exit.")
    mode.add_argument("--loop", action="store_true", help="Pass every --interval seconds while games are on.")
    parser.add_argument("--feed", choices=LIVE_FEEDS, default="rts",
                        help="Live play-by-play provider for games nflverse has not published yet "
                             "(default: rts, Realtime Sports API; needs REALTIME_SPORTS_API_KEY).")
    parser.add_argument("--interval", type=int, default=60, help="Seconds between passes (default 60).")
    parser.add_argument("--lineup-every", type=int, default=5,
                        help="Scrape Ottoneu's box scores every N passes (default 5).")
    parser.add_argument("--lead", type=int, default=20,
                        help="Keep looping when a game kicks off within this many minutes (default 20).")
    parser.add_argument("--max-minutes", type=int, default=340,
                        help="Stop after this long; the timer starts the next loop (default 340).")
    parser.add_argument("--dry-run", action="store_true", help="Build and print without writing.")
    parser.add_argument("--if-due", action="store_true",
                        help="Exit at once unless a kickoff is within 15 minutes or a game is on, "
                             "and no other loop is running — for a timer that fires every minute.")
    args = parser.parse_args()

    supabase = get_supabase_client()
    state = read_state(supabase)
    checked = datetime.now(timezone.utc)
    if args.if_due and not is_due(state, checked, load_kickoffs(checked)):
        if backing_off(state):
            print(f"Every pass failing since {state['failing_since']}; next try once "
                  f"{state['next_kickoff']} is within {DUE_WITHIN}.", file=sys.stderr)
            sys.exit(1)
        return
    failing_since = (state or {}).get("failing_since")
    live = LiveWorm(supabase, args.league_id, args.dry_run, feed_name=args.feed)
    started = datetime.now(timezone.utc)
    lead = timedelta(minutes=args.lead)
    passes = 0
    streaks = FailureStreaks({"pass": MAX_FAILED_PASSES, "lineup scrape": MAX_FAILED_LINEUPS})
    while True:
        now = datetime.now(timezone.utc)
        if args.loop and passes % args.lineup_every == 0 and not args.dry_run:
            try:
                scrape_week(supabase, args.league_id)
                streaks.record("lineup scrape", True)
            except Exception as exc:  # noqa: BLE001 — stale lineups beat a dead loop
                print(f"  lineup scrape failed: {exc}", file=sys.stderr)
                streaks.record("lineup scrape", False)
        try:
            espn_games = live.run_pass(now)
            streaks.record("pass", True)
        except Exception as exc:  # noqa: BLE001 — a feed blip; try again next pass
            if args.once:
                raise
            print(f"  pass failed: {exc}", file=sys.stderr)
            espn_games = None
            streaks.record("pass", False)
        passes += 1

        failing = streaks.exhausted()
        if failing:
            print(f"Every {failing} failed {streaks.counts[failing]} times in a row — giving up so "
                  "the health check alerts; the timer starts a fresh loop.", file=sys.stderr)
            if not args.dry_run:
                gave_up = datetime.now(timezone.utc)
                write_state(supabase, heartbeat_at=None,
                            next_kickoff=give_up_kickoff(gave_up).isoformat(),
                            failing_since=failing_since or gave_up.isoformat())
            sys.exit(1)

        if espn_games is not None and not args.dry_run:
            write_state(supabase, heartbeat_at=now.isoformat(),
                        next_kickoff=state_kickoff(espn_games, now).isoformat(),
                        failing_since=None)
            failing_since = None
        if args.once:
            break
        if espn_games is not None and not keep_going(espn_games, now, lead):
            print("No NFL game on or about to start — done.")
            break
        if now - started >= timedelta(minutes=args.max_minutes):
            print(f"Reached {args.max_minutes} minutes — the timer starts the next loop.")
            break
        time.sleep(max(0.0, args.interval - (datetime.now(timezone.utc) - now).total_seconds()))

    if args.dry_run:
        print("Dry run — not writing to the database.")
    elif args.loop:
        write_state(supabase, heartbeat_at=None)


if __name__ == "__main__":
    main()
