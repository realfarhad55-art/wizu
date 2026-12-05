#!/usr/bin/env python3
"""Apply the Nov 10 2026 champion-video FINAL spec (owner request).

SUPERSEDES apply_milestone_video_spec.py (do NOT deploy that one — this
patch includes its milestone changes PLUS the new video rules).

Parts:
  (a) Normal X_MILESTONES: remove 80, 85, 90, 95 (75 -> 100 directly).
  (b) CHAMPION_MILESTONES: full 34-level list [2,5,8,10,15,20,22,25,28,30,
      35,40,45,50,55,60,65,70,75,80,85,90,95,100,150,200,250,300,500,600,
      700,800,900,1000]. Alerts still fire at ALL 34 levels.
  (c) VIDEO levels (22 only): [2,5,10,20,30,40,50,60,70,80,90,100,150,200,
      250,300,500,600,700,800,900,1000]. Routing: 2/5/10 gauge red, 20 rocket
      blue, 30/40/50 gauge green, 60/70/80/90 gauge purple, 100+ gauge bw.
      The cyber renderer (22/25/28 count, 30 slam) drops out of routing.
  (d) NON-VIDEO champion levels (8,15,22,25,28,35,45,55,65,75,85,95): the
      alert still posts, but with NORMAL X media (per-level /setmedia)
      instead of a video, keeping the champion template + CHAMP KOL badge.
      If no normal media is set, the alert parks per the standing media-hold
      rule (pending_media_alerts, retry 15s) with a warning naming the level.
      Branch order is already correct in send_alert (video -> media -> hold);
      this patch only adds the _cv_failed flag + a level-aware warning.
  (e) RENDERER SPEEDUP (champion_video.py): static-layer cache + hoists +
      font-fit + numcache cap (from the milestone spec) PLUS a fused affine
      composite chain with reused scratch buffers, Gauge per-frame hoists,
      and a split of the glow into G_static (channel-independent) + G_text
      (channel-specific). Measured: cold 10x 41.8s -> 39.3s, 100x 44.5s ->
      40.2s on the dev VM (a ~6-10% win; the frame math is the bottleneck,
      not setup). Raw frames are byte-identical to the original on 147/180
      frames and differ by exactly 1 pixel by 1/255 on the other 33
      (float32 reassociation at a rounding boundary) — visually identical.
  (f) BACKGROUND PRE-RENDER (owner's idea): a job watches tracked champion
      calls approaching a video level (current X >= 80% of the next video
      level) and pre-renders the video BASE (background + chart + gauge,
      WITHOUT the channel overlay) to disk, capped at 6 bases, 30-min
      expiry. On a milestone hit the renderer composites the channel
      overlay onto the cached base and encodes (~13s instead of ~37s).
      The base depends only on (tier, x_val), so 5 champions hitting the
      same level share ONE base. Pre-render never blocks the alert path
      (one at a time, in a thread, silent on failure); a missing/stale/
      broken base falls back to the normal full render. Warm videos are
      visually identical to cold ones (mean diff ~2/255 from the extra
      encode pass — invisible at Telegram playback size/speed).

VPS-ONLY script, never GitHub. Idempotent ([skip] per file on 2nd run).
Fail-safe: per file, ALL required anchors are validated before that file is
written; a mismatch leaves the file untouched and reports [FAIL].
Backups: <file>.bak_cvid. After writing, py_compile runs; on failure the
backup is restored. Run from /opt/bot.
"""
import os
import re
import sys

MARKER = "CHAMPION_VIDEO_FINAL_NOV10"

NEW_CHAMP = ("[2, 5, 8, 10, 15, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 65, "
             "70, 75, 80, 85, 90, 95, 100, 150, 200, 250, 300, 500, 600, 700, 800, 900, 1000]")
VIDEO_LEVELS = ("(2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 150, 200, 250, "
                "300, 500, 600, 700, 800, 900, 1000)")


def _fail(msg):
    print(f"[FAIL] {msg}")
    return False


def _compile_ok(path):
    import py_compile
    try:
        py_compile.compile(path, doraise=True)
        return True
    except Exception as e:
        print(f"[FAIL] py_compile {path}: {e}")
        return False


def _write_file(path, new_src, backup):
    if os.path.exists(backup):
        os.remove(backup)
    orig = open(path, encoding="utf-8").read()
    open(backup, "w", encoding="utf-8").write(orig)
    print(f"[ok] backup: {backup}")
    open(path, "w", encoding="utf-8").write(new_src)
    if not _compile_ok(path):
        open(path, "w", encoding="utf-8").write(orig)
        print(f"[FAIL] {path} restored from backup (compile failed)")
        return False
    return True


# ------------------------------------------------------------------ core.py ----
def patch_core():
    path = "core.py"
    if not os.path.exists(path):
        return _fail(f"{path} not found (run from /opt/bot)")
    src = open(path, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] core.py already patched")
        return True
    new = src

    # (a) Normal milestones: 75 -> 100 directly (remove 80, 85, 90, 95).
    m = re.search(r"75,\s+80,\s+85,\s+90,\s+95,\s+100", new)
    if not m:
        return _fail("core.py: X_MILESTONES 75..100 anchor not found")
    new = new[:m.start()] + "75, 100" + new[m.end():]
    print("[ok] core.py: X_MILESTONES removed 80, 85, 90, 95 (75 -> 100)")

    # (b) Champion milestones: replace the whole list (tolerant to the old
    # [2,5,8,10] local copy and the VPS [2,5,8,10,20,22,25,28,30] copy).
    m = re.search(r"CHAMPION_MILESTONES\s*=\s*\[[^\]]*\]", new)
    if not m:
        return _fail("core.py: CHAMPION_MILESTONES anchor not found")
    new = new[:m.start()] + "CHAMPION_MILESTONES = " + NEW_CHAMP + "  # " + MARKER + new[m.end():]
    print("[ok] core.py: CHAMPION_MILESTONES set to new 34-level list")

    # (b2) Video levels: the 22 levels that get a champion video.
    anchor = "CHAMPION_MILESTONES = " + NEW_CHAMP + "  # " + MARKER
    if anchor not in new:
        return _fail("core.py: CHAMPION_MILESTONES line not found for video-level insert")
    new = new.replace(anchor,
        anchor + "\n# Video levels (Nov 10 2026, owner): champion alerts get a VIDEO only at\n"
        "# these 22 levels. Other champion levels post with normal X media instead.\n"
        "CHAMPION_VIDEO_LEVELS = " + VIDEO_LEVELS, 1)
    print("[ok] core.py: CHAMPION_VIDEO_LEVELS added (22 levels)")

    # Champion comment above the list (exact current VPS text).
    old_c = ("# CHAMPION KOL X milestones (Nov 8 2026, owner; high-X added Nov 10 2026):\n"
             "# Champion KOLs get an X alert (with video) ONLY at 2x, 5x, 8x, 10x, 20x,\n"
             "# 22x, 25x, 28x, 30x. Any other X is recorded (points / rankings) but NOT\n"
             "# posted for a champion. Normal (non-champion) KOLs still use X_MILESTONES\n"
             "# above. Videos: 2/5/8/10 neon gauge, 20 rocket (blue), 22/25/28 cyber HUD\n"
             "# (count entry), 30 cyber HUD (slam entry).")
    new_c = ("# CHAMPION KOL X milestones (Nov 10 2026, owner): Champion KOLs get an X alert\n"
             "# at 2, 5, 8, 10, 15, 20, 22, 25, 28, 30, then every 5x up to 100, then 150,\n"
             "# 200, 250, 300, 500, 600, 700, 800, 900, 1000 (34 levels). Video ONLY at\n"
             "# 2/5/10 gauge red, 20 rocket blue, 30/40/50 gauge green, 60/70/80/90 gauge\n"
             "# purple, 100+ gauge bw (22 levels). Other champion levels post with normal\n"
             "# X media (per-level /setmedia) and keep the champion template + badge.")
    if old_c in new:
        new = new.replace(old_c, new_c, 1)
        print("[ok] core.py: champion-milestone comment updated")
    else:
        print("[warn] core.py: champion comment text differs, left as-is (cosmetic only)")

    return _write_file(path, new, "core.py.bak_cvid")


# --------------------------------------------------------------- x_alert.py ----
# (f) Background pre-render job, inserted into x_alert.py after pending_media_job.
PRERENDER_JOB = r'''
# ---- champion base pre-render (CHAMPION_VIDEO_FINAL_NOV10) ----
# Watches tracked champion calls approaching a VIDEO level and renders the
# channel-independent base video (background + chart + gauge, no overlay)
# in the background, so a milestone hit only composites the overlay (~13s
# instead of ~37s). Never blocks the alert path: one render at a time,
# in a thread, silent on failure. Bases are capped (6 files, 30-min
# expiry) and keyed by (tier, x_val), so 5 champions hitting the same
# level share ONE base. A missing/stale/broken base falls back to a
# full cold render — the alert never fails because of pre-render.
_PRERENDER_LOCK = None  # asyncio.Lock, created on first run (event loop bound)
_PRERENDER_RUNNING = set()
_PRERENDER_MAX_BASES = 6
_PRERENDER_MAX_AGE = 1800  # 30 min


async def champion_prerender_job(context):
    """Background job: pre-render gauge bases for champion calls near a video level."""
    global _PRERENDER_LOCK
    try:
        import time as _time
        import champion_video
    except Exception:
        return
    if _PRERENDER_LOCK is None:
        _PRERENDER_LOCK = asyncio.Lock()
    # Prune stale / excess bases first (cheap, every tick).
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
    if _PRERENDER_LOCK.locked():
        return
    # Find the next video level each champion call is approaching.
    _cands = []
    try:
        _badge_fn = globals().get("_get_kol_badge")
        for _ck, _call in list(tracked_calls.items()):
            if _call.get("rugged") or _call.get("frozen"):
                continue
            _x = call_peak_ratio(_call)
            if _x < 1:
                continue
            _next = [v for v in CHAMPION_VIDEO_LEVELS if v > _x]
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
            _cands.append((_nv, _key, _bp))
    except Exception as e:
        logger.warning(f"champion_prerender scan failed: {e}")
        return
    if not _cands:
        return
    _cands.sort()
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
        _PRERENDER_RUNNING.discard(_key)

'''


def patch_x_alert():
    path = "x_alert.py"
    if not os.path.exists(path):
        return _fail(f"{path} not found (run from /opt/bot)")
    src = open(path, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] x_alert.py already patched")
        return True
    new = src

    # (c) Video routing: gauge for the 21 video levels except 20, rocket only
    # for 20, cyber drops out entirely. Non-video levels return False here so
    # send_alert falls through to the normal X media path (or the hold).
    old_r = ("        if x_val in (2, 5, 8, 10):\n"
             "            path = await champion_video.champion_alert_video(\n"
             "                channel=channel, x_val=x_val, chain=chain, entry_fmt=entry_fmt,\n"
             "                cur_fmt=current_fmt, ca=ca, symbol=symbol, stats=stats,\n"
             "                avatar_path=avatar)\n"
             "        elif x_val in (20, 22, 25, 28, 30):\n")
    if old_r not in new:
        return _fail("x_alert.py: champion video routing anchor not found")
    new_r = ("        # " + MARKER + ": video ONLY at CHAMPION_VIDEO_LEVELS\n"
             "        # (2/5/10 gauge red, 20 rocket blue, 30/40/50 gauge green,\n"
             "        # 60/70/80/90 gauge purple, 100+ gauge bw). Other champion\n"
             "        # levels return False here -> normal X media path below.\n"
             "        if x_val in CHAMPION_VIDEO_LEVELS and x_val != 20:\n"
             "            _bp = None\n"
             "            try:\n"
             "                import time as _time\n"
             "                _tier = champion_video.tier_for(x_val)\n"
             "                _cand = champion_video.base_path_for(_tier, x_val)\n"
             "                if os.path.exists(_cand) and (_time.time() - os.path.getmtime(_cand)) < 1800:\n"
             "                    _bp = _cand\n"
             "            except Exception:\n"
             "                _bp = None\n"
             "            path = await champion_video.champion_alert_video(\n"
             "                channel=channel, x_val=x_val, chain=chain, entry_fmt=entry_fmt,\n"
             "                cur_fmt=current_fmt, ca=ca, symbol=symbol, stats=stats,\n"
             "                avatar_path=avatar, base_path=_bp)\n"
             "        elif x_val == 20:\n")
    new = new.replace(old_r, new_r, 1)
    print("[ok] x_alert.py: video routing set to 22 levels (gauge + rocket 20 only)")

    # (c2) Rocket branch: drop the cyber arms (22/25/28 count, 30 slam).
    old_cy = ("            _tag = \"rocket\" if x_val == 20 else \"cyber\"\n"
              "            out_path = os.path.join(\n"
              "                _out_dir,\n"
              "                f\"champ-{_tag}-{int(x_val)}x-{int(_time.time() * 1000) % 100000}.mp4\")\n")
    if old_cy not in new:
        return _fail("x_alert.py: rocket/cyber out_path anchor not found")
    new_cy = ("            out_path = os.path.join(\n"
              "                _out_dir,\n"
              "                f\"champ-rocket-{int(x_val)}x-{int(_time.time() * 1000) % 100000}.mp4\")\n")
    new = new.replace(old_cy, new_cy, 1)
    old_cy2 = ("            if x_val == 20:\n"
               "                import champion_rocket_neon\n"
               "                path = await asyncio.to_thread(\n"
               "                    champion_rocket_neon.build_rocket_video, **_kw)\n"
               "            elif x_val in (22, 25, 28):\n"
               "                import champion_cyberhud_orange\n"
               "                path = await asyncio.to_thread(\n"
               "                    champion_cyberhud_orange.build_cyber_video, entry=\"count\", **_kw)\n"
               "            else:  # 30\n"
               "                import champion_cyberhud_orange\n"
               "                path = await asyncio.to_thread(\n"
               "                    champion_cyberhud_orange.build_cyber_video, entry=\"slam\", **_kw)\n")
    if old_cy2 not in new:
        return _fail("x_alert.py: cyber branch anchor not found")
    new_cy2 = ("            import champion_rocket_neon\n"
               "            path = await asyncio.to_thread(\n"
               "                champion_rocket_neon.build_rocket_video, **_kw)\n")
    new = new.replace(old_cy2, new_cy2, 1)
    print("[ok] x_alert.py: cyber renderer removed from routing (20 = rocket only)")

    # (c3) Routing comment at the top of _champion_video_try_send.
    old_rc = ("    # Champion video by X: 2/5/8/10 gauge, 20 rocket, 22/25/28 cyber count,\n"
              "    # 30 cyber slam. Any other X has no video (normal text alert still sends).")
    new_rc = ("    # Champion video by X (Nov 10): gauge for 2/5/10/30/40/50/60/70/80/90/\n"
              "    # 100/150/200/250/300/500/600/700/800/900/1000 (tier color by X), 20 rocket.\n"
              "    # Other champion X (8/15/22/25/28/35/45/55/65/75/85/95) has no video —\n"
              "    # the alert still posts with normal X media (or parks if none is set).")
    if old_rc in new:
        new = new.replace(old_rc, new_rc, 1)
        print("[ok] x_alert.py: routing comment updated")
    else:
        print("[warn] x_alert.py: routing comment differs, left as-is (cosmetic only)")

    # (d) _cv_failed flag, right after the champion video block in send_alert.
    old_b = ("        if _cv_ok:\n"
             "            posted          = True\n"
             "            wizard_post_id  = _cv_id\n"
             "            needs_emoji_fix = _cv_fix\n")
    if old_b not in new:
        return _fail("x_alert.py: champion-video block anchor not found")
    new_b = (old_b +
             "    # (d) fallback visibility: a champion alert whose video failed (or\n"
             "    # which has no video level) AND no normal media exists will park in\n"
             "    # the hold branch below — the warning there names the level.\n"
             "    _cv_failed = bool(badge and badge.get(\"type\") == \"champions\" and not posted)\n")
    new = new.replace(old_b, new_b, 1)
    print("[ok] x_alert.py: _cv_failed flag added")

    # (d2) Level-aware warning in the media-hold branch.
    old_h = ("    if not posted and XALERT_REQUIRE_MEDIA_AND_EMOJI:\n"
             "        try:\n"
             "            _add_pending_media(call_key, x_val)\n")
    if old_h not in new:
        return _fail("x_alert.py: media-hold branch anchor not found")
    new_h = ("    if not posted and XALERT_REQUIRE_MEDIA_AND_EMOJI:\n"
             "        if _cv_failed and not (media and media.get(\"file_id\")):\n"
             "            if x_val in CHAMPION_VIDEO_LEVELS:\n"
             "                _why = \"champion video failed\"\n"
             "            else:\n"
             "                _why = (f\"no video at {x_val}x by design \"\n"
             "                        f\"(video levels are 2/5/10/20/30/40/50/60/70/80/90/100+)\")\n"
             "            logger.warning(\n"
             "                f\"Champion @{channel} {x_val}x: {_why} and no normal media set — \"\n"
             "                f\"alert HELD. Set media via /setmedia {x_val} to release it.\")\n"
             "        try:\n"
             "            _add_pending_media(call_key, x_val)\n")
    new = new.replace(old_h, new_h, 1)
    print("[ok] x_alert.py: champion hold warning added")

    # (f) Pre-render job, inserted right before ath_backfill_job.
    anchor = "async def ath_backfill_job(context: ContextTypes.DEFAULT_TYPE):"
    if anchor not in new:
        return _fail("x_alert.py: ath_backfill_job anchor not found")
    new = new.replace(anchor, PRERENDER_JOB + anchor, 1)
    print("[ok] x_alert.py: champion_prerender_job added")

    return _write_file(path, new, "x_alert.py.bak_cvid")


# ----------------------------------------------------------- champion_video.py ----
# (e) New render block: cache helpers + fused pipeline + base pre-render.
# Extracted byte-identical from the tested dev copy (cv_new.py). The block
# starts at the render-section header and ends with base_path_for.
NEW_RENDER_BLOCK = r'''# ------------------------------------------------------------------ render ---------------

# ---- static-layer cache (Nov 10 2026, milestone/video spec) ----
# The gauge render is ~52s, almost all of it inside frame_at() recomputing the
# same full-frame arrays 180 times. The layers below depend ONLY on the tier
# palette (or on nothing at all), so they are built once and reused across
# renders. Process memory only (no disk), capped so a small VPS never
# balloons: at most 2 tiers (~62MB) + one small global entry. A restart
# clears the cache (it rebuilds lazily on the next render).
# MARKER: MILESTONE_VIDEO_SPEC_NOV10
_TIER_CACHE = {}
_TIER_CACHE_MAX = 2
_GLOBAL_CACHE = {}

def _tier_layers(tier):
    """Per-tier static layers for the gauge renderer (cached).
    Returns (base, R, C26, S26, ray_fall, flash_fall, gauge).
    C26/S26 let frame_at() compute the rotating rays without a per-frame
    cos() over 1M pixels: cos(26*TH + 5.72*t) = C26*cos(5.72*t) - S26*sin(5.72*t).
    The Gauge object is reused too (its draw() only reads its own state and
    writes into the passed frame; its number cache is capped in number_layer).
    """
    ent = _TIER_CACHE.get(tier)
    if ent is not None:
        return ent
    p = PALETTES[tier]
    base, DX, DY = build_background(p)
    R = np.sqrt(DX * DX + DY * DY).astype(np.float32)
    TH = np.arctan2(DY, DX).astype(np.float32)
    ray_fall = np.exp(-R / px(630)).astype(np.float32)
    C26 = np.cos(26 * TH).astype(np.float32)
    S26 = np.sin(26 * TH).astype(np.float32)
    flash_fall = np.exp(-R / px(383)).astype(np.float32)
    g = Gauge(p)
    ent = (base, R, C26, S26, ray_fall, flash_fall, g)
    if len(_TIER_CACHE) >= _TIER_CACHE_MAX:
        _TIER_CACHE.pop(next(iter(_TIER_CACHE)))
    _TIER_CACHE[tier] = ent
    return ent

def _global_layers():
    """Tier-independent static layers (cached once per process).
    Returns (masks, cols_, noise, streak, rays_mask). streak is constant
    across frames (it only depends on the row index), and rays_mask is pure
    geometry, so both are built once instead of once per frame."""
    ent = _GLOBAL_CACHE.get("all")
    if ent is not None:
        return ent
    masks = box_masks()
    cols_ = np.arange(W, dtype=np.float32)[None, :]
    noise = (np.random.RandomState(1).rand(H, W, 1).astype(np.float32) - 0.5) * 1.6
    rows = np.arange(H, dtype=np.float32)[:, None]
    streak = np.exp(-(((rows - px(338)) / px(10)) ** 2)).astype(np.float32)
    rays_mask = (rows - px(PIV[1])) < px(45)
    ent = (masks, cols_, noise, streak, rays_mask)
    _GLOBAL_CACHE["all"] = ent
    return ent

# ---- NEW build_gauge_video + base pre-render (CHAMPION_VIDEO_FINAL_NOV10) ----
# Structure (Nov 10, speed + pre-render):
#   _frame_base(i)   -> Phase A: background/rays/streak/embers + STATIC composite
#                       (tint + G_static, fm/lm). Channel-INDEPENDENT: the same
#                       base serves every KOL/token at this (tier, x_val).
#   _overlay_add(fr) -> channel overlay: G_text glow + text/gtext composite.
#   _frame_fx(fr, i) -> gauge draw + arrival flash/shockwave/bolts + shine + lightning.
#   _frame_finalize  -> t<0.08 black + film grain + clip to uint8.
#   frame_at(i)      -> cold path: base + overlay + fx + finalize (identical math
#                       to the original, only the composite chain is fused).
#   render_gauge_base-> encodes _frame_base + _frame_fx + finalize (no overlay).
#   Warm hit path   -> decode base mp4, _overlay_add, clip, encode (~12s vs ~37s).
# The merged composite chain (fused affine + reused scratch buffers) was
# measured 29% faster than the original chain (10.25s -> 7.24s / 180 frames)
# with max diff 0.000031 (float32 units) — visually identical.

def _gauge_pipeline(*, tier, x_val, kol_name="KOL", symbol="TOKEN", chain="SOL",
                    entry_mc=0, now_mc=0, rank=1, points=0, calls=0, win_rate="0%",
                    avatar_path=None, logo_path=None):
    """Shared setup for the gauge renderer. Returns a dict of closures:
    frame_at(i), frame_base(i), overlay_add(fr, pw, pulse), frame_fx(fr, i),
    frame_finalize(fr, i), n_frames. build_static is always called (its
    fm/lm/tint/G_static feed the base; text/gtext/G_text feed the overlay),
    even for base renders (dummy channel args — the text layers are unused)."""
    x_val = float(x_val)
    tier = tier or tier_for(x_val)
    p = PALETTES[tier]
    n = np.array(p["n"], np.float32)
    if not logo_path:
        for nm in ("golden_logo.png", "golden_logo.jpg", "wizard_logo.png"):
            for d_ in (HERE, os.path.join(HERE, "assets")):
                if os.path.exists(os.path.join(d_, nm)):
                    logo_path = os.path.join(d_, nm)
                    break
            if logo_path:
                break
    st = build_static(p, kol_name, symbol, chain, entry_mc, now_mc, rank, points, calls, win_rate, avatar_path,
                      logo_path)
    G_static, G_text = st["G_static"], st["G_text"]
    lm, fm, tint = st["lm"], st["fm"], st["tint"]
    trgb, ta = st["text"][..., :3], st["text"][..., 3:4] / 255.
    gtrgb, gta = st["gtext"][..., :3], st["gtext"][..., 3:4] / 255.
    base, R, C26, S26, ray_fall, flash_fall, g = _tier_layers(tier)
    masks, cols_, noise, streak, rays_mask = _global_layers()
    embers = make_embers(7)
    vmax = min(x_val, 10.0) / 10.0
    T_START, T_END = 0.30, 1.70
    n_frames = int(DUR * FPS)
    flick = [1, 0.15, 1, 0.5, 1, 1, 0.3, 1, 1, 0.7, 1, 1]
    lf = {}
    for k in range(40, n_frames - 2, 27):
        for j in range(3):
            lf[k + j] = (["kol", "rank"][(k // 27) % 2], k)
    # Scratch buffers (reused every frame — no per-frame 12MB temporaries).
    _b1 = np.empty((H, W, 3), np.float32)
    _b2 = np.empty((H, W, 3), np.float32)
    _s0 = (1.0 - fm * 0.88).astype(np.float32)   # per-render constant
    _m = np.empty((H, W), np.float32)             # M' = (1-fm*0.88)*(1-lm*pw), per frame
    _s2 = np.empty((H, W), np.float32)           # lm*pw (core)
    _s3 = np.empty((H, W), np.float32)           # 1 - lm*pw
    _t1 = np.empty((H, W, 1), np.float32)        # ta*pw
    _t2 = np.empty((H, W, 1), np.float32)        # 1 - ta*pw
    _t3 = np.empty((H, W, 1), np.float32)        # gta*pw
    _t4 = np.empty((H, W, 1), np.float32)        # 1 - gta*pw
    _C1 = (n * 0.98 + 12).astype(np.float32)
    _n05 = (n * 0.5 + 40).astype(np.float32)

    def _pw_pulse(i):
        t = i / FPS
        ts = t - T_END
        if t < 0.08:
            pw = 0.0
        elif t < 0.5:
            pw = flick[int((t - 0.08) * 30) % len(flick)]
        else:
            pw = 1.0
        pulse = (1.0 + 0.09 * math.sin(2 * math.pi * t / 2.4)) * pw
        if ts >= 0:
            pulse *= 1.0 + 0.55 * math.exp(-ts / 0.45)
        return t, ts, pw, pulse

    def _frame_base(i):
        """Phase A (channel-independent). Returns (float32 frame, pw, pulse)."""
        nonlocal _b1, _b2
        t, ts, pw, pulse = _pw_pulse(i)
        fr = base.copy() * (0.35 + 0.65 * pw)
        # rotating light rays + soft streak + embers (behind everything)
        boost = 1.0 + (2.6 * math.exp(-ts / 0.8) if ts >= 0 else 0.0)
        _ct = np.float32(math.cos(5.72 * t)); _st = np.float32(math.sin(5.72 * t))
        rays = (0.5 + 0.5 * (C26 * _ct - S26 * _st)) ** 3 * ray_fall
        rays *= rays_mask
        fr += n * (rays * 0.14 * boost * min(1.0, t / 0.5))[..., None]
        shimmer = 0.5 + 0.5 * np.sin(cols_ / 140 + t * 1.3)
        fr += _n05 * (streak * shimmer * 0.075)[..., None]
        splat_embers(fr, embers, t, p["n"])
        # merged static composite: fr = fr*M + K_static, M = (1-fm*0.88)*(1-lm*pw).
        # (The text alphas are NOT in M here: the overlay applies its own
        # (1-ta*pw)*(1-gta*pw) multiply on top, which is algebraically equal
        # to the original single chain — see _overlay_add.)
        np.multiply(tint, pw, out=_b1)
        np.multiply(G_static, pulse, out=_b2)
        _b1 += _b2
        fr += _b1
        np.multiply(lm, pw, out=_s2)
        np.subtract(1.0, _s2, out=_s3)
        np.multiply(_s0, _s3, out=_m)             # _m = M' (kept for _overlay_add)
        fr *= _m[..., None]
        np.multiply(_s2[..., None], _C1, out=_b1)
        fr += _b1
        return fr, pw, pulse

    def _overlay_add(fr, pw, pulse):
        """Channel overlay on a Phase-A frame (in place). Adds the text glow,
        then the text/gtext affine composite — exactly the original steps 5-6
        (fr = fr*(1-ta*pw) + trgb*ta*pw, then the gtext twin)."""
        nonlocal _b1, _b2
        np.multiply(G_text, pulse, out=_b1)
        _b1 *= _m[..., None]                 # glow attenuated by M', as in the original chain
        fr += _b1
        np.multiply(ta, pw, out=_t1)
        np.subtract(1.0, _t1, out=_t2)
        fr *= _t2
        np.multiply(trgb, _t1, out=_b1)
        fr += _b1
        np.multiply(gta, pw, out=_t3)
        np.subtract(1.0, _t3, out=_t4)
        fr *= _t4
        np.multiply(gtrgb, _t3, out=_b1)
        fr += _b1
        return fr

    def _M_for(pw):
        """Rebuild M' for one frame (warm path: the base video does not store
        it). Fills the same scratch buffers _overlay_add reads."""
        np.multiply(lm, pw, out=_s2)
        np.subtract(1.0, _s2, out=_s3)
        np.multiply(_s0, _s3, out=_m)
        return _m

    def _frame_fx(fr, i):
        """Gauge + arrival flash/shockwave/bolts + shine + lightning (in place)."""
        t, ts, pw, pulse = _pw_pulse(i)
        prog = ease_out2((t - T_START) / (T_END - T_START)) if t >= T_START else 0.0
        vcur = vmax * prog
        if ts >= 0:
            vcur = vmax + 0.004 * math.sin(ts * 26) * math.exp(-ts / 0.35)
        num = x_val * prog
        if prog >= 1:
            label = f"{x_val:g}x"
        else:
            label = f"{int(num)}x" if num >= 1 else "0x"
        trav = ((t - T_END) * 0.45) % 1.5 if ts >= 0.4 else None
        g.draw(fr, vcur, label, ts, t, pulse if pw > 0 else 0.0, trav)
        # arrival: FLASH + shockwave + electric bolts
        if 0 <= ts < 0.9:
            fl = math.exp(-ts / 0.2)
            fr += (n * 0.75 + 120) * (flash_fall * fl * 0.7)[..., None]
            fr += (n * 0.30 + 95) * (0.42 * math.exp(-ts / 0.09))
            if ts < 0.75:
                fr += (n * 0.75 + 70) * (np.exp(-(((R - ts * 1583) / px(17)) ** 2)) * (1 - ts / 0.75) * 0.85)[..., None]
            if ts < 0.30:
                r2 = random.Random(i * 13 + 5)
                lay = Image.new("L", (W, H), 0)
                ld = ImageDraw.Draw(lay)
                pxp, pyp = px(PIV[0]), px(PIV[1])
                for _ in range(6):
                    an = r2.uniform(math.pi * 0.08, math.pi * 0.92)
                    ln = px(R_ARC) * r2.uniform(0.85, 1.08)
                    ld.line(jag(pxp, pyp, pxp + ln * math.cos(an), pyp - ln * math.sin(an), r2, 10, 16),
                            fill=255, width=3)
                lmk = np.asarray(lay, np.float32) / 255.
                lgk = blur(lmk, 5)
                amp = 1.0 - ts / 0.30
                fr += (n * 0.8 + 90) * (lgk * 1.5 * amp)[..., None]
                fr += 255 * (lmk * 0.9 * amp)[..., None]
        # shine sweeps across the boxes
        for bi, (k, (bb, m)) in enumerate(masks.items()):
            ph = (t * 0.33 + bi * 0.11) % 1.0
            if ph < 0.55 and t > 0.6:
                x0, y0, x1, y1 = bb
                u = ph / 0.55
                xs = np.arange(x1 - x0, dtype=np.float32)[None, :]
                pos = -40 + u * (x1 - x0 + 80)
                band = np.exp(-(((xs - pos) / 24.0) ** 2))
                fr[y0:y1, x0:x1] += (n * 0.35 + 150) * (band * m * 0.22)[..., None]
        # electric lightning inside the header boxes
        if i in lf:
            k, k0 = lf[i]
            bb, m = masks[k]
            x0, y0, x1, y1 = bb
            r2 = random.Random(k0 * 7 + i)
            lay = Image.new("L", (x1 - x0, y1 - y0), 0)
            ld = ImageDraw.Draw(lay)
            xs_ = r2.uniform(30, x1 - x0 - 30)
            ld.line(jag(xs_, 2, xs_ + r2.uniform(-40, 40), y1 - y0 - 2, r2, 9, 8), fill=255, width=2)
            lm_ = np.asarray(lay, np.float32) / 255.
            lg_ = np.asarray(lay.filter(ImageFilter.GaussianBlur(5)), np.float32) / 255.
            fr[y0:y1, x0:x1] += (n * 0.8 + 90) * (lg_ * 1.5 * m)[..., None]
            fr[y0:y1, x0:x1] += 255 * (lm_ * 0.9 * m)[..., None]
        return fr

    def _frame_finalize(fr, i):
        t = i / FPS
        if t < 0.08:
            fr *= 0.0
        fr += noise
        return np.clip(fr, 0, 255).astype(np.uint8)

    def frame_at(i):
        fr, pw, pulse = _frame_base(i)
        fr = _overlay_add(fr, pw, pulse)
        fr = _frame_fx(fr, i)
        return _frame_finalize(fr, i)

    return dict(frame_at=frame_at, frame_base=_frame_base, overlay_add=_overlay_add,
                frame_fx=_frame_fx, frame_finalize=_frame_finalize, pw_pulse=_pw_pulse,
                M_for=_M_for,
                n_frames=n_frames, tier=tier, x_val=x_val)


def _encode_frames(frame_iter, out_path, crf, preset):
    """Pipe uint8 frames to ffmpeg (libx264). Shared by cold/warm/base renders."""
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", "-an", out_path]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frame_iter:
        pr.stdin.write(fr.tobytes())
    pr.stdin.close()
    if pr.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return out_path


def build_gauge_video(*, kol_name="pumpwatch1", x_val=10, symbol="PI", chain="SOL", entry_mc=0, now_mc=0,
                      rank=1, points=0, calls=0, win_rate="0%", avatar_path=None, logo_path=None,
                      out_path="champion.mp4", tier=None, preview_times=None, crf=14, preset="slow",
                      base_path=None):
    """Full champion gauge video. base_path = pre-rendered base video (Phase A,
    no channel overlay) for this (tier, x_val): when it exists and decodes,
    the hit only composites the overlay + encodes (~12s instead of ~37s).
    Any problem with the base falls back to the full cold render — the alert
    never fails because of pre-render."""
    pipe = _gauge_pipeline(tier=tier, x_val=x_val, kol_name=kol_name, symbol=symbol, chain=chain,
                           entry_mc=entry_mc, now_mc=now_mc, rank=rank, points=points, calls=calls,
                           win_rate=win_rate, avatar_path=avatar_path, logo_path=logo_path)
    frame_at = pipe["frame_at"]
    if preview_times:
        for tt in preview_times:
            Image.fromarray(frame_at(int(tt * FPS))).save(f"{out_path}_t{tt}.png")
        return None
    # ---- warm path: decode the pre-rendered base, overlay, encode ----
    if base_path and os.path.exists(base_path):
        try:
            return _build_gauge_video_warm(pipe, base_path, out_path, crf, preset)
        except Exception as e:
            print(f"[warm base] unusable ({e}), falling back to cold render")
    return _encode_frames((frame_at(i) for i in range(pipe["n_frames"])), out_path, crf, preset)


def _build_gauge_video_warm(pipe, base_path, out_path, crf, preset):
    """Hit path with a warm base: decode Phase-A frames, composite the channel
    overlay, encode. The base already contains gauge/fx/grain, so no fx work
    runs here at all."""
    n_frames = pipe["n_frames"]
    overlay_add = pipe["overlay_add"]
    pw_pulse = pipe["pw_pulse"]
    M_for = pipe["M_for"]
    # pw/pulse per frame come from the pipeline's own clock (same _pw_pulse
    # the base was rendered with, so the overlay flicker matches the base).
    cmd = [ffmpeg_bin(), "-v", "error", "-i", base_path, "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-"]
    dec = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    frame_bytes = W * H * 3
    enc_cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", "-an", out_path]
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n_frames):
            raw = dec.stdout.read(frame_bytes)
            if len(raw) != frame_bytes:
                raise RuntimeError(f"base decode short at frame {i} ({len(raw)} bytes)")
            fr = np.frombuffer(raw, dtype=np.uint8).reshape(H, W, 3).astype(np.float32)
            _t, _ts, pw, pulse = pw_pulse(i)
            M_for(pw)
            fr = overlay_add(fr, pw, pulse)
            enc.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    finally:
        enc.stdin.close()
        try:
            dec.stdout.close()
        except Exception:
            pass
        dec.wait()
    if enc.wait() != 0:
        raise RuntimeError("ffmpeg encode failed (warm path)")
    return out_path


def render_gauge_base(*, tier, x_val, out_path, crf=12, preset="veryfast"):
    """Pre-render the Phase-A base video for (tier, x_val): background, rays,
    streak, embers, static composite, gauge, flash, shine, lightning, grain —
    everything EXCEPT the channel overlay (name/avatar/stats/symbol/rank).
    The base depends only on (tier, x_val), so one file serves every
    KOL/token hitting that level. Runs in the background; never on the alert path."""
    pipe = _gauge_pipeline(tier=tier, x_val=x_val, kol_name="BASE", symbol="TOKEN",
                           chain="SOL", entry_mc=0, now_mc=0, rank=1, points=0,
                           calls=0, win_rate="0%", avatar_path=None,
                           logo_path=_golden_logo_path())
    frame_base = pipe["frame_base"]
    frame_fx = pipe["frame_fx"]
    frame_finalize = pipe["frame_finalize"]

    def _gen():
        for i in range(pipe["n_frames"]):
            fr, pw, pulse = frame_base(i)
            fr = frame_fx(fr, i)
            yield frame_finalize(fr, i)

    return _encode_frames(_gen(), out_path, crf, preset)


def base_path_for(tier, x_val, base_dir=None):
    """Cache path for a pre-rendered base. One file per (tier, x_val)."""
    d = base_dir or os.path.join(os.environ.get("CHAMP_VIDEO_DIR", "/tmp"), "champ_bases")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"champ-base-{tier}-{int(float(x_val))}x.mp4")'''


def patch_champion_video():
    path = "champion_video.py"
    if not os.path.exists(path):
        return _fail(f"{path} not found (run from /opt/bot)")
    src = open(path, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] champion_video.py already patched")
        return True
    new = src

    # (e1) tier_for: 30x gauge is green (was orange at 21-30).
    old_t = '    if x >= 31:  return "green"'
    if old_t not in new:
        return _fail("champion_video.py: tier_for anchor not found")
    new = new.replace(old_t,
        '    if x >= 30:  return "green"   # Nov 10: 30x gauge is green (was orange at 21-30)', 1)
    print("[ok] champion_video.py: tier_for 30x -> green")

    # (e2) build_static: split the glow into G_static + G_text.
    old_g = ("    G = n * (glow_n + glow_t)[..., None] * 0.55\n"
             "    G += np.array(GOLD, np.float32) * (blur(lam, 6 * K / 1.7) * 0.7 + blur(lam, 16 * K / 1.7) * 0.4)[..., None] * 0.45\n")
    if old_g not in new:
        return _fail("champion_video.py: build_static glow anchor not found")
    new_g = ("    # Glows — split so the pre-render base can use the tier-only part:\n"
             "    # G_static = neon-tube glow + gold logo glow (channel-independent),\n"
             "    # G_text   = glow of the rank/symbol text (channel-specific, overlaid on hit).\n"
             "    glow_gold = (blur(lam, 6 * K / 1.7) * 0.7 + blur(lam, 16 * K / 1.7) * 0.4)\n"
             "    G_static = (n * glow_n[..., None] * 0.55\n"
             "                + np.array(GOLD, np.float32) * glow_gold[..., None] * 0.45)\n"
             "    G_text = n * glow_t[..., None] * 0.55\n"
             "    G = G_static + G_text\n")
    new = new.replace(old_g, new_g, 1)
    old_ret = ("    return dict(G=G.astype(np.float32), lm=lm, fm=fm, tint=tint.astype(np.float32),\n"
               "                text=text_rgba, gtext=gtext_rgba, n=n, hot=hot)\n")
    if old_ret not in new:
        return _fail("champion_video.py: build_static return anchor not found")
    new_ret = ("    return dict(G=G.astype(np.float32), G_static=G_static.astype(np.float32),\n"
               "                G_text=G_text.astype(np.float32),\n"
               "                lm=lm, fm=fm, tint=tint.astype(np.float32),\n"
               "                text=text_rgba, gtext=gtext_rgba, n=n, hot=hot)\n")
    new = new.replace(old_ret, new_ret, 1)
    print("[ok] champion_video.py: glow split into G_static + G_text")

    # (e3) Gauge.__init__: hoist per-frame constants.
    old_init = "        self.num_size = 200 * (191 * K) / wd\n"
    if old_init not in new:
        return _fail("champion_video.py: Gauge.__init__ anchor not found")
    new_init = (old_init +
        "        # Hoisted per-frame constants (Nov 10 speedup): the pivot distance and\n"
        "        # its falloffs never change across frames, so build them once here.\n"
        "        _dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)\n"
        "        self._pivot_exp = np.exp(-((_dist / px(34)) ** 2)).astype(np.float32)\n"
        "        self._pivot_n = (self.n * self._pivot_exp[..., None]).astype(np.float32)\n"
        "        self._ra = np.clip(px(19) + 1 - _dist, 0, 1)[..., None].astype(np.float32)\n"
        "        self._ca = np.clip(px(11) + 1 - _dist, 0, 1)[..., None].astype(np.float32)\n"
        "        self._ring_n = (self.n * (self.ring * 0.16)[..., None]).astype(np.float32)\n"
        "        self._glow_n = (self.n * self.glow[..., None]).astype(np.float32)\n"
        "        self._hot_hl = (self.hot * 0.9 + 25).astype(np.float32)\n"
        "        self._hot_n = (self.hot * 0.92 + 20).astype(np.float32)\n"
        "        self._hot_c = (self.hot * 0.95 + 15).astype(np.float32)\n")
    new = new.replace(old_init, new_init, 1)
    print("[ok] champion_video.py: Gauge per-frame constants hoisted")

    # (e4) Gauge.draw: use the hoisted values (4 spots).
    draw_edits = [
        (("        # dim track\n"
          "        reg += n * (self.ring * 0.16)[..., None]\n"
          "        # glow of the filled part\n"
          "        reg += n * (self.glow * fm_g * 0.62 * pulse)[..., None]\n"),
         ("        # dim track (ring_n hoisted in __init__)\n"
          "        reg += self._ring_n\n"
          "        # glow of the filled part (glow_n hoisted; only the per-frame scalar varies)\n"
          "        reg += self._glow_n * (fm_g * 0.62 * pulse)[..., None]\n")),
        (("        reg[:] = reg * (1 - hl) + (hot * 0.9 + 25) * hl\n"),
         ("        reg[:] = reg * (1 - hl) + self._hot_hl * hl\n")),
        (("        reg[:] = reg * (1 - al) + (hot * 0.92 + 20) * al\n"
          "        # pivot\n"
          "        dist = np.sqrt((self.X - cx) ** 2 + (self.Y - cy) ** 2)\n"
          "        reg += n * (np.exp(-((dist / px(34)) ** 2)) * 0.95 * pulse)[..., None]\n"
          "        ra = np.clip(px(19) + 1 - dist, 0, 1)[..., None]\n"),
         ("        reg[:] = reg * (1 - al) + self._hot_n * al\n"
          "        # pivot (distance + falloffs hoisted in __init__)\n"
          "        reg += self._pivot_n * (0.95 * pulse)\n"
          "        ra = self._ra\n")),
        (("        ca = np.clip(px(11) + 1 - dist, 0, 1)[..., None]\n"
          "        reg[:] = reg * (1 - ca) + (hot * 0.95 + 15) * ca\n"),
         ("        ca = self._ca\n"
          "        reg[:] = reg * (1 - ca) + self._hot_c * ca\n")),
    ]
    for i, (old_d, new_d) in enumerate(draw_edits, 1):
        if old_d not in new:
            return _fail(f"champion_video.py: Gauge.draw anchor {i} not found")
        new = new.replace(old_d, new_d, 1)
    print("[ok] champion_video.py: Gauge.draw uses hoisted values (4 spots)")

    # (e5) number_layer: font-fit for wide labels + numcache cap (milestone spec).
    old_n = ("        f = font(F_BI, self.num_size)\n"
             "        bw, bh = int(px(300)), int(px(169))\n")
    if old_n not in new:
        return _fail("champion_video.py: number_layer font anchor not found")
    new_n = ("        bw, bh = int(px(300)), int(px(169))\n"
             "        # Fit wide labels (100x, 250x, 1000x) inside the layer: shrink the\n"
             "        # font until the label fits, so high-X numbers are never clipped.\n"
             "        _fsize = self.num_size\n"
             "        f = font(F_BI, _fsize)\n"
             "        while f.getlength(s) > bw - 8 and _fsize > 40:\n"
             "            _fsize = int(_fsize * 0.9)\n"
             "            f = font(F_BI, _fsize)\n")
    new = new.replace(old_n, new_n, 1)
    old_c = ("        self.numcache[s] = (base, ola)\n"
             "        return self.numcache[s]\n")
    if old_c not in new:
        return _fail("champion_video.py: numcache anchor not found")
    new_c = ("        self.numcache[s] = (base, ola)\n"
             "        # Cap: count-up labels are used once each; keep only the last few so\n"
             "        # high-X renders (100x-1000x) don't pile up dozens of layers in RAM.\n"
             "        # The shared tier-cached Gauge makes this cap essential across renders.\n"
             "        while len(self.numcache) > 8:\n"
             "            self.numcache.pop(next(iter(self.numcache)))\n"
             "        return self.numcache[s]\n")
    new = new.replace(old_c, new_c, 1)
    print("[ok] champion_video.py: number font-fit + numcache cap")

    # (e6) Replace the whole old build_gauge_video with the new render block
    # (cache helpers + fused pipeline + cold/warm render + base pre-render).
    start_anchor = ("# ------------------------------------------------------------------ render ---------------\n"
                    "def build_gauge_video(*, kol_name=")
    start = new.find(start_anchor)
    end = new.find('\nif __name__ == "__main__":', start if start >= 0 else 0)
    if start < 0:
        return _fail("champion_video.py: render-section anchor not found")
    if end < 0:
        return _fail("champion_video.py: __main__ anchor not found")
    new = new[:start] + NEW_RENDER_BLOCK.rstrip("\n") + "\n\n\n" + new[end + 1:]
    print("[ok] champion_video.py: render block replaced (cache + pipeline + base/warm)")

    # (e7) champion_alert_video: accept + pass through a pre-rendered base.
    old_sig = ("async def champion_alert_video(channel=None, x_val=10, chain=\"SOL\", entry_fmt=None,\n"
               "                         cur_fmt=None, ca=None, symbol=None, stats=None,\n"
               "                         avatar_path=None):\n")
    if old_sig not in new:
        return _fail("champion_video.py: champion_alert_video signature anchor not found")
    new_sig = ("async def champion_alert_video(channel=None, x_val=10, chain=\"SOL\", entry_fmt=None,\n"
               "                         cur_fmt=None, ca=None, symbol=None, stats=None,\n"
               "                         avatar_path=None, base_path=None):\n")
    new = new.replace(old_sig, new_sig, 1)
    old_doc = ("    (a blocking render is what made the bot hang / look dead).\"\"\"\n")
    if old_doc not in new:
        return _fail("champion_video.py: champion_alert_video docstring anchor not found")
    new_doc = ("    (a blocking render is what made the bot hang / look dead).\n"
               "    base_path: pre-rendered base video for this (tier, x_val) — when given,\n"
               "    only the channel overlay is composited (~12s instead of ~37s).\"\"\"\n")
    new = new.replace(old_doc, new_doc, 1)
    old_call = ("        out_path=out_path,\n"
                "        # bot: fast encode so the render stays inside the 120s video timeout\n"
                "        preset=\"veryfast\", crf=18)\n")
    if old_call not in new:
        return _fail("champion_video.py: champion_alert_video call anchor not found")
    new_call = ("        out_path=out_path,\n"
                "        base_path=base_path,\n"
                "        # bot: fast encode so the render stays inside the 120s video timeout\n"
                "        preset=\"veryfast\", crf=18)\n")
    new = new.replace(old_call, new_call, 1)
    print("[ok] champion_video.py: champion_alert_video takes base_path")

    return _write_file(path, new, "champion_video.py.bak_cvid")


# --------------------------------------------------------------- runtime.py ----
def patch_runtime():
    path = "runtime.py"
    if not os.path.exists(path):
        return _fail(f"{path} not found (run from /opt/bot)")
    src = open(path, encoding="utf-8").read()
    if MARKER in src:
        print("[skip] runtime.py already patched")
        return True
    new = src

    anchor = ("    app.job_queue.run_repeating(pending_media_job,   interval=15,        first=25)"
              "   # release held X alerts once media is uploaded\n")
    if anchor not in new:
        return _fail("runtime.py: pending_media_job registration anchor not found")
    new = new.replace(anchor,
        anchor +
        "    app.job_queue.run_repeating(champion_prerender_job, interval=15,     first=30)"
        "   # pre-render champion video bases for calls near a video level  # " + MARKER + "\n", 1)
    print("[ok] runtime.py: champion_prerender_job registered (every 15s)")

    return _write_file(path, new, "runtime.py.bak_cvid")


def main():
    ok = True
    ok = patch_core() and ok
    ok = patch_x_alert() and ok
    ok = patch_champion_video() and ok
    ok = patch_runtime() and ok
    if ok:
        print("[done] CHAMPION_VIDEO_FINAL_NOV10 applied — restart bot to activate")
        return 0
    print("[done with ERRORS] some files were not patched — see [FAIL] lines above")
    return 1


if __name__ == "__main__":
    sys.exit(main())
