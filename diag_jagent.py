# diag_jagent.py - VPS ONLY, read-only diagnostic for the $JAGENT entry-MC issue.
# It only READS data files. It changes nothing.
# Usage: cd /opt/bot && python3 diag_jagent.py
import json
import os

DATA = "data"


def load(name):
    p = os.path.join(DATA, name)
    try:
        with open(p) as f:
            return json.load(f)
    except Exception as e:
        print("[warn] cannot load %s: %s" % (name, e))
        return {}


tracked = load("tracked_calls.json")
sent = load("sent_milestones.json")
posts = load("milestone_posts.json")

found = []
if isinstance(tracked, dict):
    for k, v in tracked.items():
        if not isinstance(v, dict):
            continue
        sym = str(v.get("symbol", ""))
        if "JAGENT" in sym.upper() or "jagent" in str(k).lower():
            found.append((k, v))

if not found:
    print("NO JAGENT call found in tracked_calls.json")
else:
    for k, v in found:
        print("=" * 60)
        print("CALL KEY:", k)
        print("  symbol:", v.get("symbol"), "| chain:", v.get("chain"))
        print("  entry_mc:", v.get("entry_mc"), "| entry_price:", v.get("entry_price"))
        print("  entry_src:", v.get("entry_src"))
        print("  peak_ratio:", v.get("peak_ratio"), "| peak_mc:", v.get("peak_mc"))
        print("  call_time:", v.get("call_time") or v.get("timestamp") or v.get("detected_at"))
        ms = sent.get(k) if isinstance(sent, dict) else None
        if isinstance(ms, (list, set, tuple)):
            print("  sent_milestones:", sorted(ms, key=lambda x: float(x)))
        else:
            print("  sent_milestones:", ms)
        mp = posts.get(k) if isinstance(posts, dict) else None
        if isinstance(mp, dict):
            try:
                levels = sorted(mp.keys(), key=lambda x: float(x))
            except Exception:
                levels = list(mp.keys())
            print("  milestone_posts count:", len(mp), "| levels:", levels)
        elif mp is not None:
            print("  milestone_posts:", mp)
print("=" * 60)
print("[done] diag_jagent")
