# FloodWait fix (Nov 17 2026): stop resolving every channel by username on
# every restart. Telegram rate-limits ResolveUsername; the bot hit it for
# DAYS (waits up to ~11h), so no channel could be joined and the accounts
# risk a Telegram limit/ban. ROOT CAUSE: the session is a StringSession, so
# the entity cache starts EMPTY on every restart and each get_entity(@name)
# becomes a ResolveUsername call, fired 8 at a time.
#
# FIX: persist resolved channel IDs to data/channel_ids.json. A numeric ID
# resolves via the entity cache / GetChannels, NOT ResolveUsername. Only
# channels missing from the file are resolved by username, one at a time,
# with a delay. Also lowers startup resolve concurrency 8 -> 2.
#
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "FLOODWAIT_FIX_NOV17"

# ── core.py: ID cache helpers + 2nd userbot loop uses saved IDs ──
P = "core.py"
src = open(P, encoding="utf-8").read()
if MARK not in src:
    # 1) Helpers, right after DATA_DIR.
    anchor = 'DATA_DIR = os.environ.get("DATA_DIR", ".")'
    assert anchor in src, "core.py DATA_DIR anchor not found"
    helpers = anchor + '''

# ── channel ID cache (FLOODWAIT_FIX_NOV17) ────────────────────────────────
# A numeric channel ID resolves from Telethon's entity cache / GetChannels,
# NOT via ResolveUsername, so it never triggers a flood-wait. Save every
# resolved ID here; on the next restart, usernames are only resolved for
# channels missing from this file.
_CHANNEL_IDS_FILE = os.path.join(DATA_DIR, "channel_ids.json")
_channel_ids = {}
try:
    _channel_ids = json.load(open(_CHANNEL_IDS_FILE, encoding="utf-8"))
    if not isinstance(_channel_ids, dict):
        _channel_ids = {}
except Exception:
    _channel_ids = {}

def _get_saved_channel_id(username):
    try:
        v = _channel_ids.get(str(username).lstrip("@").lower())
        return int(v) if v else None
    except Exception:
        return None

def _save_channel_id(username, cid):
    try:
        _channel_ids[str(username).lstrip("@").lower()] = int(cid)
        _tmp = _CHANNEL_IDS_FILE + ".tmp"
        json.dump(_channel_ids, open(_tmp, "w", encoding="utf-8"))
        os.replace(_tmp, _CHANNEL_IDS_FILE)
    except Exception:
        pass'''
    src = src.replace(anchor, helpers, 1)
    # 2) 2nd userbot loop: try the saved ID before the username.
    old = """                for ch in missing:
                    try:
                        ent = await asyncio.wait_for(c.get_entity(ch), timeout=10)"""
    new = """                for ch in missing:
                    try:
                        _saved_id = _get_saved_channel_id(ch)
                        if _saved_id:
                            try:
                                ent = await asyncio.wait_for(c.get_entity(_saved_id), timeout=10)
                            except Exception:
                                ent = await asyncio.wait_for(c.get_entity(ch), timeout=10)
                        else:
                            ent = await asyncio.wait_for(c.get_entity(ch), timeout=10)
                        if ent is not None and getattr(ent, "id", None):
                            _save_channel_id(ch, ent.id)"""
    assert old in src, "core.py 2nd-userbot anchor not found"
    src = src.replace(old, new, 1)
    bak = P + ".bak_flood17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    src = src.rstrip() + f"\n# {MARK}\n"
    open(P, "w", encoding="utf-8").write(src)
    print("core.py patched: channel ID cache + 2nd userbot uses saved IDs")
else:
    print("core.py already patched")

# ── dropped_call.py: realtime resolve uses saved IDs + concurrency 8 -> 2 ──
P = "dropped_call.py"
src = open(P, encoding="utf-8").read()
if MARK not in src:
    old = '''        _rt_sem = asyncio.Semaphore(int(os.environ.get("RT_RESOLVE_CONCURRENCY", "8") or 8))

        async def _resolve_one(ch):
            async with _rt_sem:
                ent = None
                try:
                    ent = await asyncio.wait_for(userbot_client.get_entity(ch), timeout=10)
                except Exception:
                    ent = None'''
    new = '''        _rt_sem = asyncio.Semaphore(int(os.environ.get("RT_RESOLVE_CONCURRENCY", "2") or 2))

        async def _resolve_one(ch):
            async with _rt_sem:
                ent = None
                try:
                    _sid = _get_saved_channel_id(ch)
                    if _sid:
                        try:
                            ent = await asyncio.wait_for(userbot_client.get_entity(_sid), timeout=10)
                        except Exception:
                            ent = None
                    if ent is None:
                        ent = await asyncio.wait_for(userbot_client.get_entity(ch), timeout=10)
                    if ent is not None and getattr(ent, "id", None):
                        _save_channel_id(ch, ent.id)
                except Exception:
                    ent = None
                await asyncio.sleep(0.5)'''
    assert old in src, "dropped_call.py _resolve_one anchor not found"
    src = src.replace(old, new, 1)
    bak = P + ".bak_flood17"
    if not os.path.exists(bak):
        shutil.copy2(P, bak)
        print(f"[ok] backup: {os.path.basename(bak)}")
    src = src.rstrip() + f"\n# {MARK}\n"
    open(P, "w", encoding="utf-8").write(src)
    print("dropped_call.py patched: realtime resolve uses saved IDs, concurrency 2")
else:
    print("dropped_call.py already patched")

print("verify with: python3 -c \"import py_compile; py_compile.compile('core.py', doraise=True); py_compile.compile('dropped_call.py', doraise=True); print('OK')\"")
