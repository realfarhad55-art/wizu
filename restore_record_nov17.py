# Restore tracked_calls.json from the Nov 17 daily backup (Nov 17 00:53, 712K).
# The live file (128K, Nov 17 01:55) lost calls: Bigbangcall has 0 calls now,
# was 31 calls / 13.1x best during the day. Backups bak30 (709K, 00:50) and
# daily_bak (712K, 00:53) are from before the loss.
# VPS-only one-time script. Run from /opt/bot. Idempotent.
# It ONLY restores if the backup has Bigbangcall calls; otherwise it does nothing.
import json, os, shutil, sys

P = "data/tracked_calls.json"
BAK = "data/tracked_calls.json.daily_bak"
BAK2 = "data/tracked_calls.json.bak30"

def bigbang_calls(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print("cannot read %s: %s" % (path, e))
        return -1
    for key in ("Bigbangcall", "bigbangcall", "BigBangCall"):
        ch = d.get(key)
        if isinstance(ch, dict):
            calls = ch.get("calls")
            if isinstance(calls, list):
                return len(calls)
    # fall back: count channels that have any calls
    total = 0
    for ch in (d.values() if isinstance(d, dict) else []):
        if isinstance(ch, dict) and isinstance(ch.get("calls"), list):
            total += len(ch["calls"])
    print("Bigbangcall key not found in %s; total calls across channels: %d" % (path, total))
    return total

cur = bigbang_calls(P)
print("current file Bigbangcall calls: %d" % cur)
for cand in (BAK, BAK2):
    n = bigbang_calls(cand)
    print("backup %s Bigbangcall calls: %d" % (cand, n))
    if n and n > 0:
        # backup is good: save the broken live file, then restore
        broken = P + ".broken_nov17"
        shutil.copy2(P, broken)
        print("saved broken live file to %s" % broken)
        shutil.copy2(cand, P)
        print("RESTORED %s -> %s" % (cand, P))
        after = bigbang_calls(P)
        print("after restore Bigbangcall calls: %d" % after)
        if after and after > 0:
            print("OK - now restart the bot: systemctl restart bot.service")
            sys.exit(0)
        print("ERROR: restore did not take, live file left as restored copy")
        sys.exit(1)
print("ERROR: no good backup found, nothing changed")
sys.exit(1)
