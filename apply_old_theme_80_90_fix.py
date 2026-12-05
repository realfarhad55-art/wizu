#!/usr/bin/env python3
"""Route 80x/90x champion videos to the GREEN trio area (old theme).

ISSUE (2026-11-14, owner): 80x/90x champion alerts MUST still post (champion
KOLs only - normal KOLs never alert at 80/90 because 80/90 are not in
X_MILESTONES), WITH a video, using the OLD theme from his reference 80x
video (flokiarmywhale, $FFF). The current routing renders 60-90 as trio
"area" PURPLE. The reference video's area line is GREEN.

WHAT THIS PATCH DOES (x_alert.py, two routing sites, atomically):
  - Main trio branch (_champion_video_try_send): 80/90 -> design "area",
    color "green" (was purple). 60 stays purple. 70 is gone (removed from
    CHAMPION_VIDEO_LEVELS by apply_suppress_levels_fix.py).
  - Prerender job (champion_prerender_job): same change, so 80/90
    pre-render GREEN bases. (If only the main branch changed, no green
    base would exist and 80/90 would fall back to a slow cold render.)

WHAT IT DOES NOT DO (honest scope note):
  The reference video is a DIFFERENT DESIGN from the trio renderer, not
  just a different colour: it is 1920x820 / 7s (trio is 1600x640 / 6s),
  opens with a full-screen WizardScan logo reveal, uses a "Wizard Scan"
  title (no "Call Tracker"), a big WHITE flat X, a smooth GRADIENT area
  line (green left -> purple right), a single rounded stats bar with a
  green outline, and a vertical-grid + purple-dot background. The trio
  "area" design has a different layout (matrix/star background, "Wizard
  Scan Call Tracker" title, 5 separate stat boxes, jagged chart line).
  This patch makes 80x/90x GREEN (the old-theme colour the owner pointed
  to) inside the existing trio renderer. It does NOT rebuild the video
  to pixel-match the reference - that needs a new renderer plus the
  wizard logo image asset (not available locally), a separate build.

CAVEAT: old PURPLE bases cached for 80/90 (champ-base-trio-area-purple-
80x / -90x) are now unused; the prerender job will build GREEN bases on
its next pass (up to ~30 min for a fresh base, or clear the purple ones).
The main branch looks up the base by (design, color, x), so it will NOT
pick up a stale purple base - it cold-renders once until a green base
exists. No wrong-colour video can be posted.

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present.
Fail-safe: BOTH anchors are checked BEFORE anything is written;
a mismatch in either -> exit 1, nothing written.
Requires: TRIO_PRERENDER_NOV12 already applied (it is, since Nov 12).
Backup: x_alert.py.bak_oldtheme8090
"""
import os
import py_compile
import shutil
import sys

MARKER = "OLD_THEME_80_90_NOV14"
CANDIDATES = ["/opt/bot/x_alert.py", "x_alert.py", "./x_alert.py"]

# Site 1 - main trio branch in _champion_video_try_send.
ANCHOR_MAIN = """        elif x_val in CHAMPION_VIDEO_LEVELS and x_val >= 40:
            # # CHAMPION_TRIO_ROUTING_NOV11: green trio renderer.
            # 40 matrix green, 50 orbit green, 60-90 area purple, 100+ area bw.
            if x_val == 40:
                _design, _color = "matrix", "green"
            elif x_val == 50:
                _design, _color = "orbit", "green"
            elif x_val in (60, 70, 80, 90):
                _design, _color = "area", "purple"
            else:  # 100+
                _design, _color = "area", "bw\""""

REPLACEMENT_MAIN = """        elif x_val in CHAMPION_VIDEO_LEVELS and x_val >= 40:
            # # CHAMPION_TRIO_ROUTING_NOV11: green trio renderer.
            # 40 matrix green, 50 orbit green, 60 area purple,
            # 80/90 area GREEN (old theme, Nov 14 2026 owner ref video),
            # 100+ area bw.
            if x_val == 40:
                _design, _color = "matrix", "green"
            elif x_val == 50:
                _design, _color = "orbit", "green"
            elif x_val == 60:
                _design, _color = "area", "purple"
            elif x_val in (80, 90):
                # OLD_THEME_80_90_NOV14: 80x/90x use the green area look
                # from the owner's reference 80x video, not purple.
                _design, _color = "area", "green"
            else:  # 100+
                _design, _color = "area", "bw\""""

# Site 2 - prerender job (TRIO_PRERENDER_NOV12 block).
ANCHOR_PRERENDER = """            elif _nv >= 40:
                # TRIO_PRERENDER_NOV12: trio base, routing mirrors
                # _champion_video_try_send (40 matrix green, 50 orbit green,
                # 60-90 area purple, 100+ area bw).
                if _nv == 40:
                    _td, _tc = "matrix", "green"
                elif _nv == 50:
                    _td, _tc = "orbit", "green"
                elif _nv in (60, 70, 80, 90):
                    _td, _tc = "area", "purple"
                else:
                    _td, _tc = "area", "bw\""""

REPLACEMENT_PRERENDER = """            elif _nv >= 40:
                # TRIO_PRERENDER_NOV12: trio base, routing mirrors
                # _champion_video_try_send (40 matrix green, 50 orbit green,
                # 60 area purple, 80/90 area GREEN old theme, 100+ area bw).
                if _nv == 40:
                    _td, _tc = "matrix", "green"
                elif _nv == 50:
                    _td, _tc = "orbit", "green"
                elif _nv == 60:
                    _td, _tc = "area", "purple"
                elif _nv in (80, 90):
                    # OLD_THEME_80_90_NOV14: 80x/90x pre-render GREEN bases.
                    _td, _tc = "area", "green"
                else:
                    _td, _tc = "area", "bw\""""


def find_target():
    for p in CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def main():
    target = find_target()
    if not target:
        print("[fail] x_alert.py not found (looked in /opt/bot and cwd).")
        print("       cd /opt/bot first, then run this script.")
        return 1

    with open(target, "r", encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        print(f"[skip] {MARKER} already present in {target} — nothing to do.")
        return 0

    if "TRIO_PRERENDER_NOV12" not in src:
        print("[fail] TRIO_PRERENDER_NOV12 not found — the trio prerender patch")
        print("       must be applied first. Aborting, nothing written.")
        return 1

    for name, anchor in (("MAIN", ANCHOR_MAIN), ("PRERENDER", ANCHOR_PRERENDER)):
        count = src.count(anchor)
        if count != 1:
            print(f"[fail] {name} anchor found {count}x (expected exactly 1x) in {target}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backup = target + ".bak_oldtheme8090"
    shutil.copy2(target, backup)
    print(f"[ok] backup: {backup}")

    src = src.replace(ANCHOR_MAIN, REPLACEMENT_MAIN, 1)
    src = src.replace(ANCHOR_PRERENDER, REPLACEMENT_PRERENDER, 1)

    if MARKER not in src:
        print("[fail] marker missing after replacement — aborting, restoring backup.")
        shutil.copy2(backup, target)
        return 1

    with open(target, "w", encoding="utf-8") as f:
        f.write(src)

    try:
        py_compile.compile(target, doraise=True)
    except py_compile.PyCompileError as e:
        print(f"[fail] py_compile failed: {e} — restoring backup.")
        shutil.copy2(backup, target)
        return 1

    print(f"[done] {MARKER} applied to {target}")
    print("       80x/90x champion videos now render trio area GREEN")
    print("       (old theme); 60x stays purple; 100+ stays bw.")
    print("       The prerender job will build green 80/90 bases on its")
    print("       next pass. Old purple 80/90 bases are ignored.")
    print("       Next: systemctl restart bot, then verify with")
    print("       /testchampion 80 (should be green, not purple).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
