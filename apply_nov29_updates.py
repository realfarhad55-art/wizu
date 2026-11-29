#!/usr/bin/env python3
"""NOV29_UPDATES — WizardScan Nov 29 updates (ONE patch, three files).

1. leaderboard.py — post 136 header: "LEADERBOARD KOLS:" becomes
   "LEADERBOARD KOLS" + the owner's description paragraph (2 places:
   empty state + normal). Button stays "Leaderboard".
2. core.py — All Commands: Fast Track moves to position 4 (right after
   Leaderboard). Robust: finds the fast_track row and re-inserts it after
   the leaderboard row, so it works whether or not the live file has the
   extra Channel Alerts (KOL Alert) button. Also adds 🔮 to "Scan CA"
   and "Ask AI" (the only All Commands buttons without it).
3. commands.py — Back button always shows ⬅️ (the custom premium emoji
   was not rendering; plain "Back" had no emoji at all). Also adds 🔮
   to "View Leaderboard" and "View Champions".

Usage: python3 apply_nov29_updates.py /opt/bot
Then: systemctl restart bot.service
Backup: <file>.bak_NOV29_UPDATES (one per file, created before writing).
Fails safe: if any anchor is missing, NOTHING is written.
"""
import sys, os, shutil

MARKER = "NOV29_UPDATES"

def fail(msg):
    print(f"SOME FAILED: {msg}")
    sys.exit(1)

def patch_file(path, edits):
    """edits: list of (old, new, expect_count). All must match or nothing writes."""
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
    bak = path + ".bak_" + MARKER
    shutil.copy2(path, bak)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"OK {path}: {len(edits)} edit(s), backup {os.path.basename(bak)}")
    return len(edits)

def move_fast_track(path):
    """Move the fast_track keyboard row to right after the leaderboard row
    (position 4). Works on GitHub and live core.py (with/without the extra
    Channel Alerts button)."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    ft_idx = [i for i, l in enumerate(lines) if 'callback_data="fast_track"' in l]
    lb_idx = [i for i, l in enumerate(lines) if 'callback_data="leaderboard"' in l]
    if len(ft_idx) != 1 or len(lb_idx) != 1:
        fail(f"{path}: fast_track rows={len(ft_idx)}, leaderboard rows={len(lb_idx)} (want 1 each)")
    ft_idx, lb_idx = ft_idx[0], lb_idx[0]
    if ft_idx == lb_idx + 1:
        print(f"OK {path}: Fast Track already right after Leaderboard (position 4)")
        return 0
    row = lines.pop(ft_idx)
    # recompute leaderboard index after the pop
    lb_idx = [i for i, l in enumerate(lines) if 'callback_data="leaderboard"' in l][0]
    lines.insert(lb_idx + 1, row)
    bak = path + ".bak_" + MARKER
    shutil.copy2(path, bak)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"OK {path}: Fast Track moved to position 4 (after Leaderboard), backup {os.path.basename(bak)}")
    return 1

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_nov29_updates.py /opt/bot")
        sys.exit(2)
    base = sys.argv[1]
    total = 0

    # 1. leaderboard.py — post 136 header + description (both states)
    lb_old = '"🔮 <b>LEADERBOARD KOLS:</b>\\n\\n"'
    lb_new = ('"🔮 <b>LEADERBOARD KOLS</b>\\n\\n'
              'The Leaderboard ranks KOL channels by their highest confirmed call multiplier '
              '— tracked live by Wizard Scan. It\'s easy to make it onto the KOL leaderboard '
              'since it doesn\'t use a points-based system.\\n\\n"')
    total += patch_file(os.path.join(base, "leaderboard.py"),
                        [(lb_old, lb_new, 2)])

    # 2a. core.py — Fast Track to position 4
    total += move_fast_track(os.path.join(base, "core.py"))

    # 2b. core.py — 🔮 on Scan CA / Ask AI
    def line_edit(path, marker_sub, old_sub, new_sub):
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
        hit = [i for i, l in enumerate(lines) if marker_sub in l]
        if len(hit) != 1:
            fail(f"{path}: {marker_sub} rows={len(hit)} (want 1)")
        i = hit[0]
        if old_sub not in lines[i]:
            fail(f"{path}: {old_sub!r} not in line {i+1}")
        lines[i] = lines[i].replace(old_sub, new_sub)
        bak = path + ".bak_" + MARKER
        shutil.copy2(path, bak)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print(f"OK {path}: {old_sub!r} -> {new_sub!r}")
        return 1

    total += line_edit(os.path.join(base, "core.py"),
                       'callback_data="scan_ca"', '"Scan CA"', '"🔮 Scan CA 🔮"')
    total += line_edit(os.path.join(base, "core.py"),
                       'callback_data="ask_ai"', '"Ask AI"', '"🔮 Ask AI 🔮"')

    # 3. commands.py — Back button always ⬅️ + 🔮 on View buttons
    back_old = '''def _back_btn(plain=False):
    """Back button. plain=True -> bina emoji (sirf Leaderboard ke liye)."""
    if plain:
        return InlineKeyboardButton("Back", callback_data="back_menu")
    return _icon_kb("Back", BACK_EMOJI_ID, callback_data="back_menu")'''
    back_new = '''def _back_btn(plain=False):
    """Back button. NOV29_UPDATES: hamesha ⬅️ emoji (custom premium emoji render nahi hota tha)."""
    return InlineKeyboardButton("⬅️ Back", callback_data="back_menu")'''
    total += patch_file(os.path.join(base, "commands.py"), [
        (back_old, back_new, 1),
        ('InlineKeyboardButton("View Leaderboard"', 'InlineKeyboardButton("🔮 View Leaderboard"', 1),
        ('InlineKeyboardButton("View Champions"', 'InlineKeyboardButton("🔮 View Champions"', 1),
    ])

    print(f"DONE {MARKER}: {total} edit(s) applied. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
