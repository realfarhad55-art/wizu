# Fix the ownerhelp-clean OH_ORDER anchor (Nov 17 2026).
# The main patch aborted commands.py because the live _OH_ORDER differs
# from the local copy (probably the Binance panel key was added, or the
# line wrapping differs). This patch rewrites _OH_ORDER with a regex, so
# it works whatever the live contents are, and sets it to EXACTLY the
# value the main patch expects as its "old" anchor. After this, RE-RUN
# apply_ownerhelp_clean_nov17.py — it will then match and apply all its
# commands.py edits. (runtime.py already applied fine; the main patch is
# idempotent there and will just say "already patched".)
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import re
import shutil

MARK = "OH_ORDER_FIX_NOV17"
P = "commands.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already fixed")
    raise SystemExit(0)

# The exact _OH_ORDER the main patch expects as its "old" anchor.
want = ('_OH_ORDER = ["fix", "posts", "bot", "tpl", "lang", "xemoji", "public", "ranks", "ps",\n'
        '             "kols", "links", "users", "extras", "ai"]')
if want in src:
    print("_OH_ORDER already matches the main patch anchor — just re-run the main patch")
else:
    m = re.search(r"_OH_ORDER\s*=\s*\[[^\]]*\]", src)
    assert m, "_OH_ORDER list not found in commands.py"
    print("live _OH_ORDER was:")
    print("  " + m.group(0).replace("\n", "\n  "))
    bak = P + ".bak_ohorder17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    src = src[:m.start()] + want + src[m.end():]
    src = src.rstrip() + f"\n# {MARK}\n"
    open(P, "w", encoding="utf-8").write(src)
    print("rewrote _OH_ORDER to match the main patch anchor")
print("now re-run: python3 apply_ownerhelp_clean_nov17.py")
print("verify with: python3 -c \"import py_compile; py_compile.compile('commands.py', doraise=True); print('OK')\"")
