#!/usr/bin/env python3
"""Per-call in-order sequencing for champion X alerts, with a safe timeout.

USER REPORT (2026-11-14): a LOWER X alert still posted AFTER a HIGHER X
alert for the same call today. He now wants: a higher X alert must WAIT
until the lower X alert's video is generated AND posted -- BUT if the video
fails or never generates, the waiting alert must NOT be stuck forever; it
must proceed after a timeout. Per-call only (different tokens post
independently). NOTE: this reverses his Nov 12 rejection of holding 70x
for 40x/50x/60x -- he now explicitly wants sequencing WITH a timeout
safety, so the cap below is the compromise: at most ~1 min late.

ROOT CAUSES (verified in x_alert.py):
1. ORDER-WAIT CAP TOO SHORT. _rt_worker_loop already waits for a lower
   milestone of the same call (_rt_lower_inflight) before sending, but the
   cap was RT_ORDER_WAIT_SECONDS = 30s. A champion video render + upload
   takes ~16s warm, ~37-52s cold, and a fresh userbot media upload can
   add up to 30s -- so the 30s wait expired while the lower video was
   still rendering, and the higher X posted first.
2. BACKFILL BYPASS. ath_backfill_job calls send_alert DIRECTLY (bypasses
   the RT queue and _RT_INFLIGHT), so an RT-queued higher milestone could
   not see the lower backfill send in flight and posted first.

FIX (this script, x_alert.py only):
- Raise the order-wait cap default 30s -> 60s (env RT_ORDER_WAIT_SECONDS
  still overrides). 60s covers warm (~16s) + most cold renders; a higher
  alert still proceeds after the cap so nothing waits forever.
- Log a warning when the wait expires, so a timeout overtake is visible
  in the journal instead of silent.
- Tag backfill sends in _RT_INFLIGHT (added before send_alert, dropped
  in a finally after it finishes, success or fail) so RT-queued higher
  milestones wait for them too. A failed lower video drops its tag, so
  the higher proceeds immediately instead of waiting out the cap.

WHAT IT DOES NOT DO:
- Parked media alerts (pending_media_alerts, no /setmedia media) are NOT
  waited on: a lower milestone that cannot post without media is "given
  up for now", so the higher correctly proceeds and the lower posts later
  when media is set. Waiting for parked levels would block alerts forever.
- Non-video (normal media) alerts use the same wait loop, unchanged.
- Different calls/tokens never wait for each other (keyed by call_key).

TRADE-OFF (by design): a cold/no-base lower video that takes >60s to
render+upload can still be overtaken by the higher alert. That is the
price of the ~1 min bound -- the alternative (waiting indefinitely) is
exactly what the user said must not happen.

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present.
Fail-safe: anchor mismatch -> exit 1, nothing written.
"""
import py_compile
import shutil
import sys

MARKER = "ORDER_SEQ_FIX_NOV14"
CANDIDATES = ["/opt/bot/x_alert.py", "x_alert.py", "./x_alert.py"]

ANCHOR1 = 'RT_ORDER_WAIT_SECONDS = float(os.environ.get("RT_ORDER_WAIT_SECONDS", "30") or 25)'

REPLACEMENT1 = '''# ORDER-SEQ FIX (2026-11-14, ORDER_SEQ_FIX_NOV14): the order wait must cover
# a full champion video render + upload. Warm video is ~16s, cold ~37-52s,
# and a fresh userbot media upload can add up to 30s, so the old 30s cap
# expired while the lower video was still rendering -> the higher X posted
# first. 60s covers warm + most cold renders; a higher alert still proceeds
# after the cap (see the log in _rt_worker_loop) so a stuck/failed video can
# never wedge the queue. Env-overridable: RT_ORDER_WAIT_SECONDS=45 to
# tighten, =90 to loosen.
RT_ORDER_WAIT_SECONDS = float(os.environ.get("RT_ORDER_WAIT_SECONDS", "60") or 60)'''

ANCHOR2 = """                    _ow = 0.0
                    while _rt_lower_inflight(call_key, ms) and _ow < RT_ORDER_WAIT_SECONDS:
                        await asyncio.sleep(0.25)
                        _ow += 0.25
                    await _rt_global_pace(RT_MILESTONE_GLOBAL_GAP)"""

REPLACEMENT2 = """                    _ow = 0.0
                    while _rt_lower_inflight(call_key, ms) and _ow < RT_ORDER_WAIT_SECONDS:
                        await asyncio.sleep(0.25)
                        _ow += 0.25
                    if _ow >= RT_ORDER_WAIT_SECONDS and _rt_lower_inflight(call_key, ms):
                        # ORDER-SEQ FIX (2026-11-14, ORDER_SEQ_FIX_NOV14): the
                        # wait expired while a lower milestone of this call is
                        # still in flight (slow/failed video). Post anyway so
                        # the alert is not stuck -- this overtake is by design,
                        # and the log makes it visible in the journal.
                        logger.warning(
                            f"⏳ Order wait expired ({RT_ORDER_WAIT_SECONDS:.0f}s) — "
                            f"posting {ms}X {call_key} while a lower milestone "
                            f"is still in flight; proceeding so the alert is "
                            f"not stuck.")
                    await _rt_global_pace(RT_MILESTONE_GLOBAL_GAP)"""

ANCHOR3A = """                        for top_ms in new_ms:
                            ms_fmt = fmt_mc(entry_mc * top_ms) if entry_mc > 0 else ms_fmt_top
                            try:"""

REPLACEMENT3A = """                        for top_ms in new_ms:
                            ms_fmt = fmt_mc(entry_mc * top_ms) if entry_mc > 0 else ms_fmt_top
                            # ORDER-SEQ FIX (2026-11-14, ORDER_SEQ_FIX_NOV14):
                            # backfill sends DIRECTLY (bypasses the RT queue),
                            # so its in-flight milestone was invisible to
                            # _rt_lower_inflight and an RT-queued higher X
                            # could post first. Tag it so higher milestones
                            # of this call wait for it (up to the cap).
                            _bf_tag = f"{call_key}|{top_ms}"
                            _RT_INFLIGHT.add(_bf_tag)
                            try:"""

ANCHOR3B = """                            except Exception as e_al:
                                sent_milestones[call_key].discard(top_ms)
                                _save_milestones()
                                logger.error(f"backfill alert failed: {e_al}")
                            await asyncio.sleep(1.2)"""

REPLACEMENT3B = """                            except Exception as e_al:
                                sent_milestones[call_key].discard(top_ms)
                                _save_milestones()
                                logger.error(f"backfill alert failed: {e_al}")
                            finally:
                                # ORDER-SEQ FIX (2026-11-14, ORDER_SEQ_FIX_NOV14):
                                # drop the in-flight tag so a higher milestone
                                # of this call proceeds (success or failure --
                                # a failed lower video must not block the higher).
                                _RT_INFLIGHT.discard(_bf_tag)
                            await asyncio.sleep(1.2)"""


def find_target():
    for p in CANDIDATES:
        if p and __import__("os").path.isfile(p):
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

    for name, anchor in (("ANCHOR1", ANCHOR1), ("ANCHOR2", ANCHOR2),
                         ("ANCHOR3A", ANCHOR3A), ("ANCHOR3B", ANCHOR3B)):
        count = src.count(anchor)
        if count != 1:
            print(f"[fail] {name} found {count}x (expected exactly 1x) in {target}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backup = target + ".bak_orderseq"
    shutil.copy2(target, backup)
    print(f"[ok] backup: {backup}")

    src = src.replace(ANCHOR1, REPLACEMENT1, 1)
    src = src.replace(ANCHOR2, REPLACEMENT2, 1)
    src = src.replace(ANCHOR3A, REPLACEMENT3A, 1)
    src = src.replace(ANCHOR3B, REPLACEMENT3B, 1)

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
    print("       Changes: order-wait cap 30s -> 60s (+ expiry log), backfill")
    print("       sends now tagged in _RT_INFLIGHT so higher X waits for them.")
    print("       Next: systemctl restart bot (bot must be restarted for the fix to load).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
