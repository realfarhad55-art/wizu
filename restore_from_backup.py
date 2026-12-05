#!/usr/bin/env python3
"""Restore WizardScan record from bot_backup__179.json (Telegram backup, 2026-11-09 10:43 UTC).
Merges backup data with current live data so nothing post-backup is lost.
Run AFTER stopping the bot. Usage: python3 restore_from_backup.py
Expects bot_backup__179.json in the current directory (/opt/bot).
"""
import json, os, shutil, sys

DATA = "data"
BAK = "bot_backup__179.json"

def load(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None

def save(p, d):
    with open(p, "w") as f:
        json.dump(d, f, ensure_ascii=False)

def main():
    if not os.path.exists(BAK):
        print(f"ERROR: {BAK} not found in {os.getcwd()}. Upload it here first (SFTP to /opt/bot/).")
        sys.exit(1)
    b = load(BAK)
    if not isinstance(b, dict) or "tracked" not in b:
        print("ERROR: backup file does not look like a bot backup (no 'tracked' key).")
        sys.exit(1)
    print(f"backup timestamp: {b.get('_timestamp')}")
    print(f"backup tracked: {len(b.get('tracked') or {})}, milestones: {len(b.get('milestones') or {})}, "
          f"milestone_posts: {len(b.get('milestone_posts') or {})}, channel_points: {len(b.get('channel_points') or {})}")

    # Back up current files first
    for name in ("tracked_calls.json", "sent_milestones.json", "milestone_posts.json",
                 "channel_points.json", "milestone_times.json", "call_archive.json"):
        p = os.path.join(DATA, name)
        if os.path.exists(p):
            shutil.copy2(p, p + ".pre_bak179")
            print(f"backed up current {name} -> {name}.pre_bak179")

    # tracked: backup base, current wins on overlap (keeps post-backup calls)
    cur = load(os.path.join(DATA, "tracked_calls.json")) or {}
    merged = dict(b.get("tracked") or {})
    merged.update(cur if isinstance(cur, dict) else {})
    save(os.path.join(DATA, "tracked_calls.json"), merged)
    print(f"tracked_calls.json: {len(merged)} calls (backup {len(b.get('tracked') or {})} + current {len(cur)})")

    # milestones: union of X values per call
    cur_ms = load(os.path.join(DATA, "sent_milestones.json")) or {}
    ms = {}
    for k, v in (b.get("milestones") or {}).items():
        ms[k] = sorted(set(v if isinstance(v, list) else []))
    for k, v in (cur_ms if isinstance(cur_ms, dict) else {}).items():
        s = set(ms.get(k, [])) | set(v if isinstance(v, list) else [])
        ms[k] = sorted(s)
    save(os.path.join(DATA, "sent_milestones.json"), ms)
    print(f"sent_milestones.json: {len(ms)} calls")

    # milestone_posts: backup base, current wins per x
    cur_mp = load(os.path.join(DATA, "milestone_posts.json")) or {}
    mp = {}
    for k, v in (b.get("milestones_posts") or b.get("milestone_posts") or {}).items():
        mp[k] = dict(v) if isinstance(v, dict) else {}
    for k, v in (cur_mp if isinstance(cur_mp, dict) else {}).items():
        d = mp.get(k, {})
        if isinstance(v, dict):
            d.update(v)
        mp[k] = d
    save(os.path.join(DATA, "milestone_posts.json"), mp)
    print(f"milestone_posts.json: {len(mp)} calls")

    # channel_points: backup version (internally consistent snapshot)
    cp = b.get("channel_points") or {}
    save(os.path.join(DATA, "channel_points.json"), cp)
    print(f"channel_points.json: {len(cp)} channels")

    # milestone_times: merge
    cur_mt = load(os.path.join(DATA, "milestone_times.json")) or {}
    mt = dict(b.get("milestone_times") or {})
    if isinstance(cur_mt, dict):
        for k, v in cur_mt.items():
            d = mt.get(k, {})
            if isinstance(v, dict):
                d.update(v)
            mt[k] = d
    save(os.path.join(DATA, "milestone_times.json"), mt)
    print(f"milestone_times.json: {len(mt)} calls")

    # call_archive: union (backup + current)
    cur_arc = load(os.path.join(DATA, "call_archive.json")) or {}
    arc = dict(b.get("call_archive") or {})
    if isinstance(cur_arc, dict):
        arc.update(cur_arc)
    save(os.path.join(DATA, "call_archive.json"), arc)
    print(f"call_archive.json: {len(arc)} calls")

    print("RESTORE DONE. Now run: systemctl start bot")

if __name__ == "__main__":
    main()
