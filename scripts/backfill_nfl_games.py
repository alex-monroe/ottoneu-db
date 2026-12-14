#!/usr/bin/env python3
"""Backfill the NFL schedule (`nfl_games`) from nflverse games.csv.

One row per game: week, kickoff, teams, final score (NULL until played) and the
spread and total. Feeds the schedule and upcoming-matchup panels of the NFL
Teams section (/nfl-teams). Idempotent: upserts on `game_id`, so a re-run
refreshes scores and lines.

`spread_line` keeps nflverse's sign: positive means the HOME team is favored
(see scripts/backfill_vegas_lines.py, which derives implied totals the same way).

Usage:
    just backfill-nfl-games                    # current NFL season
    just backfill-nfl-games --seasons 2025 2026
    just backfill-nfl-games --dry-run
"""

from __future__ import annotations

import argparse
import math
from typing import Any

import pandas as pd

from scripts.backfill_nfl_team_volume import current_nfl_season, expand_seasons
from scripts.backfill_vegas_lines import GAMES_URL
from scripts.config import get_supabase_client

TABLE = "nfl_games"
UPSERT_CONFLICT = "game_id"
BATCH_SIZE = 500

GAMES_USECOLS = [
    "game_id", "season", "game_type", "week", "gameday", "weekday", "gametime",
    "away_team", "away_score", "home_team", "home_score",
    "spread_line", "total_line", "roof", "stadium",
]


def _clean(value: Any) -> Any:
    """NaN -> None so the row serialises as JSON null."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _int_or_none(value: Any) -> int | None:
    value = _clean(value)
    return None if value is None else int(value)


def _float_or_none(value: Any) -> float | None:
    value = _clean(value)
    return None if value is None else float(value)


def _str_or_none(value: Any) -> str | None:
    value = _clean(value)
    return None if value is None else str(value)


def build_game_rows(games_df: pd.DataFrame, seasons: list[int]) -> list[dict[str, Any]]:
    """Turn games.csv rows for ``seasons`` into nfl_games records."""
    df = games_df[games_df["season"].isin(seasons)]
    df = df.dropna(subset=["game_id", "away_team", "home_team"])
    rows: list[dict[str, Any]] = []
    for g in df.to_dict("records"):
        rows.append({
            "game_id": str(g["game_id"]),
            "season": int(g["season"]),
            "week": int(g["week"]),
            "game_type": str(g["game_type"]),
            "gameday": _str_or_none(g.get("gameday")),
            "gametime": _str_or_none(g.get("gametime")),
            "weekday": _str_or_none(g.get("weekday")),
            "away_team": str(g["away_team"]),
            "home_team": str(g["home_team"]),
            "away_score": _int_or_none(g.get("away_score")),
            "home_score": _int_or_none(g.get("home_score")),
            "spread_line": _float_or_none(g.get("spread_line")),
            "total_line": _float_or_none(g.get("total_line")),
            "roof": _str_or_none(g.get("roof")),
            "stadium": _str_or_none(g.get("stadium")),
        })
    return rows


def backfill_nfl_games(supabase, seasons: list[int], dry_run: bool = False) -> int:
    print(f"NFL games backfill — seasons {seasons}, dry run {dry_run}")
    games_df = pd.read_csv(GAMES_URL, usecols=GAMES_USECOLS)
    rows = build_game_rows(games_df, seasons)
    print(f"  {len(rows)} games")
    if not dry_run:
        for i in range(0, len(rows), BATCH_SIZE):
            supabase.table(TABLE).upsert(
                rows[i : i + BATCH_SIZE], on_conflict=UPSERT_CONFLICT
            ).execute()
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seasons", nargs="*", default=[],
        help="Season year(s) or ranges (e.g. '2025 2026' or '2020-2026'). Blank = current season.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Parse without writing")
    args = parser.parse_args()

    seasons = expand_seasons(args.seasons) if args.seasons else [current_nfl_season()]
    backfill_nfl_games(get_supabase_client(), seasons, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
