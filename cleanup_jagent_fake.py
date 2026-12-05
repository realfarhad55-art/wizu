#!/usr/bin/env python3
"""Clean up the fake $JAGENT record (Nov 12 2026, one-time).

$JAGENT (CA 0x4c453e139467c2e3a26940efd8bb06925a0047a8, @Flokiarmywhale, BNB):
real call MC was 22K, but the bot locked entry_mc=1384 (1.4K) from a
stale/low live DexScreener read at detection (entry_src='live', no MC in
the caller's post to sanity-check against). The pre-post confirm reads
and the 48s background confirm all agreed on the same stale low value,
so the entry was never revised. The token really peaked at ~108.6K MC
(real ~4.9x from 22K), then rugged. The bot fired fake 5x-75x alerts
and awarded fake points. This script repairs the stored record:

  * tracked_calls.json: entry_mc 1384 -> 22000, entry_price scaled by
    the same factor (1.384e-06 -> ~2.2e-05), entry_fmt -> "22.0K MC",
    entry_src -> "manual_fix", entry_confirmed -> True,
    peak_ratio 78.4646 -> ~4.936 (108595/22000), peak_mc 108595 kept,
    last_ratio clamped to the real peak.
  * sent_milestones.json: keeps only genuinely reached milestones
    (<= real peak 4.936x): {2, 3, 4}. Removes all >= 5x.
  * milestone_posts.json: keeps only the genuinely posted champion
    milestone '2'. Removes 5,8,10,15,20,22,25,28,30,35,40,45,50,55,
    60,65,70,75.
  * channel_points.json: keeps only tiers genuinely earned (threshold
    <= real peak 4.936x): tier 2 (10 pts). Removes tiers 10 and 50
    (25 + 50 = 75 pts) from @Flokiarmywhale's total.

VPS-ONLY script, never GitHub. Run from /opt/bot (data files in ./data/).
IMPORTANT: stop the bot FIRST (`systemctl stop bot`) — the bot holds these
files in memory and its next save would overwrite the cleanup. Run this,
then start the bot again (`systemctl start bot`).
Backs up all 4 files to *.bak_jagent BEFORE writing (existing backups are
kept, never overwritten). Idempotent: a 2nd run finds nothing to fix and
exits 0 without writing. Fail-safe: if the call key is not found, exits 1
and changes nothing.
"""
import json
import os
import shutil
import sys

CALL_KEY = "flokiarmywhale_0x4c453e139467c2e3a26940efd8bb06925a0047a8"
CHANNEL = "flokiarmywhale"
REAL_ENTRY_MC = 22000
# POINT_TIERS from core.py
POINT_TIERS = [(50, 50), (10, 25), (2, 10)]

FILES = ["tracked_calls.json", "sent_milestones.json",
         "milestone_posts.json", "channel_points.json"]


def fmt_mc(value):
    """Same as core.py fmt_mc: 22000 -> '22.0K MC'."""
    if not value:
        return "N/A"
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B MC"
    elif value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M MC"
    elif value >= 1_000:
        return f"{value / 1_000:.1f}K MC"
    return f"{value:.0f} MC"


def find_data_dir():
    for cand in ("data", "/opt/bot/data"):
        if os.path.exists(os.path.join(cand, "tracked_calls.json")):
            return cand
    return None


def load(d, name):
    with open(os.path.join(d, name), encoding="utf-8") as fh:
        return json.load(fh)


def save(d, name, obj):
    tmp = os.path.join(d, name + ".tmp_jagent")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    os.replace(tmp, os.path.join(d, name))


def main():
    d = find_data_dir()
    if d is None:
        print("[FAIL] data dir not found (run from /opt/bot)")
        return 1

    tracked = load(d, "tracked_calls.json")
    if CALL_KEY not in tracked:
        print(f"[FAIL] call key not found: {CALL_KEY} — nothing changed")
        return 1
    call = tracked[CALL_KEY]

    sent = load(d, "sent_milestones.json")
    posts = load(d, "milestone_posts.json")
    points = load(d, "channel_points.json")

    # ---- real peak from the stored peak_mc and the corrected entry ----
    old_entry_mc = float(call.get("entry_mc") or 0)
    old_entry_price = float(call.get("entry_price") or 0)
    peak_mc = float(call.get("peak_mc") or 0)
    if old_entry_mc <= 0 or peak_mc <= 0:
        print("[FAIL] bad stored entry/peak (entry_mc=%s peak_mc=%s)" % (old_entry_mc, peak_mc))
        return 1
    real_peak = peak_mc / REAL_ENTRY_MC
    new_entry_price = old_entry_price * (REAL_ENTRY_MC / old_entry_mc) if old_entry_price else 0

    # ---- before snapshot ----
    before_entry_mc = call.get("entry_mc")
    before_entry_price = call.get("entry_price")
    before_peak = call.get("peak_ratio")
    before_ms = sorted({int(x) for x in sent.get(CALL_KEY, [])})
    before_posts = sorted(posts.get(CALL_KEY, {}).keys())
    entry = points.get(CHANNEL, {})
    before_pts = entry.get("points", 0)
    before_tiers = list((entry.get("awarded_tiers") or {}).get(CALL_KEY, []))

    # Genuinely reached milestones: X <= real peak.
    fake_ms = [m for m in before_ms if float(m) > real_peak]
    kept_ms = [m for m in before_ms if float(m) <= real_peak]
    # Genuinely earned tiers: threshold <= real peak.
    earned_tiers = {t for t, _p in POINT_TIERS if t <= real_peak}
    tiers_after = [t for t in before_tiers if t in earned_tiers]
    tiers_before_sum = sum(p for t, p in POINT_TIERS if t in before_tiers)
    tiers_after_sum = sum(p for t, p in POINT_TIERS if t in tiers_after)
    pts_delta = tiers_before_sum - tiers_after_sum

    entry_wrong = abs(float(before_entry_mc) - REAL_ENTRY_MC) > 1e-9
    peak_wrong = (before_peak is None) or abs(float(before_peak) - real_peak) > 1e-9
    posts_fake = [k for k in before_posts if float(k) > real_peak]

    if not fake_ms and not entry_wrong and not peak_wrong and pts_delta == 0 and not posts_fake:
        print("[ok] $JAGENT record already clean — nothing to do")
        print(f"     entry_mc={before_entry_mc} peak_ratio={before_peak} "
              f"milestones={before_ms} points={before_pts} tiers={before_tiers}")
        return 0

    # ---- backup (keep existing backups, never overwrite) ----
    for name in FILES:
        src = os.path.join(d, name)
        bak = src + ".bak_jagent"
        if os.path.exists(src) and not os.path.exists(bak):
            shutil.copy2(src, bak)
            print(f"[ok] backup: {bak}")

    changed = []

    # ---- 1. tracked_calls: fix entry + peak ----
    if entry_wrong:
        call["entry_mc"] = REAL_ENTRY_MC
        call["entry_price"] = new_entry_price
        call["entry_fmt"] = fmt_mc(REAL_ENTRY_MC)
        call["entry_src"] = "manual_fix"
        call["entry_confirmed"] = True
        changed.append(f"entry_mc {before_entry_mc} -> {REAL_ENTRY_MC}")
        changed.append(f"entry_price {before_entry_price} -> {new_entry_price}")
        changed.append(f"entry_fmt -> {fmt_mc(REAL_ENTRY_MC)!r}, entry_src -> 'manual_fix'")
    if peak_wrong:
        call["peak_ratio"] = real_peak
        call["peak_mc_fmt"] = fmt_mc(peak_mc)
        changed.append(f"peak_ratio {before_peak} -> {real_peak:.4f} (real, from 22K entry)")
        changed.append(f"peak_mc {peak_mc} kept, peak_mc_fmt -> {fmt_mc(peak_mc)!r}")
    try:
        _lr = float(call.get("last_ratio", 0) or 0)
    except (TypeError, ValueError):
        _lr = 0.0
    if _lr > real_peak:
        call["last_ratio"] = real_peak
        changed.append(f"last_ratio {_lr} -> {real_peak:.4f} (clamped to real peak)")

    # ---- 2. sent_milestones: keep only genuinely reached ----
    if fake_ms:
        sent[CALL_KEY] = kept_ms
        changed.append(f"sent_milestones removed {fake_ms}, kept {kept_ms}")

    # ---- 3. milestone_posts: keep only genuinely posted ----
    if CALL_KEY in posts and isinstance(posts[CALL_KEY], dict) and posts_fake:
        for k in posts_fake:
            del posts[CALL_KEY][k]
        changed.append(f"milestone_posts removed {sorted(posts_fake)}, kept {sorted(posts[CALL_KEY].keys())}")

    # ---- 4. channel_points: keep only genuinely earned tiers ----
    if pts_delta > 0:
        awarded = entry.get("awarded_tiers") or {}
        awarded[CALL_KEY] = tiers_after
        entry["awarded_tiers"] = awarded
        entry["points"] = max(0, before_pts - pts_delta)
        points[CHANNEL] = entry
        changed.append(f"points {before_pts} -> {entry['points']} (-{pts_delta}: tiers {before_tiers} -> {tiers_after})")
    elif before_tiers and tiers_after != before_tiers:
        awarded = entry.get("awarded_tiers") or {}
        awarded[CALL_KEY] = tiers_after
        entry["awarded_tiers"] = awarded
        points[CHANNEL] = entry
        changed.append(f"awarded_tiers {before_tiers} -> {tiers_after} (no points change)")

    # ---- write ----
    save(d, "tracked_calls.json", tracked)
    if fake_ms:
        save(d, "sent_milestones.json", sent)
    if posts_fake:
        save(d, "milestone_posts.json", posts)
    if pts_delta > 0 or (before_tiers and tiers_after != before_tiers):
        save(d, "channel_points.json", points)

    print("[done] $JAGENT fake record cleaned:")
    for line in changed:
        print(f"  - {line}")
    print(f"  real peak = {real_peak:.2f}x (from 22K entry to {peak_mc:.0f} peak MC)")
    print(f"  verify with /checkpoints — @Flokiarmywhale total is now {entry.get('points', before_pts)} (was {before_pts})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
