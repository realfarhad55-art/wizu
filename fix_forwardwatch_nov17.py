# Forward Watch fix (Nov 17 2026) — two problems the user reported:
# 1. Alerts go to BOTH owners. Remove Mr_Fannn_C (2131647292, now named
#    Farhadog) — alerts go ONLY to @yowziuh (6018602211, userbot 1).
#    @Wizard_Scan is userbot 2; @yowziuh is userbot 1.
# 2. Alerts fire for channels REMOVED days ago. The counts come from
#    sent_milestones history, which keeps removed channels. Only check
#    channels CURRENTLY tracked (load_channels()).
# The flow stays as the user wants: alert comes to HIM first, and only
# if he taps Warn does the bot DM the KOL owner.
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "FWATCH_FIX_NOV17"
P = "forward_watch.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already fixed")
    raise SystemExit(0)

# 1) Recipients: only @yowziuh.
old = "                for oid in (6018602211, 2131647292):"
new = "                for oid in (6018602211,):  # only @yowziuh (userbot 1)"
assert old in src, "FW recipients anchor not found"
bak = P + ".bak_fwfix17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
src = src.replace(old, new, 1)
print("recipients fixed: alerts only to @yowziuh")

# 2) Only currently-tracked channels.
old2 = """        counts = _fw_alert_counts()
        st = _fw_state()"""
new2 = """        counts = _fw_alert_counts()
        # Only channels CURRENTLY tracked — removed channels keep their
        # old milestones in history, but must never alert again.
        try:
            _tracked = {str(c).lstrip("@").lower() for c in _core.load_channels()}
            counts = {ch: n for ch, n in counts.items() if ch in _tracked}
        except Exception:
            pass
        st = _fw_state()"""
assert old2 in src, "FW tracked-filter anchor not found"
src = src.replace(old2, new2, 1)
print("tracked-only filter added: removed channels will not alert")

src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("verify with: python3 -c \"import py_compile; py_compile.compile('forward_watch.py', doraise=True); print('OK')\"")
