#!/usr/bin/env python3
"""skipcall VPS patch — bot.py / runtime.py / commands.py me edits lagao.
VPS par chalao (GitHub wali purani files ko haath mat lagao).
Usage: cd /opt/bot && python3 apply_skipcall_patch.py
Ye script pehle backup banata hai (.bak_sc), phir edits lagata hai.
Agar koi edit pehle se lagi hui ho to dobara nahi lagata (safe re-run).
"""
import re, shutil, sys, os

def patch_file(path, old, new, label):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if new.strip() in s:
        print(f"  [skip] {label}: pehle se lagi hui hai")
        return True
    if old not in s:
        print(f"  [FAIL] {label}: purana text nahi mila — {path}")
        return False
    s = s.replace(old, new, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    print(f"  [ok] {label}")
    return True

ok = True

# --- 1. bot.py ---
print("bot.py:")
shutil.copy("bot.py", "bot.py.bak_sc")
ok &= patch_file("bot.py",
    '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "runtime"]',
    '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "runtime"]',
    "skipcall _PIECES me add")

# --- 2. runtime.py ---
print("runtime.py:")
shutil.copy("runtime.py", "runtime.py.bak_sc")
ok &= patch_file("runtime.py",
    "    register_most_shared(app)   # /postmostshared + /mostsharedtest + daily auto post",
    "    register_most_shared(app)   # /postmostshared + /mostsharedtest + daily auto post\n    register_skipcall(app)      # Call Fix top button (skipcall.py)",
    "register_skipcall(app)")
# handle_message me skipcall check (Button wizards block ke baad)
old_wiz = '''    # Userbot login flow'''
new_wiz = '''    # ── Skipcall / Late-track fix flow (naya top button) ─────────────────
    if uid in OWNER_IDS and context.user_data.get("skipcall", {}).get("flow"):
        try:
            if msg.text and await sc_on_text(update, context):
                return
        except Exception as e_sc:
            logger.error(f"skipcall text error: {e_sc}")

    # Userbot login flow'''
ok &= patch_file("runtime.py", old_wiz, new_wiz, "handle_message skipcall check")

# --- 3. commands.py ---
print("commands.py:")
shutil.copy("commands.py", "commands.py.bak_sc")
# (a) top button _oh_main_kb me
ok &= patch_file("commands.py",
    '''def _oh_main_kb():
    rows = [[InlineKeyboardButton(v[0], callback_data=f"oh:p:{k}")] for k, v in OH_PANELS.items()]
    return InlineKeyboardMarkup(rows)''',
    '''def _oh_main_kb():
    rows = [[InlineKeyboardButton("🔧 Call Fix — Skipped / Late Track", callback_data="sc:menu")]]
    rows += [[InlineKeyboardButton(v[0], callback_data=f"oh:p:{k}")] for k, v in OH_PANELS.items()]
    return InlineKeyboardMarkup(rows)''',
    "top Call Fix button")
# (b) "fix" panel hatao (_OH_PANELS_RAW se)
with open("commands.py", encoding="utf-8") as f:
    s = f.read()
if '"fix": ("' in s:
    # "fix" entry ko uske closing "])," tak delete karo
    start = s.index('"fix": ("')
    # entry ka end: agle top-level key ("posts":) se pehle wala "]),"
    end_marker = s.index('"posts":', start)
    end = s.rindex("]),", start, end_marker) + len("]),")
    s = s[:start] + s[end+1:].lstrip("\n")
    with open("commands.py", "w", encoding="utf-8") as f:
        f.write(s)
    print("  [ok] Masla Aa Raha Hai panel hataya")
else:
    print("  [skip] fix panel pehle se nahi hai")

print()
print("OK" if ok else "KUCH EDITS FAIL HUI — upar dekho")
sys.exit(0 if ok else 1)
