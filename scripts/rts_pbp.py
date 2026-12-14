"""Realtime Sports API's NFL play-by-play, reshaped as ESPN core-API plays.

ESPN's site API blocks the droplet's IP (Dec 2026), and so does CBS's per-game
API (scripts/cbs_pbp.py). Realtime Sports API (realtimesportsapi.com) serves
the same ESPN data from its own servers, behind a key: its event, team and
athlete ids are ESPN's, and each play is ESPN's core-API play with a few
fields renamed. So this module only fetches and renames, and
`espn_pbp.espn_rows` turns the result into nflverse-shaped rows exactly as it
does for ESPN itself. The rows are labelled `source = 'espn'`: same data, same
ids, same parser, and the web and rebuild code already treat 'espn' as live.

Two endpoints (docs: https://realtimesportsapi.com/docs), authenticated with
`Authorization: Bearer $REALTIME_SPORTS_API_KEY`:

- `seasons/{season}/schedule?week=&seasonType=2`, a week's games and states;
- `events/{event}/plays?limit=1000`, every play of one game so far.

What the API leaves out of ESPN's play, rebuilt here:

- the offense (`teamParticipants`): the team of the play's passer, rusher,
  receiver or kicker;
- the touchdown try (`pointAfterAttempt`): read from the play text ("extra
  point is GOOD", "TWO-POINT CONVERSION ATTEMPT ... ATTEMPT SUCCEEDS").

Live games need a paid plan or its free trial; the free tier answers 403
`LIVE_DATA_REQUIRES_TRIAL` for a game in progress.
"""

from __future__ import annotations

import os
import re
import time

import requests

from scripts import espn_pbp

API_BASE = "https://www.realtimesportsapi.com/api/v1/sports/football/leagues/nfl"
KEY_ENV = "REALTIME_SPORTS_API_KEY"
PAGE_LIMIT = 1000  # a whole game is ~180 plays

# The roles that put a player's team on offense, most telling first.
_OFFENSE_ROLES = ("passer", "rusher", "receiver", "patPasser", "patRusher", "kicker", "punter")

# espn_pbp's pointAfterAttempt ids.
_PAT_GOOD, _PAT_MISSED, _PAT_BLOCKED = 61, 62, 43
_TWO_POINT_PASS, _TWO_POINT_RUSH = 15, 16


# --- Fetching ----------------------------------------------------------------

def _api_key() -> str:
    key = os.environ.get(KEY_ENV)
    if not key:
        raise RuntimeError(f"{KEY_ENV} is not set (add it to .env)")
    return key


def _get_json(path: str, params: dict) -> dict:
    """GET one API path; retries blips, and waits out a per-second 429."""
    url = f"{API_BASE}/{path}"
    error: Exception | None = None
    for attempt in range(3):
        try:
            resp = requests.get(url, params=params, timeout=20,
                                headers={"Authorization": f"Bearer {_api_key()}"})
            if resp.status_code == 429:
                time.sleep(min(float(resp.headers.get("Retry-After") or 1 + attempt), 10))
                error = RuntimeError(_error_text(resp))
                continue
            if resp.status_code >= 400:
                # 401/403/404 won't change on a retry; say why it failed.
                if resp.status_code < 500:
                    raise RuntimeError(f"{url}: {_error_text(resp)}")
                resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:  # a blip: retry
            error = exc
            time.sleep(1 + attempt)
    raise RuntimeError(f"could not fetch {url}: {error}")


def _error_text(resp: requests.Response) -> str:
    try:
        err = resp.json().get("error") or {}
        return f"{resp.status_code} {err.get('code')}: {err.get('message')}"
    except ValueError:
        return f"{resp.status_code} {resp.reason}"


def parse_schedule(data: dict, season: int, week: int) -> list[dict]:
    """A week's games from a schedule response (pure), in espn_pbp's shape.

    Each: `event` (ESPN id), `game_id` (nflverse's `{season}_{week}_{away}_{home}`),
    `home`/`away` (nflverse codes), `teams` (ESPN team id -> nflverse code),
    `kickoff` (ISO), `state` ('pre', 'in' or 'post').
    """
    games = []
    for event in data.get("data") or []:
        home = espn_pbp.nflverse_team(event["homeTeam"]["abbreviation"])
        away = espn_pbp.nflverse_team(event["awayTeam"]["abbreviation"])
        games.append({
            "event": str(event["id"]),
            "game_id": f"{season}_{week:02d}_{away}_{home}",
            "home": home,
            "away": away,
            "teams": {str(event["homeTeam"]["id"]): home, str(event["awayTeam"]["id"]): away},
            "kickoff": event.get("date"),
            "state": (event.get("status") or {}).get("state") or "pre",
        })
    return games


def fetch_week_games(season: int, week: int) -> list[dict]:
    data = _get_json(f"seasons/{season}/schedule", {"week": week, "seasonType": 2})
    return parse_schedule(data, season, week)


def fetch_raw_plays(event: str) -> list[dict]:
    """Every play of one game so far, as the API returns them."""
    plays: list[dict] = []
    page = 1
    while True:
        data = _get_json(f"events/{event}/plays", {"limit": PAGE_LIMIT, "page": page})
        plays.extend(data.get("data") or [])
        if not ((data.get("meta") or {}).get("pagination") or {}).get("hasNextPage"):
            return plays
        page += 1


def fetch_plays(event: str) -> list[dict]:
    """Every play of one game so far, in ESPN core-API shape, in game order."""
    return espn_plays(fetch_raw_plays(event))


# --- Reshaping ---------------------------------------------------------------

def espn_plays(plays: list[dict]) -> list[dict]:
    """The API's plays as ESPN core-API plays, in game order (pure)."""
    ordered = sorted(plays, key=lambda p: float(p.get("sequenceNumber") or 0))
    return [to_espn_play(p) for p in ordered]


def to_espn_play(play: dict) -> dict:
    """One API play in the shape `espn_pbp.espn_rows` reads (pure)."""
    athletes = sorted(play.get("athletes") or [], key=lambda a: a.get("order", 0))
    espn = {
        "sequenceNumber": play.get("sequenceNumber"),
        "type": play.get("type") or {},
        "text": play.get("text") or "",
        "shortText": play.get("shortText") or "",
        "period": {"number": play.get("period")},
        "clock": play.get("clock") or {},
        "wallclock": play.get("wallClock"),
        "scoringPlay": play.get("scoringPlay"),
        "scoreValue": play.get("scoreValue"),
        "statYardage": play.get("yardsGained"),
        "start": {"yardsToEndzone": (play.get("situation") or {}).get("yardsToEndzone")},
        "participants": [
            {"athlete": {"id": str(a["id"])}, "type": a.get("type") or a.get("role"), "order": a.get("order", 0)}
            for a in athletes if a.get("id")
        ],
    }
    offense = _offense_team(athletes)
    if offense:
        espn["teamParticipants"] = [{"id": offense, "type": "offense"}]
    attempt = point_after_attempt(play)
    if attempt:
        espn["pointAfterAttempt"] = attempt
    return espn


def _offense_team(athletes: list[dict]) -> str | None:
    by_role = {}
    for a in athletes:
        role = a.get("type") or a.get("role")
        team = (a.get("team") or {}).get("id")
        if role and team is not None:
            by_role.setdefault(role, str(team))
    return next((by_role[r] for r in _OFFENSE_ROLES if r in by_role), None)


def point_after_attempt(play: dict) -> dict | None:
    """The touchdown's try, as ESPN's `pointAfterAttempt` (pure); None if none.

    Read from the text after the touchdown, which follows the NFL gamebook:
    "T.Bass extra point is GOOD" / "is No Good" / "is Blocked", or
    "TWO-POINT CONVERSION ATTEMPT. B.Nix pass to C.Sutton is complete.
    ATTEMPT SUCCEEDS." A defensive two-point return scores no player, so it
    is left out.
    """
    text = espn_pbp._play_text(play)
    if "TOUCHDOWN" not in text:
        return None
    after = text.split("TOUCHDOWN", 1)[1]
    if "TWO-POINT CONVERSION ATTEMPT" in after:
        attempt = after.split("TWO-POINT CONVERSION ATTEMPT", 1)[1]
        kind = _TWO_POINT_PASS if re.search(r"\bpass\b", attempt) else _TWO_POINT_RUSH
        return {"id": kind, "value": 2 if "ATTEMPT SUCCEEDS" in attempt else 0}
    lowered = after.lower()
    if "extra point is good" in lowered:
        return {"id": _PAT_GOOD}
    if "extra point is blocked" in lowered:
        return {"id": _PAT_BLOCKED}
    if "extra point is no good" in lowered or "extra point is aborted" in lowered:
        return {"id": _PAT_MISSED}
    return None
