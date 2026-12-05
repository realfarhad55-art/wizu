#!/usr/bin/env python3
"""PRERENDER_STATIC_DEC01: stop the main bot deleting + re-queueing champion bases.

ROOT CAUSE (proven live Dec 1, 18:47 PKT): the main bot's
champion_prerender_job in x_alert.py still used _PRERENDER_MAX_AGE = 1800
(30 min). Every 60s it (a) DELETED every base older than 30 min and
(b) re-queued a champ_base request for the missing base. Videobot then
re-rendered all 7 bases (64-123s each, ~161% CPU), 30 min later the main
bot deleted them again. The videobot-side fixes (BASES_STATIC_DEC01,
BASE_EXISTS_DEC01, REFRESH_SLOW_DEC01) could not stop it because the
deleter lives in the MAIN BOT, not videobot. Bases re-rendered at
13:32, 14:28, 14:39-14:46 CET in a loop.

FIX (3 edits, x_alert.py only):
  E1: the prune block in champion_prerender_job becomes a no-op comment.
      The main bot NEVER deletes bases again.
  E2: _PRERENDER_MAX_AGE 1800 -> 14400 (4h, matches videobot REFRESH_SLOW).
  E3: queue condition becomes existence-only: queue a champ_base request
      ONLY when the base file is missing, never on age.

Idempotent: re-running prints SKIP. Fail-safe: on any anchor miss it
restores the original and exits non-zero, writing NOTHING.
Usage: python3 apply_prerender_static_dec01.py   (run in /opt/bot)
"""
import os
import sys

MARKER = "PRERENDER_STATIC_DEC01"
TARGET = "/opt/bot/x_alert.py"
BAK = TARGET + ".bak_" + MARKER

OLD_PRUNE = """    # Prune stale / excess bases first (cheap, every tick).
    try:
        _bdir = os.path.join(os.environ.get("CHAMP_VIDEO_DIR", "/tmp"), "champ_bases")
        if os.path.isdir(_bdir):
            _now = _time.time()
            _files = sorted(
                (os.path.join(_bdir, f) for f in os.listdir(_bdir)
                 if f.startswith("champ-base-") and f.endswith(".mp4")),
                key=lambda p: os.path.getmtime(p))
            for _old in _files[:-_PRERENDER_MAX_BASES]:
                try:
                    os.remove(_old)
                except Exception:
                    pass
            for _old in _files:
                try:
                    if _now - os.path.getmtime(_old) > _PRERENDER_MAX_AGE:
                        os.remove(_old)
                except Exception:
                    pass
    except Exception:
        pass
"""

NEW_PRUNE = """    # PRERENDER_STATIC_DEC01: NEVER delete bases. Bases are static assets
    # (same design = same pixels). The old prune deleted every base older
    # than 30 min, then re-queued it, so videobot re-rendered all 7 bases
    # forever (~161% CPU). Videobot _prune_bases is already a no-op
    # (BASES_STATIC_DEC01); this was the last deleter.
"""

OLD_AGE = "_PRERENDER_MAX_AGE = 1800  # 30 min"
NEW_AGE = "_PRERENDER_MAX_AGE = 14400  # PRERENDER_STATIC_DEC01: 4h, matches videobot REFRESH_SLOW; bases are static assets"

OLD_QUEUE = "            if os.path.exists(_bp) and (_time.time() - os.path.getmtime(_bp)) < _PRERENDER_MAX_AGE:"
NEW_QUEUE = """            # PRERENDER_STATIC_DEC01: queue ONLY when the base file is missing.
            # Existence alone is the cache hit (same as videobot BASE_EXISTS_DEC01);
            # age never triggers a re-render.
            if os.path.exists(_bp):"""


def main():
    with open(TARGET, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("SKIP: %s already applied" % MARKER)
        return 0
    edits = [
        ("E1 prune->noop", OLD_PRUNE, NEW_PRUNE),
        ("E2 max_age 1800->14400", OLD_AGE, NEW_AGE),
        ("E3 queue existence-only", OLD_QUEUE, NEW_QUEUE),
    ]
    new = src
    for name, old, rep in edits:
        if old not in new:
            print("FAIL: anchor missing for %s" % name)
            return 1
        if new.count(old) != 1:
            print("FAIL: anchor not unique for %s (count %d)" % (name, new.count(old)))
            return 1
        new = new.replace(old, rep, 1)
    if MARKER not in new:
        print("FAIL: marker missing after edits")
        return 1
    with open(BAK, "w", encoding="utf-8") as f:
        f.write(src)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(new)
    print("DONE: %s applied (3 edits), backup %s" % (MARKER, BAK))
    return 0


if __name__ == "__main__":
    sys.exit(main())
