#!/usr/bin/env python3
"""Fix the $MAX false-X bug (Nov 11 2026).

$MAX (CA 4RK13gb4Kpxrk5jgAd8kUw3FRCJmbw7sH1765Gokpump, @Pumpwatch1):
real peak ~$214K MC (~1.6x from 134K), never hit 2x, now ~$2.3K.
The bot fired fake 2x-25x alerts in a backfill cascade after a restart
and awarded fake points/champion status. Root causes fixed here:

  (1) dropped_call.py: entry_price rescale `_entry_price * (_entry_mc /
      _live_mc)` ran with a stale/low live MC (44.7K vs post 134K -> 3x),
      inflating entry_price 3x ($0.0004176 vs correct $0.0001389) and every
      price-based ratio after it. Now guarded to factor [0.5, 2.0].
  (2) x_alert.py fetch_entry_and_peak_sync: peak came from candle HIGH, so
      one bad wick / transient bad candle made a fake peak ($0.0166 -> 39x).
      Peak now comes from candle CLOSE — a wick must be confirmed.
  (3) x_alert.py ath_backfill_job + pending_media_job: alerts showed
      entry_mc x milestone (a computed number, exact multiples that look
      plausible even when wrong). Alerts now show the REAL peak MC.
  (4) x_alert.py backfill plausibility guard tightened from
      max(live*25, 50) to max(live*5, 10): a 25-39x candle claim against
      a ~1x live ratio is now rejected.

VPS-ONLY script, never GitHub. Idempotent ([skip] per file on 2nd run).
Fail-safe: per file, ALL anchors validated BEFORE that file is written;
a mismatch leaves that file untouched and reports [FAIL].
Backups: <file>.bak_maxbf. Run from /opt/bot, then `systemctl restart bot`.
"""
import os
import sys

MARKER = "MAX_BACKFILL_FIX_NOV11"

# --- dropped_call.py edits ---
DC_EDITS = [
    ("entry_price rescale guard [0.5, 2.0]",
     "                        _entry_price = dex.get(\"price\", 0)\n"
     "                        if _src in (\"post\", \"post_unconfirmed\") and _live_mc > 0 and _entry_price and _entry_mc > 0:\n"
     "                            _entry_price = _entry_price * (_entry_mc / _live_mc)\n",
     "                        _entry_price = dex.get(\"price\", 0)\n"
     "                        if _src in (\"post\", \"post_unconfirmed\") and _live_mc > 0 and _entry_price and _entry_mc > 0:\n"
     "                            # MAX_BACKFILL_FIX_NOV11: only rescale the live\n"
     "                            # price when the factor is sane [0.5, 2.0]. A\n"
     "                            # stale/low live MC (e.g. $MAX: live 44.7K vs\n"
     "                            # post 134K -> 3x) used to inflate entry_price\n"
     "                            # 3x, and every price-based ratio after it.\n"
     "                            # Out of band -> keep the live price as-is.\n"
     "                            _rs = _entry_mc / _live_mc\n"
     "                            if 0.5 <= _rs <= 2.0:\n"
     "                                _entry_price = _entry_price * _rs\n"
     "                            else:\n"
     "                                logger.warning(\n"
     "                                    f\"\\u26a0\\ufe0f entry_price rescale skipped @{channel}: \"\n"
     "                                    f\"factor {_rs:.2f} outside [0.5, 2.0] \"\n"
     "                                    f\"(entry {fmt_mc(_entry_mc)} vs live {fmt_mc(_live_mc)}) \"\n"
     "                                    f\"\\u2014 live price kept\")\n"),
]

# --- x_alert.py edits ---
XA_EDITS = [
    ("backfill peak from CLOSE not HIGH",
     "def fetch_entry_and_peak_sync(ca, chain, since_dt):\n"
     "    \"\"\"(entry_price_at_call_time, highest_price_since) from real candles.\n"
     "\n"
     "    entry_price = OPEN of the candle that contains the call timestamp.\n"
     "    Both are 0.0 when unknown.\"\"\"",
     "def fetch_entry_and_peak_sync(ca, chain, since_dt):\n"
     "    \"\"\"(entry_price_at_call_time, highest CLOSE price since) from real candles.\n"
     "\n"
     "    entry_price = OPEN of the candle that contains the call timestamp.\n"
     "    Both are 0.0 when unknown. MAX_BACKFILL_FIX_NOV11: peak is the max\n"
     "    CLOSE, not HIGH — a single wick / transient bad candle must not\n"
     "    create milestones; the close has to confirm the level.\"\"\""),
    ("backfill peak loop uses close",
     "    for c in lst:\n"
     "        try:\n"
     "            ts, op, hi = int(c[0]), float(c[1]), float(c[2])\n"
     "        except (TypeError, ValueError, IndexError):\n"
     "            continue\n"
     "        # candle containing / closest to the call moment → entry reference\n"
     "        if ts <= since_ts < ts + span:\n"
     "            entry_price = op\n"
     "            best_delta = 0\n"
     "        elif best_delta != 0:\n"
     "            delta = abs(ts - since_ts)\n"
     "            if op > 0 and (best_delta is None or delta < best_delta):\n"
     "                best_delta, entry_price = delta, op\n"
     "        if ts + span < since_ts:      # candle fully before the call\n"
     "            continue\n"
     "        if hi > peak:\n"
     "            peak = hi\n"
     "    return (entry_price, peak)",
     "    for c in lst:\n"
     "        try:\n"
     "            ts, op, hi, cl = int(c[0]), float(c[1]), float(c[2]), float(c[4])\n"
     "        except (TypeError, ValueError, IndexError):\n"
     "            continue\n"
     "        # candle containing / closest to the call moment → entry reference\n"
     "        if ts <= since_ts < ts + span:\n"
     "            entry_price = op\n"
     "            best_delta = 0\n"
     "        elif best_delta != 0:\n"
     "            delta = abs(ts - since_ts)\n"
     "            if op > 0 and (best_delta is None or delta < best_delta):\n"
     "                best_delta, entry_price = delta, op\n"
     "        if ts + span < since_ts:      # candle fully before the call\n"
     "            continue\n"
     "        # MAX_BACKFILL_FIX_NOV11: peak from CLOSE, not HIGH.\n"
     "        if cl > peak:\n"
     "            peak = cl\n"
     "    return (entry_price, peak)"),
    ("backfill plausibility guard tightened",
     "            # Historical candles are advisory only. A wrong/migrated pool must\n"
     "            # never jump far beyond the ratio already confirmed by live data.\n"
     "            live_ref = max(float(call.get(\"last_ratio\", 0) or 0), 1.0)\n"
     "            if ratio > max(live_ref * 25, 50):\n"
     "                logger.warning(f\"Rejected implausible candle ATH {ratio:.2f}x for {call_key}\")\n"
     "                continue",
     "            # Historical candles are advisory only. A wrong/migrated pool must\n"
     "            # never jump far beyond the ratio already confirmed by live data.\n"
     "            # MAX_BACKFILL_FIX_NOV11: tightened from max(live*25, 50) to\n"
     "            # max(live*5, 10). A 25-39x candle claim against a ~1x live\n"
     "            # ratio ($MAX) used to sail through; now it is rejected.\n"
     "            live_ref = max(float(call.get(\"last_ratio\", 0) or 0), 1.0)\n"
     "            if ratio > max(live_ref * 5, 10):\n"
     "                logger.warning(f\"Rejected implausible candle ATH {ratio:.2f}x for {call_key} (live_ref {live_ref:.2f}x)\")\n"
     "                continue"),
    ("backfill alert shows real peak MC",
     "                    fresh = (datetime.utcnow() - since) < timedelta(days=3)\n"
     "                    if fresh:\n"
     "                        ms_fmt_top = fmt_mc(entry_mc * new_ms[-1]) if entry_mc > 0 else \"N/A\"\n"
     "                        any_posted = False\n"
     "                        for top_ms in new_ms:\n"
     "                            ms_fmt = fmt_mc(entry_mc * top_ms) if entry_mc > 0 else ms_fmt_top",
     "                    fresh = (datetime.utcnow() - since) < timedelta(days=3)\n"
     "                    if fresh:\n"
     "                        # MAX_BACKFILL_FIX_NOV11: show the REAL peak MC\n"
     "                        # (entry_mc x CLOSE-based ratio), not entry x\n"
     "                        # milestone — the old value was a computed number\n"
     "                        # that looked plausible even when the ratio was\n"
     "                        # wrong ($MAX showed exact 2x/5x/10x multiples).\n"
     "                        ms_fmt_top = fmt_mc(peak_mc) if peak_mc > 0 else \"N/A\"\n"
     "                        any_posted = False\n"
     "                        for top_ms in new_ms:\n"
     "                            ms_fmt = ms_fmt_top"),
    ("pending_media alert shows real peak MC",
     "            top = max(ready)\n"
     "            entry_mc = call.get(\"entry_mc\", 0) or 0\n"
     "            cur_fmt  = fmt_mc(entry_mc * top) if entry_mc > 0 else f\"{top}X\"",
     "            top = max(ready)\n"
     "            entry_mc = call.get(\"entry_mc\", 0) or 0\n"
     "            # MAX_BACKFILL_FIX_NOV11: show the REAL stored peak MC, not\n"
     "            # entry x milestone (a computed number that looks plausible\n"
     "            # even when wrong). Fall back to the threshold only when no\n"
     "            # peak was ever recorded.\n"
     "            _pk_mc = float(call.get(\"peak_mc\", 0) or 0)\n"
     "            cur_fmt = fmt_mc(_pk_mc) if _pk_mc > 0 else (fmt_mc(entry_mc * top) if entry_mc > 0 else f\"{top}X\")"),
]


def patch_file(fname, edits):
    if not os.path.exists(fname):
        print(f"[FAIL] {fname} not found in {os.getcwd()} — run from /opt/bot")
        return False
    src = open(fname, encoding="utf-8").read()
    if MARKER in src:
        print(f"[skip] {fname}: already patched ({MARKER})")
        return True
    missing = [name for name, old, _new in edits if old not in src]
    if missing:
        print(f"[FAIL] {fname}: anchor(s) not found, nothing changed: {', '.join(missing)}")
        return False
    os.system(f"cp {fname} {fname}.bak_maxbf")
    print(f"[ok] backup: {fname}.bak_maxbf")
    new = src
    for name, old, new_text in edits:
        new = new.replace(old, new_text, 1)
        print(f"[ok] {fname}: {name}")
    new = new + f"\n# {MARKER}\n"
    open(fname, "w", encoding="utf-8").write(new)
    return True


def main():
    ok1 = patch_file("x_alert.py", XA_EDITS)
    ok2 = patch_file("dropped_call.py", DC_EDITS)
    if ok1 and ok2:
        print("[done] MAX_BACKFILL_FIX_NOV11 applied — restart bot to activate")
        return 0
    print("[FAIL] some files were not patched; check the [FAIL] lines above")
    return 1


if __name__ == "__main__":
    sys.exit(main())
