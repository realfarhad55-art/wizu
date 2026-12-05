# Fix the forward_watch registration: the bot.py _PIECES anchor did not
# match the live file, so forward_watch never got loaded. This patch finds
# the _PIECES list with a regex and inserts "forward_watch" before
# "runtime", whatever the exact spacing/quotes are.
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import re
import shutil

MARK = "FWATCH_PIECES_FIX_NOV17"
P = "bot.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already fixed")
elif '"forward_watch"' in src:
    print("forward_watch already in bot.py")
else:
    bak = P + ".bak_fwfix17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    # Find the _PIECES list and insert "forward_watch" before "runtime".
    m = re.search(r"(_PIECES\s*=\s*\[)(.*?)(\])", src, re.S)
    assert m, "_PIECES list not found"
    body = m.group(2)
    assert '"runtime"' in body or "'runtime'" in body, "runtime not in _PIECES"
    # Preserve the quote style used for runtime.
    q = '"' if '"runtime"' in body else "'"
    new_body = body.replace(q + "runtime" + q, q + "forward_watch" + q + ",\n    " + q + "runtime" + q, 1)
    src = src[:m.start(2)] + new_body + src[m.end(2):]
    src = src.rstrip() + f"\n# {MARK}\n"
    open(P, "w", encoding="utf-8").write(src)
    print("inserted forward_watch into _PIECES")
print("verify with: python3 -c \"import py_compile; py_compile.compile('bot.py', doraise=True); print('OK')\"")
