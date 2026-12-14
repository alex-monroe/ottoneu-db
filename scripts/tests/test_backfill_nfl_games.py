"""Unit tests for scripts/backfill_nfl_games.py."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

from scripts.backfill_nfl_games import (
    TABLE,
    UPSERT_CONFLICT,
    backfill_nfl_games,
    build_game_rows,
)


def _games() -> pd.DataFrame:
    return pd.DataFrame([
        {  # played game
            "game_id": "2026_01_DAL_PHI", "season": 2026, "game_type": "REG", "week": 1,
            "gameday": "2026-09-10", "weekday": "Thursday", "gametime": "20:20",
            "away_team": "DAL", "away_score": 20.0, "home_team": "PHI", "home_score": 24.0,
            "spread_line": 7.5, "total_line": 47.5, "roof": "outdoors",
            "stadium": "Lincoln Financial Field",
        },
        {  # upcoming game: no score, no line yet
            "game_id": "2026_15_MIN_CHI", "season": 2026, "game_type": "REG", "week": 15,
            "gameday": "2026-12-20", "weekday": "Sunday", "gametime": "13:00",
            "away_team": "MIN", "away_score": np.nan, "home_team": "CHI", "home_score": np.nan,
            "spread_line": np.nan, "total_line": np.nan, "roof": np.nan, "stadium": "Soldier Field",
        },
        {  # other season, filtered out
            "game_id": "2025_01_X_Y", "season": 2025, "game_type": "REG", "week": 1,
            "gameday": "2025-09-04", "weekday": "Thursday", "gametime": "20:20",
            "away_team": "DAL", "away_score": 1.0, "home_team": "PHI", "home_score": 2.0,
            "spread_line": 1.0, "total_line": 40.0, "roof": "dome", "stadium": "x",
        },
    ])


def test_build_game_rows_filters_season_and_nulls_missing():
    rows = build_game_rows(_games(), [2026])
    assert [r["game_id"] for r in rows] == ["2026_01_DAL_PHI", "2026_15_MIN_CHI"]
    played, upcoming = rows
    assert played["home_score"] == 24 and isinstance(played["home_score"], int)
    assert played["spread_line"] == 7.5
    assert upcoming["away_score"] is None
    assert upcoming["spread_line"] is None
    assert upcoming["roof"] is None
    assert upcoming["week"] == 15


def test_backfill_upserts_on_game_id():
    sb = MagicMock()
    with patch("scripts.backfill_nfl_games.pd.read_csv", return_value=_games()):
        n = backfill_nfl_games(sb, [2026])
    assert n == 2
    sb.table.assert_called_with(TABLE)
    assert sb.table.return_value.upsert.call_args.kwargs["on_conflict"] == UPSERT_CONFLICT


def test_dry_run_writes_nothing():
    sb = MagicMock()
    with patch("scripts.backfill_nfl_games.pd.read_csv", return_value=_games()):
        backfill_nfl_games(sb, [2026], dry_run=True)
    sb.table.assert_not_called()
