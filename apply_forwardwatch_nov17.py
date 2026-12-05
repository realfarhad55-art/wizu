# Forward Watch registration + 4 small fixes (Nov 17 2026).
# 1) Register forward_watch (daily check + Warn/Ignore callbacks).
# 2) CA card balancing: if the Socials row stands alone at the bottom,
#    move the last 3 market rows (Buys/Sells, Liq/MC, Vol/MC) down to join
#    it, so the bottom group has 4 rows and nothing stands alone.
# 3) Anonymous admin: group CA handler also accepts messages from
#    anonymous admins (from_user None, sender_chat set) and photo captions.
# 4) Scanning placeholder: premium-emoji "Wait, I'm scanning, dear..."
#    (emoji 5846193940105012285), edited with details when ready.
# 5) Group welcome: user's emoji IDs + wording (title bold).
# VPS-only one-time patch. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "FWATCH_NOV17"

def patch_file(path, edits):
    if not os.path.exists(path):
        print(f"[skip] {path} not found")
        return False
    text = open(path, encoding="utf-8").read()
    if MARK in text:
        print(f"[ok] {path} already patched")
        return True
    bak = path + ".bak_fw17"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    for name, old, new in edits:
        if old not in text:
            print(f"[FAIL] {path} :: {name}: anchor not found, aborting file")
            return False
        text = text.replace(old, new, 1)
        print(f"[ok] {path} :: {name}")
    text = text + f"\n# {MARK}\n"
    open(path, "w", encoding="utf-8").write(text)
    return True

# ---------------- bot.py: add forward_watch to _PIECES ----------------
bot_edits = [
    ("PIECES_FW",
     '    "binance_trending",',
     '    "binance_trending",\n'
     '    "forward_watch",'),
]
ok_bot = patch_file("bot.py", bot_edits)

# ---------------- runtime.py: register + welcome emojis ----------------
rt_edits = [
    ("REGISTER_FW",
     "    register_binance_trending(app)",
     "    register_binance_trending(app)\n"
     "    try:\n"
     "        register_forward_watch(app)\n"
     "    except Exception:\n"
     "        pass  # forward_watch optional"),
    ("WELCOME_EMOJIS",
     "            if chat.type in (\"group\", \"supergroup\"):\n"
     "                crystal = _drop_emoji_tag(5821384894743324105, \"🔮\")\n"
     "                spark = _drop_emoji_tag(DROP_SPARK_EMOJI, \"⚡\")\n"
     "                try:\n"
     "                    await context.bot.send_message(\n"
     "                        chat.id,\n"
     "                        f\"{crystal} <b>Hello! WizardScan is now live in this group.</b>\\n\\n\"\n"
     "                        \"I will share full details for every CA or chart link you post here — \"\n"
     "                        \"market cap, liquidity, holders, security checks and risk.\\n\\n\"\n"
     "                        f\"{spark} <b>2X alerts:</b> when a shared token hits 2X, I will post a 2X alert right here in this group.\\n\"\n"
     "                        f\"{spark} <b>/pnl is coming soon</b> — check your call's profit and loss right in the group.\\n\\n\"\n"
     "                        \"Just paste a CA or send <code>/ca &lt;address&gt;</code> to try it.\",",
     "            if chat.type in (\"group\", \"supergroup\"):\n"
     "                hello_em = _drop_emoji_tag(6044119257308995249, \"👋\")\n"
     "                bell_em = _drop_emoji_tag(6044166381690166762, \"🔔\")\n"
     "                scan_em = _drop_emoji_tag(5846193940105012285, \"🔍\")\n"
     "                try:\n"
     "                    await context.bot.send_message(\n"
     "                        chat.id,\n"
     "                        f\"{hello_em} <b>Hello! WizardScan is now live in this group.</b>\\n\\n\"\n"
     "                        \"I will share full details for every CA or chart link you post here — \"\n"
     "                        \"market cap, liquidity, holders, security checks and risk.\\n\\n\"\n"
     "                        f\"{bell_em} <b>2X alerts:</b> when a shared token hits 2X, I will post a 2X alert right here in this group.\\n\"\n"
     "                        f\"{bell_em} <b>/pnl is coming soon</b> — check your call's profit and loss right in the group.\\n\\n\"\n"
     "                        f\"{scan_em} Just paste a CA, I will give you details.\","),
]
ok_rt = patch_file("runtime.py", rt_edits)

# ---------------- dropped_call.py: CA card balancing ----------------
dc_edits = [
    ("SOCIALS_BALANCE",
     "    # ── assemble (sections: khali section kabhi blank line nahi banata) ──\n"
     "    head = [f\"{title_em} <b>{html.escape(header_text)}</b>\"]",
     "    # ── balance (Nov 17 2026): if the Socials row would stand alone at\n"
     "    # the bottom, move the last 3 market rows down to join it, so the\n"
     "    # bottom group has 4 rows and nothing stands alone. The moved rows\n"
     "    # keep their tree emojis by re-rendering as one group with Socials.\n"
     "    _moved = []\n"
     "    if socials_line and len(g1) >= 6:\n"
     "        _moved = g1[-3:]\n"
     "        g1 = g1[:-3]\n"
     "    # ── assemble (sections: khali section kabhi blank line nahi banata) ──\n"
     "    head = [f\"{title_em} <b>{html.escape(header_text)}</b>\"]"),
    ("SOCIALS_BALANCE_ASSEMBLE",
     "    if socials_line:\n"
     "        sections.append([socials_line])",
     "    if _moved or socials_line:\n"
     "        _bot_lines = _render_group(_moved) if _moved else []\n"
     "        if socials_line:\n"
     "            if _bot_lines:\n"
     "                # Re-tree the moved rows (top/mid) and give Socials the\n"
     "                # bottom branch so the group reads as one connected tree.\n"
     "                _bot_lines = [\n"
     "                    _ln.replace(top_t, mid_t, 1) if i == 0 and len(_bot_lines) > 1 else _ln\n"
     "                    for i, _ln in enumerate(_bot_lines)\n"
     "                ]\n"
     "                _bot_lines.append(socials_line)\n"
     "                sections.append(_bot_lines)\n"
     "            else:\n"
     "                sections.append([socials_line])\n"
     "        else:\n"
     "            sections.append(_bot_lines)"),
]
ok_dc = patch_file("dropped_call.py", dc_edits)

# ---------------- commands.py: scanning msg + anon admin ----------------
cmd_edits = [
    ("SCANNING_MSG",
     "    placeholder = await message.reply_text(\"🔍 Scanning CA...\",\n"
     "                                           disable_web_page_preview=True)",
     "    placeholder = await message.reply_text(\n"
     "        '<tg-emoji emoji-id=\"5846193940105012285\">🔍</tg-emoji> '\n"
     "        \"Wait, I'm scanning, dear...\",\n"
     "        parse_mode=\"HTML\", disable_web_page_preview=True)"),
    ("ANON_ADMIN_GROUP",
     "async def on_ca_group_text(update: Update, context: ContextTypes.DEFAULT_TYPE):\n"
     "    \"\"\"Group me CA paste (bot admin) -> TOKEN's DATA card.\"\"\"\n"
     "    msg = update.message\n"
     "    if not msg or not msg.text:\n"
     "        return\n"
     "    user = msg.from_user\n"
     "    if user and user.is_bot:\n"
     "        return\n"
     "    ca = extract_ca_text(msg.text)",
     "async def on_ca_group_text(update: Update, context: ContextTypes.DEFAULT_TYPE):\n"
     "    \"\"\"Group me CA paste (bot admin) -> TOKEN's DATA card.\n"
     "    (Nov 17 2026) Anonymous admins bhi: unka from_user None hota hai,\n"
     "    sender_chat group hota hai — unhe skip nahi karna. Caption bhi.\"\"\"\n"
     "    msg = update.message\n"
     "    if not msg:\n"
     "        return\n"
     "    text = msg.text or msg.caption or \"\"\n"
     "    if not text:\n"
     "        return\n"
     "    user = msg.from_user\n"
     "    if user and user.is_bot:\n"
     "        return\n"
     "    ca = extract_ca_text(text)"),
]
ok_cmd = patch_file("commands.py", cmd_edits)

# ---------------- runtime.py: gate also allows anon-admin CA + captions ----------------
rt2_edits = [
    ("GATE_ANON_CAPTION",
     "    _m = update.effective_message\n"
     "    _t = (getattr(_m, \"text\", \"\") or \"\") if _m else \"\"",
     "    _m = update.effective_message\n"
     "    _t = (getattr(_m, \"text\", \"\") or getattr(_m, \"caption\", \"\") or \"\") if _m else \"\""),
]
ok_rt2 = patch_file("runtime.py", rt2_edits)

print("done" if (ok_bot and ok_rt and ok_dc and ok_cmd and ok_rt2) else "SOME FAILED - check output above")
print("verify with: python3 -c \"import py_compile; [py_compile.compile(f, doraise=True) for f in ('bot.py','runtime.py','dropped_call.py','commands.py')]; print('OK')\"")
