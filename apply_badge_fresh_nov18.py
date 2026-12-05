#!/usr/bin/env python3
"""Badge fresh fix - BADGE_FRESH_NOV18.

Problem (Nov 18): @Minibangcall 4X alert (post 117233) ke end me LEAD KOL
badge nahi aaya, jabke channel leaderboard par rank #3 par tha. Wajah: Nov 18
ko lagaya gaya 60s leaderboard cache (LEADERBOARD_CACHE_NOV18, CPU fix).
_get_kol_badge() _calc_leaderboard_scores() ko call karta hai jo 60s tak
purana (cached) result deta hai. Jo milestone abhi fire hua (yehi alert),
us se channel board par aaya - lekin badge cache se bana, jisme wo milestone
abhi nahi tha, to badge None aaya.

Fix: X alert banate waqt badge hamesha FRESH scores se bane.
- leaderboard.py: _get_kol_badge(channel, fresh=False) - fresh=True par
  cache expire kar ke dobara compute karta hai.
- x_alert.py: send_alert + build_alert ka badge call fresh=True.
champion_prerender_job (har 15s, CPU wala) aur command handlers default
cached hi rahenge, unko fresh nahi chahiye.

Patches /opt/bot/leaderboard.py + /opt/bot/x_alert.py. Requires
LEADERBOARD_CACHE_NOV18 (cache) pehle se laga ho. Idempotent, fail-safe,
.bak backup. Bot ko pehle rokna zaroori hai (deploy block me hai).

Usage: python3 apply_badge_fresh_nov18.py [/opt/bot]
"""
import os
import sys

MARKER = "BADGE_FRESH_NOV18"


def patch(path, edits, marker):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker in src:
        print(f"SKIP {path}: {MARKER} pehle se hai")
        return True
    for old, new in edits:
        if old not in src:
            print(f"ANCHOR NAHI MILA, ruk gaya ({path}): {old[:120]!r}")
            return False
        src = src.replace(old, new, 1)
    bak = path + ".bak_badge_fresh_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(open(path, encoding="utf-8").read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"OK {path} (backup: {os.path.basename(bak)})")
    return True


LB_E1_OLD = '''def _get_kol_badge(channel):
    """Check if KOL is in champions (>=100 points, top10) or leaderboard (top10 by highest X).
    Returns dict {type, rank, entry, peak} or None."""'''

LB_E1_NEW = '''def _get_kol_badge(channel, fresh=False):
    """Check if KOL is in champions (>=100 points, top10) or leaderboard (top10 by highest X).
    Returns dict {type, rank, entry, peak} or None.
    fresh=True (BADGE_FRESH_NOV18): leaderboard scores cache se nahi, dobara
    compute kar ke lo - X alert ka badge usi milestone se banta hai jo abhi
    fire hua, cache me wo abhi nahi hota."""'''

LB_E2_OLD = '''        # Check leaderboard (top 10 by highest X)
        top10 = _calc_leaderboard_scores()'''

LB_E2_NEW = '''        # Check leaderboard (top 10 by highest X)
        if fresh:
            # BADGE_FRESH_NOV18: cache expire kar do taake _calc_... dobara
            # compute kare. Jo milestone abhi fire hua (yehi alert), usi se
            # channel board par aaya - cached list me wo nahi hota.
            try:
                _LB_CACHE["ts"] = 0.0
            except Exception:
                pass
        top10 = _calc_leaderboard_scores()'''

XA_E1_OLD = '''    # Badge resolved up-front — used both as the {badge} template placeholder
    # (full custom templates) and for the legacy auto-wrap path below.
    if badge is None:
        badge = _get_kol_badge(channel)'''

XA_E1_NEW = '''    # Badge resolved up-front — used both as the {badge} template placeholder
    # (full custom templates) and for the legacy auto-wrap path below.
    if badge is None:
        badge = _get_kol_badge(channel, fresh=True)  # BADGE_FRESH_NOV18'''

XA_E2_OLD = '''    # Compute badge once, pass to build_alert + emoji list
    badge    = _get_kol_badge(channel)'''

XA_E2_NEW = '''    # Compute badge once, pass to build_alert + emoji list
    badge    = _get_kol_badge(channel, fresh=True)  # BADGE_FRESH_NOV18'''


def main():
    botdir = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    lb = os.path.join(botdir, "leaderboard.py")
    xa = os.path.join(botdir, "x_alert.py")
    for p in (lb, xa):
        if not os.path.isfile(p):
            print(f"file nahi mili: {p}")
            return 1
    with open(lb, encoding="utf-8") as f:
        if "LEADERBOARD_CACHE_NOV18" not in f.read():
            print("leaderboard.py me LEADERBOARD_CACHE_NOV18 nahi mila - pehle cache patch lagao, ruk gaya")
            return 1
    ok = patch(lb, [(LB_E1_OLD, LB_E1_NEW), (LB_E2_OLD, LB_E2_NEW)], MARKER)
    if not ok:
        return 1
    ok = patch(xa, [(XA_E1_OLD, XA_E1_NEW), (XA_E2_OLD, XA_E2_NEW)], MARKER)
    if not ok:
        return 1
    print("OK: X alert badge ab fresh scores se banega (leaderboard.py + x_alert.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
