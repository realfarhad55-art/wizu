#!/usr/bin/env python3
"""Suppress X alerts for levels 70, 85, 95 (and confirm 23).

ISSUE (2026-11-14, owner): NO X alerts may be posted to the channel for
levels 23, 70, 85, 95.

WHAT THIS PATCH DOES (core.py, all three lists, atomically):
  - X_MILESTONES: remove 70.
  - CHAMPION_MILESTONES: remove 70, 85, 95.
  - CHAMPION_VIDEO_LEVELS: remove 70 (85/95 were never video levels).
  - 23 is in NONE of these lists and never was: it already does not alert.
    No change is made for 23.

HELD - DO NOT REMOVE (pending owner clarification, 2026-11-14):
  Levels 80 and 90 are NOT removed by this patch. The owner first asked to
  suppress 80/90, but then sent an 80x video and said 80x/90x should
  generate with the OLD theme video - which contradicts suppression.
  80 and 90 stay in CHAMPION_MILESTONES and CHAMPION_VIDEO_LEVELS until
  the owner confirms. If he confirms suppression, a small follow-up patch
  removes 80/90 from CHAMPION_MILESTONES and CHAMPION_VIDEO_LEVELS
  (and 80 from nothing else - 80 was never in X_MILESTONES).

WHY THIS SUPPRESSES THE ALERTS:
  Detection (monitoring job + ATH backfill) uses get_milestones(), which is
  built from X_MILESTONES, so 70 is never detected any more. Champions are
  additionally gated in send_alert by CHAMPION_MILESTONES, so even if a
  removed level is re-detected (see caveats), a champion alert for it is
  forced to record-only and never posts. Removing 70 from
  CHAMPION_VIDEO_LEVELS also stops any video render for it.

POINTS: unaffected. Points are highest-tier-only (POINT_TIERS 2x=10,
10x=25, 50x+=50; award is incremental per tier). A call peaking at 70x,
85x or 95x still reaches the 50-point tier via 50/55/60/65/75x, so its
total is unchanged. A 100x call still gets 50 points.

CAVEATS (read before deploying):
  1. /setmilestones (custom_milestones in bot_config.json) OVERRIDES
     X_MILESTONES in get_milestones(). If the owner ever set custom
     milestones that include 70, 70 comes back. Reset with
     "/setmilestones default" if that was set.
  2. get_milestones() also re-adds any X level for which milestone_media
     is set (/setmedia). If media is set for 70/85/95, that level is
     re-added to DETECTION. Champions are still blocked from POSTING by
     the CHAMPION_MILESTONES removal, but a NORMAL (non-champion) call
     could still post a 70x alert if media is set for 70. To fully
     suppress, also clear that media: "/clearmedia 70" (and 85/95).
  3. The routing line "elif x_val in (60, 70, 80, 90)" in x_alert.py and
     SMART_LINK_MILESTONES are gated by CHAMPION_VIDEO_LEVELS / milestone
     detection, so they can no longer fire for 70. They are left as-is
     (harmless).

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present.
Fail-safe: ALL THREE anchors are checked BEFORE anything is written;
a mismatch in any -> exit 1, nothing written.
Backup: core.py.bak_suppress
"""
import os
import py_compile
import shutil
import sys

MARKER = "SUPPRESS_LEVELS_NOV14"
CANDIDATES = ["/opt/bot/core.py", "core.py", "./core.py"]

# (1) X_MILESTONES: remove 70.
ANCHOR_X = """                55, 60, 65, 70, 75, 100, 150, 200, 250, 300,"""

REPLACEMENT_X = """                55, 60, 65, 75, 100, 150, 200, 250, 300,  # SUPPRESS_LEVELS_NOV14: 70 removed - no 70x alerts"""

# (2) CHAMPION_MILESTONES: remove 70, 85, 95. KEEP 80 and 90 (held, see header).
# Comment counts fixed (34 -> 31 levels; video 22 -> 21 levels).
ANCHOR_CHAMP = """# CHAMPION KOL X milestones (Nov 10 2026, owner): Champion KOLs get an X alert
# at 2, 5, 8, 10, 15, 20, 22, 25, 28, 30, then every 5x up to 100, then 150,
# 200, 250, 300, 500, 600, 700, 800, 900, 1000 (34 levels). Video ONLY at
# 2/5/10 gauge red, 20 rocket blue, 30/40/50 gauge green, 60/70/80/90 gauge
# purple, 100+ gauge bw (22 levels). Other champion levels post with normal
# X media (per-level /setmedia) and keep the champion template + badge.
CHAMPION_MILESTONES = [2, 5, 8, 10, 15, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000]  # CHAMPION_VIDEO_FINAL_NOV10"""

REPLACEMENT_CHAMP = """# CHAMPION KOL X milestones (Nov 10 2026, owner): Champion KOLs get an X alert
# at 2, 5, 8, 10, 15, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 65, 75,
# 80, 90, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000 (31 levels).
# (Nov 14 2026, owner: NO alerts at 70/85/95. SUPPRESS_LEVELS_NOV14.
# 80/90 HELD - owner said 80x/90x should still generate video, pending
# clarification; do NOT remove 80/90 until he confirms.)
# Video ONLY at 2/5/10 gauge red, 20 rocket blue, 30/40/50 trio green,
# 60/80/90 trio purple, 100+ trio bw (21 levels). Other champion levels
# post with normal X media (per-level /setmedia) and keep the champion
# template + badge.
CHAMPION_MILESTONES = [2, 5, 8, 10, 15, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 65, 75, 80, 90, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000]  # CHAMPION_VIDEO_FINAL_NOV10"""

# (3) CHAMPION_VIDEO_LEVELS: remove 70 only. KEEP 80 and 90 (held, see header).
ANCHOR_VIDEO = """# Video levels (Nov 10 2026, owner): champion alerts get a VIDEO only at
# these 22 levels. Other champion levels post with normal X media instead.
CHAMPION_VIDEO_LEVELS = (2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000)"""

REPLACEMENT_VIDEO = """# Video levels (Nov 10 2026, owner): champion alerts get a VIDEO only at
# these 21 levels. Other champion levels post with normal X media instead.
# (Nov 14 2026, owner: 70 removed - no 70x alerts. 80/90 HELD pending
# clarification; they still generate video.)
CHAMPION_VIDEO_LEVELS = (2, 5, 10, 20, 30, 40, 50, 60, 80, 90, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000)"""


def find_target():
    for p in CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def main():
    target = find_target()
    if not target:
        print("[fail] core.py not found (looked in /opt/bot and cwd).")
        print("       cd /opt/bot first, then run this script.")
        return 1

    with open(target, "r", encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        print(f"[skip] {MARKER} already present in {target} — nothing to do.")
        return 0

    for name, anchor in (("X_MILESTONES", ANCHOR_X), ("CHAMPION_MILESTONES", ANCHOR_CHAMP), ("CHAMPION_VIDEO_LEVELS", ANCHOR_VIDEO)):
        count = src.count(anchor)
        if count != 1:
            print(f"[fail] {name} anchor found {count}x (expected exactly 1x) in {target}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backup = target + ".bak_suppress"
    shutil.copy2(target, backup)
    print(f"[ok] backup: {backup}")

    src = src.replace(ANCHOR_X, REPLACEMENT_X, 1)
    src = src.replace(ANCHOR_CHAMP, REPLACEMENT_CHAMP, 1)
    src = src.replace(ANCHOR_VIDEO, REPLACEMENT_VIDEO, 1)

    if MARKER not in src:
        print("[fail] marker missing after replacement — aborting, restoring backup.")
        shutil.copy2(backup, target)
        return 1

    with open(target, "w", encoding="utf-8") as f:
        f.write(src)

    try:
        py_compile.compile(target, doraise=True)
    except py_compile.PyCompileError as e:
        print(f"[fail] py_compile failed: {e} — restoring backup.")
        shutil.copy2(backup, target)
        return 1

    print(f"[done] {MARKER} applied to {target}")
    print("       Removed: 70 from X_MILESTONES; 70/85/95 from")
    print("       CHAMPION_MILESTONES; 70 from CHAMPION_VIDEO_LEVELS.")
    print("       HELD: 80 and 90 stay in CHAMPION_MILESTONES +")
    print("       CHAMPION_VIDEO_LEVELS (owner clarification pending).")
    print("       23 was never in any list, so it already never alerts.")
    print("       Points are unchanged (highest-tier-only).")
    print("       Caveats: /setmilestones custom list and /setmedia for a")
    print("       removed level can re-add it to detection — use")
    print("       /setmilestones default and /clearmedia <X> if needed.")
    print("       Next: systemctl restart bot.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
