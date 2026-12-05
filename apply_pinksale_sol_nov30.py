#!/usr/bin/env python3
"""PINKSALE_SOL_ONCHAIN_NOV30 - Solana PinkSale details from the pool account.

PROBLEM: PinkSale SOL tokens got NO Details (no HC, no SF, nothing).
- EVM on-chain reader returns {} for SOL (non-EVM).
- PinkSale API (api.pinksale.finance) returns 403 Cloudflare.
- PinkSale page via requests.get is Cloudflare-blocked too.

FIX: read the PinkSale Solana pool account directly over Solana RPC
(getAccountInfo). Verified against VI Stars Network (GTAVI) fairlaunch,
pool k53jQoM9RMyU83c8YZGQAWUBWsoR6oMHpghE7TcMXgS:
  owner (program) = Pinks8fXRcJ8EpNjK4vCf7saJ5hFeP9zRXGPwZrTukQ
  270: start_time (u64 LE unix)   278: end_time (u64 LE unix)
  286: hard_cap (u64 LE lamports; 0 = fairlaunch, no hard cap)
  302: soft_cap (u64 LE lamports)
  310: tokens_for_presale (u64 LE raw)
  326: liquidity_percent (u8)
Tokens for liquidity = tokens_presale * liquidity_pct / 100 (derived).
Token decimals: discovered from the token mint (getMultipleAccounts over
candidate pubkeys in the pool account); if the mint is not found the token
count is left out rather than shown wrong - caps/times/liquidity are exact.

Usage: python3 apply_pinksale_sol_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker PINKSALE_SOL_ONCHAIN_NOV30).
Backup: launchpad.py.bak_PINKSALE_SOL_ONCHAIN_NOV30
"""
import sys, os, shutil

MARKER = "PINKSALE_SOL_ONCHAIN_NOV30"

FUNC = '''
# ── Solana PinkSale on-chain reader (PINKSALE_SOL_ONCHAIN_NOV30) ─────────────
# PinkSale's API + website are Cloudflare-blocked and the EVM on-chain reader
# returns {} for SOL, so the pool account itself is the source. Layout verified
# against VI Stars Network (GTAVI) fairlaunch, pool
# k53jQoM9RMyU83c8YZGQAWUBWsoR6oMHpghE7TcMXgS (SoftCap 10 SOL, 350M presale,
# 31% liq, 2026-08-22 12:00 -> 2026-08-25 17:00 UTC).
_PS_SOL_PROGRAM = "Pinks8fXRcJ8EpNjK4vCf7saJ5hFeP9zRXGPwZrTukQ"
_PS_SOL_RPCS = ["https://api.mainnet-beta.solana.com"]
_PS_SOL_TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"

def _ps_sol_onchain_details(info: dict) -> dict:
    """Solana PinkSale pool details from the pool account. Returns {} if the
    pool is not a PinkSale Solana pool or the read fails."""
    if (info.get("platform") or "") != "PinkSale":
        return {}
    if (info.get("chain") or "").upper() not in ("SOL", "SOLANA"):
        return {}
    addr = info.get("address", "")
    if not addr or addr.startswith("0x"):
        return {}
    out = {}
    for rpc in _PS_SOL_RPCS:
        try:
            r = requests.post(rpc, json={"jsonrpc": "2.0", "id": 1,
                "method": "getAccountInfo",
                "params": [addr, {"encoding": "base64"}]}, timeout=12)
            val = (r.json().get("result") or {}).get("value")
            if not val:
                continue
            if val.get("owner") != _PS_SOL_PROGRAM:
                logger.warning(f"PinkSale SOL pool owner mismatch for {addr}: {val.get('owner')}")
                return {}
            raw = base64.b64decode((val.get("data") or [""])[0])
            if len(raw) < 330:
                return {}
            def _u64(o):
                return int.from_bytes(raw[o:o + 8], "little")
            start_ts, end_ts = _u64(270), _u64(278)
            hard_lam, soft_lam = _u64(286), _u64(302)
            tokens_raw = _u64(310)
            liq_pct = raw[326]
            if start_ts:
                out["start_time"] = time.strftime("%Y.%m.%d %H:%M (UTC)", time.gmtime(start_ts))
            if end_ts:
                out["end_time"] = time.strftime("%Y.%m.%d %H:%M (UTC)", time.gmtime(end_ts))
            if soft_lam:
                out["soft_cap"] = soft_lam / 1e9
            if hard_lam:
                out["hard_cap"] = hard_lam / 1e9
            out["sale_type"] = "Fairlaunch" if not hard_lam else "Presale"
            if liq_pct:
                out["liquidity"] = f"{liq_pct}%"
            # Token decimals: find the mint among the pubkeys stored in the
            # pool account, then read its decimals. The mint sits at offset
            # 142 for the GTAVI fairlaunch, but the layout can differ, so
            # scan the header region (offsets 0-270) in batched RPC calls.
            # Skip the wrapped-SOL mint (So1111...) which is also stored.
            dec = None
            try:
                _ALPHA = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
                def _b58(b):
                    n = int.from_bytes(b, "big")
                    s = ""
                    while n > 0:
                        n, rem = divmod(n, 58)
                        s = _ALPHA[rem] + s
                    pad = 0
                    for c in b:
                        if c == 0:
                            pad += 1
                        else:
                            break
                    return "1" * pad + s
                _WSOL = "So11111111111111111111111111111111111111112"
                _offs = list(range(0, 271))
                for _i in range(0, len(_offs), 100):
                    _batch = _offs[_i:_i + 100]
                    _pubs = [_b58(raw[o:o + 32]) for o in _batch]
                    rr = requests.post(rpc, json={"jsonrpc": "2.0", "id": 1,
                        "method": "getMultipleAccounts",
                        "params": [_pubs, {"encoding": "jsonParsed"}]}, timeout=15)
                    for _o, _p, v in zip(_batch, _pubs, (rr.json().get("result") or {}).get("value") or []):
                        if not v or _p == _WSOL:
                            continue
                        if v.get("owner") != _PS_SOL_TOKEN_PROGRAM:
                            continue
                        parsed = (v.get("data") or {}).get("parsed") or {}
                        if parsed.get("type") == "mint":
                            dec = (parsed.get("info") or {}).get("decimals")
                            break
                    if dec is not None:
                        break
            except Exception:
                dec = None
            if tokens_raw and dec is not None:
                out["tokens_presale"] = tokens_raw / (10 ** int(dec))
                if liq_pct:
                    out["tokens_liquidity"] = out["tokens_presale"] * liq_pct / 100
            out["currency"] = "SOL"
            return out
        except Exception as e:
            logger.warning(f"PinkSale SOL on-chain read failed ({rpc}): {e}")
            continue
    return out

'''

OLD_HOOK = '''    out = {}
    addr  = info.get("address", "")
    chain = info.get("chain", "")
    try:
        out.update({k: v for k, v in (_ps_onchain_details(info) or {}).items() if v not in (None, "")})
    except Exception as e:
        logger.warning(f"on-chain sale read failed: {e}")'''

NEW_HOOK = '''    out = {}
    addr  = info.get("address", "")
    chain = info.get("chain", "")
    try:
        out.update({k: v for k, v in (_ps_onchain_details(info) or {}).items() if v not in (None, "")})
    except Exception as e:
        logger.warning(f"on-chain sale read failed: {e}")

    # PINKSALE_SOL_ONCHAIN_NOV30: Solana PinkSale pools have no EVM contract
    # and the API/page are Cloudflare-blocked, so read the pool account.
    if info.get("platform") == "PinkSale" and (chain or "").upper() in ("SOL", "SOLANA"):
        try:
            out.update({k: v for k, v in (_ps_sol_onchain_details(info) or {}).items() if v not in (None, "")})
        except Exception as e:
            logger.warning(f"PinkSale SOL on-chain read failed: {e}")'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "launchpad.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    n = s.count(OLD_HOOK)
    if n != 1:
        print("SOME FAILED (hook anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    anchor = "def fetch_launchpad_details_sync(info: dict, post_text: str = \"\") -> dict:"
    if s.count(anchor) != 1:
        print("SOME FAILED (func anchor): expected 1x - kuch nahi likha")
        return 1
    s = s.replace(anchor, FUNC + anchor)
    s = s.replace(OLD_HOOK, NEW_HOOK)
    # Show the token counts in the post (build_launchpad_post only lists
    # fixed keys; tokens_presale / tokens_liquidity were never displayed).
    old_body = '''    body += line("Liquidity", "liquidity")
    body += line("Lockup", "lock_time")'''
    new_body = '''    body += line("Liquidity", "liquidity")
    body += line("Tokens For Presale", "tokens_presale")
    body += line("Tokens For Liquidity", "tokens_liquidity")
    body += line("Lockup", "lock_time")'''
    n = s.count(old_body)
    if n != 1:
        print("SOME FAILED (post body anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(old_body, new_body)
    assert MARKER in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: Solana PinkSale on-chain details added" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
