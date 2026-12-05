#!/usr/bin/env python3
"""CURFMT_FIX_NOV29 — champion video NameError fix (x_alert.py).

ROOT CAUSE (verified from live log 2026-11-29 09:19:52 + 09:20:24):
  "Champion video build error @SpacesXgamble 5x: name 'cur_fmt' is not defined"
  The VIDEOBOT_HANDOFF E4 call sites pass `cur_fmt` to _vb_champ_final,
  but _champion_video_try_send's parameter is named `current_fmt` —
  there is NO variable called `cur_fmt` in that scope. The call raises
  NameError before _vb_champ_final is even invoked, so no champ_final
  request is ever written and the alert falls back to text/normal media.
FIX: in the 4 _vb_champ_final call sites ONLY, change `cur_fmt` to
  `current_fmt`. The _vb_champ_final DEFINITION keeps its `cur_fmt`
  parameter name (its body uses it) — this patch does NOT touch the def.

Usage: python3 apply_curfmt_fix_nov29.py /opt/bot
Then: systemctl restart bot.service
Backup: x_alert.py.bak_CURFMT_FIX_NOV29
Fails safe: anchor count != 4 -> NOTHING is written.
"""
import sys, os, shutil

MARKER = "CURFMT_FIX_NOV29"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_curfmt_fix_nov29.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "x_alert.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: already applied")
        return
    old = ('''            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar)''')
    new = ('''            path = await _vb_champ_final(
                channel, x_val, chain, entry_fmt, current_fmt, ca, symbol, stats, avatar)''')
    n = src.count(old)
    if n != 4:
        print(f"SOME FAILED: expected 4x call sites, found {n}x — kuch nahi likha")
        sys.exit(1)
    out = src.replace(old, new)
    # Safety: the def line must still say `cur_fmt` (parameter name, untouched).
    if "async def _vb_champ_final(channel, x_val, chain, entry_fmt, cur_fmt, ca, symbol, stats, avatar):" not in out:
        print("SOME FAILED: _vb_champ_final def line changed unexpectedly — kuch nahi likha")
        sys.exit(1)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"OK {path}: 4 call site(s) cur_fmt -> current_fmt, backup x_alert.py.bak_{MARKER}")
    print("DONE CURFMT_FIX_NOV29. Restart: systemctl restart bot.service")
    print("Verify: /testchampion 5 — video should now generate.")

if __name__ == "__main__":
    main()
