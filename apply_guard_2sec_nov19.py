#!/usr/bin/env python3
"""Dropped-call guard 10s -> ~2s: _confirm_mc_cross_check waits up to 6s for
Birdeye/GeckoTerminal alt sources on EVERY read, and the guard needs 2 reads.
Even with POST_MAX=2, a slow alt source makes each read take 6s. Cut the alt
timeout 6s -> 1s so a read costs at most ~1s. Correctness is kept: the guard
still needs 2 agreeing reads, and the 48s background entry-MC confirm still
runs. Video/GIF stays.
VPS-only one-time patch. Idempotent via marker GUARD_2SEC_NOV19.
Target: /opt/bot/core.py (live). Run from /opt/bot.
Usage: python3 apply_guard_2sec_nov19.py [core.py path]
"""
import sys

MARKER = "GUARD_2SEC_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "core.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

old = "                    _r = _f.result(timeout=6)"
new = "                    _r = _f.result(timeout=1)  # GUARD_2SEC_NOV19"

if old not in src:
    print("ANCHOR NOT FOUND: _f.result(timeout=6) line")
    sys.exit(1)

src2 = src.replace(old, new, 1)

with open(path + ".bak_guard_2sec_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup core.py.bak_guard_2sec_nov19")
