#!/usr/bin/env python3
"""NOV29_FINAL — Warriors Army final pass (ONE patch, three files).

1. leaderboard.py — post 136: description paragraph REMOVED. Header stays
   "WARRIORS ARMY", then the list directly (2 places: empty + normal).
2. core.py — DEFAULT_LEADERBOARD (Leaderboard button reply): header
   "LEADERBOARD KOLS" -> "WARRIORS ARMY", description removed. Champion
   section + points rules UNCHANGED (new champion rules text still pending).
   Fast Track Now moves to position 2 (right after Request your KOL).
3. commands.py — the 2 View buttons get PREMIUM emoji via _pkb (same
   premium icon as all menu buttons). "View Leaderboard" renamed to
   "WARRIORS ARMY" (links to Post 136, unchanged). "View Champions" keeps
   its label. Plain 🔮 char is stripped by _pkb, premium icon is used.

Usage: python3 apply_nov29_final.py /opt/bot
Then: systemctl restart bot.service
Backup: <file>.bak_NOV29_FINAL (one per file).
Fails safe: any anchor missing -> that file is NOT written (others still apply).
"""
import sys, os, shutil

MARKER = "NOV29_FINAL"

def fail(msg):
    print(f"SOME FAILED: {msg}")
    sys.exit(1)

def patch_file(path, edits):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print(f"SKIP {path}: {MARKER} already present")
        return 0
    out = src
    for old, new, expect in edits:
        n = out.count(old)
        if n != expect:
            fail(f"{path}: expected {expect}x {old[:60]!r}, found {n}x")
        out = out.replace(old, new)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"OK {path}: {len(edits)} edit(s), backup {os.path.basename(path)}.bak_{MARKER}")
    return len(edits)

def move_row(path, move_sub, after_sub):
    """Move the keyboard row containing move_sub to right after the row
    containing after_sub. Works with/without extra buttons in between."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    mv = [i for i, l in enumerate(lines) if move_sub in l]
    af = [i for i, l in enumerate(lines) if after_sub in l]
    if len(mv) != 1 or len(af) != 1:
        fail(f"{path}: move rows={len(mv)}, after rows={len(af)} (want 1 each)")
    mv, af = mv[0], af[0]
    if mv == af + 1:
        print(f"OK {path}: row already right after target")
        return 0
    row = lines.pop(mv)
    af = [i for i, l in enumerate(lines) if after_sub in l][0]
    lines.insert(af + 1, row)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"OK {path}: row moved to right after target, backup {os.path.basename(path)}.bak_{MARKER}")
    return 1

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_nov29_final.py /opt/bot")
        sys.exit(2)
    base = sys.argv[1]
    total = 0

    # 1. leaderboard.py — remove description, keep WARRIORS ARMY header (x2)
    lb_old = ('"🔮 <b>WARRIORS ARMY</b>\\n\\n'
              'The Warriors Army ranks KOL channels by their highest confirmed call multiplier '
              '— tracked live by Wizard Scan. It\'s easy to make it onto the Warriors Army '
              'since it doesn\'t use a points-based system.\\n\\n"')
    lb_new = '"🔮 <b>WARRIORS ARMY</b>\\n\\n"'
    total += patch_file(os.path.join(base, "leaderboard.py"),
                        [(lb_old, lb_new, 2)])

    # 2a. core.py — DEFAULT_LEADERBOARD: header rename + description removed
    total += patch_file(os.path.join(base, "core.py"), [
        ('"<b>🔮 LEADERBOARD KOLS</b>\\n\\n"',
         '"<b>🔮 WARRIORS ARMY</b>\\n\\n"', 1),
        ('"The Leaderboard ranks KOL channels by their highest confirmed call multiplier — tracked live by Wizard Scan. "',
         '""', 1),
        ('"It\'s easy to make it onto the KOL leaderboard since it doesn\'t use a points-based system.\\n\\n"',
         '""', 1),
    ])

    # 2b. core.py — Fast Track Now to position 2 (after Request your KOL)
    total += move_row(os.path.join(base, "core.py"),
                      'callback_data="fast_track"',
                      'callback_data="kol_request"')

    # 3. commands.py — View buttons: premium emoji via _pkb + rename
    total += patch_file(os.path.join(base, "commands.py"), [
        ('[InlineKeyboardButton("🔮 View Leaderboard", url="https://t.me/WizardScan/136")],',
         '[_pkb("WARRIORS ARMY", url="https://t.me/WizardScan/136")],', 1),
        ('[InlineKeyboardButton("🔮 View Champions", url="https://t.me/WizardScan/134")],',
         '[_pkb("View Champions", url="https://t.me/WizardScan/134")],', 1),
    ])

    print(f"DONE {MARKER}: {total} edit(s) applied. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
