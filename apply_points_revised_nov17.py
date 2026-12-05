# Points rules revision Nov 17 2026 (user-approved).
# Highest-tier-only: 2x=4, 5x=10, 10x=18, 20x=28, 30x=38, 40x=47, 50x=55, 100x=70.
# Champion = 100 points. Post delete = -15. 24h no 2x = -10 (re-enabled).
# VPS-only one-time patch. Run from /opt/bot with the bot STOPPED.
# Idempotent: safe to re-run. Makes .bak on first run.
import os
import shutil
import sys

MARK = "POINTS_REVISED_NOV17"

def patch_file(path, edits):
    if not os.path.exists(path):
        print(f"[skip] {path} not found")
        return False
    text = open(path, encoding="utf-8").read()
    if MARK in text:
        print(f"[ok] {path} already patched")
        return True
    bak = path + ".bak_pts17"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    for name, old, new in edits:
        if old not in text:
            print(f"[FAIL] {path} :: {name}: anchor not found, aborting file")
            return False
        text = text.replace(old, new, 1)
        print(f"[ok] {path} :: {name}")
    text = text + f"\n# {MARK}\n"
    open(path, "w", encoding="utf-8").write(text)
    return True

# ---------------- core.py ----------------
core_edits = [
    ("POINT_TIERS",
     "# POINTS_SIMPLIFIED_NOV10: 2x=10, 10x=25, 50x+=50. No 48h -10 anymore.\n"
     "POINT_TIERS = [\n"
     "    (50, 50),   # 50X and above = 50 points\n"
     "    (10, 25),   # 10X and above = 25 points\n"
     "    (2,  10),   # 2X and above = 10 points\n"
     "]",
     "# POINTS_REVISED_NOV17: 2x=4, 5x=10, 10x=18, 20x=28, 30x=38, 40x=47, 50x=55, 100x=70. 24h no-2x -10 back.\n"
     "POINT_TIERS = [\n"
     "    (100, 70),  # 100X and above = 70 points\n"
     "    (50,  55),  # 50X and above = 55 points\n"
     "    (40,  47),  # 40X and above = 47 points\n"
     "    (30,  38),  # 30X and above = 38 points\n"
     "    (20,  28),  # 20X and above = 28 points\n"
     "    (10,  18),  # 10X and above = 18 points\n"
     "    (5,   10),  # 5X and above = 10 points\n"
     "    (2,   4),   # 2X and above = 4 points\n"
     "]"),
    ("POINTS_CONSTANTS",
     "POINTS_DEDUCT_FAILED = 10  # LEGACY, unused since Nov 10 2026: was deducted if a call never hit 2X in 48h\n"
     "CALL_FAIL_HOURS = 48       # LEGACY, unused since Nov 10 2026: was the 48h window for that deduction",
     "POINTS_DEDUCT_FAILED = 10  # Deducted if a call never hits 2X within 24h (Nov 17 2026)\n"
     "CALL_FAIL_HOURS = 24       # 24h window for the failed-call deduction (Nov 17 2026)"),
    ("REFUND_BLOCK",
     "        # (Nov 10 2026) 48h failed-call deduction removed, so no refund here.\n"
     "        # Points increment = current tier - highest previously awarded tier for this call",
     "        # (Nov 17 2026) A late recovery returns the 10 points deducted at 24 hours.\n"
     "        # Done atomically with the milestone reward, so restarts cannot pay it twice.\n"
     "        deducted = entry.get(\"deducted_calls\", [])\n"
     "        amounts = entry.get(\"deducted_amounts\", {})\n"
     "        restored = 0\n"
     "        if tier_threshold >= 2 and call_key in deducted:\n"
     "            deducted.remove(call_key)\n"
     "            entry[\"deducted_calls\"] = deducted\n"
     "            back = amounts.pop(call_key, POINTS_DEDUCT_FAILED)\n"
     "            entry[\"deducted_amounts\"] = amounts\n"
     "            entry[\"points\"] = max(0, entry.get(\"points\", 0) + back)\n"
     "            restored = back\n"
     "        # Points increment = current tier - highest previously awarded tier for this call"),
    ("REFUND_RETURN_ZERO",
     "        new_pts = tier_pts - prev_pts\n"
     "        if new_pts <= 0:\n"
     "            return 0\n",
     "        new_pts = tier_pts - prev_pts\n"
     "        if new_pts <= 0:\n"
     "            if restored:\n"
     "                pts_data[key] = entry\n"
     "                save_channel_points(pts_data)\n"
     "            return 0\n"),
    ("REFUND_RETURN",
     "        entry[\"awarded_tiers\"] = awarded\n",
     "        entry[\"awarded_tiers\"] = awarded\n"),
    ("DEDUCT_FAILED_RESTORE",
     "async def deduct_points_for_failed_call(channel, call_key):\n"
     "    \"\"\"DISABLED (points simplification, Nov 10 2026): no more -10 when a call\n"
     "    never hits 2X within 48 hours. Kept as a no-op so the monitoring job's\n"
     "    call site keeps working without edits. The -10 for a DELETED post lives\n"
     "    in deduct_points_for_deleted_post and is NOT affected.\"\"\"\n"
     "    return\n",
     "async def deduct_points_for_failed_call(channel, call_key):\n"
     "    \"\"\"Deduct 10 points once when a call never hits 2X within 24 hours\n"
     "    (Nov 17 2026). Points can never go below 0. Refunded if the call\n"
     "    later hits 2X (see award_points_for_milestone).\"\"\"\n"
     "    async with _points_lock:\n"
     "        pts_data = load_channel_points()\n"
     "        key = channel.lower()\n"
     "        if key not in pts_data:\n"
     "            pts_data[key] = {\"points\": 0, \"awarded_tiers\": {}, \"deducted_calls\": []}\n"
     "        entry = pts_data[key]\n"
     "        deducted = entry.get(\"deducted_calls\", [])\n"
     "        if call_key in deducted:\n"
     "            return False\n"
     "        cur = max(0, entry.get(\"points\", 0))\n"
     "        take = min(POINTS_DEDUCT_FAILED, cur)\n"
     "        entry[\"points\"] = cur - take\n"
     "        deducted.append(call_key)\n"
     "        entry[\"deducted_calls\"] = deducted\n"
     "        amounts = entry.get(\"deducted_amounts\", {})\n"
     "        amounts[call_key] = take\n"
     "        entry[\"deducted_amounts\"] = amounts\n"
     "        pts_data[key] = entry\n"
     "        save_channel_points(pts_data)\n"
     "        return True\n"),
    ("DELETE_DEDUCT_15",
     "async def deduct_points_for_deleted_post(channel, call_key):\n"
     "    \"\"\"Deduct 10 points once when the original KOL post is deleted.\n"
     "    Points can never go below 0.\"\"\"",
     "async def deduct_points_for_deleted_post(channel, call_key):\n"
     "    \"\"\"Deduct 15 points once when the original KOL post is deleted.\n"
     "    (Nov 17 2026, was 10.) Points can never go below 0.\"\"\""),
    ("DELETE_TAKE_15",
     "        cur = max(0, entry.get(\"points\", 0))\n"
     "        take = min(10, cur)\n"
     "        entry[\"points\"] = cur - take\n"
     "        deleted.append(call_key)",
     "        cur = max(0, entry.get(\"points\", 0))\n"
     "        take = min(15, cur)\n"
     "        entry[\"points\"] = cur - take\n"
     "        deleted.append(call_key)"),
]

# The award return needs "return new_pts + restored" — check current text.
# Read core.py first to find the exact return line.
core_text = open("core.py", encoding="utf-8").read()
if "    return new_pts\n" in core_text:
    core_edits.append((
        "AWARD_RETURN",
        "    return new_pts\n",
        "    return new_pts + restored\n",
    ))
else:
    print("[warn] award return line not found, check manually")

ok1 = patch_file("core.py", core_edits)

# ---------------- x_alert.py (purge fake milestones: sum -> max) ----------------
xa_edits = [
    ("PURGE_MAX",
     "            _before = sum(tp for tt, tp in POINT_TIERS if tt in lst)\n"
     "            _gone = {get_point_tier_reward(int(x))[0] for x in xs}\n"
     "            lst = [t for t in lst if t not in _gone]\n"
     "            _after = sum(tp for tt, tp in POINT_TIERS if tt in lst)",
     "            _before = max([tp for tt, tp in POINT_TIERS if tt in lst], default=0)\n"
     "            _gone = {get_point_tier_reward(int(x))[0] for x in xs}\n"
     "            lst = [t for t in lst if t not in _gone]\n"
     "            _after = max([tp for tt, tp in POINT_TIERS if tt in lst], default=0)"),
]
ok2 = patch_file("x_alert.py", xa_edits)

print("done" if (ok1 and ok2) else "SOME FAILED - check output above")
print("verify with: python3 -c \"import py_compile; py_compile.compile('core.py', doraise=True); py_compile.compile('x_alert.py', doraise=True); print('OK')\"")
