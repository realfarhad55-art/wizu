#!/usr/bin/env python3
"""MONAD_CHAIN_NOV30: add the Monad (MON) chain to WizardScan.

Adds the MONAD chain emoji (key "MONAD") to EVERY place a chain emoji is
used, with the colour-matched ID the owner made per X range:
  red 2-10x      5794026919435444232
  blue 11-20x    5796146000464716667
  orange 21-30x  5796183555658752108
  green 31-55x   5794211396870741689  (NOTE: identical to the HYPE green ID
                                      the owner sent; used as given, confirm
                                      if it is a copy-paste or intentional)
  purple 51-75x  5796427067419533129
  76-499x        5794374184721195819 (green+purple)
  golden 500-999x 5796146756378960026
  most shared    5796351944146559692
  record         5796364322242307290
  dip            NOT YET SENT by the owner (DIP_CHAIN_EMOJIS is skipped in
                 this patch; a one-line follow-up adds it when the ID comes)
Dropped call reuses the colour emojis (owner's words): red/blue/orange/
green/green-purple/golden themes get the matching colour ID. Details uses
the green-theme pack, so it gets the green ID.
Champion rank-up post is EXCLUDED (owner: its emojis are not ready yet).
Champion X video shows the chain as uppercased text from the call record,
so a Monad call renders "MONAD" once detection stores it.
DexScreener chainId for Monad is "monad" (verified 2026-11-30). Test token:
$MON, CA 0x3bd359C1119dA7Da1D913D1C4D2B7c461115433A, MC ~$3.49M.

Files edited (code + data):
  core.py         EMOJI_PACKS default/blue chain, X76_PACK chain,
                  DROPPED_CHAIN_EMOJIS x6 themes, HISTORY_CHAIN_EMOJIS,
                  TRENDING_PREMIUM_EMOJIS (green ID reused)
  most_shared.py  MS_EMO_CHAIN
  dropped_call.py DROP_DETAILS_CHAIN_EMOJIS (green ID)
  data/bot_config.json  x_emoji_packs custom packs chain dicts
    (21,30) orange, (31,50) green, (51,75) purple, (76,99)+(100,499) 76-499,
    (500,999) golden, (51,89)+(75,99) 76-499 (shadowed packs, completeness)
    (user-verified ranges: green 31-55, purple 51-75; config pack is (31,50))
  x_alert.py DIP_CHAIN_EMOJIS is SKIPPED (dip ID not sent yet).

Method: dict insertion by NAME (find the dict, insert before its closing
brace). Robust to emoji-ID value changes in the live file; only the dict
names and structure must match. All edits are computed in memory first;
if ANY edit fails, NOTHING is written. Backups are written per file.
Idempotent: marker MONAD_CHAIN_NOV30. GitHub code, repo wizu.
Run from /opt/bot (or pass the bot dir as argv[1]).
"""
import json
import os
import sys

MARKER = "MONAD_CHAIN_NOV30"
CHAIN = "MONAD"

RED = 5794026919435444232
BLUE = 5796146000464716667
ORANGE = 5796183555658752108
GREEN = 5794211396870741689
PURPLE = 5796427067419533129
MID = 5794374184721195819
GOLDEN = 5796146756378960026
MOSTSHARED = 5796351944146559692
RECORD = 5796364322242307290

# custom-pack (low, high) -> MONAD chain emoji id
CUSTOM_PACK_IDS = {
    (21, 30): ORANGE,
    (31, 50): GREEN,
    (51, 89): MID,
    (51, 75): PURPLE,
    (75, 99): MID,
    (76, 99): MID,
    (100, 499): MID,
    (500, 999): GOLDEN,
}


def _find_dict_span(lines, name):
    """Return (open_idx, close_idx) for `NAME = { ... }` in lines.
    Handles both `{` alone at end of line and `{` with entries after it."""
    import re
    pat = re.compile(r"^\s*" + re.escape(name) + r"\s*=\s*\{")
    for i, l in enumerate(lines):
        if pat.search(l):
            depth = 0
            for j in range(i, len(lines)):
                depth += lines[j].count("{") - lines[j].count("}")
                if depth == 0 and j > i:
                    return i, j
            return None
    return None


def _insert_into_dict(lines, name, key, value):
    """Insert `    "KEY": VALUE,` before the closing brace of dict NAME.
    Indent matches the last entry line. Returns new lines, or None if not
    found / already present."""
    span = _find_dict_span(lines, name)
    if span is None:
        return None
    oi, ci = span
    body = "".join(lines[oi:ci + 1])
    if '"%s"' % key in body:
        return lines  # already present: idempotent, no change
    ref = lines[ci - 1] if ci > oi else lines[oi]
    indent = ref[:len(ref) - len(ref.lstrip())] or "    "
    entry = '%s"%s": %s,\n' % (indent, key, value)
    return lines[:ci] + [entry] + lines[ci:]


def _insert_into_pack_chain(lines, pack_name, key, value):
    """In EMOJI_PACKS, find pack with "name": "pack_name", then insert into
    its "chain": { ... } dict. Returns new lines or None."""
    for i, l in enumerate(lines):
        if '"name": "%s"' % pack_name in l:
            for j in range(i, min(i + 40, len(lines))):
                if '"chain"' in lines[j] and "{" in lines[j]:
                    depth = 0
                    for k in range(j, len(lines)):
                        depth += lines[k].count("{") - lines[k].count("}")
                        if depth == 0 and k > j:
                            body = "".join(lines[j:k + 1])
                            if '"%s"' % key in body:
                                return lines
                            ref = lines[k - 1] if k > j else lines[j]
                            indent = ref[:len(ref) - len(ref.lstrip())] or "    "
                            entry = '%s"%s": %s,\n' % (indent, key, value)
                            return lines[:k] + [entry] + lines[k:]
                    return None
            return None
    return None


def _edit_code_file(path, edits):
    """edits: list of (kind, name, key, value). kind 'dict' or 'pack'."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        return text, []
    lines = text.splitlines(keepends=True)
    done = []
    for kind, name, key, value in edits:
        if kind == "dict":
            new = _insert_into_dict(lines, name, key, value)
        else:
            new = _insert_into_pack_chain(lines, name, key, value)
        if new is None:
            return None, [(name, "NOT FOUND")]
        if new is not lines:
            lines = new
        done.append(name)
    return "".join(lines), done


def _edit_config(path):
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    packs = cfg.get("x_emoji_packs", [])
    touched = []
    for r in packs:
        try:
            key = (int(r.get("low")), int(r.get("high")))
        except Exception:
            continue
        if key in CUSTOM_PACK_IDS:
            pack = r.setdefault("pack", {})
            chain = pack.setdefault("chain", {})
            if chain.get(CHAIN) != CUSTOM_PACK_IDS[key]:
                chain[CHAIN] = CUSTOM_PACK_IDS[key]
                touched.append(key)
    return cfg, touched


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "."
    core = os.path.join(base, "core.py")
    ms = os.path.join(base, "most_shared.py")
    drop = os.path.join(base, "dropped_call.py")
    cfgp = os.path.join(base, "data", "bot_config.json")

    # ---- compute all edits in memory first; abort if ANY fails ----
    results = {}

    core_edits = [
        ("pack", "default", CHAIN, RED),
        ("pack", "blue", CHAIN, BLUE),
        ("dict", "X76_PACK", CHAIN, MID),
        ("dict", "DROPPED_CHAIN_EMOJIS", CHAIN, GREEN),
        ("dict", "DROPPED_CHAIN_EMOJIS_GREEN_PURPLE", CHAIN, MID),
        ("dict", "DROPPED_CHAIN_EMOJIS_ORANGE", CHAIN, ORANGE),
        ("dict", "DROPPED_CHAIN_EMOJIS_RED", CHAIN, RED),
        ("dict", "DROPPED_CHAIN_EMOJIS_GOLDEN", CHAIN, GOLDEN),
        ("dict", "DROPPED_CHAIN_EMOJIS_BLUE", CHAIN, BLUE),
        ("dict", "HISTORY_CHAIN_EMOJIS", CHAIN, RECORD),
        ("dict", "TRENDING_PREMIUM_EMOJIS", CHAIN, GREEN),
    ]
    new_core, done_core = _edit_code_file(core, core_edits)
    if new_core is None:
        print("E-CORE FAILED: %s" % (done_core,))
        return 1
    results[core] = new_core

    new_ms, done_ms = _edit_code_file(ms, [("dict", "MS_EMO_CHAIN", CHAIN, MOSTSHARED)])
    if new_ms is None:
        print("E-MOSTSHARED FAILED: %s" % (done_ms,))
        return 1
    results[ms] = new_ms

    new_dr, done_dr = _edit_code_file(drop, [("dict", "DROP_DETAILS_CHAIN_EMOJIS", CHAIN, GREEN)])
    if new_dr is None:
        print("E-DROPPED FAILED: %s" % (done_dr,))
        return 1
    results[drop] = new_dr

    cfg = None
    touched = []
    if os.path.exists(cfgp):
        try:
            cfg, touched = _edit_config(cfgp)
        except Exception as e:
            print("E-CONFIG FAILED: %s" % (e,))
            return 1
    else:
        print("E-CONFIG FAILED: %s not found" % cfgp)
        return 1

    # ---- all good: back up and write ----
    for path, new_text in results.items():
        with open(path, encoding="utf-8") as f:
            old = f.read()
        if MARKER not in old:
            with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
                f.write(old)
            print("Backup: %s.bak_%s" % (path, MARKER))
            new_text = new_text + "\n# %s applied\n" % MARKER
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
    with open(cfgp, encoding="utf-8") as f:
        old_cfg = f.read()
    with open(cfgp + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(old_cfg)
    print("Backup: %s.bak_%s" % (cfgp, MARKER))
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("E1 OK core.py: %d dict(s)" % len(done_core))
    print("E2 OK most_shared.py: MS_EMO_CHAIN")
    print("E3 OK dropped_call.py: DROP_DETAILS_CHAIN_EMOJIS")
    print("E4 OK bot_config.json: %d custom pack(s) %s" % (len(touched), touched))
    print("NOTE: DIP_CHAIN_EMOJIS skipped (Monad dip ID not sent yet)")
    print("DONE %s" % MARKER)
    return 0


if __name__ == "__main__":
    sys.exit(main())
