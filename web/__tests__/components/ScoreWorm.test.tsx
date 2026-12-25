/**
 * The worm's chosen view (Win % / Clock / Minutes played) survives a reload and
 * the live page's refresh, because it is kept in the URL (`?worm=`).
 */
import "@testing-library/jest-dom";
import { fireEvent, render, screen } from "@testing-library/react";
import ScoreWorm from "@/components/ScoreWorm";
import { wormChart, type ScoreSnapshot } from "@/lib/score-worm";

let search = new URLSearchParams();
jest.mock("next/navigation", () => ({
  useSearchParams: () => search,
}));

const row = (at: string, home: number, away: number, p: number, win: number): ScoreSnapshot => ({
  scraped_at: at,
  home_points: home,
  away_points: away,
  home_progress: p,
  away_progress: p,
  home_win_prob: win,
  home_proj_remaining: 100 * (1 - p),
  away_proj_remaining: 100 * (1 - p),
});

const PLAYS = [
  row("2026-11-01T17:00:00Z", 0, 0, 0, 0.5),
  row("2026-11-01T18:00:00Z", 7, 3, 0.3, 0.6),
  row("2026-11-01T19:00:00Z", 12, 15, 0.6, 0.4),
];

function renderWorm(snapshots: ScoreSnapshot[] = PLAYS) {
  return render(<ScoreWorm {...wormChart(snapshots, "Alpha", "Beta", "plays")!} />);
}

const pressed = () => screen.getAllByRole("button").find((b) => b.getAttribute("aria-pressed") === "true");

beforeEach(() => {
  search = new URLSearchParams();
  window.history.replaceState(null, "", "/scoreboard/7");
});

describe("ScoreWorm view", () => {
  it("lists win probability first and starts on it", () => {
    renderWorm();
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Win %", "Clock", "Minutes played"]);
    expect(pressed()).toHaveTextContent("Win %");
  });

  it("starts on the view named in the URL", () => {
    search = new URLSearchParams("worm=clock");
    renderWorm();
    expect(pressed()).toHaveTextContent("Clock");
  });

  it("writes the chosen view to the URL, and clears it for win probability", () => {
    renderWorm();
    fireEvent.click(screen.getByRole("button", { name: "Clock" }));
    expect(window.location.search).toBe("?worm=clock");
    fireEvent.click(screen.getByRole("button", { name: "Win %" }));
    expect(window.location.search).toBe("");
  });

  it("falls back to the clock for a view this game doesn't have", () => {
    search = new URLSearchParams("worm=minutes");
    renderWorm(PLAYS.map(({ scraped_at, home_points, away_points }) => ({ scraped_at, home_points, away_points })));
    expect(screen.queryByRole("button", { name: "Minutes played" })).toBeNull();
    expect(screen.getByRole("table")).toHaveAccessibleName("Running score by snapshot");
  });
});

describe("ScoreWorm on phones", () => {
  it("keeps sideways drags on the chart for scrubbing, not page scrolling", () => {
    const { container } = renderWorm();
    expect(container.querySelector('[aria-hidden="true"].touch-pan-y')).not.toBeNull();
  });

  it("hides the text table with a wrapper, since sr-only can't shrink a table", () => {
    renderWorm();
    const table = screen.getByRole("table");
    expect(table).not.toHaveClass("sr-only");
    expect(table.parentElement).toHaveClass("sr-only");
  });
});
