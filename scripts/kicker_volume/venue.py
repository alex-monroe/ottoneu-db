#!/usr/bin/env python3
"""Does playing indoors change field goal volume? Part 2 of the kicker volume study.

Plan and results: docs/exec-plans/kicker-volume-study.md. Run: just kicker-volume-venue
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

for _var in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm, t as student_t  # noqa: E402

from scripts.kicker_volume.dataset import (  # noqa: E402
    LAST_FULL_SEASON, PARTIAL_SEASON, SITUATION, expected_kick_yards, load_pbp)
from scripts.kicker_volume.mixed import MixedModel  # noqa: E402
from scripts.kicker_volume.model import GROUPS, zscore  # noqa: E402
from scripts.kicker_volume.study import LONG_YARDLINE, load, show  # noqa: E402

VENUE_INPUTS = ("temp", "wind", "indoors", "altitude")
KEYS = ["game_id", "posteam"]
OUTCOMES = ["fg_yards", "fga", "opportunity", "decision", "decision_long", "decision_short",
            "fg_made_yards", "implied_total"]
RETRACTABLE = ("PHO00", "ATL97", "DAL00", "HOU00", "IND00")
CALM_WIND, WINDY, MILD, COLD = 8, 15, 50, 35
PERMUTATIONS = 2000


def load_venue(cache: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Part 1's team-games, with opportunity/decision from a venue-blind kick model."""
    saved = cache / "venue_games.pkl"
    if saved.exists():
        return pd.read_pickle(saved)
    base = load(cache).drop(columns=["opportunity", "decision", "decision_long", "decision_short"])
    pbp = load_pbp(cache)
    f = expected_kick_yards(pbp, [c for c in SITUATION if c not in VENUE_INPUTS])
    f["decision"] = f.kicked * f.kick_distance.fillna(0) - f.exp_yards
    is_long = f.yardline_100 >= LONG_YARDLINE
    f["decision_long"], f["decision_short"] = f.decision * is_long, f.decision * ~is_long
    agg = f.groupby(KEYS)[["exp_yards", "decision", "decision_long", "decision_short"]].sum()
    base = base.merge(agg.rename(columns={"exp_yards": "opportunity"}).reset_index(), on=KEYS, how="left")
    made = pbp[(pbp.field_goal_attempt == 1) & (pbp.field_goal_result == "made")]
    base = base.merge(made.groupby(KEYS).kick_distance.sum().rename("fg_made_yards").reset_index(),
                      on=KEYS, how="left")
    fill = ["opportunity", "decision", "decision_long", "decision_short", "fg_made_yards"]
    base[fill] = base[fill].fillna(0)
    games = pd.read_csv(cache / "games.csv")[["game_id", "roof", "stadium_id", "location"]]
    base = base.merge(games, on="game_id", how="left")
    base = base[base.location == "Home"].drop(columns="location")
    base["indoor"] = base.roof.isin(["dome", "closed"]).astype(float)
    # Host defense: EPA it allowed in the season's other games.
    allowed = base[["game_id", "season", "defteam", "off_epa_game"]].copy()
    g = allowed.groupby(["season", "defteam"]).off_epa_game
    allowed["opp_def"] = (g.transform("sum") - allowed.off_epa_game) / (g.transform("size") - 1)
    base = base.merge(allowed[["game_id", "defteam", "opp_def"]], on=["game_id", "defteam"], how="left")
    f = f.merge(base[[*KEYS, "indoor", "stadium_id"]], on=KEYS)
    f = f[["season", "game_id", "posteam", "yardline_100", "ydstogo", "kicked", "kick_distance",
           "field_goal_result", "p_kick", "wind", "temp", "indoor", "stadium_id"]]
    pd.to_pickle((base.reset_index(drop=True), f), saved)
    return base.reset_index(drop=True), f


def within(d: pd.DataFrame, y: str, xs: list[str], fe: str, cluster: str) -> pd.DataFrame:
    """OLS with one set of fixed effects and cluster-robust (CR1) errors."""
    d = d.dropna(subset=[y, *xs])
    dm = d[[y, *xs]] - d.groupby(fe)[[y, *xs]].transform("mean")
    x, v = dm[xs].to_numpy(), dm[y].to_numpy()
    bread = np.linalg.inv(x.T @ x)
    beta = bread @ x.T @ v
    score = pd.DataFrame(x * (v - x @ beta)[:, None]).groupby(d[cluster].to_numpy()).sum().to_numpy()
    k = len(score)
    se = np.sqrt(np.diag(bread @ (score.T @ score) @ bread) * k / (k - 1))
    q = student_t.ppf(0.975, k - 1)
    return pd.DataFrame({"effect": beta, "lo": beta - q * se, "hi": beta + q * se,
                         "p": 2 * student_t.sf(np.abs(beta / se), k - 1)}, index=xs)


def road_test(d: pd.DataFrame, outcomes=OUTCOMES) -> pd.DataFrame:
    road = d[d.home == 0]
    rows = {o: {"outdoor_mean": road[road.indoor == 0][o].mean(),
                **within(road, o, ["indoor", "opp_def"], "team_season", "stadium_id").loc["indoor"]}
            for o in outcomes}
    return pd.DataFrame(rows).T


def permutation_p(d: pd.DataFrame, o: str) -> float:
    """Shuffle roof status across stadiums; open-roof games are left out."""
    road = d[(d.home == 0) & (d.roof != "open")].reset_index(drop=True)
    codes, stadiums = pd.factorize(road.stadium_id)
    status = road.groupby("stadium_id").indoor.mean().reindex(stadiums).round().to_numpy()
    fe = pd.factorize(road.team_season)[0]
    n = np.bincount(fe)

    def demean(v):
        return v - (np.bincount(fe, v) / n)[fe]

    z = demean(road.opp_def.to_numpy())
    clean = lambda v: (lambda m: m - z * (z @ m) / (z @ z))(demean(v))
    y = clean(road[o].to_numpy())

    def stat(s):
        x = clean(s[codes])
        return (x @ y) / (x @ x)

    rng = np.random.default_rng(0)
    null = np.array([stat(rng.permutation(status)) for _ in range(PERMUTATIONS)])
    return (1 + (np.abs(null) >= abs(stat(status))).sum()) / (PERMUTATIONS + 1)


def mixed_test(job) -> dict:
    d, o = job
    x = pd.get_dummies(d.season, prefix="s", dtype=float)
    x["home"], x["indoor"] = d.home, d.indoor
    x["altitude"] = d.altitude
    x["off"], x["opp_def"] = zscore(d.off_epa), zscore(d.opp_def)
    x["off_sq"] = x.off**2
    groups = {**{k: d[v] for k, v in GROUPS.items()}, "stadium": d.stadium_id}
    fit = MixedModel(x.to_numpy(), groups).set_y(d[o]).fit()
    i = list(x.columns).index("indoor")
    b, se = fit.beta[i], fit.beta_se[i]
    return {"outcome": o, "effect": b, "lo": b - 1.96 * se, "hi": b + 1.96 * se,
            "p": 2 * norm.sf(abs(b / se)), "stadium_sd": fit.sd["stadium"], "noise_sd": fit.resid_sd}


def retractable(d: pd.DataFrame) -> pd.DataFrame:
    r = d[d.stadium_id.isin(RETRACTABLE)]
    rows = {}
    for o in OUTCOMES:
        rows[o] = {"open_mean": r[r.indoor == 0][o].mean(), "closed_mean": r[r.indoor == 1][o].mean(),
                   **within(r.assign(sh=r.stadium_id + r.home.astype(str)), o, ["indoor"], "sh", "game_id").loc["indoor"]}
    return pd.DataFrame(rows).T


def moves(d: pd.DataFrame) -> pd.DataFrame:
    """Home minus road yards, by venue type, for franchises with 2+ seasons of each."""
    s = d[d.roof != "open"].groupby(["posteam", "team_season", "home"]).agg(
        y=("fg_yards", "mean"), indoor=("indoor", "mean")).reset_index()
    h, r = s[s.home == 1].set_index("team_season"), s[s.home == 0].set_index("team_season")
    h = h.assign(gap=h.y - r.y, kind=np.where(h.indoor > 0.9, "indoor", np.where(h.indoor < 0.1, "outdoor", "mixed")))
    t = h[h.kind != "mixed"].pivot_table(index="posteam", columns="kind", values="gap", aggfunc=["mean", "size"])
    t = t[(t["size"] >= 2).all(axis=1)]
    t.columns = ["_".join(c) for c in t.columns]
    t["difference"] = t.mean_indoor - t.mean_outdoor
    return t


def weather_bands(d: pd.DataFrame) -> pd.DataFrame:
    """Each condition against calm, mild outdoor games; team-season fixed effects."""
    d = d[(d.indoor == 1) | (d.wind.notna() & d.temp.notna())].copy()
    out = d.indoor == 0
    d["windy"] = (out & (d.wind >= WINDY)).astype(float)
    d["breezy"] = (out & d.wind.between(CALM_WIND, WINDY, inclusive="left")).astype(float)
    d["cold"] = (out & (d.temp < COLD)).astype(float)
    d["cool"] = (out & d.temp.between(COLD, MILD, inclusive="left")).astype(float)
    xs = ["indoor", "breezy", "windy", "cool", "cold", "home", "opp_def"]
    rows = []
    for o in ("fg_yards", "fga", "opportunity", "decision", "decision_long", "decision_short"):
        t = within(d, o, xs, "team_season", "stadium_id").iloc[:5]
        rows.append(t.assign(outcome=o, n=d[t.index].sum()))
    return pd.concat(rows).rename_axis("condition").set_index("outcome", append=True).swaplevel()


def kick_rates(f: pd.DataFrame) -> pd.DataFrame:
    """Share of 4th downs kicked and make rate, by kick length."""
    f = f.assign(length=pd.cut(f.yardline_100 + 18, [0, 39, 45, 50, 55, 60, 73],
                               labels=["<40", "40-45", "46-50", "51-55", "56-60", "61+"]),
                 made=np.where(f.kicked == 1, f.field_goal_result == "made", np.nan),
                 where=np.where(f.indoor == 1, "indoor", "outdoor"))
    f["made"] = f.made.astype(float)
    t = f.groupby(["length", "where"], observed=True).agg(
        fourth_downs=("kicked", "size"), kicked=("kicked", "mean"), expected=("p_kick", "mean"), made=("made", "mean"))
    return t.unstack()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=Path(".cache/kicker_volume"))
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    b, f = load_venue(args.cache)
    d = b[b.season <= LAST_FULL_SEASON].reset_index(drop=True)
    show("Raw means per team-game", d.groupby(["home", "indoor"])[OUTCOMES].mean().assign(
        n=d.groupby(["home", "indoor"]).size()))
    show("1. Road games, team against itself", road_test(d))
    for o in ("fg_yards", "fga", "opportunity", "decision", "decision_long"):
        print(f"permutation p, {o}: {permutation_p(d, o):.4f}", flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        show("2. All games, mixed model", pd.DataFrame(pool.map(mixed_test, [(d, o) for o in OUTCOMES])))
    show("3. Retractable roofs, closed minus open", retractable(d))
    show("4. Franchises that changed venue type: home minus road FG yards", moves(d))
    show("5. Conditions against a calm, mild day outdoors", weather_bands(d))
    show("Kick and make rates", kick_rates(f[f.season <= LAST_FULL_SEASON]))
    main3 = ["fg_yards", "opportunity", "decision"]
    for lab, s in (("2006-2015", d[d.season <= 2015]), ("2016-2025", d[d.season > 2015]),
                   ("2026", b[b.season == PARTIAL_SEASON]), ("without Denver", d[d.stadium_id != "DEN00"]),
                   ("fixed domes only", d[~d.stadium_id.isin(RETRACTABLE)])):
        show(f"Road test, {lab}", road_test(s, main3))
    loo = {s: road_test(d[d.stadium_id != s], ["fg_yards"]).loc["fg_yards", ["effect", "p"]]
           for s in d[d.indoor == 1].stadium_id.unique()}
    show("Road test, leaving out each indoor stadium", pd.DataFrame(loo).T)


if __name__ == "__main__":
    main()
