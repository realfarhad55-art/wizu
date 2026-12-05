#!/usr/bin/env python3
# apply_rankup_emoji_forward_nov17.py -- VPS ONLY, one-time, never GitHub.
# Two rank-up fixes (2026-11-17):
#  (1) EMOJI GLITCH (all themes): the shared _build_premium_entities has an
#      MC-separator teer lock that mis-fires on rank-up rows. A token symbol
#      that looks like a number ($1.0) followed by an X value (2x) is read
#      as an entry-MC/current-MC pair, so that row's arrow gets the red
#      teer emoji and every later emoji shifts by one. Seen live Nov 17:
#      yellow rank-1 $1.0 row, purple rank-5 $S07 row. Fix: rank-up posts
#      now build premium-emoji entities positionally ONLY
#      (_rankup_build_entities) - no special cases, no teer lock, so this
#      can never happen again in any theme.
#  (2) FORWARD: a rank-up post is important, so it now also forwards like
#      the X alerts - to the KOL's linked channels (BOTH /linkme full and
#      /linksmart smart; the smart X-milestone filter does NOT apply, a
#      rank-up is not an X alert) and auto-forwards to the KOL's own
#      channel when the bot is admin there. Owner DM unchanged.
# Files: /opt/bot/champion_rankup.py (only file touched)
# Fail-safe: every anchor must match exactly once or NOTHING is written.
# Idempotent: second run prints [skip] for each edit already applied.
import os, sys, py_compile

MARKER = "RANKUP_EMOJI_FIX_NOV17"
BASE = "/opt/bot"

EDITS = [
("champion_rankup.py",
'''def _rankup_tg_emoji(emoji_id, fallback):
    """Bot API <tg-emoji> tag (same shape as core._history_emoji)."""
    return (f'<tg-emoji emoji-id="{emoji_id}">'
            f"{html.escape(str(fallback))}</tg-emoji>")''',
'''def _rankup_tg_emoji(emoji_id, fallback):
    """Bot API <tg-emoji> tag (same shape as core._history_emoji)."""
    return (f'<tg-emoji emoji-id="{emoji_id}">'
            f"{html.escape(str(fallback))}</tg-emoji>")


def _rankup_build_entities(parsed_text, base_entities, emoji_ids):
    """Positional-only premium-emoji entities for rank-up posts.
    (RANKUP_EMOJI_FIX_NOV17) The shared _build_premium_entities has
    special cases that mis-fire on rank-up rows: its MC-separator teer
    lock reads a numeric-looking token symbol ($1.0) followed by an X
    value (2x) as an entry-MC/current-MC pair, so that row's arrow gets
    the red teer emoji and every later emoji shifts by one. Seen live
    Nov 17: yellow rank-1 $1.0 row, purple rank-5 $S07 row. Rank-up
    text has NO MC values and needs NO special cases, so assign
    emoji_ids strictly in placeholder order. Same UTF-16 offset math
    as the shared builder; base (bold/link) entities are kept."""
    try:
        from telethon.tl.types import MessageEntityCustomEmoji
    except Exception:
        return base_entities or []
    ids = []
    try:
        ids = [int(e) for e in (emoji_ids or []) if e]
    except Exception:
        ids = []
    if not ids:
        return base_entities or []
    PH = "\\U0001F52E"
    PH_LEN = len(PH)
    emoji_u16 = len(PH.encode("utf-16-le")) // 2
    custom = []
    pos_index = 0
    utf16_off = 0
    i = 0
    text = str(parsed_text or "")
    while i < len(text):
        if text[i:i + PH_LEN] == PH:
            eid = ids[min(pos_index, len(ids) - 1)]
            pos_index += 1
            custom.append(MessageEntityCustomEmoji(
                offset=utf16_off, length=emoji_u16, document_id=int(eid)))
            utf16_off += emoji_u16
            i += PH_LEN
            continue
        utf16_off += len(text[i].encode("utf-16-le")) // 2
        i += 1
    return (base_entities or []) + custom'''),

("champion_rankup.py",
'''            from telethon.extensions.html import parse as tl_html_parse
            build_ents = _g("_build_premium_entities")
            prepare = _g("prepare_owner_emojis")
            txt, explicit = ("", {})
            if callable(prepare):
                try:
                    txt, explicit = prepare(plain)
                except Exception:
                    txt, explicit = plain, {}
            else:
                txt = plain
            parsed_text, base_ents = tl_html_parse(txt)
            if len(parsed_text) <= 1024 and callable(build_ents):
                all_ents = build_ents(parsed_text, base_ents, emoji_ids,
                                      explicit=explicit)''',
'''            from telethon.extensions.html import parse as tl_html_parse
            prepare = _g("prepare_owner_emojis")
            txt, explicit = ("", {})
            if callable(prepare):
                try:
                    txt, explicit = prepare(plain)
                except Exception:
                    txt, explicit = plain, {}
            else:
                txt = plain
            parsed_text, base_ents = tl_html_parse(txt)
            if len(parsed_text) <= 1024:
                # RANKUP_EMOJI_FIX_NOV17: positional-only entities (see
                # _rankup_build_entities) - the shared builder's teer lock
                # mis-fires on rank-up rows and shifts later emojis.
                all_ents = _rankup_build_entities(parsed_text, base_ents,
                                                  emoji_ids)'''),

("champion_rankup.py",
'''            f"post {wizard_post_id}): {type(e).__name__}: {e} — "
            "channel post stands, rank already stored")
        return False


async def _rankup_send_video_post(bot, channel, rank, msg, video_path,''',
'''            f"post {wizard_post_id}): {type(e).__name__}: {e} — "
            "channel post stands, rank already stored")
        return False


async def _rankup_forward_linked(bot, channel, wizard_post_id):
    """Forward the rank-up post to the KOL's linked channels and its own
    channel - same distribution as the X alerts, because a rank-up is an
    important post. (RANKUP_FORWARD_NOV17)
    - Linked channels: BOTH /linkme (full) and /linksmart (smart) targets
      get the post. The smart X-milestone filter does NOT apply here: a
      rank-up is not an X alert, so there is no X value to filter on.
    - Own channel: auto-forward via _auto_forward_to_own_channel when
      the bot is admin there. Skipped only when a linked target IS the
      own channel (the link loop already sent it there - no duplicate).
    - The owner DM is NOT done here (_rankup_forward_to_owner does it).
    Best-effort, never raises, never fails the rank-up."""
    if not wizard_post_id:
        return
    ch_key = str(channel or "").lstrip("@").strip().lower()
    if not ch_key:
        return
    target = _g("TARGET_CHANNEL") or "@WizardScan"
    forward_fn = _g("_forward_alert_post")
    try:
        load_linked = _g("load_linked_channels")
        linked = dict(load_linked()) if callable(load_linked) else {}
    except Exception:
        linked = {}
    own_linked = False
    for kol_ch, link_val in (linked or {}).items():
        if str(kol_ch).lstrip("@").lower() != ch_key:
            continue
        if isinstance(link_val, dict):
            tgt = link_val.get("target")
        else:
            tgt = link_val
        if not tgt:
            continue
        if str(tgt).lstrip("@").strip().lower() == ch_key:
            own_linked = True
        label = f"(KOL @{ch_key} rank-up)"
        try:
            if callable(forward_fn):
                ok = await forward_fn(bot, tgt, wizard_post_id, label=label)
            else:
                await bot.forward_message(
                    chat_id=tgt, from_chat_id=target,
                    message_id=int(wizard_post_id))
                ok = True
            if ok:
                _rankup_log.info(
                    f"🏆 Rank-up post {wizard_post_id} forwarded to "
                    f"linked {tgt} @{channel}")
        except Exception as e:
            _rankup_log.warning(
                f"🏆 Rank-up linked forward failed @{channel} -> {tgt}: "
                f"{type(e).__name__}: {e}")
    try:
        auto_fn = _g("_auto_forward_to_own_channel")
        if callable(auto_fn):
            await auto_fn(bot, ch_key, wizard_post_id,
                          already_linked={ch_key} if own_linked else set())
    except Exception as e:
        _rankup_log.warning(
            f"🏆 Rank-up own-channel forward failed @{channel}: "
            f"{type(e).__name__}: {e}")


async def _rankup_send_video_post(bot, channel, rank, msg, video_path,'''),

("champion_rankup.py",
'''    """One rank-change post: points -> alpha calls -> message -> video ->
    channel post -> owner-DM forward. Returns True only if the @WizardScan
    channel post went out. Never raises.''',
'''    """One rank-change post: points -> alpha calls -> message -> video ->
    channel post -> owner-DM + linked/own-channel forwards. Returns True
    only if the @WizardScan channel post went out. Never raises.'''),

("champion_rankup.py",
'''        try:
            await _rankup_forward_to_owner(bot, channel, post_id)
        except Exception as e:  # defensive: _rankup_forward_to_owner never raises
            _rankup_log.warning(
                f"🏆 Rank-up owner DM failed @{channel} -> #{new_rank}: "
                f"{type(e).__name__}: {e} — channel post stands")
        return True''',
'''        try:
            await _rankup_forward_to_owner(bot, channel, post_id)
        except Exception as e:  # defensive: _rankup_forward_to_owner never raises
            _rankup_log.warning(
                f"🏆 Rank-up owner DM failed @{channel} -> #{new_rank}: "
                f"{type(e).__name__}: {e} — channel post stands")
        # Rank-up is an important post: also forward to the KOL's linked
        # channels (/linkme + /linksmart) and its own channel.
        # Best-effort like the owner DM - a forward failure never fails
        # the rank-up or re-triggers the channel post.
        try:
            await _rankup_forward_linked(bot, channel, post_id)
        except Exception as e:  # defensive: _rankup_forward_linked never raises
            _rankup_log.warning(
                f"🏆 Rank-up linked forward failed @{channel} -> "
                f"#{new_rank}: {type(e).__name__}: {e} — channel post stands")
        return True'''),
]

def main():
    by_file = {}
    for fname, anchor, repl in EDITS:
        path = os.path.join(BASE, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print(f"[fail] cannot read {path}: {e}")
            return 1
        if repl in text:
            print(f"[skip] {fname}: replacement already present.")
            continue
        n = text.count(anchor)
        if n != 1:
            print(f"[fail] anchor found {n}x in {fname} (need exactly 1x). Aborting - nothing written.")
            return 1
        by_file.setdefault(path, (text, []))[1].append((anchor, repl))
    if not by_file:
        print("[ok] all edits already applied.")
        return 0
    for path, (text, edits) in by_file.items():
        bak = path + ".bak_rankup_ef_nov17"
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
    print("[ok] RANKUP_EMOJI_FIX_NOV17 + RANKUP_FORWARD_NOV17 applied. Restart the bot to take effect.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
