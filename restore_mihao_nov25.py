#!/usr/bin/env python3
"""
restore_mihao_nov25.py - One-time restore for the $MIHAO 9513 record
(and $ETHCAT 9511 if it is corrupted too).

VPS-ONLY. Never upload to GitHub. Run on /opt/bot.

WHAT HAPPENED:
The DOUBLETRACK_NOV25 patch (deployed Nov 25 ~12:56 PKT, rolled back
~13:05 PKT) routed the forwarded-X-alert duplicate record 9558
(entry $535.8K) into the original 9513 record's entry-update branch.
The branch overwrote the 9513 entry 11K -> 535.8K. The record display
then showed 535.8K x 60 = 32.15M. The stored peak_mc was NOT rewritten
to 32.15M (nothing on the main bot writes peak_mc while MONBOT_MODE=1);
32.15M is the display recompute in get_call_history (entry x current
ratio). That is why the guard below keys on the stored entry (535800)
and the stored peak ratio (60), and only REPORTS the stored peak_mc
instead of requiring it to be 32150000.

RESTORE TARGETS (user's real values):
- $MIHAO post 9513: entry_mc 11000, peak_mc 770000, peak_ratio 70.0.
  sent_milestones are NOT touched (60 is the highest milestone actually
  sent, and it stays correct). peak_ratio 70 makes the display show
  70.0x and "11.0K to 770.0K".
- $ETHCAT post 9511: checked in the dry run. If its entry is already
  corrupted (not 4400), it is restored to entry 4400, peak 2190000,
  peak_ratio 497.7273. If it is still correct, it is left alone.

SAFETY:
- Default run is a DRY RUN (read-only, bot may be running). It prints
  current vs target values and what it would do.
- --confirm actually writes. It refuses unless bot.service is stopped
  (and dropbot.service too, if the dropbot file needs a fix).
- Before any write it backs up every file it will change to
  *.bak_restore_mihao_nov25 (refuses if a backup already exists).
- Writes are atomic (temp file + rename), then it reloads each changed
  file from disk and verifies the restored values.
- The $MIHAO guard refuses unless the record matches the expected
  corrupted state: channel bigbangcall, symbol MIHAO, msg_id 9513,
  entry_mc within 2% of 535800, peak_ratio within 1.0 of 60 (or highest
  sent milestone 60 if peak_ratio is missing).

Usage:
  Dry run:   cd /opt/bot && python3 restore_mihao_nov25.py
  Restore:   systemctl stop bot.service && systemctl stop dropbot.service && cd /opt/bot && python3 restore_mihao_nov25.py --confirm && systemctl start bot.service && systemctl start dropbot.service
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

MIHAO = {"channel": "bigbangcall", "symbol": "MIHAO", "msg_id": "9513",
         "entry_mc": 11000.0, "peak_mc": 770000.0, "peak_ratio": 70.0,
         "bad_entry": 535800.0, "bad_ratio": 60.0}
ETHCAT = {"channel": "bigbangcall", "symbol": "ETHCAT", "msg_id": "9511",
          "entry_mc": 4400.0, "peak_mc": 2190000.0,
          "peak_ratio": round(2190000.0 / 4400.0, 4),
          "bad_entry": 8200.0}
BAK_SUFFIX = ".bak_restore_mihao_nov25"


def fmt_mc(value):
    """Same formatting as the bot's fmt_mc (core.py)."""
    if not value:
        return "N/A"
    if value >= 1_000_000_000:
        return "%.2fB MC" % (value / 1_000_000_000)
    if value >= 1_000_000:
        return "%.2fM MC" % (value / 1_000_000)
    if value >= 1_000:
        return "%.1fK MC" % (value / 1_000)
    return "%.0f MC" % value


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_record(tracked, spec):
    """Find the single record matching channel + symbol + msg_id."""
    hits = []
    for key, call in tracked.items():
        if not isinstance(call, dict):
            continue
        if ((call.get("channel", "") or "").lower() == spec["channel"]
                and (call.get("symbol", "") or "").upper() == spec["symbol"]
                and str(call.get("msg_id", "")) == spec["msg_id"]):
            hits.append((key, call))
    return hits


def highest_milestone(milestones, key):
    try:
        vals = milestones.get(key, set())
        vals = [int(v) for v in vals]
        return max(vals) if vals else 0
    except Exception:
        return 0


def service_active(name):
    try:
        r = subprocess.run(["systemctl", "is-active", "--quiet", name],
                           capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return None  # unknown (systemctl missing) - caller decides


def atomic_write_json(path, data):
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".restore_tmp_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        raise


def restore_record(call, spec):
    """Apply the restore values to one call dict. Returns a change list."""
    changes = []
    old_entry = float(call.get("entry_mc", 0) or 0)
    old_peak = float(call.get("peak_mc", 0) or 0)
    old_ratio = float(call.get("peak_ratio", 0) or 0)
    old_price = float(call.get("entry_price", 0) or 0)

    call["entry_mc"] = spec["entry_mc"]
    call["entry_fmt"] = fmt_mc(spec["entry_mc"])
    call["peak_mc"] = spec["peak_mc"]
    call["peak_mc_fmt"] = fmt_mc(spec["peak_mc"])
    call["peak_ratio"] = spec["peak_ratio"]
    changes.append("entry_mc %.1f -> %.1f" % (old_entry, spec["entry_mc"]))
    changes.append("peak_mc %.1f -> %.1f" % (old_peak, spec["peak_mc"]))
    changes.append("peak_ratio %.4f -> %.4f" % (old_ratio, spec["peak_ratio"]))
    # entry_price was also overwritten by the import branch. Rescale it
    # back by the same MC ratio (fixed supply: price scales with MC).
    if old_price > 0 and old_entry > 0:
        new_price = old_price * (spec["entry_mc"] / old_entry)
        call["entry_price"] = new_price
        changes.append("entry_price %.8g -> %.8g (rescaled by MC ratio)" % (old_price, new_price))
    return changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true",
                    help="actually write (default is dry run)")
    ap.add_argument("--data-dir", default="/opt/bot/data")
    ap.add_argument("--dropbot-data-dir", default="/opt/dropbot/data")
    ap.add_argument("--skip-service-check", action="store_true",
                    help="test-only: skip the systemctl active check")
    args = ap.parse_args()

    tracked_path = os.path.join(args.data_dir, "tracked_calls.json")
    if not os.path.exists(tracked_path):
        print("FAIL: %s not found" % tracked_path)
        return 1
    tracked = load_json(tracked_path)
    if not isinstance(tracked, dict):
        print("FAIL: tracked_calls.json is not a dict")
        return 1

    # Companion files (read-only check; only reported, never written,
    # unless the dropbot file holds a corrupted 9513 record).
    milestones = {}
    ms_path = os.path.join(args.data_dir, "sent_milestones.json")
    if os.path.exists(ms_path):
        try:
            milestones = load_json(ms_path) or {}
        except Exception as e:
            print("WARN: could not read sent_milestones.json: %s" % e)
    posts = {}
    mp_path = os.path.join(args.data_dir, "milestone_posts.json")
    if os.path.exists(mp_path):
        try:
            posts = load_json(mp_path) or {}
        except Exception as e:
            print("WARN: could not read milestone_posts.json: %s" % e)

    print("=== $MIHAO post 9513 (main bot tracked_calls.json) ===")
    hits = find_record(tracked, MIHAO)
    if len(hits) == 0:
        print("REFUSE: no record found for bigbangcall / MIHAO / msg 9513.")
        print("Nothing was changed.")
        return 1
    if len(hits) > 1:
        print("REFUSE: %d records match MIHAO 9513 (expected exactly 1)." % len(hits))
        for key, _ in hits:
            print("  - %s" % key)
        print("Nothing was changed.")
        return 1
    mihao_key, mihao = hits[0]
    cur_entry = float(mihao.get("entry_mc", 0) or 0)
    cur_peak = float(mihao.get("peak_mc", 0) or 0)
    cur_ratio = float(mihao.get("peak_ratio", 0) or 0)
    cur_price = float(mihao.get("entry_price", 0) or 0)
    hi_ms = highest_milestone(milestones, mihao_key)
    print("key: %s" % mihao_key)
    print("current: entry_mc=%.1f (%s)  peak_mc=%.1f (%s)  peak_ratio=%.4f  entry_price=%.8g"
          % (cur_entry, fmt_mc(cur_entry), cur_peak, fmt_mc(cur_peak), cur_ratio, cur_price))
    print("stored peak_mc is %.1f (the displayed 32.15M is computed from the corrupted entry x 60, not stored)" % cur_peak)
    print("highest sent milestone: %s   milestone_posts keys: %s"
          % (hi_ms, sorted(posts.get(mihao_key, {}).keys()) if isinstance(posts.get(mihao_key), dict) else "n/a"))
    print("target:  entry_mc=%.1f (%s)  peak_mc=%.1f (%s)  peak_ratio=%.4f"
          % (MIHAO["entry_mc"], fmt_mc(MIHAO["entry_mc"]), MIHAO["peak_mc"],
             fmt_mc(MIHAO["peak_mc"]), MIHAO["peak_ratio"]))

    # Guard: must match the expected corrupted state.
    entry_ok = abs(cur_entry - MIHAO["bad_entry"]) / MIHAO["bad_entry"] < 0.02
    ratio_ok = abs(cur_ratio - MIHAO["bad_ratio"]) < 1.0 or hi_ms == 60
    if not entry_ok or not ratio_ok:
        print("REFUSE: record does not match the expected corrupted state.")
        print("Expected entry_mc near %.1f (got %.1f) and peak_ratio near %.1f or highest milestone 60 (got ratio %.4f, milestone %s)."
              % (MIHAO["bad_entry"], cur_entry, MIHAO["bad_ratio"], cur_ratio, hi_ms))
        print("Nothing was changed.")
        return 1
    print("GUARD OK: record matches the expected corrupted state.")

    # $ETHCAT 9511: check only (restore if corrupted, leave if correct).
    print("\n=== $ETHCAT post 9511 (check only) ===")
    eth_hits = find_record(tracked, ETHCAT)
    eth_fix = False
    eth_key = None
    eth_call = None
    if len(eth_hits) == 0:
        print("not found in tracked_calls.json (nothing to do).")
    elif len(eth_hits) > 1:
        print("REFUSE: %d records match ETHCAT 9511 (expected at most 1)." % len(eth_hits))
        print("Nothing was changed.")
        return 1
    else:
        eth_key, eth_call = eth_hits[0]
        eth_entry = float(eth_call.get("entry_mc", 0) or 0)
        eth_peak = float(eth_call.get("peak_mc", 0) or 0)
        eth_ratio = float(eth_call.get("peak_ratio", 0) or 0)
        eth_hi = highest_milestone(milestones, eth_key)
        print("key: %s" % eth_key)
        print("current: entry_mc=%.1f (%s)  peak_mc=%.1f (%s)  peak_ratio=%.4f  highest milestone=%s"
              % (eth_entry, fmt_mc(eth_entry), eth_peak, fmt_mc(eth_peak), eth_ratio, eth_hi))
        if abs(eth_entry - ETHCAT["entry_mc"]) / ETHCAT["entry_mc"] < 0.02:
            print("OK: entry is correct (4400). Leaving ETHCAT alone.")
        else:
            eth_fix = True
            print("CORRUPTED: entry is %.1f, not 4400. Will restore to entry 4400, peak 2190000, peak_ratio %.4f."
                  % (eth_entry, ETHCAT["peak_ratio"]))

    # Dropbot file: same 9513 record, fix only if corrupted there too.
    print("\n=== dropbot file check (/opt/dropbot/data/dropbot_calls.json) ===")
    drop_path = os.path.join(args.dropbot_data_dir, "dropbot_calls.json")
    drop_tracked = None
    drop_fix = False
    drop_key = None
    drop_call = None
    if not os.path.exists(drop_path):
        print("file not found (nothing to do).")
    else:
        try:
            drop_tracked = load_json(drop_path) or {}
        except Exception as e:
            print("WARN: could not read dropbot_calls.json: %s" % e)
            drop_tracked = None
        if isinstance(drop_tracked, dict):
            d_hits = find_record(drop_tracked, MIHAO)
            if len(d_hits) == 0:
                print("no MIHAO 9513 record in the dropbot file (expected: the 9513 call predates the dropbot).")
            elif len(d_hits) > 1:
                print("REFUSE: %d MIHAO 9513 records in the dropbot file." % len(d_hits))
                print("Nothing was changed.")
                return 1
            else:
                drop_key, drop_call = d_hits[0]
                d_entry = float(drop_call.get("entry_mc", 0) or 0)
                print("key: %s  entry_mc=%.1f" % (drop_key, d_entry))
                if abs(d_entry - MIHAO["bad_entry"]) / MIHAO["bad_entry"] < 0.02:
                    drop_fix = True
                    print("CORRUPTED there too. Will restore it the same way.")
                else:
                    print("OK: entry is not the corrupted value. Leaving it alone.")

    if not args.confirm:
        print("\nDRY RUN only. Nothing was changed.")
        print("To restore, stop both bots first, then run with --confirm:")
        print("systemctl stop bot.service && systemctl stop dropbot.service && cd /opt/bot && python3 restore_mihao_nov25.py --confirm && systemctl start bot.service && systemctl start dropbot.service")
        return 0

    # --confirm: service checks, backups, atomic writes, verify.
    print("\n=== --confirm: writing ===")
    if not args.skip_service_check:
        st = service_active("bot.service")
        if st is True:
            print("REFUSE: bot.service is still active. Stop it first, then re-run.")
            return 1
        if st is None:
            print("REFUSE: could not check bot.service state (systemctl unavailable).")
            return 1
        if drop_fix:
            st2 = service_active("dropbot.service")
            if st2 is True:
                print("REFUSE: dropbot.service is still active and the dropbot file needs a fix. Stop it first, then re-run.")
                return 1
            if st2 is None:
                print("REFUSE: could not check dropbot.service state (systemctl unavailable).")
                return 1

    to_write = []  # (path, data dict, backup path)
    bak = tracked_path + BAK_SUFFIX
    if os.path.exists(bak):
        print("REFUSE: backup %s already exists. Move it away first." % bak)
        return 1
    changes = restore_record(mihao, MIHAO)
    for c in changes:
        print("MIHAO 9513: %s" % c)
    if eth_fix:
        for c in restore_record(eth_call, ETHCAT):
            print("ETHCAT 9511: %s" % c)
    to_write.append((tracked_path, tracked, bak))
    if drop_fix:
        drop_bak = drop_path + BAK_SUFFIX
        if os.path.exists(drop_bak):
            print("REFUSE: backup %s already exists. Move it away first." % drop_bak)
            return 1
        for c in restore_record(drop_call, MIHAO):
            print("dropbot MIHAO 9513: %s" % c)
        to_write.append((drop_path, drop_tracked, drop_bak))

    for path, data, bak_path in to_write:
        shutil.copy2(path, bak_path)
        print("backup: %s" % bak_path)
    for path, data, bak_path in to_write:
        atomic_write_json(path, data)
        print("wrote: %s" % path)

    # Verify: reload from disk and check the restored values.
    print("\n=== verify (reload from disk) ===")
    ok = True
    re = load_json(tracked_path)
    v_hits = find_record(re, MIHAO)
    if len(v_hits) != 1:
        print("VERIFY FAIL: MIHAO 9513 not found exactly once after write.")
        ok = False
    else:
        v = v_hits[0][1]
        if (float(v.get("entry_mc", 0) or 0) != MIHAO["entry_mc"]
                or float(v.get("peak_mc", 0) or 0) != MIHAO["peak_mc"]
                or float(v.get("peak_ratio", 0) or 0) != MIHAO["peak_ratio"]):
            print("VERIFY FAIL: MIHAO 9513 values wrong after write: entry=%s peak=%s ratio=%s"
                  % (v.get("entry_mc"), v.get("peak_mc"), v.get("peak_ratio")))
            ok = False
        else:
            print("VERIFY OK: MIHAO 9513 entry=11000 peak=770000 ratio=70.0")
    if eth_fix:
        v_e = find_record(re, ETHCAT)
        if len(v_e) != 1:
            print("VERIFY FAIL: ETHCAT 9511 not found exactly once after write.")
            ok = False
        else:
            v = v_e[0][1]
            if (float(v.get("entry_mc", 0) or 0) != ETHCAT["entry_mc"]
                    or float(v.get("peak_mc", 0) or 0) != ETHCAT["peak_mc"]):
                print("VERIFY FAIL: ETHCAT 9511 values wrong after write.")
                ok = False
            else:
                print("VERIFY OK: ETHCAT 9511 entry=4400 peak=2190000")
    if drop_fix:
        re_d = load_json(drop_path)
        v_d = find_record(re_d, MIHAO)
        if len(v_d) != 1 or float(v_d[0][1].get("entry_mc", 0) or 0) != MIHAO["entry_mc"]:
            print("VERIFY FAIL: dropbot MIHAO 9513 wrong after write.")
            ok = False
        else:
            print("VERIFY OK: dropbot MIHAO 9513 entry=11000")
    if not ok:
        print("VERIFY FAILED. Restore the backups and investigate before restarting the bot.")
        return 1
    print("\nRESTORE DONE. Restart the bot (and dropbot if stopped):")
    print("systemctl start bot.service && systemctl start dropbot.service")
    print("Then check the @Bigbangcall record: $MIHAO once, 70.0x, 11.0K to 770.0K.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
