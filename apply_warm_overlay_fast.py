#!/usr/bin/env python3
"""WARM_OVERLAY_FAST_NOV14 - speed up the warm champion video render path.

Patches (VPS ONLY, never GitHub): champion_green_trio.py,
champion_rocket_neon.py, champion_cyberhud_orange.py, champion_video.py
(gauge). Targeted string edits only (no whole-file replace), so this stays
compatible with the Nov 14 trio flat-fix (apply_trio_flat_fix.py) and
name-cap fix (apply_name_cap_fix.py), both DEPLOYED ~00:57 CET Nov 14:
the trio file is accepted in its pristine VPS form, flat-fixed form,
name-capped form, or the deployed name-cap+flat form; rocket is
accepted pristine or name-capped. No deploy-order constraint remains.

WHAT WAS SLOW (measured locally, 180 frames 1600x640, crf=18 veryfast):
  warm trio 15.7s, rocket 13.0s, cyber 14.3s. Breakdown per render:
  decode ~2-5s, encode (libx264 veryfast) ~4s, overlay_add ~9-12s
  (50-64ms/frame), clip+astype ~1.5s. The overlay itself was the
  bottleneck, and profiling showed it was NOT the text rendering
  (ptext/put_text is ~1-13%): it was three pathological numpy ops,
  timed line by line on the same arrays:
  - trgb * ta and gtrgb * gta: ~13.5ms EACH. trgb/gtrgb are
    non-contiguous views into the (H,W,4) RGBA text arrays (16B stride),
    so numpy cannot vectorise the multiply.
  - fr *= (1-ta*pw) and _b1 *= M[..., None]: ~4-5ms EACH. A (H,W,1)
    factor broadcast against a (H,W,3) frame defeats numpy's SIMD path
    (a plain contiguous (H,W,3) multiply is ~0.5ms).
  Full overlay_add measured 52ms/frame; the same math with contiguous
  3-channel factors measured 3.7ms/frame.

THE FIX (same technique in all four renderers):
  1. trgb/gtrgb are made contiguous copies at pipeline build
     (np.ascontiguousarray; values identical).
  2. The overlay factors depend ONLY on pw (6 distinct values; pw is
     1.0 for 165 of 180 frames). A single-entry per-pw cache builds
     contiguous (H,W,3) factors M3/A3/B/C3/D once per pw value:
       M3 = (1-fm*k)*(1-lm*pw) expanded to 3ch   (glow attenuation)
       A3 = 1 - ta*pw,  B = trgb*(ta*pw)          (text composite)
       C3 = 1 - gta*pw, D = gtrgb*(gta*pw)        (gtext composite)
     and the per-frame path becomes 7 plain contiguous ops:
       G_text*pulse, *M3, fr+=, fr*=A3, fr+=B, fr*=C3, fr+=D.
     Rebuild cost (~20ms) is paid only when pw changes (~8x/render).
  3. Trio only: ptext() now caches the rendered text array per
     (string, font, size, fill) (like rocket's put_text cache). The
     stat values stop changing after the count-up, so ~100 of 180
     frames reuse the same 5 arrays instead of re-rendering them.
     (Rocket/cyber already cache put_text; gauge has no stat values
     in its overlay.)
  4. Trio + gauge only: early return when the overlay is the identity
     (t<0.08 / pw==0, pulse==0) - exact, no math runs at all.
     (Rocket/cyber already early-returned.)

  NOT changed: 6s duration, 1600x640, 30fps, safe-zone, designs,
  routing, templates, alert logic, base pre-render, ffmpeg preset
  (still veryfast crf 18 - see note below), cold render path
  (frame_at uses the same overlay_add, so cold renders get faster
  too, with the same pixels). No new dependency, no threads, no
  processes: the win is pure numpy-layout hygiene, so there is no
  fork/thread risk inside the bot process.

  Preset note: ultrafast was measured too (encode 4.1s -> 1.8s) but
  the file grows ~75% (trio 2.5MB -> 4.7MB), which costs back most
  of the saving in Telegram upload time and slightly lowers quality,
  so the preset is deliberately NOT changed.

  Memory: 5 extra (H,W,3) float32 buffers per pipeline (~61MB),
  freed when the render finishes. The ptext cache is bounded
  (512 entries, ~12MB max).

Measured (local VM, throttled ~1.5 shared CPUs; VPS has 4 real cores,
so the encode/decode part should be a bit faster there; numbers below
are the local before/after for the same warm renders, same params
Pumpwatch1/PI/SOL, crf 18, preset veryfast, 180 frames 1600x640):
  warm trio matrix 40x:   15.7s -> 9.2s   (overlay loop 14.3s -> 5.3s)
  warm rocket 20x:        13.0s -> 8.1s   (overlay loop 11.7s -> 4.6s)
  warm cyber 30x slam:    14.3s -> 9.8s   (overlay loop 11.7s -> 4.5s)
  warm gauge 10x red:     13.5s -> 8.6s   (overlay loop 14.8s -> 7.8s)
  (Overlay-loop times include frombuffer+astype+clip+md5 per frame, so
  the overlay itself improved more than the loop times show.)
  Pixel check vs original warm videos (decoded frames): rocket, cyber
  and gauge are BIT-IDENTICAL (max diff 0, 180/180 frames). Trio
  matrix differs by at most 1 level on 3 frames in a same-process
  pairwise comparison (mean abs diff 0.00000); across processes the
  trio matrix renderer itself is nondeterministic (two ORIGINAL runs
  differ on 177/180 frames, mean abs 1.18), so the patched trio output
  (mean abs 1.03 vs the original run) sits inside the original's own
  run-to-run variation. No ~2x overall speedup was safely achievable:
  after the overlay fix, decode (~2-5s) + encode (~4s) + clip (~1.5s)
  become the floor, so the honest overall win is ~1.5-1.7x.

Usage: cd /opt/bot && python3 apply_warm_overlay_fast.py
  Optional: python3 apply_warm_overlay_fast.py <dir>  (test on copies)
Idempotent: 2nd run prints [skip] for every file and exits 0.
Fail-safe: each file's md5 must match a known version (trio accepts
  pristine, flat-fixed, name-capped, or the deployed name-cap+flat
  md5; rocket accepts pristine or name-capped) and every anchor must
  match exactly once, or the patch exits 1 and writes NOTHING.
Backup: <file>.bak_warmfast (written before any change).
"""
import hashlib
import os
import py_compile
import sys

MARKER = "# WARM_OVERLAY_FAST_NOV14"
BACKUP_SUFFIX = ".bak_warmfast"

# ---------------------------------------------------------------- trio
TRIO_OLD1 = '''def ptext(fr, s, path, size, x, y, fill, anchor="m"):'''
TRIO_NEW1 = '''# WARM_OVERLAY_FAST_NOV14: cache of rendered text arrays, keyed by
# (string, font, size, fill). Rendering is deterministic, and the stat
# values stop changing after the count-up, so most frames reuse the
# same arrays instead of re-rendering them (same idea as rocket's
# _PUT_TEXT_CACHE). Bounded at 512 entries, cleared when full.
_PTEXT_CACHE = {}


def ptext(fr, s, path, size, x, y, fill, anchor="m"):'''

TRIO_OLD2 = '''    f = font(path, size * K * 2)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = tmp.textbbox((0, 0), s, font=f, anchor="ls")
    pad = 6
    im = Image.new("RGBA", ((r - l) + pad * 2, int(size * K * 2 * 1.5) + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad + int(size * K * 2 * 1.1)), s, font=f, fill=fill, anchor="ls")
    w2, h2 = (im.width + 1) // 2, (im.height + 1) // 2
    im = im.resize((w2, h2), Image.LANCZOS)
    arr = np.asarray(im, np.float32)'''
TRIO_NEW2 = '''    pad = 6
    key = (s, path, size, fill)
    arr = _PTEXT_CACHE.get(key)
    if arr is None:
        f = font(path, size * K * 2)
        tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
        l, t, r, b = tmp.textbbox((0, 0), s, font=f, anchor="ls")
        im = Image.new("RGBA", ((r - l) + pad * 2, int(size * K * 2 * 1.5) + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((pad - l, pad + int(size * K * 2 * 1.1)), s, font=f, fill=fill, anchor="ls")
        w2, h2 = (im.width + 1) // 2, (im.height + 1) // 2
        im = im.resize((w2, h2), Image.LANCZOS)
        arr = np.asarray(im, np.float32)
        if len(_PTEXT_CACHE) > 512:
            _PTEXT_CACHE.clear()
        _PTEXT_CACHE[key] = arr
    w2, h2 = arr.shape[1], arr.shape[0]'''

TRIO_OLD3 = '''    trgb, ta = hd["text"][..., :3], hd["text"][..., 3:4] / 255.
    gtrgb, gta = hd["gtext"][..., :3], hd["gtext"][..., 3:4] / 255.'''
TRIO_NEW3 = '''    trgb, ta = hd["text"][..., :3], hd["text"][..., 3:4] / 255.
    gtrgb, gta = hd["gtext"][..., :3], hd["gtext"][..., 3:4] / 255.
    # WARM_OVERLAY_FAST_NOV14: trgb/gtrgb were non-contiguous views into
    # the RGBA text arrays (16B stride); multiplying them cost ~13ms
    # per frame each. Contiguous copies make the per-pw build a plain op.
    trgb = np.ascontiguousarray(trgb)
    gtrgb = np.ascontiguousarray(gtrgb)
    # WARM_OVERLAY_FAST_NOV14: scratch buffers + per-pw fused overlay
    # factors (see _ensure_pw3). The overlay math is fr = fr*A3 + B
    # then fr = fr*C3 + D, plus the G_text glow; A3/B/C3/D/M3 depend
    # only on pw, so they are built once per pw value (single-entry
    # cache; pw is 1.0 for 165 of 180 frames) and the per-frame path
    # is 7 plain contiguous (H,W,3) ops (~4ms vs ~52ms). Values match
    # the old math up to float reassociation (max 1 level on rare
    # pixels, mean ~0).
    _s0 = (1.0 - fm * 0.97).astype(np.float32)   # per-render constant
    _s2 = np.empty((H, W), np.float32)          # lm*pw
    _s3 = np.empty((H, W), np.float32)          # 1 - lm*pw
    _m = np.empty((H, W), np.float32)           # (1-fm*0.97)*(1-lm*pw)
    _b1 = np.empty((H, W, 3), np.float32)
    _t1 = np.empty((H, W, 1), np.float32)       # ta*pw
    _t2 = np.empty((H, W, 1), np.float32)       # 1 - ta*pw
    _t3 = np.empty((H, W, 1), np.float32)       # gta*pw
    _t4 = np.empty((H, W, 1), np.float32)       # 1 - gta*pw
    _pw3 = {"pw": None,
            "M3": np.empty((H, W, 3), np.float32),
            "A3": np.empty((H, W, 3), np.float32),
            "B": np.empty((H, W, 3), np.float32),
            "C3": np.empty((H, W, 3), np.float32),
            "D": np.empty((H, W, 3), np.float32)}

    def _ensure_pw3(pw):
        if _pw3["pw"] == pw:
            return
        np.multiply(lm, pw, out=_s2)
        np.subtract(1.0, _s2, out=_s3)
        np.multiply(_s0, _s3, out=_m)
        _pw3["M3"][:] = _m[..., None]
        np.multiply(ta, pw, out=_t1)
        np.subtract(1.0, _t1, out=_t2)
        _pw3["A3"][:] = _t2
        np.multiply(trgb, _t1, out=_pw3["B"])
        np.multiply(gta, pw, out=_t3)
        np.subtract(1.0, _t3, out=_t4)
        _pw3["C3"][:] = _t4
        np.multiply(gtrgb, _t3, out=_pw3["D"])
        _pw3["pw"] = pw'''

TRIO_OLD4 = '''        t, ts, pw, pulse = _timing(i)
        # In the original order the header glow was added BEFORE the fm/lm
        # blends, so it was scaled by (1-fm*0.97) and (1-lm*pw). Replicate
        # those two factors here so the glow matches inside the header boxes
        # and on the frame lines. (The flash / header-lightning terms are
        # additive, so their order vs the text only affects anti-aliased
        # text edges during the flash, as in the gauge warm path.)
        fr += G_text * pulse * (1 - fm * 0.97)[..., None] * (1 - (lm * pw))[..., None]
        fr *= (1 - ta * pw)
        fr += trgb * ta * pw
        fr *= (1 - gta * pw)
        fr += gtrgb * gta * pw
        if t >= 0.08:
            vals, _prog, _cu = _vals(i, t)
            if design == "area":
                draw_area_values(fr, t, ctx, vals)
            elif design == "orbit":
                draw_orbit_values(fr, t, ctx, vals)
            else:
                draw_matrix_values(fr, t, ctx, vals)
        return fr'''
TRIO_NEW4 = '''        nonlocal _b1  # WARM_OVERLAY_FAST_NOV14: _b1 *= ... below would
        # otherwise bind _b1 as a local (UnboundLocalError); _b1 lives
        # in the enclosing _trio_pipeline scope (see TRIO_NEW3).
        t, ts, pw, pulse = _timing(i)
        if t < 0.08:
            return fr  # WARM_OVERLAY_FAST_NOV14: pw == 0 and pulse == 0
            # here, so the overlay is the identity (values are skipped
            # below anyway); skips the per-pw build for the first frames.
        # WARM_OVERLAY_FAST_NOV14: per-frame path is 7 plain contiguous
        # ops on the cached per-pw factors (see _ensure_pw3). The header
        # glow keeps its (1-fm*0.97)*(1-lm*pw) attenuation via M3.
        _ensure_pw3(pw)
        np.multiply(G_text, pulse, out=_b1)
        _b1 *= _pw3["M3"]
        fr += _b1
        fr *= _pw3["A3"]
        fr += _pw3["B"]
        fr *= _pw3["C3"]
        fr += _pw3["D"]
        vals, _prog, _cu = _vals(i, t)
        if design == "area":
            draw_area_values(fr, t, ctx, vals)
        elif design == "orbit":
            draw_orbit_values(fr, t, ctx, vals)
        else:
            draw_matrix_values(fr, t, ctx, vals)
        return fr'''

# ------------------------------------------------------- rocket / cyber
# The numpy block of overlay_add is identical in both files; only the
# docstring / _pw_pulse unpacking differ, so the anchor starts at the
# first np.multiply line.
RC_OLD_OVERLAY = '''        np.multiply(lm, pw, out=_s2)
        np.subtract(1.0, _s2, out=_s3)
        np.multiply(_s0, _s3, out=_m)
        np.multiply(G_text, pulse, out=_b1)
        _b1 *= _m[..., None]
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
        fr += _b1'''
RC_NEW_OVERLAY = '''        # WARM_OVERLAY_FAST_NOV14: per-frame path is 7 plain contiguous
        # ops on the cached per-pw factors (see _ensure_pw3). The old
        # code did the same math with (H,W,1) broadcasts and
        # non-contiguous trgb/gtrgb multiplies (~52ms/frame); this is
        # ~4ms/frame. Values match up to float reassociation.
        _ensure_pw3(pw)
        np.multiply(G_text, pulse, out=_b1)
        _b1 *= _pw3["M3"]
        fr += _b1
        fr *= _pw3["A3"]
        fr += _pw3["B"]
        fr *= _pw3["C3"]
        fr += _pw3["D"]'''

RC_OLD_EXTRACT = '''    trgb, ta = st["text"][..., :3], st["text"][..., 3:4] / 255.
    gtrgb, gta = st["gtext"][..., :3], st["gtext"][..., 3:4] / 255.'''
RC_NEW_EXTRACT = '''    trgb, ta = st["text"][..., :3], st["text"][..., 3:4] / 255.
    gtrgb, gta = st["gtext"][..., :3], st["gtext"][..., 3:4] / 255.
    # WARM_OVERLAY_FAST_NOV14: trgb/gtrgb were non-contiguous views into
    # the RGBA text arrays (16B stride); multiplying them cost ~13ms
    # per frame each. Contiguous copies make the per-pw build a plain op.
    trgb = np.ascontiguousarray(trgb)
    gtrgb = np.ascontiguousarray(gtrgb)'''

ENSURE_PW3 = '''    # WARM_OVERLAY_FAST_NOV14: per-pw fused overlay factors.
    # M3/A3/B/C3/D depend only on pw (single-entry cache; pw is 1.0
    # for 165 of 180 frames). Built once per pw value, reused after.
    _pw3 = {"pw": None,
            "M3": np.empty((H, W, 3), np.float32),
            "A3": np.empty((H, W, 3), np.float32),
            "B": np.empty((H, W, 3), np.float32),
            "C3": np.empty((H, W, 3), np.float32),
            "D": np.empty((H, W, 3), np.float32)}

    def _ensure_pw3(pw):
        if _pw3["pw"] == pw:
            return
        np.multiply(lm, pw, out=_s2)
        np.subtract(1.0, _s2, out=_s3)
        np.multiply(_s0, _s3, out=_m)
        _pw3["M3"][:] = _m[..., None]
        np.multiply(ta, pw, out=_t1)
        np.subtract(1.0, _t1, out=_t2)
        _pw3["A3"][:] = _t2
        np.multiply(trgb, _t1, out=_pw3["B"])
        np.multiply(gta, pw, out=_t3)
        np.subtract(1.0, _t3, out=_t4)
        _pw3["C3"][:] = _t4
        np.multiply(gtrgb, _t3, out=_pw3["D"])
        _pw3["pw"] = pw'''

# ---------------------------------------------------------------- gauge
GAUGE_OLD_OVERLAY = '''        nonlocal _b1, _b2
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
        return fr'''
GAUGE_NEW_OVERLAY = '''        nonlocal _b1, _b2
        if pw == 0.0:
            return fr  # WARM_OVERLAY_FAST_NOV14: pulse == 0 when pw == 0,
            # so the overlay is the identity here (exact, no math runs).
        # WARM_OVERLAY_FAST_NOV14: per-frame path is 7 plain contiguous
        # ops on the cached per-pw factors (see _ensure_pw3). The old
        # code did the same math with (H,W,1) broadcasts and
        # non-contiguous trgb/gtrgb multiplies (~52ms/frame); this is
        # ~4ms/frame. Values match up to float reassociation.
        # (_M_for still fills _m for callers that read it; the overlay
        # itself now reads M3 instead.)
        _ensure_pw3(pw)
        np.multiply(G_text, pulse, out=_b1)
        _b1 *= _pw3["M3"]
        fr += _b1
        fr *= _pw3["A3"]
        fr += _pw3["B"]
        fr *= _pw3["C3"]
        fr += _pw3["D"]
        return fr'''

SPECS = [
    dict(target="champion_green_trio.py",
         md5s={"0b5ae2ca53c1c2d66d1227358efcd467",   # VPS fast version
               "5afe20493ee1d4cdc92af6e9542fa02b",  # + flat-fix applied
               "265c50bb2e41a898dad6a86d45ed8ca5",  # + name-cap fix applied
               "7a3d27c9f8cf75ed61d96ef239d7c99c"}, # DEPLOYED Nov 14: name-cap + flat-fix
         edits=[(TRIO_OLD1, TRIO_NEW1, "ptext cache dict"),
                (TRIO_OLD2, TRIO_NEW2, "ptext cache lookup"),
                (TRIO_OLD3, TRIO_NEW3, "trio scratch + _ensure_pw3"),
                (TRIO_OLD4, TRIO_NEW4, "trio overlay_add")]),
    dict(target="champion_rocket_neon.py",
         md5s={"6589ac58dab0a4f7236ad698fe3d9c3c",
               "1f33dd6372f00980f60e443dd64cb63c"}, # DEPLOYED Nov 14: + name-cap fix
         edits=[(RC_OLD_EXTRACT, RC_NEW_EXTRACT, "rocket trgb contig"),
                ("    _t4 = np.empty((H, W, 1), np.float32)       # 1 - gta*pw",
                 "    _t4 = np.empty((H, W, 1), np.float32)       # 1 - gta*pw\n" + ENSURE_PW3,
                 "rocket _ensure_pw3"),
                (RC_OLD_OVERLAY, RC_NEW_OVERLAY, "rocket overlay_add")]),
    dict(target="champion_cyberhud_orange.py",
         md5s={"39ba971ae7ae5b5b2bd3b8e01d61eb14"},
         edits=[(RC_OLD_EXTRACT, RC_NEW_EXTRACT, "cyber trgb contig"),
                ("    _t4 = np.empty((H, W, 1), np.float32)       # 1 - gta*pw",
                 "    _t4 = np.empty((H, W, 1), np.float32)       # 1 - gta*pw\n" + ENSURE_PW3,
                 "cyber _ensure_pw3"),
                (RC_OLD_OVERLAY, RC_NEW_OVERLAY, "cyber overlay_add")]),
    dict(target="champion_video.py",
         md5s={"f8c7f195ef356d63e09a1f072157e2bd"},
         edits=[(RC_OLD_EXTRACT, RC_NEW_EXTRACT, "gauge trgb contig"),
                ("    _t4 = np.empty((H, W, 1), np.float32)        # 1 - gta*pw",
                 "    _t4 = np.empty((H, W, 1), np.float32)        # 1 - gta*pw\n" + ENSURE_PW3,
                 "gauge _ensure_pw3"),
                (GAUGE_OLD_OVERLAY, GAUGE_NEW_OVERLAY, "gauge _overlay_add")]),
]


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    target_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    # ---- phase 1: verify everything before writing anything ----
    planned = []
    for spec in SPECS:
        path = os.path.join(target_dir, spec["target"])
        if not os.path.exists(path):
            print(f"[fail] {spec['target']} not found in {target_dir}")
            return 1
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        if MARKER in src:
            print(f"[skip] {MARKER} already present in {spec['target']} - nothing to do.")
            continue
        md5 = _md5(path)
        if md5 not in spec["md5s"]:
            print(f"[fail] {spec['target']} md5 {md5} is not a known version "
                  f"(expected one of {sorted(spec['md5s'])}); refusing to patch.")
            return 1
        for old, _new, label in spec["edits"]:
            n = src.count(old)
            if n != 1:
                print(f"[fail] {spec['target']}: anchor '{label}' found {n}x "
                      f"(expected exactly 1x); refusing to patch.")
                return 1
        planned.append((spec, path, src))
    if not planned:
        print("[skip] all files already patched.")
        return 0
    # ---- phase 2: apply, back up, compile-check ----
    for spec, path, src in planned:
        new_src = src
        for old, new, _label in spec["edits"]:
            new_src = new_src.replace(old, new, 1)
        backup = path + BACKUP_SUFFIX
        with open(backup, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"[ok] backup: {os.path.basename(backup)}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_src)
        try:
            py_compile.compile(path, doraise=True)
        except Exception as e:
            with open(path, "w", encoding="utf-8") as f:
                f.write(src)
            print(f"[fail] py_compile failed for {spec['target']}: {e}; restored backup.")
            return 1
        print(f"[done] {MARKER} applied to {spec['target']} (md5 {_md5(path)})")
    print("Warm overlay fast patch applied. Restart the bot; no base "
          "clear is needed (bases are unchanged - only the overlay "
          "changed). Verify with /testchampion 20 (rocket), 30 (cyber), "
          "10 (gauge); trio 40x has no /testchampion level, so it "
          "verifies on the next real 40x champion alert.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
