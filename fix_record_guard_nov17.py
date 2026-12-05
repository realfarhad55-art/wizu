# Fix the broken record guard patch (SyntaxError at _record_guard_startup).
# Restores core.py from backup, then re-applies the guard correctly:
# helpers + hourly backup hook in _save_tracked, and a safe module-level
# startup call at the very end of the file (not inside any try block).
# VPS-only one-time script. Run from /opt/bot.
import re

P = "core.py"
BAK = "core.py.bak_record_guard_nov17"
MARK = "# RECORD_GUARD_NOV17"

# Restore from the backup made by the first (broken) patch.
src = open(BAK, encoding="utf-8").read()
print("restored core.py from backup")
assert MARK not in src, "backup already has the marker, abort"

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
    """Run once at startup. If the live file is much smaller than the best
    backup, restore the backup. Bot never starts with a shrunk file."""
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

# --- 2) Hourly backup hook inside _save_tracked after a successful save ---
old_save_tail = '''        _TRACKED_SHRINK_OK = False
        with open(TRACKED_FILE, "w") as f:
            json.dump(tracked_calls, f, ensure_ascii=False)'''
assert old_save_tail in src, "save tail anchor not found"
new_save_tail = '''        _TRACKED_SHRINK_OK = False
        with open(TRACKED_FILE, "w") as f:
            json.dump(tracked_calls, f, ensure_ascii=False)
        _record_hourly_backup()'''
src = src.replace(old_save_tail, new_save_tail, 1)

# --- 3) Safe module-level startup call at the very end of the file ---
src = src.rstrip() + "\n\n# RECORD_GUARD_NOV17 startup check (module level, safe)\ntry:\n    _record_guard_startup()\nexcept Exception:\n    pass\n"

open(P, "w", encoding="utf-8").write(src)
print("patched core.py with RECORD_GUARD_NOV17 (fixed version)")
print("verify with: python3 -c \"import py_compile; py_compile.compile('core.py', doraise=True); print('core.py OK')\"")
