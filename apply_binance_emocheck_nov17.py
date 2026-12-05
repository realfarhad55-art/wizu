# Binance emoji ID capture (Nov 17): add /bnemojicheck so the owner can send the
# real emojis and the bot replies with their true document IDs.
# VPS-only one-time patch. Run from /opt/bot. Idempotent, marker BN_EMOCHECK_NOV17.
# Applies to binance_trending.py (51,756 B + diag). Backs up to .bak_bn_emocheck_nov17.
import sys

P = "binance_trending.py"
MARK = "BN_EMOCHECK_NOV17"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already applied, skipping")
    sys.exit(0)

# 1) Waiting set + command handler (placed right before register_binance_trending)
anchor = "def register_binance_trending(app):"
assert src.count(anchor) == 1, "anchor register"
helper = (
    "_BN_EMOCHECK_WAIT = set()  # BN_EMOCHECK_NOV17\n"
    "\n"
    "\n"
    "async def cmd_bnemojicheck(update, context):  # BN_EMOCHECK_NOV17\n"
    "    \"\"\"Owner-only: ask the owner to send the real Binance emojis.\"\"\"\n"
    "    if not _is_owner(update.effective_user.id):\n"
    "        return\n"
    "    _BN_EMOCHECK_WAIT.add(update.effective_user.id)\n"
    "    await update.effective_message.reply_text(\n"
    "        \"Ab wo emojis bhejo jo post me chahiye: pehle teer wali, phir number 1, \"\n"
    "        \"phir BNB icon, phir LIVE wali. Ek hi message me 4 emojis bhej do.\")\n"
    "\n"
    "\n"
    "async def _bn_emocheck_message(update, context):  # BN_EMOCHECK_NOV17\n"
    "    \"\"\"Capture custom emoji IDs from the owner's reply to /bnemojicheck.\"\"\"\n"
    "    uid = update.effective_user.id\n"
    "    if uid not in _BN_EMOCHECK_WAIT:\n"
    "        return False\n"
    "    ids = _bn_capture_emojis(update.effective_message)\n"
    "    _BN_EMOCHECK_WAIT.discard(uid)\n"
    "    if not ids:\n"
    "        await update.effective_message.reply_text(\n"
    "            \"Koi custom emoji nahi mili. Dobara /bnemojicheck bhejo aur phir \"\n"
    "            \"emojis bhej do.\")\n"
    "        return True\n"
    "    lines = [\"Captured IDs (is order me):\"] + [\n"
    "        \"%d. %s\" % (i + 1, cid) for i, cid in enumerate(ids)]\n"
    "    lines.append(\"Inko screenshot karke bhej do.\")\n"
    "    await update.effective_message.reply_text(\"\\n\".join(lines))\n"
    "    return True\n"
    "\n"
    "\n"
)
src = src.replace(anchor, helper + anchor, 1)

# 2) Register the command + a high-priority message handler (group=-2 runs first)
old_reg = "    app.add_handler(CommandHandler(\"bnlist\", cmd_bnlist))\n"
assert src.count(old_reg) == 1, "anchor bnlist"
new_reg = (
    "    app.add_handler(CommandHandler(\"bnlist\", cmd_bnlist))\n"
    "    app.add_handler(CommandHandler(\"bnemojicheck\", cmd_bnemojicheck))  # BN_EMOCHECK_NOV17\n"
    "    app.add_handler(MessageHandler(  # BN_EMOCHECK_NOV17\n"
    "        filters.ChatType.PRIVATE & filters.TEXT, _bn_emocheck_message), group=-2)\n"
)
src = src.replace(old_reg, new_reg, 1)

# 3) _bn_emocheck_message returns True/False; MessageHandler needs a coroutine
# that does not block the wizard. It already returns True when it handled the
# message, but the wizard handler (group=-1) will also see it. That is fine:
# the wizard only acts when a bnadd flow is active.
open(P + ".bak_bn_emocheck_nov17", "w", encoding="utf-8").write(open(P, encoding="utf-8").read())
open(P, "w", encoding="utf-8").write(src)
print("emocheck patch applied OK")
