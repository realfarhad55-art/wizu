# Channel name first-letter capital EVERYWHERE (Nov 17 2026 rule).
# Audit: most places already capitalize via core._display_handle,
# most_shared._ms_handle, champion_video build_static, rankup _cap_name /
# _rankup_display. The remaining gap is x_alert.py: the X-alert header
# channel (_hdr_ch) is only capitalized in the x_style+ badge branch;
# in every other branch it shows the raw lowercase handle.
# This patch makes _hdr_ch always capitalized (first letter upper, rest
# untouched, matching the rank-up rule).
# VPS-only one-time patch. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "NAMECAP_ALL_NOV17"

def patch_file(path, edits):
    if not os.path.exists(path):
        print(f"[skip] {path} not found")
        return False
    text = open(path, encoding="utf-8").read()
    if MARK in text:
        print(f"[ok] {path} already patched")
        return True
    bak = path + ".bak_cap17"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    for name, old, new in edits:
        if old not in text:
            print(f"[FAIL] {path} :: {name}: anchor not found, aborting file")
            return False
        text = text.replace(old, new, 1)
        print(f"[ok] {path} :: {name}")
    text = text + f"\n# {MARK}\n"
    open(path, "w", encoding="utf-8").write(text)
    return True

# ---------------- x_alert.py: _hdr_ch always capitalized ----------------
xa_edits = [
    ("HDR_CH_ALWAYS_CAP",
     "    _hdr_ch = channel\n"
     "    if x_style and badge and badge.get(\"type\") != \"leaderboard\":\n"
     "        _cap = lambda h: (h[:1].upper() + h[1:]) if h else h\n"
     "        kwargs[\"channel\"] = _cap(str(kwargs[\"channel\"]))\n"
     "        _hdr_ch = _cap(str(channel))",
     "    # NAMECAP_ALL_NOV17: header channel always first-letter capital.\n"
     "    _cap = lambda h: (h[:1].upper() + h[1:]) if h else h\n"
     "    _hdr_ch = _cap(str(channel))\n"
     "    if x_style and badge and badge.get(\"type\") != \"leaderboard\":\n"
     "        kwargs[\"channel\"] = _cap(str(kwargs[\"channel\"]))"),
]
ok = patch_file("x_alert.py", xa_edits)
print("done" if ok else "FAILED - check output above")
print("verify with: python3 -c \"import py_compile; py_compile.compile('x_alert.py', doraise=True); print('OK')\"")
