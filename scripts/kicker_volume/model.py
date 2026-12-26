"""Shared design for the kicker volume study: controls, random-effect groups, fits."""

from __future__ import annotations

import numpy as np
import pandas as pd

from scripts.kicker_volume.dataset import GAMES_PER_SEASON
from scripts.kicker_volume.mixed import MixedModel

GROUPS = {"coach": "coach", "kicker": "kicker_player_id", "team": "posteam",
          "team_season": "team_season", "opp_season": "opp_season"}


def zscore(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std()


def design(d: pd.DataFrame, offense: str | None = "off_epa",
           covars: tuple[str, ...] = ()) -> tuple[np.ndarray, list[str]]:
    x = pd.get_dummies(d.season, prefix="s", dtype=float)
    for c in ("home", "indoors", "altitude"):
        x[c] = d[c]
    # Missing weather is indoors or unrecorded: neutral values, no effect.
    x["wind"] = d.wind.fillna(d.wind.mean()) - d.wind.mean()
    if offense:
        z = zscore(d[offense])
        x["off"], x["off_sq"] = z, z**2 - (z**2).mean()
    for c in covars:
        x[c] = zscore(d[c])
    return x.to_numpy(), list(x.columns)


def model(d: pd.DataFrame, offense: str | None = "off_epa",
          covars: tuple[str, ...] = ()) -> tuple[MixedModel, list[str]]:
    x, cols = design(d, offense, covars)
    return MixedModel(x, {k: d[v] for k, v in GROUPS.items()}), cols


def offense_sd(fit, cols: list[str], d: pd.DataFrame, offense: str = "off_epa") -> float:
    """SD across team-seasons of the fitted offense contribution, per game."""
    z = zscore(d[offense])
    part = fit.beta[cols.index("off")] * z + fit.beta[cols.index("off_sq")] * z**2
    return float(part.groupby(d.team_season).mean().std())


def per_season(v: float) -> float:
    return v * GAMES_PER_SEASON
