#!/usr/bin/env python3
"""Phantom milestone finder/cleaner for wizu bot.

Bot ko PEHLE stop karo:  systemctl stop bot
Phir:
  python3 fix-phantom-milestone.py --list              # saari calls + milestones dekho, suspect flagged
  python3 fix-phantom-milestone.py --remove CALLKEY    # us call ka top (phantom) milestone hatao
Phir:  systemctl start bot   (leaderboard 1-2 min me khud refresh ho jayega)
"""
import json, os, sys, shutil

BASE    = "/opt/bot"
MS_FILE = os.path.join(BASE, "sent_milestones.json")
TR_FILE = os.path.join(BASE, "tracked_calls.json")

def load():
    with open(MS_FILE) as f:
        ms = json.load(f)
    try:
        with open(TR_FILE) as f:
            tr = json.load(f)
    except Exception:
        tr = {}
    return ms, tr

def show():
    ms, tr = load()
    print(f"{'CHANNEL':<22}{'SYMBOL':<12}MILESTONES")
    print("-" * 70)
    for k in sorted(ms, key=lambda k: max(ms[k] or [0]), reverse=True):
        levels = sorted(ms[k])
        if not levels:
            continue
        call = tr.get(k, {}) or {}
        ch  = str(call.get("channel", "?"))
        sym = str(call.get("symbol", "?"))
        susp = ""
        if len(levels) >= 2 and levels[-1] > levels[-2] * 3 and levels[-1] >= 20:
            susp = "   <-- SUSPECT phantom?"
        print(f"{ch:<22}{sym:<12}{levels}{susp}")
        print(f"    key={k}")

def remove(callkey):
    ms, tr = load()
    hit = None
    for k in ms:
        if k == callkey or k.startswith(callkey):
            hit = k
            break
    if hit is None:
        print("ERR: call key nahi mila. --list se poori key copy karo.")
        return
    levels = sorted(ms[hit])
    if not levels:
        print("ERR: is call me koi milestone nahi.")
        return
    top = levels[-1]
    shutil.copy(MS_FILE, MS_FILE + ".bak2")
    ms[hit] = [x for x in ms[hit] if x != top]
    with open(MS_FILE, "w") as f:
        json.dump(ms, f)
    print(f"OK: {top}x hataya gaya (baqi: {sorted(ms[hit])}). Backup: sent_milestones.json.bak2")

if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--list":
        show()
    elif len(sys.argv) == 3 and sys.argv[1] == "--remove":
        remove(sys.argv[2])
    else:
        print(__doc__)
