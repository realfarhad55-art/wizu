#!/usr/bin/env python3
"""PINKSALE_LIVE_DEC01 - PinkSale + CheesePad post fixes (user, Dec 1).

User report (screenshot, SOL PinkSale post): Min/Max Buy + Hardcap show
"N/A"; a live presale shows a start DATE instead of "is already live";
the 2nd grid column emojis drift (aagy pichy); the post must arrive in 10s.
CheesePad gets the same fixes (same grid / same live check / same N/A).

ROOT CAUSES (proven from the LIVE launchpad.py, 1,280,832 B):
 1. N/A: _lp_na returns the "No X" label ONLY when the key is in
    details["_none"] (confirmed absent). The SOL on-chain reader never sets
    _none and never reads min_buy/max_buy at all, so they always show "N/A".
    Fairlaunch hard_cap=0 -> also "N/A" instead of "No Hard Cap".
 2. LIVE: _ps_is_live is always False for SOL. The SOL reader stores
    start/end as "2026.08.22 12:00 (UTC)" strings, but _ps_epoch only parses
    epoch numbers, digit strings and ISO dates - that format fails, so the
    epoch is None and live falls back to "raised" (never set by SOL reader).
    Plus the live text said "is already live" - user wants
    "Presale/Fairlaunch is already live on pinksale" (English).
 3. ALIGNMENT: _ps_grid pads with invisible spaces using _ps_tw width
    estimates (Roboto/SF). Bold labels render wider than estimated on the
    user's font, so widths[j] is too small and the 2nd column drifts left.
 4. TIMING: fetch runs EVM -> SOL on-chain (12s + 3x15s timeouts) -> 3 API
    (8s each) -> page (10s) -> extras, all sequential. Any slow step pushes
    the post past 10s.

EDITS (launchpad.py):
 E1 _ps_epoch: strptime fallback for "%Y.%m.%d %H:%M (UTC)" (SOL dates).
 E2 _ps_sol_onchain_details: mark absent fields in _none (min/max/soft/hard).
 E3 Channel-post labels "No Min"->"No Min Buy", "No Max"->"No Max Buy" (x2 each).
 E4 Live text -> "is already live on pinksale" / "on cheesepad"
    (channel post + Details, PinkSale + CheesePad; function-scoped).
 E5 PinkSale Details default "N/A" -> "No Min Buy"/"No Max Buy"/"No Soft Cap"/"No Hard Cap".
    CheesePad channel custom "soft_cap ... N/A" -> "No Soft Cap".
 E6 _ps_tw: bold scale 1.0 -> 1.08 (grid alignment).
 E7 Timing: SOL RPC timeouts 12->5, 15->5; fetch deadline - if the on-chain
    read already took >5s, skip the slow API/page fallbacks and post.

Usage: python3 apply_pinksale_live_dec01.py launchpad.py
Then: systemctl restart bot.service
Idempotent (marker PINKSALE_LIVE_DEC01). Backup: launchpad.py.bak_PINKSALE_LIVE_DEC01
"""
import sys

MARKER = "PINKSALE_LIVE_DEC01"


def _func_range(s, func_name):
    """Return (start, end) of a top-level def func_name(...) body."""
    anchor = f"def {func_name}("
    i = s.find(anchor)
    if i < 0:
        return None
    j = s.find("\ndef ", i + 1)
    return (i, len(s) if j < 0 else j + 1)


def _replace_in_func(s, func_name, old, new, want=1):
    r = _func_range(s, func_name)
    if not r:
        print(f"FAILED: function {func_name} not found")
        return s, False
    a, b = r
    seg = s[a:b]
    n = seg.count(old)
    if n != want:
        print(f"FAILED: {func_name}: expected {want}x {old[:40]!r}, found {n}x")
        return s, False
    return s[:a] + seg.replace(old, new) + s[b:], True


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "launchpad.py"
    with open(path, encoding="utf-8") as f:
        orig = f.read()
    s = orig
    if MARKER in s:
        print(f"{MARKER} already applied - nothing to do.")
        return 0

    # ── E1: _ps_epoch parses SOL date strings ──
    old = '            elif txt:\n                n = datetime.fromisoformat(txt.replace("Z", "+00:00")).timestamp()'
    if s.count(old) != 1:
        print(f"E1 FAILED: epoch anchor count {s.count(old)} (want 1)")
        return 1
    new = ('            elif txt:\n'
           '                try:\n'
           '                    n = datetime.fromisoformat(txt.replace("Z", "+00:00")).timestamp()\n'
           '                except Exception:\n'
           '                    # PINKSALE_LIVE_DEC01: SOL on-chain dates are\n'
           '                    # "2026.08.22 12:00 (UTC)" - parse them as UTC too.\n'
           '                    n = None\n'
           '                    for _fmt in ("%Y.%m.%d %H:%M (UTC)", "%Y.%m.%d %H:%M"):\n'
           '                        try:\n'
           '                            _dt = datetime.strptime(txt, _fmt)\n'
           '                            n = (_dt - datetime(1970, 1, 1)).total_seconds()\n'
           '                            break\n'
           '                        except Exception:\n'
           '                            continue')
    s = s.replace(old, new)
    print("E1 OK (_ps_epoch parses SOL dates)")

    # ── E2: SOL reader marks absent fields in _none ──
    old = '            out["currency"] = "SOL"\n            return out'
    if s.count(old) != 1:
        print(f"E2 FAILED: SOL currency anchor count {s.count(old)} (want 1)")
        return 1
    new = ('            out["currency"] = "SOL"\n'
           '            # PINKSALE_LIVE_DEC01: mark fields the SOL pool layout\n'
           '            # never exposes, so the post says "No Min Buy" etc.\n'
           '            # instead of "N/A".\n'
           '            _none = []\n'
           '            if not out.get("min_buy"):\n'
           '                _none.append("min_buy")\n'
           '            if not out.get("max_buy"):\n'
           '                _none.append("max_buy")\n'
           '            if not out.get("soft_cap"):\n'
           '                _none.append("soft_cap")\n'
           '            if not out.get("hard_cap"):\n'
           '                _none.append("hard_cap")\n'
           '            if _none:\n'
           '                out["_none"] = _none\n'
           '            return out')
    s = s.replace(old, new)
    print("E2 OK (SOL reader marks absent fields)")

    # ── E3: channel-post labels "No Min" -> "No Min Buy", "No Max" -> "No Max Buy" ──
    for old_lbl, new_lbl, want in (
            ('_lp_na(details, "min_buy", "No Min")', '_lp_na(details, "min_buy", "No Min Buy")', 2),
            ('_lp_na(details, "max_buy", "No Max")', '_lp_na(details, "max_buy", "No Max Buy")', 2)):
        n = s.count(old_lbl)
        if n != want:
            print(f"E3 FAILED: {old_lbl[:30]!r} count {n} (want {want})")
            return 1
        s = s.replace(old_lbl, new_lbl)
    print("E3 OK (labels No Min Buy / No Max Buy)")

    # ── E4: live text, function-scoped (strings repeat across functions) ──
    jobs = [
        ("build_pinksale_post", '(kind + " is live")', '(kind + " is already live on pinksale")', 1),
        ("build_pinksale_post", "(kind + ' is already live')", "(kind + ' is already live on pinksale')", 1),
        ("build_cheesepad_post", '(kind + " is already live")', '(kind + " is already live on cheesepad")', 1),
        ("build_cheesepad_post", "(kind + ' is already live')", "(kind + ' is already live on cheesepad')", 1),
        ("build_ps_details_text", '(f"{kind_now} is live")', '(f"{kind_now} is already live on pinksale")', 1),
        ("build_cp_details_text", '(kind + " is live")', '(kind + " is already live on cheesepad")', 1),
    ]
    for func, old_t, new_t, want in jobs:
        s, ok = _replace_in_func(s, func, old_t, new_t, want)
        if not ok:
            print("E4 FAILED")
            return 1
    print("E4 OK (live text on pinksale / on cheesepad)")

    # ── E5a: PinkSale Details default "N/A" -> "No X" ──
    old = ('    mnb  = _ps_amount(d.get("min_buy"), chain) or "N/A"\n'
           '    mxb  = _ps_amount(d.get("max_buy"), chain) or "N/A"\n'
           '    soft = _ps_amount(d.get("soft_cap"), chain) or "N/A"\n'
           '    hard = _ps_amount(d.get("hard_cap"), chain) or "N/A"')
    if s.count(old) != 1:
        print(f"E5a FAILED: PS Details N/A block count {s.count(old)} (want 1)")
        return 1
    new = ('    mnb  = _ps_amount(d.get("min_buy"), chain) or "No Min Buy"\n'
           '    mxb  = _ps_amount(d.get("max_buy"), chain) or "No Max Buy"\n'
           '    soft = _ps_amount(d.get("soft_cap"), chain) or "No Soft Cap"\n'
           '    hard = _ps_amount(d.get("hard_cap"), chain) or "No Hard Cap"')
    s = s.replace(old, new)
    print("E5a OK (PinkSale Details No X)")

    # ── E5b: CheesePad channel custom soft_cap "N/A" -> "No Soft Cap" ──
    old = '"soft_cap": soft or "N/A", "hard_cap": hard or "No Hard Cap",'
    if s.count(old) != 1:
        print(f"E5b FAILED: CP custom soft_cap count {s.count(old)} (want 1)")
        return 1
    s = s.replace(old, '"soft_cap": soft or "No Soft Cap", "hard_cap": hard or "No Hard Cap",')
    print("E5b OK (CheesePad custom soft_cap)")

    # ── E6: grid alignment - bold labels render wider than estimated ──
    old = "    return w if bold else int(w * 0.96)"
    if s.count(old) != 1:
        print(f"E6 FAILED: _ps_tw return count {s.count(old)} (want 1)")
        return 1
    s = s.replace(old,
                  "    # PINKSALE_LIVE_DEC01: bold labels render wider than the estimate\n"
                  "    # on the user's font, so the 2nd grid column drifted left.\n"
                  "    return int(w * 1.08) if bold else int(w * 0.96)")
    print("E6 OK (bold width scale 1.08)")

    # ── E7a: SOL RPC timeouts 12 -> 5, 15 -> 5 ──
    old = '"params": [addr, {"encoding": "base64"}]}, timeout=12)'
    if s.count(old) != 1:
        print(f"E7a FAILED: getAccountInfo timeout count {s.count(old)} (want 1)")
        return 1
    s = s.replace(old, '"params": [addr, {"encoding": "base64"}]}, timeout=5)')
    old = '"params": [_pubs, {"encoding": "jsonParsed"}]}, timeout=15)'
    if s.count(old) != 1:
        print(f"E7a FAILED: getMultipleAccounts timeout count {s.count(old)} (want 1)")
        return 1
    s = s.replace(old, '"params": [_pubs, {"encoding": "jsonParsed"}]}, timeout=5)')
    print("E7a OK (SOL RPC timeouts 5s)")

    # ── E7b: fetch deadline - skip slow API/page fallbacks after 5s ──
    old = ('def fetch_launchpad_details_sync(info: dict, post_text: str = "") -> dict:\n'
           '    """Best-effort sale details.\n'
           '    Order: on-chain contract → platform API → page HTML → KOL post text."""\n'
           '    out = {}')
    if s.count(old) != 1:
        print(f"E7b FAILED: fetch head count {s.count(old)} (want 1)")
        return 1
    new = (old + '\n    _t0 = time.time()  # PINKSALE_LIVE_DEC01: 10s post budget')
    s = s.replace(old, new)
    old = '    for url_tpl in _LP_API_CANDIDATES.get(info.get("platform", ""), []):'
    if s.count(old) != 1:
        print(f"E7b FAILED: API loop count {s.count(old)} (want 1)")
        return 1
    new = ('    # PINKSALE_LIVE_DEC01: if the on-chain read already ate most of the\n'
           '    # 10s budget, skip the slow API/page fallbacks and post what we have.\n'
           '    if time.time() - _t0 > 5:\n'
           '        _lp_sanity_amounts(out)\n'
           '        return out\n\n' + old)
    s = s.replace(old, new)
    print("E7b OK (fetch deadline 5s)")

    assert MARKER not in orig
    assert "is already live on pinksale" in s
    assert "is already live on cheesepad" in s
    with open(path + ".bak_" + MARKER, "w", encoding="utf-8") as f:
        f.write(orig)
    print(f"Backup: {path}.bak_{MARKER}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    print(f"DONE {MARKER}: 10 edit(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
