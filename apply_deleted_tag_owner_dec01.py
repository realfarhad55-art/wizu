#!/usr/bin/env python3
"""
apply_deleted_tag_owner_dec01.py - Show the "Deleted" tag in the record ONLY
when the owner confirms the deletion counts (tapped No).

Problem (user, Dec 1 ~14:45 PKT): when a KOL deletes a post, the bot
notifies the owner AND the record immediately shows "🗑 Deleted" on that
call. The tag spoils the KOL's record ("asy unka record khrab hota ha")
even before the owner decides whether the deletion matters. The owner
wants the tag to appear ONLY when HE wants it.

Existing design (DELETE_DM_VIDEO_NOV16, core.py _is_deleted_blocked):
  - post_deleted=True, delete_decision=None (pending/ignored) -> counts
    normally, no points/leaderboard block.
  - post_deleted=True, delete_decision="yes" (owner approved) -> counts
    normally.
  - post_deleted=True, delete_decision="no" (owner confirmed bad) ->
    BLOCKED from points/Champions/Leaderboard/Trending.
The BLOCK already requires the owner's "No". But the TAG in the record
(_hist_deleted_tag) showed on post_deleted alone, so the record was
spoiled immediately, before any decision.

Fix: align the tag with the block. _hist_deleted_tag now returns the
"🗑 Deleted" tag ONLY when post_deleted is True AND delete_decision is
"no". Pending (None) or approved ("yes") deletions show NO tag, so the
record stays clean until the owner taps No on the deletion notice.
Points/X-alert behaviour is UNCHANGED (already gated by _is_deleted_blocked).

Files: leaderboard.py (live = leaderboard-28ae16b7.py, 113,299 B).
Marker: DELETED_TAG_OWNER_DEC01. Idempotent, .bak backup, fail-safe on
anchor mismatch. Repo: wizu. Restart bot.service after applying.
"""
import os
import sys

MARKER = "DELETED_TAG_OWNER_DEC01"

OLD = (
    'def _hist_deleted_tag(call):\n'
    '    """Short English tag shown in the record for calls whose post was deleted."""\n'
    '    return "  🗑 <b>Deleted</b>" if call.get("post_deleted") else ""  # DELETE_DM_VIDEO_NOV16'
)
NEW = (
    'def _hist_deleted_tag(call):\n'
    '    """Short English tag shown in the record for calls whose post was deleted\n'
    '    AND the owner confirmed it counts (delete_decision == "no"). Pending\n'
    '    (None) or owner-approved ("yes") deletions show NO tag, so the KOL\'s\n'
    '    record stays clean until the owner taps No on the deletion notice.\n'
    '    (DELETED_TAG_OWNER_DEC01: aligns the tag with _is_deleted_blocked.)"""\n'
    '    if not call.get("post_deleted"):\n'
    '        return ""\n'
    '    return "  🗑 <b>Deleted</b>" if call.get("delete_decision") == "no" else ""  # DELETED_TAG_OWNER_DEC01'
)


def _apply(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: %s already applied." % MARKER)
        return 0
    if OLD not in src:
        print("FAIL: anchor not found in %s" % path)
        return 1
    bak = path + ".bak_" + MARKER
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    new = src.replace(OLD, NEW, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    print("E1 OK")
    print("DONE %s: 1 edit(s). Backup: %s" % (MARKER, bak))
    return 0


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "leaderboard.py"
    sys.exit(_apply(target))
