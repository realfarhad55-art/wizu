#!/usr/bin/env python3
"""RECORDBOT_MAXAGE_DEC01: record cache stays fresh through the first cycle.

PROBLEM (user, Dec 1): bigbangcall's record is STILL slow even though it
IS cached. Its meta shows built_at 2026-12-01T07:45:28Z, 26 min old, and
video.mp4 exists (243,001 bytes). The main bot's RECORDBOT_MAX_AGE is
600s (10 min), so a 26-min-old cache is "stale" and the main bot falls
back to slow on-demand.

ROOT CAUSE: the touch (RECORDBOT_TOUCH_DEC01) only runs for a channel
when the cycle REACHES it in a later pass. But the FIRST cycle takes
~100 min (100 channels x ~30-48s video each), so a channel built early
(bigbangcall, 07:45) goes stale after 10 min LONG before the cycle
finishes and the touch ever runs for it. The touch cannot help during
the first cycle - it only helps after the cycle completes.

FIX (this patch, one edit in leaderboard.py):
- RECORDBOT_MAX_AGE 600 -> 7200 (2 hours). The first cycle (~100 min)
  fits inside 2h, so a cache built during the first cycle stays trusted
  until the cycle completes. After the first cycle, the touch refreshes
  every channel every 30s, so the cache is almost always seconds old
  and the 2h cap rarely matters. If recordbot dies, the main bot falls
  back to on-demand after 2h (serving up to 2h-old data meanwhile -
  acceptable; recordbot being down is visible and gets fixed).
- The touch is UNCHANGED and still the primary freshness mechanism.

Idempotent: marker RECORDBOT_MAXAGE_DEC01. GitHub code, repo wizu.
"""
import sys

MARKER = "RECORDBOT_MAXAGE_DEC01"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "leaderboard.py"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print(f"{MARKER} already applied - nothing to do.")
        return 0
    old = "RECORDBOT_MAX_AGE = 600"
    if text.count(old) != 1:
        print(f"E1 FAILED: {old!r} count {text.count(old)} (want 1)")
        return 1
    with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Backup: {path}.bak_{MARKER}")
    text = text.replace(old, "RECORDBOT_MAX_AGE = 7200  # " + MARKER +
                        " (first cycle ~100min; touch keeps it fresh after)")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("E1 OK")
    print(f"DONE {MARKER}: 1 edit(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
