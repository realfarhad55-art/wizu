#!/usr/bin/env python3
# apply_binance_oh_nov17.py - VPS-only one-time patch.
# Adds a "binance" panel to Owner Help in commands.py:
#   1. "binance" entry in _OH_PANELS_RAW
#   2. "binance" in _OH_ORDER (last, so it shows at the end of the menu)
#   3. "binance" entry in OH_CMD_TUTORIALS
# Uses ONLY the existing oh:p: / oh:cmds: / oh:cmd: callback paths that
# cb_ownerhelp already handles. No new callback handler is added.
# Idempotent (marker BN_OH_NOV17). Backup: commands.py.bak_bn_oh_nov17.
# Run from /opt/bot:  python3 apply_binance_oh_nov17.py
# Test against a copy: python3 apply_binance_oh_nov17.py /path/to/commands.py
import sys
import shutil
import py_compile

MARKER = "BN_OH_NOV17"

# --- Edit 1: add "binance" panel to _OH_PANELS_RAW ---
A1_OLD = r'''         ("🤖 /ask", "oh:tip:ask")]),
}'''
A1_NEW = r'''         ("🤖 /ask", "oh:tip:ask")]),
    "binance": ("📈 Binance Trending",
        "📈 <b>BINANCE TRENDING - HOT TOKENS</b>\n\n"
        "Binance ke top tokens ki pinned post (post 137) yahan se control karo.\n\n"
        "➕ <b>Manual listing</b> - dev ka token list karo, chain + rank + link + duration\n"
        "🗑 <b>Remove</b> - manual listing waqt se pehle hatao\n"
        "🔄 <b>Reset</b> - kisi aik chain ki list reset karo, purane tokens hat jayenge\n"
        "📋 <b>List</b> - saari manual listings dekho\n\n"
        "ℹ️ Post har 6 ghante me khud update hoti hai.",
        [("➕ Token list karo", "oh:cmd:bnadd"),
         ("🗑 Listing hatao", "oh:cmd:bnremove"),
         ("🔄 Chain reset", "oh:cmd:bnreset"),
         ("📋 Listings dekho", "oh:cmd:bnlist"),
         ("📈 Post update karo", "oh:cmd:binancetrend"),
         ("👀 Preview dekho", "oh:cmd:binancetrendtest")]),
    # BN_OH_NOV17
}'''

# --- Edit 2: add "binance" to _OH_ORDER ---
A2_OLD = r'''_OH_ORDER = ["fix", "posts", "bot", "tpl", "lang", "xemoji", "public", "ranks", "ps",
             "kols", "links", "users", "extras", "ai"]'''
A2_NEW = r'''_OH_ORDER = ["fix", "posts", "bot", "tpl", "lang", "xemoji", "public", "ranks", "ps",
             "kols", "links", "users", "extras", "ai", "binance"]'''

# --- Edit 3: add "binance" to OH_CMD_TUTORIALS ---
A3_OLD = r'''        ('clearaitext', 'AI intro text wapas default par kar do.\nUsage: /clearaitext'),
    ],
}'''
A3_NEW = r'''        ('clearaitext', 'AI intro text wapas default par kar do.\nUsage: /clearaitext'),
    ],
    'binance': [
        ('bnadd', 'Dev ka token manually list karo. Wizard ek ek sawal poochega: symbol, chain, rank 1-5, chart link, Vol link, Vol emojis, bold line, duration 12/24/48/72h.\\nUsage: /bnadd'),
        ('bnremove', 'Manual listing waqt se pehle hatao. List dikhegi, button dabao ya direct likho.\\nUsage: /bnremove\\nExample: /bnremove BASE BRETT'),
        ('bnreset', 'Kisi AIK chain ki list reset karo. Us chain ki manual listings hat jayengi aur abhi dikh rahe purane top tokens ki jagah agle tokens aa jayenge. Baaki chains ko kuch nahi hoga. Confirm poocha jayega.\\nUsage: /bnreset <chain>\\nExample: /bnreset SOL'),
        ('bnlist', 'Saari manual listings dikhao: symbol, chain, rank, kitni der baaki, bold on/off.\\nUsage: /bnlist'),
        ('binancetrend', 'Binance trending post abhi update karo aur pinned post 137 me lagao.\\nUsage: /binancetrend'),
        ('binancetrendtest', 'Binance trending post ka preview apni DM me dekho, channel pe kuch nahi jayega.\\nUsage: /binancetrendtest'),
    ],
}'''

EDITS = [
    ("OH_PANELS_RAW binance panel", A1_OLD, A1_NEW),
    ("_OH_ORDER binance", A2_OLD, A2_NEW),
    ("OH_CMD_TUTORIALS binance", A3_OLD, A3_NEW),
]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot/commands.py"
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print("[FAIL] cannot read %s: %s" % (path, e))
        return 1
    if MARKER in text:
        print("[skip] %s already patched (marker %s present)." % (path, MARKER))
        return 0
    # Fail-safe: every anchor must exist exactly once before writing anything.
    for name, old, _new in EDITS:
        n = text.count(old)
        if n != 1:
            print("[FAIL] anchor '%s' found %d times (need exactly 1). "
                  "Nothing written." % (name, n))
            return 1
    bak = path + ".bak_bn_oh_nov17"
    try:
        shutil.copy2(path, bak)
    except OSError as e:
        print("[FAIL] cannot back up to %s: %s" % (bak, e))
        return 1
    for name, old, new in EDITS:
        text = text.replace(old, new, 1)
        print("[ok] %s" % name)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        print("[FAIL] cannot write %s: %s" % (path, e))
        return 1
    try:
        py_compile.compile(path, doraise=True)
    except Exception as e:
        shutil.copy2(bak, path)
        print("[FAIL] py_compile failed, restored from backup: %s" % e)
        return 1
    print("[done] %s patched. Backup: %s" % (path, bak))
    print("Restart the bot (systemctl restart bot.service) to load it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
