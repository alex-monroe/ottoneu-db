-- Migration 067: remember that the live score worm is failing, across loops.
--
-- When a loop gives up (10 failed passes in a row) it exits non-zero, so the
-- droplet's Healthchecks check goes DOWN, and it pushes next_kickoff out so
-- `--if-due` waits 20 minutes before trying again (PR #843). But the runs in
-- between, which find nothing due, exited 0, and Healthchecks counted each as
-- a recovery: an outage became a DOWN/UP email pair every 30 minutes.
--
-- failing_since is set by the first loop that gives up and cleared by the next
-- pass that succeeds. While it is set, a run that finds nothing due exits
-- non-zero too, so the check stays DOWN for the whole outage and goes UP once,
-- when the feed comes back.

ALTER TABLE live_worm_state ADD COLUMN IF NOT EXISTS failing_since timestamptz;
