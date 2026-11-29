#!/usr/bin/env python3
"""FASTTRACK_NOW — "Fast Track" button label -> "Fast Track Now" (core.py only).

Usage: python3 apply_fasttrack_now.py /opt/bot
Then: systemctl restart bot.service
Backup: core.py.bak_FASTTRACK_NOW
Fails safe: anchor na mile to kuch nahi likhta.
"""
import sys, os, shutil

MARKER = "FASTTRACK_NOW"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_fasttrack_now.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "core.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: already applied")
        return
    old = '"🔮 Fast Track 🔮"'
    new = '"🔮 Fast Track Now 🔮"'
    n = src.count(old)
    if n != 1:
        print(f"SOME FAILED: expected 1x {old}, found {n}x — kuch nahi likha")
        sys.exit(1)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new))
    print(f"OK {path}: Fast Track -> Fast Track Now, backup core.py.bak_{MARKER}")
    print("DONE FASTTRACK_NOW. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
