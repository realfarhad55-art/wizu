#!/usr/bin/env python3
"""Remove the assistant-written 8X/22X/28X templates from CHAMP_X_TEXTS in x_alert.py.

Owner instruction (2026-11-10): only the templates HE sent stay (2,5,10,15,20,25,
30,35,40,45,50,100). The 3 assistant-written ones (8,22,28) are removed; those
levels fall back to the old generic paragraph + old header format automatically.

VPS-ONLY script, never GitHub. Idempotent ([skip] on 2nd run).
Fail-safe: if an anchor mismatches, exits 1 and writes nothing.
"""
import re, sys, os

PATH = "x_alert.py"
MARKER = "CHAMP_TEMPLATES_OWNER_ONLY_NOV10"
BACKUP = "x_alert.py.bak_champtmpl"

REMOVALS = [
    # 8X (assistant-written)
    '''    8: ("8X - Closing In on Double Digits",
        "${symbol} called at {entry}. Now at {current}. Eight times from the call, double digits in sight."),
''',
    # 22X (assistant-written)
    '''    22: ("@{channel} Hit 22X",
        "${symbol} climbed from {entry} to {current}. Twenty-two times from @{channel}'s call."),
''',
    # 28X (assistant-written)
    '''    28: ("@{channel} Delivered 28X",
        "${symbol} moved from {entry} to {current}. Twenty-eight times, still running."),
''',
]

def main():
    if not os.path.exists(PATH):
        print(f"[FAIL] {PATH} not found (run from /opt/bot)")
        return 1
    src = open(PATH, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] 8/22/28 templates already removed")
        return 0
    missing = [r for r in REMOVALS if r not in src]
    if missing:
        print(f"[FAIL] anchor mismatch: {len(missing)} of 3 template blocks not found")
        print("       File may already differ from the expected version. Nothing written.")
        return 1
    # backup
    open(BACKUP, "w", encoding="utf-8").write(src)
    print(f"[ok] backup: {BACKUP}")
    new = src
    for r in REMOVALS:
        new = new.replace(r, "", 1)
    # idempotency marker (comment next to the dict, harmless)
    anchor = "CHAMP_X_TEXTS = {"
    if anchor in new:
        new = new.replace(anchor, anchor + f"  # {MARKER}: only owner-sent templates (2,5,10,15,20,25,30,35,40,45,50,100)", 1)
    else:
        print("[FAIL] CHAMP_X_TEXTS anchor not found. Nothing written.")
        return 1
    open(PATH, "w", encoding="utf-8").write(new)
    print("[ok] x_alert.py: removed assistant templates 8X, 22X, 28X (owner templates only now)")
    print("[done] 8/22/28 fall back to the old generic paragraph + old header format")
    return 0

if __name__ == "__main__":
    sys.exit(main())
