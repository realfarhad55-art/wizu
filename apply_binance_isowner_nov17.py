#!/usr/bin/env python3
# apply_binance_isowner_nov17.py -- VPS-only, one-time.
# FIX: binance_trending.py calls _is_owner(update) but the live code has no
# such helper (core.py has OWNER_IDS + load_admins + is_admin_or_owner only),
# so every Binance owner command crashed with NameError and never replied.
# This adds a local _is_owner(update) right before cmd_binancetrend.
# Fail-safe: anchor must occur exactly once or NOTHING is written.
# Idempotent (marker BN_ISOWNER_NOV17). Backup: binance_trending.py.bak_bn_isowner_nov17.
import os

MARKER = "BN_ISOWNER_NOV17"
PATH = "/opt/bot/binance_trending.py"

ANCHOR = "async def cmd_binancetrend(update, context):\n    if not _is_owner(update):"

HELPER = '''def _is_owner(update):
    """Owner check for this piece. OWNER_IDS and load_admins come from
    core.py (loaded before this piece); the live code has is_admin_or_owner
    but no _is_owner helper, so define it here."""
    try:
        uid = update.effective_user.id if update is not None and update.effective_user is not None else None
    except Exception:
        return False
    if not uid:
        return False
    try:
        if uid in OWNER_IDS:
            return True
    except NameError:
        pass
    try:
        return uid in load_admins()
    except Exception:
        return False


'''


def main():
    with open(PATH, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("[skip] binance_trending.py already patched (%s)" % MARKER)
        return 0
    n = src.count(ANCHOR)
    if n != 1:
        print("[FAIL] anchor found %d times (need exactly 1), NOTHING written" % n)
        return 1
    with open(PATH + ".bak_bn_isowner_nov17", "w", encoding="utf-8") as f:
        f.write(src)
    new = src.replace(ANCHOR, HELPER + ANCHOR, 1)
    # Tag the helper so a re-run is detected.
    new = new.replace('"""Owner check for this piece.',
                      '"""Owner check for this piece. [%s]' % MARKER, 1)
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(new)
    print("[ok] binance_trending.py patched (backup %s)" % (PATH + ".bak_bn_isowner_nov17"))
    print("[done] _is_owner added. Restart the bot (systemctl restart bot.service) to load it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
