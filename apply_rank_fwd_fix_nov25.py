#!/usr/bin/env python3
"""
apply_rank_fwd_fix_nov25.py - Forward Watch removal + forwarded-message guard.

User orders (Nov 25 ~12:43 PKT):
  Issue 2 - REMOVE Forward Watch (the feature that tells the owner which
    KOL is not forwarding/supporting). Whole feature goes: bot.py _PIECES
    entry + runtime.py registration. The Warn/Ignore callbacks live only
    in forward_watch.py, so nothing else references them. No OwnerHelp
    entries for Forward Watch exist. After this patch the bot starts and
    posts X alerts normally. forward_watch.py itself becomes dead code on
    disk (he can delete /opt/bot/forward_watch.py, but the patch works
    even if the file stays).
  Issue 3 - IGNORE forwarded messages in dropped-call detection.
    He forwarded an X alert into a channel and the bot made the forward
    a dropped call. A forwarded message is never a new call: it carries
    another post's CA/text. Guard added in _process_new_call (single
    choke point, covers realtime + polling + launchpad) and the forward
    flag is carried from the Telethon message (msg.forward / fwd_from)
    through the realtime handler and the polling fetch. Fail-safe: if a
    caller cannot tell whether a message is forwarded, it passes
    is_forward=False and the message is processed as before, so a real
    new call is never blocked by this guard.

Issue 1 (Champion ranking: badge shows Rank 4 but channel missing from
Champions post 134) is NOT patched here. Root cause found in code (see
rank-fwd-fix-note.md): the badge ranks by points >= 100 only, while post
134 also requires best_x >= 2 from champion_total_x, which only counts
milestones with a recorded WizardScan post in milestone_posts (known
persistence gap). Which of the two candidate causes applies to THIS
channel needs live data first. No speculative patch.

Files: bot.py, runtime.py, dropped_call.py, core.py.
Marker: RANK_FWD_FIX_NOV25. Idempotent, .bak backups, fail-safe on
anchor mismatch. Repo: wizu. Run on /opt/bot AFTER patches 1-4, the KOL
broadcast patch, and the Fast Track patch, then restart bot.service.
"""
import os
import sys

MARKER = "RANK_FWD_FIX_NOV25"

EDITS = [
    ("bot.py", [
        # E1: drop forward_watch from _PIECES (bot stops loading the module).
        # NOTE: the anchor spans both _PIECES lines. A one-line anchor would
        # be a prefix of the old line and trip the idempotency SKIP check.
        (
            '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "binance_trending", "record_backup", "forward_watch",\n'
            '    "runtime"]  # RB_REG_NOV17  # BN_REG_NOV17',
            '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "binance_trending", "record_backup",\n'
            '    "runtime"]  # RB_REG_NOV17  # BN_REG_NOV17',
        ),
        # E2: trailing marker comment notes the removal.
        (
            "# FWATCH_PIECES_FIX_NOV17",
            "# RANK_FWD_FIX_NOV25: Forward Watch removed by owner order Nov 25",
        ),
    ]),
    ("runtime.py", [
        # E1: remove the register_forward_watch block (daily check + Warn/Ignore).
        (
            "    try:\n"
            "        register_forward_watch(app)\n"
            "    except Exception:\n"
            "        pass  # forward_watch optional  # Binance Hot Tokens (binance_trending.py)",
            "    # RANK_FWD_FIX_NOV25: Forward Watch removed by owner order Nov 25",
        ),
    ]),
    ("dropped_call.py", [
        # E1: _process_new_call gains an is_forward flag (default False).
        (
            "async def _process_new_call(bot, channel: str, msg_id, text: str, post_date=None):",
            "async def _process_new_call(bot, channel: str, msg_id, text: str, post_date=None, is_forward=False):",
        ),
        # E2: forward guard right after the seen check, before launchpad.
        (
            "        # Mark as seen immediately — no re-processing on next poll\n"
            "        if msg_id_str in seen_message_ids[channel]:\n"
            "            return False",
            "        # Mark as seen immediately — no re-processing on next poll\n"
            "        if msg_id_str in seen_message_ids[channel]:\n"
            "            return False\n"
            "\n"
            "        # RANK_FWD_FIX_NOV25: a forwarded message is never a new call.\n"
            "        # (Owner forwarded an X alert into a channel and the bot made\n"
            "        # it a dropped call.) Forwards carry another post's CA/text,\n"
            "        # so they must not create calls, launchpad alerts, or X\n"
            "        # alerts. Mark seen and skip. Fail-safe: callers pass\n"
            "        # is_forward=False when they cannot tell, so a real new\n"
            "        # call is never blocked by this guard.\n"
            "        if is_forward:\n"
            "            seen_message_ids[channel].add(msg_id_str)\n"
            "            try:\n"
            "                logger.info(f\"Forward skipped @{channel}/{msg_id_str} (not a new call)\")\n"
            "            except Exception:\n"
            "                pass\n"
            "            return False",
        ),
        # E3: realtime handler passes the Telethon forward flag.
        (
            '                await _process_new_call(_bot_ref, username, msg_id, text, getattr(event, "date", None))',
            "                # RANK_FWD_FIX_NOV25: forwarded messages are never new calls.\n"
            "                # Telethon sets message.forward (MessageFwdHeader) on forwards.\n"
            "                _msg_obj = getattr(event, \"message\", None)\n"
            "                _is_fwd = bool(_msg_obj is not None and (getattr(_msg_obj, \"forward\", None) is not None or getattr(_msg_obj, \"fwd_from\", None) is not None))\n"
            '                await _process_new_call(_bot_ref, username, msg_id, text, getattr(event, "date", None), is_forward=_is_fwd)',
        ),
        # E4: polling path passes the forward flag from the post dict.
        (
            '                        if await _process_new_call(bot, channel, mid, post["text"], post.get("date")):',
            '                        if await _process_new_call(bot, channel, mid, post["text"], post.get("date"), is_forward=bool(post.get("forward", False))):',
        ),
    ]),
    ("core.py", [
        # E1: polling fetch carries the forward flag in each post dict.
        # (t.me/s fallback dicts have no "forward" key, so they default to
        # False in _scan_one and are processed as before.)
        (
            '            posts.append({"id": msg_id, "text": raw_text,\n'
            '                          "date": msg.date.isoformat() if getattr(msg, "date", None) else None})',
            '            posts.append({"id": msg_id, "text": raw_text,\n'
            '                          "date": msg.date.isoformat() if getattr(msg, "date", None) else None,\n'
            '                          # RANK_FWD_FIX_NOV25: Telethon sets msg.forward on\n'
            '                          # forwarded posts; the polling path must carry it\n'
            '                          # so _process_new_call can skip forwards.\n'
            '                          "forward": bool(getattr(msg, "forward", None) is not None or getattr(msg, "fwd_from", None) is not None)})',
        ),
    ]),
]


def apply_one(path, old, new):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if new in text:
        return "SKIP"
    if old not in text:
        return "FAIL"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.replace(old, new, 1))
    return "OK"


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    all_ok = True
    for fname, edits in EDITS:
        path = os.path.join(base, fname)
        bak = path + ".bak_" + MARKER
        if not os.path.exists(path):
            print("FAIL (%s): file not found" % fname)
            all_ok = False
            continue
        if not os.path.exists(bak):
            with open(path, "rb") as f:
                data = f.read()
            with open(bak, "wb") as f:
                f.write(data)
        for i, (old, new) in enumerate(edits, 1):
            res = apply_one(path, old, new)
            print("E%d %s (%s)" % (i, res, fname))
            if res == "FAIL":
                all_ok = False
        print("DONE %s. Backup: %s" % (fname, bak))
    print("ALL OK" if all_ok else "SOME FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
