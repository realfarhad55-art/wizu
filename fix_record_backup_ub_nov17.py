# Fix _get_ub in record_backup.py: the _PIECES share one namespace, so the
# userbot lives in globals() as userbot_client (same as _bn_ub does).
# The import-based lookup never worked. VPS-only one-time script.
P = "record_backup.py"
src = open(P, encoding="utf-8").read()
old = '''def _get_ub():
    """Return the wizu userbot client (same one most_shared / Binance use)."""
    try:
        from most_shared import _get_userbot as _ms_ub
        ub = _ms_ub()
        if ub is not None:
            return ub
    except Exception:
        pass
    try:
        import binance_trending as _bn
        ub = _bn._bn_ub()
        if ub is not None:
            return ub
    except Exception:
        pass
    return None'''
assert old in src, "anchor not found"
new = '''def _get_ub():
    """Return the wizu userbot client. All _PIECES share one namespace,
    so userbot_client is a global (same as binance _bn_ub)."""
    try:
        return globals().get("userbot_client")
    except Exception:
        return None'''
src = src.replace(old, new, 1)
open(P, "w", encoding="utf-8").write(src)
print("fixed _get_ub in record_backup.py")
print("verify with: python3 -c \"import py_compile; py_compile.compile('record_backup.py', doraise=True); print('OK')\"")
