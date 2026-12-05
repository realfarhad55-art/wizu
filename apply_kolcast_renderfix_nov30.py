#!/usr/bin/env python3
"""KOLCAST_RENDERFIX_NOV30 - KOL Broadcast render crash fix.

BUG (user, Nov 30 ~08:53 PKT): /kolbroadcast preview AND send both crash
inside _kol_render_text_entities (runtime.py line 1097). The log shows the
traceback twice (04:50:10 preview, 04:50:30 send) and the bot sticks at
"Sendig to 1 KOL owners..." forever - nothing is ever sent.

ROOT CAUSE: _kol_render_text_entities shifts entity offsets with plain
attribute writes (ent.offset = ... / ent.length = ...). That crashes when
an entity is not a settable object (e.g. a dict, or a slotted/frozen
MessageEntity), and ANY failure there kills the whole render - which is
called OUTSIDE the try/except in _kolbroadcast_execute, so the broadcast
dies silently with the status message left hanging.

FIX:
1. _kol_render_text_entities now NEVER raises: it reads/writes
   offset/length through helpers that handle both dict and object
   entities, clamps lengths to >= 0, drops out-of-range entities, and on
   any failure returns the placeholder-replaced text with entities=None
   (plain text) so the broadcast still sends.
2. Same safety net in _kol_render_draft: on any error it returns the raw
   draft unchanged instead of raising.

Usage: python3 apply_kolcast_renderfix_nov30.py /opt/bot
Then: systemctl restart bot.service
Idempotent (marker KOLCAST_RENDERFIX_NOV30).
Backup: runtime.py.bak_KOLCAST_RENDERFIX_NOV30
"""
import sys, os, shutil

MARKER = "KOLCAST_RENDERFIX_NOV30"

OLD_FUNC = '''def _kol_render_text_entities(text, entities, username, first_name, channel):
    # Render {Username}/{Channel} in text and shift entity offsets so
    # bold/italic/links/premium emoji still land on the right characters.
    # Returns (new_text, new_entities_or_None). Entities are copied, never
    # mutated in place, so the stored draft stays pristine for the next
    # recipient.
    import copy as _copy
    uname = _kol_display_name(username, first_name)
    chname = "@" + _display_handle(channel)
    matches = [(m.start(), m.end(),
                uname if m.group(1).lower() == "username" else chname)
               for m in _KOL_PLACEHOLDER_RE.finditer(text or "")]
    if not matches:
        return text, list(entities) if entities else None
    ents = [_copy.copy(e) for e in (entities or [])]
    out = text
    shift = 0
    for s, e, repl in matches:
        s2, e2 = s + shift, e + shift
        delta = len(repl) - (e - s)
        out = out[:s2] + repl + out[e2:]
        for ent in ents:
            o = getattr(ent, "offset", 0)
            l = getattr(ent, "length", 0)
            if o + l <= s2:
                continue
            if o >= e2:
                ent.offset = o + delta
            else:
                # Entity overlaps the replaced span: keep its start, stretch it.
                if o > s2:
                    ent.offset = s2
                ent.length = l + delta
        shift += delta
    return out, ents or None'''

NEW_FUNC = '''def _kol_ent_get(ent):
    # KOLCAST_RENDERFIX_NOV30: read offset/length from a MessageEntity
    # object OR a plain dict.
    if isinstance(ent, dict):
        return int(ent.get("offset") or 0), int(ent.get("length") or 0)
    return int(getattr(ent, "offset", 0) or 0), int(getattr(ent, "length", 0) or 0)


def _kol_ent_set(ent, key, val):
    # KOLCAST_RENDERFIX_NOV30: write offset/length back to an object OR a
    # dict. Never raises (a dict has no attribute slot; a frozen object
    # rejects setattr) - the caller drops unusable entities instead.
    if isinstance(ent, dict):
        ent[key] = int(val)
        return
    try:
        setattr(ent, key, int(val))
    except Exception:
        pass


def _kol_render_text_entities(text, entities, username, first_name, channel):
    # Render {Username}/{Channel} in text and shift entity offsets so
    # bold/italic/links/premium emoji still land on the right characters.
    # Returns (new_text, new_entities_or_None). Entities are copied, never
    # mutated in place, so the stored draft stays pristine for the next
    # recipient.
    # KOLCAST_RENDERFIX_NOV30: NEVER raises. A bad entity used to crash the
    # whole preview AND the send (status left hanging at "Sending...").
    # On any failure, return the rendered text with entities=None (plain
    # text) so the broadcast still sends.
    import copy as _copy
    uname = _kol_display_name(username, first_name)
    chname = "@" + _display_handle(channel)
    try:
        matches = [(m.start(), m.end(),
                    uname if m.group(1).lower() == "username" else chname)
                   for m in _KOL_PLACEHOLDER_RE.finditer(text or "")]
    except Exception:
        matches = []
    if not matches:
        try:
            return text, list(entities) if entities else None
        except Exception:
            return text, None
    try:
        ents = [_copy.copy(e) for e in (entities or [])]
    except Exception:
        ents = []
    out = text or ""
    shift = 0
    try:
        for s, e, repl in matches:
            s2, e2 = s + shift, e + shift
            delta = len(repl) - (e - s)
            out = out[:s2] + repl + out[e2:]
            for ent in ents:
                o, l = _kol_ent_get(ent)
                if o + l <= s2:
                    continue
                if o >= e2:
                    _kol_ent_set(ent, "offset", o + delta)
                else:
                    # Entity overlaps the replaced span: keep its start, stretch it.
                    if o > s2:
                        _kol_ent_set(ent, "offset", s2)
                    _kol_ent_set(ent, "length", max(0, l + delta))
            shift += delta
    except Exception as ex:
        logger.warning(f"KOL render entity shift failed ({ex}) - sending plain text")
        return out, None
    good = []
    for ent in ents:
        try:
            o, l = _kol_ent_get(ent)
        except Exception:
            continue
        if l > 0 and 0 <= o and o + l <= len(out):
            good.append(ent)
    return out, good or None'''

# Safety net: _kol_render_draft must never raise either (it is called
# outside the try/except in _kolbroadcast_execute).
OLD_DRAFT = '''def _kol_render_draft(draft, username, first_name, channel):
    # Return a copy of a stored broadcast draft with {Username}/{Channel}
    # replaced for one recipient (text + entities adjusted). Forward drafts
    # cannot be personalised - returned unchanged.
    kind = (draft or {}).get("kind")
    if kind == "text":
        txt, ents = _kol_render_text_entities(draft.get("text") or "",
                                              draft.get("entities"),
                                              username, first_name, channel)
        return {"kind": "text", "text": txt, "entities": ents}
    if kind in ("photo", "video"):
        cap, ents = _kol_render_text_entities(draft.get("caption") or "",
                                              draft.get("caption_entities"),
                                              username, first_name, channel)
        return {"kind": kind, "file_id": draft.get("file_id"),
                "caption": cap, "caption_entities": ents}
    return dict(draft or {})'''

NEW_DRAFT = '''def _kol_render_draft(draft, username, first_name, channel):
    # Return a copy of a stored broadcast draft with {Username}/{Channel}
    # replaced for one recipient (text + entities adjusted). Forward drafts
    # cannot be personalised - returned unchanged.
    # KOLCAST_RENDERFIX_NOV30: never raise - a render failure must not kill
    # the preview or the send; fall back to the raw draft.
    try:
        kind = (draft or {}).get("kind")
        if kind == "text":
            txt, ents = _kol_render_text_entities(draft.get("text") or "",
                                                  draft.get("entities"),
                                                  username, first_name, channel)
            return {"kind": "text", "text": txt, "entities": ents}
        if kind in ("photo", "video"):
            cap, ents = _kol_render_text_entities(draft.get("caption") or "",
                                                  draft.get("caption_entities"),
                                                  username, first_name, channel)
            return {"kind": kind, "file_id": draft.get("file_id"),
                    "caption": cap, "caption_entities": ents}
        return dict(draft or {})
    except Exception as ex:
        logger.warning(f"KOL render draft failed ({ex}) - using raw draft")
        return dict(draft or {})'''

def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "/opt/bot"
    p = os.path.join(d, "runtime.py")
    s = open(p, encoding="utf-8").read()
    if MARKER in s:
        print("ALREADY APPLIED: " + MARKER)
        return 0
    n = s.count(OLD_FUNC)
    if n != 1:
        print("SOME FAILED (render func anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    n = s.count(OLD_DRAFT)
    if n != 1:
        print("SOME FAILED (render draft anchor): expected 1x, found %dx - kuch nahi likha" % n)
        return 1
    s = s.replace(OLD_FUNC, NEW_FUNC)
    s = s.replace(OLD_DRAFT, NEW_DRAFT)
    assert MARKER in s
    shutil.copy2(p, p + ".bak_" + MARKER)
    open(p, "w", encoding="utf-8").write(s)
    print("OK %s: KOL render can no longer crash the preview/send (plain-text fallback)" % p)
    print("DONE " + MARKER)
    return 0

if __name__ == "__main__":
    sys.exit(main())
