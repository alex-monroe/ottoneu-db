"""CBS Sports' public (unlisted) NFL play-by-play, reshaped as nflverse rows.

The score worm is built from nflverse play-by-play (scripts/rebuild_score_worm.py),
but nflverse publishes a game only after it has ended — typically overnight. When
ESPN's site API began blocking the droplet IP in Dec 2026, CBS Sports became the
default live feed: it serves every play within a minute or so of the snap, with
structured `subplays` carrying player ids, yards, and scoring outcomes.

Two unauthenticated endpoints, both undocumented:

- the Next.js scoreboard HTML page (`www.cbssports.com/nfl/scoreboard/...`), whose
  Flight (`self.__next_f.push`) payload lists the week's CBS numeric game ids,
  `NFL_YYYYMMDD_AWAY@HOME` abbreviations, teams, kickoffs, and states;
- CBS NAPI (`api.cbssports.com/napi/resource/game/{game_id}`) with Gametracker's
  public `access_token` (`resources=homeTeam,awayTeam,scoringPlays,scoringPlayerStats,scoringScoreboard`),
  returning team rosters/player ids, live scoreboard state, and every play.

CBS player ids are matched to nflverse `gsis_id`s via the season's nflverse
roster parquet using normalized full names, `football_name`, jersey numbers, and
first-initial+surname lookups (`CbsRosterIndex`), falling back to play text
initial+surname tokens when CBS tags a play with an unlisted or colliding player id
or blanks a replay-reviewed receiver (`receiver="0"`). Unmapped players keep a
`cbs:<id>` id so they still score nobody in `play_points`.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import json
import os
import re
import time

import pandas as pd
import requests

from scripts.config import NFL_REGULAR_SEASON_WEEKS
from scripts.name_utils import normalize_player_name

SCOREBOARD_URL = "https://www.cbssports.com/nfl/scoreboard/{season}/{stage}/{week}/"
NAPI_GAME_URL = "https://api.cbssports.com/napi/resource/game/{event}"
GAMETRACKER_URL = "https://www.cbssports.com/nfl/gametracker/playbyplay/{abbrev}/"
NAPI_RESOURCES = "homeTeam,awayTeam,scoringPlays,scoringPlayerStats,scoringScoreboard"

# Public client token embedded in CBS Gametracker's frontend bundle (`live-app-gametracker-football.js`).
DEFAULT_NAPI_TOKEN = "23acc7742eb3f95c4f162e969caa4aed380a4bc8"

# CBS team codes that nflverse spells differently.
_NFLVERSE_TEAM = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}

QUARTER_SECONDS = 900

_REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
}

_SESSION = requests.Session()
_SESSION.headers.update(_REQUEST_HEADERS)
_CACHED_TOKEN: str | None = None

_PUSH_PREFIX = "self.__next_f.push("
_TOKEN_RE = re.compile(r'access_token\s*:\s*["\']([0-9a-f]{32,64})["\']')
_GAMETRACKER_JS_RE = re.compile(r'<script[^>]+src=["\']([^"\']*live-app-gametracker-football[^"\']+\.js)["\']')

_PASS_TARGET_TOKEN = re.compile(
    r"\bpass\s+(?:incomplete\s+)?(?:(?:short|deep)\s+(?:left|middle|right)\s+)?"
    r"(?:intended\s+for|to)\s+(?:\d+-)?([A-Z]\.(?:[A-Z]\.)?\s*[A-Za-z][A-Za-z'\u2019.\- ]*?)(?=\s+(?:to|at|for|pushed|ran|ob|INTERCEPTED|FUMBLES|\(|\[|\.)|$)"
)
_PASS_TWO_PT_TARGET_TOKEN = re.compile(
    r"TWO-POINT\s+CONVERSION\s+ATTEMPT\.\s*(?:\d+-)?[A-Z]\.(?:[A-Z]\.)?\s*[A-Za-z'\u2019.\-]+\s+pass\s+to\s+(?:\d+-)?([A-Z]\.(?:[A-Z]\.)?\s*[A-Za-z][A-Za-z'\u2019.\- ]*?)(?=\s+is\b)"
)
_CARRIER_START_TOKEN = re.compile(
    r"^(?:\([^)]+\)\s*)*(?:\d+-)?([A-Z]\.(?:[A-Z]\.)?\s*[A-Za-z][A-Za-z'\u2019.\-]*)"
)

_RETURN_SUBPLAYS = {
    "KickReturn",
    "PuntReturn",
    "InterceptionReturn",
    "BlockedPuntReturn",
    "BlockedFieldGoalReturn",
}


def norm_team(code: str | None) -> str:
    """Normalize a CBS team abbreviation to nflverse's code."""
    upper = str(code or "").strip().upper()
    return _NFLVERSE_TEAM.get(upper, upper)


def cbs_week_params(week: int, regular_weeks: int = NFL_REGULAR_SEASON_WEEKS) -> tuple[str, int]:
    """Map an NFL week number to CBS's `(stage, week)` scoreboard path parts.

    CBS uses `/regular/1/`..`/regular/18/`, then `/post/19/` (Wild Card),
    `/post/20/` (Divisional), `/post/21/` (Conference), skips Pro Bowl week 22,
    and puts the Super Bowl at `/post/23/`.
    """
    if week <= regular_weeks:
        return ("regular", week)
    if week == regular_weeks + 4:
        return ("post", regular_weeks + 5)
    return ("post", week)


# --- HTTP fetching -----------------------------------------------------------

def _get_text(url: str) -> str:
    error: Exception | None = None
    for attempt in range(3):
        try:
            resp = _SESSION.get(url, timeout=20)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as exc:
            error = exc
            time.sleep(attempt + 1)
    raise RuntimeError(f"could not fetch {url}: {error}")


def _refresh_public_token(abbrev: str | None = None) -> str | None:
    """Scrape Gametracker's public client `access_token` from its JS bundle."""
    global _CACHED_TOKEN
    if not abbrev:
        return None
    html = _get_text(GAMETRACKER_URL.format(abbrev=abbrev))
    match = _GAMETRACKER_JS_RE.search(html)
    if not match:
        return None
    js_url = match.group(1)
    if js_url.startswith("//"):
        js_url = f"https:{js_url}"
    js = _get_text(js_url)
    tok = _TOKEN_RE.search(js)
    if not tok:
        return None
    _CACHED_TOKEN = tok.group(1)
    return _CACHED_TOKEN


def _napi_token() -> str:
    return os.environ.get("CBS_NAPI_TOKEN") or _CACHED_TOKEN or DEFAULT_NAPI_TOKEN


def fetch_game_bundle(event: str, abbrev: str | None = None) -> dict:
    """Fetch one NFL game's teams, scoreboard state, playerStats, and scoringPlays."""
    url = NAPI_GAME_URL.format(event=event)
    error: Exception | None = None
    refreshed = False
    for attempt in range(3):
        try:
            resp = _SESSION.get(
                url,
                params={"resources": NAPI_RESOURCES, "access_token": _napi_token()},
                timeout=20,
            )
            if resp.status_code == 401 and not refreshed and not os.environ.get("CBS_NAPI_TOKEN"):
                refreshed = True
                if _refresh_public_token(abbrev):
                    continue
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            error = exc
            time.sleep(attempt + 1)
    raise RuntimeError(f"could not fetch {url}: {error}")


def fetch_week_games(season: int, week: int) -> list[dict]:
    """One NFL week's CBS games as normalized dicts matching `live_score_worm`."""
    stage, cbs_week = cbs_week_params(week)
    url = SCOREBOARD_URL.format(season=season, stage=stage, week=cbs_week)
    return parse_scoreboard_html(_get_text(url), season, week)


# --- Scoreboard parsing ------------------------------------------------------

def _scoreboard_state(status: dict | None) -> str:
    kind = str((status or {}).get("kind") or "").lower()
    if kind == "final":
        return "post"
    if kind in ("", "scheduled", "pregame", "postponed", "cancelled", "canceled"):
        return "pre"
    return "in"


def _find_games_list(node) -> list[dict] | None:
    if isinstance(node, dict):
        games = node.get("games")
        if (
            isinstance(games, list)
            and games
            and isinstance(games[0], dict)
            and "id" in games[0]
            and str(games[0].get("abbrev") or "").startswith("NFL_")
        ):
            return games
        for value in node.values():
            found = _find_games_list(value)
            if found is not None:
                return found
    elif isinstance(node, list):
        for item in node:
            found = _find_games_list(item)
            if found is not None:
                return found
    return None


def _iter_flight_chunks(html: str):
    decoder = json.JSONDecoder()
    pos = 0
    while True:
        idx = html.find(_PUSH_PREFIX, pos)
        if idx == -1:
            break
        start = idx + len(_PUSH_PREFIX)
        try:
            payload, end = decoder.raw_decode(html, start)
        except json.JSONDecodeError:
            pos = start
            continue
        pos = end
        if isinstance(payload, list) and len(payload) >= 2 and isinstance(payload[1], str):
            yield payload[1]


def parse_scoreboard_html(html: str, season: int, week: int) -> list[dict]:
    """Extract one week's NFL games from CBS's Next.js scoreboard HTML (pure)."""
    games_raw: list[dict] = []
    for chunk in _iter_flight_chunks(html):
        if '"games"' not in chunk:
            continue
        for line in chunk.splitlines():
            if '"games"' not in line or ":" not in line:
                continue
            _, raw_json = line.split(":", 1)
            try:
                node = json.loads(raw_json)
            except json.JSONDecodeError:
                continue
            found = _find_games_list(node)
            if found:
                games_raw = found
                break
        if games_raw:
            break

    games: list[dict] = []
    seen_events: set[str] = set()
    for g in games_raw:
        event_id = str(g.get("id") or "")
        if not event_id or event_id in seen_events:
            continue
        home_info = g.get("home") or {}
        away_info = g.get("away") or {}
        home = norm_team(home_info.get("abbrev"))
        away = norm_team(away_info.get("abbrev"))
        if not home or not away:
            continue
        seen_events.add(event_id)
        teams = {}
        if home_info.get("id") is not None:
            teams[str(home_info["id"])] = home
        if away_info.get("id") is not None:
            teams[str(away_info["id"])] = away
        games.append({
            "event": event_id,
            "espn_event": None,
            "abbrev": g.get("abbrev"),
            "game_id": f"{season}_{week:02d}_{away}_{home}",
            "home": home,
            "away": away,
            "teams": teams,
            "kickoff": g.get("scheduledTime"),
            "state": _scoreboard_state(g.get("status")),
        })
    return games


def bundle_state(bundle: dict, fallback: str = "pre") -> str:
    """Resolve `pre` / `in` / `post` from a CBS NAPI composite game bundle (pure)."""
    gs = str(bundle.get("gameStatus") or "").upper()
    scoring = bundle.get("scoring") or {}
    sb_status = str(((scoring.get("scoreboard") or {}).get("game_status") or {}).get("status") or "").upper()
    has_plays = bool(scoring.get("plays"))

    if gs == "F" or sb_status == "FINAL":
        return "post"
    if sb_status in ("SCHEDULED", "PREGAME", "POSTPONED", "CANCELLED", "CANCELED"):
        return "pre"
    if gs in ("P", "I", "H", "D", "L") or sb_status in ("INPROGRESS", "HALFTIME", "DELAYED"):
        return "in"
    if gs in ("S", "O", "C"):
        return "in" if has_plays else "pre"
    if has_plays:
        return "in"
    return fallback


# --- Player matching ---------------------------------------------------------

@dataclass
class CbsRosterIndex:
    """Fast lookup from CBS player fields or play-text tokens to nflverse `gsis_id`."""

    by_name: dict[str, set[tuple[str, str, str]]]
    by_jersey: dict[tuple[str, int, str], set[str]]
    by_initial_last: dict[tuple[str, str, str], set[tuple[str, str]]]

    @classmethod
    def from_roster(cls, raw_roster: pd.DataFrame) -> CbsRosterIndex:
        """Build indices from nflverse's full `roster_{season}.parquet` DataFrame."""
        by_name: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
        by_jersey: dict[tuple[str, int, str], set[str]] = defaultdict(set)
        by_initial_last: dict[tuple[str, str, str], set[tuple[str, str]]] = defaultdict(set)

        for row in raw_roster.to_dict("records"):
            gsis = row.get("gsis_id")
            if not isinstance(gsis, str) or not gsis:
                continue
            team = norm_team(row.get("team"))
            pos = str(row.get("position") or "").upper()

            full_name = row.get("full_name") if isinstance(row.get("full_name"), str) else ""
            first_name = row.get("first_name") if isinstance(row.get("first_name"), str) else ""
            last_name = row.get("last_name") if isinstance(row.get("last_name"), str) else ""
            football_name = row.get("football_name") if isinstance(row.get("football_name"), str) else ""

            name_forms = [full_name]
            if first_name and last_name:
                name_forms.append(f"{first_name} {last_name}")
            if football_name and last_name:
                name_forms.append(f"{football_name} {last_name}")
            for raw_name in name_forms:
                if raw_name.strip():
                    by_name[normalize_player_name(raw_name)].add((gsis, pos, team))

            norm_last = normalize_player_name(last_name) if last_name.strip() else ""
            jersey = row.get("jersey_number")
            if norm_last and jersey is not None and not (isinstance(jersey, float) and pd.isna(jersey)):
                try:
                    by_jersey[(norm_last, int(float(jersey)), team)].add(gsis)
                except (TypeError, ValueError):
                    pass

            if norm_last:
                initials = set()
                for part in (first_name, football_name, full_name):
                    stripped = part.strip()
                    if stripped:
                        initials.add(stripped[0].upper())
                for initial in initials:
                    by_initial_last[(initial, norm_last, team)].add((gsis, pos))

        return cls(by_name=dict(by_name), by_jersey=dict(by_jersey), by_initial_last=dict(by_initial_last))

    def match_player(
        self,
        first_name: str,
        last_name: str,
        position: str,
        jersey: str | int | None,
        team: str,
    ) -> str | None:
        """Resolve one CBS `scoringPlayerStats` player entry to a unique `gsis_id`."""
        norm_t = norm_team(team)
        pos = str(position or "").upper()
        full = normalize_player_name(f"{first_name} {last_name}".strip())
        cands = sorted(self.by_name.get(full, ()))
        for idx, val in ((2, norm_t), (1, pos)):
            if len({c[0] for c in cands}) <= 1:
                break
            if val:
                narrow = [c for c in cands if c[idx] == val]
                cands = narrow or cands
        ids = {c[0] for c in cands}
        if len(ids) == 1:
            return next(iter(ids))

        norm_last = normalize_player_name(last_name) if last_name else ""
        if norm_last and jersey is not None and str(jersey).strip().isdigit() and norm_t:
            j_ids = self.by_jersey.get((norm_last, int(str(jersey).strip()), norm_t), set())
            if len(j_ids) == 1:
                return next(iter(j_ids))

        if norm_last and first_name.strip() and norm_t:
            i_cands = list(self.by_initial_last.get((first_name.strip()[0].upper(), norm_last, norm_t), ()))
            if len({c[0] for c in i_cands}) > 1 and pos:
                i_cands = [c for c in i_cands if c[1] == pos] or i_cands
            i_ids = {c[0] for c in i_cands}
            if len(i_ids) == 1:
                return next(iter(i_ids))
        return None

    def match_abbrev(self, token: str, team: str) -> str | None:
        """Resolve an NFL play-text token like `'A.Jones'` or `'J.Croskey-Merritt'` on `team`."""
        cleaned = token.strip().rstrip(".,")
        if "." not in cleaned:
            return None
        norm_t = norm_team(team)
        initial = cleaned[0].upper()
        rest = cleaned.split(".", 1)[1]
        for suffix in (rest, rest.rsplit(".", 1)[-1] if "." in rest and not rest.lstrip().startswith("St.") else ""):
            if not suffix.strip():
                continue
            norm_last = normalize_player_name(suffix)
            cands = self.by_initial_last.get((initial, norm_last, norm_t), set())
            ids = {c[0] for c in cands}
            if len(ids) == 1:
                return next(iter(ids))
        return None


def map_game_players(bundle: dict, index: CbsRosterIndex) -> tuple[dict[str, str], dict[str, str]]:
    """Build `(gsis_of_cbs, team_of_cbs)` from `bundle['scoring']['playerStats']`."""
    gsis_of_cbs: dict[str, str] = {}
    team_of_cbs: dict[str, str] = {}
    for side in (bundle.get("scoring") or {}).get("playerStats") or []:
        t_abbr = norm_team(side.get("abbr"))
        t_id = str(side.get("id") or "")
        for player in side.get("player") or []:
            cid = str(player.get("id") or "")
            if not cid or cid == "0":
                continue
            if t_id:
                team_of_cbs[cid] = t_id
            gsis = index.match_player(
                str(player.get("first_name") or ""),
                str(player.get("last_name") or ""),
                str(player.get("position") or ""),
                player.get("jersey"),
                t_abbr,
            )
            if gsis:
                gsis_of_cbs[cid] = gsis
    return gsis_of_cbs, team_of_cbs


# --- Play reshaping ----------------------------------------------------------

def _clock(play: dict) -> tuple[int, float | None, float | None]:
    """`(quarter, seconds left in the quarter, seconds left in regulation)`."""
    quarter = int(play.get("quarter") or 0)
    remaining = str(play.get("time_remaining") or "").strip()
    if ":" not in remaining or quarter < 1:
        return quarter, None, None
    minutes_str, seconds_str = remaining.split(":", 1)
    try:
        quarter_left = float(int(minutes_str) * 60 + int(seconds_str))
    except ValueError:
        return quarter, None, None
    game_left = (4 - quarter) * QUARTER_SECONDS + quarter_left if quarter <= 4 else quarter_left
    return quarter, quarter_left, game_left


def _subplay_list(play: dict) -> list[dict]:
    raw = (play.get("subplays") or {}).get("subplay") or []
    if isinstance(raw, dict):
        raw = [raw]
    return sorted(raw, key=lambda s: int(s.get("order") or 0))


def _resolve_id(
    cid,
    gsis_of_cbs: dict[str, str],
    index: CbsRosterIndex,
    *,
    team_abbr: str | None = None,
    fallback_token: str | None = None,
) -> str | None:
    raw = str(cid or "").strip()
    if raw in gsis_of_cbs:
        return gsis_of_cbs[raw]
    if fallback_token and team_abbr:
        matched = index.match_abbrev(fallback_token, team_abbr)
        if matched:
            return matched
    if not raw or raw == "0":
        return None
    return f"cbs:{raw}"


def _description_pass_target(desc: str) -> str | None:
    match = _PASS_TARGET_TOKEN.search(desc)
    return match.group(1).strip() if match else None


def _description_two_pt_target(desc: str) -> str | None:
    match = _PASS_TWO_PT_TARGET_TOKEN.search(desc)
    return match.group(1).strip() if match else None


def _description_start_carrier(desc: str) -> str | None:
    match = _CARRIER_START_TOKEN.match(desc.strip())
    return match.group(1).strip() if match else None


def cbs_rows(bundle: dict, game: dict, week: int, index: CbsRosterIndex) -> list[dict]:
    """One CBS game bundle's plays as nflverse-shaped rows (pure)."""
    teams = dict(game.get("teams") or {})
    home_team_info = bundle.get("homeTeam") or {}
    away_team_info = bundle.get("awayTeam") or {}
    if home_team_info.get("teamId") is not None:
        teams.setdefault(str(home_team_info["teamId"]), norm_team(home_team_info.get("abbrev")) or game["home"])
    if away_team_info.get("teamId") is not None:
        teams.setdefault(str(away_team_info["teamId"]), norm_team(away_team_info.get("abbrev")) or game["away"])

    gsis_of_cbs, team_of_cbs = map_game_players(bundle, index)
    plays = (bundle.get("scoring") or {}).get("plays") or []
    rows: list[dict] = []

    for play in plays:
        qtr, quarter_left, game_left = _clock(play)
        desc = play.get("description") or ""
        posteam = teams.get(str(play.get("team_in_possession") or ""))
        row: dict = {
            "game_id": game["game_id"],
            "play_id": float(play.get("id") or 0),
            "season_type": "REG",
            "week": week,
            "time_of_day": play.get("real_clock"),
            "desc": desc,
            "posteam": posteam,
            "home_team": game["home"],
            "away_team": game["away"],
            "qtr": qtr,
            "quarter_seconds_remaining": quarter_left,
            "game_seconds_remaining": game_left,
        }

        if "No Play" in desc or "offsetting" in desc.lower():
            rows.append(row)
            continue

        subs = _subplay_list(play)
        if not subs or all(s.get("type") == "Penalty" for s in subs):
            rows.append(row)
            continue

        score_type = play.get("score_type")
        is_two_point = score_type == "TwoPointConversion" or "TWO-POINT CONVERSION ATTEMPT" in desc.upper()
        if is_two_point:
            if score_type == "TwoPointConversion":
                row["two_point_conv_result"] = "success"
                for sub in subs:
                    stype = sub.get("type")
                    if stype == "CompletePass":
                        cp = sub.get("complete_pass") or {}
                        off_abbr = teams.get(str(cp.get("team_in_possession") or "")) or posteam
                        row["passer_player_id"] = _resolve_id(
                            cp.get("passer"), gsis_of_cbs, index,
                            team_abbr=off_abbr, fallback_token=_description_start_carrier(desc),
                        )
                        row["receiver_player_id"] = _resolve_id(
                            cp.get("receiver"), gsis_of_cbs, index,
                            team_abbr=off_abbr, fallback_token=_description_two_pt_target(desc),
                        )
                    elif stype == "Rush":
                        ru = sub.get("rush") or {}
                        off_abbr = teams.get(str(ru.get("team_in_possession") or "")) or posteam
                        row["rusher_player_id"] = _resolve_id(
                            ru.get("rusher"), gsis_of_cbs, index,
                            team_abbr=off_abbr,
                            fallback_token=_description_start_carrier(desc.split("TWO-POINT CONVERSION ATTEMPT.")[-1]),
                        )
            else:
                row["two_point_conv_result"] = "failure"
            rows.append(row)
            continue

        possessing_team = str(play.get("team_in_possession") or "")
        last_carrier: str | None = None
        last_team_id = possessing_team
        had_turnover = False

        for pos_idx, sub in enumerate(subs):
            stype = sub.get("type")
            if stype == "CompletePass":
                cp = sub.get("complete_pass") or {}
                possessing_team = str(cp.get("team_in_possession") or possessing_team)
                off_abbr = teams.get(possessing_team) or posteam
                yards = float(cp.get("yards_on_play") or 0)
                passer = _resolve_id(
                    cp.get("passer"), gsis_of_cbs, index,
                    team_abbr=off_abbr, fallback_token=_description_start_carrier(desc),
                )
                rec_cid = str(cp.get("receiver") or "")
                # Quirk B: replay-reviewed catch+fumble sets CompletePass.receiver="0".
                # Prefer the following FumbleReturn.fumbled_by if on the offense, else description target.
                if (not rec_cid or rec_cid == "0") and pos_idx + 1 < len(subs):
                    nxt = subs[pos_idx + 1]
                    if nxt.get("type") == "FumbleReturn":
                        fum_cid = str((nxt.get("fumble_return") or {}).get("fumbled_by") or "")
                        if fum_cid and fum_cid != "0" and team_of_cbs.get(fum_cid) in (None, possessing_team):
                            rec_cid = fum_cid
                receiver = _resolve_id(
                    rec_cid, gsis_of_cbs, index,
                    team_abbr=off_abbr, fallback_token=_description_pass_target(desc),
                )
                row.update(
                    passer_player_id=passer,
                    receiver_player_id=receiver,
                    complete_pass=1,
                    passing_yards=yards,
                    receiving_yards=yards,
                )
                last_carrier, last_team_id = receiver, possessing_team
            elif stype == "IncompletePass":
                ip = sub.get("incomplete_pass") or {}
                possessing_team = str(ip.get("team_in_possession") or possessing_team)
                off_abbr = teams.get(possessing_team) or posteam
                row["passer_player_id"] = _resolve_id(
                    ip.get("passer"), gsis_of_cbs, index,
                    team_abbr=off_abbr, fallback_token=_description_start_carrier(desc),
                )
            elif stype == "Interception":
                ic = sub.get("interception") or {}
                possessing_team = str(ic.get("team_in_possession") or possessing_team)
                off_abbr = teams.get(possessing_team) or posteam
                row.update(
                    passer_player_id=_resolve_id(
                        ic.get("passer"), gsis_of_cbs, index,
                        team_abbr=off_abbr, fallback_token=_description_start_carrier(desc),
                    ),
                    interception=1,
                )
                had_turnover = True
            elif stype == "Rush":
                ru = sub.get("rush") or {}
                possessing_team = str(ru.get("team_in_possession") or possessing_team)
                off_abbr = teams.get(possessing_team) or posteam
                rusher = _resolve_id(
                    ru.get("rusher"), gsis_of_cbs, index,
                    team_abbr=off_abbr, fallback_token=_description_start_carrier(desc),
                )
                row.update(rusher_player_id=rusher, rushing_yards=float(ru.get("yards_on_play") or 0))
                last_carrier, last_team_id = rusher, possessing_team
            elif stype == "Sack":
                sk = sub.get("sack") or {}
                possessing_team = str(sk.get("team_in_possession") or possessing_team)
            elif stype == "LateralReturn":
                lr = sub.get("lateral_return") or {}
                yards = float(lr.get("yards_on_play") or 0)
                lat_team = str(lr.get("team_in_possession") or last_team_id)
                lat_abbr = teams.get(lat_team) or posteam
                ret = _resolve_id(lr.get("returned_by"), gsis_of_cbs, index, team_abbr=lat_abbr)
                if row.get("complete_pass") == 1:
                    row["passing_yards"] = float(row.get("passing_yards") or 0) + yards
                    if ret and ret == row.get("receiver_player_id"):
                        row["receiving_yards"] = float(row.get("receiving_yards") or 0) + yards
                elif row.get("rusher_player_id") and ret == row.get("rusher_player_id"):
                    row["rushing_yards"] = float(row.get("rushing_yards") or 0) + yards
                last_carrier = ret or last_carrier
                last_team_id = lat_team
            elif stype in _RETURN_SUBPLAYS:
                inner_key = next((k for k in sub if k not in ("type", "order")), None)
                inner = (sub.get(inner_key) or {}) if inner_key else {}
                possessing_team = str(inner.get("team_in_possession") or possessing_team)
                ret_abbr = teams.get(possessing_team) or posteam
                last_carrier = _resolve_id(inner.get("returned_by"), gsis_of_cbs, index, team_abbr=ret_abbr)
                last_team_id = possessing_team
                if stype == "InterceptionReturn":
                    had_turnover = True
            elif stype == "FumbleReturn":
                fr = sub.get("fumble_return") or {}
                fum_cid = str(fr.get("fumbled_by") or "")
                rec_team = str(fr.get("team_in_possession") or "")
                fum_team = team_of_cbs.get(fum_cid) or possessing_team
                # Quirk C: CBS writes team_in_possession="0" when a fumble goes out of bounds
                # (kept by the offense). Only opponent recovery counts as fumble_lost.
                if (
                    fum_cid not in ("", "0")
                    and rec_team not in ("", "0")
                    and fum_team not in ("", "0")
                    and rec_team != fum_team
                ):
                    fum_abbr = teams.get(fum_team) or posteam
                    fum_tok = (
                        row.get("receiver_player_id")
                        if row.get("complete_pass") == 1
                        else row.get("rusher_player_id")
                    )
                    fumbler = _resolve_id(fum_cid, gsis_of_cbs, index, team_abbr=fum_abbr) or fum_tok
                    row.update(fumble_lost=1, fumbled_1_player_id=fumbler)
                    had_turnover = True
                if rec_team not in ("", "0"):
                    possessing_team = rec_team
                    last_team_id = rec_team
                ret_abbr = teams.get(possessing_team) or posteam
                ret = _resolve_id(fr.get("returned_by"), gsis_of_cbs, index, team_abbr=ret_abbr)
                if ret:
                    last_carrier = ret
            elif stype == "FieldGoal":
                fg = sub.get("fieldgoal") or {}
                k_abbr = teams.get(str(fg.get("team_in_possession") or possessing_team)) or posteam
                row.update(
                    kicker_player_id=_resolve_id(
                        fg.get("kicker"), gsis_of_cbs, index,
                        team_abbr=k_abbr, fallback_token=_description_start_carrier(desc),
                    ),
                    field_goal_result="made",
                    kick_distance=float(fg.get("yards_on_play") or 0),
                )
            elif stype == "MissedFieldGoal":
                fg = sub.get("missed_fieldgoal") or {}
                k_abbr = teams.get(str(fg.get("team_in_possession") or possessing_team)) or posteam
                row.update(
                    kicker_player_id=_resolve_id(
                        fg.get("kicker"), gsis_of_cbs, index,
                        team_abbr=k_abbr, fallback_token=_description_start_carrier(desc),
                    ),
                    field_goal_result="blocked" if "BLOCKED" in desc.upper() else "missed",
                    kick_distance=float(fg.get("yards_on_play") or 0),
                )
            elif stype == "PointAfterTouchdown":
                pat = sub.get("point_after_touchdown") or {}
                k_abbr = teams.get(str(pat.get("team_in_possession") or possessing_team)) or posteam
                row.update(
                    kicker_player_id=_resolve_id(
                        pat.get("kicker"), gsis_of_cbs, index,
                        team_abbr=k_abbr, fallback_token=_description_start_carrier(desc),
                    ),
                    extra_point_result="good",
                )
            elif stype == "MissedPointAfterTouchdown":
                pat = sub.get("missed_point_after_touchdown") or {}
                k_abbr = teams.get(str(pat.get("team_in_possession") or possessing_team)) or posteam
                row.update(
                    kicker_player_id=_resolve_id(
                        pat.get("kicker"), gsis_of_cbs, index,
                        team_abbr=k_abbr, fallback_token=_description_start_carrier(desc),
                    ),
                    extra_point_result="blocked" if "BLOCKED" in desc.upper() else "failed",
                )

        if score_type == "Touchdown" and last_carrier:
            has_fumble_sub = any(s.get("type") == "FumbleReturn" for s in subs)
            is_pass_td = row.get("complete_pass") == 1 and not had_turnover and not has_fumble_sub
            row.update(
                touchdown=1,
                td_player_id=last_carrier,
                td_team=teams.get(last_team_id, posteam),
                pass_touchdown=1 if is_pass_td else 0,
            )

        rows.append(row)

    # CBS has no End of Game play row; append one once the game reaches final so
    # game_clocks and live_feed treat it as finished until nflverse publishes it.
    if game.get("state") == "post" and rows and rows[-1].get("desc") != "END GAME":
        last = rows[-1]
        rows.append({
            "game_id": game["game_id"],
            "play_id": float(last["play_id"]) + 1.0,
            "season_type": "REG",
            "week": week,
            "time_of_day": last.get("time_of_day"),
            "desc": "END GAME",
            "posteam": None,
            "home_team": game["home"],
            "away_team": game["away"],
            "qtr": max(4, int(last.get("qtr") or 4)),
            "quarter_seconds_remaining": 0.0,
            "game_seconds_remaining": 0.0,
        })

    return rows
