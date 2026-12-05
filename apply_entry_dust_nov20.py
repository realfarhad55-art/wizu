#!/usr/bin/env python3
"""ENTRY_DUST_NOV20 — RH wrong-entry fix ($OWED: entry locked $3, real $31K).

VPS-ONLY one-time patch. Run from /opt/bot (or pass the bot dir as argv[1]).
Idempotent: re-running prints "already applied" and changes nothing.
Backs up each file to <file>.bak_entrydust_nov20 before editing.
Aborts WITHOUT changing anything if any anchor is missing or ambiguous.

What it fixes (root cause, proven from the live record):
  $OWED entry_mc=3.0, entry_src=live, entry_price=2.983e-09, hint=0.
  DexScreener returned the pool's pre-pump dust price as a REAL marketCap
  and the RH pre-post loop accepted two agreeing dust reads as "confirmed",
  because GeckoTerminal's correct price was ignored (its MC is FDV-flagged).
  Live MC ~3K then read as 3000/3 = 1000x on a token that was DUMPING.

Changes (3 files):
  1. core.py _confirm_mc_cross_check (EVM branch): if an independent alt
     source reports a price >2x away from DexScreener's price for the SAME
     chain+symbol, flag the read _price_stale instead of trusting it.
     Prices are supply-independent, so this works even when the alt only
     has an FDV MC. The alt MC is NOT substituted, only the flag is set.
  2. dropped_call.py: RH pre-post loop, non-RH pre-post loop and the 48s
     background _confirm_entry_mc task all refuse _price_stale reads as
     confirmations, so a dust entry stays unconfirmed and milestones stay
     gated until a settled read lands.
  3. x_alert.py upward candle correction: the 10x cap is bypassed for
     dust-scale entries (entry_mc <= 100), so an entry like $3 vs a $31K
     call-time candle can still be rescued. Normal entries keep the cap.
"""
import os
import py_compile
import shutil
import sys

MARKER = "ENTRY_DUST_NOV20"
BASE = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"

CORE_INSERT = '''            # ENTRY_DUST_NOV20 ($OWED: entry locked $3 while the token traded
            # at $31K): DexScreener can lag minutes behind on a fresh pair and
            # report the pre-pump dust price as a real MC. Prices are
            # comparable across sources without supply assumptions, so if an
            # independent alt source reports a price >2x away from the
            # DexScreener price for the SAME chain+symbol, the Dex read is
            # stale - flag it so callers treat it as unconfirmed instead of
            # locking it in as a confident entry. The alt MC is NOT
            # substituted here (it may be FDV-derived); only the flag is set.
            _dex_price = float((dex_res or {}).get("price", 0) or 0)
            for _cand in (_alt_cands or []):
                if str((_cand or {}).get("chain") or "") != str(_dex_chain or ""):
                    continue
                _c_sym = str((_cand or {}).get("symbol") or "").strip().upper()
                if not _dex_sym or not _c_sym or _c_sym != _dex_sym:
                    continue
                _c_price = float((_cand or {}).get("price", 0) or 0)
                if _dex_price > 0 and _c_price > 0 and max(_dex_price, _c_price) / min(_dex_price, _c_price) > 2:
                    logger.warning(
                        f"Dust-price guard: DexScreener price {_dex_price} disagrees "
                        f"with {_cand.get('_source', 'alt')} price {_c_price} "
                        f"(chain={_dex_chain} symbol={_dex_sym}) - flagging read stale")
                    _stale = dict(dex_res)
                    _stale["_price_stale"] = True
                    return _stale
'''

EDITS = [
    ("core.py", [
        (
            "            return dex_res  # real, chain-resolved circulating MC — trust it outright",
            CORE_INSERT + "            return dex_res  # real, chain-resolved circulating MC — trust it outright",
        ),
    ]),
    ("dropped_call.py", [
        (
            '                                        _real = _pre_cmc if (_pre_cmc > 0 and not (_pre_confirm or {}).get("_mc_is_fdv")) else 0.0',
            '                                        _real = _pre_cmc if (_pre_cmc > 0 and not (_pre_confirm or {}).get("_mc_is_fdv") and not (_pre_confirm or {}).get("_price_stale")) else 0.0  # ENTRY_DUST_NOV20',
        ),
        (
            '                                    if _pre_cmc > 0 and not (_pre_confirm or {}).get("_mc_is_fdv") and (',
            '                                    if _pre_cmc > 0 and not (_pre_confirm or {}).get("_mc_is_fdv") and not (_pre_confirm or {}).get("_price_stale") and (  # ENTRY_DUST_NOV20',
        ),
        (
            '                                        if _pm > 0 and not (_pc or {}).get("_mc_is_fdv"):',
            '                                        if _pm > 0 and not (_pc or {}).get("_mc_is_fdv") and not (_pc or {}).get("_price_stale"):  # ENTRY_DUST_NOV20',
        ),
        (
            '                                    if (_confirm or {}).get("mcap", 0) and not (_confirm or {}).get("_mc_is_fdv"):',
            '                                    if (_confirm or {}).get("mcap", 0) and not (_confirm or {}).get("_mc_is_fdv") and not (_confirm or {}).get("_price_stale"):  # ENTRY_DUST_NOV20',
        ),
    ]),
    ("x_alert.py", [
        (
            "                    and candle_entry <= entry_price * 10):",
            "                    and (candle_entry <= entry_price * 10 or entry_mc <= 100)):  # ENTRY_DUST_NOV20",
        ),
    ]),
]


def patch_file(fname, edits):
    path = os.path.join(BASE, fname)
    if not os.path.exists(path):
        print(f"[abort] {path} not found")
        return False
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    if MARKER in content:
        print(f"[skip] {fname} already applied")
        return True
    for old, _new in edits:
        n = content.count(old)
        if n != 1:
            print(f"[abort] {fname}: anchor found {n}x (need exactly 1): {old[:80]!r}")
            return False
    bak = path + ".bak_entrydust_nov20"
    shutil.copy2(path, bak)
    for old, new in edits:
        content = content.replace(old, new, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    try:
        py_compile.compile(path, doraise=True)
    except Exception as e:
        shutil.copy2(bak, path)
        print(f"[abort] {fname}: compile failed after patch, restored backup: {e}")
        return False
    print(f"[ok] {fname} patched ({len(edits)} edit(s), backup {os.path.basename(bak)})")
    return True


def main():
    ok = True
    for fname, edits in EDITS:
        if not patch_file(fname, edits):
            ok = False
    print("[done] ENTRY_DUST_NOV20 " + ("ALL OK" if ok else "FAILED - see aborts above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
