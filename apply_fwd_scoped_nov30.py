#!/usr/bin/env python3
"""FWD_SCOPED_NOV30 - Forward X + dip alerts ONLY to the bot owner's channels.

Replaces the rolled-back FWD_CHAN_NOV30 (too broad: it forwarded every X
alert to EVERY channel in prefs["channel"], including other people's
channels like Marvels_calls, so one KOL's alert landed in another
channel).

ROOT CAUSE: prefs["channel"] is a GLOBAL dict - any channel owner who
ever set a KOL Alert choice is in it. Forwarding to all of them ignores
who owns what.

FIX: destinations are scoped to ONLY the bot owner's own channels
(Real's 6). A channel gets a forward only if it is in this set AND its
Channel Alert choice allows the level (default all).
  - Normal X: in _forward_alert_recipients, after the auto-forward block.
  - Dip: in the dip forward block, after the owner forward, inside
    `if channel_post_id:` so it runs even when no KOL owner is set.

Owner channels (Real's 6, from the KOL Alert picker):
  bigbangcall, acid_call, minibangcall, daffodilcalls, wizardscan,
  wizardscantest

Usage: python3 apply_fwd_scoped_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker FWD_SCOPED_NOV30). Backup: x_alert.py.bak_FWD_SCOPED_NOV30
"""
import sys, os, shutil

MARKER = "FWD_SCOPED_NOV30"

# --- Normal X forward: anchor = patch-4 E3 block + `if owner_id:` ---------
OLD_X = '''        if channel_alert_x_allows(channel_key, x_val):
            try:
                await _auto_forward_to_own_channel(
                    bot, channel_key, wizard_post_id,
                    already_linked={
                        str(k).lstrip("@").lower() for k in linked.keys()
                    })
            except Exception as e:
                logger.warning(f"auto self-forward failed @{channel_key}: {e}")

        if owner_id:'''

NEW_X = '''        if channel_alert_x_allows(channel_key, x_val):
            try:
                await _auto_forward_to_own_channel(
                    bot, channel_key, wizard_post_id,
                    already_linked={
                        str(k).lstrip("@").lower() for k in linked.keys()
                    })
            except Exception as e:
                logger.warning(f"auto self-forward failed @{channel_key}: {e}")

        # FWD_SCOPED_NOV30: KOL Alert channels as destinations, scoped to
        # ONLY the bot owner's own channels. prefs["channel"] is global
        # (any owner's channel can be in it), so forwarding to all of it
        # put one KOL's alert into other people's channels. Owner set:
        # bigbangcall, acid_call, minibangcall, daffodilcalls, wizardscan,
        # wizardscantest. Gate by the channel's Channel Alert X choice.
        try:
            _fwd_owner_ch = {"bigbangcall", "acid_call", "minibangcall",
                             "daffodilcalls", "wizardscan", "wizardscantest"}
            _fwd_prefs = (_dm_alert_prefs_load() or {}).get("channel", {})
            _fwd_seen = {str(t).lstrip("@").lower() for (t, _l) in destinations}
            _fwd_seen.add(channel_key)
            for _fwd_ch in list(_fwd_prefs.keys()):
                _fwd_target = str(_fwd_ch).lstrip("@").lower()
                if _fwd_target not in _fwd_owner_ch or _fwd_target in _fwd_seen:
                    continue
                if not channel_alert_x_allows(_fwd_target, x_val):
                    continue
                destinations.append((f"@{_fwd_target}", f"({x_val}X channel alert)"))
                _fwd_seen.add(_fwd_target)
        except Exception as e:
            logger.warning(f"KOL Alert channel forward failed: {e}")

        if owner_id:'''

# --- Dip forward: anchor = outer else (no channel post id) ---------------
# The dip forward block is nested deep; the only indentation I can trust
# from the live grep is the outer else (12sp) + its warning (16sp).
# Insert the channel forward BEFORE that else, inside `if channel_post_id:`,
# so it runs whether or not a KOL owner is set.
OLD_DIP = '''            else:
                logger.warning(f"Dip forward skipped {x_val}x {call_key}: no channel post id")'''

NEW_DIP = '''            # FWD_SCOPED_NOV30: dip channel forward - owner channels
            # only (same scope as the X forward). Runs whether or not a
            # KOL owner is set. Gate by the channel's Channel Alert DIP
            # choice (default all).
            try:
                _dip_owner_ch = {"bigbangcall", "acid_call", "minibangcall",
                                 "daffodilcalls", "wizardscan", "wizardscantest"}
                _dip_chan_prefs = (_dm_alert_prefs_load() or {}).get("channel", {})
                for _dc in list(_dip_chan_prefs.keys()):
                    _dt = str(_dc).lstrip("@").lower()
                    if _dt not in _dip_owner_ch:
                        continue
                    if not channel_alert_dip_allows(_dt, x_val):
                        continue
                    try:
                        await bot.forward_message(chat_id=f"@{_dt}",
                                                  from_chat_id=TARGET_CHANNEL,
                                                  message_id=channel_post_id)
                    except Exception as _dfe:
                        logger.warning(f"Dip channel forward to @{_dt} failed {x_val}x {call_key}: {_dfe}")
            except Exception as e:
                logger.warning(f"Dip channel forward failed {x_val}x {call_key}: {e}")
            else:
                logger.warning(f"Dip forward skipped {x_val}x {call_key}: no channel post id")'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "x_alert.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    # Refuse if the bad broad patch is still present.
    if "FWD_CHAN_NOV30" in s and "KOL Alert channels added as forward destinations" in s:
        print("REFUSED: old broad FWD_CHAN_NOV30 still present - roll it back first.")
        return 1
    n = s.count(OLD_X)
    if n != 1:
        print("SOME FAILED (X anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    n = s.count(OLD_DIP)
    if n != 1:
        print("SOME FAILED (dip anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(OLD_X, NEW_X)
    s = s.replace(OLD_DIP, NEW_DIP)
    assert "FWD_SCOPED_NOV30" in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: X + dip forwards scoped to owner channels only" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
