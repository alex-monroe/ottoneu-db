"""Team-game dataset for the kicker volume study (docs/exec-plans/kicker-volume-study.md).

One row per team per regular-season game: attempted field goal yards, who kicked,
who coached, how good the offense was, and the split of the yards into opportunity
(what a league-average decision-maker would have attempted on the same 4th downs)
and decision (the rest). Reads nflverse files only; no database.
"""

from __future__ import annotations

from pathlib import Path
import urllib.request

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold

RELEASES = "https://github.com/nflverse/nflverse-data/releases/download"
FIRST_SEASON = 2006
LAST_FULL_SEASON = 2025
PARTIAL_SEASON = 2026
GAMES_PER_SEASON = 17
# Snap-to-kick distance: 10 yards of end zone plus the hold, about 8 yards back.
KICK_OFFSET = 18
# Beyond this no one attempts a field goal except at the end of a half.
MAX_YARDLINE = 55

COLS = [
    "game_id", "play_id", "season", "week", "season_type", "home_team", "away_team",
    "posteam", "defteam", "home_coach", "away_coach", "play_type", "down", "ydstogo",
    "yardline_100", "field_goal_attempt", "field_goal_result", "extra_point_attempt", "kick_distance",
    "kicker_player_id", "kicker_player_name", "epa", "pass_attempt", "rush_attempt",
    "qb_dropback", "two_point_attempt", "score_differential", "half_seconds_remaining",
    "game_seconds_remaining", "qtr", "fixed_drive", "fixed_drive_result", "roof", "temp", "wind",
]
SITUATION = [
    "yardline_100", "ydstogo", "score_differential", "half_seconds_remaining",
    "game_seconds_remaining", "qtr", "season", "temp", "wind", "indoors", "altitude",
]


def fetch(cache: Path, url: str, name: str) -> Path:
    path = cache / name
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "nfl-research"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            path.write_bytes(resp.read())
    return path


def load_pbp(cache: Path) -> pd.DataFrame:
    frames = []
    for season in range(FIRST_SEASON, PARTIAL_SEASON + 1):
        path = fetch(cache, f"{RELEASES}/pbp/play_by_play_{season}.parquet",
                     f"pbp_{season}.parquet")
        df = pd.read_parquet(path, columns=COLS)
        frames.append(df[(df.season_type == "REG") & df.posteam.notna() & (df.posteam != "")])
    pbp = pd.concat(frames, ignore_index=True)
    pbp["indoors"] = pbp.roof.isin(["dome", "closed"]).astype(float)
    pbp["altitude"] = (pbp.home_team == "DEN").astype(float)
    return pbp


def expected_kick_yards(pbp: pd.DataFrame, inputs: list[str] = SITUATION) -> pd.DataFrame:
    """Every 4th down in range, with the cross-fitted chance a typical team kicks.

    The model sees the situation, never the team, coach or kicker; folds are whole
    games, so a play is never scored by a model that saw its own game.
    """
    fourth = pbp[
        (pbp.down == 4)
        & (pbp.yardline_100 <= MAX_YARDLINE)
        & pbp.play_type.isin(["field_goal", "punt", "pass", "run"])
    ].copy()
    y = (fourth.field_goal_attempt == 1).astype(int).to_numpy()
    x = fourth[inputs].astype(float).to_numpy()
    p = np.zeros(len(fourth))
    for train, test in GroupKFold(10).split(x, y, fourth.game_id):
        model = HistGradientBoostingClassifier(
            max_iter=250, learning_rate=0.06, max_leaf_nodes=24, min_samples_leaf=80,
        ).fit(x[train], y[train])
        p[test] = model.predict_proba(x[test])[:, 1]
    fourth["kicked"] = y
    fourth["p_kick"] = p
    fourth["exp_yards"] = p * (fourth.yardline_100 + KICK_OFFSET)
    return fourth


def offense_epa(pbp: pd.DataFrame) -> pd.DataFrame:
    """Scrimmage EPA per play: same game, and over the season's other games."""
    s = pbp[
        pbp.epa.notna()
        & ((pbp.pass_attempt == 1) | (pbp.rush_attempt == 1) | (pbp.qb_dropback == 1))
        & (pbp.two_point_attempt != 1)
        & pbp.play_type.isin(["pass", "run"])
    ]
    g = s.groupby(["season", "game_id", "posteam"]).epa.agg(["sum", "count"]).reset_index()
    tot = g.groupby(["season", "posteam"])[["sum", "count"]].transform("sum")
    g["off_epa_game"] = g["sum"] / g["count"]
    g["off_epa"] = (tot["sum"] - g["sum"]) / (tot["count"] - g["count"])
    return g[["game_id", "posteam", "off_epa", "off_epa_game"]]


def assign_kickers(pbp: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    """The kicker with the most FG+XP tries that game; if none, the team's nearest game."""
    k = pbp[((pbp.field_goal_attempt == 1) | (pbp.extra_point_attempt == 1))
            & pbp.kicker_player_id.notna() & (pbp.kicker_player_id != "")]
    n = (k.groupby(["game_id", "posteam", "kicker_player_id"])
         .agg(n=("play_id", "size"), kicker_name=("kicker_player_name", "first"))
         .reset_index().sort_values("n", ascending=False)
         .drop_duplicates(["game_id", "posteam"]))
    out = base.merge(n.drop(columns="n"), on=["game_id", "posteam"], how="left")
    out = out.sort_values(["posteam", "season", "week"])
    cols = ["kicker_player_id", "kicker_name"]
    grp = out.groupby(["posteam", "season"])[cols]
    out[cols] = grp.ffill()
    out[cols] = out.groupby(["posteam", "season"])[cols].bfill()
    return out


def build(cache: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    pbp = load_pbp(cache)
    keys = ["game_id", "posteam"]
    base = pbp.groupby(["season", "week", *keys]).agg(
        defteam=("defteam", "first"), home_team=("home_team", "first"),
        home_coach=("home_coach", "first"), away_coach=("away_coach", "first"),
        indoors=("indoors", "first"), altitude=("altitude", "first"),
        wind=("wind", "first"), temp=("temp", "first"),
        drives=("fixed_drive", "nunique"),
    ).reset_index()
    base["home"] = (base.posteam == base.home_team).astype(float)
    base["coach"] = np.where(base.home == 1, base.home_coach, base.away_coach)
    base = base.drop(columns=["home_coach", "away_coach", "home_team"])

    fg = pbp[pbp.field_goal_attempt == 1].groupby(keys).agg(
        fga=("play_id", "size"), fg_yards=("kick_distance", "sum")).reset_index()
    base = base.merge(fg, on=keys, how="left").fillna({"fga": 0, "fg_yards": 0})
    base = base.merge(offense_epa(pbp), on=keys, how="left")

    fourth = expected_kick_yards(pbp)
    opp = fourth.groupby(keys).agg(
        opportunity=("exp_yards", "sum"), exp_fga=("p_kick", "sum"),
        fourth_in_range=("p_kick", "size")).reset_index()
    kicked = fourth[fourth.kicked == 1].groupby(keys).kick_distance.sum().rename("fourth_yards")
    base = base.merge(opp, on=keys, how="left").merge(kicked.reset_index(), on=keys, how="left")
    fill = ["opportunity", "exp_fga", "fourth_in_range", "fourth_yards"]
    base[fill] = base[fill].fillna(0)
    base["decision"] = base.fourth_yards - base.opportunity
    # Kicks on downs 1-3: clock-driven, end of a half.
    base["clock_yards"] = base.fg_yards - base.fourth_yards

    base = assign_kickers(pbp, base)
    games = pd.read_csv(fetch(cache, f"{RELEASES}/schedules/games.csv", "games.csv"))
    games = games[["game_id", "spread_line", "total_line"]]
    base = base.merge(games, on="game_id", how="left")
    sign = np.where(base.home == 1, 1, -1)
    base["implied_total"] = (base.total_line + sign * base.spread_line) / 2
    base["team_season"] = base.posteam + base.season.astype(str)
    base["opp_season"] = base.defteam + base.season.astype(str)

    fourth = fourth.merge(base[[*keys, "coach", "kicker_player_id", "kicker_name",
                                "team_season", "off_epa"]], on=keys, how="left")
    return base.reset_index(drop=True), fourth
