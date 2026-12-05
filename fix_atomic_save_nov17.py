# Fix the record corruption at its root + make channel backup race-free.
# Root cause: _save_tracked() writes tracked_calls.json DIRECTLY (open + dump),
# NOT atomically. If the bot crashes mid-write, or another thread reads the
# file while it is half-written, the JSON is corrupt. The Nov 10 atomic fix
# was in save_json(), but _save_tracked() never used it.
# Fix 1: _save_tracked() now uses save_json() (temp + fsync + os.replace).
# Fix 2: record_backup copies the file to /tmp before sending, so the bot
# can keep writing the live file while Telethon uploads the copy.
# VPS-only. Run from /opt/bot with the bot STOPPED.
import re

# --- Fix 1: core.py _save_tracked -> atomic save_json ---
P = "core.py"
src = open(P, encoding="utf-8").read()
old = '''        _TRACKED_SHRINK_OK = False
        with open(TRACKED_FILE, "w") as f:
            json.dump(tracked_calls, f, ensure_ascii=False)
        _record_hourly_backup()'''
assert old in src, "core _save_tracked anchor not found"
new = '''        _TRACKED_SHRINK_OK = False
        save_json(TRACKED_FILE, tracked_calls)
        _record_hourly_backup()'''
src = src.replace(old, new, 1)
open(P, "w", encoding="utf-8").write(src)
print("fixed core.py _save_tracked to use atomic save_json")

# --- Fix 2: record_backup.py -- copy to /tmp before sending ---
P2 = "record_backup.py"
src2 = open(P2, encoding="utf-8").read()
old2 = '''    try:
        await ub.send_file(
            BACKUP_CHANNEL_ID,
            TRACKED_FILE,
            caption=f"WizardScan record backup\\nCalls: {n}\\nFile: tracked_calls.json (channels record only)",
        )
        return True, f"posted {n} calls"
    except Exception as e:
        return False, f"send failed: {e}"'''
assert old2 in src2, "record_backup send anchor not found"
new2 = '''    import shutil as _sh
    import tempfile as _tf
    _tmp = None
    try:
        _fd, _tmp = _tf.mkstemp(prefix="record_backup_", suffix=".json")
        import os as _os
        _os.close(_fd)
        _sh.copy2(TRACKED_FILE, _tmp)
        await ub.send_file(
            BACKUP_CHANNEL_ID,
            _tmp,
            caption=f"WizardScan record backup\\nCalls: {n}\\nFile: tracked_calls.json (channels record only)",
        )
        return True, f"posted {n} calls"
    except Exception as e:
        return False, f"send failed: {e}"
    finally:
        try:
            if _tmp:
                import os as _os2
                _os2.unlink(_tmp)
        except Exception:
            pass'''
src2 = src2.replace(old2, new2, 1)
open(P2, "w", encoding="utf-8").write(src2)
print("fixed record_backup.py to copy before sending")
print("verify with: python3 -c \"import py_compile; py_compile.compile('core.py', doraise=True); py_compile.compile('record_backup.py', doraise=True); print('OK')\"")
