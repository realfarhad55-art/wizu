# Fix the NameError: job_queue is not defined in runtime.py.
# The register call passed job_queue, but runtime.py main() has no such
# variable. Fix: call register_record_backup(app) only, and make
# record_backup.py take the job queue from app.job_queue.
# VPS-only one-time script. Run from /opt/bot.
import re

# --- Fix 1: runtime.py call ---
P = "runtime.py"
src = open(P, encoding="utf-8").read()
old = "    register_record_backup(app, job_queue)  # Record backup to private channel (record_backup.py)  # RB_REG_NOV17"
assert old in src, "runtime anchor not found"
src = src.replace(old, "    register_record_backup(app)  # Record backup to private channel (record_backup.py)  # RB_REG_NOV17", 1)
open(P, "w", encoding="utf-8").write(src)
print("fixed runtime.py call")

# --- Fix 2: record_backup.py -- get job_queue from app.job_queue ---
P2 = "record_backup.py"
src2 = open(P2, encoding="utf-8").read()
old2 = """    try:
        if job_queue is not None:
            job_queue.run_repeating(_job, interval=6 * 3600, first=60)
    except Exception:
        pass"""
assert old2 in src2, "record_backup job anchor not found"
new2 = """    try:
        _jq = job_queue
        if _jq is None and app is not None:
            _jq = getattr(app, "job_queue", None)
        if _jq is not None:
            _jq.run_repeating(_job, interval=6 * 3600, first=60)
    except Exception:
        pass"""
src2 = src2.replace(old2, new2, 1)
open(P2, "w", encoding="utf-8").write(src2)
print("fixed record_backup.py job_queue")
print("verify with: python3 -c \"import py_compile; py_compile.compile('runtime.py', doraise=True); py_compile.compile('record_backup.py', doraise=True); print('OK')\"")
