#!/usr/bin/env python3
"""Read-only diagnostic: why is @Vortex_calls on NEITHER the leaderboard
nor Champions, despite a 14x $DACT call with real X-alert posts?

Reads (never writes) /opt/bot/data/*.json and prints the exact facts the
leaderboard/champion scoring uses for vortex_calls. Run WITHOUT stopping
the bot. Usage: python3 diag_vortex_nov18.py
"""
import json, os, sys

DATA = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot/data"
CH = "vortex_calls"

def load(name):
    p = os.path.join(DATA, name)
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[missing/unreadable {name}: {e}]")
        return None

tracked = load("tracked_calls.json") or {}
milestones = load("sent_milestones.json") or {}
mposts = load("milestone_posts.json") or {}
points = load("channel_points.json") or {}
cfg = load("bot_config.json") or {}

print("=== POINTS ===")
print("vortex_calls points:", (points.get(CH) or {}).get("points", "NOT IN channel_points.json"))

print("\n=== TRACKED CALLS for vortex_calls ===")
found = 0
for key, call in tracked.items():
    if str(call.get("channel", "")).lower() != CH:
        continue
    found += 1
    sym = call.get("symbol") or call.get("token") or "?"
    print(f"- key={key} symbol={sym} entry_mc={call.get('entry_mc')} "
          f"best_x={call.get('best_x')} peak_mc={call.get('peak_mc')} "
          f"frozen={call.get('frozen')} tracked_since={call.get('tracked_since')}")
    ms = sorted(milestones.get(key, []) or [])
    print(f"    sent_milestones: {ms}")
    print(f"    milestone_posts: {mposts.get(key, {})}")
print(f"total vortex_calls tracked calls: {found}")

print("\n=== CONFIG (reset / hidden) ===")
print("leaderboard_reset_since:", cfg.get("leaderboard_reset_since"))
print("leaderboard_hidden:", cfg.get("leaderboard_hidden"))
print("leaderboard_hidden_keys has vortex_calls:", CH in (cfg.get("leaderboard_hidden_keys") or {}))
lb_snap = cfg.get("lb_milestone_snapshot") or {}
lb_excl = cfg.get("lb_excluded_call_keys") or []
print("lb_milestone_snapshot keys (count):", len(lb_snap))
print("lb_excluded_call_keys (count):", len(lb_excl))
# Show snapshot/exclusion entries for vortex_calls calls only
for key in list(tracked.keys()):
    if str(tracked[key].get("channel", "")).lower() != CH:
        continue
    if key in lb_snap:
        print(f"  SNAPSHOT: {key} -> snap_max={lb_snap[key]}")
    if key in lb_excl:
        print(f"  EXCLUDED (legacy): {key}")
ch_snap = cfg.get("champion_milestone_snapshot") or {}
print("champion_milestone_snapshot keys (count):", len(ch_snap))
for key in list(tracked.keys()):
    if str(tracked[key].get("channel", "")).lower() != CH:
        continue
    if key in ch_snap:
        print(f"  CHAMP SNAPSHOT: {key} -> snap_max={ch_snap[key]}")

print("\n=== EFFECTIVE BEST_X (leaderboard rule: milestones with a real post, above snapshot) ===")
best = 1
best_key = None
for key, call in tracked.items():
    if str(call.get("channel", "")).lower() != CH:
        continue
    if call.get("frozen"):
        print(f"  {key}: FROZEN, skipped")
        continue
    ms = list(milestones.get(key, []) or [])
    if key in lb_snap:
        ms = [m for m in ms if m > lb_snap[key]]
    posts = mposts.get(key, {}) or {}
    ms = [m for m in ms if str(m) in posts]
    if ms:
        mx = max(ms)
        print(f"  {key}: effective best milestone = {mx} (post {posts.get(str(mx))})")
        if mx > best:
            best, best_key = mx, key
print(f"VORTEX effective best_x = {best} (call {best_key}) -> leaderboard needs >=2, champion needs >=2 + 100 pts")
print("DONE")
