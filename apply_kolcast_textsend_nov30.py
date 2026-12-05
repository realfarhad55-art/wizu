#!/usr/bin/env python3
"""KOLCAST_TEXTSEND_NOV30 - KOL Broadcast: accept typed Send/Cancel/Rewrite.

BUG (user, Nov 30 ~08:41 PKT): the broadcast preview says "Use the buttons
below", but when the owner types "send" as a TEXT message the bot just
re-sends the same preview text - and that re-sent text has NO buttons
attached (the ST_KOLBROADCAST_PREVIEW branch replies without reply_markup).
So the owner sees "use the buttons" with no buttons anywhere, types "send"
again, and loops forever. Nothing is ever sent.

FIX:
1. The ST_KOLBROADCAST_PREVIEW branch now accepts typed words:
   "send" -> sends the broadcast (message-based confirm, same execute +
   record + summary as the button), "cancel" -> cancels,
   "rewrite" -> back to template state.
2. Any other text re-shows the preview note WITH the buttons attached
   (reply_markup=_kolbroadcast_preview_kb()), so the buttons are visible
   on the latest message too.

Usage: python3 apply_kolcast_textsend_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker KOLCAST_TEXTSEND_NOV30).
Backup: runtime.py.bak_KOLCAST_TEXTSEND_NOV30
"""
import sys, os, shutil

MARKER = "KOLCAST_TEXTSEND_NOV30"

# New message-based confirm (mirrors _kbc_confirm_send but for a text msg,
# not a callback query). Inserted right before cb_kolbroadcast.
FUNC = '''
async def _kbc_confirm_send_msg(msg, context):
    # KOLCAST_TEXTSEND_NOV30: same send as the Send button, but triggered
    # by typing "send". Uses msg.reply_text (no callback query to edit).
    uid = msg.from_user.id if msg.from_user else None
    si = owner_edit_state.get(uid, {}) or {}
    if si.get("state") != ST_KOLBROADCAST_PREVIEW:
        await msg.reply_text("⚠️ Preview expired - run /kolbroadcast again.")
        return
    draft = si.get("draft") or {}
    recipients = si.get("recipients", []) or []
    no_owner = si.get("no_owner", []) or []
    is_media = bool(si.get("is_media"))
    if not draft or not recipients:
        owner_edit_state[uid] = {"state": None}
        await msg.reply_text("⚠️ Draft not found - run /kolbroadcast again.")
        return
    owner_edit_state[uid] = {"state": None}
    status = None
    try:
        status = await msg.reply_text(f"⏳ Sending to {len(recipients)} KOL owners...")
    except Exception:
        pass
    ok, fail, blocked, sent_messages = await _kolbroadcast_execute(
        context, draft, recipients, status_msg=status)
    bid = record_broadcast(sent_messages, is_media=is_media)
    no_owner_note = ""
    if no_owner:
        shown_no = ", ".join("@" + _display_handle(c) for c in no_owner[:10])
        more = f" and {len(no_owner) - 10} more" if len(no_owner) > 10 else ""
        no_owner_note = f"\\n⚠️ No owner found (skipped): {shown_no}{more}"
    summary = (
        f"📢 <b>KOL Broadcast Done</b> (ID: <code>{bid}</code>)\\n"
        f"✅ Sent: {ok} | 🚫 Blocked / never started the bot: {blocked} | ❌ Failed: {fail}"
        f"{no_owner_note}\\n\\n"
        f"If something is wrong:\\n"
        f"<code>/editbroadcast {bid}</code> - edit in every DM (same text for all)\\n"
        f"<code>/deletebroadcast {bid}</code> - delete from every DM\\n"
        f"<code>/pinbroadcast {bid}</code> - pin in every DM\\n"
        f"(You can also run these without an ID - the latest broadcast is used.)"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📌 Pin", callback_data=f"kbc:pin:{bid}")]])
    try:
        await msg.reply_text(summary, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        logger.warning(f"KOL broadcast done summary failed: {e}")


'''

FUNC_ANCHOR = "async def cb_kolbroadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):"

OLD_BRANCH = '''        elif state == ST_KOLBROADCAST_PREVIEW:
            # Preview is open - nothing is sent from a message; use the buttons.
            await msg.reply_text(
                "👀 Preview is open - nothing has been sent yet.\\n\\n"
                "Use the buttons below:\\n"
                "✅ <b>Send</b> - send to all KOL owners\\n"
                "✏️ <b>Rewrite</b> - write a new template\\n"
                "❌ <b>Cancel</b> - send nothing",
                parse_mode="HTML"); return'''

NEW_BRANCH = '''        elif state == ST_KOLBROADCAST_PREVIEW:
            # KOLCAST_TEXTSEND_NOV30: accept typed send / cancel / rewrite
            # too (the buttons were not visible, so typing "send" looped
            # forever). Any other text re-shows the note WITH the buttons.
            _t = (msg.text or "").strip().lower()
            if _t == "send":
                await _kbc_confirm_send_msg(msg, context); return
            if _t == "cancel":
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text("❌ Cancelled - nothing was sent."); return
            if _t == "rewrite":
                _si = owner_edit_state.get(uid, {}) or {}
                owner_edit_state[uid] = {"state": ST_KOLBROADCAST_MSG,
                                         "kol_channels": _si.get("kol_channels"),
                                         "kol_custom": _si.get("kol_custom"),
                                         "kol_unknown": _si.get("kol_unknown", [])}
                await msg.reply_text(
                    "✏️ <b>Rewrite</b>\\n\\nSend the new template message (text, photo, or video with caption).\\n\\n"
                    "Use <code>{Username}</code> for the owner's username and "
                    "<code>{Channel}</code> for the channel name.",
                    parse_mode="HTML"); return
            await msg.reply_text(
                "👀 Preview is open - nothing has been sent yet.\\n\\n"
                "Use the buttons below, or just type <b>send</b>:\\n"
                "✅ <b>Send</b> - send to all KOL owners\\n"
                "✏️ <b>Rewrite</b> - write a new template\\n"
                "❌ <b>Cancel</b> - send nothing",
                parse_mode="HTML", reply_markup=_kolbroadcast_preview_kb()); return'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "runtime.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    n = s.count(FUNC_ANCHOR)
    if n != 1:
        print("SOME FAILED (func anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    n = s.count(OLD_BRANCH)
    if n != 1:
        print("SOME FAILED (preview branch anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(FUNC_ANCHOR, FUNC + FUNC_ANCHOR)
    s = s.replace(OLD_BRANCH, NEW_BRANCH)
    assert MARKER in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: KOL broadcast now accepts typed send/cancel/rewrite + buttons on retry" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
