"""Tests for the live score worm (scripts/live_score_worm.py) and the parts of
scripts/rebuild_score_worm.py it relies on for games still being played.

Pure functions only — no network, no DB.
"""

import math
from datetime import datetime, timedelta, timezone

import pandas as pd

from scripts.live_score_worm import (
    GAME_WINDOW,
    IDLE_RECHECK,
    GIVE_UP_BACKOFF,
    FailureStreaks,
    backing_off,
    fingerprint,
    give_up_kickoff,
    is_due,
    keep_going,
    next_kickoff,
    pick_sources,
    schedule_due,
    schedule_kickoffs,
    state_kickoff,
    week_frame,
)
from scripts.rebuild_score_worm import GameClock, game_clocks, week_game_rows

NOW = datetime(2026, 11, 1, 18, 30, tzinfo=timezone.utc)


def espn_game(game_id, state, kickoff="2026-11-01T18:00Z", event=None):
    _season, _week, away, home = game_id.split("_")
    return {"event": event or game_id, "game_id": game_id, "home": home, "away": away,
            "teams": {"1": home, "2": away}, "kickoff": kickoff, "state": state}


def nflverse_row(game_id, play_id, desc="", **fields):
    _season, _week, away, home = game_id.split("_")
    row = {"game_id": game_id, "play_id": float(play_id), "week": 8, "desc": desc,
           "time_of_day": "2026-10-30T02:00:00Z", "home_team": home, "away_team": away,
           "posteam": home, "qtr": 4, "quarter_seconds_remaining": 0.0, "game_seconds_remaining": 0.0}
    row.update(fields)
    return row


class TestSources:
    def test_nflverse_wins_where_it_has_the_whole_game(self):
        games = [espn_game("2026_08_CAR_GB", "post"), espn_game("2026_08_BAL_BUF", "in"),
                 espn_game("2026_08_KC_DEN", "pre"), espn_game("2026_08_NE_MIA", "post")]
        assert pick_sources(games, {"2026_08_CAR_GB"}) == {
            "2026_08_CAR_GB": "nflverse", "2026_08_BAL_BUF": "espn", "2026_08_NE_MIA": "espn",
        }
        assert pick_sources(games, {"2026_08_CAR_GB"}, live_source="cbs") == {
            "2026_08_CAR_GB": "nflverse", "2026_08_BAL_BUF": "cbs", "2026_08_NE_MIA": "cbs",
        }

    def test_week_frame_mixes_feeds_and_lists_games_to_come(self):
        nflverse = pd.DataFrame([nflverse_row("2026_08_CAR_GB", 1),
                                 nflverse_row("2026_08_CAR_GB", 2, desc="END GAME")])
        games = [espn_game("2026_08_CAR_GB", "post"), espn_game("2026_08_BAL_BUF", "in", event="77"),
                 espn_game("2026_08_KC_DEN", "pre")]
        plays = {"77": [{"type": {"text": "Rush"}, "text": "J.Cook up the middle for 4 yards.",
                         "sequenceNumber": "50", "period": {"number": 1}, "clock": {"value": 800.0},
                         "wallclock": "2026-11-01T18:10:00Z",
                         "teamParticipants": [{"id": "1", "type": "offense"}],
                         "participants": [], "start": {}}]}
        frame, sources, scheduled = week_frame(8, games, nflverse, plays, {})
        assert sorted(frame["game_id"].unique()) == ["2026_08_BAL_BUF", "2026_08_CAR_GB"]
        assert sources == {"2026_08_CAR_GB": "nflverse", "2026_08_BAL_BUF": "espn"}
        assert scheduled == [("2026_08_KC_DEN", "DEN", "KC")]

    def test_week_frame_cbs_uses_bundle_and_sets_cbs_source(self):
        from scripts.cbs_pbp import CbsRosterIndex

        nflverse = pd.DataFrame([nflverse_row("2026_08_CAR_GB", 1),
                                 nflverse_row("2026_08_CAR_GB", 2, desc="END GAME")])
        games = [
            {**espn_game("2026_08_CAR_GB", "post"), "espn_event": None},
            {**espn_game("2026_08_BAL_BUF", "in", event="50029353"), "espn_event": None},
            {**espn_game("2026_08_KC_DEN", "pre"), "espn_event": None},
        ]
        index = CbsRosterIndex.from_roster(pd.DataFrame([
            {"gsis_id": "00-JC", "full_name": "James Cook", "first_name": "James", "last_name": "Cook",
             "football_name": "James", "position": "RB", "team": "BUF", "jersey_number": 4},
        ]))
        bundles = {
            "50029353": {
                "gameId": 50029353,
                "gameStatus": "I",
                "homeTeam": {"teamId": 1, "abbrev": "BUF"},
                "awayTeam": {"teamId": 2, "abbrev": "BAL"},
                "scoring": {
                    "scoreboard": {"game_status": {"status": "INPROGRESS"}},
                    "playerStats": [{"id": "1", "abbr": "BUF", "player": [
                        {"id": "2975698", "first_name": "James", "last_name": "Cook", "position": "RB", "jersey": "4"},
                    ]}],
                    "plays": [{
                        "id": "63", "quarter": "1", "time_remaining": "14:54",
                        "real_clock": "2026-11-01T18:10:00Z", "team_in_possession": "1",
                        "score_type": None, "description": "J.Cook rush for 4 yds.",
                        "subplays": {"subplay": [{"type": "Rush", "order": "1", "rush": {
                            "rusher": "2975698", "yards_on_play": "4", "team_in_possession": "1",
                        }}]},
                    }],
                },
            }
        }
        frame, sources, scheduled = week_frame(8, games, nflverse, bundles, {}, live_source="cbs", cbs_index=index)
        assert sorted(frame["game_id"].unique()) == ["2026_08_BAL_BUF", "2026_08_CAR_GB"]
        assert sources == {"2026_08_CAR_GB": "nflverse", "2026_08_BAL_BUF": "cbs"}
        assert scheduled == [("2026_08_KC_DEN", "DEN", "KC")]

    def test_game_kicked_off_without_plays_still_gets_a_clock(self):
        # At kickoff ESPN flips a game to "in" a minute or two before its feed
        # has a play. Its starters must keep their projection, or every row's
        # win probability shifts until the first play lands.
        nflverse = pd.DataFrame([nflverse_row("2026_08_CAR_GB", 1),
                                 nflverse_row("2026_08_CAR_GB", 2, desc="END GAME")])
        games = [espn_game("2026_08_CAR_GB", "post"), espn_game("2026_08_BAL_BUF", "in", event="77"),
                 espn_game("2026_08_KC_DEN", "in", event="78")]
        untimed = {"type": {"text": "Coin Toss"}, "text": "Toss won by KC.", "sequenceNumber": "1",
                   "period": {"number": 1}, "clock": {}, "wallclock": None,
                   "teamParticipants": [], "participants": [], "start": {}}
        frame, sources, scheduled = week_frame(8, games, nflverse, {"77": [], "78": [untimed]}, {})
        assert sources == {"2026_08_CAR_GB": "nflverse", "2026_08_BAL_BUF": "espn",
                           "2026_08_KC_DEN": "espn"}
        assert scheduled == [("2026_08_BAL_BUF", "BUF", "BAL"), ("2026_08_KC_DEN", "DEN", "KC")]


class TestLooping:
    def test_keeps_going_while_a_game_is_on(self):
        assert keep_going([espn_game("2026_08_BAL_BUF", "in")], NOW, timedelta(minutes=20))

    def test_keeps_going_when_a_kickoff_is_near(self):
        soon = [espn_game("2026_08_KC_DEN", "pre", kickoff="2026-11-01T18:45Z")]
        later = [espn_game("2026_08_KC_DEN", "pre", kickoff="2026-11-01T21:25Z")]
        assert keep_going(soon, NOW, timedelta(minutes=20))
        assert not keep_going(later, NOW, timedelta(minutes=20))

    def test_next_kickoff_ignores_games_already_started(self):
        games = [espn_game("2026_08_BAL_BUF", "in"),
                 espn_game("2026_08_KC_DEN", "pre", kickoff="2026-11-01T21:25Z"),
                 espn_game("2026_08_PHI_WAS", "pre", kickoff="2026-11-02T01:20Z")]
        assert next_kickoff(games, NOW) == datetime(2026, 11, 1, 21, 25, tzinfo=timezone.utc)
        assert next_kickoff([espn_game("2026_08_CAR_GB", "post")], NOW) is None

    def test_state_kickoff_is_now_while_a_game_is_on(self):
        # So pg_cron restarts a loop that dies mid-game, not at the next kickoff.
        games = [espn_game("2026_08_BAL_BUF", "in"),
                 espn_game("2026_08_KC_DEN", "pre", kickoff="2026-11-01T21:25Z")]
        assert state_kickoff(games, NOW) == NOW

    def test_state_kickoff_otherwise_is_the_next_kickoff_or_a_day_out(self):
        later = [espn_game("2026_08_CAR_GB", "post"),
                 espn_game("2026_08_KC_DEN", "pre", kickoff="2026-11-01T21:25Z")]
        assert state_kickoff(later, NOW) == datetime(2026, 11, 1, 21, 25, tzinfo=timezone.utc)
        assert state_kickoff([espn_game("2026_08_CAR_GB", "post")], NOW) == NOW + IDLE_RECHECK

    def test_fingerprint_changes_with_the_rows(self):
        assert fingerprint([{"a": 1}]) == fingerprint([{"a": 1}])
        assert fingerprint([{"a": 1}]) != fingerprint([{"a": 2}])


def state(minutes_ago_heartbeat=None, minutes_ago_dispatch=None, kickoff_in=None):
    """A live_worm_state row as Supabase returns it, times relative to NOW."""
    def at(delta):
        return None if delta is None else (NOW + timedelta(minutes=delta)).isoformat()
    return {"id": 1,
            "heartbeat_at": at(None if minutes_ago_heartbeat is None else -minutes_ago_heartbeat),
            "dispatched_at": at(None if minutes_ago_dispatch is None else -minutes_ago_dispatch),
            "next_kickoff": at(kickoff_in)}


class TestFailureStreaks:
    """A loop that keeps failing must exit non-zero so the health check alerts."""

    def test_exhausted_only_after_limit_failures_in_a_row(self):
        s = FailureStreaks({"pass": 3, "lineup scrape": 2})
        for _ in range(2):
            s.record("pass", False)
        assert s.exhausted() is None
        s.record("pass", False)
        assert s.exhausted() == "pass"

    def test_a_success_resets_that_step_only(self):
        s = FailureStreaks({"pass": 2, "lineup scrape": 2})
        s.record("pass", False)
        s.record("lineup scrape", False)
        s.record("pass", True)
        s.record("pass", False)
        assert s.exhausted() is None
        s.record("lineup scrape", False)
        assert s.exhausted() == "lineup scrape"


class TestIfDue:
    """`--if-due` must make pg_cron's start decision (migration 059), so the
    droplet timer and the GitHub fallback never run two loops at once."""

    def test_due_when_a_kickoff_is_within_15_minutes_or_past(self):
        assert is_due(state(kickoff_in=14), NOW)
        assert is_due(state(kickoff_in=-30), NOW)  # a game on: the loop writes now
        assert not is_due(state(kickoff_in=16), NOW)

    def test_not_due_while_another_loop_has_a_fresh_heartbeat(self):
        assert not is_due(state(minutes_ago_heartbeat=1, kickoff_in=0), NOW)
        assert is_due(state(minutes_ago_heartbeat=4, kickoff_in=0), NOW)  # that loop died

    def test_not_due_while_a_github_dispatch_is_starting(self):
        assert not is_due(state(minutes_ago_dispatch=5, kickoff_in=0), NOW)
        assert is_due(state(minutes_ago_dispatch=11, kickoff_in=0), NOW)

    def test_due_with_no_state_or_no_kickoff_known(self):
        assert is_due(None, NOW)
        assert is_due(state(), NOW)

    def test_a_loop_that_gave_up_is_not_due_again_until_the_backoff_passes(self):
        # A loop whose last good pass was mid-game must not be restarted every
        # minute while the feed stays down.
        row = {"heartbeat_at": None, "dispatched_at": None,
               "next_kickoff": give_up_kickoff(NOW).isoformat()}
        assert not is_due(row, NOW)
        assert not is_due(row, NOW + GIVE_UP_BACKOFF - timedelta(minutes=1))
        assert is_due(row, NOW + GIVE_UP_BACKOFF)

    def test_backing_off_only_while_a_give_up_is_unresolved(self):
        # An idle run must not read as a recovery while the feed is still failing.
        assert backing_off({**state(kickoff_in=40), "failing_since": NOW.isoformat()})
        assert not backing_off({**state(kickoff_in=40), "failing_since": None})
        assert not backing_off(state(kickoff_in=40))
        assert not backing_off(None)

    def test_reads_supabase_timestamp_format(self):
        row = {"heartbeat_at": None, "dispatched_at": "2026-11-01 17:00:00.1+00",
               "next_kickoff": "2026-11-01T18:40:00.349816+00:00"}
        assert is_due(row, NOW)


class TestScheduleKickoffs:
    """`--if-due` reads kickoffs from nflverse's schedule, so the droplet can
    tell a game is near without asking ESPN (which refused it, Dec 2026)."""

    GAMES = pd.DataFrame([
        # gametime is Eastern: 13:00 EST is 18:00 UTC.
        {"game_type": "REG", "gameday": "2026-11-01", "gametime": "13:00"},
        {"game_type": "REG", "gameday": "2026-11-01", "gametime": "20:20"},
        {"game_type": "REG", "gameday": "2026-07-01", "gametime": "13:00"},  # EDT: 17:00 UTC
        {"game_type": "PRE", "gameday": "2026-08-01", "gametime": "19:00"},
        {"game_type": "REG", "gameday": None, "gametime": None},  # not yet scheduled
    ])

    def test_parses_eastern_kickoffs_to_utc_regular_season_only(self):
        assert schedule_kickoffs(self.GAMES) == [
            datetime(2026, 7, 1, 17, 0, tzinfo=timezone.utc),
            datetime(2026, 11, 1, 18, 0, tzinfo=timezone.utc),
            datetime(2026, 11, 2, 1, 20, tzinfo=timezone.utc),
        ]

    def test_due_from_15_minutes_before_kickoff_until_the_game_window_ends(self):
        kickoff = datetime(2026, 11, 1, 18, 0, tzinfo=timezone.utc)
        assert not schedule_due([kickoff], kickoff - timedelta(minutes=16))
        assert schedule_due([kickoff], kickoff - timedelta(minutes=15))
        assert schedule_due([kickoff], kickoff + GAME_WINDOW - timedelta(minutes=1))
        assert not schedule_due([kickoff], kickoff + GAME_WINDOW)

    def test_schedule_decides_when_known(self):
        on = [NOW - timedelta(minutes=30)]
        far = [NOW + timedelta(days=3)]
        assert is_due(None, NOW, on)
        assert not is_due(None, NOW, far)
        # A stale stored kickoff no longer starts a loop the schedule has no game for.
        assert not is_due(state(kickoff_in=-600), NOW, far)
        assert not is_due(state(kickoff_in=None), NOW, far)

    def test_a_future_stored_kickoff_holds_the_start_back(self):
        on = [NOW - timedelta(minutes=30)]
        # The give-up backoff, or a loop that saw the day's games end.
        assert not is_due(state(kickoff_in=40), NOW, on)
        assert is_due(state(kickoff_in=10), NOW, on)
        assert is_due(state(kickoff_in=-1), NOW, on)

    def test_another_loop_running_still_wins(self):
        on = [NOW - timedelta(minutes=30)]
        assert not is_due(state(minutes_ago_heartbeat=1, kickoff_in=0), NOW, on)
        assert not is_due(state(minutes_ago_dispatch=5, kickoff_in=0), NOW, on)


class TestGamesInProgress:
    def test_unfinished_clock_stops_at_the_latest_play(self):
        t = pd.Timestamp("2026-11-01T18:00:00Z")
        clock = GameClock([t, t + pd.Timedelta(minutes=30)], [0.0, 900.0], finished=False)
        assert clock.at(t + pd.Timedelta(hours=2)) == 900.0
        assert clock.length == 3600
        assert GameClock([], [], finished=False).at(t) == 0.0

    def test_game_without_end_game_row_is_unfinished(self):
        frame = pd.DataFrame([nflverse_row("2026_08_CAR_GB", 1, qtr=1, game_seconds_remaining=3000.0),
                              nflverse_row("2026_08_BAL_BUF", 1, desc="END GAME")])
        clocks = game_clocks(frame)
        assert not clocks["2026_08_CAR_GB"].finished
        assert clocks["2026_08_BAL_BUF"].finished

    def test_games_to_come_count_in_progress_and_projection(self):
        frame = pd.DataFrame([nflverse_row(
            "2026_08_CAR_GB", 1, qtr=3, game_seconds_remaining=1800.0, time_of_day="2026-11-01T18:00:00Z",
            rusher_player_id="G1", rushing_yards=60.0, passer_player_id=math.nan,
        )])
        game = {"game_id": 7, "season": 2026, "week": 8}
        starters = [
            {"game_id": 7, "side": "home", "ottoneu_id": 1, "player_id": "p1", "player_name": "Home Back",
             "nfl_team": "GB", "points": 6.0, "game_state": "in_progress"},
            {"game_id": 7, "side": "away", "ottoneu_id": 2, "player_id": "p2", "player_name": "Away Back",
             "nfl_team": "DEN", "points": None, "game_state": "scheduled"},
        ]
        built = week_game_rows([game], starters, {"p1": 10.0, "p2": 12.0}, {1: "G1"}, frame, {}, 309,
                               sources={"2026_08_CAR_GB": "espn"},
                               scheduled=[("2026_08_KC_DEN", "DEN", "KC")], adjust=False)
        kickoff, score = built[7]
        assert score["home_points"] == 6.0 and score["source"] == "espn"
        # Home is halfway through its game; away's starts later and brings all 12 projected points.
        assert score["home_progress"] == 0.5 and score["away_progress"] == 0.0
        assert score["away_proj_remaining"] == 12.0
        assert kickoff["source"] is None


class TestLiveWormCbs:
    """End-to-end mocked passes of LiveWorm using feed_name='cbs'."""

    def test_caches_scoreboard_promotes_state_and_skips_nflverse_finished_games(self, monkeypatch):
        import io
        from scripts import cbs_pbp, live_score_worm as lsw, rebuild_score_worm as worm

        roster = pd.DataFrame([
            {"gsis_id": "00-JC", "full_name": "James Cook", "first_name": "James", "last_name": "Cook",
             "football_name": "James", "position": "RB", "team": "BUF", "jersey_number": 4,
             "espn_id": 4379399.0, "week": 8},
        ])
        buf = io.BytesIO()
        roster.to_parquet(buf, index=False)
        roster_bytes = buf.getvalue()

        monkeypatch.setattr(worm, "_download", lambda _url: roster_bytes)
        monkeypatch.setattr(worm, "load_pbp", lambda _season: pd.DataFrame([
            nflverse_row("2026_08_CAR_GB", 1),
            nflverse_row("2026_08_CAR_GB", 2, desc="END GAME"),
        ]))
        monkeypatch.setattr(lsw, "games_for_week", lambda *_a: [{"game_id": 7, "season": 2026, "week": 8}])
        monkeypatch.setattr(worm, "week_starters", lambda *_a: [
            {"game_id": 7, "side": "home", "ottoneu_id": 1, "player_id": "p1",
             "player_name": "James Cook", "nfl_team": "BUF", "position": "RB",
             "points": 0.0, "game_state": "in_progress"},
        ])
        monkeypatch.setattr(worm, "week_projections", lambda *_a: {"p1": 14.0})

        scoreboard_calls = 0
        bundle_calls = []
        pass_bundles = [
            {
                "gameId": 50029353, "gameStatus": "I",
                "homeTeam": {"teamId": 1, "abbrev": "BUF"}, "awayTeam": {"teamId": 2, "abbrev": "BAL"},
                "scoring": {
                    "scoreboard": {"game_status": {"status": "INPROGRESS"}},
                    "playerStats": [{"id": "1", "abbr": "BUF", "player": [
                        {"id": "2975698", "first_name": "James", "last_name": "Cook", "position": "RB", "jersey": "4"},
                    ]}],
                    "plays": [{
                        "id": "63", "quarter": "1", "time_remaining": "14:54",
                        "real_clock": "2026-11-01T18:10:00Z", "team_in_possession": "1",
                        "score_type": None, "description": "J.Cook rush for 10 yds.",
                        "subplays": {"subplay": [{"type": "Rush", "order": "1", "rush": {
                            "rusher": "2975698", "yards_on_play": "10", "team_in_possession": "1",
                        }}]},
                    }],
                },
            },
            {
                "gameId": 50029353, "gameStatus": "F",
                "homeTeam": {"teamId": 1, "abbrev": "BUF"}, "awayTeam": {"teamId": 2, "abbrev": "BAL"},
                "scoring": {
                    "scoreboard": {"game_status": {"status": "FINAL"}},
                    "playerStats": [{"id": "1", "abbr": "BUF", "player": [
                        {"id": "2975698", "first_name": "James", "last_name": "Cook", "position": "RB", "jersey": "4"},
                    ]}],
                    "plays": [{
                        "id": "63", "quarter": "1", "time_remaining": "14:54",
                        "real_clock": "2026-11-01T18:10:00Z", "team_in_possession": "1",
                        "score_type": None, "description": "J.Cook rush for 10 yds.",
                        "subplays": {"subplay": [{"type": "Rush", "order": "1", "rush": {
                            "rusher": "2975698", "yards_on_play": "10", "team_in_possession": "1",
                        }}]},
                    }],
                },
            },
        ]

        def fake_fetch_week_games(_season, _week):
            nonlocal scoreboard_calls
            scoreboard_calls += 1
            return [
                {"event": "50029300", "espn_event": None, "abbrev": "NFL_20261029_CAR@GB",
                 "game_id": "2026_08_CAR_GB", "home": "GB", "away": "CAR", "teams": {"3": "GB", "4": "CAR"},
                 "kickoff": "2026-10-30T00:15:00Z", "state": "post"},
                {"event": "50029353", "espn_event": None, "abbrev": "NFL_20261101_BAL@BUF",
                 "game_id": "2026_08_BAL_BUF", "home": "BUF", "away": "BAL", "teams": {"1": "BUF", "2": "BAL"},
                 "kickoff": "2026-11-01T18:00:00Z", "state": "pre"},
            ]

        def fake_fetch_bundle(event, abbrev=None):
            bundle_calls.append(event)
            return pass_bundles[len(bundle_calls) - 1]

        monkeypatch.setattr(cbs_pbp, "fetch_week_games", fake_fetch_week_games)
        monkeypatch.setattr(cbs_pbp, "fetch_game_bundle", fake_fetch_bundle)

        written_worm = []
        written_feed_games = []
        monkeypatch.setattr(worm, "replace_game", lambda _sb, _lid, gid, rows: written_worm.append((gid, rows)))

        lw = lsw.LiveWorm(None, 309, dry_run=False, feed_name="cbs")
        monkeypatch.setattr(lw.feed, "write_players", lambda *_a: None)

        def capture_write_week(frame, live_games, _s, _w, sources, now_iso):
            from scripts.live_feed import game_rows
            written_feed_games.append(game_rows(live_games, 2026, 8, sources, {}, set(), now_iso))

        monkeypatch.setattr(lw.feed, "write_week", capture_write_week)

        # Pass 1: near kickoff -> promotes BAL@BUF from 'pre' to 'in', skips CAR@GB (nflverse ended)
        games1 = lw.run_pass(NOW - timedelta(minutes=28))  # 18:02 UTC (2 min after kickoff)
        assert scoreboard_calls == 1
        assert bundle_calls == ["50029353"]
        assert {g["game_id"]: g["state"] for g in games1} == {"2026_08_CAR_GB": "post", "2026_08_BAL_BUF": "in"}
        assert any(r["source"] == "cbs" and r["home_points"] == 1.0 for r in written_worm[0][1])
        feed_buf = next(r for r in written_feed_games[0] if r["game_id"] == "2026_08_BAL_BUF")
        assert feed_buf["espn_event"] is None and feed_buf["source"] == "cbs"

        # Pass 2 (within CBS_SCHEDULE_REFRESH): reuses cached scoreboard, promotes BAL@BUF -> 'post'
        games2 = lw.run_pass(NOW - timedelta(minutes=27))
        assert scoreboard_calls == 1
        assert bundle_calls == ["50029353", "50029353"]
        assert next(g for g in games2 if g["game_id"] == "2026_08_BAL_BUF")["state"] == "post"
        assert lw.cbs_schedule_cache is not None
        assert next(g for g in lw.cbs_schedule_cache[3] if g["game_id"] == "2026_08_BAL_BUF")["state"] == "post"

