"""Tests for scripts/kicker_volume. No network: synthetic data only."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from scripts.kicker_volume.dataset import assign_kickers, offense_epa
from scripts.kicker_volume.mixed import MixedModel
from scripts.kicker_volume.venue import road_test


@pytest.fixture(scope="module")
def crossed():
    rng = np.random.default_rng(3)
    n = 3000
    a, b = pd.Series(rng.integers(0, 60, n)), pd.Series(rng.integers(0, 50, n))
    y = 5 + rng.normal(0, 1, 60)[a] + rng.normal(0, 2, n)
    return MixedModel(np.ones((n, 1)), {"a": a, "b": b}).set_y(y)


def test_recovers_planted_effect_and_ignores_the_absent_one(crossed):
    fit = crossed.fit()
    assert fit.sd["a"] == pytest.approx(1.0, abs=0.3)
    assert fit.sd["b"] < 0.25
    assert fit.resid_sd == pytest.approx(2.0, abs=0.1)
    assert crossed.test(fit, "a")["p"] < 0.001
    assert crossed.test(fit, "b", ci=False)["p"] > 0.05


def test_gradient_matches_finite_differences(crossed):
    phi, step = np.array([0.2, 0.05]), 1e-5
    _, grad = crossed._objective(phi)
    for k in range(2):
        d = np.eye(2)[k] * step
        numeric = (crossed._objective(phi + d)[0] - crossed._objective(phi - d)[0]) / (2 * step)
        assert grad[k] == pytest.approx(numeric, rel=1e-3)


def test_offense_epa_leaves_the_game_out():
    plays = pd.DataFrame({
        "season": 2020, "game_id": ["g1", "g1", "g2", "g2"], "posteam": "KC",
        "epa": [1.0, 1.0, -1.0, 0.0], "pass_attempt": 1, "rush_attempt": 0,
        "qb_dropback": 1, "two_point_attempt": 0, "play_type": "pass"})
    got = offense_epa(plays).set_index("game_id")
    assert got.off_epa["g1"] == pytest.approx(-0.5)
    assert got.off_epa["g2"] == pytest.approx(1.0)


def test_game_without_a_kick_takes_the_teams_previous_kicker():
    base = pd.DataFrame({"game_id": ["g1", "g2"], "posteam": "KC", "season": 2020, "week": [1, 2]})
    plays = pd.DataFrame({
        "game_id": ["g1"], "posteam": "KC", "play_id": 1, "field_goal_attempt": 1,
        "extra_point_attempt": 0, "kicker_player_id": "K1", "kicker_player_name": "A.Kicker"})
    assert assign_kickers(plays, base).kicker_player_id.tolist() == ["K1", "K1"]


def test_road_test_ignores_home_field_and_team_quality():
    """Dome teams that kick more, and more at home, must not look like a roof effect."""
    rng = np.random.default_rng(5)
    rows = []
    for team in range(40):
        dome_team = team < 12
        for game in range(200):
            home = game % 2
            stadium = team if home else int(rng.integers(0, 40))
            indoor = float(stadium < 12)
            y = 70 + 15 * dome_team + 10 * home * dome_team + 4 * indoor + rng.normal(0, 10)
            rows.append({"team_season": team, "home": home, "stadium_id": stadium,
                         "indoor": indoor, "opp_def": rng.normal(), "fg_yards": y})
    d = pd.DataFrame(rows)
    naive = d[d.indoor == 1].fg_yards.mean() - d[d.indoor == 0].fg_yards.mean()
    got = road_test(d, ["fg_yards"]).loc["fg_yards"]
    assert naive > 10
    assert got.effect == pytest.approx(4, abs=1.2)
    assert got.lo < 4 < got.hi
