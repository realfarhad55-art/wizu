#!/usr/bin/env python3
"""Apply the Fix Entry MC feature to skipcall.py (Nov 12 2026, one-time).

Adds an owner-only "Entry MC Fix Karo" button to the Call Fix menu
(ownerhelp -> Call Fix). Flow: owner sends a post link / forward / CA,
bot shows the tracked record (entry MC, ATH, live MC, sent milestones,
points), owner sends the correct entry MC, bot shows a confirm summary
(old -> new entry, old -> new X, milestones, points change, which alert
will post), owner confirms, bot fixes the record (entry + peak ratio +
sent milestones + points for THIS call only) and posts the latest X alert
(highest reached milestone not already posted).

Safety: owner-only (menu is owner-only; apply path re-checks OWNER_IDS).
No channel post is ever deleted. No other call or channel is touched.
New entry higher than peak MC is rejected. Backup of the 4 data files
(*.bak_entryfix) is taken before writing. All writes go through the
bot's own save functions + flush_all_to_disk. State is in-memory only
(same as skipcall/late flows) so a restart mid-flow loses nothing -
no partial write ever happens.

VPS-ONLY patch, never GitHub. Run from /opt/bot (skipcall.py in cwd).
Idempotent: a 2nd run prints [skip] and exits 0. Fail-safe: if any
anchor is missing (or appears more than once), exits 1 and writes nothing.
Backup: skipcall.py.bak_fixentry (kept if it already exists).
Marker: FIXENTRY_NOV12.
"""
import os
import shutil
import sys

MARKER = "FIXENTRY_NOV12"
TARGET = "skipcall.py"
BACKUP_SUFFIX = ".bak_fixentry"

BLOCK = r'''
# ---------------------------------------------------------------- entry MC fix flow
# FIXENTRY_NOV12: owner button "Entry MC Fix Karo" (Call Fix menu).
# Post link / forward / CA se call dhoondo, record dikhao, sahi entry MC lo,
# confirm karo, phir entry + X + points theek kar ke latest X alert post karo.
# Koi channel post delete nahi hoti, koi aur call/channel nahi chherta.
# State in-memory hai (skipcall jaisi) - bot restart ho to flow khatam, data
# ko kuch nahi hota kyunki likhai sirf Confirm par hoti hai.

_EF_FILES = ["tracked_calls.json", "sent_milestones.json",
             "milestone_posts.json", "channel_points.json"]

def _ef_tier_points(tiers):
    """Call ke tiers ki total points (highest tier only, live rule).
    tiers=[2,10,50] -> 50. tiers=[2,10] -> 25. tiers=[2] -> 10. tiers=[] -> 0."""
    best = 0
    _tiers = _need("POINT_TIERS") or [(50, 50), (10, 25), (2, 10)]
    try:
        for t, p in _tiers:
            if t in (tiers or []) and int(p) > best:
                best = int(p)
    except Exception:
        pass
    return best

def _ef_parse_link(text):
    m = re.search(r"t\.me/([A-Za-z0-9_]+)/(\d+)", text or "")
    if m:
        return m.group(1), int(m.group(2))
    return None, None

def _ef_find_call_by_msg_id(msg_id):
    """WizardScan X-alert post id se call key dhoondo (milestone_posts)."""
    mp = _need("milestone_posts") or {}
    try:
        mid = int(msg_id)
    except Exception:
        return None
    for ck, levels in (mp or {}).items():
        if not isinstance(levels, dict):
            continue
        for _lvl, pid in levels.items():
            try:
                if int(pid) == mid:
                    return ck
            except Exception:
                continue
    return None

def _ef_find_call_by_ca(ca):
    """CA se call key dhoondo (key = f'{channel}_{ca}')."""
    tc = _need("tracked_calls") or {}
    ca_low = (ca or "").strip().lower()
    if not ca_low:
        return None
    for ck in tc.keys():
        try:
            if str(ck).rsplit("_", 1)[-1].lower() == ca_low:
                return ck
        except Exception:
            continue
    return None

async def _ef_fetch_post_ca(channel, msg_id):
    """Userbot se post ka text le kar CA nikaalo (KOL post ya WizardScan
    dropped-call post). Na mile to ''. Pehle userbot, phir 2nd userbot."""
    if not channel or not msg_id:
        return ""
    for _ub_name in ("userbot_client", "userbot_client2"):
        ub = _need(_ub_name)
        if not ub:
            continue
        try:
            ent = await ub.get_entity(channel)
            msgs = await ub.get_messages(ent, ids=int(msg_id))
            txt = getattr(msgs, "text", "") or ""
            ca = _extract_ca(txt) or ""
            if ca:
                return ca
        except Exception as e:
            logger.warning(f"entryfix post fetch fail {channel}/{msg_id} via {_ub_name}: {e}")
            continue
    return ""

async def _ef_resolve_call(text):
    """Post link / forward / CA se call key nikalo.
    Returns (call_key, reason). reason: ok | ca_not_tracked | post_not_found | no_input."""
    ca = _extract_ca(text)
    if ca:
        ck = _ef_find_call_by_ca(ca)
        if ck:
            return ck, "ok"
        return None, "ca_not_tracked"
    ch, mid = _ef_parse_link(text)
    if ch and mid:
        if ch.lower() == "wizardscan":
            ck = _ef_find_call_by_msg_id(mid)
            if ck:
                return ck, "ok"
        ca2 = await _ef_fetch_post_ca(ch, mid)
        if ca2:
            ck = _ef_find_call_by_ca(ca2)
            if ck:
                return ck, "ok"
            return None, "ca_not_tracked"
        return None, "post_not_found"
    return None, "no_input"

def _ef_fmt_list(vals, cap=25):
    """Milestone list ko compact dikhao: [2, 5, 8] -> '2, 5, 8'."""
    try:
        v = sorted({int(x) for x in (vals or [])})
    except Exception:
        return "koi nahi"
    if not v:
        return "koi nahi"
    if len(v) <= cap:
        return ", ".join(str(x) for x in v)
    return ", ".join(str(x) for x in v[:cap]) + f" ... (+{len(v) - cap} aur)"

async def sc_entryfix_start(update, context):
    st = _sc(context.user_data)
    st.clear()
    st["flow"] = "entryfix"
    st["step"] = "link"
    kb = _back_kb("sc:menu")
    await _send_step(update, context,
        "📝 <b>Entry MC Fix</b>\n\n"
        "Jis call ki entry galat hai, us ki <b>post ka link</b> bhejo.\n"
        "Example: <code>https://t.me/WizardScan/114218</code>\n\n"
        "Ya post <b>forward</b> kar do, ya seedha <b>CA</b> bhej do.\n\n"
        "Bot record dikhayega, phir tum sahi entry MC bata dena.",
        kb)

async def _entryfix_text(update, context, st, step, text):
    if step == "link":
        await _send_step(update, context, "⏳ Post dhoond raha hoon...", _back_kb("sc:menu"))
        ck, reason = await _ef_resolve_call(text)
        if not ck:
            if reason == "ca_not_tracked":
                st["step"] = "ca"
                await _send_step(update, context,
                    "⚠️ Ye CA bot ke record me nahi hai (call track nahi hui).\n\n"
                    "Koi aur <b>CA</b> do, ya sahi post ka link bhejo.",
                    _back_kb("sc:menu"))
            elif reason == "post_not_found":
                st["step"] = "ca"
                await _send_step(update, context,
                    "⚠️ Post se CA nahi mila (post nahi mili ya userbot ne nahi di).\n\n"
                    "Token ka <b>CA</b> seedha bhej do.",
                    _back_kb("sc:menu"))
            else:
                await _send_step(update, context,
                    "⚠️ Samajh nahi aaya. Post ka link, forward, ya CA bhejo.\n"
                    "Example: <code>https://t.me/WizardScan/114218</code>",
                    _back_kb("sc:menu"))
            return True
        await _entryfix_show(update, context, st, ck)
        return True
    if step == "ca":
        ca = _extract_ca(text) or text.strip()
        if len(ca) < 32:
            await _send_step(update, context,
                "⚠️ Ye CA nahi lag raha. Poora CA dobara do.", _back_kb("sc:menu"))
            return True
        ck = _ef_find_call_by_ca(ca)
        if not ck:
            await _send_step(update, context,
                "⚠️ Ye CA bot ke record me nahi hai (call track nahi hui).\n\n"
                "Koi aur <b>CA</b> do.",
                _back_kb("sc:menu"))
            return True
        await _entryfix_show(update, context, st, ck)
        return True
    if step == "entry":
        return await _entryfix_new_entry(update, context, st, text)
    if step == "confirm":
        ct = st.get("confirm_text") or ""
        kb = _kb([
            [_btn("✅ Confirm Karo", "sc:ef_confirm")],
            [_btn("❌ Cancel", "sc:ef_cancel")],
        ])
        await _send_step(update, context,
            (ct + "\n\nConfirm ya Cancel dabao.") if ct else
            "Confirm ya Cancel dabao.",
            kb)
        return True
    return True

async def _entryfix_show(update, context, st, call_key):
    tc = _need("tracked_calls") or {}
    call = tc.get(call_key)
    if not call:
        await _send_step(update, context,
            "⚠️ Call record nahi mila. Dobara shuru karo.", _back_kb("sc:menu"))
        return
    channel = (call.get("channel") or "").lstrip("@")
    ca = call.get("ca") or ""
    chain = (call.get("chain") or "SOL").upper()
    symbol = (call.get("symbol") or "UNKNOWN").upper()
    old_entry = float(call.get("entry_mc") or 0)
    peak_mc = float(call.get("peak_mc") or 0)
    old_peak = float(call.get("peak_ratio") or 0)
    live_mc = 0.0
    fetch = _need("fetch_dexscreener")
    if fetch and ca:
        try:
            dex = await asyncio.wait_for(fetch(ca), timeout=10)
            if dex:
                live_mc = float((dex or {}).get("mcap") or 0)
        except Exception as e:
            logger.warning(f"entryfix live mc fail {ca[:12]}: {e}")
            live_mc = 0.0
    sm = _need("sent_milestones") or {}
    try:
        sent = sorted({int(x) for x in (sm.get(call_key) or [])})
    except Exception:
        sent = []
    pts = 0
    tiers = []
    try:
        _gcp = _need("get_channel_points")
        if _gcp:
            pts = int(_gcp(channel) or 0)
        _lcp = _need("load_channel_points")
        if _lcp:
            _pd = _lcp() or {}
            _ent = _pd.get((channel or "").lower(), {}) or {}
            tiers = list((_ent.get("awarded_tiers") or {}).get(call_key, []))
    except Exception:
        pass
    st["call_key"] = call_key
    st["channel"] = channel
    st["ca"] = ca
    st["chain"] = chain
    st["symbol"] = symbol
    st["old_entry_mc"] = old_entry
    st["old_entry_price"] = float(call.get("entry_price") or 0)
    st["peak_mc"] = peak_mc
    st["old_peak_ratio"] = old_peak
    st["live_mc"] = live_mc
    st["old_tiers"] = tiers
    st["old_points"] = pts
    st["sent_ms"] = sent
    st["step"] = "entry"
    ca_short = (ca[:8] + "..." + ca[-6:]) if len(ca) > 16 else ca
    live_txt = _fmt_mc(live_mc) if live_mc > 0 else "nahi mili"
    await _send_step(update, context,
        f"📝 <b>Entry MC Fix</b> - record mil gaya:\n\n"
        f"🪙 <b>${html.escape(symbol)}</b> · @{html.escape(channel)} ({html.escape(chain)})\n"
        f"CA: <code>{html.escape(ca_short)}</code>\n\n"
        f"📌 Entry MC (tracked): <b>{_fmt_mc(old_entry)}</b> (src: {html.escape(str(call.get('entry_src') or '?'))})\n"
        f"📈 ATH / Peak MC: <b>{_fmt_mc(peak_mc)}</b> = <b>{_fmt_x(old_peak)}</b>\n"
        f"📊 Live MC abhi: <b>{live_txt}</b>\n"
        f"🏅 Sent milestones: <b>{_ef_fmt_list(sent)}</b>\n"
        f"⭐ Channel points: <b>{pts}</b> (is call ke tiers: {tiers if tiers else 'koi nahi'})\n\n"
        "<b>Sahi entry MC kya hai?</b>\n"
        "Sirf number bhejo, jaise <code>5000</code> ya <code>5K</code>.",
        _back_kb("sc:menu"))

async def _entryfix_new_entry(update, context, st, text):
    mc = _parse_mc(text)
    old_entry = float(st.get("old_entry_mc") or 0)
    peak_mc = float(st.get("peak_mc") or 0)
    if mc <= 0:
        await _send_step(update, context,
            "⚠️ MC samajh nahi aayi. Aise likho: <code>5000</code> ya <code>5K</code> ya <code>1.2M</code>",
            _back_kb("sc:menu"))
        return True
    if old_entry > 0 and abs(mc - old_entry) < 1e-9:
        _reset(context.user_data)
        await context.bot.send_message(update.effective_chat.id,
            f"✅ Entry pehle se hi theek hai (<b>{_fmt_mc(old_entry)}</b>). Kuch change nahi kia.",
            parse_mode="HTML")
        return True
    if peak_mc > 0 and mc > peak_mc:
        await _send_step(update, context,
            f"⚠️ Ye entry (<b>{_fmt_mc(mc)}</b>) peak MC (<b>{_fmt_mc(peak_mc)}</b>) se zyada hai - aisa ho nahi sakta.\n\n"
            "Sahi entry dobara do.",
            _back_kb("sc:menu"))
        return True
    new_peak = round((peak_mc / mc), 4) if (peak_mc > 0 and mc > 0) else 0.0
    get_mil = _need("get_milestones")
    milestones = get_mil() if get_mil else [2, 3, 4, 5, 6, 7, 8, 9, 10]
    reached = [m for m in milestones if m <= new_peak]
    postable = list(milestones)
    is_champ = False
    _badge_fn = _need("_get_kol_badge")
    if _badge_fn:
        try:
            _bd = _badge_fn(st.get("channel") or "")
            if _bd and _bd.get("type") == "champions":
                is_champ = True
                _cm = _need("CHAMPION_MILESTONES")
                if _cm:
                    postable = list(_cm)
        except Exception:
            pass
    mp = _need("milestone_posts") or {}
    posted = set()
    for _k in ((mp.get(st.get("call_key"), {}) or {}).keys()):
        try:
            posted.add(int(_k))
        except Exception:
            continue
    unposted = [m for m in reached if m in postable and m not in posted]
    alert_x = max(unposted) if unposted else 0
    _tiers_all = _need("POINT_TIERS") or [(50, 50), (10, 25), (2, 10)]
    new_tiers = sorted([t for t, _p in _tiers_all if t <= new_peak])
    old_tiers = list(st.get("old_tiers") or [])
    old_contrib = _ef_tier_points(old_tiers)
    new_contrib = _ef_tier_points(new_tiers)
    pts_delta = new_contrib - old_contrib
    old_points = int(st.get("old_points") or 0)
    new_points = max(0, old_points + pts_delta)
    old_sent = list(st.get("sent_ms") or [])
    added = [m for m in reached if m not in set(old_sent)]
    removed = [m for m in old_sent if m not in set(reached)]
    st["new_entry_mc"] = mc
    st["new_peak_ratio"] = new_peak
    st["reached"] = reached
    st["alert_x"] = alert_x
    st["new_tiers"] = new_tiers
    st["pts_delta"] = pts_delta
    st["new_points"] = new_points
    st["is_champ"] = is_champ
    st["step"] = "confirm"
    if added and removed:
        ms_txt = f"<b>{len(old_sent)}</b> → <b>{len(reached)}</b> ({len(added)} naye, {len(removed)} hatenge)"
    elif added:
        ms_txt = f"<b>{len(old_sent)}</b> → <b>{len(reached)}</b> ({len(added)} naye add honge)"
    elif removed:
        ms_txt = f"<b>{len(old_sent)}</b> → <b>{len(reached)}</b> ({len(removed)} hatenge)"
    else:
        ms_txt = f"<b>{len(reached)}</b> (koi change nahi)"
    if alert_x and alert_x >= 2:
        alert_txt = f"📣 Alert: <b>{_fmt_x(alert_x)}</b> post hogi (sab se upar wali nayi)."
    elif reached:
        alert_txt = "📣 Alert: koi nayi nahi - jo milestones reach hue wo pehle se post ho chuke hain."
    else:
        alert_txt = "📣 Alert: koi nahi - is call ne 2x kabhi nahi mara."
    if pts_delta > 0:
        pts_txt = f"⭐ Points: <b>{old_points}</b> → <b>{new_points}</b> (+{pts_delta})"
    elif pts_delta < 0:
        pts_txt = f"⭐ Points: <b>{old_points}</b> → <b>{new_points}</b> ({pts_delta})"
    else:
        pts_txt = f"⭐ Points: <b>{old_points}</b> (koi change nahi)"
    summary = (
        "📝 <b>Entry MC Fix</b> - confirm karo:\n\n"
        f"@{html.escape(st.get('channel') or '')} · <b>${html.escape(st.get('symbol') or '')}</b> ({html.escape(st.get('chain') or '')})\n\n"
        f"Entry: <b>{_fmt_mc(old_entry)}</b> → <b>{_fmt_mc(mc)}</b>\n"
        f"Peak: <b>{_fmt_mc(peak_mc)}</b> = <b>{_fmt_x(float(st.get('old_peak_ratio') or 0))}</b> → <b>{_fmt_x(new_peak)}</b>\n"
        f"Milestones: {ms_txt}\n"
        f"{pts_txt}\n"
        f"{alert_txt}\n\n"
        "Confirm karo?"
    )
    st["confirm_text"] = summary
    kb = _kb([
        [_btn("✅ Confirm Karo", "sc:ef_confirm")],
        [_btn("❌ Cancel", "sc:ef_cancel")],
    ])
    await _send_step(update, context, summary, kb)
    return True

async def _entryfix_apply(update, context):
    ud = context.user_data
    st = _sc(ud)
    try:
        _uid = update.effective_user.id if update.effective_user else None
        _is_owner = _need("is_admin_or_owner")
        if _is_owner:
            if not _is_owner(_uid):
                _reset(ud)
                return
        else:
            _oids = _need("OWNER_IDS") or []
            if _uid not in _oids:
                _reset(ud)
                return
    except Exception:
        pass
    call_key = st.get("call_key") or ""
    new_entry = float(st.get("new_entry_mc") or 0)
    if not call_key or new_entry <= 0:
        await _send_step(update, context, "⚠️ Data adhoora hai. Dobara shuru karo.", _back_kb("sc:menu"))
        return
    tc = _need("tracked_calls") or {}
    call = tc.get(call_key)
    if not call:
        _reset(ud)
        await context.bot.send_message(update.effective_chat.id,
            "⚠️ Call record ab nahi mila (delete ho gaya ho ga). Kuch change nahi hua.",
            parse_mode="HTML")
        return
    old_entry = float(call.get("entry_mc") or 0)
    if abs(old_entry - float(st.get("old_entry_mc") or 0)) > 1e-9:
        _reset(ud)
        await context.bot.send_message(update.effective_chat.id,
            "⚠️ Record badal gaya tha (entry ab pehle jaisi nahi). Dobara shuru karo.",
            parse_mode="HTML")
        return
    peak_mc = float(call.get("peak_mc") or 0)
    if peak_mc > 0 and new_entry > peak_mc:
        _reset(ud)
        await context.bot.send_message(update.effective_chat.id,
            "⚠️ Nayi entry peak MC se zyada hai. Kuch change nahi hua.",
            parse_mode="HTML")
        return
    await _send_step(update, context,
        "⏳ Entry theek ho rahi hai - record, points aur alert...", None)
    ok, detail = await _ef_do_fix(context, st, call)
    _reset(ud)
    if ok:
        await context.bot.send_message(update.effective_chat.id, detail, parse_mode="HTML")
    else:
        await context.bot.send_message(update.effective_chat.id,
            f"⚠️ Fix karte waqt masla aaya: {html.escape(str(detail))}\nLog check karo ya dobara try karo.",
            parse_mode="HTML")

def _ef_backup_data_files():
    """4 data files ko *.bak_entryfix par copy karo (pehle se ho to chhoro).
    Pehle flush karo taake disk par fresh state ho. Returns True/False."""
    import shutil as _shutil
    import os as _os
    _flush = _need("flush_all_to_disk")
    if _flush:
        try:
            _flush()
        except Exception:
            pass
    _dp = _need("_dp")
    ok = True
    for _name in _EF_FILES:
        _src = None
        try:
            if _dp:
                _cand = _dp(_name)
                if _cand and _os.path.exists(_cand):
                    _src = _cand
            if not _src:
                for _cand in (os.path.join("data", _name), os.path.join("/opt/bot/data", _name)):
                    if _os.path.exists(_cand):
                        _src = _cand
                        break
        except Exception:
            _src = None
        if not _src:
            continue
        try:
            _bak = _src + ".bak_entryfix"
            if not _os.path.exists(_bak):
                _shutil.copy2(_src, _bak)
        except Exception as _e:
            logger.warning(f"entryfix backup fail {_name}: {_e}")
            ok = False
    return ok

async def _ef_do_fix(context, st, call):
    """Entry + milestones + points theek karo, phir latest X alert post karo.
    Returns (ok, owner_message_html)."""
    call_key = st.get("call_key") or ""
    channel = (st.get("channel") or "").lstrip("@")
    ca = st.get("ca") or ""
    chain = (st.get("chain") or "SOL").upper()
    symbol = (st.get("symbol") or "UNKNOWN").upper()
    old_entry = float(st.get("old_entry_mc") or 0)
    old_price = float(st.get("old_entry_price") or 0)
    peak_mc = float(st.get("peak_mc") or 0)
    new_entry = float(st.get("new_entry_mc") or 0)
    new_peak = float(st.get("new_peak_ratio") or 0)
    reached = list(st.get("reached") or [])
    alert_x = int(st.get("alert_x") or 0)
    new_tiers = list(st.get("new_tiers") or [])
    old_tiers = list(st.get("old_tiers") or [])
    try:
        _ef_backup_data_files()
        new_price = (old_price * (new_entry / old_entry)) if (old_price and old_entry > 0) else 0.0
        call["entry_mc"] = new_entry
        call["entry_price"] = new_price
        call["entry_fmt"] = _fmt_mc(new_entry)
        call["entry_src"] = "owner_fix"
        call["entry_confirmed"] = True
        call["entry_fix_prev_mc"] = old_entry
        call["entry_fix_at"] = datetime.utcnow().isoformat()
        call["peak_ratio"] = round(new_peak, 4)
        if peak_mc > 0:
            call["peak_mc_fmt"] = _fmt_mc(peak_mc)
        try:
            _lr = float(call.get("last_ratio", 0) or 0)
        except Exception:
            _lr = 0.0
        if _lr > new_peak:
            call["last_ratio"] = round(new_peak, 4)
        sm = _need("sent_milestones")
        if sm is not None:
            _old_sent = set()
            try:
                _old_sent = {int(x) for x in (sm.get(call_key) or [])}
            except Exception:
                _old_sent = set()
            _new_sent = {m for m in (_old_sent | set(reached)) if m <= new_peak}
            sm[call_key] = _new_sent
        pts_delta = 0
        _new_set = set(new_tiers)
        _old_set = set(old_tiers)
        if _new_set != _old_set:
            if _new_set >= _old_set:
                _ap = _need("award_points_for_milestone")
                if _ap:
                    for _t in sorted(_new_set - _old_set):
                        try:
                            _got = await _ap(channel, call_key, _t)
                            pts_delta += int(_got or 0)
                        except Exception as _e:
                            logger.warning(f"entryfix award fail tier {_t}: {_e}")
            else:
                pts_delta = _ef_tier_points(new_tiers) - _ef_tier_points(old_tiers)
                _lock = _need("_points_lock")
                _lcp = _need("load_channel_points")
                _scp = _need("save_channel_points")
                if not (_lcp and _scp):
                    return False, "points helpers nahi mile"
                try:
                    if _lock is not None:
                        await _lock.acquire()
                    try:
                        _pd = _lcp() or {}
                        _key = (channel or "").lower()
                        _ent = _pd.get(_key)
                        if _ent is None:
                            _ent = {"points": 0, "awarded_tiers": {}, "deducted_calls": []}
                            _pd[_key] = _ent
                        _aw = _ent.get("awarded_tiers") or {}
                        _aw[call_key] = list(new_tiers)
                        _ent["awarded_tiers"] = _aw
                        _ent["points"] = max(0, int(_ent.get("points", 0) or 0) + pts_delta)
                        _pd[_key] = _ent
                        _scp(_pd)
                    finally:
                        if _lock is not None:
                            try:
                                _lock.release()
                            except Exception:
                                pass
                except Exception as _e:
                    logger.warning(f"entryfix deduct fail: {_e}")
                    return False, "points update fail"
        _gcp = _need("get_channel_points")
        new_total = int(st.get("old_points") or 0) + pts_delta
        if _gcp:
            try:
                new_total = int(_gcp(channel) or 0)
            except Exception:
                pass
        for _fn in ("_save_tracked", "_save_milestones", "_save_milestone_posts"):
            _f = _need(_fn)
            if _f:
                try:
                    _f()
                except Exception:
                    pass
        _flush = _need("flush_all_to_disk")
        if _flush:
            try:
                _flush()
            except Exception:
                pass
        posted_txt = ""
        if alert_x and alert_x >= 2:
            _sa = _need("send_alert")
            if _sa:
                try:
                    _res = await _sa(context.bot, channel, call.get("msg_id", 0), alert_x,
                                     chain, _fmt_mc(new_entry), _fmt_mc(peak_mc), ca, symbol)
                    if _res is True:
                        _mp = _need("milestone_posts") or {}
                        _pid = ((_mp.get(call_key, {}) or {}).get(str(alert_x)))
                        post_link = f"https://t.me/WizardScan/{_pid}" if _pid else ""
                        posted_txt = f"\n\n📣 <b>{_fmt_x(alert_x)} alert post kar di.</b>" + (f"\n{post_link}" if post_link else "")
                    elif _res == "silent":
                        posted_txt = f"\n\nℹ️ {_fmt_x(alert_x)} record-only hai, post nahi gayi."
                    else:
                        posted_txt = f"\n\n⚠️ {_fmt_x(alert_x)} alert post nahi ho saki (media/video ya network). Record theek hai, alert dobara /setmedia se release kar lo."
                except Exception as _e:
                    logger.warning(f"entryfix alert fail: {_e}")
                    posted_txt = f"\n\n⚠️ {_fmt_x(alert_x)} alert post karte waqt masla aaya. Record theek hai."
            else:
                posted_txt = "\n\n⚠️ send_alert nahi mila, alert post nahi hui."
        elif reached:
            posted_txt = "\n\nℹ️ Koi nayi alert nahi - jo milestones reach hue wo pehle se post ho chuke hain."
        else:
            posted_txt = "\n\nℹ️ Koi alert nahi - is call ne 2x kabhi nahi mara."
        _pd_txt = ""
        if pts_delta > 0:
            _pd_txt = f" (+{pts_delta})"
        elif pts_delta < 0:
            _pd_txt = f" ({pts_delta})"
        msg = (
            "✅ <b>Entry theek ho gayi!</b>\n\n"
            f"@{html.escape(channel)} · <b>${html.escape(symbol)}</b> ({html.escape(chain)})\n"
            f"Entry: <b>{_fmt_mc(old_entry)}</b> → <b>{_fmt_mc(new_entry)}</b>\n"
            f"Peak: <b>{_fmt_mc(peak_mc)}</b> = <b>{_fmt_x(new_peak)}</b> (pehle {_fmt_x(float(st.get('old_peak_ratio') or 0))})\n"
            f"⭐ Points: <b>{int(st.get('old_points') or 0)}</b> → <b>{new_total}</b>{_pd_txt}"
            + posted_txt
        )
        return True, msg
    except Exception as e:
        logger.exception(f"entryfix do_fix fail: {e}")
        return False, str(e)
'''

EDITS = [
    # 1. Header comment: 2 buttons -> 3 buttons.
    (
        '# skipcall.py \u2014 Skipped Call + Late Track fix (owner only)\n'
        '# Naya top button: ownerhelp se "Call Fix" khulta hai, andar 2 buttons:\n'
        '#   1) Skipped Call  2) Late Track',
        '# skipcall.py \u2014 Skipped Call + Late Track + Entry MC Fix (owner only)\n'
        '# Naya top button: ownerhelp se "Call Fix" khulta hai, andar 3 buttons:\n'
        '#   1) Skipped Call  2) Late Track  3) Entry MC Fix (FIXENTRY_NOV12)',
    ),
    # 2. sc_menu docstring.
    (
        '    """Top button se khulta hai: Skipped Call + Late Track."""',
        '    """Top button se khulta hai: Skipped Call + Late Track + Entry MC Fix."""',
    ),
    # 3. sc_menu: add the Entry MC Fix button.
    (
        '        [_btn("\U0001f527 Late Track (MC fix)", "sc:late")],',
        '        [_btn("\U0001f527 Late Track (MC fix)", "sc:late")],\n'
        '        [_btn("\U0001f4dd Entry MC Fix Karo", "sc:entryfix")],',
    ),
    # 4. sc_menu text: describe the new button.
    (
        '"\U0001f527 <b>Late Track</b> \u2014 call late track hui, MC galat hai, purana data delete kar ke sahi karni hai.",',
        '"\U0001f527 <b>Late Track</b> \u2014 call late track hui, MC galat hai, purana data delete kar ke sahi karni hai.\\n"\n'
        '        "\U0001f4dd <b>Entry MC Fix</b> - call ki entry MC galat hai, sahi karni hai aur X alert dobara post karni hai.",',
    ),
    # 5. sc_on_text docstring.
    (
        '    """Text input jab skipcall/late flow chal raha ho."""',
        '    """Text input jab skipcall/late/entryfix flow chal raha ho."""',
    ),
    # 6. sc_on_text: route the entryfix flow.
    (
        '    if flow == "late":\n'
        '        return await _late_text(update, context, st, step, text)\n'
        '    return False',
        '    if flow == "late":\n'
        '        return await _late_text(update, context, st, step, text)\n'
        '    if flow == "entryfix":\n'
        '        return await _entryfix_text(update, context, st, step, text)\n'
        '    return False',
    ),
    # 7. sc_callback: new buttons (reuse the "sc:" prefix, so no new
    #    handler registration is needed).
    (
        '    if data == "sc:late":\n'
        '        await sc_late_start(update, context)\n'
        '        return',
        '    if data == "sc:late":\n'
        '        await sc_late_start(update, context)\n'
        '        return\n'
        '    if data == "sc:entryfix":\n'
        '        await sc_entryfix_start(update, context)\n'
        '        return\n'
        '    if data == "sc:ef_confirm":\n'
        '        await _entryfix_apply(update, context)\n'
        '        return\n'
        '    if data == "sc:ef_cancel":\n'
        '        _reset(ud)\n'
        '        await context.bot.send_message(update.effective_chat.id,\n'
        '            "\u274c Cancel kar diya - kuch change nahi hua.", parse_mode="HTML")\n'
        '        return',
    ),
    # 8. Insert the new entryfix code block before the register section.
    (
        '# ---------------------------------------------------------------- register\n\n'
        'def register_skipcall(app):',
        BLOCK + '\n\n'
        '# ---------------------------------------------------------------- register\n\n'
        'def register_skipcall(app):',
    ),
]


def main():
    if not os.path.exists(TARGET):
        print(f"[FAIL] {TARGET} not found (run from /opt/bot)")
        return 1
    with open(TARGET, encoding="utf-8") as fh:
        src = fh.read()
    if MARKER in src:
        print("[skip] Fix Entry MC already applied - nothing to do")
        return 0
    new = src
    for i, (anchor, repl) in enumerate(EDITS, 1):
        n = new.count(anchor)
        if n != 1:
            print(f"[FAIL] edit {i}: anchor found {n} time(s), expected exactly 1 - nothing written")
            return 1
        new = new.replace(anchor, repl, 1)
    if MARKER not in new:
        print("[FAIL] marker missing after edits - nothing written")
        return 1
    bak = TARGET + BACKUP_SUFFIX
    if not os.path.exists(bak):
        shutil.copy2(TARGET, bak)
        print(f"[ok] backup: {bak}")
    else:
        print(f"[ok] backup already exists: {bak}")
    tmp = TARGET + ".tmp_fixentry"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, TARGET)
    print("[done] Fix Entry MC applied to skipcall.py")
    print("       Call Fix menu now has: Skipped Call / Late Track / Entry MC Fix Karo")
    print("       No bot.py / runtime.py / commands.py change needed (reuses sc: + skipcall state).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
