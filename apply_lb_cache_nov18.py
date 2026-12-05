#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Leaderboard cache fix. VPS-only one-time script. Run once from /opt/bot:
    python3 apply_lb_cache_nov18.py
Then: python3 -m py_compile leaderboard.py ; restart bot.service.

Root cause (py-spy, Nov 18 ~03:09 PKT): the main thread sat at 99.9% CPU
inside _calc_leaderboard_scores(), called via _get_kol_badge() from
champion_prerender_job (every 15s) for every candidate call. The function
is O(channels x tracked_calls) with no cache, so it recomputed the whole
leaderboard dozens of times a minute. Fix: cache the result for 60s.
Leaderboard data changes on a minutes scale, so a 60s-old result is
invisible in posts, and commands stop waiting behind the recompute.
Idempotent: exits without changing anything if already applied.
"""

import sys

MARKER = "LEADERBOARD_CACHE_NOV18"
PATH = "leaderboard.py"

OLD_DEF = '''def _calc_leaderboard_scores():
    """Calculate top 10 leaderboard channels.
    Channels already in Champions list (>=100 points, top-10) are excluded
    so they don't appear in both lists.
    Returns list of (ch, best_x, wizard_post_id)."""
    channels = _ranking_channels()'''

NEW_DEF = '''# LEADERBOARD_CACHE_NOV18: _calc_leaderboard_scores() is O(channels x calls)
# and champion_prerender_job (every 15s) calls it via _get_kol_badge for
# every candidate call, which pinned the main thread at ~100% CPU.
# Cache the result for 60s; leaderboard data changes on a minutes scale.
_LB_CACHE = {"ts": 0.0, "data": None}
_LB_CACHE_TTL = 60.0


def _calc_leaderboard_scores():
    """Calculate top 10 leaderboard channels.
    Channels already in Champions list (>=100 points, top-10) are excluded
    so they don't appear in both lists.
    Returns list of (ch, best_x, wizard_post_id)."""
    global _LB_CACHE
    import time as _time
    _c = _LB_CACHE
    if _c["data"] is not None and _time.time() - _c["ts"] < _LB_CACHE_TTL:
        return list(_c["data"])
    channels = _ranking_channels()'''

OLD_RET = '''    lb_scores = [(ch, x, wpost) for ch, (x, wpost) in all_scores.items()]
    lb_scores.sort(key=lambda t: t[1], reverse=True)
    return lb_scores[:10]'''

NEW_RET = '''    lb_scores = [(ch, x, wpost) for ch, (x, wpost) in all_scores.items()]
    lb_scores.sort(key=lambda t: t[1], reverse=True)
    _res = lb_scores[:10]
    _LB_CACHE = {"ts": _time.time(), "data": _res}
    return _res'''


def main():
    with open(PATH, encoding="utf-8") as f:
        orig = f.read()
    if MARKER in orig:
        print("already applied, nothing to do")
        return
    if OLD_DEF not in orig:
        print("ANCHOR MISSING (def), nothing changed")
        sys.exit(1)
    if OLD_RET not in orig:
        print("ANCHOR MISSING (return), nothing changed")
        sys.exit(1)
    src = orig.replace(OLD_DEF, NEW_DEF, 1)
    src = src.replace(OLD_RET, NEW_RET, 1)
    with open(PATH + ".bak_lb_cache_nov18", "w", encoding="utf-8") as f:
        f.write(orig)
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(src)
    print("OK: _calc_leaderboard_scores now cached for 60s")
    print("Backup: leaderboard.py.bak_lb_cache_nov18")
    print("Next: python3 -m py_compile leaderboard.py")


if __name__ == "__main__":
    main()
