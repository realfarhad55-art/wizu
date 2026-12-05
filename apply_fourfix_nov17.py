# 4 fixes Nov 17 2026 (user-approved).
# 1) Video cache: hourly sweep deletes orphaned .mp4 files in /tmp older
#    than 2h (crash/restart leftovers; the send paths already delete after
#    posting, but orphans pile up and cause load).
# 2) Details link: dropped-call Details now shows the CA card format
#    (same as pasting a CA in the bot) instead of the small Details template.
# 3) Top Holder: merged into the security group (Freeze/Mint) so it never
#    stands alone on its own line.
# 4) Group CA reply: extract CA from chart links too (dexscreener/solscan/
#    etc. URLs), and group cooldown 5s -> 1s so replies come fast.
# VPS-only one-time patch. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "FOURFIX_NOV17"

def patch_file(path, edits):
    if not os.path.exists(path):
        print(f"[skip] {path} not found")
        return False
    text = open(path, encoding="utf-8").read()
    if MARK in text:
        print(f"[ok] {path} already patched")
        return True
    bak = path + ".bak_4fix17"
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

# ---------------- dropped_call.py ----------------
dc_edits = [
    ("DETAILS_TO_CACARD",
     "def build_drop_details_for_call(call):\n"
     "    \"\"\"Fetch + build the TOKEN's DATA text for a tracked call dict.\"\"\"\n"
     "    ca = (call or {}).get(\"ca\") or \"\"\n"
     "    chain = (call or {}).get(\"chain\") or \"SOL\"\n"
     "    symbol = (call or {}).get(\"symbol\") or \"TOKEN\"\n"
     "    data = fetch_drop_token_data(ca, chain)\n"
     "    if not data.get(\"symbol\"):\n"
     "        data[\"symbol\"] = symbol\n"
     "    return build_drop_token_details(ca, chain, symbol, data)",
     "def build_drop_details_for_call(call):\n"
     "    \"\"\"Fetch + build the TOKEN's DATA text for a tracked call dict.\n"
     "    (Nov 17 2026) Details link now shows the full CA card format\n"
     "    (same as pasting a CA in the bot), not the small Details template.\"\"\"\n"
     "    ca = (call or {}).get(\"ca\") or \"\"\n"
     "    symbol = (call or {}).get(\"symbol\") or \"TOKEN\"\n"
     "    data = fetch_ca_data(ca)\n"
     "    if not data.get(\"symbol\"):\n"
     "        data[\"symbol\"] = symbol\n"
     "    return build_ca_card(ca, data)"),
    ("TOPHOLDER_MERGE",
     "    gh_lines = _render_group(gh)\n"
     "    if gh_lines:\n"
     "        sections.append(gh_lines)\n"
     "    g2_lines = _render_group(g2)",
     "    # (Nov 17 2026) Top Holder / Dev / Insiders merge into the security\n"
     "    # group below (Freeze/Mint) so a lone Top Holder never stands alone.\n"
     "    g2 = list(gh) + list(g2)\n"
     "    g2_lines = _render_group(g2)"),
    ("EXTRACT_CA_URLS",
     "def extract_ca_text(text):\n"
     "    \"\"\"Pehla CA jo text me mile: EVM 0x pehle, phir TON, phir SOL base58.\"\"\"\n"
     "    if not text:\n"
     "        return None\n"
     "    m = ETH_CA_PATTERN.search(text)",
     "def extract_ca_text(text):\n"
     "    \"\"\"Pehla CA jo text me mile: EVM 0x pehle, phir TON, phir SOL base58.\n"
     "    (Nov 17 2026) Chart links bhi: dexscreener/solscan/etherscan/bscscan\n"
     "    URLs se CA nikalta hai (path ka aakhri segment).\"\"\"\n"
     "    if not text:\n"
     "        return None\n"
     "    try:\n"
     "        import re as _re\n"
     "        _um = _re.search(r\"(?:dexscreener\\.com|solscan\\.io/token|etherscan\\.io/token|bscscan\\.com/token|basescan\\.org/token|arbiscan\\.io/token|birdeye\\.so/token|geckoterminal\\.com)[^\\s]*?/([1-9A-HJ-NP-Za-km-z]{32,44}|0x[a-fA-F0-9]{40})(?![A-Za-z0-9])\", text)\n"
     "        if _um:\n"
     "            return _um.group(1)\n"
     "    except Exception:\n"
     "        pass\n"
     "    m = ETH_CA_PATTERN.search(text)"),
]
ok1 = patch_file("dropped_call.py", dc_edits)

# ---------------- commands.py: group cooldown 5 -> 1 ----------------
cmd_edits = [
    ("GROUP_COOLDOWN_1S",
     "_CA_GROUP_COOLDOWN = 5  # same group: repeat pastes within 5s ignore karo",
     "_CA_GROUP_COOLDOWN = 1  # (Nov 17 2026) fast group CA replies, was 5s"),
]
ok2 = patch_file("commands.py", cmd_edits)

# ---------------- record_backup.py: hourly /tmp video sweep ----------------
rb_edits = [
    ("VIDEO_SWEEP",
     "def _job(context):\n"
     "    try:\n"
     "        import asyncio as _aio\n"
     "        _aio.run(_post_record())\n"
     "    except Exception:\n"
     "        pass",
     "def _sweep_old_videos():\n"
     "    \"\"\"Delete orphaned generated .mp4 files in /tmp older than 2h.\n"
     "    Send paths already delete after posting; this catches crash /\n"
     "    restart leftovers so the disk does not fill up.\"\"\"\n"
     "    try:\n"
     "        import glob as _g\n"
     "        import os as _o\n"
     "        import time as _t\n"
     "        now = _t.time()\n"
     "        for p in _g.glob(\"/tmp/*.mp4\") + _g.glob(\"/tmp/champ-*.mp4\") + _g.glob(\"/tmp/most_shared*.mp4\"):\n"
     "            try:\n"
     "                if now - _o.path.getmtime(p) > 2 * 3600:\n"
     "                    _o.unlink(p)\n"
     "            except Exception:\n"
     "                pass\n"
     "    except Exception:\n"
     "        pass\n"
     "\n"
     "def _job(context):\n"
     "    try:\n"
     "        _sweep_old_videos()\n"
     "    except Exception:\n"
     "        pass\n"
     "    try:\n"
     "        import asyncio as _aio\n"
     "        _aio.run(_post_record())\n"
     "    except Exception:\n"
     "        pass"),
]
ok3 = patch_file("record_backup.py", rb_edits)

print("done" if (ok1 and ok2 and ok3) else "SOME FAILED - check output above")
print("verify with: python3 -c \"import py_compile; [py_compile.compile(f, doraise=True) for f in ('dropped_call.py','commands.py','record_backup.py')]; print('OK')\"")
