# Video-sweep fix (Nov 17 2026) — the fourfix patch's VIDEO_SWEEP step
# failed on live record_backup.py ("anchor not found") because the live
# _job() differs from the version the patch was written against (the
# record-backup jobqueue/ub fixes rewrote it after). dropped_call.py and
# commands.py from fourfix are already live; ONLY the hourly /tmp .mp4
# sweep is missing.
# This patch is anchor-light on purpose: it adds _sweep_old_videos()
# before register_record_backup (a def that must exist) and calls it as
# the first line of _job (regex on the def line, any indent, sync/async).
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import re
import shutil

MARK = "VIDSWEEP_FIX_NOV17"
P = "record_backup.py"
src = open(P, encoding="utf-8").read()
if MARK in src or "_sweep_old_videos" in src:
    print("already fixed")
    raise SystemExit(0)

bak = P + ".bak_vidsweep17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")

# 1) Sweep function, right before register_record_backup.
anchor = "def register_record_backup"
assert anchor in src, "register_record_backup anchor not found"
sweep_fn = (
    'def _sweep_old_videos():\n'
    '    """Delete orphaned generated .mp4 files in /tmp older than 2h.\n'
    '    Send paths already delete after posting; this catches crash /\n'
    '    restart leftovers so the disk does not fill up."""\n'
    '    try:\n'
    '        import glob as _g\n'
    '        import os as _o\n'
    '        import time as _t\n'
    '        now = _t.time()\n'
    '        for p in _g.glob("/tmp/*.mp4") + _g.glob("/tmp/champ-*.mp4") + _g.glob("/tmp/most_shared*.mp4"):\n'
    '            try:\n'
    '                if now - _o.path.getmtime(p) > 2 * 3600:\n'
    '                    _o.unlink(p)\n'
    '            except Exception:\n'
    '                pass\n'
    '    except Exception:\n'
    '        pass\n'
    '\n'
    '\n')
src = src.replace(anchor, sweep_fn + anchor, 1)
print("[ok] _sweep_old_videos added")

# 2) Call it first thing inside _job (any indent, sync or async).
# NOTE: indent capture is [ \t]*, NOT \s* — \s would swallow the
# blank line above the def and put a blank line inside _job.
m = re.search(r"(?m)^([ \t]*)(async\s+)?def _job\(.*\):[ \t]*$", src)
assert m, "_job def not found"
indent = m.group(1) + "    "
pos = m.end()
src = src[:pos] + "\n" + indent + "_sweep_old_videos()" + src[pos:]
print("[ok] _job calls _sweep_old_videos")

src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("verify with: python3 -c \"import py_compile; py_compile.compile('record_backup.py', doraise=True); print('OK')\"")
