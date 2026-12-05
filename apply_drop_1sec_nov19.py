#!/usr/bin/env python3
"""Dropped-call 1-second speed: cut settle + confirm windows so a fresh drop posts in ~1s total.
VPS-only one-time patch. Idempotent via marker DROP_1SEC_NOV19.
Target: /opt/bot/dropped_call.py (live). Run from /opt/bot.
Usage: python3 apply_drop_1sec_nov19.py [dropped_call.py path]
Settle 0.5s -> 0.2s, confirm timeout 1.0s -> 0.5s. Backstops (48s entry-MC
confirm + ratio-jump cap) still correct a slightly-early entry.
"""
import sys

MARKER = "DROP_1SEC_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "dropped_call.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

old1 = 'DROP_SETTLE_SECONDS      = float(os.environ.get("DROP_SETTLE_SECONDS", "0.5") or 0.5)'
new1 = 'DROP_SETTLE_SECONDS      = float(os.environ.get("DROP_SETTLE_SECONDS", "0.2") or 0.2)  # DROP_1SEC_NOV19'
old2 = 'DROP_CONFIRM_TIMEOUT_SEC = float(os.environ.get("DROP_CONFIRM_TIMEOUT_SEC", "1.0") or 1.0)'
new2 = 'DROP_CONFIRM_TIMEOUT_SEC = float(os.environ.get("DROP_CONFIRM_TIMEOUT_SEC", "0.5") or 0.5)  # DROP_1SEC_NOV19'

if old1 not in src:
    print("ANCHOR NOT FOUND: DROP_SETTLE_SECONDS line")
    sys.exit(1)
if old2 not in src:
    print("ANCHOR NOT FOUND: DROP_CONFIRM_TIMEOUT_SEC line")
    sys.exit(1)

src2 = src.replace(old1, new1, 1).replace(old2, new2, 1)

with open(path + ".bak_drop_1sec_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup dropped_call.py.bak_drop_1sec_nov19")
