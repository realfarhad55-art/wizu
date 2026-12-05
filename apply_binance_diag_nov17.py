# Binance userbot diagnostic (Nov 17): log which path _bn_post takes and why.
# VPS-only one-time patch. Run from /opt/bot. Idempotent, marker BN_DIAG_NOV17.
# Applies to binance_trending.py (51,756 B). Backs up to binance_trending.py.bak_bn_diag_nov17.
import os, sys

P = "binance_trending.py"
MARK = "BN_DIAG_NOV17"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already applied, skipping")
    sys.exit(0)

# 1) Log userbot availability right after ub = _bn_ub()
old1 = "    ub = _bn_ub()\n"
new1 = (
    "    ub = _bn_ub()\n"
    "    print('binance diag: userbot=%s old_id=%s' % (('yes' if ub else 'NO'), old_id), flush=True)  # BN_DIAG_NOV17\n"
)
assert src.count(old1) == 1, "anchor1"
src = src.replace(old1, new1)

# 2) Log userbot edit outcome (success and failure reason)
old2 = (
    "            await ub.edit_message(chat, old_id, plain, formatting_entities=ents)\n"
    "            st[\"pinned_msg_id\"] = old_id\n"
    "            _bn_save_state(st)\n"
    "            return True, old_id\n"
    "        except Exception:\n"
    "            pass\n"
)
new2 = (
    "            await ub.edit_message(chat, old_id, plain, formatting_entities=ents)\n"
    "            print('binance diag: userbot edit %s OK' % old_id, flush=True)  # BN_DIAG_NOV17\n"
    "            st[\"pinned_msg_id\"] = old_id\n"
    "            _bn_save_state(st)\n"
    "            return True, old_id\n"
    "        except Exception as e:\n"
    "            print('binance diag: userbot edit %s FAILED: %s' % (old_id, e), flush=True)  # BN_DIAG_NOV17\n"
)
assert src.count(old2) == 1, "anchor2"
src = src.replace(old2, new2)

# 3) Log bot edit outcome (success and failure reason)
old3 = (
    "            await bot.edit_message_text(text, chat_id=chat, message_id=old_id,\n"
    "                                        parse_mode=\"HTML\")\n"
    "            st[\"pinned_msg_id\"] = old_id\n"
    "            _bn_save_state(st)\n"
    "            return True, old_id\n"
)
new3 = (
    "            await bot.edit_message_text(text, chat_id=chat, message_id=old_id,\n"
    "                                        parse_mode=\"HTML\")\n"
    "            print('binance diag: bot edit %s OK' % old_id, flush=True)  # BN_DIAG_NOV17\n"
    "            st[\"pinned_msg_id\"] = old_id\n"
    "            _bn_save_state(st)\n"
    "            return True, old_id\n"
)
assert src.count(old3) == 1, "anchor3"
src = src.replace(old3, new3)

open(P + ".bak_bn_diag_nov17", "w", encoding="utf-8").write(open(P, encoding="utf-8").read())
open(P, "w", encoding="utf-8").write(src)
print("diag patch applied OK (3/3)")
