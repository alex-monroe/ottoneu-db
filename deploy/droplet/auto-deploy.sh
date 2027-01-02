#!/usr/bin/env bash
# Keep the droplet's checkout on origin/main (ottoneu-auto-deploy.timer, every
# five minutes). Nothing needs restarting: every job is a fresh process, so its
# next run uses the new code. A live worm loop is the exception (it keeps the
# code it started with for hours), so nothing is pulled while one is running.
#
# Dependencies are reinstalled only when their files change. Installing systemd
# units needs sudo, so a changed unit fails the run (and its health check) with
# the command to run by hand, until it is installed.
set -euo pipefail

repo="${DEPLOY_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}"
unit_dir="${DEPLOY_UNIT_DIR:-/etc/systemd/system}"
lock="${DEPLOY_LOCK:-/run/lock/ottoneu-fa-market.lock}"

fetch() {  # one GitHub hiccup should not raise an alert
  local try
  for try in 1 2 3; do
    git fetch --quiet origin main && return 0
    [ "$try" = 3 ] || sleep 5
  done
  echo "git fetch failed three times"
  return 1
}

# install_if_changed <stamp> <label> <dependency file> <command...>
# The stamp is written only after a successful install, so a failed one is retried.
install_if_changed() {
  local stamp="$1" label="$2" file="$3" hash
  shift 3
  hash="$(git hash-object "$file")"
  [ "$(cat "$stamp" 2>/dev/null)" = "$hash" ] && return 0
  echo "Installing $label"
  "$@"
  echo "$hash" > "$stamp"
}

# In a function, so bash has read all of it before the pull replaces this file.
main() {
  cd "$repo"
  local state before after unit stale=0

  state="$(systemctl show ottoneu-live-worm.service -p ActiveState --value)"
  case "$state" in
    inactive|failed) ;;
    *) echo "Live worm is running ($state); not deploying now."; return 0 ;;
  esac

  # Post Auctions runs from web/node_modules, which npm ci deletes and rebuilds.
  exec 9>"$lock"
  flock -w 120 9

  fetch
  before="$(git rev-parse --short HEAD)"
  git merge --quiet --ff-only origin/main
  after="$(git rev-parse --short HEAD)"
  if [ "$before" = "$after" ]; then
    echo "Up to date at $after"
  else
    echo "Deployed $before -> $after"
    git log --oneline "$before..$after"
  fi

  install_if_changed venv/.deployed-deps "Python dependencies" pyproject.toml \
    venv/bin/pip install -q -e .
  install_if_changed web/node_modules/.deployed-deps "web dependencies" web/package-lock.json \
    npm --prefix web ci --no-audit --no-fund

  for unit in deploy/droplet/ottoneu-*.service deploy/droplet/ottoneu-*.timer; do
    if ! cmp -s "$unit" "$unit_dir/$(basename "$unit")"; then
      echo "Not installed or out of date: $(basename "$unit")"
      stale=1
    fi
  done
  if [ "$stale" = 1 ]; then
    echo "Install the systemd units by hand: see 'Install or update' in deploy/droplet/README.md"
    return 1
  fi
}

main "$@"
exit
