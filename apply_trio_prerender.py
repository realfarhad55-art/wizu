#!/usr/bin/env python3
"""TRIO_PRERENDER_NOV12 - wire the pre-rendered trio base into x_alert.py.

Patches x_alert.py (VPS ONLY, never GitHub):
  (A) _champion_video_try_send trio branch: look up a fresh pre-rendered
      trio base (champ-base-trio-*.mp4) and pass base_path= to
      build_green_video, so a trio alert renders warm (~16s) instead of
      cold (~62-83s). Missing/stale base -> cold render, alert never fails.
  (B) champion_prerender_job: also pre-render TRIO bases (not just gauge)
      when a champion call is at >=80% of its next trio video level
      (40/50/60/70/80/90/100+). Routing mirrors _champion_video_try_send:
      40 matrix green, 50 orbit green, 60-90 area purple, 100+ area bw.
      20 (rocket) / 30 (cyber) have no base and are skipped, as before.
No template / milestone / points / ordering change. No new dependency.

Usage: cd /opt/bot && python3 apply_trio_prerender.py
Idempotent: 2nd run prints [skip] and exits 0.
Fail-safe: any anchor missing -> exit 1, writes nothing.
Backup: x_alert.py.bak_trio
"""
import hashlib
import os
import sys

TARGET = "x_alert.py"
BACKUP_SUFFIX = ".bak_trio"
MARKER = "# TRIO_PRERENDER_NOV12"

# --- Edit A: trio branch base lookup -------------------------------------
OLD_A = '''            _kw = dict(design=_design, x_val=x_val, color=_color,
                       kol_name=channel, symbol=symbol, chain=chain,
                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),
                       points=stats.get("points", 0), calls=stats.get("calls", 0),
                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,
                       out_path=out_path, crf=18, preset="veryfast")
            import champion_green_trio
            path = await asyncio.to_thread(
                champion_green_trio.build_green_video, **_kw)'''

NEW_A = '''            import champion_green_trio
            # TRIO_PRERENDER_NOV12: use a pre-rendered trio base when one
            # exists and is fresh (warm path ~16s); else cold render.
            _bp = None
            try:
                _cand = champion_green_trio.trio_base_path_for(_design, _color, x_val)
                if os.path.exists(_cand) and (_time.time() - os.path.getmtime(_cand)) < 1800:
                    _bp = _cand
            except Exception:
                _bp = None
            _kw = dict(design=_design, x_val=x_val, color=_color,
                       kol_name=channel, symbol=symbol, chain=chain,
                       entry_mc=entry_mc, now_mc=now_mc, rank=stats.get("rank", 1),
                       points=stats.get("points", 0), calls=stats.get("calls", 0),
                       win_rate=stats.get("win_rate", "0%"), avatar_path=avatar,
                       out_path=out_path, crf=18, preset="veryfast", base_path=_bp)
            path = await asyncio.to_thread(
                champion_green_trio.build_green_video, **_kw)'''

# --- Edit B1: prerender scan - consider trio levels too -------------------
OLD_B1 = '''            _next = [v for v in CHAMPION_VIDEO_LEVELS if v > _x and v in (2, 5, 10)]  # gauge only; trio/cyber/rocket have no base
            if not _next:
                continue
            _nv = _next[0]
            if _x < 0.8 * _nv:
                continue
            _ch = _call.get("channel", "")
            if not _ch:
                continue
            if _badge_fn is not None:
                try:
                    _bdg = _badge_fn(_ch)
                except Exception:
                    _bdg = None
                if not _bdg or _bdg.get("type") != "champions":
                    continue
            _tier = champion_video.tier_for(_nv)
            _key = (_tier, _nv)
            if _key in _PRERENDER_RUNNING:
                continue
            _bp = champion_video.base_path_for(_tier, _nv)
            if os.path.exists(_bp) and (_time.time() - os.path.getmtime(_bp)) < _PRERENDER_MAX_AGE:
                continue
            _cands.append((_nv, _key, _bp))'''

NEW_B1 = '''            _next = [v for v in CHAMPION_VIDEO_LEVELS if v > _x]
            if not _next:
                continue
            _nv = _next[0]
            if _x < 0.8 * _nv:
                continue
            _ch = _call.get("channel", "")
            if not _ch:
                continue
            if _badge_fn is not None:
                try:
                    _bdg = _badge_fn(_ch)
                except Exception:
                    _bdg = None
                if not _bdg or _bdg.get("type") != "champions":
                    continue
            if _nv in (2, 5, 10):
                _tier = champion_video.tier_for(_nv)
                _key = ("gauge", _tier, _nv)
                if _key in _PRERENDER_RUNNING:
                    continue
                _bp = champion_video.base_path_for(_tier, _nv)
            elif _nv >= 40:
                # TRIO_PRERENDER_NOV12: trio base, routing mirrors
                # _champion_video_try_send (40 matrix green, 50 orbit green,
                # 60-90 area purple, 100+ area bw).
                if _nv == 40:
                    _td, _tc = "matrix", "green"
                elif _nv == 50:
                    _td, _tc = "orbit", "green"
                elif _nv in (60, 70, 80, 90):
                    _td, _tc = "area", "purple"
                else:
                    _td, _tc = "area", "bw"
                _key = ("trio", _td, _tc, _nv)
                if _key in _PRERENDER_RUNNING:
                    continue
                try:
                    import champion_green_trio as _trio_mod
                except Exception:
                    continue
                _bp = _trio_mod.trio_base_path_for(_td, _tc, _nv)
            else:
                continue  # 20 rocket / 30 cyber have no base
            if os.path.exists(_bp) and (_time.time() - os.path.getmtime(_bp)) < _PRERENDER_MAX_AGE:
                continue
            _cands.append((_nv, _key, _bp))'''

# --- Edit B2: prerender render dispatch -----------------------------------
OLD_B2 = '''    _cands.sort()
    _nv, _key, _bp = _cands[0]
    _PRERENDER_RUNNING.add(_key)
    try:
        async with _PRERENDER_LOCK:
            await asyncio.to_thread(
                champion_video.render_gauge_base, tier=_key[0], x_val=_key[1],
                out_path=_bp, crf=12, preset="veryfast")
        logger.info(f"🎬 Champion base pre-rendered: {_key[0]} {_key[1]}x -> {_bp}")
    except Exception as e:
        logger.warning(f"🎬 Champion base pre-render failed {_key}: {e}")
    finally:
        _PRERENDER_RUNNING.discard(_key)'''

NEW_B2 = '''    _cands.sort()
    _nv, _key, _bp = _cands[0]
    _PRERENDER_RUNNING.add(_key)
    try:
        async with _PRERENDER_LOCK:
            if _key[0] == "trio":
                # TRIO_PRERENDER_NOV12
                import champion_green_trio as _trio_mod2
                await asyncio.to_thread(
                    _trio_mod2.render_trio_base, design=_key[1], color=_key[2],
                    x_val=_key[3], out_path=_bp, crf=12, preset="veryfast")
                logger.info(f"🎬 Champion trio base pre-rendered: {_key[1]} {_key[2]} {_key[3]}x -> {_bp}")
            else:
                await asyncio.to_thread(
                    champion_video.render_gauge_base, tier=_key[1], x_val=_key[2],
                    out_path=_bp, crf=12, preset="veryfast")
                logger.info(f"🎬 Champion base pre-rendered: {_key[1]} {_key[2]}x -> {_bp}")
    except Exception as e:
        logger.warning(f"🎬 Champion base pre-render failed {_key}: {e}")
    finally:
        _PRERENDER_RUNNING.discard(_key)'''


def main():
    if not os.path.exists(TARGET):
        print(f"[fail] {TARGET} not found (run from /opt/bot)")
        return 1
    src = open(TARGET, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] trio prerender already applied")
        return 0
    for name, old in (("A(trio branch)", OLD_A), ("B1(prerender scan)", OLD_B1),
                      ("B2(prerender render)", OLD_B2)):
        if old not in src:
            print(f"[fail] anchor {name} not found - nothing written")
            return 1
    backup = TARGET + BACKUP_SUFFIX
    with open(backup, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[ok] backup: {backup}")
    src = src.replace(OLD_A, NEW_A, 1)
    src = src.replace(OLD_B1, NEW_B1, 1)
    src = src.replace(OLD_B2, NEW_B2, 1)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print("[done] trio prerender applied to x_alert.py")
    print("  (A) trio alerts use a fresh pre-rendered base when available (warm ~16s)")
    print("  (B) champion_prerender_job now pre-renders trio bases at >=80% of 40/50/60/70/80/90/100+")
    return 0


if __name__ == "__main__":
    sys.exit(main())
