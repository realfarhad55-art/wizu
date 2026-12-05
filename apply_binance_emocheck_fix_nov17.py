# Fix /bnemojicheck owner check (Nov 17): _is_owner takes the Update object,
# not a user id. The patch passed update.effective_user.id, so the check always
# returned False and the command never replied (dead).
# VPS-only one-time patch. Run from /opt/bot. Idempotent, marker BN_EMOCHECK_FIX_NOV17.
import sys

P = "binance_trending.py"
MARK = "BN_EMOCHECK_FIX_NOV17"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already applied, skipping")
    sys.exit(0)

old = "    if not _is_owner(update.effective_user.id):\n        return\n    _BN_EMOCHECK_WAIT.add(update.effective_user.id)"
assert src.count(old) == 1, "anchor"
new = (
    "    if not _is_owner(update):  # BN_EMOCHECK_FIX_NOV17\n"
    "        return\n"
    "    _BN_EMOCHECK_WAIT.add(update.effective_user.id)"
)
src = src.replace(old, new, 1)

open(P + ".bak_bn_emocheck_fix_nov17", "w", encoding="utf-8").write(open(P, encoding="utf-8").read())
open(P, "w", encoding="utf-8").write(src)
print("emocheck fix applied OK")
