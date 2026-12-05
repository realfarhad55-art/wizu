# Merge the Nov 16 23:48 backup (bot_backup__351) TRACKED dict into the live
# tracked_calls.json. Adds calls missing from live, and restores best_x from
# milestone_posts (CA match). This brings back $NYAJIRA 13x, BLOB 14x, Angel 10x
# and all other older calls that were lost from the live file.
# VPS-only one-time script. Run from /opt/bot. Expects bot_backup__351.json in cwd.
import json, shutil, sys

P = "data/tracked_calls.json"
B = "bot_backup__351.json"

try:
    bak = json.load(open(B, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (B, e))
    sys.exit(1)
tr = bak.get("tracked") or {}
mp = bak.get("milestone_posts") or {}
print("backup timestamp:", bak.get("_timestamp"))
print("backup tracked:", len(tr), "milestone_posts:", len(mp))
# CA -> peak from milestone_posts
ca_to_peak = {}
for k, v in mp.items():
    if isinstance(v, dict) and v:
        parts = k.split("_", 1)
        if len(parts) == 2:
            c = parts[1]
            try:
                mx = max(float(x) for x in v.keys())
            except Exception:
                continue
            if c not in ca_to_peak or mx > ca_to_peak[c]:
                ca_to_peak[c] = mx
print("unique CAs in milestone_posts:", len(ca_to_peak))
try:
    d = json.load(open(P, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (P, e))
    sys.exit(1)
print("live tracked_calls entries:", len(d))
shutil.copy2(P, P + ".before_merge_nov17")
print("backed up live file to %s.before_merge_nov17" % P)
added = 0
updated = 0
for k, v in tr.items():
    if not isinstance(v, dict):
        continue
    # restore best_x for this backup entry from milestone_posts
    c = v.get("ca")
    cur = float(v.get("best_x") or 0)
    if c in ca_to_peak and ca_to_peak[c] > cur:
        v["best_x"] = ca_to_peak[c]
    if k not in d:
        d[k] = v
        added += 1
    else:
        live = d[k]
        if isinstance(live, dict):
            lb = float(live.get("best_x") or 0)
            nb = float(v.get("best_x") or 0)
            if nb > lb:
                live["best_x"] = nb
                updated += 1
print("added missing calls:", added, "updated best_x:", updated)
print("total entries now:", len(d))
with open(P, "w", encoding="utf-8") as f:
    json.dump(d, f)
print("saved %s" % P)
bb = [v for v in d.values() if isinstance(v, dict) and str(v.get("channel", "")).lower() == "bigbangcall"]
bb_best = sorted([(v.get("symbol"), float(v.get("best_x") or 0)) for v in bb], key=lambda x: x[1], reverse=True)[:10]
print("Bigbangcall count:", len(bb))
print("Bigbangcall top:", bb_best)
n_gt1 = sum(1 for v in d.values() if isinstance(v, dict) and float(v.get("best_x") or 0) > 1)
print("total calls with best_x>1 now:", n_gt1)
print("OK - now restart the bot: systemctl restart bot.service")
