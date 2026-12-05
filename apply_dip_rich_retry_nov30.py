#!/usr/bin/env python3
"""DIP_RICH_RETRY_NOV30: fix dip alerts posting non-premium.

ROOT CAUSE (proven from the live journal, Nov 30 ~22:00 PKT):
- Log shows "dip rich rejected [dip-alert-userbot]: | 10x/6x/2x ... |
  emoji_ids: [5765106130082603361 / 5764915751362240683, ...]" with an
  EMPTY error after the colon.
- The code logs "dip rich rejected [%s]: %s" % (where, err). An empty err
  is asyncio.TimeoutError: str(asyncio.TimeoutError()) == ''.
- The rich send is wrapped in asyncio.wait_for(..., timeout=30s)
  (USERBOT_MEDIA_TIMEOUT_SECONDS). It TIMES OUT because the main bot's
  event loop is blocked (known: dropbot import reprocesses old duplicates
  every 10s), so the userbot send never completes in 30s.
- The emoji IDs in the log are ALL correct (verified Nov 22), so this is
  NOT a bad-emoji problem. The userbot is connected and plain media sends
  succeed; only the rich (premium-emoji) send times out.
- On timeout the code falls straight through to the Bot API send, which
  strips custom emojis from media captions -> non-premium post.

FIX (this patch, one edit in send_dip_alert):
- Retry the userbot rich send ONCE after a 2s pause before falling back
  to Bot API. The pause lets the blocked event loop free up, so the retry
  lands in a free window and succeeds with premium emojis.
- The owner accepts a 1-2s delay ("bshk 1 2 sec dely kr do bro lkn ya
  msla na ae") — premium emojis matter more than speed.
- "dip rich rejected" is now logged ONLY after both attempts fail, so the
  log stays clean when the retry saves the post.

Idempotent: marker DIP_RICH_RETRY_NOV30. GitHub code, repo wizu.
Base: live x_alert.py (anchor matches the Nov 23 GitHub copy, verified
against the live log format). Fails safe if the anchor is absent.
"""
import sys

MARKER = "DIP_RICH_RETRY_NOV30"

OLD = '''    # DIP_USERBOT_FIRST_NOV22: (1) userbot rich send FIRST.
    if not posted and userbot_client:
        try:
            msg = await asyncio.wait_for(
                _userbot_send_media_with_emoji(bot, TARGET_CHANNEL, fid, ftype,
                                               caption, emoji_ids,
                                               forced_pack=_dip_pack),
                timeout=USERBOT_MEDIA_TIMEOUT_SECONDS)
            if msg is not None:
                posted = True
        except Exception as e:
            _dip_log_rich_rejected(e, "dip-alert-userbot", f"{x_val}x {call_key} | emoji_ids: {emoji_ids}")'''

NEW = '''    # DIP_USERBOT_FIRST_NOV22: (1) userbot rich send FIRST.
    # DIP_RICH_RETRY_NOV30: the rich send times out (30s wait_for) when the
    # event loop is blocked; the empty error in "dip rich rejected" is
    # asyncio.TimeoutError. Retry ONCE after a 2s pause before falling back
    # to Bot API (which strips premium emojis). A 1-2s delay is acceptable;
    # a non-premium post is not.
    if not posted and userbot_client:
        _rich_err = None
        for _attempt in (1, 2):
            try:
                msg = await asyncio.wait_for(
                    _userbot_send_media_with_emoji(bot, TARGET_CHANNEL, fid, ftype,
                                                   caption, emoji_ids,
                                                   forced_pack=_dip_pack),
                    timeout=USERBOT_MEDIA_TIMEOUT_SECONDS)
                if msg is not None:
                    posted = True
                    break
                _rich_err = Exception("userbot rich send returned None")
            except Exception as e:
                _rich_err = e
                if _attempt == 1:
                    try:
                        await asyncio.sleep(2)
                    except Exception:
                        pass
        if not posted and _rich_err is not None:
            _dip_log_rich_rejected(_rich_err, "dip-alert-userbot", f"{x_val}x {call_key} | emoji_ids: {emoji_ids}")'''


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "x_alert.py"
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print(f"{MARKER} already applied - nothing to do.")
        return 0
    with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"Backup: {path}.bak_{MARKER}")
    if src.count(OLD) != 1:
        print(f"E1 FAILED: anchor count {src.count(OLD)} (want 1)")
        return 1
    src = src.replace(OLD, NEW)
    print("E1 OK")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"DONE {MARKER}: 1 edit(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
