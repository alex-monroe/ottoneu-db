/**
 * Tests for matchup-lineups live score & worm loaders (`fetchLiveTotals`,
 * `fetchScoreSnapshots`) across both live play-by-play sources (`cbs` and `espn`).
 */

type QueryResult = { data: unknown; error: null | { message: string } };

const mockState = {
  liveCheckQueue: [] as QueryResult[],
  latestRowQueue: [] as QueryResult[],
  fetchAllRowsQueue: [] as Record<string, unknown>[][],
};

function makeBuilder(table: string) {
  let selectCols = "";
  let inSourceFilter: unknown[] | null = null;
  let seqDesc = false;

  const builder = {
    select(cols: string) {
      selectCols = cols;
      return builder;
    },
    eq() {
      return builder;
    },
    in(col: string, values: unknown[]) {
      if (col === "source") inSourceFilter = values;
      return builder;
    },
    order(_col: string, opts?: { ascending?: boolean }) {
      if (opts && opts.ascending === false) seqDesc = true;
      return builder;
    },
    limit() {
      if (table === "matchup_score_plays" && selectCols === "game_id" && inSourceFilter) {
        return Promise.resolve(mockState.liveCheckQueue.shift() ?? { data: [], error: null });
      }
      return builder;
    },
    maybeSingle() {
      if (table === "matchup_score_plays" && seqDesc) {
        return Promise.resolve(mockState.latestRowQueue.shift() ?? { data: null, error: null });
      }
      return Promise.resolve({ data: null, error: null });
    },
  };
  return builder;
}

jest.mock("@/lib/supabase", () => ({
  supabase: {
    from: (table: string) => makeBuilder(table),
  },
  fetchAllRows: jest.fn(() => Promise.resolve(mockState.fetchAllRowsQueue.shift() ?? [])),
}));

import { fetchLiveTotals, fetchScoreSnapshots, LIVE_PLAY_SOURCES } from "@/lib/matchup-lineups";

beforeEach(() => {
  mockState.liveCheckQueue = [];
  mockState.latestRowQueue = [];
  mockState.fetchAllRowsQueue = [];
});

describe("LIVE_PLAY_SOURCES", () => {
  it("recognizes both espn and cbs as live play-by-play sources", () => {
    expect(LIVE_PLAY_SOURCES).toEqual(["espn", "cbs"]);
  });
});

describe("fetchLiveTotals", () => {
  it("returns latest totals when a week has cbs or espn live plays", async () => {
    mockState.liveCheckQueue.push({ data: [{ game_id: 7 }], error: null });
    mockState.latestRowQueue.push({
      data: {
        game_id: 7,
        play_at: "2026-12-06T20:15:00Z",
        home_points: 62.4,
        away_points: 48.1,
      },
      error: null,
    });

    const totals = await fetchLiveTotals(2026, 13, [7]);
    expect(totals.get(7)).toEqual({
      home: 62.4,
      away: 48.1,
      at: "2026-12-06T20:15:00Z",
    });
  });

  it("returns empty map when no live plays exist", async () => {
    mockState.liveCheckQueue.push({ data: [], error: null });
    const totals = await fetchLiveTotals(2026, 13, [7]);
    expect(totals.size).toBe(0);
  });
});

describe("fetchScoreSnapshots", () => {
  it("labels the worm as live when any play has source cbs", async () => {
    mockState.fetchAllRowsQueue.push([
      {
        play_at: "2026-12-06T18:00:00Z",
        home_points: 0,
        away_points: 0,
        note: "Kickoff",
        home_progress: 0,
        away_progress: 0,
        home_win_prob: 0.52,
        home_proj_remaining: 110,
        away_proj_remaining: 108,
        source: null,
      },
      {
        play_at: "2026-12-06T18:10:00Z",
        home_points: 7.4,
        away_points: 0,
        note: "J. Cook +7.40",
        home_progress: 0.1,
        away_progress: 0,
        home_win_prob: 0.61,
        home_proj_remaining: 100,
        away_proj_remaining: 108,
        source: "cbs",
      },
    ]);

    const history = await fetchScoreSnapshots(7);
    expect(history.source).toBe("live");
    expect(history.snapshots).toHaveLength(2);
  });

  it("labels the worm as live when any play has source espn", async () => {
    mockState.fetchAllRowsQueue.push([
      {
        play_at: "2026-12-06T18:10:00Z",
        home_points: 7.4,
        away_points: 0,
        note: "J. Cook +7.40",
        source: "espn",
      },
    ]);

    const history = await fetchScoreSnapshots(7);
    expect(history.source).toBe("live");
  });

  it("labels the worm as plays once every play comes from nflverse", async () => {
    mockState.fetchAllRowsQueue.push([
      {
        play_at: "2026-12-06T18:10:00Z",
        home_points: 7.4,
        away_points: 0,
        note: "J. Cook +7.40",
        source: "nflverse",
      },
    ]);

    const history = await fetchScoreSnapshots(7);
    expect(history.source).toBe("plays");
  });
});
