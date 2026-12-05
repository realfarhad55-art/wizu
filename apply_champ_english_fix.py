#!/usr/bin/env python3
"""Champion KOL X alerts ALWAYS in English (Nov 11 2026, owner rule).

A KOL tagged with /setkollang (e.g. chinese) got the generic multilingual
champion paragraph (CHAMP_X_PARAGRAPHS[lang]) instead of the owner's approved
English per-X templates (CHAMP_X_TEXTS). The $COUSINS 2x alert posted the
rejected Chinese paragraph. Fix: _champion_x_paragraph ignores the KOL's
language tag and always uses English.

VPS-ONLY script, never GitHub. Idempotent ([skip] on 2nd run).
Fail-safe: anchor mismatch -> exit 1, nothing written.
Backup: x_alert.py.bak_champen. Run from /opt/bot.
"""
import os
import sys

MARKER = "CHAMP_ENGLISH_ONLY_NOV11"

OLD = (
    "        lang = _get_kol_language(channel, config)\n"
    "        if lang not in CHAMP_X_PARAGRAPHS:\n"
    "            lang = \"english\"\n"
)
NEW = (
    "        # Champion KOL X alerts are ALWAYS English (owner rule, Nov 11 2026).\n"
    "        # The KOL's /setkollang tag is ignored here - it once rendered the\n"
    "        # rejected Chinese paragraph on champion alerts (e.g. $COUSINS 2x).\n"
    "        lang = \"english\"\n"
)


def main():
    fname = "x_alert.py"
    if not os.path.exists(fname):
        print(f"[FAIL] {fname} not found in {os.getcwd()} - run from /opt/bot")
        return 1
    src = open(fname, encoding="utf-8").read()
    if MARKER in src:
        print(f"[skip] {fname}: already patched ({MARKER})")
        return 0
    if OLD not in src:
        print(f"[FAIL] {fname}: anchor not found, nothing changed")
        return 1
    os.system(f"cp {fname} {fname}.bak_champen")
    print(f"[ok] backup: {fname}.bak_champen")
    new = src.replace(OLD, NEW, 1)
    new = new + f"\n# {MARKER}\n"
    open(fname, "w", encoding="utf-8").write(new)
    print(f"[ok] {fname}: champion X alerts forced to English")
    print("[done] CHAMP_ENGLISH_ONLY_NOV11 applied - restart bot to activate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
