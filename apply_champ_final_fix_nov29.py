#!/usr/bin/env python3
"""CHAMP_FINAL_FIX_NOV29 — champion final video calls missing (x_alert.py).

ROOT CAUSE (verified from live grep 2026-11-29):
  live x_alert.py HAS _vb_champ_final (line 5081) but NOTHING calls it.
  The 4 call sites in _champion_video_try_send were never applied to the
  live file (the VIDEOBOT_HANDOFF_NOV26 E4a-d edit is missing), so no
  champion X alert ever asks videobot for a final video. Base prerender
  works (log shows "champion base requested" every 60s), final never does.
FIX: re-apply the 4 E4 replacements (gauge/rocket/cyber/trio branches)
  so each branch calls _vb_champ_final instead of the local renderer.

Usage: python3 apply_champ_final_fix_nov29.py /opt/bot
Then: systemctl restart bot.service
Backup: x_alert.py.bak_CHAMP_FINAL_FIX_NOV29
Fails safe: any anchor missing -> NOTHING is written.
"""
import sys, os, shutil

MARKER = "CHAMP_FINAL_FIX_NOV29"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_champ_final_fix_nov29.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "x_alert.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: already applied")
        return
    if "_vb_champ_final" not in src:
        print("SOME FAILED: _vb_champ_final not defined in x_alert.py — kuch nahi likha")
        sys.exit(1)
    edits = [
        # E4a — gauge branch (2/5/10)
        ('''            path = await champion_video.champion_alert_video(
                channel=channel, x_val=x_val, chain=chain, entry_fmt=entry_fmt,
                cur_fmt=current_fmt, ca=ca, symbol=symbol, stats=stats,
                avatar_path=avatar, base_path=_bp)''',
         '''            # VIDEOBOT_HANDOFF_NOV26: final video renders in videobot.
            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar)''',
         1),
        # E4b — rocket branch (20x)
        ('''            path = await asyncio.to_thread(
                champion_rocket_neon.build_rocket_video, **_kw)''',
         '''            # VIDEOBOT_HANDOFF_NOV26: final video renders in videobot.
            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar)''',
         1),
        # E4c — cyber branch (30x)
        ('''            path = await asyncio.to_thread(
                champion_cyberhud_orange.build_cyber_video, entry="slam", **_kw)''',
         '''            # VIDEOBOT_HANDOFF_NOV26: final video renders in videobot.
            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar)''',
         1),
        # E4d — trio branch (40x+)
        ('''            path = await asyncio.to_thread(
                champion_green_trio.build_green_video, **_kw)''',
         '''            # VIDEOBOT_HANDOFF_NOV26: final video renders in videobot.
            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar)''',
         1),
    ]
    out = src
    for old, new, expect in edits:
        n = out.count(old)
        if n != expect:
            print(f"SOME FAILED: expected {expect}x {old[:60]!r}, found {n}x — kuch nahi likha")
            sys.exit(1)
        out = out.replace(old, new)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"OK {path}: 4 edit(s) (E4a-d), backup x_alert.py.bak_{MARKER}")
    print("DONE CHAMP_FINAL_FIX_NOV29. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
