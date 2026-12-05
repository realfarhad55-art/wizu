#!/usr/bin/env python3
# apply_rankup_dedup_nov20.py -- VPS ONLY, one-time, never GitHub.
# Owner (2026-11-20): champion rank-up posts spam when a channel bounces
# between ranks. New rule: ranks 2-5 alert ONCE per champion stint; rank 1
# alerts EVERY time it is reached; when a channel leaves the top 10
# (points fall below 100) its record resets, so a fresh stint alerts at
# 5/4/3/2 again, once each. Ranks 6-10 new-champion entries are unchanged.
# Files: /opt/bot/champion_rankup.py only.
# Fail-safe: every anchor must match exactly once or NOTHING is written.
# Idempotent: second run prints [skip] (marker already present).
# Anchors are in regions the Nov 17 patches did NOT touch (state save,
# detection, job). Copy/titles/video code is untouched.
import os, sys, py_compile

MARKER = "RANKUP_DEDUP_NOV20"
BASE = os.environ.get("RANKUP_PATCH_BASE", "/opt/bot")

NEW_FUNCS = '''# --- Per-stint rank-up dedup (RANKUP_DEDUP_NOV20) ---
# Rule (user, 2026-11-20): ranks 2-5 alert ONCE per champion stint. Once a
# rank's alert has fired, it never fires again in the same stint, even if
# the channel drops and climbs back to that rank. Rank 1 alerts EVERY time
# it is reached (no dedup). When a channel leaves the top 10 (points fall
# below 100), its record is wiped, so a fresh stint alerts at 5/4/3/2
# again, once each. Ranks 6-10 new-champion entries are untouched.
# State file: data/rankup_alerted.json, {channel_lower: [ranks]}.
# Only successful posts are marked (a failed post retries next run, same
# as the stored-rank failure rule). A skipped event still advances the
# stored rank (via _rankup_next_state) so the job does not re-detect it
# every 20s.

RANKUP_ALERTED_FILE = "rankup_alerted.json"  # data/rankup_alerted.json on VPS


def _rankup_alerted_path():
    dp = _g("_dp")
    if callable(dp):
        try:
            return dp(RANKUP_ALERTED_FILE)
        except Exception:
            pass
    data_dir = _g("DATA_DIR") or "."
    return os.path.join(str(data_dir), RANKUP_ALERTED_FILE)


def _rankup_load_alerted():
    """Return {channel_lower: [ranks alerted in the current stint]}.
    Only ranks 2-5 are ever stored (rank 1 is never deduped). A missing
    or corrupt file returns {} (fresh stint for everyone)."""
    path = _rankup_alerted_path()
    if not os.path.exists(path):
        return {}
    load = _g("load_json")
    try:
        if callable(load):
            data = load(path, {})
        else:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
    except Exception as e:
        _rankup_log.warning(f"Rank-up: alerted file unreadable, starting fresh: {e}")
        return {}
    out = {}
    try:
        for k, v in dict(data or {}).items():
            ranks = sorted({int(r) for r in (v or []) if 2 <= int(r) <= 5})
            if ranks:
                out[str(k).lower()] = ranks
    except Exception:
        return {}
    return out


def _rankup_save_alerted(alerted):
    """Atomic when the bot's save_json is available (same fix as core.py)."""
    path = _rankup_alerted_path()
    clean = {}
    for k, v in dict(alerted or {}).items():
        ranks = sorted({int(r) for r in (v or []) if 2 <= int(r) <= 5})
        if ranks:
            clean[str(k).lower()] = ranks
    save = _g("save_json")
    try:
        if callable(save):
            save(path, clean)
        else:
            tmp = f"{path}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(clean, f, indent=2, ensure_ascii=False)
            os.replace(tmp, path)
    except Exception as e:
        _rankup_log.warning(f"Rank-up: alerted save failed {path}: {e}")


def _rankup_filter_events(events, alerted):
    """Dedup top-5 rank-up events per champion stint (pure, unit-tested).
    Rank 1 always passes (alerts every time). Ranks 2-5 pass only if
    that rank has not alerted yet in this stint. Rank 6-10 events (new
    champions) pass untouched. Returns (kept, skipped)."""
    kept, skipped = [], []
    for ev in (events or []):
        try:
            nr = int(ev.get("new_rank"))
        except (TypeError, ValueError):
            kept.append(ev)
            continue
        if nr == 1:
            kept.append(ev)
        elif 2 <= nr <= 5:
            key = str(ev.get("channel", "")).lstrip("@").strip().lower()
            if nr in (alerted or {}).get(key, []):
                skipped.append(ev)
            else:
                kept.append(ev)
        else:
            kept.append(ev)
    return kept, skipped


def _rankup_mark_alerted(alerted, ok_events):
    """Record ranks 2-5 that just posted successfully. Rank 1 is never
    recorded (it always alerts). Returns the updated dict."""
    out = {str(k).lower(): sorted({int(r) for r in (v or []) if 2 <= int(r) <= 5})
           for k, v in dict(alerted or {}).items()}
    for ev in (ok_events or []):
        try:
            nr = int(ev.get("new_rank"))
        except (TypeError, ValueError):
            continue
        if 2 <= nr <= 5:
            key = str(ev.get("channel", "")).lstrip("@").strip().lower()
            ranks = set(out.get(key, []))
            ranks.add(nr)
            out[key] = sorted(ranks)
    return out


def _rankup_prune_alerted(alerted, current_top10):
    """Drop alerted records for channels no longer in the top 10 (they
    left Champions, so the next stint starts fresh). Also sanitizes
    stored ranks to 2-5 and drops empty lists. Returns
    (pruned_dict, removed_keys)."""
    keep = {str(c or "").lstrip("@").strip().lower()
            for c in (current_top10 or [])}
    pruned = {}
    removed = []
    for k, v in dict(alerted or {}).items():
        key = str(k).lower()
        if key in keep:
            ranks = sorted({int(r) for r in (v or []) if 2 <= int(r) <= 5})
            if ranks:
                pruned[key] = ranks
        else:
            removed.append(key)
    return pruned, removed'''

EDITS = [
# (file, anchor, replacement, probe) — probe is a string that exists ONLY
# after this edit is applied. Edits 1 and 2 INSERT code after an anchor
# that stays in the file, so the old "anchor absent = applied" test does
# not work for them; the probe is the applied test instead.
("champion_rankup.py",
'''    except Exception as e:
        _rankup_log.warning(f"🏆 Rank-up: state save failed {path}: {e}")''',
'''    except Exception as e:
        _rankup_log.warning(f"🏆 Rank-up: state save failed {path}: {e}")


''' + NEW_FUNCS,
"RANKUP_ALERTED_FILE"),

("champion_rankup.py",
'''        events = _rankup_detect_changes(old, names)
        events += _rankup_detect_new_champions(old, names10)''',
'''        events = _rankup_detect_changes(old, names)
        events += _rankup_detect_new_champions(old, names10)
        # RANKUP_DEDUP_NOV20: per-stint dedup for top-5 ranks. Rank 1
        # always posts; ranks 2-5 post once per stint; ranks 6-10
        # new-champion entries are never filtered. Leavers reset.
        alerted = _rankup_load_alerted()
        alerted, _removed = _rankup_prune_alerted(alerted, names10)
        for _key in _removed:
            _rankup_log.info(
                f"Rank-up: @{_key} left Champions, alerted record reset")
        events, skipped = _rankup_filter_events(events, alerted)
        for _ev in skipped:
            _rankup_log.info(
                f"Rank-up: @{_ev['channel']} -> #{_ev['new_rank']} already "
                "alerted this stint, skipping")''',
"alerted = _rankup_load_alerted()"),

("champion_rankup.py",
'''        if not events:
            # Still persist: ranks may have worsened / leavers dropped.
            _rankup_save_ranks(_rankup_next_state(old, names10, []))
            return''',
'''        if not events:
            # Still persist: ranks may have worsened / leavers dropped.
            # Skipped events count as done for state (no re-detect spam).
            _rankup_save_ranks(_rankup_next_state(old, names10, skipped))
            _rankup_save_alerted(alerted)
            return''',
"_rankup_next_state(old, names10, skipped)"),

("champion_rankup.py",
'''        _rankup_save_ranks(_rankup_next_state(old, names10, ok_events))''',
'''        # Skipped events count as done for state (no re-detect spam);
        # only actually-posted ranks 2-5 are marked as alerted.
        _rankup_save_ranks(_rankup_next_state(old, names10,
                                              ok_events + skipped))
        alerted = _rankup_mark_alerted(alerted, ok_events)
        _rankup_save_alerted(alerted)''',
"_rankup_mark_alerted(alerted, ok_events)"),
]

def main():
    by_file = {}
    for fname, anchor, repl, probe in EDITS:
        path = os.path.join(BASE, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            print(f"[fail] cannot read {path}: {e}")
            return 1
        if probe in text:
            print(f"[skip] {fname}: already applied (probe present).")
            continue
        n = text.count(anchor)
        if n != 1:
            print(f"[fail] anchor found {n}x in {fname} (need exactly 1x). Aborting - nothing written.")
            return 1
        by_file.setdefault(path, (text, []))[1].append((anchor, repl))
    if not by_file:
        print("[ok] all edits already applied.")
        return 0
    for path, (text, edits) in by_file.items():
        bak = path + ".bak_dedup_nov20"
        new_text = text
        for anchor, repl in edits:
            new_text = new_text.replace(anchor, repl, 1)
        try:
            with open(bak, "w", encoding="utf-8") as f:
                f.write(text)
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_text)
            py_compile.compile(path, doraise=True)
        except Exception as e:
            print(f"[fail] {path}: {e} - restoring backup.")
            try:
                with open(bak, "r", encoding="utf-8") as f:
                    orig = f.read()
                with open(path, "w", encoding="utf-8") as f:
                    f.write(orig)
            except Exception:
                pass
            return 1
        print(f"[ok] {os.path.basename(path)} patched ({len(edits)} edits, backup {os.path.basename(bak)}).")
    print("[ok] RANKUP_DEDUP_NOV20 applied. Restart the bot to take effect.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
