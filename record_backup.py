# Record backup to a private Telegram channel.
# Posts tracked_calls.json to channel -1003958536899 every 6 hours (userbot),
# and lets the owner restore it in seconds with /restorerecord.
# The file contains ONLY the channels' record (tracked_calls.json).
# Channel: private, userbots are admin. Chat ID -1003958536899.
import json
import os

BACKUP_CHANNEL_ID = -1003958536899
TRACKED_FILE = "data/tracked_calls.json"

def _get_ub():
    """Return the wizu userbot client. All _PIECES share one namespace,
    so userbot_client is a global (same as binance _bn_ub)."""
    try:
        return globals().get("userbot_client")
    except Exception:
        return None

async def _post_record(ub, context=None):
    """Send tracked_calls.json to the backup channel via userbot."""
    if ub is None:
        return False, "no userbot"
    if not os.path.exists(TRACKED_FILE):
        return False, "tracked_calls.json missing"
    try:
        n = 0
        with open(TRACKED_FILE, encoding="utf-8") as f:
            n = len(json.load(f))
    except Exception as e:
        return False, f"read failed: {e}"
    import shutil as _sh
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
            caption=f"WizardScan record backup\nCalls: {n}\nFile: tracked_calls.json (channels record only)",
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
            pass

async def _fetch_latest_record(ub):
    """Download the latest tracked_calls.json from the backup channel.
    Returns (path, entries) or (None, error)."""
    if ub is None:
        return None, "no userbot"
    try:
        msgs = []
        async for m in ub.iter_messages(BACKUP_CHANNEL_ID, limit=20):
            if getattr(m, "file", None) is not None:
                msgs.append(m)
            if len(msgs) >= 5:
                break
        if not msgs:
            return None, "no backup file in channel"
        # newest first; iter_messages returns newest first
        for m in msgs:
            try:
                name = ""
                try:
                    name = (m.file.name or "")
                except Exception:
                    name = ""
                if name and "tracked_calls" not in name and name.endswith(".json") is False:
                    continue
                path = await m.download_media(file="data/tracked_calls.json.from_channel")
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                n = len(d) if isinstance(d, dict) else 0
                if n > 100:
                    return path, n
            except Exception:
                continue
        return None, "no valid backup file found"
    except Exception as e:
        return None, f"fetch failed: {e}"

def _sweep_old_videos():
    """Delete orphaned generated .mp4 files in /tmp older than 2h.
    Send paths already delete after posting; this catches crash /
    restart leftovers so the disk does not fill up."""
    try:
        import glob as _g
        import os as _o
        import time as _t
        now = _t.time()
        for p in _g.glob("/tmp/*.mp4") + _g.glob("/tmp/champ-*.mp4") + _g.glob("/tmp/most_shared*.mp4"):
            try:
                if now - _o.path.getmtime(p) > 2 * 3600:
                    _o.unlink(p)
            except Exception:
                pass
    except Exception:
        pass


def register_record_backup(app=None, job_queue=None):
    """Register the 6-hour backup job + /backuprecord + /restorerecord."""
    import asyncio

    async def _job(context):
        _sweep_old_videos()
        try:
            ub = _get_ub()
            ok, info = await _post_record(ub)
            try:
                import logging
                logging.getLogger(__name__).error(f"record backup job: ok={ok} {info}")
            except Exception:
                pass
        except Exception:
            pass

    try:
        _jq = job_queue
        if _jq is None and app is not None:
            _jq = getattr(app, "job_queue", None)
        if _jq is not None:
            _jq.run_repeating(_job, interval=6 * 3600, first=60)
    except Exception:
        pass

    try:
        from telegram import Update
        from telegram.ext import CommandHandler, ContextTypes

        async def _backup_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            try:
                from core import _is_owner
                if not _is_owner(update):
                    return
            except Exception:
                pass
            ub = _get_ub()
            ok, info = await _post_record(ub)
            try:
                await update.message.reply_text(f"Record backup: {info}")
            except Exception:
                pass

        async def _restore_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
            try:
                from core import _is_owner
                if not _is_owner(update):
                    return
            except Exception:
                pass
            ub = _get_ub()
            path, info = await _fetch_latest_record(ub)
            if path is None:
                try:
                    await update.message.reply_text(f"Restore failed: {info}")
                except Exception:
                    pass
                return
            try:
                import shutil
                shutil.copy2(TRACKED_FILE, TRACKED_FILE + ".before_channel_restore")
                shutil.copy2(path, TRACKED_FILE)
                try:
                    await update.message.reply_text(
                        f"Record restored from channel backup: {info} calls. Restarting bot...")
                except Exception:
                    pass
                try:
                    import os as _os
                    _os._exit(0)
                except Exception:
                    pass
            except Exception as e:
                try:
                    await update.message.reply_text(f"Restore failed: {e}")
                except Exception:
                    pass

        if app is not None:
            app.add_handler(CommandHandler("backuprecord", _backup_cmd))
            app.add_handler(CommandHandler("restorerecord", _restore_cmd))
    except Exception:
        pass
# VIDSWEEP_FIX_NOV17
