# Signal-post name-cap fix (Nov 17 2026) — the "3x SIGNAL" post
# (build_wizrad_intelligence_text in x_alert.py) showed the channel name
# with a lowercase first letter (@c4_crypto) in the title, the Caller line
# and the Top Callers list. The Nov 17 name-cap rule says: first letter
# CAPITAL everywhere a channel name appears. The X-alert header was fixed
# then; this Details/SIGNAL template was missed.
# Fix: display names go through _display_handle (first upper, rest lower:
# c4_crypto -> C4_crypto, TRENCHMARKGEMS -> Trenchmarkgems). The t.me URL
# keeps the raw lowercase handle.
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "SIGNAL_NAMECAP_NOV17"
P = "x_alert.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already fixed")
    raise SystemExit(0)

# 1) Display handle next to the raw channel (raw stays for the URL).
old = '    channel  = call.get("channel", "?")\n'
new = ('    channel  = call.get("channel", "?")\n'
       '    channel_disp = _display_handle(channel)\n')
assert old in src, "signal channel anchor not found"
bak = P + ".bak_signamecap17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
src = src.replace(old, new, 1)
print("[ok] channel_disp added")

# 2) Title + Caller line use the display handle.
old2 = """        f'{_wtge("title","📔")} <b>@{html.escape(channel)} — {x_shown:g}x SIGNAL</b>\\n\\n\\n'
        f'{_wtge("caller","🔮")} Caller: @{html.escape(channel)}\\n'"""
new2 = """        f'{_wtge("title","📔")} <b>@{html.escape(channel_disp)} — {x_shown:g}x SIGNAL</b>\\n\\n\\n'
        f'{_wtge("caller","🔮")} Caller: @{html.escape(channel_disp)}\\n'"""
assert old2 in src, "signal title/caller anchor not found"
src = src.replace(old2, new2, 1)
print("[ok] title + Caller line capped")

# 3) Top Callers list uses the display handle.
old3 = """    top_lines = "\\n".join(f"• @{ch} — {r:.1f}x" for ch, r in top8) if top8 else "• No other callers yet\""""
new3 = """    top_lines = "\\n".join(f"• @{_display_handle(ch)} — {r:.1f}x" for ch, r in top8) if top8 else "• No other callers yet\""""
assert old3 in src, "signal top-callers anchor not found"
src = src.replace(old3, new3, 1)
print("[ok] Top Callers list capped")

src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("verify with: python3 -c \"import py_compile; py_compile.compile('x_alert.py', doraise=True); print('OK')\"")
