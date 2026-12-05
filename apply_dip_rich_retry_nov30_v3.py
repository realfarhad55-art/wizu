#!/usr/bin/env python3
"""DIP_RICH_RETRY_NOV30 v3: fix dip alerts posting non-premium.

ROOT CAUSE (proven from the live journal, Nov 30 ~22:00 PKT):
- Log shows "dip rich rejected [dip-alert-userbot]: | 10x/6x/2x ... |
  emoji_ids: [...]" with an EMPTY error after the colon.
- The code logs "dip rich rejected [%s]: %s" % (where, err). An empty err
  is asyncio.TimeoutError: str(asyncio.TimeoutError()) == ''.
- The rich send is wrapped in asyncio.wait_for(..., timeout=30s). It TIMES
  OUT because the main bot's event loop is blocked (known: dropbot import
  reprocesses old duplicates every 10s), so the userbot send never
  completes in 30s.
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
- "dip rich rejected" is now logged ONLY after both attempts fail.

v3 NOTE: v1 and v2 both FAILED live (anchor count 0). v1 used the Nov 23
GitHub copy; v2 used the live grep screenshot — but exact whitespace
(continuation-line indent) cannot be read reliably from a screenshot.
v3 does NOT match the block text at all: it locates the block by its two
boundary markers (the DIP_USERBOT_FIRST_NOV22 comment and the
dip-alert-userbot log line, both unique), sanity-checks the region, and
replaces whole lines. Robust to any inner whitespace.

Idempotent: marker DIP_RICH_RETRY_NOV30. GitHub code, repo wizu.
"""
import sys

MARKER = "DIP_RICH_RETRY_NOV30"

NEW_TEMPLATE = """{BASE}# DIP_USERBOT_FIRST_NOV22: (1) userbot rich send FIRST.
{BASE}# DIP_RICH_RETRY_NOV30: the rich send times out (30s wait_for) when the
{BASE}# event loop is blocked; the empty error in "dip rich rejected" is
{BASE}# asyncio.TimeoutError. Retry ONCE after a 2s pause before falling back
{BASE}# to Bot API (which strips premium emojis). A 1-2s delay is acceptable;
{BASE}# a non-premium post is not.
{BASE}channel_post_id = None  # DIP_FWD_DM_NOV23: id of the channel post to forward
{BASE}if not posted and userbot_client:
{BASE}    _rich_err = None
{BASE}    for _attempt in (1, 2):
{BASE}        try:
{BASE}            msg = await asyncio.wait_for(
{BASE}                _userbot_send_media_with_emoji(bot, TARGET_CHANNEL, fid, ftype,
{BASE}                                               caption, emoji_ids,
{BASE}                                               forced_pack=_dip_pack),
{BASE}                timeout=USERBOT_MEDIA_TIMEOUT_SECONDS)
{BASE}            if msg is not None:
{BASE}                posted = True
{BASE}                channel_post_id = getattr(msg, "id", None)
{BASE}                break
{BASE}            _rich_err = Exception("userbot rich send returned None")
{BASE}        except Exception as e:
{BASE}            _rich_err = e
{BASE}            if _attempt == 1:
{BASE}                try:
{BASE}                    await asyncio.sleep(2)
{BASE}                except Exception:
{BASE}                    pass
{BASE}    if not posted and _rich_err is not None:
{BASE}        _dip_log_rich_rejected(_rich_err, "dip-alert-userbot", f"{x_val}x {call_key} | emoji_ids: {emoji_ids}")
"""


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "x_alert.py"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print(f"{MARKER} already applied - nothing to do.")
        return 0
    lines = text.splitlines(keepends=True)
    # boundary 1: the dip-alert-userbot log line (unique).
    log_idx = [i for i, l in enumerate(lines)
               if '_dip_log_rich_rejected(e, "dip-alert-userbot"' in l]
    if len(log_idx) != 1:
        print(f"E1 FAILED: log line count {len(log_idx)} (want 1)")
        return 1
    log_idx = log_idx[0]
    # boundary 2: the DIP_USERBOT_FIRST comment above it (unique, <=30 lines up).
    com_idx = None
    for i in range(log_idx, max(-1, log_idx - 30), -1):
        if "# DIP_USERBOT_FIRST_NOV22: (1) userbot rich send FIRST." in lines[i]:
            com_idx = i
            break
    if com_idx is None:
        print("E1 FAILED: comment line not found above the log line")
        return 1
    region = "".join(lines[com_idx:log_idx + 1])
    for needle in ("if not posted and userbot_client:", "asyncio.wait_for(",
                   "_userbot_send_media_with_emoji(", "USERBOT_MEDIA_TIMEOUT_SECONDS"):
        if needle not in region:
            print(f"E1 FAILED: region missing {needle!r}")
            return 1
    with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Backup: {path}.bak_{MARKER}")
    base = lines[com_idx][:len(lines[com_idx]) - len(lines[com_idx].lstrip())]
    new_block = NEW_TEMPLATE.replace("{BASE}", base)
    lines[com_idx:log_idx + 1] = [new_block]
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(lines))
    print("E1 OK")
    print(f"DONE {MARKER}: 1 edit(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
