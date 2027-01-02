# Justfile — Common recipes for the Ottoneu DB project
# Usage: just <recipe>  |  just --list

# Linked worktrees (.claude/worktrees/*) have no venv of their own, so fall back to
# the main checkout's. PYTHONPATH then pins `import scripts.*` to *this* checkout:
# without it the editable install (which points at the main checkout) would
# silently run main's code instead of the worktree's edits.
main_root := `dirname "$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || echo "$PWD/.git")"`
venv    := if path_exists(justfile_directory() / "venv/bin/python") == "true" { justfile_directory() / "venv" } else { main_root / "venv" }
python  := venv / "bin/python"
pytest  := venv / "bin/pytest"
uv      := venv / "bin/uv"
export PYTHONPATH := justfile_directory()

# Show all available recipes
default:
    @just --list

# ──────────────────────────────────────────────
# Setup
# ──────────────────────────────────────────────

# Install all dependencies (Python + Node) from the pinned lock
install:
    # Pin the interpreter: macOS's system python3 is 3.9, below requires-python.
    uv venv --seed --python 3.12 venv 2>/dev/null || python3.12 -m venv venv
    venv/bin/pip install -r requirements.txt
    venv/bin/playwright install chromium
    cd web && npm install

# Python finds the main checkout's .env by searching upward, but Next.js only reads web/.env.local in
# its own directory — so link it (a symlink keeps one copy of the secrets). web/node_modules is per-checkout.
# Prepare a linked worktree (.claude/worktrees/*) — links web/.env.local, installs web/node_modules
worktree-setup:
    @if [ ! -e web/.env.local ] && [ -f "{{main_root}}/web/.env.local" ] && [ "{{main_root}}" != "{{justfile_directory()}}" ]; then ln -s "{{main_root}}/web/.env.local" web/.env.local && echo "Linked web/.env.local from the main checkout"; fi
    @# Only install when missing: `npm ci` deletes node_modules first, and inside the sandbox the reinstall
    @# fails on protected .idea dirs (iconv-lite ships one), leaving a broken half-tree. Refresh stale deps with
    @# an approved, unsandboxed `cd web && npm ci`.
    @if [ -d web/node_modules/.bin ]; then echo "web/node_modules present — leaving it alone (refresh: cd web && npm ci)"; else cd web && npm ci --prefer-offline --no-audit --no-fund; fi

# Regenerate the dependency lock (uv.lock) + the pip-installable export (requirements.txt)
# after editing dependencies in pyproject.toml. Requires uv (in the dev extras).
lock:
    {{uv}} lock
    {{uv}} export --extra dev --no-hashes -o requirements.txt

# Regenerate the league-constant blocks in scripts/config.py + web/lib/config.ts from config.json
gen-config:
    {{python}} scripts/gen_config.py

# Diagnose known environment traps (offline, ~1s) — run this first when something is off
doctor:
    {{python}} scripts/doctor.py

# ──────────────────────────────────────────────
# Frontend
# ──────────────────────────────────────────────

# Start Next.js dev server on localhost:3000
dev:
    cd web && npm run dev

# Stop any running Next dev server and stray Turbopack/postcss workers
dev-stop:
    -pkill -f "next-server" 2>/dev/null; pkill -f "next dev" 2>/dev/null; pkill -f ".next/dev/build" 2>/dev/null; true

# Production build (validates correctness)
build:
    cd web && npm run build

# Run ESLint on web/
lint:
    cd web && npm run lint

# TypeScript type checking
typecheck:
    cd web && npx tsc --noEmit

# ──────────────────────────────────────────────
# Testing
# ──────────────────────────────────────────────

# Run all tests (Python + web)
test: test-python test-web

# Prints the result line + total coverage; `just py-coverage` shows the per-file table
# Run Python tests with coverage
test-python:
    {{pytest}} -o addopts= --cov=scripts --cov-report= -q --no-header -p no:warnings
    @echo "coverage: $({{python}} -m coverage report --format=total)%  (per-file: just py-coverage)"

# Per-file Python coverage with missing lines, from the last `just test-python` run
py-coverage:
    {{python}} -m coverage report -m --skip-covered

# Run Jest tests with coverage
test-web:
    cd web && npx jest --coverage

# Run a single web test file (no coverage)  (e.g. just test-web-file __tests__/lib/session.test.ts)
test-web-file file:
    cd web && npx jest {{file}} --no-coverage

# ──────────────────────────────────────────────
# Backend
# ──────────────────────────────────────────────

# Scrape player-card transaction history over HTTP for every DB player id (dry-run by default).
# Add --apply to write. e.g. just scrape-player-cards --apply ; just scrape-player-cards --player-id 11818
scrape-player-cards *args:
    {{python}} scripts/scrape_player_cards.py {{args}}

# Reconcile league_prices from the /csv/rosters export (dry-run by default). Add --apply --infer-transactions to write.
# Fetches over HTTP (needs a residential IP or OTTONEU_COOKIE); or pass --file roster.csv. e.g. just reconcile-roster --file roster.csv --apply
reconcile-roster *args:
    {{python}} scripts/reconcile_roster.py {{args}}

# Delete inferred transactions that a real player-card row supersedes (dry-run by default).
# Runs automatically after just scrape-player-cards --apply; this is the manual/backfill path.
# e.g. just dedupe-transactions --verbose ; just dedupe-transactions --apply
dedupe-transactions *args:
    {{python}} -m scripts.transaction_dedupe {{args}}

# Audit the transaction log against the roster state machine: a player can be added
# only from FA, cut only by his owner, traded only out of the team that holds him.
# Dry-run by default; --apply deletes the INFERRED rows that break it (card rows are
# only ever reported). Exits nonzero if a card row violates the machine.
# e.g. just check-transactions --verbose ; just check-transactions --apply
check-transactions *args:
    {{python}} -m scripts.transaction_state_machine {{args}}

# Fail if scheduled data has gone stale: inferred transactions the card scrape should
# have replaced, plus (in CI, with GITHUB_TOKEN) workflows that have not succeeded lately.
# Read-only. Runs daily in check-data-freshness.yml; see docs/references/scheduled-job-monitoring.md.
check-freshness *args:
    {{python}} -m scripts.check_data_freshness {{args}}

# Update player projections (VORP/surplus/arbitration now computed in the web UI)
analyze:
    {{python}} scripts/update_projections.py

# Verify database contents
check-db:
    {{python}} scripts/check_db.py

# Build the roster-question context pack (live league data). Actual production in season,
# preseason projections offseason  (e.g. just roster-context --season 2026 --source projection)
roster-context *args:
    {{python}} scripts/roster_context_pack.py {{args}}

# Manage OAuth clients for the MCP server (create | list | revoke)
# Only needed for clients that can't self-register via DCR — e.g. Gemini Spark's
# "Advanced features" manual path. See docs/references/mcp-server.md
# e.g. just oauth-client create --name "Gemini Spark" --redirect-uri https://host/callback
oauth-client *args:
    {{python}} scripts/oauth_client.py {{args}}

# Sign in as the e2e agent user and save a Playwright storageState (.cache/e2e/storage-state.json)
# Needs E2E_EMAIL / E2E_PASSWORD; target the live site with E2E_BASE_URL=https://sofa-db.vercel.app
# See docs/references/autonomous-operation.md#e2e-test-account
e2e-login:
    {{python}} scripts/e2e_login.py

# Explore other public Ottoneu leagues → local SQLite (discover | scrape | report | query)
# e.g. just league-explorer discover ; just league-explorer scrape --discovered
# See docs/references/league-explorer.md
league-explorer *args:
    {{python}} scripts/league_explorer/cli.py {{args}}

# ──────────────────────────────────────────────
# Harness checks
# ──────────────────────────────────────────────

# Run architectural/structural tests only
check-arch: check-migrations
    {{pytest}} scripts/tests/test_architecture.py -v
    cd web && npx jest __tests__/lib/architecture.test.ts --no-coverage

# Lint the migrations/ directory naming + sequence (offline; see migrations/README.md)
check-migrations:
    {{pytest}} scripts/tests/test_migrations.py -v

# Check documentation freshness
check-docs:
    {{python}} scripts/check_docs_freshness.py --strict

# On-demand DB schema drift check: live DB vs web/types/supabase.ts + db-schema.md (read-only)
check-schema:
    {{python}} scripts/check_schema.py

# ── Self-hosted Postgres on the droplet (over `ssh sofa`; see deploy/supabase/README.md) ──
# Read-only SQL or a psql meta-command (\dt, \d players) as agent_readonly
sql query:
    deploy/supabase/db.sh sql {{quote(query)}}

# Apply a migration file in one transaction and record it in schema_migrations (--dry-run rolls back)
migrate file *flags:
    deploy/supabase/db.sh migrate {{file}} {{flags}}

# Generate TypeScript types (fp_ stripped) into .cache/ for merging into web/types/supabase.ts
gen-types:
    deploy/supabase/db.sh gen-types

# Supabase's schema linter (stands in for the hosted security/performance advisors)
db-lint:
    deploy/supabase/db.sh lint

# Permission-friction report: prompt rate trend + regression check (see docs/references/autonomous-operation.md)
permission-report *args:
    python3 .claude/hooks/permission_report.py {{args}}

# Sync .claude/settings.json's permission policy into Google Antigravity's local config (dry run; --apply writes)
antigravity-setup *args:
    {{python}} scripts/antigravity_setup.py {{args}}

# Fast pre-PR gate (<30s): lint + typecheck + both test suites (no coverage) + doc checks.
# Mirrors CI's pass/fail so failures are caught locally, not in a multi-minute runner round-trip.
preflight: lint typecheck
    {{pytest}} --no-cov -q --no-header -p no:warnings
    cd web && npx jest --no-coverage --ci
    {{python}} scripts/check_docs_freshness.py --strict

# Install the opt-in pre-push hook that runs `just preflight` (skip a push with --no-verify)
install-hooks:
    cp scripts/git-hooks/pre-push "$(git rev-parse --git-common-dir)/hooks/pre-push"
    chmod +x "$(git rev-parse --git-common-dir)/hooks/pre-push"
    @echo "Installed pre-push hook. Skip a push with: git push --no-verify  (or SKIP_PREFLIGHT=1 git push)"

# Full CI suite (lint + typecheck + tests + doc checks)
ci: lint typecheck test check-docs

# ──────────────────────────────────────────────
# Projection CLI — fixed args
# ──────────────────────────────────────────────

# Generate projections for a model  (e.g. just project v24_learned_elite)
project model seasons="2022,2023,2024,2025":
    {{python}} scripts/feature_projections/cli.py run --model {{model}} --seasons {{seasons}}

# Backtest a model against actuals  (e.g. just backtest v24_learned_elite)
backtest model seasons="2022,2023,2024,2025":
    {{python}} scripts/feature_projections/cli.py backtest --model {{model}} --test-seasons {{seasons}}

# Backtest the rookie (0-history) projection path  (e.g. just rookie-backtest --seasons 2023,2024,2025)
rookie-backtest *args:
    {{python}} scripts/feature_projections/rookie_backtest.py {{args}}

# Train a learned model  (e.g. just train v24_learned_elite)
train model seasons="2021,2022,2023,2024,2025":
    {{python}} scripts/feature_projections/train_model.py --model {{model}} --seasons {{seasons}}

# Held-out re-rank: retrain learned models on a clean window, score all models OOS (GH #572)
#   rolling-origin folds (#594): just holdout-eval --protocol rolling --eval-seasons 2023,2024,2025 --min-train-season 2021
holdout-eval *args:
    {{python}} scripts/feature_projections/holdout_eval.py {{args}}

# Per-stat held-out eval of a stat_* model vs its parent, naive prior-season rate and position mean
#   e.g. just stat-eval --model stat_a02_age --parent stat_a01_marcel  (protocol: docs/exec-plans/stat-projections/09-stat-model-ledger.md)
stat-eval *args:
    {{python}} -m scripts.feature_projections.stat_eval {{args}}

# Keeper outlook (option value) backtest: leakage-free rolling origin, prior vs shrunk vs point
#   e.g. just keeper-backtest --as-of-week 12 0 --confirm --output docs/generated/keeper-value-backtest.md
keeper-backtest *args:
    {{python}} -m scripts.keeper_value.backtest {{args}}

# Kicker volume study: coach vs offense vs kicker (~1 min; downloads ~450 MB once; no database)
kicker-volume *args:
    {{python}} -m scripts.kicker_volume.study {{args}}

# Kicker volume study, part 2: indoor vs outdoor games
kicker-volume-venue *args:
    {{python}} -m scripts.kicker_volume.venue {{args}}

# Fit the keeper outlook and write keeper_outlook (current season; --backfill for history, --dry-run)
keeper-publish *args:
    {{python}} -m scripts.keeper_value.publish {{args}}

# Team exchange rate between this-season and keeper value, from trades (read-only; docs/references/trade-exchange-rate.md)
#   e.g. just trade-exchange --rebuild-outlooks --output docs/generated/trade-exchange-rate.md
trade-exchange *args:
    cd web && node --env-file-if-exists=.env.local --import tsx scripts/export-trade-exchange.ts
    {{python}} -m scripts.trade_exchange.fit {{args}}

# Clear the (worktree-shared) holdout-eval cache — run after any stats backfill (GH #597, #629)
clear-holdout-cache:
    {{python}} -m scripts.feature_projections.holdout_cache --clear

# Paired bootstrap (player-clustered): is the held-out MAE gap between two models significant? (GH #573, #594)
#   e.g. just significance v14_qb_starter v31_depth_chart
#   rolling: just significance NEW v14_qb_starter --protocol rolling --eval-seasons 2023,2024,2025 --min-train-season 2021
significance model_a model_b *args:
    {{python}} scripts/feature_projections/significance.py {{model_a}} {{model_b}} {{args}}

# Availability-inclusive backtest: keep injured/partial seasons, measure the availability budget (GH #574)
availability-backtest *args:
    {{python}} scripts/feature_projections/availability_backtest.py {{args}}

# Qualifying-population coverage analysis: player_stats vs nflverse, per season (GH #599)
coverage-report *args:
    {{python}} scripts/feature_projections/coverage_analysis.py {{args}}

# Promote a model to production  (e.g. just promote v24_learned_elite)
promote model:
    {{python}} scripts/feature_projections/cli.py promote --model {{model}}

# Compare two or more models  (e.g. just compare v23_baseline,v24_learned_elite 2024)
compare models season="2024":
    {{python}} scripts/feature_projections/cli.py compare --models {{models}} --season {{season}}

# List all available model definitions
# Grouped by lifecycle status; archived experiments are hidden by default.
# e.g. just list-models --all ; just list-models --check  (label vs DB is_active)
list-models *args:
    {{python}} scripts/feature_projections/cli.py list {{args}}

# ──────────────────────────────────────────────
# Projection CLI — variadic passthrough
# ──────────────────────────────────────────────

# Per-player diagnostics  (e.g. just diagnostics --model v24 --season 2025 --top 20)
diagnostics *args:
    {{python}} scripts/feature_projections/cli.py diagnostics {{args}}

# Segmented accuracy analysis  (e.g. just segment-analysis --segments experience,age_bucket)
segment-analysis *args:
    {{python}} scripts/feature_projections/cli.py segment-analysis {{args}}

# Learned-model feature importance: correlations, VIF, |coef|×scale ranking  (e.g. just feature-analysis --model v44_eb_pooling_perpos)
feature-analysis *args:
    {{python}} scripts/feature_projections/feature_analysis.py {{args}}

# Generate accuracy report  (e.g. just accuracy-report --run-backtest)
accuracy-report *args:
    {{python}} scripts/feature_projections/accuracy_report.py {{args}}

# ──────────────────────────────────────────────
# Backfills / seeds
# ──────────────────────────────────────────────

# Backfill NFL stats  (e.g. just backfill-nfl-stats --seasons 2024 ; or --seasons 2018 2019 2020 ; --dry-run supported)
backfill-nfl-stats *args:
    {{python}} scripts/backfill_nfl_stats.py {{args}}

# Backfill weekly NFL stats into nfl_weekly_stats  (e.g. just backfill-nfl-weekly-stats --seasons 2025 ; --seasons 2018-2025 ; --season-type REG|POST|ALL ; --dry-run ; --check-parity [--dry-run] ; --current-season prints the NFL season in progress)
backfill-nfl-weekly-stats *args:
    {{python}} scripts/backfill_nfl_weekly_stats.py {{args}}

# Backfill players.gsis_id from nfl_weekly_stats and nflverse registry  (e.g. just backfill-players-gsis-id --dry-run)
backfill-players-gsis-id *args:
    {{python}} scripts/backfill_players_gsis_id.py {{args}}

# Backfill team offensive volume from nflverse PBP  (e.g. just backfill-nfl-team-volume --seasons 2025 ; --seasons 2010-2026 ; --dry-run)
backfill-nfl-team-volume *args:
    {{python}} scripts/backfill_nfl_team_volume.py {{args}}

# Backfill the NFL schedule, scores and lines into nfl_games  (e.g. just backfill-nfl-games ; --seasons 2025 2026 ; --dry-run)
backfill-nfl-games *args:
    {{python}} scripts/backfill_nfl_games.py {{args}}

# Backfill draft capital  (e.g. just backfill-draft-capital --since 2010 ; --dry-run supported)
backfill-draft-capital *args:
    {{python}} scripts/backfill_draft_capital.py {{args}}

# Backfill Vegas lines  (e.g. just backfill-vegas --since 2016 ; --dry-run supported)
backfill-vegas *args:
    {{python}} scripts/backfill_vegas_lines.py {{args}}

# Backfill depth charts  (e.g. just backfill-depth-charts --since 2016 ; --dry-run supported)
backfill-depth-charts *args:
    {{python}} scripts/backfill_depth_charts.py {{args}}

# Backfill red-zone usage from nflverse PBP  (e.g. just backfill-red-zone --seasons 2018-2025 ; --dry-run supported)
backfill-red-zone *args:
    {{python}} scripts/backfill_red_zone.py {{args}}

# Backfill NGS passing metrics from nflverse Next Gen Stats  (e.g. just backfill-ngs --seasons 2018-2025 ; --dry-run supported)
backfill-ngs *args:
    {{python}} scripts/backfill_ngs_passing.py {{args}}

# Seed preseason win totals  (e.g. just seed-win-totals --season 2026)
seed-win-totals *args:
    {{python}} scripts/seed_preseason_win_totals.py {{args}}

# Scrape Draft Sharks auction values (x2 for the $400 cap)  (e.g. just scrape-draft-sharks --season 2026 --dry-run)
scrape-draft-sharks *args:
    {{python}} scripts/scrape_draft_sharks.py {{args}}

# Ingest the week's per-game projections from Sleeper into weekly_projections.
# Defaults to the current NFL week (Tuesday flip). Add --actuals to backfill a
# played week's results. e.g. just weekly-projections --week 3 --season 2025 --dry-run
weekly-projections *args:
    {{python}} -m scripts.weekly_projections.ingest {{args}}

# Dump a live Sleeper payload and save a fixture, to confirm the stat-key mapping.
# The endpoint is permitted but undocumented, so run this after any parse failure.
# e.g. just weekly-projections-probe --season 2025 --week 1
weekly-projections-probe *args:
    {{python}} -m scripts.weekly_projections.ingest --probe {{args}}

# Scrape the Ottoneu finances Calendar into league_calendar (drives the season-cycle resolver)
scrape-calendar *args:
    {{python}} scripts/scrape_league_calendar.py {{args}}

# Scrape the league schedule + live/final scores into league_matchups (drives the
# scoreboard, standings and playoff picture). Safe to re-run: it upserts on game id.
# e.g. just scrape-matchups --dry-run ; just scrape-matchups --week 3
scrape-matchups *args:
    {{python}} scripts/scrape_matchups.py {{args}}

# Scrape the trade history page (trades, cap loans, pending trades) into trades +
# trade_assets. Safe to re-run: it upserts on Ottoneu's trade id.
# e.g. just scrape-trades --dry-run ; just scrape-trades --no-details
scrape-trades *args:
    {{python}} scripts/scrape_trade_history.py {{args}}

# Scrape each game's box score (both lineups, slots, live points) into matchup_lineups.
# e.g. just scrape-lineups --dry-run ; just scrape-lineups --week 3
scrape-lineups *args:
    {{python}} scripts/scrape_lineups.py {{args}}

# Rebuild finished games' score worms play by play from nflverse play-by-play.
# e.g. just rebuild-score-worm --dry-run ; just rebuild-score-worm --week 3
rebuild-score-worm *args:
    {{python}} scripts/rebuild_score_worm.py {{args}}

# Keep the live week's score worms current from Realtime Sports API (`--feed cbs|espn` also supported) + nflverse play-by-play.
# e.g. just live-score-worm --once --dry-run ; just live-score-worm --loop
live-score-worm *args:
    {{python}} scripts/live_score_worm.py {{args}}

# Snapshot the open FA market (active auctions + claimable waivers) into fa_market.
# Logs in with FANGRAPHS_USERNAME/PASSWORD for waivers; auctions-only without them
# or with --auctions-only. Also stores recently completed auctions (fa_auction_results).
# e.g. just scrape-fa-market --dry-run ; just scrape-fa-market --auctions-only
scrape-fa-market *args:
    {{python}} scripts/scrape_fa_market.py {{args}}

# Post the week's community power ranking to Discord (reads web/.env.local; needs
# DISCORD_TOKEN + DISCORD_CHANNEL_ID unless --dry-run). Only ever posts a public week.
# e.g. just post-power-rankings --dry-run ; just post-power-rankings --week 4
post-power-rankings *args:
    cd web && npm run post-power-rankings -- {{args}}

# Remind the league Discord to vote in this week's power rankings (only while
# listener voting is open). e.g. just post-vote-reminder --dry-run
post-vote-reminder *args:
    cd web && npm run post-vote-reminder -- {{args}}

# League Discord feed (docs/references/discord-feed.md). Each posts at most once
# per item (discord_posts log); --dry-run prints and records nothing.
# Post new pending/processed trades. e.g. just post-trades --dry-run --max-age-days 7
post-trades *args:
    cd web && npm run post-trades -- {{args}}

# Post one day's adds and cuts (default yesterday). e.g. just post-moves-digest --dry-run --date 2026-10-15
post-moves-digest *args:
    cd web && npm run post-moves-digest -- {{args}}

# Pick'em results (latest final week) or the pre-lock reminder.
# e.g. just post-pickem --results --dry-run ; just post-pickem --reminder --dry-run
post-pickem *args:
    cd web && npm run post-pickem -- {{args}}

# Post FA auctions opened/closed since the last run (reads fa_market + fa_auction_results).
# --seed records what is due as posted without sending (cut-over from the old bot).
# e.g. just post-auctions --dry-run ; just post-auctions --seed
post-auctions *args:
    cd web && npm run post-auctions -- {{args}}

# Weekly release notes (docs/references/release-notes.md): list last week's merged
# PRs. e.g. just release-notes --dry-run ; just release-notes --until 2026-10-19 --dry-run
release-notes *args:
    cd web && npm run gather-release-notes -- {{args}}

# ──────────────────────────────────────────────
# Ad-hoc DB queries
# ──────────────────────────────────────────────

# Run a one-off Python snippet against the project venv (read-only diagnostics)
# Usage: just py "from scripts.config import get_supabase_client; print(get_supabase_client().table('players').select('id', count='exact').execute().count)"
py snippet:
    {{python}} -c {{quote(snippet)}}
