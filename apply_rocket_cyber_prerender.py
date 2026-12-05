#!/usr/bin/env python3
"""ROCKET_CYBER_PRERENDER_NOV12 - wire the pre-rendered rocket/cyber bases into x_alert.py.

Patches x_alert.py (VPS ONLY, never GitHub):
  (A) _champion_video_try_send rocket 20x and cyber 30x branches: look up a
      fresh pre-rendered base (champ-base-rocket-20x.mp4 /
      champ-base-cyber-30x.mp4) and pass base_path= to build_rocket_video /
      build_cyber_video, so a 20x/30x alert renders warm (~14s / ~15s)
      instead of cold (~64s / ~55s). Missing/stale base -> cold render,
      alert never fails.
  (B) champion_prerender_job: also pre-render ROCKET bases when a champion
      call is at >=80% of 20x (key ("rocket", tier, 20)) and CYBER bases at
      >=80% of 30x (key ("cyber", tier, 30)). Routing unchanged (20 rocket
      blue, 30 cyber orange).
No template / milestone / points / ordering change. No new dependency.

IMPORTANT: the VPS x_alert.py MUST already have the trio prerender patch
(TRIO_PRERENDER_NOV12) applied — this patch anchors to that text and
refuses to write anything if those anchors are absent. Also apply
apply_rocket_fast.py and apply_cyber_fast.py FIRST (this patch checks
for ROCKET_BASE_NOV12 / CYBER_BASE_NOV12 in the renderer files).
Deploy order: 1) apply_rocket_fast.py  2) apply_cyber_fast.py
             3) apply_rocket_cyber_prerender.py  4) restart the bot.

Usage: cd /opt/bot && python3 apply_rocket_cyber_prerender.py
Idempotent: 2nd run prints [skip] and exits 0.
Fail-safe: any anchor missing -> exit 1, writes nothing.
Backup: x_alert.py.bak_rocket_cyber
"""
import os
import sys

TARGET = "x_alert.py"
BACKUP_SUFFIX = ".bak_rocket_cyber"
MARKER = "# ROCKET_CYBER_PRERENDER_NOV12"

# --- Edit R: rocket 20x branch base lookup --------------------------------
OLD_R = '            _kw = dict(kol_name=channel, x_val=x_val, symbol=symbol, chain=chain,\n                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),\n                       points=stats.get("points", 0), calls=stats.get("calls", 0),\n                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,\n                       out_path=out_path, crf=18, preset="veryfast")\n            import champion_rocket_neon\n            path = await asyncio.to_thread(\n                champion_rocket_neon.build_rocket_video, **_kw)'
NEW_R = '            import champion_rocket_neon\n            # ROCKET_CYBER_PRERENDER_NOV12: use a pre-rendered rocket base\n            # when one exists and is fresh (warm path ~14s); else cold render.\n            _bp = None\n            try:\n                _cand = champion_rocket_neon.rocket_base_path_for("blue", x_val)\n                if os.path.exists(_cand) and (_time.time() - os.path.getmtime(_cand)) < 1800:\n                    _bp = _cand\n            except Exception:\n                _bp = None\n            _kw = dict(kol_name=channel, x_val=x_val, symbol=symbol, chain=chain,\n                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),\n                       points=stats.get("points", 0), calls=stats.get("calls", 0),\n                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,\n                       out_path=out_path, crf=18, preset="veryfast", base_path=_bp)\n            path = await asyncio.to_thread(\n                champion_rocket_neon.build_rocket_video, **_kw)'

# --- Edit C: cyber 30x branch base lookup ---------------------------------
OLD_C = '            _kw = dict(kol_name=channel, x_val=x_val, symbol=symbol, chain=chain,\n                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),\n                       points=stats.get("points", 0), calls=stats.get("calls", 0),\n                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,\n                       out_path=out_path, crf=18, preset="veryfast")\n            import champion_cyberhud_orange\n            path = await asyncio.to_thread(\n                champion_cyberhud_orange.build_cyber_video, entry="slam", **_kw)'
NEW_C = '            import champion_cyberhud_orange\n            # ROCKET_CYBER_PRERENDER_NOV12: use a pre-rendered cyber base\n            # when one exists and is fresh (warm path ~15s); else cold render.\n            _bp = None\n            try:\n                _cand = champion_cyberhud_orange.cyber_base_path_for("orange", x_val)\n                if os.path.exists(_cand) and (_time.time() - os.path.getmtime(_cand)) < 1800:\n                    _bp = _cand\n            except Exception:\n                _bp = None\n            _kw = dict(kol_name=channel, x_val=x_val, symbol=symbol, chain=chain,\n                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),\n                       points=stats.get("points", 0), calls=stats.get("calls", 0),\n                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,\n                       out_path=out_path, crf=18, preset="veryfast", base_path=_bp)\n            path = await asyncio.to_thread(\n                champion_cyberhud_orange.build_cyber_video, entry="slam", **_kw)'

# --- Edit B1: prerender scan - consider rocket/cyber levels too ------------
OLD_B1 = '            _next = [v for v in CHAMPION_VIDEO_LEVELS if v > _x]\n            if not _next:\n                continue\n            _nv = _next[0]\n            if _x < 0.8 * _nv:\n                continue\n            _ch = _call.get("channel", "")\n            if not _ch:\n                continue\n            if _badge_fn is not None:\n                try:\n                    _bdg = _badge_fn(_ch)\n                except Exception:\n                    _bdg = None\n                if not _bdg or _bdg.get("type") != "champions":\n                    continue\n            if _nv in (2, 5, 10):\n                _tier = champion_video.tier_for(_nv)\n                _key = ("gauge", _tier, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                _bp = champion_video.base_path_for(_tier, _nv)\n            elif _nv >= 40:\n                # TRIO_PRERENDER_NOV12: trio base, routing mirrors\n                # _champion_video_try_send (40 matrix green, 50 orbit green,\n                # 60-90 area purple, 100+ area bw).\n                if _nv == 40:\n                    _td, _tc = "matrix", "green"\n                elif _nv == 50:\n                    _td, _tc = "orbit", "green"\n                elif _nv in (60, 70, 80, 90):\n                    _td, _tc = "area", "purple"\n                else:\n                    _td, _tc = "area", "bw"\n                _key = ("trio", _td, _tc, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                try:\n                    import champion_green_trio as _trio_mod\n                except Exception:\n                    continue\n                _bp = _trio_mod.trio_base_path_for(_td, _tc, _nv)\n            else:\n                continue  # 20 rocket / 30 cyber have no base\n            if os.path.exists(_bp) and (_time.time() - os.path.getmtime(_bp)) < _PRERENDER_MAX_AGE:\n                continue\n            _cands.append((_nv, _key, _bp))'
NEW_B1 = '            _next = [v for v in CHAMPION_VIDEO_LEVELS if v > _x]\n            if not _next:\n                continue\n            _nv = _next[0]\n            if _x < 0.8 * _nv:\n                continue\n            _ch = _call.get("channel", "")\n            if not _ch:\n                continue\n            if _badge_fn is not None:\n                try:\n                    _bdg = _badge_fn(_ch)\n                except Exception:\n                    _bdg = None\n                if not _bdg or _bdg.get("type") != "champions":\n                    continue\n            if _nv in (2, 5, 10):\n                _tier = champion_video.tier_for(_nv)\n                _key = ("gauge", _tier, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                _bp = champion_video.base_path_for(_tier, _nv)\n            elif _nv >= 40:\n                # TRIO_PRERENDER_NOV12: trio base, routing mirrors\n                # _champion_video_try_send (40 matrix green, 50 orbit green,\n                # 60-90 area purple, 100+ area bw).\n                if _nv == 40:\n                    _td, _tc = "matrix", "green"\n                elif _nv == 50:\n                    _td, _tc = "orbit", "green"\n                elif _nv in (60, 70, 80, 90):\n                    _td, _tc = "area", "purple"\n                else:\n                    _td, _tc = "area", "bw"\n                _key = ("trio", _td, _tc, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                try:\n                    import champion_green_trio as _trio_mod\n                except Exception:\n                    continue\n                _bp = _trio_mod.trio_base_path_for(_td, _tc, _nv)\n            elif _nv == 20:\n                # ROCKET_CYBER_PRERENDER_NOV12: rocket base (blue, 20x only).\n                _tier = champion_video.tier_for(_nv)\n                _key = ("rocket", _tier, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                try:\n                    import champion_rocket_neon as _rk_mod\n                except Exception:\n                    continue\n                _bp = _rk_mod.rocket_base_path_for(_tier, _nv)\n            elif _nv == 30:\n                # ROCKET_CYBER_PRERENDER_NOV12: cyber base (orange, 30x only).\n                _tier = champion_video.tier_for(_nv)\n                _key = ("cyber", _tier, _nv)\n                if _key in _PRERENDER_RUNNING:\n                    continue\n                try:\n                    import champion_cyberhud_orange as _cy_mod\n                except Exception:\n                    continue\n                _bp = _cy_mod.cyber_base_path_for(_tier, _nv)\n            else:\n                continue\n            if os.path.exists(_bp) and (_time.time() - os.path.getmtime(_bp)) < _PRERENDER_MAX_AGE:\n                continue\n            _cands.append((_nv, _key, _bp))'

# --- Edit B2: prerender render dispatch -----------------------------------
OLD_B2 = '    _cands.sort()\n    _nv, _key, _bp = _cands[0]\n    _PRERENDER_RUNNING.add(_key)\n    try:\n        async with _PRERENDER_LOCK:\n            if _key[0] == "trio":\n                # TRIO_PRERENDER_NOV12\n                import champion_green_trio as _trio_mod2\n                await asyncio.to_thread(\n                    _trio_mod2.render_trio_base, design=_key[1], color=_key[2],\n                    x_val=_key[3], out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion trio base pre-rendered: {_key[1]} {_key[2]} {_key[3]}x -> {_bp}")\n            else:\n                await asyncio.to_thread(\n                    champion_video.render_gauge_base, tier=_key[1], x_val=_key[2],\n                    out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion base pre-rendered: {_key[1]} {_key[2]}x -> {_bp}")\n    except Exception as e:\n        logger.warning(f"🎬 Champion base pre-render failed {_key}: {e}")\n    finally:\n        _PRERENDER_RUNNING.discard(_key)'
NEW_B2 = '    _cands.sort()\n    _nv, _key, _bp = _cands[0]\n    _PRERENDER_RUNNING.add(_key)\n    try:\n        async with _PRERENDER_LOCK:\n            if _key[0] == "trio":\n                # TRIO_PRERENDER_NOV12\n                import champion_green_trio as _trio_mod2\n                await asyncio.to_thread(\n                    _trio_mod2.render_trio_base, design=_key[1], color=_key[2],\n                    x_val=_key[3], out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion trio base pre-rendered: {_key[1]} {_key[2]} {_key[3]}x -> {_bp}")\n            elif _key[0] == "rocket":\n                # ROCKET_CYBER_PRERENDER_NOV12\n                import champion_rocket_neon as _rk_mod2\n                await asyncio.to_thread(\n                    _rk_mod2.render_rocket_base, tier=_key[1], x_val=_key[2],\n                    out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion rocket base pre-rendered: {_key[1]} {_key[2]}x -> {_bp}")\n            elif _key[0] == "cyber":\n                # ROCKET_CYBER_PRERENDER_NOV12\n                import champion_cyberhud_orange as _cy_mod2\n                await asyncio.to_thread(\n                    _cy_mod2.render_cyber_base, tier=_key[1], x_val=_key[2],\n                    out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion cyber base pre-rendered: {_key[1]} {_key[2]}x -> {_bp}")\n            else:\n                await asyncio.to_thread(\n                    champion_video.render_gauge_base, tier=_key[1], x_val=_key[2],\n                    out_path=_bp, crf=12, preset="veryfast")\n                logger.info(f"🎬 Champion base pre-rendered: {_key[1]} {_key[2]}x -> {_bp}")\n    except Exception as e:\n        logger.warning(f"🎬 Champion base pre-render failed {_key}: {e}")\n    finally:\n        _PRERENDER_RUNNING.discard(_key)'


def main():
    if not os.path.exists(TARGET):
        print(f"[fail] {TARGET} not found (run from /opt/bot)")
        return 1
    src = open(TARGET, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] rocket/cyber prerender already applied")
        return 0
    for _f, _m in (("champion_rocket_neon.py", "ROCKET_BASE_NOV12"),
                   ("champion_cyberhud_orange.py", "CYBER_BASE_NOV12")):
        if not os.path.exists(_f) or _m not in open(_f, encoding="utf-8", errors="ignore").read():
            print(f"[fail] {_f} does not have {_m} yet -")
            print("       apply apply_rocket_fast.py and apply_cyber_fast.py FIRST; nothing written")
            return 1
    for name, old in (("R(rocket branch)", OLD_R), ("C(cyber branch)", OLD_C),
                      ("B1(prerender scan)", OLD_B1),
                      ("B2(prerender render)", OLD_B2)):
        if old not in src:
            print(f"[fail] anchor {name} not found - nothing written")
            print("       (the VPS x_alert.py must already have TRIO_PRERENDER_NOV12 applied)")
            return 1
    backup = TARGET + BACKUP_SUFFIX
    with open(backup, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[ok] backup: {backup}")
    src = src.replace(OLD_R, NEW_R, 1)
    src = src.replace(OLD_C, NEW_C, 1)
    src = src.replace(OLD_B1, NEW_B1, 1)
    src = src.replace(OLD_B2, NEW_B2, 1)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print("[done] rocket/cyber prerender applied to x_alert.py")
    print("  (A) 20x rocket / 30x cyber alerts use a fresh pre-rendered base when available (warm ~14s / ~15s)")
    print("  (B) champion_prerender_job now pre-renders rocket bases at >=80% of 20x, cyber at >=80% of 30x")
    return 0


if __name__ == "__main__":
    sys.exit(main())
