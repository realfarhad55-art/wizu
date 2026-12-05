#!/usr/bin/env python3
"""Add /fixoldcall wizard to WizardScan (wizu) - FIXOLDCALL_NOV18.

Purani call jo bot ne dobara galat MC se track ki (record loss ke baad
re-post / chart update ko nayi call samajh kar), usay original post +
asli call MC se theek karne ka wizard.

Flow: /fixoldcall -> original post link -> CA -> asli call MC ->
ATH (bot khud nikaal kar dikhata hai, galat ho to theek karo) ->
confirm (original link, chain, call MC, ATH, total X, post hone wala
last X alert) -> fix: original post call ban jati hai, baad wali post
hat jati hai, points dobara, last X alert post hoti hai.

Patches /opt/bot/runtime.py (wizard) + /opt/bot/commands.py (Fix Center
tutorial list). Idempotent, fail-safe on anchor mismatch, .bak backup.

Usage: python3 apply_fixoldcall_nov18.py [/opt/bot]
"""
import sys, os

MARKER = "FIXOLDCALL_NOV18"


def patch(path, edits, marker_check):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if marker_check in src:
        print(f"SKIP {path}: {MARKER} pehle se hai")
        return True
    for old, new in edits:
        if old not in src:
            print(f"ANCHOR NAHI MILA, ruk gaya: {old[:120]!r}")
            return False
        src = src.replace(old, new, 1)
    bak = path + ".bak_fixoldcall_nov18"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(open(path, encoding="utf-8").read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"OK {path} (backup: {os.path.basename(bak)})")
    return True


# ── runtime.py edits ─────────────────────────────────────────────────

E1A_OLD = 'LATEMC_STEPS     = ["channel", "ca", "entry_mc", "ath_mc", "x", "confirm"]'
E1A_NEW = E1A_OLD + '\nOLDCALL_STEPS    = ["post", "ca", "entry_mc", "ath_mc", "confirm"]  # FIXOLDCALL_NOV18'

E1B_OLD = '              "latemc": LATEMC_STEPS, "freeze": FREEZE_STEPS, "xcheck": XCHECK_STEPS,'
E1B_NEW = '              "latemc": LATEMC_STEPS, "oldcall": OLDCALL_STEPS, "freeze": FREEZE_STEPS, "xcheck": XCHECK_STEPS,'

E2_OLD = '''                    _wiz_kb([("✅ Fix Karo", "__confirm")], per_row=1))

    if flow == "freeze":'''

E2_NEW = r'''                    _wiz_kb([("✅ Fix Karo", "__confirm")], per_row=1))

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

    if flow == "freeze":'''

E3_OLD = '''    if flow == "rhfix":
        if step == "post":
            found = _rhfix_find_call(text)'''

E3_NEW = r'''    if flow == "oldcall":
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
            found = _rhfix_find_call(text)'''

E4_OLD = '''        elif flow == "rhfix":
            await _run_rhfix(update, context, query.message, data)'''

E4_NEW = E4_OLD + '''
        elif flow == "oldcall":
            await _run_oldcall(update, context, query.message, data)'''

E5_OLD = '''@owner_only
async def cmd_latemc_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Button wizard: late-tracked call ka asli entry MC set karo."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "latemc", "channel", {})'''

E5_NEW = E5_OLD + '''


@owner_only
async def cmd_oldcall_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Button wizard: purani call jo bot ne dobara galat MC se track ki,
    usay original post + asli call MC se theek karo."""
    uid = update.effective_user.id
    await _wiz_goto(update.message, uid, "oldcall", "post", {})'''

E7_OLD = '''    app.add_handler(CommandHandler("latemc",          cmd_latemc_wizard))
    app.add_handler(CommandHandler("rhfix",           cmd_rhfix_wizard))'''

E7_NEW = '''    app.add_handler(CommandHandler("latemc",          cmd_latemc_wizard))
    app.add_handler(CommandHandler("fixoldcall",      cmd_oldcall_wizard))
    app.add_handler(CommandHandler("rhfix",           cmd_rhfix_wizard))'''

# ── commands.py edit (Fix Center tutorial list) ────────────────────────

E8_OLD = """        ('rhfix', 'RH chain call ka galat MC ya X fix karne ka wizard kholo.\\nUsage: /rhfix'),"""

E8_NEW = E8_OLD + """
        ('fixoldcall', 'Purani call jo bot ne dobara galat MC se track ki, usay original post + asli call MC se theek karo. Wizard step by step poochega, ATH/X dikhayega, last X alert post karega.\\nUsage: /fixoldcall'),"""

E6_OLD = "    await cmd_fixmc(_wiz_shim(update, target_msg), _ArgCtx(context.bot, args))\n"

E6_NEW = r'''    await cmd_fixmc(_wiz_shim(update, target_msg), _ArgCtx(context.bot, args))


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
    new_ms = milestones_for_ratio(ratio)
    missing = [m for m in new_ms if m not in old_ms]
    top = max(missing) if missing else None
    for ms in sorted(new_ms):
        if ms == top:
            continue
        sent_milestones[call_key].add(ms)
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
                sent_milestones[call_key].add(top)
                try:
                    await award_points_for_milestone(channel, call_key, top)
                except Exception:
                    pass
                posted_note = (f"{top}X alert posted" if res != "silent"
                               else f"{top}X recorded only (media nahi set / champion rule)")
            else:
                posted_note = f"{top}X alert send nahi hua (send fail) - /fixx se dobara post kar sakte ho"
        except Exception as e_a:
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
'''


def main():
    botdir = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    rt = os.path.join(botdir, "runtime.py")
    cmds = os.path.join(botdir, "commands.py")
    if not os.path.isfile(rt) or not os.path.isfile(cmds):
        print(f"runtime.py ya commands.py nahi mili: {botdir}")
        return 1
    rt_edits = [
        (E1A_OLD, E1A_NEW),
        (E1B_OLD, E1B_NEW),
        (E2_OLD, E2_NEW),
        (E3_OLD, E3_NEW),
        (E4_OLD, E4_NEW),
        (E5_OLD, E5_NEW),
        (E6_OLD, E6_NEW),
        (E7_OLD, E7_NEW),
    ]
    if not patch(rt, rt_edits, "OLDCALL_STEPS"):
        return 1
    if not patch(cmds, [(E8_OLD, E8_NEW)], "fixoldcall"):
        return 1
    print("OK: /fixoldcall wizard lag gaya (runtime.py + commands.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
