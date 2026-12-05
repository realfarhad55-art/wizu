#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Swap Fast Track / DM Alerts buttons in the main /command menu.
VPS-only one-time script. Run once from /opt/bot:
    python3 apply_btn_swap_nov18.py
Then: python3 -m py_compile core.py ; restart bot.service.

Change: build_command_keyboard() me Fast Track aur DM Alerts ki jagah
badal di — DM Alerts ab Fast Track se UPAR aayega. Sirf order badla hai,
labels/callbacks same hain (is liye /editbtnlabel se badla hua "Team"
naam bhi safe rahega, wo config se aata hai).

Idempotent: exits without changing anything if already swapped.
Fail-safe: exits WITHOUT writing if the anchor is missing.
"""
import sys

MARKER = "BTN_SWAP_NOV18"
PATH = sys.argv[1] if len(sys.argv) > 1 else "core.py"

OLD = """        [_pkb(lbl("fast_track",   "🔮 Fast Track 🔮"),        callback_data="fast_track")],
        [_pkb(lbl("dm_alerts",    "🔮 DM Alerts 🔮"),         callback_data="dm_alerts")],
"""
NEW = """        [_pkb(lbl("dm_alerts",    "🔮 DM Alerts 🔮"),         callback_data="dm_alerts")],  # BTN_SWAP_NOV18: DM Alerts Fast Track se upar
        [_pkb(lbl("fast_track",   "🔮 Fast Track 🔮"),        callback_data="fast_track")],
"""


def main():
    try:
        src = open(PATH, encoding="utf-8").read()
    except FileNotFoundError:
        print("FAIL: %s not found (run from /opt/bot)" % PATH)
        return 1
    if MARKER in src:
        print("Already swapped (%s present), nothing to change." % MARKER)
        return 0
    if OLD not in src:
        print("ANCHOR MISSING, nothing changed.")
        return 1
    orig = src
    src = src.replace(OLD, NEW, 1)
    open(PATH + ".bak_btn_swap_nov18", "w", encoding="utf-8").write(orig)
    open(PATH, "w", encoding="utf-8").write(src)
    print("OK: Fast Track / DM Alerts swapped (DM Alerts ab upar hai).")
    print("Backup: %s" % (PATH + ".bak_btn_swap_nov18"))
    print("Next: python3 -m py_compile core.py ; restart bot.service.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
