#!/usr/bin/env python3
"""
apply_monad_dip_dec01.py - Add the Monad (MON) dip chain emoji.

The user sent the Monad dip emoji ID on Dec 1 ~17:55 PKT: 5796191076146488373.
(HYPE dip 5796227583368504123 was already deployed Nov 30. Elysium dip ID
is still not sent.)
Dip alerts are posted by the MAIN bot (x_alert.py, DIP_CHAIN_EMOJIS), via
the dipbot import job. The xalertbot does not post dips, so it needs no
DIP_CHAIN_EMOJIS entry (same as the HYPE bots patch, which skipped it).
Edits (target: /opt/bot/x_alert.py, repo wizu):
  E1: insert "monad": 5796191076146488373 into DIP_CHAIN_EMOJIS.
Method: dict-insertion by NAME (find the dict, insert before its closing
brace). Robust to emoji-ID value changes in the live file. All edits are
computed in memory first; if the dict is missing, NOTHING is written.
Backups per file. Idempotent.
Marker: MONAD_DIP_DEC01. Restart bot.service after applying.
Usage: python3 apply_monad_dip_dec01.py x_alert.py
"""
import re
import sys

MARKER = "MONAD_DIP_DEC01"
CHAIN = "monad"
DIP = 5796191076146488373


def _find_dict_span(lines, name):
    pat = re.compile(r"^\s*" + re.escape(name) + r"\s*=\s*\{")
    for i, l in enumerate(lines):
        if pat.search(l):
            depth = 0
            for j in range(i, len(lines)):
                depth += lines[j].count("{") - lines[j].count("}")
                if depth == 0 and j > i:
                    return i, j
            return None
    return None


def _insert_into_dict(lines, name, key, value):
    span = _find_dict_span(lines, name)
    if span is None:
        return None
    oi, ci = span
    body = "".join(lines[oi:ci + 1])
    if '"%s"' % key in body:
        return "SKIP"
    # Insert before the closing brace line, matching the dict's indent.
    indent = re.match(r"^(\s*)", lines[ci]).group(1) + "    "
    entry = '%s"%s": %s,\n' % (indent, key, value)
    lines.insert(ci, entry)
    return "OK"


def _apply(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: %s already applied." % MARKER)
        return 0
    lines = src.splitlines(keepends=True)
    res = _insert_into_dict(lines, "DIP_CHAIN_EMOJIS", CHAIN, DIP)
    if res is None:
        print("FAIL: E1 DIP_CHAIN_EMOJIS dict not found in %s." % path)
        return 1
    if res == "SKIP":
        print("SKIP: monad already in DIP_CHAIN_EMOJIS.")
        return 0
    new = "".join(lines)
    # Stamp the marker as a comment next to the new entry.
    new = new.replace(
        '"%s": %s,\n' % (CHAIN, DIP),
        '"%s": %s,  # %s\n' % (CHAIN, DIP, MARKER), 1)
    bak = path + ".bak_" + MARKER
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print("E1 OK x_alert.py: DIP_CHAIN_EMOJIS monad=%s" % DIP)
    print("DONE %s: 1 edit(s). Backup: %s" % (MARKER, bak))
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "x_alert.py"
    sys.exit(_apply(target))
