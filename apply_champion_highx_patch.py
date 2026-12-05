#!/usr/bin/env python3
"""Champion high-X video integration patch (Nov 10 2026) — VPS ONLY.
Run in /opt/bot. Edits core.py, x_alert.py, commands.py IN PLACE, with
.bak_hx backups. Data files (tracked_calls, channel_points, sent_milestones,
milestone_posts, bot_config) ko bilkul haath nahi lagata.

Kya karta hai:
  1. core.py: CHAMPION_MILESTONES [2,5,8,10] -> [2,5,8,10,20,22,25,28,30]
  2. x_alert.py: _champion_video_try_send me video selection by X:
       2/5/8/10 -> neon gauge (pehle jaisa, unchanged)
       20       -> rocket (blue, champion_rocket_neon.build_rocket_video)
       22/25/28 -> cyber HUD count entry (champion_cyberhud_orange.build_cyber_video)
       30       -> cyber HUD slam entry (same, entry="slam")
       baaqi X  -> no video (False, None, False) — normal text alert bhejta hai
     Send logic (userbot pehle, Bot API fallback) bilkul unchanged.
  3. commands.py: owner-only /testchampion <x> — top champion channel
     (fallback PumpWatch1) ka champion alert text + video TARGET_CHANNEL
     par post karta hai, taake emojis + video verify ho sake. Na points
     milte hain, na record badalta hai (send_alert se nahi guzarta).
     + ownerhelp entry + register_extras me registration.

PEHLE ye 3 video files /opt/bot me honi chahiye (warna import fail hoga):
  champion_rocket_neon.py, champion_cyberhud_orange.py, champion_gauge_neon.py
(cyber file rocket + gauge_neon se helpers import karta hai.)

Usage:
  cd /opt/bot
  python3 apply_champion_highx_patch.py
  /opt/bot/venv/bin/python -m py_compile core.py x_alert.py commands.py
  systemctl restart bot
"""
import shutil
import sys

FILES = ("core.py", "x_alert.py", "commands.py")


def edit(path, old, new, label):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if new.strip() in s:
        print(f"[skip] {label} — pehle se laga hua hai")
        return True
    if old not in s:
        print(f"[FAIL] {label} — purana text nahi mila, kuch nahi badla")
        return False
    s = s.replace(old, new, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    print(f"[ok] {label}")
    return True


# ------------------------------------------------------------------ edit 1: core.py
OLD_CORE = """# CHAMPION KOL X milestones (Nov 8 2026, owner): Champion KOLs get an X alert
# (with video) ONLY at 2x, 5x, 8x, 10x. Any other X is recorded (points /
# rankings) but NOT posted for a champion. Normal (non-champion) KOLs still
# use X_MILESTONES above. Video generates only up to 10x.
CHAMPION_MILESTONES = [2, 5, 8, 10]"""

NEW_CORE = """# CHAMPION KOL X milestones (Nov 8 2026, owner; high-X added Nov 10 2026):
# Champion KOLs get an X alert (with video) ONLY at 2x, 5x, 8x, 10x, 20x,
# 22x, 25x, 28x, 30x. Any other X is recorded (points / rankings) but NOT
# posted for a champion. Normal (non-champion) KOLs still use X_MILESTONES
# above. Videos: 2/5/8/10 neon gauge, 20 rocket (blue), 22/25/28 cyber HUD
# (count entry), 30 cyber HUD (slam entry).
CHAMPION_MILESTONES = [2, 5, 8, 10, 20, 22, 25, 28, 30]"""

# ------------------------------------------------------- edit 2: x_alert gate comment
OLD_GATE = """    # Champion KOLs: only 2x, 5x, 8x, 10x get a posted alert (with video).
    # Any other X (3x, 4x, 6x, 7x, 9x, 12x, ...) is recorded (points /
    # rankings) but NOT posted for a champion. Normal KOLs are unaffected."""

NEW_GATE = """    # Champion KOLs: only 2x, 5x, 8x, 10x, 20x, 22x, 25x, 28x, 30x get a
    # posted alert (with video). Any other X is recorded (points / rankings)
    # but NOT posted for a champion. Normal KOLs are unaffected."""

# ------------------------------------------- edit 3: x_alert video selection (main)
OLD_VIDEO = '''    """Returns (posted, post_id, needs_emoji_fix). Never raises."""
    # Champion video only generates up to 10x (champion milestones are 2, 5, 8, 10).
    if x_val > 10:
        return False, None, False
    path = None
    try:
        import champion_video
        stats = _champion_video_stats(channel, badge)
        _av = os.path.join(_dp("avatars"), f"{str(channel).lstrip('@').lower()}.jpg")
        avatar = _av if os.path.exists(_av) else None
        path = await champion_video.champion_alert_video(
            channel=channel, x_val=x_val, chain=chain, entry_fmt=entry_fmt,
            cur_fmt=current_fmt, ca=ca, symbol=symbol, stats=stats,
            avatar_path=avatar)
    except Exception as e:
        logger.warning(f"🎬 Champion video build error @{channel} {x_val}x: {e}")
        path = None'''

NEW_VIDEO = '''    """Returns (posted, post_id, needs_emoji_fix). Never raises."""
    # Video by X (Nov 10 2026, owner): 2/5/8/10 neon gauge, 20 rocket (blue),
    # 22/25/28 cyber HUD (count entry), 30 cyber HUD (slam entry).
    try:
        _xv = int(x_val)
    except (TypeError, ValueError):
        return False, None, False
    if _xv not in (2, 5, 8, 10, 20, 22, 25, 28, 30):
        return False, None, False
    path = None
    try:
        import champion_video
        stats = _champion_video_stats(channel, badge)
        _av = os.path.join(_dp("avatars"), f"{str(channel).lstrip('@').lower()}.jpg")
        avatar = _av if os.path.exists(_av) else None
        if _xv in (2, 5, 8, 10):
            path = await champion_video.champion_alert_video(
                channel=channel, x_val=x_val, chain=chain, entry_fmt=entry_fmt,
                cur_fmt=current_fmt, ca=ca, symbol=symbol, stats=stats,
                avatar_path=avatar)
        else:
            # High-X builders (rocket / cyber) SYNC hain — thread me chalao
            # taake ~50s render event loop block na kare (jaise gauge karta hai).
            _emc = champion_video._parse_mc(entry_fmt)
            _nmc = champion_video._parse_mc(current_fmt)
            if _emc <= 0 and _nmc > 0 and _xv > 0:
                _emc = _nmc / _xv
            if _nmc <= 0 and _emc > 0 and _xv > 0:
                _nmc = _emc * _xv
            _vdir = os.environ.get("CHAMP_VIDEO_DIR", "/tmp")
            os.makedirs(_vdir, exist_ok=True)
            _ts = int(time.time() * 1000) % 100000
            _kw = dict(kol_name=str(channel).lstrip("@"), x_val=float(_xv),
                       symbol=str(symbol or "TOKEN").lstrip("$"),
                       chain=str(chain or "SOL"),
                       entry_mc=_emc, now_mc=_nmc,
                       rank=int(stats.get("rank", 1) or 1),
                       points=int(stats.get("points", 0) or 0),
                       calls=int(stats.get("calls", 0) or 0),
                       win_rate=str(stats.get("win_rate", "0%")),
                       avatar_path=avatar, preset="veryfast", crf=18)
            if _xv == 20:
                import champion_rocket_neon
                path = await asyncio.to_thread(
                    champion_rocket_neon.build_rocket_video,
                    out_path=os.path.join(_vdir, f"champ-rocket-{_xv}x-{_ts}.mp4"), **_kw)
            elif _xv in (22, 25, 28):
                import champion_cyberhud_orange
                path = await asyncio.to_thread(
                    champion_cyberhud_orange.build_cyber_video,
                    out_path=os.path.join(_vdir, f"champ-cyber-{_xv}x-{_ts}.mp4"),
                    entry="count", **_kw)
            else:  # _xv == 30
                import champion_cyberhud_orange
                path = await asyncio.to_thread(
                    champion_cyberhud_orange.build_cyber_video,
                    out_path=os.path.join(_vdir, f"champ-cyber-{_xv}x-{_ts}.mp4"),
                    entry="slam", **_kw)
    except Exception as e:
        logger.warning(f"🎬 Champion video build error @{channel} {x_val}x: {e}")
        path = None'''

# -------------------------------------------- edit 4: commands.py cmd_testchampion
OLD_TESTALERT = '''@owner_only
async def cmd_testalert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ms = int(context.args[0]) if context.args else 2
    await update.message.reply_text(f"📤 Sending test {ms}X alert to {TARGET_CHANNEL}...")
    try:
        await send_alert(context.bot,"TestChannel","1",ms,"SOL","$10K","$20K","TestCA123","TEST")
        await update.message.reply_text(f"✅ Test alert sent!")
    except Exception as e:
        await update.message.reply_text(f"❌ Failed: <code>{e}</code>", parse_mode="HTML")'''

NEW_TESTALERT = OLD_TESTALERT + '''

@owner_only
async def cmd_testchampion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Champion X alert ka test post (video ke saath) — /testchampion <x>.
    Sirf test ke liye: na points milte hain, na record badalta hai (ye
    send_alert se nahi guzarta, seedha _champion_video_try_send ko call
    karta hai). Video + text TARGET_CHANNEL par post hota hai."""
    _ALLOWED = [2, 5, 8, 10, 20, 22, 25, 28, 30]
    try:
        xv = int(context.args[0]) if context.args else 10
    except Exception:
        xv = 10
    if xv not in _ALLOWED:
        await update.message.reply_text(
            f"❌ x {_ALLOWED} me se ek hona chahiye.\\nExample: /testchampion 30")
        return
    # Top champion channel pick karo, warna PumpWatch1 fallback.
    ch = None
    try:
        _cands = []
        for _c in load_channels():
            try:
                _b = _get_kol_badge(_c)
            except Exception:
                _b = None
            if _b and _b.get("type") == "champions":
                _cands.append((_b.get("rank", 99), _c))
        if _cands:
            _cands.sort(key=lambda t: t[0])
            ch = _cands[0][1]
    except Exception:
        ch = None
    ch = ch or "PumpWatch1"
    try:
        _badge = _get_kol_badge(ch)
    except Exception:
        _badge = None
    if not _badge or _badge.get("type") != "champions":
        _badge = {"type": "champions", "rank": 1}
    await update.message.reply_text(
        f"📤 Sending test champion {xv}X alert (@{ch}) to {TARGET_CHANNEL}...\\n"
        f"Video banne me ~1 min lag sakta hai.")
    try:
        _entry, _cur = "$10K", f"${10 * xv}K"
        _text = build_alert(ch, "1", xv, "SOL", _entry, _cur, "TestCA123", "TEST",
                            badge=_badge, x_style=True)
        _kb = build_x_alert_keyboard(ch, "1", "TestCA123", "SOL", x_val=xv)
        _pack = _get_alert_pack_for_x(xv)
        _eids = list(_get_alert_emoji_ids(xv, "SOL", _pack))
        if _badge.get("type") == "leaderboard":
            _re = _lead_rank_emoji(xv, _badge["rank"])
            _eids += [_lead_badge_crystal(xv, _pack), _re]
        else:
            _re = CHAMPIONS_PREMIUM_EMOJIS.get(_badge["rank"], CHAMPIONS_PREMIUM_EMOJIS[1])
            _eids += [globals().get("CHAMP_BADGE_LEAD_EMOJI_ID") or 5823636561413021540, _re]
        _ok, _mid, _fix = await _champion_video_try_send(
            context.bot, ch, xv, "SOL", _entry, _cur, "TestCA123", "TEST",
            _badge, _text, _kb, _eids, _pack)
        if _ok:
            await update.message.reply_text(
                f"✅ Test champion {xv}X alert sent (video)! msg_id={_mid}")
        else:
            # Video na bana to text post kar do taake alert dikh jaye.
            await context.bot.send_message(TARGET_CHANNEL, _text, parse_mode="HTML",
                                           reply_markup=_kb)
            await update.message.reply_text(
                f"⚠️ Video nahi bani, text alert post kar diya hai.\\n"
                f"Log check karo: journalctl -u bot | grep -i 'champion video'")
    except Exception as e:
        await update.message.reply_text(f"❌ Failed: <code>{e}</code>", parse_mode="HTML")'''

# --------------------------------------- edit 5: commands.py ownerhelp entry
OLD_OH = """        ('testalert', 'Alert ka test post karo.\\nUsage: /testalert'),"""

NEW_OH = """        ('testalert', 'Alert ka test post karo.\\nUsage: /testalert'),
        ('testchampion', 'Champion X alert ka test post karo, video ke saath.\\nUsage: /testchampion <x>\\nExample: /testchampion 30'),"""

# ------------------------------------ edit 6: commands.py register_extras
OLD_REG = """def register_extras(app):
    for name, fn in (("kolstats", cmd_kolstats), ("token", cmd_token), ("topdaily", cmd_topdaily),
                     ("topkols", cmd_topkols), ("mediakit", cmd_mediakit), ("premium", cmd_premium),
                     ("alertme", cmd_alertme), ("addpremium", cmd_addpremium),
                     ("delpremium", cmd_delpremium), ("premiumlist", cmd_premiumlist)):"""

NEW_REG = """def register_extras(app):
    for name, fn in (("kolstats", cmd_kolstats), ("token", cmd_token), ("topdaily", cmd_topdaily),
                     ("topkols", cmd_topkols), ("mediakit", cmd_mediakit), ("premium", cmd_premium),
                     ("alertme", cmd_alertme), ("addpremium", cmd_addpremium),
                     ("delpremium", cmd_delpremium), ("premiumlist", cmd_premiumlist),
                     ("testchampion", cmd_testchampion)):"""


def main():
    ok = True
    for f in FILES:
        shutil.copy(f, f + ".bak_hx")
        print(f"[ok] backup: {f}.bak_hx")
    ok &= edit("core.py", OLD_CORE, NEW_CORE, "core.py CHAMPION_MILESTONES")
    ok &= edit("x_alert.py", OLD_GATE, NEW_GATE, "x_alert.py champion gate comment")
    ok &= edit("x_alert.py", OLD_VIDEO, NEW_VIDEO, "x_alert.py _champion_video_try_send video selection")
    ok &= edit("commands.py", OLD_TESTALERT, NEW_TESTALERT, "commands.py cmd_testchampion")
    ok &= edit("commands.py", OLD_OH, NEW_OH, "commands.py ownerhelp /testchampion entry")
    ok &= edit("commands.py", OLD_REG, NEW_REG, "commands.py register_extras /testchampion")
    if not ok:
        print("\n[FAIL] koi edit nahi hui ya aadhi hui — .bak_hx se restore karo:")
        print("  cp core.py.bak_hx core.py; cp x_alert.py.bak_hx x_alert.py; cp commands.py.bak_hx commands.py")
        sys.exit(1)
    print("\n[ok] sab edits lag gayi. Ab ye chalao:")
    print("  /opt/bot/venv/bin/python -m py_compile core.py x_alert.py commands.py")
    print("  systemctl restart bot")
    print("Phir test karo: /testchampion 30  (ya 20 / 22 / 25 / 28)")


if __name__ == "__main__":
    main()
