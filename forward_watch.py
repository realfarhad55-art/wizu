# Forward Watch (Nov 17 2026).
# If a KOL channel got 30+ X alerts but never forwarded a WizardScan post
# to their own channel, the bot DMs the owner (Real) with Warn / Ignore.
# Warn -> bot DMs the KOL owner a polite English warning.
# Ignore -> channel is snoozed for 30 days, no more nagging.
# Check runs once a day. Forward detection uses the userbot: it reads the
# KOL channel's recent messages and looks for forwards from @WizardScan.
import asyncio
import json
import os
import time

FW_ALERT_THRESHOLD = 30
FW_CHECK_INTERVAL_HOURS = 24
FW_IGNORE_DAYS = 30
FW_STATE_FILE = "data/forward_watch.json"
FW_TARGET_CHANNEL = "WizardScan"

WARN_TEXT = (
    "Hello,\n\n"
    "The WizardScan team has noticed that your KOL channel is listed on "
    "WizardScan and you are receiving proper X alerts for your calls, but "
    "you are not forwarding our posts to your channel.\n\n"
    "If this continues, your channel will be removed from WizardScan.\n\n"
    "Thank you,\n"
    "WizardScan Team"
)


def _fw_state():
    try:
        with open(FW_STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _fw_save_state(d):
    try:
        os.makedirs(os.path.dirname(FW_STATE_FILE), exist_ok=True)
        tmp = FW_STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, FW_STATE_FILE)
    except Exception:
        pass


def _fw_alert_counts():
    """X alerts per channel, from sent_milestones (call_key -> set of X)."""
    try:
        import core as _core
        ms = getattr(_core, "sent_milestones", None) or {}
    except Exception:
        ms = {}
    counts = {}
    for k, v in (ms or {}).items():
        try:
            ch = str(k).rsplit("_", 1)[0].lower()
        except Exception:
            continue
        counts[ch] = counts.get(ch, 0) + len(v or [])
    return counts


async def _fw_channel_forwarded_wizardscan(channel):
    """True if the KOL channel has any recent forward from @WizardScan.
    Uses the shared userbot. Returns None when it cannot be checked."""
    try:
        ub = globals().get("userbot_client")
        if ub is None:
            return None
        target = str(channel or "").lstrip("@")
        if not target:
            return None
        count = 0
        async for m in ub.iter_messages(target, limit=60):
            count += 1
            try:
                fwd = getattr(m, "forward", None)
                if fwd is None:
                    continue
                # Telethon: forward.from_id / forward.chat
                src = None
                try:
                    src = getattr(fwd, "chat", None) or getattr(fwd, "from_id", None)
                except Exception:
                    src = None
                uname = ""
                try:
                    uname = (getattr(src, "username", "") or "").lower()
                except Exception:
                    uname = ""
                if uname == FW_TARGET_CHANNEL.lower():
                    return True
                # Fallback: forward origin title match
                try:
                    title = (getattr(src, "title", "") or "").lower()
                    if title == "wizardscan":
                        return True
                except Exception:
                    pass
            except Exception:
                continue
        # No forward found in the recent messages we could read.
        return False if count > 0 else None
    except Exception:
        return None


async def _fw_check_job(context):
    """Daily check. DM the owner for channels at 30+ alerts with no forwards."""
    try:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        import core as _core
        owners = {}
        try:
            owners = _core.load_kol_owners() or {}
        except Exception:
            owners = {}
        counts = _fw_alert_counts()
        # Only channels CURRENTLY tracked — removed channels keep their
        # old milestones in history, but must never alert again.
        try:
            _tracked = {str(c).lstrip("@").lower() for c in _core.load_channels()}
            counts = {ch: n for ch, n in counts.items() if ch in _tracked}
        except Exception:
            pass
        st = _fw_state()
        now = time.time()
        warned = st.get("warned", {})
        ignored = st.get("ignored", {})
        for ch, n in sorted(counts.items(), key=lambda kv: -kv[1]):
            if n < FW_ALERT_THRESHOLD:
                continue
            if ignored.get(ch, 0) > now:
                continue
            if warned.get(ch, 0) > now - 7 * 86400:
                continue
            fwd = await _fw_channel_forwarded_wizardscan(ch)
            if fwd is not False:
                continue
            # No forwards found -> DM the owner.
            try:
                kb = InlineKeyboardMarkup([[
                    InlineKeyboardButton("⚠️ Warn", callback_data=f"fw_warn:{ch}"),
                    InlineKeyboardButton("🙈 Ignore", callback_data=f"fw_ignore:{ch}"),
                ]])
                text = (
                    f"⚠️ <b>Forward Alert</b>\n\n"
                    f"@{ch} has received <b>{n} X alerts</b> but has not "
                    f"forwarded any of our posts to their channel."
                )
                for oid in (6018602211,):  # only @yowziuh (userbot 1)
                    try:
                        await context.bot.send_message(
                            oid, text, parse_mode="HTML", reply_markup=kb)
                    except Exception:
                        pass
                warned[ch] = now
                st["warned"] = warned
                _fw_save_state(st)
            except Exception:
                pass
    except Exception:
        pass


async def _fw_callback(update, context):
    """Warn / Ignore buttons on the owner's forward-alert DM."""
    try:
        q = update.callback_query
        if not q or not q.data:
            return
        data = q.data
        if not data.startswith("fw_"):
            return
        try:
            await q.answer()
        except Exception:
            pass
        kind, ch = data.split(":", 1)
        ch = (ch or "").strip().lower()
        st = _fw_state()
        now = time.time()
        if kind == "fw_ignore":
            ignored = st.get("ignored", {})
            ignored[ch] = now + FW_IGNORE_DAYS * 86400
            st["ignored"] = ignored
            _fw_save_state(st)
            try:
                await q.edit_message_text(
                    f"🙈 Ignored @{ch} — no more forward alerts for {FW_IGNORE_DAYS} days.")
            except Exception:
                pass
            return
        if kind == "fw_warn":
            # Send the warning DM to the KOL owner (kol_owners.json).
            sent = False
            try:
                import core as _core
                owner_id = (_core.load_kol_owners() or {}).get(ch)
                owner_id = int(owner_id) if owner_id is not None else None
            except Exception:
                owner_id = None
            if owner_id:
                try:
                    await context.bot.send_message(owner_id, WARN_TEXT)
                    sent = True
                except Exception:
                    sent = False
            warned = st.get("warned", {})
            warned[ch] = now
            st["warned"] = warned
            _fw_save_state(st)
            try:
                await q.edit_message_text(
                    f"⚠️ Warning sent to @{ch} owner."
                    if sent else
                    f"⚠️ Could not DM @{ch} owner (no owner ID on file).")
            except Exception:
                pass
            return
    except Exception:
        pass


def register_forward_watch(app, job_queue=None):
    """Register the daily check + Warn/Ignore callbacks."""
    try:
        from telegram.ext import CallbackQueryHandler
        app.add_handler(CallbackQueryHandler(_fw_callback, pattern=r"^fw_(warn|ignore):"))
    except Exception:
        pass
    try:
        jq = job_queue
        if jq is None and app is not None:
            jq = getattr(app, "job_queue", None)
        if jq is not None:
            jq.run_repeating(_fw_check_job,
                             interval=FW_CHECK_INTERVAL_HOURS * 3600,
                             first=3600)
    except Exception:
        pass
# FWATCH_FIX_NOV17
