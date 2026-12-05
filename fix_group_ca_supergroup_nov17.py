# Group CA paste fix (Nov 17 2026) — plain CA in a supergroup never fired.
# Root cause: on_ca_group_text was registered with filters.ChatType.GROUP
# (singular), which matches only basic "group" chats. W_SChat is a
# supergroup (it has a public t.me link), so the handler never ran and no
# placeholder/card ever appeared. /ca worked because CommandHandler has
# no chat-type filter. Fix: ChatType.GROUP -> ChatType.GROUPS (group +
# supergroup). One line, nothing else changes.
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "GROUP_CA_SUPERGROUP_NOV17"
P = "runtime.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already patched")
    raise SystemExit(0)

OLD = """    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUP,
        on_ca_group_text))"""
NEW = """    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS,
        on_ca_group_text))"""

assert src.count(OLD) == 1, f"anchor found {src.count(OLD)} times, refusing"
bak = P + ".bak_groupca17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
src = src.replace(OLD, NEW)
src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("[ok] on_ca_group_text filter: ChatType.GROUP -> ChatType.GROUPS")
print("verify with: python3 -c \"import py_compile; py_compile.compile('runtime.py', doraise=True); print('OK')\"")
