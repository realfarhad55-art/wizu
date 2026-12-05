#!/usr/bin/env python3
"""Apply DUP_GUARD_NOV18 to x_alert.py — in-memory dedup for X alerts.

Fixes the duplicate X alert bug ($DCTY 90X/70X/100X all posted twice on
2026-11-18; $:3 2x posted twice 2026-11-18; $:3 50X posted twice via
/fixoldcall 2026-11-18).

Root cause: send_alert is the ONE choke point every send path funnels
through (RT queue worker, backfill job, pending_media_job, _run_oldcall,
_run_rhfix). The backfill job (ath_backfill_job) bypasses
rt_enqueue_milestone, so the _RT_INFLIGHT check never sees it. When a
token pumps fast, the monitor and the backfill can both compute the same
milestone as "new" before either seals it, and both post it.

Fix: claim (call_key, x_val) the moment a send STARTS in send_alert,
remember successful sends for DUP_GUARD_TTL_SECONDS, skip the second
send of the same milestone. A FAILED or HELD send releases the claim
immediately, so retries are never blocked. Returns True on a duplicate
skip so every caller treats it as posted (no retry, no unseal,
pending_media clears the held entry).

Usage: python3 apply_dup_guard_nov18.py [path/to/x_alert.py]
Default path: /opt/bot/x_alert.py (live file on VPS).
Idempotent: if marker DUP_GUARD_NOV18 already present, exits 0.
Fail-safe: if any anchor is missing, prints ANCHOR MISSING and exits 1
without writing anything.
"""
import sys

MARKER = "DUP_GUARD_NOV18"
DEFAULT_PATH = "/opt/bot/x_alert.py"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        print("already applied (marker %s present)" % MARKER)
        return 0

    # ---- Edit 1: guard definitions before send_alert -------------------
    a1 = (
        "async def send_alert(bot, channel, msg_id, x_val, chain, entry_fmt, current_fmt, ca, symbol,\n"
        "                     force=False, record_only=False):\n"
    )
    n1 = (
        "# DUP GUARD (2026-11-18, DUP_GUARD_NOV18): in-memory dedup for X alerts.\n"
        "# send_alert is the ONE choke point every send path funnels through\n"
        "# (RT queue worker, backfill job, pending_media_job, _run_oldcall,\n"
        "# _run_rhfix). The backfill job bypasses rt_enqueue_milestone, so the\n"
        "# _RT_INFLIGHT check never sees it. When a token pumps fast, the\n"
        "# monitor and the backfill can both compute the same milestone as \"new\"\n"
        "# before either seals it, and both post it ($DCTY 90X/70X/100X all\n"
        "# posted twice on 2026-11-18). This guard claims (call_key, x_val) the\n"
        "# moment a send STARTS and remembers successful sends for\n"
        "# DUP_GUARD_TTL_SECONDS, so the second send of the same milestone is\n"
        "# skipped. A FAILED or HELD send releases the claim immediately, so\n"
        "# retries (worker requeue, pending_media_job, monitor re-detect after\n"
        "# unseal) are never blocked. Returns True on a duplicate skip so every\n"
        "# caller treats it as posted (no retry, no unseal, pending_media clears\n"
        "# the held entry).\n"
        "_DUP_GUARD = {}\n"
        "DUP_GUARD_TTL_SECONDS = float(os.environ.get(\"DUP_GUARD_TTL_SECONDS\", \"300\") or 300)\n"
        "\n"
        "\n"
        "def _dup_guard_claim(call_key, x_val):\n"
        "    \"\"\"Claim (call_key, x_val) for a send. Returns True if this is a\n"
        "    duplicate (already claimed/sent within TTL) and the caller must skip.\n"
        "    Returns False if OK to proceed (and claims it). No await inside,\n"
        "    so check + claim is atomic on the event loop.\"\"\"\n"
        "    if not call_key:\n"
        "        return False\n"
        "    key = (call_key, x_val)\n"
        "    now = time.time()\n"
        "    for _k in [k for k, v in _DUP_GUARD.items() if now - v > DUP_GUARD_TTL_SECONDS]:\n"
        "        _DUP_GUARD.pop(_k, None)\n"
        "    last = _DUP_GUARD.get(key)\n"
        "    if last is not None and (now - last) < DUP_GUARD_TTL_SECONDS:\n"
        "        return True\n"
        "    _DUP_GUARD[key] = now\n"
        "    return False\n"
        "\n"
        "\n"
        "def _dup_guard_release(call_key, x_val):\n"
        "    \"\"\"Release a claim (send failed / held) so a retry can proceed.\"\"\"\n"
        "    if not call_key:\n"
        "        return\n"
        "    _DUP_GUARD.pop((call_key, x_val), None)\n"
        "\n"
        "\n"
    )
    if a1 not in src:
        print("ANCHOR MISSING: send_alert definition")
        return 1
    src = src.replace(a1, n1 + a1, 1)

    # ---- Edit 2: guard claim in send_alert, before first send ---------
    # Anchor is the champion-video if, the first send attempt in send_alert.
    # It sits right after call_key is computed and after the record_only
    # early-return, so record_only calls never touch the guard.
    a2 = '    if badge and badge.get("type") == "champions":\n'
    if src.count(a2) != 1:
        print("ANCHOR MISSING: champion-video if (count=%d)" % src.count(a2))
        return 1
    n2 = (
        "    # DUP GUARD (2026-11-18, DUP_GUARD_NOV18): skip if this exact\n"
        "    # (call, X) was already sent within the TTL. Covers every send\n"
        "    # path because they all funnel through send_alert.\n"
        "    if _dup_guard_claim(call_key, x_val):\n"
        "        logger.info(\n"
        "            f\"🔁 Duplicate X alert skipped (already sent): {x_val}X {call_key}\")\n"
        "        return True\n"
    )
    src = src.replace(a2, n2 + a2, 1)

    # ---- Edit 3: release on HOLD return (parked in pending_media) ------
    a3 = (
        "        logger.info(\n"
        "            f\"Alert {x_val}x HELD, parked in pending_media_alerts \"\n"
        "            f\"(reason: {media_fail_reason or 'no media/userbot/emoji'}). \"\n"
        "            f\"pending_media_job will retry every 15s.\")\n"
        "        return False\n"
    )
    if a3 not in src:
        print("ANCHOR MISSING: HOLD return")
        return 1
    n3 = (
        "        logger.info(\n"
        "            f\"Alert {x_val}x HELD, parked in pending_media_alerts \"\n"
        "            f\"(reason: {media_fail_reason or 'no media/userbot/emoji'}). \"\n"
        "            f\"pending_media_job will retry every 15s.\")\n"
        "        _dup_guard_release(call_key, x_val)\n"
        "        return False\n"
    )
    src = src.replace(a3, n3, 1)

    # ---- Edit 4: release on not-posted return (all sends failed) -------
    a4 = (
        "    # The caller persists the milestone only after a confirmed Telegram send.\n"
        "    # This makes transient Telegram/userbot failures retry on the next tick.\n"
        "    if not posted:\n"
        "        return False\n"
    )
    if a4 not in src:
        print("ANCHOR MISSING: not-posted return")
        return 1
    n4 = (
        "    # The caller persists the milestone only after a confirmed Telegram send.\n"
        "    # This makes transient Telegram/userbot failures retry on the next tick.\n"
        "    if not posted:\n"
        "        _dup_guard_release(call_key, x_val)\n"
        "        return False\n"
    )
    src = src.replace(a4, n4, 1)

    # ---- Write with backup ----------------------------------------------
    bak = path + ".bak_dup_guard_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(open(path, "r", encoding="utf-8").read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print("OK - applied %s, backup %s" % (MARKER, bak))
    return 0


if __name__ == "__main__":
    sys.exit(main())
