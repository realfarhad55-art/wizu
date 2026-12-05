# OwnerHelp cleanup (Nov 17 2026) — user said GO.
# FIXES the 2 dead ownerhelp buttons (posts + users) and removes dead
# commands / panels, reformats bot + ranks panels, adds a hidden-commands
# panel at the end of the ownerhelp menu.
#
# DIAGNOSIS (dead buttons): the "posts" panel text contains RAW angle
# brackets — "/adddroppedvideo <theme>" and "/clearhsmedia <color>".
# Telegram's HTML parser rejects <theme> / <color> as unknown tags, so
# edit_text raises BadRequest AND the reply_text fallback raises the same
# error, and the exception escapes cb_ownerhelp — the button click shows
# NOTHING. Fix: escape them to &lt; &gt; + harden the oh:p: branch with a
# plain-text last resort, so no panel can ever die silently again.
# The "users" panel has no bad tag in the local copy (live file may differ);
# the same hardening covers it.
#
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import re
import shutil
import sys

MARK = "OH_CLEAN_NOV17"
FAILED = []

def patch_file(path, edits):
    """edits: list of (name, old, new). Exact-string replace, FAILS loudly."""
    src = open(path, encoding="utf-8").read()
    if MARK in src:
        print(f"{path}: already patched, skipping")
        return None
    bak = path + ".bak_ohclean17"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    for name, old, new in edits:
        if old not in src:
            print(f"[FAIL] {path} :: {name}: anchor not found, aborting file")
            FAILED.append(f"{path}:{name}")
            return None
        src = src.replace(old, new, 1)
        print(f"[ok] {path} :: {name}")
    src = src.rstrip() + f"\n# {MARK}\n"
    open(path, "w", encoding="utf-8").write(src)
    return src

def drop_block_re(src, path, name, pattern, repl="", fatal=True):
    """Regex block removal/replacement. fatal=True: FAILS loudly if not
    found (returns None). fatal=False: warns and returns src unchanged."""
    new, n = re.subn(pattern, lambda _m: repl, src, count=1, flags=re.S)
    if n == 0:
        if fatal:
            print(f"[FAIL] {path} :: {name}: pattern not found, aborting file")
            FAILED.append(f"{path}:{name}")
            return None
        print(f"[warn] {path} :: {name}: pattern not found (skipping, harmless)")
        return src
    print(f"[ok] {path} :: {name}")
    return new

def drop_func(src, path, name, fatal=True):
    """Delete one top-level command function (with its @owner_only
    decorator if present). Stops at the next top-level def/decorator/
    section comment. fatal=False: warns and returns src unchanged."""
    pat = re.compile(
        r"(?m)^(@owner_only\n)?async def " + re.escape(name) +
        r"\(update: Update, context: ContextTypes\.DEFAULT_TYPE\):\n")
    m = pat.search(src)
    if not m:
        if fatal:
            print(f"[FAIL] {path} :: drop_func {name}: not found, aborting file")
            FAILED.append(f"{path}:drop_func:{name}")
            return None
        print(f"[warn] {path} :: drop_func {name}: not found (skipping, harmless)")
        return src
    nxt = re.compile(r"(?m)^(?:@|async def |def |# ─)").search(src, m.end())
    if not nxt:
        if fatal:
            print(f"[FAIL] {path} :: drop_func {name}: no next top-level item")
            FAILED.append(f"{path}:drop_func:{name}")
            return None
        print(f"[warn] {path} :: drop_func {name}: no next top-level item (skipping)")
        return src
    print(f"[ok] {path} :: drop_func {name}")
    return src[:m.start()] + src[nxt.start():]

# ══════════════════════════════════════════════════════════════════════════
# commands.py
# ══════════════════════════════════════════════════════════════════════════
P = "commands.py"
src = open(P, encoding="utf-8").read()
if MARK not in src:
    bak = P + ".bak_ohclean17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")

    # ── 1. POSTS panel: escape raw <theme> / <color> (dead-button root cause)
    #    + drop the dead /testalertHSA line (command does not exist).
    for name, old, new in [
        ("POSTS_HTML_THEME",
         '        "/adddroppedvideo <theme> · /listdroppedvideos\\n"\n',
         '        "/adddroppedvideo &lt;theme&gt; · /listdroppedvideos\\n"\n'),
        ("POSTS_HTML_COLOR",
         '        "/clearhsmedia <color> · /listhsmedia\\n"\n',
         '        "/clearhsmedia &lt;color&gt; · /listhsmedia\\n"\n'),
        ("POSTS_DROP_TESTALERTHSA",
         '        "/testalertHSA — sample alert (sab 4 colors) bhej ke dekho\\n"\n',
         ''),
    ]:
        if old not in src:
            print(f"[FAIL] {P} :: {name}: anchor not found, aborting file")
            FAILED.append(f"{P}:{name}")
            src = None
            break
        src = src.replace(old, new, 1)
        print(f"[ok] {P} :: {name}")

    if src is not None:
        # ── 2. BOT panel: full rewrite (public commands clean, alert
        #    templates one per line, no droppedtemplate / preview dead lines).
        new_bot = r'''    "bot": ("🤖 Bot Media & Templates",
        "🤖 <b>BOT KE ANDAR — MEDIA + TEMPLATES</b>\n\n"
        "📸 <b>Public command</b> — har command ka text + media (pehle text wali line, phir media wali line)\n"
        "/start ka text: /editstart\n"
        "/start ki media: /setstartmedia (media reply karo)\n"
        "/command ka text: /editcommandtext\n"
        "/command ki media: /setcommandvideo (video reply karo)\n"
        "/submit ka text: /settext submit\n"
        "/submit ki media: /setcommandmedia submit (media reply karo)\n"
        "/subscribe ka text: /settext subscribe\n"
        "/subscribe ki media: /setcommandmedia subscribe\n"
        "/linkme ka text: /settext linkme\n"
        "/linkme ki media: /setcommandmedia linkme\n"
        "/linksmart ka text: /settext linksmart\n"
        "/linksmart ki media: /setcommandmedia linksmart\n"
        "/linkinfo ka text: /settext linkinfo\n"
        "/linkinfo ki media: /setcommandmedia linkinfo\n"
        "/history ka text: /settext history\n"
        "/history ki media: /setcommandmedia history\n"
        "Text dekho: /showtext CMD · default: /cleartext CMD · media hatao: /clearcommandmedia CMD\n\n"
        "🔘 <b>Buttons ke jawab (text + media)</b>\n"
        "/editbutton BUTTON — button ka jawab (text) badlo\n"
        "/editbtnlabel ID LABEL — button ka naam badlo\n"
        "/setbuttonmedia BUTTON — button ki photo/video set karo (media reply karo)\n"
        "/clearbuttonmedia BUTTON — button ki media hatao\n"
        "Buttons: kol_request, promo_hub, tracked_kols, leaderboard, fast_track, chat_us, scan_ca\n"
        "Naya button banao: /newbutton · naya public command banao: /newcmd\n\n"
        "✏️ <b>Alert Templates</b>\n"
        "/settemplate\n"
        "/edittemplate\n"
        "/showtemplate\n"
        "/editmilestone 2\n"
        "/clearmilestone 2\n"
        "/listmilestones\n"
        "/setmilestones 2,5,10,50\n\n"
        "🔍 <b>Preview</b>\n"
        "/testalert\n\n"
        "👥 <b>Groups — CA scan, 2X alerts, template posts</b>\n"
        "/broadcast2 — bot kin groups/channels me admin hai (list)\n"
        "/setgrouppost &lt;text&gt; — group template set/edit karo\n"
        "/getgrouppost — current template dikhao\n"
        "/grouppost @username — template us group me post karo (10 min me auto-delete)\n"
        "/ca &lt;address&gt; — kisi bhi CA ka details card (DM + group)\n"
        "ℹ️ Group me CA paste ho to 2X hit hone par bot usi group me auto 2X post karta hai.",
        []),'''
        src = drop_block_re(
            src, P, "BOT_PANEL_REWRITE",
            r'    "bot": \("🤖 Bot Media & Templates",.*?\("➕ Naya Button Banao", "oh:newbtn"\)\]\),',
            new_bot)
    if src is not None:
        # ── 3. RANKS panel: full rewrite (all champion + leaderboard +
        #    Binance commands on one page, live Nov 17 points rules).
        new_ranks = r'''    "ranks": ("🏆 Lists, Points & Trending",
        "🏆 <b>LEADERBOARD · CHAMPIONS · POINTS · TRENDING</b>\n\n"
        "🔄 <b>Force refresh</b>\n"
        "/refreshleaderboard — Leaderboard (136)\n"
        "/refreshchampions — Champions (134)\n"
        "/updateleaderboard — Leaderboard post 136 foran update karo\n"
        "/updatechampions — Champions post 134 foran update karo\n\n"
        "🥇 <b>Champion points</b>\n"
        "/givepoints @channel 50 (minus ke liye -20)\n"
        "/checkpoints @channel · /checkpoints (top 20)\n"
        "/zerocolpoints @channel — ek channel ke points zero\n"
        "/resetallpoints — ⚠️ SAB channels ke points zero (confirm step hai)\n"
        "ℹ️ Champions/Leaderboard refresh se points affect NAHI hote.\n\n"
        "📋 <b>Current rules</b>\n"
        "2X+4 · 5X+10 · 10X+18 · 20X+28 · 30X+38 · 40X+47 · 50X+55 · 100X+70\n"
        "24h me 2X na ho → −10 · post delete → −15 · Champion entry = 100 pts\n\n"
        "✏️ <b>Leaderboard / Champions template</b>\n"
        "/setleaderboardtemplate — leaderboard ka template set karo\n"
        "/clearleaderboardtemplate — leaderboard template default par wapas\n"
        "/setrankingemojis — ranking 1-10 ke premium emoji IDs set karo\n"
        "/resetleaderboard — leaderboard reset karo aur post 136 foran update karo\n\n"
        "📈 <b>Trending</b>\n"
        "/trending — live trending tokens dikhao (DexScreener se, owner only)\n"
        "/refreshtrending — trending post 135 foran refresh karo\n"
        "/trendingKols — top 10 tracked KOLs (highest X, live)\n"
        "/blocktrending TOKEN — token ko trending se block karo\n"
        "/unblocktrending TOKEN — blocked token wapas lao\n"
        "/listblockedtrending — blocked trending tokens ki list\n\n"
        "🚫 <b>Champion / Leaderboard se hatao (scam KOL)</b>\n"
        "/removechampion @channel — Champion list (134) se hatao\n"
        "/removeleaderboard @channel — Leaderboard (136) se hatao\n"
        "/unremovechampion @channel — wapas lao\n"
        "/unremoveleaderboard @channel — wapas lao\n"
        "/listremoved — hataye hue channels ki list\n\n"
        "📊 <b>Binance Hot Tokens</b>\n"
        "/binancetrend — Binance trending post foran update karo\n"
        "/bnadd — token manually add karo (wizard: symbol, chain, rank, duration poochega)\n"
        "/bnremove SYMBOL — manual token hatao\n"
        "/bnreset CHAIN — us chain ke manual + seen tokens reset karo\n"
        "/bnlist — manual listings dikhao\n"
        "/bnemojicheck — Binance emojis ki check karo\n\n"
        "✏️ Text badalna ho: /editbutton leaderboard",
        []),'''
        src = drop_block_re(
            src, P, "RANKS_PANEL_REWRITE",
            r'    "ranks": \("🏆 Lists, Points & Trending",.*?\("📋 Removed list", "oh:tip:listremoved"\)\]\),',
            new_ranks)
    if src is not None:
        # ── 4. Remove the "tpl" panel entirely.
        src = drop_block_re(
            src, P, "REMOVE_TPL_PANEL",
            r'    "tpl": \("🧩 Templates & Premium Emojis \(CP · PS\)",.*?\("📘 Poori guide", "oh:tip:templatehelp"\)\]\),\n\n',
            "")
    if src is not None:
        # ── 5. Remove the "public" panel entirely (content moved to bot panel).
        src = drop_block_re(
            src, P, "REMOVE_PUBLIC_PANEL",
            r'    "public": \("🌐 Public Commands — Text Set Karo",.*?\("✏️ /settext submit",\s+"oh:txt:submit"\)\]\),\n\n',
            "")
    if src is not None:
        # ── 6. _OH_ORDER (v2, regex): drop tpl + public, add hidden LAST.
        # The live file may carry extra keys (e.g. "binance") or different
        # wrapping, so parse the list instead of matching it literally.
        import re as _re
        _m = _re.search(r"_OH_ORDER\s*=\s*\[[^\]]*\]", src)
        if not _m:
            print(f"[FAIL] {P} :: OH_ORDER: list not found, aborting file")
            FAILED.append(f"{P}:OH_ORDER")
            src = None
        else:
            _keys = _re.findall(r'"([^"]+)"', _m.group(0))
            _keys = [k for k in _keys if k not in ("tpl", "public", "hidden")]
            _keys.append("hidden")
            _new_order = '_OH_ORDER = ["' + '", "'.join(_keys[:9]) + '",\n             "' + '", "'.join(_keys[9:]) + '"]'
            src = src[:_m.start()] + _new_order + src[_m.end():]
            print(f"[ok] {P} :: OH_ORDER (keys now: {', '.join(_keys)})")
    if src is not None:
        # ── 7. Add the "hidden" panel (last in _OH_PANELS_RAW, after "ai").
        new_hidden = r'''
    "hidden": ("📋 Chhupi hui commands",
        "📋 <b>CHHUPI HUI COMMANDS</b>\n\n"
        "Ye commands ownerhelp ke kisi button me nahi hain — seedha type karke chalao:\n\n"
        "/editxtemplate — X feature hataya gaya hai (ye command ab kuch nahi karti)\n"
        "/hsstatus — har channel ki Hot Streak progress dekho\n"
        "/postnow — hashtag image abhi channel pe post karo\n"
        "/setdroppromo — dropped-call posts ke liye promo link set karo\n"
        "/backuprecord — record file abhi backup channel pe bhejo\n"
        "/restorerecord — backup channel se record wapas lao (bot restart hoga)\n"
        "/postmostshared — Most Shared post abhi bhej do\n"
        "/mostsharedtest — Most Shared post ka preview dekho (channel pe post nahi hoti)\n"
        "/binancetrendtest — Binance trending post ka preview dekho (DM me)\n"
        "/testchampion — champion X alert video ka test karo\n"
        "/testrankup — rank-up post ka preview dekho (DM me)",
        []),'''
        # Insert the hidden panel just before the closing brace of
        # _OH_PANELS_RAW (v3, line scan — the live dict's last entry does
        # not end with the "])," pattern the v2 regex expected, so find
        # the dict's closing "}" line instead).
        _start = src.find("_OH_PANELS_RAW = {")
        _tail = src[_start:] if _start >= 0 else ""
        _lines = _tail.split("\n")
        _close = None
        for _i, _ln in enumerate(_lines):
            _s = _ln.strip()
            if _s == "}" or _s.startswith("} ") or _s.startswith("}#"):
                _close = _i
                break
        if _close is None:
            print(f"[FAIL] {P} :: ADD_HIDDEN_PANEL: _OH_PANELS_RAW end not found, aborting file")
            FAILED.append(f"{P}:ADD_HIDDEN_PANEL")
            src = None
        else:
            # The previous entry must end with a comma.
            _prev = _lines[_close - 1]
            if not _prev.rstrip().endswith(","):
                _lines[_close - 1] = _prev.rstrip() + ","
            _lines.insert(_close, new_hidden)
            src = src[:_start] + "\n".join(_lines)
            print(f"[ok] {P} :: ADD_HIDDEN_PANEL")
    if src is not None:
        # ── 8. OH_TEXT_ONLY set (owner rule: panel click = TEXT + Back only).
        old = ('for _k, _v in _OH_PANELS_RAW.items():\n'
               '    OH_PANELS.setdefault(_k, _v)')
        new = (old + '\n\n'
               '# Text-only panels (owner rule, Nov 17 2026): panel click shows commands as\n'
               '# TEXT, only a Back button — no inner action buttons.\n'
               'OH_TEXT_ONLY = {"posts", "bot", "ranks", "users", "hidden"}')
        if old not in src:
            print(f"[FAIL] {P} :: OH_TEXT_ONLY: anchor not found, aborting file")
            FAILED.append(f"{P}:OH_TEXT_ONLY")
            src = None
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: OH_TEXT_ONLY")
    if src is not None:
        # ── 9. OH_CMD_TUTORIALS: drop 'tpl' + 'public' categories.
        src = drop_block_re(
            src, P, "TUTORIALS_DROP_TPL",
            r"    'tpl': \[.*?\n    \],\n(?=    'lang': \[)", "")
    if src is not None:
        src = drop_block_re(
            src, P, "TUTORIALS_DROP_PUBLIC",
            r"    'public': \[.*?\n    \],\n(?=    'ranks': \[)", "")
    if src is not None:
        # ── 10. OH_CMD_TUTORIALS 'bot': drop dead entries.
        for name, line in [
            ("TUT_DROP_PREVIEWTEMPLATE",
             "        ('previewtemplate', 'Kisi X value ke liye alert post kaisi lagegi, preview dikhao.\\nUsage: /previewtemplate <X>\\nExample: /previewtemplate 10'),\n"),
            ("TUT_DROP_SETDROPPEDTEMPLATE",
             "        ('setdroppedtemplate', 'Dropped-call post ka template set karo.\\nUsage: /setdroppedtemplate'),\n"),
            ("TUT_DROP_SHOWDROPPEDTEMPLATE",
             "        ('showdroppedtemplate', 'Current dropped-call template dikhao.\\nUsage: /showdroppedtemplate'),\n"),
            ("TUT_DROP_CLEARDROPPEDTEMPLATE",
             "        ('cleardroppedtemplate', 'Dropped-call template default par wapas le ao.\\nUsage: /cleardroppedtemplate'),\n"),
        ]:
            if line not in src:
                print(f"[FAIL] {P} :: {name}: anchor not found, aborting file")
                FAILED.append(f"{P}:{name}")
                src = None
                break
            src = src.replace(line, "", 1)
            print(f"[ok] {P} :: {name}")
    if src is not None:
        # ── 11. OH_CMD_TUTORIALS 'ranks': add Binance tutorials.
        old = ("        ('listremoved', 'Dekho kaun se channels abhi Champion/Leaderboard se hataye hue hain.\\nUsage: /listremoved'),\n")
        new = (old +
               "        ('binancetrend', 'Binance Hot Tokens post foran update karo.\\nUsage: /binancetrend'),\n"
               "        ('bnadd', 'Binance trending me token manually add karo, wizard step by step poochega.\\nUsage: /bnadd'),\n"
               "        ('bnremove', 'Manual Binance token hata do.\\nUsage: /bnremove SYMBOL'),\n"
               "        ('bnreset', 'Us chain ke manual aur seen tokens reset karo.\\nUsage: /bnreset CHAIN\\nExample: /bnreset BASE'),\n"
               "        ('bnlist', 'Manual Binance listings dikhao.\\nUsage: /bnlist'),\n"
               "        ('bnemojicheck', 'Binance emojis ki check karo.\\nUsage: /bnemojicheck'),\n")
        if old not in src:
            print(f"[FAIL] {P} :: TUT_RANKS_BINANCE: anchor not found, aborting file")
            FAILED.append(f"{P}:TUT_RANKS_BINANCE")
            src = None
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: TUT_RANKS_BINANCE")
    if src is not None:
        # ── 12. OH_CMD_TUTORIALS 'ps': keep setpsref/showpsref/clearpsref
        #    (they lived in 'tpl', which is gone; they belong to PinkSale).
        old = ("        ('setaffiliate', 'Har launchpad link pe use hone wala affiliate ya referral wallet set karo.\\nUsage: /setaffiliate <wallet>'),\n")
        new = (old +
               "        ('setpsref', 'PinkSale referral link set karo.\\nUsage: /setpsref <ref>'),\n"
               "        ('showpsref', 'Current PinkSale referral dikhao.\\nUsage: /showpsref'),\n"
               "        ('clearpsref', 'PinkSale referral hata do.\\nUsage: /clearpsref'),\n")
        if old not in src:
            print(f"[FAIL] {P} :: TUT_PS_PSREF: anchor not found, aborting file")
            FAILED.append(f"{P}:TUT_PS_PSREF")
            src = None
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: TUT_PS_PSREF")
    if src is not None:
        # ── 13. OH_CMD_TUTORIALS 'bot': add newbutton/newcmd tutorials.
        old = ("        ('cancel', 'Koi bhi active editing state cancel karo.\\nUsage: /cancel'),\n")
        new = (old +
               "        ('newbutton', 'Naya button banao, /command menu me dikhega. Step by step wizard.\\nUsage: /newbutton'),\n"
               "        ('newcmd', 'Naya public command banao.\\nUsage: /newcmd'),\n")
        if old not in src:
            print(f"[FAIL] {P} :: TUT_BOT_NEWBTN: anchor not found, aborting file")
            FAILED.append(f"{P}:TUT_BOT_NEWBTN")
            src = None
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: TUT_BOT_NEWBTN")
    if src is not None:
        # ── 14. OH_CMD_TUTORIALS: add 'hidden' category at the end.
        # (v4, line scan — the live dict has a 'binance' category after
        # 'ai', so the old "ai is last" anchor cannot match.)
        new_hidden_tut = (
            "    'hidden': [\n"
            "        ('editxtemplate', 'X feature hataya gaya hai, ye command ab kuch nahi karti.\\nUsage: /editxtemplate'),\n"
            "        ('hsstatus', 'Har channel ki Hot Streak progress dikhao.\\nUsage: /hsstatus'),\n"
            "        ('postnow', 'Hashtag image abhi channel pe post karo.\\nUsage: /postnow'),\n"
            "        ('setdroppromo', 'Dropped-call posts ke liye promo link set karo.\\nUsage: /setdroppromo'),\n"
            "        ('backuprecord', 'Record file abhi backup channel pe bhejo.\\nUsage: /backuprecord'),\n"
            "        ('restorerecord', 'Backup channel se record wapas lao, bot restart hoga.\\nUsage: /restorerecord'),\n"
            "        ('postmostshared', 'Most Shared post abhi bhej do.\\nUsage: /postmostshared'),\n"
            "        ('mostsharedtest', 'Most Shared post ka preview dekho, channel pe post nahi hoti.\\nUsage: /mostsharedtest'),\n"
            "        ('binancetrendtest', 'Binance trending post ka preview dekho, DM me.\\nUsage: /binancetrendtest'),\n"
            "        ('testchampion', 'Champion X alert video ka test karo.\\nUsage: /testchampion'),\n"
            "        ('testrankup', 'Rank-up post ka preview dekho, DM me.\\nUsage: /testrankup'),\n"
            "    ],\n")
        _start = src.find("OH_CMD_TUTORIALS = {")
        _tail = src[_start:] if _start >= 0 else ""
        _lines = _tail.split("\n")
        _close = None
        for _i, _ln in enumerate(_lines):
            _s = _ln.strip()
            if _s == "}" or _s.startswith("} ") or _s.startswith("}#"):
                _close = _i
                break
        if _close is None:
            print(f"[warn] {P} :: TUT_ADD_HIDDEN: OH_CMD_TUTORIALS end not found (skipping, harmless)")
        else:
            _prev = _lines[_close - 1]
            if not _prev.rstrip().endswith(","):
                _lines[_close - 1] = _prev.rstrip() + ","
            _lines.insert(_close, new_hidden_tut.rstrip("\n"))
            src = src[:_start] + "\n".join(_lines)
            print(f"[ok] {P} :: TUT_ADD_HIDDEN")
    if src is not None:
        # ── 15. cb_ownerhelp oh:p: branch — text-only panels + plain-text
        #    last resort so a panel can never die silently again.
        old = '''    if data.startswith("oh:p:"):
        key = data.split(":", 2)[2]
        panel = OH_PANELS.get(key)
        if not panel: return
        _, text, extra = panel
        kb = _oh_panel_kb(extra, key)
        try:
            await query.message.edit_text(text, parse_mode="HTML", reply_markup=kb,
                                          disable_web_page_preview=True)
        except Exception:
            await query.message.reply_text(text, parse_mode="HTML", reply_markup=kb,
                                           disable_web_page_preview=True)
        return'''
        new = '''    if data.startswith("oh:p:"):
        key = data.split(":", 2)[2]
        panel = OH_PANELS.get(key)
        if not panel: return
        _, text, extra = panel
        # Text-only panels (owner rule): commands as TEXT, only a Back button.
        if key in OH_TEXT_ONLY:
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back", callback_data="oh:home")]])
        else:
            kb = _oh_panel_kb(extra, key)
        try:
            await query.message.edit_text(text, parse_mode="HTML", reply_markup=kb,
                                          disable_web_page_preview=True)
        except Exception:
            try:
                await query.message.reply_text(text, parse_mode="HTML", reply_markup=kb,
                                               disable_web_page_preview=True)
            except Exception:
                # Last resort: plain text (no HTML parse) so a panel can
                # never die silently on a bad tag in its text.
                try:
                    plain = re.sub(r"<[^>]+>", "", text)
                except Exception:
                    plain = text
                await query.message.reply_text(plain, reply_markup=kb,
                                               disable_web_page_preview=True)
        return'''
        if old not in src:
            print(f"[warn] {P} :: OHP_BRANCH: anchor not found (skipping — panels still open, text-only rule not applied)")
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: OHP_BRANCH")
    if src is not None:
        # ── 16. Remove the oh:tplv: callback branch (tpl panel is gone).
        # Non-fatal: leftover dead branch code is harmless.
        src = drop_block_re(
            src, P, "REMOVE_OHTPLV",
            r'    if data\.startswith\("oh:tplv:"\):.*?    if data\.startswith\("oh:dskip:"\):',
            '    if data.startswith("oh:dskip:"):', fatal=False)
    if src is not None:
        # ── 17. _pub_home_kb Back button: public panel is gone, go to bot.
        old = 'rows.append([InlineKeyboardButton("⬅️ Back", callback_data="oh:p:public"),'
        new = 'rows.append([InlineKeyboardButton("⬅️ Back", callback_data="oh:p:bot"),'
        if old not in src:
            print(f"[warn] {P} :: PUBHOME_BACK: anchor not found (skipping, harmless)")
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: PUBHOME_BACK")
    if src is not None:
        # ── 18. cmd_ownerhelp_full: Preview block without dead commands.
        old = ('        "🔍 <b>Preview</b>\\n"\n'
               '        "/previewtemplate 100 — 100X alert preview\\n"\n'
               '        "/previewmomentum — MOMENTUM post preview\\n\\n"\n')
        new = ('        "🔍 <b>Preview</b>\\n"\n'
               '        "/testalert — alert ka test post\\n\\n"\n')
        if old not in src:
            print(f"[warn] {P} :: OWNERHELPFULL_PREVIEW: anchor not found (skipping, harmless)")
        else:
            src = src.replace(old, new, 1)
            print(f"[ok] {P} :: OWNERHELPFULL_PREVIEW")
    if src is not None:
        # ── 19. cmd_ownerhelp2: drop the 3 droppedtemplate lines.
        old = ('        "/setdroppedtemplate — custom template set karo\\n"\n'
               '        "/showdroppedtemplate — current template dekho\\n"\n'
               '        "/cleardroppedtemplate — default par wapas\\n"\n')
        if old not in src:
            print(f"[warn] {P} :: OWNERHELP2_DROPPED: anchor not found (skipping, harmless)")
        else:
            src = src.replace(old, "", 1)
            print(f"[ok] {P} :: OWNERHELP2_DROPPED")
    if src is not None:
        # ── 20. Add /newbutton + /newcmd command handlers (the old panel
        #    buttons are gone; the power to create buttons/commands stays).
        # v4: regex anchor on the cmd_ownerhelp def (live file may differ
        # in surrounding whitespace). IMPORTANT: runtime.py already
        # registers cmd_newbutton/cmd_newcmd, so these MUST exist.
        _m = re.search(
            r"@owner_only\nasync def cmd_ownerhelp\(update: Update, context: ContextTypes\.DEFAULT_TYPE\):\n",
            src)
        if not _m:
            _m = re.search(
                r"async def cmd_ownerhelp\(update: Update, context: ContextTypes\.DEFAULT_TYPE\):\n",
                src)
        if not _m:
            print(f"[FAIL] {P} :: ADD_NEWBTN_CMDS: cmd_ownerhelp def not found — /newbutton + /newcmd NOT added. BOT MAY FAIL TO START (runtime already registers them). Aborting file.")
            FAILED.append(f"{P}:ADD_NEWBTN_CMDS")
            src = None
        else:
            new_funcs = (
                '@owner_only\n'
                'async def cmd_newbutton(update: Update, context: ContextTypes.DEFAULT_TYPE):\n'
                '    """Naya button banao — same wizard as the old ownerhelp button."""\n'
                '    owner_edit_state[update.effective_user.id] = {"state": ST_NEWBTN_LABEL}\n'
                '    await update.message.reply_text(\n'
                '        "➕ <b>Naya Button Banao</b>\\n\\n"\n'
                '        "Step 1/3 — Button ka <b>label</b> bhejo (jo /command menu me dikhega):\\n\\n"\n'
                '        "Example: <code>My Promo</code>\\n\\n(/cancel se rok sakte ho)",\n'
                '        parse_mode="HTML")\n\n\n'
                '@owner_only\n'
                'async def cmd_newcmd(update: Update, context: ContextTypes.DEFAULT_TYPE):\n'
                '    """Naya public command banao — same wizard as the old ownerhelp button."""\n'
                '    owner_edit_state[update.effective_user.id] = {"state": ST_NEWCMD_NAME}\n'
                '    await update.message.reply_text(\n'
                '        "➕ <b>Naya Public Command Banao</b>\\n\\n"\n'
                '        "Step 1/3 — Command ka <b>naam</b> bhejo (bina / ke):\\n\\n"\n'
                '        "Example: <code>rules</code> (banega /rules)\\n\\n(/cancel se rok sakte ho)",\n'
                '        parse_mode="HTML")\n\n\n')
            src = src[:_m.start()] + new_funcs + src[_m.start():]
            print(f"[ok] {P} :: ADD_NEWBTN_CMDS")
    if src is not None:
        # ── 21. Delete the dead command functions.
        for fname in [
            "cmd_previewtemplate", "cmd_previewmomentum",
            "cmd_setdroppedtemplate", "cmd_showdroppedtemplate", "cmd_cleardroppedtemplate",
            "cmd_templatepanel",
            "cmd_setcpemoji", "cmd_listcpemojis", "cmd_clearcpemoji",
            "cmd_setpsemoji", "cmd_listpsemojis", "cmd_clearpsemoji",
            "cmd_setcptemplate", "cmd_cptemplate", "cmd_resetcptemplate",
            "cmd_setpstemplate", "cmd_pstemplate", "cmd_resetpstemplate",
            "cmd_cptemplatevars", "cmd_pstemplatevars", "cmd_templatehelp",
        ]:
            src = drop_func(src, P, fname, fatal=False)
            if src is None:
                break
    if src is not None:
        src = src.rstrip() + f"\n# {MARK}\n"
        open(P, "w", encoding="utf-8").write(src)
        print(f"[ok] {P}: written")
else:
    print(f"{P}: already patched, skipping")

# ══════════════════════════════════════════════════════════════════════════
# runtime.py
# ══════════════════════════════════════════════════════════════════════════
P = "runtime.py"
src = open(P, encoding="utf-8").read()
if MARK not in src:
    bak = P + ".bak_ohclean17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    # ── Remove dead command registrations (spacing-tolerant).
    RT_DEAD = ["setcpemoji", "listcpemojis", "clearcpemoji",
               "setpsemoji", "listpsemojis", "clearpsemoji",
               "setcptemplate", "cptemplate", "resetcptemplate",
               "setpstemplate", "pstemplate", "resetpstemplate",
               "cptemplatevars", "pstemplatevars", "templatehelp",
               "templates", "templatepanel",
               "previewtemplate",
               "setdroppedtemplate", "showdroppedtemplate", "cleardroppedtemplate"]
    for name in RT_DEAD:
        pat = re.compile(r'^    app\.add_handler\(CommandHandler\("' + re.escape(name) +
                         r'",\s*cmd_[A-Za-z0-9_]+\s*\)\)\n', re.M)
        if not pat.search(src):
            print(f"[FAIL] {P} :: RT_REG {name}: not found, aborting file")
            FAILED.append(f"{P}:RT_REG:{name}")
            src = None
            break
        src = pat.sub("", src, count=1)
        print(f"[ok] {P} :: RT_REG {name}")
    if src is not None:
        # Cosmetic: drop the two now-empty section comments (warn only).
        for cmt in ["    # CheesePad / PinkSale — owner-editable premium emoji IDs\n",
                    "    # CheesePad / PinkSale — owner-editable templates (channel post + details page)\n"]:
            if cmt in src:
                src = src.replace(cmt, "", 1)
                print(f"[ok] {P} :: RT_COMMENT dropped")
            else:
                print(f"[warn] {P} :: RT_COMMENT not found (harmless, skipping)")
    if src is not None:
        # ── Register /newbutton + /newcmd (after /ownerhelp).
        pat = re.compile(r'(    app\.add_handler\(CommandHandler\("ownerhelp",\s+cmd_ownerhelp\)\)\n)')
        m = pat.search(src)
        if not m:
            print(f"[FAIL] {P} :: RT_ADD_NEWBTN: ownerhelp registration not found, aborting file")
            FAILED.append(f"{P}:RT_ADD_NEWBTN")
            src = None
        else:
            src = pat.sub(m.group(1) +
                          '    app.add_handler(CommandHandler("newbutton",         cmd_newbutton))\n'
                          '    app.add_handler(CommandHandler("newcmd",            cmd_newcmd))\n',
                          src, count=1)
            print(f"[ok] {P} :: RT_ADD_NEWBTN")
    if src is not None:
        src = src.rstrip() + f"\n# {MARK}\n"
        open(P, "w", encoding="utf-8").write(src)
        print(f"[ok] {P}: written")
else:
    print(f"{P}: already patched, skipping")

print()
if FAILED:
    print("SOME FAILED - check output above")
    print("FAILED:", ", ".join(FAILED))
    sys.exit(1)
print("ALL OK")
print("verify with: python3 -c \"import py_compile; py_compile.compile('commands.py', doraise=True); py_compile.compile('runtime.py', doraise=True); print('OK')\"")
