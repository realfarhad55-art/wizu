#!/usr/bin/env python3
"""Instant 2x alerts + correct milestone MC (WizardScan, Nov 19 2026).

Two fixes in x_alert.py (VPS-only, idempotent, marker INSTANT2X_NOV19):

1. MC tolerance tighten (monitoring job check_one):
   A late 2x alert used to show the LATE live MC (e.g. acid_call $DCTY 2x
   showed 17.4K, which is 3x, instead of 12K = entry x 2). The old 5x/0.5x
   "sanity tolerance" around the live MC let a 1.5x-overshoot live read
   through. Tightened the upper bound from 5x to 1.25x: if the live MC is
   more than 25% above the milestone level, the alert is late, so it shows
   entry x ms instead of the late live MC.

2. Milestone-proximity fast check (_mon_interval):
   A call sitting just below its next milestone (e.g. at 1.8x, next is 2x)
   used to wait for its slow regular rotation (20s/90s/300s by age), so the
   2x alert only fired when the token was already at 3x (both alerts
   together). Now, if last_ratio is within 80% of the next milestone, the
   call is checked on the fast 8s lane like an active call, so the 2x alert
   fires within seconds of crossing 2x.

Run once from /opt/bot:
    python3 apply_instant2x_nov19.py x_alert.py
(or: python3 apply_instant2x_nov19.py   -- defaults to x_alert.py in cwd)

Requires: the live /opt/bot/x_alert.py (Nov 18 copy, 286,977 B).
Does NOT touch the dup guard (DUP_GUARD_NOV18) or any other patch.
"""
import sys, shutil

MARKER = "INSTANT2X_NOV19"
PATH = sys.argv[1] if len(sys.argv) > 1 else "x_alert.py"

# --- E1: MC tolerance 5x -> 1.25x (anchor: the guard comment, unique) ---
OLD_E1 = """                        # still guard against a wildly wrong live read (bad pool, etc.)
                        if expected_mc > 0 and (cur_mc > expected_mc * 5 or cur_mc < expected_mc * 0.5):"""
NEW_E1 = """                        # still guard against a wildly wrong live read (bad pool, etc.)
                        # INSTANT2X_NOV19: tightened from 5x to 1.25x. A late 2x alert
                        # (token already at 3x when detected) must show entry x 2,
                        # not the late live MC. If live MC is >25% above the
                        # milestone level, the alert is late, so use entry x ms.
                        if expected_mc > 0 and (cur_mc > expected_mc * 1.25 or cur_mc < expected_mc * 0.5):"""

# --- E2: milestone-proximity fast check in _mon_interval ---
# Anchor: the active-return line (unique, line ~4276 in the live file).
OLD_E2 = """    if lr >= REG_ACTIVE_RATIO or pc1 >= REG_ACTIVE_PC1:
        return REG_ACTIVE_S if age <= 86400 else max(REG_ACTIVE_S, 20.0)"""
NEW_E2 = """    if lr >= REG_ACTIVE_RATIO or pc1 >= REG_ACTIVE_PC1:
        return REG_ACTIVE_S if age <= 86400 else max(REG_ACTIVE_S, 20.0)
    # INSTANT2X_NOV19: a call sitting just below its next milestone must be
    # checked on the fast lane too, otherwise the 2x alert only fires when
    # the token is already at 3x (both alerts together). If last_ratio is
    # within 80% of the next milestone, treat it as active (8s checks).
    try:
        _ms_list = get_milestones()
        _next_ms = None
        for _m in _ms_list:
            if _m > lr:
                _next_ms = _m
                break
        if _next_ms is not None and lr > 0 and lr >= _next_ms * 0.8:
            return REG_ACTIVE_S if age <= 86400 else max(REG_ACTIVE_S, 20.0)
    except Exception:
        pass"""


def main():
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            src = f.read()
    except FileNotFoundError:
        print("FAIL: %s not found (run from /opt/bot)" % PATH)
        return 1

    if MARKER in src:
        print("OK: %s already applied, nothing to do." % MARKER)
        return 0

    for name, old, new in (("E1 MC tolerance 5x->1.25x", OLD_E1, NEW_E1),
                           ("E2 milestone-proximity fast check", OLD_E2, NEW_E2)):
        if old not in src:
            print("FAIL: anchor missing for %s — NOT writing anything. "
                  "Send the live x_alert.py so the patch can be rebuilt." % name)
            return 1
        src = src.replace(old, new, 1)
        print("OK: %s" % name)

    shutil.copy2(PATH, PATH + ".bak_instant2x_nov19")
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(src)
    print("OK: instant-2x fix applied (2 edits).")
    print("Backup: %s.bak_instant2x_nov19" % PATH)
    print("Next: python3 -m py_compile x_alert.py ; restart the bot.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
