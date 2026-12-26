/**
 * The game page's switcher links every game of the week, marks the open one,
 * and keeps the score worm's view while hopping between them.
 */
import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import MatchupSwitcher from "@/components/MatchupSwitcher";

let query = "";
jest.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query),
}));
jest.mock("@/components/TeamName", () => ({
  __esModule: true,
  default: ({ name }: { name: string }) => <span>{name}</span>,
}));

const side = (name: string, score: number | null) => ({ name, score, mine: false });
const games = [
  { gameId: 1, home: side("Alpha", 88.42), away: side("Beta", 90) },
  { gameId: 2, home: side("Gamma", null), away: side("Delta", null) },
];

describe("MatchupSwitcher", () => {
  beforeEach(() => {
    query = "";
  });

  it("links every game and marks the open one", () => {
    render(<MatchupSwitcher week={8} games={games} currentGameId={1} />);
    const [open, other] = screen.getAllByRole("link");
    expect(open).toHaveAttribute("aria-current", "page");
    expect(other).not.toHaveAttribute("aria-current");
    expect(other).toHaveAttribute("href", "/scoreboard/2");
    expect(screen.getByText("88.4")).toBeInTheDocument();
    expect(screen.getAllByText("—")).toHaveLength(2);
  });

  it("carries the worm view to the next game", () => {
    query = "worm=clock";
    render(<MatchupSwitcher week={8} games={games} currentGameId={1} />);
    expect(screen.getAllByRole("link")[1]).toHaveAttribute("href", "/scoreboard/2?worm=clock");
  });

  it("renders nothing when there is no other game", () => {
    const { container } = render(
      <MatchupSwitcher week={8} games={games.slice(0, 1)} currentGameId={1} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
