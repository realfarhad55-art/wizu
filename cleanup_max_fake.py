#!/usr/bin/env python3
"""Clean up the fake $MAX record (Nov 11 2026, one-time).

$MAX (CA 4RK13gb4Kpxrk5jgAd8kUw3FRCJmbw7sH1765Gokpump, @Pumpwatch1):
real peak ~$214K MC (~1.6x from 134K), never hit 2x, now ~$2.3K.
A backfill cascade after a restart fired fake 2x-25x alerts and awarded
fake points/champion status. This script repairs the stored record:

  * tracked_calls.json: peak_ratio 39.7548 -> 1.6, peak_mc 16018608 -> 214000,
    peak_mc_fmt -> "214.0K MC". entry_mc (134000, correct) and entry_price
    are NOT touched.
  * sent_milestones.json: removes fake milestones {2,5,8,10,15,20,22,25}.
  * milestone_posts.json: removes those milestones' post entries.
  * channel_points.json: purges the wrongly-awarded points for @Pumpwatch1
    (same math as _purge_points_for_milestones: POINT_TIERS
    [(50,50),(10,25),(2,10)], highest tier only per call).

VPS-ONLY script, never GitHub. Run from /opt/bot (data files in ./data/).
IMPORTANT: stop the bot FIRST (`systemctl stop bot`) — the bot holds these
files in memory and its next save would overwrite the cleanup. Run this,
then start the bot again (`systemctl start bot`).
Backs up all 4 files to *.bak_max BEFORE writing (existing backups are
kept, never overwritten). Idempotent: a 2nd run finds nothing to fix and
exits 0 without writing. Fail-safe: if the call key is not found, exits 1
and changes nothing.
"""
import json
import os
import shutil
import sys

CALL_KEY = "pumpwatch1_4RK13gb4Kpxrk5jgAd8kUw3FRCJmbw7sH1765Gokpump"
CHANNEL = "pumpwatch1"
FAKE_MS = {2, 5, 8, 10, 15, 20, 22, 25}
REAL_PEAK_RATIO = 1.6
REAL_PEAK_MC = 214000
# POINT_TIERS from core.py (highest tier only per call)
POINT_TIERS = [(50, 50), (10, 25), (2, 10)]

FILES = ["tracked_calls.json", "sent_milestones.json",
         "milestone_posts.json", "channel_points.json"]


def fmt_mc(value):
    """Same as core.py fmt_mc: 214000 -> '214.0K MC'."""
    if not value:
        return "N/A"
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B MC"
    elif value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M MC"
    elif value >= 1_000:
        return f"{value / 1_000:.1f}K MC"
    return f"{value:.0f} MC"


def get_point_tier_reward(x_val):
    """Same as core.py: (tier_threshold, points) for the given X."""
    for threshold, pts in POINT_TIERS:
        if x_val >= threshold:
            return threshold, pts
    return 0, 0


def find_data_dir():
    for cand in ("data", "/opt/bot/data"):
        if os.path.exists(os.path.join(cand, "tracked_calls.json")):
            return cand
    return None


def load(d, name):
    with open(os.path.join(d, name), encoding="utf-8") as fh:
        return json.load(fh)


def save(d, name, obj):
    # Atomic write (temp + replace), same as the bot's save_json.
    tmp = os.path.join(d, name + ".tmp_max")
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

    # ---- before snapshot ----
    before_peak = call.get("peak_ratio")
    before_mc = call.get("peak_mc")
    before_ms = sorted({int(x) for x in sent.get(CALL_KEY, [])})
    before_posts = sorted(posts.get(CALL_KEY, {}).keys())
    entry = points.get(CHANNEL, {})
    before_pts = entry.get("points", 0)
    before_tiers = list((entry.get("awarded_tiers") or {}).get(CALL_KEY, []))

    fake_present = [m for m in before_ms if m in FAKE_MS]
    peak_wrong = (before_peak is not None and abs(float(before_peak) - REAL_PEAK_RATIO) > 1e-9) \
        or (before_mc is not None and float(before_mc) != REAL_PEAK_MC)
    # Points actually awarded for this call (tiers recorded for this call_key).
    gone = {get_point_tier_reward(m)[0] for m in fake_present}
    tiers_before_sum = sum(tp for tt, tp in POINT_TIERS if tt in before_tiers)
    tiers_after = [t for t in before_tiers if t not in gone]
    tiers_after_sum = sum(tp for tt, tp in POINT_TIERS if tt in tiers_after)
    pts_delta = tiers_before_sum - tiers_after_sum

    if not fake_present and not peak_wrong and pts_delta == 0:
        print("[ok] $MAX record already clean — nothing to do")
        print(f"     peak_ratio={before_peak} peak_mc={before_mc} "
              f"milestones={before_ms} points={before_pts} tiers={before_tiers}")
        return 0

    # ---- backup (keep existing backups, never overwrite) ----
    for name in FILES:
        src = os.path.join(d, name)
        bak = src + ".bak_max"
        if os.path.exists(src) and not os.path.exists(bak):
            shutil.copy2(src, bak)
            print(f"[ok] backup: {bak}")

    changed = []

    # ---- 1. tracked_calls: fix peak, keep entry ----
    if peak_wrong:
        call["peak_ratio"] = REAL_PEAK_RATIO
        call["peak_mc"] = REAL_PEAK_MC
        call["peak_mc_fmt"] = fmt_mc(REAL_PEAK_MC)
        changed.append(f"peak_ratio {before_peak} -> {REAL_PEAK_RATIO}")
        changed.append(f"peak_mc {before_mc} -> {REAL_PEAK_MC}")
        changed.append(f"peak_mc_fmt -> {fmt_mc(REAL_PEAK_MC)!r}")
    # Defensive: last_ratio is the live ratio (max with peak_ratio gives the
    # displayed X). It should already be ~1.6 or lower after the dump, but a
    # stale high value would resurrect the fake X — clamp it to the real peak.
    try:
        _lr = float(call.get("last_ratio", 0) or 0)
    except (TypeError, ValueError):
        _lr = 0.0
    if _lr > REAL_PEAK_RATIO:
        call["last_ratio"] = REAL_PEAK_RATIO
        changed.append(f"last_ratio {_lr} -> {REAL_PEAK_RATIO} (clamped to real peak)")

    # ---- 2. sent_milestones: drop the fake milestones ----
    if fake_present:
        kept = [x for x in sent.get(CALL_KEY, []) if int(x) not in FAKE_MS]
        sent[CALL_KEY] = kept
        changed.append(f"sent_milestones removed {fake_present}, kept {sorted({int(x) for x in kept})}")

    # ---- 3. milestone_posts: drop the fake milestones' post entries ----
    if CALL_KEY in posts and isinstance(posts[CALL_KEY], dict):
        removed_posts = [k for k in list(posts[CALL_KEY].keys()) if int(k) in FAKE_MS]
        for k in removed_posts:
            del posts[CALL_KEY][k]
        if removed_posts:
            changed.append(f"milestone_posts removed {sorted(removed_posts)}")

    # ---- 4. channel_points: purge the wrongly-awarded tiers ----
    if pts_delta > 0:
        awarded = entry.get("awarded_tiers") or {}
        awarded[CALL_KEY] = tiers_after
        entry["awarded_tiers"] = awarded
        entry["points"] = max(0, before_pts - pts_delta)
        points[CHANNEL] = entry
        changed.append(f"points {before_pts} -> {entry['points']} (-{pts_delta}: tiers {before_tiers} -> {tiers_after})")
    elif before_tiers and gone:
        # Tiers listed but worth 0 (already netted out) — still clean the list.
        awarded = entry.get("awarded_tiers") or {}
        awarded[CALL_KEY] = tiers_after
        entry["awarded_tiers"] = awarded
        points[CHANNEL] = entry
        changed.append(f"awarded_tiers {before_tiers} -> {tiers_after} (no points change)")

    # ---- write (only files that changed) ----
    save(d, "tracked_calls.json", tracked)
    if fake_present:
        save(d, "sent_milestones.json", sent)
    if CALL_KEY in posts:
        save(d, "milestone_posts.json", posts)
    if pts_delta > 0 or (before_tiers and gone):
        save(d, "channel_points.json", points)

    print("[done] $MAX fake record cleaned:")
    for line in changed:
        print(f"  - {line}")
    print(f"  entry_mc={call.get('entry_mc')} (untouched), entry_price={call.get('entry_price')} (untouched)")
    print(f"  verify with /checkpoints — @Pumpwatch1 total is now {entry.get('points', before_pts)} (was {before_pts})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
