#!/usr/bin/env python3
"""Read-only diagnostic for the missing $DCTY BigBangCall X alerts (Nov 19 2026).

The $DCTY call (BigBangCall post 9414, entry ~6.2K) got its 2x + 3x
alerts (both 21:10 UTC Nov 18) but NO 4x/5x/6x alerts even though the
token reached 6.2x (38.5K). This script finds the call in the live
record and shows why the higher milestones never fired.

READ-ONLY: never writes. Safe to run while the bot is running.

Run once from /opt/bot:
    python3 diag_dcty_nov19.py
"""
import json, os

DATA = "/opt/bot/data"
TC = os.path.join(DATA, "tracked_calls.json")
SM = os.path.join(DATA, "sent_milestones.json")
MP = os.path.join(DATA, "milestone_posts.json")

def load(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("FAIL: cannot read %s: %s" % (path, e))
        return None

def main():
    tc = load(TC)
    if tc is None:
        return
    sm = load(SM) or {}
    mp = load(MP) or {}

    # tracked_calls.json is a dict keyed by call_key, or a list.
    calls = tc if isinstance(tc, dict) else {c.get("key", "?"): c for c in tc}
    print("total tracked calls: %d" % len(calls))

    # Find the $DCTY BigBangCall call: channel bigbangcall + msg_id 9414,
    # or entry_mc near 6200.
    found = []
    for key, c in calls.items():
        if not isinstance(c, dict):
            continue
        ch = str(c.get("channel", "")).lower().lstrip("@")
        msg = c.get("msg_id")
        entry = c.get("entry_mc") or c.get("entry") or 0
        sym = str(c.get("symbol", "")).upper()
        if ch == "bigbangcall" and (msg == 9414 or (6200 <= entry <= 6500 and "DCTY" in sym)):
            found.append((key, c))
    if not found:
        # Fallback: any bigbangcall call with DCTY in the symbol.
        for key, c in calls.items():
            if not isinstance(c, dict):
                continue
            ch = str(c.get("channel", "")).lower().lstrip("@")
            sym = str(c.get("symbol", "")).upper()
            if ch == "bigbangcall" and "DCTY" in sym:
                found.append((key, c))
    print("matching BigBangCall $DCTY calls: %d" % len(found))
    if not found:
        print("No match. The call may be under a different channel name or entry MC.")
        print("Send the token CA and I will look it up directly.")
        return

    for key, c in found:
        print("=" * 60)
        print("call_key: %s" % key)
        print("symbol: %s | channel: %s | msg_id: %s" % (
            c.get("symbol"), c.get("channel"), c.get("msg_id")))
        print("entry_mc: %s | peak_mc: %s | best_x: %s | last_ratio: %s" % (
            c.get("entry_mc"), c.get("peak_mc"), c.get("best_x"), c.get("last_ratio")))
        print("ca: %s" % c.get("ca", c.get("address", "?")))
        sent = sm.get(key, [])
        try:
            sent_sorted = sorted(int(x) for x in sent)
        except Exception:
            sent_sorted = list(sent)
        print("sent_milestones: %s" % sent_sorted)
        posts = mp.get(key, {})
        print("milestone_posts: %s" % posts)
        # Flags that stop monitoring/alerts.
        for flag in ("frozen", "rugged", "excluded", "removed", "dead", "paused",
                     "is_rugged", "is_frozen", "skip", "hidden"):
            if c.get(flag) is not None:
                print("flag %s: %s" % (flag, c.get(flag)))
        # The 4/5/6 milestones: sent or not?
        for ms in (2, 3, 4, 5, 6, 7):
            in_sent = ms in sent_sorted or str(ms) in [str(x) for x in sent]
            has_post = str(ms) in posts or ms in posts
            print("  %dx: sent=%s posted=%s" % (ms, in_sent, has_post))

if __name__ == "__main__":
    main()
