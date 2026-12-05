#!/usr/bin/env python3
"""Apply LB_MISFIRE_NOV18 to /opt/bot/runtime.py (or a copy).

Root cause (2026-11-18, log proof): leaderboard_job runs every 30s but
EVERY tick is logged "Run time of job leaderboard_job was missed by 0:00:01-4".
The registration has NO job_kwargs, so APScheduler defaults apply:
misfire_grace_time=1s. Any run delayed >1s by the busy event loop is SKIPPED
(never executes) -- the leaderboard post never refreshes, so a fresh 14x
($DACT / @Vortex_calls) never appears. Same flaw on champions_job.

Fix: job_kwargs={"max_instances": 1, "coalesce": True,
"misfire_grace_time": 60} on both jobs. A run delayed up to 60s still
executes instead of being dropped; coalesce keeps one pending run max.

Idempotent. Fail-safe: if an anchor is missing, prints ANCHOR MISSING and
writes nothing. Makes a .bak_lb_misfire_nov18 backup first.
Usage: python3 apply_lb_misfire_nov18.py [path/to/runtime.py]
Default path: /opt/bot/runtime.py
"""
import sys, shutil

MARKER = "LB_MISFIRE_NOV18"
path = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot/runtime.py"

with open(path, encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print("ALREADY APPLIED -- marker present, nothing changed.")
    sys.exit(0)

old_lb = (
    '    app.job_queue.run_repeating(leaderboard_job,     interval=max(5, int(os.environ.get("LEADERBOARD_INTERVAL_SECONDS", "20") or 20)), first=45)    # slowed from 5s: frequent edits were flooding the shared userbot connection'
)
new_lb = (
    '    app.job_queue.run_repeating(leaderboard_job,     interval=max(5, int(os.environ.get("LEADERBOARD_INTERVAL_SECONDS", "20") or 20)), first=45, job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 60})  # LB_MISFIRE_NOV18: grace 60s so a busy event loop no longer skips the run -- slowed from 5s: frequent edits were flooding the shared userbot connection'
)

old_ch = (
    '    app.job_queue.run_repeating(champions_job,       interval=max(5, int(os.environ.get("CHAMPIONS_INTERVAL_SECONDS", "20") or 20)), first=50)    # slowed from 5s: frequent edits were flooding the shared userbot connection'
)
new_ch = (
    '    app.job_queue.run_repeating(champions_job,       interval=max(5, int(os.environ.get("CHAMPIONS_INTERVAL_SECONDS", "20") or 20)), first=50, job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 60})  # LB_MISFIRE_NOV18: grace 60s so a busy event loop no longer skips the run -- slowed from 5s: frequent edits were flooding the shared userbot connection'
)

for name, old, new in (("leaderboard_job", old_lb, new_lb), ("champions_job", old_ch, new_ch)):
    if old not in src:
        print(f"ANCHOR MISSING for {name} -- nothing written. Stop and report this.")
        sys.exit(1)
    if src.count(old) != 1:
        print(f"ANCHOR NOT UNIQUE for {name} (count={src.count(old)}) -- nothing written.")
        sys.exit(1)

shutil.copy2(path, path + ".bak_lb_misfire_nov18")
src = src.replace(old_lb, new_lb, 1)
src = src.replace(old_ch, new_ch, 1)

with open(path, "w", encoding="utf-8") as f:
    f.write(src)

print("OK -- LB_MISFIRE_NOV18 applied to leaderboard_job + champions_job.")
print("Backup: " + path + ".bak_lb_misfire_nov18")
