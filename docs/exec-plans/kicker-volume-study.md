# Kicker volume study: coach, offense or kicker?

## Plan (written 2026-12-20, before any result was computed)

**Question.** Is a team's field goal volume driven by its head coach, by how good
its offense is, by who its kicker is, or is it mostly noise?

**Primary outcome.** *Attempted FG yards per team-game*: the sum of kick distance
over every attempt (made, missed, blocked), regular season. Attempts and average
distance are secondary.

**Data.** nflverse play-by-play. 2006-2025 is the analysis sample; 2026 (partial) is
untouched until the final predictive check.

**Offense quality.** EPA per scrimmage play (runs and passes only, so no kick is in
it), averaged over the team's *other* games that season. Leaving the game out stops
one game's stalled drives from counting as both cause and effect. Second measure:
the betting market's implied team total, known before kickoff.

**Tests.**

1. *Ceiling.* Split-half reliability (odd vs even games) of team-season volume. If
   it is near zero, no factor can matter much.
2. *Independent effects.* A mixed model on team-games: season fixed effects, venue
   controls and offense quality, plus crossed random effects for coach, kicker, team
   and team-season. Each factor's size is its SD in yards per 17 games, net of the
   others. The team-season term keeps one hot year from posing as a coach or kicker
   trait.
3. *Mechanism.* Split each game's yards into **opportunity** (what a league-average
   decision-maker would have attempted given the 4th downs faced) and **decision**
   (actual minus that). Offense should work through the first; coach and kicker
   through the second.
4. *Natural experiments.* Consecutive seasons of one team, by whether coach and/or
   kicker stayed; kickers and coaches who changed teams.
5. *Prediction.* Does last season's information on each factor predict next season's
   volume out of sample?

**Validity checks.** The estimator must recover effects planted in simulated data
with the real coach/kicker/team structure, and must not find effects where none
were planted.

**Decision rule.** A factor "matters" if its variance component is significant
(boundary-corrected LRT, p < 0.05) *and* a natural experiment or the out-of-sample
test agrees. Otherwise report it as not distinguishable from noise, with the largest
effect the data still allow.

## Results (2026-12-20)

Reproduce with `just kicker-volume` (tables) and `just kicker-volume --simulate 60`
(estimator check). 10,398 team-games, 640 team-seasons, 2006-2025.

**Answer.** Mostly noise. A team averages about 1,250 attempted yards per 17 games.
Of the season-to-season spread, chance is about 83%. The **coach** is the one factor
that clears the decision rule for total volume. The **kicker** clearly changes whether
long field goals are tried, but that is too small a slice to show up reliably in the
total. **Offense quality** has a real but small, curved effect.

### Size of each factor, net of the others

One SD, per 17 games, with 95% intervals. "Share" is of the modelled variance.

| Factor | Total yards | Share | p | Decision yards | Share | p |
|---|---|---|---|---|---|---|
| Coach | 71 (41-101) | 10% | 0.001 | 48 (35-64) | 17% | <0.001 |
| Kicker | 46 (0-81) | 4% | 0.08 | 52 (38-68) | 19% | <0.001 |
| Offense | 27 | 1% | 0.012 | 18 | 2% | 0.001 |
| Team (franchise) | 0 | 0% | 1.0 | 0 | 0% | 1.0 |
| Other, that season only | 37 | 3% | 0.33 | 44 | 14% | <0.001 |
| Game-to-game noise | 209 | 83% | | 82 | 48% | |

*Decision yards* are attempted yards minus what a typical team would have attempted on
the same 4th downs (distance, score, clock, weather, season).

### Ceiling

Full-season reliability of total yards is 0.15; of opportunity 0.06; of decision yards
0.47. How many chances a team gets is close to random. What it does with them is not.

### Offense: two effects that cancel

Team-seasons by offensive EPA per play:

| Quintile | FG yards/game | Attempts/game | Drives inside the 35 | TD rate on those |
|---|---|---|---|---|
| 1 (worst) | 70.1 | 1.82 | 4.1 | 36% |
| 2 | 73.8 | 1.93 | 4.5 | 39% |
| 3 | 75.5 | 1.98 | 4.8 | 43% |
| 4 | 75.9 | 2.01 | 5.0 | 45% |
| 5 (best) | 71.3 | 1.92 | 5.4 | 51% |

Better offenses reach range more often but score touchdowns instead. The linear term is
nil (t = -0.7); the curve is real (t = -2.9). The market's implied team total gives the
same shape and size.

### Coach against kicker

- Kicker effects sit in 51+ yard decisions (SD 47 yards against the coach's 23).
- Coach effects sit in shorter decisions (SD 28, p < 0.001, against the kicker's 13, p = 0.09).
- Year-to-year correlation of decision yards: 0.37 with both kept (n = 330), 0.35 with a
  new coach and the same kicker (n = 91), 0.23 with the same coach and a new kicker
  (n = 136), 0.10 with both new (n = 51).
- Kickers who changed teams carry decision yards with them (r = 0.21, interval
  0.02-0.38, n = 96) but not total yards (r = -0.03). Coaches who changed teams: r = 0.18
  and 0.22, but only 39 moves, so both intervals include zero.

### Prediction from earlier seasons only

Correlation with the actual season (95% interval):

| Known beforehand | Total yards 2012-2025 | Decision yards 2012-2025 | Total yards 2026 |
|---|---|---|---|
| Coach | 0.14 (0.03-0.22) | 0.25 (0.15-0.34) | 0.39 (0.08-0.67) |
| Kicker | -0.01 (-0.10-0.08) | 0.26 (0.19-0.32) | 0.36 (0.08-0.62) |
| Prior-year offense | -0.01 (-0.12-0.10) | 0.06 (-0.05-0.17) | 0.14 (-0.22-0.43) |

Knowing the coach removes about 2% of the squared error in total yards. 2026 looks far
better, but it is one season of 32 teams; the 14-season figure is the one to use.

### Estimator check

Sixty simulated datasets per scenario, on the real coach/kicker/team structure. With no
effect planted, a factor was wrongly flagged 0-5% of the time, and a pure team effect was
not mistaken for a coach or kicker. A planted coach effect of 70 was detected 87% of the
time. A planted kicker effect of 45 was detected only 32% of the time, so p = 0.08 for the
kicker's total means *unresolved*, not zero.

### Robustness

- The coach effect on total volume survives controlling for defense (70, p = 0.001),
  dropping both Harbaughs and Tucker (57, p = 0.01), and dropping the extreme low coaches
  (60, p = 0.01).
- By era it is 68 (p = 0.01) in 2006-2015 and 51 (p = 0.23) in 2016-2025. Half the data
  is not enough to tell those apart.
- The coach effect on *decisions* is mostly recent: 16 (p = 0.34) in 2006-2015, 59
  (p < 0.001) in 2016-2025, matching the spread of 4th-down aggression.
- Dropping Zuerlein, Aubrey and Janikowski leaves the kicker decision effect intact
  (43, p < 0.001) but takes the kicker total to 17 (p = 0.43).

### Limits

- These are associations. "Coach" includes everything that travels with a coach: staff,
  play-calling, quarterback, roster.
- Coaches and kickers overlap for years, so separation rests on the seasons when one
  changed and the other did not.
- Predictions use the coach and kicker who actually worked that season, not a preseason
  depth chart.
- Coach estimates are shrunk averages; the ranking of individuals is much less certain
  than the existence of an effect.

### Changes from the plan

- Average distance was replaced by splitting decisions at 51 yards, since a game with no
  attempt has no average.
- Defense control, era splits and leave-out checks were added after the first results.
- The first run's optimiser stopped early on some fits (an SD of 0 with p = 0.03). It was
  given exact gradients and everything was rerun; the main estimates did not move.
