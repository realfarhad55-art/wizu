#!/usr/bin/env python3
"""DIP_NO_FALLBACK_DEC01: dip alerts must NEVER post non-premium (final fix).

PROBLEM (user, Dec 1): dip X alerts are posting NON-PREMIUM again
(posts 128948/128949) and "dip wala msla value gira rha ha" - it lowers
WizardScan's value. The DIP_RICH_RETRY_NOV30 retry helps, but when BOTH
userbot rich attempts time out (event loop blocked), the code still falls
through to the Bot API sends (steps 2 and 3 below), and Bot API STRIPS
custom emojis from media captions to a channel - so the post goes out
non-premium. A non-premium dip post is worse than a late one.

ROOT CAUSE (proven Nov 22 + Nov 30): Bot API can NEVER render premium
emojis in a channel media caption. Any Bot API fallback for dip media is
a guaranteed non-premium post. The userbot is the ONLY premium path.

FIX (this patch, one edit in send_dip_alert):
- DELETE the Bot API fallback entirely (steps 2 explicit-entities and
  3 parse_mode="HTML"). When the userbot rich send fails, `posted` stays
  False, so the existing tail parks the alert (_dip_add_pending) and
  returns False. The dip retry job re-sends it later with premium emojis
  when the event loop frees up. Same rule as X alerts: never post
  non-premium; park and retry. A late premium post beats a fast
  non-premium one.
- The DM-only path (dip_dm_only) is UNTOUCHED - it never used Bot API
  media to a channel. The media-hold (no media set) is UNTOUCHED.

METHOD (same as DIP_RICH_RETRY v3): locate the fallback by its boundary
markers (the "(2) Bot API explicit-entities" comment and the
"userbot attempt moved to the top" comment before `if posted:`), sanity
check the region, replace whole lines. Robust to inner whitespace.

Idempotent: marker DIP_NO_FALLBACK_DEC01. GitHub code, repo wizu.
"""
import sys

MARKER = "DIP_NO_FALLBACK_DEC01"

NEW_BLOCK = """{BASE}# DIP_NO_FALLBACK_DEC01: Bot API fallback REMOVED. Bot API strips custom
{BASE}# emojis from media captions to a channel, so a Bot API dip post is
{BASE}# ALWAYS non-premium. If the userbot rich send failed, do NOT post -
{BASE}# fall through to the tail, which parks the alert (_dip_add_pending)
{BASE}# and returns False. The dip retry job re-sends it with premium emojis
{BASE}# when the event loop frees up. A late premium post beats a fast
{BASE}# non-premium one. (User: dip non-premium lowers WizardScan's value.)
{BASE}if not posted:
{BASE}    logger.info(f"Dip {x_val}x PARKED (rich send failed, no Bot API fallback): {call_key}")
"""


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "x_alert.py"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print(f"{MARKER} already applied - nothing to do.")
        return 0
    lines = text.splitlines(keepends=True)
    # boundary 1: the "(2) Bot API explicit-entities" comment (unique).
    c2 = [i for i, l in enumerate(lines)
          if "# (2) Bot API explicit-entities rich send." in l]
    if len(c2) != 1:
        print(f"E1 FAILED: (2) comment count {len(c2)} (want 1)")
        return 1
    c2 = c2[0]
    # the fallback starts at the `if not posted ...` line just above it.
    start = None
    for i in range(c2, max(-1, c2 - 3), -1):
        if lines[i].lstrip().startswith("if not posted and not _BOT_CHANNEL_FORBIDDEN"):
            start = i
            break
    if start is None:
        print("E1 FAILED: fallback `if not posted` line not found above (2)")
        return 1
    # boundary 2: the comment before `if posted:` (unique).
    endm = [i for i, l in enumerate(lines)
            if "# DIP_USERBOT_FIRST_NOV22: userbot attempt moved to the top of the channel path." in l]
    if len(endm) != 1:
        print(f"E1 FAILED: end comment count {len(endm)} (want 1)")
        return 1
    end = endm[0]
    if end <= start:
        print("E1 FAILED: end before start")
        return 1
    region = "".join(lines[start:end])
    for needle in ("send_photo", "send_video", 'parse_mode="HTML"',
                   "_BOT_CHANNEL_FORBIDDEN", "caption_entities"):
        if needle not in region:
            print(f"E1 FAILED: region missing {needle!r}")
            return 1
    with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Backup: {path}.bak_{MARKER}")
    base = lines[start][:len(lines[start]) - len(lines[start].lstrip())]
    new_block = NEW_BLOCK.replace("{BASE}", base)
    lines[start:end] = [new_block]
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(lines))
    print("E1 OK")
    print(f"DONE {MARKER}: 1 edit(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
