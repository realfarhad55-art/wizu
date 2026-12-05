#!/usr/bin/env python3
"""SPEED_NOV12 - dropped-call detection speed in dropped_call.py.\n\nNo accuracy change: the 5s pre-post MC confirm floor, the 10s\ncap, the 2-read agreement rule, the live-entry guard, the\nrescale guard and the 48s background confirm are all untouched.
Patches dropped_call.py (VPS ONLY, never GitHub).
  (D) Pre-post MC confirm (non-RH, live entries): first confirm\n      read starts after 0.5s (was 2.0s). Floor/cap/agreement\n      unchanged — the loop just gets more attempts inside\n      the 10s cap when an API is slow, so a live entry\n      confirms closer to the 5s floor instead of near 10s.\n  (E) Realtime re-resolve loop: every 3 min, retry up to 10\n      channels the startup resolve missed (2026-11-11: 0/138\n      resolved after a FloodWait storm). Same _resolve_one,\n      same 1.5s pacing as the 2nd-userbot loop — bounded.

Usage: cd /opt/bot && python3 apply_speed_dropped.py
Idempotent: 2nd run prints [skip] and exits 0.
Fail-safe: any anchor missing -> exit 1, writes nothing.
Backup: dropped_call.py.bak_speed
"""
import os
import sys

TARGET = "dropped_call.py"
BACKUP_SUFFIX = ".bak_speed"
MARKER = "# SPEED_NOV12"

EDITS = [
    ('D(pre-post first read 0.5s)', '                                    _nr_min = float(os.environ.get("POST_MIN_SECONDS", "5") or 5)\n                                    _nr_max = max(float(os.environ.get("POST_MAX_SECONDS", "10") or 10), _nr_min)\n                                    _nr_reads, _nr_i = [], 0\n                                    while True:\n                                        _el = _t.time() - _call_detected_at\n                                        if _el >= _nr_max - 1.0:\n                                            break\n                                        await asyncio.sleep(min(2.0 if _nr_i == 0 else 2.5, max(0.0, _nr_max - 1.0 - _el)))\n                                        _nr_i += 1\n                                        _invalidate_dex_cache(ca)\n                                        _tleft = max(1.0, _nr_max - (_t.time() - _call_detected_at) - 0.5)\n                                        try:\n                                            _pc = await asyncio.wait_for(\n                                                asyncio.to_thread(_confirm_mc_cross_check, ca, _eff_chain),\n                                                timeout=min(4.0, _tleft))\n                                        except Exception:\n                                            _pc = None\n                                        _pm = (_pc or {}).get("mcap", 0) or 0\n                                        if _pm > 0 and not (_pc or {}).get("_mc_is_fdv"):\n                                            _nr_reads.append((_pm, _pc))\n                                            if len(_nr_reads) >= 2 and (_t.time() - _call_detected_at) >= _nr_min:\n                                                _a, _b = _nr_reads[-1][0], _nr_reads[-2][0]\n                                                if max(_a, _b) / min(_a, _b) <= 1.10:\n                                                    break   # two fresh reads agree and the 5s floor has passed', '                                    _nr_min = float(os.environ.get("POST_MIN_SECONDS", "5") or 5)\n                                    _nr_max = max(float(os.environ.get("POST_MAX_SECONDS", "10") or 10), _nr_min)\n                                    # SPEED_NOV12: first confirm read starts after 0.5s\n                                    # (was 2.0s). The 5s floor, 10s cap and 2-read\n                                    # agreement rule are UNCHANGED — this only gives\n                                    # the loop more attempts inside the cap when an\n                                    # API is slow, so a live entry confirms sooner.\n                                    _nr_reads, _nr_i = [], 0\n                                    while True:\n                                        _el = _t.time() - _call_detected_at\n                                        if _el >= _nr_max - 1.0:\n                                            break\n                                        await asyncio.sleep(min(0.5 if _nr_i == 0 else 2.5, max(0.0, _nr_max - 1.0 - _el)))\n                                        _nr_i += 1\n                                        _invalidate_dex_cache(ca)\n                                        _tleft = max(1.0, _nr_max - (_t.time() - _call_detected_at) - 0.5)\n                                        try:\n                                            _pc = await asyncio.wait_for(\n                                                asyncio.to_thread(_confirm_mc_cross_check, ca, _eff_chain),\n                                                timeout=min(4.0, _tleft))\n                                        except Exception:\n                                            _pc = None\n                                        _pm = (_pc or {}).get("mcap", 0) or 0\n                                        if _pm > 0 and not (_pc or {}).get("_mc_is_fdv"):\n                                            _nr_reads.append((_pm, _pc))\n                                            if len(_nr_reads) >= 2 and (_t.time() - _call_detected_at) >= _nr_min:\n                                                _a, _b = _nr_reads[-1][0], _nr_reads[-2][0]\n                                                if max(_a, _b) / min(_a, _b) <= 1.10:\n                                                    break   # two fresh reads agree and the 5s floor has passed'),
    ('E(realtime re-resolve loop)', '        _RT_DELETED_HANDLER = _deleted_post_handler\n        logger.info(f"✅ Realtime monitoring active for {len(resolved)} channels")', '        _RT_DELETED_HANDLER = _deleted_post_handler\n        logger.info(f"✅ Realtime monitoring active for {len(resolved)} channels")\n        # SPEED_NOV12: keep retrying channels the startup resolve missed.\n        # (2026-11-11: 0/138 resolved at boot after a FloodWait storm, so\n        # realtime was dead and calls were only caught by slow polling.)\n        # Every 3 min, retry up to 10 still-uncovered channels (1.5s apart,\n        # same pacing as the 2nd-userbot loop) using the same _resolve_one.\n        # Bounded and cheap — never a resolve storm. Duplicate guard via\n        # _RT_RERESOLVE_TASK so a re-invoked setup does not spawn a 2nd loop.\n        async def _rt_re_resolve_loop():\n            while True:\n                try:\n                    await asyncio.sleep(180)\n                    if not userbot_client or not userbot_client.is_connected():\n                        continue\n                    _missing = [c for c in channels\n                                if str(c).lstrip("@").lower() not in _RT_COVERED]\n                    for _ch in _missing[:10]:\n                        try:\n                            await _resolve_one(_ch)\n                        except Exception:\n                            pass\n                        await asyncio.sleep(1.5)\n                except asyncio.CancelledError:\n                    return\n                except Exception as _e_rr:\n                    logger.debug(f"realtime re-resolve loop: {_e_rr}")\n        _rr_existing = globals().get("_RT_RERESOLVE_TASK")\n        if _rr_existing is None or _rr_existing.done():\n            globals()["_RT_RERESOLVE_TASK"] = asyncio.create_task(_rt_re_resolve_loop())')
]


def main():
    if not os.path.exists(TARGET):
        print(f"[fail] {TARGET} not found (run from /opt/bot)")
        return 1
    src = open(TARGET, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] already applied")
        return 0
    for name, old, _new in EDITS:
        if old not in src:
            print(f"[fail] anchor {name} not found - nothing written")
            return 1
    backup = TARGET + BACKUP_SUFFIX
    with open(backup, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[ok] backup: {backup}")
    for name, old, new in EDITS:
        src = src.replace(old, new, 1)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print("[done] speed patch applied to dropped_call.py (confirm + re-resolve)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
