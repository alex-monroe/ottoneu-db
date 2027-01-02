# Commands

## Frontend (run from `web/`)

```bash
npm run dev          # Dev server on localhost:3000
npm run build        # Production build (validates correctness)
npm run lint         # ESLint
npx tsc --noEmit     # TypeScript type checking
npm test             # Jest tests
npm start            # Production server
```

> **Worktree note:** Git worktrees check out tracked files (including `config.json`) but not `node_modules/` or other gitignored files.
> Before building in a worktree, run `npm install` in `web/`. `config.json` is tracked, so no copy step is needed.

## Backend (run from project root, venv must be active)

> **Prefer `just` recipes** for consistency. Use the raw commands below as reference, or when running outside the repo root.

All Python commands below assume the venv is activated. If running without activation, use `venv/bin/python` instead of `python`.

```bash
source venv/bin/activate

# Ottoneu data (plain HTTP — no browser; the Playwright roster/player-card scrape was removed)
python scripts/reconcile_roster.py --apply --infer-transactions  # Roster/salary state from the /csv/rosters export
python scripts/scrape_player_cards.py --apply        # Transaction history from every DB player's card (~1h: paced for the rate limit)
python scripts/scrape_player_cards.py --apply --recent-days 14   # Only players who moved recently (what CI runs daily)
python scripts/scrape_player_cards.py --player-id 11818           # Single player (dry-run)

# nflverse job queue (browser-free)
python scripts/enqueue.py batch                      # Enqueue the nflverse batch (NFL stats + player stats)
python scripts/enqueue.py nfl-stats                  # Enqueue NFL stats pull only
python scripts/enqueue.py player-stats --seasons 2024 2025        # Enqueue player-stats pull
python scripts/enqueue.py status                     # Show recent job statuses
python scripts/worker.py                             # Process pending jobs (exit when done)
python scripts/worker.py --poll                      # Process jobs continuously (for scheduling)

# Analysis
# Note: VORP, surplus value, arbitration, and projected-salary calculations now live
# canonically in the TypeScript web UI (web/lib/). The former analyze_*.py report
# scripts have been removed; only the projection update step remains on the backend.
python scripts/update_projections.py                 # Update player projections (runs active model + promote + rookie fallback)
python scripts/scrape_arbitration_progress.py        # Scrape Ottoneu arbitration progress (allocations + team status)

# Feature-based Projections
python scripts/feature_projections/cli.py list                                              # List available model definitions
# Note: `run` uses --seasons but `backtest` uses --test-seasons (different flag names)
python scripts/feature_projections/cli.py run --model v1_baseline_weighted_ppg --seasons 2024,2025,2026  # Generate projections
python scripts/feature_projections/cli.py backtest --model v1_baseline_weighted_ppg --test-seasons 2024,2025  # Backtest against actuals
python scripts/feature_projections/cli.py compare --models v1_baseline_weighted_ppg,v2_age_adjusted --season 2024  # Compare models
python scripts/feature_projections/cli.py promote --model v2_age_adjusted                   # Promote model to production
python scripts/feature_projections/accuracy_report.py                                       # Generate accuracy table from cached backtest results
python scripts/feature_projections/accuracy_report.py --run-backtest                        # Re-run all backtests then generate report
python scripts/feature_projections/train_model.py --model <name> --seasons 2022,2023,2024   # Train a learned model (Ridge + LOSO CV)
python scripts/feature_projections/accuracy_report.py --seasons 2024,2025 --output PATH    # Custom seasons or output path
python scripts/feature_projections/cli.py diagnostics                                      # Per-player diagnostics (auto-detects model & season)
python scripts/feature_projections/cli.py diagnostics --model v6_usage_share --season 2025 --top 20  # Custom options
python scripts/feature_projections/diagnostics.py --output docs/generated/player-diagnostics.md      # Standalone with markdown output
python scripts/feature_projections/cli.py segment-analysis                                         # Segmented accuracy analysis (all segments, default models/seasons)
python scripts/feature_projections/cli.py segment-analysis --segments experience,age_bucket         # Specific segments only
python scripts/feature_projections/cli.py segment-analysis --models v8_age_regression --seasons 2024,2025  # Custom models/seasons
python scripts/feature_projections/promote.py <model_name>                                             # Promote a model to production (clears stale rows + upserts new + flips is_active)

# Projection Development Workflow (two-step process)
# Step 1: Generate projections for the model (required after any feature code change)
python scripts/feature_projections/cli.py run --model <name> --seasons 2022,2023,2024,2025
# Step 2: Backtest to evaluate accuracy (uses stored projections from step 1)
python scripts/feature_projections/cli.py backtest --model <name> --test-seasons 2022,2023,2024,2025
# Note: accuracy_report.py --run-backtest re-backtests ALL models but does NOT re-generate
# projections. If you changed feature code, you MUST run step 1 first or results will be stale.

# Learned Model Workflow (three-step: train → run → backtest)
# Step 0: Train the model (fit Ridge coefficients via LOSO cross-validation)
python scripts/feature_projections/train_model.py --model v20_learned_usage --seasons 2022,2023,2024
# Step 1-2: Same as above (run → backtest)

# Model Iteration Tools (substitute --base-model with whatever currently has is_active=TRUE)
python scripts/feature_projections/hypothesis_test.py --base-model <model_name> --scale-feature age_curve=1.5 --seasons 2022,2023,2024,2025  # Quick weight experiment
python scripts/feature_projections/hypothesis_test.py --base-model <model_name> --remove-feature qb_backup_penalty --seasons 2022,2023,2024,2025  # Feature removal test
python scripts/feature_projections/feature_analysis.py --model v20_learned_usage --seasons 2022,2023,2024  # Feature correlation, VIF, importance
python scripts/feature_projections/residual_analysis.py --model v20_learned_usage --seasons 2022,2023,2024,2025  # Residual distribution, heteroscedasticity, persistent errors
python scripts/feature_projections/residual_analysis.py --model v20_learned_usage --seasons 2022,2023,2024,2025 --output docs/generated/residual-analysis.md  # Write markdown report

# Utilities
python scripts/check_db.py                           # Verify database contents
python -m pytest                                     # Run all Python tests
```

## just Recipes

Install `just` once with `brew install just`, then run any recipe from the repo root:

```bash
just                    # List all recipes
just install            # Install all dependencies (Python + Node) from the pinned lock
just lock               # Regenerate uv.lock + requirements.txt after editing pyproject.toml deps
just gen-config         # Regenerate the league-constant blocks in config.py + config.ts from config.json
just doctor             # Diagnose known environment traps (offline, ~1s)
just dev                # Start Next.js dev server on localhost:3000
just dev-stop           # Kill the dev server + stray Turbopack/postcss workers
just build              # Production build
just lint               # ESLint
just typecheck          # TypeScript type check
just test               # Run all tests (Python + web)
just test-python        # Python tests with coverage (prints the result + total %, not the table)
just py-coverage        # Per-file Python coverage with missing lines, from the last test-python run
just test-web           # Jest tests with coverage
just test-web-file <path>  # Run a single web test file (e.g. just test-web-file __tests__/lib/session.test.ts)
just scrape-player-cards [--apply] [--player-id N] [--recent-days N]  # Transaction history via HTTP per DB player id (replaces the Playwright scrape); paced + backs off on HTTP 429; see docs/references/roster-csv-reconciliation.md
just reconcile-roster [--file f.csv] [--apply] [--infer-transactions]  # Sync league_prices from the /csv/rosters export (Cloudflare-blocked-scrape fallback); see docs/references/roster-csv-reconciliation.md
just dedupe-transactions [--apply] [--verbose]  # Delete inferred transactions a real player-card row supersedes; see docs/references/roster-csv-reconciliation.md
just check-freshness                            # Exit 1 if scheduled data is stale (unsuperseded inferred transactions; in CI also workflows with no recent success); see docs/references/scheduled-job-monitoring.md
just check-transactions [--apply] [--verbose]   # Replay the roster state machine over transactions (a rostered player cannot be added again); --apply deletes the inferred rows that break it
just analyze            # Update player projections (active model + promote + rookie fallback)
just check-db           # Verify database contents
just check-arch         # Architectural/structural tests (includes check-migrations)
just check-migrations   # Lint migrations/ naming + sequence (offline; see migrations/README.md)
just check-docs         # Documentation freshness check
just check-schema       # DB schema drift: live DB vs types + db-schema.md (read-only; on-demand, post-migration)
just permission-report [--days N] [--check]  # Permission-prompt rate + top families; --check exits 2 on 7d-vs-28d regression (see docs/references/autonomous-operation.md)
just antigravity-setup [--apply]             # Sync .claude/settings.json's permission policy into Google Antigravity's local config; dry run unless --apply (see docs/references/autonomous-operation.md#google-antigravity)
just preflight          # Fast pre-PR gate (~9s): lint + typecheck + both test suites (no coverage) + doc checks
just install-hooks      # Install the opt-in pre-push hook that runs `just preflight` (skip a push with --no-verify)
just ci                 # Full CI suite (lint + typecheck + tests + doc checks)
just roster-context [--season N] [--source auto|actual|projection]  # Roster-question context pack: actual production in season, preseason projections offseason
just league-explorer <cmd>    # Explore other public Ottoneu leagues → local SQLite (scan | discover | scrape | report | query); see docs/references/league-explorer.md

# Projection CLI
just list-models                                    # List available models
just project <model> [seasons]                      # Generate projections
just backtest <model> [seasons]                     # Backtest against actuals
just rookie-backtest [--seasons ...] [--output ...] # Backtest rookie (0-history) path vs baselines
just train <model> [seasons]                        # Train a learned model
just promote <model>                                # Promote model to production
just compare <models> [season]                      # Compare two or more models
just diagnostics [--model <m>] [--season <s>] ...  # Per-player diagnostics
just segment-analysis [--segments <s>] ...          # Segmented accuracy analysis
just accuracy-report [--run-backtest] ...           # Generate accuracy report (in-sample diagnostic)

# Honest (leakage-free) evaluation harness — the gate for any projection change
just holdout-eval [--protocol rolling] [--eval-seasons ...] [--min-train-season Y] [--models ...] [--matched] [--population harmonized] [--no-cache]
                                                    # Re-rank all models out-of-sample (GH #572, #594)
                                                    # --population harmonized: fixed top-N/position to neutralise 2021–2023 coverage drift (#599)
just significance <model_a> <model_b> [--protocol rolling] [--eval-seasons ...] [--no-cache]
                                                    # Player-clustered paired bootstrap of the MAE gap (GH #573, #594)
just availability-backtest [...]                    # Availability-inclusive backtest (rate vs availability budget, GH #574)
just coverage-report [--min-games N]                # Qualifying-population coverage: player_stats vs nflverse, per season (GH #599)
# Held-out predictions are cached under .cache/holdout/, keyed on (model, train window, eval window,
# model-definition fingerprint), so a second holdout-eval/significance run skips retraining (GH #597).
# The cache is SHARED across git worktrees (GH #629): it resolves to the main checkout's
# .cache/holdout (override with OTTONEU_HOLDOUT_CACHE), so experiment worktrees reuse the main
# checkout's folds instead of recomputing them.
# Editing a model's definition or any feature code invalidates the affected entries automatically;
# pass --no-cache to force a full retrain. After a stats backfill the keys are stale (they don't
# capture DB contents) — clear with `just clear-holdout-cache`.
just clear-holdout-cache                            # Delete the (shared) holdout cache — run after a stats backfill (GH #597, #629)

# Keeper outlook — next-season value distribution + option value (docs/references/keeper-value.md)
just keeper-backtest [--as-of-week 12 0] [--confirm] [--output docs/generated/keeper-value-backtest.md]
                                                    # Rolling-origin backtest: prior vs prior+shrunk vs today's point read
just keeper-publish [--backfill] [--seasons ...] [--dry-run]
                                                    # Fit and write keeper_outlook (weekly via update-keeper-outlook.yml)
just kicker-volume [--simulate REPS --scenario 0-4]
                                                    # Study: is field goal volume the coach, offense or kicker (docs/exec-plans/kicker-volume-study.md)
just kicker-volume-venue                            # Same study, part 2: indoor vs outdoor games
# nflverse weekly files are cached under .cache/keeper_value/ (override with OTTONEU_KEEPER_CACHE).
just trade-exchange [--rebuild-outlooks] [--outlooks db|cache] [--output docs/generated/trade-exchange-rate.md]
                                                    # Keeper $ per this-season $ from trades (docs/references/trade-exchange-rate.md); read-only

# Backfills / seeds
just backfill-nfl-stats [--seasons ...] [--dry-run]    # Backfill nfl_stats from nflverse
just backfill-nfl-stats --fill-missing-teams [--seasons ...] [--dry-run]  # Only set NULL nfl_stats.recent_team
just backfill-nfl-weekly-stats [--seasons 2025 | 2018-2025] [--season-type REG|POST|ALL] [--dry-run]  # Per-game nflverse stats into nfl_weekly_stats (needs migration 061)
just backfill-nfl-weekly-stats --check-parity [--seasons ...] [--dry-run]  # SUM(weekly REG) vs nfl_stats; exits 1 over tolerance. With --dry-run compares the freshly built nflverse frame instead of the table
just backfill-nfl-weekly-stats --current-season        # Print the NFL season in progress (Jan-Feb = previous year)
just backfill-players-gsis-id [--dry-run]              # Backfill players.gsis_id from nfl_weekly_stats and nflverse registry (migration 062)
just backfill-nfl-team-volume [--seasons ...] [--season-type REG|POST|ALL] [--dry-run]  # Backfill team volume + offensive EPA into nfl_team_volume & nfl_team_weekly_volume from PBP (migrations 063, 069)
just backfill-nfl-games [--seasons ...] [--dry-run]  # Backfill the NFL schedule, scores and lines into nfl_games from games.csv (migration 069)
just backfill-draft-capital [--since YYYY] [--dry-run] # Backfill draft_capital from nflverse draft_picks
just backfill-vegas [--since YYYY | --current] [--dry-run]  # Backfill team_vegas_lines from nflverse games.csv (--current = projection season only)
just backfill-depth-charts [--since YYYY] [--until YYYY] [--current] [--dry-run]  # Backfill depth_charts (opening-day depth tier) from nflverse (--current = projection season only)
just backfill-red-zone [--seasons ...] [--dry-run]     # Backfill red_zone_usage (RZ/goal-line carries/targets) from nflverse PBP — issue #671
just backfill-ngs [--seasons ...] [--dry-run]          # Backfill ngs_passing (QB Next Gen Stats: CPOE, aggressiveness, air-yards-to-sticks, …) from nflverse — issue #674
just seed-win-totals --season YYYY                     # Upsert preseason sportsbook win totals (implied_total left NULL until schedule drops)
just scrape-draft-sharks [--season YYYY] [--positions qb rb wr te] [--dry-run]  # Scrape Draft Sharks Half-PPR Superflex auction values (stored ×2 for the $400 cap)
just weekly-projections [--week N] [--season YYYY] [--actuals] [--dry-run]      # Ingest per-game projections from Sleeper into weekly_projections (defaults to the current week)
just weekly-projections-probe --season YYYY --week N                            # Dump a live Sleeper payload + save a fixture, to confirm the stat-key mapping
just scrape-calendar [--dry-run]                      # Scrape the Ottoneu finances Calendar into league_calendar (drives the season-cycle resolver)
just scrape-matchups [--week N] [--dry-run]           # Scrape the league schedule + live/final scores into league_matchups (drives /scoreboard, standings, playoff picture)
just scrape-trades [--no-details] [--dry-run]          # Scrape the trade history page (trades, cap loans, pending trades) into trades + trade_assets (drives /trades)
just scrape-fa-market [--dry-run] [--auctions-only]  # Snapshot open FA auctions + claimable waivers into fa_market (drives the /free-agents market board; logs in for waivers unless --auctions-only), plus recently completed auctions into fa_auction_results
just scrape-lineups [--week N] [--dry-run]            # Scrape each game's box score (both lineups, slots, live points) into matchup_lineups (drives /scoreboard/[gameId] + live projections)
just rebuild-score-worm [--week N] [--all] [--dry-run] # Redraw finished weeks' score worms play by play from nflverse play-by-play into matchup_score_plays
just rebuild-score-worm --calibrate                   # Check the worm's win probability on every finished week (held-out fits); writes nothing
just live-score-worm --once [--dry-run]              # One pass of the live worm: ESPN play-by-play for games in progress, nflverse where published
just live-score-worm --loop                          # Every minute while NFL games are on (the droplet runs it with --if-due)
just post-power-rankings [--week N] [--dry-run]       # Post the published week's community power ranking to Discord (web/scripts/post-power-rankings.ts; never a private week)
just post-vote-reminder [--dry-run]                   # Post the "vote in this week's power rankings" reminder to Discord (web/scripts/post-vote-reminder.ts; only while voting is open)
just post-trades [--max-age-days N] [--dry-run]       # Post new pending/processed trades to Discord with an earned-value read (once each; discord_posts log)
just post-moves-digest [--date YYYY-MM-DD] [--dry-run]  # Post one day's scraped adds + cuts to Discord, grouped by team (default yesterday ET)
just post-pickem --results|--reminder [--week N] [--dry-run]  # Pick'em results (latest final week + season leader) or the pre-lock reminder
just post-auctions [--max-age-days N] [--dry-run] [--seed]  # Post FA auctions opened/closed (winner, price, bids) to Discord; --seed records without sending
just release-notes [--until YYYY-MM-DD] [--dry-run]  # List the past week's merged PRs for the release notes; --dry-run prints the title-only fallback notes (web/scripts/gather-release-notes.ts)

# Ad-hoc DB queries
just py "<python-snippet>"                          # Run a one-off Python snippet against the project venv (read-only diagnostics)
```

## Scheduled & On-Demand Automation

Production scheduling lives in **GitHub Actions** (`.github/workflows/`), not a local cron.
The cron snippets at the bottom of this section are kept only as a reference for what an
equivalent self-hosted setup would look like.

### GitHub Actions

| Workflow | Trigger | What it runs |
|----------|---------|--------------|
| `alert-scheduled-failure.yml` | `workflow_run` of every scheduled workflow | Opens a `scheduled-failure` GitHub issue when a scheduled run fails; closes it on the next success. New scheduled workflows must be added to its list (test-enforced). See [scheduled-job-monitoring.md](references/scheduled-job-monitoring.md). |
| `check-data-freshness.yml` | Daily 15:23 UTC + `workflow_dispatch` | `python -m scripts.check_data_freshness` — fails if inferred transactions are going unsuperseded or an always-on workflow has no recent success. |
| `scrape-player-cards.yml` | Daily 06:40 UTC (recent movers) + Mondays 09:10 UTC (full sweep) + `workflow_dispatch` (`full` input) | `scripts/scrape_player_cards.py --apply [--recent-days 14]` — fetches Ottoneu player cards over plain HTTP (no browser) and upserts transaction history. The endpoint is rate-limited (HTTP 429), so the daily run only fetches players with a recent inferred transaction or new `league_prices` row; exit 3 = rate-limited, 2 = challenged, 1 = incomplete. Replaces the old Playwright `scrape-players.yml`. Honest UA → works on GitHub-hosted runners. Roster/salary comes from `pull-roster-csv.yml`; stats from the nflverse pulls. |
| `pull-roster-csv.yml` | Daily 06:17 UTC + `workflow_dispatch` | `curl` the `/csv/rosters` export → `scripts/reconcile_roster.py --apply --infer-transactions` — lighter-weight roster-state sync (ownership + salary + inferred transactions; no FAs/history). Works from GitHub-hosted runners with an honest User-Agent (a browser-spoof UA, not the datacenter IP, is what trips Cloudflare); `OTTONEU_COOKIE` is an optional fallback. See docs/references/roster-csv-reconciliation.md |
| `scrape-arbitration-progress.yml` | Every 6h (a `gate` job runs `scripts/arb_scrape_gate.py`: scrapes only from `league_calendar` `arb_start` through `arb_end` + 1 day) + `workflow_dispatch` (always scrapes) | `scripts/scrape_arbitration_progress.py` — pulls per-team allocation status via FanGraphs login (`FANGRAPHS_USERNAME` / `FANGRAPHS_PASSWORD`) |
| `scrape-fa-market.yml` | Every 3h at :41 (a `gate` job runs `scripts/fa_market_gate.py`: scrapes only in the `in_season` league phase) + `workflow_dispatch` (always scrapes; `dry_run` input) | `scripts/scrape_fa_market.py` — open auctions (public) + waivers (FanGraphs login) into `fa_market`; revalidates `/free-agents` |
| `scrape-draft-sharks.yml` | Mondays 08:00 UTC + `workflow_dispatch` | `scripts/scrape_draft_sharks.py` — Draft Sharks Half-PPR Superflex auction values (no in-season gate; ×2 for the $400 cap) |
| `pull-matchups.yml` | Daily 11:00 UTC + every 5 min through the Sunday afternoon/evening and the Thursday-, Sunday- and Monday-night windows + hourly Tuesday 13:00–23:00 UTC (when Ottoneu marks the week Final) + `workflow_dispatch` | `scripts/scrape_matchups.py` — the league schedule and live/final scores into `league_matchups` — then `scripts/scrape_lineups.py` — the live week's box scores into `matchup_lineups`. Deliberately **not** gated on the season: the schedule page is public and cheap year-round, and the daily off-season run is what catches next season's schedule the day it posts |
| `rebuild-score-worms.yml` | Daily 15:30 UTC, September–January + `workflow_dispatch` (`week`, `dry_run`) | `scripts/rebuild_score_worm.py` — redraws every finished, not-yet-rebuilt week's score worm play by play from nflverse play-by-play into `matchup_score_plays`. A run with no finished week waiting exits before downloading anything |
| `live-score-worm.yml` | **No cron; manual only** (`dry_run` input). The DigitalOcean droplet runs the worm (`deploy/droplet/`); pg_cron's dispatch of this workflow was unscheduled in migration 065 | `scripts/live_score_worm.py --loop` — the live week's score worms play by play (ESPN for games in progress, nflverse where published), plus the Ottoneu lineup scrape every 5 minutes, until no game is on or about to start |
| `scrape-trade-history.yml` | Every 4 hours (:17) + `workflow_dispatch` | `scripts/scrape_trade_history.py` — the public `/trade_history` list plus one `/view_trade` page per new or pending trade into `trades` + `trade_assets`: cap loans, pending trades (a 48-hour window, hence the cadence) and vetoed/withdrawn ones marked `removed`. A second job then runs `web/scripts/post-trades.ts`, which posts each new pending and processed trade to the league Discord's trade channel once (channel id in the `DISCORD_TRADES_CHANNEL_ID` repo variable; skipped while unset) ([references/discord-feed.md](references/discord-feed.md#trades)). See [references/trades.md](references/trades.md) |
| `pull-weekly-projections.yml` | Daily 11:00 UTC (~7am ET) + Sundays 16:00 UTC (pre-kickoff) + `workflow_dispatch` | `scripts/weekly_projections/ingest.py` — per-game projections from Sleeper. The daily run also pulls actuals for the current and previous week; the Sunday run is projections-only (games in progress). Projections are **gated on `is_weekly_ingest_window()`** — open daily from 1 September through Week 18, so the Week 1 board refreshes through the run-up to kickoff and the job still no-ops all offseason. Actuals are gated separately on `is_nfl_week_live()` (nothing to pull before kickoff). A manual run skips both gates |
| `scrape-league-calendar.yml` | Mondays 12:00 UTC + `workflow_dispatch` | `scripts/scrape_league_calendar.py` — refreshes `league_calendar`, the source of truth for the season-cycle resolver. Plain HTTP with an honest User-Agent; no browser, no login. |
| `post-power-rankings.yml` | **Paused** (Oct 2026; was Thursdays 14:15 UTC) — `workflow_dispatch` only (week, dry-run inputs) | `web/scripts/post-power-rankings.ts` (Node/`tsx`, not Python — it reuses the site's own ranking code) — posts the published week's community power ranking to the league Discord as the league bot. Never posts a week that is not public; a held week no-ops until run by hand. Needs the `DISCORD_TOKEN` secret. See docs/references/podcast-tools.md#the-discord-post |
| `post-vote-reminder.yml` | **Paused** (Oct 2026; was Wednesdays 19:00 + 20:00 UTC, a guard step keeping only the one that is noon in America/Los_Angeles) — `workflow_dispatch` only (dry-run input) | `web/scripts/post-vote-reminder.ts` — posts a reminder to vote, linking `/power-rankings/vote` and showing the Thursday publish deadline. Only posts while listener voting is open (no-ops off-season or when a host published early). Same `DISCORD_TOKEN` secret and channel as `post-power-rankings.yml` |
| `post-moves-digest.yml` | **Paused** — `workflow_dispatch` only (date, dry-run inputs); the daily 13:30 UTC schedule is off | `web/scripts/post-moves-digest.ts` — the previous day's scraped adds and cuts, grouped by team, to the league Discord. Once per day (`discord_posts`); quiet days post nothing. See [references/discord-feed.md](references/discord-feed.md) |
| `post-pickem.yml` | **Paused** (Oct 2026; was daily 15:00 UTC, plus the reminder on Thursdays) — `workflow_dispatch` only (mode, week, dry-run inputs) | `web/scripts/post-pickem.ts` — the latest final week's pick'em winner and season leader (once per week), and the pre-lock reminder. No-ops out of season. See [references/discord-feed.md](references/discord-feed.md#pickem) |
| `post-auctions.yml` | **No cron; manual only** (dry-run, seed inputs). The DigitalOcean droplet runs it every 5 minutes (`deploy/droplet/`) | `scripts/scrape_fa_market.py --auctions-only` (one plain-HTTP page load, plus one per newly closed auction) then `web/scripts/post-auctions.ts` — a Discord post when an FA auction opens and another when it closes, with winner, price and every bid. Replaced the Railway-hosted auction bot. Shares the `scrape-fa-market` concurrency group. See [references/discord-feed.md](references/discord-feed.md#fa-auctions) |
| `weekly-release-notes.yml` | Mondays 13:00 UTC + `workflow_dispatch` (until, dry-run inputs) | `web/scripts/gather-release-notes.ts` lists the past week's merged PRs, Claude (`claude-code-action`) writes `web/content/release-notes/<last Sunday>.md` from them (falling back to PR titles), and the job opens a PR adding it, assigned to the repo owner. Merging publishes it on `/release-notes`. See [references/release-notes.md](references/release-notes.md) |
| `update-projections.yml` | `workflow_dispatch` only (push trigger removed in #622 — promotion is a deliberate local action via `just promote`) | `scripts/update_projections.py` — re-runs the active model and promotes its outputs into `player_projections` |
| `offseason-data-refresh.yml` | Daily 09:00 UTC (Apr–Sep) + `workflow_dispatch` | Refreshes the upcoming season's evolving inputs — `backfill_depth_charts.py --current` (depth charts) + `backfill_vegas_lines.py --current` (Vegas lines) — then `update_projections.py` to re-project. Idempotent; no-ops until the season's nflverse data appears. GH #555 |
| `pull-player-stats.yml` | Tuesdays 14:00 UTC (Sep–Feb) + `workflow_dispatch` (optional seasons input) | `scripts/enqueue.py player-stats` + `scripts/worker.py` — keeps `player_stats` current for the season being played. The target season is resolved from `league_calendar` at run time via `scripts.season.stats_season()`, never hardcoded. Tuesday because the NFL week flips Tuesday 00:00 ET and nflverse republishes `stats_player_reg_{year}.parquet` after Monday night. Before this existed nothing scheduled ever wrote `player_stats`, so the table stopped at the last hand-run backfill and every stats-joined page went blank at the season rollover |
| `update-nfl-weekly-stats.yml` | Tuesdays 10:00 UTC (Sep–Feb) + `workflow_dispatch` (seasons, dry-run inputs) | Refreshes the in-progress NFL season: `scripts/backfill_nfl_stats.py --seasons <season>` (so `nfl_stats` gets in-progress rows) then `scripts/backfill_nfl_weekly_stats.py --seasons <season>`. The season comes from `current_nfl_season` (January/February belong to the previous year), never hardcoded. Feeds the in-season projection vintage; see [exec-plans/stat-projections/07-projection-calendar.md](exec-plans/stat-projections/07-projection-calendar.md) |
| `backfill-nfl-stats.yml` | `workflow_dispatch` only (seasons + dry-run inputs) | `scripts/backfill_nfl_stats.py` — historical NFL stats backfill from nflverse |
| `backfill-player-stats.yml` | `workflow_dispatch` only (seasons input) | Historical Ottoneu `player_stats` backfill. For the *current* season use `pull-player-stats.yml` instead — this one is for filling in past seasons |
| `run-tests.yml` | Push & PR against `main`/`master` | Full CI — Python (`pytest`) + web (Jest) + doc freshness check |
| `claude-code-review.yml` | PR opened by Jules · `/claude-review` comment · `workflow_dispatch` | Claude-driven automated code review on the target PR |

All scheduled scraping workflows that hit Supabase use the **service key**
(`secrets.SUPABASE_SECRET_KEY`) for writes — anon would be blocked by RLS.

### Equivalent local cron (reference only)

```bash
# Daily Ottoneu data over plain HTTP (no browser): roster/salary from the CSV
# export, then transaction history from each player card.
17 6 * * * cd /path/to/ottoneu_db && source venv/bin/activate && python scripts/reconcile_roster.py --apply --infer-transactions
40 6 * * * cd /path/to/ottoneu_db && source venv/bin/activate && python scripts/scrape_player_cards.py --apply --recent-days 14
# nflverse stats batch (browser-free queue):
0 7 * * * cd /path/to/ottoneu_db && source venv/bin/activate && python scripts/enqueue.py batch && python scripts/worker.py

# Every 6 hours (Jan-Mar): scrape arbitration progress
0 */6 * 1-3 * cd /path/to/ottoneu_db && source venv/bin/activate && python scripts/scrape_arbitration_progress.py
```
