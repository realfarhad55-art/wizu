#!/usr/bin/env python3
# apply_rankup_namecap_nov17.py -- VPS ONLY, one-time, never GitHub.
# Owner (2026-11-17): channel name must show first letter capital only,
# like @Channel / Trenchmarkgems, NOT all caps like @CHANNEL / TRENCHMARKGEMS.
# Changes _rankup_display (post text) and _cap_name (orbit video text)
# to lowercase everything after the first letter.
# Files: /opt/bot/champion_rankup.py, champion_rankup_video.py
# Fail-safe: every anchor must match exactly once or NOTHING is written.
# Idempotent: second run prints [skip] (marker already present).
import os, sys, py_compile

MARKER = "RANKUP_NAMECAP_NOV17"
BASE = "/opt/bot"

EDITS = [
("champion_rankup.py",
'''def _rankup_display(channel):
    """First letter upper, rest UNTOUCHED (Nov 14 name-cap fix).
    NOTE: core._display_handle lowercases the rest — do NOT use it here."""
    raw = str(channel or "").lstrip("@").strip()
    return raw[:1].upper() + raw[1:] if raw else raw''',
'''def _rankup_display(channel):
    """First letter upper, rest lower (RANKUP_NAMECAP_NOV17: @Channel,
    not @CHANNEL)."""
    raw = str(channel or "").lstrip("@").strip()
    return raw[:1].upper() + raw[1:].lower() if raw else raw'''),

("champion_rankup_video.py",
'''def _cap_name(name):
    """First letter capital, rest untouched (Flokiarmywhale stays as-is)."""
    name = (name or "Channel").lstrip("@")
    return name[:1].upper() + name[1:] if name else "Channel"''',
'''def _cap_name(name):
    """First letter capital, rest lower (RANKUP_NAMECAP_NOV17: Channel,
    not CHANNEL)."""
    name = (name or "Channel").lstrip("@")
    return name[:1].upper() + name[1:].lower() if name else "Channel"'''),
]

def main():
    by_file = {}
    for fname, anchor, repl in EDITS:
        path = os.path.join(BASE, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print(f"[fail] cannot read {path}: {e}")
            return 1
        if MARKER in text and anchor not in text:
            print(f"[skip] {fname}: marker present, anchor already applied.")
            continue
        n = text.count(anchor)
        if n != 1:
            print(f"[fail] anchor found {n}x in {fname} (need exactly 1x). Aborting - nothing written.")
            return 1
        by_file.setdefault(path, (text, []))[1].append((anchor, repl))
    if not by_file:
        print("[ok] all edits already applied.")
        return 0
    for path, (text, edits) in by_file.items():
        bak = path + ".bak_namecap_nov17"
        new_text = text
        for anchor, repl in edits:
            new_text = new_text.replace(anchor, repl, 1)
        try:
            with open(bak, "w", encoding="utf-8") as f:
                f.write(text)
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_text)
            py_compile.compile(path, doraise=True)
        except Exception as e:
            print(f"[fail] {path}: {e} - restoring backup.")
            try:
                with open(bak, "r", encoding="utf-8") as f:
                    orig = f.read()
                with open(path, "w", encoding="utf-8") as f:
                    f.write(orig)
            except Exception:
                pass
            return 1
        print(f"[ok] {os.path.basename(path)} patched ({len(edits)} edits, backup {os.path.basename(bak)}).")
    print("[ok] RANKUP_NAMECAP_NOV17 applied. Restart the bot to take effect.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
