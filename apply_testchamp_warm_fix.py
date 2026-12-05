#!/usr/bin/env python3
"""VPS-only one-time patch: make /testchampion use the warm path.

PROBLEM (Nov 14): /testchampion 20 takes ~32s twice in a row, even after
the warm overlay fast patch (rocket warm 13.0s -> 8.1s measured locally).
Root cause: the test is ALWAYS cold. The warm path needs a pre-rendered
base file (champ-base-rocket-20x.mp4, fresh <30 min). Bases are only
created by champion_prerender_job, which only pre-renders for REAL tracked
champion calls at >=80% of the next video level. /testchampion is synthetic
(fake CA TestCA123, no tracked call), so it never triggers a pre-render,
and the cold render does not save a base file -- so running the test twice
is cold twice. The warm overlay fix DID apply (deployed rocket md5
11e4c21f) and shaved ~8s off the overlay, but the cold render is dominated
by the base computation (frame_base x180), which the overlay fix does not
touch.

FIX: in cmd_testchampion, before calling _champion_video_try_send, warm
the pre-rendered base for the requested level (gauge 2/5/10, rocket 20,
cyber 30) if it is missing or stale (>30 min). The base is
call-independent, so warming it here also speeds up the next REAL alert
at this level. If the base is already fresh, this is a no-op. Any warming
failure falls back to a cold render (never fails the test). The reply now
reports Base + Video timings so the warm render time is visible.
First run after a cold base still pays the base build once (~20-25s on
the VPS); the 2nd run is warm (~8-10s total).

TARGET: /opt/bot/commands.py (VPS copy; must contain cmd_testchampion).
Idempotent: marker TESTCHAMP_WARM_NOV14. Fail-safe: anchor must occur
exactly once, else abort with nothing written.
"""
import os
import py_compile
import sys

MARKER = "TESTCHAMP_WARM_NOV14"
TARGET = "/opt/bot/commands.py"
BACKUP_SUFFIX = ".bak_testchampwarm"

OLD = '''        _ok, _mid, _fix = await _champion_video_try_send(
            context.bot, ch, xv, "SOL", _entry, _cur, "TestCA123", "TEST",
            _badge, _text, _kb, _eids, _pack)
        if _ok:
            await update.message.reply_text(
                f"\u2705 Test champion {xv}X alert sent (video)! msg_id={_mid}")'''

NEW = '''        # TESTCHAMP_WARM_NOV14: warm the pre-rendered base for this level
        # before sending, so the test uses the fast warm path (~8s) instead
        # of a cold render (~32s). The base is call-independent, so warming
        # it here also speeds up the next REAL alert at this level. If the
        # base is already fresh (<30 min), this is a no-op. The FIRST run
        # after a cold base still pays the base build once; the 2nd run is
        # warm. Any warming failure falls back to a cold render (never fails
        # the test). Non-video levels (8/22/25/28) need no base.
        import os as _os14
        import time as _tw14
        _t0_14 = _tw14.time()
        _warmed14 = None
        try:
            if xv in (2, 5, 10):
                import champion_video as _cv14
                _tier14 = _cv14.tier_for(xv)
                _bp14 = _cv14.base_path_for(_tier14, xv)
                if not (_os14.path.exists(_bp14) and (_tw14.time() - _os14.path.getmtime(_bp14)) < 1800):
                    await asyncio.to_thread(_cv14.render_gauge_base, tier=_tier14, x_val=xv, out_path=_bp14, crf=12, preset="veryfast")
                    _warmed14 = "gauge"
            elif xv == 20:
                import champion_rocket_neon as _rk14
                _bp14 = _rk14.rocket_base_path_for("blue", xv)
                if not (_os14.path.exists(_bp14) and (_tw14.time() - _os14.path.getmtime(_bp14)) < 1800):
                    await asyncio.to_thread(_rk14.render_rocket_base, tier="blue", x_val=xv, out_path=_bp14, crf=12, preset="veryfast")
                    _warmed14 = "rocket"
            elif xv == 30:
                import champion_cyberhud_orange as _cy14
                _bp14 = _cy14.cyber_base_path_for("orange", xv)
                if not (_os14.path.exists(_bp14) and (_tw14.time() - _os14.path.getmtime(_bp14)) < 1800):
                    await asyncio.to_thread(_cy14.render_cyber_base, tier="orange", x_val=xv, out_path=_bp14, crf=12, preset="veryfast", entry="slam")
                    _warmed14 = "cyber"
        except Exception:
            _warmed14 = None
        _tbase14 = _tw14.time() - _t0_14
        _t1_14 = _tw14.time()
        _ok, _mid, _fix = await _champion_video_try_send(
            context.bot, ch, xv, "SOL", _entry, _cur, "TestCA123", "TEST",
            _badge, _text, _kb, _eids, _pack)
        _tvid14 = _tw14.time() - _t1_14
        if _ok:
            await update.message.reply_text(
                f"\u2705 Test champion {xv}X alert sent (video)! msg_id={_mid}\\n"
                f"\u23f1 Base: {'built in %.0fs' % _tbase14 if _warmed14 else 'already warm'} | Video: {_tvid14:.0f}s")'''


def main():
    if not os.path.exists(TARGET):
        print(f"[fail] {TARGET} not found.")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print(f"[skip] {MARKER} already applied to {TARGET}.")
        return 0
    n = src.count(OLD)
    if n != 1:
        print(f"[fail] anchor found {n}x (expected exactly 1x) in {TARGET}.")
        print("Aborting \u2014 nothing written. File may be a different version.")
        return 1
    # Backup, then write atomically.
    bak = TARGET + BACKUP_SUFFIX
    with open(bak, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[ok] backup: {bak}")
    new = src.replace(OLD, NEW, 1)
    tmp = TARGET + ".tmp_testchampwarm"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(tmp, TARGET)
    try:
        py_compile.compile(TARGET, doraise=True)
    except Exception as e:
        print(f"[fail] py_compile failed: {e}. Restoring backup.")
        os.replace(bak, TARGET)
        return 1
    print(f"[done] {MARKER} applied to {TARGET}")
    print("Next: restart bot, then run /testchampion 20 twice.")
    print("  1st run builds the base once (~20-25s) then warm video (~8s).")
    print("  2nd run is warm (~8-10s total). The reply shows Base + Video timings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
