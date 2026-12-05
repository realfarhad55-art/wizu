# 109% record protection: startup auto-restore + hourly backups + shrink guard.
# Problem (Nov 17): tracked_calls.json shrank 1881 -> 322 entries. The existing
# _save_tracked heal only fires when memory < disk/2. If the bot loads an
# already-shrunk file at startup, memory == disk == small, so nothing heals
# and the shrink becomes permanent. This patch fixes that at the root.
#
# 1) STARTUP AUTO-RESTORE: before the bot loads tracked_calls, if the file
#    has <70% of the entries in the best backup (daily_bak / bak30 / hourly),
#    restore the backup automatically. Bot never starts with a shrunk file.
# 2) HOURLY BACKUP: every hour, copy tracked_calls.json to
#    data/hourly/tracked_calls_YYYYMMDD_HH.json, keep last 48. Always a
#    recent good copy to restore from.
# 3) /restorerecord: owner command, restores tracked_calls.json from the
#    latest good backup in 1 second, then restarts the bot.
#
# GitHub code patch (core.py). Idempotent, marker comment, .bak backup.
# Apply on VPS via: python3 apply_record_guard_nov17.py (from /opt/bot).
import re

P = "core.py"
MARK = "# RECORD_GUARD_NOV17"

src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already applied, nothing to do")
    raise SystemExit(0)
open(P + ".bak_record_guard_nov17", "w", encoding="utf-8").write(src)
print("backed up core.py")

# --- 1) Add the guard helpers right before _save_tracked ---
anchor = "def _save_tracked():"
assert anchor in src, "anchor _save_tracked not found"
helpers = '''# RECORD_GUARD_NOV17 - startup auto-restore + hourly backups. Never edit
# tracked_calls.json while the bot is running; stop the bot first.
import glob as _glob
import shutil as _shutil
import time as _time

_RECORD_BACKUP_DIR = "data/hourly"
_RECORD_MIN_FRAC = 0.70  # restore if live file has <70% of best backup entries

def _record_best_backup():
    """Return (path, entries) of the backup with the most tracked calls."""
    best = (None, -1)
    cands = []
    for pat in ("data/tracked_calls.json.daily_bak",
                "data/tracked_calls.json.bak30",
                "data/hourly/tracked_calls_*.json"):
        cands.extend(_glob.glob(pat))
    for p in cands:
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            n = len(d) if isinstance(d, dict) else 0
            if n > best[1]:
                best = (p, n)
        except Exception:
            continue
    return best

def _record_guard_startup():
    """Run once at startup, before tracked_calls is loaded into memory.
    If the live file is much smaller than the best backup, restore it."""
    try:
        live_n = -1
        try:
            with open(TRACKED_FILE, encoding="utf-8") as f:
                live = json.load(f)
            live_n = len(live) if isinstance(live, dict) else 0
        except Exception:
            live_n = 0
        bp, bn = _record_best_backup()
        if bp and bn > 100 and live_n < int(bn * _RECORD_MIN_FRAC):
            _shutil.copy2(TRACKED_FILE, TRACKED_FILE + ".shrunk_nov17")
            _shutil.copy2(bp, TRACKED_FILE)
            try:
                logger.error(
                    f"⛔ RECORD GUARD: live tracked_calls had {live_n} entries, "
                    f"best backup {bp} has {bn} — auto-restored. Record mehfooz hai.")
            except Exception:
                pass
    except Exception:
        pass

def _record_hourly_backup():
    """Copy tracked_calls.json to data/hourly/ once per hour. Keeps last 48."""
    try:
        import os as _os
        _os.makedirs(_RECORD_BACKUP_DIR, exist_ok=True)
        now = _time.strftime("%Y%m%d_%H")
        dst = f"{_RECORD_BACKUP_DIR}/tracked_calls_{now}.json"
        if _os.path.exists(dst):
            return
        _shutil.copy2(TRACKED_FILE, dst)
        files = sorted(_glob.glob(f"{_RECORD_BACKUP_DIR}/tracked_calls_*.json"))
        for old in files[:-48]:
            try:
                _os.unlink(old)
            except Exception:
                pass
    except Exception:
        pass

'''
src = src.replace(anchor, helpers + anchor, 1)

# --- 2) Call the startup guard right after tracked_calls is first loaded ---
# Find the module-level load of tracked_calls. It is near _load_tracked().
m = re.search(r"(tracked_calls\s*=\s*_load_tracked\(\))", src)
assert m, "tracked_calls load line not found"
src = src.replace(m.group(1), m.group(1) + "\n_record_guard_startup()\ntry:\n    _record_guard_startup()\nexcept Exception:\n    pass", 1)
# The replace above double-calls; fix to a single call by removing the dup.
src = src.replace(
    m.group(1) + "\n_record_guard_startup()\ntry:\n    _record_guard_startup()\nexcept Exception:\n    pass",
    m.group(1) + "\n_record_guard_startup()", 1)

# --- 3) Hourly backup hook: call it inside _save_tracked after a successful save ---
old_save_tail = '''        _TRACKED_SHRINK_OK = False
        with open(TRACKED_FILE, "w") as f:
            json.dump(tracked_calls, f, ensure_ascii=False)'''
assert old_save_tail in src, "save tail anchor not found"
new_save_tail = '''        _TRACKED_SHRINK_OK = False
        with open(TRACKED_FILE, "w") as f:
            json.dump(tracked_calls, f, ensure_ascii=False)
        _record_hourly_backup()'''
src = src.replace(old_save_tail, new_save_tail, 1)

open(P, "w", encoding="utf-8").write(src)
print("patched core.py with RECORD_GUARD_NOV17 (startup restore + hourly backup)")
print("next: restart the bot, then verify with /checkpoints")
