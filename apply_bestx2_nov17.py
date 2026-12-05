# Apply best_x fixes from the Nov 16 18:28 backup (bot_backup__339).
# Matched milestone_posts to the backup TRACKED dict by CA: 507 fixes.
# Bigbangcall: BLOB 14, NYAJIRA 13, Angel 10, jeff 3, PUMPWEEN 2, CPU 2, SHIT 2.
# VPS-only one-time script. Run from /opt/bot. Expects bestx_updates2_nov17.json in cwd.
import json, shutil, sys

P = "data/tracked_calls.json"
U = "bestx_updates2_nov17.json"

try:
    updates = json.load(open(U, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (U, e))
    sys.exit(1)
print("updates in file:", len(updates))
try:
    d = json.load(open(P, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (P, e))
    sys.exit(1)
print("live tracked_calls entries:", len(d))
shutil.copy2(P, P + ".before_bestx2_nov17")
print("backed up live file to %s.before_bestx2_nov17" % P)
applied = 0
missing = 0
for k, mx in updates.items():
    v = d.get(k)
    if isinstance(v, dict):
        cur = float(v.get("best_x") or 0)
        if mx > cur:
            v["best_x"] = mx
            applied += 1
    else:
        missing += 1
print("applied:", applied, "keys not in live file:", missing)
with open(P, "w", encoding="utf-8") as f:
    json.dump(d, f)
print("saved %s" % P)
bb = [v for v in d.values() if isinstance(v, dict) and str(v.get("channel", "")).lower() == "bigbangcall"]
bb_best = sorted([(v.get("symbol"), float(v.get("best_x") or 0)) for v in bb], key=lambda x: x[1], reverse=True)[:8]
print("Bigbangcall count:", len(bb))
print("Bigbangcall top:", bb_best)
n_gt1 = sum(1 for v in d.values() if isinstance(v, dict) and float(v.get("best_x") or 0) > 1)
print("total calls with best_x>1 now:", n_gt1)
print("OK - now restart the bot: systemctl restart bot.service")
