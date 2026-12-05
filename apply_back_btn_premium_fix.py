#!/usr/bin/env python3
"""BACK_BTN_PREMIUM_FIX — Back button premium emoji wapas (commands.py only).

Galti: NOV29_UPDATES ne _back_btn ko hamesha "⬅️ Back" (non-premium) kar
diya tha — jabke default case mein pehle se premium emoji thi. Sahi fix:
plain case bhi premium emoji use kare, default ko chhede bina.

Usage: python3 apply_back_btn_premium_fix.py /opt/bot
Then: systemctl restart bot.service
Backup: commands.py.bak_BACK_BTN_PREMIUM_FIX
Fails safe: anchor na mile to kuch nahi likhta.
"""
import sys, os, shutil

MARKER = "BACK_BTN_PREMIUM_FIX"

def main():
    if len(sys.argv) != 2:
        print("usage: python3 apply_back_btn_premium_fix.py /opt/bot")
        sys.exit(2)
    path = os.path.join(sys.argv[1], "commands.py")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: already applied")
        return
    old = '''def _back_btn(plain=False):
    """Back button. NOV29_UPDATES: hamesha ⬅️ emoji (custom premium emoji render nahi hota tha)."""
    return InlineKeyboardButton("⬅️ Back", callback_data="back_menu")'''
    new = '''def _back_btn(plain=False):
    """Back button. BACK_BTN_PREMIUM_FIX: hamesha premium emoji (plain case bhi)."""
    return _icon_kb("Back", BACK_EMOJI_ID, callback_data="back_menu")'''
    n = src.count(old)
    if n != 1:
        print(f"SOME FAILED: expected 1x _back_btn, found {n}x — kuch nahi likha")
        sys.exit(1)
    shutil.copy2(path, path + ".bak_" + MARKER)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new))
    print(f"OK {path}: Back button -> premium emoji (har jagah), backup commands.py.bak_{MARKER}")
    print("DONE BACK_BTN_PREMIUM_FIX. Restart: systemctl restart bot.service")

if __name__ == "__main__":
    main()
