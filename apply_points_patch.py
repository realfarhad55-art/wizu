#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VPS-ONLY one-time patch: simplify WizardScan points (Nov 10 2026).
User's picked system:
  - 2x = 10 points, 10x = 25 points, 50x and above = 50 points
  - -10 if a KOL deletes their original call post (KEPT)
  - NO -10 for 'no 2x within 48h' (REMOVED, refund logic removed too)
  - Champions = 100+ points AND a real 2x+ call (unchanged)

What it edits (in place, with .bak_pts backups):
  core.py     - POINT_TIERS, refund logic, deduct_points_for_failed_call (no-op),
                prev_pts sum() -> max() (see below), DEFAULT_LEADERBOARD rules text
  commands.py - ownerhelp ranks panel, AI_SYSTEM_PROMPT points text,
                /checkpoints output (tiers line)
  x_alert.py  - _purge_points_for_milestones: sum() -> max() (same fix)
  runtime.py  - _rhfix_revoke_points: sum() -> max() (same fix)

WHY the max() fix: award_points_for_milestone computes the increment as
current tier minus PREVIOUSLY AWARDED points, but the old code SUMMED all
previous tier values instead of taking the highest one. With the old 7 tiers
a call climbing to 100x ended with 32 points instead of the documented 65.
With the new 3 tiers a 50x call would end with 40 instead of 50. Using
max() makes the total exactly the highest tier reached (2x=10, 10x=25,
50x+=50). The two reversal helpers (purge / revoke) replay the same math,
so they get the same fix, otherwise they would reverse the wrong amount.

It does NOT touch x_alert.py: the monitoring job there still calls
deduct_points_for_failed_call, but that function becomes a no-op, so no
new 48h deductions can happen. The post-deletion -10 in
deduct_points_for_deleted_post is NOT touched.

Run from /opt/bot:
    python3 apply_points_patch.py
Idempotent: 2nd run prints [skip] per already-patched file.
Fail-safe: if any anchor is missing in a file, that file is left untouched.
"""
import os
import shutil
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "."
CORE_MARKER = "POINTS_SIMPLIFIED_NOV10"
CMD_MARKER = "2x = 10 points, 10x = 25"
XA_MARKER = "max([tp for tt, tp in POINT_TIERS if tt in lst], default=0)"
RT_MARKER = "max([tp for tt, tp in POINT_TIERS if tt in so_far], default=0)"


def apply_edits(path, edits):
    """Verify ALL anchors first, then write once. Returns True if written."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for name, old, _new in edits:
        n = text.count(old)
        if n != 1:
            print(f"[FAIL] {os.path.basename(path)}: anchor '{name}' found {n}x (need exactly 1x) - file NOT written")
            return False
    for name, old, new in edits:
        text = text.replace(old, new, 1)
        print(f"[ok] {os.path.basename(path)}: {name}")
    bak = path + ".bak_pts"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    else:
        print(f"[ok] backup already exists: {os.path.basename(bak)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


CORE_EDITS = [
    ("POINT_TIERS",
     "POINT_TIERS = [\n"
     "    (250, 90),   # Slightly harder than before\n"
     "    (100, 65),\n"
     "    (50,  45),\n"
     "    (25,  30),\n"
     "    (10,  18),\n"
     "    (5,    9),\n"
     "    (2,    4),\n"
     "]",
     "# POINTS_SIMPLIFIED_NOV10: 2x=10, 10x=25, 50x+=50. No 48h -10 anymore.\n"
     "POINT_TIERS = [\n"
     "    (50, 50),   # 50X and above = 50 points\n"
     "    (10, 25),   # 10X and above = 25 points\n"
     "    (2,  10),   # 2X and above = 10 points\n"
     "]"),
    ("POINTS_CONSTANTS",
     "POINTS_DEDUCT_FAILED = 10  # Deducted if call never hits 2X\n"
     "CALL_FAIL_HOURS = 48       # Deduct if a call has not reached 2X within 48 hours",
     "POINTS_DEDUCT_FAILED = 10  # LEGACY, unused since Nov 10 2026: was deducted if a call never hit 2X in 48h\n"
     "CALL_FAIL_HOURS = 48       # LEGACY, unused since Nov 10 2026: was the 48h window for that deduction"),
    ("REFUND_BLOCK",
     "        # A late recovery returns the 10 points deducted at 48 hours. This is\n"
     "        # done atomically with the milestone reward, so restarts cannot pay it twice.\n"
     "        deducted = entry.get(\"deducted_calls\", [])\n"
     "        amounts  = entry.get(\"deducted_amounts\", {})\n"
     "        restored = 0\n"
     "        if tier_threshold >= 2 and call_key in deducted:\n"
     "            deducted.remove(call_key)\n"
     "            entry[\"deducted_calls\"] = deducted\n"
     "            # Restore only what was ACTUALLY taken (floor-at-zero may have taken less)\n"
     "            back = amounts.pop(call_key, POINTS_DEDUCT_FAILED)\n"
     "            entry[\"deducted_amounts\"] = amounts\n"
     "            entry[\"points\"] = max(0, entry.get(\"points\", 0) + back)\n"
     "            restored = back\n",
     "        # (Nov 10 2026) 48h failed-call deduction removed, so no refund here.\n"),
    ("REFUND_RETURN_ZERO",
     "        new_pts = tier_pts - prev_pts\n"
     "        if new_pts <= 0:\n"
     "            if restored:\n"
     "                pts_data[key] = entry\n"
     "                save_channel_points(pts_data)\n"
     "            return 0\n",
     "        new_pts = tier_pts - prev_pts\n"
     "        if new_pts <= 0:\n"
     "            return 0\n"),
    ("REFUND_RETURN",
     "    return new_pts + restored",
     "    return new_pts"),
    ("PREV_PTS_MAX",
     "        prev_pts = sum(tp for tt, tp in POINT_TIERS if tt in call_awarded)",
     "        prev_pts = max([tp for tt, tp in POINT_TIERS if tt in call_awarded], default=0)"),
    ("DEDUCT_FAILED_FUNC",
     "async def deduct_points_for_failed_call(channel, call_key):\n"
     "    \"\"\"Deduct 10 points if a call never hit 2X. Only deducts once per call.\n"
     "    Points can never go below 0.\"\"\"\n"
     "    async with _points_lock:\n"
     "        pts_data = load_channel_points()\n"
     "        key = channel.lower()\n"
     "        if key not in pts_data:\n"
     "            pts_data[key] = {\"points\": 0, \"awarded_tiers\": {}, \"deducted_calls\": []}\n"
     "        entry = pts_data[key]\n"
     "        deducted = entry.get(\"deducted_calls\", [])\n"
     "        if call_key in deducted:\n"
     "            return  # Already deducted\n"
     "        cur  = max(0, entry.get(\"points\", 0))\n"
     "        take = min(POINTS_DEDUCT_FAILED, cur)   # never go negative\n"
     "        entry[\"points\"] = cur - take\n"
     "        amounts = entry.get(\"deducted_amounts\", {})\n"
     "        amounts[call_key] = take\n"
     "        entry[\"deducted_amounts\"] = amounts\n"
     "        deducted.append(call_key)\n"
     "        entry[\"deducted_calls\"] = deducted\n"
     "        pts_data[key] = entry\n"
     "        save_channel_points(pts_data)",
     "async def deduct_points_for_failed_call(channel, call_key):\n"
     "    \"\"\"DISABLED (points simplification, Nov 10 2026): no more -10 when a call\n"
     "    never hits 2X within 48 hours. Kept as a no-op so the monitoring job's\n"
     "    call site keeps working without edits. The -10 for a DELETED post lives\n"
     "    in deduct_points_for_deleted_post and is NOT affected.\"\"\"\n"
     "    return"),
    ("LEADERBOARD_RULES",
     "    \"▪ Call hits 2X–4X → +4 pts\\n\"\n"
     "    \"▪ Call hits 5X–9X → +9 pts\\n\"\n"
     "    \"▪ Call hits 10X–24X → +18 pts\\n\"\n"
     "    \"▪ Call hits 25X–49X → +30 pts\\n\"\n"
     "    \"▪ Call hits 50X–99X → +45 pts\\n\"\n"
     "    \"▪ Call hits 100X–249X → +65 pts\\n\"\n"
     "    \"▪ Call hits 250X+ → +90 pts\\n\\n\"\n"
     "    \"▪ Points are awarded per call, once per tier — a call that climbs from 2X to 10X only keeps its highest tier reward.\\n\"\n"
     "    \"▪ A call that fails to reach 2X within 48 hours → −10 pts\\n\"",
     "    \"▪ Call hits 2X–9X → +10 pts\\n\"\n"
     "    \"▪ Call hits 10X–49X → +25 pts\\n\"\n"
     "    \"▪ Call hits 50X+ → +50 pts\\n\\n\"\n"
     "    \"▪ Points are awarded per call, once per tier - a call that climbs from 2X to 10X only keeps its highest tier reward.\\n\"\n"
     "    \"▪ If the KOL deletes their original call post → −10 pts\\n\""),
]

CMD_EDITS = [
    ("RANKS_PANEL",
     "        \"2X+4 · 5X+9 · 10X+18 · 25X+30 · 50X+45 · 100X+65 · 250X+90\\n\"\n"
     "        \"48h me 2X na ho → −10 · Champion entry = 100 pts · reset har 7 din\\n\\n\"",
     "        \"2X+10 · 10X+25 · 50X+50\\n\"\n"
     "        \"Post delete ho → −10 · Champion entry = 100 pts · reset har 7 din\\n\\n\""),
    ("AI_PROMPT",
     "    \"Points (how a channel earns them): every tracked call earns points when \"\n"
     "    \"it hits a milestone. One call can earn: 2x = 4 points, 5x = 9, 10x = 18, \"\n"
     "    \"25x = 30, 50x = 45, 100x = 65, 250x = 90. Each level counts once per call, \"\n"
     "    \"and the total for a call is the highest level it reached (a call that hits \"\n"
     "    \"100x gives 65 points in total, not 65 plus the lower levels). If a call \"\n"
     "    \"never reaches 2x within 48 hours, 10 points are deducted (they come back \"\n"
     "    \"if the call later reaches 2x). If the KOL deletes their original call post, \"\n"
     "    \"10 points are deducted. Points never go below 0.\\n\"",
     "    \"Points (how a channel earns them): every tracked call earns points when \"\n"
     "    \"it hits a milestone. One call can earn: 2x = 10 points, 10x = 25, \"\n"
     "    \"50x and above = 50. Each level counts once per call, \"\n"
     "    \"and the total for a call is the highest level it reached (a call that hits \"\n"
     "    \"50x gives 50 points in total, not 50 plus the lower levels). If the KOL \"\n"
     "    \"deletes their original call post, 10 points are deducted. Points never go \"\n"
     "    \"below 0.\\n\""),
    ("CHECKPOINTS_SINGLE",
     "            f\"Total Points: <b>{pts}/{POINTS_FOR_CHAMPION}</b>\\n\"\n"
     "            f\"Calls with points: {awarded_calls}\\n\"",
     "            f\"Total Points: <b>{pts}/{POINTS_FOR_CHAMPION}</b>\\n\"\n"
     "            f\"Tiers: 2X=10 · 10X=25 · 50X+=50\\n\"\n"
     "            f\"Calls with points: {awarded_calls}\\n\""),
    ("CHECKPOINTS_TOP20",
     "        lines = [f\"📊 <b>Channel Points (Top 20)</b>\\n\"]",
     "        lines = [f\"📊 <b>Channel Points (Top 20)</b>\\nTiers: 2X=10 · 10X=25 · 50X+=50\\n\"]"),
]

# Same sum() -> max() fix in the two points-reversal helpers, so they reverse
# exactly what the new award math gave (otherwise they over/under-reverse).
XA_EDITS = [
    ("PURGE_BEFORE",
     "            _before = sum(tp for tt, tp in POINT_TIERS if tt in lst)",
     "            _before = max([tp for tt, tp in POINT_TIERS if tt in lst], default=0)"),
    ("PURGE_AFTER",
     "            _after = sum(tp for tt, tp in POINT_TIERS if tt in lst)",
     "            _after = max([tp for tt, tp in POINT_TIERS if tt in lst], default=0)"),
]

RT_EDITS = [
    ("REVOKE_INC",
     "            inc = tier_pts - sum(tp for tt, tp in POINT_TIERS if tt in so_far)",
     "            inc = tier_pts - max([tp for tt, tp in POINT_TIERS if tt in so_far], default=0)"),
]


def main():
    core_path = os.path.join(BASE, "core.py")
    cmd_path = os.path.join(BASE, "commands.py")
    xa_path = os.path.join(BASE, "x_alert.py")
    rt_path = os.path.join(BASE, "runtime.py")
    ok = True

    for path, edits, marker in ((core_path, CORE_EDITS, CORE_MARKER),
                                (cmd_path, CMD_EDITS, CMD_MARKER),
                                (xa_path, XA_EDITS, XA_MARKER),
                                (rt_path, RT_EDITS, RT_MARKER)):
        if not os.path.exists(path):
            print(f"[FAIL] {os.path.basename(path)}: file not found in {BASE}")
            ok = False
            continue
        with open(path, encoding="utf-8") as f:
            if marker in f.read():
                print(f"[skip] {os.path.basename(path)}: already patched")
                continue
        if not apply_edits(path, edits):
            ok = False

    if ok:
        print("[done] points simplified: 2x=10, 10x=25, 50x+=50; 48h -10 removed; post-delete -10 kept")
    else:
        print("[done with failures] check the [FAIL] lines above; failed files were NOT written")
        sys.exit(1)


if __name__ == "__main__":
    main()
