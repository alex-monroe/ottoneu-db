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

# Part 2: indoor against outdoor

## Plan (written 2027-01-01, before any result was computed)

**Question.** Does playing indoors change how many field goal yards a team attempts in
that game?

**Definitions.** *Indoor* = fixed dome or retractable roof closed. *Outdoor* = no roof
or roof open. Neutral-site games are excluded. 2006-2025; 2026 (partial) is a final check.

**Outcomes.** Primary: attempted FG yards per team-game. Secondary: attempts,
opportunity and decision yards. Part 1's decision model was told the roof and weather,
which would hide this effect, so here it is refitted without them.

**Tests.** The comparison is tricky because dome teams play half their games indoors:
"indoor" is mixed up with home field and with who those teams are.

1. *Road games (primary).* Each visiting team against itself in the same season, indoor
   road games against outdoor ones, controlling for the host's defense. No home-field or
   own-stadium confounding. Errors clustered by stadium, because roof belongs to the
   stadium; plus a permutation test that shuffles roof status across stadiums.
2. *All games.* Mixed model with coach, kicker, team-season, opponent-season and stadium
   effects.
3. *Retractable roofs.* Open against closed in the same stadium.
4. *Moves.* Home games of franchises that changed between indoor and outdoor.
5. *Why.* Outdoor games by wind and temperature, and kick rate by field position. If roofs
   matter only by removing weather, indoor should look like a calm, mild day outdoors.

**Decision rule.** Indoor "matters" if test 1 is significant (p < 0.05, both clustered and
permutation) and test 2 agrees in sign and significance.

## Results (2027-01-01)

Reproduce with `just kicker-volume-venue`. 10,270 team-games: 2,742 indoor, 7,528 outdoor.

**Answer.** Yes, by the rule above. The same team attempts about **4 more field goal yards
in an indoor road game** than in an outdoor one (+4.3 on 71, or 6%). The reason is
willingness to try long kicks, not more chances.

### Main tests: indoor minus outdoor, per team-game

| Outcome | Road games, team against itself | p | permutation p | All games, mixed model | p |
|---|---|---|---|---|---|
| **Attempted FG yards** | **+4.3** (0.6 to 8.0) | 0.023 | 0.018 | **+4.7** (2.1 to 7.3) | <0.001 |
| Attempts | +0.07 (-0.03 to 0.16) | 0.16 | 0.20 | +0.07 (0.01 to 0.13) | 0.02 |
| Opportunity yards | -0.4 (-3.4 to 2.6) | 0.79 | 0.60 | -0.9 (-3.0 to 1.1) | 0.37 |
| Decision yards | +3.8 (2.2 to 5.4) | <0.001 | 0.001 | +3.6 (2.0 to 5.1) | <0.001 |
| of which 51+ yards | +3.0 (2.0 to 4.1) | <0.001 | 0.001 | +3.0 (2.0 to 4.0) | <0.001 |
| Made FG yards | +4.8 (1.4 to 8.3) | 0.007 | | +5.1 (2.6 to 7.6) | <0.001 |

### Why: long kicks

| Kick length on 4th down | Kicked, indoor | Kicked, outdoor | Made, indoor | Made, outdoor |
|---|---|---|---|---|
| Under 40 | 76% | 78% | 94% | 94% |
| 40-45 | 84% | 80% | 83% | 80% |
| 46-50 | 76% | 74% | 75% | 71% |
| **51-55** | **62%** | **46%** | 71% | 64% |
| 56-60 | 12% | 7% | 66% | 58% |

### Roof or weather?

Mostly weather. Against a calm, mild outdoor game (wind under 8 mph, 50 F or warmer):

| Condition | Attempted yards | p | Decision yards | p |
|---|---|---|---|---|
| Indoor | +1.9 | 0.10 | +2.1 | 0.001 |
| Wind 8-14 mph | -0.6 | 0.70 | -1.1 | 0.08 |
| Wind 15+ mph | -4.0 | 0.01 | -5.3 | <0.001 |
| 35-49 F | -3.4 | 0.003 | -3.2 | <0.001 |
| Below 35 F | -6.7 | 0.008 | -10.5 | <0.001 |

Wind and cold effects add. A roof is worth about 2 yards over good weather, and 6 to 13
over windy or cold weather.

### Size

One game's total has a noise SD of about 51 yards, so the roof explains well under 1% of
game-to-game variation. Over a season, a team with an indoor home plays about 8
more indoor games (10.3 against 2.1) than one with an outdoor home, worth about 35 to 40
yards (3%). That is
about half of one SD of the coach effect in Part 1.

### Robustness

- Leaving out any one indoor stadium keeps the road effect between 3.3 and 5.1, always
  p < 0.05. Leaving out Denver gives 4.8 (p = 0.01).
- By era the total is +5.2 (p = 0.02) in 2006-2015 and +3.4 (p = 0.22) in 2016-2025. The
  decision effect holds in both (4.6 and 3.1, p <= 0.001).
- 2026 (partial) gives +2.9 with an interval of -19 to 25: no information either way.

### Weaker tests

- *Retractable roofs*: closed beats open by 9.3 yards (1.5 to 17.1, p = 0.02), but all of it
  is opportunity and none is decision (+0.1). That is not the pattern found elsewhere. It
  fits roofs being opened only in good weather, when kicking is no harder; the extra
  opportunity is probably chance, from only 120 open-roof games.
- *Moves*: five franchises changed venue type. Three kicked more at home when indoors, two
  less, with swings of 10 to 49 yards a game. Too noisy to count for or against.

### Limits

- Roof belongs to the stadium, so the real sample is 15 indoor stadiums, not 2,742 games.
  The clustered errors and permutation test account for this.
- Weather readings are missing for about 6% of outdoor games; those are left out of the
  weather table only.
- Weather bands were set before seeing results but not in the written plan.
