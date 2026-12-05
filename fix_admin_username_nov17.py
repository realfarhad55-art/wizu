# Admin username fix (Nov 17 2026) — jab koi bot ko group ya channel me
# admin banaye to owner DM aur /broadcast2 list me us chat ka username
# (@handle) bhi aana chahiye. Masla: my_chat_member update ka Chat object
# aksar username nahi laata (khaas taur pe groups me), is liye DM aur
# record dono me username khaali reh jata tha. Fix: on_bot_added me
# bot.get_chat() se poora chat fetch karo aur wahi object aage use karo.
# get_chat fail ho to purana object hi chalta hai (kuch nahi toot-ta).
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "ADMIN_USERNAME_NOV17"
P = "runtime.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already patched")
    raise SystemExit(0)

ADD = """        # Username my_chat_member update me aksar nahi aata (khaas taur pe
        # groups me) - poora chat fetch karo taake username record aur
        # owner DM dono me aaye. Fail ho to update wala object hi use hoga.
        try:
            _full = await context.bot.get_chat(chat.id)
            if _full:
                chat = _full
        except Exception:
            pass
"""

lines = src.split("\n")
fn = None
for i, ln in enumerate(lines):
    if ln.startswith("async def on_bot_added"):
        fn = i
        break
assert fn is not None, "on_bot_added not found"
ins = None
for j in range(fn, min(fn + 30, len(lines))):
    if lines[j].strip() == "chat = cm.chat":
        ins = j + 1
        break
assert ins is not None, "chat = cm.chat anchor not found in on_bot_added"

bak = P + ".bak_adminuname17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
lines[ins:ins] = ADD.rstrip("\n").split("\n")
src = "\n".join(lines)
src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("[ok] on_bot_added now fetches full chat (with username) via get_chat")
print("verify with: python3 -c \"import py_compile; py_compile.compile('runtime.py', doraise=True); print('OK')\"")
