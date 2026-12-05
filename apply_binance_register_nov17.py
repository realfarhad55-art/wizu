#!/usr/bin/env python3
# apply_binance_register_nov17.py -- VPS-only, one-time.
# Registers the Binance Hot Tokens feature:
#   1. Adds "binance_trending" to _PIECES in bot.py (before "runtime").
#   2. Adds register_binance_trending(app) in runtime.py after register_skipcall.
# Fail-safe: every anchor must occur exactly once or NOTHING is written.
# Idempotent (marker BN_REG_NOV17). Backups: bot.py.bak_bn_reg_nov17,
# runtime.py.bak_bn_reg_nov17. Run: python3 apply_binance_register_nov17.py
import os

MARKER = "BN_REG_NOV17"
HERE = "/opt/bot"


def patch(path, anchor, replacement, label):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("[skip] %s already patched (%s)" % (label, MARKER))
        return True
    n = src.count(anchor)
    if n != 1:
        print("[FAIL] %s: anchor found %d times (need exactly 1), NOTHING written" % (label, n))
        return False
    bak = path + ".bak_bn_reg_nov17"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(anchor, replacement))
    print("[ok] %s patched (backup %s)" % (label, bak))
    return True


def main():
    ok = True
    # Edit 1: bot.py _PIECES, add binance_trending before runtime.
    a1 = '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "runtime"]'
    r1 = '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "binance_trending", "runtime"]  # BN_REG_NOV17'
    ok = patch(os.path.join(HERE, "bot.py"), a1, r1, "bot.py _PIECES") and ok
    # Edit 2: runtime.py, register after register_skipcall.
    a2 = '    register_skipcall(app)     # Call Fix top button (skipcall.py)'
    r2 = ('    register_skipcall(app)     # Call Fix top button (skipcall.py)\n'
          '    register_binance_trending(app)  # Binance Hot Tokens (binance_trending.py)  # BN_REG_NOV17')
    ok = patch(os.path.join(HERE, "runtime.py"), a2, r2, "runtime.py register") and ok
    if ok:
        print("[done] Binance feature registered. Restart the bot (systemctl restart bot.service) to load it.")
    else:
        print("[ABORT] one or more anchors did not match. No files were changed for the failed edit.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
