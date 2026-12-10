"""Tests for CBS Sports play-by-play → nflverse-shaped rows (scripts/cbs_pbp.py).

Pure functions over captured/hand-built CBS NAPI and Flight payloads — no network.
"""

import json
import pandas as pd
import pytest

from scripts.cbs_pbp import (
    CbsRosterIndex,
    bundle_state,
    cbs_rows,
    cbs_week_params,
    map_game_players,
    parse_scoreboard_html,
)
from scripts.live_feed import OTTONEU_SLEEPER_SCORING, play_stats, score_stats
from scripts.rebuild_score_worm import play_points


ROSTER_DF = pd.DataFrame(
    [
        {"gsis_id": "00-QB", "full_name": "Dak Prescott", "first_name": "Dak", "last_name": "Prescott", "football_name": "Dak", "position": "QB", "team": "DAL", "jersey_number": 4},
        {"gsis_id": "00-WR", "full_name": "George Pickens", "first_name": "George", "last_name": "Pickens", "football_name": "George", "position": "WR", "team": "DAL", "jersey_number": 3},
        {"gsis_id": "00-RB", "full_name": "Javonte Williams", "first_name": "Javonte", "last_name": "Williams", "football_name": "Javonte", "position": "RB", "team": "DAL", "jersey_number": 33},
        {"gsis_id": "00-K", "full_name": "Brandon Aubrey", "first_name": "Brandon", "last_name": "Aubrey", "football_name": "Brandon", "position": "K", "team": "DAL", "jersey_number": 17},
        {"gsis_id": "00-AJ", "full_name": "Aaron Jones", "first_name": "Aaron", "last_name": "Jones", "football_name": "Aaron", "position": "RB", "team": "MIN", "jersey_number": 33},
        {"gsis_id": "00-GD", "full_name": "Gregory Desrosiers", "first_name": "Gregory", "last_name": "Desrosiers", "football_name": "Gregory", "position": "RB", "team": "NYG", "jersey_number": 30},
        {"gsis_id": "00-DEF", "full_name": "T.J. Watt", "first_name": "T.J.", "last_name": "Watt", "football_name": "T.J.", "position": "LB", "team": "PIT", "jersey_number": 90},
        {"gsis_id": "00-TE", "full_name": "Trey McBride", "first_name": "Trey", "last_name": "McBride", "football_name": "Trey", "position": "TE", "team": "ARI", "jersey_number": 85},
        {"gsis_id": "00-OPP", "full_name": "Smael Mondon", "first_name": "Smael", "last_name": "Mondon", "football_name": "Smael", "position": "LB", "team": "PHI", "jersey_number": 42},
        {"gsis_id": "00-RET", "full_name": "Dalton Schultz", "first_name": "Dalton", "last_name": "Schultz", "football_name": "Dalton", "position": "TE", "team": "HOU", "jersey_number": 86},
        {"gsis_id": "00-LAT", "full_name": "David Montgomery", "first_name": "David", "last_name": "Montgomery", "football_name": "David", "position": "RB", "team": "HOU", "jersey_number": 32},
    ]
)

INDEX = CbsRosterIndex.from_roster(ROSTER_DF)

GAME = {
    "event": "50029353",
    "espn_event": None,
    "game_id": "2026_13_DAL_PHI",
    "home": "PHI",
    "away": "DAL",
    "teams": {"411": "DAL", "425": "PHI", "419": "MIN", "404": "ARI", "247415": "HOU"},
    "state": "in",
}


def make_bundle(plays, player_stats=None, game_status="I", sb_status="INPROGRESS"):
    return {
        "gameId": 50029353,
        "gameStatus": game_status,
        "homeTeam": {"teamId": 425, "abbrev": "PHI"},
        "awayTeam": {"teamId": 411, "abbrev": "DAL"},
        "scoring": {
            "scoreboard": {"game_status": {"status": sb_status}},
            "playerStats": player_stats
            or [
                {
                    "id": "411",
                    "abbr": "DAL",
                    "player": [
                        {"id": "1824864", "first_name": "Dak", "last_name": "Prescott", "position": "QB", "jersey": "4"},
                        {"id": "3123212", "first_name": "George", "last_name": "Pickens", "position": "WR", "jersey": "3"},
                        {"id": "2961719", "first_name": "Javonte", "last_name": "Williams", "position": "RB", "jersey": "33"},
                        {"id": "2815718", "first_name": "Brandon", "last_name": "Aubrey", "position": "K", "jersey": "17"},
                    ],
                },
                {
                    "id": "425",
                    "abbr": "PHI",
                    "player": [
                        {"id": "26696015", "first_name": "Smael", "last_name": "Mondon", "position": "LB", "jersey": "42"},
                    ],
                },
            ],
            "plays": plays,
        },
    }


def make_play(play_id, subplays, *, desc="", quarter="1", clock="10:00", team="411", score_type=None):
    return {
        "id": str(play_id),
        "quarter": str(quarter),
        "time_remaining": clock,
        "real_clock": "2026-12-06T18:10:00Z",
        "team_in_possession": str(team),
        "score_type": score_type,
        "score_on_play": "Yes" if score_type else "No",
        "description": desc,
        "subplays": {"subplay": subplays},
    }


def points_for(plays, **kwargs):
    total: dict[str, float] = {}
    bundle = make_bundle(plays, **kwargs)
    for row in cbs_rows(bundle, GAME, 13, INDEX):
        for pid, pts in play_points(row).items():
            total[pid] = round(total.get(pid, 0.0) + pts, 2)
    return total


class TestScoreboardAndStatus:
    def test_week_params_map_regular_and_postseason_skipping_pro_bowl(self):
        assert cbs_week_params(1) == ("regular", 1)
        assert cbs_week_params(18) == ("regular", 18)
        assert cbs_week_params(19) == ("post", 19)
        assert cbs_week_params(21) == ("post", 21)
        assert cbs_week_params(22) == ("post", 23)

    def test_parse_scoreboard_html_normalizes_teams_and_states(self):
        flight_line = '132:["$","$L1bd",null,' + json.dumps({
            "games": [
                {
                    "id": "50029356",
                    "abbrev": "NFL_20261210_LAR@JAC",
                    "scheduledTime": "2026-12-11T01:15:00.000Z",
                    "status": {"kind": "scheduled"},
                    "away": {"id": "427", "abbrev": "LAR"},
                    "home": {"id": "416", "abbrev": "JAC"},
                },
                {
                    "id": "50029357",
                    "abbrev": "NFL_20261213_WSH@PHI",
                    "scheduledTime": "2026-12-13T18:00:00.000Z",
                    "status": {"kind": "inprogress"},
                    "away": {"id": "433", "abbrev": "WSH"},
                    "home": {"id": "425", "abbrev": "PHI"},
                },
                {
                    "id": "50029358",
                    "abbrev": "NFL_20261213_DAL@NYG",
                    "scheduledTime": "2026-12-13T18:00:00.000Z",
                    "status": {"kind": "final"},
                    "away": {"id": "411", "abbrev": "DAL"},
                    "home": {"id": "422", "abbrev": "NYG"},
                },
            ]
        }) + "]"
        html = f"<html><script>self.__next_f.push([1,{json.dumps(flight_line)}])</script></html>"
        games = parse_scoreboard_html(html, 2026, 14)
        assert [(g["game_id"], g["state"], g["espn_event"]) for g in games] == [
            ("2026_14_LA_JAX", "pre", None),
            ("2026_14_WAS_PHI", "in", None),
            ("2026_14_DAL_NYG", "post", None),
        ]
        assert games[0]["teams"] == {"416": "JAX", "427": "LA"}

    @pytest.mark.parametrize("status,sb_status,plays,expected", [
        ("S", "SCHEDULED", [], "pre"),
        ("S", "", [{"id": "1"}], "in"),
        ("P", "HALFTIME", [], "in"),
        ("I", "DELAYED", [], "in"),
        ("F", "FINAL", [], "post"),
        ("", "FINAL", [], "post"),
    ])
    def test_bundle_state(self, status, sb_status, plays, expected):
        bundle = make_bundle(plays, game_status=status, sb_status=sb_status)
        assert bundle_state(bundle) == expected


class TestPlayerMatching:
    def test_nickname_and_suffix_match_by_initial_or_jersey(self):
        bundle = make_bundle([], player_stats=[{
            "id": "422",
            "abbr": "NYG",
            "player": [
                {"id": "26697079", "first_name": "Greg", "last_name": "Desrosiers Jr.", "position": "RB", "jersey": "76"},
            ],
        }])
        gsis_of_cbs, team_of_cbs = map_game_players(bundle, INDEX)
        assert gsis_of_cbs == {"26697079": "00-GD"}
        assert team_of_cbs == {"26697079": "422"}

    def test_unlisted_colliding_cbs_id_falls_back_to_description_initial(self):
        # CBS tagged Aaron Jones's touches on MIN with colliding id 3121620 absent from playerStats.
        min_game = {**GAME, "home": "MIN", "away": "CAR", "game_id": "2026_13_CAR_MIN"}
        play = make_play(
            20,
            [{"type": "CompletePass", "order": "1", "complete_pass": {
                "passer": "1824864", "receiver": "3121620", "yards_on_play": "23", "team_in_possession": "419",
            }}],
            desc="K.Cousins pass short middle to A.Jones for 23 yards - TOUCHDOWN.",
            team="419",
            score_type="Touchdown",
        )
        [row] = cbs_rows(make_bundle([play], player_stats=[{"id": "419", "abbr": "MIN", "player": []}]), min_game, 13, INDEX)
        assert row["receiver_player_id"] == "00-AJ"
        assert row["td_player_id"] == "00-AJ"
        assert row["pass_touchdown"] == 1


class TestPlayConversion:
    def test_passing_td_and_pat(self):
        td = make_play(
            10,
            [{"type": "CompletePass", "order": "1", "complete_pass": {
                "passer": "1824864", "receiver": "3123212", "yards_on_play": "16", "team_in_possession": "411",
            }}],
            desc="D.Prescott pass short right to G.Pickens for 16 yards TOUCHDOWN.",
            score_type="Touchdown",
        )
        pat = make_play(
            11,
            [{"type": "PointAfterTouchdown", "order": "1", "point_after_touchdown": {
                "kicker": "2815718", "team_in_possession": "411",
            }}],
            desc="B.Aubrey extra point is GOOD.",
            score_type="PointAfterTouchdown",
        )
        assert points_for([td, pat]) == {"00-QB": 4.64, "00-WR": 8.1, "00-K": 1.0}

    def test_rushing_td_and_fumble_return_td_do_not_credit_pass_td(self):
        rush_td = make_play(
            20,
            [{"type": "Rush", "order": "1", "rush": {
                "rusher": "2961719", "yards_on_play": "4", "team_in_possession": "411",
            }}],
            desc="J.Williams right tackle for 4 yards TOUCHDOWN.",
            score_type="Touchdown",
        )
        int_td = make_play(
            21,
            [
                {"type": "Interception", "order": "1", "interception": {
                    "passer": "1824864", "intercepted_by": "26696015", "team_in_possession": "411",
                }},
                {"type": "InterceptionReturn", "order": "2", "interception_return": {
                    "returned_by": "26696015", "yards_on_play": "35", "team_in_possession": "425",
                }},
            ],
            desc="D.Prescott pass INTERCEPTED by S.Mondon for 35 yards TOUCHDOWN.",
            score_type="Touchdown",
        )
        assert points_for([rush_td, int_td]) == {"00-RB": 6.4, "00-QB": -2.0}

    def test_replay_fumble_with_zero_receiver_recovers_receiver_and_handles_oob_fumble(self):
        # Out-of-bounds fumble sets CompletePass.receiver="0" and FumbleReturn.team_in_possession="0"
        oob = make_play(
            30,
            [
                {"type": "CompletePass", "order": "1", "complete_pass": {
                    "passer": "1824864", "receiver": "0", "yards_on_play": "11", "team_in_possession": "411",
                }},
                {"type": "FumbleReturn", "order": "2", "fumble_return": {
                    "fumbled_by": "3123212", "returned_by": "0", "team_in_possession": "0",
                }},
            ],
            desc="D.Prescott pass short right to G.Pickens to PHI 45 for 11 yards. FUMBLES ball out of bounds.",
        )
        assert points_for([oob]) == {"00-QB": 0.44, "00-WR": 1.6}

        # Replay-reviewed catch + fumble lost to defense, where receiver only exists in description
        ari_game = {**GAME, "home": "ARI", "game_id": "2026_13_PHI_ARI"}
        lost = make_play(
            31,
            [
                {"type": "CompletePass", "order": "1", "complete_pass": {
                    "passer": "1824864", "receiver": "0", "yards_on_play": "21", "team_in_possession": "404",
                }},
                {"type": "FumbleReturn", "order": "2", "fumble_return": {
                    "fumbled_by": "26696015", "returned_by": "0", "team_in_possession": "0",
                }},
            ],
            desc="D.Prescott pass deep middle to T.McBride to PHI 25 for 21 yards (S.Mondon). FUMBLES.",
            team="404",
        )
        [lost_row] = cbs_rows(make_bundle([lost]), ari_game, 13, INDEX)
        assert lost_row["receiver_player_id"] == "00-TE"
        assert lost_row.get("fumble_lost") is None

        # True opponent fumble recovery loses 2 points
        true_lost = make_play(
            32,
            [
                {"type": "Rush", "order": "1", "rush": {
                    "rusher": "2961719", "yards_on_play": "5", "team_in_possession": "411",
                }},
                {"type": "FumbleReturn", "order": "2", "fumble_return": {
                    "fumbled_by": "2961719", "returned_by": "26696015", "team_in_possession": "425",
                }},
            ],
            desc="J.Williams up the middle for 5 yards. FUMBLES RECOVERED by PHI-S.Mondon.",
        )
        assert points_for([true_lost]) == {"00-RB": -1.5}

    def test_two_point_conversion_does_not_award_reception_bonus(self):
        pass_ok = make_play(
            40,
            [{"type": "CompletePass", "order": "1", "complete_pass": {
                "passer": "1824864", "receiver": "3123212", "yards_on_play": "0", "team_in_possession": "411",
            }}],
            desc="TWO-POINT CONVERSION ATTEMPT. D.Prescott pass to G.Pickens is complete. ATTEMPT SUCCEEDS.",
            score_type="TwoPointConversion",
        )
        rush_ok = make_play(
            41,
            [{"type": "Rush", "order": "1", "rush": {
                "rusher": "2961719", "yards_on_play": "0", "team_in_possession": "411",
            }}],
            desc="TWO-POINT CONVERSION ATTEMPT. J.Williams rushes left end. ATTEMPT SUCCEEDS.",
            score_type="TwoPointConversion",
        )
        fail = make_play(
            42,
            [{"type": "IncompletePass", "order": "1", "incomplete_pass": {
                "passer": "1824864", "team_in_possession": "411",
            }}],
            desc="TWO-POINT CONVERSION ATTEMPT. D.Prescott pass is incomplete. ATTEMPT FAILS.",
        )
        assert points_for([pass_ok, rush_ok, fail]) == {"00-QB": 1.0, "00-WR": 2.0, "00-RB": 2.0}

    @pytest.mark.parametrize("stype,key,desc,pts", [
        ("FieldGoal", "fieldgoal", "B.Aubrey 52 yard field goal is GOOD.", 5.0),
        ("MissedFieldGoal", "missed_fieldgoal", "B.Aubrey 43 yard field goal is No Good.", -1.0),
        ("MissedFieldGoal", "missed_fieldgoal", "B.Aubrey 43 yard field goal is BLOCKED.", -1.0),
        ("MissedPointAfterTouchdown", "missed_point_after_touchdown", "B.Aubrey extra point is No Good.", -1.0),
        ("MissedPointAfterTouchdown", "missed_point_after_touchdown", "B.Aubrey extra point is BLOCKED.", -1.0),
    ])
    def test_kicking_outcomes(self, stype, key, desc, pts):
        play = make_play(50, [{"type": stype, "order": "1", key: {
            "kicker": "2815718", "yards_on_play": "52" if "52" in desc else "43", "team_in_possession": "411",
        }}], desc=desc, score_type="FieldGoal" if stype == "FieldGoal" else None)
        assert points_for([play]) == {"00-K": pts}

    def test_nullified_play_and_penalty_only_score_nothing(self):
        no_play = make_play(
            60,
            [{"type": "Rush", "order": "1", "rush": {
                "rusher": "2961719", "yards_on_play": "12", "team_in_possession": "411",
            }}],
            desc="J.Williams for 12 yards. PENALTY Offensive Holding 10 yards - No Play.",
        )
        pen = make_play(61, [{"type": "Penalty", "order": "1", "penalty": {"yards_on_play": "5", "team_in_possession": "411"}}])
        assert points_for([no_play, pen]) == {}

    def test_overtime_clock_and_synthetic_end_game_for_post(self):
        play = make_play(
            70,
            [{"type": "Rush", "order": "1", "rush": {
                "rusher": "2961719", "yards_on_play": "2", "team_in_possession": "411",
            }}],
            quarter="5",
            clock="06:40",
        )
        post_game = {**GAME, "state": "post"}
        rows = cbs_rows(make_bundle([play], game_status="F", sb_status="FINAL"), post_game, 13, INDEX)
        assert len(rows) == 2
        assert rows[0]["quarter_seconds_remaining"] == 400.0
        assert rows[0]["game_seconds_remaining"] == 400.0
        assert rows[1]["desc"] == "END GAME"
        assert rows[1]["play_id"] == 71.0

    def test_live_feed_play_stats_agrees_with_play_points(self):
        plays = [
            make_play(80, [{"type": "CompletePass", "order": "1", "complete_pass": {
                "passer": "1824864", "receiver": "3123212", "yards_on_play": "16", "team_in_possession": "411",
            }}], desc="D.Prescott pass to G.Pickens for 16 yards TOUCHDOWN.", score_type="Touchdown"),
            make_play(81, [{"type": "FieldGoal", "order": "1", "fieldgoal": {
                "kicker": "2815718", "yards_on_play": "44", "team_in_possession": "411",
            }}], score_type="FieldGoal"),
        ]
        for row in cbs_rows(make_bundle(plays), GAME, 13, INDEX):
            from_stats = {p: round(score_stats(s, OTTONEU_SLEEPER_SCORING), 2) for p, s in play_stats(row).items()}
            from_stats = {p: v for p, v in from_stats.items() if v}
            from_worm = {p: round(v, 2) for p, v in play_points(row).items() if round(v, 2)}
            assert from_stats == from_worm
