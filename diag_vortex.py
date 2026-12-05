#!/usr/bin/env python3
"""Vortex_calls champion diagnostic (VPS-only, read-only).
Run:  cd /opt/bot && python3 diag_vortex.py
Reads the bot's data files and prints why @Vortex_calls does or does
not qualify as a champion (100+ points AND a real 2x+ call).
Writes nothing. Never touches the bot.
"""
import json
import os

DATA = "data"
CH = "vortex_calls"


def load(name):
    p = os.path.join(DATA, name)
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[warn] could not read {p}: {e}")
        return None


def main():
    print("=== @Vortex_calls champion diagnostic ===")
    print()

    # 1. Points
    pts = load("channel_points.json") or {}
    entry = pts.get(CH, {})
    points = entry.get("points", 0)
    print(f"1. Points: {points}  (needs >= 100)")
    print(f"   awarded_tiers: {entry.get('awarded_tiers', {})}")
    print(f"   total channels in channel_points.json: {len(pts)}")
    print()

    # 2. Tracked calls + peak X
    tracked = load("tracked_calls.json") or {}
    calls = []
    if isinstance(tracked, dict):
        for key, c in tracked.items():
            if not isinstance(c, dict):
                continue
            ch = str(c.get("channel", "") or "").lstrip("@").lower()
            if ch == CH:
                calls.append((key, c))
    print(f"2. Tracked calls for @{CH}: {len(calls)}")
    best = 0.0
    for key, c in calls:
        # Peak X: prefer the stored peak ratio / highest milestone.
        peak = None
        for k in ("peak_ratio", "peak_x", "max_x", "highest_x"):
            v = c.get(k)
            if isinstance(v, (int, float)) and v:
                peak = float(v)
                break
        if peak is None:
            # Fall back to current/entry MC ratio if present.
            try:
                em = float(c.get("entry_mc") or 0)
                cm = float(c.get("current_mc") or c.get("peak_mc") or 0)
                if em > 0 and cm > 0:
                    peak = cm / em
            except Exception:
                peak = None
        sym = c.get("symbol") or c.get("token") or "?"
        if peak is not None and peak > best:
            best = peak
        print(f"   - {sym}  key={key[:40]}  peak_x={peak}")
    print(f"   BEST peak X: {best}  (needs >= 2.0 to qualify as champion)")
    print()

    # 3. Champion reset snapshot / exclusions (can hide old 2x calls)
    cfg = load("bot_config.json") or {}
    snap = cfg.get("champion_milestone_snapshot", {}) or {}
    excl = cfg.get("champion_excluded_call_keys", []) or []
    print(f"3. champion_milestone_snapshot entries: {len(snap)}")
    print(f"   champion_excluded_call_keys entries: {len(excl)}")
    if calls:
        snap_hit = 0
        excl_hit = 0
        for key, c in calls:
            if key in snap:
                snap_hit += 1
            if key in excl:
                excl_hit += 1
        print(f"   Vortex calls inside snapshot (excluded): {snap_hit}")
        print(f"   Vortex calls in excluded list: {excl_hit}")
    print()

    # 4. Rank-up state file
    ranks = load("champion_ranks.json")
    print(f"4. champion_ranks.json: {ranks}")
    if isinstance(ranks, dict):
        print(f"   Vortex_calls stored rank: {ranks.get(CH, 'NOT IN STATE')}")
    print()

    # 5. Verdict
    print("=== VERDICT ===")
    if points < 100:
        print("NOT a champion: points < 100. Give more points via /givepoints.")
    elif best < 2.0:
        print("NOT a champion: no tracked call reached 2x (best peak "
              f"X = {best}). Points alone are not enough — the channel "
              "needs a real 2x+ tracked call. If its 2x calls were lost "
              "or are inside the reset snapshot, they must be restored "
              "via Call Fix / Late Track or a points rebuild.")
    else:
        print("SHOULD BE a champion (points >= 100 AND best peak X >= 2).")
        print("If it still does not show in Champions post 134 or get a")
        print("rank-up post, send this full output to Muse — the job or")
        print("the snapshot/exclusion is blocking it.")


if __name__ == "__main__":
    main()
