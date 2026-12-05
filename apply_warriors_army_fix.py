#!/usr/bin/env python3
"""WARRIORS_ARMY_FIX — post 136 header name fix (leaderboard.py only).

Galti: pichli patch ne header "LEADERBOARD KOLS" rakha; naam "WARRIORS ARMY"
hona chahiye tha (user ka pehla faisla). Ye patch sirf header + description
mein naam badalta hai. Button "Leaderboard" hi rehta hai. Badge nahi chheda.

Usage: python3 apply_warriors_army_fix.py /opt/bot
Then: systemctl restart bot.service
Backup: leaderboard.py.bak_WARRIORS_ARMY_FIX
Fails safe: anchor na mile to kuch nahi likhta.
"""
import sys, os, shutil

MARKER = "WARRIORS_ARMY_FIX"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_warriors_army_fix.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "leaderboard.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: already applied")
        return
    old = ('"🔮 <b>LEADERBOARD KOLS</b>\\n\\n'
           'The Leaderboard ranks KOL channels by their highest confirmed call multiplier '
           '— tracked live by Wizard Scan. It\'s easy to make it onto the KOL leaderboard '
           'since it doesn\'t use a points-based system.\\n\\n"')
    new = ('"🔮 <b>WARRIORS ARMY</b>\\n\\n'
           'The Warriors Army ranks KOL channels by their highest confirmed call multiplier '
           '— tracked live by Wizard Scan. It\'s easy to make it onto the Warriors Army '
           'since it doesn\'t use a points-based system.\\n\\n"')
    n = src.count(old)
    if n != 2:
        print(f"SOME FAILED: expected 2x header, found {n}x — kuch nahi likha")
        sys.exit(1)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new))
    print(f"OK {path}: header -> WARRIORS ARMY (2 jagah), backup leaderboard.py.bak_{MARKER}")
    print("DONE WARRIORS_ARMY_FIX. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
