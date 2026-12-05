#!/usr/bin/env python3
"""Backfill milestone_posts for the $DACT call so @Vortex_calls appears on
the leaderboard / Champions.

Root cause (diag 2026-11-18): the $DACT call
vortex_calls_CsS7HyVr9CYGfjkzeFjv45vpPVK61PnbG9REW48KVT has
sent_milestones [2..14] but milestone_posts {} (empty). The leaderboard and
champion scoring only count milestones that have a real WizardScan post id,
so every milestone is filtered out and the channel scores best_x=1 on both
lists. The 14X alert IS a real post: t.me/WizardScan/117357
(@Vortex_calls KOL Hit 14X+, $DACT 73.4K -> 1.09M).

This sets milestone_posts[call]["14"] = 117357. One post is enough: both
lists take the max milestone that has a post, so 14x is what shows, linked
to the real 14X alert.

STOP THE BOT FIRST (systemctl stop bot.service + pkill), run this, then
restart. Writing while the bot runs risks the bot overwriting the file.
Idempotent. Usage: python3 backfill_dact_posts_nov18.py [path]
Default path: /opt/bot/data/milestone_posts.json
"""
import json, os, sys, tempfile

PATH = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot/data/milestone_posts.json"
CALL_KEY = "vortex_calls_CsS7HyVr9CYGfjkzeFjv45vpPVK61PnbG9REW48KVT"
BACKFILL = {"14": 117357}

with open(PATH, encoding="utf-8") as f:
    data = json.load(f)

entry = data.get(CALL_KEY)
if entry is None:
    entry = {}
    data[CALL_KEY] = entry

changed = False
for ms, post_id in BACKFILL.items():
    if entry.get(ms) == post_id:
        print(f"already set: {CALL_KEY}[{ms}] = {post_id}")
    else:
        entry[ms] = post_id
        changed = True
        print(f"set: {CALL_KEY}[{ms}] = {post_id}")

if not changed:
    print("NOTHING CHANGED -- already backfilled.")
    sys.exit(0)

# Atomic write: temp file in same dir, then rename.
d = os.path.dirname(PATH) or "."
fd, tmp = tempfile.mkstemp(dir=d, prefix=".milestone_posts.", suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, PATH)
except Exception:
    try: os.unlink(tmp)
    except Exception: pass
    raise

print(f"OK -- wrote {PATH}. Restart the bot and check the leaderboard.")
