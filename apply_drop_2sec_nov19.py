#!/usr/bin/env python3
"""Dropped-call 2 seconds: the DexScreener fetch timeout (3s) + retries were
still making fresh drops take ~10s. Cut the fetch timeout 3s -> 0.5s and
tighten the retry schedule so the total is ~2s. If DexScreener has the token
it is found in <1s; if not, the fallback + post-MC hint path runs quickly
instead of waiting. The 48s background entry-MC confirm still corrects it.
VPS-only one-time patch. Idempotent via marker DROP_2SEC_NOV19.
Target: /opt/bot/dropped_call.py (live). Run from /opt/bot.
Usage: python3 apply_drop_2sec_nov19.py [dropped_call.py path]
"""
import sys

MARKER = "DROP_2SEC_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "dropped_call.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

# E1: fetch timeout 3s -> 0.5s (the main DexScreener fetch in _fetch_and_alert)
old_t = "asyncio.to_thread(_fetch_entry_sync, ca, chain_guess, 0),  # Birdeye-first, min_liquidity=0\n                            timeout=3)"
new_t = "asyncio.to_thread(_fetch_entry_sync, ca, chain_guess, 0),  # Birdeye-first, min_liquidity=0\n                            timeout=0.5)  # DROP_2SEC_NOV19"
# E2: retry schedule tighter (live file has the DROP_RETRY_1SEC_NOV19 schedule)
old_r = "retry_schedule = [(3, 0.2), (2, 0.5), (3, 1), (3, 4), (2, 15)]"
new_r = "retry_schedule = [(2, 0.2), (1, 0.5), (2, 1), (2, 4), (2, 15)]  # DROP_2SEC_NOV19"
# Fallback: also accept the original schedule if the retry patch was not applied
old_r0 = "retry_schedule = [(25, 0.2), (10, 0.5), (15, 1), (18, 4), (10, 15)]"

if old_t not in src:
    print("ANCHOR NOT FOUND: _fetch_entry_sync timeout=3 line")
    sys.exit(1)

src2 = src.replace(old_t, new_t, 1)
if old_r in src2:
    src2 = src2.replace(old_r, new_r, 1)
elif old_r0 in src2:
    src2 = src2.replace(old_r0, new_r, 1)
else:
    print("ANCHOR NOT FOUND: retry_schedule line (neither patched nor original)")
    sys.exit(1)

with open(path + ".bak_drop_2sec_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup dropped_call.py.bak_drop_2sec_nov19")
