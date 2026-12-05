#!/usr/bin/env python3
"""Dropped-call 10s -> ~1s: the DexScreener retry schedule waited through
Phase 1 (25 x 0.2s = 5s) + Phase 2 (10 x 0.5s = 5s) = ~10s before the
fallback ran, because a fresh token is not indexed on DexScreener yet.
Cut the early phases so an already-indexed token is found in <1s and a
fresh token reaches the Jupiter/Gecko fallback in ~1.6s instead of 10s.
The 48s background entry-MC confirm still corrects the entry later.
VPS-only one-time patch. Idempotent via marker DROP_RETRY_1SEC_NOV19.
Target: /opt/bot/dropped_call.py (live). Run from /opt/bot.
Usage: python3 apply_drop_retry_1sec_nov19.py [dropped_call.py path]
"""
import sys

MARKER = "DROP_RETRY_1SEC_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "dropped_call.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

old = "retry_schedule = [(25, 0.2), (10, 0.5), (15, 1), (18, 4), (10, 15)]"
new = "retry_schedule = [(3, 0.2), (2, 0.5), (3, 1), (3, 4), (2, 15)]  # DROP_RETRY_1SEC_NOV19"

if old not in src:
    print("ANCHOR NOT FOUND: retry_schedule line")
    sys.exit(1)

src2 = src.replace(old, new, 1)

with open(path + ".bak_drop_retry_1sec_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup dropped_call.py.bak_drop_retry_1sec_nov19")
