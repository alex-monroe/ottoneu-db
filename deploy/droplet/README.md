# Droplet jobs

systemd units for the scheduled jobs that run on the DigitalOcean droplet
(`sofa-db-server`, Ubuntu 24.04, user `deploy`) instead of GitHub Actions.
GitHub started frequent schedules far too late on busy days. The matching
workflows have no schedule now and are kept for manual runs.

## Live score worm

`ottoneu-live-worm.timer` fires every minute and starts
`ottoneu-live-worm.service`, which runs `scripts/live_score_worm.py --loop --if-due`.
`--if-due` exits at once unless nflverse's schedule has a kickoff within 15
minutes or a game that may still be on (kicked off in the last 4½ hours), and
no other loop is running (no heartbeat in `live_worm_state` in the last 3
minutes). The schedule is cached in `.cache/live_worm_games.csv` and
refreshed every 6 hours, so idle runs never call the live feed (Realtime Sports
API by default, which needs `REALTIME_SPORTS_API_KEY` in `.env`; ESPN and CBS
both block the droplet's IP). A loop runs until no game is on or about to start, or for 340
minutes; the timer starts the next one. It exits non-zero after 10 failed passes
or 3 failed box-score scrapes in a row, so its health check alerts, and pushes
`next_kickoff` out so `--if-due` waits 20 minutes before trying again rather
than retrying a dead feed every minute. Until a pass succeeds again
(`live_worm_state.failing_since`), the runs in between exit non-zero too, so
the check stays down through the outage rather than flapping up and down.

## Post Auctions

`ottoneu-post-auctions.timer` runs `post-auctions.sh` every five minutes: the
same two steps as `.github/workflows/post-auctions.yml` (scrape the public
auctions page, then post what opened or closed to #auctions). `discord_posts`
is claimed before each send, so a manual workflow run overlapping it never posts
twice. The script takes `/run/lock/ottoneu-fa-market.lock`, which any other
droplet job that rewrites `fa_market` must take too.

## Self-hosted Supabase

`ottoneu-supabase-health.timer` runs `supabase-health.sh` every five minutes.
It checks `https://db.rosterloom.com` end to end: Auth's health endpoint and a
PostgREST request. The stack itself runs under Docker Compose in `~/supabase`;
see [deploy/supabase/README.md](../supabase/README.md).

## Auto-deploy

`ottoneu-auto-deploy.timer` runs `auto-deploy.sh` every five minutes: it
fast-forwards `~/ottoneu-db` to `origin/main`, so a merged PR is live here within
about five minutes. Nothing is restarted, because every job is a fresh process
that picks up the new code on its next run. It does nothing while a live worm
loop is running (from 15 minutes before kickoff until the games end), since that
loop would keep its old code anyway; to ship a worm fix during a game, pull and
restart by hand:

```bash
cd ~/ottoneu-db && git pull --ff-only && sudo systemctl restart ottoneu-live-worm.service
```

Python and web dependencies are reinstalled when `pyproject.toml` or
`web/package-lock.json` changes. systemd units are not: they need `sudo`, so when
a merged unit differs from the installed one the run fails, and its check stays
down, until you run the install commands below. Local commits or conflicting
edits in the checkout also fail the run rather than being overwritten.

To pause it: `sudo systemctl stop ottoneu-auto-deploy.timer` (`start` resumes).

## Alerts

Every unit runs its job through `run-checked.sh <check> <command>`, which pings
Healthchecks.io at `https://hc-ping.com/<HC_PING_KEY>/<check>`: `/start`, then
the exit status with the last 10 KB of output. Healthchecks alerts (to the
channels set on the project) when a run fails, or when no ping arrives within
the check's period plus grace, which is how a dead droplet or a stopped timer
shows up. A check is created on its first ping; set its schedule then:

| Check | Period | Grace | Why |
|---|---|---|---|
| `post-auctions` | 5 min | 10 min | runs every five minutes, all year |
| `live-worm` | 1 min | 6 h | runs every minute, but a loop may run 340 minutes before it reports |
| `auto-deploy` | 5 min | 10 min | runs every five minutes; fails when main can't be pulled or a unit needs installing |
| `supabase-health` | 5 min | 10 min | `supabase-health.sh` checks the self-hosted API's public URL every five minutes |

Without `HC_PING_KEY` in `.env` the jobs still run, unreported. DigitalOcean
Monitoring alert policies cover the machine itself (memory, disk, CPU).

## Install or update

Code updates itself (see Auto-deploy). Run this on a new droplet, or when a unit
file changed:

```bash
cd ~/ottoneu-db && git pull && venv/bin/pip install -q -e . && (cd web && npm ci --no-audit --no-fund)
sudo cp deploy/droplet/ottoneu-*.service deploy/droplet/ottoneu-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ottoneu-live-worm.timer ottoneu-post-auctions.timer ottoneu-supabase-health.timer ottoneu-auto-deploy.timer
```

Node 22 comes from NodeSource's apt repo. Secrets, all mode 600 and gitignored:

- `~/ottoneu-db/.env`: `SUPABASE_URL`, `SUPABASE_KEY` (the secret key),
  `REVALIDATE_SECRET`, `HC_PING_KEY`, `REALTIME_SPORTS_API_KEY` (the live
  worm's play-by-play feed), and optionally `OTTONEU_COOKIE`.
- `~/ottoneu-db/web/.env.local`: `NEXT_PUBLIC_SUPABASE_URL`,
  `NEXT_PUBLIC_SUPABASE_ANON_KEY` and `SUPABASE_SECRET_KEY` (both the secret
  key, as in the workflow), and `DISCORD_TOKEN`.

## Watch it

```bash
systemctl list-timers 'ottoneu-*'
journalctl -u ottoneu-live-worm -f
journalctl -u ottoneu-post-auctions -f
journalctl -u ottoneu-auto-deploy -n 50
```
