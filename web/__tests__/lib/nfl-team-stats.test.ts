import {
  formatEpa,
  formatRecord,
  formatSpread,
  ordinal,
  projectedUsage,
  rankBy,
  summarizeTeams,
  targetShareSeries,
  teamRecord,
  teamSchedule,
  upcomingGames,
} from "@/lib/nfl-team-stats";
import type { NflGame, NflTeamWeekRow, ReceivingGameRow } from "@/lib/types";

function week(team: string, opp: string, w: number, epa: number, plays = 10): NflTeamWeekRow {
  return {
    team, week: w, opponent_team: opp, plays,
    pass_attempts: 6, rush_attempts: 4,
    neutral_pass_attempts: 6, neutral_rush_attempts: 4,
    epa_plays: plays, epa_total: epa, success_plays: Math.round(plays / 2),
    pass_epa_plays: 6, pass_epa_total: epa, rush_epa_plays: 4, rush_epa_total: 0,
  };
}

describe("rankBy", () => {
  it("ranks 1 = best in either direction and leaves nulls unranked", () => {
    expect(rankBy({ A: 0.1, B: 0.3, C: null }, true)).toEqual({ A: 2, B: 1, C: null });
    expect(rankBy({ A: 0.1, B: 0.3 }, false)).toEqual({ A: 1, B: 2 });
  });
});

describe("summarizeTeams", () => {
  const rows = [
    week("KC", "BAL", 1, 2.0),   // KC offense +0.2/play
    week("BAL", "KC", 1, -1.0),  // BAL offense −0.1/play → KC defense −0.1 allowed
    week("KC", "DEN", 2, 0.0),
    week("DEN", "KC", 2, 0.5),
  ];
  const byTeam = Object.fromEntries(summarizeTeams(rows).map((s) => [s.team, s]));

  it("averages offense per play across games", () => {
    expect(byTeam.KC.games).toBe(2);
    expect(byTeam.KC.offEpa).toBeCloseTo(0.1);
    expect(byTeam.KC.playsPerGame).toBe(10);
    expect(byTeam.KC.neutralPassRate).toBeCloseTo(0.6);
  });

  it("builds defense from opponents' offensive rows", () => {
    // BAL −1.0 and DEN +0.5 over 20 plays → −0.025 allowed
    expect(byTeam.KC.defEpa).toBeCloseTo(-0.025);
    expect(byTeam.BAL.defEpa).toBeCloseTo(0.2);
  });

  it("ranks defense lower-is-better", () => {
    // allowed: KC −0.025, DEN 0.0, BAL 0.2
    expect(byTeam.KC.ranks.defEpa).toBe(1);
    expect(byTeam.BAL.ranks.defEpa).toBe(3);
    // offense: KC 0.1, DEN 0.05, BAL −0.1
    expect(byTeam.KC.ranks.offEpa).toBe(1);
    expect(byTeam.BAL.ranks.offEpa).toBe(3);
  });

  it("returns null EPA when no EPA has been ingested", () => {
    const s = summarizeTeams([{ ...week("KC", "BAL", 1, 0), epa_plays: 0 }])[0];
    expect(s.offEpa).toBeNull();
    expect(s.ranks.offEpa).toBeNull();
  });
});

describe("teamSchedule", () => {
  const g: NflGame = {
    game_id: "g1", season: 2026, week: 15, game_type: "REG",
    gameday: "2026-12-20", gametime: "13:00",
    away_team: "MIN", home_team: "CHI",
    away_score: null, home_score: null,
    spread_line: 3, total_line: 44,
  };

  it("flips the home-favored spread into each side's sportsbook line", () => {
    const [chi] = teamSchedule([g], "CHI");
    expect(chi.home).toBe(true);
    expect(chi.opponent).toBe("MIN");
    expect(chi.spread).toBe(-3);
    expect(chi.impliedTotal).toBe(23.5);
    const [min] = teamSchedule([g], "MIN");
    expect(min.spread).toBe(3);
    expect(min.impliedTotal).toBe(20.5);
  });

  it("maps scores to for/against and leaves no-line games null", () => {
    const played = { ...g, home_score: 27, away_score: 20, spread_line: null };
    const [min] = teamSchedule([played], "MIN");
    expect(min.pointsFor).toBe(20);
    expect(min.pointsAgainst).toBe(27);
    expect(min.impliedTotal).toBeNull();
  });
});

describe("targetShareSeries", () => {
  const r = (playerId: string, week: number, targets: number, airYards = targets * 10): ReceivingGameRow => ({
    playerId, ottoneuId: null, name: playerId, position: "WR", week, targets, airYards,
  });

  it("rolls Σtargets / Σteam targets over the last three games played", () => {
    const rows = [
      r("A", 1, 5), r("B", 1, 5),
      r("A", 2, 8), r("B", 2, 2),
      r("A", 3, 2), r("B", 3, 8),
      // A misses week 4; B alone
      r("B", 4, 10),
      r("A", 5, 10), r("B", 5, 0),
    ];
    const A = targetShareSeries(rows).find((s) => s.playerId === "A")!;
    expect(A.points.map((p) => p.week)).toEqual([1, 2, 3, 5]);
    expect(A.points[0].share3).toBeNull();
    expect(A.points[2].share3).toBeCloseTo(15 / 30);
    // window = weeks 2, 3, 5 (games played), reaching back across the absence
    expect(A.points[3].share3).toBeCloseTo(20 / 30);
    expect(A.points[3].wopr3).toBeCloseTo(1.5 * (20 / 30) + 0.7 * (200 / 300));
    expect(A.points[3].share).toBeCloseTo(1);
    // season to date covers only the games he played (weeks 1, 2, 3, 5)
    expect(A.seasonShares.share).toBeCloseTo(25 / 40);
    expect(A.seasonShares.wopr).toBeCloseTo(1.5 * (25 / 40) + 0.7 * (250 / 400));
    expect(A.projected).toBeNull();
  });

  it("drops players with no targets and sorts by season targets", () => {
    const s = targetShareSeries([r("A", 1, 3), r("B", 1, 0), r("C", 1, 7)]);
    expect(s.map((x) => x.playerId)).toEqual(["C", "A"]);
  });
});

describe("projectedUsage", () => {
  it("reads the model's prior share features from JSON text or an object", () => {
    const fv = { target_share_raw: 0.29, air_yards_share_raw: 0.36, wopr_raw: 0.68, age_curve: -0.6 };
    expect(projectedUsage(JSON.stringify(fv))).toEqual({ share: 0.29, airShare: 0.36, wopr: 0.68 });
    expect(projectedUsage(fv)).toEqual({ share: 0.29, airShare: 0.36, wopr: 0.68 });
  });

  it("is null when the player has no usage prior", () => {
    expect(projectedUsage({ target_share_raw: null, age_curve: 1 })).toBeNull();
    expect(projectedUsage(null)).toBeNull();
    expect(projectedUsage("not json")).toBeNull();
  });

  it("keeps the features it has", () => {
    expect(projectedUsage({ target_share_raw: 0.2 })).toEqual({ share: 0.2, airShare: null, wopr: null });
  });
});

describe("record, upcoming and formatting", () => {
  const g = (week: number, pf: number | null, pa: number | null) => ({
    gameId: `g${week}`, week, gameday: null, gametime: null, opponent: "X", home: true,
    pointsFor: pf, pointsAgainst: pa, spread: null, total: null, impliedTotal: null,
  });
  const games = [g(1, 20, 17), g(2, 10, 24), g(3, 13, 13), g(5, null, null), g(4, null, null)];

  it("counts wins, losses and ties from played games only", () => {
    const r = teamRecord(games);
    expect(r).toEqual({ wins: 1, losses: 1, ties: 1 });
    expect(formatRecord(r)).toBe("1-1-1");
    expect(formatRecord({ wins: 9, losses: 4, ties: 0 })).toBe("9-4");
  });

  it("lists unplayed games soonest first", () => {
    expect(upcomingGames(games).map((x) => x.week)).toEqual([4, 5]);
    expect(upcomingGames(games, 1).map((x) => x.week)).toEqual([4]);
  });

  it("formats EPA, spreads and ordinals", () => {
    expect(formatEpa(0.123)).toBe("+0.12");
    expect(formatEpa(-0.04)).toBe("−0.04");
    expect(formatEpa(null)).toBe("—");
    expect(formatEpa(-0.004)).toBe("0.00");
    expect(formatSpread(-3.5)).toBe("−3.5");
    expect(formatSpread(7)).toBe("+7");
    expect(formatSpread(0)).toBe("PK");
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 32].map(ordinal)).toEqual(
      ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "32nd"],
    );
  });
});
