#!/usr/bin/env python3
"""Apply the late-detection entry fix to dropped_call.py (Nov 12 2026, one-time).

$Max (SOL, @Pumpwatch1): real call MC was ~5K (KOLscope 4.8K, KOLscreener
$4.95K, "called first, before anyone else"). WizardScan locked entry_mc=144K
because it detected the call ~3 min late (token pumped $5K -> $144K in
~3-4 min), showing ~28x instead of the real ~800x. This is LATE DETECTION,
not a stale read: the live-entry guard (apply_live_entry_guard.py) cannot
fix it, because the live MC at detection time really is 144K - only the
MC at the caller's POST time is 5K.

The bot already trusts a post-text MC hint for stale posts (the
_age > ENTRY_MC_FRESH_SECONDS branch above). This patch covers the NO-HINT
case: when the post is older than LATE_ENTRY_HIST_SECONDS (default 60s)
and the entry came from live data, re-price the entry from the
GeckoTerminal 1m candle at the post time via fetch_entry_and_peak_sync
(the OHLCV helper ath_backfill_job already uses). That helper returns
the OPEN of the containing/closest candle - the codebase's entry-price
convention, and the pool's FIRST price for a call made before the pool
existed (where a CLOSE would be the already-pumped end-of-minute price).
Conservative: any failure falls back to the live entry; a historical MC
is used ONLY when it is real, positive, and BELOW the live entry (a token
only pumps after the post, so a higher historical MC is impossible and is
ignored). Entry src becomes "post" so the pre-post confirm and the 48s
background task (which only revise UP to the current pumped price) do not
undo the correction. The 'post' (hint) path is untouched.

LIMIT: for a call made BEFORE the token migrated off the pump.fun bonding
curve, GeckoTerminal has no bonding-curve OHLCV, so the lookup returns
the pool's FIRST price (the migration price, e.g. ~33K for $Max) - much
closer than the pumped live MC, but not the true ~5K call price.

VPS-ONLY script, never GitHub. Run from /opt/bot (dropped_call.py in ./).
Creates dropped_call.py.bak_lateentry BEFORE writing (existing backup is
kept, never overwritten). Idempotent: a 2nd run prints [skip] and exits 0
without writing. Fail-safe: if no anchor is found exactly once, exits 1
and writes nothing. Marker: # LATE_ENTRY_FIX_NOV12.
"""
import os
import shutil
import sys

MARKER = "LATE_ENTRY_FIX_NOV12"
TARGET = "dropped_call.py"
BACKUP_SUFFIX = ".bak_lateentry"

# Primary anchor: the entry-lock update block. Identical in the local copy
# and the VPS copy (the $MAX rescale guard changed only the rescale lines
# ABOVE this block, never this block itself).
ANCHOR = '''                        _c_upd.update({
                            "entry_mc":    _entry_mc,
                            "entry_price": _entry_price,'''

# Fallback anchor: shorter, in case the third line differs on the VPS.
ANCHOR_FALLBACK = '''                        _c_upd.update({
                            "entry_mc":    _entry_mc,'''

INSERT_CODE = '''                        # LATE_ENTRY_FIX_NOV12: a call detected minutes after the
                        # post (and with NO usable MC hint in the post text) locks
                        # the ALREADY-PUMPED live MC as its entry - e.g. $Max was
                        # really called at ~5K, but the bot detected it ~3 min
                        # late and locked 144K, showing ~28x instead of ~800x.
                        # The hint path above already trusts a hint for stale
                        # posts; this covers the no-hint case. When the post is
                        # older than LATE_ENTRY_HIST_SECONDS, re-price the entry
                        # from the GeckoTerminal 1m candle at the post time
                        # (fetch_entry_and_peak_sync returns the OPEN of the
                        # containing/closest candle - the codebase's entry-price
                        # convention, and the pool's FIRST price for a call made
                        # before the pool existed, where a CLOSE would be the
                        # already-pumped end-of-minute price). Conservative:
                        # any failure falls back to the live entry; a historical
                        # MC is used ONLY when it is real, positive, and BELOW
                        # the live entry (a token only pumps after the post, so
                        # a higher historical MC is impossible and is ignored).
                        # Entry src becomes "post" so the pre-post confirm and
                        # the 48s background task (which only revise UP to the
                        # current pumped price) do not undo the correction.
                        try:
                            _le_hist_seconds = float(os.environ.get("LATE_ENTRY_HIST_SECONDS", "60") or 60)
                            _le_post_dt = None
                            try:
                                _le_post_dt = datetime.fromisoformat(str(post_date).replace("Z", "+00:00"))
                                if _le_post_dt.tzinfo is not None:
                                    _le_post_dt = _le_post_dt.replace(tzinfo=None)
                            except Exception:
                                _le_post_dt = None
                            if (_src in ("live", "live_fdv", "post_unconfirmed")
                                    and _age > _le_hist_seconds and _entry_mc > 0
                                    and _le_post_dt is not None):
                                _le_fn = globals().get("fetch_entry_and_peak_sync")
                                _le_live_price = dex.get("price", 0) or 0
                                _le_hist_mc = 0.0
                                _le_hist_price = 0.0
                                if callable(_le_fn) and _le_live_price > 0 and _live_mc > 0:
                                    try:
                                        _le_hist_price, _le_peak = await asyncio.to_thread(
                                            _le_fn, ca, _eff_chain, _le_post_dt)
                                    except Exception as _le_e:
                                        logger.warning(f"late-entry hist lookup failed @{channel}: {_le_e}")
                                        _le_hist_price = 0.0
                                    if _le_hist_price and _le_hist_price > 0:
                                        _le_hist_mc = _le_hist_price * (_live_mc / _le_live_price)
                                if _le_hist_mc > 0 and _le_hist_mc < _entry_mc:
                                    logger.info(
                                        f"late-entry hist correction @{channel}: "
                                        f"post age {_age:.0f}s, entry {fmt_mc(_entry_mc)} -> {fmt_mc(_le_hist_mc)}")
                                    _entry_mc = _le_hist_mc
                                    _entry_price = _le_hist_price
                                    _src = "post"
                                    _entry_confirmed = True
                                elif _le_hist_mc > 0:
                                    logger.info(
                                        f"late-entry hist lookup ignored @{channel}: "
                                        f"hist {fmt_mc(_le_hist_mc)} >= live entry {fmt_mc(_entry_mc)}")
                                else:
                                    logger.warning(
                                        f"late-entry hist lookup empty @{channel}: age {_age:.0f}s, "
                                        f"keeping live entry {fmt_mc(_entry_mc)}")
                        except Exception as _le_e:
                            logger.warning(f"late-entry correction skipped @{channel}: {_le_e}")
'''


def find_target():
    for cand in (TARGET, os.path.join("/opt/bot", TARGET)):
        if os.path.exists(cand):
            return cand
    return None


def main():
    path = find_target()
    if path is None:
        print("[FAIL] dropped_call.py not found (run from /opt/bot)")
        return 1
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    if MARKER in src:
        print("[skip] late-entry fix already applied - nothing to do")
        return 0
    anchor = None
    if src.count(ANCHOR) == 1:
        anchor = ANCHOR
    elif src.count(ANCHOR_FALLBACK) == 1:
        anchor = ANCHOR_FALLBACK
    if anchor is None:
        print(f"[FAIL] anchor not found exactly once "
              f"(primary={src.count(ANCHOR)}, fallback={src.count(ANCHOR_FALLBACK)}) - nothing changed")
        return 1
    bak = path + BACKUP_SUFFIX
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {bak}")
    new = src.replace(anchor, INSERT_CODE + anchor, 1)
    tmp = path + ".tmp_lateentry"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, path)
    print("[done] late-entry fix applied to dropped_call.py")
    print("       late no-hint entries re-priced from the post-time candle (<= live MC only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
