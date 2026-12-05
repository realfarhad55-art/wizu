#!/usr/bin/env python3
"""Capitalize the first letter of the channel/KOL name in champion videos.

ISSUE (2026-11-14, owner): in champion videos the channel name renders with
a lowercase first letter (e.g. "trenchmarkgems"). Owner demands the FIRST
letter be UPPERCASE everywhere (e.g. "Trenchmarkgems").

ROOT CAUSE: the video renderers draw the raw channel name as-is:
  name = (kol_name or "KOL").lstrip("@")
The gauge renderer (champion_video.py) already had this fix; the trio
(champion_green_trio.py) and rocket (champion_rocket_neon.py) renderers did
not. Cyber (champion_cyberhud_orange.py) calls rocket's build_static, so
fixing rocket fixes cyber too.

FIX: after lstrip("@"), uppercase only the first letter, keep the rest as-is
(same 2 lines the gauge already uses). Do NOT lowercase the rest.

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present in BOTH files.
Fail-safe: BOTH anchors are checked BEFORE anything is written; a mismatch
in either file -> exit 1, nothing written.
Backups: champion_green_trio.py.bak_namecap, champion_rocket_neon.py.bak_namecap
"""
import os
import py_compile
import shutil
import sys

MARKER = "NAME_CAP_NOV14"

TRIO_CANDIDATES = ["/opt/bot/champion_green_trio.py", "champion_green_trio.py", "./champion_green_trio.py"]
ROCKET_CANDIDATES = ["/opt/bot/champion_rocket_neon.py", "champion_rocket_neon.py", "./champion_rocket_neon.py"]

# Trio: sz = 22 (gauge/rocket use sz = 25), so this anchor is unique.
TRIO_ANCHOR = """    name = (kol_name or "KOL").lstrip("@")
    sz = 22"""

TRIO_REPLACEMENT = """    name = (kol_name or "KOL").lstrip("@")
    # Channel name: first letter capital (e.g. pumpwatch1 -> Pumpwatch1). NAME_CAP_NOV14
    if name:
        name = name[:1].upper() + name[1:]
    sz = 22"""

# Rocket: sz = 25, and the draw call below uses (126, 44) (trio uses 43.875).
ROCKET_ANCHOR = """    name = (kol_name or "KOL").lstrip("@")
    sz = 25"""

ROCKET_REPLACEMENT = """    name = (kol_name or "KOL").lstrip("@")
    # Channel name: first letter capital (e.g. pumpwatch1 -> Pumpwatch1). NAME_CAP_NOV14
    if name:
        name = name[:1].upper() + name[1:]
    sz = 25"""


def find_target(candidates):
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def main():
    trio = find_target(TRIO_CANDIDATES)
    rocket = find_target(ROCKET_CANDIDATES)
    missing = []
    if not trio:
        missing.append("champion_green_trio.py")
    if not rocket:
        missing.append("champion_rocket_neon.py")
    if missing:
        print(f"[fail] not found: {', '.join(missing)} (looked in /opt/bot and cwd).")
        print("       cd /opt/bot first, then run this script.")
        return 1

    with open(trio, "r", encoding="utf-8") as f:
        trio_src = f.read()
    with open(rocket, "r", encoding="utf-8") as f:
        rocket_src = f.read()

    trio_done = MARKER in trio_src
    rocket_done = MARKER in rocket_src
    if trio_done and rocket_done:
        print(f"[skip] {MARKER} already present in both files — nothing to do.")
        return 0
    if trio_done:
        print(f"[note] {MARKER} already present in {trio} — will only patch rocket.")
    if rocket_done:
        print(f"[note] {MARKER} already present in {rocket} — will only patch trio.")

    # Fail-safe: check every anchor that still needs applying BEFORE writing.
    checks = []
    if not trio_done:
        checks.append(("TRIO", trio, TRIO_ANCHOR))
    if not rocket_done:
        checks.append(("ROCKET", rocket, ROCKET_ANCHOR))
    for name, path, anchor in checks:
        count = (trio_src if name == "TRIO" else rocket_src).count(anchor)
        if count != 1:
            print(f"[fail] {name} anchor found {count}x (expected exactly 1x) in {path}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backups = []
    try:
        if not trio_done:
            b = trio + ".bak_namecap"
            shutil.copy2(trio, b)
            backups.append((trio, b))
            print(f"[ok] backup: {b}")
            trio_src = trio_src.replace(TRIO_ANCHOR, TRIO_REPLACEMENT, 1)
            if MARKER not in trio_src:
                raise RuntimeError("marker missing in trio after replacement")
            with open(trio, "w", encoding="utf-8") as f:
                f.write(trio_src)
            py_compile.compile(trio, doraise=True)
            print(f"[done] {MARKER} applied to {trio}")
        if not rocket_done:
            b = rocket + ".bak_namecap"
            shutil.copy2(rocket, b)
            backups.append((rocket, b))
            print(f"[ok] backup: {b}")
            rocket_src = rocket_src.replace(ROCKET_ANCHOR, ROCKET_REPLACEMENT, 1)
            if MARKER not in rocket_src:
                raise RuntimeError("marker missing in rocket after replacement")
            with open(rocket, "w", encoding="utf-8") as f:
                f.write(rocket_src)
            py_compile.compile(rocket, doraise=True)
            print(f"[done] {MARKER} applied to {rocket}")
    except Exception as e:
        print(f"[fail] {e} — restoring backups.")
        for target, b in backups:
            shutil.copy2(b, target)
        return 1

    print("       Note: gauge (champion_video.py) already had this fix; cyber")
    print("       uses rocket's build_static so it is fixed too. The name is")
    print("       drawn in the per-call overlay, so the fix shows on the very")
    print("       next video — no base-cache wait. Restart the bot to load it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
