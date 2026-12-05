# ===== runtime.py — Userbot login, force-join, handle_message, wizards (/fixx), buybot, main() =====
# Loaded by bot.py into ONE shared namespace (no imports needed between pieces).


@owner_only
async def cmd_userbotlogin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global _login_client, _userbot_login
    if not OWNER_API_ID or not OWNER_API_HASH:
        await update.message.reply_text("❌ OWNER_API_ID or OWNER_API_HASH not set."); return
    if userbot_client:
        try: me = await userbot_client.get_me(); await update.message.reply_text(f"✅ Already connected: @{me.username}"); return
        except Exception: pass
    phone = context.args[0].strip() if context.args else OWNER_PHONE
    if not phone: await update.message.reply_text("Usage: /userbotlogin +1234567890"); return
    await _send_otp_now(update, phone)

@owner_only
async def cmd_userbotresend(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = context.args[0].strip() if context.args else (_userbot_login.get("phone") or OWNER_PHONE)
    _userbot_login.clear(); await _send_otp_now(update, phone)

@owner_only
async def cmd_userbotlogout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global userbot_client
    if not userbot_client: await update.message.reply_text("⚠️ Not connected."); return
    await userbot_client.disconnect(); userbot_client = None
    try: os.remove(USERBOT_SESSION_FILE)
    except Exception: pass
    await update.message.reply_text("✅ Userbot disconnected.")

async def _register_realtime_after_login(update=None, bot=None):
    """FIX (2026-10-07): after a manual userbot login (/userbotlogin OTP, 2FA,
    /qrlogin, /reconnectuserbot) the Telethon realtime handlers (new-post +
    deleted-post events) were NEVER registered — they only got registered at
    process startup or when the watchdog saw a lost connection. Result: calls
    tracked only by slow polling and no deleted-post DM until the next redeploy."""
    try:
        b = bot
        if b is None and update is not None:
            try: b = update.message.get_bot()
            except Exception: b = None
        b = b or _bot_ref
        if b is None or not userbot_client:
            return
        await setup_realtime_monitoring(b)
        logger.info("✅ Realtime monitoring registered after userbot login")
    except Exception as e:
        logger.warning(f"register realtime after login failed: {e}")

@owner_only
async def cmd_reconnectuserbot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Reconnect userbot using saved SESSION_STRING — no OTP needed."""
    global userbot_client
    await update.message.reply_text("⏳ Userbot reconnect ho raha hai SESSION_STRING se...")
    try:
        if userbot_client:
            try: await userbot_client.disconnect()
            except Exception: pass
            userbot_client = None
        await init_userbot()
        if userbot_client:
            await _register_realtime_after_login(update=update, bot=context.bot)
            me = await userbot_client.get_me()
            await update.message.reply_text(f"✅ Userbot reconnect ho gaya: @{me.username}\n\nAb premium emojis kaam karein ge.")
        else:
            await update.message.reply_text(
                "❌ Reconnect fail hua.\n\n"
                "SESSION_STRING Replit Secrets mein check karo ya /userbotlogin se login karo.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {e}")

@owner_only
async def cmd_forceupdateposts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Manually force-update posts 135 (trending), 136 (leaderboard), 134 (champions), 3560+3562 (new trending)."""
    msg = await update.message.reply_text("⏳ Posts 135/136/134/3560/3562 update ho rahe hain...")
    results = []
    try:
        ok = await _update_trending_with_premium_emojis(context.bot)
        results.append(f"📊 Post 135 (Trending): {'✅ Updated' if ok else '❌ Failed'}")
    except Exception as e:
        results.append(f"📊 Post 135 (Trending): ❌ {e}")
    try:
        ok = await _update_leaderboard_with_premium_emojis(context.bot)
        results.append(f"🏆 Post 136 (Leaderboard): {'✅ Updated' if ok else '❌ Failed'}")
    except Exception as e:
        results.append(f"🏆 Post 136 (Leaderboard): ❌ {e}")
    try:
        ok = await _update_champions_with_premium_emojis(context.bot)
        results.append(f"🔮 Post 134 (Champions): {'✅ Updated' if ok else '❌ Failed'}")
    except Exception as e:
        results.append(f"🔮 Post 134 (Champions): ❌ {e}")
    try:
        res2 = await _update_trending2_posts(context.bot)
        ok1  = res2.get(POST_TRENDING_1, False)
        ok2  = res2.get(POST_TRENDING_2, False)
        results.append(f"📈 Post {POST_TRENDING_1} (SOL/ETH/BSC): {'✅ Updated' if ok1 else '❌ Failed'}")
        results.append(f"📈 Post {POST_TRENDING_2} (RH/BASE/TON): {'✅ Updated' if ok2 else '❌ Failed'}")
    except Exception as e:
        results.append(f"📈 Posts {POST_TRENDING_1}/{POST_TRENDING_2}: ❌ {e}")
    await msg.edit_text(
        "📡 <b>Force Update Complete:</b>\n\n" + "\n".join(results),
        parse_mode="HTML"
    )

@owner_only
async def cmd_markseen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mark all current posts in all tracked channels as seen (prevents old post tracking)."""
    msg = await update.message.reply_text("⏳ Sabhi tracked channels ki existing posts mark ho rahi hain...")
    channels = load_channels()
    total = 0
    for ch in channels:
        try:
            posts = await fetch_channel_posts(ch)
            for post in posts:
                seen_message_ids[ch].add(post["id"])
            total += len(posts)
        except Exception as e:
            logger.warning(f"markseen failed for @{ch}: {e}")
    _save_seen()
    await msg.edit_text(
        f"✅ <b>Done!</b>\n\n{len(channels)} channels mein {total} posts mark ho gayi hain.\n"
        f"Ab sirf naye posts track honge.",
        parse_mode="HTML"
    )

@owner_only
async def cmd_userbotcheck(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not userbot_client: await update.message.reply_text("❌ Userbot not connected."); return
    try:
        me = await userbot_client.get_me()
        await update.message.reply_text(f"✅ Userbot: @{me.username} ({me.id})")
    except Exception as e: await update.message.reply_text(f"❌ Error: {e}")

@owner_only
async def cmd_qrlogin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """QR code login — no OTP needed. Scan with Telegram app."""
    global userbot_client
    if not OWNER_API_ID or not OWNER_API_HASH:
        await update.message.reply_text("❌ USERBOT_API_ID/HASH not set."); return
    if userbot_client:
        try:
            me = await userbot_client.get_me()
            await update.message.reply_text(f"✅ Already connected: @{me.username}"); return
        except Exception: pass

    msg = await update.message.reply_text(
        "📲 <b>QR Code Login shuru ho raha hai...</b>\n\n"
        "Abhi aapke Telegram par QR code aayega.\n"
        "Telegram → Settings → Devices → Link Desktop Device → Scan karo",
        parse_mode="HTML"
    )
    asyncio.create_task(_qrlogin_task(update.effective_chat.id, msg.message_id, context))

async def _qrlogin_task(chat_id, status_msg_id, context):
    global userbot_client
    import base64, time
    from datetime import datetime
    bot = context.bot
    link_msg_id = None
    client = None
    try:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
        from telethon.tl.functions.auth import ExportLoginTokenRequest, AcceptLoginTokenRequest
        from telethon.tl.types import auth as tl_auth

        client = TelegramClient(StringSession(), OWNER_API_ID, OWNER_API_HASH)
        await client.connect()

        attempt = 0
        while True:
            attempt += 1
            try:
                result = await client(ExportLoginTokenRequest(
                    api_id=OWNER_API_ID, api_hash=OWNER_API_HASH, except_ids=[]
                ))
            except Exception as e:
                await bot.send_message(chat_id, f"❌ Error: {e}")
                await client.disconnect(); return

            if isinstance(result, tl_auth.LoginTokenMigrateTo):
                await client._switch_dc(result.dc_id)
                try: await client(AcceptLoginTokenRequest(token=result.token))
                except Exception: pass
                continue

            if isinstance(result, tl_auth.LoginTokenSuccess):
                break

            token_b64 = base64.urlsafe_b64encode(result.token).decode()
            tg_link   = f"tg://login?token={token_b64}"
            exp       = result.expires
            exp_ts    = exp.timestamp() if isinstance(exp, datetime) else float(exp)

            text = (
                f"🔑 <b>Login Link — {attempt}. Koshish</b>\n\n"
                "👇 <b>PHONE PAR YEH LINK TAP KARO:</b>\n\n"
                f"<a href='{tg_link}'>✅ TAP HERE TO LOGIN</a>\n\n"
                "Tap karte hi Telegram ek popup dikhayega:\n"
                "<b>\"Allow login? Confirm\"</b> — Confirm dabao, ho gaya!\n\n"
                f"⏳ <i>Auto-renew hoga — koi rush nahi</i>"
            )
            try:
                if link_msg_id:
                    await bot.edit_message_text(chat_id=chat_id, message_id=link_msg_id,
                                                text=text, parse_mode="HTML",
                                                disable_web_page_preview=True)
                else:
                    sent = await bot.send_message(chat_id, text, parse_mode="HTML",
                                                  disable_web_page_preview=True)
                    link_msg_id = sent.message_id
            except Exception: pass

            # Poll until scanned or expired
            scanned = False
            while time.time() < exp_ts - 1:
                await asyncio.sleep(2)
                try:
                    chk = await client(ExportLoginTokenRequest(
                        api_id=OWNER_API_ID, api_hash=OWNER_API_HASH, except_ids=[]
                    ))
                    if isinstance(chk, tl_auth.LoginTokenSuccess):
                        scanned = True; break
                    if isinstance(chk, tl_auth.LoginTokenMigrateTo):
                        await client._switch_dc(chk.dc_id)
                        try:
                            r2 = await client(AcceptLoginTokenRequest(token=chk.token))
                            if hasattr(r2, 'user'): scanned = True; break
                        except Exception: pass
                except Exception: pass
            if scanned: break

        # ── Success ──
        me = await client.get_me()
        session_str = client.session.save()
        userbot_client = client
        save_userbot_session(session_str)
        await _register_realtime_after_login(bot=bot)

        try:
            if link_msg_id: await bot.delete_message(chat_id, link_msg_id)
        except Exception: pass

        await bot.send_message(
            chat_id,
            f"✅ <b>Login ho gaya!</b> @{me.username or me.first_name}\n\n"
            f"🎉 Userbot active — premium emojis ON!\n\n"
            f"📋 <b>SESSION_STRING copy karo (Replit → Secrets mein save karo):</b>\n\n"
            f"<code>{session_str}</code>",
            parse_mode="HTML"
        )
        logger.info(f"✅ QR/Link Login success: @{me.username}")

    except Exception as e:
        logger.error(f"qrlogin task error: {e}")
        try: await bot.send_message(chat_id, f"❌ Login failed: {e}")
        except Exception: pass
        if client:
            try: await client.disconnect()
            except Exception: pass

LOGIN_STATE_FILE  = _dp("login_state.json")   # persists phone + hash across restarts
LOGIN_SESSION_NAME = "temp_login"        # SQLite session file (not StringSession)

def _save_login_state(phone, phone_code_hash):
    import json
    with open(LOGIN_STATE_FILE, "w") as f:
        json.dump({"phone": phone, "phone_code_hash": phone_code_hash}, f)

def _load_login_state():
    import json
    try:
        with open(LOGIN_STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}

def _clear_login_state():
    try: os.remove(LOGIN_STATE_FILE)
    except Exception: pass
    # Remove SQLite session file too
    for ext in ("", ".session"):
        try: os.remove(LOGIN_SESSION_NAME + ext)
        except Exception: pass

async def _get_or_create_login_client():
    """Return existing _login_client or recreate from SQLite session file."""
    global _login_client
    from telethon import TelegramClient
    if _login_client and _login_client.is_connected():
        return _login_client
    # Recreate from persistent SQLite session
    _login_client = TelegramClient(LOGIN_SESSION_NAME, OWNER_API_ID, OWNER_API_HASH)
    await _login_client.connect()
    return _login_client

async def _send_otp_now(update, phone):
    global _login_client, _userbot_login
    await update.message.reply_text(f"📨 Sending OTP to <code>{phone}</code>...", parse_mode="HTML")
    try:
        from telethon import TelegramClient
        if _login_client:
            try: await _login_client.disconnect()
            except Exception: pass
        # Use SQLite session (not StringSession) — survives bot restarts
        _login_client = TelegramClient(LOGIN_SESSION_NAME, OWNER_API_ID, OWNER_API_HASH)
        await _login_client.connect()
        result = await _login_client.send_code_request(phone)
        # Persist to file — survives restarts
        _save_login_state(phone, result.phone_code_hash)
        _userbot_login.update({"state": ST_USERBOT_OTP, "phone": phone, "phone_code_hash": result.phone_code_hash})
        await update.message.reply_text(
            "✅ <b>OTP bheja gaya!</b>\n\n"
            "📌 <b>Code kahan milega?</b>\n"
            "Telegram app kholo → <b>\"Telegram\"</b> wali official chat dhundo "
            "(Contacts mein sabse upar hoti hai) → wahan 5-digit code hoga.\n\n"
            "<i>(SMS nahi aata — Telegram apni app ke andar hi code bhejta hai)</i>\n\n"
            "⬇️ Woh 5-digit code yahan bhejo:",
            parse_mode="HTML"
        )
    except Exception as e:
        err = str(e)
        _userbot_login.clear()
        _clear_login_state()
        if "FLOOD_WAIT" in err:
            wait = ''.join(filter(str.isdigit, err)) or "kuch"
            await update.message.reply_text(
                f"⏳ <b>Telegram ne temporarily block kiya hai OTP ke liye.</b>\n\n"
                f"<b>{wait} seconds</b> baad dobara try karo: /userbotresend",
                parse_mode="HTML"
            )
        else:
            await update.message.reply_text(f"❌ Failed: <code>{e}</code>", parse_mode="HTML")

async def _handle_userbot_login_flow(update, msg_text):
    global userbot_client, _login_client, _userbot_login
    state = _userbot_login.get("state")

    # If bot restarted, reload state from file and recreate client
    if not _userbot_login.get("phone_code_hash"):
        saved = _load_login_state()
        if saved.get("phone_code_hash"):
            _userbot_login.update({"state": ST_USERBOT_OTP,
                                   "phone": saved["phone"],
                                   "phone_code_hash": saved["phone_code_hash"]})
            state = ST_USERBOT_OTP

    if state == ST_USERBOT_OTP:
        otp = msg_text.strip().replace(" ","")
        try:
            client = await _get_or_create_login_client()
            await client.sign_in(phone=_userbot_login["phone"], code=otp,
                                 phone_code_hash=_userbot_login["phone_code_hash"])
            from telethon.sessions import StringSession
            session_str = StringSession.save(client.session)
            save_userbot_session(session_str)
            userbot_client = client; _login_client = None
            await _register_realtime_after_login(update=update)
            _userbot_login.clear(); _clear_login_state()
            me = await userbot_client.get_me()
            await update.message.reply_text(
                f"🎉 <b>Userbot connected: @{me.username}!</b>\n\n"
                f"✅ Premium emojis ab kaam karengy!",
                parse_mode="HTML"
            )
        except Exception as e:
            err = str(e)
            if "SessionPasswordNeeded" in err or "two-step" in err.lower():
                _userbot_login["state"] = ST_USERBOT_2FA
                await update.message.reply_text("🔐 2FA enabled hai. Cloud password daalo:")
            elif "PHONE_CODE_EXPIRED" in err:
                _userbot_login.clear(); _clear_login_state()
                await update.message.reply_text(
                    "⏰ <b>Code expire ho gaya.</b>\n\n"
                    "👉 Dobara /userbotresend bhejo — naya code aayega.",
                    parse_mode="HTML"
                )
            elif "PHONE_CODE_INVALID" in err:
                await update.message.reply_text("❌ Wrong code — dobara try karo.")
            else:
                _userbot_login.clear(); _clear_login_state()
                await update.message.reply_text(f"❌ Error: <code>{e}</code>", parse_mode="HTML")
    elif state == ST_USERBOT_2FA:
        try:
            client = await _get_or_create_login_client()
            await client.sign_in(password=msg_text.strip())
            from telethon.sessions import StringSession
            session_str = StringSession.save(client.session)
            save_userbot_session(session_str)
            userbot_client = client; _login_client = None
            await _register_realtime_after_login(update=update)
            _userbot_login.clear(); _clear_login_state()
            me = await userbot_client.get_me()
            await update.message.reply_text(
                f"🎉 <b>Userbot connected: @{me.username}!</b>\n\n"
                f"✅ Premium emojis ab kaam karengy!",
                parse_mode="HTML"
            )
        except Exception as e:
            _userbot_login.clear(); _clear_login_state()
            await update.message.reply_text(f"❌ 2FA error: <code>{e}</code>", parse_mode="HTML")

# ─── Message handler ──────────────────────────────────────────────────────────
def _is_private_update(update) -> bool:
    """True only for 1-to-1 DM chats with the bot."""
    ch = update.effective_chat
    return bool(ch and ch.type == "private")


# ─── Force-join gate (channel membership required) ────────────────────────────
FORCE_JOIN_TEXT = (
    "<b>Before using any command, you must be a member of the channel. "
    "Please subscribe to @WizardScan first.</b>"
)
FORCE_JOIN_KB = InlineKeyboardMarkup([
    [_pkb("🔮 Main Channel 🔮", url=TG_CHANNEL_LINK)],
    [_pkb("🔮 Done Wizrad 🔮", callback_data="force_join_done")],
])
FORCE_JOIN_FAIL_TEXT = (
    "<b>You have not joined the channel yet, but you clicked Done Wizrad.</b>\n\n"
    "Please join @WizardScan first and then click the Done Wizrad button again."
)
FORCE_JOIN_OK_TEXT = (
    "<b>🔮 Verified! Thank you for joining @WizardScan.</b>\n\n"
    "You can now use all bot commands. Send /command to open the Command Center."
)
_join_ok_cache = {}          # uid -> ts of last successful membership check
JOIN_CACHE_TTL = 300         # seconds

async def _userbot_is_channel_member(uid: int):
    """Userbot (Telethon) se membership check — jab bot API fail kare
    (bot channel me admin na ho, ya 'member list inaccessible')."""
    try:
        if not (userbot_client and userbot_client.is_connected()):
            return None
        from telethon.tl.functions.channels import GetParticipantRequest
        try:
            await userbot_client(GetParticipantRequest(TARGET_CHANNEL, int(uid)))
            return True
        except Exception as e:
            if "not a participant" in str(e).lower() or "USER_NOT_PARTICIPANT" in str(e):
                return False
            return None
    except Exception:
        return None


_join_warn_ts = {"ts": 0.0}      # owner ko config-warning bar bar na jaye

async def _membership_status(bot, uid: int):
    """True  = pakka member hai
       False = pakka member NAHI hai (Telegram ne left/kicked bataya)
       None  = check hi nahi ho saka (bot admin nahi / API error / flood)"""
    last_exc = None
    for attempt in range(3):
        try:
            cm = await bot.get_chat_member(TARGET_CHANNEL, uid)
            status = str(getattr(cm, "status", "") or "").lower()
            if status in ("member", "administrator", "creator", "owner"):
                return True
            if status == "restricted":
                # restricted user tab tak member hai jab tak is_member True hai
                return bool(getattr(cm, "is_member", True))
            if status in ("left", "kicked", "banned"):
                return False
            # unknown/empty status → transient glitch, retry
        except Exception as e:
            last_exc = e
            m = str(e).lower()
            # Ye errors ka matlab "user member nahi" NAHI hota — ye config/API
            # masle hain, in par user ko block karna hi asli bug tha.
            if any(k in m for k in ("member list is inaccessible", "chat not found",
                                    "not enough rights", "chat admin required",
                                    "user not found", "forbidden", "chat_admin_required")):
                break
        if attempt < 2:
            await asyncio.sleep(1.0)
    if last_exc:
        logger.warning(f"membership check inconclusive for {uid}: {last_exc}")
    return None


async def _warn_owner_membership_broken(bot, err_hint=""):
    """Agar bot @WizardScan me admin nahi hai to membership check kabhi
    reliable nahi hoga — owner ko (ghante me ek baar) bata do."""
    try:
        if time.time() - _join_warn_ts["ts"] < 3600:
            return
        _join_warn_ts["ts"] = time.time()
        for oid in OWNER_IDS:
            try:
                await bot.send_message(
                    oid,
                    "⚠️ <b>Force-join check kaam nahi kar raha</b>\n\n"
                    f"Bot {TARGET_CHANNEL} me membership verify nahi kar pa raha "
                    "(aksar iska matlab: bot us channel me <b>admin</b> nahi hai).\n\n"
                    "Abhi ke liye users ko block nahi kiya ja raha (warna asli members "
                    "bhi block ho jate the). Bot ko channel me admin bana do — "
                    "gate phir se sakhti se chalne lagega."
                    + (f"\n\n<code>{html.escape(str(err_hint)[:200])}</code>" if err_hint else ""),
                    parse_mode="HTML")
            except Exception:
                pass
    except Exception:
        pass


async def _is_channel_member(bot, uid: int, fresh: bool = False) -> bool:
    ts = _join_ok_cache.get(uid)
    if not fresh and ts and (time.time() - ts) < JOIN_CACHE_TTL:
        return True

    st = await _membership_status(bot, uid)

    # Bot API se pata na chala → userbot (Telethon) se confirm karo
    if st is None:
        ub = await _userbot_is_channel_member(uid)
        if ub is not None:
            st = ub

    if st is True:
        _join_ok_cache[uid] = time.time()
        return True
    if st is False:
        _join_ok_cache.pop(uid, None)
        return False

    # ── Inconclusive ──────────────────────────────────────────────────────
    # Pehle yahan "False" return hota tha — isi wajah se channel join karne
    # ke baad bhi bot kehta tha "aap ne join nahi kiya". Ab hum user ko block
    # nahi karte; sirf owner ko warning jati hai ke bot ko channel me admin
    # banaye taake check dobara reliable ho jaye.
    await _warn_owner_membership_broken(bot)
    _join_ok_cache[uid] = time.time()
    return True

# Owner requirement: force-join ON — user ko @WizardScan join karna zaroori
# hai, warna koi command (except /start) use nahi ho sakta.
FORCE_JOIN_ENABLED = True

async def force_join_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Force-join gate (disabled — membership ab required nahi hai)."""
    if not FORCE_JOIN_ENABLED:
        return
    try:
        if not _is_private_update(update):
            return
        user = update.effective_user
        if not user or user.is_bot:
            return
        uid = user.id
        if uid in OWNER_IDS:
            return

        q = update.callback_query
        if q is not None:
            if q.data == "force_join_done":
                try: await q.answer()
                except Exception: pass
                _join_ok_cache.pop(uid, None)
                ok = await _is_channel_member(context.bot, uid, fresh=True)
                if not ok:
                    # Telegram ko join propagate hone do, phir dobara dekho.
                    await asyncio.sleep(1.5)
                    ok = await _is_channel_member(context.bot, uid, fresh=True)
                if ok:
                    _join_ok_cache[uid] = time.time()
                    await q.message.reply_text(FORCE_JOIN_OK_TEXT, parse_mode="HTML")
                else:
                    await q.message.reply_text(FORCE_JOIN_FAIL_TEXT, parse_mode="HTML",
                                               reply_markup=FORCE_JOIN_KB)
                raise ApplicationHandlerStop
            if await _is_channel_member(context.bot, uid):
                return
            try: await q.answer()
            except Exception: pass
            await q.message.reply_text(FORCE_JOIN_TEXT, parse_mode="HTML",
                                       reply_markup=FORCE_JOIN_KB)
            raise ApplicationHandlerStop

        msg = update.effective_message
        text = (getattr(msg, "text", "") or "") if msg else ""
        if text.startswith("/"):
            cmd = text.split()[0].lstrip("/").split("@")[0].lower()
            if cmd == "start":
                return
        if await _is_channel_member(context.bot, uid):
            return
        if msg:
            await msg.reply_text(FORCE_JOIN_TEXT, parse_mode="HTML",
                                 reply_markup=FORCE_JOIN_KB)
        raise ApplicationHandlerStop
    except ApplicationHandlerStop:
        raise
    except Exception as e:
        logger.warning(f"force_join_gate: {e}")


async def on_channel_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User channel join/leave kare to membership cache turant update ho —
    phir gate use dobara join karne ko nahi kehta."""
    try:
        cmu = update.chat_member
        if not cmu:
            return
        chat = cmu.chat
        target = str(TARGET_CHANNEL).lstrip("@").lower()
        if str(chat.id) != target and (chat.username or "").lower() != target:
            return
        uid = cmu.new_chat_member.user.id
        status = getattr(cmu.new_chat_member, "status", "")
        if status in ("member", "administrator", "creator", "owner"):
            _join_ok_cache[uid] = time.time()
            logger.info(f"join-gate: user {uid} joined @{target} (cache updated)")
        else:
            _join_ok_cache.pop(uid, None)
    except Exception as e:
        logger.debug(f"on_channel_member_update: {e}")


async def block_non_private(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Hard kill-switch: the bot does NOTHING in groups / lounges / supergroups.
    Registered in handler group -1 so it runs before every other handler and
    stops the update chain completely (no commands, no CA tracking, no replies)."""
    if _is_private_update(update):
        return
    # Buy Bot feature ke liye sirf ye group updates allowed hain:
    #  • bot ko group me add/remove karna (my_chat_member)
    #  • /buybot, /stopbuybot, /buybothelp commands
    if getattr(update, "my_chat_member", None):
        return
    _m = update.effective_message
    _t = (getattr(_m, "text", "") or "") if _m else ""
    # CA lookup feature (Nov 7 2026): /ca command ya CA paste group me
    # allowed hai (bot admin ho to). Baaki sab group updates pehle ki
    # tarah blocked rehte hain.
    if _t:
        _txt = _t.strip()
        if _txt.startswith("/"):
            _cmd = _txt.split()[0].lstrip("/").split("@")[0].lower()
            if _cmd == "ca":
                return
            # Owner-made public commands (custom_commands) group me bhi
            # chalte hain — baaki sab group commands blocked rehte hain.
            if _cmd in (cfg_get("custom_commands", {}) or {}):
                return
        elif extract_ca_text(_txt):
            return
    # Buy Bot feature permanently removed — no group command is allowed.
    raise ApplicationHandlerStop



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


# KOL_BROADCAST_NOV25 - personalised broadcast to KOL channel owners.
# /kolbroadcast: owner sends a template with {Username} / {Channel}; each
# listed channel's owner gets a DM with THEIR OWN username and channel
# name. Mirrors the normal Broadcast flow (preview -> Send / Rewrite /
# Cancel, recorded in broadcasts.json so /pinbroadcast, /replybroadcast,
# /editbroadcast and /deletebroadcast all work on it), but the text is
# rendered per recipient. No auto-pin (same rule as normal broadcasts).

_KOL_PLACEHOLDER_RE = re.compile(r"\{(username|channel)\}", re.IGNORECASE)


def _kol_html_escape(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _kol_display_name(username, first_name):
    # What {Username} becomes: @username, else first name, else "there".
    if username:
        return "@" + str(username).lstrip("@")
    if first_name:
        return str(first_name)
    return "there"


async def _kol_resolve_recipients(context, wanted):
    # Resolve one recipient per channel: {uid, username, first_name, channel}.
    # wanted: list of channel keys, or None for every tracked channel.
    # Owner lookup order: linked owner (kol_owners) first, then the channel
    # creator via getChatAdministrators. Returns (recipients, no_owner).
    # no_owner: channel keys with no owner found (bot not admin / API failed).
    # Recipients are sorted by channel name so the order is stable.
    if wanted:
        channels = [str(c).lstrip("@").lower() for c in wanted]
    else:
        channels = [str(c).lstrip("@").lower() for c in load_channels()]
    owners = load_kol_owners() or {}
    users = load_users_dict() or {}
    recipients = []
    no_owner = []
    for key in channels:
        uid = None
        username = None
        first_name = None
        try:
            raw = owners.get(key)
            uid = int(raw) if raw is not None else None
        except (TypeError, ValueError):
            uid = None
        if uid is None:
            try:
                admins = await context.bot.get_chat_administrators(f"@{key}")
            except Exception as e:
                admins = None
                logger.warning(f"kolbroadcast: getChatAdministrators failed @{key}: {e}")
            if admins:
                for adm in admins:
                    if getattr(adm, "status", "") == "creator":
                        u = getattr(adm, "user", None)
                        if u is not None:
                            uid = getattr(u, "id", None)
                            username = getattr(u, "username", None)
                            first_name = getattr(u, "first_name", None)
                        break
        if uid is None:
            no_owner.append(key)
            continue
        if not username:
            rec = users.get(str(uid)) or {}
            username = rec.get("username") or username
            first_name = first_name or rec.get("name")
        if not username and not first_name:
            try:
                u = await context.bot.get_chat(uid)
                username = getattr(u, "username", None)
                first_name = getattr(u, "first_name", None)
            except Exception:
                pass
        recipients.append({"uid": int(uid), "username": username,
                           "first_name": first_name, "channel": key})
    recipients.sort(key=lambda r: r["channel"])
    return recipients, no_owner


def _kol_ent_get(ent):
    # KOLCAST_RENDERFIX_NOV30: read offset/length from a MessageEntity
    # object OR a plain dict.
    if isinstance(ent, dict):
        return int(ent.get("offset") or 0), int(ent.get("length") or 0)
    return int(getattr(ent, "offset", 0) or 0), int(getattr(ent, "length", 0) or 0)


def _kol_ent_set(ent, key, val):
    # KOLCAST_RENDERFIX_NOV30: write offset/length back to an object OR a
    # dict. Never raises (a dict has no attribute slot; a frozen object
    # rejects setattr) - the caller drops unusable entities instead.
    if isinstance(ent, dict):
        ent[key] = int(val)
        return
    try:
        setattr(ent, key, int(val))
    except Exception:
        pass


def _kol_render_text_entities(text, entities, username, first_name, channel):
    # Render {Username}/{Channel} in text and shift entity offsets so
    # bold/italic/links/premium emoji still land on the right characters.
    # Returns (new_text, new_entities_or_None). Entities are copied, never
    # mutated in place, so the stored draft stays pristine for the next
    # recipient.
    # KOLCAST_RENDERFIX_NOV30: NEVER raises. A bad entity used to crash the
    # whole preview AND the send (status left hanging at "Sending...").
    # On any failure, return the rendered text with entities=None (plain
    # text) so the broadcast still sends.
    import copy as _copy
    uname = _kol_display_name(username, first_name)
    chname = "@" + _display_handle(channel)
    try:
        matches = [(m.start(), m.end(),
                    uname if m.group(1).lower() == "username" else chname)
                   for m in _KOL_PLACEHOLDER_RE.finditer(text or "")]
    except Exception:
        matches = []
    if not matches:
        try:
            return text, list(entities) if entities else None
        except Exception:
            return text, None
    try:
        ents = [_copy.copy(e) for e in (entities or [])]
    except Exception:
        ents = []
    out = text or ""
    shift = 0
    try:
        for s, e, repl in matches:
            s2, e2 = s + shift, e + shift
            delta = len(repl) - (e - s)
            out = out[:s2] + repl + out[e2:]
            for ent in ents:
                o, l = _kol_ent_get(ent)
                if o + l <= s2:
                    continue
                if o >= e2:
                    _kol_ent_set(ent, "offset", o + delta)
                else:
                    # Entity overlaps the replaced span: keep its start, stretch it.
                    if o > s2:
                        _kol_ent_set(ent, "offset", s2)
                    _kol_ent_set(ent, "length", max(0, l + delta))
            shift += delta
    except Exception as ex:
        logger.warning(f"KOL render entity shift failed ({ex}) - sending plain text")
        return out, None
    good = []
    for ent in ents:
        try:
            o, l = _kol_ent_get(ent)
        except Exception:
            continue
        if l > 0 and 0 <= o and o + l <= len(out):
            good.append(ent)
    return out, good or None


def _kol_render_draft(draft, username, first_name, channel):
    # Return a copy of a stored broadcast draft with {Username}/{Channel}
    # replaced for one recipient (text + entities adjusted). Forward drafts
    # cannot be personalised - returned unchanged.
    # KOLCAST_RENDERFIX_NOV30: never raise - a render failure must not kill
    # the preview or the send; fall back to the raw draft.
    try:
        kind = (draft or {}).get("kind")
        if kind == "text":
            txt, ents = _kol_render_text_entities(draft.get("text") or "",
                                                  draft.get("entities"),
                                                  username, first_name, channel)
            return {"kind": "text", "text": txt, "entities": ents}
        if kind in ("photo", "video"):
            cap, ents = _kol_render_text_entities(draft.get("caption") or "",
                                                  draft.get("caption_entities"),
                                                  username, first_name, channel)
            return {"kind": kind, "file_id": draft.get("file_id"),
                    "caption": cap, "caption_entities": ents}
        return dict(draft or {})
    except Exception as ex:
        logger.warning(f"KOL render draft failed ({ex}) - using raw draft")
        return dict(draft or {})


def _kolbroadcast_preview_kb():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Send", callback_data="kbc:send"),
        InlineKeyboardButton("✏️ Rewrite", callback_data="kbc:rewrite"),
    ], [
        InlineKeyboardButton("❌ Cancel", callback_data="kbc:cancel"),
    ]])


async def _kolbroadcast_show_preview(context, uid, draft, recipients, no_owner):
    # Show the template rendered for the FIRST recipient (so the owner sees
    # real values), plus the recipient count. Nothing is sent to owners here.
    first = recipients[0]
    shown = _kol_render_draft(draft, first.get("username"), first.get("first_name"), first.get("channel"))
    pv_ok = True
    try:
        if shown.get("kind") == "photo":
            await context.bot.send_photo(uid, photo=shown["file_id"], caption=shown.get("caption") or "", caption_entities=shown.get("caption_entities") or None)
        elif shown.get("kind") == "video":
            await context.bot.send_video(uid, video=shown["file_id"], caption=shown.get("caption") or "", caption_entities=shown.get("caption_entities") or None)
        elif shown.get("kind") == "text":
            await context.bot.send_message(uid, shown.get("text") or "", entities=shown.get("entities") or None)
        else:
            await context.bot.forward_message(uid, from_chat_id=shown["from_chat_id"], message_id=shown["message_id"])
    except Exception as e:
        pv_ok = False
        logger.warning(f"KOL broadcast preview send failed: {e}")
    head = "👀 <b>KOL Broadcast Preview</b>\n\n"
    if not pv_ok:
        head += "⚠️ Preview copy could not be sent (check the draft) - you can still Send or Cancel.\n\n"
    head += (f"This is how it looks for the first recipient "
             f"(<code>{_kol_html_escape(_kol_display_name(first.get('username'), first.get('first_name')))}</code> / "
             f"<code>@{_display_handle(first.get('channel'))}</code>). "
             f"<code>{{Username}}</code> and <code>{{Channel}}</code> change for each owner.\n\n")
    if shown.get("kind") == "forward":
        head += "ℹ️ Forwarded messages cannot be personalised - everyone gets the same forward.\n\n"
    head += (f"📩 <b>{len(recipients)} KOL owner(s)</b> will get this DM.\n")
    if no_owner:
        shown_no = ", ".join("@" + _display_handle(c) for c in no_owner[:10])
        more = f" and {len(no_owner) - 10} more" if len(no_owner) > 10 else ""
        head += (f"⚠️ No owner found for: {shown_no}{more} - they will be skipped.\n")
    head += "\nCheck everything, then tap <b>Send</b> - or <b>Rewrite</b> / <b>Cancel</b>."
    try:
        await context.bot.send_message(uid, head, parse_mode="HTML", reply_markup=_kolbroadcast_preview_kb())
    except Exception as e:
        logger.warning(f"KOL broadcast preview buttons failed: {e}")


async def _kolbroadcast_execute(context, draft, recipients, status_msg=None):
    # Send a personalised draft to every recipient (about 1 msg/sec).
    # Same resilience as the normal broadcast: RetryAfter -> sleep + retry
    # once; BadRequest parse/entities -> one plain-text retry; blocked ->
    # counted, never aborts the rest. Returns (ok, fail, blocked, sent_messages).
    ok = fail = blocked = 0
    sent_messages = []
    for i, r in enumerate(recipients):
        tid = r["uid"]
        shown = _kol_render_draft(draft, r.get("username"), r.get("first_name"), r.get("channel"))
        sent = None
        try:
            try:
                sent = await _broadcast_send_one(context, shown, tid)
            except RetryAfter as e_flood:
                wait_s = float(getattr(e_flood, "retry_after", 3)) + 1
                logger.warning(f"KOL broadcast flood-wait: sleeping {wait_s}s (tid={tid})")
                await asyncio.sleep(wait_s)
                sent = await _broadcast_send_one(context, shown, tid)
            except BadRequest as e_bad:
                # KOLCAST_ENTITYFIX_NOV30: "Entity text_invalid" contains
                # neither "parse" nor "entities", so the old check never
                # retried plain and the send counted as Failed. Retry plain
                # on ANY BadRequest - plain text almost always sends.
                logger.warning(f"KOL broadcast BadRequest for {tid}: {e_bad} - retrying plain")
                sent = await _broadcast_send_one(context, shown, tid, plain=True)
            ok += 1
            if sent is not None:
                sent_messages.append({"chat_id": tid, "message_id": sent.message_id})
        except Exception as e:
            err_str = str(e).lower()
            if isinstance(e, Forbidden) or any(x in err_str for x in ("deactivated", "deleted", "blocked", "bot was kicked", "user not found", "chat not found", "forbidden")):
                blocked += 1
            else:
                fail += 1
                logger.error(f"KOL broadcast send failed for {tid}: {e}")
        if i + 1 < len(recipients):
            await asyncio.sleep(1)
        if status_msg is not None and (i + 1) % 25 == 0:
            try:
                await status_msg.edit_text(f"⏳ Progress: {i+1}/{len(recipients)} owners done...")
            except Exception:
                pass
    return ok, fail, blocked, sent_messages


async def _kbc_confirm_send(query, context):
    # "Send" on a KOL broadcast preview: send the personalised draft to
    # every recipient, record it (so /pinbroadcast, /replybroadcast,
    # /editbroadcast and /deletebroadcast all work), and replace the
    # preview with the Done summary + Pin button.
    uid = query.from_user.id
    si = owner_edit_state.get(uid, {}) or {}
    if si.get("state") != ST_KOLBROADCAST_PREVIEW:
        try: await query.edit_message_text("⚠️ Preview expired - run /kolbroadcast again.")
        except Exception: pass
        return
    draft = si.get("draft") or {}
    recipients = si.get("recipients", []) or []
    no_owner = si.get("no_owner", []) or []
    is_media = bool(si.get("is_media"))
    if not draft or not recipients:
        owner_edit_state[uid] = {"state": None}
        try: await query.edit_message_text("⚠️ Draft not found - run /kolbroadcast again.")
        except Exception: pass
        return
    owner_edit_state[uid] = {"state": None}
    try:
        await query.edit_message_text(f"⏳ Sending to {len(recipients)} KOL owners...")
    except Exception:
        pass
    ok, fail, blocked, sent_messages = await _kolbroadcast_execute(
        context, draft, recipients, status_msg=query.message)
    bid = record_broadcast(sent_messages, is_media=is_media)
    no_owner_note = ""
    if no_owner:
        shown_no = ", ".join("@" + _display_handle(c) for c in no_owner[:10])
        more = f" and {len(no_owner) - 10} more" if len(no_owner) > 10 else ""
        no_owner_note = f"\n⚠️ No owner found (skipped): {shown_no}{more}"
    summary = (
        f"📢 <b>KOL Broadcast Done</b> (ID: <code>{bid}</code>)\n"
        f"✅ Sent: {ok} | 🚫 Blocked / never started the bot: {blocked} | ❌ Failed: {fail}"
        f"{no_owner_note}\n\n"
        f"If something is wrong:\n"
        f"<code>/editbroadcast {bid}</code> - edit in every DM (same text for all)\n"
        f"<code>/deletebroadcast {bid}</code> - delete from every DM\n"
        f"<code>/pinbroadcast {bid}</code> - pin in every DM\n"
        f"(You can also run these without an ID - the latest broadcast is used.)"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📌 Pin", callback_data=f"kbc:pin:{bid}")]])
    try:
        await query.edit_message_text(summary, parse_mode="HTML", reply_markup=kb)
    except Exception:
        try:
            await context.bot.send_message(uid, summary, parse_mode="HTML", reply_markup=kb)
        except Exception as e:
            logger.warning(f"KOL broadcast done summary failed: {e}")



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
        no_owner_note = f"\n⚠️ No owner found (skipped): {shown_no}{more}"
    summary = (
        f"📢 <b>KOL Broadcast Done</b> (ID: <code>{bid}</code>)\n"
        f"✅ Sent: {ok} | 🚫 Blocked / never started the bot: {blocked} | ❌ Failed: {fail}"
        f"{no_owner_note}\n\n"
        f"If something is wrong:\n"
        f"<code>/editbroadcast {bid}</code> - edit in every DM (same text for all)\n"
        f"<code>/deletebroadcast {bid}</code> - delete from every DM\n"
        f"<code>/pinbroadcast {bid}</code> - pin in every DM\n"
        f"(You can also run these without an ID - the latest broadcast is used.)"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📌 Pin", callback_data=f"kbc:pin:{bid}")]])
    try:
        await msg.reply_text(summary, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        logger.warning(f"KOL broadcast done summary failed: {e}")


async def cb_kolbroadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # KOL broadcast preview / pin callbacks (callback_data "kbc:...").
    # Owner-only. kbc:send / kbc:rewrite / kbc:cancel / kbc:pin:<bid>.
    query = update.callback_query
    uid = query.from_user.id if query.from_user else None
    data = query.data or ""
    if uid not in OWNER_IDS:
        try: await query.answer("Owner only.", show_alert=True)
        except Exception: pass
        return
    try: await query.answer()
    except Exception: pass
    if data == "kbc:send":
        await _kbc_confirm_send(query, context)
        return
    if data == "kbc:rewrite":
        si = owner_edit_state.get(uid, {}) or {}
        if si.get("state") != ST_KOLBROADCAST_PREVIEW:
            try: await query.edit_message_text("⚠️ Preview expired - run /kolbroadcast again.")
            except Exception: pass
            return
        owner_edit_state[uid] = {"state": ST_KOLBROADCAST_MSG,
                                 "kol_channels": si.get("kol_channels"),
                                 "kol_custom": si.get("kol_custom"),
                                 "kol_unknown": si.get("kol_unknown", [])}
        try:
            await query.edit_message_text(
                "✏️ <b>Rewrite</b>\n\nSend the new template message (text, photo, or video with caption).\n\n"
                "Use <code>{Username}</code> for the owner's username and "
                "<code>{Channel}</code> for the channel name.",
                parse_mode="HTML")
        except Exception:
            pass
        return
    if data == "kbc:cancel":
        owner_edit_state[uid] = {"state": None}
        try: await query.edit_message_text("❌ Cancelled - nothing was sent.")
        except Exception: pass
        return
    if data.startswith("kbc:pin:"):
        bid = data.split(":", 2)[2].strip()
        ok, fail, total = await _broadcast_pin_all(context, bid)
        if total < 0:
            try: await query.edit_message_text(f"⚠️ Broadcast {bid} not found - check /listbroadcasts.")
            except Exception: pass
            return
        try:
            await query.edit_message_text(
                f"📌 <b>Broadcast {bid} Pinned</b>\n"
                f"✅ Pinned: {ok} | ⚠️ Could not pin (deleted/blocked): {fail}",
                parse_mode="HTML")
        except Exception:
            pass
        return

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id if update.effective_user else None
    msg = update.message
    if not msg or not uid: return
    # Custom commands (owner-made, /addcmd ya button se) — DM aur groups
    # dono me chalte hain. Ye check DM-only return se PEHLE hai.
    if msg.text and msg.text.startswith("/"):
        cmd_name = msg.text.split()[0].lstrip("/").split("@")[0].lower()
        custom   = cfg_get("custom_commands",{})
        if cmd_name in custom:
            val = custom[cmd_name]
            if isinstance(val, dict):
                txt, ents = _stored_text_entities(val, "")
                med = val.get("media")
                await _reply_text_or_media(msg, txt, ents, media=med)
            else:
                await msg.reply_text(val, parse_mode="HTML")
            return
    # Bot is DM-only — ignore groups/lounges entirely (custom commands ke ilawa)
    if not _is_private_update(update): return

    # ── DM Alert Settings: Add Channel flow (DM_ALERT_SETTINGS3_NOV25) ─────
    # The user tapped "Add Channel" in the DM Alert picker; their next
    # message is the channel username (same pattern as the skipcall flow).
    if context.user_data.get("dmset_add_channel"):
        if msg.text and await dmset_on_add_channel_text(update, context):
            return
    # DM_ALERT_SETTINGS4_NOV25: same hook for the Channel Alerts picker.
    if context.user_data.get("chalert_add_channel"):
        if msg.text and await chalert_on_add_channel_text(update, context):
            return

    # ── Button wizards (missed call / X fix / buy bot) ───────────────────────
    if uid in wizard_state:
        try:
            if (msg.photo or msg.video or msg.animation or msg.document) and \
                    await wizard_handle_media(update, context, msg):
                return
            if msg.text and await wizard_handle_text(update, context, msg):
                return
        except Exception as e_wiz:
            logger.error(f"wizard text error: {e_wiz}")
            await msg.reply_text("⚠️ Something went wrong. Send /cancel and start again.")
            return

    # ── Skipcall / Late-track fix flow (naya top button) ─────────────────
    if uid in OWNER_IDS and context.user_data.get("skipcall", {}).get("flow"):
        try:
            if msg.text and await sc_on_text(update, context):
                return
        except Exception as e_sc:
            logger.error(f"skipcall text error: {e_sc}")

    # Userbot login flow
    if uid in OWNER_IDS and _userbot_login.get("state") in (ST_USERBOT_OTP, ST_USERBOT_2FA):
        if msg.text: await _handle_userbot_login_flow(update, msg.text)
        return

    # Owner edit states
    if uid in OWNER_IDS and uid in owner_edit_state and owner_edit_state[uid].get("state"):
        si = owner_edit_state[uid]; state = si["state"]

        if state == ST_BULK_LANG:
            lang = si["lang"]
            text_val = (msg.text or "").strip()
            if not text_val:
                await msg.reply_text("⚠️ Username bhejo (ya /done)."); return
            if text_val.lower() in ("/done", "done"):
                owner_edit_state[uid] = {"state": None}
                flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}[lang]
                await msg.reply_text(
                    f"✅ {flag} <b>{lang.title()} tagging khatam!</b> Total {si.get('count',0)} KOL(s) tag hue.\n\n"
                    f"/listkollang se list dekh sakte ho.",
                    parse_mode="HTML"
                ); return
            channel = text_val.lstrip("@").strip().lower()
            if not channel:
                await msg.reply_text("⚠️ Sahi username bhejo (ya /done)."); return
            c = load_config()
            langs = c.get("channel_language", {})
            langs[channel] = lang
            c["channel_language"] = langs
            save_config(c)
            si["count"] = si.get("count", 0) + 1
            owner_edit_state[uid] = si
            flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}[lang]
            await msg.reply_text(
                f"✅ @{channel} {flag} <b>{lang}</b> ho gaya ({si['count']} tag hue abhi tak).\n\n"
                f"Agle KOL ka username bhejo, ya /done bhejo khatam karne ke liye:",
                parse_mode="HTML"
            ); return

        if state == ST_LANG_RANGE_TMPL:
            lang = si["lang"]; low = si["low"]; high = si["high"]
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            c = load_config()
            all_ranges = c.get("lang_range_templates", {})
            ranges = all_ranges.get(lang, [])
            ranges = [r for r in ranges if not (int(r.get("low",-1)) == low and int(r.get("high",-1)) == high)]
            ranges.append({"low": low, "high": high, "template": text_val})
            all_ranges[lang] = ranges
            c["lang_range_templates"] = all_ranges
            save_config(c)
            owner_edit_state[uid] = {"state": None}
            _cnt = _lang_kol_count(lang, c)
            flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}.get(lang, "")
            await msg.reply_text(
                f"✅ <b>{flag} {lang.title()} group — {low}X–{high}X template saved!</b>\n\n"
                f"{_cnt} KOL(s) ke posts abhi se is text se jaenge, jab tak /dellangtemplate {lang} {low} {high} se hatao.",
                parse_mode="HTML"
            ); return

        if state == ST_LANG_DROPPED_TMPL:
            lang = si["lang"]
            owner_edit_state[uid] = {"state": None}
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            c = load_config()
            templates = c.get("lang_dropped_templates", {})
            templates[lang] = text_val
            c["lang_dropped_templates"] = templates
            save_config(c)
            _cnt = _lang_kol_count(lang, c)
            flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}.get(lang, "")
            await msg.reply_text(
                f"✅ <b>{flag} {lang.title()} group — Dropped-Call Template Saved!</b>\n\n"
                f"{_cnt} KOL(s) mein se koi bhi pehli baar call kare to isi text se post hogi.\n"
                f"/showlangdroppedtemplate {lang} se dekh sakte ho.",
                parse_mode="HTML"
            ); return

        if state == ST_SETTEMPLATE_EM:
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo (sirf text, koi media nahi)."); return
            entities = list(msg.entities or msg.caption_entities or [])
            # Extract custom premium emoji IDs in order of appearance
            custom_ents = sorted(
                [e for e in entities if e.type == "custom_emoji"],
                key=lambda e: e.offset
            )
            custom_emoji_ids = [e.custom_emoji_id for e in custom_ents]
            # Replace each custom emoji in the text with 🔮 (using UTF-16 offsets)
            processed_text = text_val
            if custom_ents:
                text_utf16 = text_val.encode('utf-16-le')
                parts = []
                prev = 0
                for ent in custom_ents:
                    s = ent.offset * 2
                    e_ = (ent.offset + ent.length) * 2
                    parts.append(text_utf16[prev:s])
                    parts.append('🔮'.encode('utf-16-le'))
                    prev = e_
                parts.append(text_utf16[prev:])
                processed_text = b''.join(parts).decode('utf-16-le')
            # Save template text (with 🔮 placeholders)
            cfg_set("alert_template", processed_text)
            # Save captured emoji IDs
            if custom_emoji_ids:
                c = load_config()
                emoji_map = {f"pos{i+1}": eid for i, eid in enumerate(custom_emoji_ids)}
                c["alert_emoji_ids"] = emoji_map
                # pos1 = chain emoji (used for all chains unless overridden)
                chain_ids = c.get("chain_emoji_ids", {})
                for chain in ["sol", "eth", "bsc", "base"]:
                    if not chain_ids.get(chain):
                        chain_ids[chain] = custom_emoji_ids[0]
                c["chain_emoji_ids"] = chain_ids
                save_config(c)
            owner_edit_state[uid] = {"state": None}
            emoji_note = (
                f"\n\n🎯 <b>{len(custom_emoji_ids)} premium emoji ID(s) captured aur save ho gayi!</b>\n" +
                "\n".join(f"  Pos{i+1}: <code>{eid}</code>" for i, eid in enumerate(custom_emoji_ids))
            ) if custom_emoji_ids else "\n\n⚠️ Koi premium emoji detect nahi hua — pehle se set emoji IDs use honge."
            await msg.reply_text(
                f"✅ <b>Template saved!</b>{emoji_note}\n\n"
                f"<b>Saved template:</b>\n<pre>{processed_text[:800]}</pre>",
                parse_mode="HTML"
            ); return

        if state == ST_TEMPLATE:
            text_val = msg.text or msg.caption
            if text_val:
                cfg_set("alert_template", text_val)
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c = load_config(); media = c.get("milestone_media",{}); media["global"] = {"type":ftype,"file_id":fid}
                c["milestone_media"] = media; save_config(c)
                _clear_pending_media(None)
            if not text_val and not (msg.photo or msg.video):
                await msg.reply_text("⚠️ Template text bhejo (ya photo/video with caption)."); return
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text("✅ @WizardScan template saved!\n\nPreview ke liye /showtemplate use karo."); return

        elif state == ST_RANGE_TMPL:
            low = si["low"]; high = si["high"]
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            c = load_config()
            ranges = c.get("range_templates", [])
            ranges = [r for r in ranges if not (int(r.get("low",-1)) == low and int(r.get("high",-1)) == high)]
            ranges.append({"low": low, "high": high, "template": text_val})
            c["range_templates"] = ranges
            save_config(c)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(
                f"✅ <b>{low}X–{high}X template saved!</b>\n\nAb yeh range hamesha isi text ko use karega, "
                f"jab tak /delrangetemplate {low} {high} se hatao.",
                parse_mode="HTML"
            ); return

        elif state == ST_KOL_RANGE_TMPL:
            channel = si["channel"]; low = si["low"]; high = si["high"]
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            c = load_config()
            lang = (c.get("channel_language", {}) or {}).get(channel)
            if lang and lang != "english":
                all_ranges = c.get("lang_range_templates", {})
                store_key = lang
            else:
                all_ranges = c.get("channel_range_templates", {})
                store_key = channel
            ranges = all_ranges.get(store_key, [])
            ranges = [r for r in ranges if not (int(r.get("low",-1)) == low and int(r.get("high",-1)) == high)]
            ranges.append({"low": low, "high": high, "template": text_val})
            all_ranges[store_key] = ranges
            if lang and lang != "english":
                c["lang_range_templates"] = all_ranges
            else:
                c["channel_range_templates"] = all_ranges
            save_config(c)
            owner_edit_state[uid] = {"state": None}
            if lang and lang != "english":
                _grp_count = len([k for k, v in (c.get("channel_language", {}) or {}).items() if v == lang])
                flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}.get(lang, "")
                await msg.reply_text(
                    f"✅ <b>{flag} {lang.title()} group — {low}X–{high}X template saved!</b>\n\n"
                    f"Ye {_grp_count} {lang}-tagged KOL(s) ke posts pe abhi se apply hoga (sirf @{channel} pe nahi — "
                    f"sab {lang} KOLs pe), jab tak /delkoltemplate {channel} {low} {high} se hatao.",
                    parse_mode="HTML"
                ); return
            await msg.reply_text(
                f"✅ <b>@{channel} — {low}X–{high}X template saved!</b>\n\nAb sirf isi KOL ke is range ke posts "
                f"is text ko use karenge, jab tak /delkoltemplate {channel} {low} {high} se hatao.",
                parse_mode="HTML"
            ); return

        elif state == ST_LEADERBOARD_TMPL:
            text_val = msg.text or msg.caption
            if not text_val: await msg.reply_text("⚠️ Template text bhejo."); return
            cfg_set("leaderboard_template", text_val.strip())
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text("✅ Leaderboard template saved!\n/updateleaderboard se update karo."); return

        elif state == ST_MILESTONE_TMPL:
            ms = si["milestone"]; text_val = msg.text or msg.caption
            if text_val:
                if not _is_real_template(text_val):
                    await msg.reply_text(
                        "⚠️ Yeh template nahi lagta (sirf number ya bohot chhota text).\n"
                        "Media save ho jayega, magar text template save nahi kiya — warna alert me sirf yehi likha aata.\n"
                        "Pura template bhejo (jaise /settemplate me), ya /clearmilestone " + str(ms) + " karo."
                    )
                else:
                    c = load_config(); mt = c.get("milestone_templates",{}); mt[ms] = text_val; c["milestone_templates"] = mt; save_config(c)
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c = load_config(); media = c.get("milestone_media",{}); media[ms] = {"type":ftype,"file_id":fid}; c["milestone_media"] = media; save_config(c)
                _clear_pending_media(ms)
            if not text_val and not (msg.photo or msg.video): await msg.reply_text("⚠️ Send template text or media."); return
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ {ms}X template saved!"); return

        elif state == ST_SET_MEDIA:
            ms = si["milestone"]
            if msg.photo:   fid, ftype = msg.photo[-1].file_id, "photo"
            elif msg.video: fid, ftype = msg.video.file_id, "video"
            else:           await msg.reply_text("⚠️ Send photo or video."); return
            c = load_config(); media = c.get("milestone_media",{}); media[ms] = {"type":ftype,"file_id":fid}
            if msg.caption and _is_real_template(msg.caption):
                mt = c.get("milestone_templates",{}); mt[ms] = msg.caption; c["milestone_templates"] = mt
            c["milestone_media"] = media; save_config(c)
            _clear_pending_media(ms)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ {ftype.capitalize()} saved for {ms}X!"); return

        elif state == ST_DIP_MEDIA:
            x = si.get("level")
            if msg.animation: fid, ftype = msg.animation.file_id, "gif"
            elif msg.video: fid, ftype = msg.video.file_id, "video"
            elif msg.photo: fid, ftype = msg.photo[-1].file_id, "photo"
            else: await msg.reply_text("⚠️ GIF ya video bhejo."); return
            c = load_config(); media = c.get("dip_media", {}) or {}
            media[str(x)] = {"type": ftype, "file_id": fid}
            c["dip_media"] = media; save_config(c)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ {ftype.capitalize()} saved for {x}X dip alert! "
                                 f"Ab {x}X dip level par yehi media post hogi."); return

        elif state == ST_DIP_PROMO:
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Promo message bhejo (text)."); return
            html_text = msg.text_html if msg.text else (msg.caption_html or "")
            c = load_config()
            c["dip_promo"] = {"html": html_text, "text": text_val}
            save_config(c)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text("✅ Dip promo save ho gaya! Ab har dip X alert ke neeche yehi promo lagega, "
                                 "jaisa tumne bheja tha waisa hi.", parse_mode="HTML"); return

        elif state == ST_SET_HS_MEDIA:
            color = si["color"]
            if msg.photo:   fid, ftype = msg.photo[-1].file_id, "photo"
            elif msg.video: fid, ftype = msg.video.file_id, "video"
            else:           await msg.reply_text("⚠️ Send photo or video."); return
            c = load_config(); media = c.get("hot_streak_media", {})
            media[color] = {"type": ftype, "file_id": fid}
            c["hot_streak_media"] = media; save_config(c)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ {ftype.capitalize()} saved for {color.upper()} Hot Streak Alert!"); return

        elif state == ST_EDIT_BTN:
            btn = si["button"]
            if msg.text:
                captured = _capture_custom_emojis(msg)
                c = load_config(); bt = c.get("button_texts",{})
                if captured:
                    bt[btn] = {"text": msg.text, "entities": captured}
                else:
                    bt[btn] = msg.text
                c["button_texts"] = bt; save_config(c)
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(
                    f"✅ '{btn}' text updated!"
                    + (f"\n\n🎯 {len(captured)} premium emoji capture ho gayi." if captured else "")); return

        elif state == ST_EDIT_START:
            c = load_config(); saved = []; text_val = msg.text or msg.caption
            if text_val:
                captured = _capture_custom_emojis(msg)
                if captured:
                    c["start_text"] = {"text": text_val, "entities": captured}
                    saved.append(f"text ({len(captured)} premium emoji)")
                else:
                    c["start_text"] = text_val; saved.append("text")
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c["start_media"] = {"type":ftype,"file_id":fid}; saved.append(ftype)
            if not saved: await msg.reply_text("⚠️ Send text or media."); return
            save_config(c); owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ /start {' + '.join(saved)} saved!"); return

        elif state == ST_EDIT_CMD:
            c = load_config(); saved = []; text_val = msg.text or msg.caption
            if text_val:
                captured = _capture_custom_emojis(msg)
                if captured:
                    c["command_text"] = {"text": text_val, "entities": captured}
                    saved.append(f"text ({len(captured)} premium emoji)")
                else:
                    c["command_text"] = text_val; saved.append("text")
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c["menu_media"] = {"type":ftype,"file_id":fid}; saved.append(ftype)
            if not saved: await msg.reply_text("⚠️ Send text or media."); return
            save_config(c); owner_edit_state[uid] = {"state": None}
            await msg.reply_text(f"✅ /command {' + '.join(saved)} saved!"); return

        elif state == ST_ADD_CMD2:
            name = si["cmd_name"]
            if msg.text:
                captured = _capture_custom_emojis(msg)
                c = load_config(); cmds = c.get("custom_commands",{})
                if captured:
                    cmds[name] = {"text": msg.text, "entities": captured}
                else:
                    cmds[name] = msg.text
                c["custom_commands"] = cmds; save_config(c)
                owner_edit_state[uid] = {"state": ST_NEWCMD_MEDIA, "cmd_name": name}
                await msg.reply_text(
                    f"✅ /{name} ka text save ho gaya!"
                    + (f"\n\n🎯 {len(captured)} premium emoji capture ho gayi." if captured else "") +
                    f"\n\nAb optional media bhejo (photo/video) — ya <code>/skip</code> likho agar media nahi chahiye:",
                    parse_mode="HTML"); return

        elif state == ST_NEWCMD_MEDIA:
            name = si["cmd_name"]
            if msg.text and msg.text.strip().lower() in ("/skip", "skip"):
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(f"✅ <b>/{name}</b> ban gaya — text only, koi media nahi.\n\nTry karo: <code>/{name}</code>", parse_mode="HTML"); return
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c = load_config(); cmds = c.get("custom_commands",{})
                cur = cmds.get(name)
                if isinstance(cur, dict):
                    cur["media"] = {"type": ftype, "file_id": fid}
                    cmds[name] = cur
                elif isinstance(cur, str):
                    cmds[name] = {"text": cur, "media": {"type": ftype, "file_id": fid}}
                else:
                    cmds[name] = {"text": "", "media": {"type": ftype, "file_id": fid}}
                c["custom_commands"] = cmds; save_config(c)
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(f"✅ <b>/{name}</b> ban gaya — text + {ftype}!\n\nTry karo: <code>/{name}</code>", parse_mode="HTML"); return
            await msg.reply_text("⚠️ Photo/video bhejo, ya /skip likho."); return

        elif state == ST_NEWCMD_NAME:
            # Poora input ek hi word hona chahiye (space ya extra lafz nahi).
            name = (msg.text or "").strip().lstrip("/").lower()
            if not name or not re.match(r"^[a-z0-9_]{2,32}$", name):
                await msg.reply_text("⚠️ Naam sirf ek word ho: a-z, 0-9, _ (2-32 chars). Dobara bhejo:"); return
            if name in (cfg_get("custom_commands", {}) or {}):
                await msg.reply_text(f"⚠️ /{name} pehle se hai. /removecmd {name} se hatao ya koi aur naam do:"); return
            owner_edit_state[uid] = {"state": ST_ADD_CMD2, "cmd_name": name}
            await msg.reply_text(
                f"Step 2/3 — <b>/{name}</b> ka jawab (text) bhejo:\n\n"
                f"(premium emoji seedha pick karo, ID ki zaroorat nahi)",
                parse_mode="HTML"); return

        elif state == ST_PUB_CMD_MEDIA:
            cmd = si.get("cmd")
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c = load_config()
                if cmd == "start":
                    c["start_media"] = {"type": ftype, "file_id": fid}
                elif cmd == "command":
                    c["menu_media"] = {"type": ftype, "file_id": fid}
                else:
                    cm = c.get("command_media", {}) or {}
                    cm[cmd] = {"type": ftype, "file_id": fid}
                    c["command_media"] = cm
                save_config(c)
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(f"✅ /{cmd} ki media set ho gayi ({ftype})!\n\nNayi video bhejne se purani change ho jayegi.", parse_mode="HTML"); return
            await msg.reply_text("⚠️ Photo ya video bhejo (ya /cancel)."); return

        elif state == ST_AI_MEDIA:
            if msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                c = load_config()
                c["ai_media"] = {"type": ftype, "file_id": fid}
                save_config(c)
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(f"✅ AI intro {ftype} set ho gaya!\n\nNayi video bhejne se purani change ho jayegi.", parse_mode="HTML"); return
            await msg.reply_text("⚠️ Photo ya video bhejo (ya /cancel)."); return

        elif state == ST_AI_TEXT:
            new_txt = msg.text or msg.caption
            if not new_txt:
                await msg.reply_text("⚠️ Text bhejo (photo/video ke liye /setaimedia use karo)."); return
            owner_edit_state[uid] = {"state": None}
            captured = _capture_custom_emojis(msg)
            c = load_config()
            if captured:
                c["ai_text"] = {"text": new_txt, "entities": captured}
            else:
                c["ai_text"] = new_txt
            save_config(c)
            await msg.reply_text(
                "✅ <b>AI intro ka text update ho gaya!</b>"
                + (f"\n\n🎯 {len(captured)} premium emoji capture ho gayi — ab intro me wohi emojis dikhengi." if captured else "") +
                "\n\nDekhne ke liye: <code>/showaitext</code>\n"
                "Default par wapas: <code>/clearaitext</code>",
                parse_mode="HTML"); return

        elif state == ST_NEWBTN_LABEL:
            label = (msg.text or "").strip()
            if not label or len(label) > 40:
                await msg.reply_text("⚠️ Label 1-40 chars ka ho. Dobara bhejo:"); return
            owner_edit_state[uid] = {"state": ST_NEWBTN_TEXT, "label": label}
            await msg.reply_text(
                f"Step 2/3 — <b>{html.escape(label)}</b> button dabane par kya jawab aaye?\n\n"
                f"Text bhejo (premium emoji seedha pick karo, ID ki zaroorat nahi):",
                parse_mode="HTML"); return

        elif state == ST_NEWBTN_TEXT:
            label = si.get("label", "")
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Text bhejo."); return
            captured = _capture_custom_emojis(msg)
            owner_edit_state[uid] = {"state": ST_NEWBTN_MEDIA, "label": label,
                                     "text": text_val, "entities": captured}
            await msg.reply_text(
                f"Step 3/3 — Optional media bhejo (photo/video) jo button ke jawab ke saath aaye — "
                f"ya <code>/skip</code> likho agar media nahi chahiye:",
                parse_mode="HTML"); return

        elif state == ST_NEWBTN_MEDIA:
            label = si.get("label", "")
            text_val = si.get("text", "")
            captured = si.get("entities", [])
            media = None
            if msg.text and msg.text.strip().lower() in ("/skip", "skip"):
                pass
            elif msg.photo or msg.video:
                fid = msg.photo[-1].file_id if msg.photo else msg.video.file_id
                ftype = "photo" if msg.photo else "video"
                media = {"type": ftype, "file_id": fid}
            else:
                await msg.reply_text("⚠️ Photo/video bhejo, ya /skip likho."); return
            bid = _custom_btn_id_from_label(label)
            btn = {"id": bid, "label": label}
            if captured:
                btn["text"] = {"text": text_val, "entities": captured}
            else:
                btn["text"] = text_val
            if media:
                btn["media"] = media
            c = load_config()
            btns = list(c.get("custom_menu_buttons", []) or [])
            btns.append(btn)
            c["custom_menu_buttons"] = btns
            save_config(c)
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(
                f"✅ Button ban gaya: <b>{html.escape(label)}</b>\n\n"
                f"Ab /command menu me dikhega. Dabane par ye jawab aayega"
                + (" + media." if media else ".") +
                f"\n\nButton hatane ke liye: /editbtnlabel {bid} se naam badlo ya config se hatao.",
                parse_mode="HTML"); return

        elif state == ST_RM_CHAMP:
            ch = _norm_channel_arg(msg.text or "")
            if not ch:
                await msg.reply_text("⚠️ Sahi username bhejo (jaise @scamkol):"); return
            owner_edit_state[uid] = {"state": None}
            added, ok = await _remove_from_champions(context.bot, ch)
            await msg.reply_text(
                f"✅ <b>@{html.escape(ch)}</b> champions se hata diya — points same hain. "
                f"({added} calls exclude ki gayi)\n\n"
                f"Fresh 2x+ call par wapas aa jayega.\n"
                f"Post 134: {'update ho gayi' if ok else 'edit nahi hui — /updatechampions se try karo'}",
                parse_mode="HTML"); return

        elif state == ST_RM_LB:
            ch = _norm_channel_arg(msg.text or "")
            if not ch:
                await msg.reply_text("⚠️ Sahi username bhejo (jaise @scamkol):"); return
            owner_edit_state[uid] = {"state": None}
            ok = await _remove_from_leaderboard(context.bot, ch)
            await msg.reply_text(
                f"✅ <b>@{html.escape(ch)}</b> leaderboard se hata diya — points same hain.\n\n"
                f"Fresh 2x+ call par wapas aa jayega.\n"
                f"Post 136: {'update ho gayi' if ok else 'edit nahi hui — /updateleaderboard se try karo'}",
                parse_mode="HTML"); return

        elif state == ST_LANG_RANGE_PICK:
            lang = si.get("lang", "")
            parts = (msg.text or "").strip().split()
            if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
                await msg.reply_text("⚠️ Range aise bhejo: <code>2 10</code>", parse_mode="HTML"); return
            low, high = int(parts[0]), int(parts[1])
            if low > high:
                low, high = high, low
            owner_edit_state[uid] = {"state": ST_LANG_RANGE_TMPL, "lang": lang,
                                     "low": low, "high": high}
            await msg.reply_text(
                f"✅ Range set: <b>{lang.title()} {low}X – {high}X</b>\n\n"
                f"Ab template text bhejo:",
                parse_mode="HTML"); return

        elif state == ST_BROADCAST_PICK:
            sel_text = (msg.text or "").strip()
            d = si.get("all_users", load_users_dict())
            # FIX: entries created by _seed_known_members() during the old data-loss
            # recovery are placeholders with fake negative IDs (never real Telegram
            # accounts) — they can never receive a DM. Sending to them was the reason
            # almost every broadcast came back "Sent: 0". Real users upsert over these
            # once they interact, so it's always safe to skip whatever placeholders remain.
            d = {k: v for k, v in d.items() if not v.get("_placeholder")}
            if sel_text.lower() == "all":
                selected_ids = [int(k) for k in d.keys()]
            else:
                parts = [p.strip().lstrip("@") for p in sel_text.replace(",", "\n").split("\n") if p.strip()]
                selected_ids = []
                for k, v in d.items():
                    uname = (v.get("username") or "").lower()
                    if uname and uname in [p.lower() for p in parts]:
                        selected_ids.append(int(k))
                    elif k in parts:
                        selected_ids.append(int(k))
            if not selected_ids:
                await msg.reply_text("⚠️ No matching users found. Try again or send <code>all</code>.", parse_mode="HTML"); return
            owner_edit_state[uid] = {"state": ST_BROADCAST_MSG, "targets": selected_ids}
            await msg.reply_text(
                f"✅ <b>{len(selected_ids)} users selected.</b>\n\n"
                f"Now send your broadcast message (text, photo, or video with caption).\n\n"
                f"💡 Bold/italic/links aur premium emoji seedha Telegram ke apne formatting/emoji "
                f"se laga kar bhejein — jo bhi type karein wahi sab users tak jayega, koi HTML tag "
                f"ya emoji ID manually set karne ki zaroorat nahi.",
                parse_mode="HTML"
            ); return

        elif state == ST_BROADCAST_MSG:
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


        elif state == ST_KOLBROADCAST_MSG:
            # KOL_BROADCAST_NOV25: owner sent the template - resolve the
            # channel owners first (linked owner, else channel creator),
            # then show a preview rendered for the first recipient.
            # Nothing is sent to owners until "Send" is tapped.
            draft = _broadcast_draft_from_msg(msg)
            status = None
            try:
                status = await msg.reply_text("⏳ Resolving channel owners...")
            except Exception:
                pass
            recipients, no_owner = await _kol_resolve_recipients(context, si.get("kol_channels"))
            if status is not None:
                try: await status.delete()
                except Exception: pass
            if not recipients:
                owner_edit_state[uid] = {"state": None}
                no_txt = ""
                if no_owner:
                    no_txt = "\n\nNo owner found for: " + ", ".join("@" + _display_handle(c) for c in no_owner[:10])
                await msg.reply_text(
                    "⚠️ No channel owners found - nothing to send." + no_txt +
                    "\n\nCheck that the channels are tracked and the bot is admin in them, then try again.",
                    parse_mode="HTML")
                return
            owner_edit_state[uid] = {"state": ST_KOLBROADCAST_PREVIEW,
                                     "draft": draft,
                                     "recipients": recipients,
                                     "no_owner": no_owner,
                                     "is_media": bool(msg.photo or msg.video),
                                     "kol_channels": si.get("kol_channels"),
                                     "kol_custom": si.get("kol_custom"),
                                     "kol_unknown": si.get("kol_unknown", [])}
            await _kolbroadcast_show_preview(context, uid, draft, recipients, no_owner)
            return

        elif state == ST_KOLBROADCAST_PREVIEW:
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
                    "✏️ <b>Rewrite</b>\n\nSend the new template message (text, photo, or video with caption).\n\n"
                    "Use <code>{Username}</code> for the owner's username and "
                    "<code>{Channel}</code> for the channel name.",
                    parse_mode="HTML"); return
            await msg.reply_text(
                "👀 Preview is open - nothing has been sent yet.\n\n"
                "Use the buttons below, or just type <b>send</b>:\n"
                "✅ <b>Send</b> - send to all KOL owners\n"
                "✏️ <b>Rewrite</b> - write a new template\n"
                "❌ <b>Cancel</b> - send nothing",
                parse_mode="HTML", reply_markup=_kolbroadcast_preview_kb()); return

        elif state == ST_EDIT_BROADCAST_MSG:
            bid = si.get("broadcast_id")
            owner_edit_state[uid] = {"state": None}
            d = load_broadcasts()
            rec = d.get("items", {}).get(bid)
            if not rec:
                await msg.reply_text(f"⚠️ Broadcast {bid} ab log mein nahi mila — shayad delete ho chuka hai.")
                return
            is_media = rec.get("is_media")
            new_txt  = msg.text or msg.caption or ""
            new_ents = msg.entities if msg.text else msg.caption_entities
            ok = fail = 0
            for i, m in enumerate(rec.get("messages", [])):
                try:
                    if is_media:
                        await context.bot.edit_message_caption(
                            chat_id=m["chat_id"], message_id=m["message_id"],
                            caption=new_txt, caption_entities=new_ents)
                    else:
                        await context.bot.edit_message_text(
                            chat_id=m["chat_id"], message_id=m["message_id"],
                            text=new_txt, entities=new_ents)
                    ok += 1
                except BadRequest as e_bad:
                    err_str = str(e_bad).lower()
                    if "not modified" in err_str:
                        ok += 1  # identical content — not a real failure
                    else:
                        fail += 1
                        logger.warning(f"editbroadcast: could not edit {m} — {e_bad}")
                except Exception as e:
                    fail += 1
                    logger.warning(f"editbroadcast: could not edit {m} — {e}")
                if (i + 1) % 25 == 0:
                    await asyncio.sleep(1)
            await msg.reply_text(
                f"✏️ <b>Broadcast {bid} Edited</b>\n"
                f"✅ Updated: {ok} | ⚠️ Couldn't update (already deleted/blocked): {fail}",
                parse_mode="HTML")
            return

        elif state == ST_MEDIABROADCAST_MSG:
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

        if state == ST_XEM_BULK:
            low, high = int(si["low"]), int(si["high"])
            vals = _parse_bulk_xem(msg.text or "")
            if not vals:
                await msg.reply_text(
                    "⚠️ Koi ID pehchani nahi gayi. Format check karo:\n"
                    "<code>Bnb: 5843674404914994680</code> (ek line per emoji).",
                    parse_mode="HTML"); return
            owner_edit_state[uid] = {"state": None}
            pack = _xem_build_pack(low, high, vals)
            c = load_config()
            packs = [r for r in c.get("x_emoji_packs", [])
                     if not (int(r.get("low", 0)) == low and int(r.get("high", 0)) == high)]
            packs.append({"low": low, "high": high, "pack": pack,
                          "set_at": datetime.utcnow().isoformat()})
            packs.sort(key=lambda r: int(r.get("low", 0)))
            c["x_emoji_packs"] = packs
            save_config(c)
            _missing = [label for label, key in
                        [("BNB","chain.BNB"),("ETH","chain.ETH"),("SOL","chain.SOL"),
                         ("TON","chain.TON"),("BASE","chain.BASE"),("RH","chain.RH"),
                         ("ARC","chain.ARC"),
                         ("Crystal ball","crystal"),("Teer","teer"),("Caller","caller"),
                         ("Twitter","twitter"),("Trade","trade"),("Details","details"),
                         ("Dex","dex"),("Dev","dev")]
                        if key not in vals]
            _miss_note = f"\n\n⚠️ Ye set nahi huye (built-in default use hoga): {', '.join(_missing)}" if _missing else ""
            await msg.reply_text(
                f"🎉 <b>Ho gaya!</b> {len(vals)}/{len(XEM_STEPS)} emoji IDs mil gayeen.\n\n"
                f"<b>{low}X – {high}X</b> ki saari alerts ab in emojis ke saath jayengi.\n\n"
                f"{_xem_pack_summary(pack)}{_miss_note}\n\n"
                f"📋 /listxemojis · 🗑 /removexemojis N", parse_mode="HTML"); return

        if state == ST_XEM_RANGE:
            raw  = (msg.text or "").strip()
            nums = re.findall(r"\d+", raw)
            if len(nums) < 2:
                await msg.reply_text(
                    "⚠️ Do number bhejo — kitne X se kitne X tak.\n"
                    "Misal: <code>31 40</code>", parse_mode="HTML"); return
            low, high = int(nums[0]), int(nums[1])
            if low > high:
                low, high = high, low
            if low < 2:
                await msg.reply_text("⚠️ Range 2X se shuru hoti hai. Dobara bhejo."); return
            owner_edit_state[uid] = {"state": ST_XEM_EMOJI, "low": low,
                                     "high": high, "idx": 0, "vals": {}}
            await msg.reply_text(
                f"✅ Range set: <b>{low}X – {high}X</b>\n\n"
                f"Ab main ek ek kar ke 14 emoji IDs maangunga.\n\n"
                f"1/{len(XEM_STEPS)} — <b>{XEM_STEPS[0][1]}</b> ki ID bhejo:\n"
                f"(blue pack wali hi rakhni ho to /skip)", parse_mode="HTML"); return

        elif state == ST_XEM_EMOJI:
            raw  = (msg.text or "").strip()
            idx  = int(si.get("idx", 0))
            vals = dict(si.get("vals") or {})
            key, label = XEM_STEPS[idx]
            if raw.lower() in ("/skip", "skip"):
                pass
            else:
                digits = re.sub(r"\D", "", raw)
                # Agar owner ne seedha premium emoji bheji ho to uski ID le lo
                try:
                    for _e in (msg.entities or []):
                        if _e.type == "custom_emoji" and _e.custom_emoji_id:
                            digits = str(_e.custom_emoji_id); break
                except Exception:
                    pass
                if not digits or len(digits) < 10:
                    await msg.reply_text(
                        f"⚠️ Ye sahi emoji ID nahi lagti.\n\n"
                        f"<b>{label}</b> ki ID sirf numbers me hoti hai, jaise "
                        f"<code>5818848205453927129</code>.\n\n"
                        f"Dobara bhejo, ya /skip.", parse_mode="HTML"); return
                vals[key] = int(digits)
            idx += 1
            if idx < len(XEM_STEPS):
                owner_edit_state[uid] = {"state": ST_XEM_EMOJI, "low": si["low"],
                                         "high": si["high"], "idx": idx, "vals": vals}
                await msg.reply_text(
                    f"✅ Save.\n\n{idx + 1}/{len(XEM_STEPS)} — "
                    f"<b>{XEM_STEPS[idx][1]}</b> ki ID bhejo:\n"
                    f"(ya /skip)", parse_mode="HTML"); return
            owner_edit_state[uid] = {"state": None}
            low, high = int(si["low"]), int(si["high"])
            pack = _xem_build_pack(low, high, vals)
            c = load_config()
            packs = [r for r in c.get("x_emoji_packs", [])
                     if not (int(r.get("low", 0)) == low and int(r.get("high", 0)) == high)]
            packs.append({"low": low, "high": high, "pack": pack,
                          "set_at": datetime.utcnow().isoformat()})
            packs.sort(key=lambda r: int(r.get("low", 0)))
            c["x_emoji_packs"] = packs
            save_config(c)
            await msg.reply_text(
                f"🎉 <b>Ho gaya!</b>\n\n"
                f"<b>{low}X – {high}X</b> ki saari alerts ab in emojis ke saath "
                f"jayengi.\n\n{_xem_pack_summary(pack)}\n"
                f"📋 /listxemojis · 🗑 /removexemojis N", parse_mode="HTML"); return

        elif state == ST_DROPSKIP_CH:
            ch = _norm_channel_arg(msg.text or "")
            if not ch or " " in ch:
                await msg.reply_text("⚠️ Sahi channel username bhejo, jaise <code>@kolname</code> (ya /cancel).",
                                     parse_mode="HTML"); return
            known = {str(c).lstrip("@").lower() for c in _ranking_channels()}
            note = "" if ch in known else "\n⚠️ Ye channel abhi tracked list me nahi mila — username check kar lein."
            owner_edit_state[uid] = {"state": ST_DROPSKIP_PAT, "ch": ch}
            await msg.reply_text(
                f"📉 <b>@{html.escape(ch)}</b> ke liye pattern chuno:{note}\n\n"
                f"Ya khud likho: <code>post skip</code> — jaise <code>1 4</code> "
                f"(1 post, phir 4 chhor do).",
                parse_mode="HTML", reply_markup=_dropskip_preset_kb(ch)); return

        elif state == ST_DROPSKIP_PAT:
            nums = re.findall(r"\d+", msg.text or "")
            if len(nums) < 2 or int(nums[0]) < 1:
                await msg.reply_text("⚠️ Do numbers bhejo: <code>post skip</code>, jaise <code>1 2</code> (ya /cancel).",
                                     parse_mode="HTML"); return
            ch = si.get("ch", "")
            owner_edit_state[uid] = {"state": None}
            await msg.reply_text(_dropskip_apply(ch, int(nums[0]), int(nums[1])), parse_mode="HTML"); return

        elif state == ST_SETPROMOLINK:
            owner_edit_state[uid] = {"state": None}
            raw = (msg.text or "").strip()
            lines = [l.strip() for l in raw.split("\n") if l.strip()]
            if len(lines) < 2:
                await msg.reply_text("⚠️ Send text and URL on separate lines.\nFormat:\n<code>Your text\nhttps://url</code>", parse_mode="HTML"); return
            promo_text = lines[0]
            promo_url  = lines[-1]
            if not promo_url.startswith("http"):
                await msg.reply_text("⚠️ Last line must be a valid URL starting with http/https."); return
            _old = load_config().get("promo_link") or {}
            cfg_set("promo_link", {"text": promo_text, "url": promo_url,
                                   "emoji_id": _old.get("emoji_id") or PROMO_EMOJI_ID,
                                   "set_at": datetime.utcnow().isoformat()})
            owner_edit_state[uid] = {"state": ST_SETPROMO_EMOJI}
            await msg.reply_text(
                f"✅ <b>Promo Link Set for 12 Hours</b>\n\n"
                f"Text: {html.escape(promo_text)}\nURL: {html.escape(promo_url)}\n\n"
                f"🔮 <b>Ab premium emoji ki ID bhejo</b> — jo emoji is text ke "
                f"aage lagegi.\n\n"
                f"• Emoji ID aisi hoti hai: <code>5773906204539493747</code>\n"
                f"• Purani/default emoji rakhni ho to bhejo: /skip\n\n"
                f"ℹ️ Ye link har post ke sabse neeche (Champion/Leaderboard KOL "
                f"ke baad, 1 khali line chhod kar) show hoga.",
                parse_mode="HTML"
            ); return

        elif state == ST_SETPROMO_EMOJI:
            raw = (msg.text or "").strip()
            promo = load_config().get("promo_link") or {}
            if raw.lower() in ("/skip", "skip"):
                owner_edit_state[uid] = {"state": None}
                await msg.reply_text(
                    f"✅ Default premium emoji use hogi "
                    f"(<code>{promo.get('emoji_id') or PROMO_EMOJI_ID}</code>).",
                    parse_mode="HTML"); return
            digits = re.sub(r"\D", "", raw)
            if not digits or len(digits) < 10:
                await msg.reply_text(
                    "⚠️ Ye sahi emoji ID nahi lagti.\n\n"
                    "Premium emoji ID sirf numbers me hoti hai, jaise "
                    "<code>5773906204539493747</code>.\n\n"
                    "Dobara bhejo, ya /skip likho.", parse_mode="HTML"); return
            owner_edit_state[uid] = {"state": None}
            promo["emoji_id"] = int(digits)
            cfg_set("promo_link", promo)
            await msg.reply_text(
                f"✅ <b>Premium emoji set!</b>\n\n"
                f"ID: <code>{digits}</code>\n\n"
                f"Ab promo line har post ke sabse neeche is emoji ke saath "
                f"show hogi.", parse_mode="HTML"); return

        elif state == ST_SET_PUBLIC_TEXT:
            cmdkey = si.get("cmd")
            new_txt = msg.text or msg.caption
            if not new_txt:
                await msg.reply_text("⚠️ Text bhejo (photo/video ke liye /setcommandmedia use karo)."); return
            owner_edit_state[uid] = {"state": None}
            # Premium emoji auto-capture: message ki custom_emoji entities
            # save kar lo, taake template premium emojis ke saath render ho
            # bina owner ko emoji ID type karne ki zaroorat.
            captured = _capture_custom_emojis(msg)
            c = load_config(); pt = c.get("public_texts", {})
            if captured:
                pt[cmdkey] = {"text": new_txt, "entities": captured}
            else:
                pt[cmdkey] = new_txt
            c["public_texts"] = pt; save_config(c)
            await msg.reply_text(
                f"✅ <b>/{cmdkey}</b> ka text update ho gaya!"
                + (f"\n\n🎯 {len(captured)} premium emoji capture ho gayi — ab template me wohi emojis dikhengi." if captured else "") +
                f"\n\nDekhne ke liye: <code>/showtext {cmdkey}</code>\n"
                f"Default par wapas: <code>/cleartext {cmdkey}</code>",
                parse_mode="HTML"); return

        elif state == ST_ADD_DROPPED_VID:
            # Theme /adddroppedvideo <theme> se state me aayi thi — usi ki pool
            # me add karo (na mili to agli rotation theme).
            _st = owner_edit_state.get(uid, {}) or {}
            _tname = _st.get("theme") or get_dropped_theme()
            _theme = DROPPED_THEMES.get(_tname) or get_dropped_theme_cfg()
            owner_edit_state[uid] = {"state": None}
            if msg.video or msg.animation:
                media_obj = msg.video or msg.animation
                ftype = "gif" if msg.animation else "video"
                vids = load_config().get(_theme["video_key"], []) or []
                if len(vids) >= 20:
                    await msg.reply_text(
                        f"⚠️ Maximum 20 {_theme['label']} videos allowed.\n"
                        "Use /removedroppedvideo N to remove one first."
                    ); return
                vids.append({"file_id": media_obj.file_id, "type": ftype})
                cfg_set(_theme["video_key"], vids)
                await msg.reply_text(
                    f"✅ <b>{_theme['label']} Video #{len(vids)} Added!</b>\n\n"
                    f"Total stored: <b>{len(vids)}/20</b> ({_theme['label']} theme)\n"
                    f"Ye video sirf <b>{_theme['label']}</b> theme ki posts par rotate hogi.\n\n"
                    f"Use /listdroppedvideos to see all · /adddroppedvideo to add more",
                    parse_mode="HTML"); return
            else:
                await msg.reply_text("⚠️ Please send a video file. No changes made."); return

        elif state == ST_ADD_CP_MEDIA:
            owner_edit_state[uid] = {"state": None}
            media_obj = msg.video or msg.animation or (msg.photo[-1] if msg.photo else None)
            if media_obj:
                ftype = "photo" if msg.photo and not (msg.video or msg.animation) else (
                        "gif" if msg.animation else "video")
                med = load_config().get("cp_media", [])
                if len(med) >= CP_MAX_MEDIA:
                    await msg.reply_text(
                        f"⚠️ Maximum {CP_MAX_MEDIA} CheesePad videos already stored.\n"
                        f"/removecpmedia N se ek hatao pehle."
                    ); return
                med.append({"file_id": media_obj.file_id, "type": ftype})
                cfg_set("cp_media", med)
                await msg.reply_text(
                    f"✅ <b>CheesePad Video #{len(med)} Added!</b>\n\n"
                    f"Total stored: <b>{len(med)}/{CP_MAX_MEDIA}</b>\n"
                    f"Har CheesePad post par rotate hogi.\n\n"
                    f"/listcpmedia · /addcpmedia",
                    parse_mode="HTML"); return
            else:
                await msg.reply_text("⚠️ Video / GIF / photo bhejo. Koi change nahi hua."); return

        elif state in (ST_ADD_CPD_MEDIA, ST_ADD_PSD_MEDIA):
            kind = "cp" if state == ST_ADD_CPD_MEDIA else "ps"
            mx   = CPD_MAX_MEDIA if kind == "cp" else PSD_MAX_MEDIA
            label = "🧀 CheesePad" if kind == "cp" else "🩷 PinkSale"
            owner_edit_state[uid] = {"state": None}
            media_obj = msg.video or msg.animation or (msg.photo[-1] if msg.photo else None)
            if media_obj:
                ftype = "photo" if msg.photo and not (msg.video or msg.animation) else (
                        "gif" if msg.animation else "video")
                med = load_config().get(f"{kind}d_media", [])
                if len(med) >= mx:
                    await msg.reply_text(
                        f"⚠️ Maximum {mx} {label} details media already stored.\n"
                        f"/remove{kind}dmedia N se ek hatao pehle."); return
                med.append({"file_id": media_obj.file_id, "type": ftype})
                cfg_set(f"{kind}d_media", med)
                await msg.reply_text(
                    f"✅ <b>{label} Details Media #{len(med)} Added!</b>\n\n"
                    f"Total stored: <b>{len(med)}/{mx}</b>\n"
                    f"Bot ke andar aane wali token details ke sath rotate hogi.\n\n"
                    f"/list{kind}dmedia · /add{kind}dmedia", parse_mode="HTML"); return
            else:
                await msg.reply_text("⚠️ Video / GIF / photo bhejo. Koi change nahi hua."); return

        elif state == ST_ADD_PS_MEDIA:
            owner_edit_state[uid] = {"state": None}
            media_obj = msg.video or msg.animation or (msg.photo[-1] if msg.photo else None)
            if media_obj:
                ftype = "photo" if msg.photo and not (msg.video or msg.animation) else (
                        "gif" if msg.animation else "video")
                med = load_config().get("ps_media", [])
                if len(med) >= PS_MAX_MEDIA:
                    await msg.reply_text(
                        f"⚠️ Maximum {PS_MAX_MEDIA} PinkSale media already stored.\n"
                        f"/removepsmedia N se ek hatao pehle."
                    ); return
                med.append({"file_id": media_obj.file_id, "type": ftype})
                cfg_set("ps_media", med)
                await msg.reply_text(
                    f"✅ <b>PinkSale Media #{len(med)} Added!</b>\n\n"
                    f"Total stored: <b>{len(med)}/{PS_MAX_MEDIA}</b>\n"
                    f"Har PinkSale post par rotate hongi.\n\n"
                    f"/listpsmedia · /addpsmedia",
                    parse_mode="HTML"); return
            else:
                await msg.reply_text("⚠️ Video / GIF / photo bhejo. Koi change nahi hua."); return

        elif state == ST_DROPPED_TMPL:
            owner_edit_state[uid] = {"state": None}
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            # FIX: previously this saved msg.text/caption raw, which silently
            # drops any premium-emoji entity info Telegram attaches when the
            # owner types/picks a premium emoji directly — the underlying
            # placeholder character got saved with no ID, so it rendered as a
            # wrong/plain emoji later ("emojis kharab ho rahi hain"). Now we
            # capture those custom_emoji entities and bake each one in as an
            # explicit [[emoji:ID]] tag at its exact position (UTF-16 safe) —
            # prepare_owner_emojis() already understands this syntax at send
            # time, so the owner never has to look up/paste a numeric emoji
            # ID by hand; picking the premium emoji is enough.
            entities = list(msg.entities or msg.caption_entities or [])
            custom_ents = sorted(
                [e for e in entities if e.type == "custom_emoji"],
                key=lambda e: e.offset
            )
            if custom_ents:
                text_utf16 = text_val.encode('utf-16-le')
                parts = []
                prev = 0
                for ent in custom_ents:
                    s = ent.offset * 2
                    e_ = (ent.offset + ent.length) * 2
                    parts.append(text_utf16[prev:s])
                    parts.append(f"[[emoji:{ent.custom_emoji_id}]]".encode('utf-16-le'))
                    prev = e_
                parts.append(text_utf16[prev:])
                text_val = b''.join(parts).decode('utf-16-le')
            cfg_set("dropped_call_template", text_val)
            await msg.reply_text(
                "✅ <b>Dropped-Call Template Saved!</b>\n\n"
                "Ab jab bhi koi KOL pehli baar call kare ga, isi template se post hogi.\n"
                "/showdroppedtemplate se dekh sakte ho.",
                parse_mode="HTML"); return

        elif state == ST_KOL_DROPPED_TMPL:
            channel = si["channel"]
            owner_edit_state[uid] = {"state": None}
            text_val = msg.text or msg.caption
            if not text_val:
                await msg.reply_text("⚠️ Template text bhejo."); return
            entities = list(msg.entities or msg.caption_entities or [])
            custom_ents = sorted(
                [e for e in entities if e.type == "custom_emoji"],
                key=lambda e: e.offset
            )
            if custom_ents:
                text_utf16 = text_val.encode('utf-16-le')
                parts = []
                prev = 0
                for ent in custom_ents:
                    s = ent.offset * 2
                    e_ = (ent.offset + ent.length) * 2
                    parts.append(text_utf16[prev:s])
                    parts.append(f"[[emoji:{ent.custom_emoji_id}]]".encode('utf-16-le'))
                    prev = e_
                parts.append(text_utf16[prev:])
                text_val = b''.join(parts).decode('utf-16-le')
            c = load_config()
            lang = (c.get("channel_language", {}) or {}).get(channel)
            if lang and lang != "english":
                templates = c.get("lang_dropped_templates", {})
                templates[lang] = text_val
                c["lang_dropped_templates"] = templates
                save_config(c)
                _grp_count = len([k for k, v in (c.get("channel_language", {}) or {}).items() if v == lang])
                flag = {"chinese": "🇨🇳", "vietnamese": "🇻🇳", "turkish": "🇹🇷", "russian": "🇷🇺"}.get(lang, "")
                await msg.reply_text(
                    f"✅ <b>{flag} {lang.title()} group — Dropped-Call Template Saved!</b>\n\n"
                    f"Ye {_grp_count} {lang}-tagged KOL(s) sab pe apply hoga jab bhi koi unme se pehli baar call kare "
                    f"(sirf @{channel} pe nahi).",
                    parse_mode="HTML"
                ); return
            templates = c.get("channel_dropped_templates", {})
            templates[channel] = text_val
            c["channel_dropped_templates"] = templates
            save_config(c)
            await msg.reply_text(
                f"✅ <b>@{channel} — Dropped-Call Template Saved!</b>\n\n"
                f"Ab jab yeh KOL pehli baar call kare ga, isi (uski apni language wali) template se post hogi.\n"
                f"/showkoldroppedtemplate {channel} se dekh sakte ho.",
                parse_mode="HTML"); return

        elif state == ST_BROADCAST_PREVIEW:
            # Preview khula hai - message se kuch send nahi hota; buttons use karo.
            await msg.reply_text(
                "👀 Preview khula hai - abhi kuch send nahi hua.\n\n"
                "Neeche wale buttons se karo:\n"
                "✅ <b>Send karo</b> - users ko bhej do\n"
                "✏️ <b>Dobara likho</b> - naya message likho\n"
                "❌ <b>Cancel karo</b> - kuch mat bhejo",
                parse_mode="HTML"); return

    # /setkolowner multi-step state handler
    if uid in OWNER_IDS and uid in owner_edit_state:
        si_ko = owner_edit_state.get(uid, {})
        if si_ko.get("state") == ST_SETKOLOWNER_CH:
            owner_edit_state[uid] = {"state": None}
            ch_input = (msg.text or "").strip().lstrip("@")
            if not ch_input:
                await msg.reply_text("⚠️ Channel username valid nahi hai."); return
            channels = load_channels()
            if ch_input.lower() not in [c.lower() for c in channels]:
                await msg.reply_text(
                    f"⚠️ @{ch_input} tracked channels mein nahi hai.\n"
                    "Sirf tracked channels ke owners set ho sakte hain."); return
            owner_edit_state[uid] = {"state": ST_SETKOLOWNER_USER, "channel": ch_input.lower()}
            await msg.reply_text(
                f"✅ Channel: @{ch_input}\n\n"
                "Ab us user ka Telegram username bhejo jise is channel ki sab call updates milein.\n"
                "(Format: @username  ya sirf username)",
                parse_mode="HTML"); return
        elif si_ko.get("state") == ST_SETKOLOWNER_USER:
            owner_edit_state[uid] = {"state": None}
            pending_ch = si_ko.get("channel","")
            user_input = (msg.text or "").strip().lstrip("@")
            if not user_input:
                await msg.reply_text("⚠️ Valid username nahi mila."); return
            # Lookup user ID by username from our users DB
            d = load_users_dict()
            found_id = None
            for uid_str, udata in d.items():
                if (udata.get("username") or "").lower() == user_input.lower():
                    found_id = int(uid_str)
                    break
            if not found_id:
                await msg.reply_text(
                    f"⚠️ @{user_input} ka Telegram ID nahi mila bot ke users mein.\n\n"
                    "User ne pehle bot se /start karna chahiye taake bot uska ID store kare.\n\n"
                    "Agar aap directly numeric ID jaante ho, use karein:\n"
                    f"<code>/setkolownerid {pending_ch} NUMERIC_USER_ID</code>",
                    parse_mode="HTML"); return
            kol_owners = load_kol_owners()
            kol_owners[pending_ch] = found_id
            save_kol_owners(kol_owners)
            await msg.reply_text(
                f"✅ <b>KOL Owner Set!</b>\n\n"
                f"Channel: @{pending_ch}\n"
                f"Owner: @{user_input} (ID: {found_id})\n\n"
                f"Ab se @{pending_ch} ki har call milestone alert directly @{user_input} ke DM mein jaegi.",
                parse_mode="HTML"); return

    # AI helper — user ne Ask AI button dabaya ya /ask bheja, ab sawal bhej raha hai
    if uid in AI_ASK_USERS and msg.text and not msg.text.startswith("/"):
        if _ai_timed_out(uid):
            # 5 minute se zyada khamoshi — AI chat khud band, dobara Ask AI dabana hoga
            await msg.reply_text("The AI chat closed after 5 minutes of no use. "
                                 "Tap Ask AI again to continue.")
            return
        await handle_ai_question(update, msg)
        return

    # Channel / Twitter lookup
    if msg.text and not msg.text.startswith("/"):
        handled = await handle_lookup(update, msg.text)
        if handled: return

    # CA paste (DM) -> TOKEN's DATA card
    if msg.text and not msg.text.startswith("/"):
        _ca = extract_ca_text(msg.text)
        if _ca:
            await cmd_ca_lookup(msg, _ca)
            return

# ─── Post init ────────────────────────────────────────────────────────────────
async def post_init(application: Application):
    # ── SPEED FIX ────────────────────────────────────────────────────────
    # Har blocking network call asyncio.to_thread() se chalti hai — scan_job,
    # monitoring_job (bulk+priority), refresh_channel_calls_live (/record),
    # leaderboard_job, champions_job sab isi SHARED thread pool se guzarte
    # hain. Pool chhota ho to yeh sab ek dusre ko block karte hain: /record
    # 15s tak la ho jata hai, nayi calls ka entry-MC fetch late hota hai, aur
    # monitoring tick ka dex-check thread na milne ki wajah se skip ho kar
    # X alert miss/late kar deta hai — bawajood iske ke per-call timeout
    # chhota tha, thread hi available nahi tha shuru karne ke liye.
    # Pool bara kiya (24 → 96 default) taake in sab jobs ko humesha khaali
    # thread mile aur koi bhi cheez doosri ke peeche queue mein na atke.
    try:
        _loop = asyncio.get_running_loop()
        _loop.set_default_executor(
            ThreadPoolExecutor(max_workers=int(os.environ.get("WIZARD_MAX_WORKERS", "96") or 96), thread_name_prefix="wizard"))
    except Exception as _e_ex:
        logger.warning(f"executor resize failed: {_e_ex}")
    await application.bot.set_my_commands([
        BotCommand("start",     "Welcome & Bot Info"),
        BotCommand("command",   "Command Center"),
        BotCommand("ask",       "Ask the AI helper a question"),
        BotCommand("history",   "Call history of a KOL channel"),
        # DM_ALERT_SETTINGS4_NOV25: /linkme + /linksmart removed - replaced
        # by the Channel Alerts button in All Commands.
        # /subscribe and /unsubscribe removed from the public "/" menu — they're
        # already reachable via the PS button, so listing them here was redundant.
        # The underlying CommandHandlers stay registered below, so the button
        # (and the commands themselves, if typed manually) still work exactly
        # as before — only the menu listing is gone.
    ])
    # Pre-seed known members so they always appear in /myusers even after data loss
    _seed_known_members()
    # Run one-time migration: remove X/Twitter links from stored templates
    try:
        _migrate_remove_x_from_templates()
    except Exception as _me:
        logger.warning(f"Template migration failed: {_me}")
    # Seed: apna channel @WizardScan admin list me (bot iska admin hai)
    try:
        _main_ch = await application.bot.get_chat(TARGET_CHANNEL)
        record_admin_chat(_main_ch, "administrator")
    except Exception as _se:
        logger.warning(f"admin chats seed failed: {_se}")
    logger.info("✅ Bot commands menu set")

# ─── Global error handler ─────────────────────────────────────────────────────
async def _global_error_handler(update, context):
    """Catch every unhandled handler/job exception so one bad update can never
    kill the process (the #1 reason the Railway container kept restarting)."""
    err = context.error
    logger.error(f"Unhandled error: {type(err).__name__}: {err}", exc_info=err)


# ─── Railway health check server ──────────────────────────────────────────────
def _start_health_server():
    """Railway web services kill a deploy that never binds $PORT.
    A tiny stdlib HTTP server on a daemon thread keeps the deploy healthy."""
    port = int(os.environ.get("PORT", "0") or 0)
    if not port:
        return
    try:
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class _H(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok","service":"wizard-scan-bot"}')
            def log_message(self, *a):  # silence access logs
                pass

        srv = HTTPServer(("0.0.0.0", port), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        logger.info(f"✅ Health server listening on :{port}")
    except Exception as e:
        logger.warning(f"Health server failed: {e}")



# ═══════════════════════════════════════════════════════════════════════════════
# BUTTON WIZARDS  (missed call / X fix / buy bots)  +  BUY BOT ENGINE
# ═══════════════════════════════════════════════════════════════════════════════
# Har flow ek hi sawal ek waqt me poochta hai aur jahan mumkin ho buttons deta
# hai. Long "usage" text walls ki jagah ye wizards use hote hain.

wizard_state: dict = {}          # uid -> {"flow","step","data"}

BUYBOTS_FILE = _dp("buy_bots.json")
def load_buybots():   return load_json(BUYBOTS_FILE, {})
def save_buybots(d):  save_json(BUYBOTS_FILE, d)

BUYBOT_CHAINS = [
    ("SOL",  "Solana",     "solana",    "https://solscan.io/tx/"),
    ("ETH",  "Ethereum",   "eth",       "https://etherscan.io/tx/"),
    ("BNB",  "BSC",        "bsc",       "https://bscscan.com/tx/"),
    ("BASE", "Base",       "base",      "https://basescan.org/tx/"),
    ("TON",  "TON",        "ton",       "https://tonviewer.com/transaction/"),
    ("RH",   "Robinhood",  "robinhood", "https://robinhoodchain.blockscout.com/tx/"),
]
BUYBOT_CHAIN_MAP = {c[0]: {"label": c[1], "gecko": c[2], "tx": c[3]} for c in BUYBOT_CHAINS}
BUYBOT_DEXPATH   = {"SOL": "solana", "ETH": "ethereum", "BNB": "bsc",
                    "BASE": "base", "TON": "ton", "RH": "robinhood"}
BUYBOT_EMOJIS    = ["🟢", "🔮", "🚀", "🔥", "💊", "💎"]
BUYBOT_MAX_EMOJIS = 60

# Buy-size tiers — each tier can carry its own media (photo / GIF / video).
BUYBOT_TIERS = [
    ("low",  "Small buys",  "up to $500"),
    ("mid",  "Mid buys",    "$501 – $999"),
    ("high", "Big buys",    "$1,000 and above"),
]
def _buy_tier_key(usd: float) -> str:
    if usd >= 1000: return "high"
    if usd >= 501:  return "mid"
    return "low"


# ─── Generic wizard helpers ───────────────────────────────────────────────────
MISSEDCALL_STEPS = ["channel", "ca", "entry_mc", "ath_mc", "x", "symbol", "link", "chain", "confirm"]
FIXX_STEPS       = ["channel", "ca", "x", "confirm"]
BUYBOT_STEPS     = ["ca", "chain", "symbol", "min_buy", "emoji", "emoji_step",
                    "media_low", "media_mid", "media_high", "link", "confirm"]
BBEDIT_STEPS     = ["value"]

LATEMC_STEPS     = ["channel", "ca", "entry_mc", "ath_mc", "x", "confirm"]
OLDCALL_STEPS    = ["post", "ca", "entry_mc", "ath_mc", "confirm"]  # FIXOLDCALL_NOV18
FREEZE_STEPS     = ["channel", "ca", "confirm"]
XCHECK_STEPS     = ["channel", "ca", "confirm"]

RHFIX_STEPS      = ["post", "entry_mc", "now_mc", "x", "confirm"]

FLOW_STEPS = {"rhfix": RHFIX_STEPS, "missedcall": MISSEDCALL_STEPS, "fixx": FIXX_STEPS,
              "latemc": LATEMC_STEPS, "oldcall": OLDCALL_STEPS, "freeze": FREEZE_STEPS, "xcheck": XCHECK_STEPS,
              "buybot": BUYBOT_STEPS, "bbedit": BBEDIT_STEPS}


def _wiz_rows(pairs, per_row=3):
    """pairs: list of (label, value) -> InlineKeyboard rows with wiz:<value>."""
    rows, row = [], []
    for label, val in pairs:
        row.append(InlineKeyboardButton(label, callback_data=f"wiz:{val}"))
        if len(row) == per_row:
            rows.append(row); row = []
    if row: rows.append(row)
    return rows


def _wiz_kb(pairs, per_row=3, back=True):
    rows = _wiz_rows(pairs, per_row)
    tail = []
    if back: tail.append(InlineKeyboardButton("⬅️ Back", callback_data="wiz:__back"))
    tail.append(InlineKeyboardButton("❌ Cancel", callback_data="wiz:__cancel"))
    rows.append(tail)
    return InlineKeyboardMarkup(rows)


def _wiz_prompt(flow, step, data):
    """Return (text, keyboard) for one wizard step."""
    if flow == "missedcall":
        if step == "channel":
            return ("📡 <b>Skipped Call — Step 1/7</b>\n\nKOL channel ka username bhejo.\n"
                    "Example: <code>@SomeKOL</code>", _wiz_kb([], back=False))
        if step == "ca":
            return ("📡 <b>Step 2/7</b>\n\nToken ka <b>contract address</b> bhejo.", _wiz_kb([]))
        if step == "entry_mc":
            return ("📡 <b>Step 3/8</b>\n\n<b>Call MC</b> bhejo — jis market cap par KOL ne call di thi.\n"
                    "Example: <code>35K</code> · <code>1.2M</code>", _wiz_kb([]))
        if step == "ath_mc":
            return ("📈 <b>Step 4/8</b>\n\nCall ke baad token ka <b>highest/ATH MC</b> kitna gaya?\n"
                    "Live MC nahi — asal highest MC bhejo. Example: <code>129.5K</code>", _wiz_kb([]))
        if step == "x":
            return ("🚀 <b>Step 5/8</b>\n\nToken exact kitna X gaya? Decimal bhi bhej sakte ho.\n"
                    "Example: <code>3.7x</code>. Is par initial alert <b>3X+</b> hoga aur aage ke alerts normal track honge.",
                    _wiz_kb([]))
        if step == "symbol":
            return ("📡 <b>Step 6/8</b>\n\nToken ka <b>naam / symbol</b> bhejo (e.g. <code>PEPE</code>).",
                    _wiz_kb([("⚡ Auto", "auto")], per_row=1))
        if step == "link":
            return ("📡 <b>Step 7/8</b>\n\nKOL ki original call post ka <b>Telegram link</b> bhejo.\n"
                    "Example: <code>https://t.me/SomeKOL/123</code>",
                    _wiz_kb([("⏭ Skip", "skip")], per_row=1))
        if step == "chain":
            return ("📡 <b>Step 8/8</b>\n\n<b>Chain</b> chuno (RH tokens ke liye hamesha RH chuno).",
                    _wiz_kb([("SOL", "SOL"), ("ETH", "ETH"), ("BNB", "BNB"),
                             ("BASE", "BASE"), ("RH", "RH"), ("TON", "TON"),
                             ("⚡ Auto", "auto")]))
        if step == "confirm":
            d = data
            _emc_raw = d.get('entry_mc', '')
            _x_raw   = d.get('x', '')
            _achieved_line = ""
            if _emc_raw and _emc_raw != "auto" and _x_raw and _x_raw != "auto":
                try:
                    _emc_val = parse_mc_string(str(_emc_raw))
                    _x_val   = float(_x_raw)
                    if _emc_val > 0 and _x_val > 0:
                        _achieved_line = (f"Achieved MC (auto-calc): "
                                           f"<b>{fmt_mc(_emc_val * _x_val)}</b>\n")
                except Exception:
                    pass
            return (
                "✅ <b>Confirm Missed Call</b>\n\n"
                f"Channel: <b>@{html.escape(d.get('channel',''))}</b>\n"
                f"CA: <code>{html.escape(d.get('ca',''))}</code>\n"
                f"Call MC: <b>{d.get('entry_mc','—')}</b>\n"
                f"ATH MC: <b>{d.get('ath_mc','—')}</b>\n"
                f"Exact X: <b>{d.get('x','—')}X</b>\n"
                f"Symbol: <b>{d.get('symbol','auto')}</b>\n"
                f"KOL link: {html.escape(d.get('link','') or '—')}\n"
                f"Chain: <b>{d.get('chain','auto')}</b>",
                _wiz_kb([("✅ Add Call", "__confirm")], per_row=1))

    if flow == "fixx":
        if step == "channel":
            return ("🛠 <b>X Update Fix — Step 1/3</b>\n\nKis KOL channel ki call fix karni hai?\n"
                    "Username bhejo, e.g. <code>@SomeKOL</code>", _wiz_kb([], back=False))
        if step == "ca":
            return ("🛠 <b>Step 2/3</b>\n\nUs call ka <b>contract address</b> bhejo.", _wiz_kb([]))
        if step == "x":
            return ("🛠 <b>Step 3/3</b>\n\nKaunsa X post karna hai? Number bhejo (e.g. <code>3</code>)\n"
                    "Ya <b>Auto</b> dabao — bot live/ATH data se saare missing X post kar dega.",
                    _wiz_kb([("🤖 Auto (all missing X)", "auto"), ("2X", "2"), ("3X", "3"),
                             ("5X", "5"), ("10X", "10")]))
        if step == "confirm":
            d = data
            return ("✅ <b>Confirm X Fix</b>\n\n"
                    f"Channel: <b>@{html.escape(d.get('channel',''))}</b>\n"
                    f"CA: <code>{html.escape(d.get('ca',''))}</code>\n"
                    f"X: <b>{d.get('x','auto')}</b>\n\n"
                    "Bot missing X alerts channel me post karega (media na ho to text alert).",
                    _wiz_kb([("✅ Post X Update", "__confirm")], per_row=1))

    if flow == "latemc":
        if step == "channel":
            return ("🔧 <b>Late Track Fix — Step 1/3</b>\n\nKis KOL channel ki call late track hui?\n"
                    "Username bhejo, e.g. <code>@SomeKOL</code>", _wiz_kb([], back=False))
        if step == "ca":
            return ("🔧 <b>Step 2/3</b>\n\nUs token ka <b>contract address</b> bhejo.", _wiz_kb([]))
        if step == "entry_mc":
            return ("🔧 <b>Step 3/5</b>\n\n<b>Asli call MC</b> bhejo — jis MC par KOL ne call di thi.\n"
                    "Example: <code>35K</code> · <code>1.2M</code>", _wiz_kb([]))
        if step == "ath_mc":
            return ("📈 <b>Step 4/5</b>\n\nCall ke baad token ka <b>highest/ATH MC</b> kitna gaya?\n"
                    "Example: <code>129.5K</code>", _wiz_kb([]))
        if step == "x":
            return ("🚀 <b>Step 5/5</b>\n\nToken exact kitna X gaya? Decimal allowed hai.\n"
                    "Example: <code>3.7x</code> — initial alert 3X+ show karega.", _wiz_kb([]))
        if step == "confirm":
            d = data
            return ("✅ <b>Confirm Late Call Fix</b>\n\n"
                    f"Channel: <b>@{html.escape(d.get('channel',''))}</b>\n"
                    f"CA: <code>{html.escape(d.get('ca',''))}</code>\n"
                    f"Call MC: <b>{html.escape(str(d.get('entry_mc','')))}</b>\n"
                    f"ATH MC: <b>{html.escape(str(d.get('ath_mc','')))}</b>\n"
                    f"Exact X: <b>{html.escape(str(d.get('x','')))}X</b>\n\n"
                    "Bot owner ke diye hue MC/X ko use karega, dropped-call post pehle set karega, "
                    "phir highest completed X alert post karke aage tracking jari rakhega.",
                    _wiz_kb([("✅ Fix Karo", "__confirm")], per_row=1))

    if flow == "oldcall":
        if step == "post":
            return ("🕰 <b>Old Call Fix - Step 1/4</b>\n\n"
                    "KOL ki <b>original call post ka link</b> bhejo - woh post jo bot ne "
                    "pehle miss ki ya galat samjhi.\n"
                    "Example: <code>https://t.me/SomeKOL/123</code>",
                    _wiz_kb([], back=False))
        if step == "ca":
            return ("🕰 <b>Step 2/4</b>\n\nUs token ka <b>contract address</b> bhejo.\n"
                    f"Original post: <a href=\"{html.escape(data.get('orig_link',''))}\">{html.escape(data.get('orig_link',''))}</a>",
                    _wiz_kb([]))
        if step == "entry_mc":
            return ("🕰 <b>Step 3/5</b>\n\n"
                    f"Call mili: <b>{html.escape(str(data.get('symbol') or '?'))}</b> "
                    f"@{html.escape(str(data.get('channel','')))} "
                    f"(chain: {html.escape(str(data.get('chain','?')))})\n"
                    f"Bot ne entry MC lagayi: <b>{html.escape(str(data.get('old_entry','?')))}</b> "
                    f"· bot ka X record: <b>{html.escape(str(data.get('old_x','?')))}</b>\n\n"
                    "<b>Asli call MC</b> bhejo - jis MC par KOL ne asal me call di thi.\n"
                    "Example: <code>35K</code> · <code>1.2M</code>", _wiz_kb([]))
        if step == "ath_mc":
            _auto = data.get("ath_auto", "")
            _tx   = data.get("total_x", "")
            _aval = str(data.get("ath_auto_val", ""))
            _btns = [(f"✅ ATH sahi hai ({_auto})", _aval)] if _auto and _aval else []
            return ("📈 <b>Step 4/5</b>\n\n"
                    f"Call MC: <b>{html.escape(str(data.get('entry_mc','')))}</b>\n"
                    f"Bot ka hisab - ATH MC: <b>{html.escape(str(_auto or '—'))}</b> "
                    f"→ total X: <b>{html.escape(str(_tx or '—'))}</b>\n\n"
                    "ATH sahi hai to button dabao, warna sahi <b>ATH MC</b> type karo.\n"
                    "Example: <code>129.5K</code>", _wiz_kb(_btns, per_row=1))
        if step == "confirm":
            d = data
            _top = ""
            try:
                _txv = float(d.get("total_x", "") or 0)
                _ck = d.get("call_key", "")
                _ms = [m for m in milestones_for_ratio(_txv) if m not in sent_milestones.get(_ck, set())]
                if _ms: _top = str(max(_ms))
            except Exception:
                _top = ""
            _alert_line = (f"Post hone wala X alert: <b>{_top}X</b>" if _top else
                           "Koi naya X alert nahi banta (saare pehle se posted ya X 2 se kam).")
            _emc_disp = d.get('entry_mc','')
            _ath_disp = d.get('ath_mc','')
            try:
                _v = parse_mc_string(str(_emc_disp))
                if _v > 0: _emc_disp = fmt_mc(_v)
            except Exception:
                pass
            try:
                _v = parse_mc_string(str(_ath_disp))
                if _v > 0: _ath_disp = fmt_mc(_v)
            except Exception:
                pass
            return ("✅ <b>Confirm Old Call Fix</b>\n\n"
                    f"Original post: <a href=\"{html.escape(d.get('orig_link',''))}\">post link</a>\n"
                    f"Channel: <b>@{html.escape(d.get('channel',''))}</b> · "
                    f"{html.escape(str(d.get('symbol') or '?'))} · Chain: <b>{html.escape(str(d.get('chain','?')))}</b>\n"
                    f"Purani entry: <b>{html.escape(str(d.get('old_entry','?')))}</b> "
                    f"(X record {html.escape(str(d.get('old_x','?')))}, post #{html.escape(str(d.get('old_msg_id','?')))} )\n"
                    f"Sahi call MC: <b>{html.escape(str(_emc_disp))}</b>\n"
                    f"ATH MC: <b>{html.escape(str(_ath_disp))}</b>\n"
                    f"Total X: <b>{html.escape(str(d.get('total_x','')))}X</b>\n"
                    f"{_alert_line}\n\n"
                    "Bot yeh karega:\n"
                    "1️⃣ original post ko call bana dega, baad wali post hata dega\n"
                    "2️⃣ entry MC + points dobara set karega\n"
                    "3️⃣ last X alert post karega, baaki milestones silent mark karega\n"
                    "4️⃣ 'Dropped a Call' post par sahi MC edit karega",
                    _wiz_kb([("✅ Fix Karo", "__confirm")], per_row=1))

    if flow == "freeze":
        if step == "channel":
            return ("⛔ <b>Call Freeze — Step 1/2</b>\n\nKis channel ki call rokni hai?\n"
                    "Username bhejo, e.g. <code>@SomeKOL</code>", _wiz_kb([], back=False))
        if step == "ca":
            return ("⛔ <b>Step 2/2</b>\n\nUs call ka <b>contract address</b> bhejo.", _wiz_kb([]))
        if step == "confirm":
            d = data
            return ("✅ <b>Confirm Freeze</b>\n\n"
                    f"Channel: <b>@{html.escape(d.get('channel',''))}</b>\n"
                    f"CA: <code>{html.escape(d.get('ca',''))}</code>\n\n"
                    "Is call ke aage koi X alert nahi jayegi.",
                    _wiz_kb([("⛔ Freeze Karo", "__confirm")], per_row=1))

    if flow == "xcheck":
        if step == "channel":
            return ("📊 <b>Call Check — Step 1/2</b>\n\nKis channel ki call check karni hai?\n"
                    "Username bhejo, e.g. <code>@SomeKOL</code>", _wiz_kb([], back=False))
        if step == "ca":
            return ("📊 <b>Step 2/2</b>\n\nUs call ka <b>contract address</b> bhejo.", _wiz_kb([]))
        if step == "confirm":
            d = data
            return ("✅ <b>Confirm Check</b>\n\n"
                    f"Channel: <b>@{html.escape(d.get('channel',''))}</b>\n"
                    f"CA: <code>{html.escape(d.get('ca',''))}</code>",
                    _wiz_kb([("📊 Check Karo", "__confirm")], per_row=1))

    if flow == "rhfix":
        if step == "post":
            return ("🛠 <b>RH galat MC fix — Step 1/4</b>\n\n"
                    "Jis channel ki call galat track hui hai, uski <b>post ka link</b> bhejo.\n"
                    "Example: <code>https://t.me/TomDegenInsights/464</code>\n\n"
                    "(Link na ho to token ka contract address bhi bhej sakte ho.)",
                    _wiz_kb([], back=False))
        if step == "entry_mc":
            return ("🛠 <b>Step 2/4</b>\n\n"
                    f"Call mili: <b>{html.escape(str(data.get('symbol') or '?'))}</b> "
                    f"@{html.escape(str(data.get('channel','')))} "
                    f"(chain: {html.escape(str(data.get('chain','?')))})\n"
                    f"Bot ne entry MC lagayi: <b>{html.escape(str(data.get('old_entry','?')))}</b> "
                    f"· bot ka X record: <b>{html.escape(str(data.get('old_x','?')))}</b>\n\n"
                    "KOL ne <b>kis MC par call di thi</b>? (asli call MC)\n"
                    "Example: <code>50K</code> · <code>1.2M</code>",
                    _wiz_kb([]))
        if step == "now_mc":
            return ("🛠 <b>Step 3/4</b>\n\n"
                    f"Call MC: <b>{html.escape(str(data.get('entry_mc','')))}</b>\n\n"
                    "Call ke baad MC <b>kitna upar gaya</b>? Chart par <b>abhi MC kitna hai</b> woh bhejo.\n"
                    "• Agar chart abhi bhi call MC par hi hai (pump nahi hua) to <b>Abhi bhi wahi</b> dabao.\n"
                    "• Ya bot ka live MC lene ke liye <b>Live MC</b> dabao.",
                    _wiz_kb([("📉 Abhi bhi wahi (pump nahi hua)", "same"),
                             ("🔄 Live MC lo", "live")], per_row=1))
        if step == "x":
            cx = data.get("calc_x", "")
            note = ""
            try:
                if float(cx) <= 1.05:
                    note = "\nℹ️ Chart call MC par hi hai — call ke baad pump nahi hua, X = <b>1x</b> banta hai."
            except Exception:
                pass
            btns = [(f"✅ {cx}x sahi hai", "ok")] if cx else []
            return ("🛠 <b>Step 4/4</b>\n\n"
                    f"Call MC <b>{html.escape(str(data.get('entry_mc','')))}</b> → abhi MC "
                    f"<b>{html.escape(str(data.get('now_mc','')))}</b>\n"
                    f"Is hisab se X = <b>{html.escape(str(cx))}x</b>{note}\n\n"
                    "Agar yeh X sahi hai to button dabao, warna sahi <b>X</b> type karo "
                    "(e.g. <code>1</code> ya <code>2.4</code>).",
                    _wiz_kb(btns, per_row=1))
        if step == "confirm":
            d = data
            return ("✅ <b>Confirm — RH galat MC fix</b>\n\n"
                    f"Channel: <b>@{html.escape(str(d.get('channel','')))}</b> · "
                    f"{html.escape(str(d.get('symbol') or '?'))}\n"
                    f"Purani entry: <b>{html.escape(str(d.get('old_entry','?')))}</b> "
                    f"(X record {html.escape(str(d.get('old_x','?')))})\n"
                    f"Sahi call MC: <b>{html.escape(str(d.get('entry_mc','')))}</b>\n"
                    f"Abhi MC: <b>{html.escape(str(d.get('now_mc','')))}</b>\n"
                    f"Sahi X: <b>{html.escape(str(d.get('x','')))}x</b>\n\n"
                    "Bot yeh karega:\n"
                    "1️⃣ purane galat X/alerts ka record + unke points hata dega\n"
                    "2️⃣ ranking/leaderboard se purana X hata dega\n"
                    "3️⃣ sahi MC se naya record shuru karega\n"
                    "4️⃣ channel ki 'Dropped a Call' post par sahi MC edit karega",
                    _wiz_kb([("✅ Fix Karo", "__confirm")], per_row=1))

    if flow == "buybot":
        g = data.get("group_title", "your group")
        tot = len(BUYBOT_STEPS) - 1
        def _n(step_name):
            return f"{BUYBOT_STEPS.index(step_name) + 1}/{tot}"
        if step == "ca":
            return (f"🤖 <b>Buy Bot Setup — Step {_n('ca')}</b>\nGroup: <b>{html.escape(str(g))}</b>\n\n"
                    "Send the <b>token contract address</b> you want buy alerts for.",
                    _wiz_kb([], back=False))
        if step == "chain":
            return (f"🤖 <b>Step {_n('chain')}</b>\n\nSelect the <b>chain</b> of this token.",
                    _wiz_kb([(c[1], c[0]) for c in BUYBOT_CHAINS] + [("⚡ Auto detect", "auto")], per_row=2))
        if step == "symbol":
            return (f"🤖 <b>Step {_n('symbol')}</b>\n\nSend the <b>token name / symbol</b> to show in alerts "
                    "(e.g. <code>PEPE</code>).",
                    _wiz_kb([("⚡ Auto", "auto")], per_row=1))
        if step == "min_buy":
            return (f"🤖 <b>Step {_n('min_buy')}</b>\n\n<b>Minimum buy</b> that triggers an alert (USD).\n"
                    "Pick one or send your own number.",
                    _wiz_kb([("$10", "10"), ("$25", "25"), ("$50", "50"),
                             ("$100", "100"), ("$250", "250"), ("$500", "500")], per_row=3))
        if step == "emoji":
            return (f"🤖 <b>Step {_n('emoji')}</b>\n\nWhich <b>emoji</b> should the buy bar use?\n"
                    "Pick one below, or just send any emoji — <b>premium emojis are supported</b>.",
                    _wiz_kb([(e, f"e{e}") for e in BUYBOT_EMOJIS], per_row=3))
        if step == "emoji_step":
            return (f"🤖 <b>Step {_n('emoji_step')}</b>\n\nOne emoji per how many <b>USD</b> bought?\n"
                    "Example: $10 → a $100 buy shows 10 emojis.",
                    _wiz_kb([("$5", "5"), ("$10", "10"), ("$25", "25"),
                             ("$50", "50"), ("$100", "100"), ("$250", "250")], per_row=3))
        if step.startswith("media_"):
            tkey  = step.split("_", 1)[1]
            label = dict((t[0], (t[1], t[2])) for t in BUYBOT_TIERS)[tkey]
            btns  = [("⏭ No media for this size", "skip")]
            if tkey != "low" and data.get("media_low"):
                btns.append(("♻️ Same as smaller buys", "same"))
            return (f"🤖 <b>Step {_n(step)}</b>\n\n"
                    f"<b>{label[0]} — {label[1]}</b>\n\n"
                    "Send the <b>photo, GIF or video</b> you want attached to buy alerts of this size.\n"
                    "Every buy size can use a different visual.",
                    _wiz_kb(btns, per_row=1))
        if step == "link":
            return (f"🤖 <b>Step {_n('link')}</b>\n\nSend a <b>website or Telegram link</b> for the alert "
                    "button, or skip it.", _wiz_kb([("⏭ Skip", "skip")], per_row=1))
        if step == "confirm":
            d = data
            def _mshow(k):
                m = d.get(f"media_{k}") or {}
                return f"{m.get('type','—')}" if m else "—"
            return ("✅ <b>Confirm Buy Bot</b>\n\n"
                    f"Group: <b>{html.escape(str(d.get('group_title','')))}</b>\n"
                    f"Token: <b>{html.escape(str(d.get('symbol','auto')))}</b>\n"
                    f"Chain: <b>{d.get('chain','auto')}</b>\n"
                    f"CA: <code>{html.escape(str(d.get('ca','')))}</code>\n"
                    f"Min buy: <b>${d.get('min_buy','10')}</b>\n"
                    f"Emoji: {d.get('emoji_display','🟢')} (1 per ${d.get('emoji_step','10')})\n"
                    f"Media — small: {_mshow('low')} | mid: {_mshow('mid')} | big: {_mshow('high')}\n"
                    f"Link: {html.escape(str(d.get('link','') or '—'))}",
                    _wiz_kb([("✅ Activate Buy Bot", "__confirm")], per_row=1))

    if flow == "bbedit":
        key = data.get("key", "")
        if key == "min_buy":
            return ("💵 <b>Trigger amount</b>\n\nSend the new minimum buy in USD, or pick one.",
                    _wiz_kb([("$10", "10"), ("$25", "25"), ("$50", "50"),
                             ("$100", "100"), ("$250", "250"), ("$500", "500")], per_row=3, back=False))
        if key == "emoji_step":
            return ("📐 <b>Emoji value</b>\n\nOne emoji per how many USD? Send a number or pick one.",
                    _wiz_kb([("$5", "5"), ("$10", "10"), ("$25", "25"),
                             ("$50", "50"), ("$100", "100"), ("$250", "250")], per_row=3, back=False))
        if key == "emoji":
            return ("😀 <b>Buy emoji</b>\n\nPick one or send any emoji (premium emojis work too).",
                    _wiz_kb([(e, f"e{e}") for e in BUYBOT_EMOJIS], per_row=3, back=False))
        if key == "link":
            return ("🌐 <b>Project link</b>\n\nSend the link for the alert button, or remove it.",
                    _wiz_kb([("🗑 Remove link", "skip")], per_row=1, back=False))
        if key == "symbol":
            return ("🏷 <b>Token label</b>\n\nSend the token name / symbol to show in alerts.",
                    _wiz_kb([], back=False))
        if key == "ca":
            return ("🔁 <b>Change token</b>\n\nSend the new <b>contract address</b>. "
                    "Chain will be detected automatically.", _wiz_kb([], back=False))
        if key == "chain":
            return ("⛓ <b>Chain</b>\n\nSelect the chain of this token.",
                    _wiz_kb([(c[1], c[0]) for c in BUYBOT_CHAINS], per_row=2, back=False))
        if key.startswith("media_"):
            tkey  = key.split("_", 1)[1]
            label = dict((t[0], (t[1], t[2])) for t in BUYBOT_TIERS)[tkey]
            return (f"🖼 <b>{label[0]} — {label[1]}</b>\n\n"
                    "Send the photo, GIF or video for buy alerts of this size.",
                    _wiz_kb([("🗑 Remove media", "skip")], per_row=1, back=False))
        return ("Send the new value.", _wiz_kb([], back=False))

    return ("…", _wiz_kb([]))


async def _wiz_send(target, flow, step, data):
    text, kb = _wiz_prompt(flow, step, data)
    await target.reply_text(text, parse_mode="HTML", reply_markup=kb,
                            disable_web_page_preview=True)


async def _wiz_goto(target, uid, flow, step, data):
    wizard_state[uid] = {"flow": flow, "step": step, "data": data}
    await _wiz_send(target, flow, step, data)


async def _wiz_next(target, uid):
    st    = wizard_state.get(uid)
    if not st: return
    steps = FLOW_STEPS[st["flow"]]
    i     = steps.index(st["step"])
    if i + 1 >= len(steps): return
    await _wiz_goto(target, uid, st["flow"], steps[i + 1], st["data"])


async def _wiz_back(target, uid):
    st    = wizard_state.get(uid)
    if not st: return
    steps = FLOW_STEPS[st["flow"]]
    i     = max(0, steps.index(st["step"]) - 1)
    await _wiz_goto(target, uid, st["flow"], steps[i], st["data"])


def _wiz_set(uid, key, value):
    wizard_state[uid]["data"][key] = value


# ─── Wizard entry points ──────────────────────────────────────────────────────
@owner_only
async def start_missedcall_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "missedcall", "channel", {})


@owner_only
async def cmd_fixx(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Button wizard: force-post X updates the bot never sent (2X/3X etc.)."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "fixx", "channel", {})


@owner_only
async def cmd_latemc_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Button wizard: late-tracked call ka asli entry MC set karo."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "latemc", "channel", {})


@owner_only
async def cmd_oldcall_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Button wizard: purani call jo bot ne dobara galat MC se track ki,
    usay original post + asli call MC se theek karo."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "oldcall", "post", {})


@owner_only
async def cmd_rhfix_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/rhfix — RH call ka galat MC/X fix karne ka button wizard."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "rhfix", "post", {})


@owner_only
async def cmd_freeze_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "freeze", "channel", {})


@owner_only
async def cmd_checkcall_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "xcheck", "channel", {})


# ─── Wizard input handling ────────────────────────────────────────────────────
async def wizard_handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE, msg) -> bool:
    uid = update.effective_user.id
    st  = wizard_state.get(uid)
    if not st: return False
    text = (msg.text or "").strip()
    if not text: return False
    if text.startswith("/"):
        if text.split()[0].lstrip("/").lower() in ("cancel", "stop"):
            wizard_state.pop(uid, None)
            await msg.reply_text("❌ Cancelled."); return True
        return False

    flow, step, data = st["flow"], st["step"], st["data"]

    if flow in ("missedcall", "fixx", "latemc", "freeze", "xcheck"):
        if step == "channel":
            ch = text.lstrip("@").strip().split("/")[-1]
            channels = load_channels()
            if ch.lower() not in [c.lower() for c in channels]:
                await msg.reply_text(
                    f"⚠️ @{html.escape(ch)} tracked channels me nahi hai.\n"
                    f"Pehle <code>/addchannel {html.escape(ch)}</code> karo, ya dobara username bhejo.",
                    parse_mode="HTML"); return True
            _wiz_set(uid, "channel", ch)
        elif step == "ca":
            _wiz_set(uid, "ca", text)
        elif step in ("entry_mc", "ath_mc"):
            if parse_mc_string(text) <= 0:
                await msg.reply_text("⚠️ Valid MC bhejo, e.g. 35K / 129.5K / 1.2M."); return True
            _wiz_set(uid, step, text)
        elif step == "x":
            try:
                xv = float(text.lower().rstrip("x").strip())
            except ValueError:
                await msg.reply_text("⚠️ Exact X number bhejo, e.g. 3.7x ya 1 (flat) ya 0.5 (rug)."); return True
            if xv <= 0:
                await msg.reply_text("⚠️ X 0 se zyada hona chahiye (1 = flat/no move)."); return True
            _wiz_set(uid, "x", str(xv).rstrip("0").rstrip("."))
        elif step == "symbol":
            _wiz_set(uid, "symbol", text.upper()[:20])
        elif step == "link":
            _wiz_set(uid, "link", text)
        else:
            return True
        await _wiz_next(msg, uid); return True

    if flow == "oldcall":
        if step == "post":
            m = re.search(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})/(\d+)", text)
            if not m:
                await msg.reply_text(
                    "⚠️ Sahi post link bhejo, e.g. <code>https://t.me/SomeKOL/123</code>",
                    parse_mode="HTML"); return True
            _wiz_set(uid, "orig_link", text)
            _wiz_set(uid, "link_channel", m.group(1).lower())
            _wiz_set(uid, "orig_msg_id", m.group(2))
        elif step == "ca":
            ca = text.strip()
            ch = (data.get("link_channel") or "").lower()
            call_key = None
            for k, v in tracked_calls.items():
                if (v.get("channel", "") or "").lower() == ch and (v.get("ca", "") or "").lower() == ca.lower():
                    call_key = k; break
            call = tracked_calls.get(call_key) if call_key else None
            if call is None:
                archive = load_call_archive()
                arc_key = next((k for k, v in archive.items()
                                if (v.get("channel", "") or "").lower() == ch
                                and (v.get("ca", "") or "").lower() == ca.lower()), None)
                if arc_key:
                    call = dict(archive[arc_key])
                    call.setdefault("msg_id", 0)
                    call.setdefault("channel", ch)
                    call.setdefault("ca", ca)
                    tracked_calls[arc_key] = call
                    archive.pop(arc_key, None)
                    save_call_archive(archive)
                    call_key = arc_key
                    logger.info(f"/fixoldcall restored {arc_key} from archive back into live tracking")
            if call is None:
                await msg.reply_text(
                    f"⚠️ Yeh call tracked nahi hai: @{html.escape(ch)} / <code>{html.escape(ca)}</code>\n\n"
                    f"Archive mein bhi nahi mili. Pehle <code>/addmissedcall @{html.escape(ch)} {html.escape(ca)} ...</code> "
                    f"se add karein.", parse_mode="HTML"); return True
            _wiz_set(uid, "call_key", call_key)
            _wiz_set(uid, "channel", call.get("channel", ch))
            _wiz_set(uid, "ca", call.get("ca", ca))
            _wiz_set(uid, "symbol", call.get("symbol", ""))
            _wiz_set(uid, "chain", call.get("chain", "?"))
            _wiz_set(uid, "old_entry", call.get("entry_fmt", "N/A"))
            _wiz_set(uid, "old_x", fmt_x(call_peak_ratio(call)) if call_peak_ratio(call) > 0 else "—")
            _wiz_set(uid, "old_msg_id", str(call.get("msg_id", "")))
        elif step == "entry_mc":
            if parse_mc_string(text) <= 0:
                await msg.reply_text("⚠️ Valid MC bhejo, e.g. 35K / 129.5K / 1.2M."); return True
            _wiz_set(uid, "entry_mc", text)
            try:
                _call = tracked_calls.get(data.get("call_key", "")) or {}
                _peak = float(_call.get("peak_mc") or 0)
            except Exception:
                _peak = 0.0
            _live = 0.0
            try:
                _invalidate_dex_cache(data.get("ca", ""))
                _dx = await asyncio.wait_for(fetch_dexscreener(data.get("ca", "")), timeout=15)
                _live = float((_dx or {}).get("mcap", 0) or 0)
            except Exception:
                _live = 0.0
            _ath = max(_peak, _live)
            _emc = parse_mc_string(text)
            if _ath > 0 and _emc > 0:
                _wiz_set(uid, "ath_auto", fmt_mc(_ath))
                _wiz_set(uid, "ath_auto_val", str(_ath))
                _wiz_set(uid, "ath_mc", str(_ath))
                _wiz_set(uid, "total_x", str(round(_ath / _emc, 2)).rstrip("0").rstrip("."))
            else:
                _wiz_set(uid, "ath_auto", "")
                _wiz_set(uid, "ath_auto_val", "")
                _wiz_set(uid, "ath_mc", "")
                _wiz_set(uid, "total_x", "")
        elif step == "ath_mc":
            if parse_mc_string(text) <= 0:
                await msg.reply_text("⚠️ Valid MC bhejo, e.g. 129.5K / 1.2M."); return True
            _emc = parse_mc_string(str(data.get("entry_mc", "")))
            _ath = parse_mc_string(text)
            if _ath > 0 and _emc > 0 and _ath < _emc:
                await msg.reply_text("⚠️ ATH MC call MC se kam nahi ho sakta. Sahi ATH MC bhejo."); return True
            _wiz_set(uid, "ath_mc", text)
            if _emc > 0 and _ath > 0:
                _wiz_set(uid, "total_x", str(round(_ath / _emc, 2)).rstrip("0").rstrip("."))
        else:
            return True
        await _wiz_next(msg, uid); return True

    if flow == "rhfix":
        if step == "post":
            found = _rhfix_find_call(text)
            if not found:
                await msg.reply_text(
                    "⚠️ Is link/CA se koi tracked call nahi mili.\n"
                    "Post ka sahi link (t.me/channel/123) ya token ka CA bhejo.")
                return True
            _k, _c = found
            _wiz_set(uid, "call_key", _k)
            _wiz_set(uid, "channel", _c.get("channel", ""))
            _wiz_set(uid, "ca", _c.get("ca", ""))
            _wiz_set(uid, "symbol", _c.get("symbol", ""))
            _wiz_set(uid, "chain", _c.get("chain", "?"))
            _wiz_set(uid, "old_entry", _c.get("entry_fmt", "N/A"))
            _wiz_set(uid, "old_x", fmt_x(call_peak_ratio(_c)) if call_peak_ratio(_c) > 0 else "—")
        elif step == "entry_mc":
            if parse_mc_string(text) <= 0:
                await msg.reply_text("⚠️ Valid MC bhejo, e.g. 50K / 129.5K / 1.2M."); return True
            _wiz_set(uid, "entry_mc", text)
        elif step == "now_mc":
            v = parse_mc_string(text)
            if v <= 0:
                await msg.reply_text("⚠️ Valid MC bhejo, e.g. 50K / 129.5K / 1.2M, ya buttons use karo."); return True
            _rhfix_set_now(uid, v)
        elif step == "x":
            try:
                xv = float(text.lower().rstrip("x").strip())
            except ValueError:
                await msg.reply_text("⚠️ X number bhejo, e.g. 1 ya 2.4"); return True
            if xv <= 0:
                await msg.reply_text("⚠️ X 0 se zyada hona chahiye (1 = pump nahi hua)."); return True
            _wiz_set(uid, "x", str(round(xv, 4)).rstrip("0").rstrip("."))
        else:
            return True
        await _wiz_next(msg, uid); return True

    if flow == "buybot":
        if step == "ca":
            _wiz_set(uid, "ca", text)
        elif step == "symbol":
            _wiz_set(uid, "symbol", text.upper()[:20])
        elif step in ("min_buy", "emoji_step"):
            try:
                v = float(re.sub(r"[^0-9.]", "", text) or 0)
            except ValueError:
                v = 0
            if v <= 0:
                await msg.reply_text("⚠️ Please send a number, e.g. 50"); return True
            _wiz_set(uid, step, str(int(v)))
        elif step == "emoji":
            ents = [e for e in (msg.entities or []) if e.type == "custom_emoji"]
            if ents:
                _wiz_set(uid, "emoji_id", ents[0].custom_emoji_id)
                _wiz_set(uid, "emoji", text.strip()[:4] or "🟢")
                _wiz_set(uid, "emoji_display", text.strip()[:4] or "🟢")
            else:
                _wiz_set(uid, "emoji_id", "")
                _wiz_set(uid, "emoji", text.strip()[:4])
                _wiz_set(uid, "emoji_display", text.strip()[:4])
        elif step.startswith("media_"):
            await msg.reply_text("⚠️ Please send a photo, GIF or video — or tap the skip button.")
            return True
        elif step == "link":
            if not text.startswith("http"):
                await msg.reply_text("⚠️ Please send a full link starting with https://"); return True
            _wiz_set(uid, "link", text)
        else:
            return True
        await _wiz_next(msg, uid); return True

    if flow == "bbedit":
        key = data.get("key", "")
        val = text
        if key in ("min_buy", "emoji_step"):
            try:
                v = float(re.sub(r"[^0-9.]", "", text) or 0)
            except ValueError:
                v = 0
            if v <= 0:
                await msg.reply_text("⚠️ Please send a number, e.g. 50"); return True
            val = int(v)
        elif key == "emoji":
            ents = [e for e in (msg.entities or []) if e.type == "custom_emoji"]
            val = {"emoji": text.strip()[:4] or "🟢",
                   "emoji_id": ents[0].custom_emoji_id if ents else ""}
        elif key == "symbol":
            val = text.upper()[:20]
        elif key == "link":
            if not text.startswith("http"):
                await msg.reply_text("⚠️ Please send a full link starting with https://"); return True
        elif key.startswith("media_"):
            await msg.reply_text("⚠️ Please send a photo, GIF or video."); return True
        wizard_state.pop(uid, None)
        await _bb_apply_and_show(msg, data.get("chat_id"), key, val)
        return True

    return False


async def wizard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid   = query.from_user.id
    val   = query.data.split(":", 1)[1]
    st    = wizard_state.get(uid)
    if not st:
        await query.message.reply_text("This setup expired. Send /buybot to start again."); return
    flow, step, data = st["flow"], st["step"], st["data"]

    if val == "__cancel":
        wizard_state.pop(uid, None)
        await query.message.reply_text("❌ Cancelled."); return
    if val == "__back":
        await _wiz_back(query.message, uid); return
    if val == "__confirm":
        wizard_state.pop(uid, None)
        if flow == "missedcall":
            await _run_missedcall(update, context, query.message, data)
        elif flow == "fixx":
            await _run_fixx(update, context, query.message, data)
        elif flow == "latemc":
            await _run_latemc(update, context, query.message, data)
        elif flow == "freeze":
            await _run_freeze(update, context, query.message, data)
        elif flow == "xcheck":
            await _run_xcheck(update, context, query.message, data)
        elif flow == "rhfix":
            await _run_rhfix(update, context, query.message, data)
        elif flow == "oldcall":
            await _run_oldcall(update, context, query.message, data)
        elif flow == "buybot":
            await _run_buybot_activate(update, context, query.message, data)
        return

    # value buttons
    if flow == "rhfix" and step == "now_mc" and val in ("same", "live"):
        if val == "same":
            _rhfix_set_now(uid, parse_mc_string(str(data.get("entry_mc", ""))))
        else:
            live = 0.0
            try:
                _invalidate_dex_cache(data.get("ca", ""))
                _dx = await asyncio.wait_for(fetch_dexscreener(data.get("ca", "")), timeout=15)
                live = float((_dx or {}).get("mcap", 0) or 0)
            except Exception:
                live = 0.0
            if live <= 0:
                await query.message.reply_text(
                    "⚠️ Live MC nahi mila (data source busy). Chart se MC dekh kar type karke bhejo.")
                return
            _rhfix_set_now(uid, live)
        await _wiz_next(query.message, uid); return
    if flow == "rhfix" and step == "x" and val == "ok":
        _wiz_set(uid, "x", str(data.get("calc_x", "1")))
        await _wiz_next(query.message, uid); return
    if step == "emoji" and val.startswith("e"):
        _wiz_set(uid, "emoji", val[1:]); _wiz_set(uid, "emoji_display", val[1:])
        _wiz_set(uid, "emoji_id", "")
    elif flow == "bbedit":
        key = data.get("key", "")
        wizard_state.pop(uid, None)
        if key == "emoji" and val.startswith("e"):
            new = {"emoji": val[1:], "emoji_id": ""}
        elif val == "skip":
            new = None if key.startswith("media_") else ""
        elif key in ("min_buy", "emoji_step"):
            new = int(float(val))
        else:
            new = val
        await _bb_apply_and_show(query.message, data.get("chat_id"), key, new)
        return
    elif step.startswith("media_") and val in ("skip", "same"):
        if val == "same":
            _wiz_set(uid, step, data.get("media_low") or None)
        else:
            _wiz_set(uid, step, None)
    elif val in ("auto", "skip"):
        _wiz_set(uid, step, "" if val == "skip" else "auto")
        if step == "chain": _wiz_set(uid, "chain", "auto")
    else:
        _wiz_set(uid, step, val)
    await _wiz_next(query.message, uid)


# ─── Wizard runners ───────────────────────────────────────────────────────────
class _ArgCtx:
    """Minimal context stand-in so wizards can reuse existing arg-based commands."""
    def __init__(self, bot, args):
        self.bot = bot
        self.args = args


# ─── RH wrong-MC fix (owner button flow) ──────────────────────────────────────
def _rhfix_find_call(text: str):
    """Find a tracked call from a t.me/<channel>/<msg_id> post link or a CA.
    Returns (call_key, call) or None. Falls back to the archive."""
    text = (text or "").strip()
    m = re.search(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})/(\d+)", text)
    ch, mid, ca = None, None, None
    if m:
        ch, mid = m.group(1).lower(), m.group(2)
    elif re.fullmatch(r"[A-Za-z0-9]{25,}", text):
        ca = text.lower()
    else:
        return None
    def _scan(d):
        hits = []
        for k, v in d.items():
            if ch is not None:
                if (v.get("channel", "") or "").lower() == ch and str(v.get("msg_id", "")) == mid:
                    hits.append((k, v))
            elif (v.get("ca", "") or "").lower() == ca:
                hits.append((k, v))
        return hits
    hits = _scan(tracked_calls)
    if not hits:
        try:
            hits = _scan(load_call_archive())
        except Exception:
            hits = []
    if ca is not None and len(hits) > 1:
        return None   # CA called by many channels — ask for the post link instead
    return hits[0] if hits else None


def _rhfix_set_now(uid, now_mc_val: float):
    d = wizard_state[uid]["data"]
    entry = parse_mc_string(str(d.get("entry_mc", "")))
    d["now_mc_val"] = float(now_mc_val)
    d["now_mc"] = fmt_mc(now_mc_val)
    d["calc_x"] = str(round(now_mc_val / entry, 2)).rstrip("0").rstrip(".") if entry > 0 else ""


async def _rhfix_revoke_points(channel: str, call_key: str) -> int:
    """Take back exactly the points this call earned (replays the award math)."""
    removed = 0
    async with _points_lock:
        pts_data = load_channel_points()
        e = pts_data.get(channel.lower())
        if not e:
            return 0
        awarded = e.get("awarded_tiers", {})
        tiers = awarded.pop(call_key, [])
        so_far = []
        for t in tiers:
            tier_pts = next((tp for tt, tp in POINT_TIERS if tt == t), 0)
            inc = tier_pts - max([tp for tt, tp in POINT_TIERS if tt in so_far], default=0)
            if inc > 0:
                removed += inc
            so_far.append(t)
        e["awarded_tiers"] = awarded
        e["points"] = max(0, e.get("points", 0) - removed)
        pts_data[channel.lower()] = e
        save_channel_points(pts_data)
    return removed


async def _run_rhfix(update, context, target_msg, d):
    call_key = d.get("call_key", "")
    call = tracked_calls.get(call_key)
    if call is None:
        archive = load_call_archive()
        if call_key in archive:
            call = dict(archive[call_key])
            tracked_calls[call_key] = call
            archive.pop(call_key, None)
            save_call_archive(archive)
    if call is None:
        await target_msg.reply_text("⚠️ Call ab tracked/archive mein nahi mili. Dobara try karo."); return
    channel   = call.get("channel", d.get("channel", ""))
    entry_mc  = parse_mc_string(str(d.get("entry_mc", "")))
    now_mc    = float(d.get("now_mc_val", 0) or 0) or parse_mc_string(str(d.get("now_mc", "")))
    try:
        ratio = float(d.get("x", "1"))
    except ValueError:
        ratio = 1.0
    if entry_mc <= 0 or ratio <= 0:
        await target_msg.reply_text("⚠️ Call MC / X valid nahi — dobara try karo."); return
    await target_msg.reply_text("⏳ Fix ho raha hai…")

    old_fmt = call.get("entry_fmt", "N/A")
    old_x   = call_peak_ratio(call)
    old_ms  = sorted(sent_milestones.get(call_key, set()))
    old_mc  = float(call.get("entry_mc", 0) or 0)

    # 1) Wipe the wrong record: points + milestones + peak + ranking snapshots
    revoked = await _rhfix_revoke_points(channel, call_key)
    sent_milestones[call_key] = set()
    for k in ("peak_ratio", "peak_mc", "peak_mc_fmt", "peak_at", "last_ratio"):
        call.pop(k, None)
    cfg = load_config()
    for k in ("lb_milestone_snapshot", "champion_milestone_snapshot"):
        mp = cfg.get(k) or {}
        if call_key in mp:
            mp.pop(call_key, None); cfg[k] = mp
    for k in ("lb_excluded_call_keys", "champion_excluded_call_keys"):
        lst = cfg.get(k) or []
        if call_key in lst:
            cfg[k] = [x for x in lst if x != call_key]
    save_config(cfg)

    # 2) New record from the owner-confirmed MC
    cur_mc = cur_price = 0.0
    try:
        _invalidate_dex_cache(call.get("ca", ""))
        _dx = await asyncio.wait_for(fetch_dexscreener(call.get("ca", "")), timeout=15)
        cur_mc    = float((_dx or {}).get("mcap", 0) or 0)
        cur_price = float((_dx or {}).get("price", 0) or 0)
        if _dx and _dx.get("symbol") and not call.get("symbol"):
            call["symbol"] = _dx["symbol"]
    except Exception:
        pass
    if cur_mc > 0 and cur_price > 0:
        call["entry_price"] = cur_price * (entry_mc / cur_mc)
    elif old_mc > 0 and call.get("entry_price", 0):
        call["entry_price"] = call["entry_price"] * (entry_mc / old_mc)
    call["entry_mc"]        = entry_mc
    call["entry_fmt"]       = fmt_mc(entry_mc)
    call["entry_src"]       = "owner"
    call["entry_locked"]    = True
    call["entry_confirmed"] = True
    call["dex_pending"]     = False
    call["alert_pending"]   = False
    call["owner_reported_x"] = round(ratio, 4)
    call["owner_fixed_at"]  = datetime.utcnow().isoformat()
    call["last_ratio"]      = round(ratio, 4)
    if ratio >= 1:
        _update_peak(call, ratio, now_mc if now_mc > 0 else entry_mc * ratio)

    # 3) Milestones the corrected X really reached: recorded silently, points re-awarded
    new_ms = milestones_for_ratio(ratio)
    for ms in sorted(new_ms):
        sent_milestones[call_key].add(ms)
        try:
            await award_points_for_milestone(channel, call_key, ms)
        except Exception as e_p:
            logger.error(f"rhfix points: {e_p}")
    _save_milestones(); _save_tracked()

    # 4) Correct the already-posted "Dropped a Call" message
    edited = "ℹ️ original post id saved nahi tha (sirf tracking fix hui)"
    post_id = call.get("drop_post_id")
    if post_id:
        try:
            text = build_dropped_alert(
                channel, call.get("msg_id", 0), call.get("ca", ""),
                call.get("chain", "SOL"), call["entry_fmt"], call.get("symbol", ""))
            _ck = (call.get("chain", "SOL") or "").upper()
            _em = DROPPED_CHAIN_EMOJIS.get("ETH" if _ck == "EVM" else _ck, DROPPED_CALL_EMOJI)
            ok = False
            if userbot_client:
                if call.get("drop_post_media"):
                    ok = await _userbot_edit_caption_with_premium_emoji(
                        TARGET_CHANNEL, post_id, text, [_em, _em], forced_pack=_DROPPED_CALL_PACK)
                else:
                    ok = await _userbot_edit_with_premium_emoji(
                        TARGET_CHANNEL, post_id, text, forced_pack=_DROPPED_CALL_PACK)
            if not ok:
                try:
                    if call.get("drop_post_media"):
                        await context.bot.edit_message_caption(
                            chat_id=TARGET_CHANNEL, message_id=post_id, caption=text, parse_mode="HTML")
                    else:
                        await context.bot.edit_message_text(
                            chat_id=TARGET_CHANNEL, message_id=post_id, text=text,
                            parse_mode="HTML", disable_web_page_preview=True)
                    ok = True
                except Exception as e_b:
                    if "not modified" in str(e_b).lower():
                        ok = True
                    else:
                        edited = f"⚠️ post edit failed — {type(e_b).__name__}: {e_b}"
            if ok:
                edited = "✅ 'Dropped a Call' post edit ho gayi"
        except Exception as e:
            edited = f"⚠️ post edit failed — {type(e).__name__}: {e}"

    # 5) Refresh ranking posts so the old X disappears immediately
    notes = []
    try:
        if await _update_champions_with_premium_emojis(context.bot):
            cfg_set("last_champions_update", datetime.utcnow().isoformat()); notes.append("Champions ✅")
    except Exception as e:
        logger.warning(f"rhfix champions refresh: {e}"); notes.append("Champions ⚠️")
    try:
        if await _update_leaderboard_with_premium_emojis(context.bot):
            cfg_set("last_leaderboard_update", datetime.utcnow().isoformat()); notes.append("Leaderboard ✅")
    except Exception as e:
        logger.warning(f"rhfix leaderboard refresh: {e}"); notes.append("Leaderboard ⚠️")

    await target_msg.reply_text(
        f"✅ <b>RH galat MC fix ho gaya</b>\n\n"
        f"📡 @{html.escape(str(channel))} · {html.escape(str(call.get('symbol') or '?'))}\n"
        f"Purani entry: <b>{html.escape(str(old_fmt))}</b> (X record {fmt_x(old_x) if old_x > 0 else '—'}, "
        f"alerts: {', '.join(str(m)+'X' for m in old_ms) if old_ms else '—'})\n"
        f"Nayi entry: <b>{html.escape(call['entry_fmt'])}</b> → X: <b>{fmt_x(ratio)}</b>\n"
        f"Points wapas liye: <b>{revoked}</b>\n"
        f"Naye milestones (silent): {', '.join(str(m)+'X' for m in sorted(new_ms)) if new_ms else '—'}\n\n"
        f"📝 {html.escape(edited)}\n"
        f"🔄 Refresh: {' · '.join(notes) if notes else '—'}\n\n"
        f"ℹ️ Agar channel mein galat X alert (jaise 2X) pehle ja chuka hai, usay manually delete kar do.\n"
        f"Aage ka tracking isi sahi entry MC se chalega.",
        parse_mode="HTML")


async def _run_missedcall(update, context, target_msg, d):
    args = [d.get("channel", ""), d.get("ca", ""), d.get("x") or "2",
            d.get("entry_mc") or "0",
            d.get("symbol") or "-",
            d.get("link") or "-",
            d.get("chain") or "auto",
            d.get("ath_mc") or "0"]
    await target_msg.reply_text("⏳ Adding missed call…")
    # cmd_addmissedcall replies through update.message — build a shim
    class _U:
        effective_user = update.effective_user
        message = target_msg
    await cmd_addmissedcall(_U(), _ArgCtx(context.bot, args))


def _wiz_shim(update, target_msg):
    class _U:
        effective_user = update.effective_user
        message = target_msg
    return _U()


async def _run_latemc(update, context, target_msg, d):
    args = [d.get("channel", ""), d.get("ca", ""), str(d.get("entry_mc", "")),
            str(d.get("ath_mc", "")), str(d.get("x", ""))]
    await target_msg.reply_text("⏳ Entry MC fix ho raha hai…")
    await cmd_fixmc(_wiz_shim(update, target_msg), _ArgCtx(context.bot, args))


async def _run_oldcall(update, context, target_msg, d):
    # Purani call fix: original post + asli entry MC, points dobara,
    # last X alert post karo. (FIXOLDCALL_NOV18)
    call_key = d.get("call_key", "")
    call = tracked_calls.get(call_key)
    if call is None:
        archive = load_call_archive()
        if call_key in archive:
            call = dict(archive[call_key])
            tracked_calls[call_key] = call
            archive.pop(call_key, None)
            save_call_archive(archive)
    if call is None:
        await target_msg.reply_text("⚠️ Call ab tracked/archive mein nahi mili. Dobara try karo."); return
    channel   = call.get("channel", d.get("channel", ""))
    entry_mc  = parse_mc_string(str(d.get("entry_mc", "")))
    ath_mc    = parse_mc_string(str(d.get("ath_mc", "")))
    orig_mid  = str(d.get("orig_msg_id", "") or "")
    if entry_mc <= 0 or ath_mc <= 0 or not orig_mid:
        await target_msg.reply_text("⚠️ Call MC / ATH MC / original post link valid nahi - dobara try karo."); return
    ratio = ath_mc / entry_mc
    await target_msg.reply_text("⏳ Fix ho raha hai…")

    old_fmt = call.get("entry_fmt", "N/A")
    old_x   = call_peak_ratio(call)
    old_ms  = sorted(sent_milestones.get(call_key, set()))
    old_mc  = float(call.get("entry_mc", 0) or 0)
    old_mid = str(call.get("msg_id", ""))

    # 1) Galat record wapas lo: points + milestones + peak + ranking snapshots
    #    NAYE milestones foran seal karo (DUPLICATE FIX, FIXOLDCALL_SEAL_NOV18):
    #    monitoring har 1s tick karta hai - seal fetch/send se pehle hona
    #    chahiye, warna wohi milestone dobara queue ho kar duplicate alert
    #    post ho jata hai (50X @ $:3, Nov 18).
    new_ms = milestones_for_ratio(ratio)
    missing = [m for m in new_ms if m not in old_ms]
    top = max(missing) if missing else None
    revoked = await _rhfix_revoke_points(channel, call_key)
    sent_milestones[call_key] = set()
    for k in ("peak_ratio", "peak_mc", "peak_mc_fmt", "peak_at", "last_ratio"):
        call.pop(k, None)
    cfg = load_config()
    for k in ("lb_milestone_snapshot", "champion_milestone_snapshot"):
        mp = cfg.get(k) or {}
        if call_key in mp:
            mp.pop(call_key, None); cfg[k] = mp
    for k in ("lb_excluded_call_keys", "champion_excluded_call_keys"):
        lst = cfg.get(k) or []
        if call_key in lst:
            cfg[k] = [x for x in lst if x != call_key]
    save_config(cfg)
    for ms in new_ms:
        sent_milestones[call_key].add(ms)
    _save_milestones()

    # 2) Naya record: asli entry MC + ORIGINAL post (baad wali post hata di)
    cur_mc = cur_price = 0.0
    try:
        _invalidate_dex_cache(call.get("ca", ""))
        _dx = await asyncio.wait_for(fetch_dexscreener(call.get("ca", "")), timeout=15)
        cur_mc    = float((_dx or {}).get("mcap", 0) or 0)
        cur_price = float((_dx or {}).get("price", 0) or 0)
        if _dx and _dx.get("symbol") and not call.get("symbol"):
            call["symbol"] = _dx["symbol"]
    except Exception:
        pass
    if cur_mc > 0 and cur_price > 0:
        call["entry_price"] = cur_price * (entry_mc / cur_mc)
    elif old_mc > 0 and call.get("entry_price", 0):
        call["entry_price"] = call["entry_price"] * (entry_mc / old_mc)
    call["entry_mc"]        = entry_mc
    call["entry_fmt"]       = fmt_mc(entry_mc)
    call["entry_src"]       = "owner"
    call["entry_locked"]    = True
    call["entry_confirmed"] = True
    call["dex_pending"]     = False
    call["alert_pending"]   = False
    call["old_msg_id"]      = old_mid
    try:
        call["msg_id"] = int(orig_mid)
    except (TypeError, ValueError):
        call["msg_id"] = orig_mid
    call["owner_reported_x"] = round(ratio, 4)
    call["owner_reported_ath_mc"] = ath_mc
    call["owner_fixed_at"]  = datetime.utcnow().isoformat()
    call["last_ratio"]      = round(ratio, 4)
    if ratio >= 1:
        _update_peak(call, ratio, ath_mc)

    # 3) Milestones: neeche wale silent + points, sirf LAST (highest) alert post karo
    #    (top pehle se sealed hai - step 1 me - taake monitoring dobara queue na kare)
    for ms in sorted(new_ms):
        if ms == top:
            continue
        try:
            await award_points_for_milestone(channel, call_key, ms)
        except Exception as e_p:
            logger.error(f"oldcall points: {e_p}")
    _save_milestones(); _save_tracked()

    posted_note = "koi naya alert nahi banta"
    if top:
        try:
            res = await send_alert(
                context.bot, channel, call.get("msg_id", 0), top,
                call.get("chain", "SOL"), call["entry_fmt"], fmt_mc(ath_mc),
                call.get("ca", ""), call.get("symbol", "UNKNOWN"))
            if res:
                try:
                    await award_points_for_milestone(channel, call_key, top)
                except Exception:
                    pass
                posted_note = (f"{top}X alert posted" if res != "silent"
                               else f"{top}X recorded only (media nahi set / champion rule)")
            else:
                # Send fail: unseal taake monitoring dobara detect karke retry kare
                sent_milestones[call_key].discard(top)
                _save_milestones()
                posted_note = f"{top}X alert send nahi hua (send fail) - /fixx se dobara post kar sakte ho"
        except Exception as e_a:
            sent_milestones[call_key].discard(top)
            _save_milestones()
            logger.error(f"oldcall alert: {e_a}")
            posted_note = f"{top}X alert send nahi hua ({type(e_a).__name__})"
        _save_milestones(); _save_tracked()

    # 4) 'Dropped a Call' post par sahi MC edit karo (original post link ke saath)
    edited = "ℹ️ original post id saved nahi tha (sirf tracking fix hui)"
    post_id = call.get("drop_post_id")
    if post_id:
        try:
            text = build_dropped_alert(
                channel, call.get("msg_id", 0), call.get("ca", ""),
                call.get("chain", "SOL"), call["entry_fmt"], call.get("symbol", ""))
            _ck = (call.get("chain", "SOL") or "").upper()
            _em = DROPPED_CHAIN_EMOJIS.get("ETH" if _ck == "EVM" else _ck, DROPPED_CALL_EMOJI)
            ok = False
            if userbot_client:
                if call.get("drop_post_media"):
                    ok = await _userbot_edit_caption_with_premium_emoji(
                        TARGET_CHANNEL, post_id, text, [_em, _em],
                        forced_pack=_DROPPED_CALL_PACK)
                else:
                    ok = await _userbot_edit_with_premium_emoji(
                        TARGET_CHANNEL, post_id, text,
                        forced_pack=_DROPPED_CALL_PACK)
            if not ok:
                try:
                    if call.get("drop_post_media"):
                        await context.bot.edit_message_caption(
                            chat_id=TARGET_CHANNEL, message_id=post_id,
                            caption=text, parse_mode="HTML")
                    else:
                        await context.bot.edit_message_text(
                            chat_id=TARGET_CHANNEL, message_id=post_id,
                            text=text, parse_mode="HTML",
                            disable_web_page_preview=True)
                    ok = True
                except Exception as e_b:
                    if "not modified" in str(e_b).lower():
                        ok = True
                    else:
                        edited = f"⚠️ post edit failed — {type(e_b).__name__}: {e_b}"
            if ok:
                edited = "✅ 'Dropped a Call' post edit ho gayi"
        except Exception as e:
            edited = f"⚠️ post edit failed — {type(e).__name__}: {e}"

    # 5) Ranking posts refresh taake purana X foran gayab ho
    notes = []
    try:
        if await _update_champions_with_premium_emojis(context.bot):
            cfg_set("last_champions_update", datetime.utcnow().isoformat()); notes.append("Champions ✅")
    except Exception as e:
        logger.warning(f"oldcall champions refresh: {e}"); notes.append("Champions ⚠️")
    try:
        if await _update_leaderboard_with_premium_emojis(context.bot):
            cfg_set("last_leaderboard_update", datetime.utcnow().isoformat()); notes.append("Leaderboard ✅")
    except Exception as e:
        logger.warning(f"oldcall leaderboard refresh: {e}"); notes.append("Leaderboard ⚠️")

    _silent = [m for m in sorted(new_ms) if m != top]
    await target_msg.reply_text(
        f"✅ <b>Old Call Fix ho gaya</b>\n\n"
        f"📡 @{html.escape(str(channel))} · {html.escape(str(call.get('symbol') or '?'))}\n"
        f"Original post: <a href=\"https://t.me/{html.escape(str(channel))}/{html.escape(orig_mid)}\">post link</a> "
        f"(baad wali post #{html.escape(old_mid)} hata di)\n"
        f"Purani entry: <b>{html.escape(str(old_fmt))}</b> (X record {fmt_x(old_x) if old_x > 0 else '—'}, "
        f"alerts: {', '.join(str(m)+'X' for m in old_ms) if old_ms else '—'})\n"
        f"Nayi entry: <b>{html.escape(call['entry_fmt'])}</b> → ATH: <b>{fmt_mc(ath_mc)}</b> → Total X: <b>{fmt_x(ratio)}</b>\n"
        f"Points wapas liye: <b>{revoked}</b>\n"
        f"Naye milestones (silent): {', '.join(str(m)+'X' for m in _silent) if _silent else '—'}\n"
        f"📣 {html.escape(posted_note)}\n\n"
        f"📝 {html.escape(edited)}\n"
        f"🔄 Refresh: {' · '.join(notes) if notes else '—'}\n\n"
        f"ℹ️ Agar channel mein galat X alert (jaise 2X) pehle ja chuka hai, usay manually delete kar do.\n"
        f"Aage ka tracking isi sahi entry MC se chalega.",
        parse_mode="HTML")


async def _run_freeze(update, context, target_msg, d):
    args = [d.get("channel", ""), d.get("ca", "")]
    await cmd_freezecall(_wiz_shim(update, target_msg), _ArgCtx(context.bot, args))


async def _run_xcheck(update, context, target_msg, d):
    args = [d.get("channel", ""), d.get("ca", "")]
    await target_msg.reply_text("⏳ Call check ho rahi hai…")
    await cmd_xcheck(_wiz_shim(update, target_msg), _ArgCtx(context.bot, args))


async def _run_fixx(update, context, target_msg, d):
    """Recompute the real X for a call and force-post every missing milestone."""
    channel = d.get("channel", "")
    ca      = d.get("ca", "")
    want    = d.get("x") or "auto"
    call_key = next((k for k, c in tracked_calls.items()
                     if c.get("channel", "").lower() == channel.lower()
                     and c.get("ca", "").lower() == ca.lower()), None)
    if not call_key:
        await target_msg.reply_text(
            f"⚠️ Yeh call tracked nahi hai (@{html.escape(channel)}).\n"
            f"Pehle /addmissedcall (ya /missedcall wizard) se add karo.", parse_mode="HTML"); return
    call = tracked_calls[call_key]
    status = await target_msg.reply_text("⏳ Live data check ho raha hai…")
    try:
        ratio, peak_mc = await compute_true_x(call)
    except Exception as e:
        logger.error(f"fixx compute_true_x: {e}")
        ratio, peak_mc = 0.0, 0.0
    if ratio > 0:
        call["last_ratio"] = round(ratio, 4)
        _update_peak(call, ratio, peak_mc)
        _save_tracked()

    if want == "auto":
        targets = [m for m in milestones_for_ratio(ratio) if m not in sent_milestones.get(call_key, set())]
    else:
        try:    targets = [int(float(want))]
        except (TypeError, ValueError): targets = []
    targets = sorted(set(targets))[-4:]
    if not targets:
        await status.edit_text(
            f"ℹ️ Koi missing X nahi mila. Abhi ratio: <b>{fmt_x(ratio)}</b>.\n"
            f"Manually X post karna ho to wizard me number chuno.", parse_mode="HTML"); return

    cur_fmt = fmt_mc(peak_mc) if peak_mc > 0 else call.get("entry_fmt", "N/A")
    posted = []
    silent_ms = []
    for ms in targets:
        # XALERTBOT_HANDOFF_NOV26: queue this one level for xalertbot
        # (type "postx": it seals + awards + posts it). No sleep needed -
        # xalertbot paces posts itself.
        try:
            os.makedirs(os.path.dirname(XALERT_INTAKE_FILE), exist_ok=True)
            with open(XALERT_INTAKE_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "postx", "call_key": call_key,
                                    "x_val": ms, "peak_mc": float(peak_mc)}) + "\n")
            posted.append(ms)
        except Exception as e:
            logger.error(f"fixx intake write failed {ms}X: {e}")
    await status.edit_text(
        f"✅ <b>X Update Queued</b>\n\n@{html.escape(channel)} — "
        f"{html.escape(str(call.get('symbol','?')))}\n"
        f"Real ratio: <b>{fmt_x(ratio)}</b>\n"
        f"Queued for xalertbot: <b>{', '.join(str(m) + 'X' for m in posted) or 'none'}</b>"
        + (f"\nRecorded only (no media set): <b>{', '.join(str(m) + 'X' for m in silent_ms)}</b>"
           if silent_ms else ""),
        parse_mode="HTML")


# ─── Buy bot engine ───────────────────────────────────────────────────────────
def _resolve_token_pool(ca: str, chain_hint: str = ""):
    """Best pair for a token: {chain, gecko, pair, symbol, mc, price}."""
    rev = {"solana": "SOL", "ethereum": "ETH", "eth": "ETH", "bsc": "BNB",
           "base": "BASE", "ton": "TON", "robinhood": "RH"}
    try:
        r = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{ca}",
                         headers=HEADERS, timeout=15)
        pairs = (r.json().get("pairs") or []) if r.status_code == 200 else []
    except Exception as e:
        logger.warning(f"buybot dexscreener lookup failed: {e}")
        pairs = []
    if chain_hint and pairs:
        want = BUYBOT_CHAIN_MAP.get(chain_hint, {}).get("gecko", "")
        alias = {want, "ethereum" if want == "eth" else want}
        same = [p for p in pairs if (p.get("chainId") or "").lower() in alias]
        if same: pairs = same
    if pairs:
        best = max(pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
        cid  = (best.get("chainId") or "").lower()
        return {
            "chain":  rev.get(cid, chain_hint or "SOL"),
            "gecko":  "eth" if cid == "ethereum" else cid,
            "pair":   best.get("pairAddress", ""),
            "symbol": (best.get("baseToken") or {}).get("symbol", "TOKEN"),
            "mc":     float(best.get("marketCap") or best.get("fdv") or 0),
            "price":  float(best.get("priceUsd") or 0),
        }

    # GeckoTerminal fallback (Robinhood / TON / very new pools)
    nets = ([BUYBOT_CHAIN_MAP[chain_hint]["gecko"]] if chain_hint in BUYBOT_CHAIN_MAP
            else [c[2] for c in BUYBOT_CHAINS])
    for net in nets:
        data = _gecko_get_json(
            f"https://api.geckoterminal.com/api/v2/networks/{net}/tokens/{ca}/pools?page=1",
            tries=2)
        pools = (data or {}).get("data") or []
        if not pools: continue
        def _liq(p):
            try:    return float(((p.get("attributes") or {}).get("reserve_in_usd")) or 0)
            except Exception: return 0.0
        best = max(pools, key=_liq)
        a    = best.get("attributes") or {}
        name = (a.get("name") or "TOKEN").split("/")[0].strip()
        try:    mc = float(a.get("market_cap_usd") or a.get("fdv_usd") or 0)
        except Exception: mc = 0.0
        try:    px = float(a.get("base_token_price_usd") or 0)
        except Exception: px = 0.0
        return {"chain": rev.get(net, chain_hint or "SOL"), "gecko": net,
                "pair": a.get("address", ""), "symbol": name[:20] or "TOKEN",
                "mc": mc, "price": px}
    return None


def _fetch_pool_buys(gecko_net: str, pair: str, min_usd: float):
    """Recent BUY trades of a pool (GeckoTerminal). Returns [] on failure."""
    if not (gecko_net and pair): return []
    url = (f"https://api.geckoterminal.com/api/v2/networks/{gecko_net}/pools/{pair}/trades"
           f"?trade_volume_in_usd_greater_than={int(max(min_usd, 0))}")
    data = _gecko_get_json(url, tries=3)
    if not data:
        logger.warning(f"buybot trades fetch empty: {gecko_net}/{str(pair)[:10]}")
        return []
    out = []
    for t in ((data or {}).get("data") or []):
        a = t.get("attributes") or {}
        if (a.get("kind") or "").lower() != "buy": continue
        try:    usd = float(a.get("volume_in_usd") or 0)
        except Exception: usd = 0.0
        try:    amt = float(a.get("to_token_amount") or 0)
        except Exception: amt = 0.0
        try:    px = float(a.get("price_to_in_usd") or 0)
        except Exception: px = 0.0
        out.append({"tx": a.get("tx_hash", ""), "usd": usd, "amt": amt,
                    "ts": a.get("block_timestamp", ""),
                    "from": a.get("tx_from_address", ""), "price": px})
    out.sort(key=lambda x: x["ts"])
    return out


def _buy_emoji_bar(cfgb, usd):
    step  = max(float(cfgb.get("emoji_step") or 10), 1)
    count = max(1, min(int(usd // step), BUYBOT_MAX_EMOJIS))
    eid   = cfgb.get("emoji_id")
    ch    = cfgb.get("emoji") or "🟢"
    if eid:
        return "".join(f'<tg-emoji emoji-id="{eid}">{html.escape(ch)}</tg-emoji>' for _ in range(count))
    return html.escape(ch) * count


def _buy_tier_media(cfgb, usd):
    """Media for this buy size, falling back to the nearest configured tier."""
    media = cfgb.get("media") or {}
    order = {"high": ["high", "mid", "low"], "mid": ["mid", "low", "high"],
             "low":  ["low", "mid", "high"]}[_buy_tier_key(usd)]
    for k in order:
        m = media.get(k)
        if m and m.get("file_id"):
            return m
    return None


def _buy_alert_text(cfgb, trade, mc, price):
    sym   = html.escape(str(cfgb.get("symbol", "TOKEN")))
    chain = cfgb.get("chain", "SOL")
    meta  = BUYBOT_CHAIN_MAP.get(chain, BUYBOT_CHAIN_MAP["SOL"])
    bar   = _buy_emoji_bar(cfgb, trade["usd"])
    tier  = _buy_tier_key(trade["usd"])
    head  = f"<b>{sym} Buy!</b>"
    if tier == "high" and cfgb.get("whale_line", True):
        head = f"🐳 <b>BIG {sym} BUY!</b>"
    text = f"{head}\n{bar}\n\n💵 <b>${trade['usd']:,.2f}</b>\n"
    if trade.get("amt"):
        text += f"🪙 {trade['amt']:,.0f} {sym}\n"
    if cfgb.get("price_line", True):
        p = price or trade.get("price") or 0
        if p > 0:
            text += "💲 Price $" + f"{p:.10f}".rstrip("0").rstrip(".") + "\n"
    if cfgb.get("mc_line", True) and mc > 0:
        text += f"💰 Market Cap {fmt_mc(mc)}\n"
    text += f"⛓ {meta['label']}"
    return text


def _buy_alert_kb(cfgb, trade):
    chain = cfgb.get("chain", "SOL")
    meta  = BUYBOT_CHAIN_MAP.get(chain, BUYBOT_CHAIN_MAP["SOL"])
    rows  = [[InlineKeyboardButton("📈 Chart",
              url=f"https://dexscreener.com/{BUYBOT_DEXPATH.get(chain,'solana')}/{cfgb.get('ca')}")]]
    if trade.get("tx"):
        rows[0].append(InlineKeyboardButton("🧾 TX", url=meta["tx"] + trade["tx"]))
    if cfgb.get("link"):
        rows.append([InlineKeyboardButton("🌐 Project", url=cfgb["link"])])
    return InlineKeyboardMarkup(rows)


async def _post_buy_alert(bot, chat_id, cfgb, trade, mc, price):
    text  = _buy_alert_text(cfgb, trade, mc, price)
    kb    = _buy_alert_kb(cfgb, trade)
    media = _buy_tier_media(cfgb, trade["usd"])

    async def _send(body, with_media=True):
        if media and with_media:
            mt, fid, cap = media.get("type"), media.get("file_id"), body[:1024]
            if mt == "photo":
                return await bot.send_photo(chat_id, fid, caption=cap, parse_mode="HTML", reply_markup=kb)
            if mt == "animation":
                return await bot.send_animation(chat_id, fid, caption=cap, parse_mode="HTML", reply_markup=kb)
            if mt == "video":
                return await bot.send_video(chat_id, fid, caption=cap, parse_mode="HTML", reply_markup=kb)
        return await bot.send_message(chat_id, body, parse_mode="HTML",
                                      disable_web_page_preview=True, reply_markup=kb)

    try:
        await _send(text)
        return True
    except Exception as e:
        logger.warning(f"buybot send failed {chat_id}: {e}")
    plain = re.sub(r'<tg-emoji emoji-id="\d+">(.*?)</tg-emoji>', r"\1", text)
    for attempt in (lambda: _send(plain), lambda: _send(plain, with_media=False)):
        try:
            await attempt()
            return True
        except Exception as e2:
            logger.warning(f"buybot fallback send failed {chat_id}: {e2}")
    return False


BUYBOT_ENABLED = False   # Buy Bot feature permanently removed

# ─── Buy bot settings panel ───────────────────────────────────────────────────
def _bb_panel(cfgb):
    cid  = cfgb.get("chat_id")
    def B(label, key): return InlineKeyboardButton(label, callback_data=f"bb:{cid}:{key}")
    tick = lambda v: "✅" if v else "❌"
    media = cfgb.get("media") or {}
    mcount = sum(1 for k in ("low", "mid", "high") if (media.get(k) or {}).get("file_id"))
    return InlineKeyboardMarkup([
        [B(f"🖼 Visuals ({mcount}/3)", "media"), B(f"💵 Trigger ${cfgb.get('min_buy',10)}", "min_buy")],
        [B(f"{cfgb.get('emoji','🟢')} Buy Emoji", "emoji"),
         B(f"📐 Emoji Value ${cfgb.get('emoji_step',10)}", "emoji_step")],
        [B(f"{tick(cfgb.get('price_line', True))} Price Row", "t_price_line"),
         B(f"{tick(cfgb.get('mc_line', True))} Market Cap Row", "t_mc_line")],
        [B(f"{tick(cfgb.get('whale_line', True))} Big Buy Callout", "t_whale_line"),
         B(f"🏷 Label: {cfgb.get('symbol','TOKEN')}", "symbol")],
        [B("🌐 Project Link", "link"), B(f"⛓ Chain: {cfgb.get('chain','SOL')}", "chain")],
        [B("🔁 Swap Token", "ca")],
        [B("🧪 Send Test Alert", "test")],
        [B("🟢 Alerts: Running" if cfgb.get("active") else "⏸ Alerts: Paused", "t_active")],
        [B("🔄 Run Setup Again", "rerun")],
    ])


def _bb_panel_text(cfgb):
    last = cfgb.get("last_poll", "")
    err  = cfgb.get("last_error", "")
    return ("🤖 <b>Buy Bot Control Panel</b>\n\n"
            f"Group: <b>{html.escape(str(cfgb.get('group_title','')))}</b>\n"
            f"Token: <b>{html.escape(str(cfgb.get('symbol','TOKEN')))}</b> "
            f"({cfgb.get('chain','SOL')})\n"
            f"CA: <code>{html.escape(str(cfgb.get('ca','')))}</code>\n"
            f"Alerts sent: <b>{cfgb.get('alerts_sent',0)}</b>\n"
            + (f"Last check: {html.escape(str(last)[:19])}\n" if last else "")
            + (f"⚠️ {html.escape(str(err))}\n" if err else "")
            + "\nTap any button below to change a setting.")


def _bb_media_panel(cfgb):
    cid   = cfgb.get("chat_id")
    media = cfgb.get("media") or {}
    rows  = []
    for k, name, rng in BUYBOT_TIERS:
        has = (media.get(k) or {}).get("type")
        rows.append([InlineKeyboardButton(
            f"{'✅' if has else '➕'} {name} ({rng})" + (f" — {has}" if has else ""),
            callback_data=f"bb:{cid}:media_{k}")])
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data=f"bb:{cid}:panel")])
    return InlineKeyboardMarkup(rows)


async def bb_show_panel(target, chat_id, edit=False):
    cfgb = load_buybots().get(str(chat_id))
    if not cfgb:
        await target.reply_text("No buy bot found for that group. Send /buybot to set one up."); return
    text, kb = _bb_panel_text(cfgb), _bb_panel(cfgb)
    if edit:
        try:
            await target.edit_text(text, parse_mode="HTML", reply_markup=kb,
                                   disable_web_page_preview=True)
            return
        except Exception:
            pass
    await target.reply_text(text, parse_mode="HTML", reply_markup=kb,
                            disable_web_page_preview=True)


async def _bb_apply_and_show(target, chat_id, key, value):
    bots = load_buybots(); cfgb = bots.get(str(chat_id))
    if not cfgb:
        await target.reply_text("That buy bot no longer exists."); return
    if key == "emoji" and isinstance(value, dict):
        cfgb["emoji"]    = value.get("emoji") or "🟢"
        cfgb["emoji_id"] = value.get("emoji_id") or ""
    elif key.startswith("media_"):
        cfgb.setdefault("media", {})[key.split("_", 1)[1]] = value or None
    elif key == "ca":
        info = await asyncio.to_thread(_resolve_token_pool, str(value), "")
        if not info:
            await target.reply_text("⚠️ I couldn't find that token. Send /buybotsettings to try again."); return
        cfgb.update({"ca": str(value), "chain": info["chain"], "gecko": info["gecko"],
                     "pair": info["pair"], "symbol": info["symbol"],
                     "last_ts": "", "seen_tx": []})
    elif key == "chain":
        cfgb["chain"] = value
        cfgb["gecko"] = BUYBOT_CHAIN_MAP.get(value, {}).get("gecko", "solana")
        info = await asyncio.to_thread(_resolve_token_pool, cfgb.get("ca", ""), value)
        if info:
            cfgb.update({"pair": info["pair"], "gecko": info["gecko"]})
        cfgb["last_ts"] = ""; cfgb["seen_tx"] = []
    else:
        cfgb[key] = value
    bots[str(chat_id)] = cfgb; save_buybots(bots)
    await target.reply_text("✅ Saved.")
    await bb_show_panel(target, chat_id)


async def cmd_buybotcheck(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Diagnostics: is the data source returning buys for this pool?"""
    user = update.effective_user
    bots = load_buybots()
    mine = [(cid, c) for cid, c in bots.items()
            if c.get("owner_id") == user.id or user.id in OWNER_IDS]
    if not mine:
        await update.message.reply_text("No buy bot found. Send /buybot first."); return
    out = []
    for cid, c in mine[:5]:
        gnet = c.get("gecko") or BUYBOT_CHAIN_MAP.get(c.get("chain", "SOL"), {}).get("gecko", "solana")
        pool = c.get("pair")
        if not pool:
            info = await asyncio.to_thread(_resolve_token_pool, c.get("ca", ""), c.get("chain", ""))
            pool = (info or {}).get("pair", "")
            if info:
                c.update({"pair": info["pair"], "gecko": info["gecko"]}); gnet = info["gecko"]
                bots[cid] = c; save_buybots(bots)
        trades = await asyncio.to_thread(_fetch_pool_buys, gnet, pool,
                                        float(c.get("min_buy") or 10)) if pool else []
        out.append(
            f"<b>{html.escape(str(c.get('symbol','?')))}</b> ({c.get('chain','?')}) — "
            f"{'🟢 running' if c.get('active') else '⏸ paused'}\n"
            f"Pool: <code>{html.escape(str(pool or 'not found'))}</code>\n"
            f"Buys visible now: <b>{len(trades)}</b> (min ${c.get('min_buy',10)})\n"
            f"Alerts sent: {c.get('alerts_sent',0)}"
            + (f"\n⚠️ {html.escape(str(c.get('last_error')))}" if c.get("last_error") else ""))
    await update.message.reply_text("🧪 <b>Buy Bot Check</b>\n\n" + "\n\n".join(out),
                                    parse_mode="HTML")


async def wizard_handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE, msg) -> bool:
    """Capture photo / GIF / video for buy-alert tiers."""
    uid = update.effective_user.id
    st  = wizard_state.get(uid)
    if not st: return False
    flow, step, data = st["flow"], st["step"], st["data"]
    key = step if flow == "buybot" else data.get("key", "")
    if not key.startswith("media_"): return False
    if msg.photo:       m = {"type": "photo",     "file_id": msg.photo[-1].file_id}
    elif msg.animation: m = {"type": "animation", "file_id": msg.animation.file_id}
    elif msg.video:     m = {"type": "video",     "file_id": msg.video.file_id}
    elif msg.document and (msg.document.mime_type or "").startswith(("image/", "video/")):
        m = {"type": "animation" if "gif" in (msg.document.mime_type or "") else "video",
             "file_id": msg.document.file_id}
    else:
        return False
    if flow == "buybot":
        _wiz_set(uid, step, m)
        await msg.reply_text(f"✅ {m['type'].title()} saved for this buy size.")
        await _wiz_next(msg, uid)
    else:
        wizard_state.pop(uid, None)
        await _bb_apply_and_show(msg, data.get("chat_id"), key, m)
    return True


async def _run_buybot_activate(update, context, target_msg, d):
    status = await target_msg.reply_text("⏳ Checking the token…")
    ca    = d.get("ca", "")
    chain = d.get("chain") if d.get("chain") not in ("", "auto", None) else ""
    info  = await asyncio.to_thread(_resolve_token_pool, ca, chain)
    if not info:
        await status.edit_text(
            "⚠️ I couldn't find a live pool for this token. "
            "Check the contract address / chain and send /buybot again.")
        return
    chat_id = str(d.get("chat_id"))
    user    = update.effective_user
    bots    = load_buybots()
    symbol  = d.get("symbol") if d.get("symbol") not in ("", "auto", None) else info["symbol"]
    media   = {k: (d.get(f"media_{k}") or None) for k, _n, _r in BUYBOT_TIERS}
    bots[chat_id] = {
        "chat_id": int(chat_id),
        "group_title": d.get("group_title", ""),
        "owner_id": user.id, "owner_username": user.username or "",
        "ca": ca, "chain": chain or info["chain"], "gecko": info["gecko"],
        "pair": info["pair"], "symbol": symbol,
        "min_buy": int(float(d.get("min_buy") or 10)),
        "emoji": d.get("emoji") or "🟢",
        "emoji_id": d.get("emoji_id") or "",
        "emoji_step": int(float(d.get("emoji_step") or 10)),
        "media": media,
        "link": d.get("link") or "",
        "price_line": True, "mc_line": True, "whale_line": True,
        "active": True, "alerts_sent": 0,
        "created": datetime.utcnow().isoformat(),
        "last_ts": "", "seen_tx": [], "last_error": "", "last_poll": "",
    }
    save_buybots(bots)
    mset = ", ".join(f"{k}: {(media.get(k) or {}).get('type','—')}" for k in ("low", "mid", "high"))
    await status.edit_text(
        f"✅ <b>Buy Bot Activated</b>\n\n"
        f"Group: <b>{html.escape(str(d.get('group_title','')))}</b>\n"
        f"Token: <b>{html.escape(symbol)}</b> ({bots[chat_id]['chain']})\n"
        f"Min buy: <b>${bots[chat_id]['min_buy']}</b>\n"
        f"Emoji: {d.get('emoji_display','🟢')} per ${bots[chat_id]['emoji_step']}\n"
        f"Media — {html.escape(mset)}\n\n"
        f"Buy alerts will start appearing in your group.\n"
        f"Use /buybotsettings to fine-tune, /buybotcheck to test the data feed.",
        parse_mode="HTML")
    await bb_show_panel(target_msg, chat_id)
    try:
        await context.bot.send_message(
            int(chat_id),
            f"🤖 <b>Buy Bot is live for {html.escape(symbol)}!</b>\n"
            f"Every buy above ${bots[chat_id]['min_buy']} will be posted here.",
            parse_mode="HTML")
    except Exception as e:
        logger.warning(f"buybot group confirm failed: {e}")
    await notify_owners(
        context.bot,
        f"🤖 <b>New Buy Bot Activated</b>\n\n"
        f"User: @{html.escape(user.username or str(user.id))}\n"
        f"Group: <b>{html.escape(str(d.get('group_title','')))}</b> (<code>{chat_id}</code>)\n"
        f"Token: <b>{html.escape(symbol)}</b> / {bots[chat_id]['chain']}\n"
        f"CA: <code>{html.escape(ca)}</code>\n"
        f"Min buy: ${bots[chat_id]['min_buy']}")

async def on_bot_added(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot added/promoted in a group or channel (my_chat_member).
    - Record the chat (admin/member) for /broadcast2.
    - Bot admin bane to owner ko DM (kis ne, kahan).
    - Group me admin bane to welcome post (CA details + 2X alerts, /pnl soon).
    Buy Bot feature removed — the old setup button is gone."""
    try:
        cm = update.my_chat_member
        if not cm:
            return
        chat = cm.chat
        # Username my_chat_member update me aksar nahi aata (khaas taur pe
        # groups me) - poora chat fetch karo taake username record aur
        # owner DM dono me aaye. Fail ho to update wala object hi use hoga.
        try:
            _full = await context.bot.get_chat(chat.id)
            if _full:
                chat = _full
        except Exception:
            pass
        new = cm.new_chat_member
        old = cm.old_chat_member
        new_status = getattr(new, "status", "") or ""
        old_status = getattr(old, "status", "") or ""
        if new_status in ("left", "kicked"):
            remove_admin_chat(chat.id)
            return
        if new_status not in ("member", "administrator", "creator"):
            return
        record_admin_chat(chat, new_status)
        # Admin bana (pehle admin nahi tha) -> owner DM + group welcome
        if new_status == "administrator" and old_status != "administrator":
            who = cm.from_user
            if who and who.username:
                who_s = f"@{html.escape(who.username)}"
            elif who:
                who_s = html.escape(who.first_name or str(who.id))
            else:
                who_s = "?"
            kind = "channel" if chat.type == "channel" else "group"
            title = html.escape(chat.title or "")
            uname = f" (@{html.escape(chat.username)})" if getattr(chat, "username", "") else ""
            await notify_owners(
                context.bot,
                f"👑 Bot ko admin banaya gaya\n\n"
                f"👤 {who_s}\n"
                f"💬 {kind}: <b>{title}</b>{uname}\n"
                f"🆔 <code>{chat.id}</code>")
            if chat.type in ("group", "supergroup"):
                hello_em = _drop_emoji_tag(6044119257308995249, "👋")
                bell_em = _drop_emoji_tag(6044166381690166762, "🔔")
                scan_em = _drop_emoji_tag(5846193940105012285, "🔍")
                try:
                    await context.bot.send_message(
                        chat.id,
                        f"{hello_em} <b>Hello! WizardScan is now live in this group.</b>\n\n"
                        "I will share full details for every CA or chart link you post here — "
                        "market cap, liquidity, holders, security checks and risk.\n\n"
                        f"{bell_em} <b>2X alerts:</b> when a shared token hits 2X, I will post a 2X alert right here in this group.\n"
                        f"{bell_em} <b>/pnl is coming soon</b> — check your call's profit and loss right in the group.\n\n"
                        f"{scan_em} Just paste a CA, I will give you details.",
                        parse_mode="HTML", disable_web_page_preview=True)
                except Exception as e:
                    logger.warning(f"group welcome post failed: {e}")
    except Exception as e:
        logger.warning(f"on_bot_added: {e}")


async def tracked_calls_30min_backup(context: ContextTypes.DEFAULT_TYPE):
    """30-min rotating backup (2026-11-09, 2nd collapse) — har 30 min me
    tracked_calls.json ki copy banata hai (tracked_calls.json.bak30) taake
    agar live file kabhi wipe/corrupt ho jaye to aadhe ghante se zyada purana
    record kabhi lose na ho. Sirf tab backup hoti hai jab source me calls hon
    AUR wo pichli backup se aadhi se kam na hon — khaali/chhoti file kabhi
    achi backup ko overwrite nahi karti. Kabhi crash nahi karta."""
    try:
        import shutil
        src = TRACKED_FILE
        dst = TRACKED_FILE + ".bak30"
        if not src or not os.path.exists(src) or os.path.getsize(src) == 0:
            return
        try:
            with open(src, "r", encoding="utf-8") as f:
                _data = json.load(f)
        except Exception:
            return
        n = len(_data) if isinstance(_data, dict) else 0
        if n == 0:
            return
        try:
            if os.path.exists(dst):
                with open(dst, "r", encoding="utf-8") as f:
                    _old = json.load(f)
                _n_old = len(_old) if isinstance(_old, dict) else 0
                if _n_old > 100 and n < _n_old // 2:
                    logger.warning(f"tracked_calls 30-min backup: source {n} < half of last backup {_n_old}, skipping (old backup kept)")
                    return
        except Exception:
            pass
        shutil.copy2(src, dst)
        logger.info(f"📦 tracked_calls 30-min backup saved ({n} calls) -> {dst}")
    except Exception as e:
        logger.error(f"tracked_calls 30-min backup failed: {e}")


async def tracked_calls_daily_backup(context: ContextTypes.DEFAULT_TYPE):
    """Daily safety net (2026-11-07) — tracked_calls.json ki aik copy roz
    save hoti hai (tracked_calls.json.daily_bak) taake agar live file kabhi
    wipe/corrupt ho jaye to record wapas la sakte hain. Sirf tab backup
    hoti hai jab source file maujood ho, non-empty ho AUR us me calls hon —
    khaali file kabhi purani backup ko overwrite nahi karti. Kabhi crash
    nahi karta (try/except)."""
    try:
        import shutil
        src = TRACKED_FILE
        dst = TRACKED_FILE + ".daily_bak"
        if not src or not os.path.exists(src) or os.path.getsize(src) == 0:
            logger.warning("tracked_calls daily backup: source missing/empty, skipping (old backup kept)")
            return
        try:
            with open(src, "r", encoding="utf-8") as f:
                _data = json.load(f)
        except Exception as e:
            logger.error(f"tracked_calls daily backup: source JSON unreadable, skipping (old backup kept): {e}")
            return
        n = len(_data) if isinstance(_data, dict) else 0
        if n == 0:
            logger.warning("tracked_calls daily backup: source has 0 calls, skipping (old backup kept)")
            return
        try:
            if os.path.exists(dst):
                with open(dst, "r", encoding="utf-8") as f:
                    _old = json.load(f)
                _n_old = len(_old) if isinstance(_old, dict) else 0
                if _n_old > 100 and n < _n_old // 2:
                    logger.warning(f"tracked_calls daily backup: source {n} < half of last backup {_n_old}, skipping (old backup kept)")
                    return
        except Exception:
            pass
        shutil.copy2(src, dst)
        logger.info(f"📦 tracked_calls daily backup saved ({n} calls) -> {dst}")
    except Exception as e:
        logger.error(f"tracked_calls daily backup failed: {e}")


# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN not set! Railway → Variables me BOT_TOKEN add karo.")
        raise SystemExit(1)
    if not OWNER_IDS:
        logger.warning("⚠️ OWNER_ID not set — owner commands disabled.")
    _start_health_server()
    _apply_emoji_overrides()   # restore owner's saved CheesePad/PinkSale emoji IDs

    # ── SPEED FIX ────────────────────────────────────────────────────────
    # concurrent_updates() ke bagair python-telegram-bot ek waqt me sirf EK
    # update process karta hai. Ek slow command (DexScreener/Gecko fetch)
    # baaki sab commands ko block kar deti thi → "bot hang ho gaya" wala issue.
    _req = HTTPXRequest(connection_pool_size=512, connect_timeout=15.0,
                        read_timeout=45.0, write_timeout=45.0, pool_timeout=20.0)
    _req_upd = HTTPXRequest(connection_pool_size=64, connect_timeout=15.0,
                            read_timeout=45.0, write_timeout=45.0, pool_timeout=20.0)
    app = (Application.builder()
           .token(BOT_TOKEN)
           .post_init(post_init)
           .concurrent_updates(512)
           .request(_req)
           .get_updates_request(_req_upd)
           .build())

    # Public commands
    app.add_handler(CommandHandler("start",     cmd_start))
    app.add_handler(CommandHandler("command",   cmd_command))
    app.add_handler(CommandHandler("history",   cmd_history))
    app.add_handler(CommandHandler("weekly",    cmd_weekly))
    app.add_handler(CommandHandler("15days",    cmd_15days))
    app.add_handler(CommandHandler("30days",    cmd_30days))
    app.add_handler(CommandHandler("topcalls",  cmd_topcalls))
    app.add_handler(CommandHandler("setlookupmedia",   cmd_setlookupmedia))
    app.add_handler(CommandHandler("clearlookupmedia", cmd_clearlookupmedia))
    app.add_handler(CommandHandler("linkinfo",  cmd_linkinfo))
    app.add_handler(CommandHandler("ca",           cmd_ca))
    app.add_handler(CommandHandler("broadcast2",   cmd_broadcast2))
    app.add_handler(CommandHandler("setgrouppost", cmd_setgrouppost))
    app.add_handler(CommandHandler("getgrouppost", cmd_getgrouppost))
    app.add_handler(CommandHandler("grouppost",    cmd_grouppost))
    app.add_handler(CommandHandler("subscribe", cmd_subscribe))
    app.add_handler(CommandHandler("unsubscribe", cmd_unsubscribe))
    # DM_ALERT_SETTINGS4_NOV25: /linkme + /linksmart removed - replaced by
    # the Channel Alerts button in All Commands.
    app.add_handler(CommandHandler("setchannelmedia", cmd_setchannelmedia))
    app.add_handler(CommandHandler("clearchannelmedia", cmd_clearchannelmedia))
    app.add_handler(CommandHandler("submit",    cmd_submit))

    # Callbacks — specific patterns FIRST, then generic catch-all
    app.add_handler(CallbackQueryHandler(cb_setemoji, pattern=r"^setemoji:"))
    app.add_handler(CallbackQueryHandler(cb_ownerhelp, pattern=r"^oh:"))
    app.add_handler(CallbackQueryHandler(deleted_post_decision_callback, pattern=r"^dpd:"))
    app.add_handler(CallbackQueryHandler(cb_broadcast, pattern=r"^bc:"))
    app.add_handler(CallbackQueryHandler(cb_kolbroadcast, pattern=r"^kbc:"))  # KOL_BROADCAST_NOV25
    app.add_handler(CallbackQueryHandler(button_callback))

    # Owner — userbot
    app.add_handler(CommandHandler("reconnectuserbot", cmd_reconnectuserbot))
    app.add_handler(CommandHandler("forceupdateposts", cmd_forceupdateposts))
    app.add_handler(CommandHandler("markseen",         cmd_markseen))
    app.add_handler(CommandHandler("userbotlogin",  cmd_userbotlogin))
    app.add_handler(CommandHandler("userbotresend", cmd_userbotresend))
    app.add_handler(CommandHandler("userbotlogout", cmd_userbotlogout))
    app.add_handler(CommandHandler("userbotcheck",  cmd_userbotcheck))
    app.add_handler(CommandHandler("qrlogin",       cmd_qrlogin))

    # Owner — channels
    app.add_handler(CommandHandler("mychannels",    cmd_mychannels))
    app.add_handler(CommandHandler("addchannel",    cmd_addchannel))
    app.add_handler(CommandHandler("special",       cmd_special))
    app.add_handler(CommandHandler("removechannel", cmd_removechannel))


    # Owner — post updates
    app.add_handler(CommandHandler("updateleaderboard", cmd_updateleaderboard))
    app.add_handler(CommandHandler("updatechampions",   cmd_updatechampions))
    # app.add_handler(CommandHandler("trending",          cmd_trending))        # disabled
    app.add_handler(CommandHandler("setrankingemojis",  cmd_setrankingemojis))
    # app.add_handler(CommandHandler("refreshtrending",      cmd_refreshtrending))  # disabled
    app.add_handler(CommandHandler("refreshleaderboard",   cmd_refreshleaderboard))
    app.add_handler(CommandHandler("refreshchampions",     cmd_refreshchampions))
    app.add_handler(CommandHandler("removechampion",       cmd_removechampion))
    app.add_handler(CommandHandler("unremovechampion",     cmd_unremovechampion))
    app.add_handler(CommandHandler("removeleaderboard",    cmd_removeleaderboard))
    app.add_handler(CommandHandler("unremoveleaderboard",  cmd_unremoveleaderboard))
    app.add_handler(CommandHandler("listremoved",          cmd_listremoved))
    # REMOVED (owner request): /refreshtrending2
    # REMOVED (owner request): /ownerhelpt
    # REMOVED (owner request): /resetsoltrend
    # REMOVED (owner request): /resetethtrend
    # REMOVED (owner request): /resetbsctrend
    # REMOVED (owner request): /resetbasetrend
    # REMOVED (owner request): /resettontrend
    # REMOVED (owner request): /resetrhtrend
    # REMOVED (owner request): /pintrending
    # REMOVED (owner request): /unpintrending
    # REMOVED (owner request): /listpinned
    # app.add_handler(CommandHandler("blocktrending",        cmd_blocktrending))    # disabled
    # app.add_handler(CommandHandler("unblocktrending",      cmd_unblocktrending))  # disabled
    # app.add_handler(CommandHandler("listblockedtrending",  cmd_listblockedtrending))  # disabled
    app.add_handler(CommandHandler("givepoints",        cmd_givepoints))
    app.add_handler(CommandHandler("testrankup",        cmd_testrankup))
    app.add_handler(CommandHandler("checkpoints",       cmd_checkpoints))
    app.add_handler(CommandHandler("zerocolpoints",     cmd_zerocolpoints))
    app.add_handler(CommandHandler("resetallpoints",    cmd_resetallpoints))
    app.add_handler(CommandHandler("freezecall",        cmd_freezecall))
    app.add_handler(CommandHandler("dropskip",          cmd_dropskip))
    app.add_handler(CommandHandler("unfreezecall",      cmd_unfreezecall))
    app.add_handler(CommandHandler("addmissedcall",     cmd_addmissedcall))
    app.add_handler(CommandHandler("setkolowner",       cmd_setkolowner))
    app.add_handler(CommandHandler("setkolownerid",     cmd_setkolownerid))
    app.add_handler(CommandHandler("removekolowner",    cmd_removekolowner))
    app.add_handler(CommandHandler("listkolowners",     cmd_listkolowners))
    app.add_handler(CommandHandler("xcheck",            cmd_xcheck))

    # Admin + Owner — emoji management
    app.add_handler(CommandHandler("setalertemoji",     cmd_setalertemoji))
    app.add_handler(CommandHandler("listalertemojis",   cmd_listalertemojis))
    app.add_handler(CommandHandler("clearalertemoji",   cmd_clearalertemoji))



    # Owner — admin management
    app.add_handler(CommandHandler("addadmin",          cmd_addadmin))
    app.add_handler(CommandHandler("removeadmin",       cmd_removeadmin))
    app.add_handler(CommandHandler("listadmins",        cmd_listadmins))

    # Owner — users
    app.add_handler(CommandHandler("myusers",        cmd_myusers))
    app.add_handler(CommandHandler("resetmembercount", cmd_resetmembercount))
    app.add_handler(CommandHandler("resetusers",     cmd_resetusers))
    app.add_handler(CommandHandler("broadcast",      cmd_broadcast))
    app.add_handler(CommandHandler("kolbroadcast",   cmd_kolbroadcast))  # KOL_BROADCAST_NOV25
    app.add_handler(CommandHandler("mediabroadcast", cmd_mediabroadcast))
    app.add_handler(CommandHandler("editbroadcast",   cmd_editbroadcast))
    app.add_handler(CommandHandler("deletebroadcast", cmd_deletebroadcast))
    app.add_handler(CommandHandler("listbroadcasts",  cmd_listbroadcasts))
    app.add_handler(CommandHandler("pinbroadcast",   cmd_pinbroadcast))
    app.add_handler(CommandHandler("replybroadcast", cmd_replybroadcast))
    app.add_handler(CommandHandler("mystats",        cmd_mystats))

    # Owner — templates
    app.add_handler(CommandHandler("settemplate",    cmd_settemplate))
    app.add_handler(CommandHandler("edittemplate",   cmd_edittemplate))
    app.add_handler(CommandHandler("setrangetemplate",   cmd_setrangetemplate))
    app.add_handler(CommandHandler("listrangetemplates", cmd_listrangetemplates))
    app.add_handler(CommandHandler("delrangetemplate",   cmd_delrangetemplate))
    app.add_handler(CommandHandler("setkollang",          cmd_setkollang))
    app.add_handler(CommandHandler("addkolstolang",       cmd_addkolstolang))
    app.add_handler(CommandHandler("setlangtemplate",         cmd_setlangtemplate))
    app.add_handler(CommandHandler("listlangtemplates",       cmd_listlangtemplates))
    app.add_handler(CommandHandler("dellangtemplate",          cmd_dellangtemplate))
    app.add_handler(CommandHandler("setlangdroppedtemplate",   cmd_setlangdroppedtemplate))
    app.add_handler(CommandHandler("showlangdroppedtemplate",  cmd_showlangdroppedtemplate))
    app.add_handler(CommandHandler("clearlangdroppedtemplate", cmd_clearlangdroppedtemplate))
    app.add_handler(CommandHandler("listkollang",         cmd_listkollang))
    app.add_handler(CommandHandler("setkoltemplate",      cmd_setkoltemplate))
    app.add_handler(CommandHandler("listkoltemplates",    cmd_listkoltemplates))
    app.add_handler(CommandHandler("delkoltemplate",      cmd_delkoltemplate))
    app.add_handler(CommandHandler("editmilestone",  cmd_editmilestone))
    app.add_handler(CommandHandler("clearmilestone", cmd_clearmilestone))
    app.add_handler(CommandHandler("listmilestones", cmd_listmilestones))
    app.add_handler(CommandHandler("setmilestones",  cmd_setmilestones))

    # Owner — media
    app.add_handler(CommandHandler("setmedia",       cmd_setmedia))
    app.add_handler(CommandHandler("setdipmedia",    cmd_setdipmedia))
    app.add_handler(CommandHandler("listdipmedia",   cmd_listdipmedia))
    app.add_handler(CommandHandler("cleardipmedia",  cmd_cleardipmedia))
    app.add_handler(CommandHandler("setdippromo",    cmd_setdippromo))
    app.add_handler(CommandHandler("showdippromo",   cmd_showdippromo))
    app.add_handler(CommandHandler("cleardippromo",  cmd_cleardippromo))
    app.add_handler(CommandHandler("setdipthreshold", cmd_setdipthreshold))
    app.add_handler(CommandHandler("dipon",          cmd_dipon))
    app.add_handler(CommandHandler("dipoff",         cmd_dipoff))
    # DIP_DM_ONLY_NOV22: owner-only /dipdmon and /dipdmoff handlers.
    app.add_handler(CommandHandler("dipdmon",        cmd_dipdmon))
    app.add_handler(CommandHandler("dipdmoff",       cmd_dipdmoff))
    app.add_handler(CommandHandler("showdipset",     cmd_showdipset))
    app.add_handler(CommandHandler("testdip",        cmd_testdip))
    # DIP_TESTEMOJI_NOV22: owner-only /testdipemoji diagnostic.
    app.add_handler(CommandHandler("testdipemoji",   cmd_testdipemoji))
    app.add_handler(CommandHandler("clearmedia",     cmd_clearmedia))
    app.add_handler(CommandHandler("listmedia",      cmd_listmedia))
    app.add_handler(CommandHandler("sethsmedia",     cmd_sethsmedia))
    app.add_handler(CommandHandler("clearhsmedia",   cmd_clearhsmedia))
    app.add_handler(CommandHandler("listhsmedia",    cmd_listhsmedia))
    app.add_handler(CommandHandler("testalerths",    cmd_testalerths))
    app.add_handler(CommandHandler("hschains",       cmd_hschains))
    app.add_handler(CommandHandler("hscheck",        cmd_hscheck))
    app.add_handler(CommandHandler("hsstatus",       cmd_hsstatus))
    app.add_handler(CommandHandler("setstartmedia",   cmd_setstartmedia))
    app.add_handler(CommandHandler("clearstartmedia", cmd_clearstartmedia))
    app.add_handler(CommandHandler("postnow",         cmd_postnow))

    # Owner — texts
    app.add_handler(CommandHandler("editbutton",      cmd_editbutton))
    app.add_handler(CommandHandler("settext",         cmd_settext))
    app.add_handler(CommandHandler("showtext",        cmd_showtext))
    app.add_handler(CommandHandler("cleartext",       cmd_cleartext))
    app.add_handler(CommandHandler("editbtnlabel",    cmd_editbtnlabel))
    app.add_handler(CommandHandler("editstart",       cmd_editstart))
    app.add_handler(CommandHandler("editcommandtext", cmd_editcommandtext))

    # Owner — custom commands
    app.add_handler(CommandHandler("cancel",     cmd_cancel))
    app.add_handler(CommandHandler("addcmd",    cmd_addcmd))
    app.add_handler(CommandHandler("removecmd", cmd_removecmd))
    app.add_handler(CommandHandler("listcmds",  cmd_listcmds))
    app.add_handler(CommandHandler("ask",       cmd_ask))
    app.add_handler(CommandHandler("setaimedia",   cmd_setaimedia))
    app.add_handler(CommandHandler("clearaimedia", cmd_clearaimedia))
    app.add_handler(CommandHandler("setaitext",    cmd_setaitext))
    app.add_handler(CommandHandler("clearaitext",  cmd_clearaitext))
    app.add_handler(CommandHandler("showaitext",   cmd_showaitext))

    # Owner — misc
    app.add_handler(CommandHandler("testalert",          cmd_testalert))
    register_most_shared(app)   # /postmostshared + /mostsharedtest + daily auto post
    register_skipcall(app)      # Call Fix top button (skipcall.py)
    register_binance_trending(app)
    # RANK_FWD_FIX_NOV25: Forward Watch removed by owner order Nov 25
    register_record_backup(app)  # Record backup to private channel (record_backup.py)  # RB_REG_NOV17  # BN_REG2_NOV17
    register_extras(app)
    app.add_handler(CommandHandler("setxemojis",         cmd_setxemojis))
    app.add_handler(CommandHandler("setxemojisbulk",     cmd_setxemojisbulk))
    app.add_handler(CommandHandler("listxemojis",        cmd_listxemojis))
    app.add_handler(CommandHandler("removexemojis",      cmd_removexemojis))
    app.add_handler(CommandHandler("ownerhelp",          cmd_ownerhelp))
    app.add_handler(CommandHandler("newbutton",         cmd_newbutton))
    app.add_handler(CommandHandler("newcmd",            cmd_newcmd))
    app.add_handler(CommandHandler("ownerhelpfull",      cmd_ownerhelp_full))
    app.add_handler(CommandHandler("premiumguide",       cmd_premiumguide))
    app.add_handler(CommandHandler("getemoji",           cmd_getemoji))
    app.add_handler(CommandHandler("debugemoji",         cmd_debugemoji))
    app.add_handler(CommandHandler("showtemplate",       cmd_showtemplate))
    app.add_handler(CommandHandler("editxtemplate",      cmd_editxtemplate))
    app.add_handler(CommandHandler("setchainemoji",      cmd_setchainemoji))
    app.add_handler(CommandHandler("setemojislot",       cmd_setemojislot))
    app.add_handler(CommandHandler("setemojipack",       cmd_setemojipack))
    app.add_handler(CommandHandler("resettracking",      cmd_resettracking))
    app.add_handler(CommandHandler("resetleaderboard",   cmd_resetleaderboard))
    app.add_handler(CommandHandler("setleaderboardtemplate", cmd_setleaderboardtemplate))
    app.add_handler(CommandHandler("clearleaderboardtemplate", cmd_clearleaderboardtemplate))
    # app.add_handler(CommandHandler("trendingKols",       cmd_trendingkols))  # disabled
    # app.add_handler(CommandHandler("trendingkols",       cmd_trendingkols))  # disabled
    app.add_handler(CommandHandler("setcommandvideo",    cmd_setcommandvideo))
    app.add_handler(CommandHandler("setxalertvideo",     cmd_setxalertvideo))
    app.add_handler(CommandHandler("clearxalertvideo",   cmd_clearxalertvideo))
    app.add_handler(CommandHandler("setpromo",           cmd_setpromo))
    app.add_handler(CommandHandler("stoppromo",          cmd_stoppromo))
    app.add_handler(CommandHandler("setpromolink",        cmd_setpromolink))
    app.add_handler(CommandHandler("clearpromolink",      cmd_clearpromolink))
    app.add_handler(CommandHandler("setdroppromo1",       cmd_setdroppromo))
    app.add_handler(CommandHandler("setdroppromo2",       cmd_setdroppromo))
    app.add_handler(CommandHandler("setdroppromo3",       cmd_setdroppromo))
    app.add_handler(CommandHandler("setdroppromo",        cmd_setdroppromo))
    app.add_handler(CommandHandler("cleardroppromo1",     cmd_cleardroppromo))
    app.add_handler(CommandHandler("cleardroppromo2",     cmd_cleardroppromo))
    app.add_handler(CommandHandler("cleardroppromo3",     cmd_cleardroppromo))
    app.add_handler(CommandHandler("cleardroppromo",      cmd_cleardroppromo))
    app.add_handler(CommandHandler("pendingkols",         cmd_pendingkols))

    # Owner — new commands (Page 2)
    app.add_handler(CommandHandler("joinkols",             cmd_joinkols))
    app.add_handler(CommandHandler("setkoldroppedtemplate",   cmd_setkoldroppedtemplate))
    app.add_handler(CommandHandler("showkoldroppedtemplate",  cmd_showkoldroppedtemplate))
    app.add_handler(CommandHandler("clearkoldroppedtemplate", cmd_clearkoldroppedtemplate))
    app.add_handler(CommandHandler("setdroptheme",        cmd_setdroptheme))
    app.add_handler(CommandHandler("adddroppedvideo",     cmd_adddroppedvideo))
    app.add_handler(CommandHandler("listdroppedvideos",   cmd_listdroppedvideos))
    app.add_handler(CommandHandler("removedroppedvideo",  cmd_removedroppedvideo))
    app.add_handler(CommandHandler("cleardroppedvideos",  cmd_cleardroppedvideos))
    app.add_handler(CommandHandler("ownerhelpps",         cmd_ownerhelpps))
    app.add_handler(CommandHandler("pscall",              cmd_pscall))
    app.add_handler(CommandHandler("pstest",              cmd_pstest))
    app.add_handler(CommandHandler("psdebug",             cmd_psdebug))
    app.add_handler(CommandHandler("psclear",             cmd_psclear))
    app.add_handler(CommandHandler("addpsmedia",          cmd_addpsmedia))
    app.add_handler(CommandHandler("addcpmedia",          cmd_addcpmedia))
    app.add_handler(CommandHandler("listcpmedia",         cmd_listcpmedia))
    app.add_handler(CommandHandler("removecpmedia",       cmd_removecpmedia))
    app.add_handler(CommandHandler("clearcpmedia",        cmd_clearcpmedia))
    app.add_handler(CommandHandler("cpclear",             cmd_cpclear))
    app.add_handler(CommandHandler("addcpdmedia",         cmd_addcpdmedia))
    app.add_handler(CommandHandler("listcpdmedia",        cmd_listcpdmedia))
    app.add_handler(CommandHandler("removecpdmedia",      cmd_removecpdmedia))
    app.add_handler(CommandHandler("clearcpdmedia",       cmd_clearcpdmedia))
    app.add_handler(CommandHandler("addpsdmedia",         cmd_addpsdmedia))
    app.add_handler(CommandHandler("listpsdmedia",        cmd_listpsdmedia))
    app.add_handler(CommandHandler("removepsdmedia",      cmd_removepsdmedia))
    app.add_handler(CommandHandler("clearpsdmedia",       cmd_clearpsdmedia))
    app.add_handler(CommandHandler("listpsmedia",         cmd_listpsmedia))
    app.add_handler(CommandHandler("removepsmedia",       cmd_removepsmedia))
    app.add_handler(CommandHandler("clearpsmedia",        cmd_clearpsmedia))
    app.add_handler(CommandHandler("setpsref",            cmd_setpsref))
    app.add_handler(CommandHandler("cptest",              cmd_cptest))
    app.add_handler(CommandHandler("cpcall",              cmd_cpcall))
    app.add_handler(CommandHandler("setaffiliate",        cmd_setaffiliate))
    app.add_handler(CommandHandler("showpsref",           cmd_showpsref))
    app.add_handler(CommandHandler("clearpsref",          cmd_clearpsref))
    app.add_handler(CommandHandler("pslist",              cmd_pslist))
    app.add_handler(CommandHandler("pswatch",             cmd_pswatch))
    app.add_handler(CommandHandler("psdrop",              cmd_psdrop))
    app.add_handler(CommandHandler("debugscan",           cmd_debugscan))
    app.add_handler(CommandHandler("testdropped",         cmd_testdropped))
    app.add_handler(CommandHandler("diag",                cmd_diag))
    app.add_handler(CommandHandler("ownerhelp2",          cmd_ownerhelp2))
    app.add_handler(CommandHandler("backupnow",           cmd_backupnow))
    app.add_handler(CommandHandler("prunerugged",         cmd_prunerugged))
    app.add_handler(CommandHandler("restorenow",          cmd_restorenow))
    app.add_handler(CommandHandler("setbuttonmedia",     cmd_setbuttonmedia))
    app.add_handler(CommandHandler("clearbuttonmedia",   cmd_clearbuttonmedia))
    app.add_handler(CommandHandler("missedcall",         cmd_addmissedcall))
    app.add_handler(CommandHandler("addx",               cmd_addx))
    app.add_handler(CommandHandler("settwitter",         cmd_addx))
    app.add_handler(CommandHandler("removex",            cmd_removex))
    app.add_handler(CommandHandler("addpostlink",        cmd_addpostlink))
    app.add_handler(CommandHandler("removepostlink",     cmd_removepostlink))
    app.add_handler(CommandHandler("listpostlinks",      cmd_listpostlinks))
    app.add_handler(CommandHandler("addpriority",        cmd_addpriority))
    app.add_handler(CommandHandler("removepriority",     cmd_removepriority))
    app.add_handler(CommandHandler("listpriority",       cmd_listpriority))
    app.add_handler(CommandHandler("setcommandmedia",    cmd_setcommandmedia))
    app.add_handler(CommandHandler("clearcommandmedia",  cmd_clearcommandmedia))
    app.add_handler(CommandHandler("setdmmedia",         cmd_setdmmedia))   # DM_ALERT_SETTINGS_NOV25
    app.add_handler(CommandHandler("cleardmmedia",       cmd_cleardmmedia))  # DM_ALERT_SETTINGS_NOV25
    app.add_handler(CommandHandler("setkolacceptmedia",   cmd_setkolacceptmedia))
    app.add_handler(CommandHandler("clearkolacceptmedia", cmd_clearkolacceptmedia))
    app.add_handler(CommandHandler("setsubmitconfirmmedia",   cmd_setsubmitconfirmmedia))
    app.add_handler(CommandHandler("clearsubmitconfirmmedia", cmd_clearsubmitconfirmmedia))

    # ── Button wizards + Buy Bots ────────────────────────────────────────────
    app.add_handler(CommandHandler("addmissedcallw",  start_missedcall_wizard))
    app.add_handler(CommandHandler("missedcallw",     start_missedcall_wizard))
    app.add_handler(CommandHandler("fixx",            cmd_fixx))
    app.add_handler(CommandHandler("forcex",          cmd_forcex))  # FORCEX_REGISTER_NOV19
    # 🆘 Problem Fix Center — ek hi solid entry point (buttons + step-by-step)
    app.add_handler(CommandHandler("fix",             cmd_fixpanel))
    app.add_handler(CommandHandler("problem",         cmd_fixpanel))
    app.add_handler(CommandHandler("latemc",          cmd_latemc_wizard))
    app.add_handler(CommandHandler("fixoldcall",      cmd_oldcall_wizard))
    app.add_handler(CommandHandler("rhfix",           cmd_rhfix_wizard))
    app.add_handler(CommandHandler("checkcall",       cmd_checkcall_wizard))
    app.add_handler(CommandHandler("xupdate",         cmd_fixx))
    app.add_handler(CallbackQueryHandler(wizard_callback, pattern=r"^wiz:"), group=-2)
    app.add_handler(ChatMemberHandler(on_bot_added, ChatMemberHandler.MY_CHAT_MEMBER), group=-2)
    app.add_handler(ChatMemberHandler(on_channel_member_update, ChatMemberHandler.CHAT_MEMBER), group=-2)

    # ── Group / lounge kill-switch (must be the very first handler) ──────────
    app.add_handler(TypeHandler(Update, block_non_private), group=-1)
    # ── Force-join gate: no command/button (except /start) without membership ──
    # group=-3 so it runs BEFORE the -2 callback handlers (wizard / buybot),
    # otherwise those buttons bypass the gate completely.
    app.add_handler(TypeHandler(Update, force_join_gate), group=-3)
    logger.info("FORCE-JOIN GATE v2 (strict) active -> %s", TARGET_CHANNEL)

    # General messages (private chats only)
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.VIDEO | filters.ANIMATION
         | filters.Document.ALL) & filters.ChatType.PRIVATE,
        handle_message))

    # CA paste in groups (bot admin) -> TOKEN's DATA card
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS,
        on_ca_group_text))

    # Jobs
    app.job_queue.run_repeating(scan_job,            interval=max(1, int(os.environ.get("SCAN_INTERVAL_SECONDS", "2") or 2)), first=5,
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 1})
    app.job_queue.run_repeating(monitoring_job,      interval=max(1, int(os.environ.get("MONITOR_INTERVAL_SECONDS", "2") or 2)), first=15,
                                name="monitoring_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})  # MON_MISFIRE_NOV19 real-time: bulk DexScreener refresh + milestone alerts
    # Fast lane: special/priority KOL channels checked every second on their own
    # schedule so their calls never queue behind the full tracking list.
    app.job_queue.run_repeating(monitoring_job,      interval=1,         first=16,
                                data="priority", name="priority_monitoring_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})  # MON_MISFIRE_NOV19
    # Outer safety net: catches the bulk lane getting permanently wedged
    # (APScheduler "maximum number of running instances reached" with zero
    # successful ticks) — a state the in-body 45s timeout cannot always clear.
    # Runs on its own schedule, independent of the bulk lane, so it keeps
    # ticking even while the bulk lane is stuck.
    app.job_queue.run_repeating(_bulk_lane_watchdog_job, interval=10, first=35,
                                name="bulk_lane_watchdog_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 5})
    app.job_queue.run_repeating(pending_media_job,   interval=15,        first=25)   # release held X alerts once media is uploaded
    # DIPBOT_HANDOFF_NOV26: pending_dip_media_job band hai (dip retry ab dipbot karta hai).
    app.job_queue.run_repeating(champion_prerender_job, interval=60,     first=30)   # pre-render champion video bases for calls near a video level  # CHAMPION_VIDEO_FINAL_NOV10  # CPU_FIX_NOV23: 15s -> 60s, a call needs minutes to travel 80% -> 100% of a level
    app.job_queue.run_repeating(check_group_2x_job, interval=60,        first=60,
                                name="group_2x_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 5})   # group CA 2X alerts (Nov 8)
    app.job_queue.run_repeating(ath_backfill_job,    interval=15,        first=30)   # real ATH recovery + missed-X alerts from candle highs
    app.job_queue.run_repeating(tracked_calls_cleanup_job, interval=300, first=90,   # har 5 min: drop rugged calls older than RUGGED_CALL_MAX_AGE_HOURS
                                name="tracked_calls_cleanup_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})
    app.job_queue.run_repeating(tracked_calls_30min_backup, interval=1800, first=120,   # har 30 min: tracked_calls.json ki backup (record-protection, 2026-11-09)
                                name="tracked_calls_30min_backup",
                                job_kwargs={"misfire_grace_time": 300})
    app.job_queue.run_repeating(tracked_calls_daily_backup, interval=86400, first=300,   # roz: tracked_calls.json ki daily backup (safety net — record kabhi lose na ho)
                                name="tracked_calls_daily_backup",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 60})
    app.job_queue.run_repeating(hot_streak_resolve_job, interval=45, first=40,   # hot-streak: settle dead pending calls + fire due streak alerts
                                name="hot_streak_resolve_job")

    app.job_queue.run_repeating(leaderboard_job,     interval=max(5, int(os.environ.get("LEADERBOARD_INTERVAL_SECONDS", "20") or 20)), first=45, job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 60})  # LB_MISFIRE_NOV18: grace 60s so a busy event loop no longer skips the run -- slowed from 5s: frequent edits were flooding the shared userbot connection
    app.job_queue.run_repeating(champions_job,       interval=max(5, int(os.environ.get("CHAMPIONS_INTERVAL_SECONDS", "20") or 20)), first=50, job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 60})  # LB_MISFIRE_NOV18: grace 60s so a busy event loop no longer skips the run -- slowed from 5s: frequent edits were flooding the shared userbot connection
    app.job_queue.run_repeating(champion_rankup_job, interval=20, first=20,
                                name="champion_rankup_job",
                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 5})
    app.job_queue.run_repeating(channel_meta_job,    interval=600, first=90)   # subscriber counts + avatars for the website — every 10 min, paced 0.3s/channel
    # trending_job (Dexscreener Trending post) REMOVED permanently — owner request.
    # trending2_job (posts 3560+3562, Dexscreener trend lists) DISABLED — owner
    # request to cut bot load. Re-enable this line if the feature is needed again.
    # app.job_queue.run_repeating(trending2_job,        interval=120,       first=90)
    app.job_queue.run_repeating(backup_job,          interval=int(os.environ.get("BACKUP_INTERVAL_SECONDS", "10800") or 10800), first=60)   # har 3 ghante Telegram backup (env se badal sakte ho)
    app.job_queue.run_repeating(ps_watch_job,         interval=180,       first=120)  # PinkSale: presale end → live X tracking
    app.add_handler(CommandHandler("checkdeleted", cmd_checkdeleted))
    app.job_queue.run_repeating(deleted_posts_sweep_job, interval=300, first=60,  # SWEEP_INTERVAL_300_DEC01   # backstop: detect deleted caller posts even if the realtime event is missed
                                name="deleted_posts_sweep_job")
    app.job_queue.run_repeating(userbot_watchdog_job, interval=45,        first=45)   # har 45s: userbot alive check + auto-reconnect (backstop for the immediate _kick_userbot_reconnect)
    app.job_queue.run_repeating(dipbot_import_job, interval=2, first=5)  # DIP_IMPORT_INTERVAL_DEC02: 1s -> 2s. A media send takes 1-3s, so the 1s tick always overran and the next run was skipped ('maximum number of running instances reached'). 2s still keeps dip alerts fast and the skip rate collapses.
    app.job_queue.run_repeating(monbot_import_job, interval=2, first=5)  # OUTBOX_INTERVAL_DEC04: 1s -> 2s, run overran its own tick so seals/alerts were skipped  # MONBOT_MODE_NOV24: monbot ki milestones import karo + X alert post karo (1s: local file read cheap hai, X alert fast rehta hai)
    app.job_queue.run_repeating(xalert_outbox_job, interval=2, first=5)  # OUTBOX_INTERVAL_DEC04: 1s -> 2s, run overran its own tick so seals piled up and xalertbot seal-ack timed out  # XALERTBOT_HANDOFF_NOV26: xalertbot ke outbox records apply karo (seals/posts/points, 1s)
    app.job_queue.run_repeating(dropbot_import_job, interval=10, first=20)  # DROPBOT_MODE_NOV24: dropbot ki calls import karo (X alerts ke liye)

    # Startup: notify owner if userbot not connected
    async def _startup_notify(app_ref):
        global BOT_READY, STARTUP_STAGE
        # Redeploy protection: until the startup pre-scan finishes, ONLY posts
        # published after this boot are processed. Purani posts sirf 'seen' mark
        # hoti hain — koi purana record dobara post nahi hota.
        BOT_READY = False
        STARTUP_STAGE = "initializing userbot"

        async def _step(name, coro, timeout):
            try:
                return await asyncio.wait_for(coro, timeout=timeout)
            except asyncio.TimeoutError:
                logger.warning(f"Startup step '{name}' timed out after {timeout}s — continuing")
            except Exception as e_step:
                logger.warning(f"Startup step '{name}' failed: {type(e_step).__name__}: {e_step}")
            return None

        await _step("init_userbot", init_userbot(), 120)

        # Register live events before slower restore/catch-up work. This closes
        # the startup window in which fresh calls used to be missed.
        STARTUP_STAGE = "enabling realtime"
        await _step("realtime_monitoring", setup_realtime_monitoring(app_ref.bot),
                    int(os.environ.get("RT_SETUP_TIMEOUT", "300") or 300))

        # Railway ke liye: startup pe Telegram backup se data restore karo
        if userbot_client:
            STARTUP_STAGE = "restoring data"
            await _step("restore_data", restore_data_from_telegram(userbot_client), 120)
            # Silently pre-mark already-passed milestones so monitoring_job
            # does NOT fire duplicate alerts on first run after restart.
            await _step("silent_catchup", _silent_catchup_milestones(), 120)

        # Mark only genuinely old posts as seen. Recent unseen posts must flow
        # through scan_job, otherwise calls made during a restart are skipped.
        async def _prescan_all():
            all_channels = load_channels()
            if not all_channels:
                return
            logger.info(f"Startup pre-scan: marking current posts as seen for {len(all_channels)} channel(s)...")
            sem_pre = asyncio.Semaphore(8)

            async def _preseen(ch):
                async with sem_pre:
                    try:
                        # OWNER FIX (2026-09-19, casinoinsiderhere/1099 incident):
                        # this pre-scan runs BEFORE any post ever reaches
                        # process_new_call, so marking a special channel's old
                        # posts as "seen" here silently killed them no matter
                        # what cutoff process_new_call itself used. Special
                        # channels are now skipped entirely in this pre-scan —
                        # their backlog flows through to scan_job/
                        # process_new_call instead, which now has no age
                        # cutoff for special channels either, so a real call
                        # always gets alerted regardless of how long the bot
                        # was down for.
                        special_set = set(load_special_channels())
                        if ch.lower() in special_set:
                            return
                        posts = await asyncio.wait_for(fetch_channel_posts(ch), timeout=30)
                        mins = float(os.environ.get("CALL_CATCHUP_MINUTES", "30") or 30)
                        cutoff = time.time() - max(60.0, mins * 60)
                        for post in posts:
                            try:
                                post_ts = datetime.fromisoformat(
                                    str(post.get("date") or "").replace("Z", "+00:00")).timestamp()
                            except (TypeError, ValueError):
                                post_ts = 0
                            if post_ts and post_ts < cutoff:
                                seen_message_ids[ch.lower()].add(str(post["id"]))
                    except Exception as e_scan:
                        logger.warning(f"Pre-scan failed for @{ch}: {e_scan}")

            await asyncio.gather(*[_preseen(ch) for ch in all_channels])
            _save_seen()
            logger.info("✅ Startup pre-scan complete — old post flooding prevented")

        STARTUP_STAGE = "pre-scanning"
        await _step("pre_scan", _prescan_all(), 150)

        # From this second on, only genuinely NEW posts are tracked.
        BOT_READY = True
        STARTUP_STAGE = "ready"
        logger.info("🟢 BOT_READY — realtime call tracking active")
        asyncio.create_task(_prewarm_media_cache(app_ref.bot))
        # USERBOT2_OFF_NOV25: do not start userbot 2 when disabled (dropbot owns it).
        import os as _os_ub2off
        if _os_ub2off.environ.get("DISABLE_USERBOT2", "").strip() != "1":
            asyncio.create_task(_start_second_userbot(app_ref.bot))

        # Start session web generator on port 3002 (proxied via api-server at /api/session)
        try:
            import importlib.util as _ilu
            _sw_spec = _ilu.spec_from_file_location("session_web", "session_web.py")
            _sw = _ilu.module_from_spec(_sw_spec)
            import os as _os
            _os.environ.setdefault("SESSION_BASE", "/api/session")
            _sw_spec.loader.exec_module(_sw)
            from aiohttp import web as _aio_web
            _runner = _aio_web.AppRunner(_sw.app)
            await _runner.setup()
            _site = _aio_web.TCPSite(_runner, "0.0.0.0", 3002)
            await _site.start()
            logger.info("✅ Session web generator started on :3002 → /api/session")
        except Exception as _e_sw:
            logger.warning(f"Session web server failed to start: {_e_sw}")

        # WIZRAD public data API — powers the website's leaderboard/new-listings/
        # twitter cards. Isolated try/except: if it fails, the bot itself is
        # completely unaffected and keeps running as before.
        try:
            import importlib.util as _ilu2
            _api_spec = _ilu2.spec_from_file_location("api_server", "api_server.py")
            _api_mod  = _ilu2.module_from_spec(_api_spec)
            _api_spec.loader.exec_module(_api_mod)
            await _api_mod.start_api_server()
            logger.info("✅ WIZRAD public API started on :8085")
        except Exception as _e_api:
            logger.warning(f"WIZRAD API server failed to start: {_e_api}")


        if not userbot_client and OWNER_ID:
            try:
                await app_ref.bot.send_message(
                    OWNER_ID,
                    "⚠️ <b>Userbot connect nahi hua!</b>\n\n"
                    "Premium emojis kaam nahi karein ge jab tak userbot connect na ho.\n\n"
                    "👉 <b>/userbotlogin</b> bhejo — OTP aayega, enter karo, done!\n\n"
                    "Session ek baar set hone ke baad automatically save ho jaayegi.",
                    parse_mode="HTML"
                )
            except Exception: pass
        elif userbot_client and OWNER_ID:
            try:
                me = await userbot_client.get_me()
                await app_ref.bot.send_message(
                    OWNER_ID,
                    f"✅ <b>Bot started!</b>\nUserbot: @{me.username} connected. Premium emojis ready.",
                    parse_mode="HTML"
                )
            except Exception: pass

    # IMPORTANT: do NOT overwrite the builder's post_init — chain both, otherwise
    # the command menu / seeding step silently never runs.
    async def _background_startup(app_ref):
        global BOT_READY, STARTUP_STAGE
        try:
            await _startup_notify(app_ref)
        except Exception as e:
            BOT_READY = True
            STARTUP_STAGE = f"degraded: {type(e).__name__}"
            logger.error(f"background startup failed: {type(e).__name__}: {e}")

    async def _combined_post_init(app_ref):
        try:
            await post_init(app_ref)
        except Exception as e:
            logger.error(f"post_init failed: {e}")
        # Telegram polling must start immediately. Restore, pre-scan and Telethon
        # setup can take minutes on a cold Railway deploy, so never await them here.
        asyncio.create_task(_background_startup(app_ref), name="wizard-background-startup")
        logger.info("✅ Command polling released; background startup continues separately")

    app.post_init = _combined_post_init

    async def _final_backup_on_stop(app_ref):
        # Redeploy sends SIGTERM -> PTB calls post_stop while the bot HTTP client is still
        # open. One last Telegram backup so the next start never restores stale state.
        try:
            await asyncio.wait_for(backup_data_to_telegram(app_ref.bot), timeout=8)
            logger.info("✅ Final backup sent on shutdown")
        except Exception as e:
            logger.warning(f"final backup on shutdown failed: {type(e).__name__}: {e}")
    app.post_stop = _final_backup_on_stop
    app.add_error_handler(_global_error_handler)

    logger.info(f"✅ WIZARD SCAN Bot starting — Owner: {OWNER_ID}")
    logger.info("🏷 CODE VERSION: 2026-10-11-rtcover-nofloodpoll-prewarm-captionfix (if you see this line, the NEW bot.py is running)")
    # Resilient polling: transient Telegram/network failures must not end the
    # process, otherwise Railway counts it as a crash and restart-loops.
    backoff = 5
    while True:
        try:
            app.run_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=True,
                close_loop=False,
            )
            break  # clean shutdown
        except (KeyboardInterrupt, SystemExit):
            break
        except Exception as e:
            logger.error(f"Polling crashed: {type(e).__name__}: {e} — restarting in {backoff}s")
            time.sleep(backoff)
            backoff = min(backoff * 2, 300)

# FWATCH_NOV17
# OH_CLEAN_NOV17
# GROUP_CA_SUPERGROUP_NOV17
# ADMIN_USERNAME_NOV17
