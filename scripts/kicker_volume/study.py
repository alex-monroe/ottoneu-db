#!/usr/bin/env python3
"""Is field goal volume the coach, the offense, the kicker, or noise?

Plan, results and interpretation: docs/exec-plans/kicker-volume-study.md.

    just kicker-volume            # downloads ~450 MB of play-by-play on first run
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

# The pool is threads (BLAS releases the GIL), so one BLAS thread each; must be set before numpy loads.
for _var in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import chi2  # noqa: E402

from scripts.kicker_volume.dataset import (  # noqa: E402
    GAMES_PER_SEASON, LAST_FULL_SEASON, PARTIAL_SEASON, build, load_pbp)
from scripts.kicker_volume.mixed import Fit  # noqa: E402
from scripts.kicker_volume.model import GROUPS, design, model, offense_sd, per_season  # noqa: E402

LONG_YARDLINE = 33   # a kick from here is 51+ yards
RANGE_YARDLINE = 35  # a drive that gets here has a realistic field goal
OUTCOMES = {
    "fg_yards": "Attempted FG yards", "fga": "Attempts",
    "opportunity": "Opportunity yards", "decision": "Decision yards",
    "decision_long": "Decision, 51+ yd", "decision_short": "Decision, under 51 yd",
}
MIN_GAMES = 8
BOOT = 2000
SIM_NOISE = 50.0  # yards per game, close to the real residual


def add_splits(base: pd.DataFrame, fourth: pd.DataFrame) -> pd.DataFrame:
    f = fourth.assign(res=fourth.kicked * fourth.kick_distance.fillna(0) - fourth.exp_yards)
    is_long = f.yardline_100 >= LONG_YARDLINE
    for name, mask in (("decision_long", is_long), ("decision_short", ~is_long)):
        s = f[mask].groupby(["game_id", "posteam"]).res.sum().rename(name)
        base = base.merge(s.reset_index(), on=["game_id", "posteam"], how="left")
        base[name] = base[name].fillna(0)
    return base


def reliability(d: pd.DataFrame, reps: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    rows = {}
    for o in OUTCOMES:
        a = d[o] - d.groupby("season")[o].transform("mean")
        r = []
        for _ in range(reps):
            half = pd.Series(rng.random(len(d))).groupby(d.team_season).rank(pct=True) <= 0.5
            x, y = (a[m].groupby(d.team_season[m]).mean() for m in (half, ~half))
            r.append(np.corrcoef(x, y.reindex(x.index))[0, 1])
        r = np.mean(r)
        season = a.groupby(d.team_season).mean()
        rows[o] = {"full_season_reliability": 2 * r / (1 + r), "sd_per_season": per_season(season.std())}
    return pd.DataFrame(rows).T


def fit_outcome(job) -> tuple[list[dict], Fit]:
    d, o, offense, ci, covars = job
    m, cols = model(d, offense, covars=covars)
    fit = m.set_y(d[o]).fit()
    rows = []
    for name in ("coach", "kicker", "team", "team_season"):
        t = m.test(fit, name, ci=ci and name in ("coach", "kicker"))
        rows.append({"outcome": o, "factor": name, "p": t["p"],
                     **{k: per_season(t[k]) for k in ("sd", "lo", "hi") if k in t}})
    if offense:
        i, j = cols.index("off"), cols.index("off_sq")
        rows.append({"outcome": o, "factor": "offense", "p": wald(fit, [i, j]),
                     "sd": per_season(offense_sd(fit, cols, d, offense)),
                     "t_linear": fit.beta[i] / fit.beta_se[i], "t_curve": fit.beta[j] / fit.beta_se[j]})
    rows.append({"outcome": o, "factor": "noise", "sd": fit.resid_sd * np.sqrt(GAMES_PER_SEASON)})
    return rows, fit


def wald(fit: Fit, idx: list[int]) -> float:
    b, v = fit.beta[idx], fit.beta_cov[np.ix_(idx, idx)]
    return float(chi2.sf(b @ np.linalg.solve(v, b), len(idx)))


def variance_components(pool, d: pd.DataFrame, offense: str | None = "off_epa",
                        outcomes=tuple(OUTCOMES), ci: bool = True, covars=()):
    jobs = [(d, o, offense, ci, covars) for o in outcomes]
    out = list(pool.map(fit_outcome, jobs))
    table = pd.DataFrame([r for rows, _ in out for r in rows]).set_index(["outcome", "factor"])
    return table, {o: fit for o, (_, fit) in zip(outcomes, out)}


def offense_channels(d: pd.DataFrame) -> pd.DataFrame:
    """Offense quintiles at team-season level: why good offenses do not kick more."""
    a = d.assign(**{o: d[o] - d.groupby("season")[o].transform("mean") + d[o].mean()
                    for o in ("fg_yards", "fga", "opportunity", "decision", "trips", "trip_td")})
    t = a.groupby("team_season")[["off_epa_game", "fg_yards", "fga", "opportunity", "decision",
                                  "trips", "trip_td"]].mean()
    t["td_rate"] = t.trip_td / t.trips
    t["quintile"] = pd.qcut(t.off_epa_game, 5, labels=range(1, 6))
    return t.groupby("quintile", observed=True).mean()


def adjusted(d: pd.DataFrame, o: str) -> pd.Series:
    """Outcome with season, venue and offense removed."""
    x, _ = design(d)
    y = d[o].to_numpy()
    return pd.Series(y - x @ np.linalg.lstsq(x, y, rcond=None)[0], index=d.index)


def boot_corr(x, y, cluster) -> tuple[float, float, float]:
    rng = np.random.default_rng(0)
    x, y = np.asarray(x), np.asarray(y)
    codes, u = pd.factorize(pd.Series(cluster).to_numpy())
    members = [np.flatnonzero(codes == k) for k in range(len(u))]
    s = []
    for _ in range(BOOT):
        i = np.concatenate([members[k] for k in rng.integers(0, len(u), len(u))])
        s.append(np.corrcoef(x[i], y[i])[0, 1])
    return np.corrcoef(x, y)[0, 1], *np.percentile(s, [2.5, 97.5])


def natural_experiments(d: pd.DataFrame, o: str) -> pd.DataFrame:
    d = d.assign(a=adjusted(d, o))
    s = d.groupby(["season", "posteam"]).agg(
        a=("a", "mean"), coach=("coach", lambda v: v.mode()[0]),
        kicker=("kicker_player_id", lambda v: v.mode()[0])).reset_index()
    nxt = s.assign(season=s.season - 1)
    p = s.merge(nxt, on=["season", "posteam"], suffixes=("", "_n"))
    same_c, same_k = p.coach == p.coach_n, p.kicker == p.kicker_n
    rows = []

    def add(label, x, y, cl):
        r, lo, hi = boot_corr(x, y, cl)
        rows.append({"comparison": label, "n": len(x), "r": r, "lo": lo, "hi": hi})

    for lab, mask in (("same coach, same kicker", same_c & same_k),
                      ("same coach, new kicker", same_c & ~same_k),
                      ("new coach, same kicker", ~same_c & same_k),
                      ("new coach, new kicker", ~same_c & ~same_k)):
        add(lab, p.a[mask], p.a_n[mask], p.posteam[mask])

    # Movers: a person's whole stint with one team against their stint with another.
    for lab, col in (("kicker who changed teams", "kicker_player_id"), ("coach who changed teams", "coach")):
        g = d.groupby([col, "posteam"]).agg(a=("a", "mean"), n=("a", "size"), first=("season", "min")).reset_index()
        g = g[g.n >= MIN_GAMES].sort_values([col, "first"])
        g["next"] = g.groupby(col).a.shift(-1)
        g = g[g.next.notna()]
        add(lab, g.a, g.next, g[col])

    return pd.DataFrame(rows)


def off_terms(q: pd.DataFrame) -> np.ndarray:
    return np.column_stack([np.ones(len(q)), q.off_prior, q.off_prior**2])


def forecast_season(job) -> pd.DataFrame:
    b, o, s = job
    tr, te = b[b.season < s].reset_index(drop=True), b[b.season == s]
    m, _ = model(tr, "off_epa")
    fit = m.set_y(tr[o]).fit()
    known = tr[tr.off_prior.notna()]
    ya = known[o] - known.groupby("season")[o].transform("mean")
    beta = np.linalg.lstsq(off_terms(known), ya, rcond=None)[0]
    return pd.DataFrame({
        "season": s, "posteam": te.posteam, "y": te[o] - te[o].mean(),
        "coach": te.coach.map(fit.blup["coach"]).fillna(0),
        "kicker": te.kicker_player_id.map(fit.blup["kicker"]).fillna(0),
        "team": te.posteam.map(fit.blup["team"]).fillna(0),
        "offense": off_terms(te) @ beta})


def prediction(pool, b: pd.DataFrame, o: str) -> pd.DataFrame:
    """Forecast each team-game from information available before the season.

    Every season is scored by effects estimated on earlier seasons only.
    """
    prior = b.groupby(["season", "posteam"]).off_epa_game.mean().reset_index()
    prior["season"] += 1
    b = b.merge(prior.rename(columns={"off_epa_game": "off_prior"}), on=["season", "posteam"], how="left")
    jobs = [(b, o, s) for s in range(2012, PARTIAL_SEASON + 1)]
    p = pd.concat(pool.map(forecast_season, jobs))
    p["coach + kicker"] = p.coach + p.kicker
    p["all"] = p.coach + p.kicker + p.team + p.offense
    preds = ["coach", "kicker", "team", "offense", "coach + kicker", "all"]
    return p.groupby(["season", "posteam"])[["y", *preds]].mean().reset_index()


def score_prediction(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in [c for c in p.columns if c not in ("season", "posteam", "y")]:
        f = p[c] - p.groupby("season")[c].transform("mean")
        if f.std() < 1e-9:
            rows.append({"predictor": c, "r": np.nan, "mse_gain_pct": 0.0})
            continue
        r, lo, hi = boot_corr(f, p.y, p.posteam)
        gain = 1 - ((p.y - f) ** 2).sum() / (p.y**2).sum()
        rows.append({"predictor": c, "r": r, "lo": lo, "hi": hi, "mse_gain_pct": 100 * gain})
    return pd.DataFrame(rows)


def load(cache: Path) -> pd.DataFrame:
    saved = cache / "team_games.pkl"
    if saved.exists():
        return pd.read_pickle(saved)
    base, fourth = build(cache)
    base = add_splits(base, fourth)
    pbp = load_pbp(cache)
    drives = pbp[pbp.down.notna()].groupby(["game_id", "posteam", "fixed_drive"]).agg(
        best=("yardline_100", "min"), td=("fixed_drive_result", lambda v: (v == "Touchdown").any())).reset_index()
    drives["trips"] = drives.best <= RANGE_YARDLINE
    drives["trip_td"] = drives.trips & drives.td
    base = base.merge(drives.groupby(["game_id", "posteam"])[["trips", "trip_td"]].sum().reset_index(),
                      on=["game_id", "posteam"], how="left").fillna({"trips": 0, "trip_td": 0})
    base.to_pickle(saved)
    return base


def robustness(pool, d: pd.DataFrame) -> pd.DataFrame:
    """Do the coach and kicker effects survive other samples and controls?"""
    # Defense quality: scrimmage EPA allowed in the season's other games.
    opp = d[["game_id", "defteam", "off_epa_game"]].rename(
        columns={"defteam": "posteam", "off_epa_game": "def_game"})
    d = d.merge(opp, on=["game_id", "posteam"], how="left")
    g = d.groupby("team_season").def_game
    d["def_epa"] = (g.transform("sum") - d.def_game) / (g.transform("size") - 1)
    samples = {
        "2006-2015": (d[d.season <= 2015], ()), "2016-2025": (d[d.season > 2015], ()),
        "control defense": (d, ("def_epa",)),
        "no Harbaughs, no Tucker": (d[~d.coach.str.contains("Harbaugh") & (d.kicker_name != "J.Tucker")], ()),
        "no Staley, Campbell, Whisenhunt": (d[~d.coach.isin(["Brandon Staley", "Dan Campbell", "Ken Whisenhunt"])], ()),
        "no Zuerlein, Aubrey, Janikowski": (d[~d.kicker_name.isin(["G.Zuerlein", "B.Aubrey", "S.Janikowski"])], ()),
    }
    jobs, labels = [], []
    for lab, (s, cov) in samples.items():
        for o in ("fg_yards", "decision"):
            jobs.append((s.reset_index(drop=True), o, "off_epa", False, cov))
            labels.append(lab)
    rows = []
    for lab, (r, _) in zip(labels, pool.map(fit_outcome, jobs)):
        r = {x["factor"]: x for x in r}
        rows.append({"sample": lab, "outcome": r["coach"]["outcome"],
                     **{f"{k}_{m}": r[k][m] for k in ("coach", "kicker", "offense") for m in ("sd", "p")}})
    return pd.DataFrame(rows).set_index(["outcome", "sample"]).sort_index()


def simulate_one(job) -> dict:
    """Plant known effects in the real coach/kicker/team structure and re-estimate."""
    d, truth, seed = job
    rng = np.random.default_rng(seed)
    y = rng.normal(0, SIM_NOISE, len(d))
    for k, col in GROUPS.items():
        codes, levels = pd.factorize(d[col])
        y += rng.normal(0, truth.get(k, 0) / GAMES_PER_SEASON, len(levels))[codes]
    m, _ = model(d)
    fit = m.set_y(y).fit()
    out = {}
    for k in ("coach", "kicker"):
        out[f"{k}_est"] = per_season(fit.sd[k])
        out[f"{k}_reject"] = m.test(fit, k, ci=False)["p"] < 0.05
    return out


def calibration(pool, d: pd.DataFrame, reps: int, only: int | None = None) -> pd.DataFrame:
    base = {"team_season": 40, "opp_season": 60}
    scenarios = {"no coach/kicker effect": base, "team effect only (60)": {**base, "team": 60},
                 "coach 70, kicker 0": {**base, "coach": 70}, "coach 0, kicker 45": {**base, "kicker": 45},
                 "coach 0, kicker 70": {**base, "kicker": 70}}
    if only is not None:
        scenarios = dict([list(scenarios.items())[only]])
    slim = d[["season", "home", "indoors", "altitude", "wind", "off_epa", *GROUPS.values()]]
    jobs = [(slim, t, i) for t in scenarios.values() for i in range(reps)]
    res = list(pool.map(simulate_one, jobs))
    return pd.DataFrame({lab: pd.DataFrame(res[i * reps:(i + 1) * reps]).astype(float).mean()
                         for i, lab in enumerate(scenarios)}).T


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=Path(".cache/kicker_volume"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 3))
    ap.add_argument("--simulate", type=int, metavar="REPS", help="run only the estimator check")
    ap.add_argument("--scenario", type=int, choices=range(5), help="with --simulate: just this one")
    args = ap.parse_args()
    b = load(args.cache)
    d = b[b.season <= LAST_FULL_SEASON].reset_index(drop=True)
    with ThreadPoolExecutor(args.workers) as pool:
        if args.simulate:
            show("Estimator check on planted effects", calibration(
                pool, d, args.simulate, args.scenario))
        else:
            report(pool, b, d)


def show(title: str, table) -> None:
    print(f"\n## {title}\n{table.round(3).to_string()}", flush=True)


def report(pool, b: pd.DataFrame, d: pd.DataFrame) -> None:
    show("Reliability", reliability(d))
    vc, fits = variance_components(pool, d)
    show("Effect sizes (SD per 17 games)", vc)
    show("Without offense control", variance_components(
        pool, d, None, ("fg_yards", "decision"), False)[0])
    show("Offense = implied team total", variance_components(
        pool, d, "implied_total", ("fg_yards", "opportunity"), False)[0])
    show("Robustness", robustness(pool, d))
    show("Offense quintiles", offense_channels(d))
    for o in ("fg_yards", "decision"):
        show(f"Natural experiments: {o}", natural_experiments(d, o).set_index("comparison"))
        p = prediction(pool, b, o)
        show(f"Out-of-sample 2012-2025: {o}", score_prediction(p[p.season < PARTIAL_SEASON]))
        show(f"Out-of-sample 2026: {o}", score_prediction(p[p.season == PARTIAL_SEASON]))
    names = d.groupby("kicker_player_id").kicker_name.first()
    for o in ("fg_yards", "decision", "decision_long", "decision_short"):
        for g in ("coach", "kicker"):
            u = per_season(fits[o].blup[g]).sort_values()
            if g == "kicker":
                u.index = u.index.map(names)
            show(f"{o}: {g} estimates, lowest and highest", pd.concat([u.head(6), u.tail(6)]))


if __name__ == "__main__":
    main()
