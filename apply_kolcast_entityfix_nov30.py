#!/usr/bin/env python3
"""KOLCAST_ENTITYFIX_NOV30 - KOL Broadcast "Entity text_invalid" fix.

BUG (user, Nov 30 ~09:02 PKT): the 1-channel test reached "KOL Broadcast
Done" but Sent: 0, Failed: 1. Log: "KOL broadcast send failed for
2131647292: Entity text_invalid".

ROOT CAUSE: _kolbroadcast_execute retries plain text ONLY when the
BadRequest message contains "parse" or "entities". Telegram's
"Entity text_invalid" contains NEITHER ("entity" is singular), so the
plain retry never ran and the send counted as Failed - even though a
plain-text send would have worked. The entity offsets can go bad after
{Username}/{Channel} replacement (Telegram counts offsets in UTF-16,
the draft entities come from the client's parse), so the fallback must
trigger on ANY BadRequest, not just the two substrings.

FIX: retry plain on ANY BadRequest in _kolbroadcast_execute (and in the
shared _broadcast_execute, same pattern). Plain strips HTML and drops
entities, so it sends even when the entities are invalid. If plain also
fails, it still counts as Failed (correct).

Usage: python3 apply_kolcast_entityfix_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker KOLCAST_ENTITYFIX_NOV30).
Backup: runtime.py.bak_KOLCAST_ENTITYFIX_NOV30
"""
import sys, os, shutil

MARKER = "KOLCAST_ENTITYFIX_NOV30"

OLD_KOL = '''            except BadRequest as e_bad:
                err_str = str(e_bad).lower()
                if "parse" in err_str or "entities" in err_str:
                    sent = await _broadcast_send_one(context, shown, tid, plain=True)
                else:
                    raise'''

NEW_KOL = '''            except BadRequest as e_bad:
                # KOLCAST_ENTITYFIX_NOV30: "Entity text_invalid" contains
                # neither "parse" nor "entities", so the old check never
                # retried plain and the send counted as Failed. Retry plain
                # on ANY BadRequest - plain text almost always sends.
                logger.warning(f"KOL broadcast BadRequest for {tid}: {e_bad} - retrying plain")
                sent = await _broadcast_send_one(context, shown, tid, plain=True)'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "runtime.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    n = s.count(OLD_KOL)
    if n < 1:
        print("SOME FAILED (kol execute BadRequest anchor): expected >=1x, found %dx - kuch nahi likha" % n)
        return 1
    # Replace every occurrence (KOL execute + shared broadcast execute share it).
    s = s.replace(OLD_KOL, NEW_KOL)
    assert MARKER in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: BadRequest now retries plain (%d place(s)) - Entity text_invalid will send as plain text" % (p, n))
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
