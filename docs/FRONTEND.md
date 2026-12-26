# Frontend

## Structure

Next.js App Router. Most pages are server components that fetch live data from Supabase (revalidate every hour) with client wrappers for interactivity. **"My team" comes from `getViewerTeam()`** (`web/lib/viewer-team.ts`), never from `config.MY_TEAM` — see [ARCHITECTURE.md](ARCHITECTURE.md#authentication--authorization). Server components resolve it and pass `viewerTeam` down; a client component that highlights, filters or titles by the viewer's team takes it as a prop. **Route gating is centralized in `web/lib/access.ts`** (see [ARCHITECTURE.md](ARCHITECTURE.md#authentication--authorization)) — add a new projections-gated route to `PROJECTIONS_ROUTES` there rather than checking `hasProjectionsAccess` inside the page (likewise `PODCASTER_ROUTES` for the podcast tools — but never `/podcast` itself, which is the page that explains the gate). **The nav's information architecture lives in `web/lib/nav.ts`**, not in the component — `NAV_GROUPS` is grouped by *task*, and `visibleNav(viewer, teamHref)` filters it for the current viewer. Groups: **My Team** (your team page, lineup, matchup, keep-or-cut) · **League** (scoreboard, power rankings, pick'em, teams, rosters, arbitration progress/plans) · **Players** (directory, season projections, weekly projections, free agents) · **Analysis** (player value, arbitration) · **Tools** (mock draft) · **Podcast** (podcaster-only production tooling: weekly recap, power-rankings ballot) · **Data** (admin-only operator instruments: projection accuracy, vegas lines, depth charts, workflow status, users). Each destination appears **exactly once** — tabs of a page are that page's business, never nav siblings. Item `access` (`public` / `projections` / `admin` / `podcaster`) drives **menu visibility only**; route enforcement stays in `web/lib/access.ts`, so an admin-menu page is still reachable by any projections account with the URL. Add a route by editing `NAV_GROUPS` — and mirror it in the landing hub's `HUB_GROUPS`, which uses the same taxonomy. Both auth states collapse to the hamburger at the **same** `xl` breakpoint (it was `2xl` signed-in and `lg` signed-out, so access made navigation worse). The current season phase (resolved via `web/lib/season.ts`) drives an amber "featured now" accent on the most relevant nav group/links and the landing-hub featured section; `PHASE_UI.featuredGroup` must name a `NAV_GROUPS` label.

Several formerly-standalone pages were consolidated into **tabbed routes** using the shared `Tabs` component (URL-synced via `?tab=`). Old URLs redirect to the new tabs (see `web/next.config.ts` `redirects()`): `/vorp`,`/surplus-value`,`/surplus-adjustments` → `/value`; `/arbitration-simulation`,`/arbitration-planner` → `/arbitration`. The old `/vorp`, `/surplus-adjustments`, `/arbitration-simulation`, and `/arbitration-planner` directories retain only their client components (imported by the merged pages' section components); their `page.tsx` files were removed.

## Routes

| Route | Description |
|-------|-------------|
| `/` | **Landing hub** — phase-aware overview with a "Right now" banner + countdown, a league-status section (current week's scoreboard + compact standings, drawn from `league_matchups`), a featured-for-this-phase section, and grouped quick-access cards (gated groups show a sign-in card to anonymous visitors) |
| `/players` | Tabbed: **Directory** (searchable player list) + **Efficiency** (PPG/PPS-vs-salary scatter, formerly `/`) |
| `/players/[id]` | **Player card** — header with salary, owner, and a **positional-rank badge** ("WR17") for the current stats season, with a 🔥/❄️ `HeatIcon` beside it when his PPG rank and total-points rank disagree dramatically (see `classifyHeat` in `web/lib/positional-rank.ts`); per-season stats table with a Pos Rank column (and, with projections access, projections and earned value). The preseason projection and Draft Sharks values are dropped **in season** (`isPreseasonProjectionStale`, `web/lib/preseason-projections.ts`). Public, degrades without access |
| `/rankings` | **Positional rankings** — every player's finish at his position (QB1, RB12…) by total points, one tab per position (`?pos=`), with the same `?season=` picker and mid-season `StatWindowNote` as `/value`. A **Total points / PPG** toggle (`?sort=ppg`) re-ranks by rate client-side, with a **minimum-games slider** (`?min=`, default a quarter of the season so far — the fire/ice floor). Ranks are derived on read by `web/lib/positional-rank.ts` (only players with a game are ranked; ties break on PPG). **Public** — a finish is not a gated valuation |
| `/rosters` | League-wide roster view — pick a **season** (`?season=YYYY`) and any date within it; quick-jumps for every NFL week that has been played, plus Pre-Draft/Post-Draft/Today. Rosters are replayed from the cumulative transaction log |
| `/teams` | **Team index** — every team with record and points-for; the front door for the team object. Public |
| `/teams/[name]` | **Team page** — the missing first-class object. Roster (salary, PPG), cap space, record and league rank, full schedule from that team's point of view (during the regular season, undecided games show each side's bye-aware projected score and the head-to-head Win % the playoff odds are built from), and — with projections access — total value, total surplus, and the players most exposed to opponents' arbitration dollars. Name segment is URL-encoded and resolved case-insensitively (`resolveTeamName`); an unknown team 404s. Statically pre-rendered per team via `generateStaticParams`. The team's manager (and admins) can add, change or remove its **team icon** here. Public, degrades without access |
| `/scoreboard` | **Scoreboard** — the week's head-to-head matchups (live/final scores, playoff and consolation badges), the full standings, and the playoff picture, with week and season pickers. Standings/seeding are computed from `league_matchups` by `web/lib/standings.ts`, not scraped. Each card also shows both lineups' **live projection** once lineups are scraped. During the regular season the standings carry **playoff odds**, #1-seed odds, expected wins and a trade-deadline buyer/seller/hold signal (`web/lib/playoff-odds.ts`, Monte Carlo); team pages show the same for one team. **Public — no sign-in.** See [docs/references/matchups-and-standings.md](references/matchups-and-standings.md) |
| `/scoreboard/[gameId]` | **Game** — both actual lineups slot against slot (from `matchup_lineups`), each player's original weekly projection (frozen at kickoff) beside his points and NFL game state, the benches, and each side's score, pre-game projection and live projection (finished starters' points + remaining starters' projections, derived by `web/lib/live-matchup.ts`), plus the **score worm** — both running totals across the week, play by play from `matchup_score_plays` once the week is rebuilt, else from the live `matchup_score_snapshots` (`components/ScoreWorm.tsx`). A rebuilt worm has a **Win % | Clock | Minutes played** toggle (Win % is the default): by lineup minutes played, each team's score against the share of its own lineup's game minutes played; by Win %, the left team's win probability play by play. Hovering the Clock or Minutes played view shades each team's 80% "hurricane" cone from that point to the end (`web/lib/worm-cone.ts`). A **matchup switcher** under the heading (`components/MatchupSwitcher.tsx`) links every game of the same week with its current score, keeping the worm's `?worm=` view. Linked from scoreboard cards, `/matchup`, and team schedules. **Public — no sign-in.** |
| `/lineup` | **Week-aware lineup planner** — pick an NFL week (`?week=`, defaults to the upcoming one) and a team (`?team=`), and score the lineup by that week's third-party per-game projection (the default when the week has data), our season-long projected PPG, or last-season PPG. A player with no row for the week renders a dash, not a zero and not "BYE" — the gap means bye *or* inactive *or* not carried by the source, and week 1 has no byes at all |
| `/matchup` | **Your matchup** — the viewer's team against that week's opponent, both at their optimal lineup, with the projected margin. Needs `users.team_name`; explains itself when unbound. Actual scores, and the score worm of the real game (your side first), appear only once the game is past `scheduled` (Ottoneu's export reads 0.00–0.00 beforehand) |
| `/trades` | **Trades** — pending trades valued at today's projections, sell-offs (did a losing team's fire sale buy keeper value or a better next season?), cap-loan frequency by season and team, and the full trade log (team/season filters) with each trade's "what it turned into" tree and the most-traded players' owner chains. Merges `trades`/`trade_assets` (loans, pending) with older player-card trades (`transactions`); logic in `web/lib/trades.ts`. Gated on projections access. See [docs/references/trades.md](references/trades.md) |
| `/trades/builder` | **Trade builder** — pick players and cap loans from any two rosters and see the trade from both sides on **this season's production** (never the withheld preseason model): optimal starting-lineup PPG before/after, rest-of-season value at earned-value pace, keeper value (pace vs next year's salary, floored at 0), cap room and roster spots, with over-cap/over-roster warnings. The URL carries the trade (`?a=&b=&as=&bs=&la=&lb=`), so a link shares it; `?trade=<ottoneu trade id>` replays a recorded trade on the rosters as they stood just before it (linked from every `/trades` card and the Discord trade posts). Logic in `web/lib/trade-builder.ts` (pure) + `trade-builder-data.ts`; fires the `trade_builder_evaluate` / `trade_builder_copy_link` analytics events. Gated under the `/trades` prefix. See [docs/references/trades.md](references/trades.md#trade-builder) |
| `/free-agents` | **The wire** — every unrostered player ranked by dollar value on the same scale as the players you'd drop, with the upcoming week's points, position filter, and upgrade flags judged against the viewer's optimal Superflex lineup (`web/lib/free-agent-upgrades.ts`): **starter** (makes the best lineup, with the point gain), **bye fill** (only because a starter is off this week), **top bench** (beats every backup at the position and projects ≥80% of the weakest starter there) — never against stashes/handcuffs. A summary lists who would start; "Upgrades only" filters the table. Above it, the **open auctions & waivers** board (`FaMarketBoard.tsx`, `web/lib/fa-market.ts`, `fa_market` table): live countdowns, a suggested max bid per auction and a claim/pass call per waiver player, from earned value × lineup fit, capped by the viewer's cap room — see [fa-market.md](references/fa-market.md). Gated on projections access |
| `/arb-progress` | Public arbitration progress: team completion status and allocation details |
| `/arb-planner-public` | Public (read-only) arbitration planner view |
| `/projected-salary` | Keep vs cut decisions for **the viewer's own team** (`users.team_name`); an account with no team bound gets an explanatory empty state rather than someone else's roster |
| `/projections` | Season-long player projections board (reads `player_projections` via `fetchProjectionBoard`). Industry-style layout: position tabs (ALL/QB/RB/WR/TE/K with counts), overall + positional ranks, player search, and a "rookies only" toggle. **Includes rookies/college prospects** — inclusion is driven by `player_projections` (source of truth), not `fetchPlayers` (which drops players without prior-season stats), so `rookie_draft_capital`/`college_prospect` players appear with a Rookie/College badge. The methodology card (`ActiveModelCard`) is **admin-only**. |
| `/projection-accuracy` | Model backtest accuracy explorer |
| `/value` | Tabbed: **VORP** (bar chart + table) · **Surplus** (rankings, bargains, overpaid, team summaries) · **Adjustments** (per-user manual value overrides) |
| `/arbitration` | Tabbed: **Targets** (per-opponent breakdown) · **Simulation** (Monte Carlo) · **Planner** (save budget allocations). The Targets/Simulation value-mode toggle uses `?mode=` and preserves `?tab=` via `ModeToggle`'s `extraParams`. |
| `/nfl-teams` | **NFL Teams** index (public): every team placed by offensive vs defensive EPA/play (`EpaScatter`, click-through), then division cards with record, next game + spread, and off/def EPA ranks. Data: `lib/nfl-teams.ts` (fetchers) + `lib/nfl-team-stats.ts` (pure math) over `nfl_team_weekly_volume` and `nfl_games` |
| `/nfl-teams/[team]` | One NFL team, fantasy-focused: offense/defense EPA (overall, pass, rush), success rate, pace and neutral pass rate with league ranks; next three matchups (spread, total, implied total, opponent pass/rush D rank); rolling 3-game target share for every pass-catcher (`TargetShareChart`: target / air-yards share / WOPR toggle, up to six players, colors from `--series-1…6`; dashed lines and a table compare each player against the active model's preseason `target_share_raw` / `air_yards_share_raw` / `wopr_raw` priors from `model_projections.feature_values`); full schedule with results and lines. Lower-case codes redirect to upper-case |
| `/vegas-lines` | Preseason Vegas implied team totals review (AFC/NFC division cards, season selector) — spot-check the data feeding the `implied_team_total_raw` projection feature |
| `/depth-charts` | Opening-day NFL depth-chart review (team cards grouped by division, QB/RB/WR/TE tiers, role-change arrows, active-model projected PPG, season selector) — spot-check the data feeding the `depth_chart_position_raw` / `role_change_raw` projection features |
| `/mock-draft` | **Mock draft** — practice keeper auction against AI opponents, seeded from live rosters/caps + Draft Sharks values. Two formats: a **live real-time auction** (per-player clock, AI bid against you, clock extends on every bid, auto-bid proxy, pause/pace controls) and the turn-by-turn sealed-bid mode. Gated on projections access. See [docs/references/mock-draft.md](references/mock-draft.md) |
| `/snake-draft` | **Snake draft** — practice snake draft for *other* (non-Ottoneu) redraft leagues: pick the number of teams, your draft slot, the starting lineup and the number of rounds, then draft against AI opponents off The Athletic's published 12-team PPR 1-QB VORP board (`web/lib/data/athletic-vorp.ts`), with each position's replacement baseline shifted if you change the format. Same manager-valuation-noise slider as the mock draft. **Public — no sign-in, no database.** **Not part of The SOFA** (decision D3): it is a standalone practice tool for other leagues, so it is deliberately absent from the nav and the landing hub, and is reachable from the site footer, labelled as separate. See [docs/references/snake-draft.md](references/snake-draft.md) |
| `/access` | **Access status** for the signed-in account — public. Explains that projections access is granted by an admin, offers a "Request access" action (`POST /api/access-request`), and shows the pending date once asked. Reads live DB state rather than the session cookie, so a freshly granted user is told the truth and can re-sign their session via `POST /api/auth/refresh`. Middleware sends signed-in users without access here instead of `/login` |
| `/release-notes` | **Release notes** — what changed on the site, one card per week, newest first. Each week is a Markdown file in `web/content/release-notes/` named for the week's last day (`2026-10-18.md`), read at build time by `web/lib/release-notes.ts`, which understands only headings, paragraphs, bullets and inline bold/italic/code/links, plus `#123` as a link to that PR. The page is static, so a new week goes live with the deploy that adds its file. Linked from the site footer. **Public — no sign-in.** |
| `/podcast` | **Podcast hub** — the ungated entry point to the podcast production tools. Reads `is_podcaster` live from the DB (not the cookie): explains the role to a non-host, and for a host whose 7-day session cookie predates the grant it re-signs it via `POST /api/auth/refresh` and forwards them on. Every gated `/podcast/*` route redirects here, so it must never itself require the role |
| `/podcast/recap` | **Weekly recap** (podcaster only) — episode prep for the week that just finished: the six results against each side's projected total (an *upset* is the lower-projected side winning), top performers, the biggest surprises against the kickoff-frozen projections, the biggest surprises against that week's consolidated ranking (with each host's own placement), what every roster left on its bench in hindsight, and the week's trades, adds and cuts (`web/lib/recap-moves.ts`, over the fantasy week's own Wednesday–Tuesday window). All derived at read time in `web/lib/weekly-recap.ts` — nothing stored. Defaults to the last **finished** week. See [docs/references/podcast-tools.md](references/podcast-tools.md#weekly-recap) |
| `/podcast/power-rankings` | **Power-rankings ballot** (podcaster only) — rank all twelve teams ahead of an NFL week. Opens in standings order, reorders by drag *or* up/down buttons, autosaves as a private draft, and "lock in" is the explicit action that exposes it to consolidation. Each row carries the on-air note, a **private working note** (`prep_note`, never revealed — `fetchBallots` does not select it), this week's **optimal-lineup projection** inline, and that lineup plus the bench on hover (`web/lib/team-snapshot.ts`). See [docs/references/podcast-tools.md](references/podcast-tools.md) |
| `/power-rankings` | **Community power rankings** (public) — every locked-in ballot, hosts *and* listeners, consolidated by the reveal's own mean-rank maths (`web/lib/community-rankings.ts`). A week appears once published: automatically Thursday 09:00 ET, or early/held by a host from `/podcast`. Hosts can open an unpublished week as a labelled preview. Rows carry no per-voter fields — only the overall, host and listener averages, range and first-place votes |
| `/pickem` | **Weekly pick'em** (public board; picking needs a sign-in) — pick the winner of every matchup in the current week. Each tap saves on its own (`PUT /api/pickem/pick`); tapping the picked team clears it. Players choose a board name first (`PUT /api/pickem/name`, prefilled with their bound team). Picks lock Thursday 20:00 ET (noon on Thanksgiving). Before the lock the page shows only your sheet and a player count; after it, each game's split (who picked which side, green/struck-through once final) and the week's standings — points for correct picks of final games, ties push, shared ranks. `?week=N` opens past weeks. Logic in `web/lib/pickem.ts`; see [matchups-and-standings.md](references/matchups-and-standings.md#weekly-pickem) |
| `/power-rankings/vote` | **Listener ballot** — signed-in accounts that are *not* podcasters rank the league for the current week (drag or up/down, autosaved draft, lock in to count). Voting closes when the week is published. Hosts are pointed at their podcast ballot, which already counts. `PUT /api/power-rankings/ballot` |
| `/podcast/power-rankings/reveal` | **Live reveal** (podcaster only) — the consolidated countdown from twelfth to first, one keypress at a time (space/→ next, ← back, r reset). Cards stack newest-on-top so the finished page reads as a normal 1–12 ranking |
| `/login` | Email/password login, with a "Forgot password?" link |
| `/forgot-password` | **Request a password reset** — public. There is no mail infrastructure, so this emails nobody: it stamps `users.password_reset_requested_at` (`POST /api/auth/forgot-password`, same response whether or not the account exists), which puts the account at the top of `/admin` with a "Reset requested" badge |
| `/reset-password?token=…` | **Set a new password** from an admin-issued link — public; the token is the credential. An admin issues the link from any `/admin` row ("Reset link", `POST /api/admin/users/[id]/reset-link`) with or without a pending request, and sends it by hand. Single-use, 24 hours, and issuing a new one revokes the last (`web/lib/password-reset.ts`). Success (`POST /api/auth/reset-password`) clears the request, revokes the account's OAuth refresh tokens, and signs the user in |
| `/admin` | User management (admin only) |
| `/admin/workflows` | Workflow status history (admin only) — GitHub-status-style grid of the scheduled GitHub Actions over the last 21 days, read live from the public GitHub Actions API (server-side; no token required, optional `GITHUB_TOKEN` for rate limit) |
| `/api/mcp/mcp` | **Remote MCP server** (Streamable HTTP, POST) — read-only league-data tools for MCP clients / AI agents. Accepts an OAuth 2.1 access token or the shared `MCP_API_KEY`, checked inside the route handler; `/api/mcp` is exempted from cookie auth in `web/middleware.ts` (`PUBLIC_API_ROUTES`). See [docs/references/mcp-server.md](references/mcp-server.md) |
| `/oauth/authorize` | **OAuth consent screen** for MCP clients. Validates the authorization request, redirects to `/login?redirect=…` when signed out, and requires live `has_projections_access`. Approval posts to `/api/oauth/authorize`. |
| `/api/oauth/{register,authorize,token}` | OAuth 2.1 authorization server — dynamic client registration, consent submission, and token exchange (PKCE S256, rotating refresh tokens) |
| `/api/revalidate` | **On-demand revalidation** (POST) called by the data workflows (`.github/actions/revalidate-site`) after each Supabase write, so pages show fresh rows without waiting out their `revalidate` timers. Bearer `REVALIDATE_SECRET`, checked in the route; exempt from cookie auth (`PUBLIC_API_ROUTES`). Optional body `{"paths": [...]}`; default revalidates the whole site. |
| `/.well-known/oauth-authorization-server`, `/.well-known/oauth-protected-resource` | OAuth discovery metadata (RFC 8414 / RFC 9728) that MCP clients read to find the authorization server |

## Design system

`web/app/globals.css` owns the visual language. It is the only place a colour is
chosen; everything else names a role. Reach for a raw Tailwind palette class
(`bg-slate-100`, `text-blue-600`) only when the thing genuinely has no role here
— and if you find yourself wanting one twice, it has a role and belongs below.

| Token | Utility | Role |
|-------|---------|------|
| `--page` | `bg-page` | The page ground. Owned by `PageShell`; pages do not set their own |
| `--raised` | `bg-raised` | Cards, panels, table bodies, the nav bar — anything reading as *above* the page |
| `--sunken` | `bg-sunken` | Table headers, inset strips, the phase banner |
| `--line` / `--line-strong` | `border-line` / `border-line-strong` | Hairlines; `strong` for dashed empty-state affordances |
| `--ink` | `text-ink` | Primary text and headings |
| `--ink-muted` | `text-ink-muted` | Body copy, descriptions, table cells |
| `--ink-subtle` | `text-ink-subtle` | Captions and labels. **The floor** — it is the lightest value clearing 4.5:1 on `--page`, and there is deliberately nothing below it |
| `--accent` | `text-accent`, `bg-accent-soft`, `border-accent` | Links and interactive emphasis |
| `--positive` / `--negative` | `text-positive` / `text-negative` | Gains and losses. One hue each: positive is emerald, never also green |
| `--warning` | `text-warning` | **Data the reader should distrust** — a stale scrape, and nothing else |
| `--phase` | `text-phase`, `bg-phase` | The season phase: the banner, the featured dot, the playoff cut line |

`--warning` and `--phase` are deliberately different hues. Amber previously meant
the phase badge, the featured-nav dot, the playoff cut line *and* "this data may
be wrong", so the one urgent signal wore the same colour as the decoration.

Both themes are defined in `:root` and under `prefers-color-scheme: dark`, and
exposed to Tailwind through `@theme inline` — so a utility resolves at paint
time and there is no `dark:` variant to remember.

**Layout** goes through `PageShell`, never a hand-written `<main>`:

```tsx
<PageShell width="wide">          {/* narrow | default | wide */}
  <PageHeader title="Free Agents" description="…" links={[…]} />
  …
</PageShell>
```

It owns the ground, responsive padding, the content measure and vertical rhythm.
`__tests__/components/design-system.test.ts` fails the build if a page
re-implements the shell or reintroduces sub-AA caption colours.

**Mobile ergonomics & overflow invariants:**
- **16px floor on editable controls (iOS auto-zoom):** iOS Safari forcibly zooms the viewport whenever an `<input>`, `<select>`, or `<textarea>` computes below `16px` on focus. `globals.css` sets a `1rem` floor below `sm` (`max-width: 639px`) in `@layer base` so controls never inherit `14px`/`12px` from a parent container, and any control setting an explicit small text utility must pair it with `text-base` (e.g. `text-base sm:text-sm`). `__tests__/components/design-system.test.ts` enforces both.
- **Explicit single-column CSS Grids (`grid-cols-1` + `min-w-0`):** Multi-column responsive grids (`lg:grid-cols-3`, `sm:grid-cols-2`) must include `grid-cols-1` at the base breakpoint and `min-w-0` on wrappers holding tables or truncated text; bare `grid` leaves implicit track minimums at `auto`, allowing wide children (`StandingsTable`, `overflow-x-auto`) to expand the document beyond `375px`.
- **Collapsed header chrome (`Navigation.tsx` + `GlobalPlayerSearch.tsx`):** Below `xl`, the bar renders a `The SOFA` home link beside the hamburger toggle. Below `sm`, global search collapses to a `Search` trigger button that opens a full-width `h-14` header search overlay with a `×` clear button and `Cancel` dismissal rather than expanding inline into the hamburger.

## Reusable Components

| Component | Purpose |
|-----------|---------|
| `Navigation.tsx` | Shared nav bar across all pages. Renders `visibleNav()` from `web/lib/nav.ts`; holds no route list of its own |
| `PageShell` / `PageHeader` | The page frame and the standard heading. Every route's `<main>`. See **Design system** above |
| `TableParts.tsx` | `Th` — the header cell for hand-rolled tables, with optional `explain`. Shared so it stops being copy-pasted per table |
| `SiteFooter.tsx` | Thin global footer. Exists mainly to give `/snake-draft` an entry point outside the league-scoped nav (D3) |
| `Tabs` | URL-synced (`?tab=`) tab bar. Accepts `tabs: { id, label, content }[]`; renders all panels and hides inactive ones (so client state in a panel survives switches). Panels can be server-rendered sections passed as `content`. Used by `/players`, `/value`, `/arbitration`. |
| `DataTable` | Generic sortable table with type safety and highlight rules |
| `SummaryCard` | Metric display cards with variant styles (default, positive, negative) |
| `PositionFilter` | Position selection buttons with multi-select support |
| `ScatterChart` | Player efficiency scatter plot with interactive filters |
| `PositionBadge` | Colored position pill (QB, RB, etc.) — canonical across all views. Pass `rank` (a `PositionalRank`) to render the positional finish instead ("QB6"), with the season and field size in its tooltip |
| `PlayerName` | Player name renderer with link/hover-card/plain-text modes. Appends the current-season **rank tag** (`PlayerRankTag`) in every mode; `showRankTag={false}` opts out (as does `playerNameCol({ showRankTag: false })`, used by `/rankings`, whose Rank column already is the tag) |
| `PlayerRankTag` | "WR17 🔥" beside a player's name in a list — the rank chip at `sm` size plus `HeatIcon`. Reads `PositionalRanksProvider` by Ottoneu ID; renders nothing for a player with no rank. Rendered by `PlayerName` and `PlayerHoverCard`, so any list using those gets it automatically; the hand-rolled lists (lineup bench, weekly, depth charts, arb spending/plan comparison, ballot lineup hover, recap) render it directly. A `<select>` option cannot hold the chip, so the lineup planner puts `formatRankTagText` in the option text and the chip beside the dropdown |
| `PositionalRanksProvider` | Context holding the current season's ranks as a compact `RankTable` keyed by Ottoneu ID. The **root layout** (`app/layout.tsx`) fills it once per render via `fetchCurrentRankTable()` — so no page threads ranks through props — and degrades to no tags if the read fails. `usePositionalRank(id)` for one player, `useRankLookup()` inside a `.map()` |
| `TeamName` | Canonical league-team renderer — the team counterpart to `PlayerName`. Links to `/teams/[name]`, renders "FA" as plain text, and weights the viewer's own team via `mine` (it keeps the link colour — emphasis must not cost the affordance). Route every team name through this rather than printing the string. Also renders the team's icon (inline, so a caller's `truncate` still works; `noIcon` opts out). DataTable columns get the same via the serializable `format: "team"` (`ownerCol` uses it), which a server component can pass where a `renderCell` would 500 |
| `TeamIcon` / `TeamIconsProvider` / `TeamIconEditor` | Team icons. The **root layout** reads `fetchTeamIconVersions()` (team → `updated_at`, no image bytes) into `TeamIconsProvider`; `TeamIcon` resolves `/team-icons/[team]?v=…` from it and renders nothing for a team without one. Hand-rolled spots that print a name without `TeamName` (teams index, power-rankings reveal, ballot lineup hover, nav "Your Team" item) render `TeamIcon` directly. `TeamIconEditor` sits on `/teams/[name]` for that team's manager and admins: crops/resizes to 128px in the browser, then `PUT /api/team-icon` (`web/lib/team-icons.ts` validates; `revalidatePath('/', 'layout')` shows it everywhere at once) |
| `StatValue` | Numeric stat formatter with currency/decimal/number/null handling |
| `HeatIcon` | 🔥/❄️ beside a rank chip when PPG rank and total-points rank disagree dramatically. Rare by design: ranks ≥12 apart, the worse ≥2× the better, the better inside the top 36, and at least a quarter of the season's games played (`classifyHeat` / `minGamesForHeat` in `web/lib/positional-rank.ts`, calibrated to ~3% of qualifying players per season, almost all fire). Renders nothing otherwise |
| `PlayerHoverCard` | Rich hover preview card for player context. Earned value is opt-in (`buildHoverDataMap(..., hasProjectionsAccess)`) — it is a gated valuation and hover cards render on public routes too. The positional-rank badge is public and always the **current** stats season's actual finish: `fetchHoverExtras` returns it as `rankMap`, and it is never re-derived from the page's pool (some callers pass projection-merged rows). The same `HeatIcon` sits beside it. **In season** `fetchHoverExtras` returns null projection and Draft Sharks maps, so hover cards drop Proj. PPG and auction values — they are preseason numbers (`web/lib/preseason-projections.ts`); `/projections` keeps them |
| `Explain` | In-product glossary popover. `<Explain term="vorp" />` renders a "?" that defines one term from `web/lib/glossary.ts`. `DataTable` renders it automatically for any column carrying `explain`, and `Th`/`SummaryCard` take the same prop, so tag the column factory rather than the page. The panel portals to `document.body` — it lives inside `overflow-x-auto` scroll containers that would otherwise clip it |
| `states.tsx` | Shared `EmptyState` / `NoAccessState` / `ErrorState` / `TableSkeleton`. `TableSkeleton` backs the root `app/loading.tsx`, which is what gives every navigation feedback while its server component runs. Use these instead of hand-rolling — a missing-data notice is an `h2` at body scale, never a page-sized heading |
| `DataFreshness` | "Rosters updated 3 hours ago" caption, from `web/lib/freshness.ts`. Turns `--warning` past `staleAfterHours` |
| `PhaseNote` | Says a tool is out of season, and when its window opens. Reads the phase from `web/lib/season.ts` and renders nothing while in window |

### Arbitration Planner (`components/arb-planner/`)

The authed `/arbitration-planner` and public `/arb-planner-public` routes share a single, generic component tree under `web/components/arb-planner/` instead of duplicating it per route:

| Component | Purpose |
|-----------|---------|
| `ArbPlannerCore` | Shared client: tabs, plan CRUD, validation, budget tracking, roster + comparison rendering. Generic over `T extends ArbPlannerPlayer`. |
| `TeamRosterSection` | Collapsible per-team roster table. Prop-driven extras: `showSurplus` (Value/Surplus cols), `adjustedSurplus` (Adj. Surplus col), `hoverDataMap` + `nameMode` (player-name rendering). |
| `PlanComparison` | Side-by-side plan comparison. The middle metric column is configured via a `metricColumn` prop (authed = colored Surplus, public = season PPG). |
| `types.ts` | `ArbPlannerPlayer` base type that both `ArbitrationTarget` (authed) and `PublicArbPlayer` (public) satisfy. |

The two route directories keep only thin client wrappers (`ArbPlannerClient`, `PublicArbPlannerClient`) that pass the appropriate props. `PlanManager` and `BudgetTracker` continue to live in `app/arbitration-planner/` and are imported by the shared core. Defaults are read-only/public-safe — the authed view opts into surplus/hover/suggested-allocation features via props.

### Column Factories (`components/columns.tsx`)

Column definitions for `DataTable` are built via **composable factory functions** to prevent drift across pages. Individual factories (`playerNameCol`, `positionCol`, `salaryCol`, etc.) inject atomic components (`PositionBadge`, `PlayerName`) via `renderCell`. Pages compose columns from these factories:

```typescript
import { corePlayerCols, salaryCol, ppgCol } from "@/components/columns";
const columns = [...corePlayerCols({ hoverDataMap }), salaryCol(), ppgCol("Proj PPG")];
```

Static column arrays (no React components) remain in `web/lib/columns.ts` for backward compatibility.

## TypeScript Types

Shared type definitions in `web/lib/types.ts`:
- Player data interfaces (`Player`, `VorpPlayer`, `SurplusPlayer`, `ChartPoint`)
- Chart component types (`TooltipProps`)
- Position constants (`Position` type, `POSITIONS` array, `POSITION_COLORS`)

## Analysis Logic

Analysis math is ported to `web/lib/analysis.ts` (TS equivalent of `scripts/analysis_utils.py`). Arbitration simulation logic lives in `web/lib/arb-logic.ts`.

## Configuration

Frontend constants in `web/lib/config.ts` — **must stay in sync with `scripts/config.py`**.

`web/lib/config.ts` imports the shared `config.json` from the **repo root**
(`../../config.json`), which is outside the `web/` app dir. Next 16 uses
Turbopack by default, and Turbopack infers the workspace root from the nearest
lockfile (`web/`) and refuses to resolve files outside it — which 500s every
SSR page in dev. `web/next.config.ts` sets `turbopack.root` to the repo root to
fix this; **don't remove it**, and keep `config.json` at the repo root (it's
shared with the Python side).

## Local dev & verification

- **Run:** `just dev` (foreground) starts the server on `localhost:3000`.
- **Stop:** `just dev-stop` kills the dev server plus stray Turbopack/postcss
  workers (a plain Ctrl-C sometimes leaves `.next/dev/build/postcss.js`
  processes behind).
- **Headless verify loop** (for confirming a change actually renders): start the
  server in the background, poll its log for `Ready in`, then hit pages with
  `curl -s -o /dev/null -w '%{http_code}'` or drive them with the built-in browser
  pane (navigate → click → screenshot), then `just dev-stop`. Auth-gated routes
  redirect (307) for anonymous requests — that's expected, not a failure.
- **Verifying responsive / auth-conditional UI** (e.g. the nav): check it at
  multiple viewport widths *and* both auth states — logged-out and authenticated
  render different item sets and collapse at different breakpoints.

### Lint gotcha: `react-hooks/set-state-in-effect`

ESLint errors on calling `setState` synchronously in a `useEffect` body (e.g.
closing a menu on route change via `useEffect(() => setOpen(false), [pathname])`).
Close UI state from event handlers instead — an `onClick` on each link, or a
document `mousedown` / `Escape` listener registered inside the effect (calling
`setState` from the listener callback is fine; calling it directly in the effect
body is not).
