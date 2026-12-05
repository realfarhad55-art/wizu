# Fix the Socials-balancing tree emojis (Nov 17 2026).
# BUG: the forward-watch patch re-rendered the 3 moved rows as their own
# group (top/mid/bot), then replaced the FIRST row's top with mid. Result:
#   ├ Liq/MC / ├ Vol/MC / └ Supply / └ Socials
# The first row lost its top branch and Supply kept its bottom branch,
# so the group reads as two broken trees. Correct output:
#   ┌ Liq/MC / ├ Vol/MC / ├ Supply / └ Socials
# FIX: keep the first row's top branch; change only the LAST moved row
# from bottom to middle, because Socials now takes the bottom branch.
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "SOCIALS_TREE_FIX_NOV17"
P = "dropped_call.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already fixed")
    raise SystemExit(0)

old = """                _bot_lines = [
                    _ln.replace(top_t, mid_t, 1) if i == 0 and len(_bot_lines) > 1 else _ln
                    for i, _ln in enumerate(_bot_lines)
                ]"""
new = """                # First moved row keeps its top branch; only the LAST
                # moved row changes bottom -> middle, since Socials
                # now takes the bottom branch.
                _bot_lines = [
                    _ln.replace(bot_t, mid_t, 1) if i == len(_bot_lines) - 1 else _ln
                    for i, _ln in enumerate(_bot_lines)
                ]"""
assert old in src, "SOCIALS_BALANCE_ASSEMBLE anchor not found"
bak = P + ".bak_socfix17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
src = src.replace(old, new, 1)
src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("fixed: moved rows now keep top branch, last row becomes middle")
print("verify with: python3 -c \"import py_compile; py_compile.compile('dropped_call.py', doraise=True); print('OK')\"")
