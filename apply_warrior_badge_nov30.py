#!/usr/bin/env python3
"""WARRIOR_BADGE_NOV30 - Rename the X-alert leaderboard badge LEAD KOL -> WARRIOR.

The Leaderboard list (post 136) was renamed to WARRIORS ARMY on Nov 29, but
the badge on X alerts still says "LEAD KOL". This patch renames it to
"WARRIOR" so the badge matches the Warriors Army name.

Changes (x_alert.py, 3 edits):
  1. _lead_badge_line (x_style): >LEAD KOL</a> -> >WARRIOR</a>
  2. badge_html (non-x_style): >LEAD KOL</a> -> >WARRIOR</a>
  3. Dedup check: "LEAD KOL" not in text -> "WARRIOR" not in text
     (must match the new text, otherwise the badge would append twice).

Champion badge "CHAMP KOL" is NOT touched.

Usage: python3 apply_warrior_badge_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker WARRIOR_BADGE_NOV30). Backup: x_alert.py.bak_WARRIOR_BADGE_NOV30
"""
import sys, os, shutil

MARKER = "WARRIOR_BADGE_NOV30"

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "x_alert.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    # Edit 1+2: the two badge display strings (expect exactly 2).
    old_badge = '>LEAD KOL</a></b> - Rank #'
    n = s.count(old_badge)
    if n != 2:
        print("SOME FAILED: expected 2x badge string, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(old_badge, '>WARRIOR</a></b> - Rank #')
    # Edit 3: the dedup check (expect exactly 1).
    old_check = '"LEAD KOL" not in text'
    n = s.count(old_check)
    if n != 1:
        print("SOME FAILED: expected 1x dedup check, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(old_check, '"WARRIOR" not in text')
    # Safety: no LEAD KOL left in a badge string or check; CHAMP KOL untouched.
    assert '>LEAD KOL</a>' not in s, "badge string still present"
    assert '"LEAD KOL" not in text' not in s, "dedup check still present"
    assert 'CHAMP KOL' in s, "champion badge missing - abort"
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: 3 edit(s) - LEAD KOL badge -> WARRIOR (x_style, non-x_style, dedup check)" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
