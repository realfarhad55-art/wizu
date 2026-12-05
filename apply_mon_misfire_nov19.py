#!/usr/bin/env python3
"""Fix X-alert stuttering: monitoring jobs were skipped whenever a run took >1s
(misfire_grace_time=1 + max_instances=1). With 2355 tracked calls a run often
takes 2-4s, so runs were skipped and alerts came in bursts (ruk ruk k).
Raise misfire_grace_time 1 -> 30 for both monitoring lanes so a delayed run
still executes instead of being skipped.
VPS-only one-time patch. Idempotent via marker MON_MISFIRE_NOV19.
Target: /opt/bot/runtime.py (live). Run from /opt/bot.
Usage: python3 apply_mon_misfire_nov19.py [runtime.py path]
"""
import sys

MARKER = "MON_MISFIRE_NOV19"
path = sys.argv[1] if len(sys.argv) > 1 else "runtime.py"

with open(path, "r", encoding="utf-8") as f:
    src = f.read()

if MARKER in src:
    print(f"{MARKER} already present, nothing to do")
    sys.exit(0)

# bulk monitoring_job (unique: trailing comment)
old1 = 'job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 1})   # real-time: bulk DexScreener refresh + milestone alerts'
new1 = 'job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})  # MON_MISFIRE_NOV19 real-time: bulk DexScreener refresh + milestone alerts'
# priority monitoring_job (unique: preceded by priority name line)
old2 = 'data="priority", name="priority_monitoring_job",\n                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 1})'
new2 = 'data="priority", name="priority_monitoring_job",\n                                job_kwargs={"max_instances": 1, "coalesce": True, "misfire_grace_time": 30})  # MON_MISFIRE_NOV19'

if old1 not in src:
    print("ANCHOR NOT FOUND: bulk monitoring_job misfire line")
    sys.exit(1)
if old2 not in src:
    print("ANCHOR NOT FOUND: priority monitoring_job misfire line")
    sys.exit(1)

src2 = src.replace(old1, new1, 1).replace(old2, new2, 1)

with open(path + ".bak_mon_misfire_nov19", "w", encoding="utf-8") as f:
    f.write(src)
with open(path, "w", encoding="utf-8") as f:
    f.write(src2)
print(f"{MARKER} applied, backup runtime.py.bak_mon_misfire_nov19")
