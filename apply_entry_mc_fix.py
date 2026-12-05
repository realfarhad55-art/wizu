#!/usr/bin/env python3
"""Fix the WRONG-ENTRY-MC problem (too-LOW entries never corrected).

ROOT CAUSE (2026-11-10, $RNJ / post 113502):
  The bot locked entry 124K for a call whose real MC was 700K+. The dropped-call
  alert itself showed 17.4K. The first live DexScreener/Birdeye read was a
  mid-index / post-dump low, the 48s background correction only revised up to
  what live reads showed in that window (124K), and then the entry was frozen.
  The candle data that PROVES the real call-time MC was already being fetched
  (fetch_entry_and_peak_sync returns the candle-open at call time) — but the
  "late-entry correction" in ath_backfill_job only corrects DOWNWARD (stored
  entry too HIGH, "already pumped" case). A stored entry that is too LOW
  (the $RNJ case) was never corrected, so every later X was inflated.
  The only other upward mechanism, the early-rebase guard, is RH-chain-only
  by default (EARLY_REBASE_CHAINS={"RH"}), so SOL calls like $RNJ had no
  protection at all.

FIX: add the mirror-image UPWARD branch to the late-entry correction in
ath_backfill_job (x_alert.py). Same safety guards as the downward branch:
  * never when the caller stated an MC (entry_src == "post") or a hint exists
  * never if already corrected (entry_src == "candle")
  * only when the candle-open at call time is far ABOVE the stored entry
    (candle > entry * 1.4)
  * capped at 10x up — inflating an entry can never create fake X (it only
    shrinks X), so the cap is generous; it just guards against a wrong-pool
    candle.
  * window 60 min (not 15): the backfill runs 25 calls per 15s, so a full
    cycle over ~1780 calls takes ~18 min — a 15-min window would miss most
    calls. Upward corrections are fraud-safe, so the wider window is fine.
  Plus: recompute peak_ratio from the stored peak_mc / new entry (floored at
  1.0) and clamp last_ratio down, because _update_peak() only ever RAISES the
  peak — an inflated peak from the wrong-low entry would otherwise persist
  forever in the record.

SCOPE: this corrects the ENTRY going forward (future X use the fixed entry).
Already-sent fake milestones from a corrected entry are NOT auto-purged by
this patch (the owner can use Call Fix for those); the early-rebase guard
still handles purging for RH.

VPS-ONLY script. GitHub pe upload NA karo. Run from /opt/bot:
    python3 apply_entry_mc_fix.py
Idempotent: 2nd run prints [skip]. Fail-safe: anchor mismatch -> exit 1,
nothing written.
"""
import os
import sys

TARGET = "x_alert.py"
BACKUP = "x_alert.py.bak_entrymc"
MARKER = "UPWARD (2026-11-10, $RNJ"

# Anchor: the end of the existing DOWNWARD late-entry correction block.
# Must match the VPS file exactly (this text is old, untouched by recent patches).
ANCHOR = """                entry_price = candle_entry
                call["entry_price"] = entry_price
                call["entry_src"]   = "candle"
                changed = True
                logger.info(f"🛠 entry corrected from candles: {call.get('symbol','?')} "
                            f"@{call.get('channel','?')} → {call.get('entry_fmt','?')}")

            if peak_price <= 0 or entry_price <= 0:"""

INSERT = """                entry_price = candle_entry
                call["entry_price"] = entry_price
                call["entry_src"]   = "candle"
                changed = True
                logger.info(f"🛠 entry corrected from candles: {call.get('symbol','?')} "
                            f"@{call.get('channel','?')} → {call.get('entry_fmt','?')}")

            # ── Late-entry correction UPWARD (2026-11-10, $RNJ 124K-vs-700K) ──
            # Mirror of the downward branch above. When the stored entry is far
            # BELOW the candle-open at call time, the live reads at detection
            # were mid-index / post-dump lows and the entry is wrong-low (every
            # later X is inflated). Same guards as downward: never when the
            # caller stated an MC (entry_src == "post" or a hint exists), never
            # if already corrected, candle must be far above the stored entry.
            # Cap 10x up: inflating an entry can never create fake X (it only
            # shrinks X). Window 60 min: the backfill cycle is ~18 min, so a
            # 15-min window would miss most calls; upward is fraud-safe.
            # Also recompute peak_ratio from stored peak_mc / new entry (floor
            # 1.0): _update_peak() only ever raises the peak, so an inflated
            # peak from the wrong-low entry would otherwise persist forever.
            elif (candle_entry > 0 and entry_price > 0
                    and call.get("entry_src") not in ("post", "candle")
                    and _hint_mc <= 0
                    and (datetime.utcnow() - since) < timedelta(minutes=60)
                    and candle_entry > entry_price * 1.4
                    and candle_entry <= entry_price * 10):
                _scale_up = candle_entry / entry_price
                _old_fmt = call.get("entry_fmt", "?")
                if entry_mc > 0:
                    entry_mc = entry_mc * _scale_up
                    call["entry_mc"]  = entry_mc
                    call["entry_fmt"] = fmt_mc(entry_mc)
                entry_price = candle_entry
                call["entry_price"] = entry_price
                call["entry_src"]   = "candle"
                try:
                    _pk_mc = float(call.get("peak_mc", 0) or 0)
                except (TypeError, ValueError):
                    _pk_mc = 0.0
                if _pk_mc > 0 and entry_mc > 0:
                    _new_peak = round(max(1.0, _pk_mc / entry_mc), 4)
                    call["peak_ratio"] = _new_peak
                    try:
                        if float(call.get("last_ratio", 0) or 0) > _new_peak:
                            call["last_ratio"] = _new_peak
                    except (TypeError, ValueError):
                        pass
                    try:
                        if float(call.get("_last_confirmed_ratio", 0) or 0) > _new_peak:
                            call["_last_confirmed_ratio"] = _new_peak
                    except (TypeError, ValueError):
                        pass
                changed = True
                logger.info(f"🛠 entry corrected UP from candles: {call.get('symbol','?')} "
                            f"@{call.get('channel','?')} {_old_fmt} → {call.get('entry_fmt','?')} "
                            f"(stored entry was too low vs call-time candle)")

            if peak_price <= 0 or entry_price <= 0:"""


def main():
    if not os.path.isfile(TARGET):
        print(f"[FAIL] {TARGET} nahi mila (run from /opt/bot)")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        src = f.read()
    if MARKER in src:
        print("[skip] entry-MC upward correction already applied")
        return 0
    if ANCHOR not in src:
        print("[FAIL] anchor nahi mila — VPS x_alert.py ka late-entry correction "
              "block expected jaisa nahi. Kuch write nahi kiya.")
        return 1
    # The anchor appears once (the downward block). Guard against duplicates.
    if src.count(ANCHOR) != 1:
        print(f"[FAIL] anchor {src.count(ANCHOR)} baar mila (expected 1). Kuch write nahi kiya.")
        return 1
    new_src = src.replace(ANCHOR, INSERT, 1)
    with open(BACKUP, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[ok] backup: {BACKUP}")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(new_src)
    print("[ok] x_alert.py: late-entry correction UPWARD branch added "
          "(ath_backfill_job, $RNJ fix)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
