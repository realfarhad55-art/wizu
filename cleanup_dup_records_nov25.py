#!/usr/bin/env python3
"""
cleanup_dup_records_nov25.py - One-time cleanup of two duplicate records
in the @Bigbangcall record (WizardScan).

Confirmed duplicates (user sent the full Calls History of @Bigbangcall,
Nov 25 ~12:51 PKT):
  $MIHAO  - DELETE post 9558 (1.1x, 535.8K to 573.5K)
            KEEP   post 9513 (60.0x, 11.0K to 658.3K)
  $ETHCAT - DELETE post 9555 (1x, 8.2K to 8.2K)
            KEEP   post 9511 (500x, 4.4K to 2.19M)

The newer entries are the duplicates (forwarded X alerts treated as new
dropped calls). The originals hold the real entry, the X and the points.

What this script does:
  * Dry run (default): read-only. Lists every matching record, marks
    DELETE vs KEEP with reasons, and prints the expected result.
    Nothing is changed. The bot may be running.
  * With --confirm: deletes ONLY the two duplicate keys from
    tracked_calls.json, and the same keys from the companion files
    ONLY where they exist (sent_milestones.json, milestone_posts.json,
    call_archive.json, and the dropbot's dropbot_calls.json - that last
    one matters, because the import job would otherwise re-import the
    duplicates on the next tick). Every changed file is backed up first
    (*.bak_dupcleanup_nov25) and verified after the write.

Safety rules (the script REFUSES to delete and prints what it found
instead if any of these fail):
  * More than 2 records for a token, or a record with no msg_id.
  * The two records have the same msg_id.
  * The found msg_ids are not the expected pair (keep 9513/9511,
    delete 9558/9555) - never guess which record is the original.
  * The "original" (older msg_id) has a LOWER X than the "duplicate",
    or the original is below 2x, or the duplicate is above 1.5x.
  * The duplicate has any milestone of 2x or more (it would carry
    points - a real call, not a duplicate).
  * The duplicate entry MC is below the original entry MC.
  * The duplicate tracked_since is older than the original's.
  * The bot is still running (bot.service active) - stop it first.
  * The dropbot file needs editing and dropbot.service is still running.
  * A backup file already exists (a previous run left one behind).

VPS-ONLY script. NEVER upload to GitHub. Transfer it to the VPS with
SFTP (or Telegram Saved Messages) into /opt/bot/ and run it there.

Usage:
  Dry run (safe any time):
      cd /opt/bot && python3 cleanup_dup_records_nov25.py
  Delete:
      systemctl stop bot.service
      systemctl stop dropbot.service
      cd /opt/bot && python3 cleanup_dup_records_nov25.py --confirm
      systemctl start bot.service
      systemctl start dropbot.service

Options:
  --data-dir DIR          main bot data dir (default /opt/bot/data,
                          or the DATA_DIR env var)
  --dropbot-data-dir DIR  dropbot data dir (default /opt/dropbot/data)
  --confirm               actually delete (dry run without this flag)
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

CHANNEL = "bigbangcall"
TARGETS = {
    "MIHAO": {"keep_msg": "9513", "delete_msg": "9558"},
    "ETHCAT": {"keep_msg": "9511", "delete_msg": "9555"},
}
BACKUP_SUFFIX = ".bak_dupcleanup_nov25"
DEFAULT_DATA_DIR = "/opt/bot/data"
DEFAULT_DROPBOT_DATA_DIR = "/opt/dropbot/data"


class Refuse(Exception):
    """Fail-safe: print the reason and do not delete anything."""


def fmt_mc(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "N/A"
    if v >= 1_000_000:
        return "%.2fM" % (v / 1_000_000)
    if v >= 1_000:
        return "%.1fK" % (v / 1_000)
    return "%.0f" % v


def load_json_file(path, required=False):
    if not os.path.exists(path):
        if required:
            raise Refuse("required file not found: %s" % path)
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        raise Refuse("cannot parse %s: %s" % (path, e))
    if not isinstance(data, dict):
        raise Refuse("%s is not a JSON object (got %s)" % (path, type(data).__name__))
    return data


def save_json_atomic(path, data):
    tmp = path + ".tmp_dupcleanup"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def record_x(rec, milestones):
    """Best X known for a record: highest fired milestone, else peak/entry."""
    x = 1.0
    try:
        ms = [int(m) for m in (milestones or [])]
        if ms:
            x = max(x, float(max(ms)))
    except Exception:
        pass
    try:
        peak = float(rec.get("peak_mc", 0) or 0)
        entry = float(rec.get("entry_mc", 0) or 0)
        if peak > 0 and entry > 0:
            x = max(x, peak / entry)
    except Exception:
        pass
    return x


def parse_ts(s):
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def service_active(name):
    """True if the systemd service is active, False if not, None if unknown."""
    try:
        r = subprocess.run(
            ["systemctl", "is-active", "--quiet", name],
            timeout=10, capture_output=True)
        return r.returncode == 0
    except FileNotFoundError:
        return None
    except Exception:
        return None


def pgrep_main_bot():
    """Fallback when systemctl cannot tell: any live main-bot process?"""
    try:
        r = subprocess.run(["pgrep", "-af", "bot.py"],
                           timeout=10, capture_output=True, text=True)
    except Exception:
        return False
    for line in r.stdout.splitlines():
        low = line.lower()
        if "cleanup_dup" in low:
            continue
        if "dropbot" in low or "monbot" in low:
            continue
        if "/opt/bot/" in line and "bot.py" in line:
            return True
    return False


def pgrep_dropbot():
    try:
        r = subprocess.run(["pgrep", "-af", "dropbot.py"],
                           timeout=10, capture_output=True, text=True)
    except Exception:
        return False
    for line in r.stdout.splitlines():
        if "cleanup_dup" in line.lower():
            continue
        if "dropbot.py" in line:
            return True
    return False


def bot_is_running():
    st = service_active("bot.service")
    if st is True:
        return True
    if st is False:
        return False
    return pgrep_main_bot()


def dropbot_is_running():
    st = service_active("dropbot.service")
    if st is True:
        return True
    if st is False:
        return False
    return pgrep_dropbot()


def find_candidates(tracked):
    """All @bigbangcall records for MIHAO / ETHCAT, grouped by symbol.

    Matches by symbol OR by the expected msg_ids, so a record with an
    empty or odd symbol field is still found and flagged instead of
    silently missed.
    """
    expected_msgs = set()
    for t in TARGETS.values():
        expected_msgs.add(t["keep_msg"])
        expected_msgs.add(t["delete_msg"])
    groups = {sym: [] for sym in TARGETS}
    for key, rec in tracked.items():
        if not isinstance(rec, dict):
            continue
        if (rec.get("channel", "") or "").lower() != CHANNEL:
            continue
        sym = (rec.get("symbol", "") or "").upper().strip()
        msg = str(rec.get("msg_id", "") or "").strip()
        if sym in groups:
            groups[sym].append((key, rec))
        elif msg in expected_msgs:
            # Found by msg_id only: symbol is empty or unexpected.
            for s, t in TARGETS.items():
                if msg in (t["keep_msg"], t["delete_msg"]):
                    groups[s].append((key, rec))
                    break
    return groups


def decide(symbol, members, milestones):
    """Return (keep_key, delete_key) or ("clean", None) if already clean.

    Raises Refuse on anything unexpected.
    """
    t = TARGETS[symbol]
    if len(members) == 0:
        raise Refuse("%s: no records found for @%s (expected the original "
                     "post %s). Nothing to clean, but this is unexpected - "
                     "check the channel name and the data dir."
                     % (symbol, CHANNEL, t["keep_msg"]))
    if len(members) > 2:
        lines = ["%s: found %d records, expected at most 2 - refusing."
                 % (symbol, len(members))]
        for key, rec in members:
            lines.append("  key=%s msg=%s ca=%s entry=%s"
                         % (key, rec.get("msg_id"), str(rec.get("ca", ""))[:14],
                            fmt_mc(rec.get("entry_mc", 0))))
        raise Refuse("\n".join(lines))
    if len(members) == 1:
        key, rec = members[0]
        msg = str(rec.get("msg_id", "") or "").strip()
        if msg == t["keep_msg"]:
            return ("clean", None)
        raise Refuse("%s: only 1 record found (msg=%s, key=%s) and it is "
                     "NOT the expected original post %s. Refusing - the "
                     "record may already be half-cleaned or different from "
                     "the report." % (symbol, msg, key, t["keep_msg"]))
    # Exactly 2 records.
    by_msg = {}
    for key, rec in members:
        msg = str(rec.get("msg_id", "") or "").strip()
        if not msg:
            raise Refuse("%s: a record has no msg_id (key=%s). Refusing - "
                         "cannot tell original from duplicate without it."
                         % (symbol, key))
        if msg in by_msg:
            raise Refuse("%s: both records have the same msg_id %s "
                         "(keys %s and %s). Refusing - cannot tell which "
                         "one is the duplicate." % (symbol, msg, by_msg[msg], key))
        by_msg[msg] = key
    if set(by_msg) != {t["keep_msg"], t["delete_msg"]}:
        raise Refuse("%s: msg_ids are %s, expected only %s (keep) and %s "
                     "(delete). Refusing - the record changed since the "
                     "report, do not guess." % (symbol, sorted(by_msg),
                                                t["keep_msg"], t["delete_msg"]))
    keep_key = by_msg[t["keep_msg"]]
    delete_key = by_msg[t["delete_msg"]]
    keep_rec = dict(members[[k for k, _ in members].index(keep_key)][1])
    delete_rec = dict(members[[k for k, _ in members].index(delete_key)][1])
    keep_x = record_x(keep_rec, milestones.get(keep_key))
    delete_x = record_x(delete_rec, milestones.get(delete_key))
    if not (keep_x >= 2.0):
        raise Refuse("%s: the 'original' (post %s) is only %.2fx - expected "
                     "at least 2x. Refusing." % (symbol, t["keep_msg"], keep_x))
    if not (delete_x <= 1.5):
        raise Refuse("%s: the 'duplicate' (post %s) is %.2fx - expected "
                     "about 1x. Refusing." % (symbol, t["delete_msg"], delete_x))
    if not (keep_x > delete_x):
        raise Refuse("%s: the original (%.2fx) is NOT higher than the "
                     "duplicate (%.2fx). Refusing." % (symbol, keep_x, delete_x))
    try:
        d_ms = [int(m) for m in (milestones.get(delete_key) or [])]
    except Exception:
        d_ms = []
    if d_ms and max(d_ms) >= 2:
        raise Refuse("%s: the duplicate (post %s) has a %dx milestone - "
                     "it carries points, so it may be a real call, not a "
                     "duplicate. Refusing." % (symbol, t["delete_msg"], max(d_ms)))
    try:
        k_entry = float(keep_rec.get("entry_mc", 0) or 0)
        d_entry = float(delete_rec.get("entry_mc", 0) or 0)
    except Exception:
        k_entry = d_entry = 0
    if k_entry > 0 and d_entry > 0 and d_entry < k_entry:
        raise Refuse("%s: the duplicate entry (%s) is BELOW the original "
                     "entry (%s) - a duplicate is tracked at the pumped "
                     "price, so this does not fit. Refusing."
                     % (symbol, fmt_mc(d_entry), fmt_mc(k_entry)))
    k_ts = parse_ts(keep_rec.get("tracked_since", ""))
    d_ts = parse_ts(delete_rec.get("tracked_since", ""))
    if k_ts and d_ts and d_ts < k_ts:
        raise Refuse("%s: the duplicate was tracked BEFORE the original "
                     "(%s vs %s). Refusing." % (symbol, d_ts, k_ts))
    return (keep_key, delete_key)


def describe(key, rec, milestones, verdict, reason):
    ms = milestones.get(key)
    try:
        ms_txt = ",".join(str(int(m)) for m in sorted(int(x) for x in (ms or []))) or "none"
    except Exception:
        ms_txt = "?"
    x = record_x(rec, ms)
    return ("  [%s] key=%s\n"
            "       msg=%s  ca=%s  entry=%s  peak=%s  x=%.2f  milestones=%s\n"
            "       tracked_since=%s\n"
            "       reason: %s"
            % (verdict, key, rec.get("msg_id"), str(rec.get("ca", ""))[:18],
               fmt_mc(rec.get("entry_mc", 0)), fmt_mc(rec.get("peak_mc", 0) or 0),
               x, ms_txt, rec.get("tracked_since", ""), reason))


def channel_count(tracked, channel):
    return sum(1 for r in tracked.values()
               if isinstance(r, dict)
               and (r.get("channel", "") or "").lower() == channel.lower())


def main():
    args = sys.argv[1:]
    confirm = "--confirm" in args
    data_dir = None
    dropbot_data_dir = None
    i = 0
    while i < len(args):
        if args[i] == "--data-dir" and i + 1 < len(args):
            data_dir = args[i + 1]
            i += 2
        elif args[i] == "--dropbot-data-dir" and i + 1 < len(args):
            dropbot_data_dir = args[i + 1]
            i += 2
        else:
            i += 1
    if not data_dir:
        data_dir = os.environ.get("DATA_DIR") or DEFAULT_DATA_DIR
    if not dropbot_data_dir:
        dropbot_data_dir = os.environ.get("DROPBOT_DATA_DIR") or DEFAULT_DROPBOT_DATA_DIR

    tracked_path = os.path.join(data_dir, "tracked_calls.json")
    ms_path = os.path.join(data_dir, "sent_milestones.json")
    mp_path = os.path.join(data_dir, "milestone_posts.json")
    arch_path = os.path.join(data_dir, "call_archive.json")
    drop_path = os.path.join(dropbot_data_dir, "dropbot_calls.json")

    print("=== DUP CLEANUP NOV25 (%s) ===" % ("CONFIRM" if confirm else "DRY RUN"))
    print("Data dir: %s" % data_dir)
    print("Dropbot data dir: %s" % dropbot_data_dir)
    print("")

    try:
        tracked = load_json_file(tracked_path, required=True)
        milestones = load_json_file(ms_path) or {}
        mposts = load_json_file(mp_path) or {}
        archive = load_json_file(arch_path) or {}
        dropbot_calls = load_json_file(drop_path) or {}
    except Refuse as e:
        print("REFUSE: %s" % e)
        return 1

    groups = find_candidates(tracked)
    plan = {}   # symbol -> (keep_key, delete_key)
    already_clean = []
    for symbol in TARGETS:
        try:
            keep_key, delete_key = decide(symbol, groups[symbol], milestones)
        except Refuse as e:
            print("REFUSE: %s" % e)
            print("")
            print("Nothing was changed. Fix the data or check the report, "
                  "then run the dry run again.")
            return 1
        if keep_key == "clean":
            already_clean.append(symbol)
        else:
            plan[symbol] = (keep_key, delete_key)

    total_before = len(tracked)
    chan_before = channel_count(tracked, CHANNEL)
    delete_keys = [dk for (_, dk) in plan.values()]
    keep_keys = [kk for (kk, _) in plan.values()]

    for symbol in TARGETS:
        print("$%s (channel @%s):" % (symbol, CHANNEL))
        if symbol in already_clean:
            print("  [OK] already clean - only the original (post %s) is present."
                  % TARGETS[symbol]["keep_msg"])
            continue
        keep_key, delete_key = plan[symbol]
        by_key = {k: r for k, r in groups[symbol]}
        print(describe(keep_key, by_key[keep_key], milestones, "KEEP",
                       "older msg_id + real entry + high X = original"))
        print(describe(delete_key, by_key[delete_key], milestones, "DELETE",
                       "newer msg_id + entry near current price + X ~1x = duplicate"))
        print("")

    # Companion files: where do the delete keys also live?
    hits = {}
    for label, path, data in (
            ("sent_milestones.json", ms_path, milestones),
            ("milestone_posts.json", mp_path, mposts),
            ("call_archive.json", arch_path, archive),
            ("dropbot_calls.json", drop_path, dropbot_calls)):
        present = [k for k in delete_keys if k in data]
        hits[label] = present
        if present:
            print("Companion: %s also holds %d delete key(s): %s"
                  % (label, len(present), ", ".join(present)))
        else:
            print("Companion: %s has none of the delete keys." % label)
    print("")
    print("Expected result after --confirm:")
    print("  @%s records: %d -> %d" % (CHANNEL, chan_before, chan_before - len(delete_keys)))
    print("  tracked_calls.json total: %d -> %d" % (total_before, total_before - len(delete_keys)))
    print("  (On the real VPS this should be TOTAL CALLS 58 -> 56.)")
    print("")

    if not confirm:
        if not delete_keys:
            print("ALREADY CLEAN - nothing to delete.")
            return 0
        print("DRY RUN - nothing was changed.")
        print("To delete, stop the bots first, then run:")
        print("  systemctl stop bot.service")
        print("  systemctl stop dropbot.service")
        print("  python3 cleanup_dup_records_nov25.py --confirm")
        print("  systemctl start bot.service")
        print("  systemctl start dropbot.service")
        return 0

    # --- CONFIRM path: bot must be stopped, then backup, write, verify ---
    if not delete_keys:
        print("ALREADY CLEAN - nothing to delete.")
        return 0
    if bot_is_running():
        print("REFUSE: bot.service is still running.")
        print("Stop it first (the bot would overwrite this file on its "
              "next save), then re-run --confirm:")
        print("  systemctl stop bot.service")
        return 1
    print("Bot check: bot.service is NOT running. OK.")
    drop_needs_write = bool(hits.get("dropbot_calls.json"))
    if drop_needs_write and dropbot_is_running():
        print("REFUSE: the delete keys also live in dropbot_calls.json and "
              "dropbot.service is still running.")
        print("Stop it first, then re-run --confirm:")
        print("  systemctl stop dropbot.service")
        return 1
    if drop_needs_write:
        print("Dropbot check: dropbot.service is NOT running. OK.")

    to_change = []  # (path, data_dict, keys_to_delete)
    to_change.append((tracked_path, tracked, delete_keys))
    for label, path, data in (
            ("sent_milestones.json", ms_path, milestones),
            ("milestone_posts.json", mp_path, mposts),
            ("call_archive.json", arch_path, archive),
            ("dropbot_calls.json", drop_path, dropbot_calls)):
        present = [k for k in delete_keys if k in data]
        if present:
            to_change.append((path, data, present))

    for path, _data, _keys in to_change:
        bak = path + BACKUP_SUFFIX
        if os.path.exists(bak):
            print("REFUSE: backup already exists: %s" % bak)
            print("A previous run left it behind. Move it away first (only "
                  "if you are sure it is stale), then re-run --confirm:")
            print("  mv %s %s.old" % (bak, bak))
            return 1
    for path, _data, _keys in to_change:
        bak = path + BACKUP_SUFFIX
        shutil.copy2(path, bak)
        print("Backup: %s -> %s" % (path, bak))

    keep_snapshot = {k: dict(tracked[k]) for k in keep_keys}
    for path, data, keys in to_change:
        for k in keys:
            data.pop(k, None)
        save_json_atomic(path, data)
        print("Wrote: %s (removed %d key(s))" % (path, len(keys)))
    print("")

    # --- Verify: reload every changed file from disk and check ---
    try:
        tracked2 = load_json_file(tracked_path, required=True)
        for k in delete_keys:
            if k in tracked2:
                raise Refuse("verify FAILED: %s is still in %s after the write."
                             % (k, tracked_path))
        for k in keep_keys:
            if k not in tracked2:
                raise Refuse("verify FAILED: original %s is MISSING from %s "
                             "after the write. Restore the backup at once."
                             % (k, tracked_path))
            if tracked2[k] != keep_snapshot[k]:
                raise Refuse("verify FAILED: original %s CHANGED in %s. "
                             "Restore the backup at once." % (k, tracked_path))
        for path, _data, keys in to_change[1:]:
            d2 = load_json_file(path, required=True)
            for k in keys:
                if k in d2:
                    raise Refuse("verify FAILED: %s is still in %s after the write."
                                 % (k, path))
    except Refuse as e:
        print("REFUSE: %s" % e)
        print("Backups are at *%s - restore them before restarting the bot:"
              % BACKUP_SUFFIX)
        for path, _data, _keys in to_change:
            print("  cp %s%s %s" % (path, BACKUP_SUFFIX, path))
        return 1

    chan_after = channel_count(tracked2, CHANNEL)
    print("Verify OK: file parses, originals intact, duplicates gone.")
    print("  @%s records: %d -> %d" % (CHANNEL, chan_before, chan_after))
    print("  tracked_calls.json total: %d -> %d" % (total_before, len(tracked2)))
    print("")
    print("DONE. Restart the bots:")
    print("  systemctl start bot.service")
    print("  systemctl start dropbot.service")
    print("Then check the record: /history @%s should show $MIHAO once "
          "(60x) and $ETHCAT once (500x), TOTAL CALLS 56." % CHANNEL)
    print("Rollback (bot stopped): cp <file>%s <file> for each changed "
          "file, then restart." % BACKUP_SUFFIX)
    return 0


if __name__ == "__main__":
    sys.exit(main())
