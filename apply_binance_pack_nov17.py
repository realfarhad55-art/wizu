# Install the Binance emoji pack on the userbot account (@yowziuh) so its
# custom emojis render. The pack was made on @Mr_Fannn_C; @yowziuh does not
# have it, so Telegram falls back to plain text. Pack short name:
# WizardScanBinanceHotTrending.
# VPS-only one-time patch. Run from /opt/bot. Idempotent, marker BN_PACK_NOV17.
import sys

P = "binance_trending.py"
MARK = "BN_PACK_NOV17"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already applied, skipping")
    sys.exit(0)

# 1) Helper + flag, placed right before _bn_ub()
anchor = "def _bn_ub():"
assert src.count(anchor) == 1, "anchor _bn_ub"
helper = (
    "_BN_PACK_SHORT = \"WizardScanBinanceHotTrending\"  # BN_PACK_NOV17\n"
    "_BN_PACK_DONE = False  # BN_PACK_NOV17\n"
    "\n"
    "\n"
    "async def _bn_ensure_pack(ub):  # BN_PACK_NOV17\n"
    "    \"\"\"Install the Binance emoji pack on the userbot account once.\"\"\"\n"
    "    global _BN_PACK_DONE\n"
    "    if _BN_PACK_DONE or not ub:\n"
    "        return\n"
    "    _BN_PACK_DONE = True\n"
    "    try:\n"
    "        from telethon.tl.functions.messages import InstallStickerSetRequest\n"
    "        from telethon.tl.types import InputStickerSetShortName\n"
    "        await ub(InstallStickerSetRequest(\n"
    "            stickerset=InputStickerSetShortName(short_name=_BN_PACK_SHORT),\n"
    "            archived=False))\n"
    "        print('binance diag: pack installed on userbot', flush=True)\n"
    "    except Exception as e:\n"
    "        print('binance diag: pack install failed: %s' % e, flush=True)\n"
    "\n"
    "\n"
)
src = src.replace(anchor, helper + anchor, 1)

# 2) Call it in _bn_post right after ub = _bn_ub()
old = "    ub = _bn_ub()\n"
assert src.count(old) == 1, "anchor ub"
new = (
    "    ub = _bn_ub()\n"
    "    await _bn_ensure_pack(ub)  # BN_PACK_NOV17\n"
)
src = src.replace(old, new, 1)

open(P + ".bak_bn_pack_nov17", "w", encoding="utf-8").write(open(P, encoding="utf-8").read())
open(P, "w", encoding="utf-8").write(src)
print("pack patch applied OK")
