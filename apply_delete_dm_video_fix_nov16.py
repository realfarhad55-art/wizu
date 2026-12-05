#!/usr/bin/env python3
# apply_delete_dm_video_fix_nov16.py -- VPS ONLY, one-time, never GitHub.
# Two fixes in one run (2026-11-16):
# A. Deleted-post DM rework per owner:
#   (1) X alerts ALWAYS fire for deleted-post calls (no more record-only block).
#   (2) Ignore the DM = nothing happens (alerts fire, channel stays in rank).
#   (3) NO button = alerts fire, but channel NOT in Champions/Leaderboard,
#       record shows the "Deleted" badge.
#   (4) Tag text "Post Deleted" -> "Deleted".
#   (5) The -10 points deduction on delete is UNCHANGED (owner confirmed).
#       Yes still restores the points; No keeps the -10.
# B. Record video TimeoutError fix: renders die at 20s under 92% CPU load
#    (confirmed: "history video failed: TimeoutError()" in journal).
#    Outer timeout 20 -> 60s, render-lock wait 8 -> 20s, log lock-busy skips.
# Files: /opt/bot/core.py, x_alert.py, leaderboard.py, dropped_call.py,
#        history_video.py
# Fail-safe: every anchor must match exactly once or NOTHING is written.
# Idempotent: second run prints [skip] (marker already present).
import os, sys, py_compile

MARKER = "DELETE_DM_VIDEO_NOV16"
BASE = "/opt/bot"

# (filename, anchor, replacement)
EDITS = [
("core.py",
'''def _is_deleted_blocked(call) -> bool:
    """A call whose original Telegram post was deleted by the caller is BLOCKED
    (no X alert, no points, not counted in Champions/Leaderboard/Trending)
    until the owner approves it with the "Yes" button (delete_decision == "yes").
    The call still stays in the channel record, tagged as deleted."""
    try:
        return bool(call) and bool(call.get("post_deleted")) and call.get("delete_decision") != "yes"''',
'''def _is_deleted_blocked(call) -> bool:
    """Rank/points gate for a call whose original Telegram post was deleted.
    (DELETE_DM_VIDEO_NOV16) X alerts ALWAYS fire now, even for deleted-post
    calls. Only Champions / Leaderboard / Trending / points are blocked,
    and only when the owner tapped "No" (delete_decision == "no").
    Ignore (decision None) or "Yes" count normally. The call still stays
    in the channel record, tagged as deleted."""
    try:
        return bool(call) and bool(call.get("post_deleted")) and call.get("delete_decision") == "no"'''),

("core.py",
'''    # Deleted-post calls earn no points unless the owner approved them.''',
'''    # Deleted-post calls earn no points when the owner tapped No (DELETE_DM_VIDEO_NOV16).'''),

("x_alert.py",
'''    # Deleted-post call (owner has not approved): never post an X alert, and
    # never feed points / Champions / Leaderboard. Still recorded in history.
    _blocked_deleted = bool(ca) and _is_deleted_blocked(tracked_calls.get(f"{channel}_{ca}"))
    if _blocked_deleted:
        record_only = True''',
'''    # Deleted-post calls (DELETE_DM_VIDEO_NOV16): X alerts ALWAYS post now.
    # _blocked_deleted only gates points + leaderboard refresh below, and
    # _is_deleted_blocked() is True only when the owner tapped "No".
    _blocked_deleted = bool(ca) and _is_deleted_blocked(tracked_calls.get(f"{channel}_{ca}"))'''),

("x_alert.py",
'''                # Caller deleted their original post: there is no message left
                # to reply/edit in-channel, so never attempt to post — but
                # keep computing/recording the true MC and milestones so
                # /history, X-Ray and points reflect what the token actually
                # did, instead of freezing at the MC seen when it was deleted.
                if _is_deleted_blocked(call):
                    _record_only = True''',
'''                # Deleted-post calls (DELETE_DM_VIDEO_NOV16): X alerts post
                # normally now. Milestones keep computing/recording so
                # /history, X-Ray and points reflect what the token did.'''),

("leaderboard.py",
'''    return "  🗑 <b>Post Deleted</b>" if call.get("post_deleted") else ""''',
'''    return "  🗑 <b>Deleted</b>" if call.get("post_deleted") else ""  # DELETE_DM_VIDEO_NOV16'''),

# --- Record video timeout fix (2026-11-16): renders die with TimeoutError
# at 20s under the 92% CPU load. Outer budget 20 -> 60s (matches ffmpeg's
# own 60s wait), lock wait 8 -> 20s, and log the silent lock-busy skip.
("leaderboard.py",
'''        return await history_video.build_history_video_async(timeout=20, **data)''',
'''        return await history_video.build_history_video_async(timeout=60, **data)  # DELETE_DM_VIDEO_NOV16'''),

("history_video.py",
'''async def build_history_video_async(timeout=20, **kw):''',
'''async def build_history_video_async(timeout=60, **kw):  # DELETE_DM_VIDEO_NOV16'''),

("history_video.py",
'''    if not _LOCK.acquire(timeout=8):
        return None''',
'''    if not _LOCK.acquire(timeout=20):
        log.warning("history video skipped: render lock busy")  # DELETE_DM_VIDEO_NOV16
        return None'''),

("dropped_call.py",
'''        # NOTE: do NOT set frozen=True — a deleted post says nothing about the
        # token being dead; history/price keep updating. Alerts/points/ranking
        # are blocked via _is_deleted_blocked() until the owner taps Yes.''',
'''        # NOTE: do NOT set frozen=True — a deleted post says nothing about the
        # token being dead; history/price keep updating. Ranking/points are
        # blocked via _is_deleted_blocked() only when the owner taps No
        # (DELETE_DM_VIDEO_NOV16); X alerts always fire.'''),

("dropped_call.py",
'''            f"Should the X alerts for {'these calls' if len(items) > 1 else 'this call'} continue, "
            f"and should {'they' if len(items) > 1 else 'it'} be allowed into Champions / Leaderboard if "
            f"{'they qualify' if len(items) > 1 else 'it qualifies'}?\\n\\n"
            f"<i>Until you decide, no X alert is sent and the X is not counted.</i>"''',
'''            f"Should {'these calls' if len(items) > 1 else 'this call'} be allowed into Champions / Leaderboard if "
            f"{'they qualify' if len(items) > 1 else 'it qualifies'}?\\n\\n"
            f"<i>X alerts will come no matter what. Ignore this message and nothing changes. "
            f"Tap No to keep {'them' if len(items) > 1 else 'it'} out of the rank.</i>"'''),

("dropped_call.py",
'''        verdict = ("❌ <b>Rejected</b> — no X alerts, not counted in Champions / Leaderboard. "
                   "Shown in the record with the “Post Deleted” tag.")''',
'''        verdict = ("❌ <b>Rejected</b> — X alerts continue, but not counted in Champions / Leaderboard. "
                   "Shown in the record with the “Deleted” tag.")  # DELETE_DM_VIDEO_NOV16'''),
]

def main():
    # Phase 1: check every anchor first. If any is missing, write NOTHING.
    # Group edits per file so multi-edit files are read once and all their
    # replacements apply to the same in-memory text (a per-edit write would
    # clobber the earlier edits to the same file).
    by_file = {}
    for fname, anchor, repl in EDITS:
        path = os.path.join(BASE, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print(f"[fail] cannot read {path}: {e}")
            return 1
        if MARKER in text and anchor not in text:
            print(f"[skip] {fname}: marker present, anchor already applied.")
            continue
        n = text.count(anchor)
        if n != 1:
            print(f"[fail] anchor found {n}x in {fname} (need exactly 1x). Aborting - nothing written.")
            return 1
        by_file.setdefault(path, (text, []))[1].append((anchor, repl))
    if not by_file:
        print("[ok] all edits already applied.")
        return 0
    # Phase 2: apply per file, backup, compile-check. Revert on failure.
    for path, (text, edits) in by_file.items():
        bak = path + ".bak_delete_dm_nov16"
        new_text = text
        for anchor, repl in edits:
            new_text = new_text.replace(anchor, repl, 1)
        try:
            with open(bak, "w", encoding="utf-8") as f:
                f.write(text)
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_text)
            py_compile.compile(path, doraise=True)
        except Exception as e:
            print(f"[fail] {path}: {e} - restoring backup.")
            try:
                with open(bak, "r", encoding="utf-8") as f:
                    orig = f.read()
                with open(path, "w", encoding="utf-8") as f:
                    f.write(orig)
            except Exception:
                pass
            return 1
        print(f"[ok] {os.path.basename(path)} patched ({len(edits)} edits, backup {os.path.basename(bak)}).")
    print("[ok] DELETE_DM_VIDEO_NOV16 applied. Restart the bot to take effect.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
