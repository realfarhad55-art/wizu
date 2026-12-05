#!/usr/bin/env python3
"""Apply the live-entry guard to core.py (Nov 12 2026, one-time).

$JAGENT (BNB, @Flokiarmywhale): real call MC was 22K, but the bot locked
entry_mc=1384 (1.4K) from a stale/low live DexScreener read at detection
(entry_src='live'). The pre-post confirm and the 48s background confirm
both read the same stale DexScreener value, so the entry was never
corrected. Root cause: _confirm_mc_cross_check in core.py trusts
DexScreener outright for EVM (0x) addresses whenever it returns a real
MC, without consulting the Birdeye/GeckoTerminal alt sources (the
chain-ambiguity short-circuit). This patch adds a guarded cross-check:
when DexScreener returns a real MC for an EVM address, look for an
independent alt result for the SAME chain AND SAME symbol; if such an
alt has a real (non-FDV) MC more than 2x higher, return the alt instead
of the stale DexScreener value. A wrong-chain alt, a symbol-mismatched
alt, an FDV-only alt, or a lower/equal alt never overrides (fail
closed). Non-EVM (SOL) behavior and all other paths are untouched.

VPS-ONLY script, never GitHub. Run from /opt/bot (core.py in ./).
Creates core.py.bak_liveguard BEFORE writing (existing backup is kept,
never overwritten). Idempotent: a 2nd run prints [skip] and exits 0
without writing. Fail-safe: if the anchor text is not found exactly
once, exits 1 and writes nothing. Marker: # LIVE_ENTRY_GUARD_NOV12.
"""
import os
import shutil
import sys

MARKER = "LIVE_ENTRY_GUARD_NOV12"
TARGET = "core.py"
BACKUP_SUFFIX = ".bak_liveguard"

ANCHOR = '''    dex_mc = (dex_res or {}).get("mcap", 0) or 0
    dex_is_fdv = bool((dex_res or {}).get("_mc_is_fdv"))
    is_evm_ambiguous = ca.startswith("0x") and len(ca) in (42, 66)
    if is_evm_ambiguous:
        if dex_mc > 0 and not dex_is_fdv:'''

REPLACEMENT = '''    dex_mc = (dex_res or {}).get("mcap", 0) or 0
    dex_is_fdv = bool((dex_res or {}).get("_mc_is_fdv"))
    is_evm_ambiguous = ca.startswith("0x") and len(ca) in (42, 66)
    if is_evm_ambiguous:
        if dex_mc > 0 and not dex_is_fdv:
            # LIVE_ENTRY_GUARD_NOV12: DexScreener can still be stale/LOW for
            # a fresh EVM pair (e.g. $JAGENT locked 1.4K when the real call
            # MC was 22K). Before trusting its real MC outright, check the
            # independent alt sources for the SAME chain AND SAME symbol.
            # A wrong-chain alt (same 0x address, unrelated token) must
            # never inflate the entry, so both must match; otherwise the
            # DexScreener answer stands (fail closed).
            _dex_chain = (dex_res or {}).get("chain") or chain_guess
            _dex_sym = str((dex_res or {}).get("symbol") or "").strip().upper()
            _best_alt = None
            for _cand in (_alt_cands or []):
                _c_mc = (_cand or {}).get("mcap", 0) or 0
                if _c_mc <= 0 or bool((_cand or {}).get("_mc_is_fdv")):
                    continue  # only a real (non-FDV) alt may override
                if str((_cand or {}).get("chain") or "") != str(_dex_chain or ""):
                    continue  # wrong chain - unrelated token, ignore
                _c_sym = str((_cand or {}).get("symbol") or "").strip().upper()
                if not _dex_sym or not _c_sym or _c_sym != _dex_sym:
                    continue  # symbol must match on both sides
                if _best_alt is None or _c_mc > (_best_alt.get("mcap", 0) or 0):
                    _best_alt = _cand
            if _best_alt is not None:
                _alt_mc = (_best_alt.get("mcap", 0) or 0)
                if _alt_mc > dex_mc * 2:
                    logger.info(
                        f"Live-entry guard: DexScreener MC {fmt_mc(dex_mc)} looks stale "
                        f"vs {_best_alt.get('_source', 'alt')} {fmt_mc(_alt_mc)} "
                        f"(chain={_dex_chain} symbol={_dex_sym}) - using the higher read")
                    return _best_alt'''


def find_target():
    for cand in (TARGET, os.path.join("/opt/bot", TARGET)):
        if os.path.exists(cand):
            return cand
    return None


def main():
    path = find_target()
    if path is None:
        print("[FAIL] core.py not found (run from /opt/bot)")
        return 1
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    if MARKER in src:
        print("[skip] live-entry guard already applied - nothing to do")
        return 0
    if src.count(ANCHOR) != 1:
        print(f"[FAIL] anchor not found exactly once (count={src.count(ANCHOR)}) - nothing changed")
        return 1
    bak = path + BACKUP_SUFFIX
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print(f"[ok] backup: {bak}")
    new = src.replace(ANCHOR, REPLACEMENT, 1)
    tmp = path + ".tmp_liveguard"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, path)
    print("[done] live-entry guard applied to core.py")
    print("       EVM cross-check: same-chain + same-symbol real alt > 2x DexScreener wins")
    return 0


if __name__ == "__main__":
    sys.exit(main())
