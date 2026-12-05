#!/usr/bin/env python3
"""WizardScan health check — aik command mein sab kuch verify karo.
Usage: python3 healthcheck.py
Bot ko rokne ki zaroorat nahi. Sirf parhta hai, kuch badalta nahi.
"""
import json, os, subprocess, time
from datetime import datetime

DATA = "data"
OK = "✅"
BAD = "❌"
WARN = "⚠️"

def load(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None

def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""

print("=" * 55)
print("WizardScan Health Check —", datetime.now().strftime("%Y-%m-%d %H:%M"))
print("=" * 55)

# 1. Bot running?
st = sh("systemctl is-active bot")
print(f"{OK if st == 'active' else BAD} Bot service: {st or 'unknown'}")

# 2. Record files
tr = load(os.path.join(DATA, "tracked_calls.json"))
ms = load(os.path.join(DATA, "sent_milestones.json"))
mp = load(os.path.join(DATA, "milestone_posts.json"))
cp = load(os.path.join(DATA, "channel_points.json"))
arc = load(os.path.join(DATA, "call_archive.json"))
print(f"{OK if isinstance(tr, dict) and len(tr) > 100 else BAD} tracked_calls.json: {len(tr) if isinstance(tr, dict) else 'MISSING/BAD'} calls")
print(f"{OK if isinstance(ms, dict) and len(ms) > 100 else BAD} sent_milestones.json: {len(ms) if isinstance(ms, dict) else 'MISSING/BAD'} calls")
print(f"{OK if isinstance(mp, dict) and len(mp) > 100 else BAD} milestone_posts.json: {len(mp) if isinstance(mp, dict) else 'MISSING/BAD'} calls")
print(f"{OK if isinstance(cp, dict) and len(cp) > 10 else BAD} channel_points.json: {len(cp) if isinstance(cp, dict) else 'MISSING/BAD'} channels")
print(f"{OK if isinstance(arc, dict) and len(arc) > 100 else BAD} call_archive.json: {len(arc) if isinstance(arc, dict) else 'MISSING/BAD'} calls")

# 3. 30-min backup
bak = os.path.join(DATA, "tracked_calls.json.bak30")
if os.path.exists(bak):
    age_min = (time.time() - os.path.getmtime(bak)) / 60
    b = load(bak)
    n = len(b) if isinstance(b, dict) else 0
    print(f"{OK if age_min < 45 and n > 100 else WARN} 30-min backup: {n} calls, {age_min:.0f} min purani")
else:
    print(f"{BAD} 30-min backup: FILE NAHI HAI")

# 4. Recent X alerts (last 3h)
out = sh("journalctl -u bot --since '3 hours ago' | grep -c 'Alert .*x sent by'")
try:
    n_alert = int(out) if out else 0
except Exception:
    n_alert = 0
print(f"{OK if n_alert > 0 else WARN} X alerts (last 3h): {n_alert}")

# 5. Recent champion video activity / errors
vid = sh("journalctl -u bot --since '3 hours ago' | grep -c 'Champion video'")
err = sh("journalctl -u bot --since '3 hours ago' | grep -ci 'champion video build error'")
print(f"{'ℹ️'} Champion video attempts (last 3h): {vid} | build errors: {err}")

# 6. Bot errors in last hour
errs = sh("journalctl -u bot --since '1 hour ago' --priority=err | wc -l")
print(f"{'ℹ️'} Bot errors (last 1h): {errs.strip()}")

print("=" * 55)
print("Agar sab ✅ hai to sab theek hai — bechain hone ki zaroorat nahi.")
print("Koi ❌ ho to us line ka screenshot bhej do.")
print("=" * 55)
