#!/usr/bin/env python3
"""Make the trio champion video's big X number and "WizardScan" title flat.

ISSUE (2026-11-14, owner): in the 40x/50x trio videos the "WizardScan"
title and the big X multiplier still carry effects. Owner wants them
removed: flat, clean text/number, no glow, no lightning, no fringe.

WHAT WAS REMOVED (and only this):
  (a) Big X number (NeonNum.draw): the outer neon glow (glow_out), the
      ambient glow (amb), the inner-gradient interior (ig), the fringe
      overlay and the thin white hair edge. The number is now a SOLID
      palette color, shaped only by the glyph alpha mask. Count-up,
      scale flicker and the brief white flash on landing are kept.
  (b) Big X number lightning: the num.lightning() call in frame_base that
      drew jagged bolts inside the number is removed. (The lightning()
      method itself is left in place, unused.)
  (c) "WizardScan" title: the lightning bolts drawn ACROSS the title in
      frame_base's logo-lightning block (2 horizontal + 3 vertical bolts
      at TITLE_Y) are removed. The title text itself was already flat.
      The logo's own radial bolts + arc are KEPT.

NOT touched: frame-line glow (G_static), rank/$SYMBOL text glow (G_text),
logo gold glow, KOL-box / rank-box lightning, the full-screen flash on
landing, the count-up, the pulse, the design bodies (area/orbit/matrix),
or any other element.

CAVEAT: the trio pre-rendered BASE (render_trio_base) bakes frame_base,
so the X and the title lightning live in the cached base. After deploy,
old bases (with the effects) are used until they expire (~30 min) or are
cleared. To take effect immediately, delete the cached trio bases:
  rm -f $CHAMP_VIDEO_DIR/champ_bases/champ-base-trio-*.mp4
(or just wait ~30 min for the prerender job to rebuild them).

VPS-ONLY one-time script. Never commit to GitHub.
Idempotent: exits [skip] if the marker is already present.
Fail-safe: ALL THREE anchors are checked BEFORE anything is written;
a mismatch in any -> exit 1, nothing written.
Backup: champion_green_trio.py.bak_flatx
"""
import os
import py_compile
import shutil
import sys

MARKER = "FLAT_X_NOV14"
CANDIDATES = ["/opt/bot/champion_green_trio.py", "champion_green_trio.py", "./champion_green_trio.py"]

# (a) NeonNum.draw — flat solid interior, no glow / fringe / hair.
ANCHOR_DRAW = """    def draw(self, fr, s, center, pulse, alpha=1.0, flash=0.0, scale_flick=1.0):
        n = np.array(self.pal["n"], np.float32); hot = np.array(self.pal["hot"], np.float32)
        L = self.layer(s)
        x0, y0, bw, bh = self.region(center)
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + bw), min(H, y0 + bh)
        sl = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
        reg = fr[ya:yb, xa:xb]
        k = alpha * pulse
        reg += n * (L["glow_out"][sl] * 1.12 * k + L["amb"][sl] * 0.16 * k)[..., None]
        base_int = self.drv["base_int"]
        edge_c = self.drv["edge_c"]
        ig = L["ig"][sl][..., None]
        interior = (base_int * (1 - ig) + edge_c * ig) * scale_flick
        if flash > 0:
            interior = interior * (1 - flash * 0.7) + 255 * flash * 0.7
        a0 = (L["a0"][sl] * alpha)[..., None]
        reg[:] = reg * (1 - a0) + interior * a0
        fr_ = (L["fringe"][sl] * 0.9 * alpha)[..., None]
        reg[:] = reg * (1 - fr_) + self.drv["fringe"] * fr_
        h = (L["hair"][sl] * alpha)[..., None]
        reg[:] = reg * (1 - h) + hot * h"""

REPLACEMENT_DRAW = """    def draw(self, fr, s, center, pulse, alpha=1.0, flash=0.0, scale_flick=1.0):
        # FLAT_X_NOV14: solid palette color, no outer glow, no ambient glow,
        # no inner gradient, no fringe, no hair edge. Only the glyph alpha
        # mask shapes the number. (pulse no longer affects the number.)
        n = np.array(self.pal["n"], np.float32)
        L = self.layer(s)
        x0, y0, bw, bh = self.region(center)
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + bw), min(H, y0 + bh)
        sl = (slice(ya - y0, yb - y0), slice(xa - x0, xb - x0))
        reg = fr[ya:yb, xa:xb]
        interior = np.empty((yb - ya, xb - xa, 3), np.float32)
        interior[:] = n * scale_flick
        if flash > 0:
            interior = interior * (1 - flash * 0.7) + 255 * flash * 0.7
        a0 = (L["a0"][sl] * alpha)[..., None]
        reg[:] = reg * (1 - a0) + interior * a0"""

# (b) frame_base — no lightning inside the hero number.
ANCHOR_LIGHTNING = """            if prog < 1:
                act = block_active(i, 41, 0.35, 2)
                bl = 2
            else:
                act = (0 <= ts < 0.7) or block_active(i, 43, 0.72, 2)
                bl = 7 if 0 <= ts < 0.5 else 4
            if act:
                num.lightning(fr, label, cfg["num_c"], random.Random(i * 29 + 7), 1.0 + (0.6 if 0 <= ts < 0.5 else 0), bl)"""

REPLACEMENT_LIGHTNING = """            # FLAT_X_NOV14: no lightning inside the hero number (removed)."""

# (c) frame_base logo-lightning block — no bolts across the "WizardScan" title.
# The logo's own radial bolts + arc above this block are kept.
ANCHOR_TITLE = """            tx0, tx1 = px(TITLE_X), px(740)
            for _ in range(2):
                xa = r3.uniform(tx0, tx1 - 120); ya = px(TITLE_Y) + r3.choice([-1, 1]) * px(r3.uniform(13, 19))
                d4.line(jag(xa, ya, xa + r3.uniform(70, 170), ya + r3.uniform(-9, 9), r3, 11, 7), fill=255, width=2)
            for _ in range(3):
                xa = r3.uniform(tx0, tx1)
                d4.line(jag(xa, px(TITLE_Y) - px(17), xa + r3.uniform(-10, 10), px(TITLE_Y) + px(17), r3, 5, 6), fill=255, width=1)"""

REPLACEMENT_TITLE = """            # FLAT_X_NOV14: no lightning bolts across the "WizardScan" title
            # (removed). The logo's own radial bolts + arc above are kept."""


def find_target():
    for p in CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def main():
    target = find_target()
    if not target:
        print("[fail] champion_green_trio.py not found (looked in /opt/bot and cwd).")
        print("       cd /opt/bot first, then run this script.")
        return 1

    with open(target, "r", encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        print(f"[skip] {MARKER} already present in {target} — nothing to do.")
        return 0

    for name, anchor in (("DRAW", ANCHOR_DRAW), ("LIGHTNING", ANCHOR_LIGHTNING), ("TITLE", ANCHOR_TITLE)):
        count = src.count(anchor)
        if count != 1:
            print(f"[fail] {name} anchor found {count}x (expected exactly 1x) in {target}.")
            print("       Aborting — nothing written. File may be a different version.")
            return 1

    backup = target + ".bak_flatx"
    shutil.copy2(target, backup)
    print(f"[ok] backup: {backup}")

    src = src.replace(ANCHOR_DRAW, REPLACEMENT_DRAW, 1)
    src = src.replace(ANCHOR_LIGHTNING, REPLACEMENT_LIGHTNING, 1)
    src = src.replace(ANCHOR_TITLE, REPLACEMENT_TITLE, 1)

    if MARKER not in src:
        print("[fail] marker missing after replacement — aborting, restoring backup.")
        shutil.copy2(backup, target)
        return 1

    with open(target, "w", encoding="utf-8") as f:
        f.write(src)

    try:
        py_compile.compile(target, doraise=True)
    except py_compile.PyCompileError as e:
        print(f"[fail] py_compile failed: {e} — restoring backup.")
        shutil.copy2(backup, target)
        return 1

    print(f"[done] {MARKER} applied to {target}")
    print("       Next: restart the bot, and clear cached trio bases so the")
    print("       fix shows immediately (else old bases expire in ~30 min):")
    print("         rm -f ${CHAMP_VIDEO_DIR:-/tmp}/champ_bases/champ-base-trio-*.mp4")
    print("       Then verify with /testchampion 40 (or 50).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
