#!/usr/bin/env python3
"""Disable Most Shared auto-pin + auto-unpin - MOSTSHARED_NOPIN_NOV18.

Problem (Nov 18): @WizardScan ke Champions (134) aur Leaderboard (136)
posts bar bar unpin ho rahe hain. Admin log me "Wizard Scan Bot unpinned
message" 2:59 AM par - Most Shared post roz 2 AM par khud ko pin karta hai
aur 60 minute baad auto-unpin karta hai (most_shared_unpin_job, har 60s).
Yehi unpin Champions/Leaderboard ki pins ko hata raha hai.

Fix: Most Shared post ab pin nahi karega aur unpin job band ho jayega.
Post roz 2 AM par aati rahegi, bas pins ko haath nahi lagayegi. Stale
"pinned" entry bhi data/most_shared_state.json se hata di jayegi (bot
stopped hone par safe hai).

Patches /opt/bot/most_shared.py only. Idempotent, fail-safe, .bak backup.
Bot ko pehle rokna zaroori hai (deploy block me hai).

Usage: python3 apply_mostshared_nopin_nov18.py [/opt/bot]
"""
import json
import os
import sys

MARKER = "MOSTSHARED_NOPIN_NOV18"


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
    bak = path + ".bak_mostshared_nopin_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(open(path, encoding="utf-8").read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"OK {path} (backup: {os.path.basename(bak)})")
    return True


E1_OLD = """                pinned = await _ms_pin(bot, mid)
                return True, (f"Posted (msg {mid}, {len(toks)} tokens, video={'yes' if video_path else 'no'}, "
                              f"emoji={_MS_EDIT['v']}, pinned={'yes, unpins in ' + str(MS_PIN_MINUTES) + ' min' if pinned else 'NO - check bot pin rights'}).")"""

E1_NEW = """                # NO PIN (MOSTSHARED_NOPIN_NOV18): Most Shared post ab pin nahi
                # karega - auto-pin/unpin Champions/Leaderboard ki pins hata
                # raha tha. Post roz aati rahegi, pins ko haath nahi lagayegi.
                pinned = False
                return True, (f"Posted (msg {mid}, {len(toks)} tokens, video={'yes' if video_path else 'no'}, "
                              f"emoji={_MS_EDIT['v']}, pinned=no (pin disabled Nov 18)).")"""

E2_OLD = """    app.job_queue.run_repeating(most_shared_unpin_job, interval=60, first=60)   # unpin after MOST_SHARED_PIN_MINUTES"""

E2_NEW = """    # NO UNPIN JOB (MOSTSHARED_NOPIN_NOV18): auto-unpin band - yehi
    # Champions/Leaderboard ki pins hata raha tha. Job register nahi hogi.
    # app.job_queue.run_repeating(most_shared_unpin_job, interval=60, first=60)"""


def clear_stale_pinned(botdir):
    """data/most_shared_state.json se stale 'pinned' entry hatao (bot stopped hai)."""
    p = os.path.join(botdir, "data", "most_shared_state.json")
    if not os.path.isfile(p):
        print(f"state file nahi mili (theek hai): {p}")
        return True
    try:
        with open(p, encoding="utf-8") as f:
            st = json.load(f)
    except Exception as e:
        print(f"state file parh nahi saki, chhor di: {e}")
        return True
    if "pinned" not in st:
        print("state me koi stale 'pinned' entry nahi - kuch nahi karna")
        return True
    st.pop("pinned", None)
    bak = p + ".bak_mostshared_nopin_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        json.dump(st, f)
    tmp = p + ".tmp_nopin"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(tmp, p)
    print(f"OK stale 'pinned' entry hata di: {p} (backup: {os.path.basename(bak)})")
    return True


def main():
    botdir = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    ms = os.path.join(botdir, "most_shared.py")
    if not os.path.isfile(ms):
        print(f"most_shared.py nahi mili: {botdir}")
        return 1
    edits = [(E1_OLD, E1_NEW), (E2_OLD, E2_NEW)]
    if not patch(ms, edits, MARKER):
        return 1
    clear_stale_pinned(botdir)
    print("OK: Most Shared auto-pin + auto-unpin band ho gaya (most_shared.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
