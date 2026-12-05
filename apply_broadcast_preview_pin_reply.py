#!/usr/bin/env python3
"""Apply the three broadcast improvements to core.py + runtime.py (Nov 12 2026, one-time).

Owner request (Nov 12 ~02:46 PKT): broadcast (mass DM) needs three changes.

1. NO AUTO-PIN. Until now every broadcast auto-pinned itself in each
   recipient's DM (pin_chat_message right after every send). From now on a
   broadcast NEVER pins itself unless the owner explicitly orders it:
   new owner command /pinbroadcast [id] (defaults to latest) + a "Pin karo"
   button in the "Broadcast Done" reply. Pinning is per-recipient best
   effort (blocked/deleted just count as fail, never abort the rest).

2. PREVIEW + APPROVAL BEFORE SENDING. Until now the owner's draft went to
   all users the moment it was sent (no chance to check or fix a typo).
   From now on the draft is shown back to the owner EXACTLY as recipients
   will see it (same send path, same entities) with buttons:
   "Send karo" (confirm + send), "Dobara likho" (new draft),
   "Cancel karo" (abort, nothing sent). Nothing reaches users until the
   owner taps Send. Applies to /broadcast, /mediabroadcast and the new
   /replybroadcast alike.

3. REPLY-TO-PREVIOUS-BROADCAST (update). Days later the owner can send an
   update threaded as a REPLY to the original broadcast post in each
   recipient's DM: new owner command /replybroadcast [id] (defaults to
   latest; unknown id lists recent IDs). The update is sent with
   reply_to_message_id = that recipient's stored message_id from
   broadcasts.json, and is recorded as a NEW broadcast entry (with a
   reply_to_bid marker) so it can itself be edited/deleted/pinned or
   replied to later. The reply flow also goes through the preview step.
   No auto-pin on replies either.

What does NOT change: /editbroadcast and /deletebroadcast keep working
(the broadcasts.json shape is unchanged; only an optional "reply_to_bid"
field is added on reply-broadcasts), the flood-wait retry, the plain-text
fallback on parse/entities errors, the 25/sec rate limit, and the fake
placeholder-ID skip. All owner-facing prompts/buttons stay Roman Urdu.

VPS-ONLY script, never GitHub. Run from /opt/bot (core.py + runtime.py
in ./). Verifies EVERY anchor in BOTH files first, then writes both.
Creates core.py.bak_broadcast + runtime.py.bak_broadcast BEFORE writing
(existing backups are kept, never overwritten). Idempotent: a 2nd run
prints [skip] and exits 0 without writing. Fail-safe: if any anchor is
not found exactly once, exits 1 and writes nothing. Markers:
# BROADCAST_PREVIEW_PIN_REPLY_NOV12 (in both files).
Deploy: run this ONE script, then `systemctl restart bot`.
"""
import os
import shutil
import sys

MARKER = "BROADCAST_PREVIEW_PIN_REPLY_NOV12"
CORE_TARGET = "core.py"
RT_TARGET = "runtime.py"
BACKUP_SUFFIX = ".bak_broadcast"

# ─── core.py ────────────────────────────────────────────────────────────────
CORE_CONST_ANCHOR = 'ST_MEDIABROADCAST_MSG  = "mediabroadcast_msg"'

CORE_CONST_ADD = r'''ST_MEDIABROADCAST_MSG  = "mediabroadcast_msg"
# BROADCAST_PREVIEW_PIN_REPLY_NOV12 - no auto-pin, preview before send, reply-to-previous broadcast
ST_BROADCAST_PREVIEW   = "broadcast_preview"    # broadcast preview - owner confirms draft before it goes to users
ST_REPLY_BROADCAST_MSG = "reply_broadcast_msg"  # /replybroadcast - next message is the update, sent as a reply to the old broadcast'''

CORE_RECORD_SIG_OLD = "def record_broadcast(messages, is_media=False):"
CORE_RECORD_SIG_NEW = "def record_broadcast(messages, is_media=False, reply_to_bid=None):"

CORE_RECORD_DICT_OLD = r'''    d["items"][bid] = {
        "sent_at": datetime.utcnow().isoformat(),
        "is_media": is_media,
        "messages": messages,  # [{"chat_id": tid, "message_id": mid}, ...]
    }'''

CORE_RECORD_DICT_NEW = r'''    _item = {
        "sent_at": datetime.utcnow().isoformat(),
        "is_media": is_media,
        "messages": messages,  # [{"chat_id": tid, "message_id": mid}, ...]
    }
    if reply_to_bid:
        # BROADCAST_PREVIEW_PIN_REPLY_NOV12: reply-broadcasts remember which
        # broadcast they replied to; normal broadcasts keep the old shape.
        _item["reply_to_bid"] = str(reply_to_bid)
    d["items"][bid] = _item'''

# ─── runtime.py: helpers + callback + commands (inserted before handle_message) ─
RT_HELPERS = r'''
# BROADCAST_PREVIEW_PIN_REPLY_NOV12 - broadcast: no auto-pin, preview before send, reply-to-previous.
# (1) A broadcast never pins itself in a recipient's DM anymore - pinning only
# happens when the owner explicitly orders it (/pinbroadcast or the Pin button).
# (2) A draft is shown back to the owner first (Send / Dobara likho / Cancel) -
# nothing goes to users until the owner taps Send.
# (3) /replybroadcast sends an update as a REPLY to a previous broadcast post
# in every recipient's DM (reply_to_message_id from broadcasts.json).

def _broadcast_draft_from_msg(msg):
    """Capture a broadcast draft (text/photo/video/forward + entities) into a
    plain dict. Stored in owner_edit_state so the preview step can show it back
    and the confirm step can send it - the original Message object is gone
    by then. Entities pass through untouched (bold/italic/links/premium emoji)."""
    if msg.photo:
        return {"kind": "photo", "file_id": msg.photo[-1].file_id,
                "caption": msg.caption or "", "caption_entities": list(msg.caption_entities or [])}
    if msg.video:
        return {"kind": "video", "file_id": msg.video.file_id,
                "caption": msg.caption or "", "caption_entities": list(msg.caption_entities or [])}
    if msg.text:
        return {"kind": "text", "text": msg.text or "", "entities": list(msg.entities or [])}
    return {"kind": "forward", "from_chat_id": msg.chat_id, "message_id": msg.message_id}


async def _broadcast_send_one(context, draft, tid, plain=False, reply_to_mid=None):
    """Send one stored broadcast draft to one recipient. Same content rules as
    the old inline _do_send: entities pass through; plain=True strips HTML tags
    and drops entities (parse-error fallback). reply_to_mid: if given, the send
    is a reply to that message in the recipient's DM."""
    kind = draft.get("kind")
    kw = {}
    if reply_to_mid:
        kw["reply_to_message_id"] = int(reply_to_mid)
    if kind == "photo":
        cap = re.sub(r"<[^>]+>", "", draft.get("caption") or "") if plain else (draft.get("caption") or "")
        cap_ents = None if plain else (draft.get("caption_entities") or None)
        return await context.bot.send_photo(tid, photo=draft["file_id"], caption=cap, caption_entities=cap_ents, **kw)
    if kind == "video":
        cap = re.sub(r"<[^>]+>", "", draft.get("caption") or "") if plain else (draft.get("caption") or "")
        cap_ents = None if plain else (draft.get("caption_entities") or None)
        return await context.bot.send_video(tid, video=draft["file_id"], caption=cap, caption_entities=cap_ents, **kw)
    if kind == "text":
        txt = re.sub(r"<[^>]+>", "", draft.get("text") or "") if plain else (draft.get("text") or "")
        txt_ents = None if plain else (draft.get("entities") or None)
        return await context.bot.send_message(tid, txt, entities=txt_ents, **kw)
    return await context.bot.forward_message(tid, from_chat_id=draft["from_chat_id"], message_id=draft["message_id"], **kw)


async def _broadcast_execute(context, draft, targets, reply_to=None, status_msg=None):
    """Send a stored draft to every target with the standard broadcast resilience:
    RetryAfter -> sleep once + retry that user; BadRequest parse/entities -> one
    plain-text retry; Forbidden/blocked keywords -> blocked count; 25/sec rate
    limit (sleep 1s every 25 sends); progress edit every 500 sends when a
    status_msg is given. reply_to: optional {chat_id: message_id} map - each
    send goes as a reply to that recipient's message. Returns
    (ok, fail, blocked, sent_messages)."""
    ok = fail = blocked = 0
    sent_messages = []
    for i, tid in enumerate(targets):
        sent = None
        try:
            try:
                sent = await _broadcast_send_one(context, draft, tid, reply_to_mid=(reply_to or {}).get(tid))
            except RetryAfter as e_flood:
                wait_s = float(getattr(e_flood, "retry_after", 3)) + 1
                logger.warning(f"Broadcast flood-wait: sleeping {wait_s}s (tid={tid})")
                await asyncio.sleep(wait_s)
                sent = await _broadcast_send_one(context, draft, tid, reply_to_mid=(reply_to or {}).get(tid))
            except BadRequest as e_bad:
                err_str = str(e_bad).lower()
                if "parse" in err_str or "entities" in err_str:
                    sent = await _broadcast_send_one(context, draft, tid, plain=True, reply_to_mid=(reply_to or {}).get(tid))
                else:
                    raise
            ok += 1
            if sent is not None:
                sent_messages.append({"chat_id": tid, "message_id": sent.message_id})
        except Exception as e:
            err_str = str(e).lower()
            if isinstance(e, Forbidden) or any(x in err_str for x in ("deactivated", "deleted", "blocked", "bot was kicked", "user not found", "chat not found", "forbidden")):
                blocked += 1
            else:
                fail += 1
                logger.error(f"Broadcast send failed for {tid}: {e}")
        if (i + 1) % 25 == 0:
            await asyncio.sleep(1)
        if status_msg is not None and (i + 1) % 500 == 0:
            try:
                await status_msg.edit_text(f"⏳ Progress: {i+1}/{len(targets)} users done...")
            except Exception:
                pass
    return ok, fail, blocked, sent_messages


def _broadcast_preview_kb():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Send karo", callback_data="bc:send"),
        InlineKeyboardButton("✏️ Dobara likho", callback_data="bc:rewrite"),
    ], [
        InlineKeyboardButton("❌ Cancel karo", callback_data="bc:cancel"),
    ]])


async def _broadcast_show_preview(context, uid, draft, targets_count, reply_to_bid=None):
    """Show the draft back to the owner EXACTLY as recipients will see it (same
    send path, same entities), then the Send / Rewrite / Cancel buttons.
    Nothing is sent to any user here."""
    pv_ok = True
    try:
        if draft.get("kind") == "photo":
            await context.bot.send_photo(uid, photo=draft["file_id"], caption=draft.get("caption") or "", caption_entities=draft.get("caption_entities") or None)
        elif draft.get("kind") == "video":
            await context.bot.send_video(uid, video=draft["file_id"], caption=draft.get("caption") or "", caption_entities=draft.get("caption_entities") or None)
        elif draft.get("kind") == "text":
            await context.bot.send_message(uid, draft.get("text") or "", entities=draft.get("entities") or None)
        else:
            await context.bot.forward_message(uid, from_chat_id=draft["from_chat_id"], message_id=draft["message_id"])
    except Exception as e:
        pv_ok = False
        logger.warning(f"Broadcast preview send failed: {e}")
    head = "👀 <b>Preview - yehi message users ko jayega</b>\n\n"
    if not pv_ok:
        head += "⚠️ Preview copy nahi bhej saka (draft mein masla ho sakta hai) - phir bhi Send/Cancel kar sakte ho.\n\n"
    if reply_to_bid:
        head += (f"↩️ Ye <b>Broadcast {reply_to_bid}</b> ka reply ban kar jayega "
                 f"(har DM mein purani post ke neeche).\n\n")
    head += (f"📩 <b>{targets_count} users</b> ko jayega.\n\n"
             f"Check karo - sab theek hai to <b>Send karo</b> dabao, warna "
             f"<b>Dobara likho</b> ya <b>Cancel karo</b>.")
    try:
        await context.bot.send_message(uid, head, parse_mode="HTML", reply_markup=_broadcast_preview_kb())
    except Exception as e:
        logger.warning(f"Broadcast preview buttons failed: {e}")


async def _broadcast_pin_all(context, bid):
    """Pin a stored broadcast in every recipient's DM. Returns (ok, fail, total);
    total is -1 when the broadcast id is not found. One failure never aborts
    the rest (bot blocked, message deleted, etc. just count as fail)."""
    d = load_broadcasts()
    rec = (d.get("items", {}) or {}).get(str(bid))
    if not rec:
        return 0, 0, -1
    messages = rec.get("messages", []) or []
    ok = fail = 0
    for i, m in enumerate(messages):
        try:
            await context.bot.pin_chat_message(m["chat_id"], m["message_id"], disable_notification=True)
            ok += 1
        except Exception as e:
            fail += 1
            logger.warning(f"pinbroadcast: could not pin {m} - {e}")
        if (i + 1) % 25 == 0:
            await asyncio.sleep(1)
    return ok, fail, len(messages)
'''

RT_CALLBACK_COMMANDS = r'''

async def _bc_confirm_send(query, context):
    """'Send karo' on a broadcast preview: send the stored draft to all targets,
    record it (reply_to_bid included for reply-broadcasts), and replace the
    preview message with the Done summary + Pin button."""
    uid = query.from_user.id
    si = owner_edit_state.get(uid, {}) or {}
    if si.get("state") != ST_BROADCAST_PREVIEW:
        try: await query.edit_message_text("⚠️ Preview expire ho gaya - dobara /broadcast ya /replybroadcast chalao.")
        except Exception: pass
        return
    draft = si.get("draft") or {}
    targets = si.get("targets", []) or []
    reply_to = si.get("reply_to") or {}
    reply_to_bid = si.get("reply_to_bid")
    is_media = bool(si.get("is_media"))
    if not draft or not targets:
        owner_edit_state[uid] = {"state": None}
        try: await query.edit_message_text("⚠️ Draft nahi mila - dobara /broadcast chalao.")
        except Exception: pass
        return
    owner_edit_state[uid] = {"state": None}
    try:
        await query.edit_message_text(f"⏳ Sending to {len(targets)} users...")
    except Exception:
        pass
    ok, fail, blocked, sent_messages = await _broadcast_execute(
        context, draft, targets, reply_to=reply_to, status_msg=query.message)
    bid = record_broadcast(sent_messages, is_media=is_media, reply_to_bid=reply_to_bid)
    reply_note = f"\n↩️ Ye Broadcast {reply_to_bid} ka reply ban kar gaya." if reply_to_bid else ""
    summary = (
        f"📢 <b>Broadcast Done</b> (ID: <code>{bid}</code>){reply_note}\n"
        f"✅ Sent: {ok} | 🚫 Blocked/Deleted: {blocked} | ❌ Failed: {fail}\n\n"
        f"Galti ho gayi ho to:\n"
        f"<code>/editbroadcast {bid}</code> - sab ki DM me edit karo\n"
        f"<code>/deletebroadcast {bid}</code> - sab ki DM se delete karo\n"
        f"<code>/pinbroadcast {bid}</code> - sab ki DM me pin karo\n"
        f"(ID chhod kar bhi chala sakte ho - khud latest broadcast pakar lega)"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📌 Pin karo", callback_data=f"bc:pin:{bid}")]])
    try:
        await query.edit_message_text(summary, parse_mode="HTML", reply_markup=kb)
    except Exception:
        try:
            await context.bot.send_message(uid, summary, parse_mode="HTML", reply_markup=kb)
        except Exception as e:
            logger.warning(f"Broadcast done summary failed: {e}")


async def cb_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Broadcast preview / pin callbacks (callback_data 'bc:...'). Owner-only.
    bc:send - send the previewed draft to all targets.
    bc:rewrite - back to the draft state for a new message.
    bc:cancel - abort, nothing sent.
    bc:pin:<bid> - pin the stored broadcast in every recipient's DM."""
    query = update.callback_query
    uid = query.from_user.id if query.from_user else None
    data = query.data or ""
    if uid not in OWNER_IDS:
        try: await query.answer("Owner only.", show_alert=True)
        except Exception: pass
        return
    try: await query.answer()
    except Exception: pass
    if data == "bc:send":
        await _bc_confirm_send(query, context)
        return
    if data == "bc:rewrite":
        si = owner_edit_state.get(uid, {}) or {}
        if si.get("state") != ST_BROADCAST_PREVIEW:
            try: await query.edit_message_text("⚠️ Preview expire ho gaya - dobara /broadcast chalao.")
            except Exception: pass
            return
        ret = si.get("return_state") or ST_BROADCAST_MSG
        owner_edit_state[uid] = {"state": ret, "targets": si.get("targets", []),
                                 "broadcast_id": si.get("broadcast_id"),
                                 "reply_to": si.get("reply_to", {}),
                                 "is_media": si.get("is_media", False)}
        try:
            await query.edit_message_text(
                "✏️ <b>Dobara likho</b>\n\nAb naya broadcast message bhejo (text, photo, ya video caption ke saath).\n\n"
                "💡 Bold/italic/links aur premium emoji seedha Telegram ke apne formatting/emoji "
                "se laga kar bhejein - jo bhi type karein wahi sab users tak jayega.",
                parse_mode="HTML")
        except Exception:
            pass
        return
    if data == "bc:cancel":
        owner_edit_state[uid] = {"state": None}
        try: await query.edit_message_text("❌ Cancel kar diya - kuch nahi bheja gaya.")
        except Exception: pass
        return
    if data.startswith("bc:pin:"):
        bid = data.split(":", 2)[2].strip()
        ok, fail, total = await _broadcast_pin_all(context, bid)
        if total < 0:
            try: await query.edit_message_text(f"⚠️ Broadcast {bid} nahi mila - /listbroadcasts se ID check karo.")
            except Exception: pass
            return
        try:
            await query.edit_message_text(
                f"📌 <b>Broadcast {bid} Pinned</b>\n"
                f"✅ Pinned: {ok} | ⚠️ Nahi ho saka (deleted/blocked): {fail}",
                parse_mode="HTML")
        except Exception:
            pass
        return


@owner_only
async def cmd_pinbroadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pin a sent broadcast in every recipient's DM. Usage: /pinbroadcast [id] - id optional, defaults to latest."""
    arg_id = context.args[0].strip() if context.args else ""
    bid, rec = _resolve_broadcast_id(arg_id)
    if not rec:
        d = load_broadcasts()
        ids = sorted((d.get("items", {}) or {}).keys(), key=lambda k: int(k), reverse=True)[:5]
        hint = ("Recent: " + ", ".join(f"<code>{i}</code>" for i in ids)) if ids else "Abhi tak koi broadcast nahi hai."
        await update.message.reply_text(
            "⚠️ Koi broadcast nahi mila" + (f" ID <code>{arg_id}</code> ke saath." if arg_id else " abhi tak.") +
            f"\n{hint}",
            parse_mode="HTML")
        return
    status = await update.message.reply_text(f"⏳ Pinning broadcast {bid} in {len(rec.get('messages', []))} DMs...")
    ok, fail, total = await _broadcast_pin_all(context, bid)
    await status.edit_text(
        f"📌 <b>Broadcast {bid} Pinned</b>\n"
        f"✅ Pinned: {ok} | ⚠️ Nahi ho saka (deleted/blocked): {fail}",
        parse_mode="HTML")


@owner_only
async def cmd_replybroadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send an update as a REPLY to a previous broadcast in every recipient's DM.
    Usage: /replybroadcast [id] - id optional, defaults to the latest broadcast."""
    arg_id = context.args[0].strip() if context.args else ""
    bid, rec = _resolve_broadcast_id(arg_id)
    if not rec:
        d = load_broadcasts()
        ids = sorted((d.get("items", {}) or {}).keys(), key=lambda k: int(k), reverse=True)[:5]
        hint = ("Recent broadcasts:\n" + "\n".join(f"  • <code>{i}</code>" for i in ids)) if ids else "Abhi tak koi broadcast nahi hai."
        await update.message.reply_text(
            "⚠️ Koi broadcast nahi mila" + (f" ID <code>{arg_id}</code> ke saath." if arg_id else " abhi tak.") +
            f"\n\n{hint}\n\nSahi ID ke saath dobara chalao: <code>/replybroadcast ID</code>",
            parse_mode="HTML")
        return
    messages = rec.get("messages", []) or []
    reply_to = {}
    for m in messages:
        if isinstance(m, dict) and m.get("chat_id") is not None and m.get("message_id") is not None:
            try: reply_to[int(m["chat_id"])] = int(m["message_id"])
            except (TypeError, ValueError): continue
    targets = sorted(reply_to.keys())
    if not targets:
        await update.message.reply_text(f"⚠️ Broadcast {bid} mein koi DM nahi mila (sab delete/block ho chuke).")
        return
    uid = update.effective_user.id
    owner_edit_state[uid] = {"state": ST_REPLY_BROADCAST_MSG, "broadcast_id": bid,
                             "reply_to": reply_to, "targets": targets}
    when = (rec.get("sent_at", "") or "")[:16].replace("T", " ")
    kind = "media" if rec.get("is_media") else "text"
    await update.message.reply_text(
        f"↩️ <b>Reply to Broadcast {bid}</b> ({len(targets)} DMs, {kind}, {when} UTC)\n\n"
        f"Ab update message bhejo (text, photo, ya video caption ke saath).\n"
        f"Ye har recipient ki DM mein us purani broadcast post ke <b>reply</b> mein jayega.\n\n"
        f"Pehle preview dikhaunga - Send karo tab hi jayega.\n\n"
        f"💡 Bold/italic/links aur premium emoji seedha Telegram ke apne formatting/emoji "
        f"se laga kar bhejein - jo bhi type karein wahi sab users tak jayega.\n\n"
        f"Cancel karne ke liye /cancel.",
        parse_mode="HTML")
'''

# ─── runtime.py: state-branch replacements ───────────────────────────────────
RT_BC_MSG_NEW = r'''        elif state == ST_BROADCAST_MSG:
            # PREVIEW (2026-11-12): draft ko seedha users ko mat bhejo - pehle owner
            # ko preview dikhao (Send / Dobara likho / Cancel). Send sirf "Send karo"
            # dabane par hoga (cb_broadcast, bc:send). Auto-pin yahan se hata diya.
            targets = si.get("targets", [])
            draft = _broadcast_draft_from_msg(msg)
            owner_edit_state[uid] = {"state": ST_BROADCAST_PREVIEW, "targets": targets,
                                     "draft": draft, "return_state": ST_BROADCAST_MSG,
                                     "is_media": bool(msg.photo or msg.video)}
            await _broadcast_show_preview(context, uid, draft, len(targets))
            return

'''

RT_MEDIA_NEW = r'''        elif state == ST_MEDIABROADCAST_MSG:
            # Validate FIRST - only store the draft after we confirm valid media
            if not (msg.photo or msg.video):
                await msg.reply_text(
                    "⚠️ Sirf photo ya video bhejain caption ke saath.\n"
                    "Text-only support nahi hai is command mein.\n\n"
                    "Dobara photo/video bhejain ya /cancel se cancel karein."
                ); return
            # Valid media - preview dikhao; send sirf "Send karo" par hoga.
            # Auto-pin yahan se bhi hata diya (pin sirf /pinbroadcast se).
            d = load_users_dict()
            # FIX: skip fake placeholder IDs from the old data-loss recovery - see
            # the matching note in ST_BROADCAST_PICK above.
            targets = [int(k) for k, v in d.items() if not v.get("_placeholder")]
            draft = _broadcast_draft_from_msg(msg)
            owner_edit_state[uid] = {"state": ST_BROADCAST_PREVIEW, "targets": targets,
                                     "draft": draft, "return_state": ST_MEDIABROADCAST_MSG,
                                     "is_media": True}
            await _broadcast_show_preview(context, uid, draft, len(targets))
            return

        elif state == ST_REPLY_BROADCAST_MSG:
            # Owner ne /replybroadcast ke baad update message bheja - pehle preview
            # dikhao; send sirf "Send karo" dabane par hoga (cb_broadcast, bc:send).
            bid = si.get("broadcast_id")
            reply_to = si.get("reply_to", {})
            targets = si.get("targets", [])
            if not bid or not targets:
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text("⚠️ Reply wala broadcast nahi mila - dobara /replybroadcast chalao."); return
            draft = _broadcast_draft_from_msg(msg)
            owner_edit_state[uid] = {"state": ST_BROADCAST_PREVIEW, "targets": targets,
                                     "draft": draft, "return_state": ST_REPLY_BROADCAST_MSG,
                                     "is_media": bool(msg.photo or msg.video),
                                     "reply_to": reply_to, "reply_to_bid": bid}
            await _broadcast_show_preview(context, uid, draft, len(targets), reply_to_bid=bid)
            return

'''

RT_PREVIEW_BRANCH = r'''        elif state == ST_BROADCAST_PREVIEW:
            # Preview khula hai - message se kuch send nahi hota; buttons use karo.
            await msg.reply_text(
                "👀 Preview khula hai - abhi kuch send nahi hua.\n\n"
                "Neeche wale buttons se karo:\n"
                "✅ <b>Send karo</b> - users ko bhej do\n"
                "✏️ <b>Dobara likho</b> - naya message likho\n"
                "❌ <b>Cancel karo</b> - kuch mat bhejo",
                parse_mode="HTML"); return
'''

RT_HANDLE_ANCHOR = "async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):"
RT_BC_MSG_START = "        elif state == ST_BROADCAST_MSG:"
RT_BC_MSG_END = "        elif state == ST_EDIT_BROADCAST_MSG:"
RT_MEDIA_START = "        elif state == ST_MEDIABROADCAST_MSG:"
RT_MEDIA_END = "        if state == ST_XEM_BULK:"
RT_SETKOLOWNER_ANCHOR = "    # /setkolowner multi-step state handler"
RT_CB_REG_ANCHOR = "    app.add_handler(CallbackQueryHandler(button_callback))"
RT_CB_REG_NEW = '    app.add_handler(CallbackQueryHandler(cb_broadcast, pattern=r"^bc:"))\n    app.add_handler(CallbackQueryHandler(button_callback))'
RT_CMD_REG_ANCHOR = '    app.add_handler(CommandHandler("listbroadcasts",  cmd_listbroadcasts))'
RT_CMD_REG_NEW = ('    app.add_handler(CommandHandler("listbroadcasts",  cmd_listbroadcasts))\n'
                  '    app.add_handler(CommandHandler("pinbroadcast",   cmd_pinbroadcast))\n'
                  '    app.add_handler(CommandHandler("replybroadcast", cmd_replybroadcast))')


def find_target(name):
    for cand in (name, os.path.join("/opt/bot", name)):
        if os.path.exists(cand):
            return cand
    return None


def replace_once(src, old, new, label):
    if src.count(old) != 1:
        raise ValueError(f"{label}: anchor count={src.count(old)} (want 1)")
    return src.replace(old, new, 1)


def replace_span(src, start_marker, end_marker, replacement, label):
    """Replace src[start:end] where start is the start_marker line and end is the
    end_marker line (exclusive). Both markers must occur exactly once, start < end."""
    if src.count(start_marker) != 1:
        raise ValueError(f"{label}: start anchor count={src.count(start_marker)} (want 1)")
    if src.count(end_marker) != 1:
        raise ValueError(f"{label}: end anchor count={src.count(end_marker)} (want 1)")
    s = src.find(start_marker)
    e = src.find(end_marker, s + len(start_marker))
    if e <= s:
        raise ValueError(f"{label}: end anchor is not after start anchor")
    return src[:s] + replacement + src[e:]


def main():
    core_path = find_target(CORE_TARGET)
    rt_path = find_target(RT_TARGET)
    if core_path is None:
        print("[FAIL] core.py not found (run from /opt/bot)")
        return 1
    if rt_path is None:
        print("[FAIL] runtime.py not found (run from /opt/bot)")
        return 1
    with open(core_path, encoding="utf-8") as fh:
        core_src = fh.read()
    with open(rt_path, encoding="utf-8") as fh:
        rt_src = fh.read()
    core_done = MARKER in core_src
    rt_done = MARKER in rt_src
    if core_done and rt_done:
        print("[skip] broadcast preview/pin/reply already applied - nothing to do")
        return 0
    if core_done != rt_done:
        print("[FAIL] partial state: marker in one file only - check manually, nothing changed")
        return 1
    try:
        new_core = replace_once(core_src, CORE_CONST_ANCHOR, CORE_CONST_ADD, "core constants")
        new_core = replace_once(new_core, CORE_RECORD_SIG_OLD, CORE_RECORD_SIG_NEW, "record_broadcast signature")
        new_core = replace_once(new_core, CORE_RECORD_DICT_OLD, CORE_RECORD_DICT_NEW, "record_broadcast item")
        new_rt = replace_once(rt_src, RT_HANDLE_ANCHOR,
                              RT_HELPERS + RT_CALLBACK_COMMANDS + "\n" + RT_HANDLE_ANCHOR,
                              "helpers insert")
        new_rt = replace_span(new_rt, RT_BC_MSG_START, RT_BC_MSG_END, RT_BC_MSG_NEW, "ST_BROADCAST_MSG")
        new_rt = replace_span(new_rt, RT_MEDIA_START, RT_MEDIA_END, RT_MEDIA_NEW, "ST_MEDIABROADCAST_MSG")
        new_rt = replace_once(new_rt, RT_SETKOLOWNER_ANCHOR,
                              RT_PREVIEW_BRANCH + "\n" + RT_SETKOLOWNER_ANCHOR, "preview branch")
        new_rt = replace_once(new_rt, RT_CB_REG_ANCHOR, RT_CB_REG_NEW, "callback registration")
        new_rt = replace_once(new_rt, RT_CMD_REG_ANCHOR, RT_CMD_REG_NEW, "command registration")
    except ValueError as e:
        print(f"[FAIL] {e} - nothing changed")
        return 1
    if MARKER not in new_core or MARKER not in new_rt:
        print("[FAIL] marker missing after patch - nothing changed")
        return 1
    for path, new in ((core_path, new_core), (rt_path, new_rt)):
        bak = path + BACKUP_SUFFIX
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
            print(f"[ok] backup: {bak}")
        tmp = path + ".tmp_broadcast"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(new)
        os.replace(tmp, path)
    print("[done] broadcast preview/pin/reply applied to core.py + runtime.py")
    print("       (1) no auto-pin - /pinbroadcast or Pin button only")
    print("       (2) preview first - Send / Dobara likho / Cancel")
    print("       (3) /replybroadcast - update as a reply to the old post")
    return 0


if __name__ == "__main__":
    sys.exit(main())
