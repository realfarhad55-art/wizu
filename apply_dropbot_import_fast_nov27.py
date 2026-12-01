#!/usr/bin/env python3
"""
apply_dropbot_import_fast_nov27.py - Stop dropbot_import_job re-scanning
every call every 10 seconds.

PROBLEM (read in the code, Nov 27):
dropbot_import_job runs every 10s and, for EVERY key in
/opt/dropbot/data/dropbot_calls.json, runs the DOUBLETRACK_FIX2 CA guard:
a full scan of tracked_calls looking for a same-channel + same-CA record
under a different key. With ~3,000 tracked calls and ~3,000 incoming
keys that is millions of iterations per tick, on the main bot's event
loop. The Nov 26 logs show it: "CA duplicate, same call as ..." lines
every 10s, plus "dipbot_import_job skipped: maximum number of running
instances reached (1)" and the same for monbot_import_job. The bot
still works, but X alerts and dip alerts arrive seconds late, which is
exactly the "kam activity ha main chnl ma" the user reported Nov 26.

THE FIX (two small edits, dropped_call.py only, no behaviour change
for real calls):
E1: module-level _DROPBOT_IMPORT_DUP set (in-memory only).
E2: the CA scan now runs ONLY for keys that are not already in
    tracked_calls. An already-imported key skips the scan and falls
    through to the existing same-key entry-update branch, which is a
    cheap O(1) dict lookup, so genuine entry revisions from the
    dropbot confirm task still apply. A key already known as a
    duplicate skips entirely. A genuinely new key is still scanned
    once, exactly as before, so a re-post / forward under a new key
    is still caught and the original entry is never touched.
    The MIHAO corruption path is NOT re-opened: different-key CA
    matches still skip entirely and never reach the entry-update
    branch; only the SAME key can update its own entry, under the
    existing >8% + live-src guards.

REQUIRES: DOUBLETRACK_FIX2_NOV25 must already be live in
dropped_call.py (it is, since Nov 25). If it is missing, this patch
refuses and writes nothing. Idempotent. Backs up dropped_call.py to
dropped_call.py.bak_DROPBOT_IMPORT_FAST_NOV27. Anchors are checked
BEFORE anything is written, so a mismatch leaves the file untouched.

Repo: wizu (bot code file). Run on /opt/bot, then restart bot.service.
Verify after restart: journalctl -u bot.service | grep -a "import" --
the "CA duplicate" lines should appear only for genuinely NEW
duplicates, and the monbot/dipbot "skipped: maximum number of
running instances" warnings should stop.
"""
import os
import sys

MARKER = "DROPBOT_IMPORT_FAST_NOV27"
NEEDS = "DOUBLETRACK_FIX2_NOV25"

OLD1 = 'DROPBOT_CALLS_FILE = "/opt/dropbot/data/dropbot_calls.json"\n'

NEW1 = ('DROPBOT_CALLS_FILE = "/opt/dropbot/data/dropbot_calls.json"\n'
        "# DROPBOT_IMPORT_FAST_NOV27: keys already known as CA duplicates\n"
        "# of another tracked call. In-memory only; a restart clears it\n"
        "# and one full scan repopulates it.\n"
        "_DROPBOT_IMPORT_DUP = set()\n")

OLD2 = '    for call_key, c in incoming.items():\n        try:\n            # DOUBLETRACK_FIX2_NOV25: corrected CA guard. Replaces\n            # DOUBLETRACK_NOV25, which routed a different-key CA\n            # match into the entry-update branch below. That branch\n            # overwrites the existing entry upward when the incoming\n            # entry is >8% higher and the old entry_src is live. A\n            # re-post / forwarded X alert carries the CURRENT price\n            # as its entry, so it overwrote the original call entry\n            # (MIHAO 9513: 11K -> 535.8K) and the record display\n            # then showed entry x 60x = 32.15M. The original entry\n            # is the truth. A CA match under a DIFFERENT key is a\n            # re-post or forward, never an entry correction: SKIP it\n            # entirely and log it. Only a SAME-KEY import (same\n            # post, genuine entry revision from the dropbot confirm\n            # task) may run the entry-update branch, under its\n            # existing guards. Fail-safe: any error here falls back\n            # to exact-key behaviour, so a real new call is never\n            # blocked.\n            _dt_skip = False\n            try:\n                _dt_ca = str(c.get("ca", "") or "").lower()\n                _dt_ch = c.get("channel", "")\n                if _dt_ca and _dt_ch:\n                    for _dt_k, _dt_o in list(tracked_calls.items()):\n                        try:\n                            if (_dt_o.get("channel") == _dt_ch\n                                    and (str(_dt_o.get("ca", "")).lower() == _dt_ca\n                                         or _dt_k.lower() == f"{_dt_ch}_{_dt_ca}".lower())):\n                                if _dt_k != call_key:\n                                    logger.info(f"dropbot_import: CA duplicate, same call as {_dt_k} (incoming key {call_key}, incoming msg {c.get(\'msg_id\', \'?\')} vs existing msg {_dt_o.get(\'msg_id\', \'?\')}) - skipping, original entry kept")\n                                    _dt_skip = True\n                                break\n                        except Exception:\n                            continue\n            except Exception:\n                _dt_skip = False\n            if _dt_skip:\n                continue\n'

NEW2 = '    for call_key, c in incoming.items():\n        try:\n            # DROPBOT_IMPORT_FAST_NOV27: skip work already done. The CA\n            # scan below is O(len(tracked_calls)) per incoming key. It\n            # ran every 10s for every key, including thousands of\n            # already-imported calls, so each import tick did millions\n            # of iterations and blocked the event loop. That is why\n            # monbot_import_job / dipbot_import_job kept logging\n            # "maximum number of running instances reached (1)" and X\n            # / dip alerts arrived seconds late. Imported keys need no\n            # scan: the same-key entry-update branch below is a cheap\n            # O(1) dict lookup. Known duplicates skip entirely. The\n            # set is in-memory only: a restart clears it and one full\n            # scan repopulates it, so a duplicate whose original was\n            # deleted can still import after a restart.\n            if call_key in _DROPBOT_IMPORT_DUP:\n                continue\n            _dt_skip = False\n            if call_key not in tracked_calls:\n                try:\n                    _dt_ca = str(c.get("ca", "") or "").lower()\n                    _dt_ch = c.get("channel", "")\n                    if _dt_ca and _dt_ch:\n                        for _dt_k, _dt_o in list(tracked_calls.items()):\n                            try:\n                                if (_dt_o.get("channel") == _dt_ch\n                                        and (str(_dt_o.get("ca", "")).lower() == _dt_ca\n                                             or _dt_k.lower() == f"{_dt_ch}_{_dt_ca}".lower())):\n                                    if _dt_k != call_key:\n                                        logger.info(f"dropbot_import: CA duplicate, same call as {_dt_k} (incoming key {call_key}, incoming msg {c.get(\'msg_id\', \'?\')} vs existing msg {_dt_o.get(\'msg_id\', \'?\')}) - skipping, original entry kept")\n                                        _dt_skip = True\n                                    break\n                            except Exception:\n                                continue\n                except Exception:\n                    _dt_skip = False\n            if _dt_skip:\n                _DROPBOT_IMPORT_DUP.add(call_key)\n                continue\n'

def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    path = os.path.join(base, "dropped_call.py")
    if not os.path.exists(path):
        print("FAIL: dropped_call.py not found in %s" % base)
        return 1
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print("OK: already has DROPBOT_IMPORT_FAST_NOV27, skipping.")
        return 0
    if NEEDS not in text:
        print("FAIL: DOUBLETRACK_FIX2_NOV25 not found in dropped_call.py.")
        print("That fix must be live first. Nothing was changed.")
        return 1
    if text.count(OLD1) != 1:
        print("FAIL: E1 anchor found %dx (need exactly 1). Nothing changed." % text.count(OLD1))
        return 1
    if text.count(OLD2) != 1:
        print("FAIL: E2 anchor found %dx (need exactly 1). Nothing changed." % text.count(OLD2))
        return 1
    bak = path + ".bak_" + MARKER
    if not os.path.exists(bak):
        with open(path, "rb") as f:
            data = f.read()
        with open(bak, "wb") as f:
            f.write(data)
    text = text.replace(OLD1, NEW1, 1)
    text = text.replace(OLD2, NEW2, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("E1 OK (duplicate-key set added)")
    print("E2 OK (CA scan only for keys not already imported)")
    print("DONE. Backup: %s" % bak)
    print("Next: systemctl restart bot.service")
    print("Verify: journalctl -u bot.service | grep -a import")
    return 0


if __name__ == "__main__":
    sys.exit(main())
