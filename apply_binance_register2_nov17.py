#!/usr/bin/env python3
# apply_binance_register2_nov17.py -- VPS-only, one-time.
# Runtime.py fix only: bot.py _PIECES is already patched (BN_REG_NOV17).
# Adds register_binance_trending(app) right after the register_skipcall(app)
# call in runtime.py. Line-based, so comment spacing does not matter.
# Fail-safe: exactly one register_skipcall call line or NOTHING is written.
# Idempotent (marker BN_REG2_NOV17). Backup: runtime.py.bak_bn_reg2_nov17.
import os

MARKER = "BN_REG2_NOV17"
PATH = "/opt/bot/runtime.py"
NEW_LINE = "    register_binance_trending(app)  # Binance Hot Tokens (binance_trending.py)  # BN_REG2_NOV17"


def main():
    with open(PATH, encoding="utf-8") as f:
        lines = f.read().splitlines(keepends=True)
    if any(MARKER in ln for ln in lines):
        print("[skip] runtime.py already patched (%s)" % MARKER)
        return 0
    # Find the call line: stripped starts with register_skipcall(app), not a def.
    hits = [i for i, ln in enumerate(lines)
            if ln.strip().startswith("register_skipcall(app)")
            and not ln.strip().startswith("def ")]
    if len(hits) != 1:
        print("[FAIL] register_skipcall call line found %d times (need exactly 1), NOTHING written" % len(hits))
        return 1
    i = hits[0]
    indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
    new_line = indent + NEW_LINE.lstrip() + "\n"
    with open(PATH + ".bak_bn_reg2_nov17", "w", encoding="utf-8") as f:
        f.writelines(lines)
    lines.insert(i + 1, new_line)
    with open(PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("[ok] runtime.py patched (backup %s)" % (PATH + ".bak_bn_reg2_nov17"))
    print("[done] Binance feature registered. Restart the bot (systemctl restart bot.service) to load it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
