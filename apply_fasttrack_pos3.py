#!/usr/bin/env python3
"""FASTTRACK_POS3 — Fast Track Now to position 3 (core.py only).

Usage: python3 apply_fasttrack_pos3.py /opt/bot
Then: systemctl restart bot.service
Backup: core.py.bak_FASTTRACK_POS3
Fails safe: anchor na mile to kuch nahi likhta.
"""
import sys, os, shutil

MARKER = "FASTTRACK_POS3"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_fasttrack_pos3.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "core.py")
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    if MARKER in "\n".join(lines):
        print("SKIP: already applied")
        return
    mv = [i for i, l in enumerate(lines) if 'callback_data="fast_track"' in l]
    af = [i for i, l in enumerate(lines) if 'callback_data="promo_hub"' in l]
    if len(mv) != 1 or len(af) != 1:
        print(f"SOME FAILED: fast_track rows={len(mv)}, promo_hub rows={len(af)} (want 1 each) — kuch nahi likha")
        sys.exit(1)
    mv, af = mv[0], af[0]
    if mv == af + 1:
        print("OK: Fast Track Now already at position 3 (after Promotion HUB)")
        return
    row = lines.pop(mv)
    af = [i for i, l in enumerate(lines) if 'callback_data="promo_hub"' in l][0]
    lines.insert(af + 1, row)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"OK {path}: Fast Track Now -> position 3 (after Promotion HUB), backup core.py.bak_{MARKER}")
    print("DONE FASTTRACK_POS3. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
