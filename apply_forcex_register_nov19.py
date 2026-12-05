#!/usr/bin/env python3
"""Register /forcex command handler (was removed from handlers, function exists but never wired up).
VPS-only one-time patch. Idempotent via marker FORCEX_REGISTER_NOV19.
Target: /opt/bot/runtime.py (live). Run from /opt/bot.
Usage: python3 apply_forcex_register_nov19.py [runtime.py path]
"""
import sys, re

MARKER = "FORCEX_REGISTER_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "runtime.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

anchor = '    app.add_handler(CommandHandler("fixx",            cmd_fixx))\n'
if anchor not in src:
    print("ANCHOR NOT FOUND: fixx handler line")
    sys.exit(1)

insert = anchor + f'    app.add_handler(CommandHandler("forcex",          cmd_forcex))  # {MARKER}\n'
src2 = src.replace(anchor, insert, 1)

# backup
with open(path + ".bak_forcex_register_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup runtime.py.bak_forcex_register_nov19")
