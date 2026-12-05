#!/usr/bin/env python3
"""FWD_CHAN_NOV30 - KOL Alert channels were never added as forward destinations.

ROOT CAUSE (found Nov 30 from the DM_ALERT_SETTINGS4 patch + live code):
The KOL Alert (Channel Alerts) screen saves a channel's choice in
prefs["channel"][channel] = {"x": "all", "dip": "all"}. But
_forward_alert_recipients only forwards to:
  (a) linked channels (/linkme - REMOVED in patch 4, so nothing new links),
  (b) the KOL's own channel (auto-forward),
  (c) the KOL owner DM,
  (d) subscribed users.
It NEVER reads prefs["channel"] to build a destination list. The
channel_alert_x_allows() gate only filters channels that are ALREADY a
destination. So a channel with "All" set gets nothing, because it was
never added as a destination in the first place.

FIX: after the auto-forward block, add every KOL Alert channel as a
destination when its Channel Alert X choice allows this level (default
all). Dedupe against linked targets + the KOL's own channel. Channel
usernames are forwarded as "@channel" (same as linked targets).

Usage: python3 apply_fwd_chan_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker FWD_CHAN_NOV30). Backup: x_alert.py.bak_FWD_CHAN_NOV30
"""
import sys, os, shutil

MARKER = "FWD_CHAN_NOV30"

OLD = '''        if channel_alert_x_allows(channel_key, x_val):
            try:
                await _auto_forward_to_own_channel(
                    bot, channel_key, wizard_post_id,
                    already_linked={
                        str(k).lstrip("@").lower() for k in linked.keys()
                    })
            except Exception as e:
                logger.warning(f"auto self-forward failed @{channel_key}: {e}")

        if owner_id:'''

NEW = '''        if channel_alert_x_allows(channel_key, x_val):
            try:
                await _auto_forward_to_own_channel(
                    bot, channel_key, wizard_post_id,
                    already_linked={
                        str(k).lstrip("@").lower() for k in linked.keys()
                    })
            except Exception as e:
                logger.warning(f"auto self-forward failed @{channel_key}: {e}")

        # FWD_CHAN_NOV30: KOL Alert channels as destinations. The Channel
        # Alerts screen saves prefs["channel"][ch] = {"x": ..., "dip": ...}
        # but nothing ever added those channels as forward destinations.
        # Add each one whose Channel Alert X choice allows this level.
        try:
            _fwd_prefs = (_dm_alert_prefs_load() or {}).get("channel", {})
            _fwd_seen = {str(t).lstrip("@").lower() for (t, _l) in destinations}
            _fwd_seen.add(channel_key)
            for _fwd_ch in list(_fwd_prefs.keys()):
                _fwd_target = str(_fwd_ch).lstrip("@").lower()
                if not _fwd_target or _fwd_target in _fwd_seen:
                    continue
                if not channel_alert_x_allows(_fwd_target, x_val):
                    continue
                destinations.append((f"@{_fwd_target}", f"({x_val}X channel alert)"))
                _fwd_seen.add(_fwd_target)
        except Exception as e:
            logger.warning(f"KOL Alert channel forward failed: {e}")

        if owner_id:'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "x_alert.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    n = s.count(OLD)
    if n != 1:
        print("SOME FAILED: expected 1x anchor, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(OLD, NEW)
    assert "FWD_CHAN_NOV30" in s
    assert "channel_alert_x_allows" in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: KOL Alert channels added as forward destinations" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
