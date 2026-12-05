# Restore tracked_calls.json from daily_bak (Nov 17 00:53, 1881 calls).
# Structure: dict keyed by "{channel}_{ca}", value has 'channel' and 'best_x'.
# Live file (Nov 17 01:55) has only 322 entries; daily_bak has 1881.
# VPS-only one-time script. Run from /opt/bot.
import json, shutil, sys

P = "data/tracked_calls.json"
BAK = "data/tracked_calls.json.daily_bak"
BAK2 = "data/tracked_calls.json.bak30"

def stats(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("cannot read %s: %s" % (path, e))
        return None
    if not isinstance(d, dict):
        print("%s is not a dict" % path)
        return None
    total = len(d)
    bb = [v for v in d.values()
          if isinstance(v, dict) and str(v.get("channel", "")).lower() == "bigbangcall"]
    bb_best = sorted([float(v.get("best_x") or 0) for v in bb], reverse=True)[:5]
    n_gt1 = sum(1 for v in d.values()
                if isinstance(v, dict) and float(v.get("best_x") or 0) > 1)
    return total, len(bb), bb_best, n_gt1

for path in (P, BAK, BAK2):
    s = stats(path)
    if s:
        print("%s: total=%d bigbangcall=%d bb_top_best_x=%s calls_with_best_x_gt1=%d"
              % (path, s[0], s[1], s[2], s[3]))

s = stats(BAK)
if not s or s[1] == 0:
    s = stats(BAK2)
    cand = BAK2
else:
    cand = BAK
if not s or s[1] == 0:
    print("ERROR: no backup has Bigbangcall calls, nothing changed")
    sys.exit(1)
print("Restoring from %s ..." % cand)
shutil.copy2(P, P + ".broken_nov17")
print("saved broken live file to %s.broken_nov17" % P)
shutil.copy2(cand, P)
s2 = stats(P)
print("after restore: total=%d bigbangcall=%d bb_top_best_x=%s" % (s2[0], s2[1], s2[2]))
print("OK - now restart the bot: systemctl restart bot.service")
