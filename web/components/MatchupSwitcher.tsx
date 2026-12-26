"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { MatchupSwitcherGame } from "@/lib/types";
import TeamName from "./TeamName";

function Side({ name, score, mine }: { name: string; score: number | null; mine: boolean }) {
  return (
    <span className="flex items-baseline justify-between gap-1.5">
      <span className="truncate" title={name}>
        <TeamName name={name} plain mine={mine} />
      </span>
      <span className="shrink-0 tabular-nums">{score == null ? "—" : score.toFixed(1)}</span>
    </span>
  );
}

/**
 * Every game of the week as a compact tile, so a game page leads straight to
 * the others without a trip through /scoreboard. A grid rather than a sideways
 * scroller: on a phone all of the week's games stay visible and tappable.
 *
 * Links carry the current query string, so the score worm's chosen view
 * (`?worm=`) holds from game to game.
 */
export default function MatchupSwitcher({
  week,
  games,
  currentGameId,
}: {
  week: number;
  games: MatchupSwitcherGame[];
  currentGameId: number;
}) {
  const query = useSearchParams().toString();
  if (games.length < 2) return null;

  return (
    <nav className="@container" aria-label={`Week ${week} matchups`}>
      <ul className="grid grid-cols-2 gap-2 @lg:grid-cols-3 @4xl:grid-cols-6">
        {games.map((g) => {
          const current = g.gameId === currentGameId;
          return (
            <li key={g.gameId} className="min-w-0">
              <Link
                href={`/scoreboard/${g.gameId}${query ? `?${query}` : ""}`}
                aria-current={current ? "page" : undefined}
                className={`block rounded-md border px-2 py-1.5 text-xs transition-colors hover:border-accent ${
                  current ? "border-accent bg-sunken text-ink" : "border-line bg-raised text-ink-muted"
                }`}
              >
                <Side name={g.home.name} score={g.home.score} mine={g.home.mine} />
                <Side name={g.away.name} score={g.away.score} mine={g.away.mine} />
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
