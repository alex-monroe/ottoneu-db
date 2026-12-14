"""Tests for Realtime Sports API plays → ESPN core plays (scripts/rts_pbp.py).

Pure functions over hand-built plays in the API's shape — no network. The play
texts are real ones from 2026 week 14, where scoring every finished game from
this feed matched nflverse for 276 of 286 scorers. Several cases also pin fixes
to the shared ESPN parser (scripts/espn_pbp.py) that the same check turned up.
"""

from scripts.espn_pbp import espn_rows
from scripts.rebuild_score_worm import play_points
from scripts.rts_pbp import espn_plays, parse_schedule, point_after_attempt, to_espn_play

GAME = {"game_id": "2026_14_BUF_GB", "home": "GB", "away": "BUF", "teams": {"9": "GB", "2": "BUF"}}
GSIS = {"11": "00-0000011", "12": "00-0000012", "13": "00-0000013", "14": "00-0000014", "15": "00-0000015"}


def athlete(aid, role, team="9", order=1):
    return {"id": str(aid), "displayName": f"Player {aid}", "role": role, "type": role,
            "team": {"id": team}, "order": order}


def rts_play(kind, text, *athletes, seq=100, score_value=0, **fields):
    play = {
        "sequenceNumber": str(seq),
        "type": {"text": kind},
        "text": text,
        "shortText": "",
        "period": 2,
        "clock": {"value": 600, "displayValue": "10:00"},
        "wallClock": "2026-12-14T02:00:00Z",
        "scoringPlay": score_value > 0,
        "scoreValue": score_value,
        "yardsGained": 0,
        "situation": {"yardsToEndzone": 60},
        "athletes": list(athletes),
    }
    play.update(fields)
    return play


def points(plays):
    totals = {}
    for row in espn_rows(espn_plays(plays), GAME, 14, GSIS):
        for pid, pts in play_points(row).items():
            totals[pid] = round(totals.get(pid, 0) + pts, 2)
    return totals


def test_parse_schedule_maps_teams_to_nflverse_codes():
    data = {"data": [{
        "id": "401873113", "date": "2026-12-14T18:00Z", "status": {"state": "in"},
        "homeTeam": {"id": "28", "abbreviation": "WSH"}, "awayTeam": {"id": "34", "abbreviation": "HOU"},
    }]}
    [game] = parse_schedule(data, 2026, 14)
    assert game == {
        "event": "401873113", "game_id": "2026_14_HOU_WAS", "home": "WAS", "away": "HOU",
        "teams": {"28": "WAS", "34": "HOU"}, "kickoff": "2026-12-14T18:00Z", "state": "in",
    }


def test_to_espn_play_renames_fields_and_finds_the_offense():
    play = to_espn_play(rts_play(
        "Pass Reception", "J.Allen pass short left to J.Cook for 13 yards.",
        athlete(12, "receiver", team="2", order=2), athlete(11, "passer", team="2", order=1),
        athlete(14, "tackler", team="9", order=3), seq=500, yardsGained=13, period=3,
    ))
    assert play["period"] == {"number": 3}
    assert play["wallclock"] == "2026-12-14T02:00:00Z"
    assert play["statYardage"] == 13
    assert play["teamParticipants"] == [{"id": "2", "type": "offense"}]
    assert [(p["athlete"]["id"], p["type"]) for p in play["participants"]] == [
        ("11", "passer"), ("12", "receiver"), ("14", "tackler")]


def test_plays_are_put_in_game_order():
    plays = espn_plays([rts_play("Rush", "b", seq=3900), rts_play("Kickoff", "a", seq=100)])
    assert [p["sequenceNumber"] for p in plays] == ["100", "3900"]


def test_point_after_attempt_from_text():
    def pat(text):
        return point_after_attempt({"text": text})
    assert pat("J.Love right guard for 1 yard, TOUCHDOWN. T.Smack extra point is GOOD, Center-M.Orzech.") == {"id": 61}
    assert pat("to M.Golden for 38 yards, TOUCHDOWN. T.Smack extra point is No Good, Wide Right.") == {"id": 62}
    assert pat("for 16 yards, TOUCHDOWN. J.Moody extra point is Blocked (S.Kamara), Center-L.McCullough.") == {"id": 43}
    assert pat("J.Coleman up the middle for 4 yards, TOUCHDOWN. TWO-POINT CONVERSION ATTEMPT. "
               "B.Nix pass to C.Sutton is complete. ATTEMPT SUCCEEDS.") == {"id": 15, "value": 2}
    assert pat("for 17 yards, TOUCHDOWN. TWO-POINT CONVERSION ATTEMPT. "
               "J.Herbert pass to K.Mitchell is incomplete. ATTEMPT FAILS.") == {"id": 15, "value": 0}
    assert pat("for 2 yards, TOUCHDOWN. TWO-POINT CONVERSION ATTEMPT. "
               "J.Taylor rushes up the middle. ATTEMPT SUCCEEDS.") == {"id": 16, "value": 2}
    assert pat("J.Myers 30 yard field goal is GOOD, Center-J.Bobenmoyer.") is None


def test_touchdown_and_its_extra_point_with_only_a_pat_scorer():
    # The extra point's kicker is listed only as patScorer (a replay-reversed TD).
    totals = points([rts_play(
        "Passing Touchdown",
        "S.Darnold pass short right to C.Kupp to NYG 1 for 1 yard (P.Adebo). The Replay Official reviewed "
        "the short of the goal line ruling, and the play was REVERSED. S.Darnold pass short right to C.Kupp "
        "for 2 yards, TOUCHDOWN. J.Myers extra point is GOOD, Center-J.Bobenmoyer, Holder-M.Dickson.",
        athlete(11, "passer", order=1), athlete(12, "receiver", order=2),
        athlete(15, "patScorer", order=3), athlete(12, "scorer", order=4),
        score_value=6, yardsGained=2,
    )])
    assert totals["00-0000015"] == 1.0  # the extra point
    assert totals["00-0000012"] > 6  # the receiving touchdown


def test_offsetting_penalties_on_the_try_do_not_undo_the_touchdown():
    totals = points([rts_play(
        "Passing Touchdown",
        "(Shotgun) A.Dalton pass deep left to D.London for 16 yards, TOUCHDOWN. J.Moody extra point is "
        "Blocked (S.Kamara), Center-L.McCullough, Holder-J.Bailey. DEFENSIVE TWO-POINT ATTEMPT. "
        "A.Huntington recovered the blocked kick. ATTEMPT FAILS. Penalty on CLV-N.Igbinoghene, Low Block, "
        "offsetting. Penalty on ATL-C.Woerner, Tripping, offsetting.",
        athlete(11, "passer", order=1), athlete(12, "receiver", order=2), athlete(12, "scorer", order=3),
        athlete(15, "kicker", order=4), athlete(15, "patScorer", order=5),
        score_value=6, yardsGained=16,
    )])
    assert totals["00-0000012"] > 6
    assert totals["00-0000015"] < 0  # the blocked extra point counts against the kicker


def test_blocked_extra_point_returned_by_the_defense_goes_to_the_kicker():
    # patScorer here is the defender who returned the block, not the kicker.
    totals = points([rts_play(
        "Passing Touchdown",
        "(Shotgun) B.Mayfield pass short left to T.Hurst for 5 yards, TOUCHDOWN. C.McLaughlin extra point "
        "is Blocked (E.Burke), Center-E.Deckers, Holder-R.Dixon. DEFENSIVE TWO-POINT ATTEMPT. "
        "E.Burke recovered the blocked kick. ATTEMPT SUCCEEDS.",
        athlete(11, "passer", order=1), athlete(12, "receiver", order=2), athlete(12, "scorer", order=3),
        athlete(15, "kicker", order=4), athlete(14, "patScorer", team="2", order=5),
        score_value=6, yardsGained=5,
    )])
    assert totals["00-0000015"] < 0
    assert "00-0000014" not in totals


def test_kick_return_touchdown_extra_point_goes_to_the_pat_kicker():
    # `kicker` is whoever kicked off; the extra point is the patScorer's.
    totals = points([rts_play(
        "Kickoff Return Touchdown",
        "T.Eichenberg kicks onside 3 yards from LV 35 to LV 38. T.Dye for 38 yards, TOUCHDOWN. "
        "C.Dicker extra point is GOOD, Center-J.Harris, Holder-J.Scott.",
        athlete(14, "kicker", team="2", order=1), athlete(13, "returner", order=2),
        athlete(13, "scorer", order=3), athlete(15, "patScorer", order=4),
        score_value=6,
    )])
    assert totals.get("00-0000015") == 1.0
    assert "00-0000014" not in totals


def test_lost_fumble_with_no_fumbler_listed_goes_to_the_ball_carrier():
    rows = espn_rows(espn_plays([rts_play(
        "Fumble Return Touchdown",
        "(Shotgun) J.Brissett pass short right to M.Andrews to TB 34 for 7 yards (I.Melifonwu). FUMBLES "
        "(I.Melifonwu), RECOVERED by TB-Z.McCollum at TB 33. Z.McCollum for 67 yards, TOUCHDOWN. "
        "C.McLaughlin extra point is GOOD, Center-E.Deckers, Holder-R.Dixon.",
        athlete(11, "passer", order=1), athlete(12, "receiver", order=2),
        athlete(14, "forcedBy", team="2", order=3), athlete(14, "recoverer", team="2", order=4),
        score_value=6, yardsGained=7,
    )]), GAME, 14, GSIS)
    assert rows[0]["receiving_yards"] == 7
    assert rows[0]["fumble_lost"] == 1
    assert rows[0]["fumbled_1_player_id"] == "00-0000012"


def test_end_of_game_row():
    rows = espn_rows(espn_plays([rts_play("End of Game", "END GAME", seq=999)]), GAME, 14, GSIS)
    assert rows[0]["desc"] == "END GAME"
