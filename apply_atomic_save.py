#!/usr/bin/env python3
"""PERMANENT record-protection fix — atomic JSON writes.
Problem: core.py save_json() khulta hai "w" mode me (file turant truncate
ho jati hai), phir JSON likhta hai. Agar beech me bot restart/crash ho to
file aadhi likhi reh jati hai = CORRUPT (jaise tracked_calls.json hua tha,
JSONDecodeError line 1 col 1811588). Isi liye nayi calls track nahi hoti
thin aur X alert nahi aata tha.
Fix: pehle temp file me likho, fsync karo, phir os.replace se atomic rename.
File ya to purani poori hogi, ya nayi poori — kabhi aadhi nahi.
Ye sirf LIKHNE ka tareeqa badalta hai, data ya logic kuch nahi badalta.
Usage: cd /opt/bot && python3 apply_atomic_save.py
Phir: /opt/bot/venv/bin/python -m py_compile core.py && systemctl restart bot
"""
import shutil, sys

PATH = "core.py"
shutil.copy(PATH, PATH + ".bak_atomic")

with open(PATH, encoding="utf-8") as f:
    s = f.read()

OLD = '''def save_json(path, data):
    with open(path, "w") as f: json.dump(data, f, indent=2, ensure_ascii=False)'''

NEW = '''def save_json(path, data):
    # ATOMIC WRITE (permanent fix): pehle temp file me likho, fsync karo,
    # phir rename. Restart/crash beech me aaye to file kabhi aadhi nahi
    # rehti — ya purani poori, ya nayi poori.
    import os as _os, tempfile as _tf
    _d = _os.path.dirname(path) or "."
    _fd, _tmp = _tf.mkstemp(dir=_d, prefix=".tmp-", suffix=".json")
    try:
        with _os.fdopen(_fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            _os.fsync(f.fileno())
        _os.replace(_tmp, path)
    except Exception:
        try:
            _os.unlink(_tmp)
        except Exception:
            pass
        raise'''

if NEW.strip() in s:
    print("[skip] atomic save_json pehle se laga hua hai")
    sys.exit(0)
if OLD not in s:
    print("[FAIL] save_json ka purana text nahi mila — core.py ka version alag hai")
    sys.exit(1)
s = s.replace(OLD, NEW, 1)
with open(PATH, "w", encoding="utf-8") as f:
    f.write(s)
print("[ok] save_json atomic kar diya")
print("Ab ye chalao:")
print("  /opt/bot/venv/bin/python -m py_compile core.py && systemctl restart bot")
