# Apply best_x fixes by CA (not by full key), so it works even when the live
# file's keys differ from the backup's keys. Uses bestx_updates3_nov17.json
# (539 fixes from the Nov 16 23:48 backup). Bigbangcall: BLOB 14, NYAJIRA 13,
# Angel 10, jeff 3, PUMPWEEN 2, CPU 2, SHIT 2, Debu 2.
# VPS-only one-time script. Run from /opt/bot. Expects bestx_updates3_nov17.json in cwd.
import json, shutil, sys

P = "data/tracked_calls.json"
U = "bestx_updates3_nov17.json"

try:
    updates = json.load(open(U, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (U, e))
    sys.exit(1)
print("updates in file:", len(updates))
# Build CA -> best_x (CA is the part after the first underscore in the key)
ca_to_x = {}
for k, mx in updates.items():
    parts = k.split("_", 1)
    if len(parts) == 2:
        c = parts[1]
        if c not in ca_to_x or mx > ca_to_x[c]:
            ca_to_x[c] = mx
print("unique CAs:", len(ca_to_x))
try:
    d = json.load(open(P, encoding="utf-8"))
except Exception as e:
    print("cannot read %s: %s" % (P, e))
    sys.exit(1)
print("live tracked_calls entries:", len(d))
shutil.copy2(P, P + ".before_bestx3_nov17")
print("backed up live file to %s.before_bestx3_nov17" % P)
applied = 0
for k, v in d.items():
    if not isinstance(v, dict):
        continue
    c = v.get("ca")
    cur = float(v.get("best_x") or 0)
    if c in ca_to_x and ca_to_x[c] > cur:
        v["best_x"] = ca_to_x[c]
        applied += 1
print("applied by CA match:", applied)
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
