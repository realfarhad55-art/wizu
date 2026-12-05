#!/usr/bin/env python3
"""Fix duplicate X alerts caused by ath_backfill_job racing monitoring_job.

ROOT CAUSE (2026-11-14):
- monitoring_job seals a milestone BEFORE sending (sent_milestones.add, then
  RT queue). Backfill (ath_backfill_job) sealed only AFTER a successful
  send_alert, and it calls send_alert DIRECTLY (bypasses the RT queue, so
  the _RT_INFLIGHT dedup never sees it).
- While the backfill was mid-send (1-2s for a userbot media post), the
  monitor could detect the same milestone (not yet sealed) and send it
  again via the RT queue -> the same X posted twice, 1-12s apart.
  Seen 2026-11-13 evening: 4x, 5x, 6x, 8x, 15x, 28x, 35x all doubled.

FIX:
- Seal ALL newly-detected milestones BEFORE sending any of them (same
  "seal immediately" rule as the monitor), so the monitor skips them.
- If a send fails (posted falsy or exception), UNSEAL that level so it
  can be retried (same pattern as the RT worker unseal fix).

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present.
Fail-safe: anchor mismatch -> exit 1, nothing written.
"""
import os
import py_compile
import shutil
import sys

MARKER = "BACKFILL_DUP_FIX_NOV14"
CANDIDATES = ["/opt/bot/x_alert.py", "x_alert.py", "./x_alert.py"]

ANCHOR1 = """                if new_ms:
                    new_ms.sort()
                    # Announce EVERY newly-reached X, not just the highest one."""

REPLACEMENT1 = """                if new_ms:
                    new_ms.sort()
                    # DUP FIX (2026-11-14, BACKFILL_DUP_FIX_NOV14): seal ALL new
                    # milestones BEFORE sending any of them. Monitor seals
                    # before enqueue, but backfill used to seal only AFTER a
                    # successful send, so the monitor could fire the same
                    # milestone while the backfill was mid-send -> duplicate
                    # alert. Sealing here closes that window. A failed send
                    # unseals that level below so it can be retried.
                    for _ms in new_ms:
                        sent_milestones[call_key].add(_ms)
                    _save_milestones()
                    # Announce EVERY newly-reached X, not just the highest one."""

ANCHOR2 = """                                if posted:
                                    sent_milestones[call_key].add(top_ms)
                                    any_posted = True
                                    logger.info(f"🚀 (backfill) {call.get('symbol','?')} "
                                                f"@{call['channel']} {top_ms}X!")
                                else:
                                    logger.warning(f"Backfill alert not posted; will retry: {top_ms}X {call_key}")
                            except Exception as e_al:
                                logger.error(f"backfill alert failed: {e_al}")"""

REPLACEMENT2 = """                                if posted:
                                    any_posted = True
                                    logger.info(f"🚀 (backfill) {call.get('symbol','?')} "
                                                f"@{call['channel']} {top_ms}X!")
                                else:
                                    # Send failed: unseal so it can be retried.
                                    sent_milestones[call_key].discard(top_ms)
                                    _save_milestones()
                                    logger.warning(f"Backfill alert not posted; will retry: {top_ms}X {call_key}")
                            except Exception as e_al:
                                sent_milestones[call_key].discard(top_ms)
                                _save_milestones()
                                logger.error(f"backfill alert failed: {e_al}")"""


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

    for name, anchor in (("ANCHOR1", ANCHOR1), ("ANCHOR2", ANCHOR2)):
        count = src.count(anchor)
        if count != 1:
            print(f"[fail] {name} found {count}x (expected exactly 1x) in {target}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backup = target + ".bak_backfilldup"
    shutil.copy2(target, backup)
    print(f"[ok] backup: {backup}")

    src = src.replace(ANCHOR1, REPLACEMENT1, 1)
    src = src.replace(ANCHOR2, REPLACEMENT2, 1)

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
    print("       Next: systemctl restart bot (bot must be restarted for the fix to load).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
