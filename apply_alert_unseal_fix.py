#!/usr/bin/env python3
"""VPS-ONLY patch: fix the "sealed milestone, lost alert" bug in x_alert.py.

ROOT CAUSE (VPS logs, Nov 10 19:23 PKT):
  $DACITYCOIN (PumpWatch1 champion) 2x alert was attempted 3 times, each
  timed out at 80s (RT_SEND_TIMEOUT_SECONDS=80): "rt_worker milestone send
  timeout (80s) - re-queued (try 1/2)", "(try 2/2)", then "milestone send
  hard-timeout (80s) x3 - giving up on this item". Same for AudaCity.
  Champion alerts build a video (~52s render) + upload it (up to 30s userbot
  media timeout) = ~82s > 80s. The race sits right at the boundary.
  The FATAL flaw: the monitoring job seals the milestone in sent_milestones
  BEFORE the send is attempted ("SEAL IMMEDIATELY" in check_one). When the
  RT worker gives up after all retries, the milestone stays sealed forever:
  the record shows 2x but no post ever goes out.

FIX (3 edits, all in x_alert.py):
  1. Timeout floor: RT_SEND_TIMEOUT_SECONDS floor raised from
     USERBOT_MEDIA_TIMEOUT_SECONDS + 20 to + 130, so the effective timeout
     becomes 160s (covers ~52s video render + 30s upload + headroom).
     .env can still raise it higher (user also sets RT_SEND_TIMEOUT_SECONDS=180).
  2. send_alert() returned False give-up path: after retries are exhausted,
     REMOVE the milestone from sent_milestones (unless parked in
     pending_media_alerts), so the monitoring job re-detects it next tick
     and re-queues the alert.
  3. asyncio.TimeoutError give-up path: same unseal for kind == "milestone"
     (dropped calls have no milestone; parked media is never unsealed).
  Stale drops (age > RT_MAX_QUEUE_AGE_SECONDS) are NOT touched: that drop
  is intentional (token moved on / rugged).

VPS ONLY - never upload to GitHub. Idempotent ([skip] on 2nd run).
Fail-safe: any anchor mismatch -> exit 1, nothing written.
Backup: x_alert.py.bak_unseal
"""
import os
import sys

MARKER = "ALERT_UNSEAL_FIX_NOV10"
TARGET = "x_alert.py"
BACKUP = "x_alert.py.bak_unseal"

# --- Edit 1: timeout floor (champion video render + upload headroom) --------
OLD_FLOOR = (
    "# Outer rt_worker timeout is limit se chhota nahi hona chahiye warna poora\n"
    "# send beech mein cancel ho jata hai.\n"
    "RT_SEND_TIMEOUT_SECONDS = max(RT_SEND_TIMEOUT_SECONDS, int(USERBOT_MEDIA_TIMEOUT_SECONDS) + 20)"
)
NEW_FLOOR = (
    "# Outer rt_worker timeout is limit se chhota nahi hona chahiye warna poora\n"
    "# send beech mein cancel ho jata hai.\n"
    "# UNSEAL FIX (2026-11-10, $DACITYCOIN): champion alert = ~52s video render\n"
    "# + 30s userbot media upload = ~82s, jo purane 80s timeout se zyada tha.\n"
    "# Floor 130 rakha hai taake effective timeout 160s ho (52 + 30 + headroom).\n"
    "# .env me RT_SEND_TIMEOUT_SECONDS=180 set karne se wo aur bhi upar jayega.\n"
    "RT_SEND_TIMEOUT_SECONDS = max(RT_SEND_TIMEOUT_SECONDS, int(USERBOT_MEDIA_TIMEOUT_SECONDS) + 130)  # ALERT_UNSEAL_FIX_NOV10"
)

# --- Edit 2: unseal on send_alert() False give-up ---------------------------
# Anchor: the owner-DM block at the end of the retries-exhausted else-branch.
OLD_FALSE_GIVEUP = (
    "                        if OWNER_ID and not _held:\n"
    "                            try:\n"
    "                                asyncio.create_task(bot.send_message(\n"
    "                                    OWNER_ID,\n"
    "                                    f\"⚠️ <b>Milestone alert permanently failed</b> after \"\n"
    "                                    f\"{tries} tries: <b>{ms}X</b> for {data.get('symbol','?')} \"\n"
    "                                    f\"@{data.get('channel','?')}.\\n\"\n"
    "                                    f\"Check: bot admin rights in {TARGET_CHANNEL}, userbot \"\n"
    "                                    f\"session (/userbotlogin), or Telegram flood-wait.\",\n"
    "                                    parse_mode=\"HTML\"))\n"
    "                            except Exception:\n"
    "                                pass\n"
)
NEW_FALSE_GIVEUP = OLD_FALSE_GIVEUP + (
    "                        # UNSEAL FIX (2026-11-10, $DACITYCOIN): monitoring job ne\n"
    "                        # milestone ko send se PEHLE hi sent_milestones me seal kar\n"
    "                        # diya tha. Agar har retry fail ho jaye to seal hata do\n"
    "                        # taake monitoring job agle tick par milestone dobara detect\n"
    "                        # kare aur alert dobara queue ho. Parked media alerts ko\n"
    "                        # NAHI chhedna: pending_media_job unhe har 15s retry karta hai.\n"
    "                        if not _held:  # ALERT_UNSEAL_FIX_NOV10\n"
    "                            try:\n"
    "                                sent_milestones.get(call_key, set()).discard(ms)\n"
    "                                _save_milestones()\n"
    "                                logger.warning(\n"
    "                                    f\"🔓 unsealed {ms}X {call_key} — will be re-detected \"\n"
    "                                    f\"and re-queued\")\n"
    "                            except Exception as _e_un:\n"
    "                                logger.warning(f\"unseal failed {ms}X {call_key}: {_e_un}\")\n"
)

# --- Edit 3: unseal on asyncio.TimeoutError give-up -------------------------
OLD_TIMEOUT_GIVEUP = (
    "            else:\n"
    "                logger.error(\n"
    "                    f\"⏱️ rt_worker {kind} send hard-timeout ({RT_SEND_TIMEOUT_SECONDS}s) x{tries} — \"\n"
    "                    f\"giving up on this item: {data.get('symbol','?')} @{data.get('channel','?')}\")\n"
)
NEW_TIMEOUT_GIVEUP = OLD_TIMEOUT_GIVEUP + (
    "                # UNSEAL FIX (2026-11-10, $DACITYCOIN): timeout path me bhi\n"
    "                # seal hata do (sirf milestone kind ke liye; dropped calls\n"
    "                # ka koi milestone nahi hota, parked media ko nahi chhedna).\n"
    "                if kind == \"milestone\":  # ALERT_UNSEAL_FIX_NOV10\n"
    "                    try:\n"
    "                        _held_to = ms in (pending_media_alerts.get(call_key, set()) or set())\n"
    "                    except Exception:\n"
    "                        _held_to = False\n"
    "                    if not _held_to:\n"
    "                        try:\n"
    "                            sent_milestones.get(call_key, set()).discard(ms)\n"
    "                            _save_milestones()\n"
    "                            logger.warning(\n"
    "                                f\"🔓 unsealed {ms}X {call_key} — will be re-detected \"\n"
    "                                f\"and re-queued\")\n"
    "                        except Exception as _e_un:\n"
    "                            logger.warning(f\"unseal failed {ms}X {call_key}: {_e_un}\")\n"
)

EDITS = [
    ("timeout floor (+20 -> +130)", OLD_FLOOR, NEW_FLOOR),
    ("unseal on send_alert() False give-up", OLD_FALSE_GIVEUP, NEW_FALSE_GIVEUP),
    ("unseal on TimeoutError give-up", OLD_TIMEOUT_GIVEUP, NEW_TIMEOUT_GIVEUP),
]


def main():
    if not os.path.isfile(TARGET):
        print(f"[FAIL] {TARGET} not found (run from /opt/bot)")
        return 1
    src = open(TARGET, encoding="utf-8").read()

    if MARKER in src:
        print(f"[skip] {TARGET} already has {MARKER} — nothing to do")
        return 0

    for name, old, _new in EDITS:
        if old not in src:
            print(f"[FAIL] anchor not found: {name}")
            print("       File unchanged. Check the x_alert.py version on this VPS.")
            return 1

    # All anchors present — backup once, then apply.
    if not os.path.isfile(BACKUP):
        with open(BACKUP, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"[ok] backup: {BACKUP}")
    else:
        print(f"[ok] backup already exists: {BACKUP}")

    for name, old, new in EDITS:
        src = src.replace(old, new, 1)
        print(f"[ok] x_alert.py: {name}")

    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"[done] {MARKER} applied to {TARGET} — restart bot to activate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
