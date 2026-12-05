#!/usr/bin/env python3
"""Seal fix for /fixoldcall duplicate alert - FIXOLDCALL_SEAL_NOV18.

Bug (Nov 18, $:3 50X): /fixoldcall ne 50X alert post ki (117227, ATH 1.91M),
phir monitoring job ne wohi 50X dobara post kar di (117228, live 1.43M).
Root cause: _run_oldcall top milestone ko sent_milestones me sirf send ke
BAAD add karta tha. Send ke dauraan (video render, seconds) monitoring tick
(1s) peak 50.7 dekhta aur 50 ko sent me nahi pata - dobara queue kar deta.
send_alert khud seal nahi karta - caller ko seal karna hota hai (monitoring
job aur backfill job dono seal-before-send karte hain).

Fix: saare naye milestones (top samet) fetch/send se PEHLE seal karo.
Send fail ho to top ko unseal karo taake monitoring dobara detect karke
retry kare (backfill pattern).

Requires: /fixoldcall patch (FIXOLDCALL_NOV18) pehle se laga ho.
Patches /opt/bot/runtime.py only. Idempotent, fail-safe, .bak backup.

Usage: python3 apply_fixoldcall_seal_nov18.py [/opt/bot]
"""
import sys, os

MARKER = "FIXOLDCALL_SEAL_NOV18"


def patch(path, edits, marker_check):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker_check in src:
        print(f"SKIP {path}: {MARKER} pehle se hai")
        return True
    for old, new in edits:
        if old not in src:
            print(f"ANCHOR NAHI MILA, ruk gaya: {old[:120]!r}")
            return False
        src = src.replace(old, new, 1)
    bak = path + ".bak_fixoldcall_seal_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(open(path, encoding="utf-8").read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"OK {path} (backup: {os.path.basename(bak)})")
    return True


E1_OLD = """    # 1) Galat record wapas lo: points + milestones + peak + ranking snapshots
    revoked = await _rhfix_revoke_points(channel, call_key)"""

E1_NEW = """    # 1) Galat record wapas lo: points + milestones + peak + ranking snapshots
    #    NAYE milestones foran seal karo (DUPLICATE FIX, FIXOLDCALL_SEAL_NOV18):
    #    monitoring har 1s tick karta hai - seal fetch/send se pehle hona
    #    chahiye, warna wohi milestone dobara queue ho kar duplicate alert
    #    post ho jata hai (50X @ $:3, Nov 18).
    new_ms = milestones_for_ratio(ratio)
    missing = [m for m in new_ms if m not in old_ms]
    top = max(missing) if missing else None
    revoked = await _rhfix_revoke_points(channel, call_key)"""

# NOTE: E2 anchor MUST include the _run_oldcall step-2 header - the
# snapshot-cleanup block alone also exists in _run_rhfix (same code), and
# replace() takes the first match. The "Naya record: asli entry MC +
# ORIGINAL post" header is unique to _run_oldcall.
E2_OLD = """    save_config(cfg)

    # 2) Naya record: asli entry MC + ORIGINAL post (baad wali post hata di)"""

E2_NEW = """    save_config(cfg)
    for ms in new_ms:
        sent_milestones[call_key].add(ms)
    _save_milestones()

    # 2) Naya record: asli entry MC + ORIGINAL post (baad wali post hata di)"""

E3_OLD = """    # 3) Milestones: neeche wale silent + points, sirf LAST (highest) alert post karo
    new_ms = milestones_for_ratio(ratio)
    missing = [m for m in new_ms if m not in old_ms]
    top = max(missing) if missing else None
    for ms in sorted(new_ms):
        if ms == top:
            continue
        sent_milestones[call_key].add(ms)
        try:
            await award_points_for_milestone(channel, call_key, ms)
        except Exception as e_p:
            logger.error(f"oldcall points: {e_p}")
    _save_milestones(); _save_tracked()"""

E3_NEW = """    # 3) Milestones: neeche wale silent + points, sirf LAST (highest) alert post karo
    #    (top pehle se sealed hai - step 1 me - taake monitoring dobara queue na kare)
    for ms in sorted(new_ms):
        if ms == top:
            continue
        try:
            await award_points_for_milestone(channel, call_key, ms)
        except Exception as e_p:
            logger.error(f"oldcall points: {e_p}")
    _save_milestones(); _save_tracked()"""

E4_OLD = """            if res:
                sent_milestones[call_key].add(top)
                try:
                    await award_points_for_milestone(channel, call_key, top)
                except Exception:
                    pass
                posted_note = (f"{top}X alert posted" if res != "silent"
                               else f"{top}X recorded only (media nahi set / champion rule)")
            else:
                posted_note = f"{top}X alert send nahi hua (send fail) - /fixx se dobara post kar sakte ho"
        except Exception as e_a:
            logger.error(f"oldcall alert: {e_a}")
            posted_note = f"{top}X alert send nahi hua ({type(e_a).__name__})"
        _save_milestones(); _save_tracked()"""

E4_NEW = """            if res:
                try:
                    await award_points_for_milestone(channel, call_key, top)
                except Exception:
                    pass
                posted_note = (f"{top}X alert posted" if res != "silent"
                               else f"{top}X recorded only (media nahi set / champion rule)")
            else:
                # Send fail: unseal taake monitoring dobara detect karke retry kare
                sent_milestones[call_key].discard(top)
                _save_milestones()
                posted_note = f"{top}X alert send nahi hua (send fail) - /fixx se dobara post kar sakte ho"
        except Exception as e_a:
            sent_milestones[call_key].discard(top)
            _save_milestones()
            logger.error(f"oldcall alert: {e_a}")
            posted_note = f"{top}X alert send nahi hua ({type(e_a).__name__})"
        _save_milestones(); _save_tracked()"""


def main():
    botdir = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    rt = os.path.join(botdir, "runtime.py")
    if not os.path.isfile(rt):
        print(f"runtime.py nahi mili: {botdir}")
        return 1
    with open(rt, encoding="utf-8") as f:
        if "_run_oldcall" not in f.read():
            print("Pehle /fixoldcall patch (FIXOLDCALL_NOV18) lagao - _run_oldcall nahi mila.")
            return 1
    edits = [(E1_OLD, E1_NEW), (E2_OLD, E2_NEW), (E3_OLD, E3_NEW), (E4_OLD, E4_NEW)]
    if not patch(rt, edits, MARKER):
        return 1
    print("OK: /fixoldcall seal fix lag gaya (runtime.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
