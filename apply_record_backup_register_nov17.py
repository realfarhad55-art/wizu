#!/usr/bin/env python3
# apply_record_backup_register_nov17.py -- VPS-only, one-time.
# Registers the Record Backup to private channel feature:
#   1. Adds "record_backup" to _PIECES in bot.py (before "runtime").
#   2. Adds register_record_backup(app, job_queue) in runtime.py after
#      register_binance_trending.
# Fail-safe: every anchor must occur exactly once or NOTHING is written.
# Idempotent (marker RB_REG_NOV17). Backups: bot.py.bak_rb_reg_nov17,
# runtime.py.bak_rb_reg_nov17. Run: python3 apply_record_backup_register_nov17.py
import os

MARKER = "RB_REG_NOV17"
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
    bak = path + ".bak_rb_reg_nov17"
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(anchor, replacement))
    print("[ok] %s patched (backup %s)" % (label, bak))
    return True


def main():
    ok = True
    # Edit 1: bot.py _PIECES, add record_backup before runtime.
    a1 = '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "binance_trending", "runtime"]'
    r1 = '_PIECES = ["core", "launchpad", "dropped_call", "x_alert", "leaderboard", "commands", "most_shared", "skipcall", "champion_rankup", "binance_trending", "record_backup", "runtime"]  # RB_REG_NOV17'
    ok = patch(os.path.join(HERE, "bot.py"), a1, r1, "bot.py _PIECES") and ok
    # Edit 2: runtime.py, register after register_binance_trending.
    a2 = '    register_binance_trending(app)  # Binance Hot Tokens (binance_trending.py)'
    r2 = ('    register_binance_trending(app)  # Binance Hot Tokens (binance_trending.py)\n'
          '    register_record_backup(app, job_queue)  # Record backup to private channel (record_backup.py)  # RB_REG_NOV17')
    ok = patch(os.path.join(HERE, "runtime.py"), a2, r2, "runtime.py register") and ok
    if ok:
        print("[done] Record backup registered. Restart the bot (systemctl restart bot.service) to load it.")
    else:
        print("[ABORT] one or more anchors did not match. No files were changed for the failed edit.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
